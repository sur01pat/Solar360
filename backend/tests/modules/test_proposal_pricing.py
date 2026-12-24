from decimal import Decimal

import pytest

from app.modules.proposals.pricing_service import calculate_line_item


def test_line_item_calculation_with_discount_before_tax() -> None:
    result = calculate_line_item(
        quantity=Decimal(2),
        unit_price=Decimal("10000.00"),
        discount_percentage=Decimal(10),
        tax_percentage=Decimal(5),
    )

    assert result == {
        "gross_amount": Decimal("20000.00"),
        "discount_amount": Decimal("2000.00"),
        "taxable_amount": Decimal("18000.00"),
        "tax_amount": Decimal("900.00"),
        "line_total": Decimal("18900.00"),
    }


def test_line_item_calculation_with_zero_discount() -> None:
    result = calculate_line_item(
        quantity=Decimal(1),
        unit_price=Decimal("1000.00"),
        discount_percentage=Decimal(0),
        tax_percentage=Decimal(18),
    )

    assert result["discount_amount"] == Decimal("0.00")
    assert result["tax_amount"] == Decimal("180.00")
    assert result["line_total"] == Decimal("1180.00")


def test_line_item_rounds_half_up_to_two_decimal_places() -> None:
    result = calculate_line_item(
        quantity=Decimal(1),
        unit_price=Decimal("100.00"),
        discount_percentage=Decimal(0),
        tax_percentage=Decimal("18.125"),
    )

    assert result["tax_amount"] == Decimal("18.13")
    assert result["line_total"] == Decimal("118.13")


@pytest.mark.parametrize(
    ("quantity", "unit_price", "discount", "tax"),
    [
        (Decimal(0), Decimal(100), Decimal(0), Decimal(5)),
        (Decimal(-1), Decimal(100), Decimal(0), Decimal(5)),
        (Decimal(1), Decimal(-100), Decimal(0), Decimal(5)),
        (Decimal(1), Decimal(100), Decimal(-1), Decimal(5)),
        (Decimal(1), Decimal(100), Decimal(101), Decimal(5)),
        (Decimal(1), Decimal(100), Decimal(0), Decimal(101)),
    ],
)
def test_invalid_pricing_inputs_are_rejected(
    quantity: Decimal,
    unit_price: Decimal,
    discount: Decimal,
    tax: Decimal,
) -> None:
    with pytest.raises(ValueError):
        calculate_line_item(quantity, unit_price, discount, tax)
