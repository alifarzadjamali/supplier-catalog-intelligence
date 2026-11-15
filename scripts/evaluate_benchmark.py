"""Held-out extraction, evidence, arithmetic, OCR and layout audit."""
import argparse
import itertools
import json
import platform
from importlib.metadata import version, PackageNotFoundError
from pathlib import Path
import pymupdf
from PIL import Image
from catalog_intel.benchmark import load_labels
from catalog_intel.core import compare, read_xlsx, read_pdf, record, sha256
from catalog_intel.matching import compatibility
from catalog_intel.metrics import error_rate
from catalog_intel.ocr import words, configure

ROOT=Path(__file__).resolve().parents[1]


def package_version(name):
    try:
        return version(name)
    except PackageNotFoundError:
        return None


def run(models=False):
    labels=load_labels(ROOT/'benchmarks/labels.json')
    extraction=[]
    ocr=[]
    for doc in labels['documents']:
        if doc['split']!='test':
            continue
        path=ROOT/'private/benchmark'/doc['path']
        if sha256(path)!=doc['sha256']:
            raise ValueError('Source changed: '+doc['id'])
        if path.suffix=='.xlsx':
            reader=read_xlsx(path,doc['path'],doc['id'])
            try:
                products=list(itertools.islice(reader,len(doc['products'])))
            finally:
                reader.close()
        else:
            products=list(read_pdf(path,doc['path'],doc['id']))
        correct=total=evidence_correct=0
        by_sku={p['raw']['sku']:p for p in products if p['raw']['sku']}
        by_name={p['raw']['name']:p for p in products if p['raw']['name']}
        matched=set()
        for expected in doc['products']:
            fields=expected['fields']
            actual=by_sku.get(fields.get('sku')) or by_name.get(fields.get('name'))
            if actual:
                matched.add(id(actual))
            for field,value in fields.items():
                total+=1
                hit=bool(actual and actual['raw'][field]==value)
                correct+=hit
                if hit:
                    expected_evidence=expected['evidence'][field]
                    actual_evidence=actual['evidence'][field]
                    evidence_correct+=bool(actual_evidence['file']==doc['path'] and
                        (actual_evidence['location']==expected_evidence['cell'] if 'cell' in expected_evidence else
                         f"page {expected_evidence['page']}" in actual_evidence['location']))
        rows=compare(products,4,'GBP',{'GBP':1,'USD':1,'EUR':1},0)
        extraction.append(dict(document=doc['id'],expected_products=len(doc['products']),extracted_products=len(products),matched_products=len(matched),
                               false_positive_products=len(products)-len(matched),field_correct=correct,field_count=total,
                               field_recall=correct/total if total else None,evidence_correct=evidence_correct,
                               unknown_delivered_totals=sum(not r['delivered_total_target_currency'] for r in rows),
                               unresolved_delivery_terms=sum('delivery' in r['issues'] for r in rows)))
        if path.suffix=='.pdf':
            with pymupdf.open(path) as pdf:
                for product in doc['products']:
                    if not product.get('text_bbox'):
                        continue
                    page=product['evidence']['name']['page']
                    pix=pdf[page-1].get_pixmap(matrix=pymupdf.Matrix(doc['render_scale'],doc['render_scale']))
                    image=Image.frombytes('RGB',(pix.width,pix.height),pix.samples).crop(product['text_bbox'])
                    prediction=' '.join(w['text'] for w in words(image))
                    ocr.append(dict(document=doc['id'],id=product['id'],wer=error_rate(product['transcript'],prediction),
                                    limitation='Rendered digital PDF crop, not an independent physical scan.'))
    labelled={p['id']:p['fields'] for d in labels['documents'] for p in d['products']}
    pairs=[dict(**pair,predicted=compatibility(labelled[pair['left']],labelled[pair['right']])) for pair in labels['comparisons']]
    # Independently calculated control: ceil(max(3,5)/2)*100 + 10, then 20% tax.
    control=record('control','synthetic',dict(sku='control',name='chair',unit_price='100',pack_size='2',moq='5',currency='GBP',delivery_charge='10'),{},'test')
    arithmetic=compare([control],3,'GBP',{'GBP':1},'0.2')[0]
    assert arithmetic['delivered_total_target_currency']=='372.00' and arithmetic['units_ordered']==6
    report=dict(protocol='Source-document held-out extraction; first three labelled UCI rows only. Controls are reported separately.',
                environment=dict(python=platform.python_version(),tesseract=configure(),packages={p:package_version(p) for p in ['PyMuPDF','Pillow','pytesseract','torch','transformers']}),
                labels_sha256=sha256(ROOT/'benchmarks/labels.json'),extraction=extraction,ocr=ocr,
                comparisons=dict(split='dev',correct=sum(p['expected']==p['predicted'] for p in pairs),count=len(pairs),pairs=pairs,limitation='Only insufficient-evidence negatives; no positive-pair precision/recall claim.'),
                arithmetic_control=dict(passed=True,expected_total='372.00',expected_units=6),
                image_link_held_out=None,image_match_held_out=None,
                gaps=['Independent human label verification','Held-out physical scans','Independent-view positive product pairs','Current supplier quotes with confirmed terms'])
    if models:
        from evaluate_layout import run as layout
        report['layout_held_out']=layout('test')
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--models',action='store_true')
    args=parser.parse_args()
    (ROOT/'benchmarks/held-out-results.json').write_text(json.dumps(run(args.models),indent=2),encoding='utf-8')
