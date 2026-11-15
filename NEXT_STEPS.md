# Supplier catalog intelligence handoff

## Completed in the authorized 16-commit batch

- Added three real-document source records, eight manually transcribed product
  labels, cell/page/image evidence, source hashes and document-family splits.
  Source files and crops stay in ignored `private/benchmark/`.
- Located and verified Tesseract 5.5.3, installed OCR/test extras, and measured
  raw OCR, contrast, denoising and deskew. Raw won the development experiment.
- Added ordinary PDF table extraction, page geometry, and an explicit error
  when ingestion finds no supported product rows.
- Ran Table Transformer on scanned product cards and a held-out specification
  table. It remains experimental; region detection is not field extraction.
- Added source-linked image crops and geometry-based link suggestions; ran CLIP
  against a pixel baseline. Both passed the tiny transformed-crop retrieval test,
  so there is no demonstrated reason to enable CLIP in production.
- Required complete material/dimension/variant/pack specifications for candidate
  groups; unresolved delivery conditions prevent a delivered total.
- Added CLI corrections with original evidence, reviewer/reason/time audit,
  stale-value conflict checks and recalculated output.
- Published separate development and held-out metrics, an arithmetic control,
  31 passing regression tests, and a CI workflow.

See [benchmarks/RESULTS.md](benchmarks/RESULTS.md) for measured results and scope.

## Remaining work requiring additional evidence

1. Obtain more permission-cleared contemporary supplier catalogues, including
   independent held-out scans and independent photos of comparable products.
2. Have a human verify labels, including positive and negative comparison pairs.
3. Extend product extraction to key/value briefs and ordinary scanned cards.
   The current held-out digital brief yields zero products and is flagged.
4. Re-evaluate layout and retrieval on those new documents without tuning on
   the test split. Keep models experimental until they demonstrably help.
5. Expand held-out image-link, match and delivery-term evaluation; the current
   dataset cannot support those claims.

The user's allowance for this batch was exactly 16 new commits after `54f5102`.
This replaces the previous session's 15-commit note. Any subsequent work should
follow the user's next instruction and commit allowance.
