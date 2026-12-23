# Research results — 15 November 2026

This is a small smoke benchmark, not a production accuracy estimate. Three real
source documents contain eight labelled product records. Labels were transcribed
with software assistance from source cells and rendered pages; they have not been
independently verified. No source documents or image crops
are committed. The held-out run was repeated on 23 December 2026 with newer
package versions and gave the same results (`held-out-results.json`).

| Measurement | Observed result | Scope |
| --- | --- | --- |
| Raw Tesseract OCR | 14/77 token errors (18.2%); 17/21 field strings visible | Four manually cropped chair captions, development |
| Contrast / denoise / deskew | 19.5% / 77.9% / 31.2% token error | Same captions; all worse than raw |
| Connected-ink layout | 3 true positives, 0 false positives, 1 miss; F1 0.857 | Four product-card regions on one scan page |
| Table Transformer layout | 0 true positives, 1 false positive, 4 misses | Same product cards; inappropriate domain |
| Image linking | 4/4 correct | Conditional on manually supplied image/caption boxes |
| Pixels vs CLIP retrieval | Both 4/4 at rank 1 | Half-resolution, reduced-contrast queries of the same four crops |
| Held-out spreadsheet extraction | 9/9 fields and cell references; 3/3 products | First three selected UCI rows only |
| Held-out digital brief extraction | 0/2 fields; 0/1 products | Key/value specification page unsupported by product parser |
| Held-out layout | Table Transformer 1/1 region; connected-ink baseline 0/1 | One borderless specification table; localization only |
| Held-out OCR | 5/8 token errors (62.5%) | One rendered digital caption; not a physical scan |
| Specification gate | 2/2 insufficient-evidence decisions | Development negative pairs only |
| Arithmetic control | 6 units, 372.00 GBP | Synthetic pack/MOQ/shipping/tax control |

Token error uses case-folded, Unicode-normalized words **and punctuation**.
Character error also counts whitespace differences. OCR field visibility uses
substring recall and must not be confused with correct structured extraction.
Layout matches boxes one-to-one at IoU >= 0.5. Model detection confidence is 0.5.
The digital brief's measured layout improvement does not establish correct
product extraction: its table still produced no product records.

Raw OCR remains the default. Table Transformer and CLIP remain optional research
scripts, with pinned revisions, and are not used to suggest production matches.
Neither demonstrated an overall improvement that justifies deployment here.
Only known, compatible specifications permit comparison candidates. All three
held-out spreadsheet products have unresolved delivery and unknown totals.

## Sources and reuse

- [UCI Online Retail](https://archive.ics.uci.edu/dataset/352/online+retail),
  Daqing Chen (2015), DOI 10.24432/C5BW33, CC BY 4.0. Real historical transactions,
  not current supplier offers. Customer data is not included in labels/reports.
- [Bank, office and library chairs](https://archive.org/details/bankofficelibrar00heyw),
  Heywood-Wakefield Company, approximately 1910, scanned by Winterthur Museum
  Library. Public download; the item does not provide an explicit scan licence.
  Historical publication age is not represented as a blanket reuse licence.
  Original scans and derived product images remain local research inputs.
- [Raspberry Pi Pico product brief](https://datasheets.raspberrypi.com/pico/pico-product-brief.pdf),
  Raspberry Pi Trading Ltd, January 2021. The publisher's
  [licensing page](https://www.raspberrypi.com/licensing/) describes most PDF
  product documentation as CC BY-ND 4.0 and notes exceptions. No original or
  transformed PDF/image assets are redistributed here.

Metadata and hashes are in `labels.json`; the acquisition script records a local
source manifest. Model provenance:
[Table Transformer](https://huggingface.co/microsoft/table-transformer-detection)
and [CLIP ViT-B/32](https://huggingface.co/openai/clip-vit-base-patch32).

## Reproducible artifacts

`ocr-raw.json`, `ocr-ablation.json`, `layout-results.json`, `image-links.json`,
`image-retrieval.json`, and `held-out-results.json` contain counts, parameters,
predictions/rankings, environment versions and limitations. See the README for
commands. The offline regression tests exercise arithmetic, missing-spec
gates, ordinary PDF table extraction, correction conflicts/evidence retention,
empty-report replacement, metric accounting and label split validation.

## Remaining evidence gaps

The source-document split has one development catalogue and two held-out
documents. There are no held-out physical scans, independent-view product image
pairs, or positive cross-supplier equivalence labels. Held-out image-link/match
metrics are explicitly null. A larger permission-cleared catalogue set with
human-verified labels is needed before drawing broader conclusions. No current
prices, learned-model reliability, or fully automatic catalogue understanding is
claimed.
