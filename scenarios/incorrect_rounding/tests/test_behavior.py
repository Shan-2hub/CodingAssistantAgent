from src.logic import calculate_tax

def test_tax_rounds_to_two_decimal_places():
    assert calculate_tax(19.99, 0.0875) == 1.75

def test_tax_keeps_two_decimal_precision():
    assert calculate_tax(10.05, 0.075) == 0.75
