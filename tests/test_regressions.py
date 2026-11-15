import copy
import csv
import json
from pathlib import Path
import pytest
import pymupdf
from catalog_intel.core import compare, decimal, ingest, read_pdf, record, write_report
from catalog_intel.matching import compatibility, gate_candidates
from catalog_intel.cli import run


def product(**changes):
    values=dict(sku='a',name='chair',category='chair',material='oak',finish='natural',dimensions='50x60 cm',variant='plain',pack_size='2',moq='5',unit_price='100',currency='GBP',delivery_charge='10',lead_time_days='1')
    values.update(changes)
    return record('A','a.csv',values,{},'test')


@pytest.mark.parametrize('missing',['material','dimensions','variant','pack_size'])
def test_matching_requires_complete_specs(missing):
    a,b=product(),product(**{missing:''})
    assert compatibility(a['raw'],b['raw'])=='insufficient evidence'
    assert gate_candidates(a['raw'],[b])==[]


def test_different_specs_and_valid_pack_normalization():
    assert compatibility(product()['raw'],product(material='steel')['raw'])=='incompatible'
    assert compatibility(product()['raw'],product(pack_size='2.0')['raw'])=='compatible'


def test_arithmetic_repeatability_and_conditions():
    a=product(); original=copy.deepcopy(a)
    rows=compare([a],3,'GBP',{'GBP':1.0},'0.2')
    assert rows[0]['delivered_total_target_currency']=='372.00'
    assert rows[0]['units_ordered']==6
    assert compare([a],3,'GBP',{'GBP':1.0},'0.2')==rows
    assert a==original
    assert compare([product(delivery_condition='postcode dependent')],3,'GBP',{'GBP':1},0)[0]['delivered_total_target_currency']==''


@pytest.mark.parametrize('value',['NaN','Infinity','-Infinity','sNaN'])
def test_nonfinite_numbers_cannot_reach_arithmetic(value):
    assert decimal(value) is None
    assert product(unit_price=value)['normalized']['unit_price'] is None
    with pytest.raises(ValueError):
        compare([product()],1,'GBP',{'GBP':value},0)


def test_broken_ocr_number_is_not_silently_concatenated():
    assert decimal('12 50\n.') is None
    assert decimal('12.50') == decimal('£12.50')


def test_empty_report_replaces_stale_csv(tmp_path):
    write_report(tmp_path,compare([product()],1,'GBP',{'GBP':1},0),[],[],{})
    write_report(tmp_path,[],[],['empty input'],{})
    with (tmp_path/'comparison.csv').open(encoding='utf-8-sig') as stream:
        assert list(csv.DictReader(stream))==[]
    with (tmp_path/'review_queue.csv').open(encoding='utf-8-sig') as stream:
        assert list(csv.DictReader(stream))==[]


def test_ordinary_pdf_table_and_empty_input(tmp_path):
    path=tmp_path/'table.pdf'
    with pymupdf.open() as pdf:
        page=pdf.new_page()
        for x in [40,140,290,390]:
            page.draw_line((x,40),(x,100))
        for y in [40,70,100]:
            page.draw_line((40,y),(390,y))
        for x,value in [(45,'SKU'),(145,'Name'),(295,'Price')]:
            page.insert_text((x,60),value)
        for x,value in [(45,'A1'),(145,'Oak chair'),(295,'12.50')]:
            page.insert_text((x,90),value)
        pdf.save(path)
    rows=list(read_pdf(path,'table.pdf','A'))
    assert len(rows)==1 and rows[0]['raw']['sku']=='A1'
    assert rows[0]['normalized']['unit_price']=='12.50'
    assert 'page 1' in rows[0]['evidence']['unit_price']['location']
    (tmp_path/'empty.csv').write_text('sku,name\n')
    products,errors=ingest(tmp_path,[dict(supplier='A',files=[dict(path='empty.csv')])])
    assert products==[] and 'no supported product rows' in errors[0]


def test_fractional_quantity_rejected_by_cli(tmp_path):
    (tmp_path/'a.csv').write_text('sku,name\na,Chair\n')
    config=dict(sources=[dict(supplier='A',files=[dict(path='a.csv')])],comparison=dict(quantity=1.5,target_currency='GBP',rates_to_target={'GBP':1},tax_rate=0))
    path=tmp_path/'config.json'; path.write_text(json.dumps(config))
    with pytest.raises(ValueError,match='integer'):
        run(path,tmp_path/'output')
