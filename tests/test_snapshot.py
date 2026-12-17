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
