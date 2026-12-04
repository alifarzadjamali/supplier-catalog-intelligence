"""Validation shared by reproducible benchmark tools."""
import json
import re
from pathlib import Path


def evidence_matches(actual, expected, source_path):
    if actual.get("file") != source_path:
        return False
    location = actual.get("location", "")
    if "cell" in expected:
        return location == expected["cell"]
    return location.partition(",")[0] == f"page {expected['page']}"


def load_labels(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("version") != 1:
        raise ValueError("Unsupported benchmark version")
    ids, families, products = set(), {}, set()
    for doc in data["documents"]:
        if doc["id"] in ids or doc["split"] not in {"dev", "test"}:
            raise ValueError("Duplicate document or invalid split")
        ids.add(doc["id"])
        if families.setdefault(doc["family"], doc["split"]) != doc["split"]:
            raise ValueError("Document family leaks across splits")
        for field in ("path", "source_url", "access_terms", "reuse_terms", "sha256"):
            if not doc.get(field):
                raise ValueError(f"Missing {field}: {doc['id']}")
        if Path(doc['path']).is_absolute() or '..' in Path(doc['path']).parts:
            raise ValueError('Benchmark paths must stay within the source directory')
        if not re.fullmatch('[0-9a-f]{64}',doc['sha256']):
            raise ValueError('Invalid source hash')
        for product in doc.get("products", []):
            if not product.get("id") or not product.get("fields"):
                raise ValueError("Product needs ID and labelled fields")
            if set(product["fields"]) != set(product["evidence"]):
                raise ValueError("Every labelled field needs evidence")
            for field, evidence in product["evidence"].items():
                if isinstance(evidence, dict):
                    cell = evidence.get("cell")
                    page = evidence.get("page")
                    if isinstance(cell, str) and cell.strip() and "page" not in evidence:
                        continue
                    if type(page) is int and page > 0 and "cell" not in evidence:
                        continue
                raise ValueError(f"Invalid evidence location for {product['id']}: {field}")
            if product['id'] in products:
                raise ValueError('Duplicate product ID')
            products.add(product['id'])
    for pair in data.get('comparisons',[]):
        if pair['left'] not in products or pair['right'] not in products:
            raise ValueError('Comparison references an unknown product')
    return data
