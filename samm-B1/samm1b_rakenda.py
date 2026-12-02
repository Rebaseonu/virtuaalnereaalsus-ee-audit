import argparse
import csv
import hashlib
import json
import re
import sys
from pathlib import Path
from html import unescape
from datetime import datetime

CSV_FILE = Path.home() / "Downloads/samm1b-lahteandmed.csv"
BACKUP_DIR = Path.home() / "Downloads/samm1b-varukoopia"

def sha256(data):
    return hashlib.sha256(data).hexdigest()

def get_path(obj, path):
    tokens = re.findall(r'([A-Za-z0-9_@-]+)|\[(\d+)\]', path.strip('/'))
    cur = obj
    for key, index in tokens:
        cur = cur[int(index)] if index else cur[key]
    return cur

def prepare_file(path, rows):
    original = path.read_text(encoding="utf-8")
    blocks = list(re.finditer(
        r'<script\b[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        original, re.I | re.S
    ))

    replacements = []
    for row in rows:
        number = int(row["JSON-LD plokk"])
        if number < 1 or number > len(blocks):
            raise ValueError(f"JSON-LD plokk puudub: {row['leht']}")

        match = blocks[number - 1]
        raw = match.group(1)
        data = json.loads(unescape(raw))
        key_path = row["võti (tee)"]
        base_url = "https://virtuaalnereaalsus.ee"
        old = row["samm 1 järel (stubi aadress)"]
        new = row["ettepanek (lehe enda aadress)"]
        if old.startswith("/"):
            old = base_url + old
        if new.startswith("/"):
            new = base_url + new

        actual = get_path(data, key_path)
        if actual == new:
            continue
        if actual != old:
            raise ValueError(
                f"Väärtus ei klapi: {row['leht']} {key_path}\n"
                f"Oodatud: {old}\nLeitud: {actual}"
            )

        old_token = json.dumps(old, ensure_ascii=False)
        new_token = json.dumps(new, ensure_ascii=False)

        if raw.count(old_token) != 1:
            raise ValueError(
                f"URL ei esine JSON-LD plokis täpselt üks kord: "
                f"{row['leht']} plokk {number}"
            )

        changed = raw.replace(old_token, new_token, 1)
        replacements.append((match.start(1), match.end(1), changed))

    result = original
    for start, end, changed in sorted(replacements, reverse=True):
        result = result[:start] + changed + result[end:]

    return original, result, len(replacements)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("site", type=Path)
    parser.add_argument("--apply", type=Path)
    args = parser.parse_args()

    with CSV_FILE.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    grouped = {}
    for row in rows:
        grouped.setdefault(row["leht"], []).append(row)

    if args.apply:
        manifest = json.loads(args.apply.read_text(encoding="utf-8"))
        if manifest["csv_sha256"] != sha256(CSV_FILE.read_bytes()):
            sys.exit("VIGA: lähte-CSV on pärast kuivkäivitust muutunud.")
        if BACKUP_DIR.exists():
            sys.exit(f"VIGA: varukoopia kaust on juba olemas: {BACKUP_DIR}")

        prepared = {}
        for rel, info in manifest["files"].items():
            path = args.site / rel
            original, changed, changed_count = prepare_file(path, grouped[rel])
            if sha256(original.encode()) != info["before_sha256"]:
                sys.exit(f"VIGA: fail on pärast kuivkäivitust muutunud: {rel}")
            if sha256(changed.encode()) != info["after_sha256"]:
                sys.exit(f"VIGA: oodatav tulemus ei klapi: {rel}")
            prepared[rel] = (path, original, changed)

        BACKUP_DIR.mkdir()
        for rel, (path, original, changed) in prepared.items():
            backup = BACKUP_DIR / rel
            backup.parent.mkdir(parents=True, exist_ok=True)
            backup.write_text(original, encoding="utf-8")

        for rel, (path, original, changed) in prepared.items():
            path.write_text(changed, encoding="utf-8")

        print(f"Varukoopia: {BACKUP_DIR}")
        print(f"VALMIS: muudetud {len(prepared)} faili, {len(rows)} JSON-LD väärtust.")
        return

    manifest = {
        "created": datetime.now().isoformat(timespec="seconds"),
        "csv_sha256": sha256(CSV_FILE.read_bytes()),
        "files": {}
    }

    total = 0
    for rel, file_rows in grouped.items():
        path = args.site / rel
        original, changed, changed_count = prepare_file(path, file_rows)
        manifest["files"][rel] = {
            "before_sha256": sha256(original.encode()),
            "after_sha256": sha256(changed.encode()),
            "changes": changed_count
        }
        total += changed_count
        print(f"OK: {rel} – {changed_count} muudatust")

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    manifest_path = Path.home() / "Downloads" / f"samm1b-manifest-{stamp}.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print(f"\nFaile: {len(grouped)} | muudatusi: {total}")
    print(f"KUIVKÄIVITUS: {manifest_path}")
    print("Ühtegi veebilehe faili ei muudetud.")

if __name__ == "__main__":
    main()
