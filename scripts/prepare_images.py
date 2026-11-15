"""Save local product crops with source hashes and score conditional linking."""
import json
from pathlib import Path
from catalog_intel.benchmark import load_labels
from catalog_intel.images import crop_page, suggest_link
from catalog_intel.core import sha256

ROOT=Path(__file__).resolve().parents[1]


def run():
    crops=[]
    correct=total=0
    for doc in load_labels(ROOT/'benchmarks/labels.json')['documents']:
        if doc['split']!='dev':
            continue
        if sha256(ROOT/'private/benchmark'/doc['path'])!=doc['sha256']:
            raise ValueError('Source hash mismatch')
        products=[p for p in doc['products'] if p.get('image')]
        for product in products:
            region=product['image']
            captions=[dict(id=p['id'],bbox=p['text_bbox']) for p in products if p['image']['page']==region['page']]
            link=suggest_link(region['bbox'],captions)
            total+=1
            correct+=bool(link and link['product_id']==product['id'])
            crop=crop_page(ROOT/'private/benchmark'/doc['path'],region['page'],region['bbox'],doc['render_scale'],ROOT/'private/benchmark/crops'/f"{product['id']}.png")
            crops.append(dict(id=product['id'],**crop,suggested_link=link))
    (ROOT/'private/benchmark/crops.json').write_text(json.dumps(crops,indent=2),encoding='utf-8')
    report=dict(split='dev',correct=correct,total=total,accuracy=correct/total if total else None,
                limitation='Conditional on manually labelled image and caption boxes; not end-to-end automatic image-link accuracy.')
    (ROOT/'benchmarks/image-links.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    return crops


if __name__=='__main__':
    run()
