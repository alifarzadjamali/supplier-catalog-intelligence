import argparse
import json
from pathlib import Path

from .core import REPORT_FILES, compare, decimal, ingest, inventory, write_report


def run(config_path, output, corrections=None):
    config_path = Path(config_path).resolve()
    root = config_path.parent
    config = json.loads(config_path.read_text(encoding="utf-8"))
    sources = config["sources"]
    if not sources or any(not source.get("supplier") or not source.get("files") for source in sources):
        raise ValueError("Each source needs a supplier and at least one file")
    if len({source["supplier"] for source in sources}) != len(sources):
        raise ValueError("Supplier names must be unique")
    manifest = inventory(root, sources)
    products, errors = ingest(root, sources)
    if corrections:
        from .review import apply_corrections
        from .core import sha256
        products = apply_corrections(products, json.loads(Path(corrections).read_text(encoding="utf-8")))
        for product in products:
            ref = product["raw"]["image"]
            if ref:
                path = (root / ref).resolve()
                if path.is_relative_to(root) and path.is_file():
                    product["image_sha256"] = sha256(path)
                elif "image reference missing or outside project" not in product["issues"]:
                    product["issues"].append("image reference missing or outside project")
    assumptions = config["comparison"]
    quantity = decimal(assumptions["quantity"])
    if quantity is None or quantity <= 0 or quantity != int(quantity) or isinstance(assumptions["quantity"], bool):
        raise ValueError("Quantity must be a positive integer")
    rates = assumptions["rates_to_target"]
    target = assumptions["target_currency"]
    rows = compare(products, int(quantity), target, rates, assumptions["tax_rate"])
    output = Path(output)
    inputs = [config_path, *(root / entry["path"] for entry in manifest)]
    if corrections:
        inputs.append(Path(corrections))
    inputs.extend(root / product["raw"]["image"] for product in products if product["raw"]["image"])
    resolved_inputs = {path.resolve() for path in inputs}
    for name in REPORT_FILES:
        destination = output / name
        if destination.resolve() in resolved_inputs or (
            destination.exists() and any(path.is_file() and destination.samefile(path) for path in resolved_inputs)
        ):
            raise ValueError(f"Report would overwrite an input: {destination}")
    write_report(output, rows, manifest, errors, assumptions)
    (Path(output) / "products.json").write_text(json.dumps(products, indent=2), encoding="utf-8")
    print(f"Wrote {len(rows)} options to {output}; {len(errors)} file errors")
    return 1 if errors else 0


def main():
    parser = argparse.ArgumentParser(description="Build a source-linked supplier comparison")
    parser.add_argument("config", help="JSON config with supplier files and comparison assumptions")
    parser.add_argument("-o", "--output", default="output")
    parser.add_argument("--corrections", help="Reviewed correction JSON with expected old values")
    args = parser.parse_args()
    raise SystemExit(run(args.config, args.output, args.corrections))


if __name__ == "__main__":
    main()
