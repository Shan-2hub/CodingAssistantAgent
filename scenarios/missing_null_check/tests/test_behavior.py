from src.logic import display_name

def test_none_user_uses_guest():
    assert display_name(None) == "Guest"

def test_name_is_trimmed():
    assert display_name({"name": "  Shan  "}) == "Shan"
