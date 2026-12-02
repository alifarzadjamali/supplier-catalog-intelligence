import copy
import json
from pathlib import Path
import pytest
from catalog_intel.core import record
from catalog_intel.review import apply_corrections, product_id
from catalog_intel.cli import run


def fixture():
    product=record('A','a.csv',dict(sku='A1',name='Chair',unit_price='10',currency='GBP'),dict(unit_price='B2'),'csv cell')
    product['id']=product_id(product,'a'*64)
    change=dict(product_id=product['id'],field='unit_price',old='10',new='12',reviewer='Reviewer',reason='Checked original quote',timestamp='2026-11-15T18:00:00+00:00')
    return product,change


def test_corrections_preserve_evidence_and_inputs():
    product,change=fixture(); before=copy.deepcopy(product)
    revised=apply_corrections([product],[change])[0]
    assert product==before
    assert revised['original']['raw']['unit_price']=='10'
    assert revised['original']['evidence']['unit_price']['location']=='B2'
    assert revised['normalized']['unit_price']=='12'
    assert revised['audit']==[change]
    assert revised['id']==product['id']
    with pytest.raises(ValueError,match='Stale'):
        apply_corrections([revised],[change])


@pytest.mark.parametrize('field,value',[('old','9'),('reviewer',''),('reason',''),('field','not_a_field'),('timestamp','2026-11-15'),('new',12)])
def test_reject_invalid_correction(field,value):
    product,change=fixture(); change[field]=value
    with pytest.raises(ValueError):
        apply_corrections([product],[change])


def test_demo_correction_roundtrip(tmp_path):
    config=Path(__file__).resolve().parents[1]/'demo/config.json'
    assert run(config,tmp_path/'original')==0
    products=json.loads((tmp_path/'original/products.json').read_text())
    chosen=next(p for p in products if p['raw']['sku']=='C-00')
    _,change=fixture()
    change.update(product_id=chosen['id'],field='delivery_charge',old='',new='0')
    path=tmp_path/'correction.json'; path.write_text(json.dumps([change]))
    assert run(config,tmp_path/'revised',path)==0
    revised=json.loads((tmp_path/'revised/products.json').read_text())
    chosen=next(p for p in revised if p['raw']['sku']=='C-00')
    assert chosen['original']['raw']['delivery_charge']==''
    assert chosen['normalized']['delivery_charge']=='0'
    assert chosen['audit'][0]['reason']=='Checked original quote'


def test_review_reuses_applied_history_and_replays_pending_changes():
    from catalog_intel.review_cli import pending_corrections

    product, first = fixture()
    revised = apply_corrections([product], [first])
    second = dict(first, old='12', new='14')
    pending = pending_corrections(revised, [first, second])
    assert pending == [second]
    assert apply_corrections(revised, pending)[0]['raw']['unit_price'] == '14'
    with pytest.raises(ValueError, match='applied history'):
        pending_corrections(revised, [second])
