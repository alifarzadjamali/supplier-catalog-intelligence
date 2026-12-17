import csv
import hashlib
import json
import re
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

FIELDS = ["sku", "name", "category", "material", "finish", "dimensions", "variant", "pack_size", "currency", "unit_price", "moq", "availability", "delivery_charge", "delivery_condition", "lead_time_days", "image"]
ALIASES = {"product": "name", "product_name": "name", "price": "unit_price", "price_per_unit": "unit_price", "shipping": "delivery_charge", "shipping_fee": "delivery_charge", "lead_time": "lead_time_days", "lead_days": "lead_time_days", "minimum_order_quantity": "moq", "pack": "pack_size", "size": "dimensions", "photo": "image"}
MONEY = {"GBP", "USD", "EUR"}
ALIASES.update({"stockcode": "sku", "description": "name", "unitprice": "unit_price"})


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def inventory(root, sources):
    entries = []
    seen = set()
    for source in sources:
        supplier = source["supplier"]
        for item in source["files"]:
            path = (root / item["path"]).resolve()
            if not path.is_file() or not path.is_relative_to(root.resolve()):
                raise ValueError(f"Missing or outside project: {item['path']}")
            if path in seen:
                raise ValueError(f"File listed more than once: {item['path']}")
            seen.add(path)
            entries.append({"supplier": supplier, "path": item["path"], "sha256": sha256(path), "bytes": path.stat().st_size, "format": path.suffix.lower(), "modified_utc": datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(), "access_terms": item.get("access_terms", "unknown"), "reuse_terms": item.get("reuse_terms", "unknown")})
    return entries


def text(value):
    # JSON numbers and spreadsheet cells can be rendered in scientific notation
    # by Python. Preserve their decimal value before applying text input rules.
    if isinstance(value, (float, Decimal)) and "e" in str(value).lower():
        return format(Decimal(str(value)), "f")
    return "" if value is None else str(value).strip()


def decimal(value):
    cleaned = text(value)
    cleaned = re.sub(r"^[\u00a3$\u20ac]\s*", "", cleaned)
    if not re.fullmatch(r"[+-]?(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?|[+-]?\.\d+", cleaned):
        return None
    cleaned = cleaned.replace(",", "")
    try:
        result = Decimal(cleaned)
        return result if result.is_finite() else None
    except InvalidOperation:
        return None


def norm_key(value):
    key = re.sub(r"[^a-z0-9]+", "_", text(value).lower()).strip("_")
    return ALIASES.get(key, key)


def labelled_row(line):
    if not line.startswith("PRODUCT |"):
        return None
    values = {}
    for part in line.split("|")[1:]:
        if "=" in part:
            key, value = part.split("=", 1)
            key = norm_key(key)
            if key in values and key in FIELDS:
                raise ValueError(f"Duplicate labelled product field: {key}")
            values[key] = value.strip()
    return values


def key_value_products(lines, rel, supplier, method, location):
    values, locations = {}, {}
    ambiguous = False
    for line_number, line in enumerate([*lines, ""], 1):
        label, separator, value = line.partition(":")
        field = norm_key(label)
        if separator and field in FIELDS:
            ambiguous |= field in values
            values[field] = value.strip()
            locations[field] = location(line_number)
            continue
        # Only explicit, contiguous product briefs qualify as fallback records.
        if not ambiguous and sum(bool(value) for value in values.values()) >= 2:
            product = record(supplier, rel, values, locations, method)
            if product:
                yield product
        values, locations = {}, {}
        ambiguous = False


def lead_days(value):
    match = re.fullmatch(r"\s*(\d+)(?:\s*[-–]\s*(\d+))?\s*(days?|weeks?)?\s*", value, re.I)
    if not match:
        return None
    start, end = int(match.group(1)), int(match.group(2) or match.group(1))
    if end < start:
        return None
    factor = 7 if (match.group(3) or "").lower().startswith("week") else 1
    return start * factor, end * factor


def match_value(field, value):
    value = text(value).casefold().strip()
    if field == "dimensions":
        value = re.sub(r"\s+", "", value.replace("×", "x"))
    else:
        value = re.sub(r"\s+", " ", value)
    return value


def record(supplier, path, values, locations, method):
    raw = {field: text(values.get(field)) for field in FIELDS}
    currency_aliases = {"£": "GBP", "$": "USD", "€": "EUR"}
    if raw["currency"]:
        raw["currency"] = currency_aliases.get(raw["currency"], raw["currency"].upper())
    evidence = {field: {"file": path, "location": locations.get(field, "unknown"), "method": method} for field in FIELDS if raw[field]}
    issues = []
    if not raw["sku"] and not raw["name"]:
        return None
    if not raw["name"]:
        issues.append("missing product name")
    if not raw["sku"]:
        issues.append("missing SKU")
    if raw["currency"] not in MONEY:
        issues.append("missing or unsupported currency")
    price = decimal(raw["unit_price"])
    if price is None or price < 0:
        issues.append("missing or invalid unit price")
    pack = decimal(raw["pack_size"] or "1")
    moq = decimal(raw["moq"] or "1")
    if pack is None or pack <= 0 or pack != int(pack):
        issues.append("invalid pack size")
    if moq is None or moq <= 0 or moq != int(moq):
        issues.append("invalid MOQ")
    shipping = decimal(raw["delivery_charge"])
    if not raw["delivery_charge"]:
        issues.append("delivery charge unknown")
    elif shipping is None or shipping < 0:
        issues.append("invalid delivery charge")
    lead = lead_days(raw["lead_time_days"])
    if not lead:
        issues.append("lead time unknown or invalid")
    return {"supplier": supplier, "raw": raw, "evidence": evidence, "issues": issues, "normalized": {"unit_price": str(price) if price is not None and price >= 0 else None, "pack_size": int(pack) if pack and pack > 0 and pack == int(pack) else None, "moq": int(moq) if moq and moq > 0 and moq == int(moq) else None, "delivery_charge": str(shipping) if shipping is not None and shipping >= 0 else None, "lead_min_days": lead[0] if lead else None, "lead_max_days": lead[1] if lead else None}}


def header_keys(headers):
    keys = [norm_key(value) for value in headers]
    populated = [key for key in keys if key]
    if len(populated) != len(set(populated)):
        raise ValueError("Duplicate or aliased column headers")
    return keys


def read_csv(path, rel, supplier):
    with open(path, newline="", encoding="utf-8-sig") as stream:
        header_offset = 0
        while True:
            position = stream.tell()
            sample = stream.readline()
            if not sample or sample.strip():
                break
            header_offset += 1
        stream.seek(position)
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        except csv.Error:
            dialect = csv.excel
        # Header samples rarely contain escaped quotes, so the sniffer cannot
        # reliably infer whether quoted product descriptions use doubled quotes.
        reader = csv.reader(stream, dialect, doublequote=True, strict=True)
        headers = next(reader, None)
        if not headers:
            return
        keys = header_keys(headers)
        while True:
            row_number = header_offset + reader.line_num + 1
            row = next(reader, None)
            if row is None:
                break
            if not any(text(cell) for cell in row):
                continue
            if len(row) != len(keys):
                raise ValueError(f"CSV row {row_number} has {len(row)} cells; expected {len(keys)}")
            values = dict(zip(keys, row))
            locations = {key: f"row {row_number}, column {i + 1}" for i, key in enumerate(keys)}
            result = record(supplier, rel, values, locations, "csv cell")
            if result:
                yield result


def read_xlsx(path, rel, supplier):
    from openpyxl import load_workbook
    book = load_workbook(path, read_only=True, data_only=True)
    try:
        for sheet in book:
            # Some exporters leave a stale used-range entry in the sheet XML.
            sheet.reset_dimensions()
            rows = sheet.iter_rows()
            header = next((row for row in rows if any(text(c.value) for c in row)), None)
            if header is None:
                continue
            keys = header_keys(c.value for c in header)
            for cells in rows:
                values = dict(zip(keys, [c.value for c in cells]))
                locations = {
                    key: f"{sheet.title}!{cell.coordinate}"
                    for key, cell in zip(keys, cells) if cell.value is not None
                }
                result = record(supplier, rel, values, locations, "xlsx cell")
                if result:
                    yield result
    finally:
        book.close()


def read_pdf(path, rel, supplier):
    import pymupdf
    with pymupdf.open(path) as doc:
        for page_number, page in enumerate(doc, 1):
            lines = page.get_text().splitlines()
            method = "pdf text"
            if not any(line.strip() for line in lines):
                try:
                    import pytesseract
                    from .ocr import configure
                    configure()
                    from PIL import Image
                    pix = page.get_pixmap(matrix=pymupdf.Matrix(2, 2))
                    image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
                    lines = pytesseract.image_to_string(image).splitlines()
                    method = "pdf page OCR"
                except (ImportError, FileNotFoundError) as exc:
                    raise RuntimeError(f"Page {page_number} has no text; install Tesseract OCR") from exc
            labelled = False
            for line_number, line in enumerate(lines, 1):
                # The starter parser expects a labelled, pipe-delimited product row.
                values = labelled_row(line.strip())
                if values is None:
                    continue
                locations = {key: f"page {page_number}, text line {line_number}" for key in values}
                result = record(supplier, rel, values, locations, method)
                if result:
                    labelled = True
                    yield result
            if method == "pdf text" and not labelled:
                from .layout import pdf_tables
                tables = list(pdf_tables(page, rel, supplier))
                if tables:
                    yield from tables
                else:
                    yield from key_value_products(lines, rel, supplier, "pdf key/value text",
                                                  lambda n: f"page {page_number}, text line {n}")
            elif method == "pdf page OCR" and not labelled:
                yield from key_value_products(lines, rel, supplier, "pdf page OCR",
                                              lambda n: f"page {page_number}, text line {n}")


def read_image(path, rel, supplier):
    try:
        import pytesseract
        from PIL import Image
        from .ocr import configure
        configure()
        with Image.open(path) as image:
            data = pytesseract.image_to_data(image.convert("RGB"), output_type=pytesseract.Output.DICT)
        lines = defaultdict(list)
        for i, word in enumerate(data["text"]):
            if word.strip():
                lines[(data["page_num"][i], data["block_num"][i], data["par_num"][i], data["line_num"][i])].append(word)
        # Prefer explicit rows, then accept contiguous key/value briefs.
        labelled = False
        for line_number, words in enumerate(lines.values(), 1):
            line = " ".join(words)
            values = labelled_row(line)
            if values is not None:
                result = record(supplier, rel, values, {k: f"OCR line {line_number}" for k in values}, "tesseract OCR")
                if result:
                    labelled = True
                    yield result
        if not labelled:
            # Paragraph boundaries keep adjacent product briefs separate.
            groups = []
            for number, (key, words) in enumerate(lines.items(), 1):
                paragraph = key[:3]
                if not groups or groups[-1][0] != paragraph:
                    groups.append((paragraph, []))
                groups[-1][1].append((number, " ".join(words)))
            for _, group in groups:
                yield from key_value_products([line for _, line in group], rel, supplier,
                                              "tesseract OCR", lambda n: f"OCR line {group[n-1][0]}")
    except (ImportError, FileNotFoundError) as exc:
        raise RuntimeError(f"OCR unavailable for {rel}: install pytesseract and the Tesseract executable") from exc


def verify_image(product, root):
    issue = "image reference missing or outside project"
    product.pop("image_sha256", None)
    if issue in product["issues"]:
        product["issues"].remove(issue)
    reference = product["raw"]["image"]
    if reference:
        path = (root / reference).resolve()
        if path.is_relative_to(root.resolve()) and path.is_file():
            product["image_sha256"] = sha256(path)
        else:
            product["issues"].append(issue)


def ingest(root, sources):
    products, errors = [], []
    readers = {".csv": read_csv, ".xlsx": read_xlsx, ".pdf": read_pdf, ".png": read_image, ".jpg": read_image, ".jpeg": read_image}
    for source in sources:
        for item in source["files"]:
            rel = item["path"]
            path = root / rel
            reader = readers.get(path.suffix.lower())
            if not reader:
                errors.append(f"Unsupported file: {rel}")
                continue
            try:
                start_count = len(products)
                path = path.resolve()
                if not path.is_relative_to(root.resolve()):
                    raise ValueError("Source is outside project")
                source_hash = sha256(path)
                for product in reader(path, rel, source["supplier"]):
                    verify_image(product, root)
                    products.append(product)
                    from .review import product_id
                    product["id"] = product_id(product, source_hash)
                if len(products) == start_count:
                    errors.append(f"{rel}: no supported product rows found; manual review required")
            except Exception as exc:
                del products[start_count:]
                errors.append(f"{rel}: {exc}")
    return products, errors


def compare(products, quantity, target_currency, rates, tax_rate):
    from .matching import specification_key
    if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity <= 0:
        raise ValueError("Quantity must be a positive integer")
    tax = decimal(tax_rate)
    if tax is None or not 0 <= tax <= 1:
        raise ValueError("Invalid tax rate")
    if target_currency not in MONEY:
        raise ValueError("Unsupported target currency")
    normalized_rates = {currency: decimal(rate) for currency, rate in rates.items()}
    if any(rate is None or rate <= 0 for rate in normalized_rates.values()):
        raise ValueError("Exchange rates must be finite and positive")
    if normalized_rates.get(target_currency) != Decimal(1):
        raise ValueError("Target currency needs a rate of 1")
    groups = defaultdict(list)
    for index, product in enumerate(products):
        raw = product["raw"]
        # Exact specifications are the baseline. Images never establish equivalence.
        key = specification_key(raw)
        if key is None:
            key = (None, index)
        groups[key].append(product)
    rows = []
    group_index = 0
    for key, members in groups.items():
        has_supplier_alternative = len({product["supplier"] for product in members}) > 1
        if has_supplier_alternative:
            group_index += 1
        for product in members:
            if not has_supplier_alternative:
                group_index += 1
            raw, norm = product["raw"], product["normalized"]
            issues = product["issues"].copy()
            if key[0] is None:
                issues.append("insufficient specs for matching")
            price = Decimal(norm["unit_price"]) if norm["unit_price"] else None
            pack, moq = norm["pack_size"], norm["moq"]
            ordered = max(quantity, moq) if moq is not None else None
            packs = (ordered + pack - 1) // pack if pack and ordered is not None else None
            units = packs * pack if packs else None
            subtotal = price * packs if price is not None and packs else None
            rate = normalized_rates.get(raw["currency"]) if raw["currency"] in MONEY else None
            shipping = Decimal(norm["delivery_charge"]) if norm["delivery_charge"] else None
            total = (subtotal + shipping) * (1 + tax) * rate if subtotal is not None and shipping is not None and rate is not None else None
            if raw["delivery_condition"].strip().casefold() not in {"", "per order"}:
                issues.append("delivery condition unresolved")
                total = None
            if rate is None:
                issues.append("exchange rate missing")
            rows.append({"product_id": product.get("id", ""), "group": group_index, "match_reason": "exact category, material, finish, dimensions, variant and pack size" if has_supplier_alternative else "no verified comparable option", "confidence": "candidate" if has_supplier_alternative else "review", "supplier": product["supplier"], **raw, "image_sha256": product.get("image_sha256", ""), "quantity_requested": quantity, "price_per_unit_source_currency": str(price / pack) if price is not None and pack else "", "units_ordered": units, "subtotal_source_currency": str(subtotal) if subtotal is not None else "", "delivered_total_target_currency": str(total.quantize(Decimal("0.01"))) if total is not None else "", "target_currency": target_currency, "lead_min_days": norm["lead_min_days"], "lead_max_days": norm["lead_max_days"], "review_status": "needs review" if issues else "ready", "issues": "; ".join(issues), "evidence": json.dumps(product["evidence"], ensure_ascii=False)})
    return rows


REPORT_FILES = (
    "manifest.json", "assumptions.json", "ingestion_errors.json", "comparison.csv",
    "review_queue.csv", "comparison.xlsx", "summary.md", "products.json",
)

COMPARISON_COLUMNS = [
    "product_id", "group", "match_reason", "confidence", "supplier", *FIELDS,
    "image_sha256", "quantity_requested", "price_per_unit_source_currency",
    "units_ordered", "subtotal_source_currency", "delivered_total_target_currency",
    "target_currency", "lead_min_days", "lead_max_days", "review_status", "issues",
    "evidence",
]


INVALID_XML_CHARACTERS = re.compile(r"[^\x09\x0a\x0d\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]")


def write_report(out, rows, inventory_rows, errors, assumptions):
    out.mkdir(parents=True, exist_ok=True)
    (out / "manifest.json").write_text(json.dumps(inventory_rows, indent=2), encoding="utf-8")
    (out / "assumptions.json").write_text(json.dumps(assumptions, indent=2), encoding="utf-8")
    (out / "ingestion_errors.json").write_text(json.dumps(errors, indent=2), encoding="utf-8")
    with open(out / "comparison.csv", "w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=COMPARISON_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    review = [row for row in rows if row["review_status"] == "needs review"]
    with open(out / "review_queue.csv", "w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=["product_id", "supplier", "sku", "name", "issues", "evidence"])
        writer.writeheader()
        writer.writerows({key: row[key] for key in writer.fieldnames} for row in review)
    from openpyxl import Workbook
    book = Workbook()
    sheet = book.active
    sheet.title = "Comparison"
    sheet.append(COMPARISON_COLUMNS)
    for row in rows:
        values = [row.get(column) for column in COMPARISON_COLUMNS]
        sheet.append([
            INVALID_XML_CHARACTERS.sub("\uFFFD", value) if isinstance(value, str) else value
            for value in values
        ])
        for cell in sheet[sheet.max_row]:
            if isinstance(cell.value, str):
                cell.data_type = "s"
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    book.save(out / "comparison.xlsx")
    complete = sum(bool(row["delivered_total_target_currency"]) for row in rows)
    flagged = sum(bool(row["issues"]) for row in rows)
    summary = f"# Comparison summary\n\n{len(rows)} purchase options from {len(set(r['supplier'] for r in rows))} suppliers. {complete} have a calculable delivered total; {flagged} need review.\n\n"
    summary += "Groups use exact category, material, finish, dimensions, variant and pack size. A group is a comparison suggestion, not a claim that products are identical. Evidence for each populated field is in the CSV and Excel `evidence` column.\n\n"
    by_group = defaultdict(list)
    for row in rows:
        by_group[row["group"]].append(row)
    summary += "## Lowest complete totals by group\n\n"
    for group, members in by_group.items():
        complete_members = [r for r in members if r["delivered_total_target_currency"]]
        if not complete_members:
            continue
        best = min(complete_members, key=lambda r: Decimal(r["delivered_total_target_currency"]))
        summary += f"- Group {group}: {best['supplier']} {best['sku'] or best['name']} — {best['delivered_total_target_currency']} {best['target_currency']} for {best['units_ordered']} units. {len(members) - len(complete_members)} option(s) have unknown totals.\n"
    summary += "\nThese are lowest known totals under the stated assumptions. Unknown totals could be lower.\n\n"
    summary += "## Review queue\n\n" + ("\n".join(f"- {r['supplier']} {r['sku'] or r['name']}: {r['issues']}" for r in rows if r["issues"]) or "No flagged rows.") + "\n"
    if errors:
        summary += "\n## Files needing attention\n\n" + "\n".join(f"- {e}" for e in errors) + "\n"
    (out / "summary.md").write_text(summary, encoding="utf-8")
