"""Measure OCR on manually transcribed real scan crops (development only)."""
import argparse
import json
from pathlib import Path
import pymupdf
from PIL import Image
from catalog_intel.benchmark import load_labels
from catalog_intel.core import sha256
from catalog_intel.metrics import error_rate, tokens
from catalog_intel.ocr import configure, words

ROOT = Path(__file__).resolve().parents[1]


def run(mode="raw"):
    results = []
    for doc in load_labels(ROOT / "benchmarks/labels.json")["documents"]:
        if doc["split"] != "dev":
            continue
        path = ROOT / "private/benchmark" / doc["path"]
        if sha256(path) != doc["sha256"]:
            raise ValueError(f"Source changed: {doc['id']}")
        with pymupdf.open(path) as pdf:
            for product in doc["products"]:
                pix = pdf[product["image"]["page"]-1].get_pixmap(matrix=pymupdf.Matrix(doc["render_scale"],doc["render_scale"]))
                image = Image.frombytes("RGB", (pix.width,pix.height),pix.samples).crop(product["text_bbox"])
                if mode != "raw":
                    from catalog_intel.ocr import preprocess
                    image = preprocess(image, mode)
                prediction = " ".join(w["text"] for w in words(image))
                expected = product["transcript"]
                fields = product["fields"]
                hits = sum(" ".join(tokens(value)) in " ".join(tokens(prediction)) for value in fields.values())
                results.append(dict(id=product["id"],wer=error_rate(expected,prediction),cer=error_rate(expected,prediction,True),
                                    field_hits=hits,field_count=len(fields),prediction=prediction))
    errors = sum(r["wer"]["errors"] for r in results)
    count = sum(r["wer"]["reference_units"] for r in results)
    return dict(engine=configure(),split="dev",mode=mode,word_errors=errors,reference_words=count,wer=errors/count if count else None,
                field_recall=sum(r["field_hits"] for r in results)/sum(r["field_count"] for r in results) if results else None,
                note="Field substring recall measures OCR visibility, not structured extraction accuracy. Crops are manually supplied.",results=results)


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--mode",default="raw")
    parser.add_argument("--output",default="benchmarks/ocr-raw.json")
    args=parser.parse_args()
    Path(args.output).write_text(json.dumps(run(args.mode),indent=2),encoding="utf-8")
