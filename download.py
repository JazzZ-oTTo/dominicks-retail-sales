"""Fetch original Kilts files, validate ZIP CRC, record SHA256 and record counts."""

import argparse, hashlib, json, urllib.request, zipfile
from pathlib import Path

BASE = "https://www.chicagobooth.edu/-/media/enterprise/centers/kilts/datasets/dominicks-dataset/"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", default="data/raw")
    a = p.parse_args()
    root = Path(a.out)
    root.mkdir(parents=True, exist_ok=True)
    manifest = []
    for cat in ["sdr", "coo"]:
        for name, folder in [
            (f"w{cat}.zip", "movement_csv-files/"),
            (f"upc{cat}.csv", "upc_csv-files/"),
        ]:
            dest = root / name
            url = BASE + folder + name
            if not dest.exists():
                print("Downloading", name, flush=True)
                urllib.request.urlretrieve(url, dest)
            if name.endswith(".zip"):
                with zipfile.ZipFile(dest) as z:
                    assert z.testzip() is None
                    member = next(n for n in z.namelist() if n.lower().endswith(".csv"))
                    target = root / f"w{cat}.csv"
                    if not target.exists():
                        with z.open(member) as src, target.open("wb") as out:
                            import shutil

                            shutil.copyfileobj(src, out)
            else:
                target = dest

            def sha(path):
                h = hashlib.sha256()
                with path.open("rb") as f:
                    for chunk in iter(lambda: f.read(8 * 1024 * 1024), b""):
                        h.update(chunk)
                return h.hexdigest()

            with target.open("rb") as f:
                records = sum(1 for _ in f) - 1
            manifest.append(
                dict(
                    url=url,
                    download=name,
                    download_bytes=dest.stat().st_size,
                    download_sha256=sha(dest),
                    csv=target.name,
                    csv_bytes=target.stat().st_size,
                    csv_sha256=sha(target),
                    records=records,
                )
            )
            print(manifest[-1], flush=True)
    (root / "manifest.json").write_text(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
