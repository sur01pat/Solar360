from decimal import ROUND_HALF_UP, Decimal

MONEY = Decimal("0.01")
HUNDRED = Decimal(100)


def money(value: Decimal) -> Decimal:
    return value.quantize(MONEY, rounding=ROUND_HALF_UP)


def calculate_line_item(
    quantity: Decimal,
    unit_price: Decimal,
    discount_percentage: Decimal,
    tax_percentage: Decimal,
) -> dict[str, Decimal]:
    """Calculate proposal line-item amounts using the agreed tax order."""
    if quantity <= 0:
        raise ValueError("Quantity must be greater than zero")
    if unit_price < 0:
        raise ValueError("Unit price cannot be negative")
    if not Decimal(0) <= discount_percentage <= HUNDRED:
        raise ValueError("Discount percentage must be between 0 and 100")
    if not Decimal(0) <= tax_percentage <= HUNDRED:
        raise ValueError("Tax percentage must be between 0 and 100")

    gross_amount = money(quantity * unit_price)
    discount_amount = money(
        gross_amount * discount_percentage / HUNDRED
    )
    taxable_amount = money(gross_amount - discount_amount)
    tax_amount = money(taxable_amount * tax_percentage / HUNDRED)
    line_total = money(taxable_amount + tax_amount)

    return {
        "gross_amount": gross_amount,
        "discount_amount": discount_amount,
        "taxable_amount": taxable_amount,
        "tax_amount": tax_amount,
        "line_total": line_total,
    }
