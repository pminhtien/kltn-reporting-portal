from app.modules.data_quality.service import _deviation


def test_deviation_uses_actual_minus_expected() -> None:
    assert _deviation("10", "12") == "2"
    assert _deviation("10", "9") == "-1"


def test_deviation_is_none_for_non_numeric_values() -> None:
    assert _deviation("not-a-number", "12") is None
    assert _deviation(None, "12") is None
