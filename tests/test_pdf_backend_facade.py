import pdfplumber
from pypdf import PdfReader

from pathlib import Path

from cra_forms.catalog import _field_accounting_reason
from cra_forms.pdf_geometry import PdfiumBackend
from cra_forms.static_layout import (
    extract_t2203_nl428_first_page_candidates,
    extract_t2203_nl428_second_page_candidates,
    extract_t2203_nl428_third_page_candidates,
    extract_t2203_nss11mj_page34_candidates,
    extract_t2203_nl428_tax_table_candidates,
    extract_t2203_nl428_caregiver_candidates,
    extract_t2203_nl428_disability_self_candidates,
    extract_t2203_nl428_disability_transfer_candidates,
    extract_t2203_nl428_medical_candidates,
    extract_t2203_ns428mj_dividend_destination_candidate,
    extract_t2203_sk428mj_page66_dividend_destination,
    extract_t2203_sk428mj_page71_candidates,
    extract_t2203_sk428mj_page72_candidates,
    extract_t2203_sk428mj_page73_candidates,
    extract_t2203_sks11mj_page69_candidates,
    extract_t2203_bc428mj_page83_political_candidates,
    extract_t2203_nu428mj_page100_dividend_candidate,
    extract_t2203_nt428mj_page94_dividend_candidate,
    extract_t2203_nt428mj_page94_political_candidates,
    extract_t2203_part1_candidates,
    extract_t2203_part2_candidates,
    extract_t2203_yt428mj_page93_medical_candidates,
    extract_t2203_yt428mj_tax_table_candidates,
    extract_t2203_nb428_tax_table_candidates,
    extract_t2203_nb428mj_page43_candidates,
    extract_t2203_ns428mj_page35_candidates,
    extract_t2203_nl428_dividend_candidates,
    extract_t2203_bc428mj_donations_candidates,
    extract_t2203_on428mj_minimum_tax_candidates,
    extract_t2203_on428mj_health_premium_candidates,
    extract_t2203_sk428mj_tax_payable_candidates,
    extract_t2203_sk428mj_dependent_children_candidates,
    extract_t2203_sks2mj_page68_candidates,
    extract_t2203_sks12mj_page70_candidates,
    extract_t2203_western_table_candidates,
    extract_t2203_western_credit_block,
    extract_t2203_lettered_credit_fields,
    extract_t2203_credit_rate_bases,
)


def test_t2203_part1_public_facade_accepts_intrinsic_backend():
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()

    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_part1_candidates(pdf_bytes, "t2203-2025", language)
        actual = extract_t2203_part1_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )

        assert len(actual[0]) == len(expected[0]) == 28
        assert actual[1] == expected[1]
        for baseline, alternate in zip(expected[0], actual[0], strict=True):
            assert alternate["field_id"] == baseline["field_id"]
            assert alternate["description"] == baseline["description"]
            assert max(abs(a - b) for a, b in zip(
                baseline["bbox"], alternate["bbox"], strict=True,
            )) <= 0.001
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.0


def test_t2203_sk428mj_page71_preserves_backend_parity():
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()

    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_sk428mj_page71_candidates(
            pdf_bytes, "t2203-2025", language,
        )
        actual = extract_t2203_sk428mj_page71_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )

        assert len(expected) == len(actual) == 21
        assert [field["field_id"] for field in actual] == [
            field["field_id"] for field in expected
        ]
        for baseline, alternate in zip(expected, actual, strict=True):
            assert alternate["description"] == baseline["description"]
            assert alternate["bbox"] == baseline["bbox"]
            assert alternate["coordinate_space"] == "page_top_left_points"
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.0


def test_t2203_sk428mj_page72_preserves_backend_parity():
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()

    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_sk428mj_page72_candidates(
            pdf_bytes, "t2203-2025", language,
        )
        actual = extract_t2203_sk428mj_page72_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )

        assert len(expected) == len(actual) == 26
        assert [field["field_id"] for field in actual] == [
            field["field_id"] for field in expected
        ]
        for baseline, alternate in zip(expected, actual, strict=True):
            assert alternate["description"] == baseline["description"]
            assert alternate["bbox"] == baseline["bbox"]
            assert alternate["coordinate_space"] == "page_top_left_points"
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.0


def test_t2203_sk428mj_page73_preserves_backend_parity():
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()

    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_sk428mj_page73_candidates(
            pdf_bytes, "t2203-2025", language,
        )
        actual = extract_t2203_sk428mj_page73_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )

        assert len(expected) == len(actual) == 21
        assert [field["field_id"] for field in actual] == [
            field["field_id"] for field in expected
        ]
        for baseline, alternate in zip(expected, actual, strict=True):
            assert alternate["description"] == baseline["description"]
            assert alternate["bbox"] == baseline["bbox"]
            assert alternate["coordinate_space"] == "page_top_left_points"
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.0


def test_t2203_sks11mj_page69_preserves_backend_parity():
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()

    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_sks11mj_page69_candidates(
            pdf_bytes, "t2203-2025", language,
        )
        actual = extract_t2203_sks11mj_page69_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )

        assert len(expected) == len(actual) == 6
        assert [field["field_id"] for field in actual] == [
            field["field_id"] for field in expected
        ]
        for baseline, alternate in zip(expected, actual, strict=True):
            assert alternate["description"] == baseline["description"]
            assert alternate["bbox"] == baseline["bbox"]
            assert alternate["coordinate_space"] == "page_top_left_points"
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.0


def test_t2203_part2_public_facade_preserves_backend_parity():
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()

    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_part2_candidates(pdf_bytes, "t2203-2025", language)
        actual = extract_t2203_part2_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )

        assert len(actual[0]) == len(expected[0]) == 10
        assert actual[1] == expected[1]
        for baseline, alternate in zip(expected[0], actual[0], strict=True):
            assert alternate["field_id"] == baseline["field_id"]
            assert alternate["description"] == baseline["description"]
            assert alternate["value_type"] == baseline["value_type"]
            assert max(abs(a - b) for a, b in zip(
                baseline["bbox"], alternate["bbox"], strict=True,
            )) <= 0.001
            # Label glyph bounds vary slightly with font metric handling.
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.0


def test_t2203_western_credit_block_uses_intrinsic_geometry_backends():
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()

    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected_fields, expected_rules = extract_t2203_western_credit_block(
            pdf_bytes, "T2203-2025-printed", language,
        )
        actual_fields, actual_rules = extract_t2203_western_credit_block(
            pdf_bytes, "T2203-2025-printed", language, backend=backend,
        )

        assert len(expected_fields) == len(actual_fields) == 17
        assert len(expected_rules) == len(actual_rules) == 9
        assert [field["field_id"] for field in actual_fields] == [
            field["field_id"] for field in expected_fields
        ]
        assert [rule["rule_id"] for rule in actual_rules] == [
            rule["rule_id"] for rule in expected_rules
        ]
        assert [rule["rule_text"] for rule in actual_rules] == [
            rule["rule_text"] for rule in expected_rules
        ]
        for expected, actual in zip(expected_fields, actual_fields, strict=True):
            assert actual["description"] == expected["description"]
            assert actual["bbox"] == expected["bbox"]
            assert actual["coordinate_space"] == "page_top_left_points"
            assert max(abs(a - b) for a, b in zip(
                expected["label_bbox"], actual["label_bbox"], strict=True,
            )) <= 1.90
            expected_rate = expected["evidence"]["printed_rate_bbox"]
            actual_rate = actual["evidence"]["printed_rate_bbox"]
            if expected_rate is not None:
                assert actual_rate is not None
                assert max(abs(a - b) for a, b in zip(
                    expected_rate, actual_rate, strict=True,
                )) <= 1.71


def test_t2203_lettered_credit_fields_use_intrinsic_geometry_backends():
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()

    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected_fields, expected_rules = extract_t2203_lettered_credit_fields(
            pdf_bytes, "T2203-2025-printed", language,
        )
        actual_fields, actual_rules = extract_t2203_lettered_credit_fields(
            pdf_bytes, "T2203-2025-printed", language, backend=backend,
        )

        assert len(expected_fields) == len(actual_fields) == 9
        assert len(expected_rules) == len(actual_rules) == 6
        assert [field["field_id"] for field in actual_fields] == [
            field["field_id"] for field in expected_fields
        ]
        assert [rule["rule_id"] for rule in actual_rules] == [
            rule["rule_id"] for rule in expected_rules
        ]
        assert [rule["rule_text"] for rule in actual_rules] == [
            rule["rule_text"] for rule in expected_rules
        ]
        for expected, actual in zip(expected_fields, actual_fields, strict=True):
            assert actual["description"] == expected["description"]
            assert max(abs(a - b) for a, b in zip(
                expected["bbox"], actual["bbox"], strict=True,
            )) <= 0.20
            assert actual["coordinate_space"] == "page_top_left_points"
            assert max(abs(a - b) for a, b in zip(
                expected["label_bbox"], actual["label_bbox"], strict=True,
            )) <= 1.87
            assert max(abs(a - b) for a, b in zip(
                expected["evidence"]["operator_bbox"],
                actual["evidence"]["operator_bbox"], strict=True,
            )) <= 4.44


def test_t2203_credit_rate_bases_use_intrinsic_geometry_backends():
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()

    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected_fields, expected_rules = extract_t2203_credit_rate_bases(
            pdf_bytes, "T2203-2025-printed", language,
        )
        actual_fields, actual_rules = extract_t2203_credit_rate_bases(
            pdf_bytes, "T2203-2025-printed", language, backend=backend,
        )

        assert len(expected_fields) == len(actual_fields) == 6
        assert len(expected_rules) == len(actual_rules) == 6
        assert [field["field_id"] for field in actual_fields] == [
            field["field_id"] for field in expected_fields
        ]
        assert [rule["rule_id"] for rule in actual_rules] == [
            rule["rule_id"] for rule in expected_rules
        ]
        assert [rule["rule_text"] for rule in actual_rules] == [
            rule["rule_text"] for rule in expected_rules
        ]
        for expected, actual in zip(expected_fields, actual_fields, strict=True):
            assert actual["description"] == expected["description"]
            assert actual["bbox"] == expected["bbox"]
            assert actual["coordinate_space"] == "page_top_left_points"
            assert max(abs(a - b) for a, b in zip(
                expected["label_bbox"], actual["label_bbox"], strict=True,
            )) <= 1.71
            assert max(abs(a - b) for a, b in zip(
                expected["evidence"]["printed_rate_bbox"],
                actual["evidence"]["printed_rate_bbox"], strict=True,
            )) <= 1.71


def test_t2203_nl428_summary_public_facade_preserves_backend_parity():
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()

    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_nl428_first_page_candidates(
            pdf_bytes, "t2203-2025", language,
        )
        actual = extract_t2203_nl428_first_page_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )

        assert len(actual) == len(expected) == 15
        for baseline, alternate in zip(expected, actual, strict=True):
            assert alternate["field_id"] == baseline["field_id"]
            assert alternate["description"] == baseline["description"]
            assert alternate["value_type"] == baseline["value_type"]
            assert max(abs(a - b) for a, b in zip(
                baseline["bbox"], alternate["bbox"], strict=True,
            )) <= 0.75
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.0


def test_t2203_nb428mj_tax_table_uses_intrinsic_geometry_backends():
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()

    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_nb428_tax_table_candidates(
            pdf_bytes, "t2203-2025", language,
        )
        actual = extract_t2203_nb428_tax_table_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )
        assert len(actual) == len(expected) == 18
        for baseline, alternate in zip(expected, actual, strict=True):
            assert alternate["field_id"] == baseline["field_id"]
            assert alternate["description"] == baseline["description"]
            assert alternate["bbox"] == baseline["bbox"]
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.0


def test_t2203_nb428mj_page43_uses_intrinsic_geometry_backends():
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()

    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_nb428mj_page43_candidates(
            pdf_bytes, "t2203-2025", language,
        )
        actual = extract_t2203_nb428mj_page43_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )
        assert len(actual) == len(expected) == 21
        for baseline, alternate in zip(expected, actual, strict=True):
            assert alternate["field_id"] == baseline["field_id"]
            assert alternate["description"] == baseline["description"]
            assert alternate["bbox"] == baseline["bbox"]
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.0


def test_t2203_ns428mj_page35_uses_intrinsic_geometry_backends():
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()

    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_ns428mj_page35_candidates(
            pdf_bytes, "t2203-2025", language,
        )
        actual = extract_t2203_ns428mj_page35_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )
        assert len(actual) == len(expected) == 21
        for baseline, alternate in zip(expected, actual, strict=True):
            assert alternate["field_id"] == baseline["field_id"]
            assert alternate["description"] == baseline["description"]
            assert alternate["bbox"] == baseline["bbox"]
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.0


def test_t2203_dividend_worksheets_preserve_parity_across_jurisdictions():
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()
    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        for jurisdiction in ("NL", "PE", "NS", "NB", "ON", "MB", "BC"):
            expected = extract_t2203_nl428_dividend_candidates(
                pdf_bytes, "t2203-2025", language, jurisdiction=jurisdiction,
            )
            actual = extract_t2203_nl428_dividend_candidates(
                pdf_bytes, "t2203-2025", language, jurisdiction=jurisdiction,
                backend=backend,
            )
            assert len(actual) == len(expected) == 6, (language, jurisdiction)
            for baseline, alternate in zip(expected, actual, strict=True):
                assert alternate["field_id"] == baseline["field_id"]
                assert alternate["description"] == baseline["description"]
                assert alternate["bbox"] == baseline["bbox"]
                assert max(abs(a - b) for a, b in zip(
                    baseline["label_bbox"], alternate["label_bbox"], strict=True,
                )) <= 2.0


def test_t2203_bc428mj_donations_preserve_backend_parity():
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()
    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_bc428mj_donations_candidates(
            pdf_bytes, "t2203-2025", language,
        )
        actual = extract_t2203_bc428mj_donations_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )
        assert len(actual) == len(expected) == 13
        for baseline, alternate in zip(expected, actual, strict=True):
            assert alternate["field_id"] == baseline["field_id"]
            assert alternate["description"] == baseline["description"]
            assert alternate["bbox"] == baseline["bbox"]
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.0


def test_t2203_on428mj_minimum_tax_preserves_backend_parity():
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()
    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_on428mj_minimum_tax_candidates(
            pdf_bytes, "t2203-2025", language,
        )
        actual = extract_t2203_on428mj_minimum_tax_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )
        assert len(actual) == len(expected) == 18
        for baseline, alternate in zip(expected, actual, strict=True):
            assert alternate["field_id"] == baseline["field_id"]
            assert alternate["description"] == baseline["description"]
            assert alternate["bbox"] == baseline["bbox"]
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.0


def test_t2203_on428mj_health_premium_preserves_backend_parity():
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()
    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_on428mj_health_premium_candidates(
            pdf_bytes, "t2203-2025", language,
        )
        actual = extract_t2203_on428mj_health_premium_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )
        assert len(actual) == len(expected) == 20
        for baseline, alternate in zip(expected, actual, strict=True):
            assert alternate["field_id"] == baseline["field_id"]
            assert alternate["description"] == baseline["description"]
            assert alternate["bbox"] == baseline["bbox"]
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.0


def test_t2203_sk428mj_tax_payable_preserves_backend_parity():
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()
    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_sk428mj_tax_payable_candidates(
            pdf_bytes, "t2203-2025", language,
        )
        actual = extract_t2203_sk428mj_tax_payable_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )
        assert len(actual) == len(expected) == 14
        for baseline, alternate in zip(expected, actual, strict=True):
            assert alternate["field_id"] == baseline["field_id"]
            assert alternate["description"] == baseline["description"]
            assert alternate["bbox"] == baseline["bbox"]
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.0


def test_t2203_sk428mj_dependent_children_preserve_backend_parity():
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()
    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_sk428mj_dependent_children_candidates(
            pdf_bytes, "t2203-2025", language,
        )
        actual = extract_t2203_sk428mj_dependent_children_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )
        assert len(actual) == len(expected) == 12
        for baseline, alternate in zip(expected, actual, strict=True):
            assert alternate["field_id"] == baseline["field_id"]
            assert alternate["description"] == baseline["description"]
            assert alternate["bbox"] == baseline["bbox"]
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 1.8


def test_t2203_sks2mj_page68_preserves_backend_parity():
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()
    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_sks2mj_page68_candidates(
            pdf_bytes, "t2203-2025", language,
        )
        actual = extract_t2203_sks2mj_page68_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )
        assert len(actual) == len(expected) == 14
        for baseline, alternate in zip(expected, actual, strict=True):
            assert alternate["field_id"] == baseline["field_id"]
            assert alternate["description"] == baseline["description"]
            assert alternate["bbox"] == baseline["bbox"]
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.1


def test_t2203_sks12mj_page70_preserves_backend_parity():
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()
    for language, filename, expected_count in (
        ("en", "t2203-25e.pdf", 109), ("fr", "t2203-25f.pdf", 124),
    ):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_sks12mj_page70_candidates(
            pdf_bytes, "t2203-2025", language,
        )
        actual = extract_t2203_sks12mj_page70_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )
        assert len(actual) == len(expected) == expected_count
        for baseline, alternate in zip(expected, actual, strict=True):
            assert alternate["field_id"] == baseline["field_id"]
            assert alternate["description"] == baseline["description"]
            assert alternate["bbox"] == baseline["bbox"]
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.0


def test_t2203_nl428_continuation_public_facade_preserves_backend_parity():
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()

    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_nl428_second_page_candidates(
            pdf_bytes, "t2203-2025", language,
        )
        actual = extract_t2203_nl428_second_page_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )
        assert len(expected) == len(actual) == 21
        for baseline, alternate in zip(expected, actual, strict=True):
            assert alternate["field_id"] == baseline["field_id"]
            assert alternate["description"] == baseline["description"]
            assert alternate["value_type"] == baseline["value_type"]
            assert alternate["bbox"] == baseline["bbox"]
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.1


def test_t2203_nl428_low_income_public_facade_preserves_backend_parity():
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()

    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_nl428_third_page_candidates(
            pdf_bytes, "t2203-2025", language,
        )
        actual = extract_t2203_nl428_third_page_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )
        assert len(expected) == len(actual) == 27
        for baseline, alternate in zip(expected, actual, strict=True):
            assert alternate["field_id"] == baseline["field_id"]
            assert alternate["description"] == baseline["description"]
            assert alternate["value_type"] == baseline["value_type"]
            assert alternate["bbox"] == baseline["bbox"]
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.1


def test_t2203_nss11mj_public_facade_preserves_backend_parity():
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()

    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_nss11mj_page34_candidates(
            pdf_bytes, "t2203-2025", language,
        )
        actual = extract_t2203_nss11mj_page34_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )
        assert len(expected) == len(actual) == 21
        for baseline, alternate in zip(expected, actual, strict=True):
            assert alternate["field_id"] == baseline["field_id"]
            assert alternate["description"] == baseline["description"]
            assert alternate["value_type"] == baseline["value_type"]
            assert alternate["bbox"] == baseline["bbox"]
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.1


def test_t2203_bc428mj_political_public_facade_preserves_backend_parity():
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()

    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_bc428mj_page83_political_candidates(
            pdf_bytes, "t2203-2025", language,
        )
        actual = extract_t2203_bc428mj_page83_political_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )

        assert len(actual) == len(expected) == 3
        for baseline, alternate in zip(expected, actual, strict=True):
            assert alternate["field_id"] == baseline["field_id"]
            assert alternate["description"] == baseline["description"]
            assert alternate["value_type"] == baseline["value_type"]
            assert alternate["bbox"] == baseline["bbox"]
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.0


def test_t2203_nl428_tax_table_public_facade_preserves_backend_parity():
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()

    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_nl428_tax_table_candidates(
            pdf_bytes, "t2203-2025", language,
        )
        actual = extract_t2203_nl428_tax_table_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )

        assert len(actual) == len(expected) == 32
        for baseline, alternate in zip(expected, actual, strict=True):
            assert alternate["field_id"] == baseline["field_id"]
            assert alternate["description"] == baseline["description"]
            assert alternate["value_type"] == baseline["value_type"]
            assert alternate["bbox"] == baseline["bbox"]
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.0


def test_t2203_nt428mj_political_public_facade_preserves_backend_parity():
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()

    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_nt428mj_page94_political_candidates(
            pdf_bytes, "t2203-2025", language,
        )
        actual = extract_t2203_nt428mj_page94_political_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )

        assert len(actual) == len(expected) == 3
        for baseline, alternate in zip(expected, actual, strict=True):
            assert alternate["field_id"] == baseline["field_id"]
            assert alternate["description"] == baseline["description"]
            assert alternate["value_type"] == baseline["value_type"]
            assert alternate["bbox"] == baseline["bbox"]
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.0


def test_t2203_nt428mj_dividend_destination_preserves_backend_parity():
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()

    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_nt428mj_page94_dividend_candidate(
            pdf_bytes, "t2203-2025", language,
        )
        actual = extract_t2203_nt428mj_page94_dividend_candidate(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )

        assert len(actual) == len(expected) == 1
        baseline, alternate = expected[0], actual[0]
        assert alternate["field_id"] == baseline["field_id"]
        assert alternate["description"] == baseline["description"]
        assert alternate["value_type"] == baseline["value_type"]
        assert alternate["bbox"] == baseline["bbox"]
        assert max(abs(a - b) for a, b in zip(
            baseline["label_bbox"], alternate["label_bbox"], strict=True,
        )) <= 2.0


def test_t2203_nu428mj_dividend_destination_preserves_backend_parity():
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()

    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        baseline = extract_t2203_nu428mj_page100_dividend_candidate(
            pdf_bytes, "t2203-2025", language,
        )
        alternate = extract_t2203_nu428mj_page100_dividend_candidate(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )
        assert alternate["field_id"] == baseline["field_id"]
        assert alternate["description"] == baseline["description"]
        assert alternate["value_type"] == baseline["value_type"]
        assert alternate["bbox"] == baseline["bbox"]
        assert max(abs(a - b) for a, b in zip(
            baseline["label_bbox"], alternate["label_bbox"], strict=True,
        )) <= 2.0


def test_t2203_yt428mj_medical_public_facade_preserves_backend_parity():
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()

    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_yt428mj_page93_medical_candidates(
            pdf_bytes, "t2203-2025", language,
        )
        actual = extract_t2203_yt428mj_page93_medical_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )
        assert len(actual) == len(expected) == 3
        for baseline, alternate in zip(expected, actual, strict=True):
            assert alternate["field_id"] == baseline["field_id"]
            assert alternate["description"] == baseline["description"]
            assert alternate["value_type"] == baseline["value_type"]
            assert alternate["bbox"] == baseline["bbox"]
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.0


def test_t2203_yt428mj_tax_table_public_facade_preserves_backend_parity():
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()

    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_yt428mj_tax_table_candidates(
            pdf_bytes, "t2203-2025", language,
        )
        actual = extract_t2203_yt428mj_tax_table_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )
        assert len(expected) == len(actual) == 20
        for baseline, alternate in zip(expected, actual, strict=True):
            assert alternate["field_id"] == baseline["field_id"]
            assert alternate["description"] == baseline["description"]
            assert alternate["value_type"] == baseline["value_type"]
            assert alternate["bbox"] == baseline["bbox"]
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.1


def test_t2203_western_table_public_facade_preserves_backend_parity():
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()

    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_western_table_candidates(
            pdf_bytes, "t2203-2025", language,
        )
        actual = extract_t2203_western_table_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )
        assert len(actual) == len(expected) == 30
        for baseline, alternate in zip(expected, actual, strict=True):
            assert alternate["field_id"] == baseline["field_id"]
            assert alternate["description"] == baseline["description"]
            assert alternate["value_type"] == baseline["value_type"]
            assert max(abs(a - b) for a, b in zip(
                baseline["bbox"], alternate["bbox"], strict=True,
            )) <= 0.001
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.1


def test_t2203_caregiver_worksheets_preserve_backend_parity_all_jurisdictions():
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()
    jurisdictions = ("NL", "PE", "NS", "NB", "MB", "NU")

    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        for jurisdiction in jurisdictions:
            expected = extract_t2203_nl428_caregiver_candidates(
                pdf_bytes, "t2203-2025", language, jurisdiction=jurisdiction,
            )
            actual = extract_t2203_nl428_caregiver_candidates(
                pdf_bytes, "t2203-2025", language, jurisdiction=jurisdiction,
                backend=backend,
            )
            assert len(actual) == len(expected) == 13
            for baseline, alternate in zip(expected, actual, strict=True):
                assert alternate["field_id"] == baseline["field_id"]
                assert alternate["description"] == baseline["description"]
                assert alternate["value_type"] == baseline["value_type"]
                assert alternate["bbox"] == baseline["bbox"]
                assert max(abs(a - b) for a, b in zip(
                    baseline["label_bbox"], alternate["label_bbox"], strict=True,
                )) <= 2.1


def test_t2203_disability_self_worksheets_preserve_backend_parity_all_jurisdictions():
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()
    jurisdictions = ("NL", "PE", "NS", "NB", "ON", "BC", "NU")

    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        for jurisdiction in jurisdictions:
            expected = extract_t2203_nl428_disability_self_candidates(
                pdf_bytes, "t2203-2025", language, jurisdiction=jurisdiction,
            )
            actual = extract_t2203_nl428_disability_self_candidates(
                pdf_bytes, "t2203-2025", language, jurisdiction=jurisdiction,
                backend=backend,
            )
            assert len(actual) == len(expected) == 4
            for baseline, alternate in zip(expected, actual, strict=True):
                assert alternate["field_id"] == baseline["field_id"]
                assert alternate["description"] == baseline["description"]
                assert alternate["value_type"] == baseline["value_type"]
                assert alternate["bbox"] == baseline["bbox"]
                assert max(abs(a - b) for a, b in zip(
                    baseline["label_bbox"], alternate["label_bbox"], strict=True,
                )) <= 2.0


def test_t2203_disability_transfer_worksheets_preserve_backend_parity_all_jurisdictions():
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()
    jurisdictions = ("NL", "PE", "NS", "NB", "BC", "NU")

    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        for jurisdiction in jurisdictions:
            expected = extract_t2203_nl428_disability_transfer_candidates(
                pdf_bytes, "t2203-2025", language, jurisdiction=jurisdiction,
            )
            actual = extract_t2203_nl428_disability_transfer_candidates(
                pdf_bytes, "t2203-2025", language, jurisdiction=jurisdiction,
                backend=backend,
            )
            assert len(actual) == len(expected) == 9
            for baseline, alternate in zip(expected, actual, strict=True):
                assert alternate["field_id"] == baseline["field_id"]
                assert alternate["description"] == baseline["description"]
                assert alternate["value_type"] == baseline["value_type"]
                assert alternate["bbox"] == baseline["bbox"]
                assert max(abs(a - b) for a, b in zip(
                    baseline["label_bbox"], alternate["label_bbox"], strict=True,
                )) <= 2.0


def test_t2203_medical_worksheets_preserve_backend_parity_all_jurisdictions():
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()
    jurisdictions = ("NL", "PE", "NS", "NB", "ON", "MB", "BC")

    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        for jurisdiction in jurisdictions:
            expected = extract_t2203_nl428_medical_candidates(
                pdf_bytes, "t2203-2025", language, jurisdiction=jurisdiction,
            )
            actual = extract_t2203_nl428_medical_candidates(
                pdf_bytes, "t2203-2025", language, jurisdiction=jurisdiction,
                backend=backend,
            )
            expected_count = 10 if jurisdiction == "ON" else 13
            assert len(actual) == len(expected) == expected_count
            for baseline, alternate in zip(expected, actual, strict=True):
                assert alternate["field_id"] == baseline["field_id"]
                assert alternate["description"] == baseline["description"]
                assert alternate["value_type"] == baseline["value_type"]
                assert alternate["bbox"] == baseline["bbox"]
                assert max(abs(a - b) for a, b in zip(
                    baseline["label_bbox"], alternate["label_bbox"], strict=True,
                )) <= 2.0


def test_t2203_ns428mj_dividend_destination_preserves_backend_parity():
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()

    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_ns428mj_dividend_destination_candidate(
            pdf_bytes, "t2203-2025", language,
        )
        actual = extract_t2203_ns428mj_dividend_destination_candidate(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )
        assert len(actual) == len(expected) == 1
        baseline, alternate = expected[0], actual[0]
        assert alternate["field_id"] == baseline["field_id"]
        assert alternate["description"] == baseline["description"]
        assert alternate["value_type"] == baseline["value_type"]
        assert alternate["bbox"] == baseline["bbox"]
        assert max(abs(a - b) for a, b in zip(
            baseline["label_bbox"], alternate["label_bbox"], strict=True,
        )) <= 2.0


def test_t2203_sk428mj_dividend_destination_preserves_backend_parity():
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()

    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_sk428mj_page66_dividend_destination(
            pdf_bytes, "t2203-2025", language,
        )
        actual = extract_t2203_sk428mj_page66_dividend_destination(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )
        assert len(actual) == len(expected) == 1
        baseline, alternate = expected[0], actual[0]
        assert alternate["field_id"] == baseline["field_id"]
        assert alternate["description"] == baseline["description"]
        assert alternate["value_type"] == baseline["value_type"]
        assert alternate["bbox"] == baseline["bbox"]
        assert max(abs(a - b) for a, b in zip(
            baseline["label_bbox"], alternate["label_bbox"], strict=True,
        )) <= 2.0


def test_t2203_central_58040_public_facade_preserves_backend_parity():
    from cra_forms.static_layout import extract_t2203_central_58040_candidate

    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()
    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_central_58040_candidate(
            pdf_bytes, "t2203-2025", language,
        )
        actual = extract_t2203_central_58040_candidate(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )
        assert len(actual) == len(expected) == 1
        for key in ("field_id", "description", "value_type", "page_index", "decimal_divider_x"):
            assert actual[0][key] == expected[0][key]
        assert actual[0]["coordinate_space"] == "page_top_left_points"
        assert max(abs(a - b) for a, b in zip(
            expected[0]["bbox"], actual[0]["bbox"], strict=True,
        )) <= 0.001
        assert max(abs(a - b) for a, b in zip(
            expected[0]["label_bbox"], actual[0]["label_bbox"], strict=True,
        )) <= 2.0


def test_t2203_nu428mj_page100_candidates_preserve_backend_parity():
    from cra_forms.static_layout import extract_t2203_nu428mj_page100_candidates

    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()
    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_nu428mj_page100_candidates(
            pdf_bytes, "t2203-2025", language,
        )
        actual = extract_t2203_nu428mj_page100_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )
        assert len(actual) == len(expected) == 17
        for baseline, alternate in zip(expected, actual, strict=True):
            for key in ("field_id", "description", "value_type", "page_index", "decimal_divider_x"):
                assert alternate[key] == baseline[key]
            assert alternate["coordinate_space"] == "page_top_left_points"
            assert max(abs(a - b) for a, b in zip(
                baseline["bbox"], alternate["bbox"], strict=True,
            )) <= 0.001
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.0


def test_t2203_central_58600_public_facade_preserves_backend_parity():
    from cra_forms.static_layout import extract_t2203_central_58600_candidates

    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()
    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_central_58600_candidates(
            pdf_bytes, "t2203-2025", language,
        )
        actual = extract_t2203_central_58600_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )
        assert len(actual) == len(expected) == 2
        for baseline, alternate in zip(expected, actual, strict=True):
            for key in ("field_id", "description", "value_type", "page_index", "decimal_divider_x"):
                assert alternate[key] == baseline[key]
            assert alternate["coordinate_space"] == "page_top_left_points"
            assert max(abs(a - b) for a, b in zip(
                baseline["bbox"], alternate["bbox"], strict=True,
            )) <= 0.001
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.0


def test_t2203_territorial_optional_rows_preserve_backend_parity():
    from cra_forms.static_layout import extract_t2203_territorial_optional_rows

    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()
    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_territorial_optional_rows(
            pdf_bytes, "t2203-2025", language,
        )
        actual = extract_t2203_territorial_optional_rows(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )
        assert len(actual) == len(expected) == 13
        for baseline, alternate in zip(expected, actual, strict=True):
            for key in ("field_id", "description", "value_type", "page_index", "decimal_divider_x"):
                assert alternate[key] == baseline[key]
            assert alternate["coordinate_space"] == "page_top_left_points"
            assert max(abs(a - b) for a, b in zip(
                baseline["bbox"], alternate["bbox"], strict=True,
            )) <= 0.001
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.0


def test_t2203_western_special_rows_preserve_backend_parity():
    from cra_forms.static_layout import extract_t2203_western_special_rows

    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()
    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_western_special_rows(
            pdf_bytes, "t2203-2025", language,
        )
        actual = extract_t2203_western_special_rows(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )
        assert len(actual) == len(expected) == 17
        for baseline, alternate in zip(expected, actual, strict=True):
            for key in ("field_id", "description", "value_type", "page_index", "decimal_divider_x"):
                assert alternate[key] == baseline[key]
            assert alternate["coordinate_space"] == "page_top_left_points"
            assert max(abs(a - b) for a, b in zip(
                baseline["bbox"], alternate["bbox"], strict=True,
            )) <= 0.001
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.0



def test_pypdf_and_pdfplumber_replace_pymupdf_widget_label_inspection():
    root = Path(__file__).parents[1]
    cases = (
        ("t4sum", "en", "t4sum-fill-26e.pdf",
         "form1.Page1.Border.MiddleFields.AmountEnclosed.AmountEnclosed", "Internal use only"),
        ("t4sum", "fr", "t4sum-fill-26f.pdf",
         "form1.Page1.Border.MiddleFields.AmountEnclosed.AmountEnclosed", "Internal use only"),
        ("t4asum", "en", "t4asum-fill-25e.pdf",
         "form1.Page1.Totals.AmountEnclosed.AmountEnclosed", "Agency use only"),
        ("t4asum", "fr", "t4asum-fill-25f.pdf",
         "form1.Page1.Totals.AmountEnclosed.AmountEnclosed", "Agency use only"),
    )
    for form_id, language, filename, expected_path, printed_label in cases:
        pdf_path = root / "data/sources/t1-inputs" / form_id / language / filename
        reader = PdfReader(pdf_path)
        page = reader.pages[0]
        matches = []
        for annotation_ref in page.get("/Annots", []):
            annotation = annotation_ref.get_object()
            parts = []
            current = annotation
            while current is not None:
                if current.get("/T") is not None:
                    parts.append(str(current["/T"]).split("[")[0])
                parent = current.get("/Parent")
                current = parent.get_object() if parent is not None else None
            field_path = ".".join(reversed(parts))
            if "AmountEnclosed" in field_path:
                matches.append((field_path, tuple(float(value) for value in annotation["/Rect"])))
        assert len(matches) == 1
        field_path, (x0, y0, x1, y1) = matches[0]
        assert field_path == expected_path
        assert _field_accounting_reason(field_path) == "cra_internal_use_not_taxpayer_input"
        widget_top = float(page.mediabox.height) - y1
        with pdfplumber.open(pdf_path) as document:
            labels = document.pages[0].search(printed_label, regex=False)
        assert len(labels) == 1
        label = labels[0]
        assert label["bottom"] <= widget_top
        assert widget_top - label["bottom"] <= 12
        assert label["x1"] > x0 and label["x0"] < x1


def test_t2203_on428_line23_destination_preserves_backend_parity():
    from cra_forms.static_layout import extract_t2203_on428_line23_destination_candidate

    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()
    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_on428_line23_destination_candidate(
            pdf_bytes, "t2203-2025", language,
        )
        actual = extract_t2203_on428_line23_destination_candidate(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )
        assert len(actual) == len(expected) == 1
        for key in ("field_id", "description", "value_type", "page_index", "decimal_divider_x"):
            assert actual[0][key] == expected[0][key]
        assert actual[0]["coordinate_space"] == "page_top_left_points"
        assert max(abs(a - b) for a, b in zip(
            expected[0]["bbox"], actual[0]["bbox"], strict=True,
        )) <= 0.001
        assert max(abs(a - b) for a, b in zip(
            expected[0]["label_bbox"], actual[0]["label_bbox"], strict=True,
        )) <= 2.0


def test_t2203_on428_page47_candidates_preserve_backend_parity():
    from cra_forms.static_layout import extract_t2203_on428_page47_candidates

    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()
    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_on428_page47_candidates(
            pdf_bytes, "t2203-2025", language,
        )
        actual = extract_t2203_on428_page47_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )
        assert len(actual) == len(expected) == 17
        for baseline, alternate in zip(expected, actual, strict=True):
            for key in ("field_id", "description", "value_type", "page_index", "decimal_divider_x"):
                assert alternate[key] == baseline[key]
            assert alternate["coordinate_space"] == "page_top_left_points"
            assert max(abs(a - b) for a, b in zip(
                baseline["bbox"], alternate["bbox"], strict=True,
            )) <= 0.001
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.0


def test_t2203_ns428_adjustments_preserve_backend_parity():
    from cra_forms.static_layout import extract_t2203_ns428_adjustment_candidates

    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()
    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_ns428_adjustment_candidates(
            pdf_bytes, "t2203-2025", language,
        )
        actual = extract_t2203_ns428_adjustment_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )
        assert len(actual) == len(expected) == 5
        for baseline, alternate in zip(expected, actual, strict=True):
            for key in ("field_id", "description", "value_type", "page_index", "decimal_divider_x"):
                assert alternate[key] == baseline[key]
            assert alternate["coordinate_space"] == "page_top_left_points"
            assert max(abs(a - b) for a, b in zip(
                baseline["bbox"], alternate["bbox"], strict=True,
            )) <= 0.001
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.0


def test_t2203_ab428mj_prior_page_candidates_preserve_backend_parity():
    from cra_forms.static_layout import extract_t2203_ab428mj_prior_page_candidates

    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()
    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_ab428mj_prior_page_candidates(
            pdf_bytes, "t2203-2025", language,
        )
        actual = extract_t2203_ab428mj_prior_page_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )
        assert len(actual) == len(expected) == 3
        for baseline, alternate in zip(expected, actual, strict=True):
            for key in ("field_id", "description", "value_type", "page_index", "decimal_divider_x"):
                assert alternate[key] == baseline[key]
            assert alternate["coordinate_space"] == "page_top_left_points"
            assert max(abs(a - b) for a, b in zip(
                baseline["bbox"], alternate["bbox"], strict=True,
            )) <= 0.001
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.0


def test_t2203_ns428_low_income_preserves_backend_parity():
    from cra_forms.static_layout import extract_t2203_ns428_low_income_candidates

    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()
    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_ns428_low_income_candidates(
            pdf_bytes, "t2203-2025", language,
        )
        actual = extract_t2203_ns428_low_income_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )
        assert len(actual) == len(expected) == 13
        for baseline, alternate in zip(expected, actual, strict=True):
            for key in ("field_id", "description", "value_type", "page_index", "decimal_divider_x"):
                assert alternate[key] == baseline[key]
            assert alternate["coordinate_space"] == "page_top_left_points"
            assert max(abs(a - b) for a, b in zip(
                baseline["bbox"], alternate["bbox"], strict=True,
            )) <= 0.001
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.0


def test_t2203_ns428_page32_preserves_backend_parity():
    from cra_forms.static_layout import extract_t2203_ns428_page32_candidates

    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()
    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_ns428_page32_candidates(
            pdf_bytes, "t2203-2025", language,
        )
        actual = extract_t2203_ns428_page32_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )
        assert len(actual) == len(expected) == 18
        for baseline, alternate in zip(expected, actual, strict=True):
            for key in ("field_id", "description", "value_type", "page_index", "decimal_divider_x"):
                assert alternate[key] == baseline[key]
            assert alternate["coordinate_space"] == "page_top_left_points"
            assert max(abs(a - b) for a, b in zip(
                baseline["bbox"], alternate["bbox"], strict=True,
            )) <= 0.001
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.0


def test_t2203_nss2mj_page33_preserves_backend_parity():
    from cra_forms.static_layout import extract_t2203_nss2mj_page33_candidates

    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()
    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_nss2mj_page33_candidates(
            pdf_bytes, "t2203-2025", language,
        )
        actual = extract_t2203_nss2mj_page33_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )
        assert len(actual) == len(expected) == 15
        for baseline, alternate in zip(expected, actual, strict=True):
            for key in ("field_id", "description", "value_type", "page_index", "decimal_divider_x"):
                assert alternate[key] == baseline[key]
            assert alternate["coordinate_space"] == "page_top_left_points"
            assert max(abs(a - b) for a, b in zip(
                baseline["bbox"], alternate["bbox"], strict=True,
            )) <= 0.001
            # PDFium reports slightly tighter font bounds for one marker on line 7.
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.1


def test_t2203_central_s11_subtotals_use_intrinsic_geometry_backends():
    from cra_forms.static_layout import extract_t2203_central_s11mj_subtotals

    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()
    page_columns = {
        4: ((1, "NL", 338.75, 396.5), (2, "PE", 434.75, 492.5), (3, "NS", 530.75, 588.5)),
        6: ((7, "NB", 338.75, 396.5), (8, "ON", 434.75, 492.5), (9, "MB", 530.75, 588.5)),
        10: ((10, "YT", 338.75, 396.5), (11, "NT", 434.75, 492.5), (12, "NU", 530.75, 588.5)),
    }
    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        for page_index, columns in page_columns.items():
            preceding = [{
                "field_id": f"fixture:{code}:amount", "page_index": page_index,
                "value_type": "decimal", "bbox": [left + 1, 120, right - 1, 132],
            } for _, code, left, right in columns]
            expected = extract_t2203_central_s11mj_subtotals(
                pdf_bytes, "t2203-2025", language, preceding, page_index=page_index,
            )
            actual = extract_t2203_central_s11mj_subtotals(
                pdf_bytes, "t2203-2025", language, preceding, page_index=page_index,
                backend=backend,
            )
            assert len(expected[0]) == len(actual[0]) == 3
            assert [rule["rule_text"] for rule in actual[1]] == [rule["rule_text"] for rule in expected[1]]
            for baseline, alternate in zip(expected[0], actual[0], strict=True):
                assert alternate["field_id"] == baseline["field_id"]
                assert alternate["description"] == baseline["description"]
                assert alternate["bbox"] == baseline["bbox"]
                assert alternate["coordinate_space"] == "page_top_left_points"
                assert max(abs(a - b) for a, b in zip(
                    baseline["label_bbox"], alternate["label_bbox"], strict=True,
                )) <= 2.0


def test_t2203_western_subtotals_use_intrinsic_geometry_backends():
    from cra_forms.static_layout import (
        extract_t2203_western_additional_inputs,
        extract_t2203_western_subtotals,
        extract_t2203_western_table_candidates,
    )

    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()
    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        table = extract_t2203_western_table_candidates(pdf_bytes, "t2203-2025", language)
        additional, _ = extract_t2203_western_additional_inputs(pdf_bytes, "t2203-2025", language)
        expected = extract_t2203_western_subtotals(
            pdf_bytes, "t2203-2025", language, [*table, *additional],
        )
        actual = extract_t2203_western_subtotals(
            pdf_bytes, "t2203-2025", language, [*table, *additional], backend=backend,
        )
        assert len(expected[0]) == len(actual[0]) == 6
        assert len(expected[1]) == len(actual[1]) == 6
        assert [rule["rule_id"] for rule in actual[1]] == [rule["rule_id"] for rule in expected[1]]
        assert [rule["rule_text"] for rule in actual[1]] == [rule["rule_text"] for rule in expected[1]]
        for baseline, alternate in zip(expected[0], actual[0], strict=True):
            assert alternate["field_id"] == baseline["field_id"]
            assert alternate["description"] == baseline["description"]
            assert alternate["bbox"] == baseline["bbox"]
            assert alternate["coordinate_space"] == "page_top_left_points"
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.0


def test_t2203_political_worksheets_use_intrinsic_geometry_backends():
    from cra_forms.static_layout import extract_t2203_nl428_political_candidates

    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()
    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        for jurisdiction in ("NL", "PE", "NB", "BC"):
            expected = extract_t2203_nl428_political_candidates(
                pdf_bytes, "t2203-2025", language, jurisdiction=jurisdiction,
            )
            actual = extract_t2203_nl428_political_candidates(
                pdf_bytes, "t2203-2025", language, jurisdiction=jurisdiction, backend=backend,
            )
            assert len(expected) == len(actual) == 12
            for baseline, alternate in zip(expected, actual, strict=True):
                assert alternate["field_id"] == baseline["field_id"]
                assert alternate["description"] == baseline["description"]
                assert alternate["bbox"] == baseline["bbox"]
                assert alternate["coordinate_space"] == "page_top_left_points"
                assert max(abs(a - b) for a, b in zip(
                    baseline["label_bbox"], alternate["label_bbox"], strict=True,
                )) <= 2.0


def test_t2203_nb428_family_income_uses_intrinsic_geometry_backends():
    from cra_forms.static_layout import extract_t2203_nb428_family_income_candidates

    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()
    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_nb428_family_income_candidates(pdf_bytes, "t2203-2025", language)
        actual = extract_t2203_nb428_family_income_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )
        assert len(expected) == len(actual) == 11
        for baseline, alternate in zip(expected, actual, strict=True):
            assert alternate["field_id"] == baseline["field_id"]
            assert alternate["description"] == baseline["description"]
            assert alternate["bbox"] == baseline["bbox"]
            assert alternate["coordinate_space"] == "page_top_left_points"
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.0


def test_t2203_nb428_low_income_uses_intrinsic_geometry_backends():
    from cra_forms.static_layout import extract_t2203_nb428_low_income_candidates

    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()
    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_nb428_low_income_candidates(pdf_bytes, "t2203-2025", language)
        actual = extract_t2203_nb428_low_income_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )
        assert len(expected) == len(actual) == 13
        for baseline, alternate in zip(expected, actual, strict=True):
            assert alternate["field_id"] == baseline["field_id"]
            assert alternate["description"] == baseline["description"]
            assert alternate["bbox"] == baseline["bbox"]
            assert alternate["coordinate_space"] == "page_top_left_points"
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.0


def test_t2203_nb428_tax_payable_uses_intrinsic_geometry_backends():
    from cra_forms.static_layout import extract_t2203_nb428_tax_payable_candidates

    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()
    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_nb428_tax_payable_candidates(pdf_bytes, "t2203-2025", language)
        actual = extract_t2203_nb428_tax_payable_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )
        assert len(expected) == len(actual) == 11
        for baseline, alternate in zip(expected, actual, strict=True):
            assert alternate["field_id"] == baseline["field_id"]
            assert alternate["description"] == baseline["description"]
            assert alternate["bbox"] == baseline["bbox"]
            assert alternate["coordinate_space"] == "page_top_left_points"
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.0


def test_t2203_ns428_family_income_uses_intrinsic_geometry_backends():
    from cra_forms.static_layout import extract_t2203_ns428_family_income_candidates

    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()
    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_ns428_family_income_candidates(pdf_bytes, "t2203-2025", language)
        actual = extract_t2203_ns428_family_income_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )
        assert len(expected) == len(actual) == 11
        for baseline, alternate in zip(expected, actual, strict=True):
            assert alternate["field_id"] == baseline["field_id"]
            assert alternate["description"] == baseline["description"]
            assert alternate["bbox"] == baseline["bbox"]
            assert alternate["coordinate_space"] == "page_top_left_points"
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.0


def test_t2203_nls2mj_uses_intrinsic_geometry_backends():
    from cra_forms.static_layout import extract_t2203_nls2mj_candidates

    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()
    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_nls2mj_candidates(pdf_bytes, "t2203-2025", language)
        actual = extract_t2203_nls2mj_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )
        assert len(expected) == len(actual) == 12
        for baseline, alternate in zip(expected, actual, strict=True):
            assert alternate["field_id"] == baseline["field_id"]
            assert alternate["description"] == baseline["description"]
            assert alternate["bbox"] == baseline["bbox"]
            assert alternate["coordinate_space"] == "page_top_left_points"
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.0


def test_t2203_nls11mj_uses_intrinsic_geometry_backends():
    from cra_forms.static_layout import extract_t2203_nls11mj_candidates

    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()
    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_nls11mj_candidates(pdf_bytes, "t2203-2025", language)
        actual = extract_t2203_nls11mj_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )
        assert len(expected) == len(actual) == 19
        for baseline, alternate in zip(expected, actual, strict=True):
            assert alternate["field_id"] == baseline["field_id"]
            assert alternate["description"] == baseline["description"]
            assert alternate["bbox"] == baseline["bbox"]
            assert alternate["coordinate_space"] == "page_top_left_points"
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.0


def test_t2203_age_dependant_worksheets_use_intrinsic_geometry_backends():
    from cra_forms.static_layout import extract_t2203_nl428_worksheet_page19_candidates

    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()
    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        for jurisdiction in ("NL", "PE", "NU"):
            expected = extract_t2203_nl428_worksheet_page19_candidates(
                pdf_bytes, "t2203-2025", language, jurisdiction=jurisdiction,
            )
            actual = extract_t2203_nl428_worksheet_page19_candidates(
                pdf_bytes, "t2203-2025", language, jurisdiction=jurisdiction, backend=backend,
            )
            assert len(expected) == len(actual) == 21
            for baseline, alternate in zip(expected, actual, strict=True):
                assert alternate["field_id"] == baseline["field_id"]
                assert alternate["description"] == baseline["description"]
                assert alternate["bbox"] == baseline["bbox"]
                assert alternate["coordinate_space"] == "page_top_left_points"
                assert max(abs(a - b) for a, b in zip(
                    baseline["label_bbox"], alternate["label_bbox"], strict=True,
                )) <= 2.0


def test_t2203_on428mj_worksheet_uses_intrinsic_geometry_backends():
    from cra_forms.static_layout import extract_t2203_on428mj_worksheet_page52_candidates

    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()
    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_on428mj_worksheet_page52_candidates(pdf_bytes, "t2203-2025", language)
        actual = extract_t2203_on428mj_worksheet_page52_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )
        assert len(expected) == len(actual) == 21
        for baseline, alternate in zip(expected, actual, strict=True):
            assert alternate["field_id"] == baseline["field_id"]
            assert alternate["description"] == baseline["description"]
            assert alternate["bbox"] == baseline["bbox"]
            assert alternate["coordinate_space"] == "page_top_left_points"
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.0


def test_t2203_pe428_tax_table_uses_intrinsic_geometry_backends():
    from cra_forms.static_layout import extract_t2203_pe428_tax_table_candidates

    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()
    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_pe428_tax_table_candidates(pdf_bytes, "t2203-2025", language)
        actual = extract_t2203_pe428_tax_table_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )
        assert len(expected) == len(actual) == 22
        for baseline, alternate in zip(expected, actual, strict=True):
            assert alternate["field_id"] == baseline["field_id"]
            assert alternate["description"] == baseline["description"]
            assert alternate["bbox"] == baseline["bbox"]
            assert alternate["coordinate_space"] == "page_top_left_points"
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.0


def test_t2203_ns428_tax_table_uses_intrinsic_geometry_backends():
    from cra_forms.static_layout import extract_t2203_ns428_tax_table_candidates

    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()
    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_ns428_tax_table_candidates(pdf_bytes, "t2203-2025", language)
        actual = extract_t2203_ns428_tax_table_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )
        assert len(expected) == len(actual) == 21
        for baseline, alternate in zip(expected, actual, strict=True):
            assert alternate["field_id"] == baseline["field_id"]
            assert alternate["description"] == baseline["description"]
            assert alternate["bbox"] == baseline["bbox"]
            assert alternate["coordinate_space"] == "page_top_left_points"
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.0


def test_t2203_on428_tax_table_uses_intrinsic_geometry_backends():
    from cra_forms.static_layout import extract_t2203_on428_tax_table_candidates

    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()
    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_on428_tax_table_candidates(pdf_bytes, "t2203-2025", language)
        actual = extract_t2203_on428_tax_table_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )
        assert len(expected) == len(actual) == 21
        for baseline, alternate in zip(expected, actual, strict=True):
            assert alternate["field_id"] == baseline["field_id"]
            assert alternate["description"] == baseline["description"]
            assert alternate["bbox"] == baseline["bbox"]
            assert alternate["coordinate_space"] == "page_top_left_points"
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.0


def test_t2203_mb428_tax_table_uses_intrinsic_geometry_backends():
    from cra_forms.static_layout import extract_t2203_mb428mj_tax_table_candidates

    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()
    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_mb428mj_tax_table_candidates(pdf_bytes, "t2203-2025", language)
        actual = extract_t2203_mb428mj_tax_table_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )
        assert len(expected) == len(actual) == 14
        for baseline, alternate in zip(expected, actual, strict=True):
            assert alternate["field_id"] == baseline["field_id"]
            assert alternate["description"] == baseline["description"]
            assert alternate["bbox"] == baseline["bbox"]
            assert alternate["coordinate_space"] == "page_top_left_points"
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.0


def test_t2203_sk428_tax_table_uses_intrinsic_geometry_backends():
    from cra_forms.static_layout import extract_t2203_sk428mj_tax_table_candidates

    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    backend = PdfiumBackend()
    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        expected = extract_t2203_sk428mj_tax_table_candidates(pdf_bytes, "t2203-2025", language)
        actual = extract_t2203_sk428mj_tax_table_candidates(
            pdf_bytes, "t2203-2025", language, backend=backend,
        )
        assert len(expected) == len(actual) == 14
        for baseline, alternate in zip(expected, actual, strict=True):
            assert alternate["field_id"] == baseline["field_id"]
            assert alternate["description"] == baseline["description"]
            assert alternate["bbox"] == baseline["bbox"]
            assert alternate["coordinate_space"] == "page_top_left_points"
            assert max(abs(a - b) for a, b in zip(
                baseline["label_bbox"], alternate["label_bbox"], strict=True,
            )) <= 2.0
