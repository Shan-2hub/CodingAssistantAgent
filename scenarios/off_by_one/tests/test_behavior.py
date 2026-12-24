from src.logic import page_items

def test_first_page_has_exact_page_size():
    assert page_items([1, 2, 3, 4, 5], 0, 2) == [1, 2]

def test_last_page_is_short():
    assert page_items([1, 2, 3, 4, 5], 2, 2) == [5]
