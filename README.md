# Supplier Catalog Intelligence

[![Tests](https://github.com/alifarzadjamali/supplier-catalog-intelligence/actions/workflows/tests.yml/badge.svg)](https://github.com/alifarzadjamali/supplier-catalog-intelligence/actions/workflows/tests.yml)

I wanted to compare products from different suppliers and still be able to find the cell or PDF page behind a price. The demo puts 36 chairs from three invented suppliers into one comparison. If shipping is missing, the delivered total stays blank.

Scanned product cards were harder. I tried Table Transformer for layout and CLIP for retrieval. The layout model didn't help on those cards, and CLIP did no better than the pixel baseline in this test. The [benchmark results](benchmarks/RESULTS.md) explain why neither model is in the matching workflow.

```mermaid
flowchart LR
    A[CSV and Excel] --> D[Extract products]
    B[Digital PDFs] --> D
    C[Scans with OCR] --> D
    D --> E[Keep file, page, row or cell evidence]
    E --> F[Normalize prices, packs and lead times]
    F --> G[Group comparable options]
    G --> H[Calculate delivered totals]
    H --> I[Comparison and review queue]
```

## What it shows

- **Extraction with evidence:** every value from CSV, Excel, PDF or OCR keeps its file and cell, row or page.
- **Comparison that refuses to guess:** offers are grouped only when the specifications agree, and a missing delivery fee leaves the total unknown.
- **Human review:** a review queue, an audited correction file and a diff between catalogue runs.
- **Measured model choices:** OCR preprocessing, Table Transformer and CLIP were benchmarked on real documents, and the ones that did not help stay off ([results](benchmarks/RESULTS.md)).

### What the team sees

| Option | Unit price | Shipping | Delivered total for 4 | Review |
| --- | ---: | ---: | ---: | --- |
| Supplier A · A-00 | £90 | £15 | **£375** | Ready |
| Supplier B · B-00 | £94 | £15 | £391 | Ready |
| Supplier C · C-00 | £98 | Unknown | **Unknown** | Check delivery fee |

These are invented demo rows. The report links each input value back to its source location. It never treats a missing delivery fee as free shipping.

## Try it

```powershell
python -m pip install -e .
python scripts/make_demo.py
catalog-intel demo/config.json -o demo/output
```

The invented demo has 36 chairs from three suppliers. Open `demo/output/comparison.xlsx` or `comparison.csv`, then check `summary.md`, `review_queue.csv`, `manifest.json`, `assumptions.json`, and `ingestion_errors.json`. Missing shipping stays unknown, so those rows have no delivered total. Every populated input field has a file and cell, row, or page reference in the `evidence` column.

## Use your own files

Copy `demo/config.json` as a template. Paths are relative to the config file. Set each supplier and file's access and reuse terms. Put your quantity, target currency, conversion rates, rate date, and tax assumption in `comparison`. Rates mean one unit of source currency in target currency. Record real rates and dates yourself; the app does not fetch live rates. Private quotes should stay outside this repository.

CSV and XLSX files should have a header row. Useful columns are `sku`, `name`, `category`, `material`, `finish`, `dimensions`, `variant`, `pack_size`, `currency`, `unit_price`, `moq`, `availability`, `delivery_charge`, `delivery_condition`, `lead_time_days`, and `image`. Price is per pack; `pack_size` is units per pack. Shipping is per order. Delivery charge `0` means explicitly free; blank means unknown. Lead time is days or a range such as `5-8`.

Digital PDFs support ruled tables with recognizable SKU/name headers. The original labelled-row format also remains supported:

```text
PRODUCT | sku=ABC-1 | name=Oak chair | category=dining chair | material=oak | finish=natural | dimensions=48x52x78 cm | variant=standard | pack_size=1 | currency=GBP | unit_price=120 | moq=1 | delivery_charge=20 | lead_time_days=5-8
```

For image OCR, install `pip install -e ".[ocr]"` and Tesseract. Run `python -m catalog_intel.ocr` to check discovery; set `TESSERACT_CMD` for a custom executable. Windows installer registry locations are supported. OCR uses unfiltered images by default following the measured preprocessing experiment. OCR product ingestion supports labelled rows and explicit key/value briefs. Files without supported product rows are explicitly reported in `ingestion_errors.json`.

Matching requires populated category, material, finish, dimensions, variant, and valid pack size. Missing facts never establish equivalence. Unknown shipping and unresolved delivery conditions leave totals unknown; `per order` is recognized as unconditional. Image similarity cannot bypass specification checks.

A small real-document benchmark and optional Table Transformer/CLIP experiments are now available. Neither model is enabled in the production workflow. See [measured results and limitations](benchmarks/RESULTS.md).

## Scope

The question behind the project: an interior design team gets product data from several suppliers as Excel sheets, CSV files, PDF catalogues and scanned pages. Can the useful facts be pulled out of all of them into a comparison the team can trust?

The workflow covers one small product category (chairs in the demo) and a few suppliers. It extracts SKU, name, category, material, finish, dimensions, variant, pack size, currency, unit price, MOQ, availability, delivery charge, delivery condition and lead time. Raw values stay beside normalized values, and every value points back to a file and a cell, row or page. Missing or uncertain information stays visible for a person to check; a quote with no shipping information is incomplete, not free shipping.

Computer vision is used only where a measured step needs it: Tesseract OCR for scans, a connected-ink layout baseline for product cards, and optional Table Transformer and CLIP experiments. Models are chosen from error analysis, and none is switched on in the production path until it shows a measured benefit.

## Limitations

- The real-document benchmark is small: one development catalogue and two held-out documents, with eight labelled products. Labels have not been independently verified.
- Key/value specification briefs and ordinary scanned product cards are not yet extracted into products. The held-out digital brief yields zero products and is reported in `ingestion_errors.json`.
- Table Transformer did not help on the scanned product cards, and CLIP did no better than a pixel baseline on the retrieval test, so neither is used for production matches.
- There are no held-out physical scans, independent product photo pairs or positive cross-supplier equivalence labels, so held-out image-link and match metrics are not reported.
- Exchange rates and tax assumptions are entered by hand; the app does not fetch live rates.
- Broader claims need more permission-cleared supplier catalogues with human-verified labels, evaluated without tuning on the test split.

## Checks

```powershell
python -m pip install -e .[test]
python -m pytest
```

This independent portfolio project is not affiliated with the procurement and interior design briefs that inspired it. The code is under the [MIT License](LICENSE). External source terms remain with their owners.

## Correct a product

Every extraction writes `products.json`, and review rows include a stable `product_id` tied to the source file hash and original evidence. Create a correction using the ID from `review_queue.csv`:

```powershell
python -m catalog_intel.review_cli demo/output/products.json --id YOUR_PRODUCT_ID --field delivery_charge --value 15 --reviewer "Your name" --reason "Confirmed against supplier quote" -o private/corrections.json
catalog-intel demo/config.json -o private/reviewed-output --corrections private/corrections.json
```

The first command writes a correction file; the second applies it and recalculates the comparison. Original values and evidence remain in `products.json`, alongside an audit containing the reviewer, reason, timestamp, and old/new values. Corrections reject stale old values or changed source IDs. To append edits, you can use the original or revised `products.json` with the same correction file. The review command checks the applied history in a revised export before appending an edit.

## Reproduce the research runs

```powershell
python -m pip install -e ".[test,ocr,models]"
python scripts/fetch_benchmark.py
python -m catalog_intel.ocr
python scripts/evaluate_ocr.py
python scripts/evaluate_layout.py
python scripts/prepare_images.py
python scripts/evaluate_images.py
python scripts/evaluate_benchmark.py --models
python -m pytest -q
```

Downloads and derived crops stay in ignored `private/benchmark/`. Model weights use the Hugging Face cache. Source hashes and model revisions make changes detectable. Network access is needed on the first run; ordinary unit tests need neither downloads nor models nor Tesseract. For OCR ablations, pass `--mode contrast`, `--mode denoise`, or `--mode deskew` with a distinct `--output` to `evaluate_ocr.py`.

## Compare catalogue runs

Keep the output directories from two completed runs and compare their product snapshots:

```powershell
catalog-diff old-output/products.json new-output/products.json -o changes.json
catalog-diff old-output/products.json new-output/products.json --format text
```

Products are paired by exact supplier and SKU. Duplicate keys stop the comparison; missing keys are reported separately for review. Changes include old and new field values, evidence and product IDs. A price difference is calculated only when the currency and valid pack size agree. The command rejects a run with a nonempty sibling `ingestion_errors.json`; if that file is absent, check extraction completeness yourself. Supplier or SKU changes appear as a removal and an addition. Use `--fail-on-change` to return exit code 1 when differences or unkeyed products require review.
