"""Download original Kilts data and verify the previously audited source hashes."""

import argparse
import csv
import hashlib
import json
import shutil
import time
import urllib.request
import zipfile
from pathlib import Path

BASE = "https://www.chicagobooth.edu/-/media/enterprise/centers/kilts/datasets/dominicks-dataset/"
FILES = {
    "wsdr.zip": (
        "movement_csv-files/",
        "0926fb3534a4b77758f331f94d5db81ae1e2dafd650277bab85669c86921f087",
    ),
    "wcoo.zip": (
        "movement_csv-files/",
        "d450424d7b95682ee0d1d469c3556c557c77012d6a06afd4601efdb78508c850",
    ),
    "upcsdr.csv": (
        "upc_csv-files/",
        "f505c8c341d9ed29f186bbb203d7849ddfec5f2f9b41e3501de4565bbffcc277",
    ),
    "upccoo.csv": (
        "upc_csv-files/",
        "e1497df972587a42da4e2ade17096e927997af047a6b572ac04aa63a77728878",
    ),
}
CSV_SHA256 = {
    "wsdr.csv": "fe74e219c085b093cb206ff2438c1b45932557198e7ea740c2e685fc287edf87",
    "wcoo.csv": "119281c82a57c3feb6e9810bd46d7186c3192971cc50650bbb6bd6a8e42f71e7",
}
MOVEMENT_HEADER = [
    "STORE",
    "UPC",
    "WEEK",
    "MOVE",
    "QTY",
    "PRICE",
    "SALE",
    "PROFIT",
    "OK",
    "PRICE_HEX",
    "PROFIT_HEX",
]


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    a = p.parse_args()
    root = Path(a.out)
    root.mkdir(parents=True, exist_ok=True)
    manifest = []
    start = time.monotonic()
    for name, (folder, expected) in FILES.items():
        dest = root / name
        url = BASE + folder + name
        if not dest.exists():
            tmp = root / (name + ".part")
            for attempt in range(3):
                try:
                    with urllib.request.urlopen(url, timeout=90) as r, tmp.open("wb") as out:
                        shutil.copyfileobj(r, out, 8 * 1024 * 1024)
                    tmp.rename(dest)
                    break
                except Exception:
                    if attempt == 2:
                        raise
                    time.sleep(2)
        actual = digest(dest)
        if actual != expected:
            raise ValueError("Source hash changed: " + name)
        entry = {
            "download": name,
            "url": url,
            "download_bytes": dest.stat().st_size,
            "download_sha256": actual,
        }
        target = dest
        if name.endswith(".zip"):
            with zipfile.ZipFile(dest) as z:
                if z.testzip() is not None:
                    raise ValueError("ZIP CRC failed")
                member = next(x for x in z.namelist() if x.lower().endswith(".csv"))
                target = root / Path(member).name
                if not target.exists():
                    with z.open(member) as r, target.open("wb") as out:
                        shutil.copyfileobj(r, out, 8 * 1024 * 1024)
                entry["zip_crc32"] = f"{z.getinfo(member).CRC:08x}"
        csv_sha256 = digest(target)
        if csv_sha256 != CSV_SHA256.get(target.name, expected):
            raise ValueError("Extracted or cached CSV hash changed: " + target.name)
        with target.open("rb") as f:
            count = sum(1 for _ in f) - 1
        with target.open(encoding="cp1252", newline="") as f:
            header = next(csv.reader(f))
        if target.name.startswith("w") and header != MOVEMENT_HEADER:
            raise ValueError("Unexpected schema")
        entry.update(
            csv=target.name,
            csv_bytes=target.stat().st_size,
            csv_sha256=csv_sha256,
            records=count,
            header=header,
        )
        manifest.append(entry)
        print("SOURCE_VERIFIED", json.dumps(entry), flush=True)
    result = {
        "downloaded_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "acquisition_seconds": time.monotonic() - start,
        "files": manifest,
        "movement_bytes": sum(x["csv_bytes"] for x in manifest if x["csv"].startswith("w")),
        "movement_records": sum(x["records"] for x in manifest if x["csv"].startswith("w")),
    }
    (root / "source_manifest.json").write_text(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
