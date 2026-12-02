#!/usr/bin/env python3

import argparse
import csv
import hashlib
import json
import re
import shutil
from collections import Counter
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path

BASE = "https://virtuaalnereaalsus.ee"
CSV_PATH = Path.home() / "Downloads/samm2-lahteandmed.csv"
BACKUP = Path.home() / "Downloads/samm2-varukoopia"

AREA_NAMES = {
    "PAISE": "päis väljaspool peamenüüd",
    "PEAMENYY": "peamenüü",
    "JALUS_NAV": "jaluse navigatsioon",
    "JALUS_MUU": "jaluse muud lingid",
}

VOID = {
    "area", "base", "br", "col", "embed", "hr", "img",
    "input", "link", "meta", "param", "source", "track", "wbr"
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def load_mapping():
    mapping = {}
    expected = Counter()

    with CSV_PATH.open(encoding="utf-8-sig", newline="") as f:
        rows = csv.DictReader(f, delimiter=";")
        required = {
            "vana_url", "uus_url",
            "paise_valjaspool_peamenyyd",
            "peamenyy", "jaluse_nav", "jaluse_muud_lingid"
        }
        if not required.issubset(rows.fieldnames or []):
            raise ValueError("CSV veerud ei vasta uuendatud lähteandmete vormile.")

        for row in rows:
            old, new = row["vana_url"], row["uus_url"]
            mapping[old] = new
            expected[("PAISE", old)] = int(row["paise_valjaspool_peamenyyd"])
            expected[("PEAMENYY", old)] = int(row["peamenyy"])
            expected[("JALUS_NAV", old)] = int(row["jaluse_nav"])
            expected[("JALUS_MUU", old)] = int(row["jaluse_muud_lingid"])

    return mapping, expected


class LinkParser(HTMLParser):
    def __init__(self, text, mapping):
        super().__init__(convert_charrefs=False)
        self.text = text
        self.mapping = mapping
        self.stack = []
        self.line_starts = [0]
        for m in re.finditer("\n", text):
            self.line_starts.append(m.end())
        self.changes = []
        self.counts = Counter()

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)

        if tag == "a":
            in_menu = any(
                t == "nav" and x.get("aria-label") == "Peamenüü"
                for t, x in self.stack
            )
            in_footer = any(t == "footer" for t, x in self.stack)
            in_footnav = any(
                t == "nav" and "foot-nav" in x.get("class", "").split()
                for t, x in self.stack
            )
            in_header = any(t == "header" for t, x in self.stack)

            area = (
                "PEAMENYY" if in_menu else
                "JALUS_NAV" if in_footer and in_footnav else
                "JALUS_MUU" if in_footer else
                "PAISE" if in_header else None
            )

            href = attr.get("href", "")
            if area and href in self.mapping:
                line, col = self.getpos()
                offset = self.line_starts[line - 1] + col
                tag_text = self.get_starttag_text()
                match = re.search(
                    r'''(?i)(\bhref\s*=\s*)(["'])(.*?)\2''',
                    tag_text
                )
                if not match or match.group(3) != href:
                    raise ValueError(
                        f"href-i ei saanud turvaliselt lugeda: {href}"
                    )

                start = offset + match.start(3)
                end = offset + match.end(3)
                new = self.mapping[href]
                self.changes.append((start, end, href, new, area))
                self.counts[(area, href)] += 1

        if tag not in VOID:
            self.stack.append((tag, attr))

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                self.stack = self.stack[:i]
                break


def build_plan(root, mapping, expected):
    observed = Counter()
    plan = []

    for path in sorted(root.rglob("*.html")):
        original = path.read_bytes()
        text = original.decode("utf-8")
        parser = LinkParser(text, mapping)
        parser.feed(text)
        observed.update(parser.counts)

        if not parser.changes:
            continue

        updated = text
        for start, end, old, new, area in reversed(parser.changes):
            updated = updated[:start] + new + updated[end:]

        plan.append({
            "path": str(path.relative_to(root)),
            "before_sha256": sha(original),
            "after_sha256": sha(updated.encode("utf-8")),
            "before": original.decode("utf-8"),
            "after": updated,
            "changes": [
                {
                    "old": old,
                    "new": new,
                    "area": area,
                    "line": text.count("\n", 0, start) + 1
                }
                for start, end, old, new, area in parser.changes
            ]
        })

    errors = []
    for key in sorted(set(expected) | set(observed)):
        if expected[key] != observed[key]:
            errors.append(
                f"{key}: oodatud {expected[key]}, leitud {observed[key]}"
            )

    total = sum(observed.values())
    if total != 1458:
        errors.append(f"Koguarv: oodatud 1458, leitud {total}")

    return plan, observed, errors


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root", type=Path)
    ap.add_argument("--apply", type=Path)
    args = ap.parse_args()

    root = args.root.resolve()
    expected_root = (Path.home() / "Downloads/virtuaalnereaalsus-ee-copy").resolve()

    if root != expected_root:
        raise SystemExit(f"Turvakontroll: lubatud on ainult testkoopia {expected_root}")

    if not root.is_dir():
        raise SystemExit(f"Testkoopiat ei leitud: {root}")

    mapping, expected = load_mapping()
    plan, observed, errors = build_plan(root, mapping, expected)

    print("Piirkondade kontroll:")
    for area in AREA_NAMES:
        count = sum(v for (a, _), v in observed.items() if a == area)
        print(f"  {AREA_NAMES[area]}: {count}")

    print(f"\nMuudetavaid faile: {len(plan)}")
    print(f"Muudatusi kokku: {sum(len(x['changes']) for x in plan)}")

    if errors:
        print("\nKONTROLL EBAÕNNESTUS:")
        for error in errors:
            print(" -", error)
        raise SystemExit(1)

    print("\nLähteandmete ja tegelike linkide arv klapib.")

    if not args.apply:
        manifest = {
            "root": str(root),
            "created": datetime.now().isoformat(),
            "total_changes": sum(len(x["changes"]) for x in plan),
            "files": [
                {
                    "path": x["path"],
                    "before_sha256": x["before_sha256"],
                    "after_sha256": x["after_sha256"],
                    "changes": x["changes"]
                }
                for x in plan
            ]
        }
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        out = Path.home() / f"Downloads/samm2-manifest-{stamp}.json"
        out.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"KUIVKÄIVITUS: manifest {out}")
        print("Testkoopia HTML-faile ei muudetud.")
        return

    manifest = json.loads(args.apply.read_text(encoding="utf-8"))
    if manifest.get("root") != str(root):
        raise SystemExit("Manifesti testkoopia tee ei klapi.")
    if manifest.get("total_changes") != sum(len(x["changes"]) for x in plan):
        raise SystemExit("Manifesti muudatuste arv ei klapi.")
    if len(manifest.get("files", [])) != len(plan):
        raise SystemExit("Manifesti failide arv ei klapi.")

    by_path = {x["path"]: x for x in manifest["files"]}
    for item in plan:
        m = by_path.get(item["path"])
        if not m or m["before_sha256"] != item["before_sha256"]:
            raise SystemExit(f"Faili algne SHA-256 ei klapi: {item['path']}")
        if m["after_sha256"] != item["after_sha256"]:
            raise SystemExit(f"Faili lõplik SHA-256 ei klapi: {item['path']}")
        if m["changes"] != item["changes"]:
            raise SystemExit(f"Muudatuste loend ei klapi: {item['path']}")

    if BACKUP.exists():
        raise SystemExit(f"Varukoopia kaust on juba olemas: {BACKUP}")

    BACKUP.mkdir()
    for item in plan:
        src = root / item["path"]
        dst = BACKUP / item["path"]
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)

    for item in plan:
        (root / item["path"]).write_text(item["after"], encoding="utf-8")

    print(f"\nVarukoopia: {BACKUP}")
    print(f"VALMIS: muudetud {len(plan)} faili, "
          f"{sum(len(x['changes']) for x in plan)} linki.")


if __name__ == "__main__":
    main()
