"""Story: specs/story-xfa-dataset-roundtrip.md — explicit XFA data access."""

from pathlib import Path

from cra_forms.xfa_runtime import fill_xfa_values, read_xfa_values


ROOT = Path(__file__).parents[1]
T4 = ROOT / "data/sources/t4/t4-fill-25e.pdf"


def test_t1_and_t2_candidate_fields_read_back_from_xfa_and_pdf_field_tree(tmp_path):
    from pypdf import PdfReader

    cases = [
        (
            ROOT / "data/sources/t1-ontario/5006-r-fill-25e.pdf",
            "form1.Line10130.Line_10130_Amount",
            "form1[0].Page3[0].Line10130[0].Line_10130_Amount[0]",
            "725.50",
        ),
        (
            ROOT / "data/sources/t2/t2-fill-26e.pdf",
            "form1.Page1.ID_Sub.Left_sub.Field_011",
            "form1[0].Page1[0].ID_Sub[0].Left_sub[0].Field_011[0]",
            "123 Example Street",
        ),
    ]
    for source, dataset_path, pdf_field_name, value in cases:
        output = tmp_path / f"{source.parent.name}-filled.pdf"
        fill_xfa_values(
            source,
            output,
            {dataset_path: value},
            pdf_field_names={dataset_path: pdf_field_name},
        )
        assert read_xfa_values(output, [dataset_path]) == {dataset_path: value}
        reader = PdfReader(output)
        assert reader.get_fields()[pdf_field_name]["/V"] == value


def test_t4_global_dataset_value_can_be_read_filled_and_read_back(tmp_path):
    path = "form1.Slip1Box14"
    assert read_xfa_values(T4, [path]) == {path: None}

    output = tmp_path / "filled-t4.pdf"
    fill_xfa_values(T4, output, {path: "1234.56"})

    assert read_xfa_values(output, [path]) == {path: "1234.56"}


def test_xfa_filling_preserves_template_packet_and_rejects_ambiguous_paths(tmp_path):
    from pypdf import PdfReader

    output = tmp_path / "filled-t4.pdf"
    fill_xfa_values(T4, output, {"form1.Slip1Box14": "42"})
    reader = PdfReader(output)
    acroform = reader.trailer["/Root"]["/AcroForm"].get_object()
    packets = acroform["/XFA"]
    packet_data = {
        str(packets[i]): packets[i + 1].get_object().get_data()
        for i in range(0, len(packets), 2)
    }
    original = PdfReader(T4)
    original.decrypt("")
    source_packets = original.trailer["/Root"]["/AcroForm"].get_object()["/XFA"]
    source_template = next(
        source_packets[i + 1].get_object().get_data()
        for i in range(0, len(source_packets), 2)
        if str(source_packets[i]) == "template"
    )
    assert packet_data["template"] == source_template
    source_packet_data = {
        str(source_packets[i]): source_packets[i + 1].get_object().get_data()
        for i in range(0, len(source_packets), 2)
    }
    assert {name: packet_data[name] for name in packet_data if name != "datasets"} == {
        name: data for name, data in source_packet_data.items() if name != "datasets"
    }

    try:
        fill_xfa_values(T4, output, {"form1.Page1.Slip1.Box14": "1", "form1.Page1.Slip2.Box14": "2"})
    except ValueError as exc:
        assert "data node" in str(exc)
    else:
        raise AssertionError("filling a group node without selecting a value field must fail")


def test_xfa_filling_requires_explicit_evidence_for_parent_field_alias(tmp_path):
    source = ROOT / "data/sources/t2-schedules/t2sch8-fill-26f.pdf"
    dataset_path = "form1.Page1.info_sf.info_grp_inpt-FYE"
    pdf_field_name = "form1[0].Page1[0].info_sf[0].info_grp[0]"
    output = tmp_path / "t2sch8-french-year-end.pdf"

    try:
        fill_xfa_values(
            source, output, {dataset_path: "20251231"},
            pdf_field_names={dataset_path: pdf_field_name},
        )
    except ValueError as exc:
        assert "leaf must match" in str(exc)
    else:
        raise AssertionError("a parent field alias must require explicit evidence")

    fill_xfa_values(
        source, output, {dataset_path: "20251231"},
        pdf_field_names={dataset_path: pdf_field_name},
        pdf_field_path_aliases=[dataset_path],
    )
    assert read_xfa_values(output, [dataset_path]) == {dataset_path: "20251231"}
    from pypdf import PdfReader

    assert PdfReader(output).get_fields()[pdf_field_name]["/V"] == "20251231"
