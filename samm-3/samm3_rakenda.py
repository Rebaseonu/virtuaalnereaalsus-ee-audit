#!/usr/bin/env python3
import argparse
import csv
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime
from html import escape, unescape
from html.parser import HTMLParser
from pathlib import Path

BASE = Path.home() / "Downloads"
CSV_FILE = BASE / "samm3-lahteandmed.csv"
EXPECTED_ROOT = (BASE / "virtuaalnereaalsus-ee-copy").resolve()
BACKUP = BASE / "samm3-varukoopia"

def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

class LinkParser(HTMLParser):
    def __init__(self, text, expected):
        super().__init__(convert_charrefs=False)
        self.text = text
        self.expected = expected
        self.main_depth = 0
        self.nav_depth = 0
        self.offsets = [0]
        for m in re.finditer("\n", text):
            self.offsets.append(m.end())
        self.matches = []
        self.found = Counter()

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag == "a" and self.main_depth > 0 and self.nav_depth == 0:
            line, col = self.getpos()
            values = dict(attrs)
            href = values.get("href")
            key = (line, href)
            if href is not None and self.found[key] < self.expected[key]:
                raw = self.get_starttag_text()
                pattern = re.compile(
                    r'(\bhref\s*=\s*)(["\'])(.*?)\2',
                    re.I | re.S
                )
                match = pattern.search(raw)
                if match and unescape(match.group(3)) == href:
                    new = self.expected_new[(line, href)]
                    replacement = (
                        raw[:match.start(3)]
                        + escape(new, quote=True)
                        + raw[match.end(3):]
                    )
                    start = self.offsets[line - 1] + col
                    self.matches.append((start, start + len(raw), replacement))
                    self.found[key] += 1

        if tag == "main":
            self.main_depth += 1
        elif tag == "nav":
            self.nav_depth += 1

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag == "main" and self.main_depth:
            self.main_depth -= 1
        elif tag == "nav" and self.nav_depth:
            self.nav_depth -= 1

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    @property
    def expected_new(self):
        return self._expected_new

    @expected_new.setter
    def expected_new(self, value):
        self._expected_new = value

def load_csv():
    with CSV_FILE.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f, delimiter=";"))

    required = {"lahtefail", "rida", "vana_href", "uus_href", "ankur"}
    if not rows or not required.issubset(rows[0]):
        raise RuntimeError("CSV veerud puuduvad või fail on tühi.")
    if len(rows) != 906:
        raise RuntimeError(f"Oodati 906 CSV-kirjet, leiti {len(rows)}.")

    for row in rows:
        if not row["vana_href"] or not row["uus_href"]:
            raise RuntimeError("CSV-s leidub tühi vana või uus href.")
        if row["vana_href"] == row["uus_href"]:
            raise RuntimeError("CSV-s leidub muutusteta kirje.")

    return rows

def build_plan(root, rows):
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["lahtefail"]].append(row)

    plans = []
    total = 0
    areas = Counter()

    for relative, entries in sorted(grouped.items()):
        path = (root / relative).resolve()
        if root not in path.parents or not path.is_file():
            raise RuntimeError(f"Lähtefail puudub või asub väljaspool testkoopiat: {relative}")

        original = path.read_text(encoding="utf-8")
        expected = Counter()
        new_values = {}
        for row in entries:
            key = (int(row["rida"]), row["vana_href"])
            expected[key] += 1
            new_values[key] = row["uus_href"]

        parser = LinkParser(original, expected)
        parser.expected_new = new_values
        parser.feed(original)
        parser.close()

        missing = expected - parser.found
        if missing:
            raise RuntimeError(
                f"{relative}: leidmata {sum(missing.values())} linki. "
                f"Esimene puuduv: {next(iter(missing))}"
            )

        updated = original
        for start, end, replacement in sorted(parser.matches, reverse=True):
            updated = updated[:start] + replacement + updated[end:]

        if len(parser.matches) != len(entries):
            raise RuntimeError(f"{relative}: leitud muudatuste arv ei klapi.")

        plans.append({
            "path": relative,
            "before_sha256": sha(original),
            "after_sha256": sha(updated),
            "before": original,
            "after": updated,
            "changes": len(parser.matches)
        })
        total += len(parser.matches)

    if total != 906:
        raise RuntimeError(f"Oodati 906 muudatust, leiti {total}.")

    return plans, total

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root", nargs="?", type=Path, default=EXPECTED_ROOT)
    ap.add_argument("--apply", type=Path, help="Rakenda varasema manifesti alusel")
    args = ap.parse_args()

    root = args.root.resolve()
    if root != EXPECTED_ROOT:
        raise RuntimeError(f"Lubatud on ainult testkoopia: {EXPECTED_ROOT}")
    if not CSV_FILE.is_file():
        raise RuntimeError(f"CSV puudub: {CSV_FILE}")

    rows = load_csv()
    plans, total = build_plan(root, rows)

    print("Lähteandmete kirjeid:", len(rows))
    print("Muudetavaid faile:", len(plans))
    print("Muudatusi kokku:", total)

    if args.apply:
        manifest = json.loads(args.apply.read_text(encoding="utf-8"))
        if manifest.get("root") != str(root):
            raise RuntimeError("Manifesti testkoopia asukoht ei klapi.")

        expected = {x["path"]: x for x in manifest["files"]}
        if set(expected) != {x["path"] for x in plans}:
            raise RuntimeError("Manifesti failide loend ei klapi.")

        for plan in plans:
            old = expected[plan["path"]]
            if old["before_sha256"] != plan["before_sha256"]:
                raise RuntimeError(f"Algne SHA-256 ei klapi: {plan['path']}")
            if old["after_sha256"] != plan["after_sha256"]:
                raise RuntimeError(f"Uue sisu SHA-256 ei klapi: {plan['path']}")

        if BACKUP.exists():
            raise RuntimeError(f"Varukoopia kaust on juba olemas: {BACKUP}")
        BACKUP.mkdir()

        for plan in plans:
            source = root / plan["path"]
            backup = BACKUP / plan["path"]
            backup.parent.mkdir(parents=True, exist_ok=True)
            backup.write_text(plan["before"], encoding="utf-8")

        for plan in plans:
            (root / plan["path"]).write_text(plan["after"], encoding="utf-8")

        print("Varukoopia:", BACKUP)
        print(f"VALMIS: muudetud {len(plans)} faili, {total} linki.")
        return

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    manifest_path = BASE / f"samm3-manifest-{stamp}.json"
    preview_path = BASE / f"samm3-muudatuste-eelvaade-{stamp}.csv"

    manifest = {
        "root": str(root),
        "created": datetime.now().isoformat(),
        "total_changes": total,
        "files": [
            {
                "path": p["path"],
                "before_sha256": p["before_sha256"],
                "after_sha256": p["after_sha256"],
                "changes": p["changes"]
            }
            for p in plans
        ]
    }
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    with preview_path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["fail", "muudatusi"])
        for p in plans:
            w.writerow([p["path"], p["changes"]])

    print("Lähteandmete ja tegelike linkide arv klapib.")
    print("Manifest:", manifest_path)
    print("Failide eelvaade:", preview_path)
    print("KUIVKÄIVITUS – HTML-faile ei muudetud.")

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("VIGA:", e, file=sys.stderr)
        sys.exit(1)
