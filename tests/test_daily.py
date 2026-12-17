import pytest
from decimal import Decimal
from catalog_intel.core import decimal

@pytest.mark.parametrize("value", ["1,2", "12,50", "1,,000", "1$2", "\u00a3\u00a312"])
def test_malformed_money_is_unknown(value):
    assert decimal(value) is None

@pytest.mark.parametrize("value", ["\u00a31,234.50", "$1,234.50", "1234.50"])
def test_grouped_money(value):
    assert decimal(value) == Decimal("1234.50")

from catalog_intel.core import compare, record

def item(**changes):
    raw = dict(sku="A", name="Chair", pack_size="1", moq="1", unit_price="10", currency="GBP", delivery_charge="0", lead_time_days="1")
    return record("Supplier", "a.csv", {**raw, **changes}, {}, "test")

def test_validated_numeric_values_are_used_in_calculation():
    row = compare([item(currency="USD")], 1, "GBP", {"GBP": 1, "USD": "1,000"}, "0")
    assert row[0]["delivered_total_target_currency"] == "10000.00"


def test_workbook_ignores_stale_sheet_dimensions(tmp_path):
    from zipfile import ZipFile
    from openpyxl import Workbook

    original = tmp_path / "original.xlsx"
    path = tmp_path / "catalog.xlsx"
    book = Workbook()
    book.active.append(["sku", "name"])
    book.active.append(["A", "Chair"])
    book.save(original)
    book.close()
    with ZipFile(original) as source, ZipFile(path, "w") as target:
        for name in source.namelist():
            data = source.read(name)
            if name == "xl/worksheets/sheet1.xml":
                data = data.replace(b'<dimension ref="A1:B2"', b'<dimension ref="A1"')
            target.writestr(name, data)
    product, = read_xlsx(path, path.name, "Supplier")
    assert product["evidence"]["name"]["location"] == "Sheet!B2"


def test_workbook_numeric_price_keeps_small_decimal_value(tmp_path):
    from openpyxl import Workbook
    from catalog_intel.core import read_xlsx

    path = tmp_path / "prices.xlsx"
    book = Workbook()
    book.active.append(["sku", "unit_price"])
    book.active.append(["A", 0.000001])
    book.save(path)
    book.close()
    product, = read_xlsx(path, path.name, "Supplier")
    assert product["normalized"]["unit_price"] == "0.000001"
    assert decimal(0.000001) == Decimal("0.000001")

from catalog_intel.matching import specification_key

@pytest.mark.parametrize("field", ["category", "material", "finish", "dimensions", "variant", "pack_size"])
def test_null_specification_is_missing(field):
    raw = dict(category="chair", material="oak", finish="plain", dimensions="1x2", variant="a", pack_size="1")
    raw[field] = None
    assert specification_key(raw) is None

def test_numeric_dimensions_can_be_matched():
    raw = dict(category="chair", material="oak", finish="plain", dimensions=120, variant="a", pack_size=1)
    assert specification_key(raw) == specification_key({**raw, "dimensions": "120", "pack_size": "1"})


def test_match_candidates_require_distinct_suppliers():
    product = item(category="chair", material="oak", finish="plain", dimensions="1x2", variant="a")
    other = item(sku="B", category="chair", material="oak", finish="plain", dimensions="1x2", variant="a")
    rows = compare([product, other], 1, "GBP", {"GBP": 1}, 0)
    assert len({row["group"] for row in rows}) == 2
    assert {row["confidence"] for row in rows} == {"review"}
    rows = compare([product, dict(other, supplier="Other")], 1, "GBP", {"GBP": 1}, 0)
    assert len({row["group"] for row in rows}) == 1
    assert {row["confidence"] for row in rows} == {"candidate"}

from catalog_intel.core import read_csv, read_xlsx

@pytest.mark.parametrize("extension", ["csv", "xlsx"])
def test_duplicate_alias_headers_rejected(tmp_path, extension):
    path = tmp_path / ("input." + extension)
    if extension == "csv":
        path.write_text("sku,price,unit_price\nA,10,20\n")
        reader = read_csv
    else:
        from openpyxl import Workbook
        book = Workbook()
        book.active.append(["sku", "price", "unit_price"])
        book.active.append(["A", 10, 20])
        book.save(path)
        reader = read_xlsx
    with pytest.raises(ValueError, match="headers"):
        list(reader(path, path.name, "A"))

@pytest.mark.parametrize("row", ["A,Chair,extra", "A"])
def test_csv_wrong_width_is_not_silently_truncated(tmp_path, row):
    path = tmp_path / "input.csv"
    path.write_text("sku,name\n" + row + "\n")
    with pytest.raises(ValueError, match="CSV row 2"):
        list(read_csv(path, path.name, "A"))


def test_csv_skips_blank_preamble_and_keeps_physical_evidence(tmp_path):
    path = tmp_path / "products.csv"
    path.write_bytes(b"\r\n  \r\nsku;name\r\nA;Chair\r\n")
    product, = read_csv(path, path.name, "Supplier")
    assert product["evidence"]["name"]["location"] == "row 4, column 2"


def test_csv_escaped_quotes_with_unquoted_header(tmp_path):
    path = tmp_path / "products.csv"
    path.write_text('sku;name\nA;"Chair ""Luna""; natural oak"\n', encoding="utf-8")
    product, = read_csv(path, path.name, "Supplier")
    assert product["raw"]["name"] == 'Chair "Luna"; natural oak'


def test_pdf_extracts_explicit_key_value_briefs(tmp_path):
    import pymupdf
    from catalog_intel.core import read_pdf

    path = tmp_path / "brief.pdf"
    with pymupdf.open() as document:
        page = document.new_page()
        page.insert_text((50, 50), "Supplier brief\nProduct: Luna\nSKU: A\nPrice: 12.50\nNotes\nSKU: B\nPrice: 4")
        document.save(path)
    first, second = read_pdf(path, path.name, "Supplier")
    assert first["raw"]["name"] == "Luna"
    assert first["normalized"]["unit_price"] == "12.50"
    assert first["evidence"]["unit_price"]["location"] == "page 1, text line 4"
    assert second["raw"]["sku"] == "B"

from catalog_intel.core import ingest

def test_ingest_rejects_outside_source(tmp_path):
    outside = tmp_path / "outside.csv"
    outside.write_text("sku,name\nA,Chair\n")
    root = tmp_path / "project"
    root.mkdir()
    products, errors = ingest(root, [dict(supplier="A", files=[dict(path="../outside.csv")])])
    assert products == []
    assert "outside project" in errors[0]

def test_failed_file_does_not_leave_partial_products(tmp_path):
    (tmp_path / "bad.csv").write_text("sku,name\nA,Chair\nB,Chair,extra\n")
    (tmp_path / "good.csv").write_text("sku,name\nC,Table\n")
    products, errors = ingest(tmp_path, [dict(supplier="A", files=[dict(path="good.csv"), dict(path="bad.csv")])])
    assert [p["raw"]["sku"] for p in products] == ["C"]
    assert len(errors) == 1

from catalog_intel.core import write_report

def test_excel_export_handles_xml_invalid_characters(tmp_path):
    from openpyxl import load_workbook

    rows = compare([item(name="Chair\x00Oak")], 1, "GBP", {"GBP": 1}, 0)
    write_report(tmp_path, rows, [], [], {})
    with (tmp_path / "comparison.csv").open(encoding="utf-8-sig") as report:
        assert "Chair\x00Oak" in report.read()
    book = load_workbook(tmp_path / "comparison.xlsx")
    try:
        assert "Chair\uFFFDOak" in [cell.value for cell in book.active[2]]
    finally:
        book.close()


def test_excel_supplier_text_is_not_a_formula(tmp_path):
    from openpyxl import load_workbook
    rows = compare([item(name="=1+1", sku="#N/A")], 1, "GBP", {"GBP": 1}, 0)
    write_report(tmp_path, rows, [], [], {})
    book = load_workbook(tmp_path / "comparison.xlsx")
    try:
        cells = {cell.value: cell.data_type for cell in book.active[2]}
        assert cells["=1+1"] == "s"
        assert cells["#N/A"] == "s"
    finally:
        book.close()

from catalog_intel.review import apply_corrections

@pytest.mark.parametrize("field", ["name", "image"])
def test_corrections_invalidate_only_changed_image(field):
    product = item(image="photo.png")
    product.update(id="p1", image_sha256="verified")
    correction = dict(product_id="p1", field=field, old=product["raw"][field], new="replacement", reviewer="Alice", reason="Verified", timestamp="2026-11-28T12:00:00+00:00")
    result = apply_corrections([product], [correction])[0]
    assert (result.get("image_sha256") == "verified") == (field != "image")
    assert product["image_sha256"] == "verified"

def test_unrelated_correction_preserves_missing_image_warning():
    product = item(image="missing.png")
    product.update(id="p1")
    product["issues"].append("image reference missing or outside project")
    correction = dict(product_id="p1", field="name", old="Chair", new="Table", reviewer="Alice", reason="Verified", timestamp="2026-11-28T12:00:00+00:00")
    assert "image reference missing or outside project" in apply_corrections([product], [correction])[0]["issues"]

from catalog_intel.metrics import iou, regions

@pytest.mark.parametrize("box", [[2, 0, 1, 1], [0, 0, 0, 1], [0, 0, float("nan"), 1], [0, 1, 2]])
def test_invalid_region_geometry_rejected_even_without_predictions(box):
    with pytest.raises(ValueError):
        regions([box], [])
    with pytest.raises(ValueError):
        iou(box, [0, 0, 1, 1])

@pytest.mark.parametrize("threshold", [0, -1, 1.1, float("nan"), float("inf")])
def test_invalid_region_threshold_rejected(threshold):
    with pytest.raises(ValueError, match="threshold"):
        regions([], [], threshold)

def test_regions_can_reassign_a_prediction_to_find_two_matches():
    expected = [[0, 0, 10, 10], [4, 0, 14, 10]]
    predicted = [[0, 0, 10, 10], [-3, 0, 7, 10]]
    assert regions(expected, predicted, threshold=0.4)["tp"] == 2


def test_disjoint_regions_do_not_match():
    result = regions([[0, 0, 1, 1]], [[2, 2, 3, 3]])
    assert result["tp"] == 0 and result["fp"] == result["fn"] == 1


def test_scanned_pdf_extracts_key_value_briefs(tmp_path, monkeypatch):
    import sys
    from types import SimpleNamespace
    import pymupdf
    from catalog_intel import ocr
    from catalog_intel.core import read_pdf

    path = tmp_path / "scan.pdf"
    with pymupdf.open() as document:
        document.new_page()
        document.save(path)
    monkeypatch.setattr(ocr, "configure", lambda: None)
    monkeypatch.setitem(sys.modules, "pytesseract", SimpleNamespace(
        image_to_string=lambda image: "SKU: A\nProduct: Chair\nPrice: 12"
    ))
    product, = read_pdf(path, path.name, "Supplier")
    assert product["raw"]["name"] == "Chair"
    assert product["evidence"]["name"]["method"] == "pdf page OCR"
    assert product["evidence"]["name"]["location"] == "page 1, text line 2"


def test_image_ocr_extracts_key_value_briefs(tmp_path, monkeypatch):
    import sys
    from types import SimpleNamespace
    from PIL import Image
    from catalog_intel import ocr
    from catalog_intel.core import read_image

    path = tmp_path / "scan.png"
    Image.new("RGB", (10, 10), "white").save(path)
    data = {"text": ["SKU:", "A", "Product:", "Chair"],
            "page_num": [1] * 4, "block_num": [1] * 4,
            "par_num": [1] * 4, "line_num": [1, 1, 2, 2]}
    monkeypatch.setattr(ocr, "configure", lambda: None)
    monkeypatch.setitem(sys.modules, "pytesseract", SimpleNamespace(
        Output=SimpleNamespace(DICT="dict"), image_to_data=lambda *a, **k: data
    ))
    product, = read_image(path, path.name, "Supplier")
    assert product["raw"]["name"] == "Chair"
    assert product["evidence"]["name"]["location"] == "OCR line 2"
    assert product["evidence"]["name"]["method"] == "tesseract OCR"


def test_image_ocr_keeps_adjacent_paragraphs_separate(tmp_path, monkeypatch):
    import sys
    from types import SimpleNamespace
    from PIL import Image
    from catalog_intel import ocr
    from catalog_intel.core import read_image

    path = tmp_path / "scan.png"
    Image.new("RGB", (10, 10), "white").save(path)
    data = {"text": ["SKU:", "A", "Product:", "Chair", "SKU:", "B", "Product:", "Table"],
            "page_num": [1] * 8, "block_num": [1] * 8,
            "par_num": [1] * 4 + [2] * 4, "line_num": [1, 1, 2, 2] * 2}
    monkeypatch.setattr(ocr, "configure", lambda: None)
    monkeypatch.setitem(sys.modules, "pytesseract", SimpleNamespace(
        Output=SimpleNamespace(DICT="dict"), image_to_data=lambda *a, **k: data
    ))
    products = list(read_image(path, path.name, "Supplier"))
    assert [product["raw"]["sku"] for product in products] == ["A", "B"]
    assert products[1]["evidence"]["name"]["location"] == "OCR line 4"


def test_workbook_skips_blank_rows_before_header(tmp_path):
    from openpyxl import Workbook

    path = tmp_path / "products.xlsx"
    book = Workbook()
    book.active.append([None, None])
    book.active.append(["sku", "name"])
    book.active.append(["A", "Chair"])
    book.save(path)
    book.close()
    product, = read_xlsx(path, path.name, "Supplier")
    assert product["raw"]["name"] == "Chair"
    assert product["evidence"]["name"]["location"] == "Sheet!B3"
