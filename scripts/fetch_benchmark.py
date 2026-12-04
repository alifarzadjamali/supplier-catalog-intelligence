"""Fetch public research inputs without adding originals to version control."""
from shutil import copyfileobj
from tempfile import NamedTemporaryFile
import json
from pathlib import Path
from urllib.request import urlopen
import zipfile
from catalog_intel.core import sha256

ROOT = Path(__file__).resolve().parents[1]
SOURCES = [
    dict(id="retail", path="retail.zip", url="https://archive.ics.uci.edu/static/public/352/online+retail.zip",
         source_url="https://archive.ics.uci.edu/dataset/352/online+retail",
         attribution="Daqing Chen, Online Retail (2015), UCI, DOI 10.24432/C5BW33",
         reuse_terms="CC BY 4.0; https://creativecommons.org/licenses/by/4.0/"),
    dict(id="chairs", path="chairs.pdf", url="https://archive.org/download/bankofficelibrar00heyw/bankofficelibrar00heyw.pdf",
         source_url="https://archive.org/details/bankofficelibrar00heyw",
         attribution="Heywood-Wakefield Company, ca. 1910; Winterthur Museum Library scan",
         reuse_terms="Historical US publication; no explicit scan licence in metadata. Local research only; originals/crops not redistributed."),
    dict(id="pico", path="pico.pdf", url="https://datasheets.raspberrypi.com/pico/pico-product-brief.pdf",
         source_url="https://www.raspberrypi.com/licensing/",
         attribution="Raspberry Pi Trading Ltd, Raspberry Pi Pico product brief, January 2021",
         reuse_terms="Publisher describes most PDF documentation as CC BY-ND 4.0; retain originals and derivatives locally; no redistribution.")
]


def save_stream(source, target):
    with NamedTemporaryFile(dir=target.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            copyfileobj(source, stream)
            stream.close()
            temporary.replace(target)
        finally:
            stream.close()
            temporary.unlink(missing_ok=True)


def main():
    folder = ROOT / "private/benchmark"
    folder.mkdir(parents=True, exist_ok=True)
    manifest = []
    for source in SOURCES:
        target = folder / source["path"]
        if not target.exists():
            with urlopen(source["url"], timeout=120) as response:
                save_stream(response, target)
        manifest.append({**source, "access_terms": "Public download, no authentication", "sha256": sha256(target)})
    workbook = folder / "Online Retail.xlsx"
    with zipfile.ZipFile(folder / "retail.zip") as archive, archive.open(workbook.name) as source:
        save_stream(source, workbook)
    (folder / "sources.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Fetched {len(manifest)} sources into {folder}")


if __name__ == "__main__":
    main()
