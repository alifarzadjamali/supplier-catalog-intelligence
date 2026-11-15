"""Compare connected-ink regions with Table Transformer on real product cards.

This is an explicit out-of-domain suitability test: table detection does not
imply product-card detection or correct table cell extraction.
"""
import json
from pathlib import Path
import pymupdf
from PIL import Image
from catalog_intel.benchmark import load_labels
from catalog_intel.core import sha256
from catalog_intel.layout import visual_regions
from catalog_intel.metrics import regions

ROOT=Path(__file__).resolve().parents[1]
MODEL="microsoft/table-transformer-detection"
REVISION="2357cbe2b5a5d1c03e54f32764f06058933b65ab"


def run(split='dev'):
    import torch
    from transformers import AutoImageProcessor, TableTransformerForObjectDetection
    processor=AutoImageProcessor.from_pretrained(MODEL, revision=REVISION, use_fast=False)
    model, loading=TableTransformerForObjectDetection.from_pretrained(MODEL, revision=REVISION, use_pretrained_backbone=False, output_loading_info=True)
    model.eval()
    if loading['missing_keys'] or loading['mismatched_keys']:
        raise RuntimeError(f'Incomplete model checkpoint: {loading}')
    rows=[]
    for doc in load_labels(ROOT/'benchmarks/labels.json')['documents']:
        if doc['split']!=split or not doc.get('regions'):
            continue
        path=ROOT/'private/benchmark'/doc['path']
        if sha256(path)!=doc['sha256']:
            raise ValueError('Source hash mismatch')
        with pymupdf.open(path) as pdf:
            for number in doc['pages']:
                pix=pdf[number-1].get_pixmap(matrix=pymupdf.Matrix(doc['render_scale'],doc['render_scale']))
                image=Image.frombytes('RGB',(pix.width,pix.height),pix.samples)
                expected=[r['bbox'] for r in doc['regions'] if r['page']==number]
                baseline=visual_regions(image)
                with torch.inference_mode():
                    outputs=model(**processor(images=image,return_tensors='pt'))
                detected=processor.post_process_object_detection(outputs,threshold=0.5,target_sizes=torch.tensor([[image.height,image.width]]))[0]
                predicted=detected['boxes'].tolist()
                rows.append(dict(document=doc['id'],page=number,baseline=regions(expected,baseline),learned=regions(expected,predicted),baseline_boxes=baseline,learned_boxes=predicted))
    return dict(model=MODEL,revision=model.config._commit_hash,threshold=0.5,iou_threshold=0.5,split=split,results=rows,
                decision='Experimental only; do not enable unless it beats baseline and passes independent held-out catalogues.',
                limitations='Product-card regions are out of the table model training domain. This measures region localization, not cell/field accuracy.')


if __name__=='__main__':
    (ROOT/'benchmarks/layout-results.json').write_text(json.dumps(run(),indent=2),encoding='utf-8')
