from catalog_intel.core import record
from catalog_intel.snapshot import compare_snapshots


def product(supplier, sku, **fields):
    return record(supplier, 'catalog.csv', dict(sku=sku, name='Chair', **fields), {}, 'test')


def test_snapshot_reports_added_removed_and_changed_fields():
    before = [product('A', '1', unit_price='10'), product('B', '2')]
    after = [product('A', '1', unit_price='12'), product('C', '3')]
    result = compare_snapshots(before, after)
    assert result['added'] == [{'supplier': 'C', 'sku': '3', 'product_id': None}]
    assert result['removed'] == [{'supplier': 'B', 'sku': '2', 'product_id': None}]
    change = result['changed'][0]['fields']['unit_price']
    assert (change['before'], change['after']) == ('10', '12')
    assert change['before_evidence']['file'] == 'catalog.csv'
    assert change['after_evidence']['method'] == 'test'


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
    for products in ({}, [None], [malformed], [item, item]):
        with pytest.raises(ValueError):
            compare_snapshots(products, [])


def test_snapshot_preserves_missing_evidence_as_unknown():
    old = product('A', '1', unit_price='10')
    new = product('A', '1', unit_price='12')
    del old['evidence']['unit_price']
    assert compare_snapshots([old], [new])['changed'][0]['fields']['unit_price']['before_evidence'] is None


def test_snapshot_exposes_ids_for_tracing_each_version():
    old = product('A', '1', unit_price='10')
    new = product('A', '1', unit_price='12')
    old['id'], new['id'] = 'old-id', 'new-id'
    change = compare_snapshots([old], [new])['changed'][0]
    assert (change['before_id'], change['after_id']) == ('old-id', 'new-id')
    assert compare_snapshots([], [new])['added'][0]['product_id'] == 'new-id'
    assert compare_snapshots([old], [])['removed'][0]['product_id'] == 'old-id'


def test_snapshot_reports_unkeyed_products_without_guessing_matches():
    item = product('A', ' ')
    item['id'] = 'unkeyed'
    result = compare_snapshots([item], [item])
    assert not result['added'] and not result['removed'] and not result['changed']
    assert result['unkeyed_before'][0]['product_id'] == 'unkeyed'
    assert result['unkeyed_after'][0]['position'] == 1


def test_price_delta_requires_comparable_currency_and_pack():
    old = product('A', '1', unit_price='10', currency='GBP', pack_size='2')
    new = product('A', '1', unit_price='12.50', currency='GBP', pack_size='2')
    assert compare_snapshots([old], [new])['changed'][0]['price_delta_per_pack'] == '2.50'
    new['raw']['currency'] = 'USD'
    assert 'price_delta_per_pack' not in compare_snapshots([old], [new])['changed'][0]
    new['raw']['currency'], new['raw']['pack_size'] = 'GBP', '3'
    assert 'price_delta_per_pack' not in compare_snapshots([old], [new])['changed'][0]


def test_snapshot_counts_include_unchanged_and_unkeyed():
    same = product('A', '1')
    unknown = product('A', '')
    result = compare_snapshots([same, unknown], [same, product('A', '2')])
    assert result['counts'] == dict(before=2, after=2, added=1, removed=0, changed=0,
                                    unchanged=1, unkeyed_before=1, unkeyed_after=0)


def test_snapshot_cli_can_signal_changes_for_automation(tmp_path, monkeypatch, capsys):
    import json
    import sys
    import pytest
    from catalog_intel.snapshot_cli import main

    before, after = tmp_path / 'before.json', tmp_path / 'after.json'
    before.write_text(json.dumps([product('A', '1')]), encoding='utf-8')
    after.write_text(before.read_text(encoding='utf-8'), encoding='utf-8')
    monkeypatch.setattr(sys, 'argv', ['catalog-diff', str(before), str(after), '--fail-on-change'])
    main()
    after.write_text(json.dumps([product('A', '')]), encoding='utf-8')
    with pytest.raises(SystemExit) as exit_info:
        main()
    assert exit_info.value.code == 1
    assert 'unkeyed_after' in capsys.readouterr().out


def test_snapshot_cli_keeps_previous_report_if_replace_fails(tmp_path, monkeypatch):
    import json
    import sys
    import pytest
    from pathlib import Path
    from catalog_intel.snapshot_cli import main

    before, after, output = [tmp_path / name for name in ('before.json', 'after.json', 'report.json')]
    before.write_text(json.dumps([]), encoding='utf-8')
    after.write_text(json.dumps([]), encoding='utf-8')
    output.write_text('old report', encoding='utf-8')
    monkeypatch.setattr(sys, 'argv', ['catalog-diff', str(before), str(after), '-o', str(output)])
    monkeypatch.setattr(Path, 'replace', lambda *args: (_ for _ in ()).throw(OSError('failed')))
    with pytest.raises(OSError):
        main()
    assert output.read_text(encoding='utf-8') == 'old report'
    assert len(list(tmp_path.iterdir())) == 3


def test_snapshot_cli_refuses_incomplete_extraction(tmp_path, monkeypatch, capsys):
    import json
    import sys
    import pytest
    from catalog_intel.snapshot_cli import main

    first, second = tmp_path / 'first', tmp_path / 'second'
    first.mkdir()
    second.mkdir()
    for folder in (first, second):
        (folder / 'products.json').write_text(json.dumps([]), encoding='utf-8')
        (folder / 'ingestion_errors.json').write_text('[]', encoding='utf-8')
    (second / 'ingestion_errors.json').write_text('["supplier file failed"]', encoding='utf-8')
    monkeypatch.setattr(sys, 'argv', ['catalog-diff', str(first / 'products.json'), str(second / 'products.json')])
    with pytest.raises(SystemExit):
        main()
    assert 'could misreport removals' in capsys.readouterr().err


def test_text_report_escapes_product_text_and_shows_changes():
    from catalog_intel.snapshot import render_text

    old = product('A', '1', unit_price='10')
    new = product('A', '1', unit_price='12')
    new['raw']['name'] = 'Chair\nAdded: fake'
    report = render_text(compare_snapshots([old], [new]))
    assert 'unit_price: "10" -> "12"' in report
    assert 'Chair\\nAdded: fake' in report
    assert '\nAdded: fake' not in report


def test_snapshot_compares_real_extraction_and_reviewed_export(tmp_path, monkeypatch):
    import json
    import sys
    from pathlib import Path
    from catalog_intel.cli import run
    from catalog_intel.snapshot_cli import main

    config = Path(__file__).resolve().parents[1] / 'demo' / 'config.json'
    original, reviewed = tmp_path / 'original', tmp_path / 'reviewed'
    assert run(config, original) == 0
    products = json.loads((original / 'products.json').read_text(encoding='utf-8'))
    target = next(p for p in products if p['raw']['sku'] == 'C-00')
    correction = dict(product_id=target['id'], field='delivery_charge', old='', new='15',
                      reviewer='Reviewer', reason='Confirmed', timestamp='2026-12-17T12:00:00+00:00')
    corrections = tmp_path / 'corrections.json'
    corrections.write_text(json.dumps([correction]), encoding='utf-8')
    assert run(config, reviewed, corrections) == 0
    output = tmp_path / 'diff.json'
    monkeypatch.setattr(sys, 'argv', ['catalog-diff', str(original / 'products.json'),
                                      str(reviewed / 'products.json'), '-o', str(output)])
    main()
    result = json.loads(output.read_text(encoding='utf-8'))
    assert result['counts']['changed'] == 1
    change = result['changed'][0]['fields']['delivery_charge']
    assert (change['before'], change['after']) == ('', '15')
    assert change['after_evidence']['method'] == 'human correction'
