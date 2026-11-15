# Evaluation protocol

Real source documents are downloaded to ignored `private/benchmark/`. Only source
metadata, manually transcribed labels, and aggregate measurements belong in Git.
Labels describe observed facts; absent prices, shipping and specifications remain
unknown. Historical prices are never treated as current offers.

Split by source document (including all renders/crops of it), not by random row.
Development selects preprocessing/model thresholds. Held-out results are reported
once, separately, without using them to select defaults. Small samples are smoke
benchmarks, not evidence of general supplier-catalog accuracy.

Each document has an ID, family, split, local path, source URL, access/reuse terms,
SHA-256, products with field values and evidence, optional regions and transcripts.
Region coordinates are `[x0,y0,x1,y1]` in page pixels at the recorded render scale.
Image links identify product IDs and page regions. Comparison labels distinguish
compatible, incompatible and insufficient evidence.

Planned 16 changes: schema; source acquisition; manual labels; OCR setup; OCR
metrics; preprocessing experiment; layout baseline; learned layout experiment;
page image links; embedding experiment; conservative matching; correction audit;
review CLI; held-out evaluation; regression checks; documentation and results.
