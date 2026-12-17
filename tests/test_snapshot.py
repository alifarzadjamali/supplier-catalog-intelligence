from catalog_intel.core import record
from catalog_intel.snapshot import compare_snapshots


def product(supplier, sku, **fields):
    return record(supplier, 'catalog.csv', dict(sku=sku, name='Chair', **fields), {}, 'test')


def test_snapshot_reports_added_removed_and_changed_fields():
    before = [product('A', '1', unit_price='10'), product('B', '2')]
    after = [product('A', '1', unit_price='12'), product('C', '3')]
    result = compare_snapshots(before, after)
    assert result['added'] == [{'supplier': 'C', 'sku': '3'}]
    assert result['removed'] == [{'supplier': 'B', 'sku': '2'}]
    assert result['changed'][0]['fields'] == {'unit_price': {'before': '10', 'after': '12'}}


def test_snapshot_cli_outputs_json(tmp_path, capsys, monkeypatch):
    import json
    import sys
    from catalog_intel.snapshot_cli import main

    before, after = tmp_path / 'before.json', tmp_path / 'after.json'
    before.write_text(json.dumps([product('A', '1')]), encoding='utf-8')
    after.write_text(json.dumps([product('A', '2')]), encoding='utf-8')
    monkeypatch.setattr(sys, 'argv', ['catalog-diff', str(before), str(after)])
    main()
    result = json.loads(capsys.readouterr().out)
    assert result['added'][0]['sku'] == '2'
    assert result['removed'][0]['sku'] == '1'


def test_snapshot_cli_writes_report_without_overwriting_input(tmp_path, monkeypatch):
    import json
    import sys
    import pytest
    from catalog_intel.snapshot_cli import main

    before, after, output = [tmp_path / name for name in ('before.json', 'after.json', 'diff.json')]
    before.write_text(json.dumps([product('A', '1')]), encoding='utf-8')
    after.write_text(json.dumps([]), encoding='utf-8')
    monkeypatch.setattr(sys, 'argv', ['catalog-diff', str(before), str(after), '-o', str(output)])
    main()
    assert json.loads(output.read_text(encoding='utf-8'))['removed'][0]['sku'] == '1'
    monkeypatch.setattr(sys, 'argv', ['catalog-diff', str(before), str(after), '-o', str(before)])
    with pytest.raises(SystemExit):
        main()
    assert json.loads(before.read_text(encoding='utf-8'))[0]['raw']['sku'] == '1'


def test_snapshot_rejects_malformed_and_ambiguous_products():
    import pytest
    from copy import deepcopy

    item = product('A', '1')
    malformed = deepcopy(item)
    malformed['raw']['unit_price'] = None
    for products in ({}, [None], [malformed], [product('A', ' ')], [item, item]):
        with pytest.raises(ValueError):
            compare_snapshots(products, [])
