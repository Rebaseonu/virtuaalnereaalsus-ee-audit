#!/usr/bin/env python3
import csv
import hashlib
import json
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path.home() / "Downloads/virtuaalnereaalsus-ee-copy"
CSV_FILE = Path.home() / "Downloads/samm4-lahteandmed.csv"
TARGET = ROOT / "assets/data/devices.json"
BACKUP = Path.home() / "Downloads/samm4-varukoopia"

def sha256(data):
    return hashlib.sha256(data).hexdigest()

def fail(message):
    print("VIGA:", message)
    sys.exit(1)

if len(sys.argv) not in (2, 4):
    fail("Kasutus: python3 samm4_rakenda.py TESTKOOPIA [--apply MANIFEST]")

if Path(sys.argv[1]).resolve() != ROOT.resolve():
    fail("Lubatud on ainult virtuaalnereaalsus-ee-copy testkoopia.")

apply_mode = len(sys.argv) == 4
if apply_mode and sys.argv[2] != "--apply":
    fail("Tundmatu argument.")

if not TARGET.is_file() or not CSV_FILE.is_file():
    fail("devices.json või lähteandmete CSV puudub.")

with CSV_FILE.open(encoding="utf-8", newline="") as f:
    rows = list(csv.DictReader(f, delimiter=";"))

if len(rows) != 6:
    fail(f"Oodatud oli 6 CSV-kirjet, leiti {len(rows)}.")

if len({r["id"] for r in rows}) != 6:
    fail("CSV-s on korduvaid seadme ID-sid.")

original = TARGET.read_bytes()
try:
    text = original.decode("utf-8")
    devices = json.loads(text)
except Exception as e:
    fail(f"devices.json lugemine ebaõnnestus: {e}")

if len(devices) != 6:
    fail(f"Oodatud oli 6 seadmekirjet, leiti {len(devices)}.")

decoder = json.JSONDecoder()
spans = []
pos = text.index("[") + 1

while pos < len(text):
    while pos < len(text) and (text[pos].isspace() or text[pos] == ","):
        pos += 1
    if pos >= len(text) or text[pos] == "]":
        break
    obj, end = decoder.raw_decode(text, pos)
    spans.append((pos, end, obj))
    pos = end

if len(spans) != 6:
    fail("JSON-objektide eraldamine ebaõnnestus.")

replacements = []
seen = set()

for row in rows:
    matches = [(a, b, obj) for a, b, obj in spans if obj.get("id") == row["id"]]
    if len(matches) != 1:
        fail(f"{row['id']}: seadmekirjete arv ei ole üks.")

    start, end, obj = matches[0]
    if obj.get("url") != row["vana_url"]:
        fail(f"{row['id']}: vana URL ei vasta CSV-le.")

    if row["uus_url"] != row["vana_url"].removesuffix(".html"):
        fail(f"{row['id']}: uus URL ei ole korrektne.")

    segment = text[start:end]
    pattern = re.compile(r'("url"\s*:\s*)' + re.escape(json.dumps(row["vana_url"])))
    updated, count = pattern.subn(
        lambda m: m.group(1) + json.dumps(row["uus_url"]),
        segment
    )
    if count != 1:
        fail(f"{row['id']}: URL-i asendamine ei õnnestunud üheselt.")

    replacements.append((start, end, updated, row))

new_text = text
for start, end, updated, row in reversed(replacements):
    new_text = new_text[:start] + updated + new_text[end:]

try:
    new_devices = json.loads(new_text)
except Exception as e:
    fail(f"Muudetud JSON ei ole korrektne: {e}")

if any(d["url"].endswith(".html") for d in new_devices):
    fail("Mõni seadme URL lõpeb endiselt .html-ga.")

if apply_mode:
    manifest_path = Path(sys.argv[3]).expanduser()
    if not manifest_path.is_file():
        fail("Manifesti ei leitud.")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("root") != str(ROOT):
        fail("Manifesti testkoopia tee ei klapi.")
    if manifest.get("before_sha256") != sha256(original):
        fail("devices.json lähtefail on pärast kuivkäivitust muutunud.")
    if manifest.get("after_sha256") != sha256(new_text.encode("utf-8")):
        fail("Manifesti oodatud tulemus ei klapi.")

    BACKUP.mkdir(exist_ok=True)
    backup_file = BACKUP / "devices.json"
    if backup_file.exists():
        fail(f"Varukoopia on juba olemas: {backup_file}")

    backup_file.write_bytes(original)
    if sha256(backup_file.read_bytes()) != sha256(original):
        fail("Varukoopia kontroll ebaõnnestus.")

    TARGET.write_text(new_text, encoding="utf-8", newline="")
    if sha256(TARGET.read_bytes()) != manifest["after_sha256"]:
        TARGET.write_bytes(original)
        fail("Järelkontroll ebaõnnestus; algne fail taastati.")

    print("Varukoopia:", backup_file)
    print("VALMIS: muudetud 1 JSON-fail, 6 URL-väärtust.")
else:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    manifest_path = Path.home() / "Downloads" / f"samm4-manifest-{stamp}.json"
    preview_path = Path.home() / "Downloads" / f"samm4-muudatuste-eelvaade-{stamp}.csv"

    manifest = {
        "root": str(ROOT),
        "created": datetime.now().isoformat(),
        "file": "assets/data/devices.json",
        "before_sha256": sha256(original),
        "after_sha256": sha256(new_text.encode("utf-8")),
        "total_changes": 6,
        "changes": [
            {
                "id": r["id"],
                "name": r["nimi"],
                "old": r["vana_url"],
                "new": r["uus_url"]
            } for r in rows
        ]
    }
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8"
    )

    with preview_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow(["id", "nimi", "vana_url", "uus_url"])
        for r in rows:
            writer.writerow([r["id"], r["nimi"], r["vana_url"], r["uus_url"]])

    print("Kontrollitud seadmeid:", len(devices))
    print("Muudetavaid URL-väärtusi:", len(rows))
    print("Lähteandmete kontroll: KORRAS")
    print("Uue JSON-i süntaks: KORRAS")
    print("Manifest:", manifest_path)
    print("Eelvaade:", preview_path)
    print("KUIVKÄIVITUS – devices.json faili ei muudetud.")
