from src.logic import normalize_names

def test_sequence_is_normalized():
    assert normalize_names([" Shan ", "AI"]) == ["shan", "ai"]

def test_non_sequence_is_rejected():
    import pytest
    with pytest.raises(TypeError):
        normalize_names(42)
