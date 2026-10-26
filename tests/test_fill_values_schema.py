from jsonschema import Draft202012Validator

from cra_forms.catalog import _fill_values_schema


def _field(field_id, value_type, *, options=(), pdf_match_status=None,
           binding_status="candidate", access="open"):
    return {
        "field_id": field_id,
        "value_type": value_type,
        "options": list(options),
        "pdf_match_status": pdf_match_status,
        "binding_status": binding_status,
        "access": access,
    }


def _option(value, mapping_status, option_label=None):
    return {
        "option_value": value,
        "option_label": option_label or value,
        "mapping_status": mapping_status,
        "is_placeholder": 0,
        "is_separator": 0,
    }


def test_fill_values_schema_only_authorizes_values_fill_runtime_accepts():
    fields = [
        _field("group", "enum", pdf_match_status="verified_checkbox_group", options=[
            _option("yes", "verified_widget_order_label", "Yes / Oui"),
            _option("no", "verified_pdfjs_rendered_option", "No / Non"),
            _option("wrong", "verified_native_pdf_export_order"),
        ]),
        _field("ordinary", "enum", options=[
            _option("a", "mapped_by_xfa_saved_item_order"),
            _option("b", "verified_native_pdf_export_order"),
            _option("wrong", "verified_widget_order_label"),
        ]),
        _field("multi", "multi_enum", options=[
            _option("one", "verified_repeated_checkbox_enum"),
            _option("wrong", "mapped_by_xfa_saved_item_order"),
        ]),
        _field("locked", "text", access="readOnly"),
        _field("shared", "text", binding_status="candidate_shared_xfa_alias_unwritable"),
    ]
    schema = _fill_values_schema(fields, "FORM", "EDITION", "en")
    validator = Draft202012Validator(schema)

    assert set(schema["properties"]) == {"group", "ordinary", "multi"}
    assert schema["properties"]["group"]["oneOf"][0]["title"] == "Yes / Oui"
    assert validator.is_valid({"group": "yes", "ordinary": "a", "multi": ["one"]})
    assert not validator.is_valid({"group": "wrong"})
    assert not validator.is_valid({"ordinary": "wrong"})
    assert not validator.is_valid({"multi": ["wrong"]})
    assert not validator.is_valid({"multi": ["one", "one"]})
    assert not validator.is_valid({"locked": "write attempt"})
