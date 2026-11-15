"""Validation shared by reproducible benchmark tools."""
import json
from pathlib import Path


def load_labels(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("version") != 1:
        raise ValueError("Unsupported benchmark version")
    ids, families = set(), {}
    for doc in data["documents"]:
        if doc["id"] in ids or doc["split"] not in {"dev", "test"}:
            raise ValueError("Duplicate document or invalid split")
        ids.add(doc["id"])
        if families.setdefault(doc["family"], doc["split"]) != doc["split"]:
            raise ValueError("Document family leaks across splits")
        for field in ("path", "source_url", "access_terms", "reuse_terms", "sha256"):
            if not doc.get(field):
                raise ValueError(f"Missing {field}: {doc['id']}")
        for product in doc.get("products", []):
            if not product.get("id") or not product.get("fields"):
                raise ValueError("Product needs ID and labelled fields")
            if set(product["fields"]) != set(product["evidence"]):
                raise ValueError("Every labelled field needs evidence")
    return data
