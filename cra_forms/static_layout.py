"""Conservative layout evidence helpers for static, non-interactive CRA PDFs."""

from __future__ import annotations

import re
from typing import Any

import pymupdf
from .static_layout_pdfplumber import extract_t2203_part1_candidates as _extract_t2203_part1_pdfplumber
from .static_layout_pdfplumber import extract_t2203_part2_candidates as _extract_t2203_part2_pdfplumber
from .static_layout_pdfplumber import extract_t2203_nl428_first_page_candidates as _extract_t2203_nl428_page1_pdfplumber
from .static_layout_pdfplumber import extract_t2203_nl428_tax_table_candidates as _extract_t2203_nl428_table_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_nl428_second_page_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_nl428_third_page_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_nls2mj_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_nls11mj_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_nl428_worksheet_page19_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_on428mj_worksheet_page52_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_pe428_tax_table_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_ns428_tax_table_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_on428_tax_table_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_mb428mj_tax_table_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_sk428mj_tax_table_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_nb428_tax_table_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_yt428mj_tax_table_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_nb428_family_income_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_nb428_low_income_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_nb428_tax_payable_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_ns428_family_income_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_ns428_adjustments_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_ns428_low_income_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_ns428_page32_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_nss2mj_page33_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_nss11mj_page34_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_ns428mj_page35_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_nb428mj_page43_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_nl428_caregiver_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_nl428_disability_self_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_nl428_disability_transfer_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_nl428_medical_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_nl428_dividend_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_ns428mj_dividend_destination_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_bc428mj_donations_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_three_column_table_pdfplumber
from .static_layout_pdfplumber import _attach_t2203_territorial_optional_aliases_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_central_58600_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_western_special_rows_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_western_credit_block_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_lettered_credit_fields_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_credit_rate_bases_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_central_s11mj_subtotals_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_western_subtotals_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_central_58040_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_political_candidates_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_on428_line23_destination_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_on428_page47_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_on428mj_minimum_tax_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_on428mj_health_premium_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_sk428mj_tax_payable_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_sk428mj_dependent_children_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_sks2mj_page68_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_sks12mj_page70_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_sk428mj_page71_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_sk428mj_page72_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_sk428mj_page73_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_sks11mj_page69_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_sk428mj_page66_dividend_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_ab428mj_prior_page_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_nu428mj_page100_dividend_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_nt428mj_page94_dividend_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_bc428mj_page83_political_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_nu428mj_page100_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_ab428mj_page80_medical_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_ab428mj_page81_supplemental_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_nt428mj_page94_political_pdfplumber
from .static_layout_pdfplumber import _extract_t2203_yt428mj_page93_medical_pdfplumber


def extract_t2203_part1_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Use the permissive PDFPlumber backend for the T2203 Part 1 grid."""
    return _extract_t2203_part1_pdfplumber(pdf_bytes, edition_id, language)


def extract_t2203_part2_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Use the permissive PDFPlumber backend for the T2203 Part 2 grid."""
    return _extract_t2203_part2_pdfplumber(pdf_bytes, edition_id, language)




def extract_t2203_nl428_first_page_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Use PDFPlumber for the NL428MJ summary inputs."""
    return _extract_t2203_nl428_page1_pdfplumber(pdf_bytes, edition_id, language)


def extract_t2203_nl428_first_page_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve the NL428MJ first-page transfer and calculation directions."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NL428MJ rule extraction requires an official language")
    by_line: dict[str, list[str]] = {}
    for candidate in candidates:
        if candidate.get("extraction_method") != "t2203-nl428mj-summary-v1":
            continue
        by_line.setdefault(candidate["printed_identifier"], []).append(candidate["field_id"])
    for line_id in ("1", "16", "17", "18", "19", "20", "21", "22", "23", "24", "25", "26", "27"):
        if line_id not in by_line:
            raise ValueError(f"T2203 NL428MJ rule target line {line_id} is missing")

    part_label = "NL428MJ Part 4" if language == "en" else "Partie 4 du formulaire NL428MJ"
    texts = {
        "line16-from-lines2-8": (
            "If you completed lines 2 to 8 for a column above, enter the amount from line 8 on line 16 and continue at line 17."
            if language == "en" else
            "Si vous avez rempli les lignes 2 à 8 pour une colonne ci-dessus, inscrivez le montant de la ligne 8 à la ligne 16 et continuez à la ligne 17."
        ),
        "line16-from-lines9-15": (
            "If you completed lines 9 to 15 for a column above, enter the amount from line 15 on line 16 and continue at line 17."
            if language == "en" else
            "Si vous avez rempli les lignes 9 à 15 pour une colonne ci-dessus, inscrivez le montant de la ligne 15 à la ligne 16 et continuez à la ligne 17."
        ),
        "line18": "Line 16 plus line 17" if language == "en" else "Ligne 16 plus ligne 17",
        "line19": (
            "Newfoundland and Labrador non-refundable tax credits from line D in the NL column in Part 3 of your Form T2203"
            if language == "en" else
            "Crédits d'impôt non remboursables de Terre-Neuve-et-Labrador selon la ligne D de la colonne NL de la partie 3 de votre formulaire T2203"
        ),
        "line20": (
            "Newfoundland and Labrador dividend tax credit (use Worksheet NL428MJ)"
            if language == "en" else
            "Crédit d'impôt de Terre-Neuve-et-Labrador pour dividendes (utilisez la feuille de travail NL428MJ)"
        ),
        "line21": (
            "Amount from line 40427 of your return × 60% ="
            if language == "en" else
            "Montant de la ligne 40427 de votre déclaration × 60 % ="
        ),
        "line22": "Add lines 19 to 21." if language == "en" else "Additionnez les lignes 19 à 21.",
        "line23": (
            'Line 18 minus line 22 (if negative, enter "0")'
            if language == "en" else
            'Ligne 18 moins ligne 22 (si négatif, inscrivez « 0 »)'
        ),
        "line24": (
            "Amount from line 14 of Part 7 of Form T691 × 60% ="
            if language == "en" else
            "Montant de la ligne 14 de la partie 7 du formulaire T691 × 60 % ="
        ),
        "line25": "Line 23 plus line 24" if language == "en" else "Ligne 23 plus ligne 24",
        "line26": (
            "Percentage of income allocated to NL in Part 1 of your Form T2203"
            if language == "en" else
            "Pourcentage du revenu alloué à NL de la partie 1 de votre formulaire T2203"
        ),
        "line27": (
            "Line 25 multiplied by the percentage from line 26"
            if language == "en" else
            "Ligne 25 multipliée par le pourcentage de la ligne 26"
        ),
    }
    by_line["21"].sort(key=lambda value: 0 if ":21:0:" in value else 1)
    by_line["24"].sort(key=lambda value: 0 if ":24:0:" in value else 1)

    def make_rule(
        key: str, rule_line: str, inputs: list[str], outputs: list[str], source_key: str,
    ) -> dict[str, Any]:
        source_text = texts[source_key]
        return {
            "rule_id": f"T2203:{edition_id}:nl428mj:{key}",
            "rule_kind": "calculation_instruction",
            "rule_text": source_text,
            "logic_status": "written_only",
            "extraction_method": "t2203-nl428mj-summary-v1",
            "source_page_index": 13,
            "input_field_ids": inputs,
            "output_field_ids": outputs,
            "evidence": {"part_label": part_label, "printed_line": rule_line,
                         "localized_source_text": source_text},
        }

    table_by_line: dict[str, list[str]] = {}
    for candidate in candidates:
        if candidate.get("extraction_method") == "t2203-nl428mj-tax-table-v1":
            table_by_line.setdefault(candidate["printed_identifier"], []).append(candidate["field_id"])
    line = lambda key: by_line[key][0]
    return [
        make_rule("line16-from-lines2-8", "16", table_by_line.get("8", []), [line("16")], "line16-from-lines2-8"),
        make_rule("line16-from-lines9-15", "16", table_by_line.get("15", []), [line("16")], "line16-from-lines9-15"),
        make_rule("line18-sum", "18", [line("16"), line("17")], [line("18")], "line18"),
        make_rule("line19-source-transfer", "19", [], [line("19")], "line19"),
        make_rule("line20-source-transfer", "20", [], [line("20")], "line20"),
        make_rule("line21-sixty-percent", "21", [by_line["21"][0]], [by_line["21"][1]], "line21"),
        make_rule("line22-sum", "22", [line("19"), line("20"), by_line["21"][1]], [line("22")], "line22"),
        make_rule("line23-zero-floor", "23", [line("18"), line("22")], [line("23")], "line23"),
        make_rule("line24-sixty-percent", "24", [by_line["24"][0]], [by_line["24"][1]], "line24"),
        make_rule("line25-sum", "25", [line("23"), by_line["24"][1]], [line("25")], "line25"),
        make_rule("line26-source-transfer", "26", [], [line("26")], "line26"),
        make_rule("line27-allocation", "27", [line("25"), line("26")], [line("27")], "line27"),
    ]




def extract_t2203_nl428_tax_table_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Use PDFPlumber for the NL428MJ progressive-tax table cells."""
    return _extract_t2203_nl428_table_pdfplumber(pdf_bytes, edition_id, language)


def extract_t2203_nl428_tax_table_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Link each bracket column's printed subtraction and multiplication steps."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NL428MJ rule extraction requires an official language")
    rows = {
        "2": ("Amount from line 1" if language == "en" else "Montant de la ligne 1"),
        "4": ("Line 2 minus line 3 (cannot be negative)" if language == "en"
              else "Ligne 2 moins ligne 3 (ne peut pas être négatif)"),
        "6": ("Line 4 multiplied by the percentage from line 5" if language == "en"
              else "Ligne 4 multipliée par le pourcentage de la ligne 5"),
        "8": ("Line 6 plus line 7" if language == "en" else "Ligne 6 plus ligne 7"),
        "9": ("Amount from line 1" if language == "en" else "Montant de la ligne 1"),
        "11": ("Line 9 minus line 10 (cannot be negative)" if language == "en"
               else "Ligne 9 moins ligne 10 (ne peut pas être négatif)"),
        "13": ("Line 11 multiplied by the percentage from line 12" if language == "en"
               else "Ligne 11 multipliée par le pourcentage de la ligne 12"),
        "15": ("Line 13 plus line 14" if language == "en" else "Ligne 13 plus ligne 14"),
    }
    by_identity = {(c["printed_identifier"], c["occurrence"]): c["field_id"] for c in candidates}
    rules: list[dict[str, Any]] = []
    for occurrence in range(4):
        for line_id, source_text in rows.items():
            previous = {"4": "2", "6": "4", "8": "6", "11": "9", "13": "11", "15": "13"}.get(line_id)
            inputs = []
            if line_id in {"2", "9"}:
                inputs.append(f"T2203:{edition_id}:line:1:1:decimal")
            elif previous:
                inputs.append(by_identity[(previous, occurrence)])
            output = by_identity[(line_id, occurrence)]
            rules.append({
                "rule_id": f"T2203:{edition_id}:nl428mj:table-line{line_id}-column{occurrence+1}",
                "rule_kind": "calculation_instruction", "rule_text": source_text,
                "logic_status": "written_only", "extraction_method": "t2203-nl428mj-tax-table-v1",
                "source_page_index": 13, "input_field_ids": inputs, "output_field_ids": [output],
                "evidence": {"printed_line": line_id, "column": occurrence+1,
                             "localized_source_text": source_text},
            })
    return rules


def extract_t2203_nl428_second_page_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Use PDFPlumber for NL428MJ continuation-page fields."""
    return _extract_t2203_nl428_second_page_pdfplumber(pdf_bytes, edition_id, language)


def extract_t2203_nl428_second_page_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
    all_candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve NL428MJ continuation transfers and calculations as written-only rules."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NL428MJ rule extraction requires an official language")
    page15 = {c["printed_identifier"]: {} for c in candidates}
    for candidate in candidates:
        page15[candidate["printed_identifier"]][candidate["occurrence"]] = candidate["field_id"]
    by_printed: dict[str, list[str]] = {}
    page14_fields: dict[str, str] = {}
    for candidate in all_candidates:
        if candidate.get("extraction_method") == "t2203-nl428mj-summary-v1":
            page14_fields[candidate["printed_identifier"]] = candidate["field_id"]
    texts = {
        "line28": "Amount from line 27 of the previous page" if language == "en" else "Montant de la ligne 27 de la page précédente",
        "line29-sum": ("Total of amounts from lines 58315, 58316, 58320, 58330, and 58360 in the NL column in Part 3 of your Form T2203" if language == "en" else "Total des montants selon les lignes 58315, 58316, 58320, 58330 et 58360 de la colonne NL de la partie 3 de votre formulaire T2203"),
        "line29-rate": "× 8.7% =" if language == "en" else "× 8,7 % =",
        "line30": "Newfoundland and Labrador dividend tax credit from line 20 above" if language == "en" else "Crédit d'impôt de Terre-Neuve-et-Labrador pour dividendes selon la ligne 20 ci-dessus",
        "line31": "Line 29 plus line 30" if language == "en" else "Ligne 29 plus ligne 30",
        "line33": "Percentage from line 26" if language == "en" else "Pourcentage de la ligne 26",
        "line34": "Line 32 minus line 33" if language == "en" else "Ligne 32 moins ligne 33",
        "line35": "Line 31 multiplied by the percentage from line 34" if language == "en" else "Ligne 31 multipliée par le pourcentage de la ligne 34",
        "line36": 'Line 28 minus line 35 (if negative, enter "0")' if language == "en" else 'Ligne 28 moins ligne 35 (si négatif, inscrivez « 0 »)',
        "line37": "Provincial foreign tax credit (complete Form T2036)" if language == "en" else "Crédit provincial pour impôt étranger (remplissez le formulaire T2036)",
        "line38": 'Line 36 minus line 37 (if negative, enter "0")' if language == "en" else 'Ligne 36 moins ligne 37 (si négatif, inscrivez « 0 »)',
        "line40": ("Newfoundland and Labrador political contribution tax credit (use Worksheet NL428MJ) (maximum $500)" if language == "en" else "Crédit d'impôt de Terre-Neuve-et-Labrador pour contributions politiques (utilisez la feuille de travail NL428MJ) (maximum 500 $)"),
        "line41": 'Line 38 minus line 40 (if negative, enter "0")' if language == "en" else 'Ligne 38 moins ligne 40 (si négatif, inscrivez « 0 »)',
        "line42": "Direct equity tax credit (complete Form T1272)" if language == "en" else "Crédit d'impôt pour placements directs en capital de risque (remplissez le formulaire T1272)",
        "line43": 'Line 41 minus line 42 (if negative, enter "0")' if language == "en" else 'Ligne 41 moins ligne 42 (si négatif, inscrivez « 0 »)',
        "line44": "Resort property investment tax credit (complete Form T1297)" if language == "en" else "Crédit d'impôt pour investissement dans un centre de villégiature (remplissez le formulaire T1297)",
        "line45": 'Line 43 minus line 44 (if negative, enter "0")' if language == "en" else 'Ligne 43 moins ligne 44 (si négatif, inscrivez « 0 »)',
        "line47": ("Unused Newfoundland and Labrador venture capital tax credit from your most recent notice of assessment or reassessment" if language == "en" else "Crédit d'impôt pour capital de risque de Terre-Neuve-et-Labrador inutilisé selon votre dernier avis de cotisation ou de nouvelle cotisation"),
        "line48": "Line 46 plus line 47" if language == "en" else "Ligne 46 plus ligne 47",
        "line49": 'Line 45 minus line 48 (if negative, enter "0")' if language == "en" else 'Ligne 45 moins ligne 48 (si négatif, inscrivez « 0 »)',
    }
    rules: list[dict[str, Any]] = []
    def add(key: str, inputs: list[str], outputs: list[str], printed_line: str):
        source_text = texts[key]
        rules.append({
            "rule_id": f"T2203:{edition_id}:nl428mj-page15:{key}",
            "rule_kind": "calculation_instruction", "rule_text": source_text,
            "logic_status": "written_only", "extraction_method": "t2203-nl428mj-page15-v1",
            "source_page_index": 14, "input_field_ids": inputs, "output_field_ids": outputs,
            "condition_text": (
                "Review pending: printed codes 61750 (line 39) and 61820 (line 46) occupy the apparent amount regions; neither is mapped as writable."
                if key == "line48" and language == "en" else
                "Révision requise : les codes imprimés 61750 (ligne 39) et 61820 (ligne 46) occupent les zones de montant apparentes; aucun n'est mappé comme valeur inscriptible."
                if key == "line48" else None
            ),
            "evidence": {"printed_line": printed_line, "localized_source_text": source_text},
        })
    part3_ids = [next(c["field_id"] for c in all_candidates
                      if c["field_id"].startswith(f"T2203:{edition_id}:line_column:{code}.1:"))
                 for code in ("58315", "58316", "58320", "58330", "58360")]
    add("line28", [page14_fields["27"]], [page15["28"][0]], "28")
    add("line29-sum", part3_ids, [page15["29"][0]], "29")
    add("line29-rate", [page15["29"][0]], [page15["29"][1]], "29")
    add("line30", [page14_fields["20"]], [page15["30"][0]], "30")
    add("line31", [page15["29"][1], page15["30"][0]], [page15["31"][0]], "31")
    add("line33", [page14_fields["26"]], [page15["33"][0]], "33")
    add("line34", [page15["33"][0]], [page15["34"][0], page15["34"][1]], "34")
    add("line35", [page15["31"][0], page15["34"][1]], [page15["35"][0]], "35")
    add("line36", [page15["28"][0], page15["35"][0]], [page15["36"][0]], "36")
    add("line37", [], [page15["37"][0]], "37")
    add("line38", [page15["36"][0], page15["37"][0]], [page15["38"][0]], "38")
    add("line40", [], [page15["40"][0]], "40")
    add("line41", [page15["38"][0], page15["40"][0]], [page15["41"][0]], "41")
    add("line42", [], [page15["42"][0]], "42")
    add("line43", [page15["41"][0], page15["42"][0]], [page15["43"][0]], "43")
    add("line44", [], [page15["44"][0]], "44")
    add("line45", [page15["43"][0], page15["44"][0]], [page15["45"][0]], "45")
    add("line47", [], [page15["47"][0]], "47")
    add("line48", [page15["47"][0]], [page15["48"][0]], "48")
    add("line49", [page15["45"][0], page15["48"][0]], [page15["49"][0]], "49")
    return rules


def extract_t2203_nl428_third_page_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Use PDFPlumber for NL428MJ low-income-reduction cells."""
    return _extract_t2203_nl428_third_page_pdfplumber(pdf_bytes, edition_id, language)


def extract_t2203_nl428_third_page_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
    prior_candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Retain low-income-reduction directions without executing their arithmetic."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NL428MJ rule extraction requires an official language")
    ids: dict[str, dict[int, str]] = {}
    for candidate in candidates:
        ids.setdefault(candidate["printed_identifier"], {})[candidate["occurrence"]] = candidate["field_id"]
    line49 = next(c["field_id"] for c in prior_candidates
                  if c["field_id"] == f"T2203:{edition_id}:nl428mj-page15:line:49:0:decimal")
    previous_line49 = next(c["field_id"] for c in prior_candidates
                            if c["field_id"] == f"T2203:{edition_id}:nl428mj-page15:line:49:0:decimal")
    source = {
        "line50": ("Amount from line 108 of your spouse's or common-law partner's Form NL428 or line 72 of Form NL428MJ" if language == "en" else "Montant de la ligne 108 du formulaire NL428 de votre époux ou conjoint de fait ou de la ligne 72 du formulaire NL428MJ"),
        "line51": 'Line 49 minus line 50 (if negative, enter "0")' if language == "en" else 'Ligne 49 moins ligne 50 (si négatif, inscrivez « 0 »)',
        "line52": "Net income from line 23600 of the return" if language == "en" else "Revenu net de la ligne 23600 de votre déclaration",
        "line53": "Total of the universal child care benefit (UCCB) repayment" if language == "en" else "Total du remboursement de la prestation universelle pour la garde d'enfants",
        "line54": "Line 52 plus line 53" if language == "en" else "Ligne 52 plus ligne 53",
        "line55": "Total of the UCCB income (line 11700 of the return)" if language == "en" else "Total du revenu de la PUGE (ligne 11700 de la déclaration)",
        "line56": 'Line 54 minus line 55 (if negative, enter "0")' if language == "en" else 'Ligne 54 moins ligne 55 (si négatif, inscrivez « 0 »)',
        "line57": "Add the amounts from line 56 of columns 1 and 2" if language == "en" else "Additionnez les montants de la ligne 56 des colonnes 1 et 2",
        "line58": "Amount from line 51 above" if language == "en" else "Montant de la ligne 51 ci-dessus",
        "line62": "Add lines 59 to 61." if language == "en" else "Additionnez les lignes 59 à 61.",
        "line63": "Amount from line 57 above" if language == "en" else "Montant de la ligne 57 ci-dessus",
        "line64": ("If you claimed an amount on line 60 or line 61, enter $40,460; if not, enter $23,928." if language == "en" else "Si vous avez demandé un montant à la ligne 60 ou ligne 61, inscrivez 40 460 $; sinon inscrivez 23 928 $."),
        "line65": 'Line 63 minus line 64 (if negative, enter "0")' if language == "en" else 'Ligne 63 moins ligne 64 (si négatif, inscrivez « 0 »)',
        "line67": "Line 65 multiplied by the percentage from line 66" if language == "en" else "Ligne 65 multipliée par le pourcentage de la ligne 66",
        "line68": 'Line 62 minus line 67 (if negative, enter "0")' if language == "en" else 'Ligne 62 moins ligne 67 (si négatif, inscrivez « 0 »)',
        "line69": 'Line 58 minus line 68 (if negative, enter "0")' if language == "en" else 'Ligne 58 moins ligne 68 (si négatif, inscrivez « 0 »)',
        "line70": "Amount from line 68 above" if language == "en" else "Montant de la ligne 68 ci-dessus",
        "line71": "Amount from line 49 of the previous page" if language == "en" else "Montant de la ligne 49 à la page précédente",
        "line72": 'Line 70 minus line 71 (if negative, enter "0")' if language == "en" else 'Ligne 70 moins ligne 71 (si négatif, inscrivez « 0 »)',
    }
    rules: list[dict[str, Any]] = []
    def add(key: str, inputs: list[str], outputs: list[str], line: str,
            condition_text: str | None = None, rule_suffix: str | None = None) -> None:
        text = source[key]
        rules.append({
            "rule_id": f"T2203:{edition_id}:nl428mj-page16:{rule_suffix or key}",
            "rule_kind": "calculation_instruction", "rule_text": text,
            "logic_status": "written_only", "extraction_method": "t2203-nl428mj-page16-v1",
            "source_page_index": 15, "input_field_ids": inputs, "output_field_ids": outputs,
            "condition_text": condition_text,
            "evidence": {"printed_line": line, "localized_source_text": text},
        })
    add("line50", [], [ids["50"][0]], "50",
        "Source is spouse/common-law partner Form NL428 line 108 or Form NL428MJ line 72; these external fields are not mapped here." if language == "en" else "La source est la ligne 108 du formulaire NL428 ou la ligne 72 du formulaire NL428MJ de l'époux/conjoint; ces champs externes ne sont pas mappés ici.")
    add("line51", [line49, ids["50"][0]], [ids["51"][0]], "51")
    add("line52", [], [ids["52"][0], ids["52"][1]], "52")
    add("line53", [], [ids["53"][0], ids["53"][1]], "53")
    add("line54", [ids["52"][0], ids["53"][0]], [ids["54"][0]], "54", rule_suffix="line54-column1")
    add("line54", [ids["52"][1], ids["53"][1]], [ids["54"][1]], "54", rule_suffix="line54-column2")
    add("line55", [], [ids["55"][0], ids["55"][1]], "55")
    add("line56", [ids["54"][0], ids["55"][0]], [ids["56"][0]], "56", rule_suffix="line56-column1")
    add("line56", [ids["54"][1], ids["55"][1]], [ids["56"][1]], "56", rule_suffix="line56-column2")
    add("line57", [ids["56"][0], ids["56"][1]], [ids["57"][0]], "57")
    add("line58", [ids["51"][0]], [ids["58"][0]], "58")
    add("line62", [ids["59"][0], ids["60"][0], ids["61"][0]], [ids["62"][0]], "62")
    add("line63", [ids["57"][0]], [ids["63"][0]], "63")
    add("line64", [], [ids["64"][0]], "64",
        "Enter $40,460 if line 60 or 61 is claimed; otherwise enter $23,928." if language == "en" else "Inscrire 40 460 $ si un montant est demandé à la ligne 60 ou 61; sinon inscrire 23 928 $.")
    add("line65", [ids["63"][0], ids["64"][0]], [ids["65"][0]], "65")
    add("line67", [ids["65"][0]], [ids["67"][0]], "67",
        "The printed applicable rate on line 66 is 16%; it is a fixed source constant, not a writable candidate." if language == "en" else "Le taux applicable imprimé à la ligne 66 est de 16 %; il s'agit d'une constante fixe, pas d'une valeur inscriptible.")
    add("line68", [ids["62"][0], ids["67"][0]], [ids["68"][0]], "68")
    add("line69", [ids["58"][0], ids["68"][0]], [ids["69"][0]], "69")
    add("line70", [ids["68"][0]], [ids["70"][0]], "70")
    add("line71", [previous_line49], [ids["71"][0]], "71")
    add("line72", [ids["70"][0], ids["71"][0]], [ids["72"][0]], "72")
    return rules


def extract_t2203_nls2mj_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Use PDFPlumber for NL(S2)MJ amount cells."""
    return _extract_t2203_nls2mj_pdfplumber(pdf_bytes, edition_id, language)


def extract_t2203_nls2mj_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
    all_candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve NL(S2)MJ spouse-transfer arithmetic and the line-58640 destination."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NL(S2)MJ rules require an official language")
    ids = {c["printed_identifier"]: c["field_id"] for c in candidates}
    destination = next(c["field_id"] for c in all_candidates
                       if c["field_id"] == f"T2203:{edition_id}:line_column:58640.1:0:decimal")
    source = {
        "line1": "Enter the amount from line 58080 of their Form NL428." if language == "en" else "Inscrivez le montant de la ligne 58080 de son formulaire NL428.",
        "line2": "Enter the amount from line 58360 of their Form NL428." if language == "en" else "Inscrivez le montant de la ligne 58360 de son formulaire NL428.",
        "line3": "Enter the amount from line 58440 of their Form NL428." if language == "en" else "Inscrivez le montant de la ligne 58440 de son formulaire NL428.",
        "line4": "Enter the provincial amount designated to you from their forms T2202, TL11A, or TL11C." if language == "en" else "Inscrivez le montant provincial qui vous est désigné selon ses formulaires T2202, TL11A ou TL11C.",
        "line5": "Add lines 1 to 4." if language == "en" else "Additionnez les lignes 1 à 4.",
        "line6": "Enter the amount from line 26000 of their return on line 6 if it is $44,192 or less." if language == "en" else "Inscrivez le montant de la ligne 26000 de sa déclaration à la ligne 6 s'il est de 44 192 $ ou moins.",
        "line7": "Amount from line 58040 of their Form NL428" if language == "en" else "Montant de la ligne 58040 de son formulaire NL428",
        "line8": "Amount from line 35 of their Form NL428" if language == "en" else "Montant de la ligne 35 de son formulaire NL428",
        "line9": "Amount from line 58560 of their Form NL428" if language == "en" else "Montant de la ligne 58560 de son formulaire NL428",
        "line10": "Add lines 7 to 9." if language == "en" else "Additionnez les lignes 7 à 9.",
        "line11": 'Line 6 minus line 10 (if negative, enter "0")' if language == "en" else 'Ligne 6 moins ligne 10 (si négatif, inscrivez « 0 »)',
        "line12": 'Line 5 minus line 11 (if negative, enter "0")' if language == "en" else 'Ligne 5 moins ligne 11 (si négatif, inscrivez « 0 »)',
        "transfer": "Enter this amount on line 58640 in the NL column in Part 3 of your Form T2203." if language == "en" else "Inscrivez ce montant à la ligne 58640 de la colonne NL de la partie 3 de votre formulaire T2203.",
    }
    rules = []
    def add(key: str, inputs: list[str], outputs: list[str], line: str,
            condition: str | None = None) -> None:
        text = source[key]
        rules.append({
            "rule_id": f"T2203:{edition_id}:nls2mj:{key}", "rule_kind": "calculation_instruction",
            "rule_text": text, "logic_status": "written_only", "extraction_method": "t2203-nls2mj-page17-v1",
            "source_page_index": 16, "input_field_ids": inputs, "output_field_ids": outputs,
            "condition_text": condition,
            "evidence": {"printed_line": line, "localized_source_text": text},
        })
    external = "Spouse values are sourced from the spouse's Form NL428 and are not fields in this T2203 artifact." if language == "en" else "Les valeurs de l'époux proviennent de son formulaire NL428 et ne sont pas des champs de cet artefact T2203."
    for n in ("1", "2", "3", "4", "7", "8", "9"):
        add(f"line{n}", [], [ids[n]], n, external)
    add("line5", [ids[n] for n in ("1", "2", "3", "4")], [ids["5"]], "5")
    add("line6", [], [ids["6"]], "6",
        ("If taxable income is over $44,192, use the applicable NL428 line 8 or 15 amount divided by the printed 8.7% rate." if language == "en" else "Si le revenu imposable dépasse 44 192 $, utiliser le montant applicable de la ligne 8 ou 15 du formulaire NL428 divisé par le taux imprimé de 8,7 %.") + (" The alternative source values are external." if language == "en" else " Les autres valeurs sources sont externes."))
    add("line10", [ids[n] for n in ("7", "8", "9")], [ids["10"]], "10")
    add("line11", [ids["6"], ids["10"]], [ids["11"]], "11")
    add("line12", [ids["5"], ids["11"]], [ids["12"]], "12")
    add("transfer", [ids["12"]], [destination], "12")
    return rules


def extract_t2203_nls11mj_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Use PDFPlumber for NL(S11)MJ student-amount cells."""
    return _extract_t2203_nls11mj_pdfplumber(pdf_bytes, edition_id, language)


def extract_t2203_nls11mj_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
    all_candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve NL(S11)MJ transfer and calculation directions as written-only rules."""
    if language not in {"en","fr"}: raise ValueError("T2203 NL(S11)MJ rules require an official language")
    ids={}
    for c in candidates: ids.setdefault(c["printed_identifier"],{})[c["occurrence"]]=c["field_id"]
    def find_id(field_id): return next(c["field_id"] for c in all_candidates if c["field_id"]==field_id)
    dest58560=find_id(f"T2203:{edition_id}:line_column:58560.1:0:decimal")
    dest58600=find_id(f"T2203:{edition_id}:line_column:58600.1:0:decimal")
    dest_nls2=f"T2203:{edition_id}:nls2mj:line:4:0:decimal"
    source={
      "line1":"Enter your unused federal tuition, education, and textbook amounts from your 2024 notice of assessment" if language=="en" else "Inscrivez votre montant fédéral inutilisé des frais de scolarité, du montant relatif aux études et du montant pour manuels selon votre avis de cotisation",
      "line2":"Enter the amount from line 8 of your federal Schedule 11." if language=="en" else "Inscrivez le montant de la ligne 8 de votre annexe 11 fédérale.",
      "line3":"Number of months from line 32010 of your federal Schedule 11 × $60 =" if language=="en" else "Nombre de mois selon la ligne 32010 de votre annexe 11 fédérale × 60 $ =",
      "line4":"Number of months from line 32020 of your federal Schedule 11 × $200 =" if language=="en" else "Nombre de mois selon la ligne 32020 de votre annexe 11 fédérale × 200 $ =",
      "line5":"Add lines 2 to 4." if language=="en" else "Additionnez les lignes 2 à 4.",
      "line6":"Line 1 plus line 5" if language=="en" else "Ligne 1 plus ligne 5",
      "line7":"As the student, enter the amount from line 26000 of your return on line 7 if it is $44,192 or less." if language=="en" else "En tant qu'étudiant, inscrivez le montant de la ligne 26000 de votre déclaration à la ligne 7 s'il est de 44 192 $ ou moins.",
      "line8":"Enter the amount from Subtotal (S11)MJ in the NL column in Part 3 of Form T2203." if language=="en" else "Inscrivez le montant du total partiel (S11)MJ de la colonne NL de la partie 3 du formulaire T2203.",
      "line9":'Line 7 minus line 8 (if negative, enter "0")' if language=="en" else 'Ligne 7 moins ligne 8 (si négatif, inscrivez « 0 »)',
      "line10":"Enter whichever is less: amount from line 1 or line 9." if language=="en" else "Inscrivez le montant le moins élevé : ligne 1 ou ligne 9.",
      "line11":"Line 9 minus line 10" if language=="en" else "Ligne 9 moins ligne 10",
      "line12":"Enter whichever is less: amount from line 5 or line 11." if language=="en" else "Inscrivez le montant le moins élevé : ligne 5 ou ligne 11.",
      "line13":"Line 10 plus line 12" if language=="en" else "Ligne 10 plus ligne 12",
      "line14":"Amount from line 5 above" if language=="en" else "Montant de la ligne 5 ci-dessus",
      "line15":"Amount from line 12 above" if language=="en" else "Montant de la ligne 12 ci-dessus",
      "line16":'Line 14 minus line 15 (if negative, enter "0")' if language=="en" else 'Ligne 14 moins ligne 15 (si négatif, inscrivez « 0 »)',
      "line17":"Enter the provincial amount the student is transferring to a designated person as shown on their Tuition and Enrolment Certificate (cannot be more than the amount at line 16)." if language=="en" else "Inscrivez le montant provincial que l'étudiant transfère à une personne désignée comme indiqué sur leur certificat pour frais de scolarité et d'inscription (ne peut pas dépasser le montant de la ligne 16).",
      "transfer13":"If you are the student, enter the amount from line 13 on line 58560 in the NL column in Part 3 of your Form T2203." if language=="en" else "Si vous êtes l'étudiant, inscrivez le montant de la ligne 13 à la ligne 58560 de la colonne NL de la partie 3 de votre formulaire T2203.",
      "transfer17-part3":"Enter the amount from line 17 on line 58600 in the NL column in Part 3 of your Form T2203" if language=="en" else "Inscrivez le montant de la ligne 17 à la ligne 58600 de la colonne NL de la partie 3 de votre formulaire T2203",
      "transfer17-nls2":"or on line 4 of your Schedule NL(S2)MJ." if language=="en" else "ou à la ligne 4 de votre annexe NL(S2)MJ.",
    }
    rules=[]
    def add(key,inputs,outputs,line,condition=None):
        text=source[key]
        rules.append({"rule_id":f"T2203:{edition_id}:nls11mj:{key}","rule_kind":"calculation_instruction",
          "rule_text":text,"logic_status":"written_only","extraction_method":"t2203-nls11mj-page18-v1",
          "source_page_index":17,"input_field_ids":inputs,"output_field_ids":outputs,
          "condition_text":condition,"evidence":{"printed_line":line,"localized_source_text":text}})
    for n in ("1","2"):
        add(f"line{n}",[],[ids[n][0]],n,"External amount from federal assessment/Schedule 11." if language=="en" else "Montant externe provenant de l'avis fédéral/de l'annexe 11.")
    add("line3",[ids["3"][0]],[ids["3"][1]],"3",
        "If you ticked box 32005 of your federal Schedule 11, do not complete line 3." if language=="en" else "Si vous avez coché la case 32005 de votre annexe 11 fédérale, ne remplissez pas la ligne 3.")
    add("line4",[ids["4"][0]],[ids["4"][1]],"4",
        ("If you ticked box 32005 of your federal Schedule 11, instead complete line 4 by adding the months from lines 32010 and 32020 (maximum 12); multiply by the printed $200 factor. Arithmetic is not executed." if language=="en" else "Si vous avez coché la case 32005 de votre annexe 11 fédérale, remplissez plutôt la ligne 4 en additionnant les mois des lignes 32010 et 32020 (maximum de 12); multiplier par le facteur imprimé de 200 $. Le calcul n'est pas exécuté."))
    add("line5",[ids["2"][0],ids["3"][1],ids["4"][1]],[ids["5"][0]],"5")
    add("line6",[ids["1"][0],ids["5"][0]],[ids["6"][0]],"6")
    add("line7",[],[ids["7"][0]],"7",
        "If it is more than $44,192, enter the result of the following calculation: amount from line 8 or 15, whichever applies, of Form NL428MJ in Part 4 of Form T2203 divided by 8.7%." if language=="en" else "S'il est plus de 44 192 $, inscrivez le résultat du calcul suivant : montant de la ligne 8 ou 15, selon le cas, du formulaire NL428MJ de la partie 4 de votre formulaire T2203 divisé par 8,7 %.")
    add("line8",[],[ids["8"][0]],"8","Source is the printed Subtotal (S11)MJ in Part 3." if language=="en" else "Source : total partiel (S11)MJ imprimé dans la partie 3.")
    add("line9",[ids["7"][0],ids["8"][0]],[ids["9"][0]],"9")
    add("line10",[ids["1"][0],ids["9"][0]],[ids["10"][0]],"10")
    add("line11",[ids["9"][0],ids["10"][0]],[ids["11"][0]],"11")
    add("line12",[ids["5"][0],ids["11"][0]],[ids["12"][0]],"12")
    add("line13",[ids["10"][0],ids["12"][0]],[ids["13"][0]],"13")
    add("transfer13",[ids["13"][0]],[dest58560],"13",
        "If you are the student, enter this amount on line 58560." if language=="en" else "Si vous êtes l'étudiant, inscrivez ce montant à la ligne 58560.")
    add("line14",[ids["5"][0]],[ids["14"][0]],"14",
        "(maximum $5,000)" if language=="en" else "(maximum 5 000 $)")
    add("line15",[ids["12"][0]],[ids["15"][0]],"15")
    add("line16",[ids["14"][0],ids["15"][0]],[ids["16"][0]],"16")
    add("line17",[],[ids["17"][0]],"17","The designated transfer cannot exceed line 16." if language=="en" else "Le montant transféré à une personne désignée ne peut pas dépasser la ligne 16.")
    add("transfer17-part3",[ids["17"][0]],[dest58600],"17")
    add("transfer17-nls2",[ids["17"][0]],[dest_nls2],"17")
    return rules


def extract_t2203_nl428_worksheet_page19_candidates(
    pdf_bytes: bytes, edition_id: str, language: str, *, jurisdiction: str = "NL",
) -> list[dict[str, Any]]:
    """Use PDFPlumber for NL/PE/NU428MJ worksheet candidates."""
    return _extract_t2203_nl428_worksheet_page19_pdfplumber(
        pdf_bytes, edition_id, language, jurisdiction=jurisdiction,
    )


def extract_t2203_on428mj_worksheet_page52_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Use PDFPlumber for ON428MJ worksheet amount cells."""
    return _extract_t2203_on428mj_worksheet_page52_pdfplumber(pdf_bytes, edition_id, language)




def extract_t2203_nl428_worksheet_page19_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]], *, jurisdiction: str = "NL",
    related_candidates: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Preserve the page-19 worksheet directions without evaluating tax arithmetic."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NL428MJ worksheet rules require an official language")
    if jurisdiction not in {"NL", "PE", "ON", "NU"}:
        raise ValueError("T2203 worksheet rules support NL, PE, ON, and NU jurisdictions")
    ids={(c["section_id"],c["printed_identifier"],c["occurrence"]):c["field_id"] for c in candidates}
    source = ({
        "age2":"Amount from line 23600 of your return",
        "age4":'Line 2 minus line 3 (if negative, enter "0")',
        "age6":"Line 4 multiplied by the percentage from line 5",
        "age7":'Line 1 minus line 6 (if negative, enter "0")',
        "age_out":f"Enter this amount on line 58080 in the {jurisdiction} column in Part 3.",
        "spouse2":"Your spouse's or common-law partner's net income from line 23600 of their return",
        "eligible2":"Your eligible dependant's net income from line 23600 of their return",
        "subtract12":'Line 1 minus line 2 (if negative, enter "0")',
        "spouse_out":f"Enter this amount on line 58120 in the {jurisdiction} column in Part 3.",
        "eligible_out":(f"Enter this amount on line 58160 in the {jurisdiction} column in Part 3."
                        if jurisdiction in {"NL", "ON", "NU"} else
                        f"Enter this amount from line 3 on line 58160 in the {jurisdiction} column in Part 3."),
        "dep2":"Dependant's net income from line 23600 of their return",
        "dep3":'Line 1 minus line 2 (if negative, enter "0")',
        "dep4":f"Amount claimed for this dependant on line 58160 in the {jurisdiction} column in Part 3, if any",
        "dep5":"Allowable amount for this dependant: line 3 minus line 4 (if negative, enter \"0\")",
        "dep6":"Add the amounts from line 5 of columns 1, 2, and 3 (and others, if any)",
        "dep_out":(f"Enter this amount on line {('58185' if jurisdiction == 'ON' else '58200')} in the {jurisdiction} column in Part 3."
                   if jurisdiction in {"NL", "ON", "NU"} else
                   f"Enter this total on line 58200 in the {jurisdiction} column in Part 3."),
    } if language == "en" else {
        "age2":"Montant de la ligne 23600 de votre déclaration",
        "age4":'Ligne 2 moins ligne 3 (si négatif, inscrivez « 0 »)',
        "age6":"Ligne 4 multipliée par le pourcentage de la ligne 5",
        "age7":'Ligne 1 moins ligne 6 (si négatif, inscrivez « 0 »)',
        "age_out":f"Inscrivez ce montant à la ligne 58080 de la colonne {jurisdiction} de la partie 3.",
        "spouse2":"Revenu net de votre époux ou conjoint de fait selon la ligne 23600 de sa déclaration",
        "eligible2":"Revenu net de votre personne à charge admissible selon la ligne 23600 de sa déclaration",
        "subtract12":'Ligne 1 moins ligne 2 (si négatif, inscrivez « 0 »)',
        "spouse_out":f"Inscrivez ce montant à la ligne 58120 de la colonne {jurisdiction} de la partie 3.",
        "eligible_out":f"Inscrivez ce montant à la ligne 58160 de la colonne {jurisdiction} de la partie 3.",
        "dep2":"Revenu net de la personne à charge selon la ligne 23600 de sa déclaration",
        "dep3":'Ligne 1 moins ligne 2 (si négatif, inscrivez « 0 »)',
        "dep4":(f"Montant demandé pour cette personne à charge à la ligne 58160 de la colonne {jurisdiction} de la partie 3, si c'est le cas"
                if jurisdiction == "ON" else
                f"Montant demandé pour cette personne à charge à la ligne 58160 dans la colonne {jurisdiction} de la partie 3, si c'est le cas"),
        "dep5":"Montant admissible pour cette personne à charge : ligne 3 moins ligne 4 (si négatif, inscrivez « 0 »)",
        "dep6":"Additionnez les montants de la ligne 5 des colonnes 1, 2 et 3 (et des autres, s'il y en a)",
        "dep_out":(f"Inscrivez ce montant à la ligne {('58185' if jurisdiction == 'ON' else '58200')} de la colonne {jurisdiction} de la partie 3."
                   if jurisdiction in {"NL", "ON", "NU"} else
                   f"Inscrivez ce total à la ligne 58200 de la colonne {jurisdiction} de la partie 3."),
    })
    by_section={}
    for (section,step,occ),field_id in ids.items():
        by_section.setdefault(section,{})[(step,occ)]=field_id
    definitions=[]
    for key,step in (("age2","2"),("age4","4"),("age6","6"),("age7","7")):
        definitions.append((key,"58080",[],[by_section["58080"][(step,0)]],"58080"))
    definitions.append(("age_out","58080",[by_section["58080"][("7",0)]],[],"58080"))
    for section,key,outkey in (("58120","spouse2","spouse_out"),("58160","eligible2","eligible_out")):
        fields=by_section[section]
        definitions.extend([(key,section,[],[fields[("2",0)]],section),
            ("subtract12",section,[fields[("2",0)]],[fields[("3",0)]],section),
            (outkey,section,[fields[("3",0)]],[],section)])
    caregiver_section = "58185" if jurisdiction == "ON" else "58200"
    for occ in range(3):
        fields=by_section[caregiver_section]
        definitions.extend([
            ("dep2",caregiver_section,[],[fields[("2",occ)]],caregiver_section),
            ("dep3",caregiver_section,[fields[("2",occ)]],[fields[("3",occ)]],caregiver_section),
            ("dep4",caregiver_section,[],[fields[("4",occ)]],caregiver_section),
            ("dep5",caregiver_section,[fields[("3",occ)],fields[("4",occ)]],[fields[("5",occ)]],caregiver_section),
        ])
    definitions.extend([("dep6",caregiver_section,[by_section[caregiver_section][("5",i)] for i in range(3)],
                         [by_section[caregiver_section][("6",0)]],caregiver_section),
                        ("dep_out",caregiver_section,[by_section[caregiver_section][("6",0)]],[],caregiver_section)])
    rules=[]
    destination_lines = {"age_out": "58080", "spouse_out": "58120",
                         "eligible_out": "58160", "dep_out": "58185" if jurisdiction == "ON" else "58200"}
    for key,section,inputs,outputs,line in definitions:
        rule_text=source[key]
        destination = []
        if key in destination_lines and related_candidates:
            destination = [candidate["field_id"] for candidate in related_candidates
                if candidate.get("printed_identifier") == destination_lines[key]
                and candidate.get("evidence", {}).get("jurisdiction_heading", "").endswith(f"({jurisdiction})")]
            if len(destination) != 1:
                raise ValueError(f"T2203 {jurisdiction} worksheet line {destination_lines[key]} destination is not unique")
        fixed_constants = []
        if jurisdiction == "ON":
            if key == "age4": fixed_constants = ["$46,330", "$87,817"] if language == "en" else ["46 330 $", "87 817 $"]
            elif key == "age6": fixed_constants = ["15%"] if language == "en" else ["15 %"]
            elif key == "age7": fixed_constants = ["$6,223", "$46,330", "$87,817", "15%"] if language == "en" else ["6 223 $", "46 330 $", "87 817 $", "15 %"]
            elif key == "subtract12" and section in {"58120", "58160"}:
                fixed_constants = (["$11,905 base amount", "$10,823 maximum"] if language == "en" else
                                   ["montant de base de 11 905 $", "maximum 10 823 $"])
            elif key == "dep3": fixed_constants = ["$26,562 base amount"] if language == "en" else ["montant de base de 26 562 $"]
            elif key == "dep5": fixed_constants = ["$6,008 per dependant"] if language == "en" else ["6 008 $ par personne à charge"]
        elif jurisdiction == "NU":
            if key == "age4": fixed_constants = ["$45,522 income threshold"] if language == "en" else ["seuil de revenu de 45 522 $"]
            elif key == "age6": fixed_constants = ["15%"] if language == "en" else ["15 %"]
            elif key == "age7": fixed_constants = (["$12,303 maximum", "$127,542 high-income threshold"] if language == "en" else
                                                      ["maximum de 12 303 $", "seuil supérieur de 127 542 $"])
            elif key == "subtract12" and section in {"58120", "58160"}:
                fixed_constants = ["$19,274 base amount"] if language == "en" else ["montant de base de 19 274 $"]
            elif key == "dep3": fixed_constants = ["$14,305 base amount"] if language == "en" else ["montant de base de 14 305 $"]
            elif key == "dep4": fixed_constants = ["$5,914 maximum per dependant"] if language == "en" else ["maximum de 5 914 $ par personne à charge"]
        rules.append({"rule_id":f"T2203:{edition_id}:{jurisdiction.lower()}428mj-worksheet:{key}:{section}:{len(rules)}",
            "rule_kind":"calculation_instruction","rule_text":rule_text,"logic_status":"written_only",
            "extraction_method":f"t2203-{jurisdiction.lower()}428mj-worksheet-v1","source_page_index":51 if jurisdiction == "ON" else {"NL":18,"PE":26,"NU":103}[jurisdiction],
            "input_field_ids":inputs,"output_field_ids":[*outputs,*destination],
            "evidence":{"printed_line":line,"localized_source_text":rule_text,"fixed_constants":fixed_constants}})
    return rules


def extract_t2203_nl428_caregiver_candidates(
    pdf_bytes: bytes, edition_id: str, language: str, *, jurisdiction: str = "NL",
) -> list[dict[str, Any]]:
    """Use PDFPlumber for caregiver worksheet cells across supported provinces."""
    return _extract_t2203_nl428_caregiver_pdfplumber(pdf_bytes, edition_id, language, jurisdiction=jurisdiction)



def extract_t2203_nl428_caregiver_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]], *, jurisdiction: str = "NL",
    related_candidates: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    if language not in {"en","fr"}: raise ValueError("T2203 caregiver rules require an official language")
    if jurisdiction not in {"NL","PE","NS","NB","MB","NU"}: raise ValueError("T2203 caregiver rules support NL, PE, NS, NB, MB, and NU jurisdictions")
    text={
        "income":("Dependant's net income from line 23600 of their return" if language=="en" else
                  "Revenu net de la personne à charge selon la ligne 23600 de sa déclaration"),
        "subtract":('Line 1 minus line 2 (if negative, enter "0")' if language=="en" else
                    'Ligne 1 moins ligne 2 (si négatif, inscrivez « 0 »)'),
        "claim":(f"Amount claimed for this dependant on line 58160 in the {jurisdiction} column in Part 3, if any" if language=="en" else
                 f"Montant demandé pour cette personne à charge à la ligne 58160 dans la colonne {jurisdiction} de la partie 3, si c'est le cas"),
        "allowable":('Allowable amount for this dependant: line 3 minus line 4 (if negative, enter "0")' if language=="en" else
                     'Montant admissible pour cette personne à charge : ligne 3 moins ligne 4 (si négatif, inscrivez « 0 »)'),
        "sum":("Add the amounts from line 5 of columns 1, 2, and 3 (and others, if any)" if language=="en" else
               "Additionnez les montants de la ligne 5 des colonnes 1, 2 et 3 (et des autres, s'il y en a)"),
        "transfer":((f"Enter this total on line 58400 in the {jurisdiction} column in Part 3." if jurisdiction=="PE" else
                     f"Enter this amount on line 58400 in the {jurisdiction} column in Part 3.") if language=="en" else
                    (f"Inscrivez ce total à la ligne 58400 de la colonne {jurisdiction} de la partie 3." if jurisdiction=="PE" else
                     f"Inscrivez ce montant à la ligne 58400 de la colonne {jurisdiction} de la partie 3.")),
    }
    ids={(c["printed_identifier"],c["occurrence"]):c["field_id"] for c in candidates}
    definitions=[]
    for occ in range(3):
        definitions.extend([("income",[],[ids[("2",occ)]],"2"),
            ("subtract",[ids[("2",occ)]],[ids[("3",occ)]],"3"),
            ("claim",[],[ids[("4",occ)]],"4"),
            ("allowable",[ids[("3",occ)],ids[("4",occ)]],[ids[("5",occ)]],"5")])
    definitions.extend([("sum",[ids[("5",i)] for i in range(3)],[ids[("6",0)]],"6"),
                        ("transfer",[ids[("6",0)]],[],"6")])
    destination=[]
    if related_candidates:
        destination=[c["field_id"] for c in related_candidates
            if c.get("printed_identifier")=="58400"
            and c.get("evidence",{}).get("jurisdiction_heading","").endswith(f"({jurisdiction})")]
        if len(destination)!=1:
            matches=[(c.get("field_id"),c.get("evidence",{}).get("jurisdiction_heading"))
                     for c in related_candidates if c.get("printed_identifier")=="58400"]
            raise ValueError(f"T2203 {jurisdiction} caregiver destination is not unique: {matches}")
    return [{"rule_id":f"T2203:{edition_id}:{jurisdiction.lower()}428mj-caregiver:{key}:{i}",
        "rule_kind":"calculation_instruction","rule_text":text[key],"logic_status":"written_only",
        "extraction_method":f"t2203-{jurisdiction.lower()}428mj-caregiver-v1","source_page_index":{"NL":19,"PE":27,"NS":35,"NB":43,"MB":63,"NU":104}[jurisdiction],
        "input_field_ids":inputs,"output_field_ids":[*outputs,*(destination if key=="transfer" else [])],
        "condition_text":({"NS":("Maximum $4,898 per dependant." if language=="en" else "Maximum de 4 898 $ par personne à charge."),
                            "NB":("Maximum $5,839 per dependant." if language=="en" else "Maximum de 5 839 $ par personne à charge."),
                            "MB":("Maximum $3,605 per dependant." if language=="en" else "Maximum de 3 605 $ par personne à charge.")}.get(jurisdiction)
                           if key=="allowable" and jurisdiction in {"NS","NB","MB"} else
                           ("Maximum $5,914 per dependant." if language=="en" else "Maximum de 5 914 $ par personne à charge.")
                           if key=="allowable" and jurisdiction=="NU" else None),
        "evidence":{"printed_line":"58400","worksheet_step":step,"localized_source_text":text[key],
            "fixed_constants":["$18,575 base amount","$4,898 maximum per dependant"] if jurisdiction=="NS" else
                              ["$25,781 base amount","$5,839 maximum per dependant"] if jurisdiction=="NB" else
                              ["$15,917 base amount","$3,605 maximum per dependant"] if jurisdiction=="MB" else
                              ["$14,305 base amount","$5,914 maximum per dependant"] if jurisdiction=="NU" else []}}
        for i,(key,inputs,outputs,step) in enumerate(definitions)]


def extract_t2203_nl428_disability_self_candidates(
    pdf_bytes: bytes, edition_id: str, language: str, *, jurisdiction: str = "NL",
) -> list[dict[str, Any]]:
    """Use PDFPlumber for disability-for-self worksheet cells."""
    return _extract_t2203_nl428_disability_self_pdfplumber(pdf_bytes, edition_id, language, jurisdiction=jurisdiction)



def extract_t2203_nl428_disability_self_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]], *, jurisdiction: str = "NL",
    related_candidates: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    if language not in {"en","fr"}: raise ValueError("T2203 disability worksheet rules require an official language")
    if jurisdiction not in {"NL","PE","NS","NB","ON","BC","NU"}: raise ValueError("T2203 disability rules support NL, PE, NS, NB, ON, BC, and NU")
    text=(
        {'input':'Total child care and attendant care expenses for you, claimed by you or another person',
         'subtract5':'Line 3 minus line 4 (if negative, enter "0")',
         'subtract6':'Line 2 minus line 5 (if negative, enter "0")',
         'add7':'Line 1 plus line 6',
         'transfer':f'Enter this amount on line 58440 in the {jurisdiction} column in Part 3.'}
        if language=='en' else
        {'input':("Total des frais de garde d'enfants et de préposé aux soins pour vous demandés par vous ou par une autre personne" if jurisdiction=='PE' else
                   "Total des frais de garde d'enfants et de préposé aux soins pour vous, demandés par vous ou par une autre personne"),
         'subtract5':'Ligne 3 moins ligne 4 (si négatif, inscrivez « 0 »)',
         'subtract6':'Ligne 2 moins ligne 5 (si négatif, inscrivez « 0 »)',
         'add7':'Ligne 1 plus ligne 6',
         'transfer':f'Inscrivez ce montant à la ligne 58440 de la colonne {jurisdiction} de la partie 3.'})
    fields={c['printed_identifier']:c['field_id'] for c in candidates}
    defs=[('input',[],[fields['3']],'3'),('subtract5',[fields['3']],[fields['5']],'5'),
          ('subtract6',[fields['5']],[fields['6']],'6'),('add7',[fields['6']],[fields['7']],'7'),
          ('transfer',[fields['7']],[],'7')]
    destination=[]
    if related_candidates:
        destination=[c['field_id'] for c in related_candidates
            if c.get('printed_identifier')=='58440'
            and c.get('evidence',{}).get('jurisdiction_heading','').endswith(f"({jurisdiction})")]
        if len(destination)!=1: raise ValueError(f"T2203 {jurisdiction} disability-self destination is not unique")
    return [{'rule_id':f"T2203:{edition_id}:{jurisdiction.lower()}428mj-disability-self:{key}",
        'rule_kind':'calculation_instruction','rule_text':text[key],'logic_status':'written_only',
        'extraction_method':f't2203-{jurisdiction.lower()}428mj-disability-self-v1','source_page_index':{"NL":19,"PE":27,"NS":35,"NB":43,"ON":52,"BC":86,"NU":104}[jurisdiction],
        'input_field_ids':inputs,'output_field_ids':[*outputs,*(destination if key=='transfer' else [])],
        'condition_text':(("If under 18 on December 31, 2025: $9,699 base, $5,659 maximum, $3,285 threshold, and $15,358 cap are printed constants." if jurisdiction=='BC' else
                           "If under 18 on December 31, 2025: $7,341 base, $3,449 maximum, $2,346 threshold, and $10,790 cap are printed constants." if jurisdiction=='NS' else
                           "If under 18 on December 31, 2025; the printed maximum is $15,849." if jurisdiction=='NB' else
                           "If under 18 on December 31, 2025; $10,298 base, $6,007 maximum, $3,518 threshold, and $16,305 cap are printed constants." if jurisdiction=='ON' else
                           "The taxpayer must have been under 18 on December 31, 2025; line 2 maximum, line 4 threshold, and $10,909 cap are printed constants." if jurisdiction=='PE' else
                           "If under 18 on December 31, 2025, line 2 maximum is $26,111, line 4 threshold is $16,405, and line 7 cap is $22,319." if jurisdiction=='NU' else
                           "The taxpayer must have been under 18 on December 31, 2025; line 2 maximum, line 4 threshold, and $10,981 cap are printed constants.") if language=='en' else
                          ("Si vous aviez moins de 18 ans le 31 décembre 2025 : le montant de base de 9 699 $, le maximum de 5 659 $, le seuil de 3 285 $ et le plafond de 15 358 $ sont des constantes imprimées." if jurisdiction=='BC' else
                           "Si vous aviez moins de 18 ans le 31 décembre 2025 : le montant de base de 7 341 $, le maximum de 3 449 $, le seuil de 2 346 $ et le plafond de 10 790 $ sont des constantes imprimées." if jurisdiction=='NS' else
                           "Si vous aviez moins de 18 ans le 31 décembre 2025; le maximum imprimé est de 15 849 $." if jurisdiction=='NB' else
                           "Si vous aviez moins de 18 ans le 31 décembre 2025; le montant de base de 10 298 $, le maximum de 6 007 $, le seuil de 3 518 $ et le plafond de 16 305 $ sont des constantes imprimées." if jurisdiction=='ON' else
                           "Le contribuable doit avoir eu moins de 18 ans le 31 décembre 2025; le maximum de la ligne 2, le seuil de la ligne 4 et le plafond de 10 909 $ sont des constantes imprimées." if jurisdiction=='PE' else
                           "Si vous aviez moins de 18 ans le 31 décembre 2025 : le maximum de la ligne 2 est de 26 111 $, le seuil de la ligne 4 est de 16 405 $ et le plafond de la ligne 7 est de 22 319 $." if jurisdiction=='NU' else
                           "Le contribuable doit avoir eu moins de 18 ans le 31 décembre 2025; le maximum de la ligne 2, le seuil de la ligne 4 et le plafond de 10 981 $ sont des constantes imprimées.")),
        'evidence':{'printed_line':'58440','worksheet_step':step,'localized_source_text':text[key],
            'fixed_constants':(["$9,699 base amount","$5,659 maximum","$3,285 threshold","$15,358 maximum"] if language=="en" else
                               ["9 699 $ montant de base","5 659 $ maximum","3 285 $ seuil","15 358 $ maximum"]) if jurisdiction=="BC" else
                              ["$7,341 base amount","$3,449 maximum","$2,346 threshold","$10,790 maximum"] if jurisdiction=="NS" else
                              ["$15,849 maximum"] if jurisdiction=="NB" else
                              ["$26,111 maximum","$16,405 threshold","$22,319 cap"] if jurisdiction=="NU" else
                              ["$10,298 base amount","$6,007 maximum","$3,518 threshold","$16,305 maximum"] if jurisdiction=="ON" else []}}
        for key,inputs,outputs,step in defs]


def extract_t2203_nl428_disability_transfer_candidates(
    pdf_bytes: bytes, edition_id: str, language: str, *, jurisdiction: str = "NL",
) -> list[dict[str, Any]]:
    """Use PDFPlumber for disability-transfer worksheet cells."""
    return _extract_t2203_nl428_disability_transfer_pdfplumber(pdf_bytes, edition_id, language, jurisdiction=jurisdiction)



def extract_t2203_nl428_disability_transfer_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]], *, jurisdiction: str = "NL",
    related_candidates: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    if language not in {"en","fr"}: raise ValueError("T2203 disability-transfer rules require an official language")
    if jurisdiction not in {"NL","PE","NS","NB","BC","NU"}: raise ValueError("T2203 disability-transfer rules support NL, PE, NS, NB, BC, and NU")
    source=(
        {'step3':'Total child care and attendant care expenses for this dependant claimed by you or another person',
         'step5':'Line 3 minus line 4 (if negative, enter "0")',
         'step6':'Line 2 minus line 5 (if negative, enter "0")',
         'step7':('Line 1 plus line 6 (maximum $15,358)' if jurisdiction=='BC' else
                  'Line 1 plus line 6 (maximum $10,790)' if jurisdiction=='NS' else
                  'Line 1 plus line 6 (maximum $10,909)' if jurisdiction=='PE' else
                  'Line 1 plus line 6 (maximum $15,849)' if jurisdiction=='NB' else
                  'Line 1 plus line 6 (maximum $22,319)' if jurisdiction=='NU' else
                  'Line 1 plus line 6 (maximum $10,981)'),
         'step8':("Enter the amount from line 37 of the dependant's Form BC428." if jurisdiction=='BC' else
                  f"Enter the amount from line 29 of the dependant's Form NS428." if jurisdiction=='NS' else
                  f"Enter the amount from line 30 of the dependant's Form PE428." if jurisdiction=='PE' else
                  f"Enter the amount from line 27 of the dependant's Form NB428." if jurisdiction=='NB' else
                  "Enter the amount from line 29 of the dependant's Form NU428." if jurisdiction=='NU' else
                  "Enter the amount from line 32 of the dependant's Form NL428."),
         'step9':'Line 7 plus line 8',
         'step10':"Dependant's taxable income from line 26000 of their return",
         'step11':'Line 9 minus line 10 (if negative, enter "0")',
         'step12':'Enter whichever is less: amount from line 7 or line 11',
         'transfer':('Enter the total of allowable amounts claimed for all dependants on line 58480 in the BC column in Part 3.' if jurisdiction=='BC' else
                     f'Enter the total allowable amounts claimed for all dependants on line 58480 in the NS column in Part 3.' if jurisdiction=='NS' else
                     f'Enter this amount of allowable amounts claimed for all dependants on line 58480 in the PE column in Part 3.' if jurisdiction=='PE' else
                     'Enter the total allowable amounts claimed for all dependants on line 58480 in the NB column in Part 3.' if jurisdiction=='NB' else
                     'Enter the total allowable amounts claimed for all dependants on line 58480 in the NU column in Part 3.' if jurisdiction=='NU' else
                     'Enter the total allowable amounts claimed for all dependants on line 58480 in the NL column in Part 3.')}
        if language=='en' else
        {'step3':"Total des frais de garde d'enfants et de préposé aux soins pour cette personne à charge demandés par vous ou par une autre personne",
         'step5':'Ligne 3 moins ligne 4 (si négatif, inscrivez « 0 »)',
         'step6':'Ligne 2 moins ligne 5 (si négatif, inscrivez « 0 »)',
         'step7':('Ligne 1 plus ligne 6 (maximum 15 358 $)' if jurisdiction=='BC' else
                  'Ligne 1 plus ligne 6 (maximum 10 790 $)' if jurisdiction=='NS' else
                  'Ligne 1 plus ligne 6 (maximum 10 909 $)' if jurisdiction=='PE' else
                  'Ligne 1 plus ligne 6 (maximum 15 849 $)' if jurisdiction=='NB' else
                  'Ligne 1 plus ligne 6 (maximum 22 319 $)' if jurisdiction=='NU' else
                  'Ligne 1 plus ligne 6 (maximum 10 981 $)'),
         'step8':("Inscrivez le montant selon la ligne 37 du formulaire BC428 de la personne à charge." if jurisdiction=='BC' else
                  "Inscrivez le montant selon la ligne 29 du formulaire NS428 de la personne à charge." if jurisdiction=='NS' else
                  "Inscrivez le montant selon la ligne 30 du formulaire PE428 de la personne à charge." if jurisdiction=='PE' else
                  "Inscrivez le montant selon la ligne 27 du formulaire NB428 de la personne à charge." if jurisdiction=='NB' else
                  "Inscrivez le montant selon la ligne 29 du formulaire NU428 de la personne à charge." if jurisdiction=='NU' else
                  "Inscrivez le montant selon la ligne 32 du formulaire NL428 de la personne à charge."),
         'step9':'Ligne 7 plus ligne 8',
         'step10':'Revenu imposable de la personne à charge selon la ligne 26000 de sa déclaration',
         'step11':'Ligne 9 moins ligne 10 (si négatif, inscrivez « 0 »)',
         'step12':'Inscrivez le montant le moins élevé : ligne 7 ou ligne 11',
         'transfer':("Inscrivez le total des montants admissibles demandés pour toutes les personnes à charge à la ligne 58480 de la colonne BC de la partie 3." if jurisdiction=='BC' else
                     "Inscrivez le total des montants admissibles demandés pour toutes les personnes à charge à la ligne 58480 de la colonne NS de la partie 3." if jurisdiction=='NS' else
                     "Inscrivez le total des montants admissibles demandés pour toutes les personnes à charge à la ligne 58480 de la colonne PE de la partie 3." if jurisdiction=='PE' else
                     "Inscrivez le total des montants admissibles demandés pour toutes les personnes à charge à la ligne 58480 de la colonne NB de la partie 3." if jurisdiction=='NB' else
                     "Inscrivez le total des montants admissibles demandés pour toutes les personnes à charge à la ligne 58480 de la colonne NU de la partie 3." if jurisdiction=='NU' else
                     "Inscrivez le total des montants admissibles demandés pour toutes les personnes à charge à la ligne 58480 de la colonne NL de la partie 3.")})
    ids={c['printed_identifier']:c['field_id'] for c in candidates}
    definitions=[('step3',[],['3'],'3'),('step5',['3'],['5'],'5'),('step6',['5'],['6'],'6'),
        ('step7',['6'],['7'],'7'),('step8',[],['8'],'8'),('step9',['7','8'],['9'],'9'),
        ('step10',[],['10'],'10'),('step11',['9','10'],['11'],'11'),('step12',['7','11'],['12'],'12'),
        ('transfer',['12'],[],'12')]
    age_condition=('If the dependant was under 18 years of age on December 31, 2025, complete lines 2 to 12. '
                   'If the dependant was 18 years of age or older, enter "0" on line 6 and continue on line 7.' if language=='en' and jurisdiction=="BC" else
                   'If the dependant was under 18 years of age on December 31, 2025, complete lines 2 to 12. '
                   'If the dependant was 18 years of age or older, enter "0" on line 6 and continue on line 7. '
                   'The printed base amount is $7,341, line 2 maximum is $3,449, line 4 threshold is $2,346, and line 7 cap is $10,790.' if language=='en' and jurisdiction=="NS" else
                   'The dependant must have been under 18 on December 31, 2025; line 2 maximum is $26,111, line 4 threshold is $16,405, and line 7 cap is $22,319.' if language=='en' and jurisdiction=="NU" else
                   'If the dependant was under 18 years of age on December 31, 2025, complete lines 2 to 12. '
                   'If the dependant was 18 years of age or older, enter "0" on line 6 and continue on line 7.' if language=='en' else
                   'Si la personne à charge avait moins de 18 ans le 31 décembre 2025, remplissez les lignes 2 à 12. '
                   'Si la personne à charge avait 18 ans ou plus, inscrivez « 0 » à la ligne 6 et continuez à la ligne 7.' if language=='fr' and jurisdiction=="BC" else
                   'Si la personne à charge avait moins de 18 ans le 31 décembre 2025, remplissez les lignes 2 à 12. '
                   'Si la personne à charge avait 18 ans ou plus, inscrivez « 0 » à la ligne 6 et continuez à la ligne 7. '
                   'Le maximum de la ligne 2 est de 26 111 $, le seuil de la ligne 4 est de 16 405 $ et le plafond de la ligne 7 est de 22 319 $.' if language=='fr' and jurisdiction=="NU" else
                   'Si la personne à charge avait moins de 18 ans le 31 décembre 2025, remplissez les lignes 2 à 12. '
                   'Si la personne à charge avait 18 ans ou plus, inscrivez « 0 » à la ligne 6 et continuez à la ligne 7. '
                   'Le montant de base imprimé est de 7 341 $, le maximum de la ligne 2 est de 3 449 $, le seuil de la ligne 4 est de 2 346 $ et le plafond de la ligne 7 est de 10 790 $.' if language=='fr' and jurisdiction=="NS" else
                   'Si la personne à charge avait moins de 18 ans le 31 décembre 2025, remplissez les lignes 2 à 12. '
                   'Si la personne à charge avait 18 ans ou plus, inscrivez « 0 » à la ligne 6 et continuez à la ligne 7.')
    destination=[]
    if related_candidates:
        destination=[c['field_id'] for c in related_candidates
            if c.get('printed_identifier')=='58480'
            and c.get('evidence',{}).get('jurisdiction_heading','').endswith(f"({jurisdiction})")]
        if len(destination)!=1: raise ValueError(f"T2203 {jurisdiction} disability-transfer destination is not unique")
    return [{'rule_id':f"T2203:{edition_id}:{jurisdiction.lower()}428mj-disability-transfer:{key}",
        'rule_kind':'calculation_instruction','rule_text':source[key],'logic_status':'written_only',
        'extraction_method':f't2203-{jurisdiction.lower()}428mj-disability-transfer-v1','source_page_index':{"NL":19,"PE":27,"NS":35,"NB":43,"BC":86,"NU":104}[jurisdiction],
        'input_field_ids':[ids[x] for x in inputs],
        'output_field_ids':[ids[x] for x in outputs]+(destination if key=='transfer' else []),
        'condition_text':(age_condition + (' The printed maximum is $15,849.' if language=='en' else
                                           ' Le maximum imprimé est de 15 849 $.') if jurisdiction=='NB' else age_condition),
        'evidence':{'printed_line':'58480','worksheet_step':step,'localized_source_text':source[key],
            'fixed_constants':(["$9,699 base amount","$5,659 maximum","$3,285 threshold","$15,358 cap"] if language=="en" else
                               ["9 699 $ montant de base","5 659 $ maximum","3 285 $ seuil","15 358 $ maximum"]) if jurisdiction=="BC" else
                              ["$7,341 base amount","$3,449 maximum","$2,346 threshold","$10,790 cap"] if jurisdiction=="NS" else
                              ["$15,849 maximum"] if jurisdiction=="NB" else
                              ["$26,111 base amount","$26,111 maximum","$16,405 threshold","$22,319 cap"] if jurisdiction=="NU" else []}}
        for key,inputs,outputs,step in definitions]


def extract_t2203_nl428_medical_candidates(
    pdf_bytes: bytes, edition_id: str, language: str, *, jurisdiction: str = "NL",
) -> list[dict[str, Any]]:
    """Use PDFPlumber for multi-jurisdiction medical worksheet cells."""
    return _extract_t2203_nl428_medical_pdfplumber(pdf_bytes, edition_id, language, jurisdiction=jurisdiction)



def extract_t2203_nl428_medical_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]], all_candidates: list[dict[str, Any]],
    *, jurisdiction: str = "NL",
) -> list[dict[str, Any]]:
    if language not in {"en","fr"}: raise ValueError("T2203 medical worksheet rules require an official language")
    if jurisdiction not in {"NL", "PE", "NS", "NB", "ON", "MB", "BC"}: raise ValueError("T2203 medical worksheet jurisdiction is unsupported")
    source=(
        {'me1':'Medical expenses from line 33099 of your return',
         'me2':'Enter whichever is less: $2,410 or 3% of the amount on line 23600 of your return.',
         'minus':'Line 1 minus line 2 (if negative, enter "0")',
         'me_out':'Enter this amount on line ME in the NL column in Part 3.',
         'dep1':'Medical expenses for other dependant',
         'dep2':"Enter whichever is less: $2,410 or 3% of the dependant's net income from line 23600 of their return.",
         'dep_sum':'Add the amounts from line 3 for columns 1, 2, and 3 (and others, if any).',
         'dep_out':'Enter this amount on line 58729 in the NL column in Part 3.'}
        if language=='en' else
        {'me1':'Frais médicaux selon la ligne 33099 de votre déclaration',
         'me2':'Inscrivez le montant le moins élevé : 2 410 $ ou 3 % du montant de la ligne 23600 de votre déclaration.',
         'minus':'Ligne 1 moins ligne 2 (si négatif, inscrivez « 0 »)',
         'me_out':'Inscrivez ce montant à la ligne FM de la colonne NL de la partie 3.',
         'dep1':'Frais médicaux pour une autre personne à charge',
         'dep2':'Inscrivez le montant le moins élevé : 2 410 $ ou 3 % du revenu net de la personne à charge selon la ligne 23600 de sa déclaration.',
         'dep_sum':"Additionnez les montants de la ligne 3 aux colonnes 1, 2 et 3 (et des autres, s'il y en a)",
         'dep_out':'Inscrivez ce montant à la ligne 58729 de la colonne NL de la partie 3.'})
    if jurisdiction == "ON":
        source.update({
            "dep1": ("Allowable Ontario medical expenses for other dependant (1)" if language=="en" else
                     "Frais médicaux admissibles de l'Ontario pour une autre personne à charge (1)"),
            "dep2": ("Enter whichever is less: $2,885 or 3% of the dependant's net income from line 23600 of their return." if language=="en" else
                     "Inscrivez le montant le moins élevé : 2 885 $ ou 3 % du revenu net de la personne à charge selon la ligne 23600 de sa déclaration."),
            "dep_sum": ("Add the amounts from line 3 of columns 1, 2, and 3 (and others, if any)." if language=="en" else
                        "Additionnez les montants de la ligne 3 des colonnes 1, 2 et 3 (et des autres, s'il y en a)."),
            "dep_out": ("Enter this amount on line 58729 in the ON column in Part 3." if language=="en" else
                        "Inscrivez ce montant à la ligne 58729 de la colonne ON de la partie 3."),
        })
    elif jurisdiction == "NB":
        if language == "en":
            source.update({"me2":"Enter whichever is less: $2,798 or 3% of the amount on line 23600 of your return.",
                "me_out":"Enter this amount on line ME in the NB column in Part 3.",
                "dep2":"Enter whichever is less: $2,798 or 3% of the dependant's net income from line 23600 of their return.",
                "dep_sum":"Add the amounts from line 3 of columns 1, 2, and 3 (and others, if any).",
                "dep_out":"Enter this amount on line 58729 in the NB column in Part 3."})
        else:
            source.update({"me2":"Inscrivez le montant le moins élevé : 2 798 $ ou 3 % du montant de la ligne 23600 de votre déclaration.",
                "me_out":"Inscrivez ce montant à la ligne FM de la colonne NB de la partie 3.",
                "dep2":"Inscrivez le montant le moins élevé : 2 798 $ ou 3 % du revenu net de la personne à charge selon la ligne 23600 de sa déclaration.",
                "dep_sum":"Additionnez les montants de la ligne 3 des colonnes 1, 2 et 3 (et des autres, s'il y en a).",
                "dep_out":"Inscrivez ce montant à la ligne 58729 de la colonne NB de la partie 3."})
    elif jurisdiction == "PE":
        if language == "en":
            source.update({
                "me2": "Enter whichever is less: $1,678 or 3% of the amount on line 23600 of your return",
                "me_out": "Enter this amount on line ME in the PE column in Part 3.",
                "dep2": "Enter whichever is less: $1,678 or 3% of the dependant's net income from line 23600 of their return",
                "dep_sum": "Add the amounts from line 3 of columns 1, 2, and 3 (and others, if any).",
                "dep_out": "Enter this total on line 58729 in the PE column in Part 3.",
            })
        else:
            source.update({
                "me2": "Inscrivez le moins élevé : 1 678 $ ou 3 % du montant de la ligne 23600 de votre déclaration",
                "me_out": "Inscrivez ce montant à la ligne FM de la colonne PE de la partie 3.",
                "dep2": "Inscrivez le montant le moins élevé : 1 678 $ ou 3 % du revenu net de la personne à charge selon la ligne 23600 de sa déclaration",
                "dep_sum": "Additionnez les montants de la ligne 3 des colonnes 1, 2 et 3 (et des autres, s'il y en a).",
                "dep_out": "Inscrivez ce total à la ligne 58729 de la colonne PE de la partie 3.",
            })
    elif jurisdiction == "NS":
        if language == "en":
            source.update({
                "me2": "Enter whichever is less: $1,637 or 3% of the amount from line 23600 of your return",
                "me_out": "Enter this amount on line ME in the NS column in Part 3.",
                "dep2": "Enter whichever is less: $1,637 or 3% of the dependant's net income from line 23600 of their return",
                "dep_out": "Enter this amount on line 58729 in the NS column in Part 3.",
            })
        else:
            source.update({
                "me2": "Inscrivez le moins élevé : 1 637 $ ou 3 % du montant de la ligne 23600 de votre déclaration",
                "me_out": "Inscrivez ce montant à la ligne FM de la colonne NS de la partie 3.",
                "dep2": "Inscrivez le montant le moins élevé : 1 637 $ ou 3 % du revenu net de la personne à charge selon la ligne 23600 de sa déclaration",
                "dep_out": "Inscrivez ce montant à la ligne 58729 de la colonne NS de la partie 3.",
            })
    elif jurisdiction == "BC":
        if language == "en":
            source.update({
                "me2": "Enter whichever is less: $2,689 or 3% of the amount on line 23600 of your return.",
                "me_out": "Enter this amount on line ME in the BC column in Part 3.",
                "dep2": "Enter whichever is less: $2,689 or 3% of the dependant's net income from line 23600 of their return.",
                "dep_sum": "Add the amounts from line 3 of columns 1, 2, and 3 (and others, if any).",
                "dep_out": "Enter this amount on line 58729 in the BC column in Part 3.",
            })
        else:
            source.update({
                "me2": "Inscrivez le montant le moins élevé : 2 689 $ ou 3 % du montant de la ligne 23600 de votre déclaration.",
                "me_out": "Inscrivez ce montant à la ligne FM de la colonne BC de la partie 3.",
                "dep2": "Inscrivez le montant le moins élevé : 2 689 $ ou 3 % du revenu net de la personne à charge selon la ligne 23600 de sa déclaration",
                "dep_sum": "Additionnez les montants de la ligne 3 des colonnes 1, 2 et 3 (et des autres, s'il y en a).",
                "dep_out": "Inscrivez ce montant à la ligne 58729 de la colonne BC de la partie 3.",
            })
    elif jurisdiction == "MB":
        if language == "en":
            source.update({"me2":"Enter whichever is less: $1,728 or 3% of the amount on line 23600 of your return",
                "me_out":"Enter this amount on line ME in the MB column in Part 3.",
                "dep2":"Enter whichever is less: $1,728 or 3% of the dependant's net income from line 23600 of their return",
                "dep_sum":"Add the amounts from line 3 for columns 1, 2, and 3 (and others, if any).",
                "dep_out":"Enter this amount on line 58729 in the MB column in Part 3."})
        else:
            source.update({"me2":"Inscrivez le montant le moins élevé : 1 728 $ ou 3 % du montant de la ligne 23600 de votre déclaration.",
                "me_out":"Inscrivez ce montant à la ligne FM de la colonne MB de la partie 3.",
                "dep2":"Inscrivez le montant le moins élevé : 1 728 $ ou 3 % du revenu net de la personne à charge selon la ligne 23600 de sa déclaration",
                "dep_sum":"Additionnez les montants de la ligne 3 des colonnes 1, 2 et 3 (et des autres, s'il y en a).",
                "dep_out":"Inscrivez ce montant à la ligne 58729 de la colonne MB de la partie 3."})
    ids={(c['section_id'],c['printed_identifier'],c['occurrence']):c['field_id'] for c in candidates}
    suffix = {"NL": ".1", "PE": ".2", "NS": ".3", "NB": ".7", "ON": ".8", "MB": ".9", "BC": ".6"}[jurisdiction]
    dest=next(c['field_id'] for c in all_candidates if c['field_id']==f"T2203:{edition_id}:line_column:58729{suffix}:0:decimal")
    me_dest=None if jurisdiction=="ON" else next(c['field_id'] for c in all_candidates if c['field_id']==f"T2203:{edition_id}:line_column:ME{suffix}:0:decimal")
    page_number = {"NL": 21, "PE": 29, "NS": 37, "NB": 45, "ON": 54, "MB": 65, "BC": 87}[jurisdiction]
    page_index = {"NL": 20, "PE": 28, "NS": 36, "NB": 44, "ON": 53, "MB": 64, "BC": 86}[jurisdiction]
    definitions=[] if jurisdiction=="ON" else [('me1','ME','1',0,[],[ids[('ME','1',0)]]),('me2','ME','2',0,[],[ids[('ME','2',0)]]),
        ('minus','ME','3',0,[ids[('ME','1',0)],ids[('ME','2',0)]],[ids[('ME','3',0)]]),
        ('me_out','ME','3',0,[ids[('ME','3',0)]],[me_dest])]
    for occ in range(3):
        definitions.extend([('dep1','58729','1',occ,[],[ids[('58729','1',occ)]]),
            ('dep2','58729','2',occ,[],[ids[('58729','2',occ)]]),
            ('minus','58729','3',occ,[ids[('58729','1',occ)],ids[('58729','2',occ)]],[ids[('58729','3',occ)]])])
    definitions.extend([('dep_sum','58729','4',0,[ids[('58729','3',i)] for i in range(3)],[ids[('58729','4',0)]]),
                        ('dep_out','58729','4',0,[ids[('58729','4',0)]],[dest])])
    footnote=("The medical expenses you can claim on line 1 are the same as those you can claim on line 33099 of your return, except for the following:" if language=="en" else
              "Les frais médicaux que vous pouvez demander à la ligne 1 sont les mêmes que ceux que vous pouvez demander à la ligne 33099 de votre déclaration sauf pour ce qui suit :")
    period_condition=("The medical expenses must cover the same 12-month period ending in 2025 and must not have been claimed for 2024." if language=="en" else
                      "Les frais médicaux doivent couvrir la même période de 12 mois se terminant en 2025 et ne doivent pas avoir été demandés pour 2024.")
    if jurisdiction=="ON": definitions.append(('footnote','58729','note',0,[],[]))
    rules=[]
    for i,(key,section,step,occ,inputs,outputs) in enumerate(definitions):
        rule_text=footnote if key=='footnote' else source[key]
        fixed_constants=[]
        if jurisdiction=="ON":
            if key=="dep2": fixed_constants=["$2,885" if language=="en" else "2 885 $", "3%" if language=="en" else "3 %"]
            elif key=="minus": fixed_constants=["$15,551 per dependant" if language=="en" else "15 551 $ par personne à charge"]
        elif key in {"me2","dep2"}:
            amount={"NL":("$2,410","2 410 $"),"PE":("$1,678","1 678 $"),
                    "NS":("$1,637","1 637 $"),"NB":("$2,798","2 798 $"),
                    "MB":("$1,728","1 728 $"),"BC":("$2,689","2 689 $")}[jurisdiction]
            fixed_constants=[amount[0 if language=="en" else 1], "3%" if language=="en" else "3 %"]
        rules.append({'rule_id':f"T2203:{edition_id}:{jurisdiction.lower()}428mj-medical:{section}:{key}:{i}",
            'rule_kind':'calculation_instruction','rule_text':rule_text,'logic_status':'written_only',
            'extraction_method':f"t2203-{jurisdiction.lower()}428mj-medical-page{page_number}-v1",'source_page_index':page_index,
            'input_field_ids':inputs,'output_field_ids':outputs,
            'condition_text':period_condition if key=='footnote' and jurisdiction=='ON' else None,
            'evidence':{'printed_line':section,'worksheet_step':step,'localized_source_text':rule_text,
                'fixed_constants':fixed_constants}})
    return rules


def extract_t2203_nl428_dividend_candidates(
    pdf_bytes: bytes, edition_id: str, language: str, *, jurisdiction: str = "NL",
) -> list[dict[str, Any]]:
    """Use PDFPlumber for multi-jurisdiction dividend worksheet cells."""
    return _extract_t2203_nl428_dividend_pdfplumber(pdf_bytes, edition_id, language, jurisdiction=jurisdiction)



def extract_t2203_ns428mj_dividend_destination_candidate(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Use PDFPlumber for the Nova Scotia dividend-credit destination cell."""
    return _extract_t2203_ns428mj_dividend_destination_pdfplumber(pdf_bytes, edition_id, language)



def extract_t2203_nl428_dividend_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
    all_candidates: list[dict[str, Any]], *, jurisdiction: str = "NL",
) -> list[dict[str, Any]]:
    """Preserve the worksheet's localized source directions and line-20 transfer."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 dividend worksheet rules require an official language")
    if jurisdiction not in {"NL", "PE", "NS", "NB", "ON", "MB", "BC"}:
        raise ValueError("T2203 dividend worksheet jurisdiction is unsupported")
    line = 20 if jurisdiction in {"NL", "BC"} else 23 if jurisdiction == "ON" else 13
    prefix = f"{jurisdiction.lower()}428mj-dividend:line{line}"
    rate1, rate2 = (("2.9863%", "10%") if language == "en" else ("2,9863 %", "10 %")) if jurisdiction == "ON" else (("3.2%", "6.3%") if language == "en" else ("3,2 %", "6,3 %")) if jurisdiction == "NL" else (("1.5%", "8.85%") if language == "en" else ("1,5 %", "8,85 %")) if jurisdiction == "NS" else (("2.75%", "14%") if language == "en" else ("2,75 %", "14 %")) if jurisdiction == "NB" else (("0.7835%", "8%") if language == "en" else ("0,7835 %", "8 %")) if jurisdiction == "MB" else (("1.96%", "12%") if language == "en" else ("1,96 %", "12 %")) if jurisdiction == "BC" else (("1.30%", "10.5%") if language == "en" else ("1,30 %", "10,5 %"))
    evidence_rate1, evidence_rate2 = rate1, rate2
    source = ({
        "A": "Amount from line 12000 of your return",
        "B": "Amount from line 12010 of your return",
        "C": "Amount A minus amount B",
        "1": f"× {rate1}" if jurisdiction in {"NL", "NS", "NB", "ON", "MB", "BC"} else "×",
        "2": f"× {rate2}" if jurisdiction in {"NL", "NS", "NB", "ON", "MB", "BC"} else "×",
        "3": "Line 1 plus line 2",
        "transfer": ("Enter this amount on line 20 of Form NL428MJ in Part 4." if jurisdiction == "NL"
                     else "Enter this amount on line 23 of Form ON428MJ in Part 4." if jurisdiction == "ON"
                     else "Enter this amount on line 20 of Form BC428MJ in Part 4." if jurisdiction == "BC"
                     else f"Enter this amount on line 13 of Form {jurisdiction}428MJ in Part 4."),
    } if language == "en" else {
        "A": "Montant de la ligne 12000 de votre déclaration",
        "B": "Montant de la ligne 12010 de votre déclaration",
        "C": "Montant A moins montant B",
        "1": f"× {rate1}" if jurisdiction in {"NL", "NS", "NB", "ON", "MB", "BC"} else "×",
        "2": f"× {rate2}" if jurisdiction in {"NL", "NS", "NB", "ON", "MB", "BC"} else "×",
        "3": "Ligne 1 plus ligne 2",
        "transfer": ("Inscrivez ce montant à la ligne 20 du formulaire NL428MJ de la partie 4." if jurisdiction == "NL"
                     else "Inscrivez ce montant à la ligne 23 du formulaire ON428MJ de la partie 4." if jurisdiction == "ON"
                     else "Inscrivez ce montant à la ligne 20 du formulaire BC428MJ de la partie 4." if jurisdiction == "BC"
                     else "Inscrivez ce montant à la ligne 13 de votre formulaire PE428MJ de la partie 4." if jurisdiction == "PE"
                     else f"Inscrivez ce montant à la ligne 13 du formulaire {jurisdiction}428MJ de la partie 4."),
    })
    ids = {c["printed_identifier"]: c["field_id"] for c in candidates}
    # Part 4 line 20 is declared by the NL428MJ page-one extractor. Keep this
    # stable cross-page identifier here even when the caller builds its list in
    # stages; the catalog reconciles it against that candidate after extraction.
    dest = (f"T2203:{edition_id}:line:20:0:decimal" if jurisdiction == "NL" else
            f"T2203:{edition_id}:on428mj:line:23:0:decimal" if jurisdiction == "ON" else
            f"T2203:{edition_id}:ns428mj:line:13:0:decimal" if jurisdiction == "NS" else
            f"T2203:{edition_id}:nb428mj:line:13:0:decimal" if jurisdiction == "NB" else
            f"T2203:{edition_id}:mb428mj:adjustment:line:13:line:0:decimal" if jurisdiction == "MB" else
            f"T2203:{edition_id}:bc428mj-page82:bc-tax-credits:20:0:decimal" if jurisdiction == "BC" else
            f"T2203:{edition_id}:pe428mj:line:13:0:decimal")
    definitions = [
        ("A", [], [ids["A"]]), ("B", [], [ids["B"]]),
        ("C", [ids["A"], ids["B"]], [ids["C"]]),
        ("1", [ids["B"]], [ids["1"]]),
        ("2", [ids["C"]], [ids["2"]]),
        ("3", [ids["1"], ids["2"]], [ids["3"]]),
        ("transfer", [ids["3"]], [dest]),
    ]
    page_number = {"NL": 21, "PE": 29, "NS": 37, "NB": 45, "ON": 54, "MB": 65, "BC": 88}[jurisdiction]
    page_index = {"NL": 20, "PE": 28, "NS": 36, "NB": 44, "ON": 53, "MB": 64, "BC": 87}[jurisdiction]
    return [{
        "rule_id": f"T2203:{edition_id}:{prefix}:{step}:{index}",
        "rule_kind": "calculation_instruction", "rule_text": source[step],
        "logic_status": "written_only", "extraction_method": f"t2203-{jurisdiction.lower()}428mj-dividend-page{page_number}-v1",
        "source_page_index": page_index, "input_field_ids": inputs, "output_field_ids": outputs,
        "evidence": {"printed_line": str(line), "worksheet_step": step,
                     "localized_source_text": source[step],
                     "fixed_constants": ({"1": [evidence_rate1], "2": [evidence_rate2]}.get(step, []))},
    } for index, (step, inputs, outputs) in enumerate(definitions)]


def extract_t2203_bc428mj_donations_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Use PDFPlumber for BC donations worksheet cells."""
    return _extract_t2203_bc428mj_donations_pdfplumber(pdf_bytes, edition_id, language)



def extract_t2203_bc428mj_donations_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve the BC donations worksheet's source, calculation and transfer text."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 BC donations rules require an official language")
    en = language == "en"
    fields = {str(c["printed_identifier"]): str(c["field_id"]) for c in candidates}
    texts = ({
        "1": "Enter the amount from line 12 of your federal Schedule 9.",
        "2": "Enter whichever is less: amount from line 1 or $200.",
        "3": "Line 1 minus line 2", "4": "Enter your taxable income from line 26000 of your return.",
        "6": 'Line 4 minus line 5 (if negative enter "0")', "A": "Enter the amount from line 3.",
        "B": "Enter whichever is less: amount from line 3 or line 6.", "C": "Amount A minus amount B",
        "D": "Enter the amount from line 2.", "7": "× 20.5% =", "8": "× 16.8% =", "9": "× 5.06% =",
        "10": "Add lines 7 to 9. Enter this amount on line 58969 in the BC column in Part 3.",
    } if en else {
        "1": "Inscrivez le montant de la ligne 12 de votre annexe 9 fédérale.",
        "2": "Inscrivez le moins élevé : montant de la ligne 1 ou 200 $.",
        "3": "Ligne 1 moins ligne 2", "4": "Inscrivez votre revenu imposable selon la ligne 26000 de votre déclaration.",
        "6": "Ligne 4 moins ligne 5 (si négatif, inscrivez « 0 »)", "A": "Inscrivez le montant de la ligne 3.",
        "B": "Inscrivez le montant le moins élevé : ligne 3 ou ligne 6.", "C": "Montant A moins montant B",
        "D": "Inscrivez le montant de la ligne 2.", "7": "× 20,5 % =", "8": "× 16,8 % =", "9": "× 5,06 % =",
        "10": "Additionnez les lignes 7 à 9. Inscrivez ce montant à la ligne 58969 de la colonne BC de la partie 3.",
    })
    dest = f"T2203:{edition_id}:line_column:58969.6:0:decimal"
    definitions = [
        ("line1-source", "1", [], [fields["1"]], "data_entry_instruction", []),
        ("line2-lesser", "2", [fields["1"]], [fields["2"]], "calculation_instruction", ["$200" if en else "200 $"]),
        ("line3-subtraction", "3", [fields["1"],fields["2"]], [fields["3"]], "calculation_instruction", []),
        ("line4-income-source", "4", [], [fields["4"]], "data_entry_instruction", ["line 26000"]),
        ("line6-zero-floor", "6", [fields["4"]], [fields["6"]], "calculation_instruction", ["259,829.00" if en else "259 829,00", "0"]),
        ("amount-a-source", "A", [fields["3"]], [fields["A"]], "data_entry_instruction", []),
        ("amount-b-lesser", "B", [fields["A"],fields["6"]], [fields["B"]], "calculation_instruction", []),
        ("amount-c-difference", "C", [fields["A"],fields["B"]], [fields["C"]], "calculation_instruction", []),
        ("amount-d-source", "D", [fields["2"]], [fields["D"]], "data_entry_instruction", []),
        ("line7-rate", "7", [fields["B"]], [fields["7"]], "calculation_instruction", [texts["7"]]),
        ("line8-rate", "8", [fields["C"]], [fields["8"]], "calculation_instruction", [texts["8"]]),
        ("line9-rate", "9", [fields["D"]], [fields["9"]], "calculation_instruction", [texts["9"]]),
        ("line10-sum", "10", [fields["7"],fields["8"],fields["9"]], [fields["10"]], "aggregation_instruction", []),
        ("line58969-transfer", "10", [fields["10"]], [dest], "transfer_instruction", []),
    ]
    # Keep both the calculation text and fixed rate as evidence; no arithmetic is executed.
    rules=[]
    for key, step, inputs, outputs, kind, constants in definitions:
        rule_text = texts[step]
        if step == "10" and key == "line10-sum":
            rule_text = "Add lines 7 to 9." if en else "Additionnez les lignes 7 à 9."
        rules.append({"rule_id":f"T2203:{edition_id}:bc428mj-donations:line58969:{key}",
            "rule_kind":kind,"rule_text":rule_text,"logic_status":"written_only",
            "extraction_method":"t2203-bc428mj-donations-page88-v1","source_page_index":87,
            "input_field_ids":inputs,"output_field_ids":outputs,"condition_text":None,
            "evidence":{"worksheet_step":step,"localized_source_text":texts[step],
                "fixed_constants":constants,"threshold":("259,829.00" if en else "259 829,00") if step=="6" else None}})
    return rules


def extract_t2203_nl428_political_candidates(
    pdf_bytes: bytes, edition_id: str, language: str, *, jurisdiction: str = "NL",
) -> list[dict[str, Any]]:
    """Extract political-contribution worksheet cells for NL, PE, NB, or BC."""
    return _extract_t2203_political_candidates_pdfplumber(
        pdf_bytes, edition_id, language, jurisdiction=jurisdiction,
    )


def extract_t2203_nl428_political_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]], *, jurisdiction: str = "NL",
    related_candidates: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Preserve the political-credit worksheet's localized branch/calculation rules."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 political-contribution rules require an official language")
    if jurisdiction not in {"NL", "PE", "NB", "BC"}:
        raise ValueError("T2203 political worksheet jurisdiction is unsupported")
    line = 40 if jurisdiction == "NL" else 52 if jurisdiction == "BC" else 57
    printed_box = {"NL": "61750", "PE": "63420", "NB": "61550", "BC": "60400"}[jurisdiction]
    form = {"NL": "NL428MJ", "PE": "PE428MJ", "NB": "NB428MJ", "BC": "BC428MJ"}[jurisdiction]
    namespace = f"{jurisdiction.lower()}428mj-political:line{line}"
    texts = ({
        "high": f"If your total political contributions are more than $1,150, enter $500 on line {line} of {'your ' if jurisdiction == 'PE' else ''}Form {form} in Part 4.",
        "select": f"If not, use the amount from line {printed_box} of {'your ' if jurisdiction == 'PE' else ''}Form {form} to decide which column to complete.",
        "source": f"Enter your total political contributions from line {printed_box} of Form {form} in Part 4.",
        "transfer": f"Enter this amount on line {line} of Form {form} in Part 4.",
        "difference": "Line 1 minus line 2 (cannot be negative)",
        "rate": "Line 3 multiplied by the percentage from line 4",
        "sum": "Line 5 plus line 6",
        "branches": [f"Line {printed_box} is $100 or less",
                     f"Line {printed_box} is more than $100 but not more than $550",
                     f"Line {printed_box} is more than $550"],
        "conditions": [f"Line {printed_box} is $100 or less",
                       f"Line {printed_box} is more than $100 but not more than $550",
                       f"Line {printed_box} is more than $550"],
    } if language == "en" else {
        "high": f"Si le total de vos contributions politiques est plus de 1 150 $, inscrivez 500 $ à la ligne {line} du formulaire {form} de la partie 4.",
        "select": (f"Sinon, utilisez le montant de la ligne {printed_box} du formulaire {form} pour déterminer la colonne à remplir." if jurisdiction == "NL" else
                   f"Sinon, utilisez le montant de la ligne {printed_box} du formulaire {form} de la partie 4 pour déterminer la colonne à remplir."),
        "source": (f"Inscrivez le total de vos contributions politiques selon la ligne {printed_box} du formulaire {form} de la partie 4." if jurisdiction == "NL" else
                   f"Inscrivez le total de vos contributions politiques de la ligne {printed_box} du formulaire {form} de la partie 4."),
        "transfer": (f"Inscrivez ce montant à la ligne {line} du formulaire {form} de la partie 4." if jurisdiction == "NL" else
                     f"Inscrivez ce montant à la ligne {line} de votre formulaire {form} de la partie 4."),
        "difference": "Ligne 1 moins ligne 2 (ne peut pas être négatif)",
        "rate": "Ligne 3 multipliée par le pourcentage de la ligne 4",
        "sum": "Ligne 5 plus ligne 6",
        "branches": ([f"La ligne {printed_box} est de 100 $ ou moins",
                      f"La ligne {printed_box} est plus de 100 $ mais pas plus que 550 $",
                      f"La ligne {printed_box} est plus de 550 $"] if jurisdiction == "NL" else
                     [f"La ligne {printed_box} est de 100 $ ou moins",
                      f"La ligne {printed_box} est plus de 100 $ mais pas plus que 550 $",
                      f"La ligne {printed_box} est plus que 550 $"]),
        "conditions": ([f"La ligne {printed_box} est de 100 $ ou moins",
                        f"La ligne {printed_box} est plus de 100 $ mais pas plus que 550 $",
                        f"La ligne {printed_box} est plus de 550 $"] if jurisdiction == "NL" else
                       [f"La ligne {printed_box} est de 100 $ ou moins",
                        f"La ligne {printed_box} est plus de 100 $ mais pas plus que 550 $",
                        f"La ligne {printed_box} est plus que 550 $"]),
    })
    if jurisdiction in {"NB", "BC"}:
        if jurisdiction == "BC":
            texts.update({
                "high": ("If your total political contributions are more than $1,150, enter $500 on line 52 of Form BC428MJ in Part 4." if language == "en" else
                         "Si le total de vos contributions politiques est plus de 1 150 $, inscrivez 500 $ à la ligne 52 du formulaire BC428MJ de la partie 4."),
                "select": ("If not, use the amount from line 60400 of Form BC428MJ to complete the appropriate column below." if language == "en" else
                           "Sinon, utilisez le montant de la ligne 60400 du formulaire BC428MJ pour remplir la colonne appropriée ci-dessous."),
                "source": ("Enter your total political contributions from line 60400 of Form BC428MJ in Part 4." if language == "en" else
                           "Inscrivez le total de vos contributions politiques selon la ligne 60400 du formulaire BC428MJ de la partie 4."),
                "transfer": ("Enter this amount on line 52 of Form BC428MJ in Part 4." if language == "en" else
                             "Inscrivez ce montant à la ligne 52 du formulaire BC428MJ de la partie 4."),
                "branches": (["Line 60400 is $100 or less", "Line 60400 is more than $100 but not more than $550", "Line 60400 is more than $550"] if language == "en" else
                             ["La ligne 60400 est de 100 $ ou moins", "La ligne 60400 est plus de 100 $ mais pas plus que 550 $", "La ligne 60400 est plus de 550 $"]),
                "conditions": (["Line 60400 is $100 or less", "Line 60400 is more than $100 but not more than $550", "Line 60400 is more than $550"] if language == "en" else
                               ["La ligne 60400 est de 100 $ ou moins", "La ligne 60400 est plus de 100 $ mais pas plus que 550 $", "La ligne 60400 est plus de 550 $"]),
            })
        else:
            texts.update({
            "high": ("If your total political contributions are more than $1,075, enter $500 on line 57 of Form NB428MJ in Part 4."
                     if language == "en" else
                     "Si le total de vos contributions politiques est plus de 1 075 $, inscrivez 500 $ à la ligne 57 du formulaire NB428MJ de la partie 4."),
            "select": ("If not, use the amount from line 61550 of Form NB428MJ in Part 4 to complete the appropriate column below."
                       if language == "en" else
                       "Sinon, utilisez le montant de la ligne 61550 du formulaire NB428MJ de la partie 4 pour remplir la colonne appropriée ci-dessous."),
            "source": ("Enter your total political contributions from line 61550 of Form NB428MJ in Part 4."
                       if language == "en" else
                       "Inscrivez le total de vos contributions politiques selon la ligne 61550 du formulaire NB428MJ de la partie 4."),
            "transfer": ("Enter this amount on line 57 of Form NB428MJ in Part 4." if language == "en" else
                         "Inscrivez ce montant à la ligne 57 du formulaire NB428MJ de la partie 4."),
            "branches": (["Line 61550 is $200 or less",
                          "Line 61550 is more than $200 but not more than $550",
                          "Line 61550 is more than $550"] if language == "en" else
                         ["La ligne 61550 est de 200 $ ou moins",
                          "La ligne 61550 est plus de 200 $ mais pas plus que 550 $",
                          "La ligne 61550 est plus de 550 $"]),
            "conditions": (["Line 61550 is $200 or less",
                            "Line 61550 is more than $200 but not more than $550",
                            "Line 61550 is more than $550"] if language == "en" else
                           ["La ligne 61550 est de 200 $ ou moins",
                            "La ligne 61550 est plus de 200 $ mais pas plus que 550 $",
                            "La ligne 61550 est plus de 550 $"]),
            })
    ids = {(c["occurrence"], c["printed_identifier"]): c["field_id"] for c in candidates}
    destination = (f"T2203:{edition_id}:nl428mj-page15:line:40:0:decimal" if jurisdiction == "NL" else
                   f"T2203:{edition_id}:nb428mj:line:57:0:decimal" if jurisdiction == "NB" else
                   f"T2203:{edition_id}:bc428mj-page83:bc-political:52:0:decimal" if jurisdiction == "BC" else
                   f"T2203:{edition_id}:pe428mj:line:57:0:decimal")
    page_number = {"NL": 21, "PE": 29, "NB": 45, "BC": 88}[jurisdiction]
    rules = []

    def add(rule_id: str, text: str, inputs: list[str], outputs: list[str], *,
            condition: str | None = None, constants: list[str] | None = None) -> None:
        rules.append({
            "rule_id": f"T2203:{edition_id}:{namespace}:{rule_id}",
            "rule_kind": "calculation_instruction", "rule_text": text,
            "logic_status": "written_only", "extraction_method": f"t2203-{jurisdiction.lower()}428mj-political-page{page_number}-v1",
            "source_page_index": {"NL": 20, "PE": 28, "NB": 44, "BC": 87}[jurisdiction], "input_field_ids": inputs, "output_field_ids": outputs,
            "condition_text": condition,
            "evidence": {"printed_line": str(line), "localized_source_text": text,
                         "fixed_constants": constants or []},
        })

    cap = {"NL": ("$1,150", "1 150 $"), "PE": ("$1,150", "1 150 $"),
           "NB": ("$1,075", "1 075 $"), "BC": ("$1,150", "1 150 $")}[jurisdiction][0 if language == "en" else 1]
    add("high-contribution-cap", texts["high"], [], [destination],
        condition=texts["high"], constants=[cap, "$500" if language == "en" else "500 $"])
    add("column-selection", texts["select"], [], [], condition=texts["select"])
    branches = (("up_to_200", "over_200_to_550", "over_550") if jurisdiction == "NB" else
                ("up_to_100", "over_100_to_550", "over_550"))
    source_field = next((str(c["field_id"]) for c in (related_candidates or [])
                         if c.get("field_id") == f"T2203:{edition_id}:bc428mj-page83:bc-political:51:0:decimal"), None) if jurisdiction == "BC" else None
    for occurrence, branch in enumerate(branches):
        add(f"{branch}:step1-source", texts["source"], [source_field] if source_field else [], [ids[(occurrence, "1")]],
            condition=texts["conditions"][occurrence])
        add(f"{branch}:step3-difference", texts["difference"],
            [ids[(occurrence, "1")]], [ids[(occurrence, "3")]],
            constants=({"up_to_100": ["0.00"], "over_100_to_550": ["100.00"],
                        "up_to_200": ["0.00"], "over_200_to_550": ["200.00"],
                        "over_550": ["550.00"]}[branch] if language == "en" else
                       {"up_to_100": ["0,00"], "over_100_to_550": ["100,00"],
                        "up_to_200": ["0,00"], "over_200_to_550": ["200,00"],
                        "over_550": ["550,00"]}[branch]))
        rate = ({"up_to_100": "75%", "over_100_to_550": "50%", "up_to_200": "75%",
                 "over_200_to_550": "50%", "over_550": "33.33%"}
                if language == "en" else
                {"up_to_100": "75 %", "over_100_to_550": "50 %", "up_to_200": "75 %",
                 "over_200_to_550": "50 %", "over_550": "33,33 %"})[branch]
        add(f"{branch}:step5-rate", texts["rate"], [ids[(occurrence, "3")]],
            [ids[(occurrence, "5")]], constants=[rate])
        base_credit = ({"up_to_100": "0.00", "over_100_to_550": "75.00", "up_to_200": "0.00",
                        "over_200_to_550": "75.00", "over_550": "300.00"}
                       if language == "en" else
                       {"up_to_100": "0,00", "over_100_to_550": "75,00", "up_to_200": "0,00",
                        "over_200_to_550": "75,00", "over_550": "300,00"})[branch]
        add(f"{branch}:step7-sum", texts["sum"], [ids[(occurrence, "5")]],
            [ids[(occurrence, "7")]], constants=[base_credit])
        add(f"{branch}:transfer", texts["transfer"],
            [ids[(occurrence, "7")]], [destination], condition=texts["conditions"][occurrence])
    return rules


def extract_t2203_pe428_tax_table_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Use PDFPlumber for PE428MJ tax-table fields."""
    return _extract_t2203_pe428_tax_table_pdfplumber(pdf_bytes, edition_id, language)


def extract_t2203_pe428_tax_table_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve PE428MJ's bracket selection, calculations, and localized source text."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 PE428MJ tax table rules require an official language")
    if language == "en":
        source = {
            "line1": "Enter your taxable income from line 26000 of your return.",
            "select": "Use the amount from line 1 to complete the appropriate column below.",
            "step2": "Amount from line 1",
            "step4": "Line 2 minus line 3 (cannot be negative)",
            "step6": "Line 4 multiplied by the percentage from line 5",
            "step8": "Line 6 plus line 7",
            "conditions": ["Line 1 is $33,328 or less",
                           "Line 1 is more than $33,328 but not more than $64,656",
                           "Line 1 is more than $64,656 but not more than $105,000",
                           "Line 1 is more than $105,000 but not more than $140,000",
                           "Line 1 is more than $140,000"],
        }
    else:
        source = {
            "line1": "Inscrivez votre revenu imposable selon la ligne 26000 de votre déclaration.",
            "select": "Utilisez le montant de la ligne 1 pour remplir la colonne approprié ci-dessous.",
            "step2": "Montant de la ligne 1",
            "step4": "Ligne 2 moins ligne 3 (ne peut pas être négatif)",
            "step6": "Ligne 4 multipliée par le pourcentage de la ligne 5",
            "step8": "Ligne 6 plus ligne 7",
            "conditions": ["La ligne 1 est de 33 328 $ ou moins",
                           "La ligne 1 est plus de 33 328 $ mais pas plus que 64 656 $",
                           "La ligne 1 est plus de 64 656 $ mais pas plus que 105 000 $",
                           "La ligne 1 est plus de 105 000 $ mais pas plus que 140 000 $",
                           "La ligne 1 est plus de 140 000 $"],
        }
    by_key = {(c["occurrence"], c["printed_identifier"]): c["field_id"] for c in candidates
              if c["identifier_kind"] == "worksheet_step"}
    line1 = next(c["field_id"] for c in candidates if c["field_id"].endswith(":line:1:0:decimal"))
    rules = []

    def add(key: str, text: str, inputs: list[str], outputs: list[str],
            condition: str | None = None, constants: list[str] | None = None) -> None:
        rules.append({
            "rule_id": f"T2203:{edition_id}:pe428mj-tax-table:{key}",
            "rule_kind": "calculation_instruction", "rule_text": text,
            "logic_status": "written_only", "extraction_method": "t2203-pe428mj-tax-table-page22-v1",
            "source_page_index": 21, "input_field_ids": inputs, "output_field_ids": outputs,
            "condition_text": condition,
            "evidence": {"localized_source_text": text, "fixed_constants": constants or []},
        })

    add("line1-source", source["line1"], [], [line1])
    add("line1-select-bracket", source["select"], [line1],
        [by_key[(col, "2")] for col in range(5)],
        condition="; ".join(source["conditions"]))
    for col, condition in enumerate(source["conditions"]):
        add(f"bracket{col + 1}:step2-source", source["step2"], [line1],
            [by_key[(col, "2")]], condition=condition)
        threshold = ((["0.00", "33,328.00", "64,656.00", "105,000.00", "140,000.00"]
                     if language == "en" else
                     ["0,00", "33 328,00", "64 656,00", "105 000,00", "140 000,00"])[col])
        add(f"bracket{col + 1}:step4-difference", source["step4"],
            [by_key[(col, "2")]], [by_key[(col, "4")]], condition=condition,
            constants=[threshold])
        rate = ((["9.5%", "13.47%", "16.6%", "17.62%", "19%"] if language == "en" else
                 ["9,5 %", "13,47 %", "16,6 %", "17,62 %", "19 %"])[col])
        add(f"bracket{col + 1}:step6-rate", source["step6"],
            [by_key[(col, "4")]], [by_key[(col, "6")]], condition=condition,
            constants=[rate])
        base_tax = ((["0.00", "3,166.16", "7,386.04", "14,083.15", "20,250.15"]
                     if language == "en" else
                     ["0,00", "3 166,16", "7 386,04", "14 083,15", "20 250,15"])[col])
        add(f"bracket{col + 1}:step8-sum", source["step8"],
            [by_key[(col, "6")]], [by_key[(col, "8")]], condition=condition,
            constants=[base_tax])
    return rules


def extract_t2203_ns428_tax_table_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Use PDFPlumber for NS428MJ's bracket table."""
    return _extract_t2203_ns428_tax_table_pdfplumber(pdf_bytes, edition_id, language)


def extract_t2203_ns428_tax_table_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve the NS428MJ bracket selection and calculation instructions."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NS428MJ rule extraction requires an official language")
    if language == "en":
        text = {"line1": "Enter your taxable income from line 26000 of your return.",
                "select": "Use the amount from line 1 to complete the appropriate column below.",
                "step2": "Amount from line 1", "step4": "Line 2 minus line 3 (cannot be negative)",
                "step6": "Line 4 multiplied by the percentage from line 5", "step8": "Line 6 plus line 7",
                "conditions": ["Line 1 is $30,507 or less",
                               "Line 1 is more than $30,507 but not more than $61,015",
                               "Line 1 is more than $61,015 but not more than $95,883",
                               "Line 1 is more than $95,883 but not more than $154,650",
                               "Line 1 is more than $154,650"]}
        thresholds = ["0.00", "30,507.00", "61,015.00", "95,883.00", "154,650.00"]
        rates = ["8.79%", "14.95%", "16.67%", "17.5%", "21%"]
        base = ["0.00", "2,681.57", "7,242.51", "13,055.01", "23,339.23"]
    else:
        text = {"line1": "Inscrivez votre revenu imposable selon la ligne 26000 de votre déclaration.",
                "select": "Utilisez le montant de la ligne 1 pour remplir la colonne appropriée ci-dessous.",
                "step2": "Montant de la ligne 1", "step4": "Ligne 2 moins ligne 3 (ne peut pas être négatif)",
                "step6": "Ligne 4 multipliée par le pourcentage de la ligne 5", "step8": "Ligne 6 plus ligne 7",
                "conditions": ["La ligne 1 est de 30 507 $ ou moins",
                               "La ligne 1 est plus de 30 507 $ mais pas plus que 61 015 $",
                               "La ligne 1 est plus de 61 015 $ mais pas plus que 95 883 $",
                               "La ligne 1 est plus de 95 883 $ mais pas plus que 154 650 $",
                               "La ligne 1 est plus de 154 650 $"]}
        thresholds = ["0,00", "30 507,00", "61 015,00", "95 883,00", "154 650,00"]
        rates = ["8,79 %", "14,95 %", "16,67 %", "17,5 %", "21 %"]
        base = ["0,00", "2 681,57", "7 242,51", "13 055,01", "23 339,23"]
    by_key = {(c["occurrence"], c["printed_identifier"]): c["field_id"] for c in candidates
              if c["identifier_kind"] == "worksheet_step"}
    line1 = next(c["field_id"] for c in candidates if c["printed_identifier"] == "1")
    rules: list[dict[str, Any]] = []

    def add(key: str, source: str, inputs: list[str], outputs: list[str],
            condition: str | None = None, constants: list[str] | None = None) -> None:
        rules.append({"rule_id": f"T2203:{edition_id}:ns428mj-tax-table:{key}",
                      "rule_kind": "calculation_instruction", "rule_text": source,
                      "logic_status": "written_only", "extraction_method": "t2203-ns428mj-tax-table-page30-v1",
                      "source_page_index": 29, "input_field_ids": inputs, "output_field_ids": outputs,
                      "condition_text": condition,
                      "evidence": {"localized_source_text": source, "fixed_constants": constants or []}})
    add("line1-source", text["line1"], [], [line1])
    add("line1-select-bracket", text["select"], [line1], [by_key[(col, "2")] for col in range(5)],
        condition="; ".join(text["conditions"]))
    for col, condition in enumerate(text["conditions"]):
        add(f"bracket{col+1}:step2-source", text["step2"], [line1], [by_key[(col, "2")]], condition)
        add(f"bracket{col+1}:step4-difference", text["step4"], [by_key[(col, "2")]],
            [by_key[(col, "4")]], condition, [thresholds[col]])
        add(f"bracket{col+1}:step6-rate", text["step6"], [by_key[(col, "4")]],
            [by_key[(col, "6")]], condition, [rates[col]])
        add(f"bracket{col+1}:step8-sum", text["step8"], [by_key[(col, "6")]],
            [by_key[(col, "8")]], condition, [base[col]])
    return rules


def extract_t2203_on428_tax_table_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Use PDFPlumber for ON428MJ's bracket table."""
    return _extract_t2203_on428_tax_table_pdfplumber(pdf_bytes, edition_id, language)


def extract_t2203_on428_tax_table_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve ON428MJ bracket selection and calculation directions."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 ON428MJ rule extraction requires an official language")
    if language == "en":
        text = {"line1": "Enter your taxable income from line 26000 of your return.",
                "select": "Use the amount from line 1 to complete the appropriate column below.",
                "step2": "Amount from line 1", "step4": "Line 2 minus line 3 (cannot be negative)",
                "step6": "Line 4 multiplied by the percentage from line 5", "step8": "Line 6 plus line 7",
                "conditions": ["Line 1 is $52,886 or less",
                               "Line 1 is more than $52,886 but not more than $105,775",
                               "Line 1 is more than $105,775 but not more than $150,000",
                               "Line 1 is more than $150,000 but not more than $220,000",
                               "Line 1 is more than $220,000"]}
        thresholds = ["0.00", "52,886.00", "105,775.00", "150,000.00", "220,000.00"]
        rates = ["5.05%", "9.15%", "11.16%", "12.16%", "13.16%"]
        base = ["0.00", "2,670.74", "7,510.09", "12,445.60", "20,957.60"]
    else:
        text = {"line1": "Inscrivez votre revenu imposable de la ligne 26000 de votre déclaration.",
                "select": "Utilisez le montant de la ligne 1 pour remplir la colonne appropriée ci-dessous.",
                "step2": "Montant de la ligne 1", "step4": "Ligne 2 moins ligne 3 (ne peut pas être négatif)",
                "step6": "Ligne 4 multipliée par le pourcentage de la ligne 5", "step8": "Ligne 6 plus ligne 7",
                "conditions": ["La ligne 1 est de 52 886 $ ou moins",
                               "La ligne 1 est plus de 52 886 $ mais pas plus que 105 775 $",
                               "La ligne 1 est plus de 105 775 $ mais pas plus que 150 000 $",
                               "La ligne 1 est plus de 150 000 $ mais pas plus que 220 000 $",
                               "La ligne 1 est plus de 220 000 $"]}
        thresholds = ["0,00", "52 886,00", "105 775,00", "150 000,00", "220 000,00"]
        rates = ["5,05 %", "9,15 %", "11,16 %", "12,16 %", "13,16 %"]
        base = ["0,00", "2 670,74", "7 510,09", "12 445,60", "20 957,60"]
    by_key = {(c["occurrence"], c["printed_identifier"]): c["field_id"] for c in candidates
              if c["identifier_kind"] == "worksheet_step"}
    line1 = next(c["field_id"] for c in candidates if c["printed_identifier"] == "1")
    rules = []
    def add(key: str, source: str, inputs: list[str], outputs: list[str],
            condition: str | None = None, constants: list[str] | None = None) -> None:
        rules.append({"rule_id": f"T2203:{edition_id}:on428mj-tax-table:{key}",
                      "rule_kind": "calculation_instruction", "rule_text": source,
                      "logic_status": "written_only", "extraction_method": "t2203-on428mj-tax-table-page46-v1",
                      "source_page_index": 45, "input_field_ids": inputs, "output_field_ids": outputs,
                      "condition_text": condition,
                      "evidence": {"localized_source_text": source, "fixed_constants": constants or []}})
    add("line1-source", text["line1"], [], [line1])
    add("line1-select-bracket", text["select"], [line1], [by_key[(col, "2")] for col in range(5)],
        condition="; ".join(text["conditions"]))
    for col, condition in enumerate(text["conditions"]):
        add(f"bracket{col+1}:step2-source", text["step2"], [line1], [by_key[(col, "2")]], condition)
        add(f"bracket{col+1}:step4-difference", text["step4"], [by_key[(col, "2")]],
            [by_key[(col, "4")]], condition, [thresholds[col]])
        add(f"bracket{col+1}:step6-rate", text["step6"], [by_key[(col, "4")]],
            [by_key[(col, "6")]], condition, [rates[col]])
        add(f"bracket{col+1}:step8-sum", text["step8"], [by_key[(col, "6")]],
            [by_key[(col, "8")]], condition, [base[col]])
    return rules


def extract_t2203_on428mj_minimum_tax_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract the ON428MJ line-45 additional-minimum-tax worksheet cells."""
    return _extract_t2203_on428mj_minimum_tax_pdfplumber(pdf_bytes, edition_id, language)


def extract_t2203_on428mj_minimum_tax_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]], related_candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve the ON428MJ line-45 conditional minimum-tax calculation instructions."""
    if language not in {"en","fr"}: raise ValueError("T2203 ON428MJ minimum-tax rules require an official language")
    ids={c["evidence"]["worksheet_role"]:c["field_id"] for c in candidates}
    def target(line: str) -> str:
        found=[c["field_id"] for c in related_candidates if c.get("field_id","").endswith(f"on428mj:page47:line:{line}:0:decimal")]
        if len(found)!=1: raise ValueError(f"T2203 ON428MJ line-{line} source or destination is not unique")
        return found[0]
    line37,line40,line45=target("37"),target("40"),target("45")
    en=language=="en"
    source={
        "t691":"Amount from line 11 of Part 5 of your Form T691" if en else "Montant de la ligne 11 de la partie 5 de votre formulaire T691",
        "rate24":"Amount from line 11 of Part 5 of your Form T691 × 24.63% =" if en else "Montant de la ligne 11 de la partie 5 de votre formulaire T691 × 24,63 % =",
        "percent":"Percentage of income allocated to ON in Part 1 of your Form T2203" if en else "Pourcentage du revenu alloué à ON dans la partie 1 de votre formulaire T2203",
        "step3":"Line 1 multiplied by the percentage from line 2" if en else "Ligne 1 multipliée par le pourcentage de la ligne 2",
        "step4":"Amount from line 1 above" if en else "Montant de la ligne 1 ci-dessus",
        "step5":"Amount from line 37 of Form ON428MJ in Part 4" if en else "Montant de la ligne 37 du formulaire ON428MJ de la partie 4",
        "step6":"Line 4 plus line 5" if en else "Ligne 4 plus ligne 5",
        "condition":"If the amount on line 6 is more than $5,710, complete lines 7 to 14." if en else "Si le montant de la ligne 6 est plus de 5 710 $, remplissez les lignes 7 à 14.",
        "copy6":"Line 6" if en else "Ligne 6",
        "step7":'(Line 6 – $5,710) × 20% (if negative, enter "0")' if en else '(Ligne 6 – 5 710 $) × 20 % (si négatif, inscrivez « 0 »)',
        "step8":'(Line 6 – $7,307) × 36% (if negative, enter "0")' if en else '(Ligne 6 – 7 307 $) × 36 % (si négatif, inscrivez « 0 »)',
        "step9":"Line 7 plus line 8" if en else "Ligne 7 plus ligne 8",
        "step10":"Amount from line 40 of Form ON428MJ in Part 4" if en else "Montant de la ligne 40 du formulaire ON428MJ de la partie 4",
        "step11":"Line 9 minus line 10" if en else "Ligne 9 moins ligne 10",
        "step12":"Percentage from line 2 above" if en else "Pourcentage de la ligne 2 ci-dessus",
        "step13":"Line 11 multiplied by the percentage from line 12" if en else "Ligne 11 multipliée par le pourcentage de la ligne 12",
        "copy3":"Line 3 plus line 13" if en else "Ligne 3 plus ligne 13",
        "step14":"Line 3 plus line 13" if en else "Ligne 3 plus ligne 13",
        "transfer14":"Enter this amount on line 45 of Form ON428MJ in Part 4." if en else "Inscrivez ce montant à la ligne 45 du formulaire ON428MJ de la partie 4.",
        "alternate":"If not, enter the amount from line 3 on line 45 of Form ON428MJ in Part 4." if en else "Sinon, inscrivez le montant de la ligne 3 à la ligne 45 du formulaire ON428MJ de la partie 4.",
    }
    threshold=("If the amount on line 6 is more than $5,710" if en else "Si le montant de la ligne 6 est plus de 5 710 $")
    constants={"rate24":["24.63%" if en else "24,63 %"],"step7":["$5,710" if en else "5 710 $","20%" if en else "20 %"],
               "step8":["$7,307" if en else "7 307 $","36%" if en else "36 %"]}
    definitions=[
        ("t691-source", "t691", [], [ids["t691_amount"]], None),
        ("t691-rate", "rate24", [ids["t691_amount"]], [ids["step1_result"]], None),
        ("percentage-source", "percent", [], [ids["step2_percent"]], None),
        ("step3-product", "step3", [ids["step1_result"],ids["step2_percent"]], [ids["step3_result"]], None),
        ("step4-source", "step4", [ids["step1_result"]], [ids["step4_amount"]], None),
        ("step5-source", "step5", [line37], [ids["step5_amount"]], None),
        ("step6-sum", "step6", [ids["step4_amount"],ids["step5_amount"]], [ids["step6_amount"]], None),
        ("conditional-branch", "condition", [ids["step6_amount"]], [], threshold),
        ("step7-line6-copy", "copy6", [ids["step6_amount"]], [ids["step7_line6_copy"]], threshold),
        ("step7-calculation", "step7", [ids["step7_line6_copy"]], [ids["step7_amount"]], threshold),
        ("step8-line6-copy", "copy6", [ids["step6_amount"]], [ids["step8_line6_copy"]], threshold),
        ("step8-calculation", "step8", [ids["step8_line6_copy"]], [ids["step8_amount"]], threshold),
        ("step9-sum", "step9", [ids["step7_amount"],ids["step8_amount"]], [ids["step9_amount"]], threshold),
        ("step10-source", "step10", [line40], [ids["step10_amount"]], threshold),
        ("step11-subtract", "step11", [ids["step9_amount"],ids["step10_amount"]], [ids["step11_amount"]], threshold),
        ("step12-percentage-copy", "step12", [ids["step2_percent"]], [ids["step12_percent"]], threshold),
        ("step13-product", "step13", [ids["step11_amount"],ids["step12_percent"]], [ids["step13_result"]], threshold),
        ("step13-line3-copy", "copy3", [ids["step3_result"]], [ids["step13_line3_copy"]], threshold),
        ("step14-sum", "step14", [ids["step13_result"],ids["step13_line3_copy"]], [ids["step14_result"]], threshold),
        ("step14-transfer", "transfer14", [ids["step14_result"]], [line45], threshold),
        ("alternate-line3-transfer", "alternate", [ids["step3_result"]], [line45],
         "If the amount on line 6 is not more than $5,710" if en else "Si le montant de la ligne 6 n'est pas plus de 5 710 $"),
    ]
    return [{"rule_id":f"T2203:{edition_id}:on428mj-minimum-tax-page54:{key}",
        "rule_kind":"calculation_instruction","rule_text":source[text_key],"logic_status":"written_only",
        "extraction_method":"t2203-on428mj-minimum-tax-page54-v1","source_page_index":53,
        "input_field_ids":inputs,"output_field_ids":outputs,"condition_text":condition,
        "evidence":{"printed_line":"45","worksheet_step":text_key,"localized_source_text":source[text_key],
            "fixed_constants":constants.get(text_key,[])}}
        for key,text_key,inputs,outputs,condition in definitions]


def extract_t2203_on428mj_health_premium_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract the line-68 Ontario health-premium chart cells on PDF page 55."""
    return _extract_t2203_on428mj_health_premium_pdfplumber(pdf_bytes, edition_id, language)


def extract_t2203_on428mj_health_premium_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
    related_candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve line-68 Ontario health-premium chart sources and progressive bands."""
    if language not in {"en","fr"}: raise ValueError("T2203 ON428MJ health-premium rules require an official language")
    by_role={c["evidence"]["worksheet_role"]:c["field_id"] for c in candidates
             if c["evidence"].get("worksheet_role")=="taxable_income"}
    line1=by_role["taxable_income"]
    cells={(c["evidence"].get("band_index"),c["evidence"].get("worksheet_role")):c["field_id"]
           for c in candidates if c["evidence"].get("band_index") is not None}
    matches=[c["field_id"] for c in related_candidates
             if c.get("field_id","").endswith("on428mj:page48:line:68:0:decimal")]
    if len(matches)!=1: raise ValueError("T2203 ON428MJ Part 4 line-68 destination is not unique")
    destination=matches[0]
    en=language=="en"
    line1_source=("Enter your taxable income from line 26000 of your return." if en else
                  "Inscrivez votre revenu imposable selon la ligne 26000 de votre déclaration.")
    intro=("Go to the line on the chart below that corresponds to your taxable income from line 1 to determine your Ontario health premium." if en else
           "Allez à la ligne de la grille de calcul ci-dessous qui correspond à votre revenu imposable selon la ligne 1 pour déterminer votre contribution-santé de l'Ontario.")
    transfer=("Enter the result on line 68 of Form ON428MJ in Part 4." if en else
              "Inscrivez le résultat à la ligne 68 du formulaire ON428MJ de la partie 4.")
    ranges=(
        [("$20,000 or less","$0"),("more than $20,000 but not more than $25,000",None),
         ("more than $25,000 but not more than $36,000","$300"),
         ("more than $36,000 but not more than $38,500",None),
         ("more than $38,500 but not more than $48,000","$450"),
         ("more than $48,000 but not more than $48,600",None),
         ("more than $48,600 but not more than $72,000","$600"),
         ("more than $72,000 but not more than $72,600",None),
         ("more than $72,600 but not more than $200,000","$750"),
         ("more than $200,000 but not more than $200,600",None),
         ("more than $200,600","$900")]
        if en else
        [("de 20 000 $ ou moins","0 $"),("plus de 20 000 $ mais pas plus que 25 000 $",None),
         ("plus de 25 000 $ mais pas plus que 36 000 $","300 $"),
         ("plus de 36 000 $ mais pas plus que 38 500 $",None),
         ("plus de 38 500 $ mais pas plus que 48 000 $","450 $"),
         ("plus de 48 000 $ mais pas plus que 48 600 $",None),
         ("plus de 48 600 $ mais pas plus que 72 000 $","600 $"),
         ("plus de 72 000 $ mais pas plus que 72 600 $",None),
         ("plus de 72 600 $ mais pas plus que 200 000 $","750 $"),
         ("plus de 200 000 $ mais pas plus que 200 600 $",None),
         ("plus de 200 600 $","900 $")])
    thresholds=["$20,000","$36,000","$48,000","$72,000","$200,000"] if en else ["20 000 $","36 000 $","48 000 $","72 000 $","200 000 $"]
    rates=["6%","6%","25%","25%","25%"] if en else ["6 %","6 %","25 %","25 %","25 %"]
    branch_conditions={}
    for i,(condition,constant) in enumerate(ranges):
        branch_conditions[str(i)]=condition
    rules=[]
    def add(key,source,inputs,outputs,condition=None,constants=None):
        rules.append({"rule_id":f"T2203:{edition_id}:on428mj-health-premium-page55:{key}",
            "rule_kind":"calculation_instruction","rule_text":source,"logic_status":"written_only",
            "extraction_method":"t2203-on428mj-health-premium-page55-v1","source_page_index":54,
            "input_field_ids":inputs,"output_field_ids":outputs,"condition_text":condition,
            "evidence":{"printed_line":"68","localized_source_text":source,
                "fixed_constants":constants or []}})
    add("line1-source",line1_source,[],[line1])
    add("chart-selection",intro,[line1],[],"; ".join(condition for condition,_ in ranges))
    for i,(condition,constant) in enumerate(ranges):
        if constant is not None:
            source=(f"Ontario health premium is {constant}." if en else
                    f"La contribution-santé de l'Ontario est de {constant}.")
            add(f"fixed-band-{i}",source,[line1],[destination],condition,[constant])
            continue
        band=i//2+1; first=cells[(band,"income_copy")]; difference=cells[(band,"difference")]
        incremental=cells[(band,"incremental_premium")]
        final=cells.get((band,"total_premium"),incremental)
        add(f"band-{i}-income-copy",intro,[line1],[first],condition)
        subtract=f"Taxable income minus {thresholds[band-1]}" if en else f"Revenu imposable moins {thresholds[band-1]}"
        add(f"band-{i}-threshold-difference",subtract,[first],[difference],condition,[thresholds[band-1]])
        rate_text=f"Difference multiplied by {rates[band-1]}" if en else f"Différence multipliée par {rates[band-1]}"
        add(f"band-{i}-rate",rate_text,[difference],[incremental],condition,[rates[band-1]])
        if final!=incremental:
            base=({"3":"$300","5":"$450","7":"$600","9":"$750"} if en else
                  {"3":"300 $","5":"450 $","7":"600 $","9":"750 $"})[str(i)]
            addition=f"Incremental amount plus {base}" if en else f"Montant supplémentaire plus {base}"
            add(f"band-{i}-base-addition",addition,[incremental],[final],condition,[base])
        add(f"band-{i}-transfer",transfer,[final],[destination],condition)
    return rules


def extract_t2203_mb428mj_tax_table_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Use PDFPlumber for MB428MJ's taxable-income tax table."""
    return _extract_t2203_mb428mj_tax_table_pdfplumber(pdf_bytes, edition_id, language)


def extract_t2203_mb428mj_tax_table_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve Manitoba's bilingual tax-table sources, bracket constants, and result links."""
    if language not in {"en","fr"}: raise ValueError("T2203 MB428MJ rules require an official language")
    en=language=="en"
    by_key={(c["printed_identifier"],c["occurrence"]):c["field_id"] for c in candidates
            if c["identifier_kind"]=="worksheet_step"}
    line1=by_key[("1",0)]; line9=next(c["field_id"] for c in candidates
                                      if c.get("printed_identifier")=="9")
    branches=(
        ["Line 1 is $47,000 or less",
         "Line 1 is more than $47,000 but not more than $100,000",
         "Line 1 is more than $100,000"] if en else
        ["La ligne 1 est de 47 000 $ ou moins",
         "La ligne 1 est plus de 47 000 $ mais pas plus que 100 000 $",
         "La ligne 1 est plus de 100 000 $"])
    thresholds=["0.00","47,000.00","100,000.00"] if en else ["0,00","47 000,00","100 000,00"]
    rates=["10.8%","12.75%","17.4%"] if en else ["10,8 %","12,75 %","17,4 %"]
    bases=["0.00","5,076.00","11,833.50"] if en else ["0,00","5 076,00","11 833,50"]
    texts=({"source":"Enter your taxable income from line 26000 of your return.",
            "select":"Use the amount from line 1 to complete the appropriate column below.",
            "step2":"Amount from line 1","step4":"Line 2 minus line 3 (cannot be negative)",
            "step6":"Line 4 multiplied by the percentage from line 5","step8":"Line 6 plus line 7",
            "transfer":"Manitoba tax on taxable income from line 8"} if en else
           {"source":"Inscrivez votre revenu imposable selon la ligne 26000 de votre déclaration.",
            "select":"Utilisez le montant de la ligne 1 pour remplir la colonne appropriée ci-dessous.",
            "step2":"Montant de la ligne 1","step4":"Ligne 2 moins ligne 3 (ne peut pas être négatif)",
            "step6":"Ligne 4 multipliée par le pourcentage de la ligne 5","step8":"Ligne 6 plus ligne 7",
            "transfer":"Impôt du Manitoba sur le revenu imposable selon la ligne 8"})
    rules=[]
    def add(key,source,inputs,outputs,condition=None,constants=None):
        rules.append({"rule_id":f"T2203:{edition_id}:mb428mj-tax-table-page56:{key}",
            "rule_kind":"calculation_instruction","rule_text":source,"logic_status":"written_only",
            "extraction_method":"t2203-mb428mj-tax-table-page56-v1","source_page_index":55,
            "input_field_ids":inputs,"output_field_ids":outputs,"condition_text":condition,
            "evidence":{"localized_source_text":source,"printed_line":"tax table",
                "fixed_constants":constants or []}})
    add("line1-source",texts["source"],[],[line1])
    add("column-selection",texts["select"],[line1],[],"; ".join(branches))
    for bracket,condition in enumerate(branches):
        line2,line4,line6,line8=(by_key[(step,bracket)] for step in ("2","4","6","8"))
        add(f"bracket{bracket+1}-line2-source",texts["step2"],[line1],[line2],condition)
        add(f"bracket{bracket+1}-line4-difference",texts["step4"],[line2],[line4],condition,
            [thresholds[bracket]])
        add(f"bracket{bracket+1}-line6-rate",texts["step6"],[line4],[line6],condition,
            [rates[bracket]])
        add(f"bracket{bracket+1}-line8-sum",texts["step8"],[line6],[line8],condition,
            [bases[bracket]])
        add(f"bracket{bracket+1}-line9-transfer",texts["transfer"],[line8],[line9],condition)
    return rules


def extract_t2203_sk428mj_tax_table_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Use PDFPlumber for SK428MJ's bracket tax table."""
    return _extract_t2203_sk428mj_tax_table_pdfplumber(pdf_bytes, edition_id, language)


def extract_t2203_sk428mj_tax_table_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve Saskatchewan's tax-table instructions without executing tax arithmetic."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 SK428MJ rules require an official language")
    en = language == "en"
    by_key = {(c["printed_identifier"], c["occurrence"]): c["field_id"] for c in candidates
              if c["identifier_kind"] == "worksheet_step"}
    line1 = by_key[("1", 0)]
    line9 = next(c["field_id"] for c in candidates if c.get("printed_identifier") == "9")
    branches = (
        ["Line 1 is $53,463 or less",
         "Line 1 is more than $53,463 but not more than $152,750",
         "Line 1 is more than $152,750"] if en else
        ["La ligne 1 est de 53 463 $ ou moins",
         "La ligne 1 est plus de 53 463 $ mais pas plus que 152 750 $",
         "La ligne 1 est plus de 152 750 $"]
    )
    thresholds = ["0.00", "53,463.00", "152,750.00"] if en else ["0,00", "53 463,00", "152 750,00"]
    rates = ["10.5%", "12.5%", "14.5%"] if en else ["10,5 %", "12,5 %", "14,5 %"]
    bases = ["0.00", "5,613.62", "18,024.49"] if en else ["0,00", "5 613,62", "18 024,49"]
    texts = (
        {"source": "Enter your taxable income from line 26000 of your return.",
         "select": "Use the amount from line 1 to complete the appropriate column below.",
         "step2": "Amount from line 1", "step4": "Line 2 minus line 3 (cannot be negative)",
         "step6": "Line 4 multiplied by the percentage from line 5", "step8": "Line 6 plus line 7",
         "transfer": "Saskatchewan tax on taxable income from line 8"} if en else
        {"source": "Inscrivez votre revenu imposable selon la ligne 26000 de votre déclaration.",
         "select": "Utilisez le montant de la ligne 1 pour remplir la colonne appropriée ci-dessous.",
         "step2": "Montant de la ligne 1", "step4": "Ligne 2 moins ligne 3 (ne peut pas être négatif)",
         "step6": "Ligne 4 multipliée par le pourcentage de la ligne 5", "step8": "Ligne 6 plus ligne 7",
         "transfer": "Impôt de la Saskatchewan sur le revenu imposable selon la ligne 8"}
    )
    rules: list[dict[str, Any]] = []

    def add(key: str, source: str, inputs: list[str], outputs: list[str],
            condition: str | None = None, constants: list[str] | None = None) -> None:
        rules.append({
            "rule_id": f"T2203:{edition_id}:sk428mj-tax-table-page66:{key}",
            "rule_kind": "calculation_instruction", "rule_text": source,
            "logic_status": "written_only", "extraction_method": "t2203-sk428mj-tax-table-page66-v1",
            "source_page_index": 65, "input_field_ids": inputs, "output_field_ids": outputs,
            "condition_text": condition,
            "evidence": {"localized_source_text": source, "printed_line": "tax table",
                         "fixed_constants": constants or []},
        })

    add("line1-source", texts["source"], [], [line1])
    add("column-selection", texts["select"], [line1], [], "; ".join(branches))
    for bracket, condition in enumerate(branches):
        line2, line4, line6, line8 = (by_key[(step, bracket)] for step in ("2", "4", "6", "8"))
        add(f"bracket{bracket + 1}-line2-source", texts["step2"], [line1], [line2], condition)
        add(f"bracket{bracket + 1}-line4-difference", texts["step4"], [line2], [line4],
            condition, [thresholds[bracket]])
        add(f"bracket{bracket + 1}-line6-rate", texts["step6"], [line4], [line6],
            condition, [rates[bracket]])
        add(f"bracket{bracket + 1}-line8-sum", texts["step8"], [line6], [line8],
            condition, [bases[bracket]])
        add(f"bracket{bracket + 1}-line9-transfer", texts["transfer"], [line8], [line9], condition)
    return rules


def extract_t2203_sk428mj_tax_payable_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract Saskatchewan Part 4 lines 33–46 from PDF page 67."""
    return _extract_t2203_sk428mj_tax_payable_pdfplumber(pdf_bytes, edition_id, language)


def extract_t2203_sk428mj_tax_payable_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
    related_candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve Saskatchewan sources, subtraction floors, credit caps, and transfer."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 SK428MJ tax-payable rules require an official language")
    en = language == "en"
    by = {c["printed_identifier"]: c["field_id"] for c in candidates}
    p5 = next((c["field_id"] for c in related_candidates if c.get("field_id") ==
               f"T2203:{edition_id}:line:7:1:decimal"), None)
    texts = {
        "33": "Amount from line 32 of the previous page" if en else "Montant de la ligne 32 de la page précédente",
        "34": "Saskatchewan political contributions made in 2025" if en else "Contributions politiques de la Saskatchewan versées en 2025",
        "35": "Saskatchewan political contribution tax credit (use Worksheet SK428MJ)" if en else "Crédit d'impôt de la Saskatchewan pour contributions politiques (utilisez la feuille de travail SK428MJ)",
        "36": 'Line 33 minus line 35 (if negative, enter "0")' if en else 'Ligne 33 moins ligne 35 (si négatif, inscrivez « 0 »)',
        "37": "Enter your tax credit from Slip T2C (Sask.)." if en else "Inscrivez votre crédit d'impôt selon le feuillet T2C (Sask.)",
        "38": "Enter your tax credit from Slip T2C (Sask.)." if en else "Inscrivez votre crédit d'impôt selon le feuillet T2C (Sask.)",
        "39": "Line 37 plus line 38 (maximum $875)" if en else "Ligne 37 plus ligne 38 (maximum 875 $)",
        "40": 'Line 36 minus line 39 (if negative, enter "0")' if en else 'Ligne 36 moins ligne 39 (si négatif, inscrivez « 0 »)',
        "41": "Saskatchewan mineral exploration tax credit (complete Form T1279)" if en else "Crédit d'impôt de la Saskatchewan pour exploration minière (remplissez le formulaire T1279)",
        "42": 'Line 40 minus line 41 (if negative, enter "0")' if en else 'Ligne 40 moins ligne 41 (si négatif, inscrivez « 0 »)',
        "43": "Saskatchewan graduate tuition tax credit (complete Form RC360)" if en else "Crédit d'impôt pour frais de scolarité des diplômés de la Saskatchewan (remplissez le formulaire RC360)",
        "44": 'Line 42 minus line 43 (if negative, enter "0")' if en else 'Ligne 42 moins ligne 43 (si négatif, inscrivez « 0 »)',
        "45": "Enter your Saskatchewan qualifying environmental trust tax credit." if en else "Inscrivez votre crédit d'impôt de la Saskatchewan relatif à une fiducie pour l'environnement admissible.",
        "46": 'Saskatchewan tax Line 44 minus line 45 (if negative, enter "0")' if en else 'Impôt de la Saskatchewan Ligne 44 moins ligne 45 (si négatif, inscrivez « 0 »)',
    }
    rules = []
    def add(key, line, inputs, outputs, constants=None, condition=None):
        rules.append({"rule_id": f"T2203:{edition_id}:sk428mj-tax-payable-page67:{key}",
            "rule_kind": "calculation_instruction", "rule_text": texts[line], "logic_status": "written_only",
            "extraction_method": "t2203-sk428mj-tax-payable-page67-v1", "source_page_index": 66,
            "input_field_ids": inputs, "output_field_ids": outputs, "condition_text": condition,
            "evidence": {"localized_source_text": texts[line], "printed_line": line,
                         "fixed_constants": constants or []}})
    add("line33-transfer", "33", [], [by["33"]])
    add("line34-source", "34", [], [by["34"]], ["box 63554"])
    add("line35-political-credit", "35", [], [by["35"]], ["maximum $650" if en else "maximum 650 $"])
    add("line36-zero-floor", "36", [by["33"], by["35"]], [by["36"]], ["0"])
    residents = "Residents of Saskatchewan only" if en else "Résidents de la Saskatchewan seulement"
    add("line37-source", "37", [], [by["37"]], ["Slip T2C (Sask.)", "maximum $875" if en else "maximum 875 $"], residents)
    add("line38-source", "38", [], [by["38"]], ["Slip T2C (Sask.)", "maximum $875" if en else "maximum 875 $"], residents)
    add("line39-sum-cap", "39", [by["37"], by["38"]], [by["39"]], ["maximum $875" if en else "maximum 875 $"])
    add("line40-zero-floor", "40", [by["36"], by["39"]], [by["40"]], ["0"])
    add("line41-source", "41", [], [by["41"]], ["Form T1279"])
    add("line42-zero-floor", "42", [by["40"], by["41"]], [by["42"]], ["0"])
    add("line43-source", "43", [], [by["43"]], ["Form RC360"], residents)
    add("line44-zero-floor", "44", [by["42"], by["43"]], [by["44"]], ["0"])
    add("line45-source", "45", [], [by["45"]])
    add("line46-zero-floor", "46", [by["44"], by["45"]], [by["46"]], ["0"])
    add("line46-part5-transfer", "46", [by["46"]], [p5] if p5 else [])
    transfer = "Enter this amount on line 7 in Part 5 of your Form T2203." if en else "Inscrivez ce montant à la ligne 7 de la partie 5 de votre formulaire T2203."
    rules[-1]["rule_text"] = transfer
    rules[-1]["evidence"]["localized_source_text"] = transfer
    return rules


def extract_t2203_sk428mj_dependent_children_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract the two-row Saskatchewan dependent-child table on PDF page 67."""
    return _extract_t2203_sk428mj_dependent_children_pdfplumber(pdf_bytes, edition_id, language)


def extract_t2203_sk428mj_dependent_children_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    en = language == "en"
    text = (
        "Complete this chart if you are claiming an amount for dependant children born in 2007 or later on line 58210 of the SK column in Part 3 of your Form T2203. Details of dependent children born in 2007 or later (if you need more space, attach an additional page)"
        if en else
        "Remplissez ce tableau si vous demandez le montant pour les enfants à votre charge nés en 2007 ou après à la ligne 58210 de la colonne SK de la partie 3 de votre formulaire T2203. Détails sur les enfants à votre charge nés en 2007 ou après (si vous manquez d'espace, ajoutez une feuille)"
    )
    return [{"rule_id": f"T2203:{edition_id}:sk428mj-dependent-children-page67:table-instruction",
             "rule_kind": "data_entry_instruction", "rule_text": text,
             "logic_status": "written_only", "extraction_method": "t2203-sk428mj-dependent-children-page67-v1",
             "source_page_index": 66, "input_field_ids": [],
             "output_field_ids": [c["field_id"] for c in candidates],
             "condition_text": "claiming amount on line 58210" if en else "demander le montant à la ligne 58210",
             "evidence": {"localized_source_text": text, "table_row_capacity": 2,
                          "optional_field": "social insurance number" if en else "numéro d'assurance sociale"}}]


def extract_t2203_sks2mj_page68_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map Saskatchewan spouse-transfer Schedule SK(S2)MJ on PDF page 68."""
    return _extract_t2203_sks2mj_page68_pdfplumber(pdf_bytes, edition_id, language)


def extract_t2203_sks2mj_page68_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
    related_candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve Saskatchewan spouse-transfer conditions, sources, arithmetic, and destination."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 SK(S2)MJ page-68 rules require an official language")
    en = language == "en"
    by_line: dict[str, dict[int, str]] = {}
    for candidate in candidates:
        by_line.setdefault(candidate["printed_identifier"], {})[candidate["occurrence"]] = candidate["field_id"]
    def field(line: str, occurrence: int = 0) -> str:
        return by_line[line][occurrence]
    target = next((c["field_id"] for c in related_candidates
                   if c.get("field_id") == f"T2203:{edition_id}:line_column:58640.7:0:decimal"), None)
    instructions = [
        ("schedule-condition",
         "Complete this schedule to claim a transfer of the unused part of your spouse's or common-law partner's provincial amounts shown below if they were a resident of Saskatchewan at the end of the year." if en else
         "Remplissez cette annexe pour demander un transfert de la partie inutilisée des montants provinciaux de votre époux ou conjoint de fait ci-dessous s'il était un résident de la Saskatchewan à la fin de l'année."),
        ("nonresident-instruction",
         "If your spouse or common-law partner was not a resident of Saskatchewan at the end of the year, complete Form SK428 or Form SK428MJ in Part 4, and this schedule, as if they were a resident of Saskatchewan at the end of the year." if en else
         "Si votre époux ou conjoint de fait n'était pas un résident de la Saskatchewan à la fin de l'année, remplissez le formulaire SK428 ou le formulaire SK428MJ de la partie 4, et cette annexe, comme s'il était un résident de la Saskatchewan à la fin de l'année."),
        ("federal-eligibility",
         "You can claim these amounts if you are eligible to claim the equivalent federal amounts on your federal Schedule 2." if en else
         "Vous pouvez demander ces montants si vous avez le droit de demander les montants fédéraux équivalents dans votre annexe 2 fédérale."),
    ]
    texts = ({
        "1": "Enter the amount from line 58210 of their Form SK428.",
        "2": "Enter the amount from line 58080 of their Form SK428.",
        "3": "Enter the amount from line 58220 of their Form SK428.",
        "4": "Enter the amount from line 58360 of their Form SK428.",
        "5": "Enter the amount from line 58440 of their Form SK428.",
        "6": "Add lines 1 to 5.",
        "7": "Enter the amount from line 26000 of their return on line 7 if it is $53,463 or less. If it is more than $53,463, enter the result of the following calculation: Amount from line 8 of their Form SK428 ÷ 10.5% =",
        "8": "Amount from line 58040 of their Form SK428", "9": "Amount from line 31 of their Form SK428",
        "10": "Amount from line 58560 of their Form SK428", "11": "Add lines 8 to 10.",
        "12": 'Line 7 minus line 11 (if negative, enter "0")',
        "13": 'Line 6 minus line 12 (if negative, enter "0")',
        "transfer": "Enter this amount on line 58640 in the SK column in Part 3 of your Form T2203.",
    } if en else {
        "1": "Inscrivez le montant de la ligne 58210 de son formulaire SK428.",
        "2": "Inscrivez le montant de la ligne 58080 de son formulaire SK428.",
        "3": "Inscrivez le montant de la ligne 58220 de son formulaire SK428.",
        "4": "Inscrivez le montant de la ligne 58360 de son formulaire SK428.",
        "5": "Inscrivez le montant de la ligne 58440 de son formulaire SK428.",
        "6": "Additionnez les lignes 1 à 5.",
        "7": "Inscrivez le montant de la ligne 26000 de sa déclaration à la ligne 7 s'il est de 53 463 $ ou moins. S'il est plus de 53 463 $, inscrivez le résultat du calcul suivant : Montant de la ligne 8 de son formulaire SK428 ÷ 10,5 % =",
        "8": "Montant de la ligne 58040 de son formulaire SK428", "9": "Montant de la ligne 31 de son formulaire SK428",
        "10": "Montant de la ligne 58560 de son formulaire SK428", "11": "Additionnez les lignes 8 à 10.",
        "12": 'Ligne 7 moins ligne 11 (si négatif, inscrivez « 0 »)',
        "13": 'Ligne 6 moins ligne 12 (si négatif, inscrivez « 0 »)',
        "transfer": "Inscrivez ce montant à la ligne 58640 de la colonne SK de la partie 3 de votre formulaire T2203.",
    })
    rules = []
    def add(key, line, inputs, outputs, constants=None, condition=None, input_occurrences=None):
        rules.append({"rule_id": f"T2203:{edition_id}:sks2mj-page68:{key}",
                      "rule_kind": "calculation_instruction", "rule_text": texts[line],
                      "logic_status": "written_only", "extraction_method": "t2203-sks2mj-page68-v1",
                      "source_page_index": 67,
                      "input_field_ids": [field(x, (input_occurrences or {}).get(x, 0)) for x in inputs],
                      "output_field_ids": outputs, "condition_text": condition,
                      "evidence": {"localized_source_text": texts[line], "fixed_constants": constants or []}})
    for key, text in instructions:
        rules.append({"rule_id": f"T2203:{edition_id}:sks2mj-page68:{key}",
                      "rule_kind": "data_entry_instruction", "rule_text": text,
                      "logic_status": "written_only", "extraction_method": "t2203-sks2mj-page68-v1",
                      "source_page_index": 67, "input_field_ids": [],
                      "output_field_ids": [c["field_id"] for c in candidates],
                      "condition_text": None,
                      "evidence": {"localized_source_text": text, "fixed_constants": []}})
    for line in ("1", "2", "3", "4", "5"):
        cond = None
        if line == "2":
            cond = "spouse born in 1960 or earlier" if en else "époux né en 1960 ou avant"
        add(f"line{line}-source", line, [], [field(line)],
            ["maximum $1,000" if en else "maximum 1 000 $"] if line == "4" else [], cond)
    add("line6-sum", "6", ["1", "2", "3", "4", "5"], [field("6")])
    add("line7-direct-taxable-income", "7", [], [field("7", 1)],
        ["$53,463 threshold"] if en else ["seuil de 53 463 $"],
        "enter line 26000 when taxable income is $53,463 or less" if en else
        "inscrire la ligne 26000 si le revenu imposable est de 53 463 $ ou moins")
    add("line7-sk428-line8-source", "7", [], [field("7", 0)],
        ["high-income branch: taxable income above $53,463"] if en else
        ["branche de revenu élevé : revenu imposable supérieur à 53 463 $"])
    add("line7-divide-by-10_5-percent", "7", ["7"], [field("7", 1)],
        ["10.5% divisor"] if en else ["diviseur de 10,5 %"],
        "taxable income is above $53,463" if en else "revenu imposable supérieur à 53 463 $")
    for line in ("8", "9", "10"):
        add(f"line{line}-source", line, [], [field(line)])
    add("line11-sum", "11", ["8", "9", "10"], [field("11")])
    add("line12-zero-floor", "12", ["7", "11"], [field("12")], ["0"], input_occurrences={"7": 1})
    add("line13-zero-floor", "13", ["6", "12"], [field("13")], ["0"])
    add("line13-part3-transfer", "transfer", ["13"], [target] if target else [])
    return rules


def extract_t2203_sks11mj_page69_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map Saskatchewan tuition Schedule SK(S11)MJ on printed PDF page 69."""
    return _extract_t2203_sks11mj_page69_pdfplumber(pdf_bytes, edition_id, language)

def extract_t2203_sks11mj_page69_rules(
    edition_id: str, language: str, candidates: Sequence[Mapping[str, Any]],
    related_candidates: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve SK(S11)MJ eligibility, taxable-income branches, claims, and transfers."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 SK(S11)MJ page-69 rules require an official language")
    en = language == "en"
    by_line: dict[str, dict[int, str]] = {}
    for candidate in candidates:
        by_line.setdefault(str(candidate["printed_identifier"]), {})[int(candidate["occurrence"])] = str(candidate["field_id"])
    def field(line: str, occurrence: int = 0) -> str:
        return by_line[line][occurrence]
    related = {str(candidate.get("field_id")): candidate for candidate in related_candidates}
    subtotal_id = f"T2203:{edition_id}:worksheet_result:subtotal_s11mj.7:0:decimal"
    destination_id = f"T2203:{edition_id}:line_column:58560.7:0:decimal"
    if subtotal_id not in related:
        raise ValueError("T2203 SK(S11)MJ Part 3 (S11)MJ subtotal field is missing")
    if destination_id not in related:
        raise ValueError("T2203 SK(S11)MJ Part 3 line-58560 destination field is missing")
    threshold = "$53,463" if en else "53 463 $"
    divisor = "10.5%" if en else "10,5 %"
    texts = ({
        "resident": "If you were a student who was a resident of Saskatchewan at the end of the year, complete Schedule SK(S11), Saskatchewan Tuition and Education Amounts, instead of this schedule. If you have income allocated to other provinces or territories, complete Schedule (S11)MJ for those provinces or territories." if en else
                   "Si vous étiez un étudiant qui était résident de la Saskatchewan à la fin de l'année, remplissez l'annexe SK(S11), Frais de scolarité et montant relatif aux études de la Saskatchewan, au lieu de cette annexe. Si vous avez un revenu alloué à d'autres provinces ou territoires, remplissez l'annexe (S11)MJ pour ces provinces ou territoires.",
        "nonresident": "If you were a student who was not a resident of Saskatchewan at the end of the year but you have income allocated to Saskatchewan in Part 1 of your Form T2203, complete this schedule to calculate your Saskatchewan tuition and education amounts." if en else
                       "Si vous étiez un étudiant qui n'était pas résident de Saskatchewan à la fin de l'année mais que vous avez un revenu alloué à la Saskatchewan dans la partie 1 de votre formulaire T2203, remplissez cette annexe pour calculer vos frais de scolarité et votre montant relatif aux études de la Saskatchewan.",
        "attach": "Attach a copy of this schedule to your paper return." if en else
                  "Joignez une copie de cette annexe à votre déclaration papier.",
        "1": "Enter your unused federal tuition, education and textbook amounts from your 2016 notice of assessment or reassessment minus the part of those amounts that you claimed on line 323 of your 2017 and 2018 Schedule 1, and line 32300 of your return for the 2019 to 2024 tax years." if en else
             "Inscrivez votre montant fédéral inutilisé des frais de scolarité, du montant relatif aux études et du montant pour manuels selon votre avis de cotisation ou de nouvelle cotisation de 2016 moins la partie de ces montants que vous avez demandée à la ligne 323 de votre annexe 1 de 2017 et 2018, et à la ligne 32300 de votre déclaration pour les années d'imposition 2019 à 2024.",
        "2": "Enter the amount from line 26000 of your return on line 2 if it is $53,463 or less. If it is more than $53,463, enter the result of the following calculation: Amount from line 8 of Form SK428MJ in Part 4 of your Form T2203 ÷ 10.5% =" if en else
             "Inscrivez le montant de la ligne 26000 de votre déclaration à la ligne 2 s'il est de 53 463 $ ou moins. S'il est plus de 53 463 $, inscrivez le résultat du calcul suivant : Montant de la ligne 8 du formulaire SK428MJ de la partie 4 de votre formulaire T2203 ÷ 10,5 % =",
        "3": "Enter the amount from subtotal (S11)MJ in the SK column in Part 3 of your Form T2203." if en else
             "Inscrivez le montant du total partiel (S11)MJ de la colonne SK de la partie 3 de votre formulaire T2203.",
        "4": 'Line 2 minus line 3 (if negative, enter "0")' if en else
             'Ligne 2 moins ligne 3 (si négatif, inscrivez « 0 »)',
        "5": "Enter whichever is less: amount from line 1 or line 4" if en else
             "Inscrivez le montant le moins élevé : ligne 1 ou ligne 4",
        "transfer": "Enter this amount from line 5 on line 58560 in the SK column in Part 3 of your Form T2203." if en else
                    "Inscrivez ce montant de la ligne 5 à la ligne 58560 de la colonne SK de la partie 3 de votre formulaire T2203.",
    })
    rules: list[dict[str, Any]] = []
    def add(key: str, text_key: str, inputs: list[str], outputs: list[str],
            condition: str | None = None, constants: list[str] | None = None,
            kind: str = "calculation_instruction") -> None:
        text = texts[text_key]
        rules.append({"rule_id": f"T2203:{edition_id}:sks11mj-page69:{key}",
                      "rule_kind": kind, "rule_text": text, "logic_status": "written_only",
                      "extraction_method": "t2203-sks11mj-page69-v1", "source_page_index": 68,
                      "input_field_ids": inputs, "output_field_ids": outputs,
                      "condition_text": condition,
                      "evidence": {"form_section": "Schedule SK(S11)MJ",
                                   "localized_source_text": text, "fixed_constants": constants or []}})
    for key in ("resident", "nonresident", "attach"):
        add(key, key, [], [item["field_id"] for item in candidates], kind="data_entry_instruction")
    add("line1-carryforward", "1", [], [field("1")])
    add("line2-direct-taxable-income", "2", [], [field("2", 1)],
        f"line 26000 taxable income is {threshold} or less" if en else
        f"le revenu imposable de la ligne 26000 est de {threshold} ou moins",
        [f"{threshold} threshold"])
    add("line2-sk428mj-source", "2", [], [field("2", 0)],
        f"taxable income exceeds {threshold}" if en else f"le revenu imposable dépasse {threshold}")
    add("line2-divide-by-rate", "2", [field("2", 0)], [field("2", 1)],
        f"taxable income exceeds {threshold}" if en else f"le revenu imposable dépasse {threshold}",
        [f"{divisor} divisor"])
    add("line3-part3-subtotal", "3", [subtotal_id], [field("3")])
    add("line4-zero-floor", "4", [field("2", 1), field("3")], [field("4")], constants=["0"])
    add("line5-lesser-of", "5", [field("1"), field("4")], [field("5")])
    add("line5-part3-transfer", "transfer", [field("5")], [destination_id])
    if len(rules) != 11:
        raise ValueError("T2203 SK(S11)MJ page 69 must yield eleven written-only localized rules")
    return rules


def extract_t2203_sks12mj_page70_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map the receipt grid and writable amounts on Saskatchewan Schedule SK(S12)MJ."""
    return _extract_t2203_sks12mj_page70_pdfplumber(pdf_bytes, edition_id, language)


def extract_t2203_sks12mj_page70_rules(
    edition_id: str, language: str, candidates: Sequence[Mapping[str, Any]],
    related_candidates: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve Schedule SK(S12)MJ data-entry and amount-transfer instructions."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 SK(S12)MJ page-70 rules require an official language")
    en = language == "en"
    method = "t2203-sks12mj-page70-v1"
    by_line = {str(c["printed_identifier"]): str(c["field_id"]) for c in candidates
               if c.get("identifier_kind") == "line"}
    receipt_fields = [str(c["field_id"]) for c in candidates if c.get("section_id") == "SK(S12)MJ-receipts"]
    amount_fields = [str(c["field_id"]) for c in candidates
                     if c.get("section_id") == "SK(S12)MJ-receipts"
                     and str(c.get("printed_identifier", "")).endswith("-amount")]
    target_id = f"T2203:{edition_id}:line_column:58340.4:0:decimal"
    related_ids = {str(c.get("field_id")) for c in related_candidates}
    if target_id not in related_ids:
        raise ValueError("T2203 SK(S12)MJ Part 3 line-58340 destination field is missing")
    texts = ({
        "eligibility": "Eligible expenses must be paid or incurred between October 1, 2024 and December 31, 2025 by you or an eligible family member and have not been paid directly by any third party.",
        "receipts": "Do not include your receipts but keep them in case you are asked to provide them later.",
        "extra-space": "If you need more space, attach an additional sheet of paper.",
        "line1": "Total amount paid from all sales slips and contracts included in the table above (maximum $5,000)",
        "age-cap": "If you and all eligible family members were 65 years of age or older at the end of the year, your total eligible expenses have a maximum of $6,000.",
        "line3": "Line 1 minus line 2",
        "line4": "Amount of eligible expenses included in the amount on line 3 being claimed by other eligible family members",
        "line5": 'Line 3 minus line 4 (if negative, enter "0")',
        "transfer": "Enter this amount on line 58340 in the SK column in Part 3 of your Form T2203.",
    } if en else {
        "eligibility": "Les dépenses admissibles doivent être payées ou engagées entre le 1er octobre 2024 et 31 décembre 2025 par vous ou un membre admissible de votre famille et ne pas avoir pas été payées directement par un tiers.",
        "receipts": "Ne joignez pas vos reçus mais conservez-les pour pouvoir les fournir sur demande.",
        "extra-space": "Si vous manquez d'espace, ajoutez une feuille supplémentaire.",
        "line1": "Montant total payé selon tous les factures et contrats inclus dans le tableau ci-dessus (maximum 5 000 $)",
        "age-cap": "Si vous et tous les membres admissibles de votre famille aviez 65 ans ou plus à la fin de l'année, le total de vos dépenses admissibles est limité à un maximum de 6 000 $.",
        "line3": "Ligne 1 moins ligne 2",
        "line4": "Montant des dépenses admissibles inclus à la ligne 3 et demandé par d'autres membres admissibles de votre famille",
        "line5": "Ligne 3 moins ligne 4 (si négatif, inscrivez « 0 »)",
        "transfer": "Inscrivez ce montant à la ligne 58340 de la colonne SK de la partie 3 de votre formulaire T2203.",
    })
    def rule(key: str, text_key: str, inputs: list[str], outputs: list[str], constants: list[str] | None = None):
        return {"rule_id": f"T2203:{edition_id}:sks12mj-page70:{key}",
                "rule_kind": "data_entry_instruction" if key in {"eligibility", "receipts", "extra-space"} else "calculation_instruction",
                "rule_text": texts[text_key], "logic_status": "written_only",
                "extraction_method": method, "source_page_index": 69,
                "input_field_ids": inputs, "output_field_ids": outputs,
                "condition_text": None,
                "evidence": {"form_section": "Schedule SK(S12)MJ", "localized_source_text": texts[text_key],
                             "fixed_constants": constants or []}}
    rules = [rule("eligibility", "eligibility", [], receipt_fields),
             rule("receipts", "receipts", [], receipt_fields),
             rule("extra-space", "extra-space", [], receipt_fields),
             rule("line1-receipt-total", "line1", amount_fields, [by_line["1"]],
                  ["$5,000 maximum; $6,000 if all eligible family members are at least age 65"] if en else
                  ["maximum de 5 000 $; maximum de 6 000 $ si tous les membres admissibles ont au moins 65 ans"]),
             rule("line1-age-65-maximum", "age-cap", [], [by_line["1"]],
                  ["$6,000 maximum when all eligible family members are age 65 or older"] if en else
                  ["maximum de 6 000 $ lorsque tous les membres admissibles ont 65 ans ou plus"]),
             rule("line3-base-amount", "line3", [by_line["1"]], [by_line["3"]],
                  ["$1,000 fixed base amount"] if en else ["montant de base fixe de 1 000 $"]),
             rule("line4-other-family-expenses", "line4", [], [by_line["4"]]),
             rule("line5-zero-floor", "line5", [by_line["3"], by_line["4"]], [by_line["5"]], ["0"]),
             rule("line5-part3-transfer", "transfer", [by_line["5"]], [target_id])]
    return rules


def extract_t2203_sk428mj_page71_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map writable age, spouse, dependant, and infirm-dependant cells on SK428MJ."""
    return _extract_t2203_sk428mj_page71_pdfplumber(pdf_bytes, edition_id, language)


def extract_t2203_sk428mj_page71_rules(
    edition_id: str, language: str, candidates: Sequence[Mapping[str, Any]],
    related_candidates: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve SK428MJ worksheet sources, conditions, and Part 3 transfers."""
    if language not in {"en","fr"}:
        raise ValueError("T2203 SK428MJ page 71 rules require an official language")
    en=language=="en"
    method="t2203-sk428mj-page71-v1"
    by={(str(c["section_id"]),str(c["printed_identifier"]),int(c["occurrence"])):str(c["field_id"]) for c in candidates}
    related={str(c.get("field_id")) for c in related_candidates}
    dests={"58080":f"T2203:{edition_id}:line_column:58080.4:0:decimal",
           "58120":f"T2203:{edition_id}:line_column:58120.4:0:decimal",
           "58160":f"T2203:{edition_id}:line_column:58160.4:0:decimal",
           "58200":f"T2203:{edition_id}:line_column:58200.4:0:decimal"}
    missing=set(dests.values())-related
    if missing: raise ValueError(f"T2203 SK428MJ Part 3 destinations are missing: {sorted(missing)}")
    rules=[]
    def add(key,text,inputs=(),outputs=(),constants=(),condition=None,kind="calculation_instruction"):
        rules.append({"rule_id":f"T2203:{edition_id}:sk428mj-page71:{key}","rule_kind":kind,
            "rule_text":text,"logic_status":"written_only","extraction_method":method,
            "source_page_index":70,"input_field_ids":list(inputs),"output_field_ids":list(outputs),
            "condition_text":condition,"evidence":{"form_section":"Worksheet SK428MJ",
                "localized_source_text":text,"fixed_constants":list(constants)}})
    words=(
        ("age-income-source","Amount from line 23600 of your return","Montant de la ligne 23600 de votre déclaration"),
        ("age-floor","Line 2 minus line 3 (if negative, enter \"0\")","Ligne 2 moins ligne 3 (si négatif, inscrivez « 0 »)"),
        ("age-rate","Line 4 multiplied by the percentage from line 5","Ligne 4 multipliée par le pourcentage de la ligne 5"),
        ("age-result","Enter this amount on line 58080 in the SK column in Part 3.","Inscrivez ce montant à la ligne 58080 de la colonne SK de la partie 3."),
        ("spouse-source","Your spouse's or common-law partner's net income from line 23600 of their return","Revenu net de votre époux ou conjoint de fait selon la ligne 23600 de sa déclaration"),
        ("spouse-result","Enter this amount on line 58120 in the SK column in Part 3.","Inscrivez ce montant à la ligne 58120 de la colonne SK de la partie 3."),
        ("dependant-source","Your eligible dependant's net income from line 23600 of their return","Revenu net de votre personne à charge admissible selon la ligne 23600 de sa déclaration"),
        ("dependant-result","Enter this amount on line 58160 in the SK column in Part 3.","Inscrivez ce montant à la ligne 58160 de la colonne SK de la partie 3."),
        ("infirm-eligibility","Complete one column for each dependant. If you have more than three dependants, use a separate sheet of paper.","Remplissez une colonne pour chaque personne à charge. Si vous avez plus de trois personnes à charge, utilisez une feuille séparée."),
        ("infirm-line3","Line 1 minus line 2 (if negative, enter \"0\")","Ligne 1 moins ligne 2 (si négatif, inscrivez « 0 »)"),
        ("infirm-line5","line 3 minus line 4 (if negative, enter \"0\")","ligne 3 moins ligne 4 (si négatif, inscrivez « 0 »)"),
        ("infirm-sum","Add the amounts from line 5 of columns 1, 2, and 3 (and others, if any).","Additionnez les montants de la ligne 5 des colonnes 1, 2 et 3 (et des autres, s'il y en a)."),
        ("infirm-result","Enter this amount on line 58200 in the SK column in Part 3.","Inscrivez ce montant à la ligne 58200 de la colonne SK de la partie 3."),
    )
    t={k:(a if en else b) for k,a,b in words}
    # Source references and worksheet directions remain evidence, not formulas.
    add("age-line23600",t["age-income-source"],outputs=[by[("58080","2",0)]],kind="data_entry_instruction")
    add("age-floor",t["age-floor"],[by[("58080","2",0)]],[by[("58080","4",0)]],constants=["0"])
    add("age-rate",t["age-rate"],[by[("58080","4",0)]],[by[("58080","6",0)]],constants=["15%"] if en else ["15 %"])
    add("age-transfer",t["age-result"],[by[("58080","6",0)]],[dests["58080"]],
        constants=["$43,066 or less: $5,785; $81,633 or more: $0"] if en else ["43 066 $ ou moins : 5 785 $; 81 633 $ ou plus : 0 $"],
        condition="born in 1960 or earlier" if en else "né en 1960 ou avant")
    add("spouse-line23600",t["spouse-source"],outputs=[by[("58120","2",0)]],kind="data_entry_instruction")
    add("spouse-result",("Line 1 minus line 2 (if negative, enter \"0\")" if en else "Ligne 1 moins ligne 2 (si négatif, inscrivez « 0 »)"),
        [by[("58120","2",0)]],[by[("58120","3",0)]],constants=["$19,491 maximum"] if en else ["maximum de 19 491 $"])
    add("spouse-transfer",t["spouse-result"],[by[("58120","3",0)]],[dests["58120"]])
    add("eligible-dependant-line23600",t["dependant-source"],outputs=[by[("58160","2",0)]],kind="data_entry_instruction")
    add("eligible-dependant-result",("Line 1 minus line 2 (if negative, enter \"0\")" if en else "Ligne 1 moins ligne 2 (si négatif, inscrivez « 0 »)"),
        [by[("58160","2",0)]],[by[("58160","3",0)]],constants=["$19,491 maximum"] if en else ["maximum de 19 491 $"])
    add("eligible-dependant-transfer",t["dependant-result"],[by[("58160","3",0)]],[dests["58160"]])
    add("infirm-eligibility",t["infirm-eligibility"],outputs=[by[("58200","2",i)] for i in range(3)],
        condition="dependant age 18 or older with an infirmity" if en else "personne à charge âgée de 18 ans ou plus ayant une déficience",kind="data_entry_instruction")
    for i in range(3):
        add(f"infirm-{i+1}-income",("Dependant's net income from line 23600 of their return" if en else "Revenu net de la personne à charge selon la ligne 23600 de sa déclaration"),
            outputs=[by[("58200","2",i)]],kind="data_entry_instruction")
        add(f"infirm-{i+1}-line3",t["infirm-line3"],[by[("58200","2",i)]],[by[("58200","3",i)]],constants=["$13,986 maximum per dependant"] if en else ["maximum de 13 986 $ par personne à charge"])
        add(f"infirm-{i+1}-claim",("Amount claimed for this dependant on line 58160 in the SK column in Part 3, if any" if en else "Montant demandé pour cette personne à charge à la ligne 58160 dans la colonne SK de la partie 3, si c'est le cas"),
            outputs=[by[("58200","4",i)]],kind="data_entry_instruction")
        add(f"infirm-{i+1}-line5",t["infirm-line5"],[by[("58200","3",i)],by[("58200","4",i)]],[by[("58200","5",i)]],constants=["0"])
    add("infirm-total",t["infirm-sum"],[by[("58200","5",i)] for i in range(3)],[by[("58200","6",0)]])
    add("infirm-transfer",t["infirm-result"],[by[("58200","6",0)]],[dests["58200"]])
    return rules


def extract_t2203_sk428mj_page72_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map Saskatchewan caregiver and disability worksheet cells on PDF page 72."""
    return _extract_t2203_sk428mj_page72_pdfplumber(pdf_bytes, edition_id, language)


def extract_t2203_sk428mj_page72_rules(
    edition_id: str, language: str, candidates: Sequence[Mapping[str, Any]],
    related_candidates: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Store Saskatchewan page-72 written directions and Part 3 transfers."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 SK428MJ page 72 rules require an official language")
    en = language == "en"
    by = {(str(c["section_id"]), str(c["printed_identifier"]), int(c["occurrence"])): str(c["field_id"])
          for c in candidates}
    related = {str(c.get("field_id")) for c in related_candidates}
    destinations = {line: f"T2203:{edition_id}:line_column:{line}.4:0:decimal"
                    for line in ("58400", "58440", "58480")}
    missing = set(destinations.values()) - related
    if missing:
        raise ValueError(f"T2203 SK428MJ page 72 Part 3 destinations are missing: {sorted(missing)}")
    source = {
        "caregiver_income": "Dependant's net income from line 23600 of their return" if en else
            "Revenu net de la personne à charge selon la ligne 23600 de sa déclaration",
        "caregiver_subtract": 'Line 1 minus line 2 (if negative, enter "0")' if en else
            'Ligne 1 moins ligne 2 (si négatif, inscrivez « 0 »)',
        "caregiver_claim": "Amount claimed for this dependant on line 58160 in the SK column in Part 3, if any" if en else
            "Montant demandé pour cette personne à charge à la ligne 58160 dans la colonne SK de la partie 3, si c'est le cas",
        "caregiver_allowable": 'Allowable amount for this dependant: line 3 minus line 4 (if negative, enter "0")' if en else
            'Montant admissible pour cette personne à charge : ligne 3 moins ligne 4 (si négatif, inscrivez « 0 »)',
        "caregiver_sum": "Add the amounts from line 5 of columns 1, 2, and 3 (and others, if any)." if en else
            "Additionnez les montants de la ligne 5 des colonnes 1, 2 et 3 (et des autres, s'il y en a).",
        "caregiver_transfer": "Enter this amount from on line 58400 in the SK column in Part 3." if en else
            "Inscrivez ce montant à la ligne 58400 de la colonne SK de la partie 3.",
        "self_expenses": "Total child care and attendant care expenses for you, claimed by you or another person" if en else
            "Total des frais de garde d'enfants et de préposé aux soins pour vous, demandés par vous ou par une autre personne",
        "subtract5": 'Line 3 minus line 4 (if negative, enter "0")' if en else
            'Ligne 3 moins ligne 4 (si négatif, inscrivez « 0 »)',
        "subtract6": 'Line 2 minus line 5 (if negative, enter "0")' if en else
            'Ligne 2 moins ligne 5 (si négatif, inscrivez « 0 »)',
        "add7": "Line 1 plus line 6" if en else "Ligne 1 plus ligne 6",
        "self_transfer": "Enter this amount from on line 58440 in the SK column in Part 3." if en else
            "Inscrivez ce montant à la ligne 58440 de la colonne SK de la partie 3.",
        "transfer_eligibility": "Complete this calculation for each dependant. If you have more than one dependant, use a separate sheet of paper." if en else
            "Faites ce calcul pour chaque personne à charge. Si vous avez plus d'une personne à charge, utilisez une feuille séparée.",
        "transfer_nonresident": "Note: If your dependant was not a resident of Saskatchewan at the end of the year, Form SK428 and the calculation for line 58440 must be completed for the dependant as if they were a resident of Saskatchewan at the end of the year." if en else
            "Remarque : Si votre personne à charge n'était pas résidente de la Saskatchewan à la fin de l'année, le formulaire SK428 et le calcul pour la ligne 58440 doivent être remplis pour la personne à charge comme si elle était résidente de la Saskatchewan à la fin de l'année.",
        "transfer_minor": "If the dependant was under 18 years of age on December 31, 2025, complete lines 2 to 12." if en else
            "Si la personne à charge avait moins de 18 ans le 31 décembre 2025, remplissez les lignes 2 à 12.",
        "transfer_adult": 'If the dependant was 18 years of age or older, enter "0" on line 6 and continue on line 7.' if en else
            'Si la personne à charge avait 18 ans ou plus, inscrivez « 0 » à la ligne 6 et continuez à la ligne 7.',
        "transfer_expenses": "Total child care and attendant care expenses for this dependant claimed by you or another person" if en else
            "Total des frais de garde d'enfants et de préposé aux soins pour cette personne à charge demandés par vous ou par une autre personne",
        "transfer_sk428": "Enter the amount from line 35 of the dependant's Form SK428." if en else
            "Inscrivez le montant selon la ligne 35 du formulaire SK428 de la personne à charge.",
        "transfer_add9": "Line 7 plus line 8" if en else "Ligne 7 plus ligne 8",
        "transfer_taxable": "Dependant's taxable income from line 26000 of their return" if en else
            "Revenu imposable de la personne à charge selon la ligne 26000 de sa déclaration",
        "transfer_subtract11": 'Line 9 minus line 10 (if negative, enter "0")' if en else
            'Ligne 9 moins ligne 10 (si négatif, inscrivez « 0 »)',
        "transfer_less": "Enter whichever is less: amount from line 7 or line 11" if en else
            "Inscrivez le montant le moins élevé : ligne 7 ou ligne 11",
        "transfer_total": "Enter the total of allowable amounts claimed for all dependants on line 58480 in the SK column in Part 3." if en else
            "Inscrivez le total des montants admissibles demandés pour toutes les personnes à charge à la ligne 58480 de la colonne SK de la partie 3.",
    }
    rules: list[dict[str, Any]] = []

    def add(key: str, inputs: Sequence[str], outputs: Sequence[str], *, condition: str | None = None,
            constants: Sequence[str] = ()) -> None:
        text = source[key]
        rules.append({"rule_id": f"T2203:{edition_id}:sk428mj-page72:{key}:{len(rules)}",
            "rule_kind": "calculation_instruction", "rule_text": text,
            "logic_status": "written_only", "extraction_method": "t2203-sk428mj-page72-v1",
            "source_page_index": 71, "input_field_ids": list(inputs), "output_field_ids": list(outputs),
            "condition_text": condition,
            "evidence": {"form_section": "SK428MJ worksheets page 72", "localized_source_text": text,
                         "fixed_constants": list(constants)}})

    for occurrence in range(3):
        add("caregiver_income", [], [by[("58400", "2", occurrence)]])
        add("caregiver_subtract", [by[("58400", "2", occurrence)]], [by[("58400", "3", occurrence)]])
        add("caregiver_claim", [], [by[("58400", "4", occurrence)]])
        add("caregiver_allowable", [by[("58400", "3", occurrence)], by[("58400", "4", occurrence)]],
            [by[("58400", "5", occurrence)]],
            constants=["$13,986 maximum per dependant" if en else "maximum de 13 986 $ par personne à charge"])
    caregiver_total = by[("58400", "6", 0)]
    add("caregiver_sum", [by[("58400", "5", i)] for i in range(3)], [caregiver_total])
    add("caregiver_transfer", [caregiver_total], [destinations["58400"]])
    self3, self5, self6, self7 = (by[("58440", step, 0)] for step in ("3", "5", "6", "7"))
    add("self_expenses", [], [self3], condition="under 18 on December 31, 2025" if en else "moins de 18 ans le 31 décembre 2025")
    add("subtract5", [self3], [self5])
    add("subtract6", [self5], [self6])
    add("add7", [self6], [self7], constants=["$27,972 maximum" if en else "maximum de 27 972 $"])
    add("self_transfer", [self7], [destinations["58440"]])

    transfer = {step: by[("58480", step, 0)] for step in ("3", "5", "6", "7", "8", "9", "10", "11", "12")}
    add("transfer_eligibility", [], [transfer["3"]])
    add("transfer_nonresident", [], [transfer["3"]])
    add("transfer_minor", [], [transfer["3"]])
    add("transfer_adult", [], [transfer["6"]])
    add("transfer_expenses", [], [transfer["3"]])
    add("subtract5", [transfer["3"]], [transfer["5"]])
    add("subtract6", [transfer["5"]], [transfer["6"]])
    add("add7", [transfer["6"]], [transfer["7"]],
        constants=["$27,972 maximum" if en else "maximum de 27 972 $"])
    add("transfer_sk428", [], [transfer["8"]])
    add("transfer_add9", [transfer["7"], transfer["8"]], [transfer["9"]])
    add("transfer_taxable", [], [transfer["10"]])
    add("transfer_subtract11", [transfer["9"], transfer["10"]], [transfer["11"]])
    add("transfer_less", [transfer["7"], transfer["11"]], [transfer["12"]])
    add("transfer_total", [transfer["12"]], [destinations["58480"]])
    return rules


def extract_t2203_sk428mj_page66_dividend_destination(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map the Saskatchewan Part 4 line-15 dividend credit on PDF page 66."""
    return _extract_t2203_sk428mj_page66_dividend_pdfplumber(pdf_bytes, edition_id, language)

def extract_t2203_sk428mj_page73_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map the Saskatchewan medical, dividend, and political worksheets on page 73."""
    return _extract_t2203_sk428mj_page73_pdfplumber(pdf_bytes, edition_id, language)


def extract_t2203_sk428mj_page73_rules(
    edition_id: str, language: str, candidates: Sequence[Mapping[str, Any]],
    related_candidates: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve the page-73 SK worksheets as localized, written-only instructions."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 SK428MJ page 73 rules require an official language")
    en = language == "en"
    by_id = {str(field["field_id"]): field for field in candidates}
    by = {(str(field["section_id"]), str(field["printed_identifier"]), int(field["occurrence"])): str(field["field_id"])
          for field in candidates}
    related = {str(field.get("field_id")) for field in related_candidates}
    me_dest = f"T2203:{edition_id}:line_column:ME.4:0:decimal"
    dividend_dest = f"T2203:{edition_id}:sk428mj:part4:line:15:0:decimal"
    political_dest = f"T2203:{edition_id}:sk428mj:tax-payable:line:35:0:decimal"
    political_source = f"T2203:{edition_id}:sk428mj:tax-payable:line:34:0:decimal"
    missing = {me_dest, dividend_dest, political_dest, political_source} - related
    if missing:
        raise ValueError(f"T2203 SK428MJ page-73 destinations are missing: {sorted(missing)}")
    source = {
        "medical_source": "Medical expenses from line 33099 of your return" if en else
            "Frais médicaux selon la ligne 33099 de votre déclaration",
        "medical_limit": "Enter whichever is less: $2,681 or 3% of the amount on line 23600 of your return" if en else
            "Inscrivez le montant le moins élevé : 2 681 $ ou 3 % du montant de la ligne 23600 de votre déclaration",
        "medical_subtract": 'Line 1 minus line 2 (if negative, enter "0")' if en else
            'Ligne 1 moins ligne 2 (si négatif, inscrivez « 0 »)',
        "medical_transfer": "Enter this amount on line ME in the SK column in Part 3." if en else
            "Inscrivez ce montant à la ligne FM de la colonne SK de la partie 3.",
        "dividend_a": "Amount from line 12000 of your return" if en else "Montant de la ligne 12000 de votre déclaration",
        "dividend_b": "Amount from line 12010 of your return" if en else "Montant de la ligne 12010 de votre déclaration",
        "dividend_c": "Amount A minus amount B" if en else "Montant A moins montant B",
        "dividend_1": "× 2.519%" if en else "× 2,519 %",
        "dividend_2": "× 11%" if en else "× 11 %",
        "dividend_3": "Line 1 plus line 2" if en else "Ligne 1 plus ligne 2",
        "dividend_transfer": "Enter this amount from line 3 on line 15 of Form SK428MJ in Part 4." if en else
            "Inscrivez ce montant à la ligne 15 du formulaire SK428MJ de la partie 4.",
        "political_high": "If your total political contributions are more than $1,275, enter $650 on line 35 of Form SK428MJ in Part 4." if en else
            "Si le total de vos contributions politiques est plus de 1 275 $, inscrivez 650 $ à la ligne 35 du formulaire SK428MJ de la partie 4.",
        "political_select": "If not, use the amount from line 63554 of Form SK428MJ to complete the appropriate column below." if en else
            "Sinon, utilisez le montant de la ligne 63554 du formulaire SK428MJ pour remplir la colonne appropriée ci-dessous.",
        "political_source": "Enter your total political contributions from line 63554 of Form SK428MJ in Part 4." if en else
            "Inscrivez le total de vos contributions politiques selon la ligne 63554 du formulaire SK428MJ de la partie 4.",
        "political_diff": "Line 1 minus line 2 (cannot be negative)" if en else
            "Ligne 1 moins ligne 2 (ne peut pas être négatif)",
        "political_rate": "Line 3 multiplied by the percentage from line 4" if en else
            "Ligne 3 multipliée par le pourcentage de la ligne 4",
        "political_sum": "Line 5 plus line 6" if en else "Ligne 5 plus ligne 6",
        "political_transfer": "Enter this amount on line 35 of Form SK428MJ in Part 4." if en else
            "Inscrivez ce montant à la ligne 35 du formulaire SK428MJ de la partie 4.",
    }
    rules: list[dict[str, Any]] = []

    def add(key: str, inputs: Sequence[str], outputs: Sequence[str], *, condition: str | None = None,
            constants: Sequence[str] = (), rule_id_suffix: str | None = None) -> None:
        text = source[key]
        rules.append({"rule_id": f"T2203:{edition_id}:sk428mj-page73:{rule_id_suffix or key}:{len(rules)}",
            "rule_kind": "calculation_instruction", "rule_text": text,
            "logic_status": "written_only", "extraction_method": "t2203-sk428mj-page73-v1",
            "source_page_index": 72, "input_field_ids": list(inputs), "output_field_ids": list(outputs),
            "condition_text": condition, "evidence": {"form_section": "SK428MJ worksheets page 73",
                "localized_source_text": text, "fixed_constants": list(constants)}})

    med1, med2, med3 = (by[("ME", step, 0)] for step in ("1", "2", "3"))
    add("medical_source", [], [med1])
    add("medical_limit", [], [med2], constants=["$2,681 or 3%" if en else "2 681 $ ou 3 %"])
    add("medical_subtract", [med1, med2], [med3], constants=["0"])
    add("medical_transfer", [med3], [me_dest])

    A, B, C = (by[("SK428MJ-line15", step, 0)] for step in ("A", "B", "C"))
    one, two, three = (by[("SK428MJ-line15", step, 0)] for step in ("1", "2", "3"))
    add("dividend_a", [], [A])
    add("dividend_b", [], [B])
    add("dividend_c", [A, B], [C])
    add("dividend_1", [B], [one], constants=["2.519%" if en else "2,519 %"])
    add("dividend_2", [C], [two], constants=["11%" if en else "11 %"])
    add("dividend_3", [one, two], [three])
    add("dividend_transfer", [three], [dividend_dest])

    branch_labels = {
        "up_to_400": "Line 63554 is $400 or less" if en else "La ligne 63554 est de 400 $ ou moins",
        "over_400_to_750": "Line 63554 is more than $400 but not more than $750" if en else
            "La ligne 63554 est plus de 400 $ mais pas plus que 750 $",
        "over_750": "Line 63554 is more than $750" if en else "La ligne 63554 est plus de 750 $",
    }
    add("political_high", [], [political_dest], condition=source["political_high"],
        constants=( ["$1,275 threshold", "$650 credit"] if en
                    else ["1 275 $ seuil", "650 $ crédit"] ))
    add("political_select", [political_source],
        [by[(f"SK428MJ-line35-{branch}", "1", index)]
         for index, branch in enumerate(("up_to_400", "over_400_to_750", "over_750"))],
        condition=source["political_select"])
    branch_constants = {
        "up_to_400": (["$0", "75%", "$0"] if en else ["0 $", "75 %", "0 $"]),
        "over_400_to_750": (["$400", "50%", "$300"] if en else ["400 $", "50 %", "300 $"]),
        "over_750": (["$750", "33.33%", "$475"] if en else ["750 $", "33,33 %", "475 $"]),
    }
    for branch in ("up_to_400", "over_400_to_750", "over_750"):
        occurrence = ("up_to_400", "over_400_to_750", "over_750").index(branch)
        def field(step: str) -> str:
            return by[(f"SK428MJ-line35-{branch}", step, occurrence)]
        add("political_source", [], [field("1")], condition=branch_labels[branch],
            rule_id_suffix=f"political_{branch}_source")
        add("political_diff", [field("1")], [field("3")], condition=branch_labels[branch],
            constants=branch_constants[branch][:1], rule_id_suffix=f"political_{branch}_difference")
        add("political_rate", [field("3")], [field("5")], condition=branch_labels[branch],
            constants=branch_constants[branch][1:2], rule_id_suffix=f"political_{branch}_rate")
        add("political_sum", [field("5")], [field("7")], condition=branch_labels[branch],
            constants=branch_constants[branch][2:], rule_id_suffix=f"political_{branch}_sum")
        add("political_transfer", [field("7")], [political_dest], condition=branch_labels[branch],
            rule_id_suffix=f"political_{branch}_transfer")
    return rules


def extract_t2203_ab428mj_page74_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map Alberta's six-bracket Part 4 tax table on PDF page 74."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 AB428MJ page 74 requires an official language")
    en = language == "en"
    heading = ("Part 4 – Alberta Tax (multiple jurisdictions)" if en else
               "Partie 4 – Impôt de l'Alberta (administrations multiples)")
    branches = (
        ("up_to_60000", "Line 1 is $60,000 or less" if en else "La ligne 1 est de 60 000 $ ou moins",
         0., 8., 0.),
        ("over_60000_to_151234", "Line 1 is more than $60,000 but not more than $151,234" if en else
         "La ligne 1 est plus de 60 000 $ mais pas plus que 151 234 $", 60000., 10., 4800.),
        ("over_151234_to_181481", "Line 1 is more than $151,234 but not more than $181,481" if en else
         "La ligne 1 est plus de 151 234 $ mais pas plus que 181 481 $", 151234., 12., 13923.40),
        ("over_181481_to_241974", "Line 1 is more than $181,481 but not more than $241,974" if en else
         "La ligne 1 est plus de 181 481 $ mais pas plus que 241 974 $", 181481., 13., 17553.04),
        ("over_241974_to_362961", "Line 1 is more than $241,974 but not more than $362,961" if en else
         "La ligne 1 est plus de 241 974 $ mais pas plus que 362 961 $", 241974., 14., 25417.13),
        ("over_362961", "Line 1 is more than $362,961" if en else "La ligne 1 est plus de 362 961 $",
         362961., 15., 42355.31),
    )
    from .pdf_geometry import read_pdf_geometry

    pages = read_pdf_geometry(pdf_bytes, page_indices=(73,))
    if not pages:
        raise ValueError("T2203 Alberta Part 4 page 74 is missing")
    page = pages[0]
    text = " ".join(page.text.split())
    text_tokens = set(re.findall(r"[^\W_]+", text.casefold()))
    required_tokens = re.findall(
        r"[^\W_]+", " ".join((heading, *(branch[1] for branch in branches))).casefold(),
    )
    if not all(token in text_tokens for token in required_tokens):
        raise ValueError("T2203 AB428MJ page-74 localized heading or bracket labels are missing")
    words = [
        (item.bbox.left, item.bbox.top, item.bbox.right, item.bbox.bottom, item.text, 0, 0, 0)
        for item in page.of_kind("word")
    ]
    horizontal, vertical = page.axis_aligned_segments()
    columns = ((296.8, 378.5, 360.), (392.8, 474.5, 456.), (488.8, 570.5, 552.))
    specs: list[tuple[str, str, int, float, float, float, float, float, float, str]] = []
    specs.append(("line1", "1", 0, 488.8, 570.5, 552., 99., 111., 102., "line"))
    for occurrence, (branch_id, _condition, _threshold, _rate, _base) in enumerate(branches):
        x0, x1, divider = columns[occurrence % 3]
        y_offset = (0. if en else 3.) if occurrence < 3 else (0. if en else 9.)
        if occurrence < 3:
            for step, top, bottom, marker_y in (
                ("2", 171., 183., 174.), ("4", 195., 207., 198.),
                ("6", 219., 231., 222.), ("8", 243., 267., 258.),
            ):
                specs.append((branch_id, step, occurrence, x0 if step == "2" else x0 + 12.,
                              x1, divider, top + y_offset, bottom + y_offset,
                              marker_y + y_offset, "worksheet_step"))
        else:
            for step, top, bottom, marker_y in (
                ("9", 327., 339., 330.), ("11", 351., 363., 354.),
                ("13", 375., 387., 378.), ("15", 399., 423., 414.),
            ):
                specs.append((branch_id, step, occurrence - 3,
                              x0 if step == "9" else x0 + 12., x1, divider,
                              top + y_offset, bottom + y_offset, marker_y + y_offset,
                              "worksheet_step"))
    specs.append(("line16", "16", 0, 500.8, 570.5, 552.,
                  450. if en else 462., 462. if en else 474., 453. if en else 465., "line"))
    out: list[dict[str, Any]] = []
    for section, step, occurrence, x0, x1, divider, top, bottom, marker_y, kind in specs:
        marker_x = 576.
        markers = [w for w in words if w[4] == step and abs(w[0] - marker_x) < 1.1
                   and abs(w[1] - marker_y) < 1.1]
        if len(markers) != 1:
            raise ValueError(f"T2203 AB428MJ line/step {step} marker is not unique")
        covered = x0
        for left, right in sorted((left, right) for y, left, right in horizontal
                                  if abs(y - bottom) < .25 and right >= x0 - .8 and left <= x1 + .8):
            if left > covered + .9:
                break
            covered = max(covered, right)
        if (covered < x1 - .8 or not any(abs(x - divider) < .3 and y0 - .3 <= top
                                         and y1 + 1.2 >= bottom for x, y0, y1 in vertical)):
            raise ValueError(f"T2203 AB428MJ line/step {step} amount-cell geometry is missing")
        if section == "line1":
            description = ("Taxable income from line 26000 of your return" if en else
                           "Revenu imposable selon la ligne 26000 de votre déclaration")
            field_id = f"T2203:{edition_id}:ab428mj:part4:line:1:0:decimal"
            branch_id = None
        elif section == "line16":
            description = ("Alberta tax on taxable income from line 8 or line 15" if en else
                           "Impôt de l'Alberta sur le revenu imposable selon la ligne 8 ou la ligne 15")
            field_id = f"T2203:{edition_id}:ab428mj:part4:line:16:0:decimal"
            branch_id = None
        else:
            if step in {"2", "9"}:
                description = "Amount from line 1" if en else "Montant de la ligne 1"
            else:
                description = ({
                    "4": "Line 2 minus line 3, not below zero",
                    "6": "Line 4 multiplied by the rate on line 5",
                    "8": "Line 6 plus the base amount on line 7",
                    "11": "Line 9 minus line 10, not below zero",
                    "13": "Line 11 multiplied by the rate on line 12",
                    "15": "Line 13 plus the base amount on line 14",
                } if en else {
                    "4": "Ligne 2 moins ligne 3, sans montant négatif",
                    "6": "Ligne 4 multipliée par le taux de la ligne 5",
                    "8": "Ligne 6 plus le montant de base de la ligne 7",
                    "11": "Ligne 9 moins ligne 10, sans montant négatif",
                    "13": "Ligne 11 multipliée par le taux de la ligne 12",
                    "15": "Ligne 13 plus le montant de base de la ligne 14",
                })[step]
            field_id = f"T2203:{edition_id}:ab428mj:tax-table:{section}:line:{step}:0:decimal"
            branch_id = section
        out.append({"field_id": field_id, "identifier_kind": kind,
            "printed_identifier": step, "section_id": f"AB428MJ-{section}",
            "occurrence": occurrence, "value_type": "decimal", "description": description,
            "page_index": 73, "bbox": [x0 + .5, top + .5, x1 - .5, bottom - .5],
            "label_bbox": list(map(float, markers[0][:4])),
            "coordinate_space": page.coordinate_space,
            "decimal_divider_x": divider, "extraction_method": "t2203-ab428mj-page74-v1",
            "status": "geometry_candidate_review_required",
            "evidence": {"form_section": "AB428MJ Part 4", "printed_line_or_step": step,
                "branch_id": branch_id, "cell_bounds": [x0, top, x1, bottom],
                "decimal_divider_x": divider, "printed_operators_excluded": True}})
    if len(out) != 26 or len({field["field_id"] for field in out}) != 26:
        raise ValueError(f"T2203 AB428MJ page 74 expected 26 unique fields, found {len(out)}")
    return out


def extract_t2203_ab428mj_page74_rules(
    edition_id: str, language: str, candidates: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve Alberta's six-bracket tax table and transfer as bilingual written rules."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 AB428MJ page-74 rules require an official language")
    en = language == "en"
    by = {(str(field["section_id"]), str(field["printed_identifier"])): str(field["field_id"])
          for field in candidates}
    line1 = by[("AB428MJ-line1", "1")]
    line16 = by[("AB428MJ-line16", "16")]
    branch_specs = (
        ("up_to_60000", "Line 1 is $60,000 or less" if en else "La ligne 1 est de 60 000 $ ou moins",
         "0" if en else "0 $", "8%" if en else "8 %", "0.00" if en else "0,00"),
        ("over_60000_to_151234", "Line 1 is more than $60,000 but not more than $151,234" if en else
         "La ligne 1 est plus de 60 000 $ mais pas plus que 151 234 $",
         "$60,000" if en else "60 000 $", "10%" if en else "10 %", "4,800.00" if en else "4 800,00"),
        ("over_151234_to_181481", "Line 1 is more than $151,234 but not more than $181,481" if en else
         "La ligne 1 est plus de 151 234 $ mais pas plus que 181 481 $",
         "$151,234" if en else "151 234 $", "12%" if en else "12 %", "13,923.40" if en else "13 923,40"),
        ("over_181481_to_241974", "Line 1 is more than $181,481 but not more than $241,974" if en else
         "La ligne 1 est plus de 181 481 $ mais pas plus que 241 974 $",
         "$181,481" if en else "181 481 $", "13%" if en else "13 %", "17,553.04" if en else "17 553,04"),
        ("over_241974_to_362961", "Line 1 is more than $241,974 but not more than $362,961" if en else
         "La ligne 1 est plus de 241 974 $ mais pas plus que 362 961 $",
         "$241,974" if en else "241 974 $", "14%" if en else "14 %", "25,417.13" if en else "25 417,13"),
        ("over_362961", "Line 1 is more than $362,961" if en else "La ligne 1 est plus de 362 961 $",
         "$362,961" if en else "362 961 $", "15%" if en else "15 %", "42,355.31" if en else "42 355,31"),
    )
    source = {
        "taxable_income": "Enter your taxable income from line 26000 of your return." if en else
            "Inscrivez votre revenu imposable selon la ligne 26000 de votre déclaration.",
        "amount_from_line1": "Amount from line 1" if en else "Montant de la ligne 1",
        "subtract_first": "Line 2 minus line 3 (cannot be negative)" if en else
            "Ligne 2 moins ligne 3 (ne peut pas être négatif)",
        "multiply_first": "Line 4 multiplied by the percentage from line 5" if en else
            "Ligne 4 multipliée par le pourcentage de la ligne 5",
        "sum_first": "Line 6 plus line 7" if en else "Ligne 6 plus ligne 7",
        "subtract_second": "Line 9 minus line 10 (cannot be negative)" if en else
            "Ligne 9 moins ligne 10 (ne peut pas être négatif)",
        "multiply_second": "Line 11 multiplied by the percentage from line 12" if en else
            "Ligne 11 multipliée par le pourcentage de la ligne 12",
        "sum_second": "Line 13 plus line 14" if en else "Ligne 13 plus ligne 14",
        "transfer_first": "If you completed lines 2 to 8 for a column above, enter the amount from line 8 on line 16 and continue on line 17." if en else
            "Si vous avez rempli les lignes 2 à 8 pour une colonne ci-dessus, inscrivez le montant de la ligne 8 à la ligne 16 et continuez à la ligne 17.",
        "transfer_second": "If you completed lines 9 to 15 for a column above, enter the amount from line 15 on line 16 and continue on line 17." if en else
            "Si vous avez rempli les lignes 9 à 15 pour une colonne ci-dessus, inscrivez le montant de la ligne 15 à la ligne 16 et continuez à la ligne 17.",
    }
    rules: list[dict[str, Any]] = []

    def add(key: str, inputs: Sequence[str], outputs: Sequence[str], *, condition: str | None = None,
            constants: Sequence[str] = (), suffix: str | None = None) -> None:
        rule_text = source[key]
        rules.append({"rule_id": f"T2203:{edition_id}:ab428mj-page74:{suffix or key}:{len(rules)}",
            "rule_kind": "calculation_instruction", "rule_text": rule_text,
            "logic_status": "written_only", "extraction_method": "t2203-ab428mj-page74-v1",
            "source_page_index": 73, "input_field_ids": list(inputs),
            "output_field_ids": list(outputs), "condition_text": condition,
            "evidence": {"form_section": "AB428MJ Part 4", "localized_source_text": rule_text,
                "fixed_constants": list(constants)}})

    add("taxable_income", [], [line1])
    for occurrence, (branch, condition, threshold, rate, base) in enumerate(branch_specs):
        if occurrence < 3:
            input_step, result_step, rate_step, total_step = "2", "4", "6", "8"
            subtract_key, multiply_key, sum_key = "subtract_first", "multiply_first", "sum_first"
            threshold_evidence = threshold
        else:
            input_step, result_step, rate_step, total_step = "9", "11", "13", "15"
            subtract_key, multiply_key, sum_key = "subtract_second", "multiply_second", "sum_second"
            threshold_evidence = threshold
        input_id = by[(f"AB428MJ-{branch}", input_step)]
        diff_id = by[(f"AB428MJ-{branch}", result_step)]
        rate_id = by[(f"AB428MJ-{branch}", rate_step)]
        total_id = by[(f"AB428MJ-{branch}", total_step)]
        add("amount_from_line1", [line1], [input_id], condition=condition,
            suffix=f"{branch}-source")
        add(subtract_key, [input_id], [diff_id], condition=condition,
            constants=[threshold_evidence], suffix=f"{branch}-difference")
        add(multiply_key, [diff_id], [rate_id], condition=condition,
            constants=[rate], suffix=f"{branch}-rate")
        add(sum_key, [rate_id], [total_id], condition=condition,
            constants=[base], suffix=f"{branch}-sum")
    add("transfer_first", [by[(f"AB428MJ-{branch_specs[0][0]}", "8")],
                           by[(f"AB428MJ-{branch_specs[1][0]}", "8")],
                           by[(f"AB428MJ-{branch_specs[2][0]}", "8")]], [line16])
    add("transfer_second", [by[(f"AB428MJ-{branch_specs[3][0]}", "15")],
                            by[(f"AB428MJ-{branch_specs[4][0]}", "15")],
                            by[(f"AB428MJ-{branch_specs[5][0]}", "15")]], [line16])
    return rules


def extract_t2203_ab428mj_prior_page_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map the three Alberta carry-forward cells consumed by page 75."""
    return _extract_t2203_ab428mj_prior_page_pdfplumber(pdf_bytes, edition_id, language)

def extract_t2203_ab428mj_page75_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map Alberta tax adjustments and the Part 5 carry-forward on PDF page 75."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 AB428MJ page 75 requires an official language")
    en = language == "en"
    heading = "Adjustments for residents of Alberta" if en else "Rajustements pour les résidents de l'Alberta"
    from .pdf_geometry import read_pdf_geometry

    pages = read_pdf_geometry(pdf_bytes, page_indices=(74,))
    if not pages:
        raise ValueError("T2203 Alberta Part 4 page 75 is missing")
    page = pages[0]
    text = " ".join(page.text.split())
    text_tokens = set(re.findall(r"[^\W_]+", text.casefold()))
    heading_tokens = re.findall(r"[^\W_]+", heading.casefold())
    if not all(token in text_tokens for token in heading_tokens):
        raise ValueError("T2203 Alberta page-75 localized heading is missing")
    required = (
            ("Amount from line 27 of the previous page" if en else "Montant de la ligne 27 de la page précédente"),
            ("Total of amounts from lines 58330 and 58360" if en else "Total des montants selon les lignes 58330 et 58360"),
            ("Line 29 plus line 30" if en else "Ligne 29 plus ligne 30"),
            ("Line 31 multiplied by the percentage from line 34" if en else "Ligne 31 multipliée par le pourcentage de la ligne 34"),
            ("Alberta political contributions tax credit" if en else "Crédit d'impôt de l'Alberta pour contributions politiques"),
            ("Alberta supplemental tax credit" if en else "Crédit d'impôt supplémentaire de l'Alberta"),
            ("Enter this amount on line 8 in Part 5 of your Form T2203" if en else
             "Inscrivez ce montant à la ligne 8 de la partie 5 de votre formulaire T2203"),
    )
    if not all(label.casefold() in text.casefold() for label in required):
        raise ValueError("T2203 Alberta page-75 localized instructions do not match")
        # Fields use the printed line marker as a hard anchor. French lines 29–39
        # are six points lower; wrapped lines 40–43 move down eighteen points.
    specs = (
            ("28", 0, "decimal", 488.8, 570.5, 552., 39., 51., 576., 42., "Amount from line 27" if en else "Montant de la ligne 27"),
            ("29", 0, "decimal", 380.8, 462.5, 444., 93., 105., 468., 96., "Total of amounts from lines 58330 and 58360" if en else "Total des montants selon les lignes 58330 et 58360"),
            ("30", 0, "decimal", 392.8, 462.5, 444., 105., 117., 468., 108., "Alberta dividend tax credit from line 20" if en else "Crédit d'impôt de l'Alberta pour dividendes selon la ligne 20"),
            ("31", 0, "decimal", 392.8, 462.5, 444., 117., 129., 468., 120., "Line 29 plus line 30" if en else "Ligne 29 plus ligne 30"),
            ("33", 0, "percentage", 284.8, 342.3, None, 141., 153., 360., 144., "Percentage from line 26" if en else "Pourcentage de la ligne 26"),
            ("34", 0, "percentage", 284.8, 342.3, None, 153., 165., 468., 156., "Line 32 minus line 33" if en else "Ligne 32 moins ligne 33"),
            ("34", 1, "percentage", 392.8, 450.3, None, 153., 165., 468., 156., "Line 34 percentage input" if en else "Pourcentage de la ligne 34"),
            ("35", 0, "decimal", 500.8, 570.5, 552., 165., 177., 576., 168., "Line 31 multiplied by the percentage from line 34" if en else "Ligne 31 multipliée par le pourcentage de la ligne 34"),
            ("36", 0, "decimal", 500.8, 570.5, 552., 177., 189., 576., 180., "Adjusted Alberta income tax" if en else "Impôt sur le revenu de l'Alberta rajusté"),
            ("37", 0, "decimal", 500.8, 570.5, 552., 189., 201., 576., 192., "Provincial foreign tax credit" if en else "Crédit provincial pour impôt étranger"),
            ("38", 0, "decimal", 500.8, 570.5, 552., 201., 213., 576., 204., "Line 36 minus line 37" if en else "Ligne 36 moins ligne 37"),
            ("39", 0, "decimal", 380.8, 462.5, 444., 213., 225., 468., 216., "Alberta political contributions made in 2025" if en else "Contributions politiques de l'Alberta versées en 2025"),
            ("40", 0, "decimal", 500.8, 570.5, 552., 225., 237., 576., 228., "Alberta political contributions tax credit" if en else "Crédit d'impôt de l'Alberta pour contributions politiques"),
            ("41", 0, "decimal", 500.8, 570.5, 552., 237., 249., 576., 240., "Line 38 minus line 40" if en else "Ligne 38 moins ligne 40"),
            ("42", 0, "decimal", 500.8, 570.5, 552., 249., 261., 576., 252., "Alberta supplemental tax credit" if en else "Crédit d'impôt supplémentaire de l'Alberta"),
            ("43", 0, "decimal", 500.8, 570.5, 552., 261., 285., 576., 276., "Alberta tax" if en else "Impôt de l'Alberta"),
    )
    def row_shift(line: str) -> float:
        if en:
            return 0.
        return -3. if line == "28" else (18. if line in {"40", "41", "42", "43"} else 6.)
    horizontal, vertical = page.axis_aligned_segments()
    words = [
        (item.bbox.left, item.bbox.top, item.bbox.right, item.bbox.bottom, item.text, 0, 0, 0)
        for item in page.of_kind("word")
    ]
    fields = []
    for line, occurrence, value_type, x0, x1, divider, base_top, base_bottom, marker_x, marker_y, description in specs:
        shift = row_shift(line)
        top, bottom, anchor_y = base_top + shift, base_bottom + shift, marker_y + shift
        anchors = [word for word in words if word[4] == line and abs(word[0] - marker_x) < .8
                   and abs(word[1] - anchor_y) < .8]
        if len(anchors) != 1:
            raise ValueError(f"T2203 Alberta page-75 line {line} marker is not unique")
        anchor = anchors[0]
        covered = x0
        for left, right in sorted((left, right) for y, left, right in horizontal
                                  if abs(y - bottom) < .25 and right >= x0 - .8 and left <= x1 + .8):
            if left > covered + .9:
                break
            covered = max(covered, right)
        if covered < x1 - .8:
            raise ValueError(f"T2203 Alberta page-75 line {line} value box is not bounded")
        if divider is not None and not any(abs(x - divider) < .3 and y0 - .3 <= top and y1 + .3 >= bottom
                                           for x, y0, y1 in vertical):
            raise ValueError(f"T2203 Alberta page-75 line {line} decimal divider is missing")
        fields.append({
            "field_id": f"T2203:{edition_id}:ab428mj:part4:line:{line}:{occurrence}:{value_type}",
            "identifier_kind": "line", "printed_identifier": line,
            "section_id": f"AB428MJ-line{line}", "occurrence": occurrence,
            "value_type": value_type, "description": description,
            "page_index": 74, "bbox": [x0 + .5, top + .5, x1 - .5, bottom - .5],
            "label_bbox": list(map(float, anchor[:4])),
                "coordinate_space": page.coordinate_space,
            "decimal_divider_x": divider,
            "extraction_method": "t2203-ab428mj-page75-v1",
            "status": "geometry_candidate_review_required",
            "evidence": {"form_section": "AB428MJ adjustments", "printed_line_or_step": line,
                         "localized_source_text": description,
                         "cell_bounds": [x0, top, x1, bottom],
                         "decimal_divider_x": divider,
                         "printed_operators_excluded": True,
                         "printed_box_number": {"39": "60030", "42": "61545"}.get(line)},
        })
    if len(fields) != 16 or len({field["field_id"] for field in fields}) != 16:
        raise ValueError("T2203 Alberta page 75 expected 16 unique value fields")
    return fields


def extract_t2203_ab428mj_page75_rules(
    edition_id: str, language: str, candidates: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve Alberta adjustment formulas and transfers as written-only rules."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 AB428MJ page-75 rules require an official language")
    en = language == "en"
    by_id = {str(field["field_id"]): field for field in candidates}
    def fid(line: str, occurrence: int = 0, value_type: str = "decimal") -> str:
        field_id = f"T2203:{edition_id}:ab428mj:part4:line:{line}:{occurrence}:{value_type}"
        if field_id not in by_id:
            raise ValueError(f"T2203 Alberta page-75 source/target line {line} is not mapped")
        return field_id
    sources = {
        "carry28": "Amount from line 27 of the previous page" if en else "Montant de la ligne 27 de la page précédente",
        "total29": "Total of amounts from lines 58330 and 58360 in the AB column in Part 3 of your Form T2203" if en else "Total des montants selon les lignes 58330 et 58360 de la colonne AB de la partie 3 de votre formulaire T2203",
        "credit30": "Alberta dividend tax credit from line 20 on previous page" if en else "Crédit d'impôt de l'Alberta pour dividendes selon la ligne 20 de la page précédente",
        "sum31": "Line 29 plus line 30" if en else "Ligne 29 plus ligne 30",
        "percent33": "Percentage from line 26 on previous page" if en else "Pourcentage de la ligne 26 de la page précédente",
        "subtract34": "Line 32 minus line 33" if en else "Ligne 32 moins ligne 33",
        "copy34": "Line 34 percentage is used in the following multiplication" if en else "Le pourcentage de la ligne 34 est utilisé dans la multiplication suivante",
        "multiply35": "Line 31 multiplied by the percentage from line 34" if en else "Ligne 31 multipliée par le pourcentage de la ligne 34",
        "subtract36": 'Line 28 minus line 35 (if negative, enter "0")' if en else 'Ligne 28 moins ligne 35 (si négatif, inscrivez « 0 »)',
        "foreign37": "Provincial foreign tax credit (complete Form T2036)" if en else "Crédit provincial pour impôt étranger (remplissez le formulaire T2036)",
        "subtract38": 'Line 36 minus line 37 (if negative, enter "0")' if en else 'Ligne 36 moins ligne 37 (si négatif, inscrivez « 0 »)',
        "political39": "Alberta political contributions made in 2025" if en else "Contributions politiques de l'Alberta versées en 2025",
        "credit40": "Alberta political contributions tax credit (use Worksheet AB428MJ) (maximum $1,000)" if en else "Crédit d'impôt de l'Alberta pour contributions politiques (utilisez la feuille de travail AB428MJ) (maximum 1 000 $)",
        "subtract41": 'Line 38 minus line 40 (if negative, enter "0")' if en else 'Ligne 38 moins ligne 40 (si négatif, inscrivez « 0 »)',
        "credit42": "Alberta supplemental tax credit (use Worksheet AB428MJ)" if en else "Crédit d'impôt supplémentaire de l'Alberta (utilisez la feuille de travail AB428MJ)",
        "subtract43": 'Line 41 minus line 42 (if negative, enter "0")' if en else 'Ligne 41 moins ligne 42 (si négatif, inscrivez « 0 »)',
        "transfer43": "Enter this amount on line 8 in Part 5 of your Form T2203." if en else "Inscrivez ce montant à la ligne 8 de la partie 5 de votre formulaire T2203.",
    }
    conditions = {"resident": "Residents of Alberta only" if en else "Résidents de l'Alberta seulement"}
    rules: list[dict[str, Any]] = []
    def add(key: str, inputs: Sequence[str], outputs: Sequence[str], *, constants: Sequence[str] = (),
            condition: str | None = None, suffix: str | None = None) -> None:
        source = sources[key]
        rules.append({"rule_id": f"T2203:{edition_id}:ab428mj-page75:{suffix or key}:{len(rules)}",
            "rule_kind": "calculation_instruction", "rule_text": source,
            "logic_status": "written_only", "extraction_method": "t2203-ab428mj-page75-v1",
            "source_page_index": 74, "input_field_ids": list(inputs), "output_field_ids": list(outputs),
            "condition_text": conditions.get(condition) if condition else None,
            "evidence": {"form_section": "AB428MJ adjustments", "localized_source_text": source,
                         "fixed_constants": list(constants)}})
    p3_58330 = f"T2203:{edition_id}:line_column:58330.5:0:decimal"
    p3_58360 = f"T2203:{edition_id}:line_column:58360.5:0:decimal"
    part5_line8 = f"T2203:{edition_id}:line:8:1:decimal"
    add("carry28", [fid("27")], [fid("28")])
    add("total29", [p3_58330, p3_58360], [fid("29")], constants=["8%" if en else "8 %"])
    add("credit30", [fid("20")], [fid("30")], condition="resident")
    add("sum31", [fid("29"), fid("30")], [fid("31")])
    add("percent33", [fid("26", value_type="percentage")], [fid("33", value_type="percentage")])
    add("subtract34", [fid("33", value_type="percentage")], [fid("34", value_type="percentage")],
        constants=["100%" if en else "100 %"])
    add("copy34", [fid("34", value_type="percentage")], [fid("34", 1, "percentage")])
    add("multiply35", [fid("31"), fid("34", 1, "percentage")], [fid("35")])
    add("subtract36", [fid("28"), fid("35")], [fid("36")], constants=["0"])
    add("foreign37", [], [fid("37")])
    add("subtract38", [fid("36"), fid("37")], [fid("38")], constants=["0"])
    add("political39", [], [fid("39")], constants=["box 60030"])
    add("credit40", [], [fid("40")], constants=["maximum $1,000" if en else "maximum 1 000 $"])
    add("subtract41", [fid("38"), fid("40")], [fid("41")], constants=["0"])
    add("credit42", [], [fid("42")], constants=["box 61545"])
    add("subtract43", [fid("41"), fid("42")], [fid("43")], constants=["0"])
    add("transfer43", [fid("43")], [part5_line8], condition="resident")
    return rules


def extract_t2203_abs2mj_page76_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map Alberta spouse-transfer Schedule AB(S2)MJ on PDF page 76."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 AB(S2)MJ page-76 extraction requires an official language")
    en = language == "en"
    title = ("Alberta Amounts Transferred from your Spouse or Common-Law Partner" if en else
             "Montants de l'Alberta transférés de votre époux ou conjoint de fait")
    labels = ({
        "1": "Age amount", "2": "Pension income amount", "3": "Disability amount",
        "4": "Add lines 1 to 3", "5": "Spouse's or common-law partner's taxable income",
        "6": "Amount from line 58040 of their Form AB428",
        "7": "Amount from line 32 of their Form AB428",
        "8": "Amount from line 58560 of their Form AB428", "9": "Add lines 6 to 8",
        "10": "Spouse's or common-law partner's adjusted taxable income",
        "11": "Alberta amounts transferred from your spouse or common-law partner",
    } if en else {
        "1": "Montant en raison de l'âge", "2": "Montant pour revenu de pension",
        "3": "Montant pour personnes handicapées", "4": "Additionnez les lignes 1 à 3",
        "5": "Revenu imposable de votre époux ou conjoint de fait",
        "6": "Montant de la ligne 58040 de son formulaire AB428",
        "7": "Montant de la ligne 32 de son formulaire AB428",
        "8": "Montant de la ligne 58560 de son formulaire AB428",
        "9": "Additionnez les lignes 6 à 8",
        "10": "Revenu imposable rajusté de votre époux ou conjoint de fait",
        "11": "Montants de l'Alberta transférés de votre époux ou conjoint de fait",
    })
    from .pdf_geometry import read_pdf_geometry

    pages = read_pdf_geometry(pdf_bytes, page_indices=(75,))
    if not pages:
        raise ValueError("T2203 Alberta spouse-transfer page 76 is missing")
    page = pages[0]
    text = " ".join(page.text.split())
    text_tokens = set(re.findall(r"[^\W_]+", text.casefold()))
    title_tokens = re.findall(r"[^\W_]+", title.casefold())
    if not all(token in text_tokens for token in title_tokens) or "AB(S2)MJ" not in text:
        raise ValueError("T2203 AB(S2)MJ localized title is missing")
    required = ([
            "Enter the amount from line 58080 of their Form AB428.",
            "Enter the amount from line 58360 of their Form AB428.",
            "Enter the amount from line 58440 of their Form AB428.",
            "Amount from line 8 or line 15 (whichever applies) of their Form AB428",
            "Amount from line 58040 of their Form AB428",
            "Amount from line 32 of their Form AB428",
            "Amount from line 58560 of their Form AB428",
            "Enter this amount on line 58640 in the AB column in Part 3 of your Form T2203.",
        ] if en else [
            "Inscrivez le montant de la ligne 58080 de son formulaire AB428.",
            "Inscrivez le montant de la ligne 58360 de son formulaire AB428.",
            "Inscrivez le montant de la ligne 58440 de son formulaire AB428.",
            "Montant de la ligne 8 ou de la ligne 15 (selon le cas) de son formulaire AB428",
            "Montant de la ligne 58040 de son formulaire AB428",
            "Montant de la ligne 32 de son formulaire AB428",
            "Montant de la ligne 58560 de son formulaire AB428",
            "Inscrivez ce montant à la ligne 58640 de la colonne AB de la partie 3 de votre formulaire T2203.",
    ])
    if (any(fragment.casefold() not in text.casefold() for fragment in tuple(required)[:-1])
            or not all(token in text_tokens for token in re.findall(r"[^\W_]+", tuple(required)[-1].casefold()))):
        raise ValueError("T2203 AB(S2)MJ source or transfer text does not match")
    # Each row defines (line, occurrence, value-region x bounds, cents divider,
    # top, bottom, printed marker x/y, description key, operator gutter).
    specs = (
            ("1", 0, 500.8, 570.3, 552., 225., 237., 576., 228., "1", False),
            ("2", 0, 500.8, 570.3, 552., 249., 261., 576., 252., "2", True),
            ("3", 0, 500.8, 570.3, 552., 273., 285., 576., 276., "3", True),
            ("4", 0, 500.8, 570.3, 552., 285., 297., 576., 288., "4", True),
            # Line 5 has a source amount on the left for the >$60,000 branch,
            # and the direct/calculated taxable-income result on the right.
            ("5", 0, 227.8, 309.3, 291., 351., 363., 477., 354., "5", False),
            ("5", 1, 389.8, 471.3, 453., 351., 363., 477., 354., "5", False),
            ("6", 0, 290.8, 372.3, 354., 369., 381., 378., 372., "6", False),
            ("7", 0, 302.8, 372.3, 354., 381., 393., 378., 384., "7", True),
            ("8", 0, 302.8, 372.3, 354., 393., 405., 378., 396., "8", True),
            ("9", 0, 401.8, 471.3, 453., 405., 417., 477., 408., "9", True),
            ("10", 0, 500.8, 570.3, 552., 429., 441., 576., 432., "10", True),
            ("11", 0, 500.8, 570.5, 552., 441., 474., 576., 465., "11", False),
    )
    horizontal, vertical = page.axis_aligned_segments()
    words = [
        (item.bbox.left, item.bbox.top, item.bbox.right, item.bbox.bottom, item.text, 0, 0, 0)
        for item in page.of_kind("word")
    ]
    candidates = []
    for line, occurrence, x0, x1, divider, top, bottom, marker_x, marker_y, key, operator in specs:
        markers = [word for word in words if word[4] == line and abs(word[0] - marker_x) < .8
                   and abs(word[1] - marker_y) < .8]
        covered = x0
        for left, right in sorted((left, right) for y, left, right in horizontal
                                  if abs(y - bottom) < .3 and right >= x0 - .8 and left <= x1 + .8):
            if left > covered + .9:
                break
            covered = max(covered, right)
        has_divider = any(abs(x - divider) < .3 and y0 - .3 <= top and y1 + 1.3 >= bottom
                          for x, y0, y1 in vertical)
        if len(markers) != 1 or covered < x1 - .8 or not has_divider:
            raise ValueError(f"T2203 AB(S2)MJ line {line} occurrence {occurrence} geometry is missing")
        if line == "5":
            description = (("AB(S2)MJ line 5 source amount: amount from line 8 or line 15 of spouse's Form AB428."
                            if en else "Entrée de la ligne 5 de l'annexe AB(S2)MJ : montant de la ligne 8 ou 15 du formulaire AB428 de l'époux.")) if occurrence == 0 else (
                            "AB(S2)MJ line 5 taxable-income amount" if en else
                            "Montant du revenu imposable à la ligne 5 de l'annexe AB(S2)MJ")
        else:
            description = f"AB(S2)MJ line {line}: {labels[key]}." if en else f"Annexe AB(S2)MJ, ligne {line} : {labels[key]}."
        candidates.append({
            "field_id": f"T2203:{edition_id}:abs2mj:page76:line:{line}:{occurrence}:decimal",
            "identifier_kind": "line", "printed_identifier": line,
            "section_id": "AB(S2)MJ-spouse-transfer", "occurrence": occurrence,
            "value_type": "decimal", "description": description,
            "page_index": 75, "bbox": [x0 + .5, top + .5, x1 - .5, bottom - .5],
            "label_bbox": list(map(float, markers[0][:4])),
            "coordinate_space": page.coordinate_space,
            "decimal_divider_x": divider,
            "extraction_method": "t2203-abs2mj-page76-v1",
            "status": "geometry_candidate_review_required",
            "evidence": {"form_section": "Schedule AB(S2)MJ Alberta spouse transfer",
                         "printed_line": line, "occurrence": occurrence,
                         "localized_source_text": labels[key],
                         "cell_bounds": [x0, top, x1, bottom],
                         "decimal_divider_x": divider,
                         "operator_excluded": operator,
                         "branch_role": ("high_income_source_amount" if line == "5" and occurrence == 0
                                         else "taxable_income_result" if line == "5" else None),
                         "fixed_constants": (["maximum $1,719" if en else "maximum 1 719 $"] if line == "2" else
                                             ["8% divisor" if en else "diviseur de 8 %"] if line == "5" and occurrence == 0 else [])},
        })
    if len(candidates) != 12 or len({field["field_id"] for field in candidates}) != 12:
        raise ValueError("T2203 AB(S2)MJ page 76 must yield twelve unique amount fields")
    return candidates


def extract_t2203_abs2mj_page76_rules(
    edition_id: str, language: str, candidates: Sequence[Mapping[str, Any]],
    related_candidates: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve AB(S2)MJ eligibility, spouse sources, calculations, and transfer."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 AB(S2)MJ page-76 rules require an official language")
    en = language == "en"
    by_line: dict[str, dict[int, str]] = {}
    for candidate in candidates:
        by_line.setdefault(str(candidate["printed_identifier"]), {})[
            int(candidate["occurrence"])] = str(candidate["field_id"])
    def field(line: str, occurrence: int = 0) -> str:
        try:
            return by_line[line][occurrence]
        except KeyError as exc:
            raise ValueError(f"T2203 AB(S2)MJ line {line} occurrence {occurrence} is not mapped") from exc
    transfer_target = f"T2203:{edition_id}:line_column:58640.7:0:decimal"
    if not any(str(candidate["field_id"]) == transfer_target for candidate in related_candidates):
        raise ValueError("T2203 AB(S2)MJ Part 3 line 58640 Alberta target is missing")
    texts = ({
        "resident": "Complete this schedule to claim a transfer of the unused part of your spouse's or common-law partner's provincial amounts shown below if they were a resident of Alberta at the end of the year.",
        "nonresident": "If your spouse or common-law partner was not a resident of Alberta at the end of the year, complete Form AB428 or Form AB428MJ in Part 4, and this schedule, as if they were a resident of Alberta at the end of the year.",
        "federal": "You can claim these amounts if you are eligible to claim the equivalent federal amounts on your federal Schedule 2.",
        "filing": "If your spouse or common-law partner is filing a return, use the amounts that they entered on their Form AB428 or in the AB column in Part 3 of their Form T2203.",
        "not_filing": "If your spouse or common-law partner is not filing a return, use the amounts they would enter on their Form AB428 as if they were filing a return, and attach their information slips.",
        "line1": "Enter the amount from line 58080 of their Form AB428." if en else "Inscrivez le montant de la ligne 58080 de son formulaire AB428.",
        "line2": "Enter the amount from line 58360 of their Form AB428." if en else "Inscrivez le montant de la ligne 58360 de son formulaire AB428.",
        "line3": "Enter the amount from line 58440 of their Form AB428." if en else "Inscrivez le montant de la ligne 58440 de son formulaire AB428.",
        "line4": "Add lines 1 to 3." if en else "Additionnez les lignes 1 à 3.",
        "line5": "Enter the amount from line 26000 of their return on line 5 if it is $60,000 or less. If it is more than $60,000, enter the result of the following calculation: Amount from line 8 or line 15 (whichever applies) of their Form AB428 ÷ 8% =" if en else "Inscrivez le montant de la ligne 26000 de sa déclaration à la ligne 5 s'il est de 60 000 $ ou moins. S'il est plus de 60 000 $, inscrivez le résultat du calcul suivant : Montant de la ligne 8 ou de la ligne 15 (selon le cas) de son formulaire AB428 ÷ 8 % =",
        "line6": "Amount from line 58040 of their Form AB428" if en else "Montant de la ligne 58040 de son formulaire AB428",
        "line7": "Amount from line 32 of their Form AB428" if en else "Montant de la ligne 32 de son formulaire AB428",
        "line8": "Amount from line 58560 of their Form AB428" if en else "Montant de la ligne 58560 de son formulaire AB428",
        "line9": "Add lines 6 to 8." if en else "Additionnez les lignes 6 à 8.",
        "line10": 'Line 5 minus line 9 (if negative, enter "0")' if en else 'Ligne 5 moins ligne 9 (si négatif, inscrivez « 0 »)',
        "line11": 'Line 4 minus line 10 (if negative, enter "0")' if en else 'Ligne 4 moins ligne 10 (si négatif, inscrivez « 0 »)',
        "transfer": "Enter this amount on line 58640 in the AB column in Part 3 of your Form T2203." if en else "Inscrivez ce montant à la ligne 58640 de la colonne AB de la partie 3 de votre formulaire T2203.",
    } if en else {
        "resident": "Remplissez cette annexe pour demander un transfert de la partie inutilisée des montants provinciaux de votre époux ou conjoint de fait ci-dessous s'il était un résident de l'Alberta à la fin de l'année.",
        "nonresident": "Si votre époux ou conjoint de fait n'était pas un résident de l'Alberta à la fin de l'année, remplissez le formulaire AB428 ou le formulaire AB428MJ de la partie 4, et cette annexe, comme s'il était un résident de l'Alberta à la fin de l'année.",
        "federal": "Vous pouvez demander ces montants si vous avez le droit de demander les montants fédéraux équivalents dans votre annexe 2 fédérale.",
        "filing": "Si votre époux ou conjoint de fait produit une déclaration, utilisez les montants qu'il a inscrits dans son formulaire AB428 ou dans la colonne AB de la partie 3 de son formulaire T2203.",
        "not_filing": "Si votre époux ou conjoint de fait ne produit pas de déclaration, utilisez les montants qu'il inscrirait dans son formulaire AB428 comme s'il produisait une déclaration et joignez ses feuillets de renseignements.",
        "line1": "Inscrivez le montant de la ligne 58080 de son formulaire AB428.",
        "line2": "Inscrivez le montant de la ligne 58360 de son formulaire AB428.",
        "line3": "Inscrivez le montant de la ligne 58440 de son formulaire AB428.",
        "line4": "Additionnez les lignes 1 à 3.",
        "line5": "Inscrivez le montant de la ligne 26000 de sa déclaration à la ligne 5 s'il est de 60 000 $ ou moins. S'il est plus de 60 000 $, inscrivez le résultat du calcul suivant : Montant de la ligne 8 ou de la ligne 15 (selon le cas) de son formulaire AB428 ÷ 8 % =",
        "line6": "Montant de la ligne 58040 de son formulaire AB428",
        "line7": "Montant de la ligne 32 de son formulaire AB428",
        "line8": "Montant de la ligne 58560 de son formulaire AB428",
        "line9": "Additionnez les lignes 6 à 8.",
        "line10": 'Ligne 5 moins ligne 9 (si négatif, inscrivez « 0 »)',
        "line11": 'Ligne 4 moins ligne 10 (si négatif, inscrivez « 0 »)',
        "transfer": "Inscrivez ce montant à la ligne 58640 de la colonne AB de la partie 3 de votre formulaire T2203.",
    })
    rules: list[dict[str, Any]] = []
    def add(key: str, text_key: str, inputs: Sequence[str], outputs: Sequence[str], *,
            constants: Sequence[str] = (), condition: str | None = None,
            kind: str = "calculation_instruction") -> None:
        source = texts[text_key]
        rules.append({"rule_id": f"T2203:{edition_id}:abs2mj-page76:{key}",
            "rule_kind": kind, "rule_text": source, "logic_status": "written_only",
            "extraction_method": "t2203-abs2mj-page76-v1", "source_page_index": 75,
            "input_field_ids": list(inputs), "output_field_ids": list(outputs),
            "condition_text": condition,
            "evidence": {"form_section": "Schedule AB(S2)MJ Alberta spouse transfer",
                         "localized_source_text": source, "fixed_constants": list(constants)}})
    for key in ("resident", "nonresident", "federal", "filing", "not_filing"):
        add(f"eligibility-{key}", key, [], [candidate["field_id"] for candidate in candidates],
            kind="data_entry_instruction")
    born_condition = ("if your spouse or common-law partner was born in 1960 or earlier" if en else
                      "si votre époux ou conjoint de fait est né en 1960 ou avant")
    add("line1-source", "line1", [], [field("1")], condition=born_condition)
    add("line2-source", "line2", [], [field("2")], constants=["maximum $1,719" if en else "maximum 1 719 $"])
    add("line3-source", "line3", [], [field("3")])
    add("line4-sum", "line4", [field("1"), field("2"), field("3")], [field("4")])
    high_condition = "If it is more than $60,000" if en else "S'il est plus de 60 000 $"
    direct_condition = "if it is $60,000 or less" if en else "s'il est de 60 000 $ ou moins"
    add("line5-direct-return-income", "line5", [], [field("5", 1)],
        constants=["line 26000 source", "$60,000 threshold" if en else "seuil de 60 000 $"],
        condition=direct_condition)
    add("line5-high-income-source", "line5", [], [field("5", 0)], condition=high_condition)
    add("line5-divide-by-8-percent", "line5", [field("5", 0)], [field("5", 1)],
        constants=["8% divisor" if en else "diviseur de 8 %"], condition=high_condition)
    for line in ("6", "7", "8"):
        add(f"line{line}-source", f"line{line}", [], [field(line)])
    add("line9-sum", "line9", [field("6"), field("7"), field("8")], [field("9")])
    add("line10-zero-floor", "line10", [field("5", 1), field("9")], [field("10")], constants=["0"])
    add("line11-zero-floor", "line11", [field("4"), field("10")], [field("11")], constants=["0"])
    add("line11-part3-transfer", "transfer", [field("11")], [transfer_target])
    return rules


def extract_t2203_abs11mj_page77_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map the Alberta tuition-transfer values on T2203 PDF page 77."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 AB(S11)MJ page-77 extraction requires an official language")
    en = language == "en"
    title = ("Alberta Tuition and Education Amounts" if en else
             "Frais de scolarité et montant relatif aux études de l'Alberta")
    from .pdf_geometry import read_pdf_geometry

    pages = read_pdf_geometry(pdf_bytes, page_indices=(76,))
    if not pages:
        raise ValueError("T2203 Alberta tuition schedule page 77 is missing")
    page = pages[0]
    text = " ".join(page.text.split())
    text_tokens = set(re.findall(r"[^\W_]+", text.casefold()))
    title_tokens = re.findall(r"[^\W_]+", title.casefold())
    if not all(token in text_tokens for token in title_tokens) or "AB(S11)MJ" not in text:
        raise ValueError("T2203 AB(S11)MJ localized title is missing")
    required = ({
            "If you were a student who was not a resident of Alberta at the end of the year",
            "resident of Alberta at the end of the previous year",
            "you cannot claim your unused tuition and education amounts in 2025 or any future tax year",
            "Enter your unused federal tuition, education, and textbook amounts from your 2024 notice of assessment",
            "Enter the amount from line 26000 of your return on line 2 if it is $60,000 or less",
            "Amount from line 8 or line 15 (whichever applies) of Form AB428MJ in Part 4 of your Form T2203",
            "Enter the amount from subtotal (S11)MJ in the AB column in Part 3 of your Form T2203",
            "Line 2 minus line 3 (if negative, enter \"0\")",
            "Enter whichever is less: amount from line 1 or line 4",
            "Enter this amount on line 58560 in the AB column in Part 3",
        } if en else {
            "Si vous étiez un étudiant qui n'était pas résident de l'Alberta à la fin de l'année",
            "vous étiez résident de l'Alberta à la fin de l'année précédente",
            "vous ne pouvez pas demander vos montants inutilisés des frais de scolarité et du montant relatif aux études en 2025 ou dans toute année d'imposition future",
            "Inscrivez votre montant fédéral inutilisé des frais de scolarité, du montant relatif aux études et du montant pour manuels selon votre avis de cotisation ou de nouvelle cotisation de 2024",
            "Inscrivez le montant de la ligne 26000 de votre déclaration à la ligne 2 s'il est de 60 000 $ ou moins",
            "Montant de la ligne 8 ou de la ligne 15 (selon le cas) du formulaire AB428MJ de la partie 4 de votre formulaire T2203",
            "Inscrivez le montant du total partiel (S11)MJ de la colonne AB de la partie 3 de votre formulaire T2203",
            "Ligne 2 moins ligne 3 (si négatif, inscrivez « 0 »)",
            "Inscrivez le montant le moins élevé : ligne 1 ou ligne 4",
            "Inscrivez ce montant à la ligne 58560 de la colonne AB",
    })
    relaxed_source_text = ({
        "If you were a student who was not a resident of Alberta at the end of the year",
        "Enter whichever is less: amount from line 1 or line 4",
    } if en else set())
    if any(
        (not all(token in text_tokens for token in re.findall(r"[^\W_]+", fragment.casefold())))
        if fragment in relaxed_source_text else fragment.casefold() not in text.casefold()
        for fragment in required
    ):
        raise ValueError("T2203 AB(S11)MJ source or transfer text does not match")
    french = not en
    specs = (
            ("1", 0, 488.75, 570.25, 552., 222. if french else 213.,
             246. if french else 237., 576., 237. if french else 228., "carryforward", False),
            ("2", 0, 230.75, 312.25, 294., 279. if french else 267.,
             312. if french else 291., 477., 303. if french else 282., "high_income_source", True),
            ("2", 1, 389.75, 471.25, 453., 279. if french else 267.,
             312. if french else 291., 477., 303. if french else 282., "line2_result", True),
            ("3", 0, 401.75, 471.25, 453., 312. if french else 291.,
             336. if french else 303., 477., 327. if french else 294., "subtotal", True),
            ("4", 0, 401.75, 471.25, 453., 336. if french else 303.,
             348. if french else 315., 477., 339. if french else 306., "zero_floor", True),
            ("5", 0, 489., 570., 552., 357. if french else 324.,
             390. if french else 357., 576., 381. if french else 348., "transfer", False),
    )
    horizontal, vertical = page.axis_aligned_segments()
    rectangles = [
        (obj.bbox.left, obj.bbox.top, obj.bbox.right, obj.bbox.bottom)
        for obj in page.of_kind("rect")
    ]
    words = [
        (obj.bbox.left, obj.bbox.top, obj.bbox.right, obj.bbox.bottom, obj.text, 0, 0, 0)
        for obj in page.of_kind("word")
    ]
    labels = ({
        "carryforward": "Unused tuition and education amounts",
        "high_income_source": "Amount from line 8 or line 15 of Form AB428MJ",
        "line2_result": "Line 2 income amount",
        "subtotal": "Amount from subtotal (S11)MJ in the AB column in Part 3",
        "zero_floor": "Line 2 minus line 3",
        "transfer": "Your unused Alberta tuition and education amounts claimed for 2025",
    } if en else {
        "carryforward": "Montants inutilisés des frais de scolarité et du montant relatif aux études",
        "high_income_source": "Montant de la ligne 8 ou de la ligne 15 du formulaire AB428MJ",
        "line2_result": "Montant de revenu à la ligne 2",
        "subtotal": "Montant du total partiel (S11)MJ de la colonne AB de la partie 3",
        "zero_floor": "Ligne 2 moins ligne 3",
        "transfer": "Vos frais de scolarité et montant relatif aux études de l'Alberta inutilisés demandés pour 2025",
    })
    candidates: list[dict[str, Any]] = []
    for line, occurrence, x0, x1, divider, top, bottom, marker_x, marker_y, key, operator in specs:
        markers = [word for word in words if word[4] == line and abs(word[0] - marker_x) < .8
                   and abs(word[1] - marker_y) < .8]
        if key == "transfer":
            has_cell = any(abs(rect[0] - x0) < .5 and abs(rect[1] - top) < .5
                           and abs(rect[2] - x1) < .5 and abs(rect[3] - bottom) < .5
                           for rect in rectangles)
        else:
            covered = x0
            for left, right in sorted((left, right) for y, left, right in horizontal
                                      if abs(y - bottom) < .3 and right >= x0 - .8
                                      and left <= x1 + .8):
                if left > covered + .9:
                    break
                covered = max(covered, right)
            has_cell = covered >= x1 - .8
        has_divider = any(abs(x - divider) < .3 and y0 - .3 <= top and y1 + 1.3 >= bottom
                          for x, y0, y1 in vertical)
        if len(markers) != 1 or not has_cell or not has_divider:
            raise ValueError(f"T2203 AB(S11)MJ line {line} occurrence {occurrence} geometry is missing")
        if line == "2":
            description = ("AB(S11)MJ line 2 high-income branch source amount" if en else
                           "Entrée de la ligne 2 de l'annexe AB(S11)MJ, montant source du calcul pour revenu élevé") if occurrence == 0 else (
                           "AB(S11)MJ line 2 direct or calculated income result" if en else
                           "Résultat direct ou calculé de la ligne 2 de l'annexe AB(S11)MJ")
        else:
            description = f"AB(S11)MJ line {line}: {labels[key]}." if en else f"Annexe AB(S11)MJ, ligne {line} : {labels[key]}."
        candidates.append({
            "field_id": f"T2203:{edition_id}:abs11mj:page77:line:{line}:{occurrence}:decimal",
            "identifier_kind": "line", "printed_identifier": line,
            "section_id": "AB(S11)MJ-tuition-transfer", "occurrence": occurrence,
            "value_type": "decimal", "description": description,
            "page_index": 76,
            "bbox": [x0 + .5, top + .5, x1 - .5, bottom - .5],
            "label_bbox": list(map(float, markers[0][:4])),
                "coordinate_space": page.coordinate_space,
            "decimal_divider_x": divider,
            "extraction_method": "t2203-abs11mj-page77-v1",
            "status": "geometry_candidate_review_required",
            "evidence": {"form_section": "Schedule AB(S11)MJ Alberta tuition and education amounts",
                         "printed_line": line, "occurrence": occurrence,
                         "localized_source_text": labels[key],
                         "cell_bounds": [x0, top, x1, bottom],
                         "decimal_divider_x": divider,
                         "operator_excluded": operator,
                         "branch_role": key,
                         "fixed_constants": (["$60,000 threshold" if en else "seuil de 60 000 $"]
                                             if line == "2" else [])},
        })
    if len(candidates) != 6 or len({field["field_id"] for field in candidates}) != 6:
        raise ValueError("T2203 AB(S11)MJ page 77 must yield six unique amount fields")
    return candidates


def extract_t2203_abs11mj_page77_rules(
    edition_id: str, language: str, candidates: Sequence[Mapping[str, Any]],
    related_candidates: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Retain Alberta tuition eligibility, written calculations, and transfer rules."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 AB(S11)MJ page-77 rules require an official language")
    en = language == "en"
    by_line: dict[str, dict[int, str]] = {}
    for candidate in candidates:
        by_line.setdefault(str(candidate["printed_identifier"]), {})[
            int(candidate["occurrence"])] = str(candidate["field_id"])
    def field(line: str, occurrence: int = 0) -> str:
        try:
            return by_line[line][occurrence]
        except KeyError as exc:
            raise ValueError(f"T2203 AB(S11)MJ line {line} occurrence {occurrence} is not mapped") from exc
    target = f"T2203:{edition_id}:line_column:58560.5:0:decimal"
    if not any(str(candidate["field_id"]) == target for candidate in related_candidates):
        raise ValueError("T2203 AB(S11)MJ Part 3 line 58560 Alberta target is missing")
    sources = ({
        "resident": "If you were a student who was a resident of Alberta at the end of the year, complete Schedule AB(S11), Alberta Tuition and Education Amounts, instead of this schedule. If you have income allocated to other provinces or territories, complete Schedule (S11)MJ for those provinces or territories.",
        "eligibility": "If you were a student who was not a resident of Alberta at the end of the year, but you have income allocated to Alberta in Part 1 of your Form T2203 and you were a resident of Alberta at the end of the previous year, complete this schedule to calculate your Alberta tuition and education amounts.",
        "prior_residency": "If you resided in a province or territory other than Alberta on December 31, 2024, you cannot claim your unused tuition and education amounts in 2025 or any future tax year.",
        "carryforward": "Enter your unused federal tuition, education, and textbook amounts from your 2024 notice of assessment or reassessment.",
        "direct": "Enter the amount from line 26000 of your return on line 2 if it is $60,000 or less.",
        "high_income": "If it is more than $60,000, enter the result of the following calculation: Amount from line 8 or line 15 (whichever applies) of Form AB428MJ in Part 4 of your Form T2203 ÷ 8% =",
        "subtotal": "Enter the amount from subtotal (S11)MJ in the AB column in Part 3 of your Form T2203.",
        "subtract": 'Line 2 minus line 3 (if negative, enter "0")',
        "lesser": "Enter whichever is less: amount from line 1 or line 4.",
        "transfer": "Enter this amount on line 58560 in the AB column in Part 3 of your Form T2203.",
    } if en else {
        "resident": "Si vous étiez un étudiant qui était résident de l'Alberta à la fin de l'année, remplissez l'annexe AB(S11), Frais de scolarité et montant relatif aux études de l'Alberta, au lieu de cette annexe. Si vous avez un revenu alloué à d'autres provinces ou territoires, remplissez l'annexe (S11)MJ pour ces provinces ou territoires.",
        "eligibility": "Si vous étiez un étudiant qui n'était pas résident de l'Alberta à la fin de l'année, mais que vous avez un revenu alloué à l'Alberta dans la partie 1 de votre formulaire T2203 et vous étiez résident de l'Alberta à la fin de l'année précédente, remplissez cette annexe pour calculer vos frais de scolarité et votre montant relatif aux études de l'Alberta.",
        "prior_residency": "Si vous résidiez dans une province ou un territoire autre que l'Alberta le 31 décembre 2024, vous ne pouvez pas demander vos montants inutilisés des frais de scolarité et du montant relatif aux études en 2025 ou dans toute année d'imposition future.",
        "carryforward": "Inscrivez votre montant fédéral inutilisé des frais de scolarité, du montant relatif aux études et du montant pour manuels selon votre avis de cotisation ou de nouvelle cotisation de 2024.",
        "direct": "Inscrivez le montant de la ligne 26000 de votre déclaration à la ligne 2 s'il est de 60 000 $ ou moins.",
        "high_income": "S'il est plus de 60 000 $, inscrivez le résultat du calcul suivant : Montant de la ligne 8 ou de la ligne 15 (selon le cas) du formulaire AB428MJ de la partie 4 de votre formulaire T2203 ÷ 8 % =",
        "subtotal": "Inscrivez le montant du total partiel (S11)MJ de la colonne AB de la partie 3 de votre formulaire T2203.",
        "subtract": 'Ligne 2 moins ligne 3 (si négatif, inscrivez « 0 »)',
        "lesser": "Inscrivez le montant le moins élevé : ligne 1 ou ligne 4.",
        "transfer": "Inscrivez ce montant à la ligne 58560 de la colonne AB de la partie 3 de votre formulaire T2203.",
    })
    rules: list[dict[str, Any]] = []
    def add(key: str, source_key: str, inputs: Sequence[str], outputs: Sequence[str], *,
            condition: str | None = None, constants: Sequence[str] = (),
            kind: str = "calculation_instruction") -> None:
        source = sources[source_key]
        rules.append({"rule_id": f"T2203:{edition_id}:abs11mj-page77:{key}",
            "rule_kind": kind, "rule_text": source, "logic_status": "written_only",
            "extraction_method": "t2203-abs11mj-page77-v1", "source_page_index": 76,
            "input_field_ids": list(inputs), "output_field_ids": list(outputs),
            "condition_text": condition,
            "evidence": {"form_section": "Schedule AB(S11)MJ Alberta tuition and education amounts",
                         "localized_source_text": source, "fixed_constants": list(constants)}})
    all_ids = [str(candidate["field_id"]) for candidate in candidates]
    add("resident-schedule-selection", "resident", [], all_ids, kind="eligibility_instruction")
    add("nonresident-eligibility", "eligibility", [], all_ids,
        condition="Nonresident of Alberta at year-end with Alberta income allocated in Part 1 and Alberta resident at prior year-end" if en else
                  "Nonrésident de l'Alberta à la fin de l'année, revenu alloué à l'Alberta dans la partie 1 et résident de l'Alberta à la fin de l'année précédente",
        kind="eligibility_instruction")
    add("prior-residency-restriction", "prior_residency", [], [field("1")], kind="eligibility_instruction")
    add("line1-carryforward-source", "carryforward", [], [field("1")])
    add("line2-direct-income", "direct", [], [field("2", 1)],
        condition="line 26000 is $60,000 or less" if en else "ligne 26000 de 60 000 $ ou moins",
        constants=["$60,000 threshold" if en else "seuil de 60 000 $"])
    add("line2-high-income-source", "high_income", [], [field("2", 0)],
        condition="line 26000 is more than $60,000" if en else "ligne 26000 de plus de 60 000 $",
        constants=["8% divisor" if en else "diviseur de 8 %"])
    add("line2-high-income-result", "high_income", [field("2", 0)], [field("2", 1)],
        condition="line 26000 is more than $60,000" if en else "ligne 26000 de plus de 60 000 $",
        constants=["8% divisor" if en else "diviseur de 8 %"])
    add("line3-subtotal-source", "subtotal", [], [field("3")])
    add("line4-zero-floor", "subtract", [field("2", 1), field("3")], [field("4")], constants=["0"])
    add("line5-lesser-of", "lesser", [field("1"), field("4")], [field("5")])
    add("line5-part3-transfer", "transfer", [field("5")], [target])
    return rules


def extract_t2203_ab428mj_page78_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map Alberta age, spouse, eligible-dependant, and infirm-dependant cells."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 Alberta worksheet page-78 extraction requires an official language")
    en = language == "en"
    from .pdf_geometry import read_pdf_geometry

    pages = read_pdf_geometry(pdf_bytes, page_indices=(77,))
    if not pages:
        raise ValueError("T2203 Alberta worksheet page 78 is missing")
    page = pages[0]
    text = " ".join(page.text.split())
    required = (("Worksheet AB428MJ", "Age amount", "Spouse or common-law partner amount",
                 "Amount for an eligible dependant", "Amount for infirm dependants age 18 or older",
                 "Maximum amount", "Income threshold", "Applicable rate", "21,458.00") if en else
                ("Feuille de travail AB428MJ", "Montant en raison de l'âge",
                 "Montant pour époux ou conjoint de fait", "Montant pour une personne à charge admissible",
                 "Montant pour personnes à charge âgées de 18 ans ou plus ayant une déficience",
                 "Montant maximal", "Seuil de revenu", "Taux applicable", "21 458,00"))
    if any(part.casefold() not in text.casefold() for part in required):
        raise ValueError("T2203 Alberta page-78 worksheet source text does not match")
    # Section, printed step, occurrence, writable x bounds, cents divider,
    # top/bottom, marker position, and whether the table uses a column header.
    specs: list[tuple[str, str, int, float, float, float, float, float, float, float, bool]] = []
    def add(section: str, step: str, occurrence: int, x0: float, x1: float,
            divider: float, top: float, bottom: float, marker_x: float,
            marker_y: float, table: bool = False) -> None:
        specs.append((section, step, occurrence, x0, x1, divider,
                      top, bottom, marker_x, marker_y, table))
    # Age amount: exclude the printed equals sign at the left of line 7.
    age = (("2", 389.75, 471.25, 453., 201., 213., 477., 204.),
           ("4", 401.75, 471.25, 453., 225., 237., 477., 228.),
           ("6", 500.75, 570.25, 552., 249., 261., 576., 252.),
           ("7", 500.75, 570.5, 552., 260.5, 285.5, 576., 276.))
    age_shift = 6. if not en else 0.
    for step, x0, x1, divider, top, bottom, marker_x, marker_y in age:
        add("58080", step, 0, x0, x1, divider, top + age_shift,
            bottom + age_shift, marker_x, marker_y + age_shift)
    # Spouse and eligible-dependant sections have distinct measured row heights.
    for section, rows in (
        ("58120", (("2", 500.75, 570.25, 552., 330., 342., 576., 333.),
                   ("3", 500.75, 570.5, 552., 341.5, 366.5, 576., 357.))),
        ("58160", (("2", 500.75, 570.25, 552., 411., 423., 576., 414.),
                   ("3", 500.75, 570.5, 552., 422.5, 447.5, 576., 438.))),
    ):
        for step, x0, x1, divider, top, bottom, marker_x, marker_y in rows:
            dy = 3. if (not en and section == "58120") else 0.
            add(section, step, 0, x0, x1, divider, top + dy, bottom + dy,
                marker_x, marker_y + dy)
    columns = ((290.75, 372.25, 354.), (389.75, 471.25, 453.),
               (488.75, 570.25, 552.))
    table_rows = ({"2": (525., 537., 528.), "3": (537., 561., 552.),
                   "4": (561., 585., 576.), "5": (585., 609., 600.)} if en else
                  {"2": (522., 546., 537.), "3": (546., 570., 561.),
                   "4": (570., 594., 585.), "5": (594., 618., 609.)})
    for occurrence, (left, right, divider) in enumerate(columns):
        # The first 12 points of every amount slot contain a printed sign/gutter.
        for step, (top, bottom, marker_y) in table_rows.items():
            add("58200", step, occurrence, left + 12., right, divider,
                top, bottom, 576., marker_y, True)
    total_top, total_bottom = (615., 639.) if en else (621., 645.)
    add("58200", "6", 0, 500.75, 570.5, 552., total_top, total_bottom,
        576., 636. if not en else 630.)

    horizontal, vertical = page.axis_aligned_segments()
    words = [(word.bbox.left, word.bbox.top, word.bbox.right,
              word.bbox.bottom, word.text) for word in page.of_kind("word")]
    headers: dict[int, list[float]] = {}
    header_tokens = (["Dependant"] if en else ["Personne", "à", "charge"])
    for occurrence in range(3):
        expected = [*header_tokens, str(occurrence + 1)]
        rows: dict[int, list[tuple[float, float, float, float, str]]] = {}
        for word in words:
            if word[1] > 480:
                rows.setdefault(round(word[1]), []).append(word)
        matches = []
        for row in rows.values():
            row.sort(key=lambda word: word[0])
            for start in range(len(row) - len(expected) + 1):
                sequence = row[start:start + len(expected)]
                if [word[4] for word in sequence] == expected:
                    matches.append(sequence)
        if len(matches) != 1:
            raise ValueError(f"T2203 Alberta dependent table header {occurrence + 1} is not unique")
        sequence = matches[0]
        headers[occurrence] = [min(word[0] for word in sequence),
                               min(word[1] for word in sequence),
                               max(word[2] for word in sequence),
                               max(word[3] for word in sequence)]
    labels = ({
        "58080": "AB428MJ age amount worksheet",
        "58120": "AB428MJ spouse or common-law partner amount worksheet",
        "58160": "AB428MJ eligible dependant amount worksheet",
        "58200": "AB428MJ infirm dependant amount worksheet",
    } if en else {
        "58080": "Feuille de travail AB428MJ, montant en raison de l'âge",
        "58120": "Feuille de travail AB428MJ, montant pour époux ou conjoint de fait",
        "58160": "Feuille de travail AB428MJ, montant pour personne à charge admissible",
        "58200": "Feuille de travail AB428MJ, montant pour personne à charge ayant une déficience",
    })
    candidates: list[dict[str, Any]] = []
    for section, step, occurrence, x0, x1, divider, top, bottom, marker_x, marker_y, table in specs:
        if table:
            marker = [word for word in words if word[4] == step
                      and abs(word[0] - marker_x) < 1.1
                      and abs(word[1] - marker_y) < 1.1]
            label_bbox = headers[occurrence]
        else:
            marker = [word for word in words if word[4] == step
                      and abs(word[0] - marker_x) < 1.1
                      and abs(word[1] - marker_y) < 1.1]
            label_bbox = list(map(float, marker[0][:4])) if len(marker) == 1 else []
        # Rows 3–5 in the three-column table print their step marker once at
        # the right edge of the entire table; it is reused with column context.
        if table and len(marker) != 1:
            marker = [word for word in words if word[4] == step
                      and abs(word[0] - 576.) < 1.1
                      and abs(word[1] - marker_y) < 1.1]
        covered = x0
        for left, right in sorted((left, right) for y, left, right in horizontal
                                  if abs(y - bottom) < .7 and right >= x0 - .7 and left <= x1 + .7):
            if left > covered + .9:
                break
            covered = max(covered, right)
        has_divider = any(abs(x - divider) < .3 and y0 - .3 <= top + .3
                          and y1 + .3 >= bottom - .3 for x, y0, y1 in vertical)
        if len(marker) != 1 or covered < x1 - .7 or not has_divider:
            raise ValueError(f"T2203 Alberta worksheet {section} step {step} occurrence {occurrence} geometry is missing")
        if not table:
            label_bbox = list(map(float, marker[0][:4]))
        candidates.append({
            "field_id": f"T2203:{edition_id}:ab428mj-page78:{section}:{step}:{occurrence}:decimal",
            "identifier_kind": "worksheet_step", "printed_identifier": step,
            "section_id": section, "occurrence": occurrence, "value_type": "decimal",
            "description": (f"{labels[section]} step {step}, occurrence {occurrence + 1}." if table else
                            f"{labels[section]} step {step}."),
            "page_index": 77,
            "bbox": [x0 + .5, top + .5, x1 - .5, bottom - .5],
            "label_bbox": label_bbox,
            "coordinate_space": page.coordinate_space,
            "decimal_divider_x": divider,
            "extraction_method": "t2203-ab428mj-page78-v1",
            "status": "geometry_candidate_review_required",
            "evidence": {"form_section": section, "worksheet_step": step,
                         "occurrence_context": f"dependant_{occurrence + 1}" if table else None,
                         "runtime_anchor_text": (
                             f"Dependant {occurrence + 1}" if en else
                             f"Personne à charge {occurrence + 1}") if table else step,
                         "localized_source_text": labels[section],
                         "cell_bounds": [x0, top, x1, bottom],
                         "decimal_divider_x": divider,
                         "printed_operators_excluded": True,
                         "fixed_values_excluded": True},
        })
    if len(candidates) != 21:
        raise ValueError(f"T2203 Alberta page 78 expected 21 writable values, found {len(candidates)}")
    return candidates


def extract_t2203_ab428mj_page78_rules(
    edition_id: str, language: str, candidates: Sequence[Mapping[str, Any]],
    related_candidates: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve Alberta worksheet sources, conditions, arithmetic, and transfers."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 Alberta worksheet page-78 rules require an official language")
    en = language == "en"
    by = {(str(c["section_id"]), str(c["printed_identifier"]), int(c["occurrence"])):
          str(c["field_id"]) for c in candidates}
    def field(section: str, step: str, occurrence: int = 0) -> str:
        try:
            return by[(section, step, occurrence)]
        except KeyError as exc:
            raise ValueError(f"T2203 AB428MJ page-78 field {section} step {step} occurrence {occurrence} is missing") from exc
    related = {str(candidate.get("field_id")) for candidate in related_candidates}
    destinations = {section: f"T2203:{edition_id}:line_column:{line}.5:0:decimal" for section, line in (
        ("58080", "58080"), ("58120", "58120"), ("58160", "58160"), ("58200", "58200"),
    )}
    if set(destinations.values()) - related:
        raise ValueError("T2203 Alberta page-78 Part 3 destinations are missing")
    text = ({
        "age_source": "Amount from line 23600 of your return",
        "age_floor": 'Line 2 minus line 3 (if negative, enter "0")',
        "age_rate": "Line 4 multiplied by the percentage from line 5",
        "age_transfer": "Enter this amount on line 58080 in the AB column in Part 3.",
        "spouse_source": "Your spouse's or common-law partner's net income from line 23600 of their return",
        "spouse_calc": 'Line 1 minus line 2 (if negative, enter "0")',
        "spouse_transfer": "Enter this amount on line 58120 in the AB column in Part 3.",
        "eligible_source": "Your eligible dependant's net income from line 23600 of their return",
        "eligible_calc": 'Line 1 minus line 2 (if negative, enter "0")',
        "eligible_transfer": "Enter this amount on line 58160 in the AB column in Part 3.",
        "infirm_eligibility": "Complete one column for each dependant. If you have more than three dependants, use a separate sheet of paper.",
        "infirm_source": "Dependant's net income from line 23600 of their return",
        "infirm_line3": 'Line 1 minus line 2 (if negative, enter "0") (maximum $12,922 per dependant)',
        "infirm_claim": "Amount claimed for this dependant on line 58160 in the AB column in Part 3, if any",
        "infirm_line5": 'Allowable amount for this dependant: line 3 minus line 4 (if negative, enter "0")',
        "infirm_sum": "Add the amounts from line 5 of columns 1, 2, and 3 (and others, if any).",
        "infirm_transfer": "Enter this amount on line 58200 in the AB column in Part 3.",
    } if en else {
        "age_source": "Montant de la ligne 23600 de votre déclaration",
        "age_floor": 'Ligne 2 moins ligne 3 (si négatif, inscrivez « 0 »)',
        "age_rate": "Ligne 4 multipliée par le pourcentage de la ligne 5",
        "age_transfer": "Inscrivez ce montant à la ligne 58080 de la colonne AB de la partie 3.",
        "spouse_source": "Revenu net de votre époux ou conjoint de fait selon la ligne 23600 de sa déclaration",
        "spouse_calc": 'Ligne 1 moins ligne 2 (si négatif, inscrivez « 0 »)',
        "spouse_transfer": "Inscrivez ce montant à la ligne 58120 de la colonne AB de la partie 3.",
        "eligible_source": "Revenu net de votre personne à charge admissible selon la ligne 23600 de sa déclaration",
        "eligible_calc": 'Ligne 1 moins ligne 2 (si négatif, inscrivez « 0 »)',
        "eligible_transfer": "Inscrivez ce montant à la ligne 58160 de la colonne AB de la partie 3.",
        "infirm_eligibility": "Remplissez une colonne pour chaque personne à charge. Si vous avez plus de trois personnes à charge, utilisez une feuille séparée.",
        "infirm_source": "Revenu net de la personne à charge selon la ligne 23600 de sa déclaration",
        "infirm_line3": 'Ligne 1 moins ligne 2 (si négatif, inscrivez « 0 ») (maximum 12 922 $ par personne à charge)',
        "infirm_claim": "Montant demandé pour cette personne à charge à la ligne 58160 de la colonne AB de la partie 3, si c'est le cas",
        "infirm_line5": 'Montant admissible pour cette personne à charge : ligne 3 moins ligne 4 (si négatif, inscrivez « 0 »)',
        "infirm_sum": "Additionnez les montants de la ligne 5 des colonnes 1, 2 et 3 (et des autres, s'il y en a).",
        "infirm_transfer": "Inscrivez ce montant à la ligne 58200 de la colonne AB de la partie 3.",
    })
    rules: list[dict[str, Any]] = []
    def add(key: str, source_key: str, inputs: Sequence[str] = (), outputs: Sequence[str] = (), *,
            constants: Sequence[str] = (), condition: str | None = None,
            kind: str = "calculation_instruction") -> None:
        source = text[source_key]
        rules.append({"rule_id": f"T2203:{edition_id}:ab428mj-page78:{key}",
            "rule_kind": kind, "rule_text": source, "logic_status": "written_only",
            "extraction_method": "t2203-ab428mj-page78-v1", "source_page_index": 77,
            "input_field_ids": list(inputs), "output_field_ids": list(outputs),
            "condition_text": condition,
            "evidence": {"form_section": "Worksheet AB428MJ Alberta age, spouse, and dependant amounts",
                         "localized_source_text": source, "fixed_constants": list(constants)}})
    add("age-line23600-source", "age_source", outputs=[field("58080", "2")], kind="data_entry_instruction")
    add("age-floor", "age_floor", [field("58080", "2")], [field("58080", "4")], constants=["0"])
    add("age-rate", "age_rate", [field("58080", "4")], [field("58080", "6")], constants=["15%" if en else "15 %"])
    add("age-transfer", "age_transfer", [field("58080", "6")], [destinations["58080"]],
        constants=["maximum $6,221; income threshold $46,308; zero at $87,782" if en else
                   "maximum 6 221 $; seuil 46 308 $; zéro à 87 782 $"],
        condition="born in 1960 or earlier" if en else "né en 1960 ou avant")
    add("spouse-line23600-source", "spouse_source", outputs=[field("58120", "2")], kind="data_entry_instruction")
    add("spouse-zero-floor", "spouse_calc", [field("58120", "2")], [field("58120", "3")],
        constants=["base amount $22,323" if en else "montant de base 22 323 $"])
    add("spouse-transfer", "spouse_transfer", [field("58120", "3")], [destinations["58120"]])
    add("eligible-line23600-source", "eligible_source", outputs=[field("58160", "2")], kind="data_entry_instruction")
    add("eligible-zero-floor", "eligible_calc", [field("58160", "2")], [field("58160", "3")],
        constants=["base amount $22,323" if en else "montant de base 22 323 $"])
    add("eligible-transfer", "eligible_transfer", [field("58160", "3")], [destinations["58160"]])
    dep_condition = "dependant age 18 or older with an infirmity" if en else "personne à charge âgée de 18 ans ou plus ayant une déficience"
    add("infirm-eligibility", "infirm_eligibility",
        outputs=[field("58200", step, i) for i in range(3) for step in ("2", "4")],
        condition=dep_condition, kind="eligibility_instruction")
    for occurrence in range(3):
        add(f"infirm-{occurrence + 1}-line23600-source", "infirm_source",
            outputs=[field("58200", "2", occurrence)], condition=dep_condition,
            kind="data_entry_instruction")
        add(f"infirm-{occurrence + 1}-line3-zero-floor", "infirm_line3",
            [field("58200", "2", occurrence)], [field("58200", "3", occurrence)],
            constants=["base amount $21,458; maximum $12,922 per dependant" if en else
                       "montant de base 21 458 $; maximum de 12 922 $ par personne à charge"],
            condition=dep_condition)
        add(f"infirm-{occurrence + 1}-line58160-claim", "infirm_claim",
            outputs=[field("58200", "4", occurrence)], condition=dep_condition,
            kind="data_entry_instruction")
        add(f"infirm-{occurrence + 1}-line5-zero-floor", "infirm_line5",
            [field("58200", "3", occurrence), field("58200", "4", occurrence)],
            [field("58200", "5", occurrence)], constants=["0"], condition=dep_condition)
    add("infirm-line5-total", "infirm_sum",
        [field("58200", "5", occurrence) for occurrence in range(3)], [field("58200", "6")])
    add("infirm-line58200-transfer", "infirm_transfer",
        [field("58200", "6")], [destinations["58200"]], condition=dep_condition)
    return rules


def extract_t2203_ab428mj_page79_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract measured Alberta caregiver, disability, and medical cells (page 79)."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 Alberta page-79 extraction requires en or fr")
    en = language == "en"
    from .pdf_geometry import read_pdf_geometry

    pages = read_pdf_geometry(pdf_bytes, page_indices=(78,))
    if not pages:
        raise ValueError("T2203 Alberta page 79 is missing")
    page = pages[0]
    text = " ".join(page.text.split())
    required = (("Caregiver amount", "Disability amount for self",
                 "Disability amount transferred from a dependant", "Allowable amount of medical expenses") if en else
                ("Montant pour aidants naturels", "Montant pour personnes handicapées pour soi-même",
                 "Montant pour personnes handicapées transféré d'une personne à charge",
                 "Montant admissible des frais médicaux"))
    if any(part.casefold() not in text.casefold() for part in required):
        raise ValueError("T2203 Alberta page 79 source text mismatch")
    specs: list[tuple[str, str, int, float, float, float, float, float, float, float]] = []
    # section, step, occurrence, cell x0/x1, decimal divider, y0/y1, marker x/y
    rows = (("2",90.,102.,93.),("3",114.,126.,117.),("4",138.,150.,141.),("5",162.,174.,165.)) if en else (("2",99.,111.,102.),("3",123.,135.,126.),("4",147.,159.,150.),("5",171.,183.,174.))
    for occ,(left,right,divider) in enumerate(((290.75,372.25,354.),(389.75,471.25,453.),(488.75,570.25,552.))):
        for step,top,bottom,my in rows:
            specs.append(("58400",step,occ,left+12.,right,divider,top,bottom,576.,my))
    specs.append(("58400","6",0,500.75,570.5,552.,180. if en else 186.,204. if en else 210.,576.,195. if en else 201.))
    self_data = (("3",290.75,372.25,354.,279.,303.,378.,294.),
                 ("5",401.75,471.25,453.,315.,327.,477.,318.),
                 ("6",500.75,570.25,552.,327.,339.,576.,330.),
                 ("7",500.75,570.5,552.,339.,363.,576.,354.))
    for step,x0,x1,div,top,bottom,mx,my in self_data:
        dy = (0. if en else {"3":3.,"5":15.,"6":15.,"7":15.}[step])
        specs.append(("58440",step,0,x0,x1,div,top+dy,bottom+dy,mx,my+dy))
    dep_rows = (("3",290.75,372.25,354.,498.,522.,378.,513.),
                ("5",401.75,471.25,453.,534.,546.,477.,537.),
                ("6",500.75,570.25,552.,546.,558.,576.,549.),
                ("7",500.75,570.25,552.,558.,570.,576.,561.),
                ("8",500.75,570.25,552.,570.,582.,576.,573.),
                ("9",500.75,570.25,552.,582.,594.,576.,585.),
                ("10",500.75,570.25,552.,594.,606.,576.,597.),
                ("11",500.75,570.25,552.,606.,618.,576.,609.),
                ("12",500.75,570.5,552.,618.,642.,576.,633.))
    for step,x0,x1,div,top,bottom,mx,my in dep_rows:
        cell_dy = (0. if en else (9. if step=="3" else 21.))
        marker_dy = (0. if en else (9. if step in {"3","12"} else 21.))
        if not en and step=="12": bottom=630.
        specs.append(("58480",step,0,x0,x1,div,top+cell_dy,bottom+cell_dy,mx,my+marker_dy))
    medical_rows=(("1",705.,717.,708.),("2",717.,729.,720.),("3",729.,753.,732.))
    for step,top,bottom,my in medical_rows:
        shift=3. if not en else 0.
        specs.append(("ME" if en else "FM",step,0,500.75,570.5,552.,top+shift,bottom+shift,576.,my+shift))
    words=[(word.bbox.left,word.bbox.top,word.bbox.right,word.bbox.bottom,word.text)
           for word in page.of_kind("word")]
    _, verticals=page.axis_aligned_segments()
    table_headers={}
    header_tokens=["Dependant"] if en else ["Personne","à","charge"]
    for occurrence in range(3):
        expected=[*header_tokens,str(occurrence+1)]
        rows={}
        for word in words:
            if 55<word[1]<80:
                rows.setdefault(round(word[1]),[]).append(word)
        found=[]
        for row in rows.values():
            row.sort(key=lambda word:word[0])
            for start in range(len(row)-len(expected)+1):
                seq=row[start:start+len(expected)]
                if [word[4] for word in seq]==expected:
                    found.append(seq)
        if len(found)!=1:
            raise ValueError(f"T2203 Alberta caregiver column header {occurrence+1} is not unique")
        seq=found[0]
        table_headers[occurrence]=[min(word[0] for word in seq),min(word[1] for word in seq),
                                   max(word[2] for word in seq),max(word[3] for word in seq)]
    out=[]
    for section,step,occ,x0,x1,divider,top,bottom,mx,my in specs:
        if not any(abs(x-divider)<.4 and y0<=top+.7 and y1>=bottom-.7
                   for x,y0,y1 in verticals):
            raise ValueError(f"T2203 Alberta page79 cents divider is not verified for {section}/{step}/{occ}")
        if step == "3" and section in {"ME","FM"}:
            phrase = ["Line","1","minus","line","2"] if en else ["Ligne","1","moins","ligne","2"]
            rows={}
            for word in words:
                if 700<word[1]<750:
                    rows.setdefault(round(word[1]),[]).append(word)
            matches=[]
            for row in rows.values():
                row.sort(key=lambda word:word[0])
                for start in range(len(row)-len(phrase)+1):
                    seq=row[start:start+len(phrase)]
                    if [word[4] for word in seq]==phrase:
                        matches.append(seq)
            marker=([min(word[0] for word in matches[0]),min(word[1] for word in matches[0]),
                     max(word[2] for word in matches[0]),max(word[3] for word in matches[0])]
                    if len(matches)==1 else None)
        else:
            matches=[w for w in words if w[4]==step and abs(w[0]-mx)<1.2 and abs(w[1]-my)<1.2]
            marker = matches[0] if len(matches)==1 else None
        if marker is None:
            raise ValueError(f"T2203 Alberta page79 marker {section}/{step}/{occ} not unique")
        label_bbox=(table_headers[occ] if section=="58400" and step!="6"
                    else list(map(float,marker[:4])))
        out.append({"field_id":f"T2203:{edition_id}:ab428mj-page79:{section}:{step}:{occ}:decimal",
            "identifier_kind":"worksheet_step","printed_identifier":step,"section_id":section,
            "occurrence":occ,"value_type":"decimal",
            "description":f"Alberta worksheet {section}, line {step}, occurrence {occ+1}.",
            "page_index":78,"bbox":[x0+.5,top+.5,x1-.5,bottom-.5],
        "label_bbox":label_bbox,"coordinate_space":page.coordinate_space,
            "decimal_divider_x":divider,"extraction_method":"t2203-ab428mj-page79-v1",
            "status":"geometry_candidate_review_required",
            "evidence":{"localized_source_text":required[0],"cell_bounds":[x0,top,x1,bottom],
                "decimal_divider_x":divider,"printed_operators_excluded":True,
                "fixed_values_excluded":True,"occurrence_context":f"dependant_{occ+1}" if section=="58400" and step!="6" else None,
                "runtime_anchor_text":((f"Dependant {occ+1}" if en else f"Personne à charge {occ+1}") if section=="58400" and step!="6" else
                    ("Line 1 minus line 2" if en else "Ligne 1 moins ligne 2") if step=="3" and section in {"ME","FM"} else step)}})
    if len(out)!=29:
        raise ValueError(f"T2203 Alberta page79 expected 29 fields, found {len(out)}")
    return out


def extract_t2203_ab428mj_page79_rules(
    edition_id: str, language: str, candidates: Sequence[Mapping[str, Any]],
    related_candidates: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Retain Alberta caregiver/disability/medical directions as sourced text."""
    en=language=="en"
    if language not in {"en","fr"}: raise ValueError("T2203 page79 rules require en or fr")
    by={(str(c["section_id"]),str(c["printed_identifier"]),int(c["occurrence"])):str(c["field_id"]) for c in candidates}
    def f(section,step,occ=0): return by[(section,step,occ)]
    related={str(c.get("field_id")) for c in related_candidates}
    labels=("58400","58440","58480","ME" if en else "FM")
    targets={line:f"T2203:{edition_id}:line_column:{line}.5:0:decimal" for line in labels[:3]}
    if set(targets.values())-related: raise ValueError("T2203 page79 Part 3 destination is missing")
    strings=({"care_source":"Dependant's net income from line 23600 of their return",
        "care_calc":"Line 1 minus line 2 (if negative, enter \"0\")",
        "care_claim":"Amount claimed for this dependant on line 58160 in the AB column in Part 3, if any",
        "care_allow":"Allowable amount for this dependant: line 3 minus line 4 (if negative, enter \"0\")",
        "care_sum":"Add the amounts from line 5 of columns 1, 2, and 3 (and others, if any).",
        "self_age":"Complete this calculation if you were under 18 years of age on December 31, 2025.",
        "dep_age":"If the dependant was under 18 years of age on December 31, 2025, complete lines 2 to 12.",
        "dep_adult":"If the dependant was 18 years of age or older, enter \"0\" on line 6 and continue on line 7.",
        "self_source":"Total child care and attendant care expenses for you claimed by you or another person",
        "dep_expenses":"Total child care and attendant care expenses for this dependant claimed by you or another person",
        "subtract34":"Line 3 minus line 4 (if negative, enter \"0\")",
        "subtract25":"Line 2 minus line 5 (if negative, enter \"0\")",
        "add16":"Line 1 plus line 6",
        "add17":"Line 7 plus line 8",
        "subtract910":"Line 9 minus line 10 (if negative, enter \"0\")",
        "lesser712":"Enter whichever is less: amount from line 7 or line 11.",
        "dep_source":"Enter the amount from line 36 of the dependant's Form AB428.",
        "dep_taxable":"Dependant's taxable income from line 26000 of their return",
        "med_source":"Medical expenses from line 33099 of your return",
        "med_threshold":"Enter whichever is less: $2,884 or 3% of the amount on line 23600 of your return.",
        "floor":"Line 1 minus line 2 (if negative, enter \"0\")",
        "self_transfer":"Enter this amount on line 58440 in the AB column in Part 3.",
        "dep_transfer":"Enter the total of allowable amounts claimed for all dependants on line 58480 in the AB column in Part 3.",
        "care_transfer":"Enter this amount on line 58400 in the AB column in Part 3.",
        "self_output":"Line 1 plus line 6",
        "dep_output":"Line 7 plus line 8",
        "dep_final":"Inscrivez le montant le moins élevé : ligne 7 ou ligne 11.",
        "medical_transfer":"Enter this amount on line ME in the AB column in Part 3."} if en else {
        "care_source":"Revenu net de la personne à charge selon la ligne 23600 de sa déclaration",
        "care_calc":"Ligne 1 moins ligne 2 (si négatif, inscrivez « 0 »)",
        "care_claim":"Montant demandé pour cette personne à charge à la ligne 58160 de la colonne AB de la partie 3, si c'est le cas",
        "care_allow":"Montant admissible pour cette personne à charge",
        "care_sum":"Additionnez les montants de la ligne 5 des colonnes 1, 2 et 3",
        "self_age":"Faites ce calcul si vous aviez moins de 18 ans le 31 décembre 2025.",
        "dep_age":"Si la personne à charge avait moins de 18 ans le 31 décembre 2025, remplissez les lignes 2 à 12.",
        "dep_adult":"Si la personne à charge avait 18 ans ou plus, inscrivez « 0 » à la ligne 6 et continuez à la ligne 7.",
        "self_source":"Total des frais de garde d'enfants et de préposé aux soins pour vous, demandés par vous ou par une autre personne",
        "dep_expenses":"Total des frais de garde d'enfants et de préposé aux soins pour cette personne à charge demandés par vous ou par une autre personne",
        "subtract34":"Ligne 3 moins ligne 4 (si négatif, inscrivez « 0 »)",
        "subtract25":"Ligne 2 moins ligne 5 (si négatif, inscrivez « 0 »)",
        "add16":"Ligne 1 plus ligne 6",
        "add17":"Ligne 7 plus ligne 8",
        "subtract910":"Ligne 9 moins ligne 10 (si négatif, inscrivez « 0 »)",
        "lesser712":"Inscrivez le montant le moins élevé : ligne 7 ou ligne 11.",
        "dep_source":"Inscrivez le montant selon la ligne 36 du formulaire AB428 de la personne à charge.",
        "dep_taxable":"Revenu imposable de la personne à charge selon la ligne 26000 de sa déclaration",
        "med_source":"Frais médicaux selon la ligne 33099 de votre déclaration",
        "med_threshold":"Inscrivez le montant le moins élevé : 2 884 $ ou 3 % du montant de la ligne 23600 de votre déclaration.",
        "floor":"Ligne 1 moins ligne 2 (si négatif, inscrivez « 0 »)",
        "self_transfer":"Inscrivez ce montant à la ligne 58440 de la colonne AB de la partie 3.",
        "dep_transfer":"Inscrivez le total des montants admissibles demandés pour toutes les personnes à charge à la ligne 58480 de la colonne AB de la partie 3.",
        "care_transfer":"Inscrivez ce montant à la ligne 58400 de la colonne AB de la partie 3.",
        "self_output":"Ligne 1 plus ligne 6",
        "dep_output":"Ligne 7 plus ligne 8",
        "dep_final":"Inscrivez le montant le moins élevé : ligne 7 ou ligne 11.",
        "medical_transfer":"Inscrivez ce montant à la ligne FM de la colonne AB de la partie 3."})
    rules=[]
    def add(key,textkey,inputs=(),outputs=(),condition=None,constants=(),kind="calculation_instruction"):
        source=strings[textkey]
        rules.append({"rule_id":f"T2203:{edition_id}:ab428mj-page79:{key}","rule_kind":kind,
          "rule_text":source,"logic_status":"written_only","extraction_method":"t2203-ab428mj-page79-v1",
          "source_page_index":78,"input_field_ids":list(inputs),"output_field_ids":list(outputs),
          "condition_text":condition,"evidence":{"localized_source_text":source,"fixed_constants":list(constants)}})
    for occ in range(3):
        add(f"care-{occ+1}-source","care_source",outputs=[f("58400","2",occ)],kind="data_entry_instruction")
        add(f"care-{occ+1}-line3","care_calc",[f("58400","2",occ)],[f("58400","3",occ)],constants=["$33,467 base; $12,922 maximum"])
        add(f"care-{occ+1}-claim","care_claim",outputs=[f("58400","4",occ)],kind="data_entry_instruction")
        add(f"care-{occ+1}-line5","care_allow",[f("58400","3",occ),f("58400","4",occ)],[f("58400","5",occ)],constants=["0"])
    add("care-total","care_sum",[f("58400","5",i) for i in range(3)],[f("58400","6")])
    add("self-under18","self_age",outputs=[f("58440","3")],condition="under 18 at year end" if en else "moins de 18 ans à la fin de l'année",kind="eligibility_instruction")
    add("self-line3-source","self_source",outputs=[f("58440","3")],kind="data_entry_instruction")
    add("self-line5-zero-floor","subtract34",[f("58440","3")],[f("58440","5")],constants=["$3,524 threshold" if en else "seuil de 3 524 $"])
    add("self-line6-zero-floor","subtract25",[f("58440","5")],[f("58440","6")],constants=["$12,922 maximum"])
    add("self-line7-sum","add16",[f("58440","6")],[f("58440","7")],constants=["$17,219 base amount","$30,141 maximum"])
    add("dep-under18","dep_age",outputs=[f("58480",s) for s in ("3","5","6","7","8","9","10","11","12")],condition="under 18 at year end" if en else "moins de 18 ans à la fin de l'année",kind="eligibility_instruction")
    add("dep-adult-branch","dep_adult",outputs=[f("58480","6"),f("58480","7")],condition="age 18 or older" if en else "18 ans ou plus",kind="eligibility_instruction")
    add("dep-line3-source","dep_expenses",outputs=[f("58480","3")],kind="data_entry_instruction")
    add("dep-line5-zero-floor","subtract34",[f("58480","3")],[f("58480","5")],constants=["$3,524 threshold"])
    add("dep-line6-zero-floor","subtract25",[f("58480","5")],[f("58480","6")],constants=["$12,922 maximum"])
    add("dep-line7-sum","add16",[f("58480","6")],[f("58480","7")],constants=["$17,219 base amount","$30,141 maximum"])
    add("dep-line8-source","dep_source",outputs=[f("58480","8")],kind="data_entry_instruction")
    add("dep-line9-sum","add17",[f("58480","7"),f("58480","8")],[f("58480","9")])
    add("dep-taxable-source","dep_taxable",outputs=[f("58480","10")],kind="data_entry_instruction")
    add("dep-line11-zero-floor","subtract910",[f("58480","9"),f("58480","10")],[f("58480","11")],constants=["0"])
    add("dep-line12-lesser-of","lesser712",[f("58480","7"),f("58480","11")],[f("58480","12")])
    add("medical-source","med_source",outputs=[f(labels[3],"1")],kind="data_entry_instruction")
    add("medical-threshold","med_threshold",outputs=[f(labels[3],"2")],constants=["$2,884","3% of line 23600"],kind="data_entry_instruction")
    add("medical-zero-floor","floor",[f(labels[3],"1"),f(labels[3],"2")],[f(labels[3],"3")],constants=["0"])
    for line,step,key in (("58400","6","care_transfer"),("58440","7","self_transfer"),("58480","12","dep_transfer")):
        add(f"part3-{line}-transfer",key,[f(line,step)],[targets[line]],kind="transfer_instruction")
    add("part3-medical-transfer","medical_transfer",[f(labels[3],"3")],kind="transfer_instruction")
    return rules


def extract_t2203_ab428mj_page80_medical_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract Alberta other-dependant medical-expense worksheet cells (page 80)."""
    return _extract_t2203_ab428mj_page80_medical_pdfplumber(pdf_bytes, edition_id, language)

def extract_t2203_ab428mj_page80_medical_rules(
    edition_id: str, language: str, candidates: Sequence[Mapping[str, Any]],
    related_candidates: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve the line 58729 source, threshold, zero-floor and transfer directions."""
    en=language=="en"
    if language not in {"en","fr"}: raise ValueError("T2203 page-80 rules require en or fr")
    by={(str(c["printed_identifier"]),int(c["occurrence"])):str(c["field_id"]) for c in candidates}
    target=f"T2203:{edition_id}:line_column:58729.5:0:decimal"
    strings=(("Medical expenses for other dependant","Enter whichever is less: $2,884 or 3% of the dependant's net income from line 23600 of their return.","Line 1 minus line 2 (if negative, enter \"0\")","Add the amounts from line 3 of columns 1, 2, and 3 (and others, if any).","Enter this amount on line 58729 in the AB column in Part 3.") if en else
      ("Frais médicaux pour une autre personne à charge","Inscrivez le montant le moins élevé : 2 884 $ ou 3 % du revenu net de la personne à charge selon la ligne 23600 de sa déclaration","Ligne 1 moins ligne 2 (si négatif, inscrivez « 0 »)","Additionnez les montants de la ligne 3 des colonnes 1, 2 et 3 (et des autres, s'il y en a).","Inscrivez ce montant à la ligne 58729 de la colonne AB de la partie 3."))
    rules=[]
    def add(key,text,inputs,outputs,constants=(),kind="calculation_instruction"):
        rules.append({"rule_id":f"T2203:{edition_id}:ab428mj-page80:{key}","rule_kind":kind,"rule_text":text,
          "logic_status":"written_only","extraction_method":"t2203-ab428mj-page80-v1","source_page_index":79,
          "input_field_ids":list(inputs),"output_field_ids":list(outputs),"condition_text":None,
          "constants":list(constants)})
    for occ in range(3):
        add(f"58729-dependant-{occ+1}-source",strings[0],(),(by[("1",occ)],),kind="data_entry_instruction")
        add(f"58729-dependant-{occ+1}-threshold",strings[1],(),(by[("2",occ)],),constants=("$2,884" if en else "2 884 $","3%" if en else "3 %"),kind="data_entry_instruction")
        add(f"58729-dependant-{occ+1}-zero-floor",strings[2],(by[("1",occ)],by[("2",occ)]),(by[("3",occ)],),constants=("0",))
    add("58729-total",strings[3],tuple(by[("3",occ)] for occ in range(3)),(by[("4",0)],),kind="aggregation_instruction")
    add("58729-part3-transfer",strings[4],(by[("4",0)],),(target,),kind="transfer_instruction")
    return rules


def extract_t2203_ab428mj_page81_supplemental_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract Alberta line-61545 supplemental-credit worksheet cells (page 81)."""
    return _extract_t2203_ab428mj_page81_supplemental_pdfplumber(pdf_bytes, edition_id, language)

def extract_t2203_bc428mj_page82_tax_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract the writable cells from the British Columbia tax calculation (page 82)."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 BC428MJ page-82 extraction requires en or fr")
    en = language == "en"
    from .pdf_geometry import read_pdf_geometry

    pages = read_pdf_geometry(pdf_bytes, page_indices=(81,))
    if not pages:
        raise ValueError("T2203 BC428MJ page 82 is missing")
    page = pages[0]
    text = " ".join(page.text.split())
    title = "British Columbia Tax" if en else "Impôt de la Colombie-Britannique"
    income_phrase = "taxable income" if en else "revenu imposable"
    if title not in text or "BC428MJ" not in text or income_phrase not in text.casefold():
        raise ValueError("T2203 BC428MJ page 82 source text mismatch")
    # The French page moves the tax-table area down six points. Coordinates
    # are the printed vector cell bounds; amount boxes exclude operator gutters.
    words = [(word.bbox.left, word.bbox.top, word.bbox.right,
              word.bbox.bottom, word.text) for word in page.of_kind("word")]
    specs: list[tuple[str, int, str, float, float, float, float, float | None, float, float, str, float]] = []

    def add(line: str, occurrence: int, value_type: str, x0: float, y0: float,
            x1: float, y1: float, divider: float | None, marker_x: float,
            marker_y: float, section: str, y_shift: float = 0.0) -> None:
        specs.append((line, occurrence, value_type, x0, y0 + y_shift, x1, y1 + y_shift,
                      divider, marker_x, marker_y + y_shift, section, y_shift))

    add("1", 0, "decimal", 488.8, 99, 570.5, 111, 552, 576, 102, "taxable-income")
    table1 = [(218.8, 282, 300.5), (308.7, 372, 390.5),
              (398.7, 462, 480.5), (488.7, 552, 570.5)]
    table2 = [(308.8, 372, 390.5), (398.7, 462, 480.5),
              (488.7, 552, 570.5)]
    for bracket, (cell_x, divider, right) in enumerate(table1):
        for line, y0, y1 in (("2",177,189),("4",201,213),("6",225,237),("8",249,273)):
            # The first 12 points contain a printed operator in calculation rows.
            left = cell_x + (12.5 if line in {"4", "6", "8"} else 0.0)
            marker_y = y0 + (15 if line == "8" else 3)
            add(line, bracket, "decimal", left, y0, right, y1, divider,
                576, marker_y, f"tax-table-1-bracket-{bracket+1}", 6 if not en else 0)
    for bracket, (cell_x, divider, right) in enumerate(table2):
        for line, y0, y1 in (("9",333,345),("11",357,369),("13",381,393),("15",405,429)):
            left = cell_x + (12.5 if line in {"11", "13", "15"} else 0.0)
            marker_y = y0 + (15 if line == "15" else 3)
            add(line, bracket, "decimal", left, y0, right, y1, divider,
                576, marker_y, f"tax-table-2-bracket-{bracket+1}", 9 if not en else 0)
    line21_source_cell = (212.5, 294.5, 276) if en else (203.8, 285.5, 267)
    line24_source_cell = (320.5, 402.5, 384) if en else (311.8, 393.5, 375)
    for line, y0, y1, x0, x1, divider, marker_x, marker_y, occurrence, section, value_type, shift in (
        ("16",456,468,488.8,570.5,552,576,459,0,"bc-tax-summary","decimal",12),
        ("17",468,480,501.3,570.5,552,576,471,0,"bc-tax-summary","decimal",12),
        ("18",480,492,501.3,570.5,552,576,483,0,"bc-tax-summary","decimal",12),
        ("19",492,516,380.8,462.5,444,468,507,0,"bc-tax-credits","decimal",12),
        ("20",516,540,392.8,462.5,444,468,531,0,"bc-tax-credits","decimal",21),
        ("21",540,564,392.8,462.5,444,468,555,0,"bc-tax-credits","decimal",30),
        ("21",552,564,*line21_source_cell,468,555,1,"bc-tax-credits-source","decimal",30),
        ("22",564,576,501.3,570.5,552,576,567,0,"bc-tax-summary","decimal",30),
        ("23",576,588,501.3,570.5,552,576,579,0,"bc-tax-summary","decimal",30),
        ("24",588,612,501.3,570.5,552,576,603,0,"bc-tax-summary","decimal",30),
        ("24",600,612,*line24_source_cell,576,603,1,"bc-tax-summary-source","decimal",30),
        ("25",612,624,501.3,570.5,552,576,615,0,"bc-tax-summary","decimal",30),
        ("26",624,636,501.3,561.5,None,576,627,0,"bc-tax-summary","percentage",30),
        ("27",636,648,501.3,570.5,552,576,639,0,"bc-tax-summary","decimal",30),
    ):
        add(line, occurrence, value_type, x0, y0, x1, y1, divider,
            marker_x, marker_y, section, 0 if en else shift)

    def marker_exists(mx: float, my: float, line: str) -> list[tuple[float, ...]]:
        return [tuple(map(float, w[:4])) for w in words
                if w[4] == line and abs(w[0] - mx) < 2 and abs(w[1] - my) < 2]

    out: list[dict[str, Any]] = []
    _, verticals = page.axis_aligned_segments(tolerance=.2)
    seen_markers: set[str] = set()
    labels = ({
        "1": "Taxable income from line 26000 of your return",
        "2": "Amount from line 1", "4": "Line 2 minus line 3 (cannot be negative)",
        "6": "Line 4 multiplied by the percentage from line 5", "8": "Line 6 plus line 7; British Columbia tax on taxable income",
        "9": "Amount from line 1", "11": "Line 9 minus line 10 (cannot be negative)",
        "13": "Line 11 multiplied by the percentage from line 12", "15": "Line 13 plus line 14; British Columbia tax on taxable income",
        "16": "British Columbia tax on taxable income from line 8 or 15",
        "17": "British Columbia unallocated tax on split income (Form T1206)",
        "18": "Line 16 plus line 17", "19": "British Columbia non-refundable tax credits from line C in Part 3",
        "20": "British Columbia dividend tax credit (Worksheet BC428MJ)",
        "21": "British Columbia minimum tax carryover calculated at 34.9%",
        "22": "Add lines 19 to 21", "23": "Line 18 minus line 22; if negative, enter 0",
        "24": "British Columbia additional tax for minimum tax purposes at 34.9%",
        "25": "Line 23 plus line 24", "26": "Percentage of income allocated to British Columbia in Part 1",
        "27": "Line 25 multiplied by the percentage from line 26",
    } if en else {
        "1": "Revenu imposable selon la ligne 26000 de votre déclaration",
        "2": "Montant de la ligne 1", "4": "Ligne 2 moins ligne 3 (ne peut pas être négatif)",
        "6": "Ligne 4 multipliée par le pourcentage de la ligne 5", "8": "Ligne 6 plus ligne 7; impôt de la Colombie-Britannique sur le revenu imposable",
        "9": "Montant de la ligne 1", "11": "Ligne 9 moins ligne 10 (ne peut pas être négatif)",
        "13": "Ligne 11 multipliée par le pourcentage de la ligne 12", "15": "Ligne 13 plus ligne 14; impôt de la Colombie-Britannique sur le revenu imposable",
        "16": "Impôt de la Colombie-Britannique sur le revenu imposable selon la ligne 8 ou 15",
        "17": "Impôt non-attribué de la Colombie-Britannique sur le revenu fractionné (formulaire T1206)",
        "18": "Ligne 16 plus ligne 17", "19": "Crédits d'impôt non remboursables de la Colombie-Britannique selon la ligne C de la partie 3",
        "20": "Crédit d'impôt de la Colombie-Britannique pour dividendes (feuille de travail BC428MJ)",
        "21": "Report d'impôt minimum de la Colombie-Britannique calculé à 34,9 %",
        "22": "Additionnez les lignes 19 à 21", "23": "Ligne 18 moins ligne 22; si négatif, inscrivez 0",
        "24": "Impôt supplémentaire de la Colombie-Britannique relatif à l'impôt minimum au taux de 34,9 %",
        "25": "Ligne 23 plus ligne 24", "26": "Pourcentage du revenu alloué à BC dans la partie 1",
        "27": "Ligne 25 multipliée par le pourcentage de la ligne 26",
    })
    for line, occurrence, value_type, x0, y0, x1, y1, divider, mx, my, section, y_shift in specs:
        marker_key = f"{line}:{mx:g}:{my:g}"
        if marker_key not in seen_markers:
            markers = marker_exists(mx, my, line)
            if len(markers) != 1:
                raise ValueError(f"T2203 BC428MJ page-82 printed line {line} marker is not unique")
            seen_markers.add(marker_key)
            marker_bbox = list(markers[0])
        else:
            marker_bbox = list(marker_exists(mx, my, line)[0])
        if divider is not None:
            if not any(abs(x-divider)<.6 and top<=y0+.6 and bottom>=y1-.6
                       for x,top,bottom in verticals):
                # Split horizontal cell outlines can still carry the decimal divider;
                # a six-point y shift is applied to the French printed grid.
                raise ValueError(f"T2203 BC428MJ page-82 decimal divider missing at line {line}/{occurrence}")
        description = labels[line]
        if line == "21" and occurrence == 1:
            description = ("Amount from line 40427 of your return" if en else
                           "Montant de la ligne 40427 de votre déclaration")
        elif line == "24" and occurrence == 1:
            description = ("Amount from line 14 of Part 7 of Form T691" if en else
                           "Montant de la ligne 14 de la partie 7 du formulaire T691")
        out.append({
            "field_id": f"T2203:{edition_id}:bc428mj-page82:{section}:{line}:{occurrence}:{value_type}",
            "identifier_kind": "worksheet_step", "printed_identifier": line,
            "section_id": section, "occurrence": occurrence, "value_type": value_type,
            "description": (description + (f"; tax-table bracket {occurrence+1}." if section.startswith("tax-table-") else ".") if en else
                            description + (f"; colonne de calcul {occurrence+1}." if section.startswith("tax-table-") else ".")),
            "page_index": 81, "bbox": [x0+.3,y0+.3,x1-.3,y1-.3],
            "label_bbox": marker_bbox, "coordinate_space": page.coordinate_space,
            "decimal_divider_x": divider, "extraction_method": "t2203-bc428mj-page82-v1",
            "status": "geometry_candidate_review_required",
            "evidence": {"localized_heading": title, "printed_line_or_step": line,
                "printed_identifier_bbox": marker_bbox, "cell_bounds": [x0,y0,x1,y1],
                "decimal_divider_x": divider, "printed_operators_excluded": True,
                "fixed_bracket_thresholds_rates_and_base_amounts_excluded": True,
                "duplicate_line_occurrence": occurrence > 0},
        })
    if len(out) != 43:
        raise ValueError(f"T2203 BC428MJ page-82 expected 43 cells, found {len(out)}")
    return out


def extract_t2203_bc428mj_page82_tax_rules(
    edition_id: str, language: str, candidates: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve the BC bracket and allocation instructions without executable tax logic."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 BC428MJ page-82 rules require en or fr")
    en = language == "en"
    by: dict[tuple[str,int,int], str] = {}
    for c in candidates:
        by[(str(c["printed_identifier"]), int(c["occurrence"]), int(c["page_index"]))] = str(c["field_id"])
    page_fields = [c for c in candidates if c["page_index"] == 81]
    # Page-82 bracket occurrences share a line number; occurrence selects the bracket.
    def line_id(line: str, bracket: int = 0) -> str:
        return next(str(c["field_id"]) for c in page_fields
                    if str(c["printed_identifier"]) == line and int(c["occurrence"]) == bracket)
    rules: list[dict[str, Any]] = []
    def add(key: str, source_text: str, inputs: Sequence[str], outputs: Sequence[str],
            kind: str = "calculation_instruction", constants: Sequence[str] = ()) -> None:
        rules.append({"rule_id": f"T2203:{edition_id}:bc428mj-page82:{key}",
            "rule_kind": kind, "rule_text": source_text, "logic_status": "written_only",
            "extraction_method": "t2203-bc428mj-page82-v1", "source_page_index": 81,
            "input_field_ids": list(inputs), "output_field_ids": list(outputs),
            "constants": list(constants)})
    if en:
        for bracket in range(4):
            add(f"tax-table-1-{bracket+1}-line2-source", "Amount from line 1", [line_id("1")], [line_id("2", bracket)], "data_entry_instruction")
            add(f"tax-table-1-{bracket+1}-line4", "Line 2 minus line 3 (cannot be negative)", [line_id("2",bracket)], [line_id("4",bracket)])
            add(f"tax-table-1-{bracket+1}-line6", "Line 4 multiplied by the percentage from line 5", [line_id("4",bracket)], [line_id("6",bracket)])
            add(f"tax-table-1-{bracket+1}-line8", "Line 6 plus line 7", [line_id("6",bracket)], [line_id("8",bracket)])
        for bracket in range(3):
            add(f"tax-table-2-{bracket+1}-line9-source", "Amount from line 1", [line_id("1")], [line_id("9",bracket)], "data_entry_instruction")
            add(f"tax-table-2-{bracket+1}-line11", "Line 9 minus line 10 (cannot be negative)", [line_id("9",bracket)], [line_id("11",bracket)])
            add(f"tax-table-2-{bracket+1}-line13", "Line 11 multiplied by the percentage from line 12", [line_id("11",bracket)], [line_id("13",bracket)])
            add(f"tax-table-2-{bracket+1}-line15", "Line 13 plus line 14", [line_id("13",bracket)], [line_id("15",bracket)])
        add("line16-choice-1", "If you completed lines 2 to 8 for a column above, enter the amount from line 8 on line 16 and continue on line 17.",
            [*[line_id("8", i) for i in range(4)]], [line_id("16")], "data_entry_instruction")
        add("line16-choice-2", "If you completed lines 9 to 15 for a column above, enter the amount from line 15 on line 16 and continue on line 17.",
            [*[line_id("15", i) for i in range(3)]], [line_id("16")], "data_entry_instruction")
        sources = ["British Columbia unallocated tax on split income (complete Form T1206)",
            "British Columbia non-refundable tax credits from line C in the BC column in Part 3 of your Form T2203",
            "British Columbia dividend tax credit (use Worksheet BC428MJ)",
            "Amount from line 40427 of your return", "Amount from line 14 of Part 7 of Form T691"]
        add("line17-source", sources[0], [], [line_id("17")], "data_entry_instruction")
        add("line19-source", sources[1], [], [line_id("19")], "data_entry_instruction")
        add("line20-source", sources[2], [], [line_id("20")], "data_entry_instruction")
        add("line21-carryover-source", sources[3], [], [line_id("21",1)], "data_entry_instruction", ["34.9%"])
        add("line21-carryover-rate", "Amount from line 40427 of your return × 34.9% =", [line_id("21",1)], [line_id("21")], constants=["34.9%"])
        add("line22-sum", "Add lines 19 to 21", [line_id("19"),line_id("20"),line_id("21")], [line_id("22")], "aggregation_instruction")
        add("line23-floor", "Line 18 minus line 22 (if negative, enter \"0\")", [line_id("18"),line_id("22")], [line_id("23")], constants=["0"])
        add("line24-additional-minimum-tax-source", sources[4], [], [line_id("24",1)], "data_entry_instruction", ["34.9%"])
        add("line24-additional-minimum-tax-rate", "Amount from line 14 of Part 7 of Form T691 × 34.9% =", [line_id("24",1)], [line_id("24")], constants=["34.9%"])
        add("line25-sum", "Line 23 plus line 24", [line_id("23"),line_id("24")], [line_id("25")], "aggregation_instruction")
        add("line26-allocation-source", "Percentage of income allocated to BC in Part 1 of your Form T2203", [], [line_id("26")], "data_entry_instruction")
        add("line27-allocation", "Line 25 multiplied by the percentage from line 26", [line_id("25"),line_id("26")], [line_id("27")])
        add("line27-nonresident-transfer", "If you were not a resident of British Columbia, enter the amount from line 27 on line 38 below and continue on line 39.", [line_id("27")], [], "transfer_instruction")
    else:
        for bracket in range(4):
            add(f"tax-table-1-{bracket+1}-line2-source", "Montant de la ligne 1", [line_id("1")], [line_id("2", bracket)], "data_entry_instruction")
            add(f"tax-table-1-{bracket+1}-line4", "Ligne 2 moins ligne 3 (ne peut pas être négatif)", [line_id("2",bracket)], [line_id("4",bracket)])
            add(f"tax-table-1-{bracket+1}-line6", "Ligne 4 multipliée par le pourcentage de la ligne 5", [line_id("4",bracket)], [line_id("6",bracket)])
            add(f"tax-table-1-{bracket+1}-line8", "Ligne 6 plus ligne 7", [line_id("6",bracket)], [line_id("8",bracket)])
        for bracket in range(3):
            add(f"tax-table-2-{bracket+1}-line9-source", "Montant de la ligne 1", [line_id("1")], [line_id("9",bracket)], "data_entry_instruction")
            add(f"tax-table-2-{bracket+1}-line11", "Ligne 9 moins ligne 10 (ne peut pas être négatif)", [line_id("9",bracket)], [line_id("11",bracket)])
            add(f"tax-table-2-{bracket+1}-line13", "Ligne 11 multipliée par le pourcentage de la ligne 12", [line_id("11",bracket)], [line_id("13",bracket)])
            add(f"tax-table-2-{bracket+1}-line15", "Ligne 13 plus ligne 14", [line_id("13",bracket)], [line_id("15",bracket)])
        add("line16-choice-1", "Si vous avez rempli les lignes 2 à 8 pour une colonne ci-dessus, inscrivez le montant de la ligne 8 à la ligne 16 et continuez à la ligne 17.",
            [*[line_id("8", i) for i in range(4)]], [line_id("16")], "data_entry_instruction")
        add("line16-choice-2", "Si vous avez rempli les lignes 9 à 15 pour une colonne ci-dessus, inscrivez le montant de la ligne 15 à la ligne 16 et continuez à la ligne 17.",
            [*[line_id("15", i) for i in range(3)]], [line_id("16")], "data_entry_instruction")
        add("line17-source", "Impôt non-attribué de la Colombie-Britannique sur le revenu fractionné (remplissez le formulaire T1206)", [], [line_id("17")], "data_entry_instruction")
        add("line19-source", "Crédits d'impôt non remboursables de la Colombie-Britannique selon la ligne C de la colonne BC de la partie 3 de votre formulaire T2203", [], [line_id("19")], "data_entry_instruction")
        add("line20-source", "Crédit d'impôt de la Colombie-Britannique pour dividendes (utilisez la feuille de travail BC428MJ)", [], [line_id("20")], "data_entry_instruction")
        add("line21-carryover-source", "Montant de la ligne 40427 de votre déclaration", [], [line_id("21",1)], "data_entry_instruction", ["34,9 %"])
        add("line21-carryover-rate", "Montant de la ligne 40427 de votre déclaration × 34,9 % =", [line_id("21",1)], [line_id("21")], constants=["34,9 %"])
        add("line22-sum", "Additionnez les lignes 19 à 21", [line_id("19"),line_id("20"),line_id("21")], [line_id("22")], "aggregation_instruction")
        add("line23-floor", "Ligne 18 moins ligne 22 (si négatif, inscrivez « 0 »)", [line_id("18"),line_id("22")], [line_id("23")], constants=["0"])
        add("line24-additional-minimum-tax-source", "Montant de la ligne 14 de la partie 7 du formulaire T691", [], [line_id("24",1)], "data_entry_instruction", ["34,9 %"])
        add("line24-additional-minimum-tax-rate", "Montant de la ligne 14 de la partie 7 du formulaire T691 × 34,9 % =", [line_id("24",1)], [line_id("24")], constants=["34,9 %"])
        add("line25-sum", "Ligne 23 plus ligne 24", [line_id("23"),line_id("24")], [line_id("25")], "aggregation_instruction")
        add("line26-allocation-source", "Pourcentage du revenu alloué à BC de la partie 1 de votre formulaire T2203", [], [line_id("26")], "data_entry_instruction")
        add("line27-allocation", "Ligne 25 multipliée par le pourcentage de la ligne 26", [line_id("25"),line_id("26")], [line_id("27")])
        add("line27-nonresident-transfer", "Si vous n'étiez pas résident de la Colombie-Britannique, inscrivez le montant de la ligne 27 à la ligne 38 ci-dessous et continuez à la ligne 39.", [line_id("27")], [], "transfer_instruction")
    return rules


def extract_t2203_bc428mj_page83_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract the continuation's BC adjustment inputs and results (PDF page 83)."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 BC428MJ page-83 extraction requires en or fr")
    en = language == "en"
    from .pdf_geometry import read_pdf_geometry

    pages = read_pdf_geometry(pdf_bytes, page_indices=(82,))
    if not pages:
        raise ValueError("T2203 BC428MJ page 83 is missing")
    page = pages[0]
    text = " ".join(page.text.split())
    title = "British Columbia" if en else "Colombie-Britannique"
    part_heading = "Adjustments for residents of British Columbia" if en else "Rajustements pour les résidents de la Colombie-Britannique"
    required = (title, part_heading, "5.06%" if en else "5,06 %")
    if any(marker not in text for marker in required):
        raise ValueError("T2203 BC428MJ page 83 source text mismatch")

    # Each tuple describes the printed value box, its cents divider, and the
    # line-number marker. French labels wrap on lines 36–38, moving those
    # cells down 12 points while leaving the earlier calculation unchanged.
    specs = [
        ("28", 0, "decimal", 488.8, 39, 570.5, 51, 552, 576, 42, "bc-adjustments"),
        ("29", 0, "decimal", 212.8 if en else 203.8, 96, 294.5 if en else 285.5, 108, 276 if en else 267, 468, 99, "bc-part3-source"),
        ("29", 1, "decimal", 380.8, 96, 462.5, 108, 444, 468, 99, "bc-tax-calculation"),
        ("30", 0, "decimal", 392.8, 108, 462.5, 120, 444, 468, 111, "bc-adjustments"),
        ("31", 0, "decimal", 392.8, 120, 462.5, 132, 444, 468, 123, "bc-adjustments"),
        ("33", 0, "percentage", 284.8, 144, 346 if en else 345, 156, None, 360, 147, "bc-adjustments"),
        ("34", 0, "percentage", 392.8, 156, 454 if en else 453, 168, None, 468, 159, "bc-adjustments"),
        ("35", 0, "decimal", 501.3, 168, 570.5, 180, 552, 576, 171, "bc-adjustments"),
        ("36", 0, "decimal", 501.3, 180 if en else 192, 570.5, 192 if en else 204, 552, 576, 183 if en else 195, "bc-adjustments"),
        ("37", 0, "decimal", 501.3, 192 if en else 204, 570.5, 204 if en else 216, 552, 576, 195 if en else 207, "bc-adjustments"),
        ("38", 0, "decimal", 501.3, 204 if en else 216, 570.5, 216 if en else 228, 552, 576, 207 if en else 219, "bc-adjustments"),
    ]
    words = [(word.bbox.left, word.bbox.top, word.bbox.right,
              word.bbox.bottom, word.text) for word in page.of_kind("word")]
    _, verticals = page.axis_aligned_segments(tolerance=.2)

    labels = ({
        "28": "Amount from line 27 of the previous page",
        "29": "Total of amounts from lines 58315, 58316, 58330, and 58360 in the BC column in Part 3 of Form T2203",
        "30": "British Columbia dividend tax credit from line 20 above",
        "31": "Line 29 plus line 30",
        "33": "Percentage from line 26 above",
        "34": "Line 32 minus line 33",
        "35": "Line 31 multiplied by the percentage from line 34",
        "36": "Line 28 minus line 35 (if negative, enter 0)",
        "37": "Provincial foreign tax credit (complete Form T2036)",
        "38": "Line 36 minus line 37 (if negative, enter 0)",
    } if en else {
        "28": "Montant de la ligne 27 de la page précédente",
        "29": "Total des montants des lignes 58315, 58316, 58330 et 58360 de la colonne BC de la partie 3 de votre formulaire T2203",
        "30": "Crédit d'impôt de la Colombie-Britannique pour dividendes selon la ligne 20 ci-dessus",
        "31": "Ligne 29 plus ligne 30",
        "33": "Pourcentage de la ligne 26 ci-dessus",
        "34": "Ligne 32 moins ligne 33",
        "35": "Ligne 31 multipliée par le pourcentage de la ligne 34",
        "36": "Ligne 28 moins ligne 35 (si négatif, inscrivez 0)",
        "37": "Crédit provincial pour impôt étranger (remplissez le formulaire T2036)",
        "38": "Ligne 36 moins ligne 37 (si négatif, inscrivez 0)",
    })
    out: list[dict[str, Any]] = []
    seen_markers: set[tuple[str, float, float]] = set()
    for line, occurrence, value_type, x0, y0, x1, y1, divider, mx, my, section in specs:
        marker_key = (line, mx, my)
        matches = [tuple(map(float, word[:4])) for word in words
                   if word[4] == line and abs(float(word[0]) - mx) < 2
                   and abs(float(word[1]) - my) < 2]
        if len(matches) != 1:
            raise ValueError(f"T2203 BC428MJ page-83 line {line} marker is not unique")
        if divider is not None and not any(abs(x-divider) < .6 and top <= y0+.6 and bottom >= y1-.6
                                           for x, top, bottom in verticals):
            raise ValueError(f"T2203 BC428MJ page-83 decimal divider missing at line {line}/{occurrence}")
        marker_bbox = list(matches[0])
        if marker_key in seen_markers:
            marker_bbox = next(c["label_bbox"] for c in out
                               if c["printed_identifier"] == line and c["label_bbox"] == marker_bbox)
        seen_markers.add(marker_key)
        description = labels[line]
        if line == "29" and occurrence == 1:
            description = ("Total of the specified amounts multiplied by 5.06%" if en else
                           "Total des montants précisés multiplié par 5,06 %")
        out.append({
            "field_id": f"T2203:{edition_id}:bc428mj-page83:{section}:{line}:{occurrence}:{value_type}",
            "identifier_kind": "worksheet_step", "printed_identifier": line,
            "section_id": section, "occurrence": occurrence, "value_type": value_type,
            "description": description + (f"; {section.replace('-', ' ')}." if en else f"; {section.replace('-', ' ')}."),
            "page_index": 82, "bbox": [x0+.3, y0+.3, x1-.3, y1-.3],
            "label_bbox": marker_bbox, "coordinate_space": page.coordinate_space,
            "decimal_divider_x": divider, "extraction_method": "t2203-bc428mj-page83-v1",
            "status": "geometry_candidate_review_required",
            "evidence": {"localized_heading": part_heading, "printed_line_or_step": line,
                "printed_identifier_bbox": marker_bbox, "cell_bounds": [x0,y0,x1,y1],
                "decimal_divider_x": divider, "printed_operators_excluded": True,
                "fixed_100_percent_constant_excluded": True,
                "duplicate_line_occurrence": occurrence > 0},
        })
    if len(out) != 11 or len({field["field_id"] for field in out}) != 11:
        raise ValueError(f"T2203 BC428MJ page-83 expected 11 unique cells, found {len(out)}")
    return out


def extract_t2203_bc428mj_page83_political_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map BC political-contribution lines 51–53 used by the page-88 worksheet."""
    return _extract_t2203_bc428mj_page83_political_pdfplumber(pdf_bytes, edition_id, language)

def extract_t2203_bc428mj_page83_political_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Link the political worksheet credit to BC's continuation calculation."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 BC political summary rules require en or fr")
    en=language=="en"
    by={str(c["printed_identifier"]):str(c["field_id"]) for c in candidates}
    line50=f"T2203:{edition_id}:bc428mj-page83:bc-tax-reduction:50:0:decimal"
    lines=(
        ("credit-source","British Columbia political contribution tax credit (use Worksheet BC428MJ)",
         "Crédit d'impôt de la Colombie-Britannique pour contributions politiques (utilisez la feuille de travail BC428MJ)"),
        ("line53-subtraction",'Line 50 minus line 52 (if negative, enter "0")',
         'Ligne 50 moins ligne 52 (si négatif, inscrivez « 0 »)'),
    )
    rules=[]
    for key,en_text,fr_text in lines:
        rules.append({"rule_id":f"T2203:{edition_id}:bc428mj-page83-political:{key}",
            "rule_kind":"calculation_instruction" if key.endswith("subtraction") else "data_entry_instruction",
            "rule_text":en_text if en else fr_text,"logic_status":"written_only",
            "extraction_method":"t2203-bc428mj-page83-political-v1","source_page_index":82,
            "input_field_ids":([line50,by["52"]] if key.endswith("subtraction") else []),
            "output_field_ids":[by["53"]] if key.endswith("subtraction") else [by["52"]],
            "condition_text":None,"evidence":{"localized_source_text":en_text if en else fr_text,
                "fixed_constants":["$500" if en else "500 $"] if key=="credit-source" else ["0"]}})
    return rules


def extract_t2203_bc428mj_page83_rules(
    edition_id: str, language: str, candidates: Sequence[Mapping[str, Any]],
    related_candidates: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Store sourced BC continuation instructions without implementing tax logic."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 BC428MJ page-83 rules require en or fr")
    en = language == "en"
    page_fields = [c for c in candidates if c["page_index"] == 82]
    related_ids = {str(c["field_id"]) for c in related_candidates}
    def page_line(line: str, occurrence: int = 0) -> str:
        return next(str(c["field_id"]) for c in page_fields
                    if str(c["printed_identifier"]) == line and int(c["occurrence"]) == occurrence)
    def linked(field_id: str) -> list[str]:
        return [field_id] if field_id in related_ids else []
    prev27 = f"T2203:{edition_id}:bc428mj-page82:bc-tax-summary:27:0:decimal"
    prev20 = f"T2203:{edition_id}:bc428mj-page82:bc-tax-credits:20:0:decimal"
    prev26 = f"T2203:{edition_id}:bc428mj-page82:bc-tax-summary:26:0:percentage"
    bc_lines = [f"T2203:{edition_id}:line_column:{line}.6:0:decimal"
                for line in ("58315", "58316", "58330", "58360")]
    rules: list[dict[str, Any]] = []
    def add(key: str, text: str, inputs: Sequence[str], outputs: Sequence[str],
            constants: Sequence[str] = (), kind: str = "calculation_instruction") -> None:
        rules.append({"rule_id": f"T2203:{edition_id}:bc428mj-page83:{key}",
            "rule_kind": kind, "rule_text": text, "logic_status": "written_only",
            "extraction_method": "t2203-bc428mj-page83-v1", "source_page_index": 82,
            "input_field_ids": list(inputs), "output_field_ids": list(outputs),
            "constants": list(constants)})
    if en:
        add("line28-source", "Amount from line 27 of the previous page", linked(prev27), [page_line("28")], kind="data_entry_instruction")
        add("line29-part3-source", "Total of amounts from lines 58315, 58316, 58330, and 58360 in the BC column in Part 3 of your Form T2203", [x for x in bc_lines if x in related_ids], [page_line("29")], kind="data_entry_instruction")
        add("line29-rate", "Total of amounts from lines 58315, 58316, 58330, and 58360 in the BC column in Part 3 of your Form T2203 × 5.06% =", [page_line("29")], [page_line("29",1)], constants=["5.06%"])
        add("line30-source", "British Columbia dividend tax credit from line 20 above", linked(prev20), [page_line("30")], kind="data_entry_instruction")
        add("line31-sum", "Line 29 plus line 30", [page_line("29",1),page_line("30")], [page_line("31")], kind="aggregation_instruction")
        add("line33-source", "Percentage from line 26 above", linked(prev26), [page_line("33")], kind="data_entry_instruction")
        add("line34-complement", "Line 32 minus line 33", [page_line("33")], [page_line("34")], constants=["100%"])
        add("line35-allocation", "Line 31 multiplied by the percentage from line 34", [page_line("31"),page_line("34")], [page_line("35")])
        add("line36-floor", "Line 28 minus line 35 (if negative, enter \"0\")", [page_line("28"),page_line("35")], [page_line("36")], constants=["0"])
        add("line37-source", "Provincial foreign tax credit (complete Form T2036)", [], [page_line("37")], kind="data_entry_instruction")
        add("line38-floor", "Line 36 minus line 37 (if negative, enter \"0\")", [page_line("36"),page_line("37")], [page_line("38")], constants=["0"])
    else:
        add("line28-source", "Montant de la ligne 27 de la page précédente", linked(prev27), [page_line("28")], kind="data_entry_instruction")
        add("line29-part3-source", "Total des montants des lignes 58315, 58316, 58330 et 58360 de la colonne BC de la partie 3 de votre formulaire T2203", [x for x in bc_lines if x in related_ids], [page_line("29")], kind="data_entry_instruction")
        add("line29-rate", "Total des montants des lignes 58315, 58316, 58330 et 58360 de la colonne BC de la partie 3 de votre formulaire T2203 × 5,06 % =", [page_line("29")], [page_line("29",1)], constants=["5,06 %"])
        add("line30-source", "Crédit d'impôt de la Colombie-Britannique pour dividendes selon la ligne 20 ci-dessus", linked(prev20), [page_line("30")], kind="data_entry_instruction")
        add("line31-sum", "Ligne 29 plus ligne 30", [page_line("29",1),page_line("30")], [page_line("31")], kind="aggregation_instruction")
        add("line33-source", "Pourcentage de la ligne 26 ci-dessus", linked(prev26), [page_line("33")], kind="data_entry_instruction")
        add("line34-complement", "Ligne 32 moins ligne 33", [page_line("33")], [page_line("34")], constants=["100 %"])
        add("line35-allocation", "Ligne 31 multipliée par le pourcentage de la ligne 34", [page_line("31"),page_line("34")], [page_line("35")])
        add("line36-floor", "Ligne 28 moins ligne 35 (si négatif, inscrivez « 0 »)", [page_line("28"),page_line("35")], [page_line("36")], constants=["0"])
        add("line37-source", "Crédit provincial pour impôt étranger (remplissez le formulaire T2036)", [], [page_line("37")], kind="data_entry_instruction")
        add("line38-floor", "Ligne 36 moins ligne 37 (si négatif, inscrivez « 0 »)", [page_line("36"),page_line("37")], [page_line("38")], constants=["0"])
    return rules


def extract_t2203_bc428mj_page83_tax_reduction_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract the BC income-tax-reduction calculation (lines 39–50, page 83)."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 BC page-83 tax-reduction extraction requires en or fr")
    en = language == "en"
    from .pdf_geometry import read_pdf_geometry

    pages = read_pdf_geometry(pdf_bytes, page_indices=(82,))
    if not pages:
        raise ValueError("T2203 BC428MJ page 83 is missing")
    page = pages[0]
    text = " ".join(page.text.split())
    section_title = "British Columbia tax reduction" if en else "Réduction de l'impôt de la Colombie-Britannique"
    threshold = "$40,807 or more" if en else "40 807 $ ou plus"
    claim = "$562" if en else "562 $"
    if section_title not in text or threshold not in text or claim not in text:
        raise ValueError("T2203 BC page-83 tax-reduction source text mismatch")

    shift = 0 if en else 12
    late_shift = 0 if en else 24
    specs = [
        ("39",0,"decimal",380.8,264+shift,462.5,276+shift,444,468,267+shift),
        ("40",0,"decimal",272.8,276+shift,354.5,288+shift,336,360,279+shift),
        # The equals glyph occupies the first 12 points of line 42; start
        # the writable box after it so readback cannot absorb the operator.
        ("42",0,"decimal",284.8,300+shift,354.5,312+shift,336,360,303+shift),
        ("44",0,"decimal",392.8,324+shift,462.5,336+shift,444,468,327+shift),
        ("45",0,"decimal",392.8,336+shift,462.5,348+shift,444,468,339+shift),
        ("46",0,"percentage",392.8,348+shift,454 if en else 453,360+shift,None,468,351+shift),
        ("47",0,"decimal",392.8,372+shift,462.5,384+shift,444,576,375+shift),
        ("47",1,"decimal",501.3,372+shift,570.5,384+shift,552,576,375+shift),
        ("48",0,"decimal",501.3,384+shift,570.5,396+shift,552,576,387+shift),
        ("49",0,"decimal",501.3,396+late_shift,570.5,408+late_shift,552,576,399+late_shift),
        ("50",0,"decimal",501.3,408+late_shift,570.5,420+late_shift,552,576,411+late_shift),
    ]
    labels = ({
        "39":"Basic reduction; claim $562", "40":"Net income from line 23600 of your return",
        "42":"Line 40 minus line 41 (if negative, enter 0)",
        "44":"Line 42 multiplied by the percentage from line 43",
        "45":"Line 39 minus line 44 (if negative, enter 0)",
        "46":"Percentage of income allocated to BC from Part 1 of Form T2203",
        "47":"Line 45 multiplied by the percentage from line 46",
        "48":"Line 38 minus line 47 (if negative, enter 0)",
        "49":"British Columbia logging tax credit from Form FIN 542S or Form FIN 542P",
        "50":"Line 48 minus line 49 (if negative, enter 0)",
    } if en else {
        "39":"Réduction de base; inscrivez 562 $", "40":"Revenu net selon la ligne 23600 de votre déclaration",
        "42":"Ligne 40 moins ligne 41 (si négatif, inscrivez 0)",
        "44":"Ligne 42 multipliée par le pourcentage de la ligne 43",
        "45":"Ligne 39 moins ligne 44 (si négatif, inscrivez 0)",
        "46":"Pourcentage du revenu alloué à BC dans la partie 1 de votre formulaire T2203",
        "47":"Ligne 45 multipliée par le pourcentage de la ligne 46",
        "48":"Ligne 38 moins ligne 47 (si négatif, inscrivez 0)",
        "49":"Crédit d'impôt de la Colombie-Britannique sur les opérations forestières selon le formulaire FIN 542S ou le formulaire FIN 542P",
        "50":"Ligne 48 moins ligne 49 (si négatif, inscrivez 0)",
    })
    words = [(word.bbox.left, word.bbox.top, word.bbox.right,
              word.bbox.bottom, word.text) for word in page.of_kind("word")]
    _, verticals = page.axis_aligned_segments(tolerance=.2)
    out=[]
    marker_bboxes: dict[tuple[str,float,float],list[float]]={}
    for line,occ,value_type,x0,y0,x1,y1,divider,mx,my in specs:
        key=(line,mx,my)
        found=[tuple(map(float,w[:4])) for w in words if w[4]==line and abs(float(w[0])-mx)<2 and abs(float(w[1])-my)<2]
        if len(found)!=1: raise ValueError(f"T2203 BC tax-reduction line {line} marker is not unique")
        if divider is not None and not any(abs(x-divider)<.6 and top<=y0+.6 and bottom>=y1-.6 for x,top,bottom in verticals):
            raise ValueError(f"T2203 BC tax-reduction divider missing at line {line}/{occ}")
        marker=marker_bboxes.setdefault(key,list(found[0]))
        description=labels[line]
        if line=="47" and occ==1:
            description=("Amount entered on line 47 for the line 48 subtraction" if en else
                         "Montant inscrit à la ligne 47 pour la soustraction de la ligne 48")
        section="bc-tax-reduction-result" if line=="47" and occ==1 else "bc-tax-reduction"
        out.append({
            "field_id":f"T2203:{edition_id}:bc428mj-page83:{section}:{line}:{occ}:{value_type}",
            "identifier_kind":"worksheet_step","printed_identifier":line,"section_id":section,
            "occurrence":occ,"value_type":value_type,"description":description+".",
            "page_index":82,"bbox":[x0+.3,y0+.3,x1-.3,y1-.3],"label_bbox":marker,
            "coordinate_space":page.coordinate_space,"decimal_divider_x":divider,
            "extraction_method":"t2203-bc428mj-page83-tax-reduction-v1",
            "status":"geometry_candidate_review_required",
            "evidence":{"localized_heading":section_title,"printed_line_or_step":line,
                "printed_identifier_bbox":marker,"cell_bounds":[x0,y0,x1,y1],
                "decimal_divider_x":divider,"printed_operators_excluded":True,
                "fixed_base_amount_and_rate_excluded":True,"duplicate_line_occurrence":occ>0},
        })
    if len(out)!=11 or len({x["field_id"] for x in out})!=11:
        raise ValueError(f"T2203 BC tax-reduction expected 11 cells, found {len(out)}")
    return out


def extract_t2203_bc428mj_page83_tax_reduction_rules(
    edition_id: str, language: str, candidates: Sequence[Mapping[str,Any]],
) -> list[dict[str,Any]]:
    """Preserve the BC tax-reduction worksheet instructions without executing tax logic."""
    if language not in {"en","fr"}: raise ValueError("T2203 BC tax-reduction rules require en or fr")
    en=language=="en"
    fields=[c for c in candidates if c["page_index"]==82]
    def f(line,occ=0):
        return next(str(c["field_id"]) for c in fields if str(c["printed_identifier"])==line and int(c["occurrence"])==occ)
    prior38=f"T2203:{edition_id}:bc428mj-page83:bc-adjustments:38:0:decimal"
    rules=[]
    def add(key,text,inputs,outputs,constants=(),condition=None,kind="calculation_instruction"):
        rules.append({"rule_id":f"T2203:{edition_id}:bc428mj-page83-tax-reduction:{key}",
            "rule_kind":kind,"rule_text":text,"logic_status":"written_only",
            "extraction_method":"t2203-bc428mj-page83-tax-reduction-v1","source_page_index":82,
            "input_field_ids":list(inputs),"output_field_ids":list(outputs),
            "constants":list(constants),"condition_text":condition})
    if en:
        add("line39-claim","Claim $562",[],[f("39")],["$562"],kind="data_entry_instruction")
        add("line40-source","Net income from line 23600 of your return",[],[f("40")],kind="data_entry_instruction")
        add("line42-floor",'Line 40 minus line 41 (if negative, enter "0")',[f("40")],[f("42")],["$25,020","0"])
        add("line44-rate","Line 42 multiplied by the percentage from line 43",[f("42")],[f("44")],["3.56%"])
        add("line45-floor",'Line 39 minus line 44 (if negative, enter "0")',[f("39"),f("44")],[f("45")],["0"])
        add("line46-source","Percentage of income allocated to BC from Part 1 of your Form T2203",[],[f("46")],kind="data_entry_instruction")
        add("line47-allocation","Line 45 multiplied by the percentage from line 46",[f("45"),f("46")],[f("47"),f("47",1)],condition="If it is less than $40,807")
        add("line47-high-income-zero",'enter "0" on line 47 and continue on line 48',[],[f("47",1)],["$40,807","0"],"If your net income from line 23600 of your return is $40,807 or more","eligibility_instruction")
        add("line48-floor",'Line 38 minus line 47 (if negative, enter "0")',[prior38,f("47",1)],[f("48")],["0"])
        add("line49-source","British Columbia logging tax credit from Form FIN 542S or Form FIN 542P",[],[f("49")],kind="data_entry_instruction")
        add("line50-floor",'Line 48 minus line 49 (if negative, enter "0")',[f("48"),f("49")],[f("50")],["0"])
    else:
        add("line39-claim","Inscrivez 562 $",[],[f("39")],["562 $"],kind="data_entry_instruction")
        add("line40-source","Revenu net selon la ligne 23600 de votre déclaration",[],[f("40")],kind="data_entry_instruction")
        add("line42-floor","Ligne 40 moins ligne 41 (si négatif, inscrivez « 0 »)",[f("40")],[f("42")],["25 020 $","0"])
        add("line44-rate","Ligne 42 multipliée par le pourcentage de la ligne 43",[f("42")],[f("44")],["3,56 %"])
        add("line45-floor","Ligne 39 moins ligne 44 (si négatif, inscrivez « 0 »)",[f("39"),f("44")],[f("45")],["0"])
        add("line46-source","Pourcentage du revenu alloué à BC dans la partie 1 de votre formulaire T2203",[],[f("46")],kind="data_entry_instruction")
        add("line47-allocation","Ligne 45 multipliée par le pourcentage de la ligne 46",[f("45"),f("46")],[f("47"),f("47",1)],condition="S'il est moins de 40 807 $")
        add("line47-high-income-zero","inscrivez « 0 » à la ligne 47 et continuez à la ligne 48",[],[f("47",1)],["40 807 $","0"],"Si votre revenu net de la ligne 23600 de votre déclaration est de 40 807 $ ou plus","eligibility_instruction")
        add("line48-floor","Ligne 38 moins ligne 47 (si négatif, inscrivez « 0 »)",[prior38,f("47",1)],[f("48")],["0"])
        add("line49-source","Crédit d'impôt de la Colombie-Britannique sur les opérations forestières selon le formulaire FIN 542S ou le formulaire FIN 542P",[],[f("49")],kind="data_entry_instruction")
        add("line50-floor","Ligne 48 moins ligne 49 (si négatif, inscrivez « 0 »)",[f("48"),f("49")],[f("50")],["0"])
    return rules


def extract_t2203_bcs2mj_page84_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract BC(S2)MJ spouse-transfer inputs and results (PDF page 84)."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 BC(S2)MJ page-84 extraction requires en or fr")
    en = language == "en"
    from .pdf_geometry import read_pdf_geometry

    pages = read_pdf_geometry(pdf_bytes, page_indices=(83,))
    if not pages:
        raise ValueError("T2203 BC(S2)MJ page 84 is missing")
    page = pages[0]
    text = " ".join(page.text.split())
    heading = ("British Columbia Amounts Transferred from your Spouse or Common-Law Partner"
               if en else "Montants de la Colombie-Britannique transférés de votre époux ou conjoint de fait")
    threshold = "$49,279 or less" if en else "49 279 $ ou moins"
    rate = "5.06%" if en else "5,06 %"
    source_tokens = set(re.findall(r"[^\W_]+", text.casefold()))
    required_phrases = (heading, threshold, rate, "BC(S2)MJ")
    if any(not set(re.findall(r"[^\W_]+", phrase.casefold())) <= source_tokens
           for phrase in required_phrases):
        raise ValueError("T2203 BC(S2)MJ page-84 source text mismatch")

    # The schedule's printed number 6 has a direct-entry/output cell and a
    # separate high-income calculation numerator. The latter is occurrence 1.
    specs = [
        ("1", 0, "decimal", 501.3, 222, 570.5, 234, 552, 576, 225),
        ("2", 0, "decimal", 501.3, 246, 570.5, 258, 552, 576, 249),
        ("3", 0, "decimal", 501.3, 270, 570.5, 282, 552, 576, 273),
        ("4", 0, "decimal", 501.3, 315, 570.5, 327, 552, 576, 318),
        ("5", 0, "decimal", 501.3, 327, 570.5, 339, 552, 576, 330),
        ("6", 1, "decimal", 230.8 if en else 221.8, 390, 312.3 if en else 303.3, 402, 294 if en else 285, 477, 393),
        ("6", 0, "decimal", 389.8, 390, 471.3, 402, 453, 477, 393),
        ("7", 0, "decimal", 303.3, 402, 372.3, 414, 354, 378, 405),
        ("8", 0, "decimal", 303.3, 414, 372.3, 426, 354, 378, 417),
        ("9", 0, "decimal", 303.3, 426, 372.3, 438, 354, 378, 429),
        ("10", 0, "decimal", 303.3, 438, 372.3, 450, 354, 477, 441),
        # The printed equals sign at x≈393 shares the vector segment's left
        # edge; start the line-11 writable box after that operator gutter.
        ("11", 0, "decimal", 402.8, 462, 471.3, 474, 453, 576, 465),
        ("12", 0, "decimal", 501.3, 474, 570.5, 507, 552, 576, 498),
    ]
    labels = ({
        "1": "Age amount from line 58080 of spouse's Form BC428",
        "2": "Pension income amount from line 58360 of spouse's Form BC428",
        "3": "Disability amount from line 58440 of spouse's Form BC428",
        "4": "Tuition amount designated from forms T2202, TL11A, or TL11C",
        "5": "Add lines 1 to 4",
        "6": "Spouse's or common-law partner's taxable income",
        "7": "Amount from line 58040 of spouse's Form BC428",
        "8": "Amount from line 33 of spouse's Form BC428",
        "9": "Amount from line 58560 of spouse's Form BC428",
        "10": "Add lines 7 to 9",
        "11": "Spouse's or common-law partner's adjusted taxable income",
        "12": "British Columbia amounts transferred from spouse or common-law partner",
    } if en else {
        "1": "Montant en raison de l'âge selon la ligne 58080 du formulaire BC428 de l'époux",
        "2": "Montant pour revenu de pension selon la ligne 58360 du formulaire BC428 de l'époux",
        "3": "Montant pour personnes handicapées selon la ligne 58440 du formulaire BC428 de l'époux",
        "4": "Frais de scolarité désignés selon les formulaires T2202, TL11A ou TL11C",
        "5": "Additionnez les lignes 1 à 4",
        "6": "Revenu imposable de l'époux ou conjoint de fait",
        "7": "Montant de la ligne 58040 du formulaire BC428 de l'époux",
        "8": "Montant de la ligne 33 du formulaire BC428 de l'époux",
        "9": "Montant de la ligne 58560 du formulaire BC428 de l'époux",
        "10": "Additionnez les lignes 7 à 9",
        "11": "Revenu imposable rajusté de l'époux ou conjoint de fait",
        "12": "Montants de la Colombie-Britannique transférés de l'époux ou conjoint de fait",
    })
    words = [(word.bbox.left, word.bbox.top, word.bbox.right,
          word.bbox.bottom, word.text) for word in page.of_kind("word")]
    _, verticals = page.axis_aligned_segments(tolerance=.2)
    out: list[dict[str, Any]] = []
    marker_bboxes: dict[tuple[str, float, float], list[float]] = {}
    for line, occurrence, value_type, x0, y0, x1, y1, divider, mx, my in specs:
        key = (line, mx, my)
        matches = [tuple(map(float, word[:4])) for word in words
                   if word[4] == line and abs(float(word[0]) - mx) < 2
                   and abs(float(word[1]) - my) < 2]
        if len(matches) != 1:
            raise ValueError(f"T2203 BC(S2)MJ page-84 line {line} marker is not unique")
        if not any(abs(x - divider) < .6 and top <= y0 + .6 and bottom >= y1 - .6
                   for x, top, bottom in verticals):
            raise ValueError(f"T2203 BC(S2)MJ page-84 cents divider missing at line {line}/{occurrence}")
        marker = marker_bboxes.setdefault(key, list(matches[0]))
        description = labels[line]
        section = "bc-s2mj-taxable-income-source" if line == "6" and occurrence == 1 else "bc-s2mj-spouse-transfer"
        out.append({
            "field_id": f"T2203:{edition_id}:bc-s2mj-page84:{section}:{line}:{occurrence}:{value_type}",
            "identifier_kind": "worksheet_step", "printed_identifier": line,
            "section_id": section, "occurrence": occurrence, "value_type": value_type,
            "description": description + ("; high-income calculation numerator." if en and occurrence else
                                           "; numérateur du calcul pour revenu élevé." if occurrence else "."),
            "page_index": 83, "bbox": [x0 + .3, y0 + .3, x1 - .3, y1 - .3],
            "label_bbox": marker, "coordinate_space": page.coordinate_space,
            "decimal_divider_x": divider, "extraction_method": "t2203-bcs2mj-page84-v1",
            "status": "geometry_candidate_review_required",
            "evidence": {"localized_heading": heading, "printed_line_or_step": line,
                "printed_identifier_bbox": marker, "cell_bounds": [x0, y0, x1, y1],
                "decimal_divider_x": divider, "printed_operators_excluded": True,
                "conditional_duplicate_line_occurrence": occurrence > 0},
        })
    if len(out) != 13 or len({field["field_id"] for field in out}) != 13:
        raise ValueError(f"T2203 BC(S2)MJ page-84 expected 13 unique cells, found {len(out)}")
    return out


def extract_t2203_bcs2mj_page84_rules(
    edition_id: str, language: str, candidates: Sequence[Mapping[str, Any]],
    related_candidates: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve BC(S2)MJ source, arithmetic, and transfer instructions as written rules."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 BC(S2)MJ page-84 rules require en or fr")
    en = language == "en"
    fields = [field for field in candidates if field["page_index"] == 83]
    by = {(str(field["printed_identifier"]), int(field["occurrence"])): str(field["field_id"])
          for field in fields}
    related = {str(field.get("field_id")) for field in related_candidates}
    def f(line: str, occurrence: int = 0) -> str:
        return by[(line, occurrence)]
    def link(field_id: str) -> list[str]:
        return [field_id] if field_id in related else []
    bc58640 = f"T2203:{edition_id}:line_column:58640.6:0:decimal"
    rules: list[dict[str, Any]] = []
    def add(key: str, text: str, inputs: Sequence[str], outputs: Sequence[str],
            constants: Sequence[str] = (), condition: str | None = None,
            kind: str = "calculation_instruction") -> None:
        rules.append({"rule_id": f"T2203:{edition_id}:bc-s2mj-page84:{key}",
            "rule_kind": kind, "rule_text": text, "logic_status": "written_only",
            "extraction_method": "t2203-bcs2mj-page84-v1", "source_page_index": 83,
            "input_field_ids": list(inputs), "output_field_ids": list(outputs),
            "constants": list(constants), "condition_text": condition})
    if en:
        for line, source, text in [
            ("1", "58080", "Enter the amount from line 58080 of their Form BC428."),
            ("2", "58360", "Enter the amount from line 58360 of their Form BC428."),
            ("3", "58440", "Enter the amount from line 58440 of their Form BC428."),
        ]:
            add(f"line{line}-source", text, [], [f(line)], kind="data_entry_instruction")
        add("line2-cap", "(maximum $1,000)", [f("2")], [f("2")], ["$1,000"], kind="eligibility_instruction")
        add("line4-source", "Enter the provincial amount designated to you from their forms T2202, TL11A, or TL11C.", [], [f("4")], kind="data_entry_instruction")
        add("line4-nonresident-source", "If they were not a resident of British Columbia, complete Schedule BC(S11)MJ using their information to calculate the amount to enter.", [], [f("4")], condition="If they were not a resident of British Columbia", kind="data_entry_instruction")
        add("line5-sum", "Add lines 1 to 4.", [f("1"), f("2"), f("3"), f("4")], [f("5")], kind="aggregation_instruction")
        add("line6-direct", "Enter the amount from line 26000 of their return on line 6 if it is $49,279 or less.", [], [f("6")], ["$49,279"], "if it is $49,279 or less", "data_entry_instruction")
        add("line6-high-income-numerator", "Amount from line 8 or line 15 (whichever applies) of their Form BC428", [], [f("6", 1)], condition="If it is more than $49,279", kind="data_entry_instruction")
        add("line6-high-income-result", "Amount from line 8 or line 15 (whichever applies) of their Form BC428 ÷ 5.06% =", [f("6", 1)], [f("6")], ["5.06%"], "If it is more than $49,279")
        add("line7-source", "Amount from line 58040 of their Form BC428", [], [f("7")], kind="data_entry_instruction")
        add("line8-source", "Amount from line 33 of their Form BC428", [], [f("8")], kind="data_entry_instruction")
        add("line9-source", "Amount from line 58560 of their Form BC428", [], [f("9")], kind="data_entry_instruction")
        add("line10-sum", "Add lines 7 to 9.", [f("7"), f("8"), f("9")], [f("10")], kind="aggregation_instruction")
        add("line11-floor", 'Line 6 minus line 10 (if negative, enter "0")', [f("6"), f("10")], [f("11")], ["0"])
        add("line12-floor", 'Line 5 minus line 11 (if negative, enter "0")', [f("5"), f("11")], [f("12")], ["0"])
        add("line12-transfer", "Enter this amount on line 58640 in the BC column in Part 3 of your Form T2203.", [f("12")], link(bc58640), kind="transfer_instruction")
        add("schedule-eligibility", "Complete this schedule to claim a transfer of the unused part of your spouse's or common-law partner's provincial amounts below if they were a resident of British Columbia at the end of the year.", [], [f("12")], condition="if they were a resident of British Columbia at the end of the year", kind="eligibility_instruction")
        add("paper-return", "Attach a copy of this schedule to your paper return.", [], [], kind="filing_instruction")
        add("nonresident-spouse", "If your spouse or common-law partner was not a resident of British Columbia at the end of the year, complete Form BC428 or Form BC428MJ in Part 4, and this schedule, as if they were a resident of British Columbia at the end of the year.", [], [f("1"), f("2"), f("3"), f("4"), f("6"), f("7"), f("8"), f("9")], condition="If your spouse or common-law partner was not a resident of British Columbia at the end of the year", kind="eligibility_instruction")
        add("federal-schedule2-eligibility", "You can claim these amounts if you are eligible to claim the equivalent federal amounts on your federal Schedule 2.", [], [f("12")], condition="if you are eligible to claim the equivalent federal amounts on your federal Schedule 2", kind="eligibility_instruction")
        add("spouse-filed-source", "If your spouse or common-law partner is filing a return, use the amounts they entered on their Form BC428 or in the BC column in Part 3 of their Form T2203.", [], [f("1"), f("2"), f("3"), f("6"), f("7"), f("8"), f("9")], condition="If your spouse or common-law partner is filing a return", kind="data_entry_instruction")
        add("spouse-not-filed-source", "If your spouse or common-law partner is not filing a return, use the amounts they would enter on their Form BC428 as if they were filing a return, and attach their information slips.", [], [f("1"), f("2"), f("3"), f("6"), f("7"), f("8"), f("9")], condition="If your spouse or common-law partner is not filing a return", kind="data_entry_instruction")
    else:
        for line, text in [
            ("1", "Inscrivez le montant de la ligne 58080 de son formulaire BC428."),
            ("2", "Inscrivez le montant de la ligne 58360 de son formulaire BC428."),
            ("3", "Inscrivez le montant de la ligne 58440 de son formulaire BC428."),
        ]:
            add(f"line{line}-source", text, [], [f(line)], kind="data_entry_instruction")
        add("line2-cap", "(maximum 1 000 $)", [f("2")], [f("2")], ["1 000 $"], kind="eligibility_instruction")
        add("line4-source", "Inscrivez le montant provincial qui vous est désigné selon ses formulaires T2202, TL11A ou TL11C.", [], [f("4")], kind="data_entry_instruction")
        add("line4-nonresident-source", "S'il n'était pas résident de la Colombie-Britannique, remplissez l'annexe BC(S11)MJ en utilisant ses renseignements pour calculer le montant à inscrire.", [], [f("4")], condition="S'il n'était pas résident de la Colombie-Britannique", kind="data_entry_instruction")
        add("line5-sum", "Additionnez les lignes 1 à 4.", [f("1"), f("2"), f("3"), f("4")], [f("5")], kind="aggregation_instruction")
        add("line6-direct", "Inscrivez le montant de la ligne 26000 de sa déclaration à la ligne 6 s'il est de 49 279 $ ou moins.", [], [f("6")], ["49 279 $"], "s'il est de 49 279 $ ou moins", "data_entry_instruction")
        add("line6-high-income-numerator", "Montant de la ligne 8 ou la ligne 15 (selon le cas) de son formulaire BC428", [], [f("6", 1)], condition="S'il est plus de 49 279 $", kind="data_entry_instruction")
        add("line6-high-income-result", "Montant de la ligne 8 ou la ligne 15 (selon le cas) de son formulaire BC428 ÷ 5,06 % =", [f("6", 1)], [f("6")], ["5,06 %"], "S'il est plus de 49 279 $")
        add("line7-source", "Montant de la ligne 58040 de son formulaire BC428", [], [f("7")], kind="data_entry_instruction")
        add("line8-source", "Montant de la ligne 33 de son formulaire BC428", [], [f("8")], kind="data_entry_instruction")
        add("line9-source", "Montant de la ligne 58560 de son formulaire BC428", [], [f("9")], kind="data_entry_instruction")
        add("line10-sum", "Additionnez les lignes 7 à 9.", [f("7"), f("8"), f("9")], [f("10")], kind="aggregation_instruction")
        add("line11-floor", "Ligne 6 moins ligne 10 (si négatif, inscrivez « 0 »)", [f("6"), f("10")], [f("11")], ["0"])
        add("line12-floor", "Ligne 5 moins ligne 11 (si négatif, inscrivez « 0 »)", [f("5"), f("11")], [f("12")], ["0"])
        add("line12-transfer", "Inscrivez ce montant à la ligne 58640 de la colonne BC de la partie 3 de votre formulaire T2203.", [f("12")], link(bc58640), kind="transfer_instruction")
        add("schedule-eligibility", "Remplissez cette annexe pour demander un transfert de la partie inutilisée des montants provinciaux de votre époux ou conjoint de fait ci-dessous s'il était un résident de la Colombie-Britannique à la fin de l'année.", [], [f("12")], condition="s'il était un résident de la Colombie-Britannique à la fin de l'année", kind="eligibility_instruction")
        add("paper-return", "Joignez une copie de cette annexe à votre déclaration papier.", [], [], kind="filing_instruction")
        add("nonresident-spouse", "Si votre époux ou conjoint de fait n'était pas un résident de la Colombie-Britannique à la fin de l'année, remplissez le formulaire BC428 ou le formulaire BC428MJ de la partie 4, et cette annexe, comme s'il était un résident de la Colombie-Britannique à la fin de l'année.", [], [f("1"), f("2"), f("3"), f("4"), f("6"), f("7"), f("8"), f("9")], condition="Si votre époux ou conjoint de fait n'était pas un résident de la Colombie-Britannique à la fin de l'année", kind="eligibility_instruction")
        add("federal-schedule2-eligibility", "Vous pouvez demander ces montants si vous avez le droit de demander les montants fédéraux équivalents dans votre annexe 2 fédérale.", [], [f("12")], condition="si vous avez le droit de demander les montants fédéraux équivalents dans votre annexe 2 fédérale", kind="eligibility_instruction")
        add("spouse-filed-source", "Si votre époux ou conjoint de fait produit une déclaration, utilisez les montants qu'il a inscrits dans son formulaire BC428 ou dans la colonne BC de la partie 3 de son formulaire T2203.", [], [f("1"), f("2"), f("3"), f("6"), f("7"), f("8"), f("9")], condition="Si votre époux ou conjoint de fait produit une déclaration", kind="data_entry_instruction")
        add("spouse-not-filed-source", "Si votre époux ou conjoint de fait ne produit pas de déclaration, utilisez les montants qu'il inscrirait dans son formulaire BC428 comme s'il produisait une déclaration et joignez ses feuillets de renseignements.", [], [f("1"), f("2"), f("3"), f("6"), f("7"), f("8"), f("9")], condition="Si votre époux ou conjoint de fait ne produit pas de déclaration", kind="data_entry_instruction")
    return rules


def extract_t2203_bc428mj_page86_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract age, spouse, dependant, and caregiver cells on BC428MJ page 86."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 BC428MJ page-86 extraction requires en or fr")
    en = language == "en"
    from .pdf_geometry import read_pdf_geometry

    pages = read_pdf_geometry(pdf_bytes, page_indices=(85,))
    if not pages:
        raise ValueError("T2203 BC428MJ page 86 is missing")
    page = pages[0]
    text = " ".join(page.text.split())
    required = (("Worksheet BC428MJ", "Line 58080", "Line 58120", "Line 58160",
                 "Line 58175", "$43,169 or less", "$81,829 or more", "$5,659 per dependant") if en else
                ("Feuille de travail BC428MJ", "Ligne 58080", "Ligne 58120", "Ligne 58160",
                 "Ligne 58175", "43 169 $ ou moins", "81 829 $ ou plus", "5 659 $ par personne à charge"))
    text_tokens = set(re.findall(r"[^\W_]+", text.casefold()))
    if any(not set(re.findall(r"[^\W_]+", fragment.casefold())) <= text_tokens
           for fragment in required):
        raise ValueError("T2203 BC428MJ page-86 worksheet source text mismatch")

    # Cell geometry is measured from the printed divider vectors and step
    # markers. Fixed base amounts, thresholds, and rates are deliberately
    # excluded; only blank entries and calculated outputs become fields.
    shift = 0. if en else -12.
    specs: list[tuple[str, str, int, float, float, float, float, float, float, float, bool]] = []
    def add(section: str, step: str, occurrence: int, x0: float, x1: float,
            divider: float, top: float, bottom: float, marker_x: float,
            marker_y: float, table: bool = False) -> None:
        specs.append((section, step, occurrence, x0, x1, divider,
                      top, bottom, marker_x, marker_y, table))

    age_cells = (("2", 389.75, 471.25, 453., 207., 219., 477., 210.),
                 ("4", 401.75, 471.25, 453., 231., 243., 477., 234.),
                 ("6", 401.75, 471.25, 453., 255., 267., 576., 258.),
                 ("7", 500.75, 570.25, 552., 267., 291., 576., 282.))
    for step, x0, x1, divider, top, bottom, marker_x, marker_y in age_cells:
        add("58080", step, 0, x0, x1, divider, top+shift,
            bottom+shift, marker_x, marker_y+shift)
    for section, top in (("58120", 342.), ("58160", 429.)):
        add(section, "2", 0, 500.75, 570.25, 552., top+shift,
            top+12+shift, 576., top+3+shift)
        add(section, "3", 0, 500.75, 570.5, 552., top+12+shift,
            top+36+shift, 576., top+27+shift)

    columns = ((290.75, 372.25, 354.), (389.75, 471.25, 453.),
               (488.75, 570.25, 552.))
    table_rows = (("2", 549., 561., 552.), ("3", 561., 585., 576.),
                  ("4", 585., 609., 600.), ("5", 609., 633., 624.))
    for occurrence, (left, right, divider) in enumerate(columns):
        for step, top, bottom, marker_y in table_rows:
            add("58175", step, occurrence, left+12., right, divider,
                top, bottom, 576., marker_y, True)
    add("58175", "6", 0, 500.75, 570.5, 552., 633., 657., 576., 648.)

    horizontal, vertical = page.axis_aligned_segments()
    words = [(word.bbox.left, word.bbox.top, word.bbox.right,
              word.bbox.bottom, word.text) for word in page.of_kind("word")]
    headers: dict[int, list[float]] = {}
    header_tokens = ["Dependant"] if en else ["Personne", "à", "charge"]
    for occurrence in range(3):
        expected = [*header_tokens, str(occurrence + 1)]
        rows: dict[int, list[tuple[float, float, float, float, str]]] = {}
        for word in words:
            if word[1] > 500:
                rows.setdefault(round(word[1]), []).append(word)
        found = []
        for row in rows.values():
            row.sort(key=lambda word: word[0])
            for start in range(len(row) - len(expected) + 1):
                sequence = row[start:start + len(expected)]
                if [word[4] for word in sequence] == expected:
                    found.append(sequence)
        if len(found) != 1:
            raise ValueError(f"T2203 BC caregiver table header {occurrence+1} is not unique")
        sequence = found[0]
        headers[occurrence] = [min(word[0] for word in sequence), min(word[1] for word in sequence),
                               max(word[2] for word in sequence), max(word[3] for word in sequence)]

    sections = {
        "58080": "British Columbia age amount worksheet",
        "58120": "British Columbia spouse or common-law partner amount worksheet",
        "58160": "British Columbia eligible dependant amount worksheet",
        "58175": "British Columbia caregiver amount worksheet",
    } if en else {
        "58080": "Feuille de travail de la Colombie-Britannique, montant en raison de l'âge",
        "58120": "Feuille de travail de la Colombie-Britannique, montant pour époux ou conjoint de fait",
        "58160": "Feuille de travail de la Colombie-Britannique, montant pour personne à charge admissible",
        "58175": "Feuille de travail de la Colombie-Britannique, montant pour aidants naturels",
    }
    out: list[dict[str, Any]] = []
    for section, step, occurrence, x0, x1, divider, top, bottom, mx, my, table in specs:
        marker = [word for word in words if word[4] == step
                  and abs(word[0]-mx) < 1.2 and abs(word[1]-my) < 1.2]
        if table and len(marker) != 1:
            marker = [word for word in words if word[4] == step
                      and abs(word[0]-576.) < 1.2 and abs(word[1]-my) < 1.2]
        if len(marker) != 1:
            raise ValueError(f"T2203 BC page-86 marker {section}/{step}/{occurrence} is not unique")
        covered = x0
        for left, right in sorted((left, right) for y, left, right in horizontal
                                  if abs(y-bottom) < .7 and right >= x0-.7 and left <= x1+.7):
            if left > covered+.9:
                break
            covered = max(covered, right)
        has_divider = any(abs(x-divider) < .4 and y0 <= top+.6 and y1 >= bottom-.6
                          for x, y0, y1 in vertical)
        if covered < x1-.7 or not has_divider:
            raise ValueError(f"T2203 BC page-86 cell geometry missing at {section}/{step}/{occurrence}")
        out.append({
            "field_id": f"T2203:{edition_id}:bc428mj-page86:{section}:{step}:{occurrence}:decimal",
            "identifier_kind": "worksheet_step", "printed_identifier": step,
            "section_id": section, "occurrence": occurrence, "value_type": "decimal",
            "description": f"{sections[section]}, line {step}, occurrence {occurrence+1}.",
            "page_index": 85, "bbox": [x0+.5, top+.5, x1-.5, bottom-.5],
            "label_bbox": headers[occurrence] if table and step != "6" else list(map(float, marker[0][:4])),
            "coordinate_space": page.coordinate_space, "decimal_divider_x": divider,
            "extraction_method": "t2203-bc428mj-page86-v1",
            "status": "geometry_candidate_review_required",
            "evidence": {"localized_heading": "Worksheet BC428MJ" if en else "Feuille de travail BC428MJ",
                "printed_line_or_step": step, "cell_bounds": [x0, top, x1, bottom],
                "decimal_divider_x": divider, "printed_operators_excluded": True,
                "fixed_values_excluded": True,
                "occurrence_context": f"dependant_{occurrence+1}" if table and step != "6" else None,
                "runtime_anchor_text": (f"Dependant {occurrence+1}" if en else f"Personne à charge {occurrence+1}") if table and step != "6" else step},
        })
    if len(out) != 21 or len({field["field_id"] for field in out}) != 21:
        raise ValueError(f"T2203 BC428MJ page 86 expected 21 unique cells, found {len(out)}")
    return out


def extract_t2203_bc428mj_page86_rules(
    edition_id: str, language: str, candidates: Sequence[Mapping[str, Any]],
    related_candidates: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve the BC age, spouse, dependant, and caregiver instructions."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 BC428MJ page-86 rules require en or fr")
    en = language == "en"
    by = {(str(field["section_id"]), str(field["printed_identifier"]), int(field["occurrence"])):
          str(field["field_id"]) for field in candidates}
    related = {str(field.get("field_id")) for field in related_candidates}
    def f(section: str, step: str, occurrence: int = 0) -> str:
        return by[(section, step, occurrence)]
    def link(line: str) -> list[str]:
        field_id = f"T2203:{edition_id}:line_column:{line}.6:0:decimal"
        return [field_id] if field_id in related else []
    rules: list[dict[str, Any]] = []
    def add(key: str, text: str, inputs: Sequence[str] = (), outputs: Sequence[str] = (),
            constants: Sequence[str] = (), condition: str | None = None,
            kind: str = "calculation_instruction") -> None:
        rules.append({"rule_id": f"T2203:{edition_id}:bc428mj-page86:{key}",
            "rule_kind": kind, "rule_text": text, "logic_status": "written_only",
            "extraction_method": "t2203-bc428mj-page86-v1", "source_page_index": 85,
            "input_field_ids": list(inputs), "output_field_ids": list(outputs),
            "constants": list(constants), "condition_text": condition,
            "evidence": {"fixed_constants": list(constants)}})

    if en:
        add("age-low-income", "enter $5,799 on line 58080 in the BC column in Part 3", [], link("58080"), ["$43,169", "$5,799"], "$43,169 or less", "eligibility_instruction")
        add("age-high-income", 'enter "0" on line 58080 in the BC column in Part 3', [], link("58080"), ["$81,829", "0"], "$81,829 or more", "eligibility_instruction")
        add("age-otherwise", "Otherwise, complete the calculation below.", [], [f("58080", "2"), f("58080", "7")], kind="eligibility_instruction")
        add("age-line2-source", "Amount from line 23600 of your return", [], [f("58080", "2")], kind="data_entry_instruction")
        add("age-line4-subtraction", 'Line 2 minus line 3 (if negative, enter "0")', [f("58080", "2")], [f("58080", "4")], ["$43,169", "0"])
        add("age-line6-rate", "Applicable rate", [], [f("58080", "6")], ["15%"], kind="constant_instruction")
        add("age-line6-product", "Line 4 multiplied by the percentage from line 5", [f("58080", "4")], [f("58080", "6")], ["15%"])
        add("age-line7-destination", 'Line 1 minus line 6 (if negative, enter "0") Enter this amount on line 58080 in the BC column in Part 3.', [f("58080", "6")], [f("58080", "7"), *link("58080")], ["$5,799", "0"], kind="transfer_instruction")
        spouse_source = "Your spouse's or common-law partner's net income from line 23600 of their return"
        spouse_dest = "Enter this amount on line 58120 in the BC column in Part 3. (maximum $11,073)"
        dep_source = "Your eligible dependant's net income from line 23600 of their return"
        dep_dest = "Enter this amount on line 58160 in the BC column in Part 3. (maximum $11,073)"
        caregiver = "Complete one column for each dependant. If you have more than three dependants, use a separate sheet of paper."
        caregiver_income = "Dependant's net income from line 23600 of their return"
        caregiver_difference = 'Line 1 minus line 2 (if negative, enter "0")'
        caregiver_claim = "Amount claimed for this dependant on line 58120 or line 58160 in the BC column in Part 3, if any"
        caregiver_result = 'Allowable amount for this dependant: line 3 minus line 4 (if negative, enter "0")'
        caregiver_total = "Add the amounts from line 5 of columns 1, 2, and 3 (and others, if any). Enter this amount on line 58175 in the BC column in Part 3."
    else:
        add("age-low-income", "inscrivez 5 799 $ à la ligne 58080 de la colonne BC de la partie 3", [], link("58080"), ["43 169 $", "5 799 $"], "43 169 $ ou moins", "eligibility_instruction")
        add("age-high-income", 'inscrivez « 0 » à la ligne 58080 de la colonne BC de la partie 3', [], link("58080"), ["81 829 $", "0"], "81 829 $ ou plus", "eligibility_instruction")
        add("age-otherwise", "Autrement, faites le calcul ci-dessous.", [], [f("58080", "2"), f("58080", "7")], kind="eligibility_instruction")
        add("age-line2-source", "Montant de la ligne 23600 de votre déclaration", [], [f("58080", "2")], kind="data_entry_instruction")
        add("age-line4-subtraction", 'Ligne 2 moins ligne 3 (si négatif, inscrivez « 0 »)', [f("58080", "2")], [f("58080", "4")], ["43 169 $", "0"])
        add("age-line6-rate", "Taux applicable", [], [f("58080", "6")], ["15 %"], kind="constant_instruction")
        add("age-line6-product", "Ligne 4 multipliée par le pourcentage de la ligne 5", [f("58080", "4")], [f("58080", "6")], ["15 %"])
        add("age-line7-destination", 'Ligne 1 moins ligne 6 (si négatif, inscrivez « 0 ») Inscrivez ce montant à la ligne 58080 de la colonne BC de la partie 3.', [f("58080", "6")], [f("58080", "7"), *link("58080")], ["5 799 $", "0"], kind="transfer_instruction")
        spouse_source = "Revenu net de votre époux ou conjoint de fait selon la ligne 23600 de sa déclaration"
        spouse_dest = "Inscrivez ce montant à la ligne 58120 de la colonne BC de la partie 3. (maximum 11 073 $)"
        dep_source = "Revenu net de votre personne à charge admissible selon la ligne 23600 de sa déclaration"
        dep_dest = "Inscrivez ce montant à la ligne 58160 de la colonne BC de la partie 3. (maximum 11 073 $)"
        caregiver = "Remplissez une colonne pour chaque personne à charge. Si vous avez plus de trois personnes à charge, utilisez une feuille séparée."
        caregiver_income = "Revenu net de la personne à charge selon la ligne 23600 de sa déclaration"
        caregiver_difference = 'Ligne 1 moins ligne 2 (si négatif, inscrivez « 0 »)'
        caregiver_claim = "Montant demandé pour cette personne à charge à la ligne 58120 ou la ligne 58160 de la colonne BC de la partie 3, si c'est le cas"
        caregiver_result = 'Montant admissible pour cette personne à charge : ligne 3 moins ligne 4 (si négatif, inscrivez « 0 »)'
        caregiver_total = "Additionnez les montants de la ligne 5 des colonnes 1, 2 et 3 (et des autres, s'il y en a). Inscrivez ce montant à la ligne 58175 de la colonne BC de la partie 3."
    for section, source_text, destination_text in (("58120", spouse_source, spouse_dest),
                                                    ("58160", dep_source, dep_dest)):
        label = "spouse" if section == "58120" else "eligible-dependant"
        add(f"{label}-line2-source", source_text, [], [f(section, "2")], kind="data_entry_instruction")
        add(f"{label}-line3-result", 'Line 1 minus line 2 (if negative, enter "0")' if en else
            'Ligne 1 moins ligne 2 (si négatif, inscrivez « 0 »)', [f(section, "2")], [f(section, "3")],
            ["$12,181", "0"] if en else ["12 181 $", "0"])
        add(f"{label}-destination", destination_text, [f(section, "3")], [*link(section)], ["$11,073" if en else "11 073 $"], kind="transfer_instruction")
    add("caregiver-eligibility", caregiver, [], [f("58175", "2", 0), f("58175", "6")], kind="eligibility_instruction")
    for occurrence in range(3):
        suffix = f"dependant-{occurrence+1}"
        add(f"{suffix}-income", caregiver_income, [], [f("58175", "2", occurrence)], kind="data_entry_instruction")
        add(f"{suffix}-net-income", caregiver_difference, [f("58175", "2", occurrence)], [f("58175", "3", occurrence)], ["$24,810" if en else "24 810 $", "0"])
        add(f"{suffix}-claimed-amount", caregiver_claim, [], [f("58175", "4", occurrence)], kind="data_entry_instruction")
        add(f"{suffix}-allowable-amount", caregiver_result, [f("58175", "3", occurrence), f("58175", "4", occurrence)], [f("58175", "5", occurrence)], ["0", "$5,659" if en else "5 659 $"])
    add("caregiver-total", caregiver_total, [f("58175", "5", i) for i in range(3)], [f("58175", "6"), *link("58175")], kind="transfer_instruction")
    return rules


def extract_t2203_bcs11mj_page85_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract BC(S11)MJ tuition/education inputs and results (PDF page 85)."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 BC(S11)MJ page-85 extraction requires en or fr")
    en = language == "en"
    from .pdf_geometry import read_pdf_geometry

    pages = read_pdf_geometry(pdf_bytes, page_indices=(84,))
    if not pages:
        raise ValueError("T2203 BC(S11)MJ page 85 is missing")
    page = pages[0]
    text = " ".join(page.text.split())
    heading = ("British Columbia Tuition and Education Amounts" if en else
               "Frais de scolarité et montant relatif aux études de la Colombie-Britannique")
    threshold = "$49,279 or less" if en else "49 279 $"
    source_tokens = set(re.findall(r"[^\W_]+", text.casefold()))
    required_phrases = (heading, threshold, "BC(S11)MJ")
    if any(not set(re.findall(r"[^\W_]+", phrase.casefold())) <= source_tokens
           for phrase in required_phrases):
        raise ValueError("T2203 BC(S11)MJ page-85 source text mismatch")

    # French copy wraps more heavily, moving lines 1–3 by 12 points,
    # line 4 by 24, lines 5–6 by 36, and lines 7–14 by 45.
    row_shift = 0 if en else 45
    upper_shift = 0 if en else 12
    mid_shift = 0 if en else 36
    line4_shift = 0 if en else 24
    specs = [
        ("1", 0, 501.3, 234+upper_shift, 570.5, 246+upper_shift, 552, 576, 237+upper_shift, "bc-s11mj"),
        ("2", 0, 501.3, 246+upper_shift, 570.5, 258+upper_shift, 552, 576, 249+upper_shift, "bc-s11mj"),
        ("3", 0, 501.3, 258+upper_shift, 570.5, 270+upper_shift, 552, 576, 261+upper_shift, "bc-s11mj"),
        ("4", 1, 230.8 if en else 221.8, 309+line4_shift, 312.3 if en else 303.3, 321+line4_shift, 294 if en else 285, 477, 312+line4_shift, "bc-s11mj-taxable-income-source"),
        ("4", 0, 389.8, 309+line4_shift, 471.3, 321+line4_shift, 453, 477, 312+line4_shift, "bc-s11mj"),
        ("5", 0, 402.8, 321+mid_shift, 471.3, 333+mid_shift, 453, 477, 324+mid_shift, "bc-s11mj"),
        ("6", 0, 402.8, 333+mid_shift, 471.3, 345+mid_shift, 453, 477, 336+mid_shift, "bc-s11mj"),
        ("7", 0, 402.8, 357+row_shift, 471.3, 369+row_shift, 453, 576, 360+row_shift, "bc-s11mj"),
        ("8", 0, 402.8, 369+row_shift, 471.3, 381+row_shift, 453, 477, 372+row_shift, "bc-s11mj"),
        # Line 9 shares the full 24-point row with its printed plus sign;
        # the writable amount region is the separate right-hand column.
        ("9", 0, 501.3, 381+row_shift, 570.5, 404.3+row_shift, 552, 576, 396+row_shift, "bc-s11mj"),
        ("10", 0, 501.3, 405+row_shift, 570.5, 428+row_shift, 552, 576, 420+row_shift, "bc-s11mj"),
        ("11", 0, 501.3, 471+row_shift, 570.5, 483+row_shift, 552, 576, 474+row_shift, "bc-s11mj"),
        ("12", 0, 501.3, 483+row_shift, 570.5, 495+row_shift, 552, 576, 486+row_shift, "bc-s11mj"),
        ("13", 0, 501.3, 495+row_shift, 570.5, 519+row_shift, 552, 576, 510+row_shift, "bc-s11mj"),
        ("14", 0, 501.3, 519+row_shift, 570.5, 552+row_shift, 552, 576, 543+row_shift, "bc-s11mj"),
    ]
    labels = ({
        "1": "Unused federal tuition, education, and textbook amounts from the 2024 notice of assessment or reassessment",
        "2": "Amount from line 8 of federal Schedule 11",
        "3": "Total available tuition and education amounts; line 1 plus line 2",
        "4": "Student taxable income; direct line 26000 amount or BC428MJ high-income calculation",
        "5": "Subtotal (S11)MJ from the BC column in Part 3 of Form T2203",
        "6": 'Line 4 minus line 5 (if negative, enter "0")',
        "7": "Unused tuition and education amounts claimed for 2025; lesser of line 1 or line 6",
        "8": "Line 6 minus line 7",
        "9": "2025 tuition amount; lesser of line 2 or line 8",
        "10": "British Columbia tuition and education amounts claimed by the student for 2025; line 7 plus line 9",
        "11": "Amount from line 2 above, maximum $5,000",
        "12": "Amount from line 9 above",
        "13": 'Unused provincial tuition amount available to transfer; line 11 minus line 12 (if negative, enter "0")',
        "14": "British Columbia tuition amount transferred from the student",
    } if en else {
        "1": "Montant fédéral inutilisé des frais de scolarité, d'études et de manuels selon l'avis de cotisation de 2024",
        "2": "Montant de la ligne 8 de l'annexe 11 fédérale",
        "3": "Total disponible des frais de scolarité et du montant relatif aux études; ligne 1 plus ligne 2",
        "4": "Revenu imposable de l'étudiant; montant direct de la ligne 26000 ou calcul pour revenu élevé BC428MJ",
        "5": "Total partiel (S11)MJ de la colonne BC de la partie 3 du formulaire T2203",
        "6": 'Ligne 4 moins ligne 5 (si négatif, inscrivez « 0 »)',
        "7": "Montants inutilisés des frais de scolarité et du montant relatif aux études demandés pour 2025; montant le moins élevé entre les lignes 1 et 6",
        "8": "Ligne 6 moins ligne 7",
        "9": "Frais de scolarité de 2025; montant le moins élevé entre les lignes 2 et 8",
        "10": "Frais de scolarité et montant relatif aux études de la Colombie-Britannique demandés par l'étudiant pour 2025; ligne 7 plus ligne 9",
        "11": "Montant de la ligne 2 ci-dessus, maximum 5 000 $",
        "12": "Montant de la ligne 9 ci-dessus",
        "13": 'Frais de scolarité provinciaux inutilisés disponibles à transférer; ligne 11 moins ligne 12 (si négatif, inscrivez « 0 »)',
        "14": "Frais de scolarité de la Colombie-Britannique transférés par l'étudiant",
    })
    words = [(word.bbox.left, word.bbox.top, word.bbox.right,
              word.bbox.bottom, word.text) for word in page.of_kind("word")]
    _, verticals = page.axis_aligned_segments(tolerance=.2)
    out: list[dict[str, Any]] = []
    marker_cache: dict[tuple[str, float, float], list[float]] = {}
    for line, occurrence, x0, y0, x1, y1, divider, mx, my, section in specs:
        key = (line, mx, my)
        matches = [tuple(map(float, word[:4])) for word in words
                   if word[4] == line and abs(float(word[0])-mx) < 2
                   and abs(float(word[1])-my) < 2]
        if len(matches) != 1:
            raise ValueError(f"T2203 BC(S11)MJ page-85 line {line} marker is not unique")
        if not any(abs(x-divider) < .6 and top <= y0+.6 and bottom >= y1-.6
                   for x, top, bottom in verticals):
            raise ValueError(f"T2203 BC(S11)MJ page-85 cents divider missing at line {line}/{occurrence}")
        marker = marker_cache.setdefault(key, list(matches[0]))
        out.append({
            "field_id": f"T2203:{edition_id}:bc-s11mj-page85:{section}:{line}:{occurrence}:decimal",
            "identifier_kind": "worksheet_step", "printed_identifier": line,
            "section_id": section, "occurrence": occurrence, "value_type": "decimal",
            "description": labels[line] + ("; high-income calculation numerator." if en and occurrence else
                                           "; numérateur du calcul pour revenu élevé." if occurrence else "."),
            "page_index": 84, "bbox": [x0+.3, y0+.3, x1-.3, y1-.3],
            "label_bbox": marker, "coordinate_space": page.coordinate_space,
            "decimal_divider_x": divider, "extraction_method": "t2203-bcs11mj-page85-v1",
            "status": "geometry_candidate_review_required",
            "evidence": {"localized_heading": heading, "printed_line_or_step": line,
                "printed_identifier_bbox": marker, "cell_bounds": [x0,y0,x1,y1],
                "decimal_divider_x": divider, "printed_operators_excluded": True,
                "localized_row_offset": row_shift if line not in {"1","2","3","4","5","6"} else
                    (upper_shift if line in {"1","2","3"} else line4_shift if line=="4" else mid_shift),
                "duplicate_line_occurrence": occurrence > 0},
        })
    if len(out) != 15 or len({field["field_id"] for field in out}) != 15:
        raise ValueError(f"T2203 BC(S11)MJ page-85 expected 15 unique cells, found {len(out)}")
    return out


def extract_t2203_bcs11mj_page85_rules(
    edition_id: str, language: str, candidates: Sequence[Mapping[str, Any]],
    related_candidates: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve BC(S11)MJ eligibility, tuition, and transfer instructions as written rules."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 BC(S11)MJ page-85 rules require en or fr")
    en = language == "en"
    fields = [field for field in candidates if field["page_index"] == 84]
    by = {(str(field["printed_identifier"]), int(field["occurrence"])): str(field["field_id"])
          for field in fields}
    related = {str(field.get("field_id")) for field in related_candidates}
    def f(line: str, occurrence: int = 0) -> str:
        return by[(line, occurrence)]
    def link(field_id: str) -> list[str]:
        return [field_id] if field_id in related else []
    bc_line8_or15 = [str(field["field_id"]) for field in related_candidates
                     if field.get("extraction_method") == "t2203-bc428mj-page82-v1"
                     and str(field.get("printed_identifier")) in {"8", "15"}]
    bc_s11_subtotal = f"T2203:{edition_id}:worksheet_result:subtotal_s11mj.6:0:decimal"
    bc58560 = f"T2203:{edition_id}:line_column:58560.6:0:decimal"
    bc58600 = f"T2203:{edition_id}:line_column:58600.6:0:decimal"
    bc_s2_line4 = f"T2203:{edition_id}:bc-s2mj-page84:bc-s2mj-spouse-transfer:4:0:decimal"
    rules: list[dict[str, Any]] = []
    def add(key: str, text: str, inputs: Sequence[str] = (), outputs: Sequence[str] = (),
            constants: Sequence[str] = (), condition: str | None = None,
            kind: str = "calculation_instruction") -> None:
        rules.append({"rule_id": f"T2203:{edition_id}:bc-s11mj-page85:{key}",
            "rule_kind": kind, "rule_text": text, "logic_status": "written_only",
            "extraction_method": "t2203-bcs11mj-page85-v1", "source_page_index": 84,
            "input_field_ids": list(inputs), "output_field_ids": list(outputs),
            "constants": list(constants), "condition_text": condition})
    if en:
        add("resident-student-schedule", "If you were a student who was a resident of British Columbia at the end of the year, complete Schedule BC(S11), British Columbia Tuition and Education Amounts, instead of this schedule. If you have income allocated to other provinces or territories, complete Schedule (S11)MJ for those provinces or territories.", [], [f("1"), f("2"), f("10")], condition="If you were a student who was a resident of British Columbia at the end of the year", kind="eligibility_instruction")
        add("tuition-documentation", "Use your Tuition and Enrolment Certificate (T2202, TL11A, or TL11C) or any other official tuition tax receipts to complete this schedule.", [], [f("1"), f("4"), f("14")], kind="data_entry_instruction")
        add("nonresident-student-schedule", "If you were a student who was not a resident of British Columbia at the end of the year but you have income allocated to British Columbia in Part 1 of your Form T2203, complete this schedule to calculate your British Columbia tuition and education amounts.", [], [f("1"), f("2"), f("10")], condition="If you were a student who was not a resident of British Columbia at the end of the year", kind="eligibility_instruction")
        add("designated-individual-schedule", "If you are the designated individual of a student who was not a resident of British Columbia at the end of the year, use this schedule to calculate the amount you can claim as a transfer. Complete this schedule for each student as if they were a resident of British Columbia at the end of the year.", [], [f("11"), f("12"), f("13"), f("14")], condition="If you are the designated individual of a student who was not a resident of British Columbia at the end of the year", kind="eligibility_instruction")
        add("paper-return", "Attach a copy of this schedule to your paper return.", [], [], kind="filing_instruction")
        add("line1-carryforward", "Enter your unused federal tuition, education, and textbook amounts from your 2024 notice of assessment or reassessment.", [], [f("1")], ["2024"], kind="data_entry_instruction")
        add("line2-federal-schedule", "Enter the amount from line 8 of your federal Schedule 11.", [], [f("2")], kind="data_entry_instruction")
        add("line3-sum", "Line 1 plus line 2", [f("1"), f("2")], [f("3")], kind="aggregation_instruction")
        add("line4-direct", "As the student, enter the amount from line 26000 of your return on line 4 if it is $49,279 or less.", [], [f("4")], ["$49,279"], "if it is $49,279 or less", "data_entry_instruction")
        add("line4-high-income-numerator", "Amount from line 8 or 15 (whichever applies) of Form BC428MJ in Part 4 of your Form T2203", bc_line8_or15, [f("4", 1)], condition="If it is more than $49,279", kind="data_entry_instruction")
        add("line4-high-income-result", "Amount from line 8 or 15 (whichever applies) of Form BC428MJ in Part 4 of your Form T2203 ÷ 5.06% =", [f("4", 1)], [f("4")], ["5.06%"], "If it is more than $49,279")
        add("line5-part3-source", "Enter the amount from Subtotal (S11)MJ of the BC column in Part 3 of Form T2203.", link(bc_s11_subtotal), [f("5")], kind="data_entry_instruction")
        add("line6-floor", 'Line 4 minus line 5 (if negative, enter "0")', [f("4"), f("5")], [f("6")], ["0"])
        add("line7-lesser", "Enter whichever is less: amount from line 1 or line 6.", [f("1"), f("6")], [f("7")], kind="lesser_of_instruction")
        add("line8-subtraction", "Line 6 minus line 7", [f("6"), f("7")], [f("8")])
        add("line9-lesser", "Enter whichever is less: amount from line 2 or line 8.", [f("2"), f("8")], [f("9")], kind="lesser_of_instruction")
        add("line10-sum", "Line 7 plus line 9", [f("7"), f("9")], [f("10")], kind="aggregation_instruction")
        add("line10-student-transfer", "If you are the student, enter the amount from line 10 on line 58560 in the BC column in Part 3 of your Form T2203.", [f("10")], link(bc58560), condition="If you are the student", kind="transfer_instruction")
        add("line10-designated-branch", "If you are the designated individual, complete the following section to claim the student's unused provincial tuition amount available to transfer.", [f("10")], [f("11"), f("12"), f("13"), f("14")], condition="If you are the designated individual", kind="eligibility_instruction")
        add("line11-source-cap", "Amount from line 2 above (maximum $5,000)", [f("2")], [f("11")], ["$5,000"])
        add("line12-source", "Amount from line 9 above", [f("9")], [f("12")], kind="data_entry_instruction")
        add("line13-floor", 'Line 11 minus line 12 (if negative, enter "0")', [f("11"), f("12")], [f("13")], ["0"])
        add("line14-student-transfer-input", "Enter the provincial amount the student is transferring to a designated individual as shown on their Tuition and Enrolment Certificate (cannot be more than the amount at line 13).", [f("13")], [f("14")], condition="cannot be more than the amount at line 13", kind="data_entry_instruction")
        add("line14-transfer-destinations", "Enter the amount from line 14 on line 58600 in the BC column in Part 3 of your Form T2203 or on line 4 of your Schedule BC(S2)MJ.", [f("14")], [*link(bc58600), *link(bc_s2_line4)], kind="transfer_instruction")
    else:
        add("resident-student-schedule", "Si vous étiez un étudiant qui était résident de la Colombie-Britannique à la fin de l'année, remplissez l'annexe BC(S11), Frais de scolarité et montant relatif aux études de la Colombie-Britannique, au lieu de cette annexe. Si vous avez un revenu alloué à d'autres provinces ou territoires, remplissez l'annexe (S11)MJ pour ces provinces ou territoires.", [], [f("1"), f("2"), f("10")], condition="Si vous étiez un étudiant qui était résident de la Colombie-Britannique à la fin de l'année", kind="eligibility_instruction")
        add("tuition-documentation", "Utilisez votre certificat pour frais de scolarité et d'inscription (T2202, TL11A ou TL11C) ou tout autre reçu officiel pour frais de scolarité pour remplir cette annexe.", [], [f("1"), f("4"), f("14")], kind="data_entry_instruction")
        add("nonresident-student-schedule", "Si vous étiez un étudiant qui n'était pas résident de la Colombie-Britannique à la fin de l'année, mais que vous avez un revenu alloué à la Colombie-Britannique dans la partie 1 de votre formulaire T2203, remplissez cette annexe pour calculer vos frais de scolarité et montant relatif aux études de la Colombie-Britannique.", [], [f("1"), f("2"), f("10")], condition="Si vous étiez un étudiant qui n'était pas résident de la Colombie-Britannique à la fin de l'année", kind="eligibility_instruction")
        add("designated-individual-schedule", "Si vous êtes la personne désignée par un étudiant qui n'était pas résident de la Colombie-Britannique à la fin de l'année, utilisez cette annexe pour calculer le montant que vous pouvez demander pour le transfert. Remplissez cette annexe pour chaque étudiant comme s'il était résident de la Colombie-Britannique à la fin de l'année.", [], [f("11"), f("12"), f("13"), f("14")], condition="Si vous êtes la personne désignée par un étudiant qui n'était pas résident de la Colombie-Britannique à la fin de l'année", kind="eligibility_instruction")
        add("paper-return", "Joignez une copie de cette annexe à votre déclaration papier.", [], [], kind="filing_instruction")
        add("line1-carryforward", "Inscrivez votre montant fédéral inutilisé des frais de scolarité, du montant relatif aux études et du montant pour manuels selon votre avis de cotisation ou de nouvelle cotisation de 2024.", [], [f("1")], ["2024"], kind="data_entry_instruction")
        add("line2-federal-schedule", "Inscrivez le montant de la ligne 8 de votre annexe 11 fédérale.", [], [f("2")], kind="data_entry_instruction")
        add("line3-sum", "Ligne 1 plus ligne 2", [f("1"), f("2")], [f("3")], kind="aggregation_instruction")
        add("line4-direct", "En tant qu'étudiant, inscrivez le montant de la ligne 26000 de votre déclaration à la ligne 4 s'il est de 49 279 $ ou moins.", [], [f("4")], ["49 279 $"], "s'il est de 49 279 $ ou moins", "data_entry_instruction")
        add("line4-high-income-numerator", "Montant de la ligne 8 ou 15 (selon le cas) du formulaire BC428MJ de la partie 4 de votre formulaire T2203", bc_line8_or15, [f("4", 1)], condition="S'il est plus de 49 279 $", kind="data_entry_instruction")
        add("line4-high-income-result", "Montant de la ligne 8 ou 15 (selon le cas) du formulaire BC428MJ de la partie 4 de votre formulaire T2203 ÷ 5,06 % =", [f("4", 1)], [f("4")], ["5,06 %"], "S'il est plus de 49 279 $")
        add("line5-part3-source", "Inscrivez le montant du total partiel (S11)MJ de la colonne BC de la partie 3 du formulaire T2203.", link(bc_s11_subtotal), [f("5")], kind="data_entry_instruction")
        add("line6-floor", "Ligne 4 moins ligne 5 (si négatif, inscrivez « 0 »)", [f("4"), f("5")], [f("6")], ["0"])
        add("line7-lesser", "Inscrivez le montant le moins élevé : ligne 1 ou ligne 6.", [f("1"), f("6")], [f("7")], kind="lesser_of_instruction")
        add("line8-subtraction", "Ligne 6 moins ligne 7", [f("6"), f("7")], [f("8")])
        add("line9-lesser", "Inscrivez le montant le moins élevé : ligne 2 ou ligne 8.", [f("2"), f("8")], [f("9")], kind="lesser_of_instruction")
        add("line10-sum", "Ligne 7 plus ligne 9", [f("7"), f("9")], [f("10")], kind="aggregation_instruction")
        add("line10-student-transfer", "Si vous êtes l'étudiant, inscrivez le montant de la ligne 10 à la ligne 58560 de la colonne BC de la partie 3 de votre formulaire T2203.", [f("10")], link(bc58560), condition="Si vous êtes l'étudiant", kind="transfer_instruction")
        add("line10-designated-branch", "Si vous êtes la personne désignée, remplissez la section suivante pour demander les frais de scolarité provinciaux inutilisés disponibles que l'étudiant peut transférer.", [f("10")], [f("11"), f("12"), f("13"), f("14")], condition="Si vous êtes la personne désignée", kind="eligibility_instruction")
        add("line11-source-cap", "Montant de la ligne 2 ci-dessus (maximum 5 000 $)", [f("2")], [f("11")], ["5 000 $"])
        add("line12-source", "Montant de la ligne 9 ci-dessus", [f("9")], [f("12")], kind="data_entry_instruction")
        add("line13-floor", "Ligne 11 moins ligne 12 (si négatif, inscrivez « 0 »)", [f("11"), f("12")], [f("13")], ["0"])
        add("line14-student-transfer-input", "Inscrivez le montant provincial que l'étudiant transfère à une personne désignée comme indiqué sur leur certificat pour frais de scolarité et d'inscription (ne peut pas dépasser le montant de la ligne 13).", [f("13")], [f("14")], condition="ne peut pas dépasser le montant de la ligne 13", kind="data_entry_instruction")
        add("line14-transfer-destinations", "Inscrivez le montant de la ligne 14 à la ligne 58600 de la colonne BC de la partie 3 de votre formulaire T2203 ou à la ligne 4 de votre annexe BC(S2)MJ.", [f("14")], [*link(bc58600), *link(bc_s2_line4)], kind="transfer_instruction")
    return rules


def extract_t2203_ab428mj_page81_supplemental_rules(
    edition_id: str, language: str, candidates: Sequence[Mapping[str,Any]],
    related_candidates: Sequence[Mapping[str,Any]],
) -> list[dict[str,Any]]:
    """Preserve line-61545 supplemental-credit sources and calculations as written rules."""
    if language not in {"en","fr"}: raise ValueError("T2203 page-81 rules require en or fr")
    en=language=="en"
    by={(str(c["printed_identifier"]),int(c["occurrence"])):str(c["field_id"]) for c in candidates}
    related={str(c.get("field_id")) for c in related_candidates}
    def f(line,occ=0): return by[(str(line),occ)]
    def part3(line): return f"T2203:{edition_id}:line_column:{line}.5:0:decimal"
    # Map worksheet-produced sources and provincial Part 3 source rows where available.
    source_specs={
        1:("58040",None),2:("58080",("58080","7")),3:("58120",("58120","3")),
        4:("58160",("58160","3")),5:("58200",("58200","6")),6:("58240",None),
        7:("58280",None),8:("58300",None),9:("58305",None),10:("58330",None),
        11:("58360",None),12:("58400",("58400","6")),13:("58440",("58440","7")),
        14:("58480",("58480","12")),15:("58520",None),16:("58640",None),
        17:("ME" if en else "FM",("ME" if en else "FM","3")),18:("58729",("58729","4")),
    }
    rules=[]
    def add(key,text,inputs=(),outputs=(),constants=(),condition=None,kind="calculation_instruction"):
        rules.append({"rule_id":f"T2203:{edition_id}:ab428mj-page81:{key}","rule_kind":kind,
          "rule_text":text,"logic_status":"written_only","extraction_method":"t2203-ab428mj-page81-v1",
          "source_page_index":80,"input_field_ids":list(inputs),"output_field_ids":list(outputs),
          "condition_text":condition,"constants":list(constants)})
    for line,(printed,worksheet_source) in source_specs.items():
        source=(f"Amount from line {printed}" if en else f"Montant de la ligne {printed}")
        if line in (1,6,7,8,9,10,11,15,16):
            source+= (" in the AB column in Part 3 of your Form T2203" if en else
                      " de la colonne AB de la partie 3 de votre formulaire T2203")
        elif worksheet_source:
            wsline,step=worksheet_source
            source+=(f" (use line {step} of the calculation for line {wsline} on this worksheet)" if en else
                     f" (utilisez la ligne {step} du calcul pour la ligne {wsline} de cette feuille de travail)")
        source_id=None
        if worksheet_source:
            wsline,step=worksheet_source
            section=("ab428mj-page78" if wsline in {"58080","58120","58160","58200"} else
                     "ab428mj-page79" if wsline in {"58400","58440","58480","ME","FM"} else
                     "ab428mj-page80" if wsline=="58729" else None)
            if section:
                source_id=f"T2203:{edition_id}:{section}:{wsline}:{step}:0:decimal"
        else:
            source_id=part3(printed)
        add(f"line{line}-source",source,([source_id] if source_id in related else []),
            (f(line),),kind="data_entry_instruction")
    add("line19-sum", "Add lines 1 to 18." if en else "Additionnez les lignes 1 à 18.",
        [f(i) for i in range(1,19)],[f(19)],kind="aggregation_instruction")
    percentage_source=f"T2203:{edition_id}:ab428mj:part4:line:26:0:percentage"
    pct_source=[percentage_source] if percentage_source in related else []
    add("line20-percentage-source", "Percentage of income allocated to AB in Part 1 of your Form T2203" if en else
        "Pourcentage du revenu alloué à AB dans la partie 1 de votre formulaire T2203",pct_source,[f(20)],kind="data_entry_instruction")
    add("line21-allocation", "Line 19 multiplied by the percentage from line 20" if en else
        "Ligne 19 multipliée par le pourcentage de la ligne 20",[f(19),f(20)],[f(21)])
    residency=("If you were a resident of Alberta, continue the calculation below. If you were not a resident of Alberta, enter \"0\" on line 28 and continue at line 29." if en else
        "Si vous étiez un résident de l'Alberta, continuez le calcul ci-dessous. Si vous n'étiez pas résident de l'Alberta, inscrivez \"0\" à la ligne 28 et continuez à la ligne 29.")
    add("residency-condition",residency,outputs=[f(28),f(29)],constants=["Alberta resident" if en else "résident de l'Alberta","0"],kind="eligibility_instruction")
    for line in (22,23):
        code="58330" if line==22 else "58360"
        source=f"Amount from line {code} in the AB column in Part 3 of your Form T2203" if en else f"Montant de la ligne {code} de la colonne AB de la partie 3 de votre formulaire T2203"
        add(f"line{line}-source",source,(),[f(line)],kind="data_entry_instruction")
    add("line24-sum","Line 22 plus line 23" if en else "Ligne 22 plus ligne 23",[f(22),f(23)],[f(24)],kind="aggregation_instruction")
    add("line25-constant","Percentage of income not allocated to AB: 100%" if en else "Pourcentage du revenu non alloué à AB : 100 %",
        constants=["100%" if en else "100 %"],kind="constant_instruction")
    add("line26-copy","Percentage from line 20" if en else "Pourcentage de la ligne 20",pct_source,[f(26)])
    add("line27-difference-and-copy","Line 25 minus line 26" if en else "Ligne 25 moins ligne 26",
        [f(26)],[f(27),f(27,1)],constants=["100%" if en else "100 %"])
    add("line28-allocation","Line 24 multiplied by the percentage from line 27" if en else
        "Ligne 24 multipliée par le pourcentage de la ligne 27",[f(24),f(27,1)],[f(28)])
    add("line29-sum","Line 21 plus line 28" if en else "Ligne 21 plus ligne 28",[f(21),f(28)],[f(29)],kind="aggregation_instruction")
    add("line31-credit-rate","Line 29 multiplied by the percentage from line 30" if en else
        "Ligne 29 multipliée par le pourcentage de la ligne 30",[f(29)],[f(31)],constants=["8%" if en else "8 %"])
    add("line33-zero-floor","Line 31 minus line 32 (if negative, enter \"0\")" if en else
        "Ligne 31 moins ligne 32 (si négatif, inscrivez « 0 »)",[f(31)],[f(33)],constants=["$4,800" if en else "4 800 $","0"])
    destination=f"T2203:{edition_id}:ab428mj:part4:line:42:0:decimal"
    add("line35-credit-and-transfer","Line 33 multiplied by the percentage from line 34 Enter this amount on line 61545 of your Form AB428MJ in Part 4" if en else
        "Ligne 33 multipliée par le pourcentage de la ligne 34 Inscrivez ce montant à la ligne 61545 de la partie 4 de votre formulaire AB428MJ",
        [f(33)],[f(35),destination],constants=["25%" if en else "25 %"],kind="transfer_instruction")
    return rules


def extract_t2203_mb428mj_adjustment_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract the remaining Manitoba Part 4 amount and percentage cells on page 56."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 MB428MJ adjustments require an official language")
    en = language == "en"
    from .pdf_geometry import read_pdf_geometry

    pages = read_pdf_geometry(pdf_bytes, page_indices=(55,))
    if not pages:
        raise ValueError("T2203 MB428MJ page 56 is missing")
    page = pages[0]
    text = " ".join(page.text.split())
    words = [(word.bbox.left, word.bbox.top, word.bbox.right,
              word.bbox.bottom, word.text) for word in page.of_kind("word")]
    required = (
        ("Manitoba unallocated tax on split income" if en else
         "Impôt non-attribué du Manitoba sur le revenu fractionné"),
        ("Manitoba non-refundable tax credits" if en else
         "Crédits d'impôt non remboursables du Manitoba"),
        ("Adjustments for residents of Manitoba" if en else
         "Rajustements pour les résidents du Manitoba"),
    )
    source_tokens = set(re.findall(r"[^\W_]+", text.casefold()))
    if any(not set(re.findall(r"[^\W_]+", fragment.casefold())) <= source_tokens
           for fragment in required):
        raise ValueError("T2203 MB428MJ adjustment source text is not verified")

    # English and French retain the same horizontal cell layout; the French
    # page shifts these rows down by six points. Rectangles are measured
    # from the printed vector rules and exclude operator gutters.
    dy = 6.0 if language == "fr" else 0.0
    cells = [
        ("10", 0, "decimal", 500.8, 282, 570.5, 294, 552, "line"),
        ("11", 0, "decimal", 500.8, 294, 570.5, 306, 552, "line"),
        ("12", 0, "decimal", 380.8, 318, 462.5, 330, 444, "line"),
        ("13", 0, "decimal", 392.8, 342, 462.5, 354, 444, "line"),
        ("14", 0, "decimal", 221.8, 366, 303.5, 378, 285, "source"),
        ("14", 0, "decimal", 392.8, 366, 462.5, 378, 444, "line"),
        ("15", 0, "decimal", 392.8, 378, 462.5, 390, 444, "line"),
        ("16", 0, "decimal", 500.8, 390, 570.5, 402, 552, "line"),
        ("17", 0, "decimal", 329.8, 414, 411.5, 426, 393, "source"),
        ("17", 0, "decimal", 500.8, 414, 570.5, 426, 552, "line"),
        ("18", 0, "decimal", 500.8, 426, 570.5, 438, 552, "line"),
        ("19", 0, "percentage", 500.8, 438, 552.3, 450, None, "line"),
        ("20", 0, "decimal", 500.8, 450, 570.5, 462, 552, "line"),
        ("21", 0, "decimal", 215.8, 528, 297.5, 540, 279, "source"),
        ("21", 0, "decimal", 392.8, 528, 462.5, 540, 444, "calculated"),
        ("22", 0, "decimal", 392.8, 540, 462.5, 552, 444, "line"),
        ("23", 0, "decimal", 392.8, 552, 462.5, 564, 444, "line"),
        ("25", 0, "percentage", 130.8, 576, 246.3, 588, None, "line"),
        ("26", 0, "percentage", 284.8, 588, 342.3, 600, None, "line"),
        ("27", 0, "decimal", 392.8, 600, 462.5, 612, 444, "line"),
        ("28", 0, "decimal", 500.8, 612, 570.5, 624, 552, "line"),
    ]
    label_text = {
        "10": "Manitoba unallocated tax on split income (complete Form T1206)" if en else
              "Impôt du Manitoba sur le revenu fractionné attribué (remplissez le formulaire T1206)",
        "11": "Line 9 plus line 10" if en else "Ligne 9 plus ligne 10",
        "12": "Manitoba non-refundable tax credits from line D in the MB column in Part 3 of your Form T2203" if en else
              "Crédits d'impôt non remboursables du Manitoba selon la ligne D de la colonne MB de la partie 3 de votre formulaire T2203",
        "13": "Manitoba dividend tax credit" if en else "Crédit d'impôt du Manitoba pour dividendes",
        "14": "Manitoba minimum tax carryover: Amount from line 40427 of your return" if en else
              "Report d'impôt minimum du Manitoba : montant de la ligne 40427 de votre déclaration",
        "15": "Add lines 12 to 14" if en else "Additionnez les lignes 12 à 14",
        "16": "Line 11 minus line 15 (if negative, enter 0)" if en else
              "Ligne 11 moins ligne 15 (si négatif, inscrivez 0)",
        "17": "Manitoba additional tax for minimum tax purposes: Form T691: line 1 minus line 2 of Part 7" if en else
              "Impôt additionnel du Manitoba relatif à l'impôt minimum : formulaire T691 : ligne 1 moins ligne 2 de la partie 7",
        "18": "Line 16 plus line 17" if en else "Ligne 16 plus ligne 17",
        "19": "Percentage of income allocated to MB in Part 1 of your Form T2203" if en else
              "Pourcentage du revenu alloué à MB de la partie 1 de votre formulaire T2203",
        "20": "Line 18 multiplied by the percentage from line 19" if en else
              "Ligne 18 multipliée par le pourcentage de la ligne 19",
        "21": "Total of amounts from lines 58315, 58316, 58325, 58326, 58330, and 58360 in the MB column in Part 3 of your Form T2203" if en else
              "Total des montants selon les lignes 58315, 58316, 58325, 58326, 58330 et 58360 de la colonne MB de la partie 3 de votre formulaire T2203",
        "22": "Manitoba dividend tax credit from line 13 above" if en else
              "Crédit d'impôt du Manitoba pour dividendes selon la ligne 13 ci-dessus",
        "23": "Line 21 plus line 22" if en else "Ligne 21 plus ligne 22",
        "25": "Percentage from line 19" if en else "Pourcentage de la ligne 19",
        "26": "Line 24 minus line 25" if en else "Ligne 24 moins ligne 25",
        "27": "Line 23 multiplied by the percentage from line 26" if en else
              "Ligne 23 multipliée par le pourcentage de la ligne 26",
        "28": "Adjusted Manitoba income tax: line 20 minus line 27 (if negative, enter 0)" if en else
              "Impôt sur le revenu du Manitoba rajusté : ligne 20 moins ligne 27 (si négatif, inscrivez 0)",
    }
    out = []
    for number, occurrence, value_type, x0, top, x1, bottom, divider, role in cells:
        row_dy = 24.0 if language == "fr" and int(number) >= 21 else dy
        top += row_dy
        bottom += row_dy
        if language == "fr" and role == "source" and number in {"14", "17"}:
            x0 -= 6.0
            x1 -= 6.0
            if divider is not None:
                divider -= 6.0
        if language == "fr" and number == "25":
            x0 += 12.0
        anchor_x = (360.0 if number == "25" else
                    468.0 if number in {"12", "13", "14", "21", "22", "23", "26"} else 576.0)
        anchors = [w for w in words if w[4] == number and abs(w[0] - anchor_x) < 1.5
                   and top - 3 <= (w[1] + w[3]) / 2 <= bottom + 3]
        if len(anchors) != 1:
            raise ValueError(f"T2203 MB428MJ line {number} anchor is not unique")
        # Check the printed lower border for every field and the cents/%
        # divider where CRA prints one.
        horizontal, vertical = page.axis_aligned_segments()
        has_bottom = any(abs(y - bottom) < .3 and left <= x0 + .5 and right >= x1 - .5
                         for y, left, right in horizontal)
        if not has_bottom:
            # Multiple vector fragments can form a single lower border.
            segments = sorted((left, right) for y, left, right in horizontal
                              if abs(y - bottom) < .3)
            covered = x0
            for left, right in segments:
                if right < covered - .4 or left > covered + .8:
                    continue
                covered = max(covered, right)
            has_bottom = covered >= x1 - .6
        if not has_bottom:
            raise ValueError(f"T2203 MB428MJ line {number} bottom rule is missing")
        if divider is not None and not any(abs(x - divider) < .4
                                          and y0 <= top + .3 and y1 >= bottom - .3
                                          for x, y0, y1 in vertical):
            raise ValueError(f"T2203 MB428MJ line {number} value divider is missing")
        field_id = f"T2203:{edition_id}:mb428mj:adjustment:line:{number}:{role}:{occurrence}:{value_type}"
        out.append({
            "field_id": field_id, "identifier_kind": "worksheet_step" if role in {"source", "calculated"} else "line",
            "printed_identifier": number, "section_id": "MB428MJ-adjustments",
            "occurrence": occurrence, "value_type": value_type,
            "description": f"MB428MJ line {number}: {label_text[number]}.",
            "page_index": 55, "bbox": [x0 + .5, top + .5, x1 - .5, bottom - .5],
            "label_bbox": list(map(float, anchors[0][:4])),
            "coordinate_space": page.coordinate_space,
            "extraction_method": "t2203-mb428mj-adjustments-page56-v1",
            "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
            "evidence": {"form_section": "MB428MJ Part 4", "printed_line": number,
                "localized_source_text": label_text[number], "cell_rule_y": bottom,
                "cell_x": [x0, x1], "decimal_divider_x": divider,
                "worksheet_role": role, "localized_heading": required[2]},
        })
    if len(out) != 21:
        raise ValueError("T2203 MB428MJ adjustment extraction did not produce all 21 cells")
    return out


def extract_t2203_mb428mj_adjustment_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
    related_candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve Manitoba lines 10–28 sources and arithmetic as written-only rules."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 MB428MJ adjustment rules require an official language")
    en = language == "en"
    by = {(c["printed_identifier"], c["evidence"]["worksheet_role"], c["occurrence"]): c["field_id"]
          for c in candidates}
    def field(line, role="line", occurrence=0): return by[(line, role, occurrence)]
    rules = []
    def add(key, text, inputs, outputs, condition=None, constants=None):
        rules.append({"rule_id": f"T2203:{edition_id}:mb428mj-adjustments-page56:{key}",
            "rule_kind": "calculation_instruction", "rule_text": text,
            "logic_status": "written_only", "extraction_method": "t2203-mb428mj-adjustments-page56-v1",
            "source_page_index": 55, "input_field_ids": inputs, "output_field_ids": outputs,
            "condition_text": condition, "evidence": {"localized_source_text": text,
                "fixed_constants": constants or []}})
    t = ("Manitoba unallocated tax on split income (complete Form T1206)" if en else
         "Impôt du Manitoba sur le revenu fractionné attribué (remplissez le formulaire T1206)")
    add("line10-source", t, [], [field("10")])
    add("line11-sum", "Line 9 plus line 10" if en else "Ligne 9 plus ligne 10",
        [f"T2203:{edition_id}:mb428mj:tax-table:line:9:0:decimal", field("10")], [field("11")])
    source12 = "Manitoba non-refundable tax credits from Part 3 line D, MB column" if en else "Crédits d'impôt non remboursables du Manitoba selon la ligne D de la partie 3, colonne MB"
    add("line12-source", source12, [], [field("12")])
    source13 = "Manitoba dividend tax credit from Worksheet MB428MJ" if en else "Crédit d'impôt du Manitoba pour dividendes selon la feuille de travail MB428MJ"
    add("line13-source", source13, [], [field("13")])
    add("line14-half-carryover", "Line 40427 of your return multiplied by 50%" if en else "Ligne 40427 de votre déclaration multipliée par 50 %",
        [field("14", "source")], [field("14", "line")], constants=["50%"])
    add("line15-sum", "Add lines 12 to 14" if en else "Additionnez les lignes 12 à 14",
        [field("12"), field("13"), field("14", "line")], [field("15")])
    add("line16-zero-floor", "Line 11 minus line 15; enter zero if negative" if en else "Ligne 11 moins ligne 15; inscrivez zéro si le résultat est négatif",
        [field("11"), field("15")], [field("16")], constants=["0"])
    add("line17-half-minimum-tax", "Form T691 Part 7 line 1 minus line 2, multiplied by 50%" if en else "Formulaire T691 partie 7 ligne 1 moins ligne 2, multiplié par 50 %",
        [field("17", "source")], [field("17", "line")], constants=["50%"])
    add("line18-sum", "Line 16 plus line 17" if en else "Ligne 16 plus ligne 17",
        [field("16"), field("17", "line")], [field("18")])
    allocation = next((c["field_id"] for c in related_candidates
        if c.get("printed_identifier") == "percentage_of_income_allocated_to_manitoba"), None)
    add("line19-source", "Percentage of income allocated to Manitoba in Part 1" if en else "Pourcentage du revenu alloué au Manitoba dans la partie 1",
        [allocation] if allocation else [], [field("19")])
    add("line20-percentage", "Line 18 multiplied by the percentage from line 19" if en else "Ligne 18 multipliée par le pourcentage de la ligne 19",
        [field("18"), field("19")], [field("20")])
    source_fields = [c["field_id"] for c in related_candidates if c.get("printed_identifier") in {"58315", "58316", "58325", "58326", "58330", "58360"} and c.get("evidence", {}).get("jurisdiction_code") == "MB"]
    add("line21-source-sum", "Add the six listed Part 3 Manitoba amounts" if en else "Additionnez les six montants du Manitoba indiqués à la partie 3",
        source_fields, [field("21", "source")])
    add("line21-rate", "Multiply the line-21 source total by 10.8%" if en else "Multipliez le total source de la ligne 21 par 10,8 %",
        [field("21", "source")], [field("21", "calculated")], constants=["10.8%"])
    add("line22-source", source13, [field("13")], [field("22")])
    add("line23-sum", "Line 21 plus line 22" if en else "Ligne 21 plus ligne 22",
        [field("21", "calculated"), field("22")], [field("23")])
    add("line25-copy", "Percentage from line 19" if en else "Pourcentage de la ligne 19", [field("19")], [field("25")])
    add("line26-difference", "Line 24 (100%) minus line 25" if en else "Ligne 24 (100 %) moins ligne 25",
        [field("25")], [field("26")], constants=["100%"])
    add("line27-adjustment", "Line 23 multiplied by the percentage from line 26" if en else "Ligne 23 multipliée par le pourcentage de la ligne 26",
        [field("23"), field("26")], [field("27")])
    add("line28-result", "Line 20 minus line 27; enter zero if negative" if en else "Ligne 20 moins ligne 27; inscrivez zéro si le résultat est négatif",
        [field("20"), field("27")], [field("28")], constants=["0"])
    return rules


def extract_t2203_mb428mj_tax_payable_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract Manitoba Part 4 tax-payable lines 29–44 on PDF page 57."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 MB428MJ tax payable requires an official language")
    en = language == "en"
    from .pdf_geometry import read_pdf_geometry

    pages = read_pdf_geometry(pdf_bytes, page_indices=(56,))
    if not pages:
        raise ValueError("T2203 MB428MJ page 57 is missing")
    page = pages[0]
    text = " ".join(page.text.split())
    words = [(word.bbox.left, word.bbox.top, word.bbox.right,
              word.bbox.bottom, word.text) for word in page.of_kind("word")]
    title = "Manitoba tax" if en else "Impôt du Manitoba"
    final_instruction = (
        "Enter this amount on line 6 in Part 5 of your Form T2203." if en else
        "Inscrivez ce montant à la ligne 6 de la partie 5 de votre formulaire T2203."
    )
    political = "Manitoba political contributions made in 2025" if en else "Contributions politiques du Manitoba versées en 2025"
    source_tokens = set(re.findall(r"[^\W_]+", text.casefold()))
    if any(not set(re.findall(r"[^\W_]+", phrase.casefold())) <= source_tokens
           for phrase in (title, final_instruction, political)):
        raise ValueError("T2203 MB428MJ tax-payable localized source does not match")
    rows = {
        "29": "Amount from line 28 of the previous page" if en else "Montant de la ligne 28 de la page précédente",
        "30": political,
        "31": "Manitoba political contribution tax credit (use Worksheet MB428MJ) (maximum $1,000)" if en else
              "Crédit d'impôt du Manitoba pour contributions politiques (utilisez la feuille de travail MB428MJ) (maximum 1 000 $)",
        "32": 'Line 29 minus line 31 (if negative, enter "0")' if en else 'Ligne 29 moins ligne 31 (si négatif, inscrivez « 0 »)',
        "33": "Enter your labour-sponsored funds tax credit from Slip T2C (MAN.)." if en else
              "Inscrivez votre crédit d'impôt relatif à un fonds de travailleurs selon le feuillet T2C (MAN.).",
        "34": 'Line 32 minus line 33 (if negative, enter "0")' if en else 'Ligne 32 moins ligne 33 (si négatif, inscrivez « 0 »)',
        "35": "Provincial foreign tax credit (complete Form T2036)" if en else "Crédit provincial pour impôt étranger (remplissez le formulaire T2036)",
        "36": 'Line 34 minus line 35 (if negative, enter "0")' if en else 'Ligne 34 moins ligne 35 (si négatif, inscrivez « 0 »)',
        "37": "Manitoba community enterprise development tax credit (complete Form T1256)" if en else
              "Crédit d'impôt du Manitoba pour l'expansion des entreprises dans les collectivités (remplissez le formulaire T1256)",
        "38": 'Line 36 minus line 37 (if negative, enter "0")' if en else 'Ligne 36 moins ligne 37 (si négatif, inscrivez « 0 »)',
        "39": "Manitoba small business venture capital tax credit for individuals (complete Form T1256-1) (maximum $120,000)" if en else
              "Crédit d'impôt du Manitoba pour capital de risque de petites entreprises visant les particuliers (remplissez le formulaire T1256-1) (maximum 120 000 $)",
        "40": 'Line 38 minus line 39 (if negative, enter "0")' if en else 'Ligne 38 moins ligne 39 (si négatif, inscrivez « 0 »)',
        "41": "Manitoba employee share purchase tax credit (complete Form T1256-2)" if en else
              "Crédit d'impôt du Manitoba au titre de l'achat d'actions destiné aux employés (remplissez le formulaire T1256-2)",
        "42": 'Line 40 minus line 41 (if negative, enter "0")' if en else 'Ligne 40 moins ligne 41 (si négatif, inscrivez « 0 »)',
        "43": "Manitoba mineral exploration tax credit (complete Form T1241)" if en else
              "Crédit d'impôt du Manitoba pour exploration minière (remplissez le formulaire T1241)",
        "44": "Manitoba tax" if en else "Impôt du Manitoba",
    }
    # Each row is located from its printed row marker and lower vector rule.
    # French adds 12 points before line 31, 24 before line 37, and 36 before
    # lines 41–44; line 29 and the line-30 input keep the shared top geometry.
    y_en = {
        "29": (39., 51.), "30": (51., 63.), "31": (63., 75.), "32": (75., 87.),
        "33": (87., 99.), "34": (99., 111.), "35": (123., 135.), "36": (135., 147.),
        "37": (147., 159.), "38": (159., 171.), "39": (183., 195.), "40": (195., 207.),
        "41": (207., 219.), "42": (219., 231.), "43": (231., 243.), "44": (243., 267.),
    }
    fr_offsets = {line: (0. if int(line) <= 30 else
                         12. if int(line) <= 36 else
                         24. if int(line) <= 40 else 36.) for line in y_en}
    box_numbers = {"30": "61794", "33": "60800", "37": "60830", "39": "60850",
                   "41": "60860", "43": "60920"}
    out = []
    for number, (base_top, base_bottom) in y_en.items():
        offset = 0. if en else fr_offsets[number]
        top, bottom = base_top + offset, base_bottom + offset
        x0, x1, divider = ((380.8, 462.5, 444.) if number == "30"
                           else (500.8, 570.5, 552.))
        anchor_x = 468. if number == "30" else 576.
        anchors = [w for w in words if w[4] == number
                   and abs(w[0] - anchor_x) < 1.5
                   and top - 3 <= (w[1] + w[3]) / 2 <= bottom + 3]
        if len(anchors) != 1:
            raise ValueError(f"T2203 MB428MJ line {number} anchor is not unique")
        horizontal, vertical = page.axis_aligned_segments()
        bottom_parts = [(left, right) for y, left, right in horizontal if abs(y - bottom) < .3]
        verticals = [(x, top_edge, bottom_edge) for x, top_edge, bottom_edge in vertical
                     if abs(x - divider) < .3 and top_edge <= top + .3
                     and bottom_edge >= bottom - .3]
        covered = x0
        for left, right in sorted(bottom_parts):
            if right < covered - .4 or left > covered + .8:
                continue
            covered = max(covered, right)
        if covered < x1 - .6 or not verticals:
            raise ValueError(f"T2203 MB428MJ line {number} cell boundaries are missing")
        label_words = [word for word in words if word[2] > 23.8 and word[0] < 462.5
                       and word[3] > top and word[1] < bottom]
        label_text = " ".join(word[4] for word in sorted(label_words, key=lambda word: (word[1], word[0])))
        if number != "44" and rows[number].casefold() not in label_text.casefold():
            # Some source rows wrap into the preceding label block; require
            # the exact localized instruction somewhere on this page too.
            if rows[number].casefold() not in text.casefold():
                raise ValueError(f"T2203 MB428MJ line {number} localized description is missing")
        field_id = f"T2203:{edition_id}:mb428mj:tax-payable:line:{number}:0:decimal"
        out.append({
            "field_id": field_id, "identifier_kind": "line", "printed_identifier": number,
            "section_id": "MB428MJ-tax-payable", "occurrence": 0, "value_type": "decimal",
            "description": f"MB428MJ line {number}: {rows[number]}.",
            "page_index": 56, "bbox": [x0 + .5, top + .5, x1 - .5, bottom - .5],
            "label_bbox": list(map(float, anchors[0][:4])),
            "coordinate_space": page.coordinate_space,
            "extraction_method": "t2203-mb428mj-tax-payable-page57-v1",
            "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
            "evidence": {"form_section": "MB428MJ Part 4 Manitoba tax payable",
                "printed_line": number, "printed_box_number": box_numbers.get(number),
                "localized_source_text": rows[number], "localized_heading": title,
                "cell_rule_y": bottom, "cell_x": [x0, x1], "decimal_divider_x": divider,
                "source_page_index": 56},
        })
    if len(out) != 16:
        raise ValueError("T2203 MB428MJ tax-payable extraction did not produce all 16 cells")
    return out


def extract_t2203_mb428mj_tax_payable_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
    related_candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve Manitoba's tax-payable sources, zero floors, and Part 5 transfer."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 MB428MJ tax-payable rules require an official language")
    en = language == "en"
    by = {c["printed_identifier"]: c["field_id"] for c in candidates}
    def field(line): return by[str(line)]
    part5 = next((c["field_id"] for c in related_candidates
                  if c.get("field_id") == f"T2203:{edition_id}:line:6:1:decimal"), None)
    previous = next((c["field_id"] for c in related_candidates
                     if c.get("field_id") == f"T2203:{edition_id}:mb428mj:adjustment:line:28:line:0:decimal"), None)
    rules = []
    def add(key, text, inputs, outputs, condition=None, constants=None):
        rules.append({"rule_id": f"T2203:{edition_id}:mb428mj-tax-payable-page57:{key}",
            "rule_kind": "calculation_instruction", "rule_text": text,
            "logic_status": "written_only", "extraction_method": "t2203-mb428mj-tax-payable-page57-v1",
            "source_page_index": 56, "input_field_ids": inputs, "output_field_ids": outputs,
            "condition_text": condition, "evidence": {"localized_source_text": text,
                "fixed_constants": constants or []}})
    add("line29-transfer", "Amount from line 28 of the previous page" if en else "Montant de la ligne 28 de la page précédente",
        [previous] if previous else [], [field(29)])
    add("line30-source", "Manitoba political contributions made in 2025" if en else "Contributions politiques du Manitoba versées en 2025", [], [field(30)])
    add("line31-source", "Manitoba political contribution tax credit (use Worksheet MB428MJ)" if en else "Crédit d'impôt du Manitoba pour contributions politiques (utilisez la feuille de travail MB428MJ)", [], [field(31)], constants=["$1,000 maximum" if en else "maximum 1 000 $"])
    add("line32-zero-floor", 'Line 29 minus line 31 (if negative, enter "0")' if en else 'Ligne 29 moins ligne 31 (si négatif, inscrivez « 0 »)', [field(29), field(31)], [field(32)], constants=["0"])
    add("line33-slip-source", "Enter your labour-sponsored funds tax credit from Slip T2C (MAN.)." if en else "Inscrivez votre crédit d'impôt relatif à un fonds de travailleurs selon le feuillet T2C (MAN.).", [], [field(33)], constants=["box 60800"])
    add("line34-zero-floor", 'Line 32 minus line 33 (if negative, enter "0")' if en else 'Ligne 32 moins ligne 33 (si négatif, inscrivez « 0 »)', [field(32), field(33)], [field(34)], constants=["0"])
    add("line35-foreign-credit", "Provincial foreign tax credit (complete Form T2036)" if en else "Crédit provincial pour impôt étranger (remplissez le formulaire T2036)", [], [field(35)], "Residents of Manitoba only" if en else "Résidents du Manitoba seulement")
    add("line36-zero-floor", 'Line 34 minus line 35 (if negative, enter "0")' if en else 'Ligne 34 moins ligne 35 (si négatif, inscrivez « 0 »)', [field(34), field(35)], [field(36)], constants=["0"])
    for source_line, result_line, form, source_name, box in (
        (37, 38, "T1256", "Manitoba community enterprise development tax credit" if en else "Crédit d'impôt du Manitoba pour l'expansion des entreprises dans les collectivités", "60830"),
        (39, 40, "T1256-1", "Manitoba small business venture capital tax credit for individuals" if en else "Crédit d'impôt du Manitoba pour capital de risque de petites entreprises visant les particuliers", "60850"),
        (41, 42, "T1256-2", "Manitoba employee share purchase tax credit" if en else "Crédit d'impôt du Manitoba au titre de l'achat d'actions destiné aux employés", "60860"),
        (43, 44, "T1241", "Manitoba mineral exploration tax credit" if en else "Crédit d'impôt du Manitoba pour exploration minière", "60920"),
    ):
        add(f"line{source_line}-source", f"{source_name} (complete Form {form})" if en else f"{source_name} (remplissez le formulaire {form})", [], [field(source_line)], constants=[f"box {box}"])
        if source_line == 39:
            rules[-1]["evidence"]["fixed_constants"].append("$120,000 maximum" if en else "maximum 120 000 $")
        add(f"line{result_line}-zero-floor", f'Line {result_line - 2} minus line {source_line} (if negative, enter "0")' if en else f'Ligne {result_line - 2} moins ligne {source_line} (si négatif, inscrivez « 0 »)', [field(result_line - 2), field(source_line)], [field(result_line)], constants=["0"])
    add("line44-part5-transfer", "Enter this amount on line 6 in Part 5 of your Form T2203." if en else "Inscrivez ce montant à la ligne 6 de la partie 5 de votre formulaire T2203.", [field(44)], [part5] if part5 else [])
    return rules


def extract_t2203_mb428amj_family_benefit_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract the numeric input/result cells on Manitoba Family Tax Benefit page 59."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 MB428-A MJ extraction requires an official language")
    en = language == "en"
    from .pdf_geometry import read_pdf_geometry

    pages = read_pdf_geometry(pdf_bytes, page_indices=(58,))
    if not pages:
        raise ValueError("T2203 Manitoba Family Tax Benefit page 59 is missing")
    page = pages[0]
    text = " ".join(page.text.split())
    words = [(word.bbox.left, word.bbox.top, word.bbox.right,
              word.bbox.bottom, word.text) for word in page.of_kind("word")]
    title = "Manitoba Family Tax Benefit" if en else "Prestation fiscale pour les familles du Manitoba"
    source_tokens = set(re.findall(r"[^\W_]+", text.casefold()))
    if not set(re.findall(r"[^\W_]+", title.casefold())) <= source_tokens:
        raise ValueError("T2203 MB428-A MJ localized title does not match")
    line_labels = {
        "2": "Amount for dependent spouse or common-law partner claimed on line 58120" if en else "Montant pour époux ou conjoint de fait à charge à la ligne 58120",
        "3": "Amount for an eligible dependant claimed on line 58160" if en else "Montant pour une personne à charge admissible demandé à la ligne 58160",
        "4": "Age amount for self if you were born in 1960 or earlier" if en else "Montant en raison de l'âge pour soi-même si vous êtes né en 1960 ou avant",
        "5": "Age amount for spouse or common-law partner who was born in 1960 or earlier" if en else "Montant en raison de l'âge pour époux ou conjoint de fait qui est né en 1960 ou avant",
        "6": "Disability amount for spouse or common-law partner" if en else "Montant pour personnes handicapées pour époux ou conjoint de fait",
        "7": "Disability amount for self or for a dependant other than your spouse or common-law partner" if en else "Montant pour personnes handicapées pour vous-même ou une personne à charge autre que votre époux ou conjoint de fait",
        "8": "Amount for disabled dependants born in 2007 or earlier" if en else "Montant pour personnes à charge handicapées nées en 2007 ou avant",
        "9": "Amount for dependent children born in 2007 or later" if en else "Montant pour enfants à charge nés en 2007 ou après",
        "10": "Add lines 1 to 9." if en else "Additionnez les lignes 1 à 9.",
        "11": "Enter your net income from line 23600 of your return." if en else "Inscrivez votre revenu net selon la ligne 23600 de votre déclaration.",
        "12": "Family tax benefit" if en else "Prestation fiscale pour les familles",
    }
    if any(not set(re.findall(r"[^\W_]+", label.casefold())) <= source_tokens
           for label in line_labels.values()):
        raise ValueError("T2203 MB428-A MJ localized line descriptions are incomplete")
    base_y = {
        "2": (108., 132.), "3": (132., 156.), "4": (156., 168.),
        "5": (168., 180.), "6": (180., 192.), "7": (192., 216.),
        "8": (216., 240.), "9": (240., 264.), "10": (264., 276.),
        "11": (276., 288.), "12": (288., 312.),
    }
    if en:
        y = base_y
        count_y = {line: y[line] for line in ("7", "8", "9")}
    else:
        y = {
            "2": (120., 144.), "3": (144., 168.), "4": (168., 180.),
            "5": (180., 192.), "6": (192., 204.), "7": (204., 237.),
            "8": (237., 261.), "9": (261., 285.), "10": (285., 297.),
            "11": (297., 309.), "12": (309., 342.),
        }
        count_y = {"7": (204., 237.), "8": y["8"], "9": y["9"]}

    horizontal, vertical = page.axis_aligned_segments()

    def has_horizontal(y_value: float, x0: float, x1: float) -> bool:
        spans = sorted((left, right) for yy, left, right in horizontal
                       if abs(yy - y_value) < .35 and right >= x0 - .4 and left <= x1 + .4)
        covered = x0
        for left, right in spans:
            if left > covered + .6:
                break
            covered = max(covered, right)
        return covered >= x1 - .6

    out: list[dict[str, Any]] = []
    for line, (top, bottom) in y.items():
        markers = [w for w in words if w[4] == line
                   and abs(w[0] - 576.) < 1.5
                   and top - 3 <= (w[1] + w[3]) / 2 <= bottom + 3]
        if len(markers) != 1:
            raise ValueError(f"T2203 MB428-A MJ line {line} marker is not unique")
        x0, x1, divider = 500.8, 570.5, 552.
        if not has_horizontal(bottom, x0, x1) or not any(
            abs(x - divider) < .3 and y0 <= top + .4 and y1 >= bottom - .4
            for x, y0, y1 in vertical
        ):
            raise ValueError(f"T2203 MB428-A MJ line {line} amount cell boundaries are missing")
        anchor_bbox = [float(markers[0][0]), float(markers[0][1]),
                       float(markers[0][2]), float(markers[0][3])]
        label_top = max(0., top - 1.)
        label_bottom = min(page.height, bottom + 1.)
        field_id = f"T2203:{edition_id}:mb428amj:family-benefit:line:{line}:0:decimal"
        out.append({
            "field_id": field_id, "identifier_kind": "line", "printed_identifier": line,
            "section_id": "MB428-A MJ-family-benefit", "occurrence": 0,
            "value_type": "decimal", "description": f"MB428-A MJ line {line}: {line_labels[line]}.",
            "page_index": 58, "bbox": [x0 + .5, top + .5, x1 - .5, bottom - .5],
            "label_bbox": anchor_bbox, "coordinate_space": page.coordinate_space,
            "extraction_method": "t2203-mb428amj-family-benefit-page59-v1",
            "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
            "evidence": {"form_section": "MB428-A MJ Manitoba Family Tax Benefit",
                "printed_line": line, "localized_source_text": line_labels[line],
                "cell_rule_y": bottom, "cell_x": [x0, x1],
                "decimal_divider_x": divider, "source_page_index": 58},
        })

    count_specs = {
        "60720": ("7", "Number of disability claims" if en else "Nombre de demandes pour personnes handicapées"),
        "60740": ("8", "Number of disabled dependants" if en else "Nombre de personnes à charge handicapées"),
        "60760": ("9", "Number of dependent children" if en else "Nombre d'enfants à charge"),
    }
    for box, (line, description) in count_specs.items():
        _, bottom = count_y[line]
        # Counts share a row with a longer wrapped description; their blank
        # write area is aligned with the lower instruction line.
        top = bottom - 12.
        anchors = [w for w in words if w[4] == box
                   and abs(w[0] - 356.1) < 1.5
                   and top - 3 <= (w[1] + w[3]) / 2 <= bottom + 3]
        x0, x1 = 380.8, 402.25
        if len(anchors) != 1 or not has_horizontal(bottom, x0, x1):
            raise ValueError(f"T2203 MB428-A MJ count box {box} is not uniquely bounded")
        box_bbox = [float(anchors[0][0]), float(anchors[0][1]),
                    float(anchors[0][2]), float(anchors[0][3])]
        out.append({
            "field_id": f"T2203:{edition_id}:mb428amj:family-benefit:box:{box}:0:integer",
            "identifier_kind": "box", "printed_identifier": box,
            "section_id": "MB428-A MJ-family-benefit", "occurrence": 0,
            "value_type": "integer", "description": f"MB428-A MJ line {line}: {description}.",
            "page_index": 58, "bbox": [x0 + .5, top + .5, x1 - .5, bottom - .5],
            "label_bbox": box_bbox, "coordinate_space": page.coordinate_space,
            "extraction_method": "t2203-mb428amj-family-benefit-page59-v1",
            "status": "geometry_candidate_review_required",
            "evidence": {"form_section": "MB428-A MJ Manitoba Family Tax Benefit",
                "printed_line": line, "printed_box_number": box,
                "localized_source_text": description, "cell_rule_y": bottom,
                "cell_x": [x0, x1], "source_page_index": 58},
        })
    if len(out) != 14:
        raise ValueError("T2203 MB428-A MJ family-benefit extraction did not produce all 14 numeric cells")
    return out


def extract_t2203_mb428amj_dependent_children_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract the five-row dependent-child identity table on T2203 page 59."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 MB428-A MJ dependent-child extraction requires an official language")
    en = language == "en"
    localized = {
        "title": "Details of dependent children born in 2007 or later" if en else
                 "Détails sur les enfants à votre charge nés en 2007 ou après",
        "name": ("Child's name", "name") if en else ("Nom de l'enfant", "Nom"),
        "relationship": ("Relationship to you", "Relationship") if en else
                        ("Lien de parenté avec vous", "parenté"),
        "year": ("Year", "Year") if en else ("Année", "Année"),
        "month": ("Month", "Month") if en else ("Mois", "Mois"),
        "day": ("Day", "Day") if en else ("Jour", "Jour"),
        "sin": ("Social insurance number", "insurance") if en else
               ("Numéro d'assurance sociale", "assurance"),
    }
    columns = {
        "name": (30.0, 252.0), "relationship": (252.0, 360.0),
        "year": (360.0, 396.0), "month": (396.0, 432.0),
        "day": (432.0, 468.0), "sin": (468.0, 582.0),
    }
    from .pdf_geometry import read_pdf_geometry

    pages = read_pdf_geometry(pdf_bytes, page_indices=(58,))
    if not pages:
        raise ValueError("T2203 dependent-child page 59 is missing")
    page = pages[0]
    normalized_text = " ".join(page.text.split())
    text_tokens = set(re.findall(r"[^\W_]+", normalized_text.casefold()))
    if not set(re.findall(r"[^\W_]+", localized["title"].casefold())) <= text_tokens:
        raise ValueError("T2203 dependent-child localized title does not match")
    for key, value in localized.items():
        if key == "title":
            continue
        phrase, _ = value
        if not set(re.findall(r"[^\W_]+", phrase.casefold())) <= text_tokens:
            raise ValueError(f"T2203 dependent-child {key} header is missing")

    horizontal, vertical = page.axis_aligned_segments()

    def horizontal_covers(y_value: float, x0: float, x1: float) -> bool:
        spans = sorted((left, right) for y, left, right in horizontal
                       if abs(y - y_value) < .3 and right >= x0 - .5 and left <= x1 + .5)
        covered = x0
        for left, right in spans:
            if left > covered + .8:
                break
            covered = max(covered, right)
        return covered >= x1 - .8

    def vertical_covers(x_value: float, y0: float, y1: float) -> bool:
        spans = sorted((top, bottom) for x, top, bottom in vertical
                       if abs(x - x_value) < .3 and bottom >= y0 - .5 and top <= y1 + .5)
        covered = y0
        for top, bottom in spans:
            if top > covered + .8:
                break
            covered = max(covered, bottom)
        return covered >= y1 - .8

    words = [(word.bbox.left, word.bbox.top, word.bbox.right,
              word.bbox.bottom, word.text) for word in page.of_kind("word")]
    anchor_boxes: dict[str, tuple[float, float, float, float]] = {}
    for key, value in localized.items():
        if key == "title":
            continue
        _, anchor = value
        column_x0, column_x1 = columns[key]
        matches = [word for word in words
                   if anchor.casefold() in word[4].casefold()
                   and word[1] >= 300
                   and column_x0 - 1 <= (word[0] + word[2]) / 2 <= column_x1 + 1]
        if len(matches) != 1:
            raise ValueError(f"T2203 dependent-child {key} header anchor is not unique")
        word = matches[0]
        anchor_boxes[key] = tuple(float(value) for value in word[:4])

    # The lower edge of the header is identified by its last localized
    # heading word, then checked against six continuous row boundaries.
    header_bottom = max(box[3] for box in anchor_boxes.values())
    all_edges = sorted({round(y, 2) for y, _, _ in horizontal
                        if header_bottom - .2 <= y <= header_bottom + 90
                        and horizontal_covers(y, 30.0, 582.0)})
    all_edges = [y for y in all_edges if y >= header_bottom - .2]
    edge_runs = [all_edges[index:index + 6] for index in range(max(0, len(all_edges) - 5))
                 if all(11.5 <= all_edges[index + offset + 1] - all_edges[index + offset] <= 12.5
                        for offset in range(5))]
    if len(edge_runs) != 1:
        raise ValueError(f"T2203 dependent-child table must have one five-row grid, found {len(edge_runs)}")
    row_edges = edge_runs[0]
    y0, y1 = row_edges[0], row_edges[-1]
    grid_x = (30., 252., 360., 396., 432., 468., 582.)
    if not all(vertical_covers(x, y0, y1) for x in grid_x):
        raise ValueError("T2203 dependent-child table column boundaries are incomplete")

    out: list[dict[str, Any]] = []
    labels = {
        "name": "child's name" if en else "nom de l'enfant",
        "relationship": "relationship to you" if en else "lien de parenté avec vous",
        "year": "date of birth, year" if en else "date de naissance, année",
        "month": "date of birth, month" if en else "date de naissance, mois",
        "day": "date of birth, day" if en else "date de naissance, jour",
        "sin": "social insurance number (if available)" if en else
               "numéro d'assurance sociale (si disponible)",
    }
    for row_index in range(5):
        top, bottom = row_edges[row_index], row_edges[row_index + 1]
        for column, (x0, x1) in columns.items():
            if not horizontal_covers(top, x0, x1) or not horizontal_covers(bottom, x0, x1):
                raise ValueError(f"T2203 dependent-child row {row_index + 1} {column} cell is not bounded")
            anchor_bbox = anchor_boxes[column]
            field_id = (f"T2203:{edition_id}:mb428amj:dependent_child:{row_index + 1}:"
                        f"{column}:0:text")
            out.append({
                "field_id": field_id, "identifier_kind": "table_cell",
                "printed_identifier": None, "section_id": "MB428-A MJ-dependent-children",
                "occurrence": row_index, "value_type": "text",
                "description": (f"MB428-A MJ dependent child {row_index + 1}: "
                                f"{labels[column]}"),
                "page_index": 58,
                "bbox": [x0 + .75, top + .75, x1 - .75, bottom - .75],
                "label_bbox": list(anchor_bbox), "coordinate_space": page.coordinate_space,
                "extraction_method": "t2203-mb428amj-dependent-children-page59-v1",
                "status": "geometry_candidate_review_required",
                "evidence": {
                    "form_section": "MB428-A MJ Manitoba Family Tax Benefit",
                    "table_title": localized["title"], "table_row": row_index + 1,
                    "table_column": column, "localized_column_header": localized[column][0],
                    "anchor_text": localized[column][1], "birth_year_condition": "2007 or later",
                    "optional": column == "sin", "date_component": column in {"year", "month", "day"},
                    "preserve_as_text": True, "source_page_index": 58,
                },
            })
    if len(out) != 30:
        raise ValueError("T2203 dependent-child table must yield thirty cells")
    return out


def extract_t2203_mb428amj_dependent_children_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    if language not in {"en", "fr"}:
        raise ValueError("T2203 dependent-child rules require an official language")
    en = language == "en"
    text = (
        "Details of dependent children born in 2007 or later. If you need more space, attach a separate sheet of paper."
        if en else
        "Détails sur les enfants à votre charge nés en 2007 ou après. Si vous manquez d'espace, ajoutez une feuille."
    )
    return [{
        "rule_id": f"T2203:{edition_id}:mb428amj-dependent-children-page59:table-instruction",
        "rule_kind": "data_entry_instruction", "rule_text": text,
        "logic_status": "written_only",
        "extraction_method": "t2203-mb428amj-dependent-children-page59-v1",
        "source_page_index": 58, "input_field_ids": [],
        "output_field_ids": [candidate["field_id"] for candidate in candidates],
        "condition_text": "child born in 2007 or later" if en else "enfant né en 2007 ou après",
        "evidence": {"localized_source_text": text, "table_row_capacity": 5,
                     "optional_field": "social insurance number" if en else "numéro d'assurance sociale"},
    }]


def extract_t2203_mb428amj_family_benefit_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
    related_candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve family-benefit sources, conditions, arithmetic, and destinations."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 MB428-A MJ rules require an official language")
    en = language == "en"
    by = {(c["identifier_kind"], c["printed_identifier"]): c["field_id"] for c in candidates}
    def line(number): return by[("line", str(number))]
    def box(number): return by[("box", str(number))]
    related_ids = {c.get("field_id") for c in related_candidates}
    source_58120 = f"T2203:{edition_id}:line_column:58120.9:0:decimal"
    source_58160 = f"T2203:{edition_id}:line_column:58160.9:0:decimal"
    rules: list[dict[str, Any]] = []
    def add(key, text, inputs, outputs, condition=None, constants=None, extra=None):
        evidence = {"localized_source_text": text, "fixed_constants": constants or []}
        if extra:
            evidence.update(extra)
        rules.append({"rule_id": f"T2203:{edition_id}:mb428amj-family-benefit-page59:{key}",
            "rule_kind": "calculation_instruction", "rule_text": text,
            "logic_status": "written_only", "extraction_method": "t2203-mb428amj-family-benefit-page59-v1",
            "source_page_index": 58, "input_field_ids": inputs, "output_field_ids": outputs,
            "condition_text": condition, "evidence": evidence})

    add("line1-fixed-basic-amount",
        "Basic amount: $2,065.00" if en else "Montant de base : 2 065,00 $",
        [], [line(10)], constants=["$2,065.00" if en else "2 065,00 $"])
    add("line2-part3-source",
        "Amount for dependent spouse or common-law partner claimed on line 58120 in the MB column in Part 3 of your Form T2203" if en else
        "Montant pour époux ou conjoint de fait à charge à la ligne 58120 de la colonne MB de la partie 3 de votre formulaire T2203",
        [source_58120] if source_58120 in related_ids else [], [line(2)])
    add("line3-part3-source",
        "Amount for an eligible dependant claimed on line 58160 in the MB column in Part 3 of your Form T2203" if en else
        "Montant pour une personne à charge admissible demandé à la ligne 58160 de la colonne MB de la partie 3 de votre formulaire T2203",
        [source_58160] if source_58160 in related_ids else [], [line(3)])
    add("line4-age-amount", "Claim $2,065 if you were born in 1960 or earlier." if en else
        "Inscrivez 2 065 $ si vous êtes né en 1960 ou avant.", [], [line(4)],
        "Born in 1960 or earlier" if en else "Né en 1960 ou avant", ["$2,065" if en else "2 065 $"])
    add("line5-spouse-age-amount", "Claim $2,065 if you claimed your spouse's or common-law partner's age amount on line 1 of Schedule MB(S2)MJ and that amount exceeds line 11." if en else
        "Inscrivez 2 065 $ si vous avez demandé le transfert du montant en raison de l'âge de votre époux ou conjoint de fait à la ligne 1 de l'annexe MB(S2)MJ et que ce montant dépasse la ligne 11.", [], [line(5)],
        "Spouse or common-law partner born in 1960 or earlier, with the stated Schedule MB(S2)MJ transfer condition" if en else
        "Époux ou conjoint de fait né en 1960 ou avant et condition de transfert de l'annexe MB(S2)MJ", ["$2,065" if en else "2 065 $"])
    add("line6-spouse-disability", "Claim $2,752 if you claimed a transfer of your spouse's or common-law partner's disability amount on line 3 of Schedule MB(S2)MJ and line 12 exceeds line 4." if en else
        "Inscrivez 2 752 $ si vous avez demandé le transfert du montant pour personnes handicapées de votre époux ou conjoint de fait à la ligne 3 de l'annexe MB(S2)MJ et que la ligne 12 dépasse la ligne 4.", [], [line(6)],
        "Spouse or common-law partner disability transfer condition" if en else "Condition relative au transfert du montant pour personnes handicapées de l'époux ou conjoint de fait",
        ["$2,752" if en else "2 752 $"])
    for line_no, box_no, label in (
        (7, "60720", "disability claims" if en else "demandes pour personnes handicapées"),
        (8, "60740", "disabled dependants" if en else "personnes à charge handicapées"),
        (9, "60760", "dependent children" if en else "enfants à charge"),
    ):
        add(f"line{line_no}-count-times-2752",
            f"Multiply the number of {label} by $2,752." if en else
            f"Multipliez le nombre de {label} par 2 752 $.", [box(box_no)], [line(line_no)],
            constants=["$2,752 per claim" if en else "2 752 $ par demande"])
    add("line10-sum-lines1-to9", "Add lines 1 to 9." if en else "Additionnez les lignes 1 à 9.",
        [line(n) for n in range(2, 10)], [line(10)], constants=["line 1 basic amount: $2,065.00" if en else "montant de base de la ligne 1 : 2 065,00 $"])
    add("line11-net-income-times-9-percent",
        "Enter net income from line 23600 and multiply by 9%." if en else
        "Inscrivez le revenu net de la ligne 23600 et multipliez-le par 9 %.", [], [line(11)],
        constants=["9%"] if en else ["9 %"], extra={"external_input_identifier": "T1 line 23600"})
    add("line12-zero-floor-output",
        'Line 10 minus line 11 (if negative, enter "0"). Enter this amount on line 61470 in the MB column in Part 3 of your Form T2203.' if en else
        'Ligne 10 moins ligne 11 (si négatif, inscrivez « 0 »). Inscrivez ce montant à la ligne 61470 de la colonne MB dans la partie 3 de votre formulaire T2203.',
        [line(10), line(11)], [line(12)], "Result cannot be less than zero" if en else "Le résultat ne peut pas être négatif",
        ["0"], {"external_target_identifier": "Part 3 Manitoba line 61470"})
    return rules


def extract_t2203_on428_line23_destination_candidate(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map ON428MJ Part 4 line 23, the Ontario dividend worksheet destination."""
    return _extract_t2203_on428_line23_destination_pdfplumber(pdf_bytes, edition_id, language)


def extract_t2203_on428_page47_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map ON428MJ's page-47 amount cells for the Ontario surtax calculation."""
    return _extract_t2203_on428_page47_pdfplumber(pdf_bytes, edition_id, language)


def extract_t2203_on428_page47_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve ON428MJ page-47 surtax and carryforward instructions."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 ON428MJ page-47 rules require an official language")
    text = ({
        "30": "Amount from line 29 of the previous page",
        "31": "Amount from line 11 of the previous page",
        "32": "Amount from line 11 of the previous page",
        "33": "Amount from line 23 of the previous page",
        "34": 'Line 32 minus line 33 (if negative, enter "0")',
        "35": "Amount from line 25 of the previous page",
        "36": "Enter whichever is less: amount from line 34 or line 35.",
        "37": "Line 31 minus line 36",
        "38": '(Line 37 – $5,710) × 20% (if negative, enter "0")',
        "39": '(Line 37 – $7,307) × 36% (if negative, enter "0")',
        "40": "Line 38 plus line 39",
        "41": "Line 40 × percentage from line 12",
        "42": "Line 30 plus line 41",
        "43": "Residents of Ontario only: Ontario dividend tax credit from line 23 of the previous page",
        "44": 'Line 42 minus line 43 (if negative, enter "0")',
        "45": "Ontario additional tax for minimum tax purposes: If you entered an amount on line 11 of Part 5 of Form T691, use Worksheet ON428MJ to calculate your additional tax for minimum tax purposes.",
        "46": "Line 44 plus line 45",
    } if language == "en" else {
        "30": "Montant de la ligne 29 de la page précédente",
        "31": "Montant de la ligne 11 de la page précédente",
        "32": "Montant de la ligne 11 de la page précédente",
        "33": "Montant de la ligne 23 de la page précédente",
        "34": 'Ligne 32 moins ligne 33 (si négatif, inscrivez « 0 »)',
        "35": "Montant de la ligne 25 de la page précédente",
        "36": "Inscrivez le montant le moins élevé : ligne 34 ou ligne 35.",
        "37": "Ligne 31 moins ligne 36",
        "38": '(Ligne 37 – 5 710 $) × 20 % (si négatif, inscrivez « 0 »)',
        "39": '(Ligne 37 – 7 307 $) × 36 % (si négatif, inscrivez « 0 »)',
        "40": "Ligne 38 plus ligne 39",
        "41": "Ligne 40 × pourcentage de la ligne 12",
        "42": "Ligne 30 plus ligne 41",
        "43": "Résidents de l'Ontario seulement : Crédit d'impôt de l'Ontario pour dividendes selon la ligne 23 de la page précédente",
        "44": 'Ligne 42 moins ligne 43 (si négatif, inscrivez « 0 »)',
        "45": "Impôt supplémentaire de l'Ontario relatif à l'impôt minimum : Si vous avez inscrit un montant à la ligne 11 de la partie 5 du formulaire T691, utilisez la feuille de travail ON428MJ pour calculer votre impôt supplémentaire relatif à l'impôt minimum.",
        "46": "Ligne 44 plus ligne 45",
    })
    ids = {candidate["printed_identifier"]: candidate["field_id"] for candidate in candidates}
    definitions = [("source30", "30", []), ("source31", "31", []), ("source32", "32", []),
        ("source33", "33", []), ("subtract34", "34", ["32", "33"]),
        ("source35", "35", []), ("lesser36", "36", ["34", "35"]),
        ("subtract37", "37", ["31", "36"]), ("threshold38", "38", ["37"]),
        ("threshold39", "39", ["37"]), ("sum40", "40", ["38", "39"]),
        ("allocation41", "41", ["40"]), ("sum42", "42", ["30", "41"]),
        ("source43", "43", []), ("subtract44", "44", ["42", "43"]),
        ("source45", "45", []), ("sum46", "46", ["44", "45"])]
    rules = []
    for key, line, input_lines in definitions:
        constants = ({"38": ["$5,710", "20%"], "39": ["$7,307", "36%"]}.get(line, [])
                     if language == "en" else
                     {"38": ["5 710 $", "20 %"], "39": ["7 307 $", "36 %"]}.get(line, []))
        rules.append({"rule_id": f"T2203:{edition_id}:on428mj-page47:{key}",
            "rule_kind": "calculation_instruction", "rule_text": text[line],
            "logic_status": "written_only", "extraction_method": "t2203-on428mj-page47-surtax-v1",
            "source_page_index": 46,
            "input_field_ids": [ids[i] for i in input_lines], "output_field_ids": [ids[line]],
            "evidence": {"printed_line": line, "localized_source_text": text[line],
                         "fixed_constants": constants}})
    return rules


def extract_t2203_on428_page48_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map ON428MJ's foreign-tax, LIFT, donation, health-premium, and total cells."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 ON428MJ page-48 extraction requires an official language")
    from .pdf_geometry import read_pdf_geometry

    pages = read_pdf_geometry(pdf_bytes, page_indices=(47,))
    if not pages:
        raise ValueError("T2203 ON428MJ page 48 is missing")
    page = pages[0]
    words = [(word.bbox.left, word.bbox.top, word.bbox.right,
              word.bbox.bottom, word.text) for word in page.of_kind("word")]
    text = " ".join(page.text.split())
    heading = ("Ontario foreign tax credit" if language == "en"
               else "Crédit de l'Ontario pour impôt étranger")
    health_heading = ("Ontario health premium" if language == "en"
                      else "Contribution-santé de l'Ontario")
    text_tokens = set(re.findall(r"[^\W_]+", text.casefold()))
    if any(not set(re.findall(r"[^\W_]+", phrase.casefold())) <= text_tokens
           for phrase in (heading, health_heading)):
        raise ValueError("T2203 ON428MJ page-48 localized content does not match")
    horizontals, verticals = page.axis_aligned_segments()
    en = language == "en"
    descriptions = ({
        "59": "Amount from line 58 of the previous page",
        "60": "Ontario foreign tax credit (complete Form T2036)",
        "61": 'Line 59 minus line 60 (if negative, enter "0")',
        "62": "Low-income individuals and families tax (LIFT) credit (complete Schedule ON428–A MJ)",
        "63": "Percentage from line 12",
        "64": "Line 62 multiplied by the percentage from line 63",
        "65": 'Line 61 minus line 64 (if negative, enter "0")',
        "66donations": "Enter the amount of qualifying donations that have also been claimed as a charitable donation.",
        "66": "Community food program donation tax credit for farmers",
        "67": 'Line 65 minus line 66 (if negative, enter "0")',
        "68": "Ontario health premium (use Worksheet ON428MJ)",
        "69": "Line 67 plus line 68",
    } if en else {
        "59": "Montant de la ligne 58 de la page précédente",
        "60": "Crédit de l'Ontario pour impôt étranger (remplissez le formulaire T2036)",
        "61": 'Ligne 59 moins ligne 60 (si négatif, inscrivez « 0 »)',
        "62": "Crédit d'impôt pour les personnes et les familles à faible revenu (CIPFR) (remplissez l'annexe ON428–A MJ)",
        "63": "Pourcentage de la ligne 12",
        "64": "Ligne 62 multipliée par le pourcentage de la ligne 63",
        "65": 'Ligne 61 moins ligne 64 si négatif, inscrivez « 0 »',
        "66donations": "Inscrivez le montant des dons admissibles qui ont aussi été demandés comme dons de bienfaisance.",
        "66": "Crédit d'impôt aux agriculteurs pour dons à un programme alimentaire communautaire",
        "67": 'Ligne 65 moins ligne 66 (si négatif, inscrivez « 0 »)',
        "68": "Contribution-santé de l'Ontario (utilisez la feuille de travail ON428MJ)",
        "69": "Ligne 67 plus ligne 68",
    })
    # printed line, x0/x1/divider, row top/bottom, marker x/y, and operator gutter
    specs = [
        ("59", 488.8, 570.5, 552., 39., 51., 576., 42., False),
        ("60", 488.8, 570.5, 552., 90., 102., 576., 93., True),
        ("61", 488.8, 570.5, 552., 102., 114., 576., 105., True),
        ("62", 380.8, 462.5, 444., 126., 138., 468., 129., False),
        ("63", 380.8, 450.3, None, 138., 150., 468., 141., True),
        ("64", 488.8, 570.5, 552., 150., 162., 576., 153., True),
        ("65", 488.8, 570.5, 552., 162., 174., 576., 165., True),
        ("66", 488.8, 570.5, 552., 198., 210., 576., 201., True),
        ("67", 488.8, 570.5, 552., 210., 222., 576., 213., True),
        ("68", 488.8, 570.5, 552., 222., 234., 576., 225., True),
        ("69", 488.8, 570.5, 552., 234., 258., 576., 249., True),
    ]
    out: list[dict[str, Any]] = []

    def add_field(field_id: str, identifier_kind: str, printed_identifier: str,
                  occurrence: int, description_key: str, x0: float, x1: float,
                  divider: float | None, top: float, bottom: float,
                  marker: tuple[float, float] | None, operator_gutter: bool,
                  value_type: str = "decimal") -> None:
        markers = ([word for word in words if word[4] == printed_identifier
                    and marker is not None and abs(word[0] - marker[0]) < .8
                    and abs(word[1] - marker[1]) < .8])
        covered = x0
        for left, right in sorted((left, right) for y, left, right in horizontals
                                  if abs(y - bottom) < .2 and right >= x0 - .7
                                  and left <= x1 + .7):
            if left > covered + .8:
                break
            covered = max(covered, right)
        divider_found = (divider is None or any(
            abs(x - divider) < .2 and y0 - .2 <= top and y1 + 1.2 >= bottom
            for x, y0, y1 in verticals))
        percent_found = (value_type != "percentage" or any(
            word[4] == "%" and abs(word[1] - (top + 1.8)) < 1.5
            and x1 < word[0] < x1 + 15 for word in words))
        if ((marker is not None and len(markers) != 1) or covered < x1 - .7
                or not divider_found or not percent_found):
            raise ValueError(f"T2203 ON428MJ page-48 line {printed_identifier} cell geometry is missing")
        out.append({
            "field_id": field_id, "identifier_kind": identifier_kind,
            "printed_identifier": printed_identifier, "section_id": "ON428MJ-ontario-tax",
            "occurrence": occurrence, "value_type": value_type,
            "description": f"ON428MJ {printed_identifier}: {descriptions[description_key]}",
            "page_index": 47, "bbox": [x0 + .5, top + .5, x1 - .5, bottom - .5],
            "label_bbox": (list(map(float, markers[0][:4])) if markers else [
                356.1 if en else 296.1, 200., 378.9 if en else 318.9, 210.]),
            "coordinate_space": page.coordinate_space,
            "extraction_method": "t2203-on428mj-page48-tax-v1",
            "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
            "evidence": {"form_section": "ON428MJ Ontario tax", "printed_line": printed_identifier,
                         "cell_rule_y": bottom, "cell_x": [x0, x1],
                         "decimal_divider_x": divider,
                         "operator_gutter_excluded": operator_gutter},
        })

    for line, x0, x1, divider, top, bottom, marker_x, marker_y, gutter in specs:
        x0 += 12. if gutter else 0.
        value_type = "percentage" if line == "63" else "decimal"
        add_field(f"T2203:{edition_id}:on428mj:page48:line:{line}:0:{value_type}",
                  "line", line, 0, line, x0, x1, divider, top, bottom,
                  (marker_x, marker_y), gutter, value_type)
    donation_top, donation_bottom = 198., 210.
    donation_x0, donation_x1, donation_divider = ((329.8, 411.5, 393.) if en
                                                   else (320.8, 402.5, 384.))
    donation_caption = descriptions["66donations"]
    if not set(re.findall(r"[^\W_]+", donation_caption.casefold())) <= text_tokens:
        raise ValueError("T2203 ON428MJ page-48 donation instruction is missing")
    donation_code = [word for word in words if word[4] == "62150"
                     and abs(word[1] - (200. if en else 200.)) < 20]
    if len(donation_code) != 1:
        raise ValueError("T2203 ON428MJ page-48 donation worksheet code is not unique")
    add_field(f"T2203:{edition_id}:on428mj:page48:worksheet:62150-donations:0:decimal",
              "worksheet_step", "62150", 0, "66donations",
              donation_x0, donation_x1, donation_divider, donation_top, donation_bottom,
              None, False)
    # The credit result has its own line-66 box; preserve the donation base separately.
    out[-1]["label_bbox"] = list(map(float, donation_code[0][:4]))
    return out


def extract_t2203_on428_page48_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve ON428MJ page-48 sources, credit arithmetic, and transfer directions."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 ON428MJ page-48 rules require an official language")
    en = language == "en"
    text = ({
        "59": "Amount from line 58 of the previous page",
        "60": "Ontario foreign tax credit (complete Form T2036)",
        "61": 'Line 59 minus line 60 (if negative, enter "0")',
        "62": "Low-income individuals and families tax (LIFT) credit (complete Schedule ON428–A MJ)",
        "63": "Percentage from line 12",
        "64": "Line 62 multiplied by the percentage from line 63",
        "65": 'Line 61 minus line 64 (if negative, enter "0")',
        "66donations": "Enter the amount of qualifying donations that have also been claimed as a charitable donation.",
        "66": "25%",
        "67": 'Line 65 minus line 66 (if negative, enter "0")',
        "68": "Ontario health premium (use Worksheet ON428MJ)",
        "69": "Line 67 plus line 68",
    } if en else {
        "59": "Montant de la ligne 58 de la page précédente",
        "60": "Crédit de l'Ontario pour impôt étranger (remplissez le formulaire T2036)",
        "61": 'Ligne 59 moins ligne 60 (si négatif, inscrivez « 0 »)',
        "62": "Crédit d'impôt pour les personnes et les familles à faible revenu (CIPFR) (remplissez l'annexe ON428–A MJ)",
        "63": "Pourcentage de la ligne 12",
        "64": "Ligne 62 multipliée par le pourcentage de la ligne 63",
        "65": 'Ligne 61 moins ligne 64 si négatif, inscrivez « 0 »',
        "66donations": "Inscrivez le montant des dons admissibles qui ont aussi été demandés comme dons de bienfaisance.",
        "66": "25 %",
        "67": 'Ligne 65 moins ligne 66 (si négatif, inscrivez « 0 »)',
        "68": "Contribution-santé de l'Ontario (utilisez la feuille de travail ON428MJ)",
        "69": "Ligne 67 plus ligne 68",
    })
    ids = {candidate["printed_identifier"]: candidate["field_id"] for candidate in candidates
           if candidate["identifier_kind"] == "line"}
    donation_id = next(c["field_id"] for c in candidates if c["identifier_kind"] == "worksheet_step")
    definitions = [
        ("source59", "59", [], []), ("source60", "60", [], []),
        ("subtract61", "61", ["59", "60"], []), ("source62", "62", [], []),
        ("source63", "63", [], []), ("multiply64", "64", ["62", "63"], []),
        ("subtract65", "65", ["61", "64"], []),
        ("source66-donations", "66donations", [], [donation_id]),
        ("donation-credit66", "66", ["66donations"], []),
        ("subtract67", "67", ["65", "66"], []), ("source68", "68", [], []),
        ("sum69", "69", ["67", "68"], []),
        ("nonresident-transfer59-to69", "59", ["59"], ["69"]),
    ]
    rules = []
    for key, line, input_lines, output_ids in definitions:
        transfer_condition = (("If you were not a resident of Ontario at the end of the year" if en else
                              "Si vous n'étiez pas résident de l'Ontario à la fin de l'année")
                             if key == "nonresident-transfer59-to69" else None)
        rules.append({
            "rule_id": f"T2203:{edition_id}:on428mj-page48:{key}",
            "rule_kind": "calculation_instruction", "rule_text": text[line],
            "logic_status": "written_only", "extraction_method": "t2203-on428mj-page48-tax-v1",
            "source_page_index": 47,
            "input_field_ids": ([donation_id] if key == "source66-donations" else
                                [donation_id if value == "66donations" else ids[value]
                                 for value in input_lines]),
            "output_field_ids": ([ids["69"]] if key == "nonresident-transfer59-to69" else
                                 ([donation_id] if key == "source66-donations" else [ids[line]])),
            "evidence": {"printed_line": line, "localized_source_text": text[line],
                         "fixed_constants": (["25%"] if key == "donation-credit66" and en else
                                             ["25 %"] if key == "donation-credit66" else []),
                         "condition": transfer_condition},
            "condition_text": transfer_condition,
        })
    return rules


def extract_t2203_on428_a_mj_page49_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map the Ontario LIFT schedule's writable cells on PDF page 49."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 ON428-A MJ page-49 extraction requires an official language")
    en = language == "en"
    from .pdf_geometry import read_pdf_geometry

    pages = read_pdf_geometry(pdf_bytes, page_indices=(48,))
    if not pages:
        raise ValueError("T2203 ON428-A MJ page 49 is missing")
    page = pages[0]
    text = " ".join(page.text.split())
    title = ("Low-income Individuals and Families Tax (LIFT) Credit" if en else
             "Crédit d'impôt pour les personnes et les familles à faible revenu (CIPFR)")
    text_tokens = set(re.findall(r"[^\W_]+", text.casefold()))
    if not set(re.findall(r"[^\W_]+", title.casefold())) <= text_tokens:
        raise ValueError("T2203 ON428-A MJ page-49 localized title does not match")
    words = [(word.bbox.left, word.bbox.top, word.bbox.right,
              word.bbox.bottom, word.text) for word in page.of_kind("word")]
    horizontals, verticals = page.axis_aligned_segments()
    specs = [
        ("1",488.8,570.3,552.,135.,147.,576.,138.,False),
        ("2",488.8,570.3,552.,147.,159.,576.,150.,True),
        ("3",488.8,570.3,552.,159.,171.,576.,162.,True),
        ("5",488.8,570.3,552.,183.,195.,576.,186.,True),
        ("6",290.8,372.3,354.,231.,255.,378.,246.,False),
        ("7",290.8,372.3,354.,255.,267.,378.,258.,True),
        ("8",290.8,372.3,354.,279.,291.,378.,282.,True),
        ("9",389.8,471.3,453.,291.,303.,477.,294.,False),
        ("10",290.8,372.3,354.,312.,324.,378.,315.,False),
        ("11",290.8,372.3,354.,336.,348.,378.,339.,True),
        ("12",401.8,471.3,453.,348.,360.,477.,351.,True),
        ("13",401.8,471.3,453.,360.,384.,477.,375.,True),
        ("14",488.8,570.3,552.,477.,489.,576.,480.,False),
        ("15",389.8,471.3,453.,489.,501.,477.,492.,False),
        ("17",389.8,471.3,453.,513.,525.,477.,516.,True),
        ("19",401.8,471.3,453.,537.,549.,576.,540.,True),
        ("20",488.8,570.3,552.,549.,573.,576.,564.,True),
    ]
    shifts = ({line: 0 for line,*_ in specs} if en else {
        "1":6,"2":6,"3":6,"5":6,"6":15,"7":15,"8":24,"9":24,
        "10":24,"11":24,"12":24,"13":24,"14":30,"15":30,"17":30,
        "19":30,"20":30})
    descriptions = ({
        "1":"Amount from line 10100 of your return", "2":"Amount from line 10400 of your return",
        "3":"Line 1 plus line 2", "5":"Line 3 multiplied by the percentage from line 4 (maximum $875)",
        "6":"Net income from line 23600 of your return (or the amount you would have entered if the instructions on line 23600 said \"if negative, show in brackets\")",
        "7":"Amount from line 21300 of your return",
        "8":"Amount of registered disability savings plan (RDSP) income repayment included on line 23200 of your return",
        "9":"Add lines 6 to 8.", "10":"Amount from line 11700 of your return",
        "11":"Amount of RDSP income included on line 12500 of your return", "12":"Line 10 plus line 11",
        "13":'Your adjusted net income: Line 9 minus line 12 (if negative, enter "0")',
        "14":"Amount from line 5 above (maximum $875)", "15":"Amount from line 13 above",
        "17":'Line 15 minus line 16 (if negative, enter "0")',
        "19":"Line 17 multiplied by the percentage from line 18",
        "20":'Line 14 minus line 19 (if negative, enter "0"). Enter this amount on line 62140 of Form ON428MJ in Part 4 of your Form T2203.',
    } if en else {
        "1":"Montant de la ligne 10100 de votre déclaration", "2":"Montant de la ligne 10400 de votre déclaration",
        "3":"Ligne 1 plus ligne 2", "5":"Ligne 3 multipliée par le pourcentage de la ligne 4 (maximum 875 $)",
        "6":"Revenu net de la ligne 23600 de votre déclaration (ou le montant que vous auriez inscrit si les instructions à la ligne 23600 avaient été « si négatif, indiquez le montant entre parenthèses »)",
        "7":"Montant de la ligne 21300 de votre déclaration",
        "8":"Montant du remboursement d'un régime enregistré d'épargne-invalidité (REEI) inclus à la ligne 23200 de votre déclaration",
        "9":"Additionnez les lignes 6 à 8.", "10":"Montant de la ligne 11700 de votre déclaration",
        "11":"Montant du revenu d'un REEI inclus à la ligne 12500 de votre déclaration", "12":"Ligne 10 plus ligne 11",
        "13":'Votre revenu net rajusté : Ligne 9 moins ligne 12 (si négatif, inscrivez « 0 »)',
        "14":"Montant de la ligne 5 ci-dessus (maximum 875 $)", "15":"Montant de la ligne 13 ci-dessus",
        "17":'Ligne 15 moins ligne 16 (si négatif, inscrivez « 0 »)',
        "19":"Ligne 17 multipliée par le pourcentage de la ligne 18",
        "20":'Ligne 14 moins ligne 19 (si négatif, inscrivez « 0 »). Inscrivez ce montant à la ligne 62140 du formulaire ON428MJ de la partie 4 de votre formulaire T2203.',
    })
    out=[]
    for line,bx0,x1,divider,base_top,base_bottom,mx,my,gutter in specs:
        shift=shifts[line]; x0=bx0+(12. if gutter else 0.); top=base_top+shift; bottom=base_bottom+shift
        markers=[w for w in words if w[4]==line and abs(w[0]-mx)<.8 and abs(w[1]-(my+shift))<.8]
        covered=x0
        for left,right in sorted((left,right) for y,left,right in horizontals
                                 if abs(y-bottom)<.2 and right>=x0-.7 and left<=x1+.7):
            if left>covered+.8: break
            covered=max(covered,right)
        if len(markers)!=1 or covered<x1-.7 or not any(
                abs(x-divider)<.2 and y0-.2<=top and y1+1.2>=bottom for x,y0,y1 in verticals):
            raise ValueError(f"T2203 ON428-A MJ page-49 line {line} geometry is missing")
        out.append({"field_id":f"T2203:{edition_id}:on428-a-mj:page49:line:{line}:0:decimal",
            "identifier_kind":"line","printed_identifier":line,"section_id":"ON428-A-MJ-LIFT",
            "occurrence":0,"value_type":"decimal","description":f"ON428-A MJ line {line}: {descriptions[line]}",
            "page_index":48,"bbox":[x0+.5,top+.5,x1-.5,bottom-.5],"label_bbox":list(map(float,markers[0][:4])),
            "coordinate_space":page.coordinate_space,"extraction_method":"t2203-on428-a-mj-page49-lift-v1",
            "status":"geometry_candidate_review_required","decimal_divider_x":divider,
            "evidence":{"form_section":"ON428-A MJ LIFT credit","printed_line":line,"cell_rule_y":bottom,
                "cell_x":[x0,x1],"decimal_divider_x":divider,"operator_gutter_excluded":gutter}})
    return out


def extract_t2203_on428_a_mj_page49_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve the ON428-A MJ LIFT calculations, constants, and transfer."""
    if language not in {"en","fr"}: raise ValueError("T2203 ON428-A MJ page-49 rules require an official language")
    en=language=="en"; ids={c["printed_identifier"]:c["field_id"] for c in candidates}
    text=({
        "1":"Amount from line 10100 of your return","2":"Amount from line 10400 of your return","3":"Line 1 plus line 2","4":"Applicable rate",
        "5":"Line 3 multiplied by the percentage from line 4 (maximum $875)",
        "6":"Net income from line 23600 of your return (or the amount you would have entered if the instructions on line 23600 said \"if negative, show in brackets\")",
        "7":"Amount from line 21300 of your return","8":"Amount of registered disability savings plan (RDSP) income repayment included on line 23200 of your return",
        "9":"Add lines 6 to 8.","10":"Amount from line 11700 of your return","11":"Amount of RDSP income included on line 12500 of your return",
        "12":"Line 10 plus line 11","13":'Line 9 minus line 12 (if negative, enter "0")',
        "14":"Amount from line 5 above (maximum $875)","15":"Amount from line 13 above","16":"Individual income threshold","17":'Line 15 minus line 16 (if negative, enter "0")',
        "18":"Applicable rate","19":"Line 17 multiplied by the percentage from line 18",
        "20":'Line 14 minus line 19 (if negative, enter "0")',
        "transfer":"Enter this amount on line 62140 of Form ON428MJ in Part 4 of your Form T2203.",
    } if en else {
        "1":"Montant de la ligne 10100 de votre déclaration","2":"Montant de la ligne 10400 de votre déclaration","3":"Ligne 1 plus ligne 2","4":"Taux applicable",
        "5":"Ligne 3 multipliée par le pourcentage de la ligne 4 (maximum 875 $)",
        "6":"Revenu net de la ligne 23600 de votre déclaration (ou le montant que vous auriez inscrit si les instructions à la ligne 23600 avaient été « si négatif, indiquez le montant entre parenthèses »)",
        "7":"Montant de la ligne 21300 de votre déclaration","8":"Montant du remboursement d'un régime enregistré d'épargne-invalidité (REEI) inclus à la ligne 23200 de votre déclaration",
        "9":"Additionnez les lignes 6 à 8.","10":"Montant de la ligne 11700 de votre déclaration","11":"Montant du revenu d'un REEI inclus à la ligne 12500 de votre déclaration",
        "12":"Ligne 10 plus ligne 11","13":'Ligne 9 moins ligne 12 (si négatif, inscrivez « 0 »)',
        "14":"Montant de la ligne 5 ci-dessus (maximum 875 $)","15":"Montant de la ligne 13 ci-dessus","16":"Seuil de revenu individuel","17":'Ligne 15 moins ligne 16 (si négatif, inscrivez « 0 »)',
        "18":"Taux applicable","19":"Ligne 17 multipliée par le pourcentage de la ligne 18",
        "20":'Ligne 14 moins ligne 19 (si négatif, inscrivez « 0 »)',
        "transfer":"Inscrivez ce montant à la ligne 62140 du formulaire ON428MJ de la partie 4 de votre formulaire T2203.",
    })
    defs=[("source1","1",[],["1"],[]),("source2","2",[],["2"],[]),("sum3","3",["1","2"],["3"],[]),
        ("rate4","4",[],["5"],["5.05%" if en else "5,05 %","$875" if en else "875 $"]),
        ("credit5","5",["3"],["5"],["$875 maximum" if en else "maximum 875 $"]),
        ("source6","6",[],["6"],[]),("source7","7",[],["7"],[]),("source8","8",[],["8"],[]),
        ("sum9","9",["6","7","8"],["9"],[]),("source10","10",[],["10"],[]),("source11","11",[],["11"],[]),
        ("sum12","12",["10","11"],["12"],[]),("adjusted-net-income13","13",["9","12"],["13"],[]),
        ("source14","14",[],["14"],["$875 maximum" if en else "maximum 875 $"]),("source15","15",[],["15"],[]),
        ("threshold16","16",[],["17"],["$32,500.00" if en else "32 500,00 $"]),
        ("difference17","17",["15"],["17"],["$32,500.00" if en else "32 500,00 $"]),
        ("rate18","18",[],["19"],["5%" if en else "5 %"]),("credit19","19",["17"],["19"],["5%" if en else "5 %"]),
        ("single-credit20","20",["14","19"],["20"],[]),("transfer20-to-on428-line62","transfer",["20"],[],[])]
    rules=[]
    for key,line,inputs,outputs,constants in defs:
        outids=([ids[v] for v in outputs] if key!="transfer20-to-on428-line62" else
                [f"T2203:{edition_id}:on428mj:page48:line:62:0:decimal"])
        rules.append({"rule_id":f"T2203:{edition_id}:on428-a-mj-page49:{key}","rule_kind":"calculation_instruction",
            "rule_text":text[line],"logic_status":"written_only","extraction_method":"t2203-on428-a-mj-page49-lift-v1",
            "source_page_index":48,"input_field_ids":[ids[v] for v in inputs],"output_field_ids":outids,
            "evidence":{"printed_line":line,"localized_source_text":text[line],"fixed_constants":constants}})
    conditions=(
        ("part-a-single-condition","If you were single at the end of the year, complete Part A to calculate your credit." if en else "Si vous étiez célibataire à la fin de l'année, remplissez la partie A pour calculer votre crédit.","single"),
        ("part-b-spouse-condition","If you had a spouse or common-law partner at the end of the year, complete Part B on the next page." if en else "Si vous aviez un époux ou conjoint de fait à la fin de l'année, remplissez la partie B à la page suivante.","spouse_or_partner"),
        ("deceased-spouse-note","If your spouse or common-law partner died at any time during the year, complete Part A as if you were single." if en else "Si votre époux ou conjoint de fait est décédé au cours de l'année, remplissez la partie A comme si vous étiez célibataire.","spouse_deceased"),)
    for key,rule_text,condition in conditions:
        rules.append({"rule_id":f"T2203:{edition_id}:on428-a-mj-page49:{key}","rule_kind":"eligibility_instruction",
            "rule_text":rule_text,"logic_status":"written_only","extraction_method":"t2203-on428-a-mj-page49-lift-v1",
            "source_page_index":48,"input_field_ids":[],"output_field_ids":[],"evidence":{"condition":condition}})
    return rules


def extract_t2203_on428_a_mj_page50_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map ON428-A MJ Part B's spouse and family-credit cells on PDF page 50."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 ON428-A MJ page-50 extraction requires an official language")
    en=language=="en"
    from .pdf_geometry import read_pdf_geometry

    pages = read_pdf_geometry(pdf_bytes, page_indices=(49,))
    if not pages:
        raise ValueError("T2203 ON428-A MJ page 50 is missing")
    page = pages[0]
    text = " ".join(page.text.split())
    words = [(word.bbox.left, word.bbox.top, word.bbox.right,
              word.bbox.bottom, word.text) for word in page.of_kind("word")]
    title=("Part B – Calculating the credit for individuals with a spouse or common-law partner" if en else
           "Partie B – Calcul du crédit pour les personnes avec un époux ou conjoint de fait")
    text_tokens = set(re.findall(r"[^\W_]+", text.casefold()))
    if not set(re.findall(r"[^\W_]+", title.casefold())) <= text_tokens:
        raise ValueError("T2203 ON428-A MJ page-50 localized heading does not match")
    horizontals, verticals = page.axis_aligned_segments()
    specs=[
        ("21",290.8,372.3,354.,78.,102.,378.,93.,False),
        ("22",290.8,372.3,354.,102.,126.,378.,117.,True),
        ("23",290.8,372.3,354.,126.,150.,378.,141.,True),
        ("24",389.8,471.3,453.,150.,162.,477.,153.,False),
        ("25",290.8,372.3,354.,171.,195.,378.,186.,False),
        ("26",290.8,372.3,354.,195.,219.,378.,210.,True),
        ("27",389.8,471.3,453.,219.,231.,477.,222.,True),
        ("28",389.8,471.3,453.,231.,255.,477.,246.,True),
        ("29",488.8,570.3,552.,264.,276.,576.,267.,False),
        ("30",389.8,471.3,453.,276.,288.,477.,279.,False),
        ("32",389.8,471.3,453.,300.,312.,477.,303.,True),
        ("33",389.8,471.3,453.,321.,333.,477.,324.,False),
        ("34",389.8,471.3,453.,333.,345.,477.,336.,True),
        ("35",389.8,471.3,453.,345.,357.,477.,348.,True),
        ("37",389.8,471.3,453.,369.,381.,477.,372.,True),
        ("38",389.8,471.3,453.,390.,402.,477.,393.,False),
        ("40",389.8,471.3,453.,414.,426.,576.,417.,True),
        ("41",488.8,570.3,552.,426.,450.,576.,441.,True),
    ]
    shifts=({line:0 for line,*_ in specs} if en else {
        "21":9,"22":9,"23":9,"24":9,"25":9,"26":9,"27":9,"28":9,"29":9,
        "30":18,"32":18,"33":18,"34":18,"35":18,"37":18,"38":18,"40":18,"41":18})
    descriptions=({
        "21":"Net income from line 23600 of your spouse's or common-law partner's return (or the amount they would have entered if the instructions on line 23600 said \"if negative, show in brackets\")",
        "22":"Amount from line 21300 of your spouse's or common-law partner's return",
        "23":"Amount of RDSP income repayment included on line 23200 of your spouse's or common-law partner's return",
        "24":"Add lines 21 to 23.","25":"Amount from line 11700 of your spouse's or common-law partner's return",
        "26":"Amount of RDSP income included on line 12500 of your spouse's or common-law partner's return",
        "27":"Line 25 plus line 26","28":"Your spouse's or common-law partner's adjusted net income",
        "29":"Amount from line 5 of the previous page (maximum $875)","30":"Amount from line 13 of the previous page",
        "32":'Line 30 minus line 31 (if negative, enter "0")',"33":"Amount from line 30 above","34":"Amount from line 28 above",
        "35":"Adjusted family net income","37":'Line 35 minus line 36 (if negative, enter "0")',
        "38":"Enter whichever is more: amount from line 32 or line 37.",
        "40":"Line 38 multiplied by the percentage from line 39",
        "41":'Line 29 minus line 40 (if negative, enter "0")',
    } if en else {
        "21":"Revenu net de la ligne 23600 de la déclaration de votre époux ou conjoint de fait (ou le montant qu'il aurait inscrit si les instructions à la ligne 23600 avaient été « si négatif, indiquez le montant entre parenthèses »)",
        "22":"Montant de la ligne 21300 de la déclaration de votre époux ou conjoint de fait",
        "23":"Montant du remboursement d'un REEI inclus à la ligne 23200 de la déclaration de votre époux ou conjoint de fait",
        "24":"Additionnez les lignes 21 à 23.","25":"Montant de la ligne 11700 de la déclaration de votre époux ou conjoint de fait",
        "26":"Montant du revenu d'un REEI inclus à la ligne 12500 de la déclaration de votre époux ou conjoint de fait",
        "27":"Ligne 25 plus ligne 26","28":"Revenu net rajusté de votre époux ou conjoint de fait",
        "29":"Montant de la ligne 5 de la page précédente (maximum 875 $)","30":"Montant de la ligne 13 de la page précédente",
        "32":'Ligne 30 moins ligne 31 (si négatif, inscrivez « 0 »)',"33":"Montant de la ligne 30 ci-dessus","34":"Montant de la ligne 28 ci-dessus",
        "35":"Revenu net familial rajusté","37":'Ligne 35 moins ligne 36 (si négatif, inscrivez « 0 »)',
        "38":"Inscrivez le montant le plus élevé : ligne 32 ou ligne 37.",
        "40":"Ligne 38 multipliée par le pourcentage de la ligne 39",
        "41":'Ligne 29 moins ligne 40 (si négatif, inscrivez « 0 »)',
    })
    out=[]
    for line,bx0,x1,divider,btop,bbottom,mx,my,gutter in specs:
        shift=shifts[line]; x0=bx0+(12. if gutter else 0.); top=btop+shift; bottom=bbottom+shift
        markers=[w for w in words if w[4]==line and abs(w[0]-mx)<.8 and abs(w[1]-(my+shift))<.8]
        covered=x0
        for left,right in sorted((left,right) for y,left,right in horizontals
                                 if abs(y-bottom)<.2 and right>=x0-.7 and left<=x1+.7):
            if left>covered+.8: break
            covered=max(covered,right)
        if len(markers)!=1 or covered<x1-.7 or not any(
                abs(x-divider)<.2 and y0-.2<=top and y1+1.2>=bottom for x,y0,y1 in verticals):
            raise ValueError(f"T2203 ON428-A MJ page-50 line {line} geometry is missing")
        out.append({"field_id":f"T2203:{edition_id}:on428-a-mj:page50:line:{line}:0:decimal",
            "identifier_kind":"line","printed_identifier":line,"section_id":"ON428-A-MJ-LIFT-PART-B",
            "occurrence":0,"value_type":"decimal","description":f"ON428-A MJ line {line}: {descriptions[line]}",
            "page_index":49,"bbox":[x0+.5,top+.5,x1-.5,bottom-.5],"label_bbox":list(map(float,markers[0][:4])),
            "coordinate_space":page.coordinate_space,"extraction_method":"t2203-on428-a-mj-page50-lift-v1",
            "status":"geometry_candidate_review_required","decimal_divider_x":divider,
            "evidence":{"form_section":"ON428-A MJ LIFT Part B","printed_line":line,"cell_rule_y":bottom,
                "cell_x":[x0,x1],"decimal_divider_x":divider,"operator_gutter_excluded":gutter}})
    return out


def extract_t2203_on428_a_mj_page50_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve spouse/family LIFT calculations, constants, and transfer."""
    if language not in {"en","fr"}: raise ValueError("T2203 ON428-A MJ page-50 rules require an official language")
    en=language=="en"; ids={c["printed_identifier"]:c["field_id"] for c in candidates}
    text=({
        "21":"Net income from line 23600 of your spouse's or common-law partner's return (or the amount they would have entered if the instructions on line 23600 said \"if negative, show in brackets\")",
        "22":"Amount from line 21300 of your spouse's or common-law partner's return","23":"Amount of RDSP income repayment included on line 23200 of your spouse's or common-law partner's return",
        "24":"Add lines 21 to 23.","25":"Amount from line 11700 of your spouse's or common-law partner's return",
        "26":"Amount of RDSP income included on line 12500 of your spouse's or common-law partner's return","27":"Line 25 plus line 26",
        "28":'Line 24 minus line 27 (if negative, enter "0")',"29":"Amount from line 5 of the previous page (maximum $875)",
        "30":"Amount from line 13 of the previous page","31":"Individual income threshold","32":'Line 30 minus line 31 (if negative, enter "0")',
        "33":"Amount from line 30 above","34":"Amount from line 28 above","35":"Line 33 plus line 34",
        "36":"Family income threshold","37":'Line 35 minus line 36 (if negative, enter "0")',
        "38":"Enter whichever is more: amount from line 32 or line 37.","39":"Applicable rate","40":"Line 38 multiplied by the percentage from line 39",
        "41":'Line 29 minus line 40 (if negative, enter "0")',
        "transfer":"Enter this amount on line 62140 of Form ON428MJ in Part 4 of your Form T2203.",
    } if en else {
        "21":"Revenu net de la ligne 23600 de la déclaration de votre époux ou conjoint de fait (ou le montant qu'il aurait inscrit si les instructions à la ligne 23600 avaient été « si négatif, indiquez le montant entre parenthèses »)",
        "22":"Montant de la ligne 21300 de la déclaration de votre époux ou conjoint de fait","23":"Montant du remboursement d'un REEI inclus à la ligne 23200 de la déclaration de votre époux ou conjoint de fait",
        "24":"Additionnez les lignes 21 à 23.","25":"Montant de la ligne 11700 de la déclaration de votre époux ou conjoint de fait",
        "26":"Montant du revenu d'un REEI inclus à la ligne 12500 de la déclaration de votre époux ou conjoint de fait","27":"Ligne 25 plus ligne 26",
        "28":'Ligne 24 moins ligne 27 (si négatif, inscrivez « 0 »)',"29":"Montant de la ligne 5 de la page précédente (maximum 875 $)",
        "30":"Montant de la ligne 13 de la page précédente","31":"Seuil de revenu individuel","32":'Ligne 30 moins ligne 31 (si négatif, inscrivez « 0 »)',
        "33":"Montant de la ligne 30 ci-dessus","34":"Montant de la ligne 28 ci-dessus","35":"Ligne 33 plus ligne 34",
        "36":"Seuil de revenu familial","37":'Ligne 35 moins ligne 36 (si négatif, inscrivez « 0 »)',
        "38":"Inscrivez le montant le plus élevé : ligne 32 ou ligne 37.","39":"Taux applicable","40":"Ligne 38 multipliée par le pourcentage de la ligne 39",
        "41":'Ligne 29 moins ligne 40 (si négatif, inscrivez « 0 »)',
        "transfer":"Inscrivez ce montant à la ligne 62140 du formulaire ON428MJ de la partie 4 de votre formulaire T2203.",
    })
    prior=lambda line:f"T2203:{edition_id}:on428-a-mj:page49:line:{line}:0:decimal"
    defs=[("source21","21",[],["21"],[]),("source22","22",[],["22"],[]),("source23","23",[],["23"],[]),
        ("sum24","24",["21","22","23"],["24"],[]),("source25","25",[],["25"],[]),("source26","26",[],["26"],[]),
        ("sum27","27",["25","26"],["27"],[]),("spouse-adjusted-income28","28",["24","27"],["28"],[]),
        ("source29","29",[prior("5")],["29"],["$875 maximum" if en else "maximum 875 $"]),
        ("source30","30",[prior("13")],["30"],[]),("threshold31","31",[],["32"],["$32,500.00" if en else "32 500,00 $"]),
        ("difference32","32",["30"],["32"],["$32,500.00" if en else "32 500,00 $"]),
        ("source33","33",[],["33"],[]),("source34","34",[],["34"],[]),("sum35","35",["33","34"],["35"],[]),
        ("threshold36","36",[],["37"],["$65,000.00" if en else "65 000,00 $"]),
        ("difference37","37",["35"],["37"],["$65,000.00" if en else "65 000,00 $"]),
        ("greater38","38",["32","37"],["38"],[]),("rate39","39",[],["40"],["5%" if en else "5 %"]),
        ("credit40","40",["38"],["40"],["5%" if en else "5 %"]),("credit41","41",["29","40"],["41"],[]),
        ("transfer41-to-on428-line62","transfer",["41"],[],[])]
    rules=[]
    for key,line,inputs,outputs,constants in defs:
        mapped_inputs=[(value if value.startswith("T2203:") else ids[value]) for value in inputs]
        mapped_outputs=([ids[value] for value in outputs] if key!="transfer41-to-on428-line62" else
                        [f"T2203:{edition_id}:on428mj:page48:line:62:0:decimal"])
        rules.append({"rule_id":f"T2203:{edition_id}:on428-a-mj-page50:{key}","rule_kind":"calculation_instruction",
            "rule_text":text[line],"logic_status":"written_only","extraction_method":"t2203-on428-a-mj-page50-lift-v1",
            "source_page_index":49,"input_field_ids":mapped_inputs,"output_field_ids":mapped_outputs,
            "evidence":{"printed_line":line,"localized_source_text":text[line],"fixed_constants":constants}})
    return rules


def extract_t2203_on_s2_mj_page51_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map Ontario's spouse-transfer schedule amount fields on PDF page 51."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 ON(S2)MJ page-51 extraction requires an official language")
    en=language=="en"
    from .pdf_geometry import read_pdf_geometry

    pages = read_pdf_geometry(pdf_bytes, page_indices=(50,))
    if not pages:
        raise ValueError("T2203 ON(S2)MJ page 51 is missing")
    page = pages[0]
    text = " ".join(page.text.split())
    words = [(word.bbox.left, word.bbox.top, word.bbox.right,
              word.bbox.bottom, word.text) for word in page.of_kind("word")]
    heading=("Ontario Amounts Transferred from your Spouse or Common-Law Partner" if en else
             "Montants de l'Ontario transférés de votre époux ou conjoint de fait")
    text_tokens = set(re.findall(r"[^\W_]+", text.casefold()))
    if not set(re.findall(r"[^\W_]+", heading.casefold())) <= text_tokens:
        raise ValueError("T2203 ON(S2)MJ page-51 localized heading does not match")
    horizontals, verticals = page.axis_aligned_segments()
    specs=[
        ("1",488.8,570.3,552.,216.,240.,576.,231.,False),
        ("2",488.8,570.3,552.,240.,264.,576.,255.,True),
        ("3",488.8,570.3,552.,264.,288.,576.,279.,True),
        ("4",488.8,570.3,552.,288.,300.,576.,291.,True),
        ("5",389.8,471.3,453.,327.,351. if en else 348.,477.,342. if en else 339.,False),
        ("6",290.8,372.3,354.,351. if en else 348.,363. if en else 360.,378.,354. if en else 351.,False),
        ("7",290.8,372.3,354.,363. if en else 360.,375. if en else 372.,378.,366. if en else 363.,True),
        ("8",290.8,372.3,354.,375. if en else 372.,387. if en else 384.,378.,378. if en else 375.,True),
        ("9",389.8,471.3,453.,387. if en else 384.,399. if en else 396.,477.,390. if en else 387.,True),
        ("10",488.8,570.3,552.,411. if en else 408.,423. if en else 420.,576.,414. if en else 411.,True),
        ("11",488.8,570.3,552.,423. if en else 420.,456. if en else 453.,576.,447. if en else 444.,True),
    ]
    descriptions=({
        "1":"Age amount (if your spouse or common-law partner was born in 1960 or earlier): Enter the amount from line 58080 of their Form ON428.",
        "2":"Pension income amount: Enter the amount from line 58360 of their Form ON428 (maximum $1,762).",
        "3":"Disability amount: Enter the amount from line 58440 of their Form ON428.",
        "4":"Add lines 1 to 3.",
        "5":"Spouse's or common-law partner's taxable income: use line 26000 of their return if $52,886 or less; otherwise use line 8 of Form ON428 divided by 5.05%.",
        "6":"Amount from line 58040 of their Form ON428","7":"Amount from line 24 of their Form ON428",
        "8":"Amount from line 58560 of their Form ON428","9":"Add lines 6 to 8.",
        "10":'Spouse\'s or common-law partner\'s adjusted taxable income: line 5 minus line 9 (if negative, enter "0")',
        "11":'Ontario amounts transferred from your spouse or common-law partner: line 4 minus line 10 (if negative, enter "0")',
    } if en else {
        "1":"Montant en raison de l'âge (si votre époux ou conjoint de fait est né en 1960 ou avant) : inscrivez le montant de la ligne 58080 de son formulaire ON428.",
        "2":"Montant pour revenu de pension : inscrivez le montant de la ligne 58360 de son formulaire ON428 (maximum 1 762 $).",
        "3":"Montant pour personnes handicapées : inscrivez le montant de la ligne 58440 de son formulaire ON428.",
        "4":"Additionnez les lignes 1 à 3.",
        "5":"Revenu imposable de votre époux ou conjoint de fait : utilisez la ligne 26000 de sa déclaration si le montant est de 52 886 $ ou moins; sinon, utilisez la ligne 8 du formulaire ON428 divisée par 5,05 %.",
        "6":"Montant de la ligne 58040 de son formulaire ON428","7":"Montant de la ligne 24 de son formulaire ON428",
        "8":"Montant de la ligne 58560 de son formulaire ON428","9":"Additionnez les lignes 6 à 8.",
        "10":'Revenu imposable rajusté de votre époux ou conjoint de fait : ligne 5 moins ligne 9 (si négatif, inscrivez « 0 »)',
        "11":'Montants de l\'Ontario transférés de votre époux ou conjoint de fait : ligne 4 moins ligne 10 (si négatif, inscrivez « 0 »)',
    })
    out=[]
    for line,x0,x1,divider,top,bottom,mx,my,gutter in specs:
        if not en and line in {"1","2","3","4"}:
            top-=3.; bottom-=3.; my-=3.
        x0 += 12. if gutter else 0.
        markers=[w for w in words if w[4]==line and abs(w[0]-mx)<.8 and abs(w[1]-my)<.8]
        covered=x0
        for left,right in sorted((left,right) for y,left,right in horizontals
                                 if abs(y-bottom)<.2 and right>=x0-.7 and left<=x1+.7):
            if left>covered+.8: break
            covered=max(covered,right)
        if len(markers)!=1 or covered<x1-.7 or not any(
                abs(x-divider)<.2 and y0-.2<=top and y1+1.2>=bottom for x,y0,y1 in verticals):
            raise ValueError(f"T2203 ON(S2)MJ page-51 line {line} geometry is missing")
        out.append({"field_id":f"T2203:{edition_id}:on-s2-mj:page51:line:{line}:0:decimal",
            "identifier_kind":"line","printed_identifier":line,"section_id":"ON-S2-MJ-spouse-transfer",
            "occurrence":0,"value_type":"decimal","description":f"ON(S2)MJ line {line}: {descriptions[line]}",
            "page_index":50,"bbox":[x0+.5,top+.5,x1-.5,bottom-.5],"label_bbox":list(map(float,markers[0][:4])),
            "coordinate_space":page.coordinate_space,"extraction_method":"t2203-on-s2-mj-page51-v1",
            "status":"geometry_candidate_review_required","decimal_divider_x":divider,
            "evidence":{"form_section":"ON(S2)MJ Ontario spouse transfer","printed_line":line,
                "cell_rule_y":bottom,"cell_x":[x0,x1],"decimal_divider_x":divider,
                "operator_gutter_excluded":gutter}})
    return out


def extract_t2203_on_s2_mj_page51_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve ON(S2)MJ spouse-transfer sources, conditions, arithmetic, and destination."""
    if language not in {"en","fr"}: raise ValueError("T2203 ON(S2)MJ page-51 rules require an official language")
    en=language=="en"; ids={c["printed_identifier"]:c["field_id"] for c in candidates}
    text=({
        "1":"Age amount","2":"Pension income amount","3":"Disability amount","4":"Add lines 1 to 3.",
        "5":"Spouse's or common-law partner's taxable income","6":"Amount from line 58040 of their Form ON428",
        "7":"Amount from line 24 of their Form ON428","8":"Amount from line 58560 of their Form ON428","9":"Add lines 6 to 8.",
        "10":'Line 5 minus line 9 (if negative, enter "0")',"11":'Line 4 minus line 10 (if negative, enter "0")',
        "transfer":"Enter this amount on line 58640 in the ON column in Part 3 of your Form T2203.",
    } if en else {
        "1":"Montant en raison de l'âge","2":"Montant pour revenu de pension","3":"Montant pour personnes handicapées","4":"Additionnez les lignes 1 à 3.",
        "5":"Revenu imposable de votre époux ou conjoint de fait","6":"Montant de la ligne 58040 de son formulaire ON428",
        "7":"Montant de la ligne 24 de son formulaire ON428","8":"Montant de la ligne 58560 de son formulaire ON428","9":"Additionnez les lignes 6 à 8.",
        "10":'Ligne 5 moins ligne 9 (si négatif, inscrivez « 0 »)',"11":'Ligne 4 moins ligne 10 (si négatif, inscrivez « 0 »)',
        "transfer":"Inscrivez ce montant à la ligne 58640 de la colonne ON de la partie 3 de votre formulaire T2203.",
    })
    definitions=[
        ("source1","1",[],["1"],[]),("source2","2",[],["2"],["$1,762" if en else "1 762 $"]),
        ("source3","3",[],["3"],[]),("sum4","4",["1","2","3"],["4"],[]),
        ("taxable-income5","5",[],["5"],["$52,886" if en else "52 886 $","5.05%" if en else "5,05 %"]),
        ("source6","6",[],["6"],[]),("source7","7",[],["7"],[]),("source8","8",[],["8"],[]),
        ("sum9","9",["6","7","8"],["9"],[]),("adjusted-taxable-income10","10",["5","9"],["10"],[]),
        ("transferable-amount11","11",["4","10"],["11"],[]),("transfer11-to-58640-ON","transfer",["11"],[],[]),
    ]
    rules=[]
    for key,line,inputs,outputs,constants in definitions:
        rules.append({"rule_id":f"T2203:{edition_id}:on-s2-mj-page51:{key}","rule_kind":"calculation_instruction",
            "rule_text":text[line],"logic_status":"written_only","extraction_method":"t2203-on-s2-mj-page51-v1",
            "source_page_index":50,"input_field_ids":[ids[value] for value in inputs],
            "output_field_ids":([ids[value] for value in outputs] if key!="transfer11-to-58640-ON" else
                [f"T2203:{edition_id}:line_column:58640.8:0:decimal"]),
            "condition_text":(("Use the spouse's line 26000 amount when it is $52,886 or less; otherwise divide their Form ON428 line 8 by 5.05%." if en else
                "Utilisez le montant de la ligne 26000 de l'époux si celui-ci est de 52 886 $ ou moins; sinon, divisez le montant de la ligne 8 du formulaire ON428 par 5,05 %.")
                if key=="taxable-income5" else None),
            "evidence":{"printed_line":line,"localized_source_text":text[line],"fixed_constants":constants}})
    return rules


def extract_t2203_nb428_tax_table_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Use PDFPlumber for NB428MJ's bracket table and credit input."""
    return _extract_t2203_nb428_tax_table_pdfplumber(pdf_bytes, edition_id, language)


def extract_t2203_nb428_tax_table_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve NB428MJ's bracket selection and calculation directions."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NB428MJ rule extraction requires an official language")
    if language == "en":
        instructions = ["Enter your taxable income from line 26000 of your return.",
                        "Use the amount from line 1 to complete the appropriate column below.",
                        "Amount from line 1", "Line 2 minus line 3 (cannot be negative)",
                        "Line 4 multiplied by the percentage from line 5", "Line 6 plus line 7"]
        conditions = ["Line 1 is $51,306 or less",
                      "Line 1 is more than $51,306 but not more than $102,614",
                      "Line 1 is more than $102,614 but not more than $190,060",
                      "Line 1 is more than $190,060"]
        thresholds, rates, base = (["0.00", "51,306.00", "102,614.00", "190,060.00"],
                                   ["9.40%", "14%", "16%", "19.50%"],
                                   ["0.00", "4,822.76", "12,005.88", "25,997.24"])
    else:
        instructions = ["Inscrivez votre revenu imposable selon la ligne 26000 de votre déclaration.",
                        "Utilisez le montant de la ligne 1 pour remplir la colonne appropriée ci-dessous.",
                        "Montant de la ligne 1", "Ligne 2 moins ligne 3 (ne peut pas être négatif)",
                        "Ligne 4 multipliée par le pourcentage de la ligne 5", "Ligne 6 plus ligne 7"]
        conditions = ["La ligne 1 est de 51 306 $ ou moins",
                      "La ligne 1 est plus de 51 306 $ mais pas plus que 102 614 $",
                      "La ligne 1 est plus de 102 614 $ mais pas plus que 190 060 $",
                      "La ligne 1 est plus de 190 060 $"]
        thresholds, rates, base = (["0,00", "51 306,00", "102 614,00", "190 060,00"],
                                   ["9,40 %", "14 %", "16 %", "19,50 %"],
                                   ["0,00", "4 822,76", "12 005,88", "25 997,24"])
    by_key = {(c["occurrence"], c["printed_identifier"]): c["field_id"] for c in candidates
              if c["identifier_kind"] == "worksheet_step"}
    line1 = next(c["field_id"] for c in candidates if c["printed_identifier"] == "1")
    rules: list[dict[str, Any]] = []
    def add(key: str, source: str, inputs: list[str], outputs: list[str], condition: str | None = None,
            constants: list[str] | None = None) -> None:
        rules.append({"rule_id": f"T2203:{edition_id}:nb428mj-tax-table:{key}",
                      "rule_kind": "calculation_instruction", "rule_text": source,
                      "logic_status": "written_only", "extraction_method": "t2203-nb428mj-tax-table-page38-v1",
                      "source_page_index": 37, "input_field_ids": inputs, "output_field_ids": outputs,
                      "condition_text": condition,
                      "evidence": {"localized_source_text": source, "fixed_constants": constants or []}})
    add("line1-source", instructions[0], [], [line1])
    add("line1-select-bracket", instructions[1], [line1], [by_key[(col, "2")] for col in range(4)],
        condition="; ".join(conditions))
    for col, condition in enumerate(conditions):
        add(f"bracket{col+1}:step2-source", instructions[2], [line1], [by_key[(col, "2")]], condition)
        add(f"bracket{col+1}:step4-difference", instructions[3], [by_key[(col, "2")]],
            [by_key[(col, "4")]], condition, [thresholds[col]])
        add(f"bracket{col+1}:step6-rate", instructions[4], [by_key[(col, "4")]],
            [by_key[(col, "6")]], condition, [rates[col]])
        add(f"bracket{col+1}:step8-sum", instructions[5], [by_key[(col, "6")]],
            [by_key[(col, "8")]], condition, [base[col]])
    return rules


def extract_t2203_ns428_adjustment_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map NS428MJ lines 29–33 above its low-income worksheet on page 31."""
    return _extract_t2203_ns428_adjustments_pdfplumber(pdf_bytes, edition_id, language)


def extract_t2203_ns428_adjustment_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve NS428MJ lines 29–33 sources, subtraction and sum directions."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NS428MJ adjustment rules require an official language")
    by_line = {field["printed_identifier"]: field["field_id"] for field in candidates}
    if language == "en":
        source = {"29": "Amount from line 28 of the previous page",
                  "30": "Provincial foreign tax credit (complete Form T2036)",
                  "31": 'Line 29 minus line 30 (if negative, enter "0")',
                  "32": "Nova Scotia research and development tax credit recapture",
                  "33": "Line 31 plus line 32"}
        resident_condition = "Residents of Nova Scotia only"
    else:
        source = {"29": "Montant de la ligne 28 de la page précédente",
                  "30": "Crédit provincial pour impôt étranger (remplissez le formulaire T2036)",
                  "31": 'Ligne 29 moins ligne 30 (si négatif, inscrivez « 0 »)',
                  "32": "Récupération du crédit d'impôt de la Nouvelle-Écosse pour la recherche et le développement",
                  "33": "Ligne 31 plus ligne 32"}
        resident_condition = "Résidents de la Nouvelle-Écosse seulement"
    rules = []

    def add(line: str, key: str, inputs: list[str], outputs: list[str],
            condition: str | None = None) -> None:
        rules.append({"rule_id": f"T2203:{edition_id}:ns428mj-adjustments:{key}",
                      "rule_kind": "calculation_instruction", "rule_text": source[line],
                      "logic_status": "written_only", "extraction_method": "t2203-ns428mj-adjustments-page31-v1",
                      "source_page_index": 30, "input_field_ids": inputs,
                      "output_field_ids": outputs, "condition_text": condition,
                      "evidence": {"form_section": "NS428MJ Part 4", "printed_line": line,
                                   "localized_source_text": source[line]}})
    add("29", "line29-source", [], [by_line["29"]])
    add("30", "line30-foreign-tax-credit", [], [by_line["30"]], resident_condition)
    add("31", "line31-zero-floor", [by_line["29"], by_line["30"]], [by_line["31"]])
    add("32", "line32-recapture-source", [], [by_line["32"]])
    add("33", "line33-sum", [by_line["31"], by_line["32"]], [by_line["33"]])
    return rules


def extract_t2203_ns428_low_income_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map NS428MJ low-income reduction inputs and results on page 31."""
    return _extract_t2203_ns428_low_income_pdfplumber(pdf_bytes, edition_id, language)


def extract_t2203_ns428_low_income_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
    all_candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve NS428MJ low-income sources, fixed constants, and arithmetic."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NS428MJ low-income rules require an official language")
    by_line: dict[str, list[dict[str, Any]]] = {}
    for field in [*candidates, *all_candidates]:
        by_line.setdefault(field["printed_identifier"], []).append(field)
    def field(line: str, occurrence: int = 0) -> str:
        return next(f["field_id"] for f in by_line[line] if f["occurrence"] == occurrence)
    source = {"en": {
        "40":"Amount from line 33 above", "41":"Basic reduction. Claim $300",
        "42":"Reduction for spouse or common-law partner. Claim $300",
        "43":"Reduction for an eligible dependant claimed on line 58160. Claim $300",
        "44":"Add lines 41 to 43 (maximum $600)",
        "45":"Number of dependent children born in 2007 or later, excluding a child claimed on line 43; multiply by $165",
        "46":"Line 44 plus line 45", "47":"Adjusted family income from line 39 above",
        "49":"Line 47 minus the base amount of $15,000; enter zero if negative",
        "51":"Line 49 multiplied by the applicable rate of 5%",
        "52":"Line 46 minus line 51; enter zero if negative",
        "53":"Line 40 minus line 52; enter zero if negative",
        "nonresident":"If not resident of Nova Scotia at year end, enter line 33 on line 53 and continue on line 54",
    }, "fr": {
        "40":"Montant de la ligne 33 ci-dessus", "41":"Réduction de base. Inscrivez 300 $",
        "42":"Réduction pour époux ou conjoint de fait. Inscrivez 300 $",
        "43":"Réduction pour une personne à charge admissible selon la ligne 58160. Inscrivez 300 $",
        "44":"Additionnez les lignes 41 à 43 (maximum 600 $)",
        "45":"Nombre d'enfants à charge nés en 2007 ou après, à l'exclusion d'un enfant demandé à la ligne 43; multipliez par 165 $",
        "46":"Ligne 44 plus ligne 45", "47":"Revenu familial rajusté du montant de la ligne 39 ci-dessus",
        "49":"Ligne 47 moins le montant de base de 15 000 $; inscrivez zéro si négatif",
        "51":"Ligne 49 multipliée par le taux applicable de 5 %",
        "52":"Ligne 46 moins la ligne 51; inscrivez zéro si négatif",
        "53":"Ligne 40 moins la ligne 52; inscrivez zéro si négatif",
        "nonresident":"Si non-résident de la Nouvelle-Écosse à la fin de l'année, inscrivez la ligne 33 à la ligne 53 et continuez à la ligne 54",
    }}[language]
    rules=[]
    def add(key: str, line: str, inputs: list[str], outputs: list[str], constants: list[str] = [], condition: str | None = None):
        rules.append({"rule_id":f"T2203:{edition_id}:ns428mj-low-income:{key}",
            "rule_kind":"calculation_instruction", "rule_text":source[line], "logic_status":"written_only",
            "extraction_method":"t2203-ns428mj-low-income-page31-v1", "source_page_index":30,
            "input_field_ids":inputs,"output_field_ids":outputs,"condition_text":condition,
            "evidence":{"form_section":"NS428MJ low-income tax reduction", "printed_line":line,
                        "localized_source_text":source[line], "fixed_constants":constants}})
    add("line40-source","40",[field("33")],[field("40")])
    for line,box in [("41","61950"),("42","61970"),("43","61990")]:
        inputs = []
        if line == "43":
            claimed_dependant = next((candidate["field_id"] for candidate in all_candidates
                if candidate.get("printed_identifier") == "58160"
                and (candidate.get("evidence", {}).get("jurisdiction_code") == "NS"
                     or candidate.get("evidence", {}).get("jurisdiction_heading") in {
                         "Nova Scotia (NS)", "Nouvelle-Écosse (NS)"})), None)
            if claimed_dependant:
                inputs.append(claimed_dependant)
        add(f"line{line}-claim",line,inputs,[field(line)], ["$300",f"box {box}"])
    add("line44-sum","44",[field("41"),field("42"),field("43")],[field("44")],["$600 maximum"])
    add("line45-count-source","45",[],[field("45",0)],["box 60999"])
    add("line45-child-credit","45",[field("45",0)],[field("45",1)],["$165 per child"])
    add("line46-sum","46",[field("44"),field("45",1)],[field("46")])
    family39 = next(f["field_id"] for f in all_candidates if f.get("extraction_method")=="t2203-ns428mj-family-income-page31-v1" and f["printed_identifier"]=="39")
    add("line47-transfer","47",[family39],[field("47")])
    add("line49-base-zero-floor","49",[field("47")],[field("49")],["$15,000 base amount"])
    add("line51-rate","51",[field("49")],[field("51")],["5%"])
    add("line52-zero-floor","52",[field("46"),field("51")],[field("52")])
    add("line53-zero-floor","53",[field("40"),field("52")],[field("53")])
    add("line53-nonresident-transfer","nonresident",[field("33")],[field("53")],condition=source["nonresident"])
    return rules


def extract_t2203_ns428_page32_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map NS428MJ Part 4 credit inputs and results on PDF page 32."""
    return _extract_t2203_ns428_page32_pdfplumber(pdf_bytes, edition_id, language)


def extract_t2203_ns428_page32_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
    all_candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve NS428MJ lines 54–68 sources, credits, reductions, and transfer."""
    if language not in {"en","fr"}:
        raise ValueError("T2203 NS428MJ page-32 rules require an official language")
    by_line: dict[str,dict[int,str]]={}
    for field in candidates:
        by_line.setdefault(field["printed_identifier"],{})[field["occurrence"]]=field["field_id"]
    source={"en":{
        "54":"Amount from line 53 of the previous page","55source":"Total political contributions made in 2025",
        "55":"Political contributions multiplied by 75%, maximum $750","56":"Line 54 minus line 55; enter zero if negative",
        "57source":"Qualifying food-bank donations also claimed as charitable donations",
        "57":"Residents of Nova Scotia only: qualifying donations multiplied by 25%",
        "58":"Line 56 minus line 57; enter zero if negative","59source":"Cost of shares from Form NSLSV",
        "59":"Share cost multiplied by 20%, maximum $2,000","60":"Line 58 minus line 59; enter zero if negative",
        "61":"Equity tax credit from Form T1285","62":"Line 60 minus line 61; enter zero if negative",
        "63":"Innovation equity tax credit from Form T225","64":"Line 62 minus line 63; enter zero if negative",
        "65":"Venture capital tax credit from Form T224","66":"Line 64 minus line 65; enter zero if negative",
        "67":"Residents born in 1960 or earlier with taxable income below $24,000 may claim $1,000",
        "68":"Line 66 minus line 67; enter zero if negative","transfer":"Enter line 68 on line 3 in Part 5 of Form T2203",
    },"fr":{
        "54":"Montant de la ligne 53 de la page précédente","55source":"Total des contributions politiques versées en 2025",
        "55":"Contributions politiques multipliées par 75 %, maximum 750 $","56":"Ligne 54 moins ligne 55; inscrivez zéro si négatif",
        "57source":"Dons admissibles aux banques alimentaires aussi demandés comme dons de bienfaisance",
        "57":"Résidents de la Nouvelle-Écosse seulement : dons admissibles multipliés par 25 %",
        "58":"Ligne 56 moins ligne 57; inscrivez zéro si négatif","59source":"Coût des actions acquises selon le formulaire NSLSV",
        "59":"Coût des actions multiplié par 20 %, maximum 2 000 $","60":"Ligne 58 moins ligne 59; inscrivez zéro si négatif",
        "61":"Crédit d'impôt du formulaire T1285","62":"Ligne 60 moins ligne 61; inscrivez zéro si négatif",
        "63":"Crédit d'impôt du formulaire T225","64":"Ligne 62 moins ligne 63; inscrivez zéro si négatif",
        "65":"Crédit d'impôt du formulaire T224","66":"Ligne 64 moins ligne 65; inscrivez zéro si négatif",
        "67":"Les résidents nés en 1960 ou avant dont le revenu imposable est inférieur à 24 000 $ peuvent demander 1 000 $",
        "68":"Ligne 66 moins ligne 67; inscrivez zéro si négatif","transfer":"Inscrivez la ligne 68 à la ligne 3 de la partie 5 du formulaire T2203",
    }}[language]
    def field(line:str,occ:int=0)->str:return by_line[line][occ]
    rules=[]
    def add(key:str,line:str,inputs:list[str],outputs:list[str],constants:list[str]|None=None,condition:str|None=None):
        rules.append({"rule_id":f"T2203:{edition_id}:ns428mj-page32:{key}","rule_kind":"calculation_instruction",
            "rule_text":source[line],"logic_status":"written_only","extraction_method":"t2203-ns428mj-page32-v1",
            "source_page_index":31,"input_field_ids":inputs,"output_field_ids":outputs,"condition_text":condition,
            "evidence":{"form_section":"NS428MJ Part 4","printed_line":line,
                "localized_source_text":source[line],"fixed_constants":constants or []}})
    add("line54-transfer","54",[next(f["field_id"] for f in all_candidates if f["printed_identifier"]=="53" and f.get("section_id")=="NS428MJ-low-income-tax-reduction")],[field("54")])
    add("line55-contribution-source","55source",[],[field("55",0)],["box 62100"])
    add("line55-credit","55",[field("55",0)],[field("55",1)],["75%","$750 maximum"])
    add("line56-zero-floor","56",[field("54"),field("55",1)],[field("56")])
    add("line57-donation-source","57source",[],[field("57",0)],["box 62150"])
    add("line57-food-bank-credit","57",[field("57",0)],[field("57",1)],["25%"],source["57"].split(":")[0])
    add("line58-zero-floor","58",[field("56"),field("57",1)],[field("58")])
    add("line59-share-cost-source","59source",[],[field("59",0)])
    add("line59-labour-credit","59",[field("59",0)],[field("59",1)],["20%","$2,000 maximum"])
    add("line60-zero-floor","60",[field("58"),field("59",1)],[field("60")])
    for line,form in [("61","T1285"),("63","T225"),("65","T224")]:
        add(f"line{line}-credit-source",line,[],[field(line)],[f"Form {form}"])
    for line,previous,credit in [("62","60","61"),("64","62","63"),("66","64","65")]:
        add(f"line{line}-zero-floor",line,[field(previous),field(credit)],[field(line)])
    age_condition=("Residents of Nova Scotia; born in 1960 or earlier; taxable income less than $24,000" if language=="en"
                   else "Résidents de la Nouvelle-Écosse; né en 1960 ou avant; revenu imposable inférieur à 24 000 $")
    taxable_income=next(f["field_id"] for f in all_candidates
        if f.get("extraction_method")=="t2203-ns428mj-tax-table-page30-v1"
        and f.get("printed_identifier")=="1")
    add("line67-age-credit","67",[taxable_income],[field("67")],["$1,000"],age_condition)
    add("line68-zero-floor","68",[field("66"),field("67")],[field("68")])
    part5=next(f["field_id"] for f in all_candidates if f["field_id"]==f"T2203:{edition_id}:line:3:0:decimal")
    add("line68-part5-transfer","transfer",[field("68")],[part5])
    return rules


def extract_t2203_nss2mj_page33_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map Nova Scotia spouse-transfer Schedule NS(S2)MJ on page 33."""
    return _extract_t2203_nss2mj_page33_pdfplumber(pdf_bytes, edition_id, language)



def extract_t2203_yt428mj_tax_table_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Use PDFPlumber for YT428MJ's tax table."""
    return _extract_t2203_yt428mj_tax_table_pdfplumber(pdf_bytes, edition_id, language)


def extract_t2203_yt428mj_tax_table_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve Yukon bracket source and arithmetic instructions as written-only rules."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 YT428MJ rule extraction requires an official language")
    en = language == "en"
    conditions = (
        ["Line 1 is $57,375 or less", "Line 1 is more than $57,375 but not more than $114,750",
         "Line 1 is more than $114,750 but not more than $177,882",
         "Line 1 is more than $177,882 but not more than $500,000",
         "Line 1 is more than $500,000"] if en else
        ["La ligne 1 est de 57 375 $ ou moins",
         "La ligne 1 est plus de 57 375 $ mais pas plus que 114 750 $",
         "La ligne 1 est plus de 114 750 $ mais pas plus que 177 882 $",
         "La ligne 1 est plus de 177 882 $ mais pas plus que 500 000 $",
         "La ligne 1 est plus de 500 000 $"])
    constants = (
        {"4": ["0.00", "57,375.00", "114,750.00", "177,882.00", "500,000.00"],
         "6": ["6.4%", "9%", "10.9%", "12.8%", "15%"],
         "8": ["0.00", "3,672.00", "8,835.75", "15,717.14", "56,948.24"]}
        if en else
        {"4": ["0,00", "57 375,00", "114 750,00", "177 882,00", "500 000,00"],
         "6": ["6,4 %", "9 %", "10,9 %", "12,8 %", "15 %"],
         "8": ["0,00", "3 672,00", "8 835,75", "15 717,14", "56 948,24"]})
    by_key = {(c["printed_identifier"], c["occurrence"]): c["field_id"] for c in candidates}
    rules: list[dict[str, Any]] = []
    for col in range(5):
        for step, description in (("4", "Line 2 minus line 3 (cannot be negative)" if en else "Ligne 2 moins ligne 3 (ne peut pas être négatif)"),
                                  ("6", "Line 4 multiplied by the percentage from line 5" if en else "Ligne 4 multipliée par le pourcentage de la ligne 5"),
                                  ("8", "Line 6 plus line 7" if en else "Ligne 6 plus ligne 7")):
            source = description
            previous = {"4": "2", "6": "4", "8": "6"}[step]
            rules.append({
                "rule_id": f"T2203:{edition_id}:yt428mj-tax-table-page89:bracket{col+1}-line{step}",
                "rule_kind": "calculation_instruction", "rule_text": source,
                "logic_status": "written_only", "extraction_method": "t2203-yt428mj-tax-table-page89-v1",
                "source_page_index": 88, "input_field_ids": [by_key[(previous, col)]],
                "output_field_ids": [by_key[(step, col)]],
                "condition_text": conditions[col],
                "evidence": {"localized_source_text": source, "printed_step": step,
                             "bracket": col+1, "bracket_condition": conditions[col],
                             "fixed_constants": [constants[step][col]]},
            })
    return rules


def extract_t2203_yt428mj_page90_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map Yukon Part 4 continuation amount cells, lines 31–48 on PDF page 90."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 YT428MJ page-90 extraction requires an official language")
    en = language == "en"
    from .pdf_geometry import read_pdf_geometry

    pages = read_pdf_geometry(pdf_bytes, page_indices=(89,))
    if not pages:
        raise ValueError("T2203 YT428MJ continuation page 90 is missing")
    page = pages[0]
    text = " ".join(page.text.split())
    if "YT428MJ" not in text or ("Protected B" if en else "Protégé B") not in text:
        raise ValueError("T2203 YT428MJ continuation page heading is missing")
    labels = {
        "31": "Amount from line 30 of the previous page" if en else "Montant de la ligne 30 de la page précédente",
        "32": "YBITC-1" if en else "YBITC-1",
        "33": ("Unused business investment tax credit from your most recent notice of assessment or reassessment" if en else
               "Montant inutilisé du crédit d'impôt pour les placements dans des entreprises selon votre dernier avis de cotisation ou de nouvelle cotisation"),
        "34": "Line 32 plus line 33" if en else "Ligne 32 plus ligne 33",
        "35": "Amount from line 31 above" if en else "Montant de la ligne 31 ci-dessus",
        "36": "Enter whichever is less: amount from line 34 or line 35" if en else "Inscrivez le montant le moins élevé : ligne 34 ou ligne 35",
        "37": "Amount from line 34" if en else "Montant de la ligne 34",
        "38": "Amount from line 36" if en else "Montant de la ligne 36",
        "39": "Line 37 minus line 38" if en else "Ligne 37 moins ligne 38",
        "40": "Amount from line 39 that you want to carry back to 2024" if en else "Montant de la ligne 39 que vous voulez reporter à 2024",
        "41": "Amount from line 39 that you want to carry back to 2023" if en else "Montant de la ligne 39 que vous voulez reporter à 2023",
        "42": "Amount from line 39 that you want to carry back to 2022" if en else "Montant de la ligne 39 que vous voulez reporter à 2022",
        "43": "Line 31 minus line 36" if en else "Ligne 31 moins ligne 36",
        "44": "Yukon First Nations income tax credit" if en else "Crédit d'impôt des Premières Nations du Yukon",
        "45": "Line 43 minus line 44" if en else "Ligne 43 moins ligne 44",
        "46": "Yukon political contributions made in 2025" if en else "Contributions politiques du Yukon versées en 2025",
        "47": "Yukon political contribution tax credit" if en else "Crédit d'impôt du Yukon pour contributions politiques",
        "48": "Enter this amount on line 10 in Part 5 of your Form T2203" if en else "Inscrivez ce montant à la ligne 10 de la partie 5 de votre formulaire T2203",
    }
    text_tokens = set(re.findall(r"[^\W_]+", text.casefold()))
    if any(not all(any(token == source_token if len(token) < 4 else token in source_token
                       for source_token in text_tokens)
                   for token in re.findall(r"[^\W_]+", label.casefold()))
           for label in labels.values()):
        raise ValueError("T2203 YT428MJ page-90 localized line text does not match")
    # line, left, right, divider, EN top/bottom, FR top/bottom, marker x, EN/FR marker y, operator
    specs = [
        ("31",488.75,570.51,552.,39.,51.,33.,45.,576.,42.,36.,False),
        ("32",380.8,462.3,444.,63.,75.,63.,75.,468.,66.,66.,False),
        ("33",380.8,462.3,444.,87.,99.,87.,99.,468.,90.,90.,True),
        ("34",380.8,462.3,444.,99.,111.,99.,111.,468.,102.,102.,True),
        ("35",380.8,462.3,444.,117.,129.,117.,129.,468.,120.,120.,False),
        ("36",488.75,570.3,552.,135.,159.,147.,171.,576.,150.,162.,True),
        ("37",380.8,462.3,444.,186.,198.,198.,210.,468.,189.,201.,False),
        ("38",380.8,462.3,444.,198.,210.,210.,222.,468.,201.,213.,True),
        ("39",380.8,462.3,444.,210.,222.,222.,234.,468.,213.,225.,True),
        ("40",380.8,462.3,444.,237.,249.,252.,264.,468.,240.,255.,False),
        ("41",380.8,462.3,444.,249.,261.,264.,276.,468.,252.,267.,False),
        ("42",380.8,462.3,444.,261.,273.,276.,288.,468.,264.,279.,False),
        ("43",488.75,570.51,552.,285.,297.,303.,315.,576.,288.,306.,True),
        ("44",488.75,570.51,552.,297.,309.,315.,327.,576.,300.,318.,True),
        ("45",488.75,570.51,552.,309.,321.,327.,339.,576.,312.,330.,True),
        ("46",380.8,462.3,444.,321.,333.,339.,351.,468.,324.,342.,False),
        ("47",488.75,570.51,552.,333.,345.,351.,375.,576.,336.,366.,True),
        ("48",488.75,570.51,552.,345.,369.,375.,399.,576.,360.,390.,True),
    ]
    horizontal, vertical = page.axis_aligned_segments()
    words = [(word.bbox.left, word.bbox.top, word.bbox.right,
              word.bbox.bottom, word.text) for word in page.of_kind("word")]
    out: list[dict[str, Any]] = []
    for line, left, right, divider, en_top, en_bottom, fr_top, fr_bottom, marker_x, en_my, fr_my, after_op in specs:
        top, bottom, marker_y = (en_top,en_bottom,en_my) if en else (fr_top,fr_bottom,fr_my)
        x0 = left + (12. if after_op else 0.)
        markers = [w for w in words if w[4] == line and abs(w[0]-marker_x)<1.2
                   and abs(w[1]-marker_y)<1.2]
        covered = x0
        for a,b in sorted((a,b) for y,a,b in horizontal if abs(y-bottom)<.2 and b>=x0-.7 and a<=right+.7):
            if a > covered+.8:
                break
            covered=max(covered,b)
        if len(markers)!=1 or covered<right-.7 or not any(
            abs(x-divider)<.2 and y0-.2<=top and y1+.2>=bottom
            for x,y0,y1 in vertical
        ):
            raise ValueError(f"T2203 YT428MJ continuation line {line} geometry is incomplete")
        out.append({
            "field_id": f"T2203:{edition_id}:yt428mj-page90:line:{line}:0:decimal",
            "identifier_kind": "line", "printed_identifier": line, "occurrence": 0,
            "section_id": "YT428MJ-tax-continuation", "value_type": "decimal",
            "description": f"YT428MJ line {line}: {labels[line]}.", "page_index": 89,
            "bbox": [x0+.5,top+.5,right-.5,bottom-.5],
            "label_bbox": list(map(float,markers[0][:4])),
            "coordinate_space": page.coordinate_space,
            "extraction_method": "t2203-yt428mj-page90-v1",
            "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
            "evidence": {"localized_source_text": labels[line], "printed_line": line,
                         "cell_rule_y": bottom, "cell_x": [x0,right],
                         "decimal_divider_x": divider},
        })
    if len(out) != 18:
        raise ValueError("T2203 YT428MJ page 90 must yield 18 amount cells")
    return out


def extract_t2203_yt428mj_page90_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
    related_candidates: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Preserve Yukon Part 4 continuation instructions and transfer as written-only rules."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 YT428MJ page-90 rule extraction requires an official language")
    en = language == "en"
    by_line = {c["printed_identifier"]: c["field_id"] for c in candidates}
    related_candidates = related_candidates or []
    part5_tax_destination = next((c["field_id"] for c in related_candidates
                                  if c.get("field_id") == f"T2203:{edition_id}:line:10:1:decimal"
                                  and c.get("page_index") == 12), None)
    instructions = (
        [("line31", "Amount from line 30 of the previous page", ["31"], []),
         ("line32", "Enter the tax credit amount from your Certificate YBITC-1.", [], ["32"]),
         ("line33", "Unused business investment tax credit from your most recent notice of assessment or reassessment", [], ["33"]),
         ("line34", "Line 32 plus line 33", ["32","33"], ["34"]),
         ("line35", "Amount from line 31 above", ["31"], ["35"]),
         ("line36", "Enter whichever is less: amount from line 34 or line 35. (maximum $25,000)", ["34","35"], ["36"]),
         ("line37", "Amount from line 34", ["34"], ["37"]),
         ("line38", "Amount from line 36", ["36"], ["38"]),
         ("line39", "Line 37 minus line 38", ["37","38"], ["39"]),
         ("line40-carryback", "Amount from line 39 that you want to carry back to 2024", ["39"], ["40"]),
         ("line41-carryback", "Amount from line 39 that you want to carry back to 2023", ["39"], ["41"]),
         ("line42-carryback", "Amount from line 39 that you want to carry back to 2022", ["39"], ["42"]),
         ("line43", "Line 31 minus line 36", ["31","36"], ["43"]),
         ("line44", "Yukon First Nations income tax credit (complete Form YT432)", [], ["44"]),
         ("line45", "Line 43 minus line 44", ["43","44"], ["45"]),
         ("line46", "Yukon political contributions made in 2025", [], ["46"]),
         ("line47", "Yukon political contribution tax credit (use Worksheet YT428MJ) (maximum $650)", ["46"], ["47"]),
         ("line48", "Line 45 minus line 47 (if negative, enter \"0\") Enter this amount on line 10 in Part 5 of your Form T2203.", ["45","47"], ["48"]) ] if en else
        [("line31", "Montant de la ligne 30 de la page précédente", ["31"], []),
         ("line32", "Inscrivez le montant du crédit d'impôt selon votre certificat YBITC-1.", [], ["32"]),
         ("line33", "Montant inutilisé du crédit d'impôt pour les placements dans des entreprises selon votre dernier avis de cotisation ou de nouvelle cotisation", [], ["33"]),
         ("line34", "Ligne 32 plus ligne 33", ["32","33"], ["34"]),
         ("line35", "Montant de la ligne 31 ci-dessus", ["31"], ["35"]),
         ("line36", "Inscrivez le montant le moins élevé : ligne 34 ou ligne 35. (maximum 25 000 $)", ["34","35"], ["36"]),
         ("line37", "Montant de la ligne 34", ["34"], ["37"]),
         ("line38", "Montant de la ligne 36", ["36"], ["38"]),
         ("line39", "Ligne 37 moins ligne 38", ["37","38"], ["39"]),
         ("line40-carryback", "Montant de la ligne 39 que vous voulez reporter à 2024", ["39"], ["40"]),
         ("line41-carryback", "Montant de la ligne 39 que vous voulez reporter à 2023", ["39"], ["41"]),
         ("line42-carryback", "Montant de la ligne 39 que vous voulez reporter à 2022", ["39"], ["42"]),
         ("line43", "Ligne 31 moins ligne 36", ["31","36"], ["43"]),
         ("line44", "Crédit d'impôt des Premières Nations du Yukon (remplissez le formulaire YT432)", [], ["44"]),
         ("line45", "Ligne 43 moins ligne 44", ["43","44"], ["45"]),
         ("line46", "Contributions politiques du Yukon versées en 2025", [], ["46"]),
         ("line47", "Crédit d'impôt du Yukon pour contributions politiques (utilisez la feuille de travail YT428MJ) (maximum 650 $)", ["46"], ["47"]),
         ("line48", "Ligne 45 moins ligne 47 (si négatif, inscrivez « 0 ») Inscrivez ce montant à la ligne 10 de la partie 5 de votre formulaire T2203.", ["45","47"], ["48"]) ]
    )
    rules = []
    for key, source, inputs, outputs in instructions:
        output_ids = [by_line[line] for line in outputs]
        if key == "line48" and part5_tax_destination:
            output_ids.append(part5_tax_destination)
        rules.append({
            "rule_id": f"T2203:{edition_id}:yt428mj-page90:{key}",
            "rule_kind": "calculation_instruction", "rule_text": source,
            "logic_status": "written_only", "extraction_method": "t2203-yt428mj-page90-v1",
            "source_page_index": 89,
            "input_field_ids": [by_line[line] for line in inputs],
            "output_field_ids": output_ids,
            "evidence": {"localized_source_text": source,
                         "printed_lines": outputs, "source_lines": inputs,
                         "transfer_target_field_id": part5_tax_destination if key == "line48" else None,
                         "fixed_constants": (["$25,000"] if key == "line36" and en else
                                             ["25 000 $"] if key == "line36" else
                                             ["$650"] if key == "line47" and en else
                                             ["650 $"] if key == "line47" else [])},
        })
    return rules


def extract_t2203_yts2mj_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map Yukon spouse-transfer Schedule YT(S2)MJ on PDF page 91."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 YT(S2)MJ extraction requires an official language")
    en = language == "en"
    from .pdf_geometry import read_pdf_geometry

    pages = read_pdf_geometry(pdf_bytes, page_indices=(90,))
    if not pages:
        raise ValueError("T2203 YT(S2)MJ page 91 is missing")
    page = pages[0]
    text = " ".join(page.text.split())
    title = "Schedule YT(S2)MJ" if en else "Annexe YT(S2)MJ"
    if title not in text or ("Protected B" if en else "Protégé B") not in text:
        raise ValueError("T2203 YT(S2)MJ localized heading is missing")
    labels = {
        "1": "line 58080" if en else "ligne 58080",
        "2": "line 58189" if en else "ligne 58189",
        "3": "line 58360" if en else "ligne 58360",
        "4": "line 58440" if en else "ligne 58440",
        "5": ("territorial amount designated to you from their forms T2202, TL11A, or TL11C" if en else
              "montant territorial qui vous est désigné selon ses formulaires T2202, TL11A ou TL11C"),
        "6": "Add lines 1 to 5" if en else "Additionnez les lignes 1 à 5",
        "7": "Spouse's or common-law partner's taxable income" if en else
             "Revenu imposable de votre époux ou conjoint de fait",
        "8": "line 58040" if en else "ligne 58040",
        "9": "line 24 of their Form YT428" if en else "ligne 24 de son formulaire YT428",
        "10": "line 58560" if en else "ligne 58560",
        "11": "Add lines 8 to 10" if en else "Additionnez les lignes 8 à 10",
        "12": "Line 7 minus line 11" if en else "Ligne 7 moins ligne 11",
        "13": "Line 6 minus line 12" if en else "Ligne 6 moins ligne 12",
    }
    text_tokens = set(re.findall(r"[^\W_]+", text.casefold()))
    if any(not all(any(token == source_token if len(token) < 4 else token in source_token
                       for source_token in text_tokens)
                   for token in re.findall(r"[^\W_]+", label.casefold()))
           for label in labels.values()):
        raise ValueError("T2203 YT(S2)MJ localized line text does not match")
    # line id, cell x0/x1/divider, EN y0/y1, FR y0/y1, marker x/y EN/y FR, operator
    specs = [
        ("1",488.75,570.3,552.,213.,237.,213.,237.,576.,228.,228.,False),
        ("2",488.75,570.3,552.,237.,261.,237.,261.,576.,252.,252.,True),
        ("3",488.75,570.3,552.,261.,285.,261.,285.,576.,276.,276.,True),
        ("4",488.75,570.3,552.,285.,309.,285.,309.,576.,300.,300.,True),
        ("5",488.75,570.3,552.,309.,354.,309.,354.,576.,345.,345.,True),
        ("6",488.75,570.3,552.,354.,366.,354.,366.,576.,357.,357.,True),
        ("7-source",233.8,315.2,297.,405.,417.,408.,420.,None,405.,408.,False),
        ("7",389.8,471.3,453.,405.,417.,408.,420.,477.,408.,411.,False),
        ("8",290.8,372.3,354.,417.,429.,420.,432.,378.,420.,423.,False),
        ("9",290.8,372.3,354.,429.,441.,432.,444.,378.,432.,435.,True),
        ("10",290.8,372.3,354.,441.,453.,444.,456.,378.,444.,447.,True),
        ("11",389.8,471.3,453.,453.,465.,456.,468.,477.,456.,459.,True),
        ("12",488.75,570.3,552.,477.,489.,480.,492.,576.,480.,483.,True),
        ("13",488.75,570.3,552.,489.,522.,492.,525.,576.,513.,516.,True),
    ]
    horizontal, vertical = page.axis_aligned_segments()
    words = [(word.bbox.left, word.bbox.top, word.bbox.right,
              word.bbox.bottom, word.text) for word in page.of_kind("word")]
    out=[]
    for line,left,right,divider,en_top,en_bottom,fr_top,fr_bottom,marker_x,en_my,fr_my,after_op in specs:
        top,bottom,marker_y=(en_top,en_bottom,en_my) if en else (fr_top,fr_bottom,fr_my)
        if line=="7-source" and not en:
            left,right,divider=227.8,309.3,291.
        x0=left+(12. if after_op else 0.)
        if marker_x is None:
            candidates=[w for w in words if w[4]==("Amount" if en else "Montant") and abs(w[1]-marker_y)<2]
        else:
            printed=line.removesuffix("-source")
            candidates=[w for w in words if w[4]==printed and abs(w[0]-marker_x)<1.2
                        and abs(w[1]-marker_y)<1.2]
        covered=x0
        for a,b in sorted((a,b) for y,a,b in horizontal if abs(y-bottom)<.2 and b>=x0-.7 and a<=right+.7):
            if a>covered+.8: break
            covered=max(covered,b)
        if len(candidates)!=1 or covered<right-.7 or not any(
            abs(x-divider)<.2 and y0<=top+1.0 and y1+.2>=bottom for x,y0,y1 in vertical
        ):
            raise ValueError(f"T2203 YT(S2)MJ line {line} cell geometry is incomplete")
        printed_id = "7-source" if line=="7-source" else line
        field_id=(f"T2203:{edition_id}:yts2mj:source:yt428-line8:0:decimal" if line=="7-source" else
                  f"T2203:{edition_id}:yts2mj:line:{line}:0:decimal")
        out.append({
            "field_id":field_id,"identifier_kind":"line" if line!="7-source" else "source_amount",
            "printed_identifier":printed_id,"occurrence":0,"section_id":"YT(S2)MJ-spouse-transfer",
            "value_type":"decimal","description":f"YT(S2)MJ {labels.get(line, 'Amount from line 8 of Form YT428' if en else 'Montant de la ligne 8 du formulaire YT428')}.",
            "page_index":90,"bbox":[x0+.5,top+.5,right-.5,bottom-.5],
            "label_bbox":list(map(float,candidates[0][:4])),
            "coordinate_space":page.coordinate_space,
            "extraction_method":"t2203-yts2mj-page91-v1",
            "status":"geometry_candidate_review_required","decimal_divider_x":divider,
            "evidence":{"localized_source_text":labels.get(line, "Amount from line 8 of Form YT428" if en else "Montant de la ligne 8 du formulaire YT428"),
                        "printed_line":printed_id,"cell_rule_y":bottom,"cell_x":[x0,right],
                        "decimal_divider_x":divider,
                        "runtime_anchor_text":("Amount" if en else "Montant") if line=="7-source" else None},
        })
    if len(out)!=14:
        raise ValueError("T2203 YT(S2)MJ must yield 14 writable amount cells")
    return out


def extract_t2203_yts2mj_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
    related_candidates: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Retain Yukon spouse-transfer inputs, conditions and Part 3 destination as written rules."""
    if language not in {"en","fr"}:
        raise ValueError("T2203 YT(S2)MJ rule extraction requires an official language")
    en=language=="en"
    by_line={c["printed_identifier"]:c["field_id"] for c in candidates}
    related_candidates=related_candidates or []
    destination=next((c["field_id"] for c in related_candidates
                      if c.get("field_id")==f"T2203:{edition_id}:line_column:58640.10:0:decimal"
                      and c.get("page_index")==10),None)
    if destination is None:
        raise ValueError("T2203 YT(S2)MJ Part 3 line-58640 destination is missing")
    rows = (
        [("line1","Enter the amount from line 58080 of their Form YT428.",[],["1"]),
         ("line2","Enter the amount from line 58189 of their Form YT428.",[],["2"]),
         ("line3","Enter the amount from line 58360 of their Form YT428. (maximum $2,000)",[],["3"]),
         ("line4","Enter the amount from line 58440 of their Form YT428.",[],["4"]),
         ("line5","Enter the territorial amount designated to you from their forms T2202, TL11A, or TL11C.",[],["5"]),
         ("line6","Add lines 1 to 5",["1","2","3","4","5"],["6"]),
         ("line7-source","Amount from line 8 of their Form YT428",[],["7-source"]),
         ("line7-calculation","If it is more than $57,375, enter the result of the following calculation: Amount from line 8 of their Form YT428 ÷ 6.4% =",["7-source"],["7"]),
         ("line8","Amount from line 58040 of their Form YT428",[],["8"]),
         ("line9","Amount from line 24 of their Form YT428",[],["9"]),
         ("line10","Amount from line 58560 of their Form YT428",[],["10"]),
         ("line11","Add lines 8 to 10",["8","9","10"],["11"]),
         ("line12","Line 7 minus line 11 (if negative, enter \"0\")",["7","11"],["12"]),
         ("line13","Line 6 minus line 12 (if negative, enter \"0\") Enter this amount on line 58640 in the YT column in Part 3 of your Form T2203.",["6","12"],["13"])] if en else
        [("line1","Inscrivez le montant de la ligne 58080 de son formulaire YT428.",[],["1"]),
         ("line2","Inscrivez le montant de la ligne 58189 de son formulaire YT428.",[],["2"]),
         ("line3","Inscrivez le montant de la ligne 58360 de son formulaire YT428. (maximum 2 000 $)",[],["3"]),
         ("line4","Inscrivez le montant de la ligne 58440 de son formulaire YT428.",[],["4"]),
         ("line5","Inscrivez le montant territorial qui vous est désigné selon ses formulaires T2202, TL11A ou TL11C.",[],["5"]),
         ("line6","Additionnez les lignes 1 à 5",["1","2","3","4","5"],["6"]),
         ("line7-source","Montant de la ligne 8 de son formulaire YT428",[],["7-source"]),
         ("line7-calculation","S'il est plus de 57 375 $, inscrivez le résultat du calcul suivant : Montant de la ligne 8 de son formulaire YT428 ÷ 6,4 % =",["7-source"],["7"]),
         ("line8","Montant de la ligne 58040 de son formulaire YT428",[],["8"]),
         ("line9","Montant de la ligne 24 de son formulaire YT428",[],["9"]),
         ("line10","Montant de la ligne 58560 de son formulaire YT428",[],["10"]),
         ("line11","Additionnez les lignes 8 à 10",["8","9","10"],["11"]),
         ("line12","Ligne 7 moins ligne 11 (si négatif, inscrivez « 0 »)",["7","11"],["12"]),
         ("line13","Ligne 6 moins ligne 12 (si négatif, inscrivez « 0 ») Inscrivez ce montant à la ligne 58640 de la colonne YT de la partie 3 de votre formulaire T2203.",["6","12"],["13"])])
    rules=[]
    for key,source,inputs,outputs in rows:
        output_ids=[by_line[x] for x in outputs]
        if key=="line13": output_ids.append(destination)
        fixed=( ["$2,000"] if key=="line3" and en else ["2 000 $"] if key=="line3" else
                ["$57,375","6.4%"] if key=="line7-calculation" and en else
                ["57 375 $","6,4 %"] if key=="line7-calculation" else [])
        rules.append({"rule_id":f"T2203:{edition_id}:yts2mj:{key}","rule_kind":"calculation_instruction",
                      "rule_text":source,"logic_status":"written_only","extraction_method":"t2203-yts2mj-page91-v1",
                      "source_page_index":90,"input_field_ids":[by_line[x] for x in inputs],
                      "output_field_ids":output_ids,"evidence":{"localized_source_text":source,
                      "printed_lines":outputs,"fixed_constants":fixed,
                      "transfer_target_field_id":destination if key=="line13" else None}})
    return rules


def extract_t2203_yts11mj_page92_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map Yukon tuition/education Schedule YT(S11)MJ on PDF page 92."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 YT(S11)MJ extraction requires an official language")
    en = language == "en"
    from .pdf_geometry import read_pdf_geometry

    pages = read_pdf_geometry(pdf_bytes, page_indices=(91,))
    if not pages:
        raise ValueError("T2203 YT(S11)MJ page 92 is missing")
    page = pages[0]
    text = " ".join(page.text.split())
    heading = "Schedule YT(S11)MJ" if en else "Annexe YT(S11)MJ"
    threshold = "$57,375" if en else "57 375 $"
    text_tokens = set(re.findall(r"[^\W_]+", text.casefold()))
    required_tokens = (heading, threshold, "Protected B" if en else "Protégé B")
    if any(not set(re.findall(r"[^\W_]+", value.casefold())) <= text_tokens
           for value in required_tokens):
        raise ValueError("T2203 YT(S11)MJ localized heading or threshold is missing")
    labels = ({
        "1": "Unused tuition, education, and textbook amounts from the 2024 notice of assessment or reassessment",
        "2": "Amount from line 1 of your federal Schedule 11",
        "3": "Amount from line 7 of your federal Schedule 11",
        "4": "Total eligible tuition fees paid for 2025",
        "5": "Total available tuition, education, and textbook amounts; line 1 plus line 4",
        "6-source": "Amount from line 8 of Form YT428MJ in Part 4 of your Form T2203",
        "6": "Amount from line 26000 or the YT428MJ high-income calculation",
        "7": "Subtotal (S11)MJ in the YT column in Part 3 of Form T2203",
        "8": 'Line 6 minus line 7 (if negative, enter "0")',
        "9": "Unused tuition, education, and textbook amounts claimed for 2025; lesser of line 1 or line 8",
        "10": "Line 8 minus line 9",
        "11": "2025 tuition amount; lesser of line 4 or line 10",
        "12": "Yukon tuition, education, and textbook amounts claimed by the student for 2025; line 9 plus line 11",
        "13": "Amount from line 4 above; maximum $5,000",
        "14": "Amount from line 11 above",
        "15": 'Unused territorial tuition amount available to transfer; line 13 minus line 14 (if negative, enter "0")',
        "16": "Yukon tuition amount transferred",
    } if en else {
        "1": "Montants inutilisés des frais de scolarité, du montant relatif aux études et du montant pour manuels selon l'avis de cotisation ou de nouvelle cotisation de 2024",
        "2": "Montant de la ligne 1 de l'annexe 11 fédérale",
        "3": "Montant de la ligne 7 de l'annexe 11 fédérale",
        "4": "Total des frais de scolarité admissibles payés pour 2025",
        "5": "Total disponible des frais de scolarité, du montant relatif aux études et du montant pour manuels; ligne 1 plus ligne 4",
        "6-source": "Montant de la ligne 8 du formulaire YT428MJ à la partie 4 du formulaire T2203",
        "6": "Montant de la ligne 26000 ou calcul de revenu élevé de la feuille YT428MJ",
        "7": "Montant du total partiel (S11)MJ de la colonne YT de la partie 3 du formulaire T2203",
        "8": 'Ligne 6 moins ligne 7 (si négatif, inscrivez « 0 »)',
        "9": "Montants inutilisés des frais de scolarité, du montant relatif aux études et du montant pour manuels demandé pour 2025; montant le moins élevé entre les lignes 1 et 8",
        "10": "Ligne 8 moins ligne 9",
        "11": "Frais de scolarité de 2025; montant le moins élevé entre les lignes 4 et 10",
        "12": "Frais de scolarité, montant relatif aux études et montant pour manuels du Yukon demandés par l'étudiant pour 2025; ligne 9 plus ligne 11",
        "13": "Montant de la ligne 4 ci-dessus; maximum 5 000 $",
        "14": "Montant de la ligne 11 ci-dessus",
        "15": 'Frais de scolarité territoriaux inutilisés disponibles à transférer; ligne 13 moins ligne 14 (si négatif, inscrivez « 0 »)',
        "16": "Frais de scolarité du Yukon transférés",
    })
    required = ("2024 notice of assessment", "line 58560", "line 58600", "YT(S2)MJ") if en else (
        "avis de cotisation", "ligne 58560", "ligne 58600", "YT(S2)MJ")
    if any(not set(re.findall(r"[^\W_]+", phrase.casefold())) <= text_tokens
           for phrase in required):
        raise ValueError("T2203 YT(S11)MJ localized transfer/source text is missing")

    # line, occurrence, x0, x1, divider, English top/bottom/marker,
    # French top/bottom/marker, anchor x (None for source label).
    specs = [
        ("1",0,501.3,570.5,552.,207.,231.,222.,228.,252.,243.,576.),
        ("2",0,389.8,471.3,453.,231.,243.,234.,252.,264.,255.,477.),
        ("3",0,389.8,471.3,453.,243.,255.,246.,264.,276.,267.,477.),
        ("4",0,501.3,570.5,552.,255.,267.,258.,276.,288.,279.,576.),
        ("5",0,501.3,570.5,552.,267.,279.,270.,288.,312.,303.,576.),
        ("6-source",1,224.8,306.3,288.,309.,333.,313.,342.,366.,346.,None),
        ("6",0,389.8,471.3,453.,309.,333.,324.,342.,366.,357.,477.),
        ("7",0,389.8,471.3,453.,333.,345.,336.,366.,390.,381.,477.),
        ("8",0,389.8,471.3,453.,345.,357.,348.,390.,402.,393.,477.),
        ("9",0,501.3,570.5,552.,369.,381.,372.,423.,435.,426.,576.),
        ("10",0,389.8,471.3,453.,381.,393.,384.,435.,447.,438.,477.),
        ("11",0,501.3,570.5,552.,393.,417.,408.,447.,471.,462.,576.),
        ("12",0,501.3,570.5,552.,417.,441.,432.,471.,495.,486.,576.),
        ("13",0,501.3,570.5,552.,486.,498.,489.,549.,561.,552.,576.),
        ("14",0,501.3,570.5,552.,498.,510.,501.,561.,573.,564.,576.),
        ("15",0,501.3,570.5,552.,510.,534.,525.,573.,597.,588.,576.),
        ("16",0,501.3,570.5,552.,549.,573.,564.,612.,636.,627.,576.),
    ]
    horizontal, vertical = page.axis_aligned_segments()
    words = [(word.bbox.left, word.bbox.top, word.bbox.right,
              word.bbox.bottom, word.text) for word in page.of_kind("word")]
    out=[]
    for line,occurrence,x0,x1,divider,en_top,en_bottom,en_marker,fr_top,fr_bottom,fr_marker,marker_x in specs:
        top,bottom,marker_y=(en_top,en_bottom,en_marker) if en else (fr_top,fr_bottom,fr_marker)
        if line=="6-source" and not en:
            x0,x1,divider=230.8,312.3,294.
        if line in {"3","7","8","10"}:
            x0=402.8
        if line=="16":
            x0,x1=489.,570.
        if marker_x is None:
            anchor="Amount" if en else "Montant"
            matches=[w for w in words if w[4]==anchor and abs(w[1]-marker_y)<2]
        else:
            matches=[w for w in words if w[4]==line and abs(w[0]-marker_x)<1.2
                     and abs(w[1]-marker_y)<1.2]
        covered=x0
        for a,b in sorted((a,b) for y,a,b in horizontal if abs(y-bottom)<.2
                          and b>=x0-.8 and a<=x1+.8):
            if a>covered+.8:
                break
            covered=max(covered,b)
        bottom_ok=covered>=x1-.8
        divider_ok=any(abs(x-divider)<.2 and y0<=top+.8 and y1>=bottom-.8
                       for x,y0,y1 in vertical)
        if len(matches)!=1 or not bottom_ok or not divider_ok:
            raise ValueError(f"T2203 YT(S11)MJ line {line} cell geometry is incomplete")
        field_id=(f"T2203:{edition_id}:yts11mj-page92:source:yt428-line8:0:decimal"
                  if line=="6-source" else
                  f"T2203:{edition_id}:yts11mj-page92:line:{line}:0:decimal")
        out.append({
            "field_id":field_id,"identifier_kind":"worksheet_step",
            "printed_identifier":"6" if line=="6-source" else line,
            "occurrence":occurrence,"section_id":"YT(S11)MJ-tuition-education",
            "value_type":"decimal","description":labels[line]+".",
            "page_index":91,"bbox":[x0+.4,top+.4,x1-.4,bottom-.4],
            "label_bbox":list(map(float,matches[0][:4])),
            "coordinate_space":page.coordinate_space,
            "extraction_method":"t2203-yts11mj-page92-v1",
            "status":"geometry_candidate_review_required","decimal_divider_x":divider,
            "evidence":{"localized_source_text":labels[line],"printed_line":line,
                "cell_rule_y":bottom,"cell_x":[x0,x1],"decimal_divider_x":divider,
                "printed_operators_excluded":True,
                "runtime_anchor_text":("Amount" if en else "Montant") if line=="6-source" else None},
        })
    if len(out)!=17 or len({field["field_id"] for field in out})!=17:
        raise ValueError(f"T2203 YT(S11)MJ page 92 expected 17 unique cells, found {len(out)}")
    return out


def extract_t2203_yts11mj_page92_rules(
    edition_id: str, language: str, candidates: Sequence[Mapping[str, Any]],
    related_candidates: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Retain bilingual Yukon tuition sources and transfer instructions as written rules."""
    if language not in {"en","fr"}:
        raise ValueError("T2203 YT(S11)MJ page-92 rules require en or fr")
    en=language=="en"
    by={str(c["printed_identifier"]):str(c["field_id"]) for c in candidates
        if c["page_index"]==91 and c["occurrence"]==0}
    by["6-source"]=next(str(c["field_id"]) for c in candidates if c["field_id"].endswith("source:yt428-line8:0:decimal"))
    related={str(c.get("field_id")) for c in related_candidates}
    line58560=f"T2203:{edition_id}:line_column:58560.10:0:decimal"
    line58600=f"T2203:{edition_id}:line_column:58600.10:0:decimal"
    yts2_line5=f"T2203:{edition_id}:yts2mj:line:5:0:decimal"
    subtotal=f"T2203:{edition_id}:worksheet_result:subtotal_s11mj.10:0:decimal"
    rows=(
        [("line1","Enter your unused federal tuition, education, and textbook amounts from your 2024 notice of assessment or reassessment.",[],["1"],[]),
         ("line2","Enter the amount from line 1 of your federal Schedule 11.",[],["2"],[]),
         ("line3","Enter the amount from line 7 of your federal Schedule 11.",[],["3"],[]),
         ("line4","Total eligible tuition fees paid for 2025",[],["4"],[]),
         ("line4-total","Line 2 plus line 3",["2","3"],["4"],[]),
         ("line5-total","Line 1 plus line 4",["1","4"],["5"],[]),
         ("line6-student","As the student, enter the amount from line 26000 of your return on line 6 if it is $57,375 or less.",[],["6"],["$57,375"]),
         ("line6-high-income","If it is more than $57,375, enter the result of the following calculation: Amount from line 8 of Form YT428MJ in Part 4 of your Form T2203 ÷ 6.4% =",["6-source"],["6"],["$57,375","6.4%"]),
         ("line7","Enter the amount from Subtotal (S11)MJ in the YT column in Part 3 of your Form T2203.",[],["7"],[]),
         ("line8","Line 6 minus line 7 (if negative, enter \"0\")",["6","7"],["8"],[]),
         ("line9","Enter whichever is less: amount from line 1 or line 8.",["1","8"],["9"],[]),
         ("line10","Line 8 minus line 9",["8","9"],["10"],[]),
         ("line11","Enter whichever is less: amount from line 4 or line 10.",["4","10"],["11"],[]),
         ("line12","Line 9 plus line 11",["9","11"],["12"],[]),
         ("student-transfer","If you are the student, enter the amount from line 12 on line 58560 in the YT column in Part 3 of your Form T2203.",["12"],["12"],["line 58560"]),
         ("line13","Amount from line 4 above (maximum $5,000)",["4"],["13"],["$5,000"]),
         ("line14","Amount from line 11 above",["11"],["14"],[]),
         ("line15","Line 13 minus line 14 (if negative, enter \"0\")",["13","14"],["15"],[]),
         ("line16","Enter the territorial amount the student is transferring to a designated individual as shown on their Tuition and Enrolment Certificate (cannot be more than the amount at line 15).",["15"],["16"],[]),
         ("designated-transfer","Enter the amount from line 16 on line 58600 in the YT column in Part 3 of your Form T2203 or on line 5 of your Schedule YT(S2)MJ.",["16"],["16"],["line 58600"])] if en else
        [("line1","Inscrivez votre montant fédéral inutilisé des frais de scolarité, du montant relatif aux études et du montant pour manuels selon votre avis de cotisation ou de nouvelle cotisation de 2024.",[],["1"],[]),
         ("line2","Inscrivez le montant de la ligne 1 de votre annexe 11 fédérale.",[],["2"],[]),
         ("line3","Inscrivez le montant de la ligne 7 de votre annexe 11 fédérale.",[],["3"],[]),
         ("line4","Total des frais de scolarité admissibles payés pour 2025",[],["4"],[]),
         ("line4-total","Ligne 2 plus ligne 3",["2","3"],["4"],[]),
         ("line5-total","Ligne 1 plus ligne 4",["1","4"],["5"],[]),
         ("line6-student","En tant qu'étudiant, inscrivez le montant de la ligne 26000 de votre déclaration à la ligne 6 s'il est de 57 375 $ ou moins.",[],["6"],["57 375 $"]),
         ("line6-high-income","S'il est plus de 57 375 $, inscrivez le résultat du calcul suivant : Montant de la ligne 8 du formulaire YT428MJ de la partie 4 de votre formulaire T2203 ÷ 6,4 % =",["6-source"],["6"],["57 375 $","6,4 %"]),
         ("line7","Inscrivez le montant du total partiel (S11)MJ de la colonne YT de la partie 3 de votre formulaire T2203.",[],["7"],[]),
         ("line8","Ligne 6 moins ligne 7 (si négatif, inscrivez « 0 »)",["6","7"],["8"],[]),
         ("line9","Inscrivez le montant le moins élevé : ligne 1 ou ligne 8.",["1","8"],["9"],[]),
         ("line10","Ligne 8 moins ligne 9",["8","9"],["10"],[]),
         ("line11","Inscrivez le montant le moins élevé : ligne 4 ou ligne 10.",["4","10"],["11"],[]),
         ("line12","Ligne 9 plus ligne 11",["9","11"],["12"],[]),
         ("student-transfer","Si vous êtes l'étudiant, inscrivez le montant de la ligne 12 à la ligne 58560 de la colonne YT de la partie 3 de votre formulaire T2203.",["12"],["12"],["ligne 58560"]),
         ("line13","Montant de la ligne 4 ci-dessus (maximum 5 000 $)",["4"],["13"],["5 000 $"]),
         ("line14","Montant de la ligne 11 ci-dessus",["11"],["14"],[]),
         ("line15","Ligne 13 moins ligne 14 (si négatif, inscrivez « 0 »)",["13","14"],["15"],[]),
         ("line16","Inscrivez le montant territorial que l'étudiant transfère à une personne désignée comme indiqué dans son certificat pour frais de scolarité et d'inscription (ne peut pas dépasser le montant de la ligne 15).",["15"],["16"],[]),
         ("designated-transfer","Inscrivez le montant de la ligne 16 à la ligne 58600 de la colonne YT de la partie 3 de votre formulaire T2203 ou à la ligne 5 de votre annexe YT(S2)MJ.",["16"],["16"],["ligne 58600"])])
    rules=[]
    for key,source,inputs,outputs,constants in rows:
        output_ids=[by[line] for line in outputs]
        input_ids=[by[line] for line in inputs]
        if key=="line7" and subtotal in related: input_ids.append(subtotal)
        if key=="student-transfer" and line58560 in related: output_ids.append(line58560)
        if key=="designated-transfer":
            if line58600 in related: output_ids.append(line58600)
            if yts2_line5 in related: output_ids.append(yts2_line5)
        rules.append({"rule_id":f"T2203:{edition_id}:yts11mj-page92:{key}",
            "rule_kind":"calculation_instruction","rule_text":source,
            "logic_status":"written_only","extraction_method":"t2203-yts11mj-page92-v1",
            "source_page_index":91,"input_field_ids":input_ids,
            "output_field_ids":output_ids,"evidence":{"localized_source_text":source,
                "printed_lines":outputs,"fixed_constants":constants,
                "transfer_target_field_ids":([field_id for field_id in (line58560,line58600,yts2_line5)
                    if field_id in output_ids] if key in {"student-transfer","designated-transfer"} else [])}})
    return rules


def extract_t2203_nts11mj_page96_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map Northwest Territories tuition/education Schedule NT(S11)MJ on page 96."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NT(S11)MJ extraction requires an official language")
    en = language == "en"
    from .pdf_geometry import read_pdf_geometry

    pages = read_pdf_geometry(pdf_bytes, page_indices=(95,))
    if not pages:
        raise ValueError("T2203 NT(S11)MJ page 96 is missing")
    page = pages[0]
    text = " ".join(page.text.split())
    heading = "Schedule NT(S11)MJ" if en else "Annexe NT(S11)MJ"
    threshold = "$51,964" if en else "51 964 $"
    text_tokens = set(re.findall(r"[^\W_]+", text.casefold()))
    required_tokens = (heading, threshold, "Protected" if en else "Protégé",
                       "NT(S2)MJ", "58600", "58560", "5.9%" if en else "5,9 %")
    if any(not set(re.findall(r"[^\W_]+", value.casefold())) <= text_tokens
           for value in required_tokens):
        raise ValueError("T2203 NT(S11)MJ localized heading, source, or transfer text is missing")

    labels = ({
        "1": "Unused tuition and education amounts from the 2024 notice of assessment or reassessment",
        "2": "Amount from line 8 of your federal Schedule 11",
        "3-months": "Number of months from line 32010 of your federal Schedule 11",
        "3": "Number of months from line 32010 multiplied by $120",
        "4-months": "Number of months from line 32020 of your federal Schedule 11",
        "4": "Number of months from line 32020 multiplied by $400",
        "5": "Total 2025 tuition and education amounts; add lines 2 to 4",
        "6": "Total available tuition and education amounts; line 1 plus line 5",
        "7-source": "Amount from line 8 of Form NT428MJ in Part 4 of Form T2203",
        "7": "Student taxable-income amount from line 26000 or the NT428MJ high-income calculation",
        "8": "Subtotal (S11)MJ in the NT column in Part 3 of Form T2203",
        "9": 'Line 7 minus line 8 (if negative, enter "0")',
        "10": "Unused tuition and education amounts claimed for 2025; lesser of line 1 or line 9",
        "11": "Line 9 minus line 10",
        "12": "2025 tuition and education amounts; lesser of line 5 or line 11",
        "13": "Northwest Territories tuition and education amounts claimed by the student for 2025",
        "14": "Amount from line 5 above; maximum $5,000",
        "15": "Amount from line 12 above",
        "16": 'Line 14 minus line 15 (if negative, enter "0")',
        "17": "Northwest Territories tuition and education amounts transferred by the student",
    } if en else {
        "1": "Montants inutilisés des frais de scolarité et du montant relatif aux études selon l'avis de cotisation ou de nouvelle cotisation de 2024",
        "2": "Montant de la ligne 8 de votre annexe 11 fédérale",
        "3-months": "Nombre de mois selon la ligne 32010 de votre annexe 11 fédérale",
        "3": "Nombre de mois selon la ligne 32010 multiplié par 120 $",
        "4-months": "Nombre de mois selon la ligne 32020 de votre annexe 11 fédérale",
        "4": "Nombre de mois selon la ligne 32020 multiplié par 400 $",
        "5": "Total des frais de scolarité et du montant relatif aux études pour 2025; lignes 2 à 4",
        "6": "Total disponible des frais de scolarité et du montant relatif aux études; ligne 1 plus ligne 5",
        "7-source": "Montant de la ligne 8 du formulaire NT428MJ dans la partie 4 du formulaire T2203",
        "7": "Montant du revenu imposable de l'étudiant selon la ligne 26000 ou le calcul de revenu élevé NT428MJ",
        "8": "Montant du total partiel (S11)MJ de la colonne NT de la partie 3 du formulaire T2203",
        "9": 'Ligne 7 moins ligne 8 (si négatif, inscrivez « 0 »)',
        "10": "Montants inutilisés demandés pour 2025; montant le moins élevé entre les lignes 1 et 9",
        "11": "Ligne 9 moins ligne 10",
        "12": "Frais de scolarité et montant relatif aux études de 2025; montant le moins élevé entre les lignes 5 et 11",
        "13": "Frais de scolarité et montant relatif aux études des Territoires du Nord-Ouest demandés par l'étudiant pour 2025",
        "14": "Montant de la ligne 5 ci-dessus; maximum 5 000 $",
        "15": "Montant de la ligne 12 ci-dessus",
        "16": 'Ligne 14 moins ligne 15 (si négatif, inscrivez « 0 »)',
        "17": "Frais de scolarité et montant relatif aux études des Territoires du Nord-Ouest transférés",
    })
    source_phrases = (
        ["Unused tuition and education amounts", "line 32010", "line 32020",
         "Total 2025 tuition and education amounts", "Subtotal (S11)MJ",
         "enter the amount from line 13", "line 4 of your Schedule NT(S2)MJ"] if en else
        ["Montants inutilisés des frais de scolarité", "ligne 32010", "ligne 32020",
         "Total des frais de scolarité", "total partiel (S11)MJ",
         "montant de la ligne 13", "ligne 4 de votre annexe NT(S2)MJ"]
    )
    if any(not set(re.findall(r"[^\W_]+", phrase.casefold())) <= text_tokens
           for phrase in source_phrases):
        raise ValueError("T2203 NT(S11)MJ localized source instructions do not match")

    # key, printed line, occurrence, type, value box, divider, row bounds,
    # printed marker coordinates, and text anchor. French rows have measured offsets.
    specs = [
        ("1","1",0,"decimal",500.8,570.3,552.,213. if en else 222.,237. if en else 246.,576.,228. if en else 237.,"1",228. if en else 237.),
        ("2","2",0,"decimal",401.8,471.3,453.,237. if en else 246.,249. if en else 258.,477.,240. if en else 249.,"2",240. if en else 249.),
        ("3-months","3",1,"integer",285.,312.3,None,297. if en else 315.,309. if en else 327.,None,298.6,"Number" if en else "Nombre",298.6 if en else 316.8),
        ("3","3",0,"decimal",401.8,471.3,453.,297. if en else 315.,309. if en else 327.,477.,300. if en else 318.,"3",300. if en else 318.),
        ("4-months","4",1,"integer",285.,312.3,None,309. if en else 327.,321. if en else 339.,None,310.6,"Number" if en else "Nombre",310.6 if en else 328.8),
        ("4","4",0,"decimal",401.8,471.3,453.,309. if en else 327.,321. if en else 339.,477.,312. if en else 330.,"4",312. if en else 330.),
        ("5","5",0,"decimal",500.8,570.3,552.,321. if en else 351.,333. if en else 363.,576.,324. if en else 354.,"5",324. if en else 354.),
        ("6","6",0,"decimal",500.8,570.3,552.,333. if en else 363.,345. if en else 375.,576.,336. if en else 366.,"6",336. if en else 366.),
        ("7-source","7",1,"decimal",230.8,312.3,294.,387. if en else 417.,399. if en else 429.,None,378.6 if en else 408.6,"Amount" if en else "Montant",378.6 if en else 408.6),
        ("7","7",0,"decimal",401.8,471.3,453.,378. if en else 408.,399. if en else 429.,477.,390. if en else 420.,"7",390. if en else 420.),
        ("8","8",0,"decimal",401.8,471.3,453.,399. if en else 429.,411. if en else 453.,477.,402. if en else 444.,"8",402. if en else 444.),
        ("9","9",0,"decimal",401.8,471.3,453.,411. if en else 453.,423. if en else 465.,477.,414. if en else 456.,"9",414. if en else 456.),
        ("10","10",0,"decimal",500.8,570.3,552.,423. if en else 465.,447. if en else 489.,576.,438. if en else 480.,"10",438. if en else 480.),
        ("11","11",0,"decimal",401.8,471.3,453.,447. if en else 489.,459. if en else 501.,477.,450. if en else 492.,"11",450. if en else 492.),
        ("12","12",0,"decimal",500.8,570.3,552.,459. if en else 501.,483. if en else 525.,576.,474. if en else 516.,"12",474. if en else 516.),
        ("13","13",0,"decimal",500.8,570.3,552.,483. if en else 525.,507. if en else 549.,576.,498. if en else 540.,"13",498. if en else 540.),
        ("14","14",0,"decimal",500.8,570.3,552.,552. if en else 591.,564. if en else 603.,576.,555. if en else 594.,"14",555. if en else 594.),
        ("15","15",0,"decimal",500.8,570.3,552.,564. if en else 603.,576. if en else 615.,576.,567. if en else 606.,"15",567. if en else 606.),
        ("16","16",0,"decimal",500.8,570.3,552.,576. if en else 615.,600. if en else 639.,576.,591. if en else 630.,"16",591. if en else 630.),
        ("17","17",0,"decimal",500.8,570.3,552.,615. if en else 663.,639. if en else 687.,576.,630. if en else 678.,"17",630. if en else 678.),
    ]
    horizontal, vertical = page.axis_aligned_segments()
    words = [(word.bbox.left, word.bbox.top, word.bbox.right,
              word.bbox.bottom, word.text) for word in page.of_kind("word")]
    out=[]
    for key,line,occurrence,value_type,x0,x1,divider,top,bottom,marker_x,marker_y,anchor,anchor_y in specs:
        if marker_x is None:
            matches=[w for w in words if w[4]==anchor and abs(w[1]-anchor_y)<1.2 and w[0]<65]
        else:
            matches=[w for w in words if w[4]==anchor and abs(w[0]-marker_x)<1.2
                     and abs(w[1]-marker_y)<1.2]
        covered=x0
        for a,b in sorted((a,b) for y,a,b in horizontal if abs(y-bottom)<.25 and b>=x0-.8 and a<=x1+.8):
            if a>covered+.8: break
            covered=max(covered,b)
        divider_ok=(True if divider is None else any(abs(x-divider)<.25 and y0<=top+4 and y1>=bottom-.2
                     for x,y0,y1 in vertical))
        if len(matches)!=1 or covered<x1-.8 or not divider_ok:
            raise ValueError(f"T2203 NT(S11)MJ line {key} cell geometry is incomplete")
        field_id=(f"T2203:{edition_id}:nts11mj-page96:source:nt428-line8:0:decimal" if key=="7-source" else
                  f"T2203:{edition_id}:nts11mj:line:{line}:{occurrence}:{value_type}")
        out.append({"field_id":field_id,"identifier_kind":"line_source" if key=="7-source" else "line",
            "printed_identifier":line,"occurrence":occurrence,"section_id":"NT(S11)MJ-tuition-education",
            "value_type":value_type,"description":labels[key]+".","page_index":95,
            "bbox":[x0+.4,top+.4,x1-.4,bottom-.4],"label_bbox":list(map(float,matches[0][:4])),
            "coordinate_space":page.coordinate_space,"extraction_method":"t2203-nts11mj-page96-v1",
            "status":"geometry_candidate_review_required","decimal_divider_x":divider,
            "evidence":{"localized_source_text":labels[key],"printed_line":line,"cell_x":[x0,x1],
                "cell_y":[top,bottom],"decimal_divider_x":divider,"printed_operators_excluded":True,
                "runtime_anchor_text":anchor if key in {"7-source","3-months","4-months"} else None}})
    if len(out)!=20 or len({f["field_id"] for f in out})!=20:
        raise ValueError(f"T2203 NT(S11)MJ page 96 expected 20 unique cells, found {len(out)}")
    return out


def extract_t2203_nts11mj_page96_rules(
    edition_id: str, language: str, candidates: Sequence[Mapping[str, Any]],
    related_candidates: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Retain Northwest Territories tuition sources and transfers as written rules."""
    if language not in {"en","fr"}:
        raise ValueError("T2203 NT(S11)MJ rules require en or fr")
    en=language=="en"
    by={(str(c["printed_identifier"]),int(c["occurrence"])):str(c["field_id"]) for c in candidates}
    source_id=next(str(c["field_id"]) for c in candidates if c["field_id"].endswith("source:nt428-line8:0:decimal"))
    related={str(c.get("field_id")) for c in related_candidates}
    subtotal=f"T2203:{edition_id}:worksheet_result:subtotal_s11mj.11:0:decimal"
    line58560=f"T2203:{edition_id}:line_column:58560.11:0:decimal"
    line58600=f"T2203:{edition_id}:line_column:58600.11:0:decimal"
    nts2_line4=f"T2203:{edition_id}:nts2mj:line:4:0:decimal"
    rows=(
        [("line1","Enter your unused federal tuition, education, and textbook amounts from your 2024 notice of assessment or reassessment.",[],[("1",0)],[]),
         ("line2","Enter the amount from line 8 of your federal Schedule 11.",[],[("2",0)],[]),
         ("line3-months","Number of months from line 32010 of your federal Schedule 11",[],[("3",1)],[]),
         ("line3-calculation","Number of months from line 32010 of your federal Schedule 11 multiplied by $120.",[("3",1)],[("3",0)],["$120"]),
         ("line4-months","Number of months from line 32020 of your federal Schedule 11",[],[("4",1)],[]),
         ("line4-calculation","Number of months from line 32020 of your federal Schedule 11 multiplied by $400.",[("4",1)],[("4",0)],["$400"]),
         ("line5","Add lines 2 to 4.",[("2",0),("3",0),("4",0)],[("5",0)],[]),
         ("line6","Line 1 plus line 5",[("1",0),("5",0)],[("6",0)],[]),
         ("line7-student","As the student, enter the amount from line 26000 of your return on line 7 if it is $51,964 or less.",[],[("7",0)],["$51,964"]),
         ("line7-high-income","If it is more than $51,964, enter the result of the following calculation: Amount from line 8 of Form NT428MJ in Part 4 of your Form T2203 ÷ 5.9% =",[("7-source",1)],[("7",0)],["$51,964","5.9%"]),
         ("line8-source","Enter the amount from Subtotal (S11)MJ of the NT column in Part 3 of your Form T2203.",[],[("8",0)],["Subtotal (S11)MJ"]),
         ("line9","Line 7 minus line 8 (if negative, enter \"0\")",[("7",0),("8",0)],[("9",0)],["0"]),
         ("line10","Enter whichever is less: amount from line 1 or line 9.",[("1",0),("9",0)],[("10",0)],[]),
         ("line11","Line 9 minus line 10",[("9",0),("10",0)],[("11",0)],[]),
         ("line12","Enter whichever is less: amount from line 5 or line 11.",[("5",0),("11",0)],[("12",0)],[]),
         ("line13","Line 10 plus line 12",[("10",0),("12",0)],[("13",0)],[]),
         ("student-transfer","If you are the student, enter the amount from line 13 on line 58560 in the NT column in Part 3 of your Form T2203.",[("13",0)],[("13",0)],["line 58560"]),
         ("line14","Enter the amount from line 5 above (maximum $5,000).",[("5",0)],[("14",0)],["$5,000"]),
         ("line15","Enter the amount from line 12 above.",[("12",0)],[("15",0)],[]),
         ("line16","Line 14 minus line 15 (if negative, enter \"0\")",[("14",0),("15",0)],[("16",0)],["0"]),
         ("line17","Enter the territorial amount transferred by the student as shown on the Tuition and Enrolment Certificate (cannot be more than the amount at line 16).",[("16",0)],[("17",0)],[]),
         ("designated-transfer","Enter the amount from line 17 on line 58600 in the NT column in Part 3 of your Form T2203 or on line 4 of your Schedule NT(S2)MJ.",[("17",0)],[("17",0)],["line 58600","line 4 of Schedule NT(S2)MJ"]) ] if en else
        [("line1","Inscrivez votre montant fédéral inutilisé des frais de scolarité, du montant relatif aux études et du montant pour manuels selon votre avis de cotisation ou de nouvelle cotisation de 2024.",[],[("1",0)],[]),
         ("line2","Inscrivez le montant de la ligne 8 de votre annexe 11 fédérale.",[],[("2",0)],[]),
         ("line3-months","Nombre de mois selon la ligne 32010 de votre annexe 11 fédérale",[],[("3",1)],[]),
         ("line3-calculation","Nombre de mois selon la ligne 32010 de votre annexe 11 fédérale multiplié par 120 $.",[("3",1)],[("3",0)],["120 $"]),
         ("line4-months","Nombre de mois selon la ligne 32020 de votre annexe 11 fédérale",[],[("4",1)],[]),
         ("line4-calculation","Nombre de mois selon la ligne 32020 de votre annexe 11 fédérale multiplié par 400 $.",[("4",1)],[("4",0)],["400 $"]),
         ("line5","Additionnez les lignes 2 à 4.",[("2",0),("3",0),("4",0)],[("5",0)],[]),
         ("line6","Ligne 1 plus ligne 5",[("1",0),("5",0)],[("6",0)],[]),
         ("line7-student","En tant qu'étudiant, inscrivez le montant de la ligne 26000 de votre déclaration à la ligne 7 s'il est de 51 964 $ ou moins.",[],[("7",0)],["51 964 $"]),
         ("line7-high-income","S'il est plus de 51 964 $, inscrivez le résultat du calcul suivant : Montant de la ligne 8 du formulaire NT428MJ dans la partie 4 de votre formulaire T2203 ÷ 5,9 % =",[("7-source",1)],[("7",0)],["51 964 $","5,9 %"]),
         ("line8-source","Inscrivez le montant du total partiel (S11)MJ de la colonne NT de la partie 3 de votre formulaire T2203.",[],[("8",0)],["total partiel (S11)MJ"]),
         ("line9","Ligne 7 moins ligne 8 (si négatif, inscrivez « 0 »)",[("7",0),("8",0)],[("9",0)],["0"]),
         ("line10","Inscrivez le montant le moins élevé : ligne 1 ou ligne 9.",[("1",0),("9",0)],[("10",0)],[]),
         ("line11","Ligne 9 moins ligne 10",[("9",0),("10",0)],[("11",0)],[]),
         ("line12","Inscrivez le montant le moins élevé : ligne 5 ou ligne 11.",[("5",0),("11",0)],[("12",0)],[]),
         ("line13","Ligne 10 plus ligne 12",[("10",0),("12",0)],[("13",0)],[]),
         ("student-transfer","Si vous êtes l'étudiant, inscrivez le montant de la ligne 13 à la ligne 58560 de la colonne NT de la partie 3 de votre formulaire T2203.",[("13",0)],[("13",0)],["ligne 58560"]),
         ("line14","Inscrivez le montant de la ligne 5 ci-dessus (maximum 5 000 $).",[("5",0)],[("14",0)],["5 000 $"]),
         ("line15","Inscrivez le montant de la ligne 12 ci-dessus.",[("12",0)],[("15",0)],[]),
         ("line16","Ligne 14 moins ligne 15 (si négatif, inscrivez « 0 »)",[("14",0),("15",0)],[("16",0)],["0"]),
         ("line17","Inscrivez le montant territorial que l'étudiant transfère à une personne désignée comme indiqué sur son certificat pour frais de scolarité et d'inscription (ne peut pas dépasser le montant de la ligne 16).",[("16",0)],[("17",0)],[]),
         ("designated-transfer","Inscrivez le montant de la ligne 17 à la ligne 58600 de la colonne NT de la partie 3 de votre formulaire T2203 ou à la ligne 4 de votre annexe NT(S2)MJ.",[("17",0)],[("17",0)],["ligne 58600","ligne 4 de l'annexe NT(S2)MJ"]) ]
    )
    rules=[]
    for key,source,inputs,outputs,constants in rows:
        input_ids=([source_id] if key=="line7-high-income" else
                   [by[(line,occ)] for line,occ in inputs])
        output_ids=[by[(line,occ)] for line,occ in outputs]
        if key=="line8-source" and subtotal in related: input_ids.append(subtotal)
        transfer_targets=[]
        if key=="student-transfer" and line58560 in related:
            output_ids.append(line58560); transfer_targets.append(line58560)
        if key=="designated-transfer":
            for target in (line58600,nts2_line4):
                if target in related: output_ids.append(target); transfer_targets.append(target)
        rules.append({"rule_id":f"T2203:{edition_id}:nts11mj-page96:{key}",
            "rule_kind":"transfer_instruction" if key in {"student-transfer","designated-transfer"} else "calculation_instruction",
            "rule_text":source,"logic_status":"written_only","extraction_method":"t2203-nts11mj-page96-v1",
            "source_page_index":95,"input_field_ids":input_ids,"output_field_ids":output_ids,
            "evidence":{"localized_source_text":source,"printed_lines":[line for line,_ in outputs],
                "fixed_constants":constants,"transfer_target_field_ids":transfer_targets}})
    return rules


def extract_t2203_nt428mj_page97_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map writable values in the Northwest Territories NT428MJ worksheet on PDF page 97."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NT428MJ page-97 extraction requires en or fr")
    en = language == "en"
    from .pdf_geometry import read_pdf_geometry

    pages = read_pdf_geometry(pdf_bytes, page_indices=(96,))
    if not pages:
        raise ValueError("T2203 NT428MJ page 97 is missing")
    page = pages[0]
    text = " ".join(page.text.split())
    required = (
        ("Worksheet NT428MJ", "Age amount", "Spouse or common-law partner amount",
         "Amount for an eligible dependant", "Amount for infirm dependants age 18 or older",
         "$5,914 per dependant", "103,702", "$45,522", "58080", "58120", "58160", "58200")
        if en else
        ("Feuille de travail NT428MJ", "Montant en raison de l'âge",
         "Montant pour époux ou conjoint de fait", "Montant pour une personne à charge admissible",
         "Montant pour personnes à charge âgées de 18 ans ou plus ayant une déficience",
         "5 914 $ par personne à charge", "103 702", "45 522", "58080", "58120", "58160", "58200")
    )
    text_tokens = set(re.findall(r"[^\W_]+", text.casefold()))
    if any(not all(any(token == source_token if len(token) < 4 else token in source_token
                       for source_token in text_tokens)
                   for token in re.findall(r"[^\W_]+", part.casefold()))
           for part in required):
        raise ValueError("T2203 NT428MJ page-97 localized worksheet text does not match")
    keep_instruction = "Do not attach it to your return" if en else "Ne le joignez pas à votre déclaration"
    if not all(any(token == source_token if len(token) < 4 else token in source_token
                   for source_token in text_tokens)
               for token in re.findall(r"[^\W_]+", keep_instruction.casefold())):
        raise ValueError("T2203 NT428MJ page-97 keep-for-records instruction is missing")

    # Group, worksheet step, occurrence, amount-cell bounds, row bounds,
    # cents rail, printed marker anchor. Preprinted constants are excluded.
    specs: list[tuple[str, str, int, float, float, float, float, float, float, float, float, float, float]] = [
        ("age", "2", 0, 389.75, 471.25, 201., 213., 204., 216., 453., 477., 203.96, 206.96),
        ("age", "4", 0, 389.75, 471.25, 225., 237., 228., 240., 453., 477., 227.96, 230.96),
        ("age", "6", 0, 389.75, 471.25, 249., 261., 252., 264., 453., 576., 251.96, 254.96),
        ("age", "7", 0, 488.75, 570.25, 261., 282., 264., 285., 552., 576., 272.96, 275.96),
        ("spouse", "2", 0, 488.75, 570.25, 336., 348., 339., 351., 552., 576., 338.96, 341.96),
        ("spouse", "3", 0, 488.75, 570.25, 348., 369., 351., 372., 552., 576., 359.96, 362.96),
        ("eligible", "2", 0, 488.75, 570.25, 423., 435., 426., 438., 552., 576., 425.96, 428.96),
        ("eligible", "3", 0, 488.75, 570.25, 435., 456., 438., 459., 552., 576., 446.96, 449.96),
    ]
    columns = ((290.75, 372.25, 354., 1), (389.75, 471.25, 453., 2),
               (488.75, 570.25, 552., 3))
    for x0, x1, divider, occurrence in columns:
        for step, en_top, en_bottom, fr_top, fr_bottom, en_marker, fr_marker in (
            ("2", 546., 558., 555., 567., 548.96, 556.96),
            ("3", 558., 582., 567., 591., 572.96, 580.96),
            ("4", 582., 606., 591., 615., 596.96, 604.96),
            ("5", 606., 630., 615., 639., 620.96, 628.96),
        ):
            specs.append((f"infirm{occurrence}", step, occurrence, x0, x1,
                          en_top, en_bottom, fr_top, fr_bottom, divider, 576.,
                          en_marker, fr_marker))
    specs.append(("infirm-total", "6", 0, 488.75, 570.25,
                  633., 654., 642., 663., 552., 576., 644.96, 652.96))

    horizontal, vertical = page.axis_aligned_segments()
    words = [(word.bbox.left, word.bbox.top, word.bbox.right,
              word.bbox.bottom, word.text) for word in page.of_kind("word")]
    candidates = []
    for group, step, occurrence, cell_x0, x1, et, eb, ft, fb, divider, marker_x, emy, fmy in specs:
        top, bottom = (et, eb) if en else (ft, fb)
        marker_y = emy if en else fmy
        operator_in_left_edge = (
            (group == "age" and step in {"4", "6", "7"}) or
            group in {"spouse", "eligible"} or
            (group.startswith("infirm") and group != "infirm-total")
        )
        x0 = cell_x0 + (12. if operator_in_left_edge else 0.)
        matches = [word for word in words if word[4] == step and
                   abs(word[0] - marker_x) < 1.2 and abs(word[1] - marker_y) < 1.2]
        covered = x0
        for left, right in sorted((left, right) for y, left, right in horizontal
                                  if abs(y - bottom) < .3 and right >= x0 - .8 and left <= x1 + .8):
            if left > covered + .8:
                break
            covered = max(covered, right)
        divider_ok = any(abs(x - divider) < .3 and y0 <= top + 4 and y1 >= bottom - .2
                          for x, y0, y1 in vertical)
        if len(matches) != 1 or covered < x1 - .8 or not divider_ok:
            raise ValueError(f"T2203 NT428MJ page-97 {group} line {step} cell geometry is incomplete")
        line = {"age": "58080", "spouse": "58120", "eligible": "58160",
                "infirm1": "58200", "infirm2": "58200", "infirm3": "58200",
                "infirm-total": "58200"}[group]
        if group == "age":
            description = (f"NT428MJ age-amount worksheet step {step}." if en else
                           f"Étape {step} de la feuille NT428MJ relative au montant pour l'âge.")
        elif group == "spouse":
            description = (f"NT428MJ spouse amount worksheet step {step}." if en else
                           f"Étape {step} de la feuille NT428MJ relative au montant pour époux ou conjoint de fait.")
        elif group == "eligible":
            description = (f"NT428MJ eligible-dependant worksheet step {step}." if en else
                           f"Étape {step} de la feuille NT428MJ relative au montant pour personne à charge admissible.")
        else:
            description = (f"NT428MJ infirm-dependant {occurrence} worksheet step {step}." if en else
                           f"Étape {step} de la feuille NT428MJ pour la personne à charge ayant une déficience {occurrence}.")
        field_id = f"T2203:{edition_id}:nt428mj-page97:{group}:step:{step}:{occurrence}:decimal"
        candidates.append({
            "field_id": field_id, "identifier_kind": "worksheet_step",
            "printed_identifier": step, "occurrence": occurrence,
            "section_id": f"NT428MJ-{group}", "value_type": "decimal",
            "description": description, "page_index": 96,
            "bbox": [x0 + .5, top + .5, x1 - .5, bottom - .5],
            "label_bbox": list(map(float, matches[0][:4])),
            "coordinate_space": page.coordinate_space,
            "extraction_method": "t2203-nt428mj-page97-v1",
            "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
            "evidence": {"worksheet": "NT428MJ", "worksheet_group": group,
                "printed_line": line, "worksheet_step": step, "occurrence": occurrence,
                "localized_source_text": description, "cell_x": [x0, x1],
                "cell_y": [top, bottom], "decimal_divider_x": divider,
                "preprinted_constants_excluded": True,
                "operator_excluded": group.startswith("infirm") or group == "age"},
        })
    if len(candidates) != 21 or len({candidate["field_id"] for candidate in candidates}) != 21:
        raise ValueError(f"T2203 NT428MJ page 97 expected 21 unique writable cells, found {len(candidates)}")
    return candidates


def extract_t2203_nt428mj_page97_rules(
    edition_id: str, language: str, candidates: Sequence[Mapping[str, Any]],
    related_candidates: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Retain NT428MJ worksheet sources, calculations, branches, and Part 3 transfers."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NT428MJ page-97 rules require en or fr")
    en = language == "en"
    by = {(str(field["section_id"]), str(field["printed_identifier"]), int(field["occurrence"])):
          str(field["field_id"]) for field in candidates}
    def field(group: str, step: str, occurrence: int = 0) -> str:
        return by[(f"NT428MJ-{group}", step, occurrence)]
    related = {str(candidate.get("field_id")) for candidate in related_candidates}
    destinations = {line: f"T2203:{edition_id}:line_column:{line}.11:0:decimal"
                    for line in ("58080", "58120", "58160", "58200")}
    rules = []
    def add(key: str, source: str, inputs: list[str], outputs: list[str], constants: list[str] = (),
            transfer: str | None = None, kind: str = "calculation_instruction") -> None:
        output_ids = list(outputs)
        targets = []
        if transfer is not None and destinations[transfer] in related:
            output_ids.append(destinations[transfer])
            targets.append(destinations[transfer])
        rules.append({"rule_id": f"T2203:{edition_id}:nt428mj-page97:{key}",
            "rule_kind": "transfer_instruction" if kind == "transfer_instruction" else kind,
            "rule_text": source, "logic_status": "written_only",
            "extraction_method": "t2203-nt428mj-page97-v1", "source_page_index": 96,
            "input_field_ids": inputs, "output_field_ids": output_ids,
            "evidence": {"worksheet": "NT428MJ", "localized_source_text": source,
                "fixed_constants": constants, "transfer_target_field_ids": targets}})

    age2, age4, age6, age7 = (field("age", step) for step in ("2", "4", "6", "7"))
    add("age-line2-source", "Enter the amount from line 23600 of your return." if en else
        "Inscrivez le montant de la ligne 23600 de votre déclaration.", [], [age2], ["line 23600"])
    add("age-line4", 'Subtract line 3 from line 2; enter "0" if negative.' if en else
        'Soustrayez la ligne 3 de la ligne 2; inscrivez « 0 » si le résultat est négatif.',
        [age2], [age4], ["line 3: printed $45,522 threshold" if en else "ligne 3 : seuil imprimé de 45 522 $", "0"])
    add("age-line6", "Multiply line 4 by the percentage from line 5." if en else
        "Multipliez la ligne 4 par le pourcentage de la ligne 5.", [age4], [age6], ["15%" if en else "15 %"])
    add("age-line7", 'Subtract line 6 from line 1; enter "0" if negative.' if en else
        'Soustrayez la ligne 6 de la ligne 1; inscrivez « 0 » si le résultat est négatif.',
        [age6], [age7], ["line 1: printed maximum $8,727" if en else "ligne 1 : maximum imprimé de 8 727 $", "0"])
    add("age-low-income-branch", "If line 23600 is $45,522 or less and you were born in 1960 or earlier, enter $8,727." if en else
        "Si la ligne 23600 est de 45 522 $ ou moins et que vous êtes né en 1960 ou avant, inscrivez 8 727 $.",
        [], [], ["$45,522", "$8,727", "born in 1960 or earlier"], "58080", "data_entry_instruction")
    add("age-high-income-branch", 'If line 23600 is $103,702 or more, enter "0".' if en else
        'Si la ligne 23600 est de 103 702 $ ou plus, inscrivez « 0 ».',
        [], [], ["$103,702", "0"], "58080", "data_entry_instruction")
    add("age-transfer", "Enter this amount on line 58080 in the NT column in Part 3." if en else
        "Inscrivez ce montant à la ligne 58080 de la colonne NT de la partie 3.", [age7], [], [], "58080", "transfer_instruction")

    for group, line, french in (("spouse", "58120", "époux ou conjoint de fait"),
                                ("eligible", "58160", "personne à charge admissible")):
        source = "Your spouse's or common-law partner's net income from line 23600 of their return." if group == "spouse" and en else \
                 "Your eligible dependant's net income from line 23600 of their return." if en else \
                 f"Revenu net de votre {french} selon la ligne 23600 de sa déclaration."
        input_id, output_id = field(group, "2"), field(group, "3")
        add(f"{group}-line2-source", "Enter " + source[0].lower() + source[1:] if en else "Inscrivez " + source[0].lower() + source[1:],
            [], [input_id], ["line 23600 source"])
        add(f"{group}-line3", 'Subtract line 2 from line 1; enter "0" if negative.' if en else
            'Soustrayez la ligne 2 de la ligne 1; inscrivez « 0 » si le résultat est négatif.',
            [input_id], [output_id], ["line 1: printed $17,842 base amount" if en else "ligne 1 : montant de base imprimé de 17 842 $", "0"])
        add(f"{group}-transfer", f"Enter this amount on line {line} in the NT column in Part 3." if en else
            f"Inscrivez ce montant à la ligne {line} de la colonne NT de la partie 3.", [output_id], [], [], line, "transfer_instruction")

    for occurrence in (1, 2, 3):
        group = f"infirm{occurrence}"
        line2, line3, line4, line5 = (field(group, step, occurrence) for step in ("2", "3", "4", "5"))
        context = "For each infirm dependant age 18 or older" if en else "Pour chaque personne à charge ayant une déficience âgée de 18 ans ou plus"
        add(f"infirm{occurrence}-line2-source", "Enter the dependant's net income from line 23600 of their return." if en else
            "Inscrivez le revenu net de la personne à charge selon la ligne 23600 de sa déclaration.", [], [line2], ["line 23600"], kind="data_entry_instruction")
        add(f"infirm{occurrence}-line3", 'Subtract line 2 from the $14,305 base amount, up to $5,914; enter "0" if negative.' if en else
            "Soustrayez la ligne 2 du montant de base de 14 305 $, jusqu'à 5 914 $; inscrivez « 0 » si le résultat est négatif.",
            [line2], [line3], ["$14,305", "$5,914 maximum per dependant", "0"])
        add(f"infirm{occurrence}-line4-source", "Enter any amount claimed for this dependant on line 58160 in Part 3." if en else
            "Inscrivez tout montant demandé pour cette personne à charge à la ligne 58160 de la partie 3.",
            [destinations["58160"]] if destinations["58160"] in related else [], [line4], ["line 58160 source"], kind="data_entry_instruction")
        add(f"infirm{occurrence}-line5", 'Subtract line 4 from line 3; enter "0" if negative.' if en else
            'Soustrayez la ligne 4 de la ligne 3; inscrivez « 0 » si le résultat est négatif.',
            [line3, line4], [line5], ["0"])
    total = field("infirm-total", "6")
    add("infirm-line6-sum", "Add the amounts from line 5 of columns 1, 2, and 3." if en else
        "Additionnez les montants de la ligne 5 des colonnes 1, 2 et 3.",
        [field(f"infirm{occurrence}", "5", occurrence) for occurrence in (1, 2, 3)], [total])
    add("infirm-line6-transfer", "Enter this amount on line 58200 in the NT column in Part 3." if en else
        "Inscrivez ce montant à la ligne 58200 de la colonne NT de la partie 3.", [total], [], [], "58200", "transfer_instruction")
    if len(rules) != 27:
        raise ValueError(f"T2203 NT428MJ page 97 expected 27 written-only instructions, found {len(rules)}")
    return rules


def extract_t2203_nt428mj_page98_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map caregiver and disability worksheet values on NT428MJ PDF page 98."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NT428MJ page-98 extraction requires en or fr")
    en = language == "en"
    from .pdf_geometry import read_pdf_geometry

    pages = read_pdf_geometry(pdf_bytes, page_indices=(97,))
    if not pages:
        raise ValueError("T2203 NT428MJ page 98 is missing")
    page = pages[0]
    text = " ".join(page.text.split())
    required = (("Line 58400 – Caregiver amount", "Line 58440 – Disability amount for self",
                 "Line 58480 – Disability amount transferred from a dependant",
                 "line 23600", "line 26000", "Form NT428", "$5,914 per dependant") if en else
                ("Ligne 58400 – Montant pour aidants naturels",
                 "Ligne 58440 – Montant pour personnes handicapées pour soi-même",
                 "Ligne 58480 – Montant pour personnes handicapées transféré d'une personne à charge",
                 "ligne 23600", "ligne 26000", "formulaire NT428", "5 914 $ par personne à charge"))
    text_tokens = set(re.findall(r"[^\W_]+", text.casefold()))
    if any(not set(re.findall(r"[^\W_]+", item.casefold())) <= text_tokens
           for item in required):
        raise ValueError("T2203 NT428MJ page-98 localized worksheet text does not match")

    # group, step, occurrence, value-cell x0/x1, cents rail, EN top/bottom, FR top/bottom,
    # marker x and EN/FR marker y. Fixed bases, thresholds, and rates are excluded.
    specs: list[tuple[str, str, int, float, float, float, float, float, float, float, float, float]] = []
    columns = ((302.8, 372.3, 354.), (401.8, 471.3, 453.), (500.8, 570.5, 552.))
    for occurrence, (x0, x1, divider) in enumerate(columns):
        for step, en_top, en_bottom, fr_top, fr_bottom, en_y, fr_y in (
            ("2", 96., 108., 96., 120., 99., 111.),
            ("3", 108., 132., 120., 144., 123., 135.),
            ("4", 132., 156., 144., 168., 147., 159.),
            ("5", 156., 180., 168., 192., 171., 183.),
        ):
            specs.append(("caregiver", step, occurrence, x0, x1, divider,
                          en_top, en_bottom, fr_top, fr_bottom, 576., en_y, fr_y))
    specs.append(("caregiver", "6", 0, 489., 570., 552., 183., 204., 195., 216., 576., 195., 207.))
    specs.extend([
        ("disability_self", "3", 0, 290.8, 372.3, 354., 285., 309., 297., 321., 378., 300., 312.),
        ("disability_self", "5", 0, 401.8, 471.3, 453., 321., 333., 345., 357., 477., 324., 348.),
        ("disability_self", "6", 0, 500.8, 570.5, 552., 333., 345., 357., 369., 576., 336., 360.),
        ("disability_self", "7", 0, 500.8, 570.5, 552., 345., 366., 369., 390., 576., 357., 381.),
        ("disability_dependant", "3", 0, 290.8, 372.3, 354., 507., 531., 537., 570., 378., 522., 561.),
        ("disability_dependant", "5", 0, 401.8, 471.3, 453., 543., 555., 594., 606., 477., 546., 597.),
        ("disability_dependant", "6", 0, 500.8, 570.5, 552., 555., 567., 606., 618., 576., 558., 609.),
        ("disability_dependant", "7", 0, 500.8, 570.5, 552., 567., 579., 618., 630., 576., 570., 621.),
        ("disability_dependant", "8", 0, 500.8, 570.5, 552., 579., 591., 630., 642., 576., 582., 633.),
        ("disability_dependant", "9", 0, 500.8, 570.5, 552., 591., 603., 642., 654., 576., 594., 645.),
        ("disability_dependant", "10", 0, 500.8, 570.5, 552., 603., 615., 654., 666., 576., 606., 657.),
        ("disability_dependant", "11", 0, 500.8, 570.5, 552., 615., 627., 666., 678., 576., 618., 669.),
        ("disability_dependant", "12", 0, 489., 570., 552., 630., 654., 681., 705., 576., 645., 696.),
    ])

    horizontals, verticals = page.axis_aligned_segments()
    words = [(word.bbox.left, word.bbox.top, word.bbox.right,
              word.bbox.bottom, word.text) for word in page.of_kind("word")]
    candidates = []
    for group, step, occurrence, x0, x1, divider, et, eb, ft, fb, marker_x, emy, fmy in specs:
        top, bottom, marker_y = (et, eb, emy) if en else (ft, fb, fmy)
        marker = [w for w in words if w[4] == step and abs(w[0] - marker_x) < 1.2
                  and abs(w[1] - marker_y) < 1.2]
        lower = any(abs(y - bottom) < .3 and left <= x0 + .8 and right >= x1 - .8
                    for y, left, right in horizontals)
        divider_ok = any(abs(x - divider) < .3 and y0 <= top + 4 and y1 >= bottom - .3
                         for x, y0, y1 in verticals)
        if len(marker) != 1 or not lower or not divider_ok:
            raise ValueError(f"T2203 NT428MJ page-98 {group} step {step}, occurrence {occurrence} geometry is incomplete")
        line = {"caregiver": "58400", "disability_self": "58440",
                "disability_dependant": "58480"}[group]
        source = ({
            "caregiver": "Caregiver amount worksheet",
            "disability_self": "Disability amount for self worksheet",
            "disability_dependant": "Disability amount transferred from a dependant worksheet",
        } if en else {
            "caregiver": "Feuille de travail relative au montant pour aidants naturels",
            "disability_self": "Feuille de travail relative au montant pour personnes handicapées pour soi-même",
            "disability_dependant": "Feuille de travail relative au montant pour personnes handicapées transféré d'une personne à charge",
        })[group]
        field_id = f"T2203:{edition_id}:nt428mj-page98:{group}:step:{step}:{occurrence}:decimal"
        candidates.append({
            "field_id": field_id, "identifier_kind": "worksheet_step",
            "printed_identifier": step, "occurrence": occurrence,
            "section_id": f"NT428MJ-{group}", "value_type": "decimal",
            "description": f"NT428MJ {source}, line {line}, step {step}, occurrence {occurrence + 1}." if en else
                f"NT428MJ, {source.lower()}, ligne {line}, étape {step}, occurrence {occurrence + 1}.",
            "page_index": 97, "bbox": [x0 + .5, top + .5, x1 - .5, bottom - .5],
            "label_bbox": list(map(float, marker[0][:4])),
            "coordinate_space": page.coordinate_space,
            "extraction_method": "t2203-nt428mj-page98-v1",
            "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
            "evidence": {"worksheet": "NT428MJ", "printed_line": line,
                "worksheet_group": group, "worksheet_step": step, "occurrence": occurrence,
                "localized_source_text": source, "cell_x": [x0, x1], "cell_y": [top, bottom],
                "decimal_divider_x": divider, "preprinted_constants_excluded": True,
                "printed_operators_excluded": True},
        })
    if len(candidates) != 26 or len({c["field_id"] for c in candidates}) != 26:
        raise ValueError(f"T2203 NT428MJ page 98 expected 26 unique cells, found {len(candidates)}")
    return candidates


def extract_t2203_nt428mj_page98_rules(
    edition_id: str, language: str, candidates: Sequence[Mapping[str, Any]],
    related_candidates: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Retain bilingual caregiver and disability worksheet directions as written-only rules."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NT428MJ page-98 rules require en or fr")
    en = language == "en"
    by = {(str(c["section_id"]), str(c["printed_identifier"]), int(c["occurrence"])): str(c["field_id"])
          for c in candidates}
    def f(group: str, step: str, occurrence: int = 0) -> str:
        return by[(f"NT428MJ-{group}", step, occurrence)]
    related = {str(c.get("field_id")) for c in related_candidates}
    destinations = {line: f"T2203:{edition_id}:line_column:{line}.11:0:decimal"
                    for line in ("58400", "58440", "58480")}
    rules: list[dict[str, Any]] = []
    def add(key: str, text: str, inputs: Sequence[str] = (), outputs: Sequence[str] = (),
            constants: Sequence[str] = (), transfer: str | None = None) -> None:
        output_ids = list(outputs)
        target_ids = []
        if transfer and destinations[transfer] in related:
            output_ids.append(destinations[transfer]); target_ids.append(destinations[transfer])
        rules.append({"rule_id": f"T2203:{edition_id}:nt428mj-page98:{key}",
            "rule_kind": "transfer_instruction" if transfer else "calculation_instruction",
            "rule_text": text, "logic_status": "written_only",
            "extraction_method": "t2203-nt428mj-page98-v1", "source_page_index": 97,
            "input_field_ids": list(inputs), "output_field_ids": output_ids,
            "evidence": {"worksheet": "NT428MJ", "localized_source_text": text,
                "fixed_constants": list(constants), "transfer_target_field_ids": target_ids}})

    caregiver_source = ("Dependant's net income from line 23600 of their return" if en else
        "Revenu net de la personne à charge selon la ligne 23600 de sa déclaration")
    caregiver_subtract = ('Line 1 minus line 2 (if negative, enter "0")' if en else
        'Ligne 1 moins ligne 2 (si négatif, inscrivez « 0 »)')
    caregiver_claim = ("Amount claimed for this dependant on line 58160 in the NT column in Part 3, if any" if en else
        "Montant demandé pour cette personne à charge à la ligne 58160 dans la colonne NT de la partie 3, si c'est le cas")
    caregiver_allow = ('Allowable amount for this dependant: line 3 minus line 4 (if negative, enter "0")' if en else
        'Montant admissible pour cette personne à charge : ligne 3 moins ligne 4 (si négatif, inscrivez « 0 »)')
    for occ in range(3):
        add(f"caregiver-{occ+1}-income-source", caregiver_source, outputs=[f("caregiver", "2", occ)],
            constants=["line 23600"])
        add(f"caregiver-{occ+1}-line3", caregiver_subtract, [f("caregiver", "2", occ)],
            [f("caregiver", "3", occ)], (["$26,111", "$5,914", "0"] if en else
            ["26 111 $", "5 914 $", "0"]))
        add(f"caregiver-{occ+1}-claim-source", caregiver_claim, outputs=[f("caregiver", "4", occ)],
            constants=["line 58160, NT column, Part 3"])
        add(f"caregiver-{occ+1}-line5", caregiver_allow,
            [f("caregiver", "3", occ), f("caregiver", "4", occ)], [f("caregiver", "5", occ)],
            (["$5,914", "0"] if en else ["5 914 $", "0"]))
    add("caregiver-total", ("Add the amounts from line 5 of columns 1, 2, and 3 (and others, if any)." if en else
        "Additionnez les montants de la ligne 5 des colonnes 1, 2 et 3 (et des autres, s'il y en a)."),
        [f("caregiver", "5", i) for i in range(3)], [f("caregiver", "6")])
    add("caregiver-transfer", ("Enter this amount from on line 58400 in the NT column in Part 3." if en else
        "Inscrivez ce montant à la ligne 58400 de la colonne NT de la partie 3."),
        [f("caregiver", "6")], transfer="58400")

    add("disability-self-expenses-source", ("Total child care and attendant care expenses for you, claimed by you or another person" if en else
        "Total des frais de garde d'enfants et de préposé aux soins pour vous, demandés par vous ou par une autre personne"),
        outputs=[f("disability_self", "3")], constants=["under 18 on December 31, 2025"])
    add("disability-self-line5", ('Line 3 minus line 4 (if negative, enter "0")' if en else
        'Ligne 3 moins ligne 4 (si négatif, inscrivez « 0 »)'), [f("disability_self", "3")],
        [f("disability_self", "5")], (["$3,464", "0"] if en else ["3 464 $", "0"]))
    add("disability-self-line6", ('Line 2 minus line 5 (if negative, enter "0")' if en else
        'Ligne 2 moins ligne 5 (si négatif, inscrivez « 0 »)'), [f("disability_self", "5")],
        [f("disability_self", "6")], (["$5,914", "0"] if en else ["5 914 $", "0"]))
    add("disability-self-line7", ("Line 1 plus line 6" if en else "Ligne 1 plus ligne 6"),
        [f("disability_self", "6")], [f("disability_self", "7")],
        (["$14,469", "$20,383"] if en else ["14 469 $", "20 383 $"]))
    add("disability-self-transfer", ("Enter this amount on line 58440 in the NT column in Part 3." if en else
        "Inscrivez ce montant à la ligne 58440 de la colonne NT de la partie 3."),
        [f("disability_self", "7")], transfer="58440")

    add("disability-dependant-age-condition", ("If the dependant was under 18 years of age on December 31, 2025, complete lines 2 to 12. If the dependant was 18 years of age or older, enter \"0\" on line 6 and continue on line 7." if en else
        "Si la personne à charge avait moins de 18 ans au 31 décembre 2025, remplissez les lignes 2 à 12. Si la personne à charge avait 18 ans ou plus, inscrivez « 0 » à la ligne 6 et continuez à la ligne 7."),
        outputs=[f("disability_dependant", "3")], constants=["under 18 / age 18 or older", "0"])
    add("disability-dependant-expenses-source", ("Total child care and attendant care expenses for this dependant claimed by you or another person" if en else
        "Total des frais de garde d'enfants et de préposé aux soins pour cette personne à charge demandés par vous ou par une autre personne"),
        outputs=[f("disability_dependant", "3")])
    add("disability-dependant-line5", ('Line 3 minus line 4 (if negative, enter "0")' if en else
        'Ligne 3 moins ligne 4 (si négatif, inscrivez « 0 »)'), [f("disability_dependant", "3")],
        [f("disability_dependant", "5")], (["$3,464", "0"] if en else ["3 464 $", "0"]))
    add("disability-dependant-line6", ('Line 2 minus line 5 (if negative, enter "0")' if en else
        'Ligne 2 moins ligne 5 (si négatif, inscrivez « 0 »)'), [f("disability_dependant", "5")],
        [f("disability_dependant", "6")], ["0"])
    add("disability-dependant-line7", ("Line 1 plus line 6" if en else "Ligne 1 plus ligne 6"),
        [f("disability_dependant", "6")], [f("disability_dependant", "7")],
        (["$14,469", "$20,383"] if en else ["14 469 $", "20 383 $"]))
    add("disability-dependant-line8-source", ("Enter the amount from line 28 of the dependant's Form NT428." if en else
        "Inscrivez le montant selon la ligne 28 du formulaire NT428 de la personne à charge."),
        outputs=[f("disability_dependant", "8")], constants=["dependent's Form NT428 line 28"])
    add("disability-dependant-line9", ("Line 7 plus line 8" if en else "Ligne 7 plus ligne 8"),
        [f("disability_dependant", "7"), f("disability_dependant", "8")], [f("disability_dependant", "9")])
    add("disability-dependant-line10-source", ("Dependant's taxable income from line 26000 of their return" if en else
        "Revenu imposable de la personne à charge selon la ligne 26000 de sa déclaration"),
        outputs=[f("disability_dependant", "10")], constants=["line 26000"])
    add("disability-dependant-line11", ('Line 9 minus line 10 (if negative, enter "0")' if en else
        'Ligne 9 moins ligne 10 (si négatif, inscrivez « 0 »)'),
        [f("disability_dependant", "9"), f("disability_dependant", "10")],
        [f("disability_dependant", "11")], ["0"])
    add("disability-dependant-line12", ("Enter whichever is less: amount from line 7 or line 11." if en else
        "Inscrivez le montant le moins élevé : ligne 7 ou ligne 11."),
        [f("disability_dependant", "7"), f("disability_dependant", "11")],
        [f("disability_dependant", "12")])
    add("disability-dependant-transfer", ("Enter the total of allowable amounts claimed for all dependants on line 58480 in the NT column in Part 3." if en else
        "Inscrivez le total des montants admissibles demandés pour toutes les personnes à charge à la ligne 58480 dans la colonne NT de la partie 3."),
        [f("disability_dependant", "12")], transfer="58480")
    if len(rules) != 30:
        raise ValueError(f"T2203 NT428MJ page 98 expected 30 written-only rules, found {len(rules)}")
    return rules


def extract_t2203_nt428mj_page94_dividend_candidate(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map the NT428MJ Part 4 line-13 dividend-credit destination on page 94."""
    return _extract_t2203_nt428mj_page94_dividend_pdfplumber(pdf_bytes, edition_id, language)

def extract_t2203_nt428mj_page99_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map the writable medical, dividend, and political cells on T2203 page 99."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NT428MJ page 99 requires en or fr")
    en = language == "en"
    sections = (
        ("Line ME – Allowable amount of medical expenses for self, spouse or common-law partner, and your dependent children born in 2008 or later",
         "Line 58729 – Allowable amount of medical expenses for other dependants",
         "Line 13 – Northwest Territories dividend tax credit",
         "Line 32 – Northwest Territories political contribution tax credit") if en else
        ("Ligne FM – Montant admissible des frais médicaux pour vous-même, votre époux ou conjoint de fait et vos enfants à charge nés en 2008 ou après",
         "Ligne 58729 – Montant admissible des frais médicaux pour d'autres personnes à charge",
         "Ligne 13 – Crédit d'impôt des Territoires du Nord-Ouest pour dividendes",
         "Ligne 32 – Crédit d'impôt des Territoires du Nord-Ouest pour contributions politiques")
    )
    from .pdf_geometry import read_pdf_geometry

    pages = read_pdf_geometry(pdf_bytes, page_indices=(98,))
    if not pages:
        raise ValueError("T2203 NT428MJ page 99 is missing")
    page = pages[0]
    text = " ".join(page.text.split())
    text_tokens = set(re.findall(r"[^\W_]+", text.casefold()))
    if any(not set(re.findall(r"[^\W_]+", section.casefold())) <= text_tokens
           for section in sections):
        raise ValueError("T2203 NT428MJ page-99 localized headings do not match")
    horizontal, vertical = page.axis_aligned_segments()

    # (section, printed step, occurrence, x0, x1, divider, top, bottom,
    # marker x, marker y EN, marker y FR). Rates and preprinted operands
    # are intentionally absent from the writable cells.
    specs: list[tuple[str, str, int, float, float, float, float, float, float, float, float]] = []
    for step, top, bottom, marker_y in (("1",66.,78.,69.),("2",78.,90.,81.),("3",90.,111.,102.)):
        x0 = 488.75 if step == "1" else 500.75
        specs.append(("medical_me", step, 0, x0,570.51,552.,top,bottom,576.,marker_y,marker_y))
    for occurrence, (x0,x1,divider) in enumerate(((290.75,372.51,354.),(389.75,471.51,453.),(488.75,570.51,552.))):
        for step, base_top, base_bottom, base_marker_y in (("1",183.,195.,186.),("2",195.,219.,210.),("3",219.,243.,234.)):
            shift = 9. if not en and step in {"2", "3"} else 0.
            top, bottom, marker_y = base_top + shift, base_bottom + shift, base_marker_y + shift
            cell_x0 = x0 if step == "1" else x0 + 12.
            french_marker_y = 186. if step == "1" else 219. if step == "2" else 243.
            specs.append(("medical_58729",step,occurrence,cell_x0,x1,divider,top,bottom,576.,base_marker_y,french_marker_y))
    specs.append(("medical_58729","4",0,489.,570.,552.,243. if en else 252.,264. if en else 273.,576.,255. if en else 264.,255. if en else 264.))
    for step, x0,x1,divider,top,bottom,marker_y in (
        ("A",290.75,372.51,354.,309.,321.,312.),("B",302.75,372.51,354.,321.,333.,324.),
        ("C",302.75,372.51,354.,333.,345.,336.),("1",488.75,570.51,552.,321.,333.,324.),
        ("2",500.75,570.51,552.,333.,345.,336.),("3",500.75,570.51,552.,345.,366.,357.)):
        shift = 0. if en else 6.
        specs.append(("dividend",step,0,x0,x1,divider,top+shift,bottom+shift,378. if step in {"A","B","C"} else 576.,marker_y,marker_y+6.))
    for step,top,bottom,marker_y in (("1",462.,474.,465.),("3",486.,498.,489.),
                                     ("5",510.,522.,513.),("7",534.,555.,546.)):
        shift = 0. if en else 9.
        specs.append(("political",step,0,500.75,570.51,552.,top+shift,bottom+shift,576.,marker_y,marker_y+9.))

    words = [(word.bbox.left, word.bbox.top, word.bbox.right,
              word.bbox.bottom, word.text) for word in page.of_kind("word")]
    candidates: list[dict[str, Any]] = []
    for group, step, occurrence, x0,x1,divider,top,bottom,marker_x,marker_en,marker_fr in specs:
        marker_y = marker_en if en else marker_fr
        markers = [w for w in words if w[4] == step and abs(w[0]-marker_x)<1.2 and abs(w[1]-marker_y)<1.2]
        lower = any(abs(y-bottom)<.3 and left<=x0+.8 and right>=x1-.8 for y,left,right in horizontal)
        divider_ok = any(abs(x-divider)<.3 and y0<=top+.8 and y1>=bottom-.3 for x,y0,y1 in vertical)
        if len(markers)!=1 or not lower or not divider_ok:
            raise ValueError(f"T2203 NT428MJ page-99 {group} step {step} occurrence {occurrence} geometry is incomplete")
        section = {"medical_me":"medical_ME", "medical_58729":"medical_58729",
                   "dividend":"dividend_line13", "political":"political_line32"}[group]
        descriptions = {
            "medical_me": ("Allowable medical expenses for self, spouse, and dependent children", "Frais médicaux admissibles pour soi-même, son époux et ses enfants à charge"),
            "medical_58729": ("Allowable medical expenses for other dependants", "Frais médicaux admissibles pour d'autres personnes à charge"),
            "dividend": ("Northwest Territories dividend tax credit worksheet", "Feuille de travail du crédit d'impôt des Territoires du Nord-Ouest pour dividendes"),
            "political": ("Northwest Territories political contribution tax credit worksheet", "Feuille de travail du crédit d'impôt des Territoires du Nord-Ouest pour contributions politiques"),
        }
        field_id = f"T2203:{edition_id}:nt428mj-page99:{group}:{step}:{occurrence}:decimal"
        candidates.append({"field_id":field_id,"identifier_kind":"source_amount" if step in {"A","B"} else "worksheet_step",
            "printed_identifier":step,"section_id":f"NT428MJ-{section}","occurrence":occurrence,
            "value_type":"decimal","description":f"NT428MJ page 99, {descriptions[group][0 if en else 1]}, step {step}, occurrence {occurrence+1}.",
            "page_index":98,"bbox":[x0+.5,top+.5,x1-.5,bottom-.5],"label_bbox":list(map(float,markers[0][:4])),
            "coordinate_space":page.coordinate_space,"extraction_method":"t2203-nt428mj-page99-v1",
            "status":"geometry_candidate_review_required","decimal_divider_x":divider,
            "evidence":{"worksheet":"NT428MJ","worksheet_group":group,"worksheet_step":step,
                "occurrence":occurrence,"localized_heading":sections[0 if group=="medical_me" else 1 if group=="medical_58729" else 2 if group=="dividend" else 3],
                "cell_x":[x0,x1],"cell_y":[top,bottom],"decimal_divider_x":divider,
                "preprinted_constants_excluded":True,"printed_operators_excluded":True}})
    if len(candidates)!=23 or len({c["field_id"] for c in candidates})!=23:
        raise ValueError(f"T2203 NT428MJ page 99 expected 23 unique writable cells, found {len(candidates)}")
    return candidates


def extract_t2203_nt428mj_page99_rules(
    edition_id: str, language: str, candidates: Sequence[Mapping[str, Any]],
    related_candidates: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Retain localized page-99 worksheet directions as written-only evidence."""
    if language not in {"en","fr"}:
        raise ValueError("T2203 NT428MJ page-99 rules require en or fr")
    en=language=="en"
    by={(str(c["section_id"]),str(c["printed_identifier"]),int(c["occurrence"])):str(c["field_id"]) for c in candidates}
    related={str(c.get("field_id")) for c in related_candidates}
    rules=[]
    def add(key: str,text: str,inputs: Sequence[str]=(),outputs: Sequence[str]=(),constants: Sequence[str]=(),target: str|None=None):
        output_ids=list(outputs); targets=[]
        if target and target in related: output_ids.append(target); targets.append(target)
        rules.append({"rule_id":f"T2203:{edition_id}:nt428mj-page99:{key}","rule_kind":"transfer_instruction" if target else "calculation_instruction",
            "rule_text":text,"logic_status":"written_only","extraction_method":"t2203-nt428mj-page99-v1","source_page_index":98,
            "input_field_ids":list(inputs),"output_field_ids":output_ids,"evidence":{"worksheet":"NT428MJ","localized_source_text":text,
                "fixed_constants":list(constants),"transfer_target_field_ids":targets}})
    me=lambda step:by[("NT428MJ-medical_ME",step,0)]
    dep=lambda step,occ:by[("NT428MJ-medical_58729",step,occ)]
    # Source line and threshold are preserved verbatim; calculations are explicitly not executable.
    add("medical-me-source",("Medical expenses from line 33099 of your return" if en else "Frais médicaux selon la ligne 33099 de votre déclaration"),outputs=[me("1")],constants=["line 33099"])
    add("medical-me-threshold",("Enter whichever is less: $2,834 or 3% of the amount on line 23600 of your return." if en else "Inscrivez le montant le moins élevé : 2 834 $ ou 3 % du montant de la ligne 23600 de votre déclaration."),outputs=[me("2")],constants=["$2,834" if en else "2 834 $","3%" if en else "3 %","line 23600"])
    add("medical-me-net",('Line 1 minus line 2 (if negative, enter "0")' if en else 'Ligne 1 moins ligne 2 (si négatif, inscrivez « 0 »)'),[me("1"),me("2")],[me("3")],constants=["0"])
    me_dest=f"T2203:{edition_id}:line_column:ME.11:0:decimal"
    add("medical-me-transfer",("Enter this amount on line ME in the NT column in Part 3." if en else "Inscrivez ce montant à la ligne FM de la colonne NT de la partie 3."),[me("3")],target=me_dest)
    for occ in range(3):
        add(f"medical-dependant-{occ+1}-source",("Medical expenses for other dependant" if en else "Frais médicaux pour une autre personne à charge"),outputs=[dep("1",occ)])
        add(f"medical-dependant-{occ+1}-threshold",("Enter whichever is less: $2,834 or 3% of the dependant's net income from line 23600 of their return." if en else "Inscrivez le montant le moins élevé : 2 834 $ ou 3 % du revenu net de la personne à charge selon la ligne 23600 de sa déclaration."),outputs=[dep("2",occ)],constants=["$2,834" if en else "2 834 $","3%" if en else "3 %","line 23600"])
        add(f"medical-dependant-{occ+1}-net",('Line 1 minus line 2 (if negative, enter "0") (maximum $5,000 per dependant)' if en else 'Ligne 1 moins ligne 2 (si négatif, inscrivez « 0 ») (maximum 5 000 $ par personne à charge)'),[dep("1",occ),dep("2",occ)],[dep("3",occ)],constants=["$5,000" if en else "5 000 $","0"])
    add("medical-dependants-total",("Add the amounts from line 3 of columns 1, 2, and 3 (and others, if any)." if en else "Additionnez les montants de la ligne 3 des colonnes 1, 2 et 3 (et des autres, s'il y en a)."),[dep("3",i) for i in range(3)],[dep("4",0)])
    dep_dest=f"T2203:{edition_id}:line_column:58729.11:0:decimal"
    add("medical-dependants-transfer",("Enter this amount on line 58729 in the NT column in Part 3." if en else "Inscrivez ce montant à la ligne 58729 de la colonne NT de la partie 3."),[dep("4",0)],target=dep_dest)
    div=lambda step:by[("NT428MJ-dividend_line13",step,0)]
    add("dividend-source-A",("Amount from line 12000 of your return" if en else "Montant de la ligne 12000 de votre déclaration"),outputs=[div("A")],constants=["line 12000"])
    add("dividend-source-B",("Amount from line 12010 of your return" if en else "Montant de la ligne 12010 de votre déclaration"),outputs=[div("B")],constants=["line 12010"])
    add("dividend-credit-1",("B Amount from line 12010 of your return – × 6% =" if en else "B Montant de la ligne 12010 de votre déclaration – × 6 % ="),[div("B")],[div("1")],constants=["6%" if en else "6 %"])
    add("dividend-net-C",("Amount A minus amount B" if en else "Montant A moins montant B"),[div("A"),div("B")],[div("C")])
    add("dividend-credit-2",("C Amount A minus amount B = × 11.5% =" if en else "C Montant A moins montant B = × 11,5 % ="),[div("C")],[div("2")],constants=["11.5%" if en else "11,5 %"])
    add("dividend-total",("Line 1 plus line 2" if en else "Ligne 1 plus ligne 2"),[div("1"),div("2")],[div("3")])
    div_dest=f"T2203:{edition_id}:nt428mj-page94:line:13:0:decimal"
    add("dividend-transfer",("Enter this amount on line 13 of Form NT428MJ in Part 4." if en else "Inscrivez ce montant à la ligne 13 du formulaire NT428MJ de la partie 4."),[div("3")],target=div_dest)
    pol=lambda step:by[("NT428MJ-political_line32",step,0)]
    pol_dest=f"T2203:{edition_id}:nt428mj-page94:line:32:0:decimal"
    contribution_source=f"T2203:{edition_id}:nt428mj-page94:line:31:0:decimal"
    contribution_inputs=[contribution_source] if contribution_source in related else []
    add("political-low-contribution",("For contributions of $100 or less, enter the amount of your contributions on line 32" if en else "Si vos contributions sont de 100 $ ou moins, inscrivez ce montant à la ligne 32"),[],[pol_dest],["$100" if en else "100 $"])
    add("political-high-contribution",("For contributions of $900 or more, enter $500 on line 32" if en else "Si vos contributions sont de 900 $ ou plus, inscrivez 500 $ à la ligne 32"),[],[pol_dest],["$900" if en else "900 $","$500" if en else "500 $"])
    add("political-source",("Enter your total political contributions from line 62550 of Form NT428MJ in Part 4." if en else "Inscrivez le total de vos contributions politiques selon la ligne 62550 du formulaire NT428MJ dans la partie 4."),inputs=contribution_inputs,outputs=[pol("1")],constants=["line 62550"])
    add("political-difference",("Line 1 minus line 2 (cannot be negative)" if en else "Ligne 1 moins ligne 2 (ne peut pas être négatif)"),[pol("1")],[pol("3")],constants=["100.00" if en else "100,00","0"])
    add("political-rate",("Line 3 multiplied by the percentage from line 4" if en else "Ligne 3 multipliée par le pourcentage de la ligne 4"),[pol("3")],[pol("5")],constants=["50%" if en else "50 %"])
    add("political-credit",("Line 5 plus line 6" if en else "Ligne 5 plus ligne 6"),[pol("5")],[pol("7")],constants=["100.00" if en else "100,00","$500 maximum" if en else "maximum 500 $"])
    add("political-transfer",("Enter this amount on line 32 of Form NT428MJ in Part 4." if en else "Inscrivez ce montant à la ligne 32 du formulaire NT428MJ dans la partie 4."),[pol("7")],target=pol_dest)
    if len(rules)!=29: raise ValueError(f"T2203 NT428MJ page 99 expected 29 written-only rules, found {len(rules)}")
    return rules


def extract_t2203_nu428mj_page100_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map the four Nunavut progressive-tax columns and their line-9 result (PDF page 100)."""
    return _extract_t2203_nu428mj_page100_pdfplumber(pdf_bytes, edition_id, language)

def extract_t2203_nu428mj_page100_rules(
    edition_id: str, language: str, candidates: Sequence[Mapping[str,Any]],
    related_candidates: Sequence[Mapping[str,Any]],
) -> list[dict[str,Any]]:
    """Retain Nunavut tax-table directions and the Part 5 transfer as written-only evidence."""
    if language not in {"en","fr"}:
        raise ValueError("T2203 NU428MJ page-100 rules require en or fr")
    en=language=="en"
    branches=(
        ["Line 1 is $54,707 or less","Line 1 is more than $54,707 but not more than $109,413",
         "Line 1 is more than $109,413 but not more than $177,881","Line 1 is more than $177,881"] if en else
        ["La ligne 1 est de 54 707 $ ou moins","La ligne 1 est plus de 54 707 $ mais pas plus que 109 413 $",
         "La ligne 1 est plus de 109 413 $ mais pas plus que 177 881 $","La ligne 1 est plus de 177 881 $"])
    descriptions=(
        {"2":"Amount from line 1","4":"Line 2 minus line 3 (cannot be negative)",
         "6":"Line 4 multiplied by the percentage from line 5","8":"Line 6 plus line 7"} if en else
        {"2":"Montant de la ligne 1","4":"Ligne 2 moins ligne 3 (ne peut pas être négatif)",
         "6":"Ligne 4 multipliée par le pourcentage de la ligne 5","8":"Ligne 6 plus ligne 7"})
    constants=(
        {"4":["0.00","54,707.00","109,413.00","177,881.00"],"6":["4%","7%","9%","11.5%"],
         "8":["0.00","2,188.28","6,017.70","12,179.82"]} if en else
        {"4":["0,00","54 707,00","109 413,00","177 881,00"],"6":["4 %","7 %","9 %","11,5 %"],
         "8":["0,00","2 188,28","6 017,70","12 179,82"]})
    by={(str(c["printed_identifier"]),int(c["occurrence"])):str(c["field_id"]) for c in candidates}
    source_line9=("Nunavut tax on taxable income from line 8." if en else
                  "Impôt du Nunavut sur le revenu imposable selon la ligne 8.")
    destination=f"T2203:{edition_id}:line:12:1:decimal"
    related={str(c.get("field_id")) for c in related_candidates}
    rules=[]
    for col,condition in enumerate(branches):
        for step in ("2","4","6","8"):
            source=descriptions[step]
            previous={"2":None,"4":"2","6":"4","8":"6"}[step]
            rules.append({"rule_id":f"T2203:{edition_id}:nu428mj-page100:bracket{col+1}-line{step}",
                "rule_kind":"calculation_instruction","rule_text":source,"logic_status":"written_only",
                "extraction_method":"t2203-nu428mj-page100-v1","source_page_index":99,
                "input_field_ids":[] if previous is None else [by[(previous,col)]],
                "output_field_ids":[by[(step,col)]],"condition_text":condition,
                "evidence":{"worksheet":"NU428MJ","localized_source_text":source,"printed_step":step,
                    "bracket":col+1,"bracket_condition":condition,
                    "fixed_constants":constants.get(step,[]) and [constants[step][col]]}})
        rules.append({"rule_id":f"T2203:{edition_id}:nu428mj-page100:bracket{col+1}-line9",
            "rule_kind":"transfer_instruction","rule_text":source_line9,"logic_status":"written_only",
            "extraction_method":"t2203-nu428mj-page100-v1","source_page_index":99,
            "input_field_ids":[by[("8",col)]],
            "output_field_ids":["T2203:"+edition_id+":nu428mj-page100:line:9:0:decimal"],
            "condition_text":condition,"evidence":{"worksheet":"NU428MJ","localized_source_text":source_line9,
                "bracket":col+1,"bracket_condition":condition}})
    part5_source=("Enter this amount on line 12 in Part 5 of your Form T2203." if en else
                  "Inscrivez ce montant à la ligne 12 de la partie 5 de votre formulaire T2203.")
    rules.append({"rule_id":f"T2203:{edition_id}:nu428mj-page100:line9-part5-transfer",
        "rule_kind":"transfer_instruction","rule_text":part5_source,"logic_status":"written_only",
        "extraction_method":"t2203-nu428mj-page100-v1","source_page_index":99,
        "input_field_ids":["T2203:"+edition_id+":nu428mj-page100:line:9:0:decimal"],
        "output_field_ids":["T2203:"+edition_id+":nu428mj-page100:line:9:0:decimal"]+
            ([destination] if destination in related else []),
        "evidence":{"worksheet":"NU428MJ","localized_source_text":part5_source,
            "transfer_target_field_ids":[destination] if destination in related else []}})
    if len(rules)!=21:
        raise ValueError(f"T2203 NU428MJ page 100 expected 21 written-only rules, found {len(rules)}")
    return rules


def extract_t2203_nu428mj_page106_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map the Nunavut medical-expense and dividend worksheets on PDF page 106."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NU428MJ page 106 requires en or fr")
    en = language == "en"
    sections = (
        ("Line ME – Allowable amount of medical expenses for self, spouse or common-law partner, and your dependent children born in 2008 or later",
         "Line 13 – Nunavut dividend tax credit") if en else
        ("Ligne FM – Montant admissible des frais médicaux pour vous-même, votre époux ou conjoint de fait et vos enfants à charge nés en 2008 ou après",
         "Ligne 13 – Crédit d'impôt du Nunavut pour dividendes")
    )
    from .pdf_geometry import read_pdf_geometry

    pages = read_pdf_geometry(pdf_bytes, page_indices=(105,))
    if not pages:
        raise ValueError("T2203 NU428MJ page 106 is missing")
    page = pages[0]
    text = " ".join(page.text.split())
    text_tokens = set(re.findall(r"[^\W_]+", text.casefold()))
    if any(not set(re.findall(r"[^\W_]+", section.casefold())) <= text_tokens
           for section in sections):
        raise ValueError("T2203 NU428MJ page-106 localized headings do not match")
    horizontal, vertical = page.axis_aligned_segments()
    words = [(word.bbox.left, word.bbox.top, word.bbox.right,
              word.bbox.bottom, word.text) for word in page.of_kind("word")]

    # section, printed step, occurrence, x0/x1, decimal divider, top/bottom,
    # marker x/y, localized description. The open first medical cell is
    # underlined; subsequent cells have a three-sided frame.
    specs = [
        ("medical", "1", 0, 488.75, 570.51, 552., 63., 75., 576., 66.,
         "Medical expenses from line 33099 of your return" if en else "Frais médicaux selon la ligne 33099 de votre déclaration"),
        ("medical", "2", 0, 488.75, 570.51, 552., 75., 87., 576., 78.,
         "Enter whichever is less: $2,834 or 3% of the amount on line 23600 of your return" if en else "Inscrivez le montant le moins élevé : 2 834 $ ou 3 % du montant de la ligne 23600 de votre déclaration."),
        ("medical", "3", 0, 488.75, 570.51, 552., 87., 111., 576., 102.,
         'Line 1 minus line 2 (if negative, enter "0")' if en else 'Ligne 1 moins ligne 2 (si négatif, inscrivez « 0 »)'),
        ("dividend", "A", 0, 290.75, 372.51, 354., 144., 156., 378., 147.,
         "Amount from line 12000 of your return" if en else "Montant de la ligne 12000 de votre déclaration"),
        ("dividend", "B", 0, 302.75, 372.51, 354., 156., 168., 378., 159.,
         "Amount from line 12010 of your return" if en else "Montant de la ligne 12010 de votre déclaration"),
        ("dividend", "C", 0, 302.75, 372.51, 354., 168., 180., 378., 171.,
         "Amount A minus amount B" if en else "Montant A moins montant B"),
        ("dividend", "1", 0, 488.75, 570.51, 552., 156., 168., 576., 159.,
         "Amount from line 12010 multiplied by 2.61%" if en else "Montant de la ligne 12010 multiplié par 2,61 %"),
        ("dividend", "2", 0, 500.75, 570.51, 552., 168., 180., 576., 171.,
         "Amount A minus amount B multiplied by 5.51%" if en else "Montant A moins montant B multiplié par 5,51 %"),
        ("dividend", "3", 0, 500.75, 570.51, 552., 180., 204., 576., 195.,
         "Line 1 plus line 2" if en else "Ligne 1 plus ligne 2"),
    ]
    output: list[dict[str, Any]] = []
    for group, step, occurrence, left, right, divider, top, bottom, marker_x, marker_y, description in specs:
        # Printed minus/equal/plus operators sit in the dollar gutter.
        x0 = left + (12. if (group == "medical" and step in {"2", "3"}) or
                     (group == "dividend" and step in {"2", "3"}) else 0.)
        marks = [word for word in words if word[4] == step and abs(word[0]-marker_x) < 1.2
                 and abs(word[1]-marker_y) < 1.2]
        lower = any(abs(y-bottom) < .3 and a <= x0+.8 and b >= right-.8
                    for y, a, b in horizontal)
        divided = any(abs(x-divider) < .3 and y0 <= top+.8 and y1 >= bottom-.3
                      for x, y0, y1 in vertical)
        if len(marks) != 1 or not lower or not divided:
            raise ValueError(f"T2203 NU428MJ page-106 {group} line {step} cell geometry is incomplete")
        field_id = f"T2203:{edition_id}:nu428mj-page106:{group}:{step}:{occurrence}:decimal"
        output.append({"field_id": field_id, "identifier_kind": "source_amount" if step in {"A", "B"} else "worksheet_step",
            "printed_identifier": step, "section_id": f"NU428MJ-page106-{group}", "occurrence": occurrence,
            "value_type": "decimal", "description": f"NU428MJ page 106: {description}.", "page_index": 105,
            "bbox": [x0+.5, top+.5, right-.5, bottom-.5], "label_bbox": list(map(float, marks[0][:4])),
            "coordinate_space": page.coordinate_space, "extraction_method": "t2203-nu428mj-page106-v1",
            "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
            "evidence": {"worksheet": "NU428MJ", "worksheet_group": group, "localized_heading": sections[0 if group == "medical" else 1],
                "localized_source_text": description, "printed_step": step, "cell_x": [x0, right],
                "cell_y": [top, bottom], "decimal_divider_x": divider,
                "preprinted_constants_excluded": True, "printed_operators_excluded": True}})
    if len(output) != 9 or len({item["field_id"] for item in output}) != 9:
        raise ValueError(f"T2203 NU428MJ page 106 expected 9 unique writable cells, found {len(output)}")
    return output


def extract_t2203_nu428mj_page100_dividend_candidate(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> dict[str, Any]:
    """Map the NU428MJ Part 4 line-13 dividend-credit destination (PDF page 100)."""
    return _extract_t2203_nu428mj_page100_dividend_pdfplumber(pdf_bytes, edition_id, language)

def extract_t2203_nu428mj_page106_rules(
    edition_id: str, language: str, candidates: Sequence[Mapping[str, Any]],
    related_candidates: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve Nunavut page-106 input, worksheet, and transfer instructions."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NU428MJ page-106 rules require en or fr")
    en = language == "en"
    by = {(str(c["section_id"]), str(c["printed_identifier"])): str(c["field_id"]) for c in candidates}
    related = {str(c["field_id"]) for c in related_candidates}
    me_dest = f"T2203:{edition_id}:line_column:ME.12:0:decimal"
    dividend_dest = f"T2203:{edition_id}:nu428mj-page100:line:13:0:decimal"
    if me_dest not in related or dividend_dest not in related:
        raise ValueError("T2203 NU428MJ page-106 transfer destination is missing")
    rules: list[dict[str, Any]] = []
    def add(key: str, text: str, inputs: Sequence[str], outputs: Sequence[str], constants: Sequence[str] = ()) -> None:
        rules.append({"rule_id": f"T2203:{edition_id}:nu428mj-page106:{key}", "rule_kind": "calculation_instruction",
            "rule_text": text, "logic_status": "written_only", "extraction_method": "t2203-nu428mj-page106-v1",
            "source_page_index": 105, "input_field_ids": list(inputs), "output_field_ids": list(outputs),
            "evidence": {"worksheet": "NU428MJ", "localized_source_text": text, "fixed_constants": list(constants)}})
    me = lambda step: by[("NU428MJ-page106-medical", step)]
    add("medical-source", "Medical expenses from line 33099 of your return" if en else "Frais médicaux selon la ligne 33099 de votre déclaration", [], [me("1")], ["line 33099"])
    add("medical-threshold", "Enter whichever is less: $2,834 or 3% of the amount on line 23600 of your return" if en else "Inscrivez le montant le moins élevé : 2 834 $ ou 3 % du montant de la ligne 23600 de votre déclaration.", [], [me("2")], ["$2,834" if en else "2 834 $", "3%" if en else "3 %", "line 23600"])
    add("medical-difference", 'Line 1 minus line 2 (if negative, enter "0")' if en else 'Ligne 1 moins ligne 2 (si négatif, inscrivez « 0 »)', [me("1"), me("2")], [me("3")], ["0"])
    rules[-1]["output_field_ids"].append(me_dest)
    rules[-1]["rule_kind"] = "transfer_instruction"
    rules[-1]["evidence"]["transfer_target_field_ids"] = [me_dest]
    div = lambda step: by[("NU428MJ-page106-dividend", step)]
    add("dividend-source-a", "Amount from line 12000 of your return" if en else "Montant de la ligne 12000 de votre déclaration", [], [div("A")], ["line 12000"])
    add("dividend-source-b", "Amount from line 12010 of your return" if en else "Montant de la ligne 12010 de votre déclaration", [], [div("B")], ["line 12010"])
    add("dividend-credit-one", "B Amount from line 12010 of your return – × 2.61% =" if en else "B Montant de la ligne 12010 de votre déclaration – × 2,61 % =", [div("B")], [div("1")], ["2.61%" if en else "2,61 %"])
    add("dividend-difference", "Amount A minus amount B" if en else "Montant A moins montant B", [div("A"), div("B")], [div("C")])
    add("dividend-credit-two", "C Amount A minus amount B = × 5.51% =" if en else "C Montant A moins montant B = × 5,51 % =", [div("C")], [div("2")], ["5.51%" if en else "5,51 %"])
    add("dividend-total", "Line 1 plus line 2" if en else "Ligne 1 plus ligne 2", [div("1"), div("2")], [div("3")])
    add("dividend-transfer", "Enter this amount on line 13 of Form NU428MJ in Part 4." if en else "Inscrivez ce montant à la ligne 13 du formulaire NU428MJ de la partie 4.", [div("3")], [div("3"), dividend_dest])
    rules[-1]["rule_kind"] = "transfer_instruction"
    rules[-1]["evidence"]["transfer_target_field_ids"] = [dividend_dest]
    if len(rules) != 10:
        raise ValueError(f"T2203 NU428MJ page 106 expected 10 written-only rules, found {len(rules)}")
    return rules


def extract_t2203_nus2mj_page101_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map Nunavut spouse-transfer Schedule NU(S2)MJ on PDF page 101."""
    if language not in {"en","fr"}:
        raise ValueError("T2203 NU(S2)MJ page 101 requires en or fr")
    en=language=="en"
    from .pdf_geometry import read_pdf_geometry

    pages = read_pdf_geometry(pdf_bytes, page_indices=(100,))
    if not pages:
        raise ValueError("T2203 NU(S2)MJ page 101 is missing")
    page = pages[0]
    text = " ".join(page.text.split())
    title = "Schedule NU(S2)MJ" if en else "Annexe NU(S2)MJ"
    threshold = "$54,707" if en else "54 707 $"
    text_tokens = set(re.findall(r"[^\W_]+", text.casefold()))
    required_heading_tokens = (title, threshold, "Protected" if en else "Protégé")
    if any(not set(re.findall(r"[^\W_]+", value.casefold())) <= text_tokens
           for value in required_heading_tokens):
        raise ValueError("T2203 NU(S2)MJ localized heading or threshold is missing")
    labels=(
        {"1":"line 58230","2":"line 58080","3":"line 58360","4":"line 58440",
         "5":"territorial amount designated to you from their forms T2202, TL11A or TL11C",
         "6":"Add lines 1 to 5","7":"Spouse's or common-law partner's taxable income",
         "8":"line 58040","9":"line 24 of their Form NU428","10":"line 58560",
         "11":"Add lines 8 to 10","12":"Line 7 minus line 11","13":"Line 6 minus line 12"}
        if en else
        {"1":"ligne 58230","2":"ligne 58080","3":"ligne 58360","4":"ligne 58440",
         "5":"montant territorial qui vous est désigné selon ses formulaires T2202, TL11A ou TL11C",
         "6":"Additionnez les lignes 1 à 5","7":"Revenu imposable de votre époux ou conjoint de fait",
         "8":"ligne 58040","9":"ligne 24 de son formulaire NU428","10":"ligne 58560",
         "11":"Additionnez les lignes 8 à 10","12":"Ligne 7 moins ligne 11","13":"Ligne 6 moins ligne 12"})
    if any(not set(re.findall(r"[^\W_]+", value.casefold())) <= text_tokens
           for value in labels.values()):
        raise ValueError("T2203 NU(S2)MJ localized line descriptions do not match")
    specs=[
        ("1",488.75,570.3,552.,216.,240.,213.,237.,576.,231.,228.,False),
        ("2",488.75,570.3,552.,240.,264.,237.,261.,576.,255.,252.,True),
        ("3",488.75,570.3,552.,264.,288.,261.,285.,576.,279.,276.,True),
        ("4",488.75,570.3,552.,288.,312.,285.,309.,576.,303.,300.,True),
        ("5",488.75,570.3,552.,312.,357.,309.,354.,576.,348.,345.,True),
        ("6",488.75,570.3,552.,357.,369.,354.,366.,576.,360.,357.,True),
        ("7-source",230.8,312.3,294.,411.,423.,408.,420.,None,413.,410.,False),
        ("7",389.8,471.3,453.,399.,423.,408.,420.,477.,414.,411.,False),
        ("8",290.8,372.3,354.,429.,441.,426.,438.,378.,432.,429.,False),
        ("9",290.8,372.3,354.,441.,453.,438.,450.,378.,444.,441.,True),
        ("10",290.8,372.3,354.,453.,465.,450.,462.,378.,456.,453.,True),
        ("11",401.8,471.3,453.,465.,477.,462.,474.,477.,468.,465.,True),
        ("12",500.8,570.3,552.,489.,501.,486.,498.,576.,492.,489.,True),
        ("13",488.75,570.3,552.,501.,534.,498.,531.,576.,525.,522.,True),
    ]
    horizontal, vertical = page.axis_aligned_segments()
    words = [(word.bbox.left, word.bbox.top, word.bbox.right,
              word.bbox.bottom, word.text) for word in page.of_kind("word")]
    out=[]
    for line,left,right,divider,en_top,en_bottom,fr_top,fr_bottom,marker_x,en_my,fr_my,after_op in specs:
        top,bottom,marker_y=(en_top,en_bottom,en_my) if en else (fr_top,fr_bottom,fr_my)
        x0=left+(12. if after_op else 0.)
        if line=="13": x0=500.75
        printed=line.removesuffix("-source")
        marks=([w for w in words if w[4]==("Amount" if en else "Montant") and abs(w[1]-marker_y)<1.2]
               if marker_x is None else
               [w for w in words if w[4]==printed and abs(w[0]-marker_x)<1.2 and abs(w[1]-marker_y)<1.2])
        covered=x0
        for a,b in sorted((a,b) for y,a,b in horizontal if abs(y-bottom)<.25 and b>=x0-.7 and a<=right+.7):
            if a>covered+.8: break
            covered=max(covered,b)
        divider_ok=any(abs(x-divider)<.25 and y0<=top+.8 and y1>=bottom-.2 for x,y0,y1 in vertical)
        if len(marks)!=1 or covered<right-.7 or not divider_ok:
            raise ValueError(f"T2203 NU(S2)MJ line {line} cell geometry is incomplete")
        field_id=(f"T2203:{edition_id}:nus2mj:source:nu428-line8:0:decimal" if line=="7-source" else
                  f"T2203:{edition_id}:nus2mj:line:{line}:0:decimal")
        label=labels.get(line,"Amount from line 8 of their Form NU428" if en else "Montant de la ligne 8 de son formulaire NU428")
        out.append({"field_id":field_id,"identifier_kind":"source_amount" if line=="7-source" else "line",
            "printed_identifier":line,"occurrence":0,"section_id":"NU(S2)MJ-spouse-transfer","value_type":"decimal",
            "description":f"NU(S2)MJ {label}.","page_index":100,"bbox":[x0+.5,top+.5,right-.5,bottom-.5],
            "label_bbox":list(map(float,marks[0][:4])),"coordinate_space":page.coordinate_space,
            "extraction_method":"t2203-nus2mj-page101-v1","status":"geometry_candidate_review_required",
            "decimal_divider_x":divider,"evidence":{"localized_source_text":label,"printed_line":line,
                "cell_x":[x0,right],"cell_y":[top,bottom],"decimal_divider_x":divider,
                "runtime_anchor_text":("Amount" if en else "Montant") if marker_x is None else None,
                "printed_operators_excluded":True}})
    if len(out)!=14: raise ValueError(f"T2203 NU(S2)MJ expected 14 value cells, found {len(out)}")
    return out


def extract_t2203_nus2mj_page101_rules(
    edition_id: str, language: str, candidates: Sequence[Mapping[str,Any]],
    related_candidates: Sequence[Mapping[str,Any]]|None=None,
) -> list[dict[str,Any]]:
    """Preserve Nunavut spouse-transfer sources, calculations and Part 3 transfer as written rules."""
    if language not in {"en","fr"}: raise ValueError("T2203 NU(S2)MJ page-101 rules require en or fr")
    en=language=="en"; related_candidates=related_candidates or []
    by={str(c["printed_identifier"]):str(c["field_id"]) for c in candidates}
    destination=f"T2203:{edition_id}:line_column:58640.12:0:decimal"
    if destination not in {str(c.get("field_id")) for c in related_candidates}:
        raise ValueError("T2203 NU(S2)MJ Part 3 line-58640 destination is missing")
    rows=(
        [("line1","Enter the amount from line 58230 of their Form NU428.",[],["1"],[]),
         ("line2","Enter the amount from line 58080 of their Form NU428.",[],["2"],[]),
         ("line3","Enter the amount from line 58360 of their Form NU428. (maximum $2,000)",[],["3"],["$2,000"]),
         ("line4","Enter the amount from line 58440 of their Form NU428.",[],["4"],[]),
         ("line5","Enter the territorial amount designated to you from their forms T2202, TL11A or TL11C. (if they were not a resident of Nunavut, complete Schedule NU(S11)MJ using their information to calculate the amount to enter)",[],["5"],["T2202","TL11A","TL11C","NU(S11)MJ"]),
         ("line6","Add lines 1 to 5.",["1","2","3","4","5"],["6"],[]),
         ("line7-source","Amount from line 8 of their Form NU428",[],["7-source"],[]),
         ("line7-low-income","Enter the amount from line 26000 of their return on line 7 if it is $54,707 or less.",[],["7"],["line 26000","$54,707"]),
         ("line7-calculation","If it is more than $54,707, enter the result of the following calculation: Amount from line 8 of their Form NU428 ÷ 4% =",["7-source"],["7"],["$54,707","4%"]),
         ("line8","Amount from line 58040 of their Form NU428",[],["8"],[]),
         ("line9","Amount from line 24 of their Form NU428",[],["9"],[]),
         ("line10","Amount from line 58560 of their Form NU428",[],["10"],[]),
         ("line11","Add lines 8 to 10.",["8","9","10"],["11"],[]),
         ("line12",'Line 7 minus line 11 (if negative, enter "0")',["7","11"],["12"],["0"]),
         ("line13",'Line 6 minus line 12 (if negative, enter "0") Enter this amount on line 58640 in the NU column in Part 3 of your Form T2203.',["6","12"],["13"],["0"]) ] if en else
        [("line1","Inscrivez le montant de la ligne 58230 de son formulaire NU428.",[],["1"],[]),
         ("line2","Inscrivez le montant de la ligne 58080 de son formulaire NU428.",[],["2"],[]),
         ("line3","Inscrivez le montant de la ligne 58360 de son formulaire NU428. (maximum 2 000 $)",[],["3"],["2 000 $"]),
         ("line4","Inscrivez le montant de la ligne 58440 de son formulaire NU428.",[],["4"],[]),
         ("line5","Inscrivez le montant territorial qui vous est désigné selon ses formulaires T2202, TL11A ou TL11C. (s'il n'était pas résident du Nunavut, remplissez l'annexe NU(S11)MJ en utilisant ses renseignements pour calculer le montant à inscrire)",[],["5"],["T2202","TL11A","TL11C","NU(S11)MJ"]),
         ("line6","Additionnez les lignes 1 à 5.",["1","2","3","4","5"],["6"],[]),
         ("line7-source","Montant de la ligne 8 de son formulaire NU428",[],["7-source"],[]),
         ("line7-low-income","Inscrivez le montant de la ligne 26000 de sa déclaration à la ligne 7 s'il est de 54 707 $ ou moins.",[],["7"],["ligne 26000","54 707 $"]),
         ("line7-calculation","S'il est plus de 54 707 $, inscrivez le résultat du calcul suivant : Montant de la ligne 8 de son formulaire NU428 ÷ 4 % =",["7-source"],["7"],["54 707 $","4 %"]),
         ("line8","Montant de la ligne 58040 de son formulaire NU428",[],["8"],[]),
         ("line9","Montant de la ligne 24 de son formulaire NU428",[],["9"],[]),
         ("line10","Montant de la ligne 58560 de son formulaire NU428",[],["10"],[]),
         ("line11","Additionnez les lignes 8 à 10.",["8","9","10"],["11"],[]),
         ("line12",'Ligne 7 moins ligne 11 (si négatif, inscrivez « 0 »)',["7","11"],["12"],["0"]),
         ("line13",'Ligne 6 moins ligne 12 (si négatif, inscrivez « 0 ») Inscrivez ce montant à la ligne 58640 de la colonne NU de la partie 3 de votre formulaire T2203.',["6","12"],["13"],["0"])])
    rules=[]
    for key,source,inputs,outputs,constants in rows:
        output_ids=[by[x] for x in outputs]
        if key=="line13": output_ids.append(destination)
        rules.append({"rule_id":f"T2203:{edition_id}:nus2mj-page101:{key}",
            "rule_kind":"transfer_instruction" if key=="line13" else "calculation_instruction",
            "rule_text":source,"logic_status":"written_only","extraction_method":"t2203-nus2mj-page101-v1",
            "source_page_index":100,"input_field_ids":[by[x] for x in inputs],"output_field_ids":output_ids,
            "evidence":{"localized_source_text":source,"printed_lines":outputs,"fixed_constants":constants,
                "transfer_target_field_ids":[destination] if key=="line13" else []}})
    if len(rules)!=15: raise ValueError(f"T2203 NU(S2)MJ expected 15 written-only rules, found {len(rules)}")
    return rules


def extract_t2203_nus11mj_page103_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map the second page of Nunavut's tuition/education schedule (PDF page 103)."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NU(S11)MJ page 103 requires en or fr")
    en = language == "en"
    title = "NU(S11)MJ" if en else "NU(S11)MJ"
    source_anchor = "Amount from line 8" if en else "Montant de la ligne 8"
    # x0/x1 and y0/y1 are measured against the printed value-cell rules. The
    # source amount above the 4% operation has no printed line number. French
    # instructions wrap to taller rows, so each row is measured independently.
    specs = [
        ("calc:line11-source", None,
         "Amount from line 8 of Form NU428MJ, Part 4, for the 4% calculation." if en else
         "Montant de la ligne 8 du formulaire NU428MJ, partie 4, pour le calcul de 4 %.",
         230.8, 312.3, 294.0, 72.0 if en else 75.0, 84.0 if en else 87.0,
         source_anchor, None),
        ("line:11", "11", "Amount for line 11: line 26000 when taxable income is $54,707 or less; otherwise the line-8 amount divided by 4%." if en else
         "Montant de la ligne 11 : ligne 26000 si le revenu imposable est de 54 707 $ ou moins; sinon, le montant de la ligne 8 divisé par 4 %.",
         389.8, 471.3, 453.0, 72.0 if en else 75.0, 84.0 if en else 87.0, None, (477.0, 75.0 if en else 78.0)),
        ("line:12", "12", "Amount from the NU-column subtotal of Schedule NU(S11)MJ in Part 3 of T2203." if en else
         "Montant du total partiel (S11)MJ de la colonne NU de la partie 3 du formulaire T2203.",
         402.3, 471.3, 453.0, 84.0 if en else 87.0, 96.0 if en else 111.0, None, (477.0, 87.0 if en else 102.0)),
        ("line:13", "13", "Line 11 minus line 12; enter zero if negative." if en else
         "Ligne 11 moins ligne 12; si négatif, inscrivez 0.",
         402.3, 471.3, 453.0, 96.0 if en else 111.0, 108.0 if en else 123.0, None, (477.0, 99.0 if en else 114.0)),
        ("line:14", "14", "Unused tuition, education, and textbook amounts claimed for 2025: enter whichever is less, line 1 or line 13." if en else
         "Montants inutilisés des frais de scolarité, du montant relatif aux études et du montant pour manuels demandés pour 2025 : inscrivez le moins élevé, ligne 1 ou ligne 13.",
         488.8, 570.3, 552.0, 120.0 if en else 144.0, 132.0 if en else 156.0, None, (576.0, 123.0 if en else 147.0)),
        ("line:15", "15", "Line 13 minus line 14." if en else "Ligne 13 moins ligne 14.",
         402.3, 471.3, 453.0, 132.0 if en else 156.0, 144.0 if en else 168.0, None, (477.0, 135.0 if en else 159.0)),
        ("line:16", "16", "2025 tuition, education, and textbook amounts: enter whichever is less, line 9 or line 15." if en else
         "Frais de scolarité, montant relatif aux études et montant pour manuels de 2025 : inscrivez le montant le moins élevé, ligne 9 ou ligne 15.",
         501.3, 570.3, 552.0, 144.0 if en else 168.0, 168.0 if en else 192.0, None, (576.0, 159.0 if en else 183.0)),
        ("line:17", "17", "Line 14 plus line 16; the student enters this amount on line 58560 in the NU column of Part 3 of T2203." if en else
         "Ligne 14 plus ligne 16; l'étudiant inscrit ce montant à la ligne 58560 de la colonne NU de la partie 3 du formulaire T2203.",
         501.3, 570.3, 552.0, 168.0 if en else 192.0, 192.0 if en else 216.0, None, (576.0, 183.0 if en else 207.0)),
        ("line:18", "18", "Amount from line 9, maximum $5,000." if en else "Montant de la ligne 9 (maximum 5 000 $).",
         488.8, 570.3, 552.0, 234.0 if en else 267.0, 246.0 if en else 279.0, None, (576.0, 237.0 if en else 270.0)),
        ("line:19", "19", "Amount from line 16." if en else "Montant de la ligne 16.",
         501.3, 570.3, 552.0, 246.0 if en else 279.0, 258.0 if en else 291.0, None, (576.0, 249.0 if en else 282.0)),
        ("line:20", "20", "Line 18 minus line 19; enter zero if negative." if en else
         "Ligne 18 moins ligne 19; si négatif, inscrivez 0.",
         501.3, 570.3, 552.0, 258.0 if en else 291.0, 282.0 if en else 315.0, None, (576.0, 273.0 if en else 306.0)),
        ("line:21", "21", "Nunavut tuition, education, and textbook amounts transferred; do not exceed line 20." if en else
         "Frais de scolarité, montant relatif aux études et montant pour manuels du Nunavut transférés; ne dépassez pas la ligne 20.",
         488.8, 570.3, 552.0, 297.0 if en else 342.0, 321.0 if en else 366.0, None, (576.0, 312.0 if en else 357.0)),
    ]
    from .pdf_geometry import read_pdf_geometry

    pages = read_pdf_geometry(pdf_bytes, page_indices=(102,))
    if not pages:
        raise ValueError("T2203 NU(S11)MJ page 103 is missing")
    page = pages[0]
    text = " ".join(page.text.split())
    text_tokens = set(re.findall(r"[^\W_]+", text.casefold()))
    required = ("Protected" if en else "Protégé", "54,707" if en else "54 707",
                "line 58560" if en else "ligne 58560", "line 58600" if en else "ligne 58600")
    if any(not set(re.findall(r"[^\W_]+", marker.casefold())) <= text_tokens
           for marker in required):
        raise ValueError("T2203 NU(S11)MJ page-103 localized text does not match")
    horizontal, vertical = page.axis_aligned_segments()
    words = [(word.bbox.left, word.bbox.top, word.bbox.right,
              word.bbox.bottom, word.text) for word in page.of_kind("word")]
    equation_anchor = "4%" if en else "4 %"

    def phrase_boxes(phrase: str) -> list[list[float]]:
        wanted = phrase.casefold().split()
        ordered = sorted(words, key=lambda word: (word[1], word[0]))
        boxes = []
        for index in range(len(ordered) - len(wanted) + 1):
            window = ordered[index:index + len(wanted)]
            if any(abs(word[1] - window[0][1]) > 1.5 for word in window):
                continue
            if [word[4].casefold() for word in window] == wanted:
                boxes.append([min(word[0] for word in window), min(word[1] for word in window),
                              max(word[2] for word in window), max(word[3] for word in window)])
        return boxes

    def covers_bottom(left: float, right: float, y: float) -> bool:
        intervals = sorted((x0, x1) for yy, x0, x1 in horizontal if abs(yy - y) < .35
                           and x1 >= left and x0 <= right)
        cursor = left + .9
        for x0, x1 in intervals:
            if x0 > cursor + 6.0:
                return False
            cursor = max(cursor, x1)
        return cursor >= right - .9

    out: list[dict[str, Any]] = []
    for suffix, printed, description, left, right, divider, top, bottom, anchor_text, marker in specs:
        if anchor_text:
            phrase = source_anchor if anchor_text == source_anchor else equation_anchor
            rects = phrase_boxes(phrase)
            if len(rects) != 1:
                raise ValueError(f"T2203 NU(S11)MJ page-103 anchor {anchor_text!r} is ambiguous")
            label_bbox = rects[0]
        else:
            marker_x, marker_y = marker
            marker_text = printed
            matches = [w for w in words if w[4] == marker_text and abs(w[0] - marker_x) < 1.2
                       and abs(w[1] - marker_y) < 1.2]
            if len(matches) != 1:
                raise ValueError(f"T2203 NU(S11)MJ page-103 line {printed} marker is ambiguous")
            label_bbox = list(map(float, matches[0][:4]))
        lower = covers_bottom(left, right, bottom)
        divided = divider is None or any(abs(x - divider) < .35 and y0 <= top + .5 and y1 >= bottom - .5
                                           for x, y0, y1 in vertical)
        if not lower or not divided:
            raise ValueError(f"T2203 NU(S11)MJ page-103 field {suffix} geometry is incomplete")
        x0, x1 = left + .5, right - .5
        y0, y1 = top + .5, bottom - .5
        field_id = f"T2203:{edition_id}:nus11mj-page103:{suffix}:decimal"
        is_source = printed is None
        out.append({"field_id": field_id,
            "identifier_kind": "calculation_input" if is_source else "line",
            "printed_identifier": printed, "occurrence": 0, "section_id": "NU(S11)MJ-page2",
            "value_type": "decimal", "description": f"NU(S11)MJ: {description}",
            "page_index": 102, "bbox": [x0, y0, x1, y1], "label_bbox": label_bbox,
            "coordinate_space": page.coordinate_space,
            "extraction_method": "t2203-nus11mj-page103-v1",
            "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
            "evidence": {"localized_heading": title, "localized_source_text": description,
                "printed_identifier": printed, "cell_x": [left, right], "cell_y": [top, bottom],
                "decimal_divider_x": divider, "printed_operators_excluded": True,
                "runtime_anchor_text": anchor_text, "row_marker_bbox": label_bbox}})
    if len(out) != 12 or len({c["field_id"] for c in out}) != 12:
        raise ValueError(f"T2203 NU(S11)MJ page 103 expected 12 cells, found {len(out)}")
    return out


def extract_t2203_nus11mj_page103_rules(
    edition_id: str, language: str, candidates: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Retain Nunavut tuition-transfer calculation instructions as written-only evidence."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NU(S11)MJ page-103 rules require en or fr")
    en = language == "en"
    current = [c for c in candidates
               if c.get("extraction_method") == "t2203-nus11mj-page103-v1"]
    by = {str(c["printed_identifier"]): str(c["field_id"])
          for c in current if c.get("printed_identifier") is not None}
    source = next(str(c["field_id"]) for c in current
                  if c.get("identifier_kind") == "calculation_input")
    prior = {str(c["printed_identifier"]): str(c["field_id"])
             for c in candidates if c.get("section_id") == "NU(S11)MJ-page1"
             and c.get("printed_identifier") is not None}
    specs = [
        ("line11-branch", "source_instruction",
         "If it is more than $54,707, enter the result of the following calculation:" if en else
         "S'il est plus de 54 707 $, inscrivez le résultat du calcul suivant :",
         ["source"], ["11"], {"condition": "taxable income <= $54,707" if en else "revenu imposable <= 54 707 $",
             "threshold": "$54,707" if en else "54 707 $", "rate": "4%", "operation": "divide"}),
        ("line12-source", "source_instruction",
         "Enter the amount from Subtotal (S11)MJ in the NU column in Part 3 of your Form T2203." if en else
         "Inscrivez le montant du total partiel (S11)MJ de la colonne NU de la partie 3 de votre formulaire T2203.", [], ["12"], {}),
        ("line13-subtraction", "calculation_instruction",
         'Line 11 minus line 12 (if negative, enter "0")' if en else
         "Ligne 11 moins ligne 12 (si négatif, inscrivez « 0 »)", ["11", "12"], ["13"], {"operation": "subtract", "floor": 0}),
        ("line14-lesser-of", "calculation_instruction",
         "Enter whichever is less: amount from line 1 or line 13" if en else
         "Inscrivez le montant le moins élevé : ligne 1 ou ligne 13.", ["p1:1", "13"], ["14"],
         {"operation": "lesser_of", "section_context": "Unused tuition, education, and textbook amounts claimed for 2025" if en else
             "Montants inutilisés des frais de scolarité, du montant relatif aux études et du montant pour manuels demandés pour 2025"}),
        ("line15-subtraction", "calculation_instruction",
         "Line 13 minus line 14" if en else "Ligne 13 moins ligne 14", ["13", "14"], ["15"], {"operation": "subtract"}),
        ("line16-lesser-of", "calculation_instruction",
         "Enter whichever is less: amount from line 9 or line 15" if en else
         "Inscrivez le montant le moins élevé : ligne 9 ou ligne 15.", ["p1:9", "15"], ["16"],
         {"operation": "lesser_of", "section_context": "2025 tuition, education, and textbook amounts" if en else
             "Frais de scolarité, montant relatif aux études et montant pour manuels de 2025"}),
        ("line17-student-transfer", "calculation_instruction",
         "Line 14 plus line 16" if en else "Ligne 14 plus ligne 16",
         ["14", "16"], ["17"], {"operation": "add", "transfer_destination": "T2203 Part 3 NU line 58560"}),
        ("line18-cap", "source_instruction",
         "Amount from line 9 (maximum $5,000)" if en else
         "Montant de la ligne 9 (maximum 5 000 $)", ["p1:9"], ["18"], {"maximum": "$5,000" if en else "5 000 $"}),
        ("line19-source", "source_instruction",
         "Amount from line 16" if en else "Montant de la ligne 16", ["16"], ["19"], {}),
        ("line20-subtraction", "calculation_instruction",
         'Line 18 minus line 19 (if negative, enter "0")' if en else
         "Ligne 18 moins ligne 19 (si négatif, inscrivez « 0 »)", ["18", "19"], ["20"], {"operation": "subtract", "floor": 0}),
        ("line21-transfer", "source_instruction",
         "Enter the territorial amount the student is transferring to a designated person as shown on their Tuition and Enrolment Certificate (cannot be more than the amount at line 20)." if en else
         "Inscrivez le montant territorial que l'étudiant transfère à une personne désignée comme indiqué sur leur certificat pour frais de scolarité et d'inscription (ne peut pas dépasser le montant de la ligne 20).",
         ["20"], ["21"], {"maximum_source": "line 20", "transfer_destinations": ["T2203 Part 3 NU line 58600", "Schedule NU(S2)MJ line 5"],
         "student_transfer_destination_text": "Enter the amount from line 21 on line 58600 in the NU column in Part 3 of your Form T2203 or on line 5 of your Schedule NU(S2)MJ." if en else
             "Inscrivez le montant de la ligne 21 à la ligne 58600 de la colonne NU de la partie 3 de votre formulaire T2203 ou à la ligne 5 de votre annexe NU(S2)MJ."}),
    ]
    rules = []
    for key, kind, text, inputs, outputs, evidence in specs:
        localized = text
        # Sources and formulas are retained exactly as localized evidence where
        # practical; normalize only line-rule prose to avoid accidental logic.
        rules.append({"rule_id": f"T2203:{edition_id}:nus11mj-page103:{key}",
            "rule_kind": kind, "rule_text": localized, "logic_status": "written_only",
            "extraction_method": "t2203-nus11mj-page103-v1", "source_page_index": 102,
            "input_field_ids": [source if item == "source" else
                                (prior[item.removeprefix("p1:")] if item.startswith("p1:") else by[item])
                                for item in inputs],
            "output_field_ids": [by[item] for item in outputs],
            "evidence": {"worksheet": "NU(S11)MJ", "localized_source_text": localized,
                **evidence, "logic_status": "written_only"}})
    if len(rules) != 11 or any(r["logic_status"] != "written_only" for r in rules):
        raise ValueError(f"T2203 NU(S11)MJ page 103 expected 11 written-only rules, found {len(rules)}")
    return rules


def extract_t2203_nus11mj_page102_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map the first page of the Nunavut tuition/education schedule (PDF page 102)."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NU(S11)MJ page 102 requires en or fr")
    en = language == "en"
    title = "Schedule NU(S11)MJ" if en else "Annexe NU(S11)MJ"
    # Each tuple stores the printed label, write rectangle, type, decimal divider,
    # and measured marker position. The French instructions occupy three extra
    # lines above the same worksheet grid.
    specs = [
        ("line:1", "1", "Unused tuition, education, and textbook amounts from your 2024 notice of assessment or reassessment." if en else "Montant fédéral inutilisé des frais de scolarité, du montant relatif aux études et du montant pour manuels selon votre avis de cotisation ou de nouvelle cotisation de 2024.", "decimal", 488.75, 570.25, 552.0, 210.0, 222.0, 576.0, 213.0),
        ("line:2", "2", "Amount from line 8 of your federal Schedule 11." if en else "Montant de la ligne 8 de votre annexe 11 fédérale.", "decimal", 389.75, 471.25, 453.0, 222.0, 234.0, 477.0, 225.0),
        ("months:part-time:education", "3-months", "Number of months from line 32010 of your federal Schedule 11" if en else "Nombre de mois selon la ligne 32010 de votre annexe 11 fédérale", "integer", 185.75, 213.25, None, 309.0, 333.0, 378.0, 324.0),
        ("line:3", "3", "Part-time eligible education months multiplied by $120." if en else "Nombre de mois relatif aux études à temps partiel multiplié par 120 $.", "decimal", 290.75, 372.25, 354.0, 309.0, 333.0, 378.0, 324.0),
        ("months:part-time:textbook", "4-months", "Number of months from line 32010 of your federal Schedule 11" if en else "Nombre de mois selon la ligne 32010 de votre annexe 11 fédérale", "integer", 185.75, 213.25, None, 345.0, 369.0, 378.0, 360.0),
        ("line:4", "4", "Part-time textbook months multiplied by $20." if en else "Nombre de mois relatif aux manuels à temps partiel multiplié par 20 $.", "decimal", 302.75, 372.25, 354.0, 345.0, 369.0, 378.0, 360.0),
        ("line:5", "5", "Line 3 plus line 4." if en else "Ligne 3 plus ligne 4.", "decimal", 401.75, 471.25, 453.0, 369.0, 381.0, 477.0, 372.0),
        ("months:full-time:education", "6-months", "Number of months from line 32020 of your federal Schedule 11" if en else "Nombre de mois selon la ligne 32020 de votre annexe 11 fédérale", "integer", 185.75, 213.25, None, 411.0, 435.0, 378.0, 426.0),
        ("line:6", "6", "Full-time eligible education months multiplied by $400." if en else "Nombre de mois relatif aux études à temps plein multiplié par 400 $.", "decimal", 290.75, 372.25, 354.0, 411.0, 435.0, 378.0, 426.0),
        ("months:full-time:textbook", "7-months", "Number of months from line 32020 of your federal Schedule 11" if en else "Nombre de mois selon la ligne 32020 de votre annexe 11 fédérale", "integer", 185.75, 213.25, None, 447.0, 471.0, 378.0, 462.0),
        ("line:7", "7", "Full-time textbook months multiplied by $65." if en else "Nombre de mois relatif aux manuels à temps plein multiplié par 65 $.", "decimal", 302.75, 372.25, 354.0, 447.0, 471.0, 378.0, 462.0),
        ("line:8", "8", "Line 6 plus line 7." if en else "Ligne 6 plus ligne 7.", "decimal", 401.75, 471.25, 453.0, 471.0, 483.0, 477.0, 474.0),
        ("line:9", "9", "Add lines 2, 5, and 8." if en else "Additionnez les lignes 2, 5 et 8.", "decimal", 500.75, 570.25, 552.0, 483.0, 495.0, 576.0, 486.0),
        ("line:10", "10", "Line 1 plus line 9." if en else "Ligne 1 plus ligne 9.", "decimal", 500.75, 570.25, 552.0, 495.0, 507.0, 576.0, 498.0),
    ]
    from .pdf_geometry import read_pdf_geometry

    pages = read_pdf_geometry(pdf_bytes, page_indices=(101,))
    if not pages:
        raise ValueError("T2203 NU(S11)MJ page 102 is missing")
    page = pages[0]
    text = " ".join(page.text.split())
    text_tokens = set(re.findall(r"[^\W_]+", text.casefold()))
    required = (title, "Protected" if en else "Protégé",
                "If you ticked box 32005" if en else "Si vous avez coché la case 32005",
                "Continue on the next page" if en else "Continuez à la page suivante")
    if any(not set(re.findall(r"[^\W_]+", marker.casefold())) <= text_tokens for marker in required):
        raise ValueError("T2203 NU(S11)MJ page-102 localized instructions do not match")
    source_labels = ("line 32010", "line 32020", "$120", "$20", "$400", "$65") if en else (
        "ligne 32010", "ligne 32020", "120 $", "20 $", "400 $", "65 $")
    if any(not set(re.findall(r"[^\W_]+", marker.casefold())) <= text_tokens
           for marker in source_labels):
        raise ValueError("T2203 NU(S11)MJ page-102 source labels are incomplete")
    horizontal, vertical = page.axis_aligned_segments()
    words = [(word.bbox.left, word.bbox.top, word.bbox.right,
              word.bbox.bottom, word.text) for word in page.of_kind("word")]

    def phrase_bbox(phrase: str, near_y: float) -> list[float] | None:
        wanted = phrase.casefold().split()
        line_words = sorted((word for word in words if abs(word[1] - near_y) < 1.5),
                            key=lambda word: word[0])
        for index in range(len(line_words) - len(wanted) + 1):
            window = line_words[index:index + len(wanted)]
            if [word[4].casefold() for word in window] == wanted:
                return [min(word[0] for word in window), min(word[1] for word in window),
                        max(word[2] for word in window), max(word[3] for word in window)]
        return None
    out: list[dict[str, Any]] = []
    for suffix, printed, description, value_type, left, right, divider, top, bottom, marker_x, marker_y in specs:
        if en:
            top_shift = bottom_shift = marker_shift = 0.0
        elif printed in {"1", "2"}:
            top_shift = bottom_shift = marker_shift = 30.0
        elif printed == "9":
            top_shift = bottom_shift = marker_shift = 54.0
        elif printed == "10":
            top_shift, bottom_shift, marker_shift = 54.0, 66.0, 66.0
        else:
            top_shift = bottom_shift = marker_shift = 42.0
        if not en and value_type == "integer":
            left += 3.0
            right += 3.0
        top += top_shift
        bottom += bottom_shift
        marker_y += marker_shift
        marker_text = printed.split("-", 1)[0] if printed.endswith("-months") else printed
        markers = [w for w in words if w[4] == marker_text and abs(w[0] - marker_x) < 1.2
                   and abs(w[1] - marker_y) < 1.2]
        lower = any(abs(y - bottom) < .3 and a <= left + .8 and b >= right - .8
                    for y, a, b in horizontal)
        divided = divider is None or any(abs(x - divider) < .3 and y0 <= top + .5 and y1 >= bottom - .5
                                           for x, y0, y1 in vertical)
        if len(markers) != 1 or not lower or not divided:
            raise ValueError(f"T2203 NU(S11)MJ page-102 field {suffix} geometry is incomplete")
        anchor_box = list(map(float, markers[0][:4]))
        runtime_anchor = marker_text
        if value_type == "integer":
            runtime_anchor = "Number of months" if en else "Nombre de mois"
            anchor_box = phrase_bbox(runtime_anchor, top + 4.0)
            if anchor_box is None:
                raise ValueError(f"T2203 NU(S11)MJ page-102 field {suffix} source-label anchor is ambiguous")
        # The open month-count cells are underlined and start after the source
        # label; writable amount boxes are inset from their printed rules.
        x0, x1 = (left + .5, right - .5) if value_type == "decimal" else (left, right)
        y0, y1 = top + .5, bottom - .5
        field_id = f"T2203:{edition_id}:nus11mj-page102:{suffix}:{value_type}"
        out.append({"field_id": field_id,
            "identifier_kind": "line" if suffix.startswith("line:") else "calculation_input",
            "printed_identifier": None if value_type == "integer" else printed, "occurrence": 0,
            "section_id": "NU(S11)MJ-page1", "value_type": value_type,
            "description": f"NU(S11)MJ: {description}", "page_index": 101,
            "bbox": [x0, y0, x1, y1], "label_bbox": anchor_box,
            "coordinate_space": page.coordinate_space,
            "extraction_method": "t2203-nus11mj-page102-v1",
            "status": "geometry_candidate_review_required",
            "decimal_divider_x": divider,
            "evidence": {"localized_heading": title, "localized_source_text": description,
                "printed_identifier": printed, "cell_x": [left, right], "cell_y": [top, bottom],
                "decimal_divider_x": divider, "printed_operators_excluded": True,
                "preprinted_constants_excluded": True,
                "runtime_anchor_text": runtime_anchor,
                "row_marker_bbox": list(map(float, markers[0][:4]))}})
    if len(out) != 14 or len({c["field_id"] for c in out}) != 14:
        raise ValueError(f"T2203 NU(S11)MJ page 102 expected 14 writable cells, found {len(out)}")
    return out


def extract_t2203_nus11mj_page102_rules(
    edition_id: str, language: str, candidates: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve first-page Nunavut tuition sources, counts and arithmetic as written-only rules."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NU(S11)MJ page-102 rules require en or fr")
    en = language == "en"
    # Derive lookup keys from stable field-ID suffixes; line and count identifiers
    # are unique on this page.
    by = {str(c["field_id"]).split(":nus11mj-page102:", 1)[1].rsplit(":", 1)[0]: str(c["field_id"])
          for c in candidates}
    sources = (
        [("line1-source", "Enter your unused federal tuition, education, and textbook amounts from your 2024 notice of assessment or reassessment.", [], "line:1"),
         ("line2-source", "Enter the amount from line 8 of your federal Schedule 11.", [], "line:2"),
         ("line3-calculation", "Number of months from line 32010", ["months:part-time:education"], "line:3"),
         ("line4-calculation", "Number of months from line 32010", ["months:part-time:textbook"], "line:4"),
         ("line5-sum", "Line 3 plus line 4", ["line:3", "line:4"], "line:5"),
         ("line6-calculation", "Number of months from line 32020", ["months:full-time:education"], "line:6"),
         ("line7-calculation", "Number of months from line 32020", ["months:full-time:textbook"], "line:7"),
         ("line8-sum", "Line 6 plus line 7", ["line:6", "line:7"], "line:8"),
         ("line9-sum", "Add lines 2, 5 and 8.", ["line:2", "line:5", "line:8"], "line:9"),
         ("line10-sum", "Line 1 plus line 9", ["line:1", "line:9"], "line:10")]
        if en else
        [("line1-source", "Inscrivez votre montant fédéral inutilisé des frais de scolarité, du montant relatif aux études et du montant pour manuels selon votre avis de cotisation ou de nouvelle cotisation de 2024.", [], "line:1"),
         ("line2-source", "Inscrivez le montant de la ligne 8 de votre annexe 11 fédérale.", [], "line:2"),
         ("line3-calculation", "Nombre de mois selon la ligne 32010 de votre annexe 11 fédérale", ["months:part-time:education"], "line:3"),
         ("line4-calculation", "Nombre de mois selon la ligne 32010 de votre annexe 11 fédérale", ["months:part-time:textbook"], "line:4"),
         ("line5-sum", "Ligne 3 plus ligne 4", ["line:3", "line:4"], "line:5"),
         ("line6-calculation", "Nombre de mois selon la ligne 32020 de votre annexe 11 fédérale", ["months:full-time:education"], "line:6"),
         ("line7-calculation", "Nombre de mois selon la ligne 32020 de votre annexe 11 fédérale", ["months:full-time:textbook"], "line:7"),
         ("line8-sum", "Ligne 6 plus ligne 7", ["line:6", "line:7"], "line:8"),
         ("line9-sum", "Additionnez les lignes 2, 5 et 8.", ["line:2", "line:5", "line:8"], "line:9"),
         ("line10-sum", "Ligne 1 plus ligne 9", ["line:1", "line:9"], "line:10")])
    rules = []
    for key, text, inputs, output in sources:
        field_inputs = [by[x] for x in inputs]
        if output in by:
            field_outputs = [by[output]]
        else:
            field_outputs = [str(next(c["field_id"] for c in candidates
                                      if str(c["printed_identifier"]) == output.removeprefix("line:")))]
        constant = {"line:3": "$120", "line:4": "$20", "line:6": "$400", "line:7": "$65"}.get(output)
        if constant and not en:
            constant = {"$120": "120 $", "$20": "20 $", "$400": "400 $", "$65": "65 $"}[constant]
        rules.append({"rule_id": f"T2203:{edition_id}:nus11mj-page102:{key}",
            "rule_kind": "calculation_instruction" if "calculation" in key or "sum" in key else "source_instruction",
            "rule_text": text, "logic_status": "written_only",
            "extraction_method": "t2203-nus11mj-page102-v1", "source_page_index": 101,
            "input_field_ids": field_inputs, "output_field_ids": field_outputs,
            "evidence": {"worksheet": "NU(S11)MJ", "localized_source_text": text,
                "printed_output": output, "source_fields": inputs,
                "fixed_constants": [constant] if constant else [],
                "operation": "multiply" if constant else ("add" if "sum" in key else None),
                "logic_status": "written_only"}})
    branch = ("If you ticked box 32005 of your federal Schedule 11, do not complete lines 3 and 4." if en else
              "Si vous avez coché la case 32005 de votre annexe 11 fédérale, ne remplissez pas")
    rules.append({"rule_id": f"T2203:{edition_id}:nus11mj-page102:box32005-branch",
        "rule_kind": "eligibility_instruction", "rule_text": branch, "logic_status": "written_only",
        "extraction_method": "t2203-nus11mj-page102-v1", "source_page_index": 101,
        "input_field_ids": [by["months:part-time:education"], by["months:part-time:textbook"],
                            by["months:full-time:education"], by["months:full-time:textbook"]],
        "output_field_ids": [by["line:3"], by["line:4"], by["line:6"], by["line:7"]],
        "evidence": {"worksheet": "NU(S11)MJ", "localized_source_text": branch,
            "condition_text": "box 32005 is selected", "maximum_months": 12,
            "continued_source_text": ("Instead, complete lines 6 and 7 using the number of months you entered on lines 32010 and 32020 of your federal Schedule 11 (up to a maximum of 12 months)." if en else
                "les lignes 3 et 4. Remplissez plutôt les lignes 6 et 7 en ajoutant le nombre de mois que vous avez inscrit aux lignes 32010 et 32020 de votre annexe 11 fédéral (jusqu'à un maximum de 12 mois).")}})
    if len(rules) != 11 or any(r["logic_status"] != "written_only" for r in rules):
        raise ValueError(f"T2203 NU(S11)MJ page 102 expected 11 written-only rules, found {len(rules)}")
    return rules


def extract_t2203_yt428mj_page93_medical_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map the three Yukon medical-expense worksheet cells on printed page 93."""
    return _extract_t2203_yt428mj_page93_medical_pdfplumber(pdf_bytes, edition_id, language)

def extract_t2203_yt428mj_page93_medical_rules(
    edition_id: str, language: str, candidates: Sequence[Mapping[str, Any]],
    related_candidates: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Retain Yukon medical-expense source, threshold, arithmetic, and transfer instructions."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 YT428MJ page-93 medical rules require en or fr")
    en = language == "en"
    by_line = {str(field["printed_identifier"]): str(field["field_id"])
               for field in candidates if field.get("page_index") == 92}
    target_id = f"T2203:{edition_id}:line_column:ME.10:0:decimal"
    related = {str(field.get("field_id")) for field in related_candidates}
    if target_id not in related:
        raise ValueError("T2203 Yukon Part 3 line ME destination is missing")
    rows = (
        [
            ("line1-source", "Medical expenses from line 33099 of your return", [], ["1"], [], "data_entry_instruction"),
            ("line2-threshold", "Enter whichever is less: $2,834 or 3% of the amount on line 23600 of your return.", [], ["2"], ["$2,834", "3%", "line 23600"], "data_entry_instruction"),
            ("line3-zero-floor", 'Line 1 minus line 2 (if negative, enter "0")', ["1", "2"], ["3"], ["0"], "calculation_instruction"),
            ("line3-transfer", "Enter this amount on line ME in the YT column in Part 3.", ["3"], ["3"], ["line ME", "YT", "Part 3"], "transfer_instruction"),
        ] if en else [
            ("line1-source", "Frais médicaux selon la ligne 33099 de votre déclaration", [], ["1"], [], "data_entry_instruction"),
            ("line2-threshold", "Inscrivez le montant le moins élevé : 2 834 $ ou 3 % du montant de la ligne 23600 de votre déclaration.", [], ["2"], ["2 834 $", "3 %", "ligne 23600"], "data_entry_instruction"),
            ("line3-zero-floor", 'Ligne 1 moins ligne 2 (si négatif, inscrivez « 0 »)', ["1", "2"], ["3"], ["0"], "calculation_instruction"),
            ("line3-transfer", "Inscrivez ce montant à la ligne FM de la colonne YT de la partie 3.", ["3"], ["3"], ["ligne FM", "YT", "partie 3"], "transfer_instruction"),
        ]
    )
    rules = []
    for key, text, inputs, outputs, constants, kind in rows:
        output_ids = [by_line[line] for line in outputs]
        if key == "line3-transfer":
            output_ids.append(target_id)
        rules.append({"rule_id": f"T2203:{edition_id}:yt428mj-page93-medical:{key}",
            "rule_kind": kind, "rule_text": text, "logic_status": "written_only",
            "extraction_method": "t2203-yt428mj-page93-medical-v1", "source_page_index": 92,
            "input_field_ids": [by_line[line] for line in inputs], "output_field_ids": output_ids,
            "evidence": {"localized_source_text": text, "printed_lines": outputs,
                "fixed_constants": constants,
                "transfer_target_field_ids": [target_id] if key == "line3-transfer" else []}})
    return rules


def extract_t2203_nt428mj_page94_political_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map NT428MJ political contribution, credit, and tax-output rows on PDF page 94."""
    return _extract_t2203_nt428mj_page94_political_pdfplumber(pdf_bytes, edition_id, language)

def extract_t2203_nt428mj_page94_political_rules(
    edition_id: str, language: str, candidates: Sequence[Mapping[str, Any]],
    related_candidates: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Retain the NT contribution-credit and Part 5 transfer instructions as written rules."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NT428MJ page-94 political rules require en or fr")
    en = language == "en"
    by_line = {str(field["printed_identifier"]): str(field["field_id"]) for field in candidates}
    output_id = f"T2203:{edition_id}:line:11:1:decimal"
    if output_id not in {str(field.get("field_id")) for field in related_candidates}:
        raise ValueError("T2203 NT428MJ Part 5 line-11 destination is missing")
    rows = (
        [
            ("line31-source", "Northwest Territories political contributions made in 2025", [], ["31"], ["box 62550"], "data_entry_instruction"),
            ("line32-credit", "Northwest Territories political contributions tax credit (use Worksheet NT428MJ) (maximum $500)", [], ["32"], ["$500", "Worksheet NT428MJ"], "calculation_instruction"),
            ("line33-zero-floor", 'Line 30 minus 32 (if negative, enter "0")', ["32"], ["33"], ["line 30", "0"], "calculation_instruction"),
            ("line33-part5-transfer", "Enter this amount on line 11 in Part 5 of your Form T2203.", ["33"], ["33"], ["Part 5", "line 11"], "transfer_instruction"),
        ] if en else [
            ("line31-source", "Contributions politiques des Territoires du Nord-Ouest versées en 2025", [], ["31"], ["case 62550"], "data_entry_instruction"),
            ("line32-credit", "Crédit d'impôt des Territoires du Nord-Ouest pour contributions politiques (utilisez la feuille de travail NT428MJ) (maximum 500 $)", [], ["32"], ["500 $", "feuille de travail NT428MJ"], "calculation_instruction"),
            ("line33-zero-floor", 'Ligne 30 moins ligne 32 (si négatif, inscrivez « 0 »)', ["32"], ["33"], ["ligne 30", "0"], "calculation_instruction"),
            ("line33-part5-transfer", "Inscrivez ce montant à la ligne 11 de la partie 5 de votre formulaire T2203.", ["33"], ["33"], ["partie 5", "ligne 11"], "transfer_instruction"),
        ]
    )
    rules = []
    for key, text, input_lines, output_lines, constants, kind in rows:
        outputs = [by_line[line] for line in output_lines]
        if key == "line33-part5-transfer":
            outputs.append(output_id)
        rules.append({"rule_id": f"T2203:{edition_id}:nt428mj-page94-political:{key}",
            "rule_kind": kind, "rule_text": text, "logic_status": "written_only",
            "extraction_method": "t2203-nt428mj-page94-political-v1", "source_page_index": 93,
            "input_field_ids": [by_line[line] for line in input_lines], "output_field_ids": outputs,
            "evidence": {"localized_source_text": text, "printed_lines": output_lines,
                "fixed_constants": constants, "unmapped_input_identifiers": ["30"] if key == "line33-zero-floor" else [],
                "transfer_target_field_ids": [output_id] if key == "line33-part5-transfer" else []}})
    return rules


def extract_t2203_nts2mj_page95_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map Northwest Territories spouse-transfer Schedule NT(S2)MJ on page 95."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NT(S2)MJ extraction requires an official language")
    en = language == "en"
    from .pdf_geometry import read_pdf_geometry

    labels = (
        {
            "1": "line 58080", "2": "line 58360", "3": "line 58440",
            "4": "territorial amount designated to you from their forms T2202, TL11A, or TL11C",
            "5": "Add lines 1 to 4", "6-source": "Amount from line 8 of their Form NT428",
            "6": "Spouse's or common-law partner's taxable income",
            "7": "line 58040", "8": "line 23", "9": "line 58560",
            "10": "Add lines 7 to 9", "11": "Spouse's or common-law partner's adjusted taxable income",
            "12": "Line 5 minus line 11",
        } if en else {
            "1": "ligne 58080", "2": "ligne 58360", "3": "ligne 58440",
            "4": "montant territorial qui vous est désigné selon ses formulaires T2202, TL11A ou TL11C",
            "5": "Additionnez les lignes 1 à 4", "6-source": "Montant de la ligne 8 de son formulaire NT428",
            "6": "Revenu imposable de votre époux ou conjoint de fait",
            "7": "ligne 58040", "8": "ligne 23", "9": "ligne 58560",
            "10": "Additionnez les lignes 7 à 9", "11": "Revenu imposable rajusté de votre époux ou conjoint de fait",
            "12": "Ligne 5 moins ligne 11",
        }
    )
    pages = read_pdf_geometry(pdf_bytes, page_indices=(94,))
    if not pages:
        raise ValueError("T2203 NT(S2)MJ page 95 is missing")
    page = pages[0]
    text = " ".join(page.text.split())
    text_tokens = set(re.findall(r"[^\W_]+", text.casefold()))
    title = "Schedule NT(S2)MJ" if en else "Annexe NT(S2)MJ"
    required = (
        [title, "Protected", "maximum $1,000", "51,964", "5.9%", "Enter this amount on line 58640"] if en else
        [title, "Protégé", "maximum 1 000 $", "51 964", "5,9 %", "Inscrivez ce montant à la ligne 58640"]
    )
    if any(not set(re.findall(r"[^\W_]+", item.casefold())) <= text_tokens for item in required):
        raise ValueError("T2203 NT(S2)MJ localized heading or instructions are missing")
    if any(not set(re.findall(r"[^\W_]+", value.casefold())) <= text_tokens for value in labels.values()):
        raise ValueError("T2203 NT(S2)MJ localized labels do not match")

    # Printed line, writable-cell bounds/divider, row bounds, marker anchor and row-marker y.
    specs = [
        ("1",488.75,570.3,552.,213.,237.,576.,228.,"1",228.),
        # The printed addition operators sit inside the left edge of these
        # amount rows; exclude them from the writable whole-dollar region.
        ("2",499.,570.3,552.,237.,264.,576.,255.,"2",255.),
        ("3",499.,570.3,552.,264.,291.,576.,282.,"3",282.),
        ("4",499.,570.3,552.,291.,339.,576.,330.,"4",330.),
        ("5",500.8,570.3,552.,339.,354.,576.,345.,"5",345.),
        ("6-source",227.8,309.3,291.,396. if en else 393.,408. if en else 405.,None,397.,"Amount" if en else "Montant",397.6 if en else 394.6),
        ("6",389.8,471.3,453.,396. if en else 393.,408. if en else 405.,477.,399. if en else 396.,"6",399. if en else 396.),
        ("7",290.8,372.3,354.,411. if en else 408.,423. if en else 420.,378.,414. if en else 411.,"7",414. if en else 411.),
        ("8",290.8,372.3,354.,426. if en else 423.,438. if en else 435.,378.,429. if en else 426.,"8",429. if en else 426.),
        ("9",290.8,372.3,354.,441. if en else 438.,453. if en else 450.,378.,444. if en else 441.,"9",444. if en else 441.),
        ("10",401.8,471.3,453.,456. if en else 453.,468. if en else 465.,477.,459. if en else 456.,"10",459. if en else 456.),
        ("11",500.8,570.3,552.,483. if en else 486.,495. if en else 498.,576.,486. if en else 489.,"11",486. if en else 489.),
        ("12",500.8,570.3,552.,498. if en else 501.,528. if en else 531.,576.,519. if en else 522.,"12",519. if en else 522.),
    ]
    horizontal, vertical = page.axis_aligned_segments()
    words = page.of_kind("word")
    out=[]
    for line,left,right,divider,top,bottom,marker_x,marker_y,anchor,anchor_y in specs:
        marks=[w for w in words if w.text==anchor and abs(w.bbox.top-anchor_y)<1.2 and
               (marker_x is None or abs(w.bbox.left-marker_x)<1.2)]
        covered=left
        for a,b in sorted((a,b) for y,a,b in horizontal if abs(y-bottom)<.25 and b>=left-.7 and a<=right+.7):
            if a>covered+.8: break
            covered=max(covered,b)
        valid_divider=any(abs(x-divider)<.25 and y0<=top+4 and y1>=bottom-.2
                          for x,y0,y1 in vertical)
        if len(marks)!=1 or covered<right-.7 or not valid_divider:
            raise ValueError(f"T2203 NT(S2)MJ line {line} cell geometry is incomplete")
        field_key="6-source" if line=="6-source" else line
        out.append({
            "field_id":f"T2203:{edition_id}:nts2mj:source:nt428-line8:0:decimal" if line=="6-source" else f"T2203:{edition_id}:nts2mj:line:{line}:0:decimal",
            "identifier_kind":"source_amount" if line=="6-source" else "line",
            "printed_identifier":line,"occurrence":0,"section_id":"NT(S2)MJ-spouse-transfer",
            "value_type":"decimal","description":f"NT(S2)MJ {labels[field_key]}.",
            "page_index":94,"bbox":[left+.5,top+.5,right-.5,bottom-.5],
            "label_bbox":[marks[0].bbox.left, marks[0].bbox.top, marks[0].bbox.right, marks[0].bbox.bottom],
            "coordinate_space":page.coordinate_space,
            "extraction_method":"t2203-nts2mj-page95-v1","status":"geometry_candidate_review_required",
            "decimal_divider_x":divider,"evidence":{"localized_source_text":labels[field_key],
                "printed_line":line,"source_page_index":94,"cell_x":[left,right],
                "cell_y":[top,bottom],"decimal_divider_x":divider,
                "runtime_anchor_text":anchor if line=="6-source" else None},
        })
    if len(out)!=13:
        raise ValueError("T2203 NT(S2)MJ must yield 13 writable amount cells")
    return out

def extract_t2203_nts2mj_page95_rules(
    edition_id: str, language: str, candidates: Sequence[Mapping[str, Any]],
    related_candidates: Sequence[Mapping[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Retain Northwest Territories spouse-transfer sources and destination as written rules."""
    if language not in {"en","fr"}:
        raise ValueError("T2203 NT(S2)MJ rules require en or fr")
    en=language=="en"
    by_line={str(c["printed_identifier"]):str(c["field_id"]) for c in candidates}
    target=f"T2203:{edition_id}:line_column:58640.11:0:decimal"
    if target not in {str(c.get("field_id")) for c in (related_candidates or [])}:
        raise ValueError("T2203 NT(S2)MJ Part 3 line-58640 destination is missing")
    rows=(
        [("line1","Enter the amount from line 58080 of their Form NT428.",[],["1"],[]),
         ("line2","Enter the amount from line 58360 of their Form NT428. (maximum $1,000)",[],["2"],["$1,000"]),
         ("line3","Enter the amount from line 58440 of their Form NT428.",[],["3"],[]),
         ("line4","Enter the territorial amount designated to you from their forms T2202, TL11A, or TL11C.",[],["4"],[]),
         ("line5","Add lines 1 to 4.",["1","2","3","4"],["5"],[]),
         ("line6-source","Amount from line 8 of their Form NT428",[],["6-source"],[]),
         ("line6-calculation","If it is more than $51,964, enter the result of the following calculation: Amount from line 8 of their Form NT428 ÷ 5.9% =",["6-source"],["6"],["$51,964","5.9%"]),
         ("line7","Amount from line 58040 of their Form NT428",[],["7"],[]),
         ("line8","Amount from line 23 of their Form NT428",[],["8"],[]),
         ("line9","Amount from line 58560 of their Form NT428",[],["9"],[]),
         ("line10","Add lines 7 to 9.",["7","8","9"],["10"],[]),
         ("line11","Line 6 minus line 10 (if negative, enter \"0\")",["6","10"],["11"],["0"]),
         ("line12","Line 5 minus line 11 (if negative, enter \"0\") Enter this amount on line 58640 in the NT column in Part 3 of your Form T2203.",["5","11"],["12"],["0"]) ] if en else
        [("line1","Inscrivez le montant de la ligne 58080 de son formulaire NT428.",[],["1"],[]),
         ("line2","Inscrivez le montant de la ligne 58360 de son formulaire NT428. (maximum 1 000 $)",[],["2"],["1 000 $"]),
         ("line3","Inscrivez le montant de la ligne 58440 de son formulaire NT428.",[],["3"],[]),
         ("line4","Inscrivez le montant territorial qui vous est désigné selon ses formulaires T2202, TL11A ou TL11C.",[],["4"],[]),
         ("line5","Additionnez les lignes 1 à 4.",["1","2","3","4"],["5"],[]),
         ("line6-source","Montant de la ligne 8 de son formulaire NT428",[],["6-source"],[]),
         ("line6-calculation","S'il est plus de 51 964 $, inscrivez le résultat du calcul suivant : Montant de la ligne 8 de son formulaire NT428 ÷ 5,9 % =",["6-source"],["6"],["51 964 $","5,9 %"]),
         ("line7","Montant de la ligne 58040 de son formulaire NT428",[],["7"],[]),
         ("line8","Montant de la ligne 23 de son formulaire NT428",[],["8"],[]),
         ("line9","Montant de la ligne 58560 de son formulaire NT428",[],["9"],[]),
         ("line10","Additionnez les lignes 7 à 9.",["7","8","9"],["10"],[]),
         ("line11","Ligne 6 moins ligne 10 (si négatif, inscrivez « 0 »)",["6","10"],["11"],["0"]),
         ("line12","Ligne 5 moins ligne 11 (si négatif, inscrivez « 0 ») Inscrivez ce montant à la ligne 58640 de la colonne NT de la partie 3 de votre formulaire T2203.",["5","11"],["12"],["0"]) ]
    )
    rules=[]
    for key,source,inputs,outputs,constants in rows:
        out=[by_line[x] for x in outputs]
        if key=="line12": out.append(target)
        rules.append({"rule_id":f"T2203:{edition_id}:nts2mj:{key}","rule_kind":"transfer_instruction" if key=="line12" else "calculation_instruction",
            "rule_text":source,"logic_status":"written_only","extraction_method":"t2203-nts2mj-page95-v1","source_page_index":94,
            "input_field_ids":[by_line[x] for x in inputs],"output_field_ids":out,
            "evidence":{"localized_source_text":source,"printed_lines":outputs,"fixed_constants":constants,
                "transfer_target_field_ids":[target] if key=="line12" else []}})
    return rules


def extract_t2203_nbs2mj_page41_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map New Brunswick spouse-transfer Schedule NB(S2)MJ on page 41."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NB(S2)MJ extraction requires an official language")
    from .pdf_geometry import read_pdf_geometry

    labels = {
        "en": {
            "title": "Schedule NB(S2)MJ", "1": "Age amount", "2": "Pension income amount",
            "3": "Disability amount", "4": "Tuition amounts", "5": "Add lines 1 to 4",
            "6": "Spouse's or common-law partner's taxable income", "7": "Amount from line 58040",
            "8": "Amount from line 25", "9": "Amount from line 58560", "10": "Add lines 7 to 9",
            "11": "Spouse's or common-law partner's adjusted taxable income",
            "12": "New Brunswick amounts transferred from your spouse or common-law partner",
            "source": "Amount from line 8 of their Form NB428",
        },
        "fr": {
            "title": "Annexe NB(S2)MJ", "1": "Montant en raison de l'âge", "2": "Montant pour revenu de pension",
            "3": "Montant pour personnes handicapées", "4": "Frais de scolarité", "5": "Additionnez les lignes 1 à 4",
            "6": "Revenu imposable de votre époux ou conjoint de fait", "7": "Montant de la ligne 58040",
            "8": "Montant de la ligne 25", "9": "Montant de la ligne 58560", "10": "Additionnez les lignes 7 à 9",
            "11": "Revenu imposable rajusté de votre époux ou conjoint de fait",
            "12": "Montants du Nouveau-Brunswick transférés de votre époux ou conjoint de fait",
            "source": "Montant de la ligne 8 de son formulaire NB428",
        },
    }[language]
    # line, occurrence, cell x bounds, English row bounds, French row bounds,
    # cents divider, marker x/y, operator exclusion
    specs = [
        ("1",0,488.75,570.30,210.,234.,213.,237.,552.,576.,225.,False),
        ("2",0,488.75,570.30,234.,258.,237.,261.,552.,576.,249.,True),
        ("3",0,488.75,570.30,258.,282.,261.,285.,552.,576.,273.,True),
        ("4",0,488.75,570.30,282.,327.,285.,330.,552.,576.,318.,True),
        ("5",0,488.75,570.30,327.,339.,330.,342.,552.,576.,330.,True),
        ("6",0,230.75,312.25,378.,390.,381.,393.,294.,477.,0.,False),
        ("6",1,389.75,471.25,378.,390.,381.,393.,453.,477.,381.,False),
        ("7",0,290.75,372.25,390.,402.,393.,405.,354.,378.,393.,False),
        ("8",0,290.75,372.25,402.,414.,405.,417.,354.,378.,405.,True),
        ("9",0,290.75,372.25,414.,426.,417.,429.,354.,378.,417.,True),
        ("10",0,290.75,372.25,426.,438.,429.,441.,354.,477.,429.,True),
        ("10",1,389.75,471.25,426.,438.,429.,441.,453.,477.,429.,True),
        ("11",0,389.75,471.25,438.,462.,441.,465.,453.,576.,453.,True),
        ("11",1,488.75,570.25,438.,462.,441.,465.,552.,576.,453.,True),
        ("12",0,488.75,570.50,462.,495.,465.,498.,552.,576.,486.,True),
    ]
    pages = read_pdf_geometry(pdf_bytes, page_indices=(40,))
    if not pages:
        raise ValueError("T2203 NB(S2)MJ page 41 is missing")
    page = pages[0]
    source_tokens = set(re.findall(r"[^\W_]+", page.text.casefold()))
    required = (labels["title"], "51,306" if language == "en" else "51 306 $",
                "9.4%" if language == "en" else "9,4 %", labels["12"], "58640")
    if any(not set(re.findall(r"[^\W_]+", phrase.casefold())) <= source_tokens for phrase in required):
        raise ValueError("T2203 NB(S2)MJ page 41 localized content does not match")
    horizontal, vertical = page.axis_aligned_segments()
    words = page.of_kind("word")

    def phrase_count(phrase: str) -> int:
        tokens = [token.casefold() for token in re.findall(r"[^\W_]+", phrase)]
        word_tokens = [word.text.casefold() for word in words if word.text]
        return sum(word_tokens[index:index + len(tokens)] == tokens
                   for index in range(len(word_tokens) - len(tokens) + 1))

    candidates=[]
    for line,occ,left,right,et,eb,ft,fb,divider,marker_x,marker_y,operator in specs:
        top,bottom=(ft,fb) if language=="fr" else (et,eb)
        if line=="6" and occ==0:
            phrase=labels["source"]
            if phrase_count(phrase) != 1:
                raise ValueError("T2203 NB(S2)MJ line 6 source label is not unique")
            # The printed line identifier for this source box is the 6
            # beside the explanatory branch; retain it as the anchor.
            anchor_x,anchor_y=(287.1,360.6) if language=="fr" else (245.1,357.6)
            anchors=[w for w in words if w.text=="6"
                     and abs(w.bbox.left-anchor_x)<1. and abs(w.bbox.top-anchor_y)<1.]
            if len(anchors)!=1:
                raise ValueError("T2203 NB(S2)MJ line 6 source number is not unique")
            marker_bbox=[anchors[0].bbox.left,anchors[0].bbox.top,anchors[0].bbox.right,anchors[0].bbox.bottom]
            left,right,divider=(221.75,303.25,285.) if language=="fr" else (230.75,312.25,294.)
        else:
            my=marker_y+(3. if language=="fr" else 0.)
            matches=[w for w in words if w.text==line and abs(w.bbox.left-marker_x)<1. and abs(w.bbox.top-my)<1.5]
            if len(matches)!=1:
                raise ValueError(f"T2203 NB(S2)MJ line {line} marker is not unique")
            marker_bbox=[matches[0].bbox.left,matches[0].bbox.top,matches[0].bbox.right,matches[0].bbox.bottom]
        x0=left+(12. if operator else 0.)
        covered=max((r for y,l,r in horizontal if abs(y-bottom)<.25 and l<=right+.7 and r>=x0-.7),default=0.)
        if covered<right-.7 or not any(abs(x-divider)<.4 and y0-.25<=top and y1+.25>=bottom for x,y0,y1 in vertical):
            raise ValueError(f"T2203 NB(S2)MJ line {line} occurrence {occ} cell geometry is missing")
        desc=labels.get(line,labels["6"])
        if line=="6" and occ==0: desc=labels["source"]
        if line=="10" and occ==1: desc="Line 10 amount carried to the line-11 calculation" if language=="en" else "Montant de la ligne 10 reporté au calcul de la ligne 11"
        if line=="11" and occ==1: desc="Line 11 amount carried to the line-12 calculation" if language=="en" else "Montant de la ligne 11 reporté au calcul de la ligne 12"
        candidates.append({"field_id":f"T2203:{edition_id}:nbs2mj:line:{line}:{occ}:decimal",
            "identifier_kind":"line","printed_identifier":line,"section_id":"NB(S2)MJ","occurrence":occ,
            "value_type":"decimal","description":desc,"page_index":40,"bbox":[x0+.5,top+.5,right-.5,bottom-.5],
            "label_bbox":marker_bbox,"coordinate_space":page.coordinate_space,
            "extraction_method":"t2203-nbs2mj-page41-v1","status":"geometry_candidate_review_required",
            "decimal_divider_x":divider,"evidence":{"form_section":"Schedule NB(S2)MJ","printed_line":line,
                "occurrence":occ,"localized_source_text":desc,"cell_x":[left,right],"cell_y":[top,bottom],
                "decimal_divider_x":divider,"fixed_constants":{"2":"$1,000 maximum","6":"$51,306 threshold and 9.4% divisor"}.get(line),
                "operator_excluded":operator}})
    if len(candidates)!=15: raise ValueError("T2203 NB(S2)MJ page 41 must yield 15 fields")
    return candidates


def extract_t2203_nbs2mj_page41_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
    all_candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve NB(S2)MJ spouse-transfer instructions without evaluating tax logic."""
    if language not in {"en","fr"}: raise ValueError("T2203 NB(S2)MJ rules require an official language")
    by_line: dict[str,dict[int,str]]={}
    for f in candidates: by_line.setdefault(f["printed_identifier"],{})[f["occurrence"]]=f["field_id"]
    field=lambda line,occ=0:by_line[line][occ]
    source={"en":{
        "1":"Transfer the spouse's or common-law partner's amount from Form NB428 line 58080",
        "2":"Transfer the spouse's or common-law partner's amount from Form NB428 line 58360; maximum $1,000",
        "3":"Transfer the spouse's or common-law partner's amount from Form NB428 line 58440",
        "4":"Transfer the provincial tuition amount designated from Forms T2202, TL11A, or TL11C",
        "5":"Add lines 1 to 4","6direct":"If spouse taxable income on line 26000 is $51,306 or less, enter that amount on line 6",
        "6source":"If spouse taxable income exceeds $51,306, use the amount from line 8 of Form NB428",
        "6calc":"Divide the line-8 amount from Form NB428 by 9.4% and enter the result on line 6",
        "7":"Amount from line 58040 of spouse's Form NB428","8":"Amount from line 25 of spouse's Form NB428",
        "9":"Amount from line 58560 of spouse's Form NB428","10":"Add lines 7 to 9","10copy":"Carry line 10 to the line-11 calculation",
        "11":"Line 6 minus line 10; enter zero if negative","11copy":"Carry line 11 to the line-12 calculation",
        "12":"Line 5 minus line 11; enter zero if negative",
        "transfer":"Enter line 12 on line 58640 in the NB column of Part 3 of Form T2203",
    },"fr":{
        "1":"Transférez le montant de la ligne 58080 du formulaire NB428 de l'époux ou conjoint de fait",
        "2":"Transférez le montant de la ligne 58360 du formulaire NB428; maximum 1 000 $",
        "3":"Transférez le montant de la ligne 58440 du formulaire NB428 de l'époux ou conjoint de fait",
        "4":"Transférez le montant provincial pour frais de scolarité qui vous est désigné selon les formulaires T2202, TL11A ou TL11C",
        "5":"Additionnez les lignes 1 à 4","6direct":"Si le revenu imposable de l'époux à la ligne 26000 est de 51 306 $ ou moins, inscrivez ce montant à la ligne 6",
        "6source":"Si le revenu imposable de l'époux dépasse 51 306 $, utilisez le montant de la ligne 8 du formulaire NB428",
        "6calc":"Divisez le montant de la ligne 8 du formulaire NB428 par 9,4 % et inscrivez le résultat à la ligne 6",
        "7":"Montant de la ligne 58040 du formulaire NB428 de l'époux","8":"Montant de la ligne 25 du formulaire NB428 de l'époux",
        "9":"Montant de la ligne 58560 du formulaire NB428 de l'époux","10":"Additionnez les lignes 7 à 9","10copy":"Reportez la ligne 10 au calcul de la ligne 11",
        "11":"Ligne 6 moins ligne 10; inscrivez zéro si négatif","11copy":"Reportez la ligne 11 au calcul de la ligne 12",
        "12":"Ligne 5 moins ligne 11; inscrivez zéro si négatif",
        "transfer":"Inscrivez la ligne 12 à la ligne 58640 dans la colonne NB de la partie 3 du formulaire T2203",
    }}[language]
    rules=[]
    def add(key,line,inputs,outputs,condition=None,constants=None):
        rules.append({"rule_id":f"T2203:{edition_id}:nbs2mj-page41:{key}","rule_kind":"calculation_instruction",
            "rule_text":source[line],"logic_status":"written_only","extraction_method":"t2203-nbs2mj-page41-v1",
            "source_page_index":40,"input_field_ids":inputs,"output_field_ids":outputs,"condition_text":condition,
            "evidence":{"form_section":"Schedule NB(S2)MJ","printed_line":line,
                "localized_source_text":source[line],"fixed_constants":constants or []}})
    resident="Spouse or common-law partner was a New Brunswick resident at year end" if language=="en" else "L'époux ou conjoint de fait était résident du Nouveau-Brunswick à la fin de l'année"
    for line in ("1","2","3","4"): add(f"line{line}-spouse-source",line,[],[field(line)],resident,["$1,000 maximum"] if line=="2" else None)
    add("line5-sum","5",[field(str(n)) for n in range(1,5)],[field("5")])
    cond="Taxable income from spouse's return, line 26000, is $51,306 or less" if language=="en" else "Le revenu imposable de la déclaration de l'époux, ligne 26000, est de 51 306 $ ou moins"
    over="Taxable income exceeds $51,306" if language=="en" else "Le revenu imposable dépasse 51 306 $"
    add("line6-direct-source","6direct",[],[field("6",1)],cond)
    add("line6-form428-source","6source",[],[field("6",0)],over)
    add("line6-divide-by-rate","6calc",[field("6",0)],[field("6",1)],over,["9.4%" if language=="en" else "9,4 %"])
    for line in ("7","8","9"): add(f"line{line}-spouse-source",line,[],[field(line)])
    add("line10-sum","10",[field(str(n)) for n in range(7,10)],[field("10",0)])
    add("line10-carry-forward","10copy",[field("10",0)],[field("10",1)])
    add("line11-zero-floor","11",[field("6",1),field("10",1)],[field("11",0)])
    add("line11-carry-forward","11copy",[field("11",0)],[field("11",1)])
    add("line12-zero-floor","12",[field("5"),field("11",1)],[field("12")])
    target=next(f["field_id"] for f in all_candidates if f.get("field_id")==f"T2203:{edition_id}:line_column:58640.7:0:decimal")
    add("line12-part3-transfer","transfer",[field("12")],[target])
    if len(rules)!=17: raise ValueError("T2203 NB(S2)MJ rules must yield 17 localized instructions")
    return rules


def extract_t2203_mbs2mj_page60_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map Manitoba spouse-transfer Schedule MB(S2)MJ on page 60."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 MB(S2)MJ extraction requires an official language")
    en = language == "en"
    from .pdf_geometry import read_pdf_geometry
    labels = ({
        "title": "Schedule MB(S2)MJ", "1": "Age amount", "2": "Pension income amount",
        "3": "Disability amount", "4": "Tuition and education amounts", "5": "Add lines 1 to 4",
        "6": "Spouse's or common-law partner's taxable income", "7": "Amount from line 58040",
        "8": "Amount from line 28", "9": "Amount from line 58560", "10": "Add lines 7 to 9",
        "11": "Spouse's or common-law partner's adjusted taxable income",
        "12": "Manitoba amounts transferred from your spouse or common-law partner",
        "source": "Amount from line 8 of their Form MB428",
    } if en else {
        "title": "Annexe MB(S2)MJ", "1": "Montant en raison de l'âge", "2": "Montant pour revenu de pension",
        "3": "Montant pour personnes handicapées", "4": "Frais de scolarité et montant relatif aux études",
        "5": "Additionnez les lignes 1 à 4", "6": "Revenu imposable de votre époux ou conjoint de fait",
        "7": "Montant de la ligne 58040", "8": "Montant de la ligne 28",
        "9": "Montant de la ligne 58560", "10": "Additionnez les lignes 7 à 9",
        "11": "Revenu imposable rajusté de votre époux ou conjoint de fait",
        "12": "Montants du Manitoba transférés de votre époux ou conjoint de fait",
        "source": "Montant de la ligne 8 de son formulaire MB428",
    })
    # line, occurrence, horizontal cell bounds, EN bounds, FR bounds,
    # cents divider, marker position, operator gutter.
    specs = [
        ("1", 0, 488.75, 570.30, 213., 237., 216., 240., 552., 576., 228., False),
        ("2", 0, 488.75, 570.30, 237., 261., 240., 264., 552., 576., 252., True),
        ("3", 0, 488.75, 570.30, 261., 285., 264., 288., 552., 576., 276., True),
        ("4", 0, 488.75, 570.30, 285., 330., 288., 333., 552., 576., 321., True),
        ("5", 0, 488.75, 570.30, 330., 342., 333., 345., 552., 576., 333., True),
        ("6", 0, 227.75, 309.25, 387., 399., 384., 396., 291., 477., 390., False),
        ("6", 1, 389.75, 471.25, 387., 399., 384., 396., 453., 477., 390., False),
        ("7", 0, 290.75, 372.25, 399., 411., 396., 408., 354., 378., 402., False),
        ("8", 0, 290.75, 372.25, 411., 423., 408., 420., 354., 378., 414., True),
        ("9", 0, 290.75, 372.25, 423., 435., 420., 432., 354., 378., 426., True),
        ("10", 0, 290.75, 372.25, 435., 447., 432., 444., 354., 477., 438., True),
        ("10", 1, 389.75, 471.25, 435., 447., 432., 444., 453., 477., 438., True),
        ("11", 0, 389.75, 471.25, 447., 471., 444., 468., 453., 576., 462., True),
        ("11", 1, 488.75, 570.25, 447., 471., 444., 468., 552., 576., 462., True),
        ("12", 0, 488.75, 570.50, 471., 504., 468., 501., 552., 576., 495., True),
    ]
    pages = read_pdf_geometry(pdf_bytes, page_indices=(59,))
    if not pages:
        raise ValueError("T2203 MB(S2)MJ page 60 is missing")
    page = pages[0]
    source_tokens = set(re.findall(r"[^\W_]+", page.text.casefold()))
    required = (labels["title"], labels["12"], "47,000" if en else "47 000 $",
                "10.8%" if en else "10,8 %", "58640")
    if any(not set(re.findall(r"[^\W_]+", fragment.casefold())) <= source_tokens for fragment in required):
        raise ValueError("T2203 MB(S2)MJ page 60 localized content does not match")
    horizontal, vertical = page.axis_aligned_segments()
    words = page.of_kind("word")

    def phrase_count(phrase: str) -> int:
        tokens = [token.casefold() for token in re.findall(r"[^\W_]+", phrase)]
        word_tokens = [word.text.casefold() for word in words if word.text]
        return sum(word_tokens[index:index + len(tokens)] == tokens
                   for index in range(len(word_tokens) - len(tokens) + 1))

    out: list[dict[str, Any]] = []
    for line, occurrence, left, right, en_top, en_bottom, fr_top, fr_bottom, divider, marker_x, marker_y, operator in specs:
        top, bottom = (en_top, en_bottom) if en else (fr_top, fr_bottom)
        if line == "11":
            top = bottom - 12.
        if line == "6" and occurrence == 0:
            if phrase_count(labels["source"]) != 1:
                raise ValueError("T2203 MB(S2)MJ line-6 source label is not unique")
            source_marker_x, source_marker_y = (245.1, 366.6) if en else (287.1, 363.6)
            markers = [word for word in words if word.text == "6"
                       and abs(word.bbox.left - source_marker_x) < 1.
                       and abs(word.bbox.top - source_marker_y) < 1.]
        else:
            localized_marker_y = marker_y
            if not en:
                localized_marker_y += 3. if line in {"1", "2", "3", "4", "5"} else -3.
            markers = [word for word in words if word.text == line
                       and abs(word.bbox.left - marker_x) < 1.
                       and abs(word.bbox.top - localized_marker_y) < 1.5]
        x0 = left + (12. if operator else 0.)
        coverage = x0
        for seg_left, seg_right in sorted((seg_left, seg_right) for y, seg_left, seg_right in horizontal
                                           if abs(y - bottom) < .25 and seg_right >= x0 - .7
                                           and seg_left <= right + .7):
            if seg_left > coverage + .8:
                break
            coverage = max(coverage, seg_right)
        if len(markers) != 1 or coverage < right - .7 or not any(
            abs(x - divider) < .4 and y0 - .25 <= top and y1 + 1.2 >= bottom
            for x, y0, y1 in vertical
        ):
            raise ValueError(f"T2203 MB(S2)MJ line {line} occurrence {occurrence} geometry is missing")
        description = labels.get(line, labels["6"])
        if line == "6" and occurrence == 0:
            description = labels["source"]
        elif line == "6":
            description = ("Taxable income entered directly for the under-$47,000 branch" if en else
                           "Revenu imposable inscrit directement pour la tranche de 47 000 $ ou moins")
        elif line == "10" and occurrence == 1:
            description = ("Line 10 amount carried to the line-11 calculation" if en else
                           "Montant de la ligne 10 reporté au calcul de la ligne 11")
        elif line == "11" and occurrence == 1:
            description = ("Line 11 amount carried to the line-12 calculation" if en else
                           "Montant de la ligne 11 reporté au calcul de la ligne 12")
        out.append({
            "field_id": f"T2203:{edition_id}:mbs2mj:line:{line}:{occurrence}:decimal",
            "identifier_kind": "line", "printed_identifier": line, "section_id": "MB(S2)MJ",
            "occurrence": occurrence, "value_type": "decimal",
            "description": f"MB(S2)MJ line {line}: {description}.", "page_index": 59,
            "bbox": [x0 + .5, top + .5, right - .5, bottom - .5],
            "label_bbox": [markers[0].bbox.left, markers[0].bbox.top, markers[0].bbox.right, markers[0].bbox.bottom],
            "coordinate_space": page.coordinate_space,
            "extraction_method": "t2203-mbs2mj-page60-v1",
            "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
            "evidence": {"form_section": "Schedule MB(S2)MJ", "printed_line": line,
                "occurrence": occurrence, "localized_source_text": description,
                "cell_x": [left, right], "cell_y": [top, bottom],
                "decimal_divider_x": divider,
                "fixed_constants": {"2": "$1,000 maximum", "6": "$47,000 threshold and 10.8% divisor"}.get(line),
                "operator_excluded": operator},
        })
    if len(out) != 15:
        raise ValueError("T2203 MB(S2)MJ page 60 must yield fifteen fields")
    return out


def extract_t2203_mbs2mj_page60_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
    all_candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve Manitoba spouse-transfer directions without evaluating tax logic."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 MB(S2)MJ rules require an official language")
    by_line: dict[str, dict[int, str]] = {}
    for candidate in candidates:
        by_line.setdefault(candidate["printed_identifier"], {})[candidate["occurrence"]] = candidate["field_id"]
    field = lambda line, occurrence=0: by_line[line][occurrence]
    source = ({
        "1": "Transfer the spouse's or common-law partner's age amount from line 58080 of Form MB428",
        "2": "Transfer the spouse's or common-law partner's pension income amount from line 58360 of Form MB428; maximum $1,000",
        "3": "Transfer the spouse's or common-law partner's disability amount from line 58440 of Form MB428",
        "4": "Enter the provincial tuition amount designated from Forms T2202, TL11A, or TL11C; if the spouse was not a Manitoba resident, use Schedule MB(S11)MJ",
        "5": "Add lines 1 to 4",
        "6direct": "If the spouse's taxable income on line 26000 is $47,000 or less, enter it on line 6",
        "6source": "If the spouse's taxable income exceeds $47,000, use the amount from line 8 of Form MB428",
        "6calc": "Divide the amount from line 8 of Form MB428 by 10.8% and enter the result on line 6",
        "7": "Transfer the amount from line 58040 of the spouse's Form MB428",
        "8": "Transfer the amount from line 28 of the spouse's Form MB428",
        "9": "Transfer the amount from line 58560 of the spouse's Form MB428",
        "10": "Add lines 7 to 9", "10copy": "Carry the line-10 amount to the line-11 calculation",
        "11": "Subtract line 10 from line 6; enter zero if negative",
        "11copy": "Carry the line-11 amount to the line-12 calculation",
        "12": "Subtract line 11 from line 5; enter zero if negative",
        "transfer": "Enter line 12 on line 58640 in the MB column of Part 3 of Form T2203",
    } if language == "en" else {
        "1": "Transférez le montant en raison de l'âge de l'époux ou conjoint de fait de la ligne 58080 du formulaire MB428",
        "2": "Transférez le montant pour revenu de pension de l'époux ou conjoint de fait de la ligne 58360 du formulaire MB428; maximum 1 000 $",
        "3": "Transférez le montant pour personnes handicapées de l'époux ou conjoint de fait de la ligne 58440 du formulaire MB428",
        "4": "Inscrivez le montant provincial pour frais de scolarité qui vous est désigné selon les formulaires T2202, TL11A ou TL11C; si l'époux n'était pas résident du Manitoba, utilisez l'annexe MB(S11)MJ",
        "5": "Additionnez les lignes 1 à 4",
        "6direct": "Si le revenu imposable de l'époux à la ligne 26000 est de 47 000 $ ou moins, inscrivez-le à la ligne 6",
        "6source": "Si le revenu imposable de l'époux dépasse 47 000 $, utilisez le montant de la ligne 8 du formulaire MB428",
        "6calc": "Divisez le montant de la ligne 8 du formulaire MB428 par 10,8 % et inscrivez le résultat à la ligne 6",
        "7": "Transférez le montant de la ligne 58040 du formulaire MB428 de l'époux",
        "8": "Transférez le montant de la ligne 28 du formulaire MB428 de l'époux",
        "9": "Transférez le montant de la ligne 58560 du formulaire MB428 de l'époux",
        "10": "Additionnez les lignes 7 à 9", "10copy": "Reportez le montant de la ligne 10 au calcul de la ligne 11",
        "11": "Soustrayez la ligne 10 de la ligne 6; inscrivez zéro si le résultat est négatif",
        "11copy": "Reportez le montant de la ligne 11 au calcul de la ligne 12",
        "12": "Soustrayez la ligne 11 de la ligne 5; inscrivez zéro si le résultat est négatif",
        "transfer": "Inscrivez la ligne 12 à la ligne 58640 de la colonne MB de la partie 3 du formulaire T2203",
    })
    rules: list[dict[str, Any]] = []
    def add(key: str, text_key: str, inputs: list[str], outputs: list[str], condition: str | None = None,
            constants: list[str] | None = None) -> None:
        rules.append({
            "rule_id": f"T2203:{edition_id}:mbs2mj-page60:{key}",
            "rule_kind": "calculation_instruction", "rule_text": source[text_key],
            "logic_status": "written_only", "extraction_method": "t2203-mbs2mj-page60-v1",
            "source_page_index": 59, "input_field_ids": inputs, "output_field_ids": outputs,
            "condition_text": condition,
            "evidence": {"form_section": "Schedule MB(S2)MJ", "localized_source_text": source[text_key],
                         "fixed_constants": constants or []},
        })
    resident = ("Spouse or common-law partner was a Manitoba resident at year end" if language == "en"
                else "L'époux ou conjoint de fait était résident du Manitoba à la fin de l'année")
    for line in ("1", "2", "3", "4"):
        add(f"line{line}-spouse-source", line, [], [field(line)], resident,
            ["$1,000 maximum" if language == "en" else "maximum 1 000 $"] if line == "2" else None)
    add("line5-sum", "5", [field(str(number)) for number in range(1, 5)], [field("5")])
    direct = ("Spouse taxable income on line 26000 is $47,000 or less" if language == "en"
              else "Le revenu imposable de l'époux à la ligne 26000 est de 47 000 $ ou moins")
    over = ("Spouse taxable income exceeds $47,000" if language == "en"
            else "Le revenu imposable de l'époux dépasse 47 000 $")
    add("line6-direct-source", "6direct", [], [field("6", 1)], direct)
    add("line6-form428-source", "6source", [], [field("6", 0)], over)
    add("line6-divide-by-rate", "6calc", [field("6", 0)], [field("6", 1)], over,
        ["10.8%" if language == "en" else "10,8 %"])
    for line in ("7", "8", "9"):
        add(f"line{line}-spouse-source", line, [], [field(line)])
    add("line10-sum", "10", [field(str(number)) for number in range(7, 10)], [field("10", 0)])
    add("line10-carry-forward", "10copy", [field("10", 0)], [field("10", 1)])
    add("line11-zero-floor", "11", [field("6", 1), field("10", 1)], [field("11", 0)])
    add("line11-carry-forward", "11copy", [field("11", 0)], [field("11", 1)])
    add("line12-zero-floor", "12", [field("5"), field("11", 1)], [field("12")])
    target_id = f"T2203:{edition_id}:line_column:58640.9:0:decimal"
    if not any(candidate.get("field_id") == target_id for candidate in all_candidates):
        raise ValueError("T2203 MB(S2)MJ Part 3 line-58640 destination is missing")
    add("line12-part3-transfer", "transfer", [field("12")], [target_id])
    if len(rules) != 17:
        raise ValueError("T2203 MB(S2)MJ page 60 must yield seventeen localized instructions")
    return rules


def extract_t2203_mb428mj_page62_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map writable calculations on Manitoba's basic and age amount worksheet."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 MB428MJ page 62 requires an official language")
    en = language == "en"
    from .pdf_geometry import read_pdf_geometry

    pages = read_pdf_geometry(pdf_bytes, page_indices=(61,))
    if not pages:
        raise ValueError("T2203 MB428MJ worksheet page 62 is missing")
    page = pages[0]
    text = " ".join(page.text.split())
    text_tokens = set(re.findall(r"[^\W_]+", text.casefold()))
    required = ("Worksheet MB428MJ", "Basic personal amount", "Age amount", "58040", "58080") if en else (
        "Feuille de travail MB428MJ", "Montant personnel de base", "Montant en raison de l'âge", "58040", "58080")
    if any(not set(re.findall(r"[^\W_]+", phrase.casefold())) <= text_tokens for phrase in required):
        raise ValueError("T2203 MB428MJ page 62 localized worksheet text does not match")
    # Cells are charted from the printed vector rules. Constants (15,780,
    # 3,728, thresholds and 15%) are intentionally not writable fields.
    rows = [
        ("58040", "2", 389.75, 471.25, 201., 213., 210., 222., 453., 477., 208.),
        ("58040", "4", 401.75, 471.25, 225., 237., 234., 246., 453., 477., 232.),
        ("58040", "6", 401.75, 471.25, 249., 261., 258., 270., 453., 477., 256.),
        ("58040", "8", 401.75, 471.25, 273., 285., 282., 294., 453., 477., 280.),
        ("58040", "9", 500.75, 570.30, 285., 309., 294., 318., 552., 576., 304.),
        ("58080", "2", 389.75, 471.25, 411., 423., 420., 432., 453., 477., 418.),
        ("58080", "4", 401.75, 471.25, 435., 447., 444., 456., 453., 477., 442.),
        ("58080", "6", 401.75, 471.25, 459., 471., 468., 480., 453., 576., 466.),
        ("58080", "7", 500.75, 570.30, 471., 495., 480., 504., 552., 576., 490.),
    ]
    horizontal, vertical = page.axis_aligned_segments()
    words = page.of_kind("word")
    out = []
    for section, step, x0, x1, et, eb, ft, fb, div, marker_x, marker_y in rows:
        top, bottom = (et, eb) if en else (ft, fb)
        if not en:
            marker_y += 9.
        if not any(abs(y-bottom) < .2 and x0-1. <= left and right <= x1+1.
                   for y,left,right in horizontal):
            raise ValueError(f"T2203 MB428MJ {section} step {step} lower cell edge is missing")
        if not any(abs(x-div) < .2 and y0 <= top+.2 and y1 >= bottom-.2
                   for x,y0,y1 in vertical):
            # Final result cells use a full boxed value with a cents divider.
            if step not in {"9", "7"}:
                raise ValueError(f"T2203 MB428MJ {section} step {step} cents divider is missing")
        marker = [w for w in words if w.text == step
                  and abs((w.bbox.top+w.bbox.bottom)/2-marker_y) < 4
                  and w.bbox.left >= marker_x-3]
        if not marker:
            raise ValueError(f"T2203 MB428MJ {section} step {step} printed marker is missing")
        label = [marker[0].bbox.left, marker[0].bbox.top, marker[0].bbox.right, marker[0].bbox.bottom]
        role = "worksheet_step"
        localized_description = (
            f"MB428MJ line {section}, worksheet step {step} amount."
            if en else f"Montant de l'étape {step} de la ligne {section} du MB428MJ."
        )
        out.append({
            "field_id": f"T2203:{edition_id}:mb428mj-page62:{section}:{step}:decimal",
            "identifier_kind": role, "printed_identifier": step, "section_id": section,
            "occurrence": 0, "value_type": "decimal",
            "description": localized_description,
            "page_index": 61, "bbox": [x0+.5, top+.5, x1-.5, bottom-.5],
            "label_bbox": label, "coordinate_space": page.coordinate_space,
            "extraction_method": "t2203-mb428mj-page62-v1",
            "status": "geometry_candidate_review_required", "decimal_divider_x": div,
            "evidence": {"form_section": section, "worksheet_step": step,
                "localized_source_text": text, "cell_x": [x0,x1], "cell_y": [top,bottom],
                "decimal_divider_x": div, "fixed_values_excluded": True},
        })
    if len(out) != 9:
        raise ValueError("T2203 MB428MJ page 62 must yield 9 writable cells")
    return out


def extract_t2203_mb428mj_page62_rules(
    edition_id: str, language: str, candidates: Sequence[Mapping[str, Any]],
    related_candidates: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Record bilingual written directions and Part 3 destinations, without tax logic."""
    en = language == "en"
    if language not in {"en", "fr"}:
        raise ValueError("T2203 MB428MJ page 62 rules require an official language")
    ids = {(str(c["section_id"]),str(c["printed_identifier"])):str(c["field_id"]) for c in candidates}
    targets = {str(c["field_id"]) for c in related_candidates}
    dest40=f"T2203:{edition_id}:line_column:58040.9:0:decimal"
    dest80=f"T2203:{edition_id}:line_column:58080.9:0:decimal"
    if not {dest40, dest80}.issubset(targets):
        raise ValueError("T2203 MB428MJ Part 3 destination is missing")
    descriptions = {
        "58040": ("Enter line 23600 from the return.", "Subtract line 3 from line 2; if negative, enter 0.",
                  "Divide line 4 by the $200,000 threshold.", "Multiply line 6 by the $15,780 base amount.",
                  "Enter line 1 minus line 8, or zero if negative, on line 58040 in Part 3."),
        "58080": ("Enter line 23600 from the return.", "Subtract line 3 from line 2; if negative, enter 0.",
                  "Multiply line 4 by the 15% rate.", "Enter line 1 minus line 6, or zero if negative, on line 58080 in Part 3."),
    }
    french = {
        "58040": ("Inscrivez la ligne 23600 de la déclaration.", "Soustrayez la ligne 3 de la ligne 2; si le résultat est négatif, inscrivez 0.",
                  "Divisez la ligne 4 par le seuil de 200 000 $.", "Multipliez la ligne 6 par le montant de base de 15 780 $.",
                  "Inscrivez la ligne 1 moins la ligne 8, ou zéro si le résultat est négatif, à la ligne 58040 de la partie 3."),
        "58080": ("Inscrivez la ligne 23600 de la déclaration.", "Soustrayez la ligne 3 de la ligne 2; si le résultat est négatif, inscrivez 0.",
                  "Multipliez la ligne 4 par le taux de 15 %.", "Inscrivez la ligne 1 moins la ligne 6, ou zéro si le résultat est négatif, à la ligne 58080 de la partie 3."),
    }
    texts = descriptions if en else french
    rules=[]
    def add(section,key,step,text,inputs=(),outputs=(),constants=(),condition=None):
        rules.append({"rule_id":f"T2203:{edition_id}:mb428mj-page62:{key}",
            "rule_kind":"calculation_instruction","rule_text":text,"logic_status":"written_only",
            "extraction_method":"t2203-mb428mj-page62-v1","source_page_index":61,
            "input_field_ids":list(inputs),"output_field_ids":list(outputs),"condition_text":condition,
            "evidence":{"form_section":section,"fixed_constants":list(constants)}})
    add("58040","basic-source","2",texts["58040"][0],outputs=[ids[("58040","2")]])
    add("58040","basic-floor","4",texts["58040"][1],inputs=[ids[("58040","2")]],outputs=[ids[("58040","4")]])
    add("58040","basic-ratio","6",texts["58040"][2],inputs=[ids[("58040","4")]],outputs=[ids[("58040","6")]],constants=["$200,000" if en else "200 000 $"])
    add("58040","basic-base-multiply","8",texts["58040"][3],inputs=[ids[("58040","6")]],outputs=[ids[("58040","8")]],constants=["$15,780" if en else "15 780 $"])
    add("58040","basic-result","9",texts["58040"][4],inputs=[ids[("58040","2")],ids[("58040","8")]],outputs=[ids[("58040","9")],dest40],constants=["$200,000/$400,000 thresholds" if en else "seuils de 200 000 $/400 000 $"])
    add("58080","age-source","2",texts["58080"][0],outputs=[ids[("58080","2")]])
    add("58080","age-floor","4",texts["58080"][1],inputs=[ids[("58080","2")]],outputs=[ids[("58080","4")]])
    add("58080","age-rate","6",texts["58080"][2],inputs=[ids[("58080","4")]],outputs=[ids[("58080","6")]],constants=["15%"])
    add("58080","age-result","7",texts["58080"][3],inputs=[ids[("58080","2")],ids[("58080","6")]],outputs=[ids[("58080","7")],dest80],constants=["$3,728; $27,749/$52,602 thresholds" if en else "3 728 $; seuils de 27 749 $/52 602 $"])
    add("58040","basic-low-income-branch","1",
        "Enter $15,780 on line 58040 when line 23600 is less than $200,000." if en else
        "Inscrivez 15 780 $ à la ligne 58040 si la ligne 23600 est inférieure à 200 000 $.",
        constants=["$15,780; $200,000" if en else "15 780 $; 200 000 $"])
    add("58040","basic-high-income-branch","1",
        "Enter zero on line 58040 when line 23600 is $400,000 or more." if en else
        "Inscrivez zéro à la ligne 58040 si la ligne 23600 est de 400 000 $ ou plus.",
        constants=["$400,000" if en else "400 000 $"])
    add("58080","age-eligibility","1",
        "Complete this calculation only if you were born in 1960 or earlier." if en else
        "Effectuez ce calcul seulement si vous êtes né en 1960 ou avant.")
    add("58080","age-low-income-branch","1",
        "Enter $3,728 on line 58080 when line 23600 is $27,749 or less." if en else
        "Inscrivez 3 728 $ à la ligne 58080 si la ligne 23600 est de 27 749 $ ou moins.",
        constants=["$3,728; $27,749" if en else "3 728 $; 27 749 $"])
    add("58080","age-high-income-branch","1",
        "Enter zero on line 58080 when line 23600 is $52,602 or more." if en else
        "Inscrivez zéro à la ligne 58080 si la ligne 23600 est de 52 602 $ ou plus.",
        constants=["$52,602" if en else "52 602 $"])
    return rules


def extract_t2203_mb428mj_page63_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map Manitoba spouse, eligible-dependant, and infirm-dependant worksheets."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 MB428MJ page 63 requires an official language")
    en = language == "en"
    from .pdf_geometry import read_pdf_geometry
    labels = ({
        "spouse2": "Your spouse's or common-law partner's net income from line 23600 of their return",
        "spouse3": 'Line 1 minus line 2 (if negative, enter "0")',
        "eligible2": "Your eligible dependant's net income from line 23600 of their return",
        "eligible3": 'Line 1 minus line 2 (if negative, enter "0")',
        "infirm2": "Dependant's net income from line 23600 of their return",
        "infirm3": 'Line 1 minus line 2 (if negative, enter "0") (maximum $3,605 per dependant)',
        "infirm4": "Amount claimed for this dependant on line 58160 in the MB column in Part 3, if any",
        "infirm5": 'Allowable amount for this dependant: line 3 minus line 4 (if negative, enter "0")',
        "total6": "Add the amounts from line 5 of columns 1, 2, and 3 (and others, if any)",
    } if en else {
        "spouse2": "Revenu net de votre époux ou conjoint de fait selon la ligne 23600 de sa déclaration",
        "spouse3": 'Ligne 1 moins ligne 2 (si négatif, inscrivez « 0 »)',
        "eligible2": "Revenu net de votre personne à charge admissible selon la ligne 23600 de sa déclaration",
        "eligible3": 'Ligne 1 moins ligne 2 (si négatif, inscrivez « 0 »)',
        "infirm2": "Revenu net de la personne à charge selon la ligne 23600 de sa déclaration",
        "infirm3": 'Ligne 1 moins ligne 2 (si négatif, inscrivez « 0 ») (maximum 3 605 $ par personne à charge)',
        "infirm4": "Montant demandé pour cette personne à charge à la ligne 58160 dans la colonne MB de la partie 3, si c'est le cas",
        "infirm5": 'Montant admissible pour cette personne à charge : ligne 3 moins ligne 4 (si négatif, inscrivez « 0 »)',
        "total6": "Additionnez les montants de la ligne 5 des colonnes 1, 2 et 3 (et des autres, s'il y en a)",
    })
    # group, line, occurrence, cell x0/x1, EN top/bottom, FR top/bottom,
    # cents divider, printed marker x, EN marker center-y, FR marker center-y.
    specs: list[tuple[str,str,int,float,float,float,float,float,float,float,float,float]] = [
        ("spouse","2",0,500.75,570.30,63.,75.,66.,78.,552.,576.,70.5,73.5),
        ("spouse","3",0,500.75,570.30,75.,99.,78.,102.,552.,576.,94.5,97.5),
        ("eligible","2",0,500.75,570.30,144.,156.,150.,162.,552.,576.,151.5,157.5),
        ("eligible","3",0,500.75,570.30,156.,180.,162.,186.,552.,576.,175.5,181.5),
    ]
    column_specs = ((290.75,372.25,354.,1),(389.75,471.25,453.,2),(488.75,570.25,552.,3))
    row_bounds = {
        "2": (258.,270.,267.,291.,265.5,286.5),
        "3": (270.,294.,291.,315.,289.5,310.5),
        "4": (294.,318.,315.,339.,313.5,334.5),
        "5": (318.,342.,339.,363.,337.5,358.5),
    }
    for left,right,divider,occ in column_specs:
        for line,(et,eb,ft,fb,emy,fmy) in row_bounds.items():
            specs.append((f"infirm{occ}",line,occ,left+12.,right,et,eb,ft,fb,divider,576.,emy,fmy))
    specs.append(("infirm-total","6",0,500.75,570.30,345.,369.,366.,390.,552.,576.,364.5,385.5))

    pages = read_pdf_geometry(pdf_bytes, page_indices=(62,))
    if not pages:
        raise ValueError("T2203 MB428MJ worksheet page 63 is missing")
    page = pages[0]
    text = " ".join(page.text.split())
    text_tokens = set(re.findall(r"[^\W_]+", text.casefold()))
    required = (("Line 58120", "Line 58160", "Line 58200", "infirm dependants age 18 or older",
                 "$3,605 per dependant", "9,134.00", "8,720.00") if en else
                ("Ligne 58120", "Ligne 58160", "Ligne 58200", "personnes à charge âgées de 18 ans ou plus",
                 "3 605 $ par personne à charge", "9 134,00", "8 720,00"))
    if any(not set(re.findall(r"[^\W_]+", fragment.casefold())) <= text_tokens for fragment in required):
        raise ValueError("T2203 MB428MJ page 63 localized worksheet text does not match")
    horizontal, vertical = page.axis_aligned_segments()
    words = page.of_kind("word")
    candidates=[]
    for group,line,occ,x0,x1,et,eb,ft,fb,divider,mx,emy,fmy in specs:
        top,bottom=(et,eb) if en else (ft,fb)
        marker_y=emy if en else fmy
        markers=[w for w in words if w.text==line and w.bbox.left>=mx-2
                 and abs((w.bbox.top+w.bbox.bottom)/2-marker_y)<1.2]
        if len(markers)!=1:
            raise ValueError(f"T2203 MB428MJ page 63 line {line} {group} marker is not unique")
        lower=any(abs(y-bottom)<.6 and left<=x0+.5 and right>=x1-.5
                  for y,left,right in horizontal)
        has_divider=any(abs(x-divider)<.6 and y0<=top+.5 and y1>=bottom-.5
                        for x,y0,y1 in vertical)
        if not lower or not has_divider:
            raise ValueError(f"T2203 MB428MJ page 63 line {line} {group} cell geometry is missing")
        key=(group+line if group in {"spouse","eligible"} else
             "total6" if group=="infirm-total" else f"infirm{line}")
        desc=labels[key]
        field_id=f"T2203:{edition_id}:mb428mj-page63:{group}:line:{line}:{occ}:decimal"
        candidates.append({
            "field_id":field_id,"page_index":62,"identifier_kind":"worksheet_step",
            "printed_identifier":line,"section_id":group,"occurrence":occ,"value_type":"decimal",
            "description":desc,"bbox":[x0+.5,top+.5,x1-.5,bottom-.5],
            "label_bbox":[markers[0].bbox.left,markers[0].bbox.top,markers[0].bbox.right,markers[0].bbox.bottom],
            "coordinate_space":page.coordinate_space,
            "extraction_method":"t2203-mb428mj-page63-v1",
            "status":"geometry_candidate_review_required","decimal_divider_x":divider,
            "evidence":{"form_section":"Worksheet MB428MJ","worksheet_group":group,
                "printed_line":line,"occurrence":occ,"localized_source_text":desc,
                "cell_x":[x0,x1],"cell_y":[top,bottom],"decimal_divider_x":divider,
                "operator_excluded":group.startswith("infirm") and group!="infirm-total"},
        })
    if len(candidates)!=17:
        raise ValueError("T2203 MB428MJ page 63 must yield 17 writable cells")
    return candidates


def extract_t2203_mb428mj_page63_rules(
    edition_id: str, language: str, candidates: Sequence[Mapping[str,Any]],
    related_candidates: Sequence[Mapping[str,Any]],
) -> list[dict[str,Any]]:
    """Preserve Manitoba dependant worksheet instructions and Part 3 transfers."""
    if language not in {"en","fr"}:
        raise ValueError("T2203 MB428MJ page 63 rules require an official language")
    en=language=="en"
    ids={(str(c["section_id"]),str(c["printed_identifier"]),int(c["occurrence"])):str(c["field_id"])
         for c in candidates}
    def f(group,line,occ=0): return ids[(group,line,occ)]
    targets={str(c["field_id"]):c for c in related_candidates}
    destination_ids={line:f"T2203:{edition_id}:line_column:{line}.9:0:decimal"
                     for line in ("58120","58160","58200")}
    if not set(destination_ids.values()).issubset(targets):
        raise ValueError("T2203 MB428MJ page 63 Part 3 destinations are missing")
    text={
        "spouse2":"Enter your spouse's or common-law partner's net income from line 23600 of their return." if en else
            "Inscrivez le revenu net de votre époux ou conjoint de fait selon la ligne 23600 de sa déclaration.",
        "spouse3":'Subtract line 2 from the $9,134 base amount; enter zero if negative.' if en else
            'Soustrayez la ligne 2 du montant de base de 9 134 $; inscrivez zéro si le résultat est négatif.',
        "eligible2":"Enter your eligible dependant's net income from line 23600 of their return." if en else
            "Inscrivez le revenu net de votre personne à charge admissible selon la ligne 23600 de sa déclaration.",
        "eligible3":'Subtract line 2 from the $9,134 base amount; enter zero if negative.' if en else
            'Soustrayez la ligne 2 du montant de base de 9 134 $; inscrivez zéro si le résultat est négatif.',
        "infirm2":"Enter the infirm dependant's net income from line 23600 of their return." if en else
            "Inscrivez le revenu net de la personne à charge ayant une déficience selon la ligne 23600 de sa déclaration.",
        "infirm3":'Subtract line 2 from the $8,720 base amount, up to $3,605 per dependant; enter zero if negative.' if en else
            "Soustrayez la ligne 2 du montant de base de 8 720 $, jusqu'à 3 605 $ par personne à charge; inscrivez zéro si le résultat est négatif.",
        "infirm4":"Enter any amount claimed for this dependant on line 58160 in the MB column of Part 3." if en else
            "Inscrivez tout montant demandé pour cette personne à charge à la ligne 58160 de la colonne MB de la partie 3.",
        "infirm5":'Subtract line 4 from line 3; enter zero if negative.' if en else
            'Soustrayez la ligne 4 de la ligne 3; inscrivez zéro si le résultat est négatif.',
        "sum":"Add line 5 amounts for columns 1, 2 and 3; use a separate sheet for additional dependants." if en else
            "Additionnez les montants de la ligne 5 des colonnes 1, 2 et 3; utilisez une feuille distincte pour les autres personnes à charge.",
        "transfer58120":"Enter this amount on line 58120 in the MB column in Part 3." if en else
            "Inscrivez ce montant à la ligne 58120 de la colonne MB de la partie 3.",
        "transfer58160":"Enter this amount on line 58160 in the MB column in Part 3." if en else
            "Inscrivez ce montant à la ligne 58160 de la colonne MB de la partie 3.",
        "transfer58200":"Enter this amount on line 58200 in the MB column in Part 3." if en else
            "Inscrivez ce montant à la ligne 58200 de la colonne MB de la partie 3.",
    }
    text["spouse-transfer"] = text["transfer58120"]
    text["eligible-transfer"] = text["transfer58160"]
    text["dependants-line6-sum"] = text["sum"]
    text["dependants-line6-part3-transfer"] = text["transfer58200"]
    for occ in (1,2,3):
        for step in ("2","3","4","5"):
            text[f"infirm{occ}-line{step}-" + {
                "2":"source","3":"capped-zero-floor","4":"claimed-58160-source",
                "5":"allowable-zero-floor",
            }[step]] = text[f"infirm{step}"]
    rules=[]
    def add(key,inputs,outputs,constants=(),condition=None):
        section="MB428MJ spouse amount" if key.startswith("spouse") else \
            "MB428MJ eligible-dependant amount" if key.startswith("eligible") else \
            "MB428MJ infirm-dependant amounts"
        rules.append({"rule_id":f"T2203:{edition_id}:mb428mj-page63:{key}",
            "rule_kind":"calculation_instruction","rule_text":text[key],"logic_status":"written_only",
            "extraction_method":"t2203-mb428mj-page63-v1","source_page_index":62,
            "input_field_ids":list(inputs),"output_field_ids":list(outputs),"condition_text":condition,
            "evidence":{"form_section":section,"localized_source_text":text[key],
                "fixed_constants":list(constants)}})
    add("spouse2",[],[f("spouse","2")],["line 23600 source"])
    add("spouse3",[f("spouse","2")],[f("spouse","3")],["$9,134 base amount" if en else "montant de base de 9 134 $"])
    add("spouse-transfer",[f("spouse","3")],[destination_ids["58120"]])
    add("eligible2",[],[f("eligible","2")],["line 23600 source"])
    add("eligible3",[f("eligible","2")],[f("eligible","3")],["$9,134 base amount" if en else "montant de base de 9 134 $"])
    add("eligible-transfer",[f("eligible","3")],[destination_ids["58160"]])
    infirm_condition="For an infirm dependant age 18 or older" if en else "Pour une personne à charge ayant une déficience âgée de 18 ans ou plus"
    for occ in (1,2,3):
        group=f"infirm{occ}"
        add(f"{group}-line2-source",[],[f(group,"2",occ)],["line 23600 source"],infirm_condition)
        add(f"{group}-line3-capped-zero-floor",[f(group,"2",occ)],[f(group,"3",occ)],
            (["$8,720 base amount","$3,605 per-dependant maximum"] if en else
             ["montant de base de 8 720 $","maximum de 3 605 $ par personne à charge"]),infirm_condition)
        add(f"{group}-line4-claimed-58160-source",[destination_ids["58160"]],[f(group,"4",occ)],
            condition=infirm_condition)
        add(f"{group}-line5-allowable-zero-floor",[f(group,"3",occ),f(group,"4",occ)],[f(group,"5",occ)],
            condition=infirm_condition)
    add("dependants-line6-sum",[f(f"infirm{occ}","5",occ) for occ in (1,2,3)],[f("infirm-total","6")])
    add("dependants-line6-part3-transfer",[f("infirm-total","6")],[destination_ids["58200"]])
    if len(rules)!=20:
        raise ValueError("T2203 MB428MJ page 63 must yield twenty localized written-only rules")
    return rules


def extract_t2203_mbs11mj_page61_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map Manitoba tuition Schedule MB(S11)MJ on printed page 61."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 MB(S11)MJ extraction requires an official language")
    en = language == "en"
    title = "Schedule MB(S11)MJ" if en else "Annexe MB(S11)MJ"
    heading = "Manitoba Tuition and Education Amounts" if en else \
        "Frais de scolarité et montant relatif aux études du Manitoba"
    required = (
        title, heading, "32010", "32020", "47,000" if en else "47 000 $",
        "10.8%" if en else "10,8 %", "58600", "58560",
    )
    # line, role, occurrence, x0, x1, EN top/bottom, FR top/bottom,
    # cents divider, printed marker x/y (EN; FR offsets are applied below),
    # value type. Widths and vertical positions come from vector rules.
    specs = [
        ("1", "line", 0, 488.75, 570.30, 207., 231., 204., 228., 552., 576., 222., "decimal"),
        ("2", "line", 0, 389.75, 471.25, 231., 243., 228., 240., 453., 477., 234., "decimal"),
        ("3", "months", 0, 284.75, 312.25, 291., 303., 294., 306., None, 477., 294., "integer"),
        ("3", "line", 0, 401.75, 471.25, 291., 303., 294., 306., 453., 477., 294., "decimal"),
        ("4", "months", 0, 284.75, 312.25, 303., 315., 306., 318., None, 477., 306., "integer"),
        ("4", "line", 0, 401.75, 471.25, 303., 315., 306., 318., 453., 477., 306., "decimal"),
        ("5", "line", 0, 500.75, 570.30, 315., 327., 330., 342., 552., 576., 318., "decimal"),
        ("6", "line", 0, 500.75, 570.30, 327., 339., 342., 354., 552., 576., 330., "decimal"),
        ("7", "source", 0, 230.75, 312.25, 381., 393., 393., 405., 294., 477., 384., "decimal"),
        ("7", "line", 1, 401.75, 471.25, 369., 393., 381., 405., 453., 477., 384., "decimal"),
        ("8", "line", 0, 401.75, 471.25, 393., 405., 405., 429., 453., 477., 396., "decimal"),
        ("9", "line", 0, 401.75, 471.25, 405., 417., 429., 441., 453., 477., 408., "decimal"),
        ("10", "line", 0, 488.75, 570.30, 417., 441., 441., 465., 552., 576., 432., "decimal"),
        ("11", "line", 0, 401.75, 471.25, 441., 453., 465., 477., 453., 477., 444., "decimal"),
        ("12", "line", 0, 488.75, 570.30, 453., 477., 477., 501., 552., 576., 468., "decimal"),
        ("13", "line", 0, 488.75, 570.50, 477., 501., 501., 525., 552., 576., 492., "decimal"),
        ("14", "line", 0, 488.75, 570.30, 540., 552., 564., 576., 552., 576., 543., "decimal"),
        ("15", "line", 0, 488.75, 570.30, 552., 564., 576., 588., 552., 576., 555., "decimal"),
        ("16", "line", 0, 488.75, 570.50, 564., 588., 588., 612., 552., 576., 579., "decimal"),
        ("17", "line", 0, 488.75, 570.30, 618., 642., 651., 675., 552., 576., 633., "decimal"),
        ("18", "line", 0, 488.75, 570.50, 645., 678., 678., 711., 552., 576., 669., "decimal"),
    ]
    row_text = ({
        "1": "Unused federal tuition, education, and textbook amounts from the 2024 notice of assessment",
        "2": "Amount from line 8 of the federal Schedule 11",
        "3": "Number of months on federal Schedule 11 line 32010 multiplied by $120",
        "4": "Number of months on federal Schedule 11 line 32020 multiplied by $400",
        "5": "Total 2025 tuition and education amounts; add lines 2 to 4",
        "6": "Total available tuition and education amounts; line 1 plus line 5",
        "7": "Taxable-income amount; direct line 26000 or MB428MJ line-8 amount divided by 10.8%",
        "8": "Amount from the MB column subtotal in Part 3 of Form T2203",
        "9": "Line 7 minus line 8, with a zero floor",
        "10": "Unused tuition and education amounts claimed; lesser of line 1 or line 9",
        "11": "Line 9 minus line 10",
        "12": "2025 tuition and education amount; lesser of line 5 or line 11",
        "13": "Manitoba tuition and education amounts claimed by the student; lines 10 plus 12",
        "14": "Amount from line 5, maximum $5,000",
        "15": "Amount from line 12",
        "16": "Unused provincial tuition amounts available to transfer; line 14 minus line 15",
        "17": "Amount from line 19 of the student's province-of-residence Schedule (S11)",
        "18": "Manitoba tuition and education amount transferred to a designated person",
    } if en else {
        "1": "Montants fédéraux inutilisés des frais de scolarité, études et manuels selon l'avis de cotisation de 2024",
        "2": "Montant de la ligne 8 de l'annexe 11 fédérale",
        "3": "Nombre de mois de la ligne 32010 de l'annexe 11 fédérale multiplié par 120 $",
        "4": "Nombre de mois de la ligne 32020 de l'annexe 11 fédérale multiplié par 400 $",
        "5": "Total des frais de scolarité et du montant relatif aux études pour 2025; lignes 2 à 4",
        "6": "Total disponible des frais de scolarité et du montant relatif aux études; ligne 1 plus ligne 5",
        "7": "Montant du revenu imposable; ligne 26000 ou montant de la ligne 8 du MB428MJ divisé par 10,8 %",
        "8": "Montant du total partiel de la colonne MB de la partie 3 du formulaire T2203",
        "9": "Ligne 7 moins ligne 8, avec un seuil minimal de zéro",
        "10": "Montants inutilisés demandés; le moins élevé de la ligne 1 ou 9",
        "11": "Ligne 9 moins ligne 10",
        "12": "Montant relatif aux études de 2025; le moins élevé de la ligne 5 ou 11",
        "13": "Frais de scolarité et montant relatif aux études du Manitoba demandés; lignes 10 plus 12",
        "14": "Montant de la ligne 5, maximum 5 000 $",
        "15": "Montant de la ligne 12",
        "16": "Frais provinciaux inutilisés disponibles à transférer; ligne 14 moins ligne 15",
        "17": "Montant de la ligne 19 de l'annexe (S11) de la province de résidence de l'étudiant",
        "18": "Frais de scolarité et montant relatif aux études du Manitoba transférés à une personne désignée",
    })
    with pymupdf.open(stream=pdf_bytes, filetype="pdf") as doc:
        if len(doc) <= 60:
            raise ValueError("T2203 MB(S11)MJ page 61 is missing")
        page = doc[60]
        text = " ".join(page.get_text("text").split())
        if any(fragment.casefold() not in text.casefold() for fragment in required):
            raise ValueError("T2203 MB(S11)MJ localized page text does not match")
        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []
        for drawing in page.get_drawings():
            for item in drawing["items"]:
                if item[0] == "re":
                    rect = item[1]
                    horizontal.extend(((float(rect.y0), float(rect.x0), float(rect.x1)),
                                       (float(rect.y1), float(rect.x0), float(rect.x1))))
                    vertical.extend(((float(rect.x0), float(rect.y0), float(rect.y1)),
                                     (float(rect.x1), float(rect.y0), float(rect.y1))))
                elif item[0] == "l":
                    a, b = item[1], item[2]
                    if abs(a.y - b.y) < .1:
                        horizontal.append((float(a.y), *sorted((float(a.x), float(b.x)))))
                    elif abs(a.x - b.x) < .1:
                        vertical.append((float(a.x), *sorted((float(a.y), float(b.y)))))
        words = page.get_text("words")
        out: list[dict[str, Any]] = []
        for line, role, occurrence, x0, x1, et, eb, ft, fb, divider, marker_x, marker_y, value_type in specs:
            top, bottom = (et, eb) if en else (ft, fb)
            # Lines 10 and 18 have printed operators/title space above the actual amount cell.
            if line == "10":
                top = bottom - 12.
            marker_offsets = {"1": -3., "2": -3., "3": 3., "4": 3.,
                              "5": 15., "6": 15., "7": 12.,
                              **{str(number): 24. for number in range(8, 17)},
                              "17": 33., "18": 33.}
            localized_marker_y = marker_y if en else marker_y + marker_offsets.get(line, 0.)
            markers = [word for word in words if word[4] == line and abs(word[0] - marker_x) < 1.5
                       and abs(word[1] - localized_marker_y) < 1.7]
            gutter = role == "line" and line in {"5", "10", "13", "15", "16", "18"}
            left = x0 + (12. if gutter else 0.)
            ybottom = bottom
            coverage = left
            for seg_left, seg_right in sorted((sx, ex) for y, sx, ex in horizontal
                                               if abs(y - ybottom) < .3 and ex >= left - .7 and sx <= x1 + .7):
                if seg_left > coverage + .8:
                    break
                coverage = max(coverage, seg_right)
            has_divider = divider is None or any(
                abs(x - divider) < .5 and y0 - .3 <= top and y1 + .5 >= bottom
                for x, y0, y1 in vertical
            )
            if len(markers) != 1 or coverage < x1 - .7 or not has_divider:
                raise ValueError(f"T2203 MB(S11)MJ line {line} role {role} geometry is missing")
            description = row_text[line]
            if role == "months":
                description = ("Number of months entered on federal Schedule 11 line 32010" if line == "3" else
                               "Number of months entered on federal Schedule 11 line 32020") if en else (
                               "Nombre de mois inscrit à la ligne 32010 de l'annexe 11 fédérale" if line == "3" else
                               "Nombre de mois inscrit à la ligne 32020 de l'annexe 11 fédérale")
            elif line == "7" and role == "source":
                description = ("Amount from line 8 of Form MB428MJ in Part 4" if en else
                               "Montant de la ligne 8 du formulaire MB428MJ de la partie 4")
            elif line == "7":
                description = ("Line 7 taxable-income amount after the applicable branch" if en else
                               "Montant du revenu imposable de la ligne 7 selon la règle applicable")
            field_id = f"T2203:{edition_id}:mbs11mj:line:{line}:{role}:{occurrence}:{value_type}"
            out.append({
                "field_id": field_id, "identifier_kind": "line", "printed_identifier": line,
                "section_id": "MB(S11)MJ", "occurrence": occurrence, "value_type": value_type,
                "description": f"MB(S11)MJ line {line}: {description}.", "page_index": 60,
                "bbox": [left + .5, top + .5, x1 - .5, bottom - .5],
                "label_bbox": list(map(float, markers[0][:4])),
                "coordinate_space": "pymupdf_page_top_left_points",
                "extraction_method": "t2203-mbs11mj-page61-v1",
                "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
                "evidence": {"form_section": "Schedule MB(S11)MJ", "printed_line": line,
                    "worksheet_role": role, "localized_source_text": description,
                    "cell_x": [x0, x1], "cell_y": [top, bottom],
                    "decimal_divider_x": divider, "operator_excluded": gutter},
            })
        if len(out) != 21:
            raise ValueError("T2203 MB(S11)MJ page 61 must yield 21 fields")
        return out


def extract_t2203_mbs11mj_page61_rules(
    edition_id: str, language: str, candidates: Sequence[Mapping[str, Any]],
    related_candidates: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve MB(S11)MJ written directions and cross-schedule transfers."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 MB(S11)MJ rules require an official language")
    en = language == "en"
    ids = {(str(item["printed_identifier"]), str(item["evidence"]["worksheet_role"]),
            int(item["occurrence"])): str(item["field_id"]) for item in candidates}
    def field(line: str, role: str = "line", occurrence: int = 0) -> str:
        return ids[(line, role, occurrence)]
    targets = {str(item["field_id"]) for item in related_candidates}
    line58560 = f"T2203:{edition_id}:line_column:58560.9:0:decimal"
    line58600 = f"T2203:{edition_id}:line_column:58600.9:0:decimal"
    spouse_line4 = f"T2203:{edition_id}:mbs2mj:line:4:0:decimal"
    if not {line58560, line58600, spouse_line4}.issubset(targets):
        raise ValueError("T2203 MB(S11)MJ Part 3 or spouse-schedule destination is missing")
    txt = ({
        "1": "Enter unused federal tuition, education, and textbook amounts from the 2024 notice of assessment or reassessment.",
        "2": "Enter the amount from line 8 of the federal Schedule 11.",
        "3months": "Enter months from federal Schedule 11 line 32010; do not complete line 3 when box 32005 is ticked.",
        "3calc": "Multiply the line-3 month count by $120.",
        "4months": "Enter months from federal Schedule 11 line 32020; when box 32005 is ticked, add the line-32010 and line-32020 month counts, up to 12 months.",
        "4calc": "Multiply the line-4 month count by $400.",
        "5": "Add lines 2 to 4.", "6": "Add line 1 and line 5.",
        "7direct": "If taxable income on line 26000 is $47,000 or less, enter it on line 7.",
        "7source": "If taxable income is more than $47,000, use line 8 of Form MB428MJ in Part 4.",
        "7calc": "Divide the MB428MJ line-8 amount by 10.8% and enter the result on line 7.",
        "8": "Enter the MB-column subtotal from Part 3 of Form T2203.",
        "9": "Subtract line 8 from line 7; enter zero if negative.",
        "10": "Enter whichever is less: line 1 or line 9.", "11": "Subtract line 10 from line 9.",
        "12": "Enter whichever is less: line 5 or line 11.", "13": "Add lines 10 and 12.",
        "13transfer": "If the student, enter line 13 on line 58560 in the MB column of Part 3.",
        "14": "Enter line 5, up to a maximum of $5,000.", "15": "Enter the amount from line 12.",
        "16": "Subtract line 15 from line 14; enter zero if negative.",
        "17": "Enter line 19 of the student's province-of-residence Schedule (S11), using the listed federal or provincial exceptions where applicable.",
        "18": "Enter the provincial amount designated on the Tuition and Enrolment Certificate; it cannot exceed line 16 or line 17.",
        "18part3": "Enter line 18 on line 58600 in the MB column of Part 3.",
        "18spouse": "Enter line 18 on line 4 of Schedule MB(S2)MJ.",
    } if language == "en" else {
        "1": "Inscrivez les montants fédéraux inutilisés des frais de scolarité, études et manuels selon l'avis de cotisation ou de nouvelle cotisation de 2024.",
        "2": "Inscrivez le montant de la ligne 8 de l'annexe 11 fédérale.",
        "3months": "Inscrivez les mois de la ligne 32010 de l'annexe 11 fédérale; ne remplissez pas la ligne 3 si la case 32005 est cochée.",
        "3calc": "Multipliez le nombre de mois de la ligne 3 par 120 $.",
        "4months": "Inscrivez les mois de la ligne 32020; si la case 32005 est cochée, additionnez les mois des lignes 32010 et 32020, jusqu'à 12 mois.",
        "4calc": "Multipliez le nombre de mois de la ligne 4 par 400 $.",
        "5": "Additionnez les lignes 2 à 4.", "6": "Additionnez les lignes 1 et 5.",
        "7direct": "Si le revenu imposable à la ligne 26000 est de 47 000 $ ou moins, inscrivez-le à la ligne 7.",
        "7source": "Si le revenu imposable dépasse 47 000 $, utilisez la ligne 8 du formulaire MB428MJ de la partie 4.",
        "7calc": "Divisez le montant de la ligne 8 du MB428MJ par 10,8 % et inscrivez le résultat à la ligne 7.",
        "8": "Inscrivez le total partiel de la colonne MB de la partie 3 du formulaire T2203.",
        "9": "Soustrayez la ligne 8 de la ligne 7; inscrivez zéro si le résultat est négatif.",
        "10": "Inscrivez le moins élevé : ligne 1 ou ligne 9.", "11": "Soustrayez la ligne 10 de la ligne 9.",
        "12": "Inscrivez le moins élevé : ligne 5 ou ligne 11.", "13": "Additionnez les lignes 10 et 12.",
        "13transfer": "Si vous êtes l'étudiant, inscrivez la ligne 13 à la ligne 58560 de la colonne MB de la partie 3.",
        "14": "Inscrivez la ligne 5, jusqu'à un maximum de 5 000 $.", "15": "Inscrivez le montant de la ligne 12.",
        "16": "Soustrayez la ligne 15 de la ligne 14; inscrivez zéro si le résultat est négatif.",
        "17": "Inscrivez la ligne 19 de l'annexe (S11) de la province de résidence de l'étudiant, selon les exceptions fédérales ou provinciales indiquées.",
        "18": "Inscrivez le montant provincial désigné sur le certificat; il ne peut dépasser la ligne 16 ou la ligne 17.",
        "18part3": "Inscrivez la ligne 18 à la ligne 58600 de la colonne MB de la partie 3.",
        "18spouse": "Inscrivez la ligne 18 à la ligne 4 de l'annexe MB(S2)MJ.",
    })
    rules: list[dict[str, Any]] = []
    def add(key: str, text_key: str, inputs: list[str], outputs: list[str], condition: str | None = None,
            constants: list[str] | None = None) -> None:
        rules.append({"rule_id": f"T2203:{edition_id}:mbs11mj-page61:{key}",
            "rule_kind": "calculation_instruction", "rule_text": txt[text_key],
            "logic_status": "written_only", "extraction_method": "t2203-mbs11mj-page61-v1",
            "source_page_index": 60, "input_field_ids": inputs, "output_field_ids": outputs,
            "condition_text": condition,
            "evidence": {"form_section": "Schedule MB(S11)MJ", "localized_source_text": txt[text_key],
                         "fixed_constants": constants or []}})
    add("line1-unused-federal-carryforward", "1", [], [field("1")])
    add("line2-federal-schedule11-source", "2", [], [field("2")])
    add("line3-month-source", "3months", [], [field("3", "months")],
        constants=["box 32005 branch"])
    add("line3-monthly-amount", "3calc", [field("3", "months")], [field("3")],
        constants=["$120 per month"])
    add("line4-month-source", "4months", [], [field("4", "months")],
        constants=["12-month maximum"])
    add("line4-monthly-amount", "4calc", [field("4", "months")], [field("4")],
        constants=["$400 per month"])
    add("line5-total-2025-amounts", "5", [field("2"), field("3", "line"), field("4", "line")], [field("5")])
    add("line6-total-available", "6", [field("1"), field("5")], [field("6")])
    field7 = field("7", "line", 1)
    add("line7-direct-taxable-income", "7direct", [], [field7],
        "Taxable income at line 26000 is $47,000 or less" if en else
        "Le revenu imposable à la ligne 26000 est de 47 000 $ ou moins")
    add("line7-mb428mj-source", "7source", [], [field("7", "source")],
        "Taxable income is more than $47,000" if en else "Le revenu imposable dépasse 47 000 $")
    add("line7-divide-by-rate", "7calc", [field("7", "source")], [field7],
        "Taxable income is more than $47,000" if en else "Le revenu imposable dépasse 47 000 $",
        ["10.8%" if en else "10,8 %"])
    add("line8-part3-subtotal", "8", [], [field("8")])
    add("line9-zero-floor", "9", [field7, field("8")], [field("9")])
    add("line10-lesser-of", "10", [field("1"), field("9")], [field("10")])
    add("line11-subtract", "11", [field("9"), field("10")], [field("11")])
    add("line12-lesser-of", "12", [field("5"), field("11")], [field("12")])
    add("line13-student-amount", "13", [field("10"), field("12")], [field("13")])
    add("line13-part3-58560-transfer", "13transfer", [field("13")], [line58560])
    add("line14-five-thousand-cap", "14", [field("5")], [field("14")],
        constants=["$5,000 maximum" if en else "5 000 $ maximum"])
    add("line15-current-year-amount", "15", [field("12")], [field("15")])
    add("line16-transferable-zero-floor", "16", [field("14"), field("15")], [field("16")])
    add("line17-residence-schedule-source", "17", [], [field("17")])
    add("line18-designated-transfer", "18", [field("16"), field("17")], [field("18")])
    add("line18-part3-58600-transfer", "18part3", [field("18")], [line58600])
    add("line18-spouse-schedule-transfer", "18spouse", [field("18")], [spouse_line4])
    if len(rules) != 25:
        raise ValueError("T2203 MB(S11)MJ page 61 must yield 25 written-only instructions")
    return rules


def extract_t2203_nbs11mj_page42_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map the New Brunswick tuition and education worksheet on page 42."""
    if language not in {"en","fr"}: raise ValueError("T2203 NB(S11)MJ extraction requires an official language")
    title="Schedule NB(S11)MJ" if language=="en" else "Annexe NB(S11)MJ"
    rows={
      "en":{"1":"Unused tuition and education amounts","2":"Amount from line 8 of federal Schedule 11",
        "3":"Total available tuition and education amounts","4":"Student taxable income amount",
        "4source":"Amount from line 8 of Form NB428MJ in Part 4 of Form T2203","5":"Amount from NB subtotal (S11)MJ in Part 3",
        "6":"Line 4 minus line 5","7":"Unused tuition and education amounts claimed for 2025",
        "8":"Line 6 minus line 7","9":"2025 tuition amount","10":"New Brunswick tuition and education amounts claimed by the student for 2025",
        "11":"Amount from line 2 above (maximum $5,000)","12":"Amount from line 9 above",
        "13":"Unused provincial tuition amount available to transfer","14":"New Brunswick tuition amount transferred"},
      "fr":{"1":"Montants inutilisés des frais de scolarité et du montant relatif aux études","2":"Montant de la ligne 8 de l'annexe 11 fédérale",
        "3":"Total disponible des frais de scolarité et du montant relatif aux études","4":"Montant du revenu imposable de l'étudiant",
        "4source":"Montant de la ligne 8 du formulaire NB428MJ de la partie 4 du formulaire T2203","5":"Montant du total partiel NB (S11)MJ de la partie 3",
        "6":"Ligne 4 moins ligne 5","7":"Montants inutilisés des frais de scolarité et du montant relatif aux études demandés pour 2025",
        "8":"Ligne 6 moins ligne 7","9":"Frais de scolarité de 2025","10":"Frais de scolarité et montant relatif aux études du Nouveau-Brunswick demandés par l'étudiant pour 2025",
        "11":"Montant de la ligne 2 ci-dessus (maximum 5 000 $)","12":"Montant de la ligne 9 ci-dessus",
        "13":"Frais de scolarité provinciaux inutilisés disponibles à transférer","14":"Frais de scolarité du Nouveau-Brunswick transférés"}
    }[language]
    # line, occurrence, x range, EN top/bottom, FR top/bottom, cents divider,
    # printed line marker x/y, operator printed at left edge
    specs=[
      ("1",0,488.75,570.3,219,243,231,255,552,576,234,False),
      ("2",0,488.75,570.3,243,255,255,267,552,576,246,False),
      ("3",0,488.75,570.3,255,267,267,279,552,576,258,True),
      ("4",0,230.75,312.25,306,318,321,333,294,312,273.6,False),
      ("4",1,389.75,471.25,306,318,321,333,453,477,309,False),
      ("5",0,389.75,471.25,318,330,333,357,453,477,321,True),
      ("6",0,389.75,471.25,330,342,357,369,453,477,333,True),
      ("7",0,488.75,570.3,354,366,390,402,552,576,357,True),
      ("8",0,389.75,471.25,366,378,402,414,453,477,369,True),
      ("9",0,488.75,570.3,384,408,420,444,552,576,399,True),
      ("10",0,488.75,570.5,408,432,444,468,552,576,423,True),
      ("11",0,488.75,570.3,474,486,510,522,552,576,477,False),
      ("12",0,488.75,570.3,486,498,522,534,552,576,489,True),
      ("13",0,488.75,570.3,498,522,534,558,552,576,513,True),
      ("14",0,488.75,570.5,522,555,558,591,552,576,546,False),
    ]
    with pymupdf.open(stream=pdf_bytes,filetype="pdf") as doc:
      if len(doc)<=41: raise ValueError("T2203 NB(S11)MJ page 42 is missing")
      page=doc[41]; text=" ".join(page.get_text("text").split())
      if title not in text or "51,306" not in text if language=="en" else title not in text or "51 306" not in text:
          raise ValueError("T2203 NB(S11)MJ localized heading or threshold is missing")
      words=page.get_text("words"); horizontal=[];vertical=[]
      for drawing in page.get_drawings():
        for item in drawing["items"]:
          if item[0]=="l":
            a,b=item[1],item[2]
            if abs(a.y-b.y)<.1: horizontal.append((float(a.y),*sorted((float(a.x),float(b.x)))))
            elif abs(a.x-b.x)<.1: vertical.append((float(a.x),*sorted((float(a.y),float(b.y)))))
          elif item[0]=="re":
            r=item[1];horizontal.extend(((float(r.y0),float(r.x0),float(r.x1)),(float(r.y1),float(r.x0),float(r.x1))))
            vertical.extend(((float(r.x0),float(r.y0),float(r.y1)),(float(r.x1),float(r.y0),float(r.y1))))
      fields=[]
      for line,occ,left,right,et,eb,ft,fb,divider,mx,my,operator in specs:
        top,bottom=(ft,fb) if language=="fr" else (et,eb)
        if line=="4" and occ==0 and language=="fr": divider=None
        if line=="4" and occ==0:
          anchors=[w for w in words if w[4]=="4" and abs(w[0]-(383.3 if language=="fr" else 311.6))<1 and abs(w[1]-(288.6 if language=="fr" else 273.6))<1.]
        else:
          marker_y=my+(12 if language=="fr" and line in {"1","2","3"} else
                       15 if language=="fr" and line=="4" else
                       27 if language=="fr" and line in {"5","6"} else
                       36 if language=="fr" and line in {"7","8","9","10","11","12","13","14"} else 0)
          anchors=[w for w in words if w[4]==line and abs(w[0]-mx)<1 and abs(w[1]-marker_y)<1.5]
        if len(anchors)!=1: raise ValueError(f"T2203 NB(S11)MJ line {line} marker is not unique")
        x0=left+(12 if operator else 0)
        covered=max((r for y,l,r in horizontal if abs(y-bottom)<.35 and l<=right+.8 and r>=x0-.8),default=0)
        if covered<right-.8 or (divider is not None and not any(abs(x-divider)<.6 and y0-.4<=top and y1+1.2>=bottom for x,y0,y1 in vertical)):
          raise ValueError(f"T2203 NB(S11)MJ line {line} occurrence {occ} cell geometry is missing")
        key="4source" if line=="4" and occ==0 else line
        label=rows[key]
        if line=="4" and occ==1: label=rows["4"]
        if line in {"5","7","9","12"} and operator: label += (" (operator excluded from entry box)" if language=="en" else " (opérateur exclu de la case)")
        fields.append({"field_id":f"T2203:{edition_id}:nbs11mj:line:{line}:{occ}:decimal","identifier_kind":"line",
          "printed_identifier":line,"section_id":"NB(S11)MJ","occurrence":occ,"value_type":"decimal","description":label,
          "page_index":41,"bbox":[x0+.5,top+.5,right-.5,bottom-.5],"label_bbox":list(map(float,anchors[0][:4])),
          "coordinate_space":"pymupdf_page_top_left_points","extraction_method":"t2203-nbs11mj-page42-v1",
          "status":"geometry_candidate_review_required","decimal_divider_x":divider,
          "evidence":{"form_section":"Schedule NB(S11)MJ","printed_line":line,"occurrence":occ,
            "localized_source_text":label,"cell_x":[left,right],"cell_y":[top,bottom],"decimal_divider_x":divider,
            "fixed_constants":{"4":"$51,306 threshold and 9.4% divisor","11":"$5,000 maximum"}.get(line),
            "operator_excluded":operator}})
      if len(fields)!=15: raise ValueError("T2203 NB(S11)MJ must yield 15 amount cells")
      return fields


def extract_t2203_nbs11mj_page42_rules(
    edition_id: str, language: str, candidates: Sequence[Mapping[str, Any]],
    related_candidates: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve NB(S11)MJ claim, threshold, cap, and transfer instructions."""
    if language not in {"en","fr"}: raise ValueError("T2203 NB(S11)MJ rules require an official language")
    ids={(str(x["printed_identifier"]),int(x["occurrence"])):str(x["field_id"]) for x in candidates}
    f=lambda line,occ=0:ids[(line,occ)]
    def related(field_id):
        return next(str(x["field_id"]) for x in related_candidates if x.get("field_id")==field_id)
    subtotal=related(f"T2203:{edition_id}:worksheet_result:subtotal_s11mj.7:0:decimal")
    amount_58560=related(f"T2203:{edition_id}:line_column:58560.7:0:decimal")
    amount_58600=related(f"T2203:{edition_id}:line_column:58600.7:0:decimal")
    spouse_s2=f"T2203:{edition_id}:nbs2mj:line:4:0:decimal"
    if not any(x.get("field_id")==spouse_s2 for x in related_candidates):
        raise ValueError("T2203 NB(S11)MJ spouse-transfer schedule field is missing")
    txt={"en":{
      "1":"Enter unused federal tuition, education, and textbook amounts from your 2024 notice of assessment or reassessment.",
      "2":"Enter the amount from line 8 of your federal Schedule 11.","3":"Add line 1 and line 2.",
      "4direct":"If line 26000 is $51,306 or less, enter that amount on line 4.",
      "4source":"If taxable income exceeds $51,306, use the amount from line 8 of Form NB428MJ in Part 4.",
      "4calc":"Divide the line-8 NB428MJ amount by 9.4% and enter the result on line 4.",
      "5":"Enter the amount from Subtotal (S11)MJ in the NB column in Part 3.",
      "6":"Subtract line 5 from line 4; enter zero if negative.","7":"Enter whichever is less: amount from line 1 or line 6.",
      "8":"Subtract line 7 from line 6.","9":"Enter whichever is less: amount from line 2 or line 8.",
      "10":"Add lines 7 and 9.","10student":"If you are the student, enter line 10 on line 58560 in the NB column in Part 3.",
      "11":"Enter the amount from line 2, up to a maximum of $5,000.","12":"Enter the amount from line 9.",
      "13":"Subtract line 12 from line 11; enter zero if negative.",
      "14":"Enter the designated provincial transfer amount; it cannot exceed line 13.",
      "14part3":"Enter line 14 on line 58600 in the NB column in Part 3.",
      "14s2":"Enter line 14 on line 4 of Schedule NB(S2)MJ.",
    },"fr":{
      "1":"Inscrivez les montants fédéraux inutilisés des frais de scolarité, études et manuels selon votre avis de cotisation ou de nouvelle cotisation de 2024.",
      "2":"Inscrivez le montant de la ligne 8 de votre annexe 11 fédérale.","3":"Additionnez les lignes 1 et 2.",
      "4direct":"Si la ligne 26000 est de 51 306 $ ou moins, inscrivez ce montant à la ligne 4.",
      "4source":"Si le revenu imposable dépasse 51 306 $, utilisez le montant de la ligne 8 du formulaire NB428MJ de la partie 4.",
      "4calc":"Divisez le montant de la ligne 8 du NB428MJ par 9,4 % et inscrivez le résultat à la ligne 4.",
      "5":"Inscrivez le montant du total partiel (S11)MJ de la colonne NB de la partie 3.",
      "6":"Soustrayez la ligne 5 de la ligne 4; inscrivez zéro si le résultat est négatif.","7":"Inscrivez le montant le moins élevé : ligne 1 ou ligne 6.",
      "8":"Soustrayez la ligne 7 de la ligne 6.","9":"Inscrivez le montant le moins élevé : ligne 2 ou ligne 8.",
      "10":"Additionnez les lignes 7 et 9.","10student":"Si vous êtes l'étudiant, inscrivez la ligne 10 à la ligne 58560 de la colonne NB de la partie 3.",
      "11":"Inscrivez le montant de la ligne 2, jusqu'à un maximum de 5 000 $.","12":"Inscrivez le montant de la ligne 9.",
      "13":"Soustrayez la ligne 12 de la ligne 11; inscrivez zéro si le résultat est négatif.",
      "14":"Inscrivez le montant provincial désigné pour transfert; il ne peut dépasser la ligne 13.",
      "14part3":"Inscrivez la ligne 14 à la ligne 58600 de la colonne NB de la partie 3.",
      "14s2":"Inscrivez la ligne 14 à la ligne 4 de l'annexe NB(S2)MJ.",
    }}[language]
    rules=[]
    source_keys={"line1-unused-federal-carryforward":"1","line2-federal-schedule11-source":"2",
      "line3-total-available":"3","line4-direct-taxable-income":"4direct",
      "line4-nb428mj-source":"4source","line4-divide-by-rate":"4calc",
      "line5-part3-subtotal":"5","line6-zero-floor":"6","line7-lesser-of":"7",
      "line8-subtract":"8","line9-lesser-of":"9","line10-student-claim":"10",
      "line10-part3-58560-transfer":"10student","line11-current-year-cap":"11",
      "line12-current-year-amount":"12","line13-transferable-zero-floor":"13",
      "line14-designated-transfer":"14","line14-part3-58600-transfer":"14part3",
      "line14-spouse-schedule-transfer":"14s2"}
    def add(key,inputs,outputs,condition=None,constants=None):
      rules.append({"rule_id":f"T2203:{edition_id}:nbs11mj-page42:{key}","rule_kind":"calculation_instruction",
        "rule_text":txt[source_keys[key]],"logic_status":"written_only","extraction_method":"t2203-nbs11mj-page42-v1",
        "source_page_index":41,"input_field_ids":inputs,"output_field_ids":outputs,"condition_text":condition,
        "evidence":{"form_section":"Schedule NB(S11)MJ","localized_source_text":txt[source_keys[key]],
          "fixed_constants":constants or []}})
    over="Taxable income exceeds $51,306" if language=="en" else "Le revenu imposable dépasse 51 306 $"
    direct="Taxable income from line 26000 is $51,306 or less" if language=="en" else "Le revenu imposable de la ligne 26000 est de 51 306 $ ou moins"
    add("line1-unused-federal-carryforward",[],[f("1")])
    add("line2-federal-schedule11-source",[],[f("2")])
    add("line3-total-available",[f("1"),f("2")],[f("3")])
    add("line4-direct-taxable-income",[],[f("4",1)],direct)
    add("line4-nb428mj-source",[],[f("4",0)],over)
    add("line4-divide-by-rate",[f("4",0)],[f("4",1)],over,["9.4%" if language=="en" else "9,4 %"])
    add("line5-part3-subtotal",[subtotal],[f("5")])
    add("line6-zero-floor",[f("4",1),f("5")],[f("6")])
    add("line7-lesser-of",[f("1"),f("6")],[f("7")])
    add("line8-subtract",[f("6"),f("7")],[f("8")])
    add("line9-lesser-of",[f("2"),f("8")],[f("9")])
    add("line10-student-claim",[f("7"),f("9")],[f("10")])
    add("line10-part3-58560-transfer",[f("10")],[amount_58560])
    add("line11-current-year-cap",[f("2")],[f("11")],constants=["$5,000 maximum" if language=="en" else "5 000 $ maximum"])
    add("line12-current-year-amount",[f("9")],[f("12")])
    add("line13-transferable-zero-floor",[f("11"),f("12")],[f("13")])
    add("line14-designated-transfer",[],[f("14")],"Designated amount cannot exceed line 13" if language=="en" else "Le montant désigné ne peut dépasser la ligne 13")
    add("line14-part3-58600-transfer",[f("14")],[amount_58600])
    add("line14-spouse-schedule-transfer",[f("14")],[spouse_s2])
    if len(rules)!=19: raise ValueError("T2203 NB(S11)MJ must yield 19 localized written-only rules")
    return rules


def extract_t2203_nss2mj_page33_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
    all_candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve Schedule NS(S2)MJ spouse transfers and its line-6 formula."""
    if language not in {"en","fr"}:
        raise ValueError("T2203 NS(S2)MJ rules require an official language")
    by_line:dict[str,dict[int,str]]={}
    for field in candidates:
        by_line.setdefault(field["printed_identifier"],{})[field["occurrence"]]=field["field_id"]
    source={"en":{
        "1":"Transfer the spouse's or common-law partner's amount from Form NS428 line 58080",
        "2":"Transfer the spouse's or common-law partner's amount from Form NS428 line 58360; maximum $1,173",
        "3":"Transfer the spouse's or common-law partner's amount from Form NS428 line 58440",
        "4":"Transfer the provincial tuition and education amount designated from Forms T2202, TL11A, or TL11C",
        "5":"Add lines 1 to 4","6direct":"If spouse taxable income on line 26000 is $30,507 or less, enter that amount on line 6",
        "6source":"If spouse taxable income exceeds $30,507, use the amount from line 8 of Form NS428",
        "6calc":"Divide the line-8 amount from Form NS428 by 8.79% and enter the result on line 6",
        "7":"Amount from line 58040 of spouse's Form NS428","8":"Amount from line 20 of spouse's Form NS428",
        "9":"Amount from line 58560 of spouse's Form NS428","10":"Add lines 7 to 9",
        "10copy":"Carry line 10 to the line-11 calculation","11":"Line 6 minus line 10; enter zero if negative",
        "11copy":"Carry line 11 to the line-12 calculation","12":"Line 5 minus line 11; enter zero if negative",
        "transfer":"Enter line 12 on line 58640 in the NS column of Part 3 of Form T2203",
    },"fr":{
        "1":"Transférez le montant de la ligne 58080 du formulaire NS428 de l'époux ou conjoint de fait",
        "2":"Transférez le montant de la ligne 58360 du formulaire NS428; maximum 1 173 $",
        "3":"Transférez le montant de la ligne 58440 du formulaire NS428 de l'époux ou conjoint de fait",
        "4":"Transférez le montant provincial pour frais de scolarité et études qui vous est désigné selon les formulaires T2202, TL11A ou TL11C",
        "5":"Additionnez les lignes 1 à 4","6direct":"Si le revenu imposable de l'époux à la ligne 26000 est de 30 507 $ ou moins, inscrivez ce montant à la ligne 6",
        "6source":"Si le revenu imposable de l'époux dépasse 30 507 $, utilisez le montant de la ligne 8 du formulaire NS428",
        "6calc":"Divisez le montant de la ligne 8 du formulaire NS428 par 8,79 % et inscrivez le résultat à la ligne 6",
        "7":"Montant de la ligne 58040 du formulaire NS428 de l'époux","8":"Montant de la ligne 20 du formulaire NS428 de l'époux",
        "9":"Montant de la ligne 58560 du formulaire NS428 de l'époux","10":"Additionnez les lignes 7 à 9",
        "10copy":"Reportez la ligne 10 au calcul de la ligne 11","11":"Ligne 6 moins ligne 10; inscrivez zéro si négatif",
        "11copy":"Reportez la ligne 11 au calcul de la ligne 12","12":"Ligne 5 moins ligne 11; inscrivez zéro si négatif",
        "transfer":"Inscrivez la ligne 12 à la ligne 58640 dans la colonne NS de la partie 3 du formulaire T2203",
    }}[language]
    def field(line:str,occ:int=0)->str:return by_line[line][occ]
    rules=[]
    resident="Spouse or common-law partner was a resident of Nova Scotia at year end" if language=="en" else "L'époux ou conjoint de fait était résident de la Nouvelle-Écosse à la fin de l'année"
    def add(key:str,line:str,inputs:list[str],outputs:list[str],constants:list[str]|None=None,condition:str|None=None):
        rules.append({"rule_id":f"T2203:{edition_id}:nss2mj-page33:{key}","rule_kind":"calculation_instruction",
            "rule_text":source[line],"logic_status":"written_only","extraction_method":"t2203-nss2mj-page33-v1",
            "source_page_index":32,"input_field_ids":inputs,"output_field_ids":outputs,"condition_text":condition,
            "evidence":{"form_section":"Schedule NS(S2)MJ","printed_line":line,
                "localized_source_text":source[line],"fixed_constants":constants or []}})
    for line in ("1","2","3","4"):
        add(f"line{line}-spouse-source",line,[],[field(line)],(["$1,173 maximum"] if line=="2" else None),resident)
    add("line5-sum","5",[field("1"),field("2"),field("3"),field("4")],[field("5")])
    add("line6-direct-source","6direct",[],[field("6",1)],condition=("Taxable income from the spouse's return, line 26000, is $30,507 or less" if language=="en" else "Le revenu imposable de la déclaration de l'époux, ligne 26000, est de 30 507 $ ou moins"))
    add("line6-form428-source","6source",[],[field("6",0)],condition=("Taxable income exceeds $30,507" if language=="en" else "Le revenu imposable dépasse 30 507 $"))
    add("line6-divide-by-rate","6calc",[field("6",0)],[field("6",1)],["8.79%" if language=="en" else "8,79 %"],
        "Taxable income exceeds $30,507" if language=="en" else "Le revenu imposable dépasse 30 507 $")
    for line in ("7","8","9"):
        add(f"line{line}-spouse-source",line,[],[field(line)])
    add("line10-sum","10",[field("7"),field("8"),field("9")],[field("10",0)])
    add("line10-carry-forward","10copy",[field("10",0)],[field("10",1)])
    add("line11-zero-floor","11",[field("6",1),field("10",1)],[field("11",0)])
    add("line11-carry-forward","11copy",[field("11",0)],[field("11",1)])
    add("line12-zero-floor","12",[field("5"),field("11",1)],[field("12")])
    nss2_target=next(f["field_id"] for f in all_candidates if f.get("printed_identifier")=="58640"
        and f.get("evidence",{}).get("jurisdiction_heading")==("Nova Scotia (NS)" if language=="en" else "Nouvelle-Écosse (NS)"))
    add("line12-part3-transfer","transfer",[field("12")],[nss2_target])
    if len(rules)!=17:
        raise ValueError("T2203 NS(S2)MJ rules must yield 17 source and calculation rules")
    return rules


def extract_t2203_nss11mj_page34_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Use PDFPlumber for the Nova Scotia tuition schedule."""
    return _extract_t2203_nss11mj_page34_pdfplumber(pdf_bytes, edition_id, language)



def extract_t2203_nss11mj_page34_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
    all_candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve Nova Scotia tuition sources, calculations, and transfer paths."""
    by_line:dict[str,dict[int,str]]={}
    for field in candidates: by_line.setdefault(field["printed_identifier"],{})[field["occurrence"]]=field["field_id"]
    txt={"en":{
        "1":"Enter unused federal tuition, education, and textbook amounts from the 2024 notice of assessment or reassessment.",
        "2":"Enter the amount from line 8 of federal Schedule 11.",
        "3":"Multiply the number of months on federal Schedule 11 line 32010 by $60.",
        "4":"Multiply the number of months on federal Schedule 11 line 32020 by $200.",
        "5":"Add lines 2 to 4.","6":"Add line 1 and line 5.",
        "7direct":"If line 26000 is $30,507 or less, enter it; otherwise use the result of line 8 of NS428MJ divided by 8.79%.",
        "7source":"For taxable income over $30,507, use the amount from line 8 of Form NS428MJ in Part 4.",
        "7calc":"Divide the line-8 NS428MJ amount by 8.79% and enter the result on line 7.",
        "8":"Enter the Nova Scotia amount from subtotal (S11)MJ in Part 3.",
        "9":"Subtract line 8 from line 7; enter zero if negative.",
        "10":"Enter the lesser of the amount from line 1 or line 9.","11":"Subtract line 10 from line 9.",
        "12":"Enter the lesser of the amount from line 5 or line 11.","13":"Add lines 10 and 12.",
        "14":"Enter the amount from line 5, up to a maximum of $5,000.","15":"Enter the amount from line 12.",
        "16":"Subtract line 15 from line 14; enter zero if negative.",
        "17":"Enter the provincial amount designated for transfer, not exceeding line 16.",
    },"fr":{
        "1":"Inscrivez les montants fédéraux inutilisés pour frais de scolarité, études et manuels selon l'avis de cotisation de 2024.",
        "2":"Inscrivez le montant de la ligne 8 de l'annexe 11 fédérale.",
        "3":"Multipliez le nombre de mois de la ligne 32010 de l'annexe 11 fédérale par 60 $.",
        "4":"Multipliez le nombre de mois de la ligne 32020 de l'annexe 11 fédérale par 200 $.",
        "5":"Additionnez les lignes 2 à 4.","6":"Additionnez la ligne 1 et la ligne 5.",
        "7direct":"Si la ligne 26000 est de 30 507 $ ou moins, inscrivez ce montant; sinon, utilisez le résultat de la ligne 8 de NS428MJ divisé par 8,79 %.",
        "7source":"Pour un revenu imposable supérieur à 30 507 $, utilisez le montant de la ligne 8 du formulaire NS428MJ de la partie 4.",
        "7calc":"Divisez le montant de la ligne 8 de NS428MJ par 8,79 % et inscrivez le résultat à la ligne 7.",
        "8":"Inscrivez le montant de la Nouvelle-Écosse du total partiel (S11)MJ dans la partie 3.",
        "9":"Soustrayez la ligne 8 de la ligne 7; inscrivez zéro si le résultat est négatif.",
        "10":"Inscrivez le moins élevé du montant de la ligne 1 ou de la ligne 9.","11":"Soustrayez la ligne 10 de la ligne 9.",
        "12":"Inscrivez le moins élevé du montant de la ligne 5 ou de la ligne 11.","13":"Additionnez les lignes 10 et 12.",
        "14":"Inscrivez le montant de la ligne 5, jusqu'à un maximum de 5 000 $.","15":"Inscrivez le montant de la ligne 12.",
        "16":"Soustrayez la ligne 15 de la ligne 14; inscrivez zéro si le résultat est négatif.",
        "17":"Inscrivez le montant provincial désigné pour transfert, sans dépasser la ligne 16.",
    }}[language]
    rules=[]
    def add(key:str,text_key:str,inputs:list[str],outputs:list[str],condition:str|None=None,constants:list[str]|None=None):
        rules.append({"rule_id":f"T2203:{edition_id}:nss11mj-page34:{key}","rule_kind":"calculation_instruction",
            "rule_text":txt[text_key],"logic_status":"written_only","extraction_method":"t2203-nss11mj-page34-v1",
            "source_page_index":33,"input_field_ids":inputs,"output_field_ids":outputs,"condition_text":condition,
            "evidence":{"form_section":"Schedule NS(S11)MJ","printed_line":text_key,
                "localized_source_text":txt[text_key],"fixed_constants":constants or []}})
    f=lambda line,occ=0:by_line[line][occ]
    add("line1-carryforward","1",[],[f("1")])
    add("line2-federal-source","2",[],[f("2")])
    add("line3-month-credit","3",[f("3",0)],[f("3",1)],constants=["$60 per month","maximum 12 months"])
    add("line4-month-credit","4",[f("4",0)],[f("4",1)],constants=["$200 per month","maximum 12 months"])
    add("line5-sum","5",[f("2"),f("3",1),f("4",1)],[f("5",0)])
    add("line5-carryforward","5",[f("5",0)],[f("5",1)])
    add("line6-total","6",[f("1"),f("5",1)],[f("6")])
    add("line7-direct-source","7direct",[],[f("7",1)],"Taxable income on line 26000 is $30,507 or less")
    add("line7-ns428-source","7source",[],[f("7",0)],"Taxable income exceeds $30,507")
    add("line7-divide-by-rate","7calc",[f("7",0)],[f("7",1)],"Taxable income exceeds $30,507",["8.79%"])
    subtotal_source=next(x["field_id"] for x in all_candidates
        if x.get("field_id")==f"T2203:{edition_id}:worksheet_result:subtotal_s11mj.3:0:decimal")
    add("line8-part3-subtotal","8",[subtotal_source],[f("8")])
    add("line9-zero-floor","9",[f("7",1),f("8")],[f("9")])
    add("line10-lesser-of","10",[f("1"),f("9")],[f("10")])
    add("line11-subtract","11",[f("9"),f("10")],[f("11")])
    add("line12-lesser-of","12",[f("5",1),f("11")],[f("12")])
    add("line13-student-total","13",[f("10"),f("12")],[f("13")])
    target58560=next(x["field_id"] for x in all_candidates if x.get("printed_identifier")=="58560" and x.get("evidence",{}).get("jurisdiction_heading")==("Nova Scotia (NS)" if language=="en" else "Nouvelle-Écosse (NS)"))
    add("line13-part3-transfer","13",[f("13")],[target58560])
    add("line14-cap","14",[f("5",1)],[f("14")],constants=["$5,000 maximum"])
    add("line15-current-year-claim","15",[f("12")],[f("15")])
    add("line16-zero-floor","16",[f("14"),f("15")],[f("16")])
    add("line17-designated-transfer","17",[],[f("17")],"Transfer amount cannot exceed line 16")
    target58600=next(x["field_id"] for x in all_candidates if x.get("printed_identifier")=="58600" and x.get("evidence",{}).get("jurisdiction_heading")==("Nova Scotia (NS)" if language=="en" else "Nouvelle-Écosse (NS)"))
    add("line17-part3-transfer","17",[f("17")],[target58600])
    target_s2=f"T2203:{edition_id}:nss2mj:line:4:0:decimal"
    add("line17-spouse-schedule-transfer","17",[f("17")],[target_s2])
    if len(rules)!=23: raise ValueError("T2203 NS(S11)MJ page 34 must yield 23 written-only rules")
    return rules


def extract_t2203_ns428mj_page35_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Use PDFPlumber for the Nova Scotia worksheet on page 35."""
    return _extract_t2203_ns428mj_page35_pdfplumber(pdf_bytes, edition_id, language)



def extract_t2203_ns428mj_page35_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
    all_candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve Nova Scotia credit sources, calculations, and Part 3 transfers."""
    by_line: dict[str,dict[int,str]]={}
    for field in candidates: by_line.setdefault(field["printed_identifier"],{})[field["occurrence"]]=field["field_id"]
    fr=language=="fr"
    localized={"en":{"age_source":"Enter line 23600 of the return; use the printed age-amount thresholds and maximum.",
        "age_difference":"Subtract the $30,828 income threshold from line 2; enter zero if negative.",
        "age_rate":"Multiply line 4 by the 15% applicable rate.","age_result":"Subtract line 6 from the $5,734 maximum; enter zero if negative.",
        "spouse_source":"Enter the greater of $874 and the spouse's net income from line 23600.",
        "dep_source":"Enter the greater of $874 and the dependant's net income from line 23600.",
        "base_difference":"Subtract line 2 from the $12,618 base amount; enter zero if negative.",
        "claimed":"Enter the amount already claimed for this dependant on line 58160 in Part 3.",
        "allowable":"Subtract line 4 from line 3; enter zero if negative.","sum":"Add the line 5 amounts for the dependant columns."},
        "fr":{"age_source":"Inscrivez la ligne 23600 de la déclaration; appliquez les seuils et le maximum imprimés pour le montant en raison de l'âge.",
        "age_difference":"Soustrayez le seuil de revenu de 30 828 $ de la ligne 2; inscrivez zéro si le résultat est négatif.",
        "age_rate":"Multipliez la ligne 4 par le taux applicable de 15 %.","age_result":"Soustrayez la ligne 6 du maximum de 5 734 $; inscrivez zéro si le résultat est négatif.",
        "spouse_source":"Inscrivez le plus élevé de 874 $ et du revenu net de l'époux ou conjoint de fait à la ligne 23600.",
        "dep_source":"Inscrivez le plus élevé de 874 $ et du revenu net de la personne à charge à la ligne 23600.",
        "base_difference":"Soustrayez la ligne 2 du montant de base de 12 618 $; inscrivez zéro si le résultat est négatif.",
        "claimed":"Inscrivez le montant déjà demandé pour cette personne à la ligne 58160 dans la partie 3.",
        "allowable":"Soustrayez la ligne 4 de la ligne 3; inscrivez zéro si le résultat est négatif.","sum":"Additionnez les montants de la ligne 5 des colonnes des personnes à charge."}}[language]
    rules=[]
    def add(key,text_key,inputs,outputs,constants=None,condition=None):
        rules.append({"rule_id":f"T2203:{edition_id}:ns428mj-page35:{key}","rule_kind":"calculation_instruction",
            "rule_text":localized[text_key],"logic_status":"written_only","extraction_method":"t2203-ns428mj-page35-v1",
            "source_page_index":34,"input_field_ids":inputs,"output_field_ids":outputs,"condition_text":condition,
            "evidence":{"form_section":"Worksheet NS428MJ","localized_source_text":localized[text_key],
                "fixed_constants":constants or [],"jurisdiction_heading":"Nova Scotia (NS)" if not fr else "Nouvelle-Écosse (NS)"}})
    f=lambda line,occ=0:by_line[line][occ]
    add("age-line2-source","age_source",[],[f("2")],["line 23600","$5,734 maximum","$30,828 threshold","$69,055 upper threshold"])
    add("age-line4-zero-floor","age_difference",[f("2")],[f("4")],["$30,828 threshold"])
    add("age-line6-rate","age_rate",[f("4")],[f("6")],["15%"])
    add("age-line7-zero-floor","age_result",[f("6")],[f("7")],["$5,734 maximum"])
    ns_heading="Nova Scotia (NS)" if not fr else "Nouvelle-Écosse (NS)"
    for line,key in (("58080","age-line7-part3-transfer"),):
        target=next(x["field_id"] for x in all_candidates if x.get("printed_identifier")==line and x.get("evidence",{}).get("jurisdiction_heading")==ns_heading)
        add(key,"age_result",[f("7")],[target])
    for parent,src_key,target_line,occ in (("spouse","spouse_source","58120",4),("eligible","dep_source","58160",5)):
        source=f("2",occ); result=f("3",occ)
        add(f"{parent}-line2-source",src_key,[],[source],["$874 minimum"])
        add(f"{parent}-line3-zero-floor","base_difference",[source],[result],["$12,618 base","$11,744 maximum"])
        target=next(x["field_id"] for x in all_candidates if x.get("printed_identifier")==target_line and x.get("evidence",{}).get("jurisdiction_heading")==ns_heading)
        add(f"{parent}-line3-part3-transfer","base_difference",[result],[target])
    for occ in (1,2,3):
        add(f"dependant{occ}-line2-source","dep_source",[],[f("2",occ)])
        add(f"dependant{occ}-line3-zero-floor","base_difference",[f("2",occ)],[f("3",occ)],["$8,744 base","$2,885 maximum per dependant"])
        add(f"dependant{occ}-line4-existing-claim","claimed",[],[f("4",occ)])
        add(f"dependant{occ}-line5-zero-floor","allowable",[f("3",occ),f("4",occ)],[f("5",occ)])
    add("dependants-line6-sum","sum",[f("5",1),f("5",2),f("5",3)],[f("6",1)])
    target=next(x["field_id"] for x in all_candidates if x.get("printed_identifier")=="58200" and x.get("evidence",{}).get("jurisdiction_heading")==ns_heading)
    add("dependants-line6-part3-transfer","sum",[f("6",1)],[target])
    if len(rules)!=25: raise ValueError("T2203 NS428MJ page 35 must yield 25 written-only rules")
    return rules


def extract_t2203_ns428_family_income_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map the two-column NS428MJ adjusted-family-income worksheet."""
    return _extract_t2203_ns428_family_income_pdfplumber(pdf_bytes, edition_id, language)


def extract_t2203_ns428_family_income_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve NS428MJ family-income worksheet sources and calculations."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NS428MJ family-income rules require an official language")
    by_line = {}
    for field in candidates:
        by_line.setdefault(field["printed_identifier"], {})[field["occurrence"]] = field["field_id"]
    source = {field["printed_identifier"]: field["description"] for field in candidates}
    instructions = {
        "en": {"36": "Line 34 plus line 35", "38": 'Line 36 minus line 37 (if negative, enter "0")',
               "39": "Add the amounts from line 38 of columns 1 and 2, if any. Enter this amount on line 47 below."},
        "fr": {"36": "Ligne 34 plus ligne 35", "38": 'Ligne 36 moins ligne 37 (si négatif, inscrivez « 0 »)',
               "39": "Additionnez les montants de la ligne 38 des colonnes 1 et 2, s'il y a lieu. Inscrivez ce montant à la ligne 47 ci-dessous."},
    }[language]
    rules = []

    def add(key: str, line: str, inputs: list[str], outputs: list[str]) -> None:
        text = instructions.get(line, source[line])
        rules.append({"rule_id": f"T2203:{edition_id}:ns428mj-family-income:{key}",
                      "rule_kind": "calculation_instruction", "rule_text": text,
                      "logic_status": "written_only", "extraction_method": "t2203-ns428mj-family-income-page31-v1",
                      "source_page_index": 30, "input_field_ids": inputs,
                      "output_field_ids": outputs, "condition_text": None,
                      "evidence": {"form_section": "NS428MJ adjusted family income",
                                   "printed_line": line, "localized_source_text": text}})
    for col in range(2):
        add(f"line34-column{col+1}-source", "34", [], [by_line["34"][col]])
        add(f"line35-column{col+1}-source", "35", [], [by_line["35"][col]])
        add(f"line36-column{col+1}-sum", "36", [by_line["34"][col], by_line["35"][col]],
            [by_line["36"][col]])
        add(f"line37-column{col+1}-source", "37", [], [by_line["37"][col]])
        add(f"line38-column{col+1}-zero-floor", "38", [by_line["36"][col], by_line["37"][col]],
            [by_line["38"][col]])
    add("line39-columns-sum", "39", [by_line["38"][0], by_line["38"][1]], [by_line["39"][0]])
    return rules


def extract_t2203_nb428_family_income_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map the two-column NB428MJ adjusted-family-income worksheet."""
    return _extract_t2203_nb428_family_income_pdfplumber(pdf_bytes, edition_id, language)


def extract_t2203_nb428_family_income_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve NB428MJ family-income worksheet sources and calculations."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NB428MJ family-income rules require an official language")
    by_line = {}
    for field in candidates:
        by_line.setdefault(field["printed_identifier"], {})[field["occurrence"]] = field["field_id"]
    source = {field["printed_identifier"]: field["description"] for field in candidates}
    instructions = {
        "en": {"36": "Line 34 plus line 35", "38": 'Line 36 minus line 37 (if negative, enter "0")',
               "39": "Add the amounts from line 38 of columns 1 and 2, if any. Enter this amount on line 45."},
        "fr": {"36": "Ligne 34 plus ligne 35", "38": 'Ligne 36 moins ligne 37 (si négatif, inscrivez « 0 »)',
               "39": "Additionnez les montants de la ligne 38 des colonnes 1 et 2, s'il y en a. Inscrivez ce montant à la ligne 45."},
    }[language]
    rules = []

    def add(key: str, line: str, inputs: list[str], outputs: list[str]) -> None:
        text = instructions.get(line, source[line])
        rules.append({"rule_id": f"T2203:{edition_id}:nb428mj-family-income:{key}",
                      "rule_kind": "calculation_instruction", "rule_text": text,
                      "logic_status": "written_only", "extraction_method": "t2203-nb428mj-family-income-page39-v1",
                      "source_page_index": 38, "input_field_ids": inputs,
                      "output_field_ids": outputs, "condition_text": None,
                      "evidence": {"form_section": "NB428MJ adjusted family income",
                                   "printed_line": line, "localized_source_text": text}})
    for col in range(2):
        add(f"line34-column{col+1}-source", "34", [], [by_line["34"][col]])
        add(f"line35-column{col+1}-source", "35", [], [by_line["35"][col]])
        add(f"line36-column{col+1}-sum", "36", [by_line["34"][col], by_line["35"][col]],
            [by_line["36"][col]])
        add(f"line37-column{col+1}-source", "37", [], [by_line["37"][col]])
        add(f"line38-column{col+1}-zero-floor", "38", [by_line["36"][col], by_line["37"][col]],
            [by_line["38"][col]])
    add("line39-columns-sum", "39", [by_line["38"][0], by_line["38"][1]], [by_line["39"][0]])
    return rules


def extract_t2203_nb428_low_income_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map NB428MJ page-39 carryover and low-income tax-reduction cells."""
    return _extract_t2203_nb428_low_income_pdfplumber(pdf_bytes, edition_id, language)


def extract_t2203_nb428_low_income_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
    family_income_candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve NB428MJ low-income input sources, fixed claims, and calculations."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NB428MJ low-income rules require an official language")
    text = ({"31":"Amount from line 30 of the previous page",
             "32":"Unused low-income tax reduction from your spouse or common-law partner: Amount from line 88 of their Form NB428 or line 55 of Form NB428MJ in Part 4 of their Form T2203, if any",
             "33":'Line 31 minus line 32 (if negative, enter "0")', "40":"Amount from line 33 above",
             "41":"Basic reduction Claim $802", "42":"Reduction for spouse or common-law partner Claim $802",
             "43":"Reduction for an eligible dependant claimed on line 30400 of your return Claim $802",
             "44":"Add lines 41 to 43. (maximum $1,604)", "45":"Adjusted family income: Amount from line 39 above",
             "47":'Line 45 minus line 46 (if negative, enter "0")', "49":"Line 47 multiplied by the percentage from line 48",
             "50":'New Brunswick low-income tax reduction Line 44 minus line 49 (if negative, enter "0")',
             "51":'Line 40 minus line 50 (if negative, enter "0")'} if language=="en" else
            {"31":"Montant de la ligne 30 de la page précédente",
             "32":"Réduction d'impôt pour les personnes à faible revenu inutilisé de votre époux ou conjoint de fait : Montant de la ligne 88 de son formulaire NB428 ou de la ligne 55 du formulaire NB428MJ dans la partie 4 de son formulaire T2203, si c'est le cas",
             "33":'Ligne 31 moins ligne 32 (si négatif, inscrivez « 0 »)', "40":"Montant de la ligne 33 ci-dessus",
             "41":"Réduction de base Inscrivez 802 $", "42":"Réduction pour époux ou conjoint de fait Inscrivez 802 $",
             "43":"Réduction pour une personne à charge admissible demandée à la ligne 30400 de votre déclaration Inscrivez 802 $",
             "44":"Additionnez les lignes 41 à 43. (maximum 1 604 $)", "45":"Revenu familial rajusté : Montant de la ligne 39 ci-dessus",
             "47":'Ligne 45 moins ligne 46 (si négatif, inscrivez « 0 »)', "49":"Ligne 47 multipliée par le pourcentage de la ligne 48",
             "50":'Réduction d\'impôt du Nouveau-Brunswick pour les personnes à faible revenu Ligne 44 moins ligne 49 (si négatif, inscrivez « 0 »)',
             "51":'Ligne 40 moins ligne 50 (si négatif, inscrivez « 0 »)'})
    by_line = {field["printed_identifier"]: field["field_id"] for field in candidates}
    family39 = next(field["field_id"] for field in family_income_candidates if field["printed_identifier"]=="39")
    rules = []
    def add(key: str, line: str, inputs: list[str], outputs: list[str], constants: list[str] | None = None,
            condition: str | None = None) -> None:
        rules.append({"rule_id":f"T2203:{edition_id}:nb428mj-low-income:{key}",
                      "rule_kind":"calculation_instruction", "rule_text":text[line], "logic_status":"written_only",
                      "extraction_method":"t2203-nb428mj-low-income-page39-v1", "source_page_index":38,
                      "input_field_ids":inputs, "output_field_ids":outputs, "condition_text":condition,
                      "evidence":{"form_section":"NB428MJ low-income tax reduction", "printed_line":line,
                                  "localized_source_text":text[line], "fixed_constants":constants or []}})
    add("line31-source","31",[],[by_line["31"]])
    add("line32-spouse-source","32",[],[by_line["32"]],condition="Unused spouse or common-law partner amount" if language=="en" else "Montant inutilisé de l'époux ou conjoint de fait")
    add("line33-zero-floor","33",[by_line["31"],by_line["32"]],[by_line["33"]])
    add("line40-transfer","40",[by_line["33"]],[by_line["40"]])
    for line, amount, box in (("41","$802","61570"),("42","$802","61580"),("43","$802","61590")):
        add(f"line{line}-claim",line,[],[by_line[line]],[amount,f"box {box}"])
    add("line44-sum","44",[by_line["41"],by_line["42"],by_line["43"]],[by_line["44"]],["$1,604 maximum"])
    add("line45-family-income-transfer","45",[family39],[by_line["45"]])
    add("line47-base-zero-floor","47",[by_line["45"]],[by_line["47"]],["$21,920.00 base amount"])
    add("line49-rate","49",[by_line["47"]],[by_line["49"]],["3%"])
    add("line50-zero-floor","50",[by_line["44"],by_line["49"]],[by_line["50"]])
    add("line51-zero-floor","51",[by_line["40"],by_line["50"]],[by_line["51"]])
    return rules


def extract_t2203_nb428_tax_payable_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map NB428MJ Part 4's spouse carryover and tax-payable lines 52–62."""
    return _extract_t2203_nb428_tax_payable_pdfplumber(pdf_bytes, edition_id, language)


def extract_t2203_nb428_tax_payable_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
    related_candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve NB428MJ lines 52–62 and the transfer to T2203 Part 5 line 4."""
    if language not in {"en","fr"}:
        raise ValueError("T2203 NB428MJ tax-payable rules require an official language")
    texts=({"52":"Amount from line 51 of the previous page (line 20 if you were not a resident of New Brunswick)",
        "53":"Amount from line 50 of the previous page","54":"Amount from line 40 of the previous page",
        "55":'Unused amount Line 53 minus line 54 (if negative, enter "0")',
        "56":"New Brunswick political contributions made in 2025",
        "57":"New Brunswick political contribution tax credit (use Worksheet NB428MJ) (maximum $500)",
        "58":'Line 52 minus line 57 (if negative, enter "0")',
        "59":"Labour-sponsored venture capital fund tax credit from NB-LSVC-1 certificate(s) (maximum $2,000)",
        "60":'Line 58 minus line 59 (if negative, enter "0")',
        "61":"Small business investor tax credit (complete Form T1258) (maximum $125,000)",
        "62":'New Brunswick tax Line 60 minus line 61 (if negative, enter "0") Enter this amount on line 4 in Part 5 of your Form T2203.'} if language=="en" else
        {"52":"Montant de la ligne 51 de la page précédente (ligne 20 si vous n'êtes pas résident du Nouveau-Brunswick).",
        "53":"Montant de la ligne 50 de la page précédente","54":"Montant de la ligne 40 de la page précédente",
        "55":'Montant inutilisé Ligne 53 moins ligne 54 (si négatif, inscrivez « 0 »)',
        "56":"Contributions politiques du Nouveau-Brunswick versées en 2025",
        "57":"Crédit d'impôt du Nouveau-Brunswick pour contributions politiques (utilisez la feuille de travail NB428MJ) (maximum 500 $)",
        "58":'Ligne 52 moins ligne 57 (si négatif, inscrivez « 0 »)',
        "59":"Crédit d'impôt pour capital de risque de travailleurs selon le ou les certificats NB-LSVC-1 (maximum 2 000 $)",
        "60":'Ligne 58 moins ligne 59 (si négatif, inscrivez « 0 »)',
        "61":"Crédit d'impôt pour les investisseurs dans les petites entreprises (remplissez le formulaire T1258) (maximum 125 000 $)",
        "62":'Impôt du Nouveau-Brunswick Ligne 60 moins ligne 61 (si négatif, inscrivez « 0 ») Inscrivez ce montant à la ligne 4 de la partie 5 de votre formulaire T2203.'})
    by_line={f["printed_identifier"]:f["field_id"] for f in candidates}
    related={f["field_id"]:f for f in related_candidates}
    line51=next((f["field_id"] for f in related_candidates if f.get("printed_identifier")=="51" and "nb428mj:line:51:" in f["field_id"]),None)
    line20=next((f["field_id"] for f in related_candidates if f.get("printed_identifier")=="20" and f.get("section_id")=="NB428MJ"),None)
    line40=next((f["field_id"] for f in related_candidates if f.get("printed_identifier")=="40" and "nb428mj:line:40:" in f["field_id"]),None)
    part5=next((f["field_id"] for f in related_candidates if f["field_id"]==f"T2203:{edition_id}:line:4:1:decimal"),None)
    rules=[]
    def add(key,line,inputs,outputs,constants=None,condition=None):
        rules.append({"rule_id":f"T2203:{edition_id}:nb428mj-tax-payable:{key}","rule_kind":"calculation_instruction",
            "rule_text":texts[line],"logic_status":"written_only","extraction_method":"t2203-nb428mj-tax-payable-page40-v1",
            "source_page_index":39,"input_field_ids":inputs,"output_field_ids":outputs,"condition_text":condition,
            "evidence":{"form_section":"NB428MJ Part 4 tax payable","printed_line":line,
                        "localized_source_text":texts[line],"fixed_constants":constants or []}})
    add("line52-previous-page-transfer","52",[line51] if line51 else ([line20] if line20 else []),[by_line["52"]],condition="Resident of New Brunswick; otherwise use Part 4 line 20" if language=="en" else "Résident du Nouveau-Brunswick; sinon utiliser la ligne 20 de la partie 4")
    add("line53-spouse-amount","53",[],[by_line["53"]])
    add("line54-previous-page-transfer","54",[line40] if line40 else [],[by_line["54"]])
    add("line55-zero-floor","55",[by_line["53"],by_line["54"]],[by_line["55"]])
    add("line56-contribution-source","56",[],[by_line["56"]])
    add("line57-credit-source","57",[],[by_line["57"]],["$500 maximum"])
    add("line58-zero-floor","58",[by_line["52"],by_line["57"]],[by_line["58"]])
    add("line59-venture-credit-source","59",[],[by_line["59"]],["$2,000 maximum"])
    add("line60-zero-floor","60",[by_line["58"],by_line["59"]],[by_line["60"]])
    add("line61-investor-credit-source","61",[],[by_line["61"]],["$125,000 maximum"])
    add("line62-zero-floor-and-part5-transfer","62",[by_line["60"],by_line["61"]],[by_line["62"],*([part5] if part5 else [])])
    return rules


def extract_t2203_pe428_family_income_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map the two-column adjusted-family-income worksheet on PE428MJ page 23."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 PE428MJ extraction requires an official language")
    localized = {
        "en": {
            "heading": "Adjusted family income calculation for the Prince Edward Island",
            "row_labels": [
                "Net income from line 23600 of the return",
                "Universal child care benefit (UCCB) repayment",
                "Line 30 plus line 31",
                "UCCB income",
                "Line 32 minus line 33",
                "Adjusted family income",
            ],
            "descriptions": [
                "Net income from line 23600 of the return.",
                "Universal child care benefit repayment from line 21300 of the return.",
                "Line 30 plus line 31.",
                "Universal child care benefit income from line 11700 of the return.",
                "Line 32 minus line 33; enter zero if negative.",
                "Add the amounts from line 34 of columns 1 and 2, if any.",
            ],
        },
        "fr": {
            "heading": "Calcul du revenu familial rajusté pour la réduction d'impôt de",
            "row_labels": [
                "Revenu net de la ligne 23600 de la déclaration",
                "Remboursement de la prestation universelle pour la garde d'enfants (PUGE)",
                "Ligne 30 plus ligne 31",
                "Revenu de la PUGE",
                "Ligne 32 moins ligne 33",
                "Revenu familial rajusté",
            ],
            "descriptions": [
                "Revenu net de la ligne 23600 de la déclaration.",
                "Remboursement de la prestation universelle pour la garde d'enfants selon la ligne 21300 de la déclaration.",
                "Ligne 30 plus ligne 31.",
                "Revenu de la PUGE selon la ligne 11700 de la déclaration.",
                "Ligne 32 moins ligne 33; inscrivez zéro si le résultat est négatif.",
                "Additionnez les montants de la ligne 34 des colonnes 1 et 2, s'il y a lieu.",
            ],
        },
    }[language]
    y_shift = 33. if language == "fr" else 0.
    row_specs = {
        "30": (348., 372., 380.8, 462.5, 444., 488.8, 570.2, 552.),
        "31": (372., 396., 392.8, 462.5, 444., 500.8, 570.5, 552.),
        "32": (396., 408., 392.8, 462.5, 444., 500.8, 570.5, 552.),
        "33": (408., 432., 392.8, 462.5, 444., 500.8, 570.5, 552.),
        "34": (432., 444., 392.8, 462.5, 444., 500.8, 570.5, 552.),
    }
    with pymupdf.open(stream=pdf_bytes, filetype="pdf") as doc:
        if len(doc) <= 22:
            raise ValueError("T2203 PE428MJ family-income page 23 is missing")
        page = doc[22]
        text = " ".join(page.get_text("text").split())
        if localized["heading"] not in text or any(label not in text for label in localized["row_labels"]):
            raise ValueError("T2203 PE428MJ family-income localized labels do not match")
        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []
        for drawing in page.get_drawings():
            for item in drawing["items"]:
                if item[0] == "re":
                    r = item[1]
                    horizontal.extend(((float(r.y0), float(r.x0), float(r.x1)),
                                       (float(r.y1), float(r.x0), float(r.x1))))
                    vertical.extend(((float(r.x0), float(r.y0), float(r.y1)),
                                     (float(r.x1), float(r.y0), float(r.y1))))
                elif item[0] == "l":
                    a, b = item[1], item[2]
                    if abs(a.y - b.y) < .1:
                        horizontal.append((float(a.y), *sorted((float(a.x), float(b.x)))))
                    elif abs(a.x - b.x) < .1:
                        vertical.append((float(a.x), *sorted((float(a.y), float(b.y)))))

        def verified_box(x0: float, x1: float, top: float, bottom: float, divider: float) -> bool:
            lower_rule = any(abs(y - bottom) < .2 and l <= x0 + .3 and r >= x1 - .3
                             for y, l, r in horizontal)
            divider_rule = any(abs(x - divider) < .2 and y0 <= top + .2 and y1 >= bottom - .2
                               for x, y0, y1 in vertical)
            return lower_rule and divider_rule

        out: list[dict[str, Any]] = []
        for row_index, line in enumerate(("30", "31", "32", "33", "34")):
            top, bottom, left1, right1, div1, left2, right2, div2 = row_specs[line]
            top += y_shift
            bottom += y_shift
            marker_y = {"30": 363., "31": 387., "32": 399., "33": 423., "34": 435.}[line] + y_shift
            markers = [w for w in page.get_text("words")
                       if w[4] == line and w[0] > 570 and abs(w[1] - marker_y) < 1]
            if len(markers) != 1:
                raise ValueError(f"T2203 PE428MJ line {line} marker is not unique")
            for column, (left, right, divider) in enumerate(((left1, right1, div1), (left2, right2, div2)), start=1):
                if not verified_box(left, right, top, bottom, divider):
                    raise ValueError(f"T2203 PE428MJ line {line} column {column} geometry is missing")
                out.append({
                    "field_id": f"T2203:{edition_id}:pe428mj-family-income:line:{line}:column:{column}:decimal",
                    "identifier_kind": "line_column", "printed_identifier": line,
                    "section_id": "PE428MJ-low-income-reduction-family-income", "occurrence": column - 1,
                    "value_type": "decimal",
                    "description": f"PE428MJ line {line}, column {column}: {localized['descriptions'][row_index]}",
                    "page_index": 22, "bbox": [left + .5, top + .5, right - .5, bottom - .5],
                    "label_bbox": list(map(float, markers[0][:4])),
                    "coordinate_space": "pymupdf_page_top_left_points",
                    "extraction_method": "t2203-pe428mj-family-income-page23-v1",
                    "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
                    "evidence": {"form_section": "PE428MJ low-income tax reduction",
                                 "localized_row_label": localized["row_labels"][row_index],
                                 "column": column, "cell_rule_y": bottom,
                                 "cell_x": [left, right], "decimal_divider_x": divider},
                })
        # Line 35 is one output field, not a second-column input.
        line35_top, line35_bottom = 444. + y_shift, 468. + y_shift
        if not verified_box(488.8, 570.5, line35_top, line35_bottom, 552.):
            raise ValueError("T2203 PE428MJ line 35 adjusted-family-income geometry is missing")
        line35_marker_y = 490.5 if language == "fr" else 459.
        line35_markers = [w for w in page.get_text("words")
                          if w[4] == "35" and w[0] > 570 and abs(w[1] - line35_marker_y) < 1.5]
        if len(line35_markers) != 1:
            raise ValueError("T2203 PE428MJ line 35 marker is not unique")
        out.append({
            "field_id": f"T2203:{edition_id}:pe428mj-family-income:line:35:decimal",
            "identifier_kind": "line", "printed_identifier": "35",
            "section_id": "PE428MJ-low-income-reduction-family-income", "occurrence": 0,
            "value_type": "decimal", "description": f"PE428MJ line 35: {localized['descriptions'][5]}",
            "page_index": 22, "bbox": [489.3, line35_top + .5, 570., line35_bottom - .5],
            "label_bbox": list(map(float, line35_markers[0][:4])),
            "coordinate_space": "pymupdf_page_top_left_points",
            "extraction_method": "t2203-pe428mj-family-income-page23-v1",
            "status": "geometry_candidate_review_required", "decimal_divider_x": 552.,
            "evidence": {"form_section": "PE428MJ low-income tax reduction",
                         "localized_row_label": localized["row_labels"][5], "column": "total",
                         "cell_rule_y": line35_bottom, "cell_x": [488.8, 570.5], "decimal_divider_x": 552.},
        })
        return out


def extract_t2203_pe428_family_income_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve source, arithmetic, and total directions for PE428MJ lines 30–35."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 PE428MJ family-income rules require an official language")
    texts = ({
        "30": "Net income from line 23600 of the return (or the amount you would have entered if the instructions on line 23600 said \"if negative, show in brackets\")",
        "31": "Universal child care benefit (UCCB) repayment: Amount from line 21300 of the return",
        "32": "Line 30 plus line 31",
        "33": "UCCB income: Amount from line 11700 of the return",
        "34": "Line 32 minus line 33 (if negative, enter \"0\")",
        "35": "Add the amounts from line 34 of columns 1 and 2, if any. Enter this amount at line 44 of the next page.",
    } if language == "en" else {
        "30": "Revenu net de la ligne 23600 de la déclaration (ou le montant que vous auriez inscrit si les instructions à la ligne 23600 avaient été « si négatif, indiquez le montant entre parenthèses »)",
        "31": "Remboursement de la prestation universelle pour la garde d'enfants (PUGE) : Montant de la ligne 21300 de la déclaration",
        "32": "Ligne 30 plus ligne 31",
        "33": "Revenu de la PUGE : Montant de la ligne 11700 de la déclaration",
        "34": "Ligne 32 moins ligne 33 (si négatif, inscrivez « 0 »)",
        "35": "Additionnez les montants de la ligne 34 des colonnes 1 et 2, s'il y a lieu. Inscrivez ce montant à la ligne 44 à la page suivante.",
    })
    by_line_col = {(c["printed_identifier"], c["occurrence"]): c["field_id"] for c in candidates
                   if c["identifier_kind"] == "line_column"}
    line35 = next(c["field_id"] for c in candidates if c["printed_identifier"] == "35")
    result = []
    def add(key: str, line: str, inputs: list[str], outputs: list[str]) -> None:
        result.append({
            "rule_id": f"T2203:{edition_id}:pe428mj-family-income:{key}",
            "rule_kind": "calculation_instruction", "rule_text": texts[line],
            "logic_status": "written_only", "extraction_method": "t2203-pe428mj-family-income-page23-v1",
            "source_page_index": 22, "input_field_ids": inputs, "output_field_ids": outputs,
            "evidence": {"localized_source_text": texts[line]},
        })
    for col in (0, 1):
        add(f"line30-source-column{col+1}", "30", [], [by_line_col[("30", col)]])
        add(f"line31-source-column{col+1}", "31", [], [by_line_col[("31", col)]])
        add(f"line32-sum-column{col+1}", "32", [by_line_col[("30", col)], by_line_col[("31", col)]], [by_line_col[("32", col)]])
        add(f"line33-source-column{col+1}", "33", [], [by_line_col[("33", col)]])
        add(f"line34-difference-column{col+1}", "34", [by_line_col[("32", col)], by_line_col[("33", col)]], [by_line_col[("34", col)]])
    add("line35-total", "35", [by_line_col[("34", 0)], by_line_col[("34", 1)]], [line35])
    return result


def extract_t2203_pe428_adjustments_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map PE428MJ adjustment lines 21–29 on its first continuation page."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 PE428MJ extraction requires an official language")
    heading = ("Adjustments for residents of Prince Edward Island" if language == "en"
               else "Rajustements pour les résidents de l'Île-du-Prince-Édouard")
    source_labels = ([("21", "Total of amounts from lines 58230, 58360, 58365, and 58500"),
                      ("22", "Prince Edward Island dividend tax credit from line 13 above"),
                      ("23", "Line 21 plus line 22"), ("25", "Percentage from line 19 above"),
                      ("26", "Line 24 minus line 25"),
                      ("27", "Line 23 multiplied by the percentage from line 26"),
                      ("28", "Line 20 minus line 27"),
                      ("29", "Unused low-income tax reduction from your spouse or common-law partner")]
                     if language == "en" else
                     [("21", "Total des montants selon les lignes 58230, 58360, 58365 et 58500"),
                      ("22", "Crédit d'impôt de l'Île-du-Prince-Édouard pour dividendes selon la ligne 13 ci-dessus"),
                      ("23", "Lignes 21 plus 22"), ("25", "Pourcentage de la ligne 19 ci-dessus"),
                      ("26", "Ligne 24 moins ligne 25"),
                      ("27", "Ligne 23 multipliée par le pourcentage à la ligne 26"),
                      ("28", "Ligne 20 moins ligne 27"),
                      ("29", "Réduction d'impôt pour les personnes à faible revenu inutilisée par votre époux ou conjoint de fait")])
    rows = [
        ("21", 0, 215.8, 297.5, 63., 75., 279., "decimal", 468., 66.),
        ("21", 1, 380.8, 462.5, 51., 75., 444., "decimal", 468., 66.),
        ("22", 0, 392.8, 462.5, 75., 87., 444., "decimal", 468., 78.),
        ("23", 0, 392.8, 462.5, 87., 99., 444., "decimal", 468., 90.),
        ("25", 0, 284.7, 342., 111., 123., None, "percentage", 360., 114.),
        ("26", 0, 284.7, 342., 123., 135., None, "percentage", 468., 126.),
        ("27", 0, 392.8, 462.5, 135., 147., 444., "decimal", 576., 138.),
        ("28", 0, 500.8, 570.5, 147., 159., 552., "decimal", 576., 150.),
        ("29", 0, 488.8, 570.5, 246., 270., 552., "decimal", 576., 261.),
    ]
    with pymupdf.open(stream=pdf_bytes, filetype="pdf") as doc:
        if len(doc) <= 22:
            raise ValueError("T2203 PE428MJ adjustment page 23 is missing")
        page = doc[22]
        text = " ".join(page.get_text("text").split())
        if heading not in text or any(label not in text for _, label in source_labels):
            raise ValueError("T2203 PE428MJ adjustment localized labels do not match")
        words = page.get_text("words")
        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []
        for drawing in page.get_drawings():
            for item in drawing["items"]:
                if item[0] == "re":
                    rect = item[1]
                    horizontal.extend(((float(rect.y0), float(rect.x0), float(rect.x1)),
                                       (float(rect.y1), float(rect.x0), float(rect.x1))))
                    vertical.extend(((float(rect.x0), float(rect.y0), float(rect.y1)),
                                     (float(rect.x1), float(rect.y0), float(rect.y1))))
                elif item[0] == "l":
                    a, b = item[1], item[2]
                    if abs(a.y - b.y) < .1:
                        horizontal.append((float(a.y), *sorted((float(a.x), float(b.x)))))
                    elif abs(a.x - b.x) < .1:
                        vertical.append((float(a.x), *sorted((float(a.y), float(b.y)))))
        out = []
        for line, occurrence, x0, x1, base_y0, base_y1, divider, value_type, marker_x, base_marker_y in rows:
            x_shift = 6. if language == "fr" and line == "21" and occurrence == 0 else 0.
            y_shift = (12. if language == "fr" and line == "28" else
                       21. if language == "fr" and line == "29" else 0.)
            x0, x1 = x0 + x_shift, x1 + x_shift
            divider = divider + x_shift if divider is not None else None
            marker_shift = y_shift
            y0, y1, marker_y = base_y0 + y_shift, base_y1 + y_shift, base_marker_y + marker_shift
            markers = [word for word in words if word[4] == line and abs(word[0] - marker_x) < 1
                       and abs(word[1] - marker_y) < 1.5]
            if len(markers) != 1:
                raise ValueError(f"T2203 PE428MJ line {line} marker occurrence {occurrence} is not unique")
            lower_rule = any(abs(y - y1) < .2 and left <= x0 + .3 and right >= x1 - .3
                             for y, left, right in horizontal)
            divider_rule = (divider is None or any(abs(x - divider) < .2 and top <= y0 + .2
                                                    and bottom >= y1 - .2
                                                    for x, top, bottom in vertical))
            if not lower_rule or not divider_rule:
                raise ValueError(f"T2203 PE428MJ line {line} cell geometry is missing")
            localized_label = dict(source_labels)[line]
            out.append({
                "field_id": f"T2203:{edition_id}:pe428mj-adjustments:line:{line}:{occurrence}:{value_type}",
                "identifier_kind": "line", "printed_identifier": line,
                "section_id": "PE428MJ-adjustments", "occurrence": occurrence,
                "value_type": value_type,
                "description": f"PE428MJ line {line}: {localized_label}.",
                "page_index": 22, "bbox": [x0 + .5, y0 + .5, x1 - .5, y1 - .5],
                "label_bbox": list(map(float, markers[0][:4])),
                "coordinate_space": "pymupdf_page_top_left_points",
                "extraction_method": "t2203-pe428mj-adjustments-page23-v1",
                "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
                "evidence": {"form_section": "PE428MJ Part 4 adjustments",
                             "localized_row_label": localized_label,
                             "cell_rule_y": y1, "cell_x": [x0, x1], "decimal_divider_x": divider,
                             "source_language": language},
            })
        return out


def extract_t2203_pe428_adjustments_rules(
    edition_id: str, language: str, candidates: list[dict[str, Any]],
    related_candidates: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Retain the localized PE428MJ transfers and arithmetic for lines 21–29."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 PE428MJ adjustment rules require an official language")
    source = ({
        "21-source": "Total of amounts from lines 58230, 58360, 58365, and 58500 in the PE column in Part 3 of your Form T2203",
        "21-calculate": "Total of amounts from lines 58230, 58360, 58365, and 58500 in the PE column in Part 3 of your Form T2203 × 9.5% =",
        "22": "Prince Edward Island dividend tax credit from line 13 above",
        "23": "Line 21 plus line 22",
        "25": "Percentage from line 19 above",
        "26": "Line 24 minus line 25",
        "27": "Line 23 multiplied by the percentage from line 26",
        "28": "Line 20 minus line 27 (if negative, enter \"0\")",
        "29": "Unused low-income tax reduction from your spouse or common-law partner: Amount from line 101 of your spouse's or common-law partner's Form PE428 or line 66 of Form PE428MJ in Part 4 of their Form T2203, if any",
        "29-transfer": "If you are claiming an amount on line 29, enter this amount at line 50 and continue at line 51 of the next page. If not, continue at line 30.",
    } if language == "en" else {
        "21-source": "Total des montants selon les lignes 58230, 58360, 58365 et 58500 de la colonne PE de la partie 3 de votre formulaire T2203",
        "21-calculate": "Total des montants selon les lignes 58230, 58360, 58365 et 58500 de la colonne PE de la partie 3 de votre formulaire T2203 × 9,5 % =",
        "22": "Crédit d'impôt de l'Île-du-Prince-Édouard pour dividendes selon la ligne 13 ci-dessus",
        "23": "Lignes 21 plus 22",
        "25": "Pourcentage de la ligne 19 ci-dessus",
        "26": "Ligne 24 moins ligne 25",
        "27": "Ligne 23 multipliée par le pourcentage à la ligne 26",
        "28": "Ligne 20 moins ligne 27 (si négatif, inscrivez « 0 »)",
        "29": "Réduction d'impôt pour les personnes à faible revenu inutilisée par votre époux ou conjoint de fait : Montant de la ligne 101 du formulaire PE428 de votre époux ou conjoint de fait ou de la ligne 66 du formulaire PE428MJ de la partie 4 de son formulaire T2203, s'il y a lieu",
        "29-transfer": "Si vous demandez un montant à la ligne 29, inscrivez-le à la ligne 50 et continuez à la ligne 51 à la page suivante. Sinon, continuez à la ligne 30.",
    })
    by_key = {(candidate["printed_identifier"], candidate["occurrence"]): candidate["field_id"]
              for candidate in candidates}
    pool = related_candidates if related_candidates is not None else candidates
    part3_inputs = []
    for line in ("58230", "58360", "58365", "58500"):
        matches = [candidate["field_id"] for candidate in pool
                   if candidate.get("printed_identifier") == line
                   and candidate.get("evidence", {}).get("jurisdiction_code") == "PE"]
        if len(matches) != 1:
            raise ValueError(f"T2203 PE line {line} source field is not unique")
        part3_inputs.append(matches[0])
    rules: list[dict[str, Any]] = []
    def add(key: str, text_key: str, inputs: list[str], outputs: list[str], constants: list[str] | None = None) -> None:
        rules.append({
            "rule_id": f"T2203:{edition_id}:pe428mj-adjustments:{key}",
            "rule_kind": "calculation_instruction", "rule_text": source[text_key],
            "logic_status": "written_only", "extraction_method": "t2203-pe428mj-adjustments-page23-v1",
            "source_page_index": 22, "input_field_ids": inputs, "output_field_ids": outputs,
            "evidence": {"localized_source_text": source[text_key], "fixed_constants": constants or []},
        })
    add("line21-source", "21-source", part3_inputs, [by_key[("21", 0)]])
    add("line21-rate", "21-calculate", [by_key[("21", 0)]], [by_key[("21", 1)]],
        ["9.5%" if language == "en" else "9,5 %"])
    add("line22-source", "22", [], [by_key[("22", 0)]])
    add("line23-sum", "23", [by_key[("21", 1)], by_key[("22", 0)]], [by_key[("23", 0)]])
    add("line25-source", "25", [], [by_key[("25", 0)]])
    add("line26-difference", "26", [by_key[("25", 0)]], [by_key[("26", 0)]],
        ["100%" if language == "en" else "100 %"])
    add("line27-adjustment", "27", [by_key[("23", 0)], by_key[("26", 0)]], [by_key[("27", 0)]])
    add("line28-adjusted-tax", "28", [by_key[("27", 0)]], [by_key[("28", 0)]])
    add("line29-spouse-source", "29", [], [by_key[("29", 0)]])
    add("line29-transfer", "29-transfer", [by_key[("29", 0)]], [])
    return rules


def extract_t2203_part3_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract three fully bounded amount rows from T2203 Part 3, page 5."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 Part 3 extraction requires an official language")
    rows = {
        "58080": ("Amount from line 58080 on worksheet" if language == "en"
                  else "Montant de la feuille de travail pour la ligne 58080"),
        "58120": ("Amount from line 58120 on worksheet" if language == "en"
                  else "Montant de la feuille de travail pour la ligne 58120"),
        "58160": ("Amount from line 58160 on worksheet" if language == "en"
                  else "Montant de la feuille de travail pour la ligne 58160"),
        "58240": ("Amount from line 30800 of your return" if language == "en"
                  else "Montant de la ligne 30800 de votre déclaration"),
        "58280": ("Amount from line 31000 of your return" if language == "en"
                  else "Montant de la ligne 31000 de votre déclaration"),
        "58300": ("Amount from line 31200 of your return" if language == "en"
                  else "Montant de la ligne 31200 de votre déclaration"),
        "58305": ("Amount from line 31217 of your return" if language == "en"
                  else "Montant de la ligne 31217 de votre déclaration"),
        "58400": ("Amount from line 58400 on worksheet" if language == "en"
                  else "Montant de la feuille de travail pour la ligne 58400"),
        "58200": ("Amount from line 58200 on worksheet" if language == "en"
                  else "Montant de la feuille de travail pour la ligne 58200"),
        "58440": ("Amount from line 58440 on worksheet" if language == "en"
                  else "Montant de la feuille de travail pour la ligne 58440"),
        "58480": ("Amount from line 58480 on worksheet" if language == "en"
                  else "Montant de la feuille de travail pour la ligne 58480"),
        ("ME" if language == "en" else "FM"): ("Amount from line ME on worksheet" if language == "en"
               else "Montant de la feuille de travail pour la ligne FM"),
        "58520": ("Amount from line 31900 of your return" if language == "en"
                  else "Montant de la ligne 31900 de votre déclaration"),
        "58560": ("Amount from Schedule (S11) or (S11)MJ" if language == "en"
                  else "Montant de l'annexe (S11) ou (S11)MJ"),
        "58600": ("Total provincial amounts designated to you by a student" if language == "en"
                  else "Total des montants provinciaux désignés à vous par un étudiant"),
        "58640": ("Amount from Schedule (S2)MJ" if language == "en"
                  else "Montant de l'annexe (S2)MJ"),
        "58729": ("Amount from line 58729 on worksheet" if language == "en"
                  else "Montant de la feuille de travail pour la ligne 58729"),
        "58315": ("Volunteer firefighters' amount" if language == "en"
                  else "Montant pour les pompiers volontaires"),
        "58316": ("Search and rescue volunteers' amount" if language == "en"
                  else "Montant pour les volontaires en recherche et sauvetage"),
        "58320": ("Amount from line 21400 of your return" if language == "en"
                  else "Montant de la ligne 21400 de votre déclaration"),
        "58330": ("Adoption expenses" if language == "en" else "Frais d'adoption"),
    }
    nl_only_rows = {"58315", "58316", "58320", "58330"}
    jurisdictions = (
        ("NL", 300.0, 396.0, 378.0,
         "Newfoundland and Labrador" if language == "en" else "Terre-Neuve-et-Labrador"),
        ("PE", 396.0, 492.0, 474.0,
         "Prince Edward Island" if language == "en" else "Île-du-Prince-Édouard"),
        ("NS", 492.0, 588.0, 570.0,
         "Nova Scotia" if language == "en" else "Nouvelle-Écosse"),
    )
    with pymupdf.open(stream=pdf_bytes, filetype="pdf") as document:
        if len(document) < 5:
            raise ValueError("T2203 Part 3 page is missing")
        page = document[4]
        normalized = " ".join(page.get_text("text").split())
        marker = ("Part 3 – Provincial and territorial non-refundable tax credits (NL, PE, and NS)"
                  if language == "en" else
                  "Partie 3 – Crédits d'impôt non remboursables provinciaux et territoriaux (NL, PE et NS)")
        if marker not in normalized:
            raise ValueError("T2203 Part 3 heading does not match the selected language")
        words = page.get_text("words")
        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []
        for drawing in page.get_drawings():
            for item in drawing["items"]:
                if item[0] != "l":
                    continue
                start, end = item[1], item[2]
                if abs(start.y - end.y) < 0.1:
                    horizontal.append((float(start.y), min(float(start.x), float(end.x)), max(float(start.x), float(end.x))))
                elif abs(start.x - end.x) < 0.1:
                    vertical.append((float(start.x), min(float(start.y), float(end.y)), max(float(start.y), float(end.y))))

        candidates: list[dict[str, Any]] = []
        for code, expected_label in rows.items():
            labels = [word for word in words if word[4] == code and word[0] > 250]
            if len(labels) != 1:
                raise ValueError(f"T2203 Part 3 row code {code} is not unique")
            label_bbox = tuple(float(value) for value in labels[0][:4])
            center_y = (label_bbox[1] + label_bbox[3]) / 2
            matching_rows = []
            for y, left, right in horizontal:
                if abs(y-center_y) > 18 or left > 340.0 or right < 395.5:
                    continue
                dividers = [(x, y0, y1) for x, y0, y1 in vertical
                            if abs(x-378.0) < 0.6 and y0-0.6 <= center_y <= y1+0.6]
                if len(dividers) == 1:
                    matching_rows.append(dividers[0])
            unique_rows = {(round(top, 2), round(bottom, 2)) for _, top, bottom in matching_rows}
            if len(unique_rows) != 1:
                raise ValueError(f"T2203 Part 3 row {code} does not have unique grid bounds")
            row_top, row_bottom = next(iter(unique_rows))
            row_label = " ".join(page.get_textbox(
                pymupdf.Rect(24, row_top, 326, row_bottom),
            ).split())
            if expected_label.casefold() not in row_label.casefold():
                raise ValueError(f"T2203 Part 3 source description for line {code} is missing")

            for column, (jurisdiction_code, col_left, col_right, divider, jurisdiction) in enumerate(jurisdictions, 1):
                if code in nl_only_rows and jurisdiction_code != "NL":
                    continue
                header_text = " ".join(page.get_textbox(
                    pymupdf.Rect(col_left, 90, col_right, 129),
                ).split())
                normalized_header = re.sub(r"-\s+", "-", header_text).casefold()
                if (jurisdiction.casefold() not in normalized_header
                        or f"({jurisdiction_code})" not in header_text):
                    raise ValueError(f"T2203 Part 3 column {jurisdiction_code} heading is not verified")
                divider_segments = [(x, y0, y1) for x, y0, y1 in vertical
                                    if abs(x-divider) < 0.6 and abs(y0-row_top) < 0.6
                                    and abs(y1-row_bottom) < 0.6]
                if len(divider_segments) != 1:
                    raise ValueError(f"T2203 Part 3 line {code} column {jurisdiction_code} has no cents divider")
                # A printed plus sign occupies the first 12 points of each
                # subtotal cell; the fillable amount area starts after it.
                cell_left, cell_right = col_left + 38.75, col_right
                if not any(abs(y-row_bottom) < 0.6 and left <= cell_left+0.5 and right >= cell_right-0.5
                           for y, left, right in horizontal):
                    raise ValueError(f"T2203 Part 3 line {code} column {jurisdiction_code} has no lower cell boundary")
                canonical_code = "ME" if code == "FM" else code
                field_id = f"T2203:{edition_id}:line_column:{canonical_code}.{column}:0:decimal"
                part_label = "Part 3" if language == "en" else "Partie 3"
                line_label = "line" if language == "en" else "ligne"
                jurisdiction_label = "Jurisdiction" if language == "en" else "Administration"
                description_source = row_label if code in nl_only_rows else expected_label
                description = (
                    f"{part_label}, {line_label} {code}: {description_source}. "
                    f"{jurisdiction_label}: {jurisdiction} ({jurisdiction_code})."
                )
                candidates.append({
                    "field_id": field_id, "identifier_kind": "line_column", "printed_identifier": code,
                    "occurrence": 0, "value_type": "decimal", "description": description,
                    "page_index": 4,
                    "bbox": [cell_left+0.5, row_top+0.5, cell_right-0.5, row_bottom-0.5],
                    "label_bbox": list(label_bbox), "coordinate_space": "pymupdf_page_top_left_points",
                    "extraction_method": "t2203-part3-row-grid-v1",
                    "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
                    "evidence": {"source_row_label": row_label, "source_row_bbox": [24, row_top, 326, row_bottom],
                                 "jurisdiction_heading": header_text,
                                 "jurisdiction_heading_bbox": [col_left, 90, col_right, 129],
                                 "row_code_bbox": list(label_bbox), "row_top_rule_y": row_top,
                                 "row_bottom_rule_y": row_bottom, "cell_border_x": [cell_left, cell_right],
                                 "decimal_divider_x": divider, "source_page_index": 4},
                })
        expected_count = (len(rows) - len(nl_only_rows)) * len(jurisdictions) + len(nl_only_rows)
        if len(candidates) != expected_count:
            raise ValueError("T2203 Part 3 extraction did not produce every expected amount cell")
        return candidates


def extract_t2203_month_count_candidate(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Extract the month count and jurisdiction cells for the Part 3 young-children amount."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 month-count extraction requires an official language")
    with pymupdf.open(stream=pdf_bytes, filetype="pdf") as document:
        if len(document) < 5:
            raise ValueError("T2203 Part 3 page is missing")
        page = document[4]
        words = page.get_text("words")
        phrase = ["Number", "of", "months"] if language == "en" else ["Nombre", "de", "mois"]
        phrases = []
        for start, word in enumerate(words):
            if word[4] == phrase[0] and [item[4] for item in words[start:start + len(phrase)]] == phrase:
                phrases.append(words[start:start + len(phrase)])
        codes = [word for word in words if word[4] == "58229" and word[0] > 170]
        result_codes = [word for word in words if word[4] == "58230" and word[0] > 260]
        if len(phrases) != 1 or len(codes) != 1 or len(result_codes) != 1:
            raise ValueError("T2203 Part 3 month-count labels are not unique")
        phrase_words = phrases[0]
        code, result_code = codes[0], result_codes[0]
        if abs((phrase_words[0][1] + phrase_words[-1][3]) / 2 - (code[1] + code[3]) / 2) > 2:
            raise ValueError("T2203 Part 3 month-count label does not align with line 58229")
        if abs((code[1] + code[3]) / 2 - (result_code[1] + result_code[3]) / 2) > 2:
            raise ValueError("T2203 Part 3 month-count and amount lines do not align")
        lower_rule_y = float(code[3])
        x0 = float(phrase_words[-1][2]) + 7.0
        x1 = float(code[0]) - 2.0
        horizontal_rules = []
        for drawing in page.get_drawings():
            for item in drawing["items"]:
                if item[0] == "l":
                    start, end = item[1], item[2]
                    left, right = sorted((float(start.x), float(end.x)))
                    if (abs(start.y - end.y) < 0.1 and abs(float(start.y) - lower_rule_y) < 0.6
                            and left <= x0 and right >= x1):
                        horizontal_rules.append((left, right))
        if len(horizontal_rules) != 1:
            raise ValueError("T2203 Part 3 month-count input has no unique printed lower rule")
        y0 = float(code[1]) - 1.1
        y1 = lower_rule_y - 0.5
        if x1 <= x0 or y1 <= y0:
            raise ValueError("T2203 Part 3 month-count input region is invalid")
        part_label = "Part 3" if language == "en" else "Partie 3"
        line_label = "line" if language == "en" else "ligne"
        description = (
            f"{part_label}, {line_label} 58229: "
            + ("Number of months for the young children amount." if language == "en"
               else "Nombre de mois pour le montant pour jeunes enfants.")
        )
        count_id = f"T2203:{edition_id}:line:58229:0:integer"
        candidates = [{
            "field_id": count_id,
            "identifier_kind": "line", "printed_identifier": "58229", "occurrence": 0,
            "value_type": "integer", "description": description, "page_index": 4,
            "bbox": [x0, y0, x1, y1],
            "label_bbox": [float(phrase_words[0][0]) - 1, float(phrase_words[0][1]) - 1,
                           float(code[2]) + 1, lower_rule_y + 0.5],
            "coordinate_space": "pymupdf_page_top_left_points",
            "extraction_method": "t2203-part3-month-count-v1",
            "status": "geometry_candidate_review_required",
            "evidence": {"source_label": " ".join(phrase), "row_code_bbox": list(code[:4]),
                         "amount_line_code_bbox": list(result_code[:4]),
                         "lower_rule_y": lower_rule_y, "value_region_x": [x0, x1]},
        }]
        jurisdiction_cells = (
            ("PE", 434.8, 492.5, "Prince Edward Island" if language == "en" else "Île-du-Prince-Édouard"),
            ("NS", 530.8, 588.5, "Nova Scotia" if language == "en" else "Nouvelle-Écosse"),
        )
        plus_words = [word for word in words if word[4] == "+"
                      and lower_rule_y - 15 <= word[1] <= lower_rule_y - 10
                      and 400 <= word[0] <= 530]
        if len(plus_words) != 2:
            raise ValueError("T2203 Part 3 young-children jurisdiction cells are not uniquely marked")
        cell_candidates = []
        y0 = float(phrase_words[0][1]) - 1.0
        y1 = lower_rule_y - 0.5
        for column, (jurisdiction_code, left, right, jurisdiction) in enumerate(jurisdiction_cells, 2):
            boundary_rules = []
            for drawing in page.get_drawings():
                for item in drawing["items"]:
                    if item[0] == "l":
                        start, end = item[1], item[2]
                        rule_left, rule_right = sorted((float(start.x), float(end.x)))
                        if (abs(start.y - end.y) < 0.1
                                and abs(float(start.y) - lower_rule_y) < 0.6
                                and abs(rule_left - left) < 0.6 and abs(rule_right - right) < 0.6):
                            boundary_rules.append((rule_left, rule_right))
            if len(boundary_rules) != 1:
                raise ValueError(f"T2203 Part 3 line 58230 {jurisdiction_code} cell has no unique lower rule")
            plus = [word for word in plus_words if abs((word[0] + word[2]) / 2 - (left - 4.5)) < 3]
            if len(plus) != 1 or plus[0][0] >= left or plus[0][2] > left + 1.0:
                raise ValueError(f"T2203 Part 3 line 58230 {jurisdiction_code} cell plus sign is not verified")
            field_id = f"T2203:{edition_id}:line_column:58230.{column}:0:integer"
            value_x0 = float(plus[0][2]) + 0.5
            part_label = "Part 3" if language == "en" else "Partie 3"
            line_label = "line" if language == "en" else "ligne"
            jurisdiction_label = "Jurisdiction" if language == "en" else "Administration"
            cell_candidates.append({
                "field_id": field_id, "identifier_kind": "line_column", "printed_identifier": "58230",
                "occurrence": 0, "value_type": "integer",
                "description": f"{part_label}, {line_label} 58230: "
                    + ("Young children amount." if language == "en" else "Montant pour jeunes enfants.")
                    + f" {jurisdiction_label}: {jurisdiction} ({jurisdiction_code}).",
                "page_index": 4, "bbox": [value_x0, y0, right - 0.5, y1],
                "label_bbox": [float(phrase_words[0][0]) - 1, float(phrase_words[0][1]) - 1,
                               float(result_code[2]) + 1, lower_rule_y + 0.5],
                "coordinate_space": "pymupdf_page_top_left_points",
                "extraction_method": "t2203-part3-young-children-v1",
                "status": "geometry_candidate_review_required",
                "evidence": {"source_label": " ".join(phrase), "row_code_bbox": list(result_code[:4]),
                             "jurisdiction_code": jurisdiction_code, "jurisdiction": jurisdiction,
                             "printed_plus_bbox": list(plus[0][:4]), "lower_rule_y": lower_rule_y,
                             "cell_rule_x": [left, right], "value_region_x": [value_x0, right - 0.5]},
            })
        candidates.extend(cell_candidates)
        localized_rule = (
            "Number of months × $100 = 58230" if language == "en"
            else "Nombre de mois × 100 $ = 58230"
        )
        rule = {
            "rule_id": f"T2203:{edition_id}:part3:young-children-amount",
            "rule_kind": "calculation", "rule_text": localized_rule,
            "logic_status": "written_only", "extraction_method": "t2203-part3-young-children-v1",
            "source_page_index": 4, "input_field_ids": [count_id],
            "output_field_ids": [candidate["field_id"] for candidate in cell_candidates],
            "evidence": {"source_text": localized_rule, "row_code_bbox": list(result_code[:4])},
        }
        return candidates, [rule]


def extract_t2203_pe428_young_children_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map the bilingual PE428MJ child-detail grid and its eligible-month total."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 PE young-children extraction requires an official language")
    with pymupdf.open(stream=pdf_bytes, filetype="pdf") as document:
        if len(document) < 23:
            raise ValueError("T2203 PE428MJ page 23 is missing")
        page = document[22]
        words = page.get_text("words")
        if language == "en":
            anchors = [
                ("name", "Child's", [116.2, 530.0, 145.8, 539.0]),
                ("relationship", "Relationship", [279.2, 530.0, 333.3, 539.0]),
                ("birth_year", "Year", [389.1, 535.5, 405.9, 543.5]),
                ("birth_month", "Month", [426.9, 535.5, 449.1, 543.5]),
                ("birth_day", "Day", [471.4, 535.5, 485.6, 543.5]),
                ("eligible_months", "Number", [520.5, 524.0, 554.5, 533.0]),
            ]
            rows = [(546.0, 558.0), (558.0, 570.0), (570.0, 582.0)]
            total_row = (582.0, 594.0)
            columns = {
                "name": (24.0, 264.0), "relationship": (264.0, 378.0),
                "birth_year": (378.0, 417.0), "birth_month": (417.0, 459.0),
                "birth_day": (459.0, 498.0),
            }
            month_columns = [(498.0, 588.0), (510.0, 588.0), (510.0, 588.0)]
            total_column = (510.0, 588.0)
            plus_x = 498.0
            section_label = "Details of amount for young children"
        else:
            anchors = [
                ("name", "Nom", [108.9, 560.0, 128.9, 569.0]),
                ("relationship", "Lien", [284.7, 555.0, 303.2, 564.0]),
                ("birth_year", "Année", [385.9, 565.5, 409.1, 573.5]),
                ("birth_month", "Mois", [429.6, 565.5, 446.4, 573.5]),
                ("birth_day", "Jour", [466.2, 565.5, 481.8, 573.5]),
                ("eligible_months", "Nombre", [504.7, 555.0, 538.7, 564.0]),
            ]
            rows = [(576.0, 588.0), (588.0, 600.0), (600.0, 612.0)]
            total_row = (612.0, 624.0)
            columns = {
                "name": (24.0, 261.0), "relationship": (261.0, 375.0),
                "birth_year": (375.0, 420.0), "birth_month": (420.0, 456.0),
                "birth_day": (456.0, 492.0),
            }
            month_columns = [(492.0, 588.0), (504.0, 588.0), (504.0, 588.0)]
            total_column = (504.0, 588.0)
            plus_x = 492.0
            section_label = "Détails sur le montant pour jeunes enfants"

        page_text = " ".join(page.get_text("text").split())
        if section_label.casefold() not in page_text.casefold():
            raise ValueError("T2203 PE young-children section label is missing")
        for _, anchor, bbox in anchors:
            rect = pymupdf.Rect(*bbox)
            if anchor not in " ".join(page.get_textbox(rect).split()):
                raise ValueError(f"T2203 PE child-grid header {anchor!r} is not at its pinned location")

        # Confirm the two operator columns and each row's printed bottom rule.
        plus_words = [word for word in words if word[4] == "+"
                      and abs((word[0] + word[2]) / 2 - (plus_x + 6.0)) < 1.5]
        if len(plus_words) != 2:
            raise ValueError("T2203 PE child-grid plus signs are not uniquely located")
        if language == "en":
            equals_words = [word for word in words if word[4] == "=" and 497 < word[0] < 511
                            and 582 <= word[1] <= 594]
            if len(equals_words) != 1:
                raise ValueError("T2203 PE child-grid total equals sign is not uniquely located")
        else:
            equals_words = [word for word in words if word[4] == "=" and 491 < word[0] < 505
                            and 612 <= word[1] <= 624]
            if len(equals_words) != 1:
                raise ValueError("T2203 PE child-grid total equals sign is not uniquely located")

        localized = {key: anchor for key, anchor, _ in anchors}
        headers = {key: bbox for key, _, bbox in anchors}
        fields: list[dict[str, Any]] = []
        for row_index, (top, bottom) in enumerate(rows, 1):
            row_specs = [
                ("name", "text", columns["name"]),
                ("relationship", "text", columns["relationship"]),
                ("birth_year", "integer", columns["birth_year"]),
                ("birth_month", "integer", columns["birth_month"]),
                ("birth_day", "integer", columns["birth_day"]),
                ("eligible_months", "integer", month_columns[row_index - 1]),
            ]
            for column_name, value_type, (left, right) in row_specs:
                field_id = f"T2203:{edition_id}:pe428mj:child:{row_index}:{column_name}:{value_type}"
                if column_name == "eligible_months":
                    description = (
                        f"PE428MJ, child {row_index}: number of months eligible for the young children amount."
                        if language == "en" else
                        f"PE428MJ, enfant {row_index} : nombre de mois admissibles au montant pour jeunes enfants."
                    )
                elif column_name == "name":
                    description = (f"PE428MJ, child {row_index}: child's name." if language == "en"
                                   else f"PE428MJ, enfant {row_index} : nom de l'enfant.")
                elif column_name == "relationship":
                    description = (f"PE428MJ, child {row_index}: relationship to you." if language == "en"
                                   else f"PE428MJ, enfant {row_index} : lien de parenté avec vous.")
                else:
                    description = (f"PE428MJ, child {row_index}: date of birth {column_name.removeprefix('birth_')}."
                                   if language == "en" else
                                   f"PE428MJ, enfant {row_index} : date de naissance, {localized[column_name].lower()}.")
                fields.append({
                    "field_id": field_id, "identifier_kind": "field_key", "printed_identifier": None,
                    "occurrence": 0, "value_type": value_type, "description": description,
                    "page_index": 22, "bbox": [left + 0.5, top + 0.5, right - 0.5, bottom - 0.5],
                    "label_bbox": headers[column_name],
                    "coordinate_space": "pymupdf_page_top_left_points",
                    "extraction_method": "t2203-pe428mj-young-children-v1",
                    "status": "geometry_candidate_review_required",
                    "evidence": {"anchor_text": localized[column_name], "child_index": row_index,
                                 "child_column": column_name, "row_bbox": [left, top, right, bottom],
                                 "source_page_index": 22},
                })

        left, right = total_column
        top, bottom = total_row
        total_id = f"T2203:{edition_id}:pe428mj:young_children_total_months:integer"
        fields.append({
            "field_id": total_id, "identifier_kind": "field_key", "printed_identifier": None,
            "occurrence": 0, "value_type": "integer",
            "description": ("PE428MJ: total eligible months for the young children amount; transfer to Part 3 line 58229."
                           if language == "en" else
                           "PE428MJ : nombre total de mois admissibles au montant pour jeunes enfants; reportez à la ligne 58229 de la partie 3."),
            "page_index": 22, "bbox": [left + 0.5, top + 0.5, right - 0.5, bottom - 0.5],
            "label_bbox": headers["eligible_months"],
            "coordinate_space": "pymupdf_page_top_left_points",
            "extraction_method": "t2203-pe428mj-young-children-v1",
            "status": "geometry_candidate_review_required",
            "evidence": {"anchor_text": localized["eligible_months"], "child_column": "total_months",
                         "row_bbox": [left, top, right, bottom], "printed_equals_bbox": list(equals_words[0][:4]),
                         "source_page_index": 22},
        })
        if len(fields) != 19 or len({field["field_id"] for field in fields}) != 19:
            raise ValueError("T2203 PE child-grid extraction did not produce all 19 unique fields")
        return fields


def extract_t2203_pe428_young_children_rules(
    edition_id: str, language: str, candidates: Sequence[Mapping[str, Any]],
    related_candidates: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve child-month summation and transfer instructions as written-only rules."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 PE young-children rules require an official language")
    total = next((field for field in candidates
                  if field.get("evidence", {}).get("child_column") == "total_months"), None)
    if total is None:
        raise ValueError("T2203 PE child-grid total-months candidate is missing")
    count = next((field for field in related_candidates
                  if field.get("printed_identifier") == "58229" and field.get("value_type") == "integer"), None)
    if count is None:
        raise ValueError("T2203 Part 3 line 58229 input for the PE child-grid total is missing")
    month_fields = [field for field in candidates
                    if field.get("evidence", {}).get("child_column") == "eligible_months"]
    if len(month_fields) != 3:
        raise ValueError("T2203 PE child-grid eligible-month inputs are incomplete")
    return [
        {"rule_id": f"T2203:{edition_id}:pe428mj:young-children-month-total",
         "rule_kind": "calculation",
         "rule_text": ("Add the eligible months for each child; enter the total below."
                       if language == "en" else
                       "Additionnez les mois admissibles pour chaque enfant; inscrivez le total ci-dessous."),
         "logic_status": "written_only", "extraction_method": "t2203-pe428mj-young-children-v1",
         "source_page_index": 22,
         "input_field_ids": [field["field_id"] for field in month_fields],
         "output_field_ids": [total["field_id"]],
         "evidence": {"source_text": ("Add the eligible months for each child; enter the total below."
                                       if language == "en" else
                                       "Additionnez les mois admissibles pour chaque enfant; inscrivez le total ci-dessous.")}},
        {"rule_id": f"T2203:{edition_id}:pe428mj:young-children-month-transfer",
         "rule_kind": "transfer", "rule_text": (
             "Enter the total number of months on line 58229 in the PE column in Part 3 of your Form T2203."
             if language == "en" else
             "Inscrivez le nombre total de mois à la ligne 58229 de la colonne PE de la partie 3 de votre formulaire T2203."
         ), "logic_status": "written_only", "extraction_method": "t2203-pe428mj-young-children-v1",
         "source_page_index": 22, "input_field_ids": [total["field_id"]],
         "output_field_ids": [count["field_id"]],
         "evidence": {"source_text": (
             "Enter the total number of months on line 58229 in the PE column in Part 3 of your Form T2203."
             if language == "en" else
             "Inscrivez le nombre total de mois à la ligne 58229 de la colonne PE de la partie 3 de votre formulaire T2203."
         )}},
    ]


def extract_t2203_pe428_low_income_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract writable PE428MJ Part 4 fields on PDF page 24 (lines 36–66)."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 PE low-income extraction requires an official language")
    with pymupdf.open(stream=pdf_bytes, filetype="pdf") as document:
        if len(document) < 24:
            raise ValueError("T2203 PE428MJ Part 4 page is missing")
        page = document[23]
        page_text = " ".join(page.get_text("text").split())
        marker_phrase = ("Unused low-income tax reduction that your spouse or common-law partner can claim"
                         if language == "en" else
                         "Réduction d'impôt pour les personnes à faible revenu inutilisée que votre époux ou conjoint de fait peut demander")
        if marker_phrase.casefold() not in page_text.casefold():
            raise ValueError("T2203 PE428MJ Part 4 heading does not match the selected language")

        # (field key, identifier kind, printed id, anchor x-range, cell x-range,
        #  cents divider, value type, description)
        raw_specs = [
            ("line36", "line", "36", (570, 600), (488.8, 570.5), 552.0, "decimal",
             "Amount from line 28 from the previous page" if language == "en" else "Montant de la ligne 28 de la page précédente"),
            ("line37", "box", "63370", (350, 390), (380.8, 462.5), 444.0, "decimal",
             "Basic reduction; claim $350" if language == "en" else "Réduction de base; inscrivez 350 $"),
            ("line38", "box", "63380", (350, 390), (392.8, 462.5), 444.0, "decimal",
             "Age reduction for self; claim $250" if language == "en" else "Réduction en raison de l'âge pour soi-même; inscrivez 250 $"),
            ("line39", "box", "63390", (350, 390), (392.8, 462.5), 444.0, "decimal",
             "Reduction for spouse or common-law partner; claim $350" if language == "en" else "Réduction pour époux ou conjoint de fait; inscrivez 350 $"),
            ("line40", "box", "63400", (350, 390), (392.8, 462.5), 444.0, "decimal",
             "Age reduction for spouse or common-law partner; claim $250" if language == "en" else "Réduction en raison de l'âge pour époux ou conjoint de fait; inscrivez 250 $"),
            ("line41", "box", "63410", (350, 390), (392.8, 462.5), 444.0, "decimal",
             "Reduction for an eligible dependant; claim $350" if language == "en" else "Réduction pour une personne à charge admissible; inscrivez 350 $"),
            ("line42_count", "box", "60999", (245, 275), (272.8, 303.3), None, "integer",
             "Number of dependent children, excluding a child claimed on line 63410" if language == "en" else "Nombre d'enfants à charge, sans inclure un enfant demandé à la ligne 63410"),
            ("line42", "line", "42", (460, 480), (392.8, 462.5), 444.0, "decimal",
             "Dependent-child reduction at $300 per child" if language == "en" else "Réduction pour enfants à charge de 300 $ par enfant"),
            ("line43", "line", "43", (460, 480), (392.8, 462.5), 444.0, "decimal",
             "Total of lines 37 to 42" if language == "en" else "Total des lignes 37 à 42"),
            ("line44", "line", "44", (350, 380), (272.8, 354.3), 336.0, "decimal",
             "Adjusted family income from line 35 of the previous page" if language == "en" else "Revenu familial rajusté; montant de la ligne 35 de la page précédente"),
            ("line46", "line", "46", (350, 380), (284.8, 354.5), 336.0, "decimal",
             "Line 44 minus line 45" if language == "en" else "Ligne 44 moins ligne 45"),
            ("line48", "line", "48", (460, 480), (392.8, 462.5), 444.0, "decimal",
             "Line 46 multiplied by the percentage from line 47" if language == "en" else "Ligne 46 multipliée par le pourcentage de la ligne 47"),
            ("line49", "line", "49", (460, 480), (392.8, 462.5), 444.0, "decimal",
             "Line 43 minus line 48" if language == "en" else "Ligne 43 moins ligne 48"),
            ("line50", "line", "50", (460, 480), (380.8, 462.5), 444.0, "decimal",
             "Amount from line 29 or line 49, whichever applies" if language == "en" else "Montant de la ligne 29 ou de la ligne 49, selon le cas"),
            ("line51", "line", "51", (460, 480), (392.8, 453.5), None, "percentage",
             "Percentage from line 19" if language == "en" else "Pourcentage de la ligne 19"),
            ("line52", "line", "52", (570, 600), (500.8, 570.5), 552.0, "decimal",
             "Prince Edward Island low-income tax reduction" if language == "en" else "Réduction d'impôt de l'Île-du-Prince-Édouard pour les personnes à faible revenu"),
            ("line53", "line", "53", (570, 600), (500.8, 570.5), 552.0, "decimal",
             "Line 36 minus line 52" if language == "en" else "Ligne 36 moins ligne 52"),
            ("line54", "line", "54", (570, 600), (500.8, 570.5), 552.0, "decimal",
             "Provincial foreign tax credit from Form T2036" if language == "en" else "Crédit provincial pour impôt étranger du formulaire T2036"),
            ("line55", "line", "55", (570, 600), (500.8, 570.5), 552.0, "decimal",
             "Line 53 minus line 54" if language == "en" else "Ligne 53 moins ligne 54"),
            ("line56", "box", "63420", (350, 390), (380.8, 462.5), 444.0, "decimal",
             "Prince Edward Island political contributions made in 2025" if language == "en" else "Contributions politiques de l'Île-du-Prince-Édouard versées en 2025"),
            ("line57", "line", "57", (570, 600), (500.8, 570.5), 552.0, "decimal",
             "Prince Edward Island political contribution tax credit from Worksheet PE428MJ" if language == "en" else "Crédit d'impôt de l'Île-du-Prince-Édouard pour contributions politiques selon la feuille de travail PE428MJ"),
            ("line58", "line", "58", (570, 600), (500.8, 570.5), 552.0, "decimal",
             "Line 55 minus line 57" if language == "en" else "Ligne 55 moins ligne 57"),
            ("line59", "box", "63500", (350, 390), (380.8, 462.5), 444.0, "decimal",
             "Equity tax credit from Certificate PE-ETC" if language == "en" else "Crédit d'impôt pour capital de risque selon le certificat PE-ETC"),
            ("line60", "line", "60", (460, 480), (392.8, 462.5), 444.0, "decimal",
             "Unused Prince Edward Island equity tax credit from the most recent notice of assessment or reassessment" if language == "en" else "Crédit d'impôt pour capital de risque de l'Île-du-Prince-Édouard inutilisé selon le dernier avis de cotisation ou de nouvelle cotisation"),
            ("line61", "line", "61", (570, 600), (500.8, 570.5), 552.0, "decimal",
             "Line 59 plus line 60, maximum $7,000" if language == "en" else "Ligne 59 plus ligne 60, maximum 7 000 $"),
            ("line62", "line", "62", (570, 600), (500.8, 570.5), 552.0, "decimal",
             "Prince Edward Island tax" if language == "en" else "Impôt de l'Île-du-Prince-Édouard"),
            ("line63", "box", "63510", (460, 500), (488.8, 570.5), 552.0, "decimal",
             "Prince Edward Island volunteer firefighter and search and rescue personnel tax credit; maximum $1,000" if language == "en" else "Crédit d'impôt de l'Île-du-Prince-Édouard pour pompiers volontaires et bénévoles en recherche et sauvetage; maximum 1 000 $"),
            ("line64", "line", "64", (560, 600), (488.8, 570.5), 552.0, "decimal",
             "Amount from line 49 above" if language == "en" else "Montant de la ligne 49 ci-dessus"),
            ("line65", "line", "65", (560, 600), (500.8, 570.5), 552.0, "decimal",
             "Amount from line 36 above" if language == "en" else "Montant de la ligne 36 ci-dessus"),
            ("line66", "line", "66", (560, 600), (500.8, 570.5), 552.0, "decimal",
             "Unused amount: line 64 minus line 65" if language == "en" else "Montant inutilisé : ligne 64 moins ligne 65"),
        ]
        words = page.get_text("words")
        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []
        for drawing in page.get_drawings():
            for item in drawing["items"]:
                if item[0] == "l":
                    start, end = item[1], item[2]
                    if abs(start.y - end.y) < 0.1:
                        horizontal.append((float(start.y), *sorted((float(start.x), float(end.x)))))
                    elif abs(start.x - end.x) < 0.1:
                        vertical.append((float(start.x), *sorted((float(start.y), float(end.y)))))
                elif item[0] == "re":
                    rect = item[1]
                    horizontal.extend(((float(rect.y0), float(rect.x0), float(rect.x1)),
                                       (float(rect.y1), float(rect.x0), float(rect.x1))))

        fields: list[dict[str, Any]] = []
        for key, kind, printed_id, anchor_x, (left, right), divider, value_type, desc in raw_specs:
            rule_left, rule_right = ((392.8, 462.5) if key == "line51" else (left, right))
            def bounds_match(x0: float, x1: float) -> bool:
                if key == "line51":
                    return 378.0 <= x0 <= rule_left + 0.7 and x1 >= rule_right - 0.7
                if key == "line62":
                    return 488.0 <= x0 <= rule_left + 0.7 and x1 >= rule_right - 0.7
                return abs(x0 - rule_left) < 0.7 and abs(x1 - rule_right) < 0.7
            if kind == "box":
                anchor_words = [word for word in words if word[4] == printed_id
                                and anchor_x[0] <= word[0] <= anchor_x[1]]
            else:
                anchor_words = [word for word in words if word[4] == printed_id
                                and anchor_x[0] <= word[0] <= anchor_x[1]]
            if len(anchor_words) != 1:
                raise ValueError(f"T2203 PE428MJ line/box {printed_id} anchor is not unique")
            anchor = anchor_words[0]
            starts_after_anchor = key in {"line60", "line61", "line62"}
            if starts_after_anchor:
                top = float(anchor[3])
                if not any(bounds_match(x0, x1) and abs(y - top) < 0.7
                           for y, x0, x1 in horizontal):
                    raise ValueError(f"T2203 PE428MJ line {printed_id} has no expected upper cell edge")
                bottom_candidates = sorted({y for y, x0, x1 in horizontal
                                            if bounds_match(x0, x1) and top + 9 < y < top + 27})
                if not bottom_candidates:
                    raise ValueError(f"T2203 PE428MJ line {printed_id} has no expected lower cell edge")
                bottom_candidates = [bottom_candidates[0]]
            else:
                bottom_candidates = [y for y, x0, x1 in horizontal
                                     if bounds_match(x0, x1)
                                     and abs(y - float(anchor[3])) < 0.7]
            if len(set(round(y, 2) for y in bottom_candidates)) != 1:
                raise ValueError(f"T2203 PE428MJ line/box {printed_id} has no unique lower cell rule")
            bottom = bottom_candidates[0]
            if not starts_after_anchor:
                top_candidates = sorted({y for y, x0, x1 in horizontal
                                         if bounds_match(x0, x1)
                                         and bottom - 26 < y < bottom - 9}, reverse=True)
                if not top_candidates and divider is not None:
                    top_candidates = sorted({y0 for x, y0, y1 in vertical
                                             if abs(x - divider) < 0.7 and abs(y1 - bottom) < 0.7
                                             and 10 <= bottom - y0 <= 26}, reverse=True)
            if key == "line42_count":
                top = float(anchor[1]) - 2.0
            elif starts_after_anchor:
                top = float(anchor[3])
            elif not top_candidates:
                raise ValueError(f"T2203 PE428MJ line/box {printed_id} has no upper cell rule")
            else:
                top = top_candidates[0]
            if key == "line42_count":
                # The printed box code anchors the count, whose writable region
                # is the short underlined cell immediately to its right.
                if not 10 <= bottom - top <= 15:
                    raise ValueError("T2203 PE dependent-child count cell is not the expected row")
            elif not 10 <= bottom - top <= 26:
                raise ValueError(f"T2203 PE428MJ line/box {printed_id} has an unexpected row height")
            if divider is not None and not (left < divider < right):
                raise ValueError(f"T2203 PE428MJ line/box {printed_id} cents divider is outside its cell")
            field_id = f"T2203:{edition_id}:pe428mj:{kind}:{printed_id}:0:{value_type}"
            line_number = key.removeprefix("line").split("_")[0]
            line_label = "line" if language == "en" else "ligne"
            box_note = f" (box {printed_id})" if language == "en" and kind == "box" else (
                f" (case {printed_id})" if kind == "box" else ""
            )
            fields.append({
                "field_id": field_id, "identifier_kind": kind, "printed_identifier": printed_id,
                "occurrence": 0, "value_type": value_type,
                "description": f"PE428MJ, {line_label} {line_number}{box_note}: {desc}.",
                "page_index": 23,
                "bbox": [left + 0.5, top + 0.5, right - 0.5, bottom - 0.5],
                "decimal_divider_x": divider,
                "label_bbox": [float(anchor[0]) - 1, float(anchor[1]) - 1,
                               float(anchor[2]) + 1, float(anchor[3]) + 1],
                "coordinate_space": "pymupdf_page_top_left_points",
                "extraction_method": "t2203-pe428mj-low-income-v1",
                "status": "geometry_candidate_review_required",
                "evidence": {"anchor_text": printed_id, "candidate_key": key,
                             "row_bbox": [left, top, right, bottom],
                             "row_anchor_bbox": list(anchor[:4]), "source_page_index": 23,
                             "decimal_divider_x": divider},
            })
        if len(fields) != 30 or len({field["field_id"] for field in fields}) != 30:
            raise ValueError("T2203 PE428MJ low-income extraction did not produce all expected fields")
        return fields


def extract_t2203_pe428_low_income_rules(
    edition_id: str, language: str, candidates: Sequence[Mapping[str, Any]],
    related_candidates: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve PE428MJ lines 36–66 calculations and transfers as source text."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 PE low-income rules require an official language")
    by_key = {field.get("evidence", {}).get("candidate_key"): field for field in candidates}

    def required(key: str) -> str:
        if key not in by_key:
            raise ValueError(f"T2203 PE428MJ line {key} candidate is missing")
        return str(by_key[key]["field_id"])

    def related(predicate, label: str) -> str:
        field = next((item for item in related_candidates if predicate(item)), None)
        if field is None:
            raise ValueError(f"T2203 PE428MJ {label} source candidate is missing")
        return str(field["field_id"])

    def rule(suffix: str, text: str, inputs: list[str], outputs: list[str], *,
             condition: str | None = None, target: str | None = None) -> dict[str, Any]:
        return {"rule_id": f"T2203:{edition_id}:pe428mj:low-income:{suffix}",
                "rule_kind": "calculation" if outputs else "transfer",
                "rule_text": text, "logic_status": "written_only",
                "extraction_method": "t2203-pe428mj-low-income-v1", "source_page_index": 23,
                "input_field_ids": inputs, "output_field_ids": outputs,
                "condition_text": condition,
                "evidence": {"source_text": text, "target_description": target}}

    line28_source = related(
        lambda f: f.get("field_id", "").endswith(":pe428mj-adjustments:line:28:0:decimal"),
        "line 28 from the previous page",
    )
    line35_source = related(
        lambda f: f.get("field_id", "").endswith(":pe428mj-family-income:line:35:decimal"),
        "line 35 from the previous page",
    )
    line29_source = related(
        lambda f: f.get("field_id", "").endswith(":pe428mj-adjustments:line:29:0:decimal"),
        "line 29 from the previous page",
    )
    part5_line2 = related(
        lambda f: f.get("page_index") == 12 and f.get("printed_identifier") == "2",
        "Part 5 line 2",
    )
    if language == "en":
        texts = {
            "line36": "Amount from line 28 from the previous page",
            "line42": "Number of dependent children (do not include a child claimed on line 63410) × $300 =",
            "line43": "Add lines 37 to 42.",
            "line44": "Adjusted family income: Amount from line 35 of the previous page",
            "line46": "Line 44 minus line 45 (if negative, enter \"0\")",
            "line48": "Line 46 multiplied by the percentage from line 47",
            "line49": "Line 43 minus line 48 (if negative, enter \"0\")",
            "line50": "Enter whichever applies: amount from line 29 or line 49",
            "line52": "Line 50 multiplied by the percentage from line 51",
            "line53": "Line 36 minus line 52 (if negative, enter \"0\")",
            "line55": "Line 53 minus line 54 (if negative, enter \"0\")",
            "line58": "Line 55 minus line 57 (if negative, enter \"0\")",
            "line61": "Line 59 plus line 60 (maximum $7,000)",
            "line62": "Line 58 minus line 61 (if negative, enter \"0\")",
            "line62_transfer": "Enter this amount on line 2 in Part 5 of your Form T2203.",
            "line63": "Enter this amount on line 47900 of your return.",
            "line64": "Amount from line 49 above",
            "line65": "Amount from line 36 above",
            "line66": "Line 64 minus line 65 (if negative, enter \"0\")",
        }
    else:
        texts = {
            "line36": "Montant de la ligne 28 de la page précédente",
            "line42": "Nombre d'enfants à charge (n'incluez pas un enfant demandé à la ligne 63410) × 300 $ =",
            "line43": "Additionnez les lignes 37 à 42.",
            "line44": "Revenu familial rajusté : Montant de la ligne 35 de la page précédente",
            "line46": "Ligne 44 moins ligne 45 (si négatif, inscrivez « 0 »)",
            "line48": "Ligne 46 multipliée par le pourcentage de la ligne 47",
            "line49": "Ligne 43 moins ligne 48 (si négatif, inscrivez « 0 »)",
            "line50": "Inscrivez, selon le cas : le montant de la ligne 29 ou de la ligne 49",
            "line52": "Ligne 50 multipliée par le pourcentage de la ligne 51",
            "line53": "Ligne 36 moins ligne 52 (si négatif, inscrivez « 0 »)",
            "line55": "Ligne 53 moins ligne 54 (si négatif, inscrivez « 0 »)",
            "line58": "Ligne 55 moins ligne 57 (si négatif, inscrivez « 0 »)",
            "line61": "Ligne 59 plus ligne 60 (maximum 7 000 $)",
            "line62": "Ligne 58 moins ligne 61 (si négatif, inscrivez « 0 »)",
            "line62_transfer": "Inscrivez ce montant à la ligne 2 de la partie 5 de votre formulaire T2203.",
            "line63": "Inscrivez ce montant à la ligne 47900 de votre déclaration.",
            "line64": "Montant de la ligne 49 ci-dessus",
            "line65": "Montant de la ligne 36 ci-dessus",
            "line66": "Ligne 64 moins ligne 65 (si négatif, inscrivez « 0 »)",
        }

    rows = [
        rule("line36-transfer", texts["line36"], [line28_source], [required("line36")]),
        rule("line42-dependent-child-credit", texts["line42"],
             [required("line42_count")], [required("line42")]),
        rule("line43-total", texts["line43"],
             [required(key) for key in ("line37", "line38", "line39", "line40", "line41", "line42")],
             [required("line43")]),
        rule("line44-transfer", texts["line44"], [line35_source], [required("line44")]),
        rule("line46-subtraction", texts["line46"], [required("line44")], [required("line46")],
             condition="Line 45 base amount is a printed constant: $22,650.00." if language == "en"
             else "Le montant de base de la ligne 45 est une constante imprimée : 22 650,00 $ ."),
        rule("line48-rate", texts["line48"], [required("line46")], [required("line48")],
             condition="Line 47 rate is the printed constant 5%." if language == "en"
             else "Le taux de la ligne 47 est la constante imprimée de 5 % ."),
        rule("line49-subtraction", texts["line49"], [required("line43"), required("line48")], [required("line49")]),
        rule("line50-conditional-source", texts["line50"],
             [line29_source, required("line49")], [required("line50")],
             condition="Use line 29 when its spouse amount applies; otherwise use line 49." if language == "en"
             else "Utilisez la ligne 29 lorsque le montant du conjoint s'applique; sinon, utilisez la ligne 49."),
        rule("line52-rate", texts["line52"], [required("line50"), required("line51")], [required("line52")]),
        rule("line53-subtraction", texts["line53"], [required("line36"), required("line52")], [required("line53")]),
        rule("line55-subtraction", texts["line55"], [required("line53"), required("line54")], [required("line55")]),
        rule("line58-subtraction", texts["line58"], [required("line55"), required("line57")], [required("line58")]),
        rule("line61-equity-credit", texts["line61"], [required("line59"), required("line60")], [required("line61")]),
        rule("line62-tax-transfer", texts["line62"], [required("line58"), required("line61")],
             [required("line62")]),
        rule("line62-part5-transfer", texts["line62_transfer"], [required("line62")], [part5_line2],
             target="T2203 Part 5 line 2" if language == "en" else "Ligne 2 de la partie 5 du T2203"),
        rule("line63-return-transfer", texts["line63"], [required("line63")], [],
             target="T1 line 47900"),
        rule("line64-transfer", texts["line64"], [required("line49")], [required("line64")]),
        rule("line65-transfer", texts["line65"], [required("line36")], [required("line65")]),
        rule("line66-unused-amount", texts["line66"], [required("line64"), required("line65")],
             [required("line66")]),
    ]
    return rows


def extract_t2203_pes2mj_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract the twelve spouse-transfer amount cells on PE(S2)MJ page 25."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 PE(S2)MJ extraction requires an official language")
    labels = {
        "1": "Age amount" if language == "en" else "Montant en raison de l'âge",
        "2": "Pension income amount" if language == "en" else "Montant pour revenu de pension",
        "3": "Disability amount" if language == "en" else "Montant pour personnes handicapées",
        "4": "Tuition and education amounts" if language == "en" else "Frais de scolarité et montant relatif aux études",
        "5": "Add lines 1 to 4." if language == "en" else "Additionnez les lignes 1 à 4.",
        "6": "Spouse's or common-law partner's taxable income" if language == "en" else "Revenu imposable de votre époux ou conjoint de fait",
        "7": "Amount from line 58040 of their Form PE428" if language == "en" else "Montant de la ligne 58040 de son formulaire PE428",
        "8": "Amount from line 24 of their Form PE428" if language == "en" else "Montant de la ligne 24 de son formulaire PE428",
        "9": "Amount from line 58560 of their Form PE428" if language == "en" else "Montant de la ligne 58560 de son formulaire PE428",
        "10": "Add lines 7 to 9." if language == "en" else "Additionnez les lignes 7 à 9.",
        "11": "Spouse's or common-law partner's adjusted taxable income" if language == "en" else "Revenu imposable rajusté de votre époux ou conjoint de fait",
        "12": "Prince Edward Island amounts transferred from your spouse or common-law partner" if language == "en" else "Montants de l'Île-du-Prince-Édouard transférés de votre époux ou conjoint de fait",
    }
    with pymupdf.open(stream=pdf_bytes, filetype="pdf") as document:
        if len(document) < 25:
            raise ValueError("T2203 PE(S2)MJ page is missing")
        page = document[24]
        text = " ".join(page.get_text("text").split())
        heading = "Schedule PE(S2)MJ" if language == "en" else "Annexe PE(S2)MJ"
        if heading not in text or ("Protected B" if language == "en" else "Protégé B") not in text:
            raise ValueError("T2203 PE(S2)MJ localized heading is missing")
        if not all(label.casefold() in text.casefold() for label in labels.values()):
            raise ValueError("T2203 PE(S2)MJ localized row descriptions do not match")
        # Each tuple gives row geometry, decimal separator and the x-position
        # used to disambiguate the printed line number from prose references.
        specs = [
            ("1", 183, 207, 488.75, 570.25, 552, 576),
            ("2", 207, 231, 500.75, 570.25, 552, 576),
            ("3", 231, 255, 500.75, 570.25, 552, 576),
            ("4", 255, 300, 500.75, 570.25, 552, 576),
            ("5", 300, 312, 500.75, 570.25, 552, 576),
            ("6", 333 if language == "en" else 336, 357, 389.75, 471.25, 453, 477),
            ("7", 360, 372, 290.75, 372.25, 354, 378),
            ("8", 372, 384, 302.75, 372.25, 354, 378),
            ("9", 384, 396, 302.75, 372.25, 354, 378),
            ("10", 396, 408, 401.75, 471.25, 453, 477),
            ("11", 420, 432, 500.75, 570.25, 552, 576),
            ("12", 432, 468, 500.75, 570.5, 552, 576),
        ]
        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []
        for drawing in page.get_drawings():
            for item in drawing["items"]:
                if item[0] == "l":
                    a, b = item[1], item[2]
                    if abs(a.y - b.y) < 0.1:
                        horizontal.append((float(a.y), *sorted((float(a.x), float(b.x)))))
                    elif abs(a.x - b.x) < 0.1:
                        vertical.append((float(a.x), *sorted((float(a.y), float(b.y)))))
                elif item[0] == "re":
                    rect = item[1]
                    horizontal.extend(((float(rect.y0), float(rect.x0), float(rect.x1)),
                                       (float(rect.y1), float(rect.x0), float(rect.x1))))
                    vertical.extend(((float(rect.x0), float(rect.y0), float(rect.y1)),
                                     (float(rect.x1), float(rect.y0), float(rect.y1))))
        words, candidates = page.get_text("words"), []
        for line, top, bottom, x0, x1, divider, marker_x in specs:
            anchors = [w for w in words if w[4] == line and abs(w[0] - marker_x) < 0.8
                       and abs(w[1] - (bottom - 9)) < 1.2]
            if len(anchors) != 1:
                raise ValueError(f"T2203 PE(S2)MJ line {line} marker is not unique")
            covered = x0
            for left, right in sorted((left, right) for y, left, right in horizontal
                                      if abs(y - bottom) < 0.2 and right >= x0 - 0.7 and left <= x1 + 0.7):
                if left > covered + 0.8:
                    break
                covered = max(covered, right)
            if covered < x1 - 0.7 or not any(
                abs(x - divider) < 0.2 and y0 - 0.2 <= top and y1 + 1.2 >= bottom
                for x, y0, y1 in vertical
            ):
                raise ValueError(f"T2203 PE(S2)MJ line {line} cell geometry is missing")
            candidates.append({
                "field_id": f"T2203:{edition_id}:pes2mj:line:{line}:0:decimal",
                "identifier_kind": "line", "printed_identifier": line, "occurrence": 0,
                "value_type": "decimal", "description": f"Schedule PE(S2)MJ, line {line}: {labels[line]}.",
                "page_index": 24, "bbox": [x0 + 0.5, top + 0.5, x1 - 0.5, bottom - 0.5],
                "label_bbox": list(map(float, anchors[0][:4])),
                "coordinate_space": "pymupdf_page_top_left_points",
                "extraction_method": "t2203-pes2mj-page25-v1",
                "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
                "evidence": {"localized_line_marker": line, "localized_row_description": labels[line],
                             "cell_rule_y": bottom, "cell_x": [x0, x1],
                             "decimal_divider_x": divider, "source_page_index": 24},
            })
        if len(candidates) != 12:
            raise ValueError("T2203 PE(S2)MJ must yield twelve reviewed amount cells")
        return candidates


def extract_t2203_pes2mj_rules(
    edition_id: str, language: str, candidates: Sequence[Mapping[str, Any]],
    related_candidates: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve spouse-source directions and PE(S2)MJ calculations as written-only rules."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 PE(S2)MJ rules require an official language")
    ids = {str(field["printed_identifier"]): str(field["field_id"]) for field in candidates}
    destination_id = f"T2203:{edition_id}:line_column:58640.2:0:decimal"
    if not any(field.get("field_id") == destination_id for field in related_candidates):
        raise ValueError("T2203 PE column line 58640 destination is missing")
    if language == "en":
        text = {
            "line1": "Enter the amount from line 58080 of their Form PE428.",
            "line2": "Enter the amount from line 58360 of their Form PE428.",
            "line3": "Enter the amount from line 58440 of their Form PE428.",
            "line4": "Enter the provincial amount designated to you from their forms T2202, TL11A, or TL11C.",
            "line5": "Add lines 1 to 4.",
            "line6": "Enter the amount from line 26000 of their return on line 6 if it is $33,328 or less. If it is more than $33,328, enter the result of the following calculation: Amount from line 8 of their Form PE428 ÷ 9.5% =",
            "line7": "Amount from line 58040 of their Form PE428",
            "line8": "Amount from line 24 of their Form PE428",
            "line9": "Amount from line 58560 of their Form PE428",
            "line10": "Add lines 7 to 9.",
            "line11": 'Line 6 minus line 10 (if negative, enter "0")',
            "line12": 'Line 5 minus line 11 (if negative, enter "0")',
            "transfer": "Enter this amount on line 58640 in the PE column in Part 3 of your Form T2203.",
        }
        conditions = {
            "external": "Spouse amounts come from the spouse's return and PE428; the line 26000 and PE428 line 8 source fields are external to this T2203 artifact.",
            "threshold": "Use spouse return line 26000 when taxable income is $33,328 or less; otherwise use PE428 line 8 divided by the printed 9.5% rate.",
            "line2": "The pension income amount is limited to a maximum of $1,000.",
            "line4": "If the spouse was not a PE resident, use the lesser federal or provincial/territorial amount designated, except a Quebec resident uses the federal amount.",
        }
    else:
        text = {
            "line1": "Inscrivez le montant de la ligne 58080 de son formulaire PE428.",
            "line2": "Inscrivez le montant de la ligne 58360 de son formulaire PE428.",
            "line3": "Inscrivez le montant de la ligne 58440 de son formulaire PE428.",
            "line4": "Inscrivez le montant provincial qui vous est désigné selon ses formulaires T2202, TL11A ou TL11C.",
            "line5": "Additionnez les lignes 1 à 4.",
            "line6": "Inscrivez le montant de la ligne 26000 de sa déclaration à la ligne 6 s'il est de 33 328 $ ou moins. S'il est plus de 33 328 $, inscrivez le résultat du calcul suivant : Montant de la ligne 8 de son formulaire PE428 ÷ 9,5 % =",
            "line7": "Montant de la ligne 58040 de son formulaire PE428",
            "line8": "Montant de la ligne 24 de son formulaire PE428",
            "line9": "Montant de la ligne 58560 de son formulaire PE428",
            "line10": "Additionnez les lignes 7 à 9.",
            "line11": 'Ligne 6 moins ligne 10 (si négatif, inscrivez « 0 »)',
            "line12": 'Ligne 5 moins ligne 11 (si négatif, inscrivez « 0 »)',
            "transfer": "Inscrivez ce montant à la ligne 58640 dans la colonne PE de la partie 3 de votre formulaire T2203.",
        }
        conditions = {
            "external": "Les montants du conjoint proviennent de sa déclaration et de son formulaire PE428; les champs sources des lignes 26000 et 8 sont externes à cet artefact T2203.",
            "threshold": "Utilisez la ligne 26000 de la déclaration si le revenu imposable est de 33 328 $ ou moins; sinon, utilisez la ligne 8 du formulaire PE428 divisée par le taux imprimé de 9,5 %.",
            "line2": "Le montant pour revenu de pension est limité à un maximum de 1 000 $.",
            "line4": "Si le conjoint n'était pas résident de l'Île-du-Prince-Édouard, utilisez le moins élevé du montant fédéral ou provincial/territorial désigné, sauf un résident du Québec qui utilise le montant fédéral.",
        }
    rows = []
    def add(key: str, inputs: list[str], outputs: list[str], condition: str | None = None) -> None:
        rows.append({"rule_id": f"T2203:{edition_id}:pes2mj:{key}",
                     "rule_kind": "transfer" if key == "transfer" else "calculation_instruction",
                     "rule_text": text[key], "logic_status": "written_only",
                     "extraction_method": "t2203-pes2mj-page25-v1", "source_page_index": 24,
                     "input_field_ids": inputs, "output_field_ids": outputs,
                     "condition_text": condition,
                     "evidence": {"source_text": text[key], "printed_line": key.removeprefix("line")}})
    for line in ("1", "2", "3", "4", "7", "8", "9"):
        extra = (" " + conditions["line2"] if line == "2" else
                 " " + conditions["line4"] if line == "4" else "")
        add(f"line{line}", [], [ids[line]], conditions["external"] + extra)
    add("line5", [ids[line] for line in ("1", "2", "3", "4")], [ids["5"]])
    add("line6", [], [ids["6"]], conditions["threshold"] + " " + conditions["external"])
    add("line10", [ids[line] for line in ("7", "8", "9")], [ids["10"]])
    add("line11", [ids["6"], ids["10"]], [ids["11"]])
    add("line12", [ids["5"], ids["11"]], [ids["12"]])
    add("transfer", [ids["12"]], [destination_id])
    return rows


def extract_t2203_central_s11mj_subtotals(
    pdf_bytes: bytes, edition_id: str, language: str,
    preceding_candidates: Sequence[Mapping[str, Any]],
    *, page_index: int = 4,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Map Part 3 S11 subtotal cells and written sums for a three-column jurisdiction block."""
    return _extract_t2203_central_s11mj_subtotals_pdfplumber(
        pdf_bytes, edition_id, language, preceding_candidates, page_index=page_index,
    )


def extract_t2203_pes11mj_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract PE(S11)MJ tuition fields and month-count calculations on page 26."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 PE(S11)MJ extraction requires an official language")
    labels = {
        "1": "Unused tuition and education amounts" if language == "en" else "Montants inutilisés des frais de scolarité",
        "2": "federal Schedule 11" if language == "en" else "annexe 11 fédérale",
        "3": "Number of months from line 32010" if language == "en" else "Nombre de mois selon la ligne 32010",
        "4": "Number of months from line 32020" if language == "en" else "Nombre de mois selon la ligne 32020",
        "5": "Total 2025 tuition and education amounts" if language == "en" else "Total des frais de scolarité et du montant relatif aux études pour 2025",
        "6": "Total available tuition and education amounts" if language == "en" else "Total disponible des frais de scolarité et du montant relatif aux études",
        "7": "As the student, enter the amount from line 26000" if language == "en" else "En tant qu'étudiant, inscrivez le montant de la ligne 26000",
        "8": "subtotal (S11)MJ" if language == "en" else "total partiel (S11)MJ",
        "9": "Line 7 minus line 8" if language == "en" else "Ligne 7 moins ligne 8",
        "10": "Enter whichever is less" if language == "en" else "Inscrivez le montant le moins élevé",
    }
    with pymupdf.open(stream=pdf_bytes, filetype="pdf") as document:
        if len(document) < 26:
            raise ValueError("T2203 PE(S11)MJ page is missing")
        page = document[25]
        page_text = " ".join(page.get_text("text").split())
        heading = "Schedule PE(S11)MJ" if language == "en" else "Annexe PE(S11)MJ"
        protected = "Protected B" if language == "en" else "Protégé B"
        if heading not in page_text or protected not in page_text:
            raise ValueError("T2203 PE(S11)MJ localized heading is missing")
        if not all(label.casefold() in page_text.casefold() for label in labels.values()):
            raise ValueError("T2203 PE(S11)MJ localized row descriptions do not match")
        # (line, occurrence, type, top, bottom, x0, x1, cents divider, marker x)
        shift = 0 if language == "en" else 0
        base = [
            ("1", 0, "decimal", 171, 195, 488.75, 570.25, 552, 576),
            ("2", 0, "decimal", 198, 210, 389.75, 471.25, 453, 477),
            ("3", 0, "integer", 267, 279, 284.75, 312.25, None, 477),
            ("3", 1, "decimal", 267, 279, 401.75, 471.25, 453, 477),
            ("4", 0, "integer", 279, 291, 284.75, 312.25, None, 477),
            ("4", 1, "decimal", 279, 291, 401.75, 471.25, 453, 477),
            ("5", 0, "decimal", 291, 303, 500.75, 570.25, 552, 576),
            ("6", 0, "decimal", 303, 315, 500.75, 570.25, 552, 576),
            ("7", 0, "decimal", 327, 351, 500.75, 570.25, 552, 576),
            ("8", 0, "decimal", 351, 363, 500.75, 570.25, 552, 576),
            ("9", 0, "decimal", 363, 375, 500.75, 570.25, 552, 576),
            ("10", 0, "decimal", 396, 420, 500.75, 570.5, 552, 576),
        ]
        # French text wraps lower on the page; geometry is verified against
        # its own line markers and vector rules rather than translated offsets.
        fr_rows = {
            "1": (210, 234), "2": (234, 246), "3": (300, 312), "4": (312, 324),
            "5": (336, 348), "6": (348, 360), "7": (384, 408), "8": (408, 420),
            "9": (420, 432), "10": (462, 486),
        }
        specs = []
        for line, occurrence, value_type, top, bottom, x0, x1, divider, marker_x in base:
            if language == "fr":
                top, bottom = fr_rows[line]
            if line == "10" and language == "fr":
                x0, x1 = 500.75, 570.5
            specs.append((line, occurrence, value_type, top, bottom, x0, x1, divider, marker_x))
        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []
        for drawing in page.get_drawings():
            for item in drawing["items"]:
                if item[0] == "l":
                    a, b = item[1], item[2]
                    if abs(a.y - b.y) < 0.1:
                        horizontal.append((float(a.y), *sorted((float(a.x), float(b.x)))))
                    elif abs(a.x - b.x) < 0.1:
                        vertical.append((float(a.x), *sorted((float(a.y), float(b.y)))))
                elif item[0] == "re":
                    rect = item[1]
                    horizontal.extend(((float(rect.y0), float(rect.x0), float(rect.x1)),
                                       (float(rect.y1), float(rect.x0), float(rect.x1))))
                    vertical.extend(((float(rect.x0), float(rect.y0), float(rect.y1)),
                                     (float(rect.x1), float(rect.y0), float(rect.y1))))
        words, fields = page.get_text("words"), []
        marker_boxes: dict[str, list[float]] = {}
        for line, occurrence, value_type, top, bottom, x0, x1, divider, marker_x in specs:
            if line not in marker_boxes:
                anchors = [w for w in words if w[4] == line and abs(w[0] - marker_x) < 0.8
                           and abs(w[1] - (bottom - 9)) < 1.2]
                if len(anchors) != 1:
                    raise ValueError(f"T2203 PE(S11)MJ line {line} marker is not unique")
                marker_boxes[line] = list(map(float, anchors[0][:4]))
            covered = x0
            for left, right in sorted((left, right) for y, left, right in horizontal
                                      if abs(y - bottom) < 0.2 and right >= x0 - 0.7 and left <= x1 + 0.7):
                if left > covered + 0.8:
                    break
                covered = max(covered, right)
            if covered < x1 - 0.7:
                raise ValueError(f"T2203 PE(S11)MJ line {line} cell lower rule is missing")
            if divider is not None and not any(
                abs(x - divider) < 0.2 and y0 - 0.2 <= top and y1 + 1.2 >= bottom
                for x, y0, y1 in vertical
            ):
                raise ValueError(f"T2203 PE(S11)MJ line {line} cents divider is missing")
            field_id = f"T2203:{edition_id}:pes11mj:line:{line}:{occurrence}:{value_type}"
            description = labels[line]
            if line in {"3", "4"}:
                description = ("Number of months from federal Schedule 11 line "
                               + ("32010" if line == "3" else "32020") if occurrence == 0 else
                               "Calculated education amount for 2025 at the printed monthly rate")
            fields.append({
                "field_id": field_id, "identifier_kind": "line", "printed_identifier": line,
                "occurrence": occurrence, "value_type": value_type,
                "description": f"Schedule PE(S11)MJ, line {line}: {description}.",
                "page_index": 25, "bbox": [x0 + 0.5, top + 0.5, x1 - 0.5, bottom - 0.5],
                "decimal_divider_x": divider, "label_bbox": marker_boxes[line],
                "coordinate_space": "pymupdf_page_top_left_points",
                "extraction_method": "t2203-pes11mj-page26-v1",
                "status": "geometry_candidate_review_required",
                "evidence": {"localized_line_marker": line, "localized_row_description": labels[line],
                             "cell_rule_y": bottom, "cell_x": [x0, x1],
                             "decimal_divider_x": divider, "source_page_index": 25},
            })
        if len(fields) != 12 or len({field["field_id"] for field in fields}) != 12:
            raise ValueError("T2203 PE(S11)MJ must yield twelve unique value cells")
        return fields


def extract_t2203_pes11mj_rules(
    edition_id: str, language: str, candidates: Sequence[Mapping[str, Any]],
    related_candidates: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve PE(S11)MJ input, month, carry-forward, and transfer directions."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 PE(S11)MJ rules require an official language")
    ids = {(str(field["printed_identifier"]), int(field["occurrence"])): str(field["field_id"])
           for field in candidates}
    def get(line: str, occurrence: int = 0) -> str:
        return ids[(line, occurrence)]
    bracket_line8 = [str(field["field_id"]) for field in related_candidates
                     if field.get("evidence", {}).get("form_section") == "PE428MJ Part 4"
                     and field.get("evidence", {}).get("worksheet_step") == "8"]
    subtotal = next((str(field["field_id"]) for field in related_candidates
                     if field.get("field_id") == f"T2203:{edition_id}:worksheet_result:subtotal_s11mj.2:0:decimal"), None)
    destination = f"T2203:{edition_id}:line_column:58560.2:0:decimal"
    if len(bracket_line8) != 5 or subtotal is None or not any(
        field.get("field_id") == destination for field in related_candidates
    ):
        raise ValueError("T2203 PE(S11)MJ Part 3 or PE428MJ linked source fields are incomplete")
    if language == "en":
        texts = {
            "line1": "Enter whichever is less: your unused provincial or territorial tuition and education amounts or your unused federal tuition, education and textbook amounts from your 2024 notice of assessment or reassessment",
            "line2": "Enter the amount from line 8 of your federal Schedule 11.",
            "line3-count": "Number of months from line 32010 of your federal Schedule 11",
            "line3-rate": "Number of months from line 32010 of your federal Schedule 11 × $120 =",
            "line4-count": "Number of months from line 32020 of your federal Schedule 11",
            "line4-rate": "Number of months from line 32020 of your federal Schedule 11 × $400 =",
            "line5": "Add lines 2 to 4.", "line6": "Line 1 plus line 5",
            "line7": "As the student, enter the amount from line 26000 of your return on line 7 if it is $33,328 or less. If it is more than $33,328, enter the result of the following calculation: Amount from line 8 of Form PE428MJ in Part 4 of your Form T2203 ÷ 9.5% =",
            "line8": "Enter the amount from subtotal (S11)MJ in the PE column in Part 3 of your Form T2203.",
            "line9": 'Line 7 minus line 8 (if negative, enter "0")',
            "line10": "Enter whichever is less: amount from line 6 or line 9",
            "transfer": "Enter this amount on line 58560 in the PE column in Part 3 of your Form T2203.",
        }
        conditions = {
            "line1": "If the student resided in Quebec on December 31, 2024, use unused federal tuition, education, and textbook amounts.",
            "line4": "If box 32005 of federal Schedule 11 is selected, do not complete line 3; enter on line 4 the sum of months from federal Schedule 11 lines 32010 and 32020, up to 12 months.",
            "line7": "Use return line 26000 when it is $33,328 or less. Otherwise use the applicable PE428MJ Part 4 line-8 bracket result divided by the printed 9.5% rate.",
            "line10": "Select the lesser of line 6 and line 9.",
        }
    else:
        texts = {
            "line1": "Inscrivez le montant le moins élevé : vos frais de scolarité et montant relatif aux études provinciaux ou territoriaux inutilisés ou vos montants fédéraux inutilisés des frais de scolarité, du montant relatif aux études et du montant pour manuels selon votre avis de cotisation ou de nouvelle cotisation de 2024",
            "line2": "Inscrivez le montant de la ligne 8 de votre annexe 11 fédérale.",
            "line3-count": "Nombre de mois selon la ligne 32010 de votre annexe 11 fédérale",
            "line3-rate": "Nombre de mois selon la ligne 32010 de votre annexe 11 fédérale × 120 $ =",
            "line4-count": "Nombre de mois selon la ligne 32020 de votre annexe 11 fédérale",
            "line4-rate": "Nombre de mois selon la ligne 32020 de votre annexe 11 fédérale × 400 $ =",
            "line5": "Additionnez les lignes 2 à 4.", "line6": "Ligne 1 plus ligne 5",
            "line7": "En tant qu'étudiant, inscrivez le montant de la ligne 26000 de votre déclaration à la ligne 7 s'il est de 33 328 $ ou moins. S'il est plus de 33 328 $, inscrivez le résultat du calcul suivant : Montant de la ligne 8 du formulaire PE428MJ de la partie 4 de votre formulaire T2203 ÷ 9,5 % =",
            "line8": "Inscrivez le montant du total partiel (S11)MJ de la colonne PE de la partie 3 de votre formulaire T2203.",
            "line9": "Ligne 7 moins ligne 8 (si négatif, inscrivez « 0 »)",
            "line10": "Inscrivez le montant le moins élevé : ligne 6 ou ligne 9",
            "transfer": "Inscrivez ce montant à la ligne 58560 de la colonne PE de la partie 3 de votre formulaire T2203.",
        }
        conditions = {
            "line1": "Si l'étudiant résidait au Québec le 31 décembre 2024, utilisez les montants fédéraux inutilisés des frais de scolarité, du montant relatif aux études et des manuels.",
            "line4": "Si la case 32005 de l'annexe 11 fédérale est cochée, ne remplissez pas la ligne 3; inscrivez à la ligne 4 la somme des mois des lignes 32010 et 32020 de l'annexe 11 fédérale, jusqu'à 12 mois.",
            "line7": "Utilisez la ligne 26000 de la déclaration si le montant est de 33 328 $ ou moins. Sinon, utilisez le résultat applicable de la ligne 8 de la partie 4 du formulaire PE428MJ divisé par le taux imprimé de 9,5 %.",
            "line10": "Choisissez le moins élevé de la ligne 6 et de la ligne 9.",
        }
    rows = []
    def add(suffix: str, key: str, inputs: list[str], outputs: list[str], condition: str | None = None) -> None:
        rows.append({"rule_id": f"T2203:{edition_id}:pes11mj:{suffix}",
                     "rule_kind": "transfer" if suffix in {"line8-source", "line10-transfer"} else "calculation_instruction",
                     "rule_text": texts[key], "logic_status": "written_only",
                     "extraction_method": "t2203-pes11mj-page26-v1", "source_page_index": 25,
                     "input_field_ids": inputs, "output_field_ids": outputs,
                     "condition_text": condition,
                     "evidence": {"source_text": texts[key], "printed_line": suffix.split("-")[0].removeprefix("line")}})
    add("line1-source", "line1", [], [get("1")], conditions["line1"])
    add("line2-source", "line2", [], [get("2")])
    add("line3-month-source", "line3-count", [], [get("3", 0)])
    add("line3-rate", "line3-rate", [get("3", 0)], [get("3", 1)], "Multiply the month count by the printed $120 rate." if language == "en" else "Multipliez le nombre de mois par le taux imprimé de 120 $.")
    add("line4-month-source", "line4-count", [], [get("4", 0)], conditions["line4"])
    add("line4-rate", "line4-rate", [get("4", 0)], [get("4", 1)], "Multiply the month count by the printed $400 rate; the maximum is 12 months." if language == "en" else "Multipliez le nombre de mois par le taux imprimé de 400 $; le maximum est de 12 mois.")
    add("line5-total", "line5", [get("2"), get("3", 1), get("4", 1)], [get("5")])
    add("line6-total", "line6", [get("1"), get("5")], [get("6")])
    add("line7-taxable-income", "line7", bracket_line8, [get("7")], conditions["line7"])
    add("line8-source", "line8", [subtotal], [get("8")])
    add("line9-subtraction", "line9", [get("7"), get("8")], [get("9")])
    add("line10-selection", "line10", [get("6"), get("9")], [get("10")], conditions["line10"])
    add("line10-transfer", "transfer", [get("10")], [destination])
    return rows


def extract_t2203_territorial_child_count_candidate(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Extract the territorial child count and Nunavut young-children amount."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 territorial child-count extraction requires an official language")
    with pymupdf.open(stream=pdf_bytes, filetype="pdf") as document:
        if len(document) < 11:
            raise ValueError("T2203 territorial Part 3 page is missing")
        page = document[10]
        words = page.get_text("words")
        phrase = ["Number", "of", "children"] if language == "en" else ["Nombre", "d'enfants"]
        matches = []
        for start, word in enumerate(words):
            if word[4] == phrase[0] and [item[4] for item in words[start:start + len(phrase)]] == phrase:
                matches.append(words[start:start + len(phrase)])
        count_codes = [word for word in words if word[4] == "63710"]
        amount_codes = [word for word in words if word[4] == "58230" and word[0] > 480]
        localized_source = (
            "Amount for young children less than 6 years of age" if language == "en"
            else "Montant pour jeunes enfants de moins de 6 ans"
        )
        territorial_scope = "NU residents only" if language == "en" else "Résidents de NU seulement"
        page_text = " ".join(page.get_text("text").split())
        multiplier = "$1,200" if language == "en" else "1 200 $"
        if (len(matches) != 1 or len(count_codes) != 1 or len(amount_codes) != 1
                or localized_source.casefold() not in page_text.casefold()
                or territorial_scope.casefold() not in page_text.casefold()
                or multiplier not in page_text):
            raise ValueError("T2203 territorial child-count labels or printed amount are not unique")
        count_label, count_code, amount_code = matches[0], count_codes[0], amount_codes[0]
        center_y = (count_label[0][1] + count_label[-1][3]) / 2
        if abs(center_y - (count_code[1] + count_code[3]) / 2) > 1.5:
            raise ValueError("T2203 territorial child-count label does not align with line 63710")
        row_top, row_bottom = float(count_code[1]) - 2.0, float(count_code[3]) + 0.04
        if abs((amount_code[1] + amount_code[3]) / 2 - center_y) > 1.5:
            raise ValueError("T2203 territorial child-count output does not align with line 58230")
        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []
        for drawing in page.get_drawings():
            for item in drawing["items"]:
                if item[0] != "l":
                    continue
                start, end = item[1], item[2]
                if abs(start.y - end.y) < 0.1:
                    horizontal.append((float(start.y), *sorted((float(start.x), float(end.x)))))
                elif abs(start.x - end.x) < 0.1:
                    vertical.append((float(start.x), *sorted((float(start.y), float(end.y)))))
        count_box_left, count_box_right = 203.75, 225.0
        count_edges = [y for y, x0, x1 in horizontal
                       if abs(x0-count_box_left) < .6 and abs(x1-225.25) < .6
                       and (abs(y-row_top) < .6 or abs(y-row_bottom) < .6)]
        count_dividers = [(x, top, bottom) for x, top, bottom in vertical
                          if abs(x-count_box_right) < .6 and abs(top-row_top) < .6
                          and abs(bottom-row_bottom) < .6]
        if (len(count_edges) != 2 or len(count_dividers) != 1
                or not any(abs(y-row_top) < .6 for y in count_edges)
                or not any(abs(y-row_bottom) < .6 for y in count_edges)):
            raise ValueError("T2203 territorial child-count input box is not uniquely bounded")
        count_id = f"T2203:{edition_id}:line:63710:0:integer"
        part_label = "Part 3" if language == "en" else "Partie 3"
        line_label = "line" if language == "en" else "ligne"
        count_candidate = {
            "field_id": count_id, "identifier_kind": "line", "printed_identifier": "63710",
            "occurrence": 0, "value_type": "integer",
            "description": f"{part_label}, {line_label} 63710: "
                + ("Number of children for the young children amount." if language == "en"
                   else "Nombre d'enfants pour le montant pour jeunes enfants."),
            "page_index": 10, "bbox": [count_box_left + .5, row_top + .5, count_box_right - .5, row_bottom - .5],
            "label_bbox": [float(count_label[0][0]) - 1, float(count_label[0][1]) - 1,
                           float(count_code[2]) + 1, row_bottom + .5],
            "coordinate_space": "pymupdf_page_top_left_points",
            "extraction_method": "t2203-territorial-child-count-v1",
            "status": "geometry_candidate_review_required",
            "evidence": {"source_label": " ".join(phrase), "row_code_bbox": list(count_code[:4]),
                         "row_top_rule_y": row_top, "row_bottom_rule_y": row_bottom,
                         "cell_border_x": [count_box_left, count_box_right], "source_page_index": 10},
        }
        # The NU amount is the third territorial column (field column 14).
        amount_left, amount_right, cents_divider = 530.75, 588.5, 570.0
        amount_top = float(amount_code[1]) - 2.0
        amount_bottom = float(amount_code[3]) + 0.04
        boundary = [(y, x0, x1) for y, x0, x1 in horizontal
                    if abs(y-amount_bottom) < .6 and abs(x0-amount_left) < .6
                    and abs(x1-amount_right) < .6]
        cents = [(x, top, bottom) for x, top, bottom in vertical
                 if abs(x-cents_divider) < .6 and top <= amount_top + .6
                 and bottom >= amount_bottom - .6]
        plus = [word for word in words if word[4] == "+"
                and abs((word[1]+word[3])/2-center_y) < 1.5
                and 518 < word[0] < 532]
        if len(boundary) != 1 or len(cents) != 1 or len(plus) != 1:
            raise ValueError("T2203 territorial line 58230 Nunavut amount cell is not uniquely bounded")
        amount_id = f"T2203:{edition_id}:line_column:58230.14:0:integer"
        amount_candidate = {
            "field_id": amount_id, "identifier_kind": "line_column", "printed_identifier": "58230",
            "occurrence": 0, "value_type": "integer",
            "description": f"{part_label}, {line_label} 58230: "
                + ("Young children amount. Jurisdiction: Nunavut (NU)." if language == "en"
                   else "Montant pour jeunes enfants. Administration : Nunavut (NU)."),
            "page_index": 10, "bbox": [float(plus[0][2]) + .5, amount_top + .5, cents_divider - .5, amount_bottom - .5],
            "label_bbox": [float(count_label[0][0]) - 1, amount_top,
                           float(amount_code[2]) + 1, amount_bottom + .5],
            "coordinate_space": "pymupdf_page_top_left_points",
            "extraction_method": "t2203-territorial-child-count-v1",
            "status": "geometry_candidate_review_required",
            "evidence": {"source_label": localized_source, "row_code_bbox": list(amount_code[:4]),
                         "jurisdiction_code": "NU", "jurisdiction": "Nunavut" if language == "en" else "Nunavut",
                         "printed_plus_bbox": list(plus[0][:4]), "cell_border_x": [amount_left, amount_right],
                         "decimal_divider_x": cents_divider, "source_page_index": 10},
        }
        rule_text = ("Number of children × $1,200 = line 58230 (NU)" if language == "en"
                     else "Nombre d'enfants × 1 200 $ = ligne 58230 (NU)")
        rule = {
            "rule_id": f"T2203:{edition_id}:territorial:young-children-amount",
            "rule_kind": "calculation", "rule_text": rule_text, "logic_status": "written_only",
            "extraction_method": "t2203-territorial-child-count-v1", "source_page_index": 10,
            "input_field_ids": [count_id], "output_field_ids": [amount_id],
            "evidence": {"source_text": page_text, "input_row_code_bbox": list(count_code[:4]),
                         "output_row_code_bbox": list(amount_code[:4]),
                         "printed_rate": multiplier},
        }
        return [count_candidate, amount_candidate], [rule]


def extract_t2203_territorial_dependant_income_candidate(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract the second printed occurrence of dependant net income on territorial page 11."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 territorial dependant-income extraction requires an official language")
    with pymupdf.open(stream=pdf_bytes, filetype="pdf") as document:
        if len(document) < 11:
            raise ValueError("T2203 territorial Part 3 page is missing")
        page = document[10]
        words = page.get_text("words")
        labels = [
            word for word in words if word[4] == "56120"
            and 170 < word[0] < 210 and 160 < word[1] < 176
        ]
        expected_label = (
            "Dependant's net income" if language == "en"
            else "Revenu net de la personne à charge"
        )
        label_region = " ".join(page.get_textbox(pymupdf.Rect(24, 160, 178, 174)).split())
        if len(labels) != 1 or expected_label.casefold() not in label_region.casefold():
            raise ValueError("T2203 territorial dependant-income label is not unique")
        code = labels[0]
        top, bottom, left, right, divider = 162.0, 174.0, 203.75, 273.5, 255.0
        horizontal = []
        vertical = []
        for drawing in page.get_drawings():
            for item in drawing["items"]:
                if item[0] != "l":
                    continue
                start, end = item[1], item[2]
                if abs(start.y - end.y) < 0.1:
                    x0, x1 = sorted((float(start.x), float(end.x)))
                    horizontal.append((float(start.y), x0, x1))
                elif abs(start.x - end.x) < 0.1:
                    y0, y1 = sorted((float(start.y), float(end.y)))
                    vertical.append((float(start.x), y0, y1))
        top_rules = [(y, x0, x1) for y, x0, x1 in horizontal
                     if abs(y-top) < .6 and x0 <= 27.25 and x1 >= right-.6]
        bottom_rules = [(y, x0, x1) for y, x0, x1 in horizontal
                        if abs(y-bottom) < .6 and x0 <= left+.6 and x1 >= right-.6]
        dividers = [(x, y0, y1) for x, y0, y1 in vertical
                    if abs(x-divider) < .6 and abs(y0-top) < .6 and abs(y1-bottom) < .6]
        if len(top_rules) != 1 or len(bottom_rules) != 1 or len(dividers) != 1:
            raise ValueError("T2203 territorial dependant-income value box is not uniquely bounded")
        field_id = f"T2203:{edition_id}:line:56120:1:decimal"
        return [{
            "field_id": field_id, "identifier_kind": "line", "printed_identifier": "56120",
            "occurrence": 1, "value_type": "decimal",
            "description": ("Part 3, line 56120, second occurrence: Dependant's net income."
                           if language == "en" else
                           "Partie 3, ligne 56120, deuxième occurrence : revenu net de la personne à charge."),
            "page_index": 10, "bbox": [left+.5, top+.5, right-.5, bottom-.5],
            "label_bbox": [32.0, top, float(code[2])+1.0, bottom],
            "coordinate_space": "pymupdf_page_top_left_points",
            "extraction_method": "t2203-part3-territorial-dependant-income-v1",
            "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
            "evidence": {"source_label": expected_label, "source_label_bbox": [24, 160, 178, 174],
                         "row_code_bbox": list(code[:4]), "cell_border_x": [left, right],
                         "row_top_rule_y": top, "row_bottom_rule_y": bottom,
                         "decimal_divider_x": divider, "source_page_index": 10,
                         "occurrence_basis": "second unique printed 56120; first mapped occurrence is on page index 8"},
        }]


def extract_t2203_part3_exception_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract the bilingual Part 3 cells whose jurisdiction rows do not repeat normally."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 Part 3 extraction requires an official language")
    jurisdictions = (
        ("NL", 300.0, 396.0, 378.0, "Newfoundland and Labrador" if language == "en" else "Terre-Neuve-et-Labrador"),
        ("PE", 396.0, 492.0, 474.0, "Prince Edward Island" if language == "en" else "Île-du-Prince-Édouard"),
        ("NS", 492.0, 588.0, 570.0, "Nova Scotia" if language == "en" else "Nouvelle-Écosse"),
    )
    with pymupdf.open(stream=pdf_bytes, filetype="pdf") as document:
        if len(document) < 5:
            raise ValueError("T2203 Part 3 page is missing")
        page = document[4]
        page_text = " ".join(page.get_text("text").split())
        expected_source = (
            ("NL and PE residents only: Amount from line 31400 of your return (maximum $1,000)",
             "NS residents only: Amount from line 31400 of your return (maximum $1,173)",
             "Children's wellness credit", "PE residents only: Teacher school supply amount (5) (maximum $500)")
            if language == "en" else
            ("Résidents de NL et de PE seulement : Montant de la ligne 31400 de votre déclaration (maximum 1 000 $)",
             "Résidents de NS seulement : Montant de la ligne 31400 de votre déclaration (maximum 1 173 $)",
             "Crédit d'impôt pour le bien-être des enfants",
             "Résidents de PE seulement : Montant pour l'achat de fournitures scolaires par les enseignants (5) (maximum 500 $)")
        )
        if any(source.casefold() not in page_text.casefold() for source in expected_source):
            raise ValueError("T2203 Part 3 exception-row descriptions do not match the selected language")
        words = page.get_text("words")
        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []
        for drawing in page.get_drawings():
            for item in drawing["items"]:
                if item[0] != "l":
                    continue
                start, end = item[1], item[2]
                if abs(start.y - end.y) < 0.1:
                    left, right = sorted((float(start.x), float(end.x)))
                    horizontal.append((float(start.y), left, right))
                elif abs(start.x - end.x) < 0.1:
                    top, bottom = sorted((float(start.y), float(end.y)))
                    vertical.append((float(start.x), top, bottom))

        candidates: list[dict[str, Any]] = []

        def add_cell(code: str, jurisdiction_code: str, *, description: str) -> None:
            jurisdiction = next(item for item in jurisdictions if item[0] == jurisdiction_code)
            _code, col_left, col_right, divider, localized_jurisdiction = jurisdiction
            code_matches = [word for word in words if word[4] == code and (
                260 <= word[0] < 300 if code == "58360" else col_left <= word[0] < col_right
            )]
            if len(code_matches) != 1:
                raise ValueError(f"T2203 Part 3 exception line {code} is not unique for {jurisdiction_code}")
            code_word = code_matches[0]
            center_y = (float(code_word[1]) + float(code_word[3])) / 2
            plus_matches = [word for word in words if word[4] == "+"
                            and abs((word[0] + word[2]) / 2 - (col_left + 33.0)) < 3
                            and word[1] <= center_y <= word[3]]
            if len(plus_matches) != 1:
                raise ValueError(f"T2203 Part 3 exception line {code} plus sign is not unique")
            plus = plus_matches[0]
            cell_left = col_left + 38.75
            cell_right = col_right
            bottom = float(code_word[3])
            lower_rules = [(left, right) for y, left, right in horizontal
                           if abs(y - bottom) < 0.6 and abs(left - cell_left) < 0.7
                           and abs(right - cell_right) < 0.7]
            if len(lower_rules) != 1:
                raise ValueError(f"T2203 Part 3 exception line {code} has no unique lower cell rule")
            dividers = [(top, end) for x, top, end in vertical
                        if abs(x - divider) < 0.6 and top <= center_y <= end]
            if not dividers:
                raise ValueError(f"T2203 Part 3 exception line {code} has no cents divider")
            field_id = f"T2203:{edition_id}:line_column:{code}.{('NL', 'PE', 'NS').index(jurisdiction_code) + 1}:0:decimal"
            field_top = float(code_word[1]) - 2.0
            part_label = "Part 3" if language == "en" else "Partie 3"
            line_label = "line" if language == "en" else "ligne"
            jurisdiction_label = "Jurisdiction" if language == "en" else "Administration"
            candidates.append({
                "field_id": field_id, "identifier_kind": "line_column", "printed_identifier": code,
                "occurrence": 0, "value_type": "decimal",
                "description": f"{part_label}, {line_label} {code}: {description}. "
                    f"{jurisdiction_label}: {localized_jurisdiction} ({jurisdiction_code}).",
                "page_index": 4, "bbox": [max(cell_left, float(plus[2]) + 0.5), field_top,
                                            cell_right - 0.5, bottom - 0.5],
                "label_bbox": [float(code_word[0]) - 1, float(code_word[1]) - 1,
                               float(code_word[2]) + 1, float(code_word[3]) + 1],
                "coordinate_space": "pymupdf_page_top_left_points",
                "extraction_method": "t2203-part3-exception-row-v1",
                "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
                "evidence": {"source_row_code_bbox": list(code_word[:4]),
                             "localized_source_description": description,
                             "jurisdiction_code": jurisdiction_code,
                             "jurisdiction": localized_jurisdiction,
                             "printed_plus_bbox": list(plus[:4]),
                             "cell_rule_x": [cell_left, cell_right],
                             "cell_bottom_y": bottom, "cents_divider_x": divider},
            })

        if language == "en":
            line58360_nlpe = "Amount from line 31400 of your return (maximum $1,000)"
            line58360_ns = "Amount from line 31400 of your return (maximum $1,173)"
            line58365 = "Children's wellness credit"
            line58500 = "Teacher school supply amount (maximum $500)"
        else:
            line58360_nlpe = "Montant de la ligne 31400 de votre déclaration (maximum 1 000 $)"
            line58360_ns = "Montant de la ligne 31400 de votre déclaration (maximum 1 173 $)"
            line58365 = "Crédit d'impôt pour le bien-être des enfants"
            line58500 = "Montant pour l'achat de fournitures scolaires par les enseignants (maximum 500 $)"
        for jurisdiction_code in ("NL", "PE"):
            add_cell("58360", jurisdiction_code, description=line58360_nlpe)
        add_cell("58360", "NS", description=line58360_ns)
        add_cell("58365", "PE", description=line58365)
        add_cell("58500", "PE", description=line58500)
        if len(candidates) != 5:
            raise ValueError("T2203 Part 3 exception extraction did not produce all expected cells")
        return candidates


def extract_t2203_final_credit_totals(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract the three boxed Part 3 non-refundable-credit totals on line D."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 total extraction requires an official language")
    codes = (("57890", 300.0, 396.0, 378.0, "NL"),
             ("57900", 396.0, 492.0, 474.0, "PE"),
             ("57910", 492.0, 588.0, 570.0, "NS"))
    with pymupdf.open(stream=pdf_bytes, filetype="pdf") as document:
        if len(document) < 5:
            raise ValueError("T2203 Part 3 page is missing")
        page = document[4]
        page_text = " ".join(page.get_text("text").split())
        marker = ("Total non-refundable tax credits Line B plus line C" if language == "en"
                  else "Total des crédits non remboursables Ligne B plus ligne C")
        if marker.casefold() not in page_text.casefold():
            raise ValueError("T2203 Part 3 final-credit instruction does not match the selected language")
        words = page.get_text("words")
        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []
        for drawing in page.get_drawings():
            for item in drawing["items"]:
                if item[0] != "l":
                    continue
                start, end = item[1], item[2]
                if abs(start.y - end.y) < 0.1:
                    left, right = sorted((float(start.x), float(end.x)))
                    horizontal.append((float(start.y), left, right))
                elif abs(start.x - end.x) < 0.1:
                    top, bottom = sorted((float(start.y), float(end.y)))
                    vertical.append((float(start.x), top, bottom))
        descriptions = (
            "Total non-refundable tax credits; line B plus line C" if language == "en"
            else "Total des crédits d'impôt non remboursables; ligne B plus ligne C"
        )
        localized_jurisdictions = {
            "NL": "Newfoundland and Labrador" if language == "en" else "Terre-Neuve-et-Labrador",
            "PE": "Prince Edward Island" if language == "en" else "Île-du-Prince-Édouard",
            "NS": "Nova Scotia" if language == "en" else "Nouvelle-Écosse",
        }
        candidates = []
        for column, (code, col_left, col_right, divider, jurisdiction_code) in enumerate(codes, 1):
            matches = [word for word in words if word[4] == code and col_left <= word[0] < col_right]
            if len(matches) != 1:
                raise ValueError(f"T2203 final-credit line {code} is not unique")
            code_word = matches[0]
            center_y = (float(code_word[1]) + float(code_word[3])) / 2
            equals = [word for word in words if word[4] == "="
                      and abs((word[0] + word[2]) / 2 - (col_left + 33.0)) < 3
                      and word[1] <= center_y <= word[3]]
            if len(equals) != 1:
                raise ValueError(f"T2203 final-credit line {code} equals marker is not unique")
            cell_left, cell_right = col_left + 38.75, col_right
            bottom = float(code_word[3])
            lower = [y for y, left, right in horizontal
                     if abs(y - bottom) < 0.6 and abs(left - cell_left) < 0.7
                     and abs(right - cell_right) < 0.7]
            upper = [y for y, left, right in horizontal
                     if y < center_y and abs(left - cell_left) < 0.7
                     and abs(right - cell_right) < 0.7]
            divider_matches = [1 for x, top, end in vertical
                               if abs(x - divider) < 0.6 and top <= center_y <= end]
            if len(lower) != 1 or not upper or not divider_matches:
                raise ValueError(f"T2203 final-credit line {code} has incomplete amount-cell boundaries")
            top = max(upper)
            if top >= center_y:
                raise ValueError(f"T2203 final-credit line {code} upper boundary is invalid")
            part_label = "Part 3" if language == "en" else "Partie 3"
            line_label = "line" if language == "en" else "ligne"
            jurisdiction_label = "Jurisdiction" if language == "en" else "Administration"
            candidates.append({
                "field_id": f"T2203:{edition_id}:line_column:{code}.{column}:0:decimal",
                "identifier_kind": "line_column", "printed_identifier": code,
                "occurrence": 0, "value_type": "decimal",
                "description": f"{part_label}, {line_label} {code}: {descriptions}. "
                    f"{jurisdiction_label}: {localized_jurisdictions[jurisdiction_code]} ({jurisdiction_code}).",
                "page_index": 4, "bbox": [max(cell_left, float(equals[0][2]) + 0.5),
                                            top + 0.5, cell_right - 0.5, bottom - 0.5],
                "label_bbox": [float(code_word[0]) - 1, float(code_word[1]) - 1,
                               float(code_word[2]) + 1, float(code_word[3]) + 1],
                "coordinate_space": "pymupdf_page_top_left_points",
                "extraction_method": "t2203-part3-final-credit-total-v1",
                "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
                "evidence": {"row_code_bbox": list(code_word[:4]),
                             "formula_text": marker, "jurisdiction_code": jurisdiction_code,
                             "equals_bbox": list(equals[0][:4]), "top_rule_y": top,
                             "bottom_rule_y": bottom, "decimal_divider_x": divider},
            })
        return candidates


def extract_t2203_lettered_credit_fields(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Use PDFPlumber for NL/PE/NS lettered A/B/C values and rules."""
    return _extract_t2203_lettered_credit_fields_pdfplumber(pdf_bytes, edition_id, language)

def extract_t2203_credit_rate_bases(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Use PDFPlumber to extract the six inputs used for amounts A and B."""
    return _extract_t2203_credit_rate_bases_pdfplumber(pdf_bytes, edition_id, language)

def extract_t2203_western_credit_block(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Use PDFPlumber for western Part 3 calculation cells and rules."""
    return _extract_t2203_western_credit_block_pdfplumber(pdf_bytes, edition_id, language)

def extract_t2203_western_table_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract the shared SK/AB/BC Part 3 rows with PDFPlumber."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 western table extraction requires an official language")
    rows = {
        "58080": "Amount from line 58080 on worksheet" if language == "en" else "Montant de la feuille de travail pour la ligne 58080",
        "58120": "Amount from line 58120 on worksheet" if language == "en" else "Montant de la feuille de travail pour la ligne 58120",
        "58240": "Amount from line 30800 of your return" if language == "en" else "Montant de la ligne 30800 de votre déclaration",
        "58280": "Amount from line 31000 of your return" if language == "en" else "Montant de la ligne 31000 de votre déclaration",
        "58300": "Amount from line 31200 of your return" if language == "en" else "Montant de la ligne 31200 de votre déclaration",
        "58305": "Amount from line 31217 of your return" if language == "en" else "Montant de la ligne 31217 de votre déclaration",
        "58440": "Amount from line 58440 on worksheet" if language == "en" else "Montant de la feuille de travail pour la ligne 58440",
        "58480": "Amount from line 58480 on worksheet" if language == "en" else "Montant de la feuille de travail pour la ligne 58480",
        "58520": "Amount from line 31900 of your return" if language == "en" else "Montant de la ligne 31900 de votre déclaration",
        "58560": "Amount from Schedule (S11) or (S11)MJ" if language == "en" else "Montant de l'annexe (S11) ou (S11)MJ",
    }
    jurisdictions = (
        (4, "SK", "Saskatchewan", 326.75, 396.5, 378.0),
        (5, "AB", "Alberta", 422.75, 492.5, 474.0),
        (6, "BC", "British Columbia" if language == "en" else "Colombie-Britannique",
         518.75, 588.5, 570.0),
    )
    return _extract_t2203_three_column_table_candidates(
        pdf_bytes, edition_id, language, page_index=8, table_name="western",
        section_marker="Part 3" if language == "en" else "Partie 3",
        rows=rows, jurisdictions=jurisdictions,
        extraction_method="t2203-part3-western-table-v1", require_plus_markers=True,
    )

def _extract_t2203_three_column_table_candidates(
    pdf_bytes: bytes,
    edition_id: str,
    language: str,
    *,
    page_index: int,
    table_name: str,
    section_marker: str,
    rows: dict[str, str],
    jurisdictions: tuple[tuple[int, str, str, float, float, float], ...],
    extraction_method: str,
    require_plus_markers: bool = False,
    anchor_aliases: Mapping[str, str] | None = None,
) -> list[dict[str, Any]]:
    """Extract a verified three-column amount grid using PDFPlumber."""
    return _extract_t2203_three_column_table_pdfplumber(
        pdf_bytes, edition_id, language, page_index=page_index, table_name=table_name,
        section_marker=section_marker, rows=rows, jurisdictions=jurisdictions,
        extraction_method=extraction_method, require_plus_markers=require_plus_markers,
        anchor_aliases=anchor_aliases,
    )

def extract_t2203_nb428mj_page43_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Use PDFPlumber for the New Brunswick worksheet on page 43."""
    return _extract_t2203_nb428mj_page43_pdfplumber(pdf_bytes, edition_id, language)



def extract_t2203_nb428mj_page43_rules(
    edition_id: str, language: str, candidates: Sequence[Mapping[str, Any]],
    related_candidates: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve NB428MJ worksheet sources, formulas, and Part 3 transfers."""
    if language not in {"en","fr"}:
        raise ValueError("T2203 NB428MJ page-43 rules require an official language")
    by_line: dict[str,dict[int,str]]={}
    for field in candidates: by_line.setdefault(str(field["printed_identifier"]),{})[int(field["occurrence"])]=str(field["field_id"])
    fr=language=="fr"
    text=({"age_source":"Enter line 23600 of the return; apply the printed age-amount thresholds and maximum.",
        "age_difference":"Subtract the $44,945 income threshold from line 2; enter zero if negative.",
        "age_rate":"Multiply line 4 by the 15% applicable rate.","age_result":"Subtract line 6 from the $6,037 maximum; enter zero if negative.",
        "spouse_source":"Enter the spouse's net income from line 23600.","base_diff":"Subtract line 2 from the $14,124 base amount; enter zero if negative.",
        "eligible_source":"Enter the eligible dependant's net income from line 23600.",
        "infirm_source":"Enter the dependant's net income from line 23600.","claimed":"Enter the amount already claimed for this dependant on line 58160 in Part 3.",
        "allowable":"Subtract line 4 from line 3; enter zero if negative.","sum":"Add the allowable amounts on line 5 for the dependant columns."} if not fr else {
        "age_source":"Inscrivez la ligne 23600 de la déclaration; appliquez les seuils et le maximum imprimés pour le montant en raison de l'âge.",
        "age_difference":"Soustrayez le seuil de revenu de 44 945 $ de la ligne 2; inscrivez zéro si le résultat est négatif.",
        "age_rate":"Multipliez la ligne 4 par le taux applicable de 15 %.","age_result":"Soustrayez la ligne 6 du maximum de 6 037 $; inscrivez zéro si le résultat est négatif.",
        "spouse_source":"Inscrivez le revenu net de l'époux ou conjoint de fait selon la ligne 23600.","base_diff":"Soustrayez la ligne 2 du montant de base de 14 124 $; inscrivez zéro si le résultat est négatif.",
        "eligible_source":"Inscrivez le revenu net de la personne à charge admissible selon la ligne 23600.",
        "infirm_source":"Inscrivez le revenu net de la personne à charge selon la ligne 23600.","claimed":"Inscrivez le montant déjà demandé pour cette personne à charge à la ligne 58160 dans la partie 3.",
        "allowable":"Soustrayez la ligne 4 de la ligne 3; inscrivez zéro si le résultat est négatif.","sum":"Additionnez les montants admissibles de la ligne 5 des colonnes des personnes à charge."})
    def fid(group,line,occ=0):
        return next(str(f["field_id"]) for f in candidates
                    if f["evidence"]["worksheet_group"]==group
                    and f["printed_identifier"]==line and int(f["occurrence"])==occ)
    def add(key,source_key,inputs,outputs,constants=None,condition=None):
        rules.append({"rule_id":f"T2203:{edition_id}:nb428mj-page43:{key}","rule_kind":"calculation_instruction",
            "rule_text":text[source_key],"logic_status":"written_only","extraction_method":"t2203-nb428mj-page43-v1",
            "source_page_index":42,"input_field_ids":inputs,"output_field_ids":outputs,"condition_text":condition,
            "evidence":{"form_section":"Worksheet NB428MJ","localized_source_text":text[source_key],"fixed_constants":constants or []}})
    rules=[]
    add("age-line2-source","age_source",[],[fid("age","2")],["line 23600","$6,037 maximum","$44,945 threshold","$85,192 upper threshold"])
    add("age-line4-zero-floor","age_difference",[fid("age","2")],[fid("age","4")],["$44,945 threshold"])
    add("age-line6-rate","age_rate",[fid("age","4")],[fid("age","6")],["15%"])
    add("age-line7-zero-floor","age_result",[fid("age","6")],[fid("age","7")],["$6,037 maximum"])
    destinations={str(f.get("printed_identifier")):str(f["field_id"]) for f in related_candidates if f.get("identifier_kind")=="line_column" and f.get("evidence",{}).get("jurisdiction_code")=="NB"}
    for line,group in (("58080","age"),):
        if line not in destinations: raise ValueError(f"T2203 NB line {line} destination is missing")
        add(f"{group}-part3-transfer","age_result",[fid(group,"7")],[destinations[line]])
    for group,line,source in (("spouse","58120","spouse_source"),("eligible","58160","eligible_source")):
        source_id=next(str(f["field_id"]) for f in candidates if f["evidence"]["worksheet_group"]==group and f["printed_identifier"]=="2")
        result_id=next(str(f["field_id"]) for f in candidates if f["evidence"]["worksheet_group"]==group and f["printed_identifier"]=="3")
        add(f"{group}-line2-source",source,[],[source_id],["line 23600"])
        add(f"{group}-line3-zero-floor","base_diff",[source_id],[result_id],["$14,124 base amount","$10,499 maximum"])
        if line not in destinations: raise ValueError(f"T2203 NB line {line} destination is missing")
        add(f"{group}-part3-transfer","base_diff",[result_id],[destinations[line]])
    for occ in (1,2,3):
        group=f"infirm{occ}"
        field_by_line={str(f["printed_identifier"]):str(f["field_id"]) for f in candidates if f["evidence"]["worksheet_group"]==group}
        add(f"{group}-line2-source","infirm_source",[],[field_by_line["2"]],["line 23600"])
        add(f"{group}-line3-zero-floor","base_diff",[field_by_line["2"]],[field_by_line["3"]],["$14,124 base amount","$5,839 maximum per dependant"])
        add(f"{group}-line4-existing-claim","claimed",[],[field_by_line["4"]])
        add(f"{group}-line5-zero-floor","allowable",[field_by_line["3"],field_by_line["4"]],[field_by_line["5"]])
    line5=[next(str(f["field_id"]) for f in candidates if f["evidence"]["worksheet_group"]==f"infirm{occ}" and f["printed_identifier"]=="5") for occ in (1,2,3)]
    total=fid("infirm-total","6")
    add("dependants-line6-sum","sum",line5,[total])
    if "58200" not in destinations: raise ValueError("T2203 NB line 58200 destination is missing")
    add("dependants-line6-part3-transfer","sum",[total],[destinations["58200"]])
    if len(rules)!=25: raise ValueError("T2203 NB428MJ page 43 must yield 25 written-only rules")
    return rules


def extract_t2203_central_58040_candidate(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map Manitoba's single-jurisdiction Part 3 basic-personal-amount cell."""
    return _extract_t2203_central_58040_pdfplumber(pdf_bytes, edition_id, language)


def extract_t2203_central_table_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract repeated NB/ON/MB Part 3 amount cells from printed page 7."""
    rows = {
        "58080": ("Amount from line 58080 on worksheet" if language == "en"
                  else "Montant de la feuille de travail pour la ligne 58080"),
        "58120": ("Amount from line 58120 on worksheet" if language == "en"
                  else "Montant de la feuille de travail pour la ligne 58120"),
        "58160": ("Amount from line 58160 on worksheet" if language == "en"
                  else "Montant de la feuille de travail pour la ligne 58160"),
        "58240": ("Amount from line 30800 of your return" if language == "en"
                  else "Montant de la ligne 30800 de votre déclaration"),
        "58280": ("Amount from line 31000 of your return" if language == "en"
                  else "Montant de la ligne 31000 de votre déclaration"),
        "58300": ("Amount from line 31200 of your return" if language == "en"
                  else "Montant de la ligne 31200 de votre déclaration"),
        "58305": ("Amount from line 31217 of your return" if language == "en"
                  else "Montant de la ligne 31217 de votre déclaration"),
        "58440": ("Amount from line 58440 on worksheet" if language == "en"
                  else "Montant de la feuille de travail pour la ligne 58440"),
        "58480": ("Amount from line 58480 on worksheet" if language == "en"
                  else "Montant de la feuille de travail pour la ligne 58480"),
        "58560": ("Amount from Schedule (S11) or (S11)MJ" if language == "en"
                  else "Montant de l'annexe (S11) ou (S11)MJ"),
        "58640": ("Amount from Schedule (S2)MJ" if language == "en"
                  else "Montant de l'annexe (S2)MJ"),
        "ME": ("Amount from line ME on worksheet" if language == "en"
               else "Montant de la feuille de travail pour la ligne FM"),
        "58729": ("Amount from line 58729 on worksheet" if language == "en"
                  else "Montant de la feuille de travail pour la ligne 58729"),
    }
    jurisdictions = (
        (7, "NB", "New Brunswick" if language == "en" else "Nouveau-Brunswick", 326.75, 396.5, 378.0),
        (8, "ON", "Ontario", 422.75, 492.5, 474.0),
        (9, "MB", "Manitoba", 518.75, 588.5, 570.0),
    )

    section_marker = (
        "Part 3 – Provincial and territorial non-refundable tax credits (NB, ON, and MB)"
        if language == "en" else
        "Partie 3 – Crédits d'impôt non remboursables provinciaux et territoriaux (NB, ON et MB)"
    )
    return _extract_t2203_three_column_table_candidates(
        pdf_bytes, edition_id, language, page_index=6, table_name="central",
        section_marker=section_marker, rows=rows, jurisdictions=jurisdictions,
        extraction_method="t2203-part3-central-table-v1", require_plus_markers=True,
        anchor_aliases={"ME": "FM"} if language == "fr" else None,
    )


def extract_t2203_central_58185_candidate(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract the Ontario caregiver worksheet destination on Part 3 page 7."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 central line 58185 extraction requires an official language")
    row = {"58185": (
        "ON: Amount from line 58185 on Worksheet ON428MJ (1)" if language == "en" else
        "ON : Montant de la feuille de travail ON428MJ pour la ligne 58185 (1)")}
    jurisdictions = ((8, "ON", "Ontario", 422.75, 492.5, 474.0),)
    marker = (
        "Part 3 – Provincial and territorial non-refundable tax credits (NB, ON, and MB)"
        if language == "en" else
        "Partie 3 – Crédits d'impôt non remboursables provinciaux et territoriaux (NB, ON et MB)")
    return _extract_t2203_three_column_table_candidates(
        pdf_bytes, edition_id, language, page_index=6, table_name="central-ontario-caregiver",
        section_marker=marker, rows=row, jurisdictions=jurisdictions,
        extraction_method="t2203-part3-central-58185-v1", require_plus_markers=True,
    )



def extract_t2203_central_58600_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Use PDFPlumber to map the two central Part 3 line-58600 cells."""
    return _extract_t2203_central_58600_pdfplumber(pdf_bytes, edition_id, language)

def extract_t2203_central_58200_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map the NB and MB line-58200 cells fed by the infirm-dependant worksheet."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 central line 58200 extraction requires an official language")
    rows = {
        "58200": ("NB and MB: Amount from line 58200 on worksheet" if language == "en"
                  else "NB et MB : Montant de la feuille de travail pour la ligne 58200"),
    }
    jurisdictions = (
        (7, "NB", "New Brunswick" if language == "en" else "Nouveau-Brunswick", 326.75, 396.5, 378.0),
        (9, "MB", "Manitoba", 518.75, 588.5, 570.0),
    )
    section_marker = (
        "Part 3 – Provincial and territorial non-refundable tax credits (NB, ON, and MB)"
        if language == "en" else
        "Partie 3 – Crédits d'impôt non remboursables provinciaux et territoriaux (NB, ON et MB)"
    )
    return _extract_t2203_three_column_table_candidates(
        pdf_bytes, edition_id, language, page_index=6, table_name="central-infirm",
        section_marker=section_marker, rows=rows, jurisdictions=jurisdictions,
        extraction_method="t2203-part3-central-58200-v1", require_plus_markers=True,
    )


def extract_t2203_central_58400_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map the NB and MB line-58400 caregiver-amount destinations."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 central line 58400 extraction requires an official language")
    rows = {"58400": ("Amount from line 58400 on worksheet" if language == "en"
                       else "Montant de la feuille de travail pour la ligne 58400")}
    jurisdictions = (
        (7, "NB", "New Brunswick" if language == "en" else "Nouveau-Brunswick", 326.75, 396.5, 378.0),
        (9, "MB", "Manitoba", 518.75, 588.5, 570.0),
    )
    section_marker = (
        "Part 3 – Provincial and territorial non-refundable tax credits (NB, ON, and MB)"
        if language == "en" else
        "Partie 3 – Crédits d'impôt non remboursables provinciaux et territoriaux (NB, ON et MB)"
    )
    return _extract_t2203_three_column_table_candidates(
        pdf_bytes, edition_id, language, page_index=6, table_name="central-caregiver",
        section_marker=section_marker, rows=rows, jurisdictions=jurisdictions,
        extraction_method="t2203-part3-central-58400-v1", require_plus_markers=True,
    )


def extract_t2203_territorial_table_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract shared YT/NT/NU Part 3 amount rows from printed page 11."""
    rows = {
        "58080": ("Amount from line 30100 of your return" if language == "en"
                  else "Montant de la ligne 30100 de votre déclaration"),
        "58120": ("Amount from line 30300 of your return" if language == "en"
                  else "Montant de la ligne 30300 de votre déclaration"),
        "58160": (
            "YT: Amount from line 30400 of your return NT and NU: Amount from line 58160 on worksheet"
            if language == "en" else
            "YT : Montant de la ligne 30400 de votre déclaration NT et NU : "
            "Montant de la feuille de travail pour la ligne 58160"
        ),
        "58360": (
            "YT and NU residents only: Amount from line 31400 of your return (maximum $2,000) "
            "NT residents only: Amount from line 31400 of your return (maximum $1,000)"
            if language == "en" else
            "Résidents de YT et de NU seulement : Montant de la ligne 31400 de votre déclaration "
            "(maximum 2 000 $) Résidents de NT seulement : Montant de la ligne 31400 de votre "
            "déclaration (maximum 1 000 $)"
        ),
        "58240": ("Amount from line 30800 of your return" if language == "en"
                  else "Montant de la ligne 30800 de votre déclaration"),
        "58280": ("Amount from line 31000 of your return" if language == "en"
                  else "Montant de la ligne 31000 de votre déclaration"),
        "58300": ("Amount from line 31200 of your return" if language == "en"
                  else "Montant de la ligne 31200 de votre déclaration"),
        "58305": ("Amount from line 31217 of your return" if language == "en"
                  else "Montant de la ligne 31217 de votre déclaration"),
        "58440": ("Amount from line 31600 of your return" if language == "en"
                  else "Montant de la ligne 31600 de votre déclaration"),
        "58480": ("Amount from line 31800 of your return" if language == "en"
                  else "Montant de la ligne 31800 de votre déclaration"),
        "58520": ("Amount from line 31900 of your return" if language == "en"
                  else "Montant de la ligne 31900 votre déclaration"),
        "58560": ("Amount from Schedule (S11) or (S11)MJ" if language == "en"
                  else "Montant de l'annexe (S11) ou (S11)MJ"),
        "58600": ("Total territorial amounts designated to you by a student" if language == "en"
                  else "Total des montants territoriaux désignés à vous par un"),
        "58640": ("Amount from Schedule (S2)MJ" if language == "en"
                  else "Montant de l'annexe (S2)MJ"),
        "58729": ("Amount from line 33199 of your return" if language == "en"
                  else "Montant de la ligne 33199 de votre déclaration"),
    }
    jurisdictions = (
        (10, "YT", "Yukon", 326.75, 396.5, 378.0),
        (11, "NT", "Northwest Territories" if language == "en" else "Territoires du Nord-Ouest",
         422.75, 492.5, 474.0),
        (12, "NU", "Nunavut", 518.75, 588.5, 570.0),
    )
    section_marker = (
        "Part 3 – Provincial and territorial non-refundable tax credits (YT, NT, and NU)"
        if language == "en" else
        "Partie 3 – Crédits d'impôt non remboursables provinciaux et territoriaux (YT, NT et NU)"
    )
    return _extract_t2203_three_column_table_candidates(
        pdf_bytes, edition_id, language, page_index=10, table_name="territorial",
        section_marker=section_marker, rows=rows, jurisdictions=jurisdictions,
        extraction_method="t2203-part3-territorial-table-v1", require_plus_markers=True,
    )


def extract_t2203_territorial_optional_rows(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract YT-only and NT/NU shared Part 3 rows with bounded cell grids."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 territorial table extraction requires an official language")
    section_marker = (
        "Part 3 – Provincial and territorial non-refundable tax credits (YT, NT, and NU)"
        if language == "en" else
        "Partie 3 – Crédits d'impôt non remboursables provinciaux et territoriaux (YT, NT et NU)"
    )
    yukon_rows = {
        "58170": ("Amount from line 30425 of your return" if language == "en"
                  else "Montant de la ligne 30425 de votre déclaration"),
        "58180": ("Amount from line 30450 of your return" if language == "en"
                  else "Montant de la ligne 30450 de votre déclaration"),
        "58189": ("Amount from line 30500 of your return" if language == "en"
                  else "Montant de la ligne 30500 de votre déclaration"),
        "58310": ("Amount from line 31260 of your return" if language == "en"
                  else "Montant de la ligne 31260 de votre déclaration"),
        "58326": ("Children's arts amount" if language == "en"
                  else "Montant pour les activités artistiques des enfants"),
        "58330": ("Amount from line 31300 of your return" if language == "en"
                  else "Montant de la ligne 31300 de votre déclaration"),
        "ME": ("Amount from line ME on worksheet" if language == "en"
               else "Montant de la feuille de travail pour la ligne FM"),
    }
    shared_rows = {
        "58200": ("Amount from line 58200 on worksheet" if language == "en"
                  else "Montant de la feuille de travail pour la ligne 58200"),
        "58400": ("Amount from line 58400 on worksheet" if language == "en"
                  else "Montant de la feuille de travail pour la ligne 58400"),
        "ME": ("Amount from line ME on worksheet" if language == "en"
               else "Montant de la feuille de travail pour la ligne FM"),
    }
    yukon = _extract_t2203_three_column_table_candidates(
        pdf_bytes, edition_id, language, page_index=10, table_name="territorial-yukon",
        section_marker=section_marker, rows=yukon_rows,
        jurisdictions=((10, "YT", "Yukon", 326.75, 396.5, 378.0),),
        extraction_method="t2203-part3-territorial-yukon-row-v1",
        require_plus_markers=True,
        anchor_aliases={"ME": "FM" if language == "fr" else "ME"},
    )
    northwest_and_nunavut = _extract_t2203_three_column_table_candidates(
        pdf_bytes, edition_id, language, page_index=10, table_name="territorial-nt-nu",
        section_marker=section_marker, rows=shared_rows,
        jurisdictions=(
            (11, "NT", "Northwest Territories" if language == "en" else "Territoires du Nord-Ouest",
             422.75, 492.5, 474.0),
            (12, "NU", "Nunavut", 518.75, 588.5, 570.0),
        ),
        extraction_method="t2203-part3-territorial-nt-nu-row-v1",
        require_plus_markers=True,
        anchor_aliases={"ME": "FM" if language == "fr" else "ME"},
    )
    # Preserve secondary box IDs without creating duplicate value destinations.
    _attach_t2203_territorial_optional_aliases_pdfplumber(pdf_bytes, northwest_and_nunavut)
    return [*yukon, *northwest_and_nunavut]


def extract_t2203_western_special_rows(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Use PDFPlumber to extract western Part 3 special rows."""
    return _extract_t2203_western_special_rows_pdfplumber(pdf_bytes, edition_id, language)

def extract_t2203_western_additional_inputs(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Extract the remaining amount and count inputs from the SK/AB/BC grid."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 western input extraction requires an official language")
    rows = {
        "58160": ("Amount from line 58160 on worksheet" if language == "en"
                  else "Montant de la feuille de travail pour la ligne 58160", ("SK", "AB", "BC")),
        "58175": ("Amount from line 58175 on Worksheet BC428MJ" if language == "en"
                  else "Montant de la feuille de travail BC428MJ pour la ligne 58175", ("BC",)),
        "58200": ("Amount from line 58200 on worksheet" if language == "en"
                  else "Montant de la feuille de travail pour la ligne 58200", ("SK", "AB")),
        "58210": ("Number of children" if language == "en" else "Nombre d'enfants", ("SK",)),
        "58220": ("Senior supplementary amount" if language == "en"
                  else "Montant supplémentaire en raison de l'âge", ("SK",)),
        "58360": ("Amount from line 31400 of your return" if language == "en"
                  else "Montant de la ligne 31400 de votre déclaration", ("SK", "AB", "BC")),
        "58600": ("Total provincial amounts designated to you by a student" if language == "en"
                  else "Total des montants provinciaux désignés à vous par un étudiant", ("BC",)),
        ("ME" if language == "en" else "FM"): (
            "Amount from line ME on worksheet" if language == "en"
            else "Montant de la feuille de travail pour la ligne FM", ("SK", "AB", "BC"),
        ),
    }
    columns = {
        "SK": (4, "Saskatchewan", 326.75, 396.5, 378.0),
        "AB": (5, "Alberta", 422.75, 492.5, 474.0),
        "BC": (6, "British Columbia" if language == "en" else "Colombie-Britannique",
               518.75, 588.5, 570.0),
    }
    with pymupdf.open(stream=pdf_bytes, filetype="pdf") as document:
        if len(document) < 9:
            raise ValueError("T2203 western Part 3 worksheet page is missing")
        page = document[8]
        words = page.get_text("words")
        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []
        rectangles: list[pymupdf.Rect] = []
        for drawing in page.get_drawings():
            for item in drawing["items"]:
                if item[0] == "re":
                    rectangles.append(pymupdf.Rect(item[1]))
                elif item[0] == "l":
                    a, b = item[1], item[2]
                    if abs(a.y - b.y) < 0.1:
                        horizontal.append((float(a.y), *sorted((float(a.x), float(b.x)))))
                    elif abs(a.x - b.x) < 0.1:
                        vertical.append((float(a.x), *sorted((float(a.y), float(b.y)))))
        candidates: list[dict[str, Any]] = []
        for code, (expected_label, jurisdictions) in rows.items():
            anchors = [word for word in words if word[4] == code and word[0] > 250]
            if len(anchors) != 1:
                raise ValueError(f"T2203 western input row code {code} is not unique")
            label_bbox = [float(value) for value in anchors[0][:4]]
            center_y = (label_bbox[1] + label_bbox[3]) / 2
            for jurisdiction_code in jurisdictions:
                column, name, col_left, col_right, divider = columns[jurisdiction_code]
                cell_left, cell_right = col_left + 12.0, col_right
                matching = []
                for y, x0, x1 in horizontal:
                    if abs(y - center_y) > 18 or x0 > cell_left + 0.5 or x1 < cell_right - 0.5:
                        continue
                    spans = [(y0, y1) for x, y0, y1 in vertical
                             if abs(x - divider) < 0.6 and y0 - 0.6 <= center_y <= y1 + 0.6]
                    matching.extend(spans)
                bounds = {(round(top, 2), round(bottom, 2)) for top, bottom in matching}
                if len(bounds) != 1:
                    raise ValueError(
                        f"T2203 western input row {code} has ambiguous bounds for {jurisdiction_code}"
                    )
                top, bottom = next(iter(bounds))
                row_text = " ".join(page.get_textbox(pymupdf.Rect(24, top, 326, bottom)).split())
                if expected_label.casefold() not in row_text.casefold():
                    raise ValueError(f"T2203 western input row {code} description is not verified")
                divider_segments = [(y0, y1) for x, y0, y1 in vertical
                                    if abs(x - divider) < 0.6 and abs(y0 - top) < 0.6
                                    and abs(y1 - bottom) < 0.6]
                if len(divider_segments) != 1 or not any(
                    abs(y - bottom) < 0.6 and x0 <= cell_left + 0.5 and x1 >= cell_right - 0.5
                    for y, x0, x1 in horizontal
                ):
                    raise ValueError(f"T2203 western input row {code} lacks complete cell boundaries")
                canonical_code = "ME" if code == "FM" else code
                field_id = f"T2203:{edition_id}:line_column:{canonical_code}.{column}:0:decimal"
                candidates.append({
                    "field_id": field_id, "identifier_kind": "line_column",
                    "printed_identifier": code, "occurrence": 0, "value_type": "decimal",
                    "description": (
                        f"Part 3, line {code}: {row_text}. Jurisdiction: {name} ({jurisdiction_code})."
                        if language == "en" else
                        f"Partie 3, ligne {code} : {row_text}. Administration : {name} ({jurisdiction_code})."
                    ),
                    "page_index": 8,
                    "bbox": [cell_left + 0.5, top + 0.5, cell_right - 0.5, bottom - 0.5],
                    "label_bbox": label_bbox, "coordinate_space": "pymupdf_page_top_left_points",
                    "extraction_method": "t2203-part3-western-additional-input-v1",
                    "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
                    "evidence": {
                        "source_row_label": row_text, "source_row_bbox": [24, top, 326, bottom],
                        "row_code_bbox": label_bbox, "jurisdiction_code": jurisdiction_code,
                        "jurisdiction": name, "row_top_rule_y": top, "row_bottom_rule_y": bottom,
                        "cell_border_x": [cell_left, cell_right], "decimal_divider_x": divider,
                        "source_page_index": 8,
                    },
                })

        # Line 56120 records the dependant's net income in a separate amount
        # cell with a printed dollars/cents divider.
        income_anchors = [word for word in words if word[4] == "56120"
                          and 170 < word[0] < 210 and 110 < word[1] < 135]
        if len(income_anchors) != 1:
            raise ValueError("T2203 western dependant-income identifier is not unique")
        income_anchor = income_anchors[0]
        income_center = (income_anchor[1] + income_anchor[3]) / 2
        income_dividers = [(x, y0, y1) for x, y0, y1 in vertical
                           if 250 < x < 260 and y0 - 0.6 <= income_center <= y1 + 0.6]
        income_label = ("Dependant's net income" if language == "en"
                        else "Revenu net de la personne à charge")
        if len(income_dividers) != 1:
            raise ValueError("T2203 western dependant-income amount cell is not uniquely bounded")
        income_divider, income_top, income_bottom = income_dividers[0]
        income_bottoms = [y for y, x0, x1 in horizontal
                          if abs(y - income_bottom) < 0.6
                          and x0 <= 204.5 and x1 >= 273.0]
        income_source = " ".join(page.get_textbox(
            pymupdf.Rect(24, income_top, 274, income_bottom),
        ).split())
        if (len(income_bottoms) != 1
                or income_label.casefold() not in income_source.casefold()):
            raise ValueError("T2203 western dependant-income amount cell is not uniquely bounded")
        income_id = f"T2203:{edition_id}:line:56120:0:decimal"
        candidates.append({
            "field_id": income_id, "identifier_kind": "line", "printed_identifier": "56120",
            "occurrence": 0, "value_type": "decimal",
            "description": (f"Part 3, line 56120: {income_source}." if language == "en"
                           else f"Partie 3, ligne 56120 : {income_source}."),
            "page_index": 8, "bbox": [204.45, income_top + 0.5, 273.2, income_bottom - 0.5],
            "label_bbox": [float(income_anchor[0]) - 150, income_top,
                           float(income_anchor[2]), income_bottom],
            "coordinate_space": "pymupdf_page_top_left_points",
            "extraction_method": "t2203-part3-western-additional-input-v1",
            "status": "geometry_candidate_review_required", "decimal_divider_x": income_divider,
            "evidence": {"source_row_label": income_source,
                         "source_row_bbox": [24.0, income_top, 274.0, income_bottom],
                         "row_code_bbox": list(income_anchor[:4]), "jurisdiction_code": None,
                         "cell_border_x": [204.0, 273.5], "decimal_divider_x": income_divider,
                         "source_page_index": 8},
        })

        # Line 58209 is the only numeric-count input on the page. Its outlined
        # rectangle sits before the printed multiplication and amount output.
        count_anchor = [word for word in words if word[4] == "58209" and word[0] < 250]
        count_rects = [rect for rect in rectangles
                       if 200 < rect.x0 < 205 and 185 < rect.y0 < 195
                       and 20 < rect.width < 30 and 10 < rect.height < 15]
        if len(count_anchor) != 1 or len(count_rects) != 1:
            raise ValueError("T2203 western child-count input lacks a unique printed label and cell")
        count_rect = count_rects[0]
        count_id = f"T2203:{edition_id}:line_column:58209.4:0:integer"
        count_label = "Number of children" if language == "en" else "Nombre d'enfants"
        candidates.append({
            "field_id": count_id, "identifier_kind": "line_column", "printed_identifier": "58209",
            "occurrence": 0, "value_type": "integer",
            "description": (f"Part 3, line 58209: {count_label} (SK)." if language == "en"
                           else f"Partie 3, ligne 58209 : {count_label} (SK)."),
            "page_index": 8,
            "bbox": [count_rect.x0 + 0.5, count_rect.y0 + 0.5,
                     count_rect.x1 - 0.5, count_rect.y1 - 0.5],
            "label_bbox": [float(value) for value in count_anchor[0][:4]],
            "coordinate_space": "pymupdf_page_top_left_points",
            "extraction_method": "t2203-part3-western-additional-input-v1",
            "status": "geometry_candidate_review_required", "decimal_divider_x": None,
            "evidence": {"source_row_label": count_label, "source_cell_bbox": list(count_rect),
                         "jurisdiction_code": "SK", "source_page_index": 8},
        })

        # The Saskatchewan Schedule 9 line 13 amount is a separate row below
        # line 58729. English and French use different vertical row spacing.
        line13_words = [word for word in words if word[4] == "13" and word[0] < 160 and word[1] > 590]
        if len(line13_words) != 1:
            raise ValueError("T2203 western Schedule 9 line 13 description is not unique")
        line13_anchor = line13_words[0]
        line13_center = (line13_anchor[1] + line13_anchor[3]) / 2
        s9_divider = [(y0, y1) for x, y0, y1 in vertical
                      if abs(x - 378.2) < 0.6 and y0 - 0.6 <= line13_center <= y1 + 0.6]
        if len(s9_divider) != 1:
            raise ValueError("T2203 western Schedule 9 line 13 amount cell is not uniquely bounded")
        s9_top, s9_bottom = s9_divider[0]
        source_rect = pymupdf.Rect(24, s9_top, 326, s9_bottom)
        localized_text = " ".join(page.get_textbox(source_rect).split())
        source_row = "line 13 of Schedule 9" if language == "en" else "ligne 13 de l'annexe 9"
        if source_row.casefold() not in localized_text.casefold():
            raise ValueError("T2203 western Schedule 9 line 13 description is not verified")
        pluses = [word for word in words if word[4] == "+" and 326 < word[0] < 340
                  and s9_top - 0.6 <= (word[1] + word[3]) / 2 <= s9_bottom + 0.6]
        if len(pluses) != 1:
            raise ValueError("T2203 western Schedule 9 line 13 amount cell is not uniquely marked")
        s9_id = f"T2203:{edition_id}:line_column:13.4:0:decimal"
        candidates.append({
            "field_id": s9_id, "identifier_kind": "line_column", "printed_identifier": "13",
            "occurrence": 0, "value_type": "decimal",
            "description": (f"Part 3, Schedule 9 line 13: {localized_text}. Jurisdiction: Saskatchewan (SK)."
                           if language == "en" else
                           f"Partie 3, ligne 13 de l'annexe 9 : {localized_text}. Administration : Saskatchewan (SK)."),
            "page_index": 8, "bbox": [338.95, s9_top + 0.5, 396.0, s9_bottom - 0.5],
            "label_bbox": [24.0, s9_top, 326.0, s9_bottom],
            "coordinate_space": "pymupdf_page_top_left_points",
            "extraction_method": "t2203-part3-western-additional-input-v1",
            "status": "geometry_candidate_review_required", "decimal_divider_x": 378.2,
            "evidence": {"source_row_label": localized_text,
                         "source_row_bbox": [24.0, s9_top, 326.0, s9_bottom],
                         "jurisdiction_code": "SK", "row_top_rule_y": s9_top,
                         "row_bottom_rule_y": s9_bottom, "decimal_divider_x": 378.2,
                         "source_page_index": 8},
        })
        if len(candidates) != 18:
            raise ValueError("T2203 western additional input extraction did not produce all 18 expected cells")
        child_count_text = (
            "Number of children × $7,704 = line 58210" if language == "en"
            else "Nombre d'enfants × 7 704 $ = ligne 58210"
        )
        child_rule = {
            "rule_id": f"T2203:{edition_id}:part3:western-child-count-amount",
            "rule_kind": "calculation", "rule_text": child_count_text,
            "logic_status": "written_only",
            "extraction_method": "t2203-part3-western-child-count-v1",
            "source_page_index": 8,
            "input_field_ids": [count_id],
            "output_field_ids": [
                candidate["field_id"] for candidate in candidates
                if candidate["printed_identifier"] == "58210"
            ],
            "evidence": {"source_text": child_count_text,
                         "input_row_code_bbox": list(count_anchor[0][:4]),
                         "output_row_code_bbox": next(
                             candidate["evidence"]["row_code_bbox"] for candidate in candidates
                             if candidate["printed_identifier"] == "58210"
                         )},
        }
        return candidates, [child_rule]


def extract_t2203_western_subtotals(
    pdf_bytes: bytes,
    edition_id: str,
    language: str,
    preceding_candidates: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Map both printed western-grid subtotal outputs and their written directions."""
    return _extract_t2203_western_subtotals_pdfplumber(
        pdf_bytes, edition_id, language, preceding_candidates,
    )


def infer_adjacent_underlined_region(
    label_bbox: list[float] | tuple[float, float, float, float],
    vector_items: list[dict[str, Any]],
    *,
    alignment_tolerance: float = 3.0,
    adjacency_tolerance: float = 5.0,
) -> dict[str, Any] | None:
    """Return a review candidate when a label ends immediately before an underlined cell.

    The heuristic requires a horizontal rule aligned to the label's lower edge and a
    vertical divider connected to that rule. It returns geometry evidence only; it
    does not assign a value type, printed identifier, or writable field mapping.
    """
    x0, y0, x1, y1 = (float(value) for value in label_bbox)
    horizontal_rules = [
        item for item in vector_items
        if item.get("item_type") == "line"
        and abs(float(item["y1"]) - float(item["y0"])) <= 0.1
        and -alignment_tolerance <= float(item["y0"]) - y1 <= alignment_tolerance
        and 0 <= float(item["x0"]) - x1 <= adjacency_tolerance
        and float(item["x1"]) - float(item["x0"]) >= 20
    ]
    for rule in sorted(horizontal_rules, key=lambda item: abs(float(item["y0"]) - y1)):
        dividers = [
            item for item in vector_items
            if item.get("item_type") == "line"
            and abs(float(item["x1"]) - float(item["x0"])) <= 0.1
            and float(rule["x0"]) < float(item["x0"]) < float(rule["x1"])
            and abs(float(item["y1"]) - float(rule["y0"])) <= alignment_tolerance
            and float(item["y0"]) < float(rule["y0"])
        ]
        if not dividers:
            continue
        divider = min(dividers, key=lambda item: float(item["x0"]))
        return {
            "bbox": [
                float(rule["x0"]), float(divider["y0"]),
                float(rule["x1"]), float(rule["y1"]),
            ],
            "coordinate_space": rule["coordinate_space"],
            "status": "geometry_candidate_review_required",
            "extraction_method": "label-adjacent-underlined-cell-v1",
            "evidence": {
                "label_bbox": [x0, y0, x1, y1],
                "lower_rule": [float(rule["x0"]), float(rule["y0"]),
                               float(rule["x1"]), float(rule["y1"])],
                "vertical_divider": [float(divider["x0"]), float(divider["y0"]),
                                     float(divider["x1"]), float(divider["y1"])],
            },
        }
    return None
