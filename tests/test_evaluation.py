import copy
import json
from pathlib import Path
import pytest
from catalog_intel.benchmark import evidence_matches, load_labels
from catalog_intel.metrics import error_rate, regions
from catalog_intel.images import suggest_link


def test_errors_and_one_to_one_regions():
    assert error_rate('oak chair','oak chairs')['rate']==0.5
    assert error_rate('','anything')['rate'] is None
    result=regions([[0,0,10,10]],[[0,0,10,10],[0,0,10,10]])
    assert (result['tp'],result['fp'],result['fn'])==(1,1,0)
    assert regions([],[])['f1'] is None


def test_benchmark_evidence_requires_exact_source_and_page():
    actual = dict(file="catalog.pdf", location="page 10, text line 2")
    assert evidence_matches(actual, {"page": 10}, "catalog.pdf")
    assert not evidence_matches(actual, {"page": 1}, "catalog.pdf")
    assert not evidence_matches(actual, {"page": 10}, "other.pdf")
    assert not evidence_matches({}, {"page": 10}, "catalog.pdf")
    actual = dict(file="catalog.xlsx", location="Products!B2")
    assert evidence_matches(actual, {"cell": "Products!B2"}, "catalog.xlsx")
    assert not evidence_matches(actual, {"cell": "Products!B20"}, "catalog.xlsx")


def test_retrieval_gallery_rejects_changed_crop(tmp_path):
    from PIL import Image
    from catalog_intel.core import sha256
    from scripts.evaluate_images import load_gallery

    path = tmp_path / "crop.png"
    Image.new("RGB", (2, 2), "red").save(path)
    crops = [dict(id="chair", path=str(path), image_sha256=sha256(path))]
    assert load_gallery(crops)[0].getpixel((0, 0)) == (255, 0, 0)
    Image.new("RGB", (2, 2), "blue").save(path)
    with pytest.raises(ValueError, match="crop changed"):
        load_gallery(crops)


def test_image_links_abstain_on_ambiguity():
    box=[0,0,100,100]
    assert suggest_link(box,[dict(id='a',bbox=[0,110,100,130])])['product_id']=='a'
    assert suggest_link(box,[dict(id='a',bbox=[0,110,100,130]),dict(id='b',bbox=[0,112,100,135])]) is None
    assert suggest_link(box,[dict(id='a',bbox=[200,110,300,130])]) is None


@pytest.mark.parametrize('change',['split','path','hash','product','evidence'])
def test_label_validation(tmp_path,change):
    data=load_labels(Path(__file__).resolve().parents[1]/'benchmarks/labels.json')
    if change=='split':
        doc=copy.deepcopy(data['documents'][0]); doc.update(id='duplicate',split='test')
        data['documents'].append(doc)
    elif change=='path':
        data['documents'][0]['path']='../secret.pdf'
    elif change=='hash':
        data['documents'][0]['sha256']='invalid'
    elif change=='evidence':
        evidence = data['documents'][0]['products'][0]['evidence']
        evidence[next(iter(evidence))] = {'page': True}
    else:
        data['documents'][0]['products'].append(data['documents'][0]['products'][0])
    path=tmp_path/'labels.json'; path.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        load_labels(path)
