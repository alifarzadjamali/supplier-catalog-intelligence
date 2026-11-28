import pytest
from decimal import Decimal
from catalog_intel.core import decimal

@pytest.mark.parametrize("value", ["1,2", "12,50", "1,,000", "1$2", "\u00a3\u00a312"])
def test_malformed_money_is_unknown(value):
    assert decimal(value) is None

@pytest.mark.parametrize("value", ["\u00a31,234.50", "$1,234.50", "1234.50"])
def test_grouped_money(value):
    assert decimal(value) == Decimal("1234.50")
