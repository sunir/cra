"""Exact normalization for canonical XFA values and localized PDF strings."""

from cra_forms.runtime import _normalize_decimal


def test_canonical_xfa_decimal_matches_localized_pdf_decimal():
    assert _normalize_decimal("20957.60", "fr", canonical_xfa=True) == _normalize_decimal(
        "20\u00a0957,60", "fr"
    )
    assert _normalize_decimal("20957.60", "en", canonical_xfa=True) == _normalize_decimal(
        "20,957.60", "en"
    )
    assert _normalize_decimal("20957.61", "fr", canonical_xfa=True) != _normalize_decimal(
        "20\u00a0957,60", "fr"
    )
