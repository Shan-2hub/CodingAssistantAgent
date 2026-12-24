from src.logic import member_price

def test_member_gets_ten_percent_discount():
    assert member_price(100, True) == 90

def test_non_member_pays_regular_price():
    assert member_price(100, False) == 100
