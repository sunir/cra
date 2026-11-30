"""PDFPlumber implementation of selected specialized static-layout extractors."""

from __future__ import annotations

import re
import struct
from io import BytesIO
from typing import Any

import pdfplumber


ROWS = (
    ("52100", "NL"), ("52110", "PE"), ("52120", "NS"), ("52130", "NB"),
    ("52140", "QC"), ("52150", "ON"), ("52160", "MB"), ("52170", "SK"),
    ("52180", "AB"), ("52190", "BC"), ("52210", "YT"), ("52200", "NT"),
    ("52230", "NU"), ("52220", "OTHER"),
)


def _localized_label_tokens_present(labels: list[str], page_text: str) -> bool:
    """Check localized wording despite interleaved columns and fused word boundaries."""
    page_tokens = set(re.findall(r"[^\W_]+", page_text.casefold()))
    for label in labels:
        for token in re.findall(r"[^\W_]+", label.casefold()):
            if token not in page_tokens and not (
                len(token) >= 6 and any(word.startswith(token) for word in page_tokens)
            ):
                return False
    return True


def _extract_t2203_three_column_table_pdfplumber(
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
    anchor_aliases: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    """Extract three-column Part 3 amount grids using PDFPlumber geometry."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 Part 3 table extraction requires an official language")
    with pdfplumber.open(BytesIO(pdf_bytes)) as document:
        if len(document.pages) <= page_index:
            raise ValueError(f"T2203 {table_name} Part 3 page is missing")
        page = document.pages[page_index]
        words = page.extract_words(x_tolerance=1.5, y_tolerance=3)
        page_text = " ".join(word["text"] for word in words)
        if not _localized_label_tokens_present([section_marker], page_text):
            raise ValueError(f"T2203 {table_name} Part 3 heading does not match the selected language")

        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []

        def add_segment(x0: float, top: float, x1: float, bottom: float) -> None:
            if abs(top - bottom) < 0.1:
                horizontal.append((float(top), *sorted((float(x0), float(x1)))))
            elif abs(x0 - x1) < 0.1:
                vertical.append((float(x0), *sorted((float(top), float(bottom)))))

        for line in page.lines:
            add_segment(line["x0"], line["top"], line["x1"], line["bottom"])
        for rect in page.rects:
            x0, top, x1, bottom = (rect[key] for key in ("x0", "top", "x1", "bottom"))
            add_segment(x0, top, x1, top)
            add_segment(x1, top, x1, bottom)
            add_segment(x1, bottom, x0, bottom)
            add_segment(x0, bottom, x0, top)
        for curve in page.curves:
            points = [(float(x), float(y)) for x, y in curve.get("pts", [])]
            for (x0, y0), (x1, y1) in zip(points, points[1:]):
                add_segment(x0, y0, x1, y1)

        candidates: list[dict[str, Any]] = []
        for code, expected_label in rows.items():
            printed_code = (anchor_aliases or {}).get(code, code)
            anchors = [word for word in words if word["text"] == printed_code and word["x0"] > 250]
            if len(anchors) != 1:
                raise ValueError(f"T2203 {table_name} row code {code} is not unique")
            anchor = anchors[0]
            label_bbox = [float(anchor[key]) for key in ("x0", "top", "x1", "bottom")]
            center_y = (label_bbox[1] + label_bbox[3]) / 2
            first_divider = jurisdictions[0][5]
            row_segments = [(y0, y1) for x, y0, y1 in vertical
                            if abs(x - first_divider) < 0.6
                            and y0 - 0.5 <= center_y <= y1 + 0.5]
            if len(row_segments) != 1:
                raise ValueError(f"T2203 {table_name} row {code} has no unique cell-height evidence")
            top, bottom = row_segments[0]
            max_height = 48.5 if table_name == "territorial" and code == "58360" else 36.5
            if not 11.5 <= bottom - top <= max_height:
                raise ValueError(f"T2203 {table_name} row {code} has unexpected height")
            label_top = min(top, label_bbox[1] - 1)
            label_bottom = max(bottom, label_bbox[3] + 1)
            label_words = [word for word in words if word is not anchor and word["x0"] >= 23.5
                           and word["x1"] <= 327.25 and word["bottom"] >= label_top
                           and word["top"] <= label_bottom]
            # PyMuPDF's content-stream order put the row-code marker before the
            # description in this family. Preserve that stable display order.
            label = " ".join([printed_code, *(word["text"] for word in label_words)])
            if not _localized_label_tokens_present([expected_label], label):
                raise ValueError(f"T2203 {table_name} row {code} description is not verified")
            for column, jurisdiction_code, jurisdiction, left, right, divider in jurisdictions:
                header_words = [word for word in words
                                if left - 20 <= (word["x0"] + word["x1"]) / 2 <= right
                                and 50 <= (word["top"] + word["bottom"]) / 2 <= 78]
                header = " ".join(word["text"] for word in header_words)
                header_tokens = set(re.findall(r"[^\W_]+", header.casefold()))
                if (not _localized_label_tokens_present([jurisdiction], header)
                        or jurisdiction_code.casefold() not in header_tokens):
                    raise ValueError(f"T2203 {table_name} column {jurisdiction_code} heading is not verified")
                cell_left = left + 12.0
                dividers = [(y0, y1) for x, y0, y1 in vertical
                            if abs(x - divider) < 0.6 and abs(y0 - top) < 0.6
                            and abs(y1 - bottom) < 0.6]
                if len(dividers) != 1:
                    raise ValueError(f"T2203 {table_name} row {code} column {jurisdiction_code} lacks a cents divider")
                if require_plus_markers:
                    plus_markers = [word for word in words if word["text"] == "+"
                                    and left < word["x0"] < left + 13
                                    and word["top"] < bottom and word["bottom"] > top]
                    if len(plus_markers) != 1:
                        raise ValueError(f"T2203 {table_name} row {code} column {jurisdiction_code} lacks a unique input marker")
                if not any(abs(y - bottom) < 0.6 and x0 <= cell_left + 0.5
                           and x1 >= right - 0.5 for y, x0, x1 in horizontal):
                    raise ValueError(f"T2203 {table_name} row {code} column {jurisdiction_code} lacks a lower rule")
                field_id = f"T2203:{edition_id}:line_column:{code}.{column}:0:decimal"
                candidates.append({
                    "field_id": field_id, "identifier_kind": "line_column",
                    "printed_identifier": printed_code, "occurrence": 0, "value_type": "decimal",
                    "description": (
                        f"Part 3, line {code}: {label}. Jurisdiction: {jurisdiction} ({jurisdiction_code})."
                        if language == "en" else
                        f"Partie 3, ligne {code} : {label}. Administration : {jurisdiction} ({jurisdiction_code})."
                    ),
                    "page_index": page_index,
                    "bbox": [cell_left + 0.5, top + 0.5, right - 0.5, bottom - 0.5],
                    "label_bbox": label_bbox,
                    "coordinate_space": "pymupdf_page_top_left_points",
                    "extraction_method": extraction_method,
                    "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
                    "evidence": {
                        "source_row_label": label,
                        "source_row_bbox": [24, top, 326.75, bottom], "row_code_bbox": label_bbox,
                        "jurisdiction_code": jurisdiction_code, "jurisdiction": jurisdiction,
                        "jurisdiction_heading": header,
                        "jurisdiction_heading_bbox": [left - 20, 50, right, 78],
                        "row_top_rule_y": top, "row_bottom_rule_y": bottom,
                        "cell_border_x": [cell_left, right], "decimal_divider_x": divider,
                        "source_page_index": page_index,
                    },
                })
        expected_count = len(rows) * len(jurisdictions)
        if len(candidates) != expected_count:
            raise ValueError(
                f"T2203 {table_name} extraction produced {len(candidates)} of {expected_count} expected cells"
            )
        return candidates


def _extract_t2203_ab428mj_page80_medical_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract Alberta other-dependant medical-expense worksheet cells (page 80)."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 Alberta page-80 extraction requires en or fr")
    en = language == "en"
    title = ("Allowable amount of medical expenses for other dependants" if en else
             "Montant admissible des frais médicaux pour d'autres personnes à charge")
    columns = ((302.75, 372.25, 354., "Dependant" if en else "Personne"),
               (401.75, 471.25, 453., "Dependant" if en else "Personne"),
               (500.75, 570.25, 552., "Dependant" if en else "Personne"))
    row_bounds = (("1", 78., 90., 81.),
                  ("2", 90., 114. if en else 123., 105. if en else 114.),
                  ("3", 114. if en else 123., 126. if en else 135., 117. if en else 126.))
    total = (500.75, 570.25, 552., 132. if en else 138., 156. if en else 162., 147. if en else 153.)
    with pdfplumber.open(BytesIO(pdf_bytes)) as doc:
        if len(doc.pages) < 80:
            raise ValueError("T2203 Alberta page 80 is missing")
        page = doc.pages[79]
        text = page.extract_text() or ""
        if not _localized_label_tokens_present([title, "58729"], text):
            raise ValueError("T2203 Alberta page 80 source text mismatch")
        verticals: list[tuple[float, float, float]] = []

        def add_vertical(x: float, y0: float, y1: float) -> None:
            if abs(x - round(x, 4)) < .0001 and y1 >= y0:
                verticals.append((float(x), float(y0), float(y1)))

        for line in page.lines:
            if abs(line["x0"] - line["x1"]) < .1:
                add_vertical(line["x0"], min(line["top"], line["bottom"]), max(line["top"], line["bottom"]))
        for rect in page.rects:
            for xkey in ("x0", "x1"):
                add_vertical(rect[xkey], rect["top"], rect["bottom"])
        for curve in page.curves:
            points = [(float(x), float(y)) for x, y in curve.get("pts", [])]
            for (x0, y0), (x1, y1) in zip(points, points[1:]):
                if abs(x0 - x1) < .1:
                    add_vertical(x0, min(y0, y1), max(y0, y1))
        words = page.extract_words(x_tolerance=1.5, y_tolerance=3)
        out = []
        for occ, (x0, x1, divider, header) in enumerate(columns):
            header_text = f"{header} {occ + 1}" if en else f"Personne à charge {occ + 1}"
            matches = [match for match in page.search(re.escape(header_text), regex=True, case=True, return_chars=False)
                       if 55 < match["top"] < 78]
            if len(matches) != 1:
                raise ValueError(f"T2203 Alberta page-80 dependant header {occ + 1} is not unique")
            header_box = [float(matches[0][key]) for key in ("x0", "top", "x1", "bottom")]
            if not en:
                # Match PyMuPDF's search_for text-quad height on the CRA French template.
                header_box[1] += .418
                header_box[3] += .074
            for step, top, bottom, marker_y in row_bounds:
                if not any(abs(x - divider) < .4 and y0 <= top + .7 and y1 >= bottom - .7
                           for x, y0, y1 in verticals):
                    raise ValueError(f"T2203 Alberta page-80 cents divider is missing for {step}/{occ}")
                markers = [word for word in words if word["text"] == step
                           and abs(word["x0"] - 576.) < 1.2 and abs(word["top"] - marker_y) < 1.2]
                if len(markers) != 1:
                    raise ValueError(f"T2203 Alberta page-80 line marker {step}/{occ} is not unique")
                out.append({"field_id": f"T2203:{edition_id}:ab428mj-page80:58729:{step}:{occ}:decimal",
                    "identifier_kind": "worksheet_step", "printed_identifier": step, "section_id": "58729",
                    "occurrence": occ, "value_type": "decimal",
                    "description": (f"Alberta other-dependant medical expenses, line {step}, dependant {occ + 1}." if en else
                        f"Frais médicaux pour les autres personnes à charge, ligne {step}, personne à charge {occ + 1}."),
                    "page_index": 79, "bbox": [x0 + .5, top + .5, x1 - .5, bottom - .5],
                    "label_bbox": header_box,
                    "coordinate_space": "pymupdf_page_top_left_points", "decimal_divider_x": divider,
                    "extraction_method": "t2203-ab428mj-page80-v1", "status": "geometry_candidate_review_required",
                    "evidence": {"localized_source_text": title, "cell_bounds": [x0, top, x1, bottom],
                        "decimal_divider_x": divider, "runtime_anchor_text": header_text,
                        "printed_operators_excluded": True}})
        x0, x1, divider, top, bottom, _marker_y = total
        if not any(abs(x - divider) < .4 and y0 <= top + .7 and y1 >= bottom - .7
                   for x, y0, y1 in verticals):
            raise ValueError("T2203 Alberta page-80 total cents divider is missing")
        total_label = "on line 58729" if en else "à la ligne 58729"
        matches = page.search(re.escape(total_label), regex=True, case=True, return_chars=False)
        if len(matches) != 1:
            raise ValueError("T2203 Alberta page-80 total instruction is not unique")
        out.append({"field_id": f"T2203:{edition_id}:ab428mj-page80:58729:4:0:decimal",
            "identifier_kind": "worksheet_step", "printed_identifier": "4", "section_id": "58729",
            "occurrence": 0, "value_type": "decimal",
            "description": ("Alberta other-dependant medical expenses total transferred to line 58729." if en else
                "Total des frais médicaux admissibles pour les autres personnes à charge, transféré à la ligne 58729."),
            "page_index": 79, "bbox": [x0 + .5, top + .5, x1 - .5, bottom - .5],
            "label_bbox": [float(matches[0][key]) for key in ("x0", "top", "x1", "bottom")],
            "coordinate_space": "pymupdf_page_top_left_points", "decimal_divider_x": divider,
            "extraction_method": "t2203-ab428mj-page80-v1", "status": "geometry_candidate_review_required",
            "evidence": {"localized_source_text": title, "cell_bounds": [x0, top, x1, bottom],
                "decimal_divider_x": divider, "runtime_anchor_text": total_label,
                "printed_operators_excluded": True}})
        if len(out) != 10:
            raise ValueError(f"T2203 Alberta page-80 expected 10 fields, found {len(out)}")
        return out


def _extract_t2203_ab428mj_page81_supplemental_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract Alberta line-61545 supplemental-credit worksheet cells (page 81)."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 Alberta page-81 extraction requires en or fr")
    en = language == "en"
    title = "Alberta supplemental tax credit" if en else "Crédit d'impôt supplémentaire de l'Alberta"
    specs: list[tuple[str, int, str, float, float, float | None, float, float, float, float]] = []
    for line in range(1, 20):
        top = 45. + 12. * (line - 1)
        specs.append((str(line), 0, "decimal", 500.75, 570.25, 552., top, top + 12., 576., top + 3.))
    specs += [("20", 0, "percentage", 500.75, 560.5, None, 273., 285., 576., 276.),
              ("21", 0, "decimal", 500.75, 570.25, 552., 285., 297., 576., 288.)]
    for line, top in (("22", 330.), ("23", 342.), ("24", 354.)):
        specs.append((line, 0, "decimal", 401.75, 471.25, 453., top, top + 12., 477., top + 3.))
    shift = 0. if en else -18.
    for line, top in (("26", 378.), ("27", 390.)):
        marker_x = (378. if en else 360.) if line == "26" else -1.
        marker_y = top + 3. if line == "26" else -1.
        specs.append((line, 0, "percentage", 302.75 + shift, 362.5 + shift, None,
                      top, top + 12., marker_x, marker_y))
    specs.append(("27", 1, "percentage", 401.75, 460.5, None, 390., 402., 477., 393.))
    for line, top in (("28", 402.), ("29", 414.), ("31", 438.), ("33", 462.)):
        specs.append((line, 0, "decimal", 500.75, 570.25, 552., top, top + 12., 576., top + 3.))
    specs.append(("35", 0, "decimal", 500.75, 570.25, 552., 486., 510., 576., 501.))
    with pdfplumber.open(BytesIO(pdf_bytes)) as doc:
        if len(doc.pages) < 81:
            raise ValueError("T2203 Alberta page 81 is missing")
        page = doc.pages[80]
        text = page.extract_text() or ""
        if not _localized_label_tokens_present([title, "61545"], text):
            raise ValueError("T2203 Alberta page 81 source text mismatch")
        verticals: list[tuple[float, float, float]] = []
        horizontals: list[tuple[float, float, float]] = []

        def add_segment(x0: float, y0: float, x1: float, y1: float) -> None:
            if abs(x0 - x1) < .1:
                verticals.append((float(x0), *sorted((float(y0), float(y1)))))
            if abs(y0 - y1) < .1:
                horizontals.append((float(y0), *sorted((float(x0), float(x1)))))

        for line in page.lines:
            add_segment(line["x0"], line["top"], line["x1"], line["bottom"])
        for rect in page.rects:
            x0, y0, x1, y1 = (float(rect[key]) for key in ("x0", "top", "x1", "bottom"))
            for segment in ((x0, y0, x1, y0), (x1, y0, x1, y1),
                            (x1, y1, x0, y1), (x0, y1, x0, y0)):
                add_segment(*segment)
        for curve in page.curves:
            points = [(float(x), float(y)) for x, y in curve.get("pts", [])]
            for (x0, y0), (x1, y1) in zip(points, points[1:]):
                add_segment(x0, y0, x1, y1)
        words = page.extract_words(x_tolerance=1.5, y_tolerance=3)
        out = []
        for line, occ, value_type, x0, x1, divider, top, bottom, mx, my in specs:
            if divider is not None:
                if not any(abs(x - divider) < .4 and y0 <= top + .7 and y1 >= bottom - .7
                           for x, y0, y1 in verticals):
                    raise ValueError(f"T2203 Alberta page-81 divider missing at line {line}/{occ}")
            else:
                boundary_y = bottom if line == "27" and occ == 1 else top
                if not any(abs(y - boundary_y) < .7 and left <= x0 + .7 and right >= x1 - .7
                           for y, left, right in horizontals):
                    raise ValueError(f"T2203 Alberta page-81 percentage cell missing at line {line}/{occ}")
            if line == "27" and occ == 0:
                anchor = "Line 25 minus line 26" if en else "Ligne 25 moins ligne 26"
                markers = [[float(match[key]) for key in ("x0", "top", "x1", "bottom")]
                           for match in page.search(re.escape(anchor), regex=True, case=True, return_chars=False)]
            else:
                markers = [[float(word[key]) for key in ("x0", "top", "x1", "bottom")]
                           for word in words if word["text"] == line
                           and abs(word["x0"] - mx) < 1.3 and abs(word["top"] - my) < 1.3]
            if len(markers) != 1:
                raise ValueError(f"T2203 Alberta page-81 marker {line}/{occ} is not unique")
            if value_type == "percentage":
                pct_y = top + 3. if my < 0 else my
                pct = [word for word in words if word["text"] == "%" and abs(word["top"] - pct_y) < 2.
                       and word["x0"] >= x1 - 1.]
                if not pct:
                    raise ValueError(f"T2203 Alberta page-81 percent sign missing at line {line}/{occ}")
            source = (f"Alberta supplemental-credit worksheet line {line}" if en else
                      f"Feuille de travail du crédit supplémentaire de l'Alberta, ligne {line}")
            out.append({"field_id": f"T2203:{edition_id}:ab428mj-page81:61545:{line}:{occ}:{value_type}",
                "identifier_kind": "worksheet_step", "printed_identifier": line, "section_id": "61545",
                "occurrence": occ, "value_type": value_type,
                "description": source + (f", occurrence {occ + 1}." if en else f", occurrence {occ + 1}."),
                "page_index": 80, "bbox": [x0 + .4, top + .35, x1 - .4, bottom - .35],
                "label_bbox": markers[0], "coordinate_space": "pymupdf_page_top_left_points",
                "decimal_divider_x": divider, "extraction_method": "t2203-ab428mj-page81-v1",
                "status": "geometry_candidate_review_required",
                "evidence": {"localized_source_text": title,
                    "cell_bounds": [489., top, 570., bottom] if line == "35" else [x0, top, x1, bottom],
                    "decimal_divider_x": divider, "printed_identifier_bbox": markers[0],
                    "runtime_anchor_text": (("Line 25 minus line 26" if en else "Ligne 25 moins ligne 26")
                        if line == "27" and occ == 0 else line),
                    "printed_percent_excluded": value_type == "percentage", "printed_operators_excluded": True,
                    "fixed_constants_excluded": ["100%", "8%", "$4,800", "25%" if en else "25 %"],
                    "duplicate_line_occurrence": occ == 1}})
        if len(out) != 32:
            raise ValueError(f"T2203 Alberta page-81 expected 32 cells, found {len(out)}")
        return out


def _extract_t2203_nt428mj_page94_political_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map NT428MJ political contribution, credit, and tax-output rows on page 94."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NT428MJ page-94 extraction requires en or fr")
    en = language == "en"
    lines = ([
        "Northwest Territories political contributions made in 2025",
        "Northwest Territories political contributions tax credit (use Worksheet NT428MJ) (maximum $500)",
        'Line 30 minus 32 (if negative, enter "0")',
        "Enter this amount on line 11 in Part 5 of your Form T2203.",
    ] if en else [
        "Contributions politiques des Territoires du Nord-Ouest versées en 2025",
        "Crédit d'impôt des Territoires du Nord-Ouest pour contributions politiques (utilisez la feuille de travail NT428MJ) (maximum 500 $)",
        'Ligne 30 moins ligne 32 (si négatif, inscrivez « 0 »)',
        "Inscrivez ce montant à la ligne 11 de la partie 5 de votre formulaire T2203.",
    ])
    specs = (("31", 381., 444., None, 636., 648., 468., 638.96),
             ("32", 500.75, 570.50, 552., 648., 660., 576., 650.96),
             ("33", 500.75, 570.50, 552., 660., 684., 576., 674.96))
    if not en:
        specs = (("31", 381., 444., None, 657., 669., 468., 659.96),
                 ("32", 500.75, 570.50, 552., 669., 693., 576., 683.96),
                 ("33", 500.75, 570.50, 552., 693., 717., 576., 707.96))
    with pdfplumber.open(BytesIO(pdf_bytes)) as document:
        if len(document.pages) <= 93:
            raise ValueError("T2203 NT428MJ page 94 is missing")
        page = document.pages[93]
        words = page.extract_words(x_tolerance=1.5, y_tolerance=3)
        text = " ".join(word["text"] for word in words)
        heading = "Form NT428MJ" if en else "Formulaire NT428MJ"
        if not _localized_label_tokens_present([heading, "62550", *lines], text):
            raise ValueError("T2203 NT428MJ page-94 localized political rows do not match")
        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []

        def add_segment(x0: float, y0: float, x1: float, y1: float) -> None:
            if abs(y0 - y1) < .1:
                horizontal.append((float(y0), *sorted((float(x0), float(x1)))))
            elif abs(x0 - x1) < .1:
                vertical.append((float(x0), *sorted((float(y0), float(y1)))))

        for line in page.lines:
            add_segment(line["x0"], line["top"], line["x1"], line["bottom"])
        for rect in page.rects:
            x0, y0, x1, y1 = (float(rect[key]) for key in ("x0", "top", "x1", "bottom"))
            for segment in ((x0, y0, x1, y0), (x1, y0, x1, y1),
                            (x1, y1, x0, y1), (x0, y1, x0, y0)):
                add_segment(*segment)
        for curve in page.curves:
            points = [(float(x), float(y)) for x, y in curve.get("pts", [])]
            for (x0, y0), (x1, y1) in zip(points, points[1:]):
                add_segment(x0, y0, x1, y1)
        fields = []
        for line, x0, x1, divider, top, bottom, marker_x, marker_y in specs:
            markers = [word for word in words if word["text"] == line
                       and abs(word["x0"] - marker_x) < 1.2 and abs(word["top"] - marker_y) < 1.2]
            lower = any(abs(y - bottom) < .25 and left <= x0 + .8 and right >= x1 - .8
                        for y, left, right in horizontal)
            decimal = (True if divider is None else
                any(abs(x - divider) < .25 and y0 <= top + .8 and y1 >= bottom - .8
                    for x, y0, y1 in vertical))
            right_edge = (True if line != "31" else
                any(abs(x - x1) < .25 and y0 <= top + .8 and y1 >= bottom - .8
                    for x, y0, y1 in vertical))
            left_border = line != "33" or any(abs(x - 489.) < .25 and y0 <= top + .8
                and y1 >= bottom - .8 for x, y0, y1 in vertical)
            if len(markers) != 1 or not lower or not decimal or not right_edge or not left_border:
                raise ValueError(f"T2203 NT428MJ line {line} political cell geometry is incomplete")
            fields.append({"field_id": f"T2203:{edition_id}:nt428mj-page94:line:{line}:0:decimal",
                "identifier_kind": "line", "printed_identifier": line, "occurrence": 0,
                "section_id": "NT428MJ-political-contributions", "value_type": "decimal",
                "description": lines[int(line) - 31] + ".", "page_index": 93,
                "bbox": [x0 + .4, top + .4, x1 - .4, bottom - .4],
                "label_bbox": [float(markers[0][key]) for key in ("x0", "top", "x1", "bottom")],
                "coordinate_space": "pymupdf_page_top_left_points",
                "extraction_method": "t2203-nt428mj-page94-political-v1",
                "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
                "evidence": {"form_section": "NT428MJ political contributions and final tax",
                    "localized_source_text": lines[int(line) - 31], "printed_line": line,
                    "source_page_index": 93, "cell_x": [x0, x1], "cell_y": [top, bottom],
                    "decimal_divider_x": divider, "printed_operators_excluded": line in {"32", "33"}}})
        return fields


def _extract_t2203_yt428mj_page93_medical_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map the three Yukon medical-expense worksheet cells on printed page 93."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 YT428MJ page-93 extraction requires en or fr")
    en = language == "en"
    title = "Worksheet YT428MJ" if en else "Feuille de travail YT428MJ"
    section = ("Allowable amount of medical expenses for self" if en else
               "Montant admissible des frais médicaux pour vous-même")
    source_lines = ([
        "Medical expenses from line 33099 of your return",
        "Enter whichever is less: $2,834 or 3% of the amount on line 23600 of your return.",
        'Line 1 minus line 2 (if negative, enter "0")',
    ] if en else [
        "Frais médicaux selon la ligne 33099 de votre déclaration",
        "Inscrivez le montant le moins élevé : 2 834 $ ou 3 % du montant de la ligne 23600 de votre déclaration.",
        'Ligne 1 moins ligne 2 (si négatif, inscrivez « 0 »)',
    ])
    specs = (("1", 488.75, 570.25, 552., 153., 165., 155.96),
             ("2", 500.75, 570.50, 552., 165., 177., 167.96),
             ("3", 500.75, 570.50, 552., 177., 201., 191.96))
    with pdfplumber.open(BytesIO(pdf_bytes)) as document:
        if len(document.pages) <= 92:
            raise ValueError("T2203 YT428MJ medical worksheet page 93 is missing")
        page = document.pages[92]
        words = page.extract_words(x_tolerance=1.5, y_tolerance=3)
        text = " ".join(word["text"] for word in words)
        if not _localized_label_tokens_present([title, section, *source_lines,
                                                "line 33099" if en else "ligne 33099",
                                                "line 23600" if en else "ligne 23600"], text):
            raise ValueError("T2203 YT428MJ page-93 localized medical text does not match")
        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []

        def add_segment(x0: float, y0: float, x1: float, y1: float) -> None:
            if abs(y0 - y1) < .1:
                horizontal.append((float(y0), *sorted((float(x0), float(x1)))))
            elif abs(x0 - x1) < .1:
                vertical.append((float(x0), *sorted((float(y0), float(y1)))))

        for line in page.lines:
            add_segment(line["x0"], line["top"], line["x1"], line["bottom"])
        for rect in page.rects:
            x0, y0, x1, y1 = (float(rect[key]) for key in ("x0", "top", "x1", "bottom"))
            for segment in ((x0, y0, x1, y0), (x1, y0, x1, y1),
                            (x1, y1, x0, y1), (x0, y1, x0, y0)):
                add_segment(*segment)
        for curve in page.curves:
            points = [(float(x), float(y)) for x, y in curve.get("pts", [])]
            for (x0, y0), (x1, y1) in zip(points, points[1:]):
                add_segment(x0, y0, x1, y1)
        fields = []
        for line, x0, x1, divider, top, bottom, marker_y in specs:
            markers = [word for word in words if word["text"] == line
                       and abs(word["x0"] - 576.) < 1.2 and abs(word["top"] - marker_y) < 1.2]
            lower = any(abs(y - bottom) < .2 and left <= x0 + .8 and right >= x1 - .8
                        for y, left, right in horizontal)
            has_divider = any(abs(x - divider) < .2 and y0 <= top + .8 and y1 >= bottom - .8
                              for x, y0, y1 in vertical)
            left_border = (line != "3" or any(abs(x - 489.) < .2 and y0 <= top + .8 and y1 >= bottom - .8
                                               for x, y0, y1 in vertical))
            if len(markers) != 1 or not lower or not has_divider or not left_border:
                raise ValueError(f"T2203 YT428MJ page-93 line {line} cell geometry is incomplete")
            fields.append({"field_id": f"T2203:{edition_id}:yt428mj-page93:medical:line:{line}:0:decimal",
                "identifier_kind": "worksheet_step", "printed_identifier": line, "occurrence": 0,
                "value_type": "decimal", "description": source_lines[int(line) - 1] + ".",
                "page_index": 92, "bbox": [x0 + .4, top + .4, x1 - .4, bottom - .4],
                "label_bbox": [float(markers[0][key]) for key in ("x0", "top", "x1", "bottom")],
                "coordinate_space": "pymupdf_page_top_left_points",
                "extraction_method": "t2203-yt428mj-page93-medical-v1",
                "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
                "evidence": {"localized_source_text": source_lines[int(line) - 1],
                    "worksheet": "YT428MJ", "printed_line": line, "source_page_index": 92,
                    "cell_x": [x0, x1], "cell_y": [top, bottom], "decimal_divider_x": divider,
                    "printed_operators_excluded": line in {"2", "3"}}})
        return fields


def _extract_t2203_nu428mj_page100_dividend_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> dict[str, Any]:
    """Map the NU428MJ Part 4 line-13 dividend-credit destination on page 100."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NU428MJ line 13 requires en or fr")
    en = language == "en"
    phrase = ("Residents of Nunavut only: Nunavut dividend tax credit (use Worksheet NU428MJ)" if en else
              "Résidents du Nunavut seulement : Crédit d'impôt du Nunavut pour dividendes (utilisez la feuille de travail NU428MJ)")
    part_heading = ("Part 4 – Nunavut Tax (multiple jurisdictions)" if en else
                    "Partie 4 – Impôt du Nunavut (administrations multiples)")
    with pdfplumber.open(BytesIO(pdf_bytes)) as document:
        if len(document.pages) <= 99:
            raise ValueError("T2203 NU428MJ page 100 is missing")
        page = document.pages[99]
        words = page.extract_words(x_tolerance=1.5, y_tolerance=3)
        text = " ".join(word["text"] for word in words)
        if any(not _localized_label_tokens_present([label], text) for label in (part_heading, phrase)):
            raise ValueError("T2203 NU428MJ line-13 localized destination text does not match")
        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []

        def add_segment(x0: float, y0: float, x1: float, y1: float) -> None:
            if abs(y0 - y1) < .1:
                horizontal.append((float(y0), *sorted((float(x0), float(x1)))))
            elif abs(x0 - x1) < .1:
                vertical.append((float(x0), *sorted((float(y0), float(y1)))))

        for line in page.lines:
            add_segment(line["x0"], line["top"], line["x1"], line["bottom"])
        for rect in page.rects:
            x0, y0, x1, y1 = (float(rect[key]) for key in ("x0", "top", "x1", "bottom"))
            for segment in ((x0, y0, x1, y0), (x1, y0, x1, y1),
                            (x1, y1, x0, y1), (x0, y1, x0, y0)):
                add_segment(*segment)
        for curve in page.curves:
            points = [(float(x), float(y)) for x, y in curve.get("pts", [])]
            for (x0, y0), (x1, y1) in zip(points, points[1:]):
                add_segment(x0, y0, x1, y1)
        markers = [word for word in words if word["text"] == "13"
                   and abs(word["x0"] - 468.) < 1.2 and abs(word["top"] - 312.) < 1.2]
        has_bottom = any(abs(y - 321.) < .3 and left <= 393.0 and right >= 461.5
                         for y, left, right in horizontal)
        has_divider = any(abs(x - 444.) < .3 and top <= 297.5 and bottom >= 320.5
                          for x, top, bottom in vertical)
        if len(markers) != 1 or not has_bottom or not has_divider:
            raise ValueError("T2203 NU428MJ line-13 destination geometry is incomplete")
        return {"field_id": f"T2203:{edition_id}:nu428mj-page100:line:13:0:decimal",
            "identifier_kind": "line", "printed_identifier": "13", "section_id": "NU428MJ-Part4",
            "occurrence": 0, "value_type": "decimal", "description": phrase,
            "page_index": 99, "bbox": [393.25, 297.5, 462., 320.5],
            "label_bbox": [float(markers[0][key]) for key in ("x0", "top", "x1", "bottom")],
            "coordinate_space": "pymupdf_page_top_left_points",
            "extraction_method": "t2203-nu428mj-page100-dividend-v1", "status": "geometry_candidate_review_required",
            "decimal_divider_x": 444., "evidence": {"worksheet": "NU428MJ Part 4",
                "localized_source_text": phrase, "printed_identifier": "13",
                "cell_x": [392.75, 462.5], "cell_y": [297., 321.],
                "decimal_divider_x": 444., "printed_operators_excluded": True}}


def _extract_t2203_nt428mj_page94_dividend_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map the NT428MJ Part 4 line-13 dividend-credit destination on page 94."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NT428MJ line-13 destination requires en or fr")
    en = language == "en"
    phrase = ("Northwest Territories dividend tax credit (use Worksheet NT428MJ)" if en else
              "Crédit d'impôt des Territoires du Nord-Ouest pour dividendes (utilisez la feuille de travail NT428MJ)")
    with pdfplumber.open(BytesIO(pdf_bytes)) as document:
        if len(document.pages) <= 93:
            raise ValueError("T2203 NT428MJ page 94 is missing")
        page = document.pages[93]
        words = page.extract_words(x_tolerance=1.5, y_tolerance=3)
        text = " ".join(word["text"] for word in words)
        if not _localized_label_tokens_present([phrase], text):
            raise ValueError("T2203 NT428MJ line-13 localized destination text is missing")
        top, bottom, marker_y = (345., 369., 336.) if en else (366., 390., 357.)
        markers = [word for word in words if word["text"] == "13"
                   and abs(word["x0"] - 468.) < 1. and abs(word["top"] - marker_y) < 1.]
        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []

        def add_segment(x0: float, y0: float, x1: float, y1: float) -> None:
            if abs(y0 - y1) < .1:
                horizontal.append((float(y0), *sorted((float(x0), float(x1)))))
            elif abs(x0 - x1) < .1:
                vertical.append((float(x0), *sorted((float(y0), float(y1)))))

        for line in page.lines:
            add_segment(line["x0"], line["top"], line["x1"], line["bottom"])
        for rect in page.rects:
            x0, y0, x1, y1 = (float(rect[key]) for key in ("x0", "top", "x1", "bottom"))
            for segment in ((x0, y0, x1, y0), (x1, y0, x1, y1),
                            (x1, y1, x0, y1), (x0, y1, x0, y0)):
                add_segment(*segment)
        for curve in page.curves:
            points = [(float(x), float(y)) for x, y in curve.get("pts", [])]
            for (x0, y0), (x1, y1) in zip(points, points[1:]):
                add_segment(x0, y0, x1, y1)
        x0, x1, divider = 392.8, 462.5, 444.
        lower = any(abs(y - bottom) < .3 and left <= x0 + .8 and right >= x1 - .8
                    for y, left, right in horizontal)
        has_divider = any(abs(x - divider) < .3 and y0 <= top + .8 and y1 >= bottom - .8
                          for x, y0, y1 in vertical)
        if len(markers) != 1 or not lower or not has_divider:
            raise ValueError("T2203 NT428MJ line-13 destination geometry is incomplete")
        return [{"field_id": f"T2203:{edition_id}:nt428mj-page94:line:13:0:decimal",
            "identifier_kind": "line", "printed_identifier": "13", "section_id": "NT428MJ-Part4",
            "occurrence": 0, "value_type": "decimal", "description": phrase + ".",
            "page_index": 93, "bbox": [x0 + .5, top + .5, x1 - .5, bottom - .5],
            "label_bbox": [float(markers[0][key]) for key in ("x0", "top", "x1", "bottom")],
            "coordinate_space": "pymupdf_page_top_left_points",
            "extraction_method": "t2203-nt428mj-page94-dividend-v1",
            "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
            "evidence": {"form_section": "NT428MJ Part 4", "printed_line": "13",
                "localized_source_text": phrase, "cell_x": [x0, x1], "cell_y": [top, bottom],
                "decimal_divider_x": divider}}]


def _extract_t2203_bc428mj_page83_political_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map British Columbia political-contribution summary lines 51–53."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 BC political summary requires en or fr")
    en = language == "en"
    anchors = (("British Columbia political contributions made in 2025",
                "British Columbia political contribution tax credit (use Worksheet BC428MJ)",
                'Line 50 minus line 52 (if negative, enter "0")') if en else
               ("Contributions politiques de la Colombie-Britannique versées en 2025",
                "Crédit d'impôt de la Colombie-Britannique pour contributions politiques (utilisez la feuille de travail BC428MJ)",
                'Ligne 50 moins ligne 52 (si négatif, inscrivez « 0 »)'))
    specs = [
        ("51", 380.8, 462.5, 444., 420. if en else 444., 432. if en else 456., 468., 423. if en else 447.),
        ("52", 488.8, 570.5, 552., 432. if en else 456., 444. if en else 480., 576., 435. if en else 471.),
        ("53", 500.8, 570.5, 552., 444. if en else 480., 456. if en else 492., 576., 447. if en else 483.),
    ]
    descriptions = ({
        "51": "British Columbia political contributions made in 2025 (box 60400)",
        "52": "British Columbia political contribution tax credit from Worksheet BC428MJ (maximum $500)",
        "53": "Line 50 minus line 52, floored at zero",
    } if en else {
        "51": "Contributions politiques de la Colombie-Britannique versées en 2025 (case 60400)",
        "52": "Crédit d'impôt de la Colombie-Britannique pour contributions politiques selon la feuille de travail BC428MJ (maximum 500 $)",
        "53": "Ligne 50 moins ligne 52, avec un minimum de zéro",
    })
    with pdfplumber.open(BytesIO(pdf_bytes)) as doc:
        if len(doc.pages) <= 82:
            raise ValueError("T2203 BC page 83 is missing")
        page = doc.pages[82]
        words = page.extract_words(x_tolerance=1.5, y_tolerance=3)
        text = " ".join(word["text"] for word in words)
        if any(not _localized_label_tokens_present([anchor], text) for anchor in anchors):
            raise ValueError("T2203 BC political summary localized text does not match")
        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []

        def add_segment(x0: float, y0: float, x1: float, y1: float) -> None:
            if abs(y0 - y1) < .1:
                horizontal.append((float(y0), *sorted((float(x0), float(x1)))))
            elif abs(x0 - x1) < .1:
                vertical.append((float(x0), *sorted((float(y0), float(y1)))))

        for line in page.lines:
            add_segment(line["x0"], line["top"], line["x1"], line["bottom"])
        for rect in page.rects:
            x0, y0, x1, y1 = (float(rect[key]) for key in ("x0", "top", "x1", "bottom"))
            for segment in ((x0, y0, x1, y0), (x1, y0, x1, y1),
                            (x1, y1, x0, y1), (x0, y1, x0, y0)):
                add_segment(*segment)
        for curve in page.curves:
            points = [(float(x), float(y)) for x, y in curve.get("pts", [])]
            for (x0, y0), (x1, y1) in zip(points, points[1:]):
                add_segment(x0, y0, x1, y1)
        out = []
        french = not en
        for line, x0, x1, divider, top, bottom, marker_x, marker_y in specs:
            markers = [word for word in words if word["text"] == line
                       and abs(float(word["x0"]) - marker_x) < 1.2
                       and abs(float(word["top"]) - marker_y) < 1.2]
            if len(markers) != 1:
                raise ValueError(f"T2203 BC political line {line} marker is not unique")
            covered = x0
            for left, right in sorted((left, right) for y, left, right in horizontal
                                      if abs(y - bottom) < .25 and right >= x0 - .7 and left <= x1 + .7):
                if left > covered + .8:
                    break
                covered = max(covered, right)
            if covered < x1 - .7 or not any(abs(x - divider) < .25 and y0 - .3 <= top and y1 + .8 >= bottom
                                            for x, y0, y1 in vertical):
                raise ValueError(f"T2203 BC political line {line} cell boundary is missing")
            write_x0 = x0 + 12. if line in {"52", "53"} else x0
            out.append({"field_id": f"T2203:{edition_id}:bc428mj-page83:bc-political:{line}:0:decimal",
                "identifier_kind": "worksheet_step", "printed_identifier": line,
                "section_id": "BC428MJ-political-credit", "occurrence": 0, "value_type": "decimal",
                "description": descriptions[line] + ".", "page_index": 82,
                "bbox": [write_x0 + .4, top + .4, x1 - .4, bottom - .4],
                "label_bbox": [float(markers[0][key]) for key in ("x0", "top", "x1", "bottom")],
                "coordinate_space": "pymupdf_page_top_left_points", "decimal_divider_x": divider,
                "extraction_method": "t2203-bc428mj-page83-political-v1", "status": "geometry_candidate_review_required",
                "evidence": {"localized_source_text": anchors[int(line) - 51], "printed_line": line,
                    "cell_bounds": [write_x0, top, x1, bottom], "decimal_divider_x": divider,
                    "printed_operators_excluded": line in {"52", "53"},
                    "fixed_maximum_excluded": line == "52", "language_specific_wrapping": french}})
        return out


def _extract_t2203_nu428mj_page100_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map the Nunavut progressive-tax columns and line-9 result on page 100."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NU428MJ page 100 requires en or fr")
    en = language == "en"
    heading = ("Part 4 – Nunavut Tax (multiple jurisdictions)" if en else
               "Partie 4 – Impôt du Nunavut (administrations multiples)")
    branches = (
        ["Line 1 is $54,707 or less", "Line 1 is more than $54,707 but not more than $109,413",
         "Line 1 is more than $109,413 but not more than $177,881", "Line 1 is more than $177,881"]
        if en else
        ["La ligne 1 est de 54 707 $ ou moins", "La ligne 1 est plus de 54 707 $ mais pas plus que 109 413 $",
         "La ligne 1 est plus de 109 413 $ mais pas plus que 177 881 $", "La ligne 1 est plus de 177 881 $"])
    line9_text = ("Nunavut tax on taxable income from line 8." if en else
                  "Impôt du Nunavut sur le revenu imposable selon la ligne 8.")
    columns = (
        [(209.75, 291.51, 273.), (302.75, 384.51, 366.), (395.75, 477.51, 459.), (488.75, 570.51, 552.)]
        if en else
        [(218.75, 300.51, 282.), (308.75, 390.51, 372.), (398.75, 480.51, 462.), (488.75, 570.51, 552.)])
    rows = {"2": (147., 159., 150.), "4": (171., 183., 174.),
            "6": (195., 207., 198.), "8": (219., 231., 222.)}
    descriptions = {
        "2": "Amount from line 1" if en else "Montant de la ligne 1",
        "4": "Line 2 minus line 3 (cannot be negative)" if en else "Ligne 2 moins ligne 3 (ne peut pas être négatif)",
        "6": "Line 4 multiplied by the percentage from line 5" if en else "Ligne 4 multipliée par le pourcentage de la ligne 5",
        "8": "Line 6 plus line 7" if en else "Ligne 6 plus ligne 7",
    }
    with pdfplumber.open(BytesIO(pdf_bytes)) as document:
        if len(document.pages) <= 99:
            raise ValueError("T2203 NU428MJ page 100 is missing")
        page = document.pages[99]
        words = page.extract_words(x_tolerance=1.5, y_tolerance=3)
        text = " ".join(word["text"] for word in words)
        if (not _localized_label_tokens_present([heading, "NU428MJ", *branches, line9_text], text)):
            raise ValueError("T2203 NU428MJ page-100 localized tax-table labels do not match")
        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []

        def add_segment(x0: float, y0: float, x1: float, y1: float) -> None:
            if abs(y0 - y1) < .1:
                horizontal.append((float(y0), *sorted((float(x0), float(x1)))))
            elif abs(x0 - x1) < .1:
                vertical.append((float(x0), *sorted((float(y0), float(y1)))))

        for line in page.lines:
            add_segment(line["x0"], line["top"], line["x1"], line["bottom"])
        for rect in page.rects:
            x0, y0, x1, y1 = (float(rect[key]) for key in ("x0", "top", "x1", "bottom"))
            for segment in ((x0, y0, x1, y0), (x1, y0, x1, y1),
                            (x1, y1, x0, y1), (x0, y1, x0, y0)):
                add_segment(*segment)
        for curve in page.curves:
            points = [(float(x), float(y)) for x, y in curve.get("pts", [])]
            for (x0, y0), (x1, y1) in zip(points, points[1:]):
                add_segment(x0, y0, x1, y1)
        out = []
        for step, (top, bottom, marker_y) in rows.items():
            for occurrence, (left, right, divider) in enumerate(columns):
                x0 = left if step == "2" else left + 12.
                markers = [word for word in words if word["text"] == step
                           and abs(word["x0"] - 576.) < 1. and abs(word["top"] - marker_y) < 1.]
                lower = any(abs(y - bottom) < .3 and start <= x0 + .8 and end >= right - .8
                            for y, start, end in horizontal)
                divided = any(abs(x - divider) < .3 and y0 <= top + .5 and y1 >= bottom - .5
                              for x, y0, y1 in vertical)
                if len(markers) != 1 or not lower or not divided:
                    raise ValueError(f"T2203 NU428MJ line {step}, bracket {occurrence + 1} geometry is incomplete")
                out.append({"field_id": f"T2203:{edition_id}:nu428mj-page100:tax-table:line:{step}:{occurrence}:decimal",
                    "identifier_kind": "worksheet_step", "printed_identifier": step,
                    "section_id": "NU428MJ-tax-table", "occurrence": occurrence, "value_type": "decimal",
                    "description": f"NU428MJ Nunavut tax table, bracket {occurrence + 1}: {descriptions[step]}. {branches[occurrence]}.",
                    "page_index": 99, "bbox": [x0 + .5, top + .5, right - .5, bottom - .5],
                    "label_bbox": [float(markers[0][key]) for key in ("x0", "top", "x1", "bottom")],
                    "coordinate_space": "pymupdf_page_top_left_points",
                    "extraction_method": "t2203-nu428mj-page100-v1", "status": "geometry_candidate_review_required",
                    "decimal_divider_x": divider, "evidence": {"localized_heading": heading,
                        "localized_branch_heading": branches[occurrence], "localized_row_description": descriptions[step],
                        "printed_step": step, "cell_x": [x0, right], "cell_y": [top, bottom],
                        "decimal_divider_x": divider, "preprinted_constants_excluded": True,
                        "printed_operators_excluded": True}})
        line9 = (488.75, 570.51, 552., 237., 249.)
        x0, right, divider, top, bottom = line9
        marker = [word for word in words if word["text"] == "9"
                  and abs(word["x0"] - 576.) < 1. and abs(word["top"] - 240.) < 1.]
        lower = any(abs(y - bottom) < .3 and start <= x0 + .8 and end >= right - .8
                    for y, start, end in horizontal)
        divided = any(abs(x - divider) < .3 and y0 <= top + .5 and y1 >= bottom - .5
                      for x, y0, y1 in vertical)
        if len(marker) != 1 or not lower or not divided:
            raise ValueError("T2203 NU428MJ line-9 result geometry is incomplete")
        out.append({"field_id": f"T2203:{edition_id}:nu428mj-page100:line:9:0:decimal",
            "identifier_kind": "line", "printed_identifier": "9", "section_id": "NU428MJ-Part4",
            "occurrence": 0, "value_type": "decimal", "description": line9_text,
            "page_index": 99, "bbox": [x0 + .5, top + .5, right - .5, bottom - .5],
            "label_bbox": [float(marker[0][key]) for key in ("x0", "top", "x1", "bottom")],
            "coordinate_space": "pymupdf_page_top_left_points",
            "extraction_method": "t2203-nu428mj-page100-v1", "status": "geometry_candidate_review_required",
            "decimal_divider_x": divider, "evidence": {"localized_heading": heading,
                "localized_source_text": line9_text, "cell_x": [x0, right], "cell_y": [top, bottom],
                "decimal_divider_x": divider, "preprinted_constants_excluded": True,
                "printed_operators_excluded": True}})
        if len(out) != 17 or len({item["field_id"] for item in out}) != 17:
            raise ValueError(f"T2203 NU428MJ page 100 expected 17 writable cells, found {len(out)}")
        return out


def _attach_t2203_territorial_optional_aliases_pdfplumber(
    pdf_bytes: bytes, candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Validate the secondary printed identifiers sharing two optional cells."""
    with pdfplumber.open(BytesIO(pdf_bytes)) as document:
        if len(document.pages) <= 10:
            raise ValueError("T2203 territorial Part 3 page is missing")
        words = document.pages[10].extract_words(x_tolerance=1.5, y_tolerance=3)
    aliases = {"NT": "56760", "NU": "56770"}
    for candidate in candidates:
        if candidate["printed_identifier"] != "58200":
            continue
        jurisdiction = candidate["evidence"]["jurisdiction_code"]
        alias = aliases[jurisdiction]
        box = candidate["bbox"]
        code_matches = [word for word in words if word["text"] == alias]
        plus_matches = [word for word in words if word["text"] == "+"
                        and box[0] - 12 <= word["x0"] < box[0]
                        and abs((word["top"] + word["bottom"]) / 2 - (box[1] + box[3]) / 2) < 1.5]
        if (len(code_matches) != 1 or len(plus_matches) != 1
                or code_matches[0]["x0"] >= plus_matches[0]["x0"]
                or code_matches[0]["x1"] > plus_matches[0]["x0"]
                or abs((code_matches[0]["top"] + code_matches[0]["bottom"]) / 2
                       - (box[1] + box[3]) / 2) > 1.5):
            raise ValueError(f"T2203 line 58200 {jurisdiction} secondary identifier is not verified")
        candidate["evidence"]["printed_identifier_aliases"] = [{
            "printed_identifier": alias,
            "bbox": [float(code_matches[0][key]) for key in ("x0", "top", "x1", "bottom")],
            "relationship": "same_value_cell_identifier",
        }]
    return candidates


def _extract_t2203_central_58600_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map the NB and MB line-58600 cells on the central Part 3 page."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 central line 58600 extraction requires an official language")
    jurisdictions = (
        (7, "NB", "New Brunswick" if language == "en" else "Nouveau-Brunswick", 326.75, 396.5, 378.0),
        (9, "MB", "Manitoba", 518.75, 588.5, 570.0),
    )
    label = ("NB and MB: Total provincial amounts designated to you by a student"
             if language == "en" else
             "NB et MB : Total des montants provinciaux désignés à vous par un étudiant")
    with pdfplumber.open(BytesIO(pdf_bytes)) as document:
        if len(document.pages) <= 6:
            raise ValueError("T2203 central Part 3 page is missing")
        page = document.pages[6]
        words = page.extract_words(x_tolerance=1.5, y_tolerance=3)
        page_text = " ".join(word["text"] for word in words)
        if not _localized_label_tokens_present([label], page_text):
            raise ValueError("T2203 line 58600 localized description is missing")
        anchors = [word for word in words if word["text"] == "58600" and 250 < word["x0"] < 300]
        if len(anchors) != 1:
            raise ValueError("T2203 central line 58600 marker is not unique")
        marker = anchors[0]
        center = (marker["top"] + marker["bottom"]) / 2
        top, bottom = (438.0, 462.0) if language == "en" else (474.0, 498.0)
        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []

        def add_segment(x0: float, y0: float, x1: float, y1: float) -> None:
            if abs(y0 - y1) < .1:
                horizontal.append((float(y0), *sorted((float(x0), float(x1)))))
            elif abs(x0 - x1) < .1:
                vertical.append((float(x0), *sorted((float(y0), float(y1)))))

        for line in page.lines:
            add_segment(line["x0"], line["top"], line["x1"], line["bottom"])
        for rect in page.rects:
            x0, y0, x1, y1 = (rect[key] for key in ("x0", "top", "x1", "bottom"))
            add_segment(x0, y0, x1, y0); add_segment(x1, y0, x1, y1)
            add_segment(x1, y1, x0, y1); add_segment(x0, y1, x0, y0)
        for curve in page.curves:
            points = [(float(x), float(y)) for x, y in curve.get("pts", [])]
            for (x0, y0), (x1, y1) in zip(points, points[1:]):
                add_segment(x0, y0, x1, y1)
        fields: list[dict[str, Any]] = []
        for column, code, name, left, right, divider in jurisdictions:
            cell_left, cell_right = left + 12.0, right
            if not any(abs(x - divider) < .6 and y0 <= center <= y1
                       for x, y0, y1 in vertical):
                raise ValueError(f"T2203 line 58600 {code} cents divider is missing")
            if not any(abs(y - bottom) < .6 and x0 <= cell_left + .5 and x1 >= cell_right - .5
                       for y, x0, x1 in horizontal):
                raise ValueError(f"T2203 line 58600 {code} lower rule is missing")
            fields.append({
                "field_id": f"T2203:{edition_id}:line_column:58600.{column}:0:decimal",
                "identifier_kind": "line_column", "printed_identifier": "58600", "occurrence": 0,
                "value_type": "decimal",
                "description": (f"Part 3, line 58600: {label}. Jurisdiction: {name} ({code})."
                               if language == "en" else
                               f"Partie 3, ligne 58600 : {label}. Administration : {name} ({code})."),
                "page_index": 6, "bbox": [cell_left + .5, top + .5, cell_right - .5, bottom - .5],
                "label_bbox": [float(marker[key]) for key in ("x0", "top", "x1", "bottom")],
                "coordinate_space": "pymupdf_page_top_left_points",
                "extraction_method": "t2203-part3-central-58600-v1",
                "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
                "evidence": {"source_row_label": label, "jurisdiction_code": code,
                    "jurisdiction": name, "row_top_rule_y": top, "row_bottom_rule_y": bottom,
                    "cell_border_x": [cell_left, cell_right], "decimal_divider_x": divider,
                    "source_page_index": 6,
                    "printed_box_number": "59350" if code == "NB" else "56900"},
            })
        return fields


def _extract_t2203_western_special_rows_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract western Part 3 rows with province-specific applicability."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 western special-row extraction requires an official language")
    rows = {
        "58315": (("Volunteer firefighters' amount" if language == "en" else "Montant pour les pompiers volontaires"), ("SK", "BC")),
        "58316": (("Search and rescue volunteers' amount" if language == "en" else "Montant pour les volontaires en recherche et sauvetage"), ("SK", "BC")),
        "58317": (("Volunteer emergency medical first responders' amount" if language == "en" else "Montant pour les premiers intervenants médicaux d'urgence"), ("SK",)),
        "58340": (("Amount from Schedule (S12)MJ" if language == "en" else "Montant de l'annexe (S12)MJ"), ("SK",)),
        "58357": (("First-time home buyers' amount" if language == "en" else "Montant pour l'acheteur d'une première habitation"), ("SK",)),
        "58330": (("Adoption expenses" if language == "en" else "Frais d'adoption"), ("AB", "BC")),
        "58400": (("Amount from line 58400 on worksheet" if language == "en" else "Montant de la feuille de travail pour la ligne 58400"), ("SK", "AB")),
        "58640": (("Amount from Schedule (S2)MJ" if language == "en" else "Montant de l'annexe (S2)MJ"), ("SK", "AB", "BC")),
        "58729": (("Amount from line 58729 on worksheet" if language == "en" else "Montant de la feuille de travail pour la ligne 58729"), ("SK", "AB", "BC")),
    }
    jurisdiction_data = {
        "SK": (4, "Saskatchewan", 326.75, 396.5, 378.0),
        "AB": (5, "Alberta", 422.75, 492.5, 474.0),
        "BC": (6, "British Columbia" if language == "en" else "Colombie-Britannique", 518.75, 588.5, 570.0),
    }
    with pdfplumber.open(BytesIO(pdf_bytes)) as document:
        if len(document.pages) < 9:
            raise ValueError("T2203 western Part 3 worksheet page is missing")
        page = document.pages[8]
        words = page.extract_words(x_tolerance=1.5, y_tolerance=3)
        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []

        def add_segment(x0: float, top: float, x1: float, bottom: float) -> None:
            if abs(top - bottom) < .1:
                horizontal.append((float(top), *sorted((float(x0), float(x1)))))
            elif abs(x0 - x1) < .1:
                vertical.append((float(x0), *sorted((float(top), float(bottom)))))

        for line in page.lines:
            add_segment(line["x0"], line["top"], line["x1"], line["bottom"])
        for rect in page.rects:
            x0, top, x1, bottom = (rect[key] for key in ("x0", "top", "x1", "bottom"))
            add_segment(x0, top, x1, top); add_segment(x1, top, x1, bottom)
            add_segment(x1, bottom, x0, bottom); add_segment(x0, bottom, x0, top)
        for curve in page.curves:
            points = [(float(x), float(y)) for x, y in curve.get("pts", [])]
            for (x0, y0), (x1, y1) in zip(points, points[1:]):
                add_segment(x0, y0, x1, y1)
        candidates: list[dict[str, Any]] = []
        for code, (expected_label, applicable_jurisdictions) in rows.items():
            anchors = [word for word in words if word["text"] == code and word["x0"] > 250]
            if len(anchors) != 1:
                raise ValueError(f"T2203 western special row code {code} is not unique")
            anchor = anchors[0]
            label_bbox = [float(anchor[key]) for key in ("x0", "top", "x1", "bottom")]
            center_y = (label_bbox[1] + label_bbox[3]) / 2
            for jurisdiction_code in applicable_jurisdictions:
                column, name, col_left, col_right, divider = jurisdiction_data[jurisdiction_code]
                cell_left, cell_right = col_left + 12.0, col_right
                matching: list[tuple[float, float]] = []
                for y, x0, x1 in horizontal:
                    if abs(y - center_y) > 18 or x0 > cell_left + .7 or x1 < cell_right - .7:
                        continue
                    spans = [(top, bottom) for x, top, bottom in vertical
                             if abs(x - divider) < .6 and top - .6 <= center_y <= bottom + .6]
                    if len(spans) == 1:
                        matching.append(spans[0])
                bounds = {(round(top, 2), round(bottom, 2)) for top, bottom in matching}
                if len(bounds) != 1:
                    raise ValueError(f"T2203 western special row {code} has ambiguous bounds for {jurisdiction_code}")
                top, bottom = next(iter(bounds))
                label_words = [word for word in words if word is not anchor and 24 <= word["x0"]
                               and word["x1"] <= 326 and top <= word["bottom"]
                               and bottom >= word["top"]]
                row_text = " ".join([code, *(word["text"] for word in label_words)])
                if not _localized_label_tokens_present([expected_label], row_text):
                    raise ValueError(f"T2203 western special row {code} description is not verified")
                divider_spans = [(y0, y1) for x, y0, y1 in vertical
                                 if abs(x - divider) < .6 and abs(y0 - top) < .6
                                 and abs(y1 - bottom) < .6]
                if len(divider_spans) != 1 or not any(
                    abs(y - bottom) < .6 and x0 <= cell_left + .5 and x1 >= cell_right - .5
                    for y, x0, x1 in horizontal
                ):
                    raise ValueError(f"T2203 western special row {code} cell boundaries are incomplete")
                candidates.append({
                    "field_id": f"T2203:{edition_id}:line_column:{code}.{column}:0:decimal",
                    "identifier_kind": "line_column", "printed_identifier": code,
                    "occurrence": 0, "value_type": "decimal",
                    "description": (f"Part 3, line {code}: {row_text}. Jurisdiction: {name} ({jurisdiction_code})."
                                   if language == "en" else
                                   f"Partie 3, ligne {code} : {row_text}. Administration : {name} ({jurisdiction_code})."),
                    "page_index": 8,
                    "bbox": [cell_left + .5, top + .5, cell_right - .5, bottom - .5],
                    "label_bbox": label_bbox, "coordinate_space": "pymupdf_page_top_left_points",
                    "extraction_method": "t2203-part3-western-special-row-v1",
                    "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
                    "evidence": {"source_row_label": row_text, "source_row_bbox": [24, top, 326, bottom],
                        "row_code_bbox": label_bbox, "jurisdiction_code": jurisdiction_code,
                        "jurisdiction": name,
                        "row_top_rule_y": top, "row_bottom_rule_y": bottom,
                        "cell_border_x": [cell_left, cell_right], "decimal_divider_x": divider,
                        "source_page_index": 8},
                })
        return candidates


def _extract_t2203_western_credit_block_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Extract western Part 3 calculation cells and rules using PDFPlumber."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 western credit extraction requires an official language")
    with pdfplumber.open(BytesIO(pdf_bytes)) as document:
        if len(document.pages) < 10:
            raise ValueError("T2203 western Part 3 page is missing")
        page = document.pages[9]
        words = page.extract_words(x_tolerance=1.5, y_tolerance=3)
        page_text = " ".join(word["text"] for word in words)
        labels = {
            "subtotal": ('Amount from "Subtotal" at the end of the previous page'
                         if language == "en" else
                         'Montant du « Total partiel » à la fin de la page précédente'),
            "line13": ("AB: Amount from line 13 of Schedule 9" if language == "en"
                       else "AB : Montant de la ligne 13 de l'annexe 9"),
            "line14": ("SK and AB: Amount from line 14 of Schedule 9" if language == "en"
                       else "SK et AB : Montant de la ligne 14 de l'annexe 9"),
            "bc58969": ("BC: Amount from line 58969 of Worksheet BC428MJ" if language == "en"
                        else "BC : Montant de la ligne 58969 de la feuille de travail BC428MJ"),
            "bc58980": ("British Columbia farmers' food donation tax credit" if language == "en"
                        else "Crédit d'impôt aux agriculteurs pour dons alimentaires de la Colombie-Britannique"),
        }
        if any(not _localized_label_tokens_present([label], page_text) for label in labels.values()):
            raise ValueError("T2203 western calculation source text does not match the selected language")
        label_rects = {
            key: [[float(match[k]) for k in ("x0", "top", "x1", "bottom")]
                  for match in page.search(label, regex=False, case=False, return_chars=False)]
            for key, label in labels.items()
        }
        if any(not rects for rects in label_rects.values()):
            raise ValueError("T2203 western calculation source label has no text bounds")
        for key in ("subtotal", "line13", "line14", "bc58969"):
            if len(label_rects[key]) != 1:
                raise ValueError(f"T2203 western source label {key} is not unique")
        label_rects["bc58980"] = [min(label_rects["bc58980"], key=lambda r: abs(r[1] - 155))]

        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []

        def add_segment(x0: float, top: float, x1: float, bottom: float) -> None:
            if abs(top - bottom) < .1:
                horizontal.append((float(top), *sorted((float(x0), float(x1)))))
            elif abs(x0 - x1) < .1:
                vertical.append((float(x0), *sorted((float(top), float(bottom)))))

        for line in page.lines:
            add_segment(line["x0"], line["top"], line["x1"], line["bottom"])
        for rect in page.rects:
            x0, top, x1, bottom = (rect[key] for key in ("x0", "top", "x1", "bottom"))
            add_segment(x0, top, x1, top); add_segment(x1, top, x1, bottom)
            add_segment(x1, bottom, x0, bottom); add_segment(x0, bottom, x0, top)
        for curve in page.curves:
            points = [(float(x), float(y)) for x, y in curve.get("pts", [])]
            for (x0, y0), (x1, y1) in zip(points, points[1:]):
                add_segment(x0, y0, x1, y1)
        word_tuples = [(float(w["x0"]), float(w["top"]), float(w["x1"]),
                        float(w["bottom"]), w["text"]) for w in words]
        jurisdictions = (
            (4, "SK", "Saskatchewan", 326.75, 396.5, 378.0,
             "10.5%" if language == "en" else "10,5 %", "14.5%" if language == "en" else "14,5 %"),
            (5, "AB", "Alberta", 422.75, 492.5, 474.0,
             "8%" if language == "en" else "8 %", "21%" if language == "en" else "21 %"),
            (6, "BC", "British Columbia" if language == "en" else "Colombie-Britannique",
             518.75, 588.5, 570.0, "5.06%" if language == "en" else "5,06 %", None),
        )
        candidates: list[dict[str, Any]] = []
        rules: list[dict[str, Any]] = []

        def search(text: str) -> list[list[float]]:
            return [[float(match[k]) for k in ("x0", "top", "x1", "bottom")]
                    for match in page.search(text, regex=False, case=False, return_chars=False)]

        def add(field_id: str, kind: str, printed: str, description: str, code: str, name: str,
                left: float, right: float, divider: float, top: float, bottom: float,
                label_key: str, source_text: str, output: str | None = None,
                rate: str | None = None, require_top: bool = False) -> None:
            dividers = sorted({(round(y0, 2), round(y1, 2)) for x, y0, y1 in vertical
                               if abs(x - divider) < .6 and y0 <= (top + bottom) / 2 <= y1})
            lower = sorted({round(y, 2) for y, x0, x1 in horizontal
                            if abs(y - bottom) < .6 and x0 <= left + .7 and abs(x1 - right) < .7})
            upper = sorted({round(y, 2) for y, x0, x1 in horizontal
                            if abs(y - top) < .6 and abs(x0 - left) < .7 and abs(x1 - right) < .7})
            if (len(dividers) != 1 or len(lower) != 1 or abs(dividers[0][0] - top) >= .6
                    or abs(dividers[0][1] - bottom) >= .6 or (require_top and len(upper) != 1)):
                raise ValueError(f"T2203 western field {field_id} has incomplete cell bounds")
            rate_bbox = None
            if rate:
                rate_pattern = r"\s*".join(re.escape(part) for part in rate.split())
                spans = [[float(match[k]) for k in ("x0", "top", "x1", "bottom")]
                         for match in page.search(rate_pattern, regex=True, case=False, return_chars=False)]
                if len(spans) != 1 or not left <= spans[0][0] < spans[0][2] <= right:
                    raise ValueError(f"T2203 western rate {rate} is not verified")
                rate_bbox = spans[0]
            label = label_rects[label_key][0]
            if printed in {"58969", "58980"}:
                markers = [word for word in word_tuples
                           if word[4] == printed and word[0] > 480 and word[1] < 190]
                if len(markers) != 1:
                    raise ValueError(f"T2203 western printed line {printed} is not unique")
                label = list(markers[0][:4])
            candidates.append({
                "field_id": field_id, "identifier_kind": kind, "printed_identifier": printed,
                "occurrence": 0, "value_type": "decimal", "description": description,
                "page_index": 9, "bbox": [left + .5, top + .5, right - .5, bottom - .5],
                "label_bbox": label, "coordinate_space": "pymupdf_page_top_left_points",
                "extraction_method": "t2203-part3-western-calculation-v1",
                "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
                "evidence": {"source_label": source_text, "source_label_bbox": label,
                    "jurisdiction_code": code, "jurisdiction": name, "output_letter": output,
                    "printed_rate": rate, "printed_rate_bbox": rate_bbox,
                    "top_rule_y": top, "bottom_rule_y": lower[0], "decimal_divider_x": divider},
            })

        def rule(rule_id: str, text: str, inputs: list[str], outputs: list[str]) -> None:
            rules.append({"rule_id": f"T2203:{edition_id}:part3:western-{rule_id}",
                "rule_kind": "calculation", "rule_text": text, "logic_status": "written_only",
                "extraction_method": "t2203-part3-western-calculation-v1",
                "source_page_index": 9, "input_field_ids": inputs, "output_field_ids": outputs})

        a_ids: dict[str, str] = {}
        b_ids: dict[str, str] = {}
        for col, code, name, x0, x1, div, rate_a, rate_b in jurisdictions:
            left, right = x0 + 12, x1
            top = 36 if language == "en" else 33
            base = f"T2203:{edition_id}:calculation_input:western-subtotal.{col}:0:decimal"
            a_id = f"T2203:{edition_id}:letter_column:A.{col}:0:decimal"
            aw = [w for w in word_tuples if w[4] == "A" and 275 <= w[0] < 300
                  and top + 24 <= w[1] <= top + 29]
            if len(aw) != 1:
                raise ValueError(f"T2203 western A marker is not unique for {code}")
            label_rects[f"letter-A-{code}"] = [list(aw[0][:4])]
            add(base, "calculation_input", labels["subtotal"],
                f"Part 3 previous-page subtotal used to calculate A for {name} ({code})." if language == "en" else
                f"Total partiel de la page précédente utilisé pour calculer A pour {name} ({code}).",
                code, name, left, right, div, top, top + 12, "subtotal", labels["subtotal"], "A", rate_a)
            add(a_id, "letter_column", "A",
                f"Part 3 amount A for {name} ({code})." if language == "en" else
                f"Partie 3 montant A pour {name} ({code}).",
                code, name, left, right, div, top + 24, top + 36, f"letter-A-{code}",
                labels["subtotal"], "A", rate_a, True)
            a_ids[code] = a_id
            rule(f"line-a-rate:{code}",
                 f"Subtotal × {rate_a} = A" if language == "en" else f"Total partiel × {rate_a} = A",
                 [base], [a_id])

        col, code, name, x0, x1, div, _, _ = jurisdictions[1]
        left, right = x0 + 12, x1
        top = 72 if language == "en" else 69
        a1_input = f"T2203:{edition_id}:calculation_input:western-schedule9-line13.{col}:0:decimal"
        a1_output = f"T2203:{edition_id}:letter_column:A1.{col}:0:decimal"
        a1word = [w for w in word_tuples if w[4] == "A1" and 275 <= w[0] < 300]
        if len(a1word) != 1:
            raise ValueError("T2203 western A1 marker is not unique")
        label_rects["letter-A1"] = [list(a1word[0][:4])]
        add(a1_input, "calculation_input", labels["line13"],
            "Part 3 Schedule 9 line 13 amount used to calculate Alberta A1." if language == "en" else
            "Montant de la ligne 13 de l'annexe 9 utilisé pour calculer A1 en Alberta.",
            code, name, left, right, div, top, top + 12, "line13", labels["line13"])
        rate60 = "60%" if language == "en" else "60 %"
        add(a1_output, "letter_column", "A1", "Part 3 additional amount A1 for Alberta (AB)." if language == "en" else
            "Montant supplémentaire A1 de la partie 3 pour l'Alberta (AB).",
            code, name, left, right, div, top + 24, top + 36, "letter-A1", labels["line13"], "A1", rate60, True)
        rule("line-a1-rate:AB",
             "Amount from line 13 of Schedule 9 × 60% = A1" if language == "en" else
             "Montant de la ligne 13 de l'annexe 9 × 60 % = A1", [a1_input], [a1_output])

        for col, code, name, x0, x1, div, _, rate_b in jurisdictions[:2]:
            left, right = x0 + 12, x1
            top = 108 if language == "en" else 105
            source = f"T2203:{edition_id}:calculation_input:western-schedule9-line14.{col}:0:decimal"
            output = f"T2203:{edition_id}:letter_column:B.{col}:0:decimal"
            bw = [w for w in word_tuples if w[4] == "B" and 275 <= w[0] < 300
                  and top + 24 <= w[1] <= top + 29]
            if len(bw) != 1:
                raise ValueError(f"T2203 western B marker is not unique for {code}")
            label_rects[f"letter-B-{code}"] = [list(bw[0][:4])]
            add(source, "calculation_input", labels["line14"],
                f"Part 3 Schedule 9 line 14 amount used to calculate B for {name} ({code})." if language == "en" else
                f"Montant de la ligne 14 de l'annexe 9 utilisé pour calculer B pour {name} ({code}).",
                code, name, left, right, div, top, top + 12, "line14", labels["line14"])
            add(output, "letter_column", "B", f"Part 3 amount B for {name} ({code})." if language == "en" else
                f"Partie 3 montant B pour {name} ({code}).",
                code, name, left, right, div, top + 24, top + 36, f"letter-B-{code}",
                labels["line14"], "B", rate_b, True)
            b_ids[code] = output
            rule(f"line-b-rate:{code}",
                 f"Amount from line 14 of Schedule 9 × {rate_b} = B" if language == "en" else
                 f"Montant de la ligne 14 de l'annexe 9 × {rate_b} = B", [source], [output])

        bc_col, bc_code, bc_name, bc_x0, bc_x1, bc_div, _, _ = jurisdictions[2]
        bc_left, bc_right = bc_x0 + 12, bc_x1
        bc_inputs = []
        for line, key, top, bottom in (("58969", "bc58969", 144 if language == "en" else 141,
                                        156 if language == "en" else 153),
                                       ("58980", "bc58980", 156 if language == "en" else 153,
                                        180 if language == "en" else 177)):
            field_id = f"T2203:{edition_id}:line_column:{line}.{bc_col}:0:decimal"
            add(field_id, "line_column", line,
                f"Part 3 British Columbia credit amount, line {line}." if language == "en" else
                f"Montant du crédit de la Colombie-Britannique, ligne {line}, partie 3.",
                bc_code, bc_name, bc_left, bc_right, bc_div, top, bottom, key, labels[key])
            bc_inputs.append(field_id)

        for line, col, jurisdiction in (("57930", 4, jurisdictions[0]),
                                        ("57940", 5, jurisdictions[1]),
                                        ("57950", 6, jurisdictions[2])):
            _, code, name, x0, x1, div, _, _ = jurisdiction
            marks = [w for w in word_tuples if w[4] == line and w[1] < 240]
            if len(marks) != 1:
                raise ValueError(f"T2203 western total line {line} is not unique")
            total_top, total_bottom = ((192, 225) if language == "en" else (183, 222))
            field_id = f"T2203:{edition_id}:line_column:{line}.{col}:0:decimal"
            label_rects[f"total-{code}"] = [list(marks[0][:4])]
            instruction = (
                "SK: Line A plus line B." if language == "en" and code == "SK" else
                "AB: Add lines A, A1, and B." if language == "en" and code == "AB" else
                "BC: Add line A, and lines 58969 and 58980." if language == "en" else
                "SK : Ligne A plus ligne B." if code == "SK" else
                "AB : Additionnez les lignes A, A1 et B." if code == "AB" else
                "BC : Additionnez la ligne A et les lignes 58969 et 58980."
            )
            sources = ([a_ids[code], *bc_inputs] if code == "BC" else
                       [a_ids[code], *([a1_output] if code == "AB" else []), b_ids[code]])
            rule(f"line-c-sum:{code}", instruction, sources, [field_id])
            add(field_id, "line_column", line,
                f"Part 3 total non-refundable tax credits for {name} ({code})." if language == "en" else
                f"Total des crédits d'impôt non remboursables pour {name} ({code}), partie 3.",
                code, name, x0 + 12, x1, div, total_top, total_bottom, f"total-{code}", instruction)
        if len(candidates) != 17 or len(rules) != 9:
            raise ValueError("T2203 western credit extraction did not produce all expected fields and rules")
        return candidates, rules


def _extract_t2203_lettered_credit_fields_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Extract NL/PE/NS lettered A/B/C amount cells and their written rules."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 lettered credit extraction requires an official language")
    jurisdictions = (
        (1, "NL", 300.0, 396.0, 378.0, "Newfoundland and Labrador" if language == "en" else "Terre-Neuve-et-Labrador"),
        (2, "PE", 396.0, 492.0, 474.0, "Prince Edward Island" if language == "en" else "Île-du-Prince-Édouard"),
        (3, "NS", 492.0, 588.0, 570.0, "Nova Scotia" if language == "en" else "Nouvelle-Écosse"),
    )
    with pdfplumber.open(BytesIO(pdf_bytes)) as document:
        if len(document.pages) < 5:
            raise ValueError("T2203 Part 3 page is missing")
        page = document.pages[4]
        words = page.extract_words(x_tolerance=1.5, y_tolerance=3)
        page_text = " ".join(word["text"] for word in words)
        markers = (
            ("Amount from line 14 of Schedule 9", "Amount from line A above", "Line B plus line C")
            if language == "en" else
            ("Montant de la ligne 14 de l'annexe 9", "Montant de la ligne A ci-dessus", "Ligne B plus ligne C")
        )
        if any(not _localized_label_tokens_present([marker], page_text) for marker in markers):
            raise ValueError("T2203 lettered credit descriptions do not match the selected language")
        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []

        def add_segment(x0: float, top: float, x1: float, bottom: float) -> None:
            if abs(top - bottom) < .1:
                horizontal.append((float(top), *sorted((float(x0), float(x1)))))
            elif abs(x0 - x1) < .1:
                vertical.append((float(x0), *sorted((float(top), float(bottom)))))

        for line in page.lines:
            add_segment(line["x0"], line["top"], line["x1"], line["bottom"])
        for rect in page.rects:
            x0, top, x1, bottom = (rect[key] for key in ("x0", "top", "x1", "bottom"))
            add_segment(x0, top, x1, top); add_segment(x1, top, x1, bottom)
            add_segment(x1, bottom, x0, bottom); add_segment(x0, bottom, x0, top)
        for curve in page.curves:
            points = [(float(x), float(y)) for x, y in curve.get("pts", [])]
            for (x0, y0), (x1, y1) in zip(points, points[1:]):
                add_segment(x0, y0, x1, y1)
        word_tuples = [(float(w["x0"]), float(w["top"]), float(w["x1"]),
                        float(w["bottom"]), w["text"]) for w in words]
        row_descriptions = {
            "A": ("Amount A: subtotal multiplied by the printed jurisdiction rate." if language == "en"
                  else "Montant A : sous-total multiplié par le taux d'administration imprimé."),
            "B": ("Amount B: line 14 of Schedule 9 multiplied by the printed jurisdiction rate." if language == "en"
                  else "Montant B : montant de la ligne 14 de l'annexe 9 multiplié par le taux imprimé."),
            "C": ("Amount C: amount from line A above." if language == "en"
                  else "Montant C : montant de la ligne A ci-dessus."),
        }
        candidates: list[dict[str, Any]] = []
        by_letter: dict[str, dict[str, str]] = {letter: {} for letter in "ABC"}
        for letter in "ABC":
            anchors = [word for word in word_tuples if word[4] == letter
                       and 275 <= word[0] < 300 and word[1] > 500]
            if len(anchors) != 1:
                raise ValueError(f"T2203 lettered credit row {letter} is not unique")
            anchor = anchors[0]
            center_y = (anchor[1] + anchor[3]) / 2
            expected_operator = "+" if letter == "C" else "="
            input_desc = (
                "Amount from line A above" if language == "en" else "Montant de la ligne A ci-dessus"
            ) if letter == "C" else (
                "Amount from line 14 of Schedule 9" if language == "en"
                else "Montant de la ligne 14 de l'annexe 9"
            ) if letter == "B" else (
                "Subtotal (S11)MJ" if language == "en" else "Total partiel (S11)MJ"
            )
            for column, jurisdiction_code, col_left, col_right, divider, jurisdiction in jurisdictions:
                cell_left, cell_right = col_left + 38.75, col_right
                operators = [word for word in word_tuples if word[4] == expected_operator
                             and abs((word[0] + word[2]) / 2 - (col_left + 33.0)) < 3
                             and word[1] <= center_y <= word[3]]
                if len(operators) != 1:
                    raise ValueError(f"T2203 credit row {letter} {jurisdiction_code} operator is not unique")
                operator = operators[0]
                bottom = anchor[3]
                lower_rules = {round(y, 2) for y, left, right in horizontal
                               if abs(y - bottom) < .6 and abs(left - cell_left) < .7
                               and abs(right - cell_right) < .7}
                upper_rules = {round(y, 2) for y, left, right in horizontal
                               if y < center_y and abs(left - cell_left) < .7
                               and abs(right - cell_right) < .7}
                dividers = {(round(y0, 2), round(y1, 2)) for x, y0, y1 in vertical
                            if abs(x - divider) < .6 and y0 <= center_y <= y1}
                if len(lower_rules) != 1 or not upper_rules or not dividers:
                    raise ValueError(f"T2203 credit row {letter} {jurisdiction_code} cell bounds are incomplete")
                top = max(upper_rules)
                if top >= center_y:
                    raise ValueError(f"T2203 credit row {letter} {jurisdiction_code} upper rule is invalid")
                field_id = f"T2203:{edition_id}:letter_column:{letter}.{column}:0:decimal"
                by_letter[letter][jurisdiction_code] = field_id
                part_label = "Part 3" if language == "en" else "Partie 3"
                jurisdiction_label = "Jurisdiction" if language == "en" else "Administration"
                candidates.append({
                    "field_id": field_id, "identifier_kind": "letter_column",
                    "printed_identifier": letter, "occurrence": 0, "value_type": "decimal",
                    "description": f"{part_label}, {row_descriptions[letter]} "
                        f"Source instruction: {input_desc}. {jurisdiction_label}: {jurisdiction} ({jurisdiction_code}).",
                    "page_index": 4,
                    "bbox": [max(cell_left, operator[2] + .5), top + .5, cell_right - .5, bottom - .5],
                    "label_bbox": [anchor[0] - 1, anchor[1] - 1, anchor[2] + 1, anchor[3] + 1],
                    "coordinate_space": "pymupdf_page_top_left_points",
                    "extraction_method": "t2203-part3-lettered-credit-v1",
                    "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
                    "evidence": {"letter_anchor_bbox": list(anchor[:4]), "source_instruction": input_desc,
                        "operator_bbox": list(operator[:4]), "jurisdiction_code": jurisdiction_code,
                        "top_rule_y": top, "bottom_rule_y": next(iter(lower_rules)),
                        "decimal_divider_x": divider},
                })
        rules = []
        for _column, jurisdiction_code, _left, _right, _divider, _jurisdiction in jurisdictions:
            c_rule_text = "Amount from line A above" if language == "en" else "Montant de la ligne A ci-dessus"
            rules.append({"rule_id": f"T2203:{edition_id}:part3:line-c-copy:{jurisdiction_code}",
                "rule_kind": "copy", "rule_text": c_rule_text, "logic_status": "written_only",
                "extraction_method": "t2203-part3-lettered-credit-v1", "source_page_index": 4,
                "input_field_ids": [by_letter["A"][jurisdiction_code]],
                "output_field_ids": [by_letter["C"][jurisdiction_code]]})
            d_code = {"NL": "57890", "PE": "57900", "NS": "57910"}[jurisdiction_code]
            d_field_id = f"T2203:{edition_id}:line_column:{d_code}.{_column}:0:decimal"
            d_rule_text = "Line B plus line C" if language == "en" else "Ligne B plus ligne C"
            rules.append({"rule_id": f"T2203:{edition_id}:part3:line-d-sum:{jurisdiction_code}",
                "rule_kind": "calculation", "rule_text": d_rule_text, "logic_status": "written_only",
                "extraction_method": "t2203-part3-lettered-credit-v1", "source_page_index": 4,
                "input_field_ids": [by_letter["B"][jurisdiction_code], by_letter["C"][jurisdiction_code]],
                "output_field_ids": [d_field_id]})
        return candidates, rules


def _extract_t2203_credit_rate_bases_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Extract the subtotal and Schedule 9 inputs multiplied to produce A and B."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 rate-base extraction requires an official language")
    jurisdictions = (
        (1, "NL", 300.0, 396.0, 378.0,
         "Newfoundland and Labrador" if language == "en" else "Terre-Neuve-et-Labrador",
         "8.7%" if language == "en" else "8,7 %", "21.8%" if language == "en" else "21,8 %"),
        (2, "PE", 396.0, 492.0, 474.0,
         "Prince Edward Island" if language == "en" else "Île-du-Prince-Édouard",
         "9.5%" if language == "en" else "9,5 %", "19%" if language == "en" else "19 %"),
        (3, "NS", 492.0, 588.0, 570.0,
         "Nova Scotia" if language == "en" else "Nouvelle-Écosse",
         "8.79%" if language == "en" else "8,79 %", "21%" if language == "en" else "21 %"),
    )
    with pdfplumber.open(BytesIO(pdf_bytes)) as document:
        if len(document.pages) < 5:
            raise ValueError("T2203 Part 3 page is missing")
        page = document.pages[4]
        words = page.extract_words(x_tolerance=1.5, y_tolerance=3)
        word_tuples = [(float(w["x0"]), float(w["top"]), float(w["x1"]),
                        float(w["bottom"]), w["text"]) for w in words]
        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []

        def add_segment(x0: float, top: float, x1: float, bottom: float) -> None:
            if abs(top - bottom) < .1:
                horizontal.append((float(top), *sorted((float(x0), float(x1)))))
            elif abs(x0 - x1) < .1:
                vertical.append((float(x0), *sorted((float(top), float(bottom)))))

        for line in page.lines:
            add_segment(line["x0"], line["top"], line["x1"], line["bottom"])
        for rect in page.rects:
            x0, top, x1, bottom = (rect[key] for key in ("x0", "top", "x1", "bottom"))
            add_segment(x0, top, x1, top); add_segment(x1, top, x1, bottom)
            add_segment(x1, bottom, x0, bottom); add_segment(x0, bottom, x0, top)
        for curve in page.curves:
            points = [(float(x), float(y)) for x, y in curve.get("pts", [])]
            for (x0, y0), (x1, y1) in zip(points, points[1:]):
                add_segment(x0, y0, x1, y1)

        subtotal_label = "Subtotal" if language == "en" else "Total partiel"
        line14_label = ("Amount from line 14 of Schedule 9" if language == "en"
                        else "Montant de la ligne 14 de l'annexe 9")

        def search(text: str) -> list[list[float]]:
            pattern = r"\s*".join(re.escape(part) for part in text.split())
            return [[float(match[k]) for k in ("x0", "top", "x1", "bottom")]
                    for match in page.search(pattern, regex=True, case=False, return_chars=False)]

        subtotal_labels = [rect for rect in search(subtotal_label) if rect[1] > 550]
        line14_labels = search(line14_label)
        if len(subtotal_labels) != 1 or len(line14_labels) != 1:
            raise ValueError("T2203 subtotal or Schedule 9 line 14 label is not unique")
        candidates: list[dict[str, Any]] = []
        rules: list[dict[str, Any]] = []
        for column, jurisdiction_code, col_left, col_right, divider, jurisdiction, rate_a, rate_b in jurisdictions:
            cell_left, cell_right = col_left + 38.75, col_right
            letter_outputs = {}
            for letter in ("A", "B"):
                anchors = [word for word in word_tuples if word[4] == letter
                           and 275 <= word[0] < 300 and word[1] > 500]
                if len(anchors) != 1:
                    raise ValueError(f"T2203 calculation output {letter} is not unique")
                letter_outputs[letter] = anchors[0]
            for letter, label_bbox, localized_label, field_name in (
                ("A", subtotal_labels[0], subtotal_label, "subtotal"),
                ("B", line14_labels[0], line14_label, "schedule9-line14"),
            ):
                output_anchor = letter_outputs[letter]
                cell_bottom = output_anchor[3] - 24.0
                cell_top = output_anchor[1] - 27.0
                if cell_bottom <= cell_top:
                    raise ValueError(f"T2203 rate-base cell for {letter} has invalid vertical bounds")
                top_rules = {round(y, 2) for y, left, right in horizontal
                             if abs(y - cell_top) < .6 and abs(left - cell_left) < .7
                             and abs(right - cell_right) < .7}
                bottom_rules = {round(y, 2) for y, left, right in horizontal
                                if abs(y - cell_bottom) < .6 and left <= cell_left + .7
                                and abs(right - cell_right) < .7}
                divider_matches = {(round(top, 2), round(end, 2)) for x, top, end in vertical
                                   if abs(x - divider) < .6
                                   and top <= (cell_top + cell_bottom) / 2 <= end}
                if (len(bottom_rules) != 1 or len(divider_matches) != 1
                        or abs(next(iter(divider_matches))[0] - cell_top) >= .6
                        or abs(next(iter(divider_matches))[1] - cell_bottom) >= .6):
                    raise ValueError(f"T2203 rate-base {field_name} cell for {jurisdiction_code} has incomplete bounds")
                printed_rate = rate_a if letter == "A" else rate_b
                rate_spans = search(printed_rate)
                if len(rate_spans) != 1 or not col_left <= rate_spans[0][0] < rate_spans[0][2] <= col_right:
                    raise ValueError(f"T2203 printed {letter} rate for {jurisdiction_code} is not verified")
                field_id = f"T2203:{edition_id}:calculation_input:{field_name}.{column}:0:decimal"
                output_id = f"T2203:{edition_id}:letter_column:{letter}.{column}:0:decimal"
                part_label = "Part 3" if language == "en" else "Partie 3"
                jurisdiction_label = "Jurisdiction" if language == "en" else "Administration"
                description = (
                    ("Subtotal used to calculate amount A." if language == "en"
                     else "Total partiel utilisé pour calculer le montant A.")
                    if letter == "A" else
                    ("Amount from line 14 of Schedule 9 used to calculate amount B." if language == "en"
                     else "Montant de la ligne 14 de l'annexe 9 utilisé pour calculer le montant B.")
                )
                candidates.append({
                    "field_id": field_id, "identifier_kind": "calculation_input",
                    "printed_identifier": localized_label, "occurrence": 0, "value_type": "decimal",
                    "description": f"{part_label}, {description} {jurisdiction_label}: {jurisdiction} ({jurisdiction_code}).",
                    "page_index": 4,
                    "bbox": [cell_left + .5, cell_top + .5, cell_right - .5, cell_bottom - .5],
                    "label_bbox": [label_bbox[0] - .5, label_bbox[1] - .5,
                                   label_bbox[2] + .5, label_bbox[3] + .5],
                    "coordinate_space": "pymupdf_page_top_left_points",
                    "extraction_method": "t2203-part3-credit-rate-base-v1",
                    "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
                    "evidence": {"source_label": localized_label, "source_label_bbox": label_bbox,
                        "jurisdiction_code": jurisdiction_code, "jurisdiction": jurisdiction,
                        "output_letter": letter, "printed_rate": printed_rate,
                        "printed_rate_bbox": rate_spans[0], "top_rule_y": next(iter(top_rules), cell_top),
                        "bottom_rule_y": next(iter(bottom_rules)), "decimal_divider_x": divider},
                })
                formula = (
                    f"Subtotal × {printed_rate} = A" if language == "en" and letter == "A" else
                    f"Total partiel × {printed_rate} = A" if letter == "A" else
                    f"Amount from line 14 of Schedule 9 × {printed_rate} = B" if language == "en" else
                    f"Montant de la ligne 14 de l'annexe 9 × {printed_rate} = B"
                )
                rules.append({
                    "rule_id": f"T2203:{edition_id}:part3:line-{letter.lower()}-rate:{jurisdiction_code}",
                    "rule_kind": "calculation", "rule_text": formula, "logic_status": "written_only",
                    "extraction_method": "t2203-part3-credit-rate-base-v1", "source_page_index": 4,
                    "input_field_ids": [field_id], "output_field_ids": [output_id],
                })
        if len(candidates) != 6 or len(rules) != 6:
            raise ValueError("T2203 credit-rate extraction did not produce all six amount bases")
        return candidates, rules


def _extract_t2203_central_s11mj_subtotals_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
    preceding_candidates: Sequence[Mapping[str, Any]], *, page_index: int = 4,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Map Part 3 S11 subtotal cells and written sums for a jurisdiction block."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 central S11 subtotal extraction requires an official language")
    jurisdiction_sets = {
        4: ((1, "NL", "Newfoundland and Labrador" if language == "en" else "Terre-Neuve-et-Labrador", 326.75, 396.5, 378.0),
            (2, "PE", "Prince Edward Island" if language == "en" else "Île-du-Prince-Édouard", 422.75, 492.5, 474.0),
            (3, "NS", "Nova Scotia" if language == "en" else "Nouvelle-Écosse", 518.75, 588.5, 570.0)),
        6: ((7, "NB", "New Brunswick" if language == "en" else "Nouveau-Brunswick", 326.75, 396.5, 378.0),
            (8, "ON", "Ontario", 422.75, 492.5, 474.0),
            (9, "MB", "Manitoba", 518.75, 588.5, 570.0)),
        10: ((10, "YT", "Yukon", 326.75, 396.5, 378.0),
             (11, "NT", "Northwest Territories" if language == "en" else "Territoires du Nord-Ouest", 422.75, 492.5, 474.0),
             (12, "NU", "Nunavut", 518.75, 588.5, 570.0)),
    }
    if page_index not in jurisdiction_sets:
        raise ValueError("T2203 central S11 subtotal extraction supports pages 5, 7, and 11")
    jurisdictions = jurisdiction_sets[page_index]
    label = "Subtotal (S11)MJ" if language == "en" else "Total partiel (S11)MJ"
    with pdfplumber.open(BytesIO(pdf_bytes)) as document:
        if len(document.pages) <= page_index:
            raise ValueError("T2203 central Part 3 page is missing")
        page = document.pages[page_index]
        pattern = r"\s*".join(re.escape(part) for part in label.split())
        label_rects = [[float(match[key]) for key in ("x0", "top", "x1", "bottom")]
                       for match in page.search(pattern, regex=True, case=False, return_chars=False)]
        if len(label_rects) != 1:
            raise ValueError("T2203 localized S11 subtotal label is not unique")
        label_bbox = label_rects[0]
        label_center = (label_bbox[1] + label_bbox[3]) / 2
        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []

        def add_segment(x0: float, y0: float, x1: float, y1: float) -> None:
            if abs(y0 - y1) < .1:
                horizontal.append((float(y0), *sorted((float(x0), float(x1)))))
            elif abs(x0 - x1) < .1:
                vertical.append((float(x0), *sorted((float(y0), float(y1)))))

        for line in page.lines:
            add_segment(line["x0"], line["top"], line["x1"], line["bottom"])
        for rect in page.rects:
            x0, top, x1, bottom = (rect[key] for key in ("x0", "top", "x1", "bottom"))
            add_segment(x0, top, x1, top); add_segment(x1, top, x1, bottom)
            add_segment(x1, bottom, x0, bottom); add_segment(x0, bottom, x0, top)
        for curve in page.curves:
            points = [(float(x), float(y)) for x, y in curve.get("pts", [])]
            for (x0, y0), (x1, y1) in zip(points, points[1:]):
                add_segment(x0, y0, x1, y1)
        words = page.extract_words(x_tolerance=1.5, y_tolerance=3)
        fields: list[dict[str, Any]] = []
        rules: list[dict[str, Any]] = []
        for column, code, jurisdiction, col_left, col_right, divider in jurisdictions:
            equals = [word for word in words if word["text"] == "="
                      and col_left <= word["x0"] < col_left + 14
                      and abs((word["top"] + word["bottom"]) / 2 - label_center) < 1.5]
            if len(equals) != 1:
                raise ValueError(f"T2203 S11 subtotal equals marker for {code} is not unique")
            center = (equals[0]["top"] + equals[0]["bottom"]) / 2
            cell_left, cell_right = col_left + 12.0, col_right
            divider_matches = {(round(y0, 2), round(y1, 2)) for x, y0, y1 in vertical
                               if abs(x - divider) < .7 and y0 <= center <= y1}
            if len(divider_matches) != 1:
                raise ValueError(f"T2203 S11 subtotal divider for {code} is not unique")
            top, bottom = next(iter(divider_matches))
            bottom_rules = {round(y, 2) for y, left, right in horizontal
                            if abs(y - bottom) < .7 and left <= cell_left + .5
                            and right >= cell_right - .5}
            row_words = [word for word in words if word["x0"] >= 24 and word["x1"] <= 326
                         and word["top"] >= top and word["bottom"] <= bottom]
            localized_row = " ".join(word["text"] for word in row_words)
            if not bottom_rules or not _localized_label_tokens_present([label], localized_row):
                raise ValueError(f"T2203 S11 subtotal cell for {code} lacks verified bounds or label: "
                                 f"top={top}, bottom={bottom}, dividers={divider_matches}, label={localized_row!r}")
            field_id = f"T2203:{edition_id}:worksheet_result:subtotal_s11mj.{column}:0:decimal"
            fields.append({
                "field_id": field_id, "identifier_kind": "worksheet_result",
                "printed_identifier": label, "occurrence": 0, "value_type": "decimal",
                "description": (f"Part 3, {label}: amount subtotal for {jurisdiction} ({code})." if language == "en"
                               else f"Partie 3, {label} : montant partiel pour {jurisdiction} ({code})."),
                "page_index": page_index,
                "bbox": [cell_left + .5, top + .5, cell_right - .5, bottom - .5],
                "label_bbox": label_bbox,
                "coordinate_space": "pymupdf_page_top_left_points",
                "extraction_method": "t2203-part3-central-s11-subtotal-v1",
                "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
                "evidence": {"localized_output_label": localized_row,
                    "localized_output_label_bbox": label_bbox,
                    "equals_marker_bbox": [float(equals[0][key]) for key in ("x0", "top", "x1", "bottom")],
                    "jurisdiction_code": code, "jurisdiction": jurisdiction,
                    "row_top_rule_y": top, "row_bottom_rule_y": bottom,
                    "cell_border_x": [cell_left, cell_right], "decimal_divider_x": divider,
                    "source_page_index": page_index},
            })
            inputs = [str(candidate["field_id"]) for candidate in preceding_candidates
                      if candidate.get("page_index") == page_index and candidate.get("value_type") == "decimal"
                      and candidate.get("bbox", [0, 0, 0, 0])[0] >= cell_left - .8
                      and candidate.get("bbox", [0, 0, 0, 0])[2] <= cell_right + .8
                      and 100 <= candidate.get("bbox", [0, 0, 0, 0])[1]
                      and candidate.get("bbox", [0, 0, 0, 0])[3] <= top + .6]
            if not inputs:
                raise ValueError(f"T2203 S11 subtotal for {code} has no mapped amount inputs")
            rule_text = (
                f"Add the amount fields above in the {jurisdiction} column to calculate Subtotal (S11)MJ."
                if language == "en" else
                f"Additionnez les montants ci-dessus dans la colonne {code} pour calculer le total partiel (S11)MJ."
            )
            rules.append({
                "rule_id": f"T2203:{edition_id}:part3:central-s11-subtotal:{code.lower()}",
                "rule_kind": "calculation_instruction", "rule_text": rule_text,
                "logic_status": "written_only", "extraction_method": "t2203-part3-central-s11-subtotal-v1",
                "source_page_index": page_index, "input_field_ids": inputs, "output_field_ids": [field_id],
                "condition_text": None,
                "evidence": {"localized_source_label": localized_row,
                    "plus_operators_indicate_addition": True, "jurisdiction_code": code,
                    "source_page_index": page_index},
            })
        return fields, rules


def _extract_t2203_western_subtotals_pdfplumber(
    pdf_bytes: bytes,
    edition_id: str,
    language: str,
    preceding_candidates: Sequence[Mapping[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Map both printed western-grid subtotal outputs and their written directions."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 western subtotal extraction requires an official language")
    columns = (
        (4, "SK", "Saskatchewan", 326.75, 396.5, 378.0),
        (5, "AB", "Alberta", 422.75, 492.5, 474.0),
        (6, "BC", "British Columbia" if language == "en" else "Colombie-Britannique",
         518.75, 588.5, 570.0),
    )
    s11_label = "Subtotal (S11)MJ" if language == "en" else "Total partiel (S11)MJ"
    final_label = "Subtotal" if language == "en" else "Total partiel"
    with pdfplumber.open(BytesIO(pdf_bytes)) as document:
        if len(document.pages) < 9:
            raise ValueError("T2203 western Part 3 worksheet page is missing")
        page = document.pages[8]
        words = page.extract_words(x_tolerance=1.5, y_tolerance=3)
        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []

        def add_segment(x0: float, top: float, x1: float, bottom: float) -> None:
            if abs(top - bottom) < 0.1:
                horizontal.append((float(top), *sorted((float(x0), float(x1)))))
            elif abs(x0 - x1) < 0.1:
                vertical.append((float(x0), *sorted((float(top), float(bottom)))))

        for line in page.lines:
            add_segment(line["x0"], line["top"], line["x1"], line["bottom"])
        for rect in page.rects:
            x0, top, x1, bottom = (rect[key] for key in ("x0", "top", "x1", "bottom"))
            add_segment(x0, top, x1, top)
            add_segment(x1, top, x1, bottom)
            add_segment(x1, bottom, x0, bottom)
            add_segment(x0, bottom, x0, top)
        for curve in page.curves:
            points = [(float(x), float(y)) for x, y in curve.get("pts", [])]
            for (x0, y0), (x1, y1) in zip(points, points[1:]):
                add_segment(x0, y0, x1, y1)

        candidates: list[dict[str, Any]] = []
        rules: list[dict[str, Any]] = []
        first_subtotal_bottom: float | None = None
        column_by_jurisdiction = {column[1]: column[0] for column in columns}
        equals = [word for word in words if word["text"] == "=" and word["x0"] > 320 and word["top"] > 470]
        if len(equals) != 6:
            raise ValueError("T2203 western grid does not have exactly six subtotal output markers")

        for row_index, label in enumerate((s11_label, final_label)):
            if row_index == 0:
                pattern = r"\s*".join(re.escape(part) for part in label.split())
            else:
                pattern = r"\b" + re.escape(final_label) + r"\b"
            phrase_rects = [[float(match[key]) for key in ("x0", "top", "x1", "bottom")]
                           for match in page.search(pattern, regex=True, case=False, return_chars=False)]
            if row_index == 0:
                if len(phrase_rects) != 1:
                    raise ValueError("T2203 western S11 subtotal label is not unique")
            else:
                if not phrase_rects:
                    raise ValueError("T2203 western final subtotal label is missing")
                phrase_rects = [max(phrase_rects, key=lambda rect: rect[1])]
            centers = []
            for word in equals:
                center_y = (word["top"] + word["bottom"]) / 2
                if any(abs(rect[1] + rect[3] - 2 * center_y) < 2.0 for rect in phrase_rects):
                    centers.append(center_y)
            if len(centers) != 3:
                raise ValueError(f"T2203 western subtotal label {label!r} does not align with three outputs")
            row_center = sum(centers) / len(centers)
            row_equals = [word for word in equals
                          if abs((word["top"] + word["bottom"]) / 2 - row_center) < 1.0]
            if len(row_equals) != 3:
                raise ValueError(f"T2203 western subtotal row {label!r} is not unique")

            row_candidates: dict[str, dict[str, Any]] = {}
            row_bounds: tuple[float, float] | None = None
            localized_output_text = " ".join(label.split())
            for column, jurisdiction_code, jurisdiction, col_left, col_right, divider in columns:
                equals_word = [word for word in row_equals
                               if col_left <= word["x0"] < col_left + 14]
                if len(equals_word) != 1:
                    raise ValueError(f"T2203 western subtotal {label!r} lacks one equals marker for {jurisdiction_code}")
                equals_item = equals_word[0]
                equals_bbox = [float(equals_item[key]) for key in ("x0", "top", "x1", "bottom")]
                equals_center = (equals_item["top"] + equals_item["bottom"]) / 2
                divider_spans = {(round(x, 2), round(y0, 2), round(y1, 2)) for x, y0, y1 in vertical
                                 if abs(x - divider) < 1.0 and y0 - .6 <= equals_center <= y1 + .6}
                if len(divider_spans) != 1:
                    raise ValueError(f"T2203 western subtotal {label!r} lacks a unique cents divider for {jurisdiction_code}")
                cell_left, cell_right = col_left + 12.0, col_right
                row_rules = sorted({round(y, 2) for y, x0, x1 in horizontal
                                    if x0 <= cell_left + .5 and x1 >= cell_right - .5})
                above = [y for y in row_rules if y < equals_center]
                below = [y for y in row_rules if y > equals_center]
                if not above or not below:
                    raise ValueError(f"T2203 western subtotal {label!r} lacks complete cell rules for {jurisdiction_code}")
                top, bottom = max(above), min(below)
                if equals_center - top > 20 or bottom - equals_center > 20:
                    raise ValueError(f"T2203 western subtotal {label!r} has distant cell rules for {jurisdiction_code}")
                label_rects = [rect for rect in phrase_rects if abs((rect[1] + rect[3]) / 2 - equals_center) < 1.0]
                if len(label_rects) != 1:
                    raise ValueError(f"T2203 western subtotal label {label!r} is ambiguous for {jurisdiction_code}")
                label_bbox = label_rects[0]
                row_words = [word for word in words if word["x0"] >= 24 and word["x1"] <= 326
                             and word["top"] >= top and word["bottom"] <= bottom]
                label_region = " ".join(word["text"] for word in row_words)
                if not _localized_label_tokens_present([label], label_region):
                    raise ValueError(f"T2203 western subtotal label {label!r} is not verified")
                field_suffix = "subtotal_s11mj" if row_index == 0 else "subtotal_final"
                field_id = f"T2203:{edition_id}:worksheet_result:{field_suffix}.{column}:0:decimal"
                candidate = {
                    "field_id": field_id, "identifier_kind": "worksheet_result",
                    "printed_identifier": label, "occurrence": 0, "value_type": "decimal",
                    "description": (f"Part 3, {localized_output_text}: amount subtotal for {jurisdiction} ({jurisdiction_code})."
                                    if language == "en" else
                                    f"Partie 3, {localized_output_text} : montant partiel pour {jurisdiction} ({jurisdiction_code})."),
                    "page_index": 8, "bbox": [cell_left + .5, top + .5, cell_right - .5, bottom - .5],
                    "label_bbox": label_bbox, "coordinate_space": "pymupdf_page_top_left_points",
                    "extraction_method": "t2203-part3-western-subtotal-v1",
                    "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
                    "evidence": {"localized_output_label": label_region,
                        "localized_output_label_bbox": label_bbox, "equals_marker_bbox": equals_bbox,
                        "jurisdiction_code": jurisdiction_code, "jurisdiction": jurisdiction,
                        "row_top_rule_y": top, "row_bottom_rule_y": bottom,
                        "cell_border_x": [cell_left, cell_right], "decimal_divider_x": divider,
                        "source_page_index": 8},
                }
                candidates.append(candidate)
                row_candidates[jurisdiction_code] = candidate
                if row_bounds is None:
                    row_bounds = (top, bottom)

            assert row_bounds is not None
            if row_index == 0:
                first_subtotal_bottom = row_bounds[1]
            for _, jurisdiction_code, _, _, _, _ in columns:
                output_field = row_candidates[jurisdiction_code]["field_id"]
                output_top = row_candidates[jurisdiction_code]["bbox"][1]
                if row_index == 0:
                    input_candidates = [candidate for candidate in preceding_candidates
                        if candidate.get("page_index") == 8 and candidate.get("value_type") == "decimal"
                        and candidate.get("evidence", {}).get("jurisdiction_code") == jurisdiction_code
                        and candidate["bbox"][3] <= output_top + .6]
                    rule_suffix = f"subtotal-s11mj-{jurisdiction_code.lower()}"
                    rule_text = ("Add the amount fields above to calculate Subtotal (S11)MJ." if language == "en"
                                 else "Additionnez les montants ci-dessus pour calculer le total partiel (S11)MJ.")
                    input_ids = [candidate["field_id"] for candidate in input_candidates]
                    plus_top = min((candidate["bbox"][1] for candidate in input_candidates), default=output_top)
                else:
                    if first_subtotal_bottom is None:
                        raise ValueError("T2203 western final subtotal has no preceding subtotal")
                    first_id = f"T2203:{edition_id}:worksheet_result:subtotal_s11mj.{column_by_jurisdiction[jurisdiction_code]}:0:decimal"
                    input_candidates = [candidate for candidate in preceding_candidates
                        if candidate.get("page_index") == 8 and candidate.get("value_type") == "decimal"
                        and candidate.get("evidence", {}).get("jurisdiction_code") == jurisdiction_code
                        and candidate["bbox"][1] >= first_subtotal_bottom - .6
                        and candidate["bbox"][3] <= output_top + .6]
                    input_ids = [first_id, *[candidate["field_id"] for candidate in input_candidates]]
                    rule_suffix = f"subtotal-final-{jurisdiction_code.lower()}"
                    rule_text = ("Add the preceding subtotal and the following amounts to calculate the final subtotal."
                                 if language == "en" else
                                 "Additionnez le total partiel précédent et les montants suivants pour calculer le total partiel final.")
                    plus_top = min((candidate["bbox"][1] for candidate in input_candidates), default=output_top)
                plus_left, plus_right = {"SK": (320, 340), "AB": (416, 436), "BC": (512, 532)}[jurisdiction_code]
                plus_sign_bboxes = [[float(word[key]) for key in ("x0", "top", "x1", "bottom")] for word in words
                    if word["text"] == "+" and plus_left < word["x0"] < plus_right
                    and word["top"] >= plus_top - .6 and word["bottom"] <= output_top + .6]
                if not input_ids or (row_index == 1 and len(input_ids) < 2):
                    raise ValueError(f"T2203 western subtotal {label!r} has no evidenced inputs for {jurisdiction_code}")
                rules.append({
                    "rule_id": f"T2203:{edition_id}:part3:western-{rule_suffix}",
                    "rule_kind": "calculation", "rule_text": rule_text, "logic_status": "written_only",
                    "extraction_method": "t2203-part3-western-subtotal-v1", "source_page_index": 8,
                    "input_field_ids": input_ids, "output_field_ids": [output_field],
                    "evidence": {"localized_output_label": label,
                        "equals_marker_bbox": row_candidates[jurisdiction_code]["evidence"]["equals_marker_bbox"],
                        "printed_plus_sign_bboxes": plus_sign_bboxes, "input_field_ids": input_ids,
                        "interpretation": "layout-based written-only subtotal; arithmetic is not executed"},
                })
        if len(candidates) != 6 or len(rules) != 6:
            raise ValueError("T2203 western subtotal extraction did not produce six outputs and rules")
        return candidates, rules


def _extract_t2203_central_58040_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map Manitoba's single-jurisdiction Part 3 basic-personal-amount cell."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 central line 58040 requires an official language")
    with pdfplumber.open(BytesIO(pdf_bytes)) as document:
        if len(document.pages) <= 6:
            raise ValueError("T2203 Part 3 page is missing")
        page = document.pages[6]
        words = page.extract_words(x_tolerance=1.5, y_tolerance=3)
        markers = [word for word in words if word["text"] == "58040" and word["x0"] > 250]
        if len(markers) != 1:
            raise ValueError("T2203 Part 3 line-58040 row marker is not unique")
        marker = markers[0]
        center_y = (marker["top"] + marker["bottom"]) / 2
        vertical: list[tuple[float, float, float]] = []
        horizontal: list[tuple[float, float, float]] = []

        def add_segment(x0: float, top: float, x1: float, bottom: float) -> None:
            if abs(x0 - x1) < .1:
                vertical.append((float(x0), *sorted((float(top), float(bottom)))))
            elif abs(top - bottom) < .1:
                horizontal.append((float(top), *sorted((float(x0), float(x1)))))

        for line in page.lines:
            add_segment(line["x0"], line["top"], line["x1"], line["bottom"])
        for rect in page.rects:
            x0, top, x1, bottom = (rect[key] for key in ("x0", "top", "x1", "bottom"))
            add_segment(x0, top, x1, top); add_segment(x1, top, x1, bottom)
            add_segment(x1, bottom, x0, bottom); add_segment(x0, bottom, x0, top)
        for curve in page.curves:
            points = [(float(x), float(y)) for x, y in curve.get("pts", [])]
            for (x0, y0), (x1, y1) in zip(points, points[1:]):
                add_segment(x0, y0, x1, y1)
        bounds = {(round(y0, 2), round(y1, 2)) for x, y0, y1 in vertical
                  if abs(x - 570.) < .6 and y0 - .5 <= center_y <= y1 + .5}
        if len(bounds) != 1:
            raise ValueError("T2203 Part 3 line-58040 Manitoba cell bounds are not unique")
        top, bottom = next(iter(bounds))
        row_words = [word for word in words if word["x0"] >= 24 and word["x1"] <= 326.75
                     and word["top"] >= top - 2 and word["bottom"] <= bottom - .1]
        row_text = " ".join(word["text"] for word in row_words)
        expected = ("MB: Amount from line 58040 on Worksheet MB428MJ" if language == "en" else
                    "MB : Montant de la feuille de travail MB428MJ pour la ligne 58040")
        if not _localized_label_tokens_present([expected], row_text):
            raise ValueError("T2203 Part 3 line-58040 localized row description does not match")
        if not any(abs(y - bottom) < .6 and left <= 531.25 and right >= 588.0
                   for y, left, right in horizontal):
            raise ValueError("T2203 Part 3 line-58040 Manitoba cell lower rule is missing")
        marker_bbox = [float(marker[key]) for key in ("x0", "top", "x1", "bottom")]
        return [{
            "field_id": f"T2203:{edition_id}:line_column:58040.9:0:decimal",
            "identifier_kind": "line_column", "printed_identifier": "58040", "occurrence": 0,
            "value_type": "decimal", "description": expected, "page_index": 6,
            "bbox": [531.25, top + .5, 588.0, bottom - .5], "label_bbox": marker_bbox,
            "coordinate_space": "pymupdf_page_top_left_points",
            "extraction_method": "t2203-part3-central-58040-v1",
            "status": "geometry_candidate_review_required", "decimal_divider_x": 570.0,
            "evidence": {"source_row_label": row_text, "jurisdiction_code": "MB",
                "jurisdiction": "Manitoba", "source_page_index": 6,
                "cell_x": [518.75, 588.5], "cell_y": [top, bottom], "decimal_divider_x": 570.0},
        }]


def _extract_t2203_political_candidates_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str, *, jurisdiction: str = "NL",
) -> list[dict[str, Any]]:
    """Extract NL/PE/NB/BC political-contribution worksheet cells."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 political-contribution worksheet requires an official language")
    if jurisdiction not in {"NL", "PE", "NB", "BC"}:
        raise ValueError("T2203 political worksheet jurisdiction is unsupported")
    page_index = {"NL": 20, "PE": 28, "NB": 44, "BC": 87}[jurisdiction]
    line = 40 if jurisdiction == "NL" else 52 if jurisdiction == "BC" else 57
    printed_box = {"NL": "61750", "PE": "63420", "NB": "61550", "BC": "60400"}[jurisdiction]
    english = {
        "NL": "Line 40 – Newfoundland and Labrador political contribution tax credit",
        "PE": "Line 57 – Prince Edward Island political contribution tax credit",
        "NB": "Line 57 – New Brunswick political contribution tax credit",
        "BC": "Line 52 – British Columbia political contribution tax credit",
    }
    french = {
        "NL": "Ligne 40 – Crédit d'impôt de Terre-Neuve-et-Labrador pour contributions politiques",
        "PE": "Ligne 57 – Crédit d'impôt de l'Île-du-Prince-Édouard pour contributions politiques",
        "NB": "Ligne 57 – Crédit d'impôt du Nouveau-Brunswick pour contributions politiques",
        "BC": "Ligne 52 – Crédit d'impôt de la Colombie-Britannique pour contributions politiques",
    }
    heading = (english if language == "en" else french)[jurisdiction]
    if jurisdiction in {"NL", "BC"}:
        branch_headings = (
            (f"Line {printed_box} is $100 or less", f"Line {printed_box} is more than $100 but not more than $550",
             f"Line {printed_box} is more than $550") if language == "en" else
            (f"La ligne {printed_box} est de 100 $ ou moins",
             f"La ligne {printed_box} est plus de 100 $ mais pas plus que 550 $",
             f"La ligne {printed_box} est plus de 550 $")
        )
    elif jurisdiction == "PE":
        branch_headings = (
            ("Line 63420 is $100 or less", "Line 63420 is more than $100 but not more than $550",
             "Line 63420 is more than $550") if language == "en" else
            ("La ligne 63420 est de 100 $ ou moins", "La ligne 63420 est plus de 100 $ mais pas plus que 550 $",
             "La ligne 63420 est plus que 550 $")
        )
    else:
        branch_headings = (
            ("Line 61550 is $200 or less", "Line 61550 is more than $200 but not more than $550",
             "Line 61550 is more than $550") if language == "en" else
            ("La ligne 61550 est de 200 $ ou moins", "La ligne 61550 est plus de 200 $ mais pas plus que 550 $",
             "La ligne 61550 est plus de 550 $")
        )
    constants = (
        (["0.00", "75%", "0.00"], ["100.00", "50%", "75.00"], ["550.00", "33.33%", "300.00"])
        if language == "en" else
        (["0,00", "75 %", "0,00"], ["100,00", "50 %", "75,00"], ["550,00", "33,33 %", "300,00"])
    )
    if jurisdiction == "NB":
        branches = ("up_to_200", "over_200_to_550", "over_550")
        constants = ((["0.00", "75%", "0.00"], ["200.00", "50%", "75.00"], ["550.00", "33.33%", "300.00"])
                     if language == "en" else
                     (["0,00", "75 %", "0,00"], ["200,00", "50 %", "75,00"], ["550,00", "33,33 %", "300,00"]))
    else:
        branches = ("up_to_100", "over_100_to_550", "over_550")
    columns = tuple((branch, x0, x1, divider, label, column_constants)
                    for (branch, x0, x1, divider), label, column_constants in zip(
                        ((branches[0], 290.75, 372.51, 354.),
                         (branches[1], 389.75, 471.51, 453.),
                         (branches[2], 488.75, 570.51, 552.)), branch_headings, constants))
    rows = ({"1": (453., 477., 468.), "3": (489., 501., 492.),
             "5": (513., 525., 516.), "7": (537., 561., 552.)} if jurisdiction == "NL" else
            {"1": (453., 465., 456.), "3": (477., 489., 480.),
             "5": (501., 513., 504.), "7": (537., 549., 540.)} if jurisdiction == "PE" else
            {"1": (456., 480., 471.), "3": (492., 504., 495.),
             "5": (516., 528., 519.), "7": (540., 564., 555.)} if jurisdiction == "NB" else
            {"1": (411., 435., 426.), "3": (447., 459., 450.),
             "5": (471., 483., 474.), "7": (495., 519., 510.)})
    if jurisdiction == "NB" and language == "fr":
        rows = {"1": (468., 489., 480.), "3": (501., 513., 504.),
                "5": (525., 537., 528.), "7": (549., 582., 573.)}
    if jurisdiction == "BC" and language == "fr":
        rows = {"1": (426., 447., 438.), "3": (459., 471., 462.),
                "5": (483., 495., 486.), "7": (507., 540., 531.)}
    with pdfplumber.open(BytesIO(pdf_bytes)) as document:
        if len(document.pages) <= page_index:
            raise ValueError("T2203 political-contribution worksheet page is missing")
        page = document.pages[page_index]
        words = page.extract_words(x_tolerance=1.5, y_tolerance=3)
        page_text = " ".join(word["text"] for word in words)
        if not _localized_label_tokens_present([heading, *branch_headings], page_text):
            raise ValueError("T2203 political-contribution worksheet localized labels do not match")
        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []

        def add_segment(x0: float, top: float, x1: float, bottom: float) -> None:
            if abs(top - bottom) < .1:
                horizontal.append((float(top), *sorted((float(x0), float(x1)))))
            elif abs(x0 - x1) < .1:
                vertical.append((float(x0), *sorted((float(top), float(bottom)))))

        for line_shape in page.lines:
            add_segment(line_shape["x0"], line_shape["top"], line_shape["x1"], line_shape["bottom"])
        for rect in page.rects:
            x0, top, x1, bottom = (rect[key] for key in ("x0", "top", "x1", "bottom"))
            add_segment(x0, top, x1, top); add_segment(x1, top, x1, bottom)
            add_segment(x1, bottom, x0, bottom); add_segment(x0, bottom, x0, top)
        for curve in page.curves:
            points = [(float(x), float(y)) for x, y in curve.get("pts", [])]
            for (x0, y0), (x1, y1) in zip(points, points[1:]):
                add_segment(x0, y0, x1, y1)

        out: list[dict[str, Any]] = []
        for occurrence, (branch, base_x0, x1, divider, label, fixed_constants) in enumerate(columns):
            for step in ("1", "3", "5", "7"):
                top, bottom, marker_y = rows[step]
                if jurisdiction not in {"NB", "BC"}:
                    shift = 12. if language == "fr" and jurisdiction == "NL" else 9. if language == "fr" else 0.
                    top += shift + (6. if language == "fr" and jurisdiction == "PE" and step == "7" else 0.)
                    bottom += shift + (6. if language == "fr" and step == "7" else 0.)
                    marker_y += (18. if language == "fr" and jurisdiction == "NL" and step == "7" else
                                 15. if language == "fr" and jurisdiction == "PE" and step == "7" else shift)
                x0 = base_x0 if step == "1" else base_x0 + 12.
                marker_x = 579.5 if language == "fr" and jurisdiction == "NL" else 576.
                markers = [word for word in words if word["text"] == step and abs(word["x0"] - marker_x) < 1.
                           and abs(word["top"] - marker_y) < 1.]
                if len(markers) != 1:
                    raise ValueError(f"T2203 political worksheet step {step} marker is not unique")
                covered = x0
                for left, right in sorted((left, right) for y, left, right in horizontal
                                          if abs(y - bottom) < .2 and right >= x0 - .7 and left <= x1 + .7):
                    if left > covered + .8:
                        break
                    covered = max(covered, right)
                if covered < x1 - .7 or not any(abs(x - divider) < .2 and y0 - .2 <= top and y1 + 1.2 >= bottom
                                                for x, y0, y1 in vertical):
                    raise ValueError(f"T2203 political worksheet step {step} column {occurrence + 1} geometry is missing")
                step_text = {
                    "1": (f"Total political contributions from line {printed_box}" if language == "en"
                          else f"Total des contributions politiques selon la ligne {printed_box}"),
                    "3": ("Line 1 minus line 2" if language == "en" else "Ligne 1 moins ligne 2"),
                    "5": ("Line 3 multiplied by the percentage from line 4" if language == "en"
                          else "Ligne 3 multipliée par le pourcentage de la ligne 4"),
                    "7": ("Line 5 plus line 6" if language == "en" else "Ligne 5 plus ligne 6"),
                }[step]
                marker = markers[0]
                out.append({
                    "field_id": f"T2203:{edition_id}:{jurisdiction.lower()}428mj-political:line{line}:{branch}:step:{step}:decimal",
                    "identifier_kind": "worksheet_step", "printed_identifier": step,
                    "section_id": f"{jurisdiction}428MJ-line{line}-{branch}", "occurrence": occurrence,
                    "value_type": "decimal",
                    "description": f"{jurisdiction}428MJ political-contribution worksheet ({label}), step {step}: {step_text}.",
                    "page_index": page_index, "bbox": [x0 + .5, top + .5, x1 - .5, bottom - .5],
                    "label_bbox": [float(marker[key]) for key in ("x0", "top", "x1", "bottom")],
                    "coordinate_space": "pymupdf_page_top_left_points",
                    "extraction_method": f"t2203-{jurisdiction.lower()}428mj-political-page{page_index + 1}-v1",
                    "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
                    "evidence": {"printed_line": str(line), "worksheet_step": step,
                        "branch_id": branch, "localized_branch_heading": label,
                        "localized_heading": heading, "cell_rule_y": bottom,
                        "cell_x": [x0, x1], "decimal_divider_x": divider,
                        "branch_fixed_constants": fixed_constants},
                })
        if len(out) != 12:
            raise ValueError("T2203 political-contribution worksheet must yield twelve writable cells")
        return out


def _extract_t2203_on428_line23_destination_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map ON428MJ Part 4 line 23, the Ontario dividend worksheet destination."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 ON428MJ line 23 requires an official language")
    with pdfplumber.open(BytesIO(pdf_bytes)) as document:
        if len(document.pages) <= 45:
            raise ValueError("T2203 ON428MJ page 46 is missing")
        page = document.pages[45]
        words = page.extract_words(x_tolerance=1.5, y_tolerance=3)
        heading = ("Ontario dividend tax credit (use Worksheet ON428MJ)" if language == "en" else
                   "Crédit d'impôt de l'Ontario pour dividendes (utilisez la feuille de travail ON428MJ)")
        if not _localized_label_tokens_present([heading], " ".join(word["text"] for word in words)):
            raise ValueError("T2203 ON428MJ line-23 localized label is missing")
        top, bottom, marker_y = (555., 579., 570.) if language == "en" else (552., 576., 567.)
        x0, x1, divider = 392.8, 462.5, 444.
        markers = [word for word in words if word["text"] == "23" and abs(word["x0"] - 468.) < .8
                   and abs(word["top"] - marker_y) < .8]
        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []

        def add_segment(ax: float, ay: float, bx: float, by: float) -> None:
            if abs(ay - by) < .1:
                horizontal.append((float(ay), *sorted((float(ax), float(bx)))))
            elif abs(ax - bx) < .1:
                vertical.append((float(ax), *sorted((float(ay), float(by)))))

        for line in page.lines:
            add_segment(line["x0"], line["top"], line["x1"], line["bottom"])
        for rect in page.rects:
            ax, ay, bx, by = (rect[key] for key in ("x0", "top", "x1", "bottom"))
            add_segment(ax, ay, bx, ay); add_segment(bx, ay, bx, by)
            add_segment(bx, by, ax, by); add_segment(ax, by, ax, ay)
        for curve in page.curves:
            points = [(float(x), float(y)) for x, y in curve.get("pts", [])]
            for (ax, ay), (bx, by) in zip(points, points[1:]):
                add_segment(ax, ay, bx, by)
        covered = x0
        for left, right in sorted((left, right) for y, left, right in horizontal
                                  if abs(y - bottom) < .2 and right >= x0 - .7 and left <= x1 + .7):
            if left > covered + .8:
                break
            covered = max(covered, right)
        if (len(markers) != 1 or covered < x1 - .7 or not any(
                abs(x - divider) < .2 and y0 - .2 <= top and y1 + 1.2 >= bottom
                for x, y0, y1 in vertical)):
            raise ValueError("T2203 ON428MJ line-23 amount geometry is missing")
        description = ("ON428MJ line 23: Ontario dividend tax credit from Worksheet ON428MJ." if language == "en" else
                       "ON428MJ ligne 23 : Crédit d'impôt de l'Ontario pour dividendes selon la feuille de travail ON428MJ.")
        marker = markers[0]
        return [{"field_id": f"T2203:{edition_id}:on428mj:line:23:0:decimal",
            "identifier_kind": "line", "printed_identifier": "23", "section_id": "ON428MJ",
            "occurrence": 0, "value_type": "decimal", "description": description, "page_index": 45,
            "bbox": [x0 + .5, top + .5, x1 - .5, bottom - .5],
            "label_bbox": [float(marker[key]) for key in ("x0", "top", "x1", "bottom")],
            "coordinate_space": "pymupdf_page_top_left_points",
            "extraction_method": "t2203-on428mj-line23-destination-page46-v1",
            "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
            "evidence": {"form_section": "ON428MJ Part 4", "printed_line": "23",
                "localized_heading": heading, "cell_rule_y": bottom,
                "cell_x": [x0, x1], "decimal_divider_x": divider}}]


def _extract_t2203_on428_page47_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map ON428MJ page 47's amount cells for the Ontario surtax calculation."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 ON428MJ page-47 extraction requires an official language")
    with pdfplumber.open(BytesIO(pdf_bytes)) as document:
        if len(document.pages) <= 46:
            raise ValueError("T2203 ON428MJ page 47 is missing")
        page = document.pages[46]
        words = page.extract_words(x_tolerance=1.5, y_tolerance=3)
        heading = "Ontario surtax:" if language == "en" else "Surtaxe de l'Ontario :"
        if not _localized_label_tokens_present([heading], " ".join(word["text"] for word in words)):
            raise ValueError("T2203 ON428MJ page-47 localized section heading does not match")
        horizontals: list[tuple[float, float, float]] = []
        verticals: list[tuple[float, float, float]] = []

        def add_segment(ax: float, ay: float, bx: float, by: float) -> None:
            if abs(ay - by) < .1:
                horizontals.append((float(ay), *sorted((float(ax), float(bx)))))
            elif abs(ax - bx) < .1:
                verticals.append((float(ax), *sorted((float(ay), float(by)))))

        for line in page.lines:
            add_segment(line["x0"], line["top"], line["x1"], line["bottom"])
        for rect in page.rects:
            x0, top, x1, bottom = (rect[key] for key in ("x0", "top", "x1", "bottom"))
            add_segment(x0, top, x1, top); add_segment(x1, top, x1, bottom)
            add_segment(x1, bottom, x0, bottom); add_segment(x0, bottom, x0, top)
        for curve in page.curves:
            points = [(float(x), float(y)) for x, y in curve.get("pts", [])]
            for (ax, ay), (bx, by) in zip(points, points[1:]):
                add_segment(ax, ay, bx, by)
        specs = [
            ("30",488.8,570.5,552.,33.,45.,576.,36.,False),("31",380.8,462.5,444.,63.,75.,468.,66.,False),
            ("32",272.8,354.5,336.,81.,93.,360.,84.,False),("33",284.8,354.5,336.,93.,105.,360.,96.,False),
            ("34",284.8,354.5,336.,105.,117.,360.,108.,False),("35",272.8,354.5,336.,123.,135.,360.,126.,False),
            ("36",380.8,462.5,444.,141.,153.,468.,144.,True),("37",380.8,462.5,444.,153.,165.,468.,156.,True),
            ("38",380.8,462.5,444.,201.,213.,468.,204.,False),("39",380.8,462.5,444.,213.,225.,468.,216.,False),
            ("40",380.8,462.5,444.,225.,237.,468.,228.,True),("41",488.8,570.5,552.,243.,255.,576.,246.,True),
            ("42",488.8,570.5,552.,255.,267.,576.,258.,True),("43",488.8,570.5,552.,267.,291.,576.,282.,True),
            ("44",488.8,570.5,552.,291.,303.,576.,294.,True),("45",488.8,570.5,552.,303.,339.,576.,330.,True),
            ("46",488.8,570.5,552.,339.,351.,576.,342.,True),
        ]
        english = {
            "30":"Amount from line 29 of the previous page","31":"Amount from line 11 of the previous page",
            "32":"Amount from line 11 of the previous page","33":"Amount from line 23 of the previous page",
            "34":'Line 32 minus line 33 (if negative, enter "0")',"35":"Amount from line 25 of the previous page",
            "36":"Enter whichever is less: amount from line 34 or line 35.","37":"Line 31 minus line 36",
            "38":'(Line 37 – $5,710) × 20% (if negative, enter "0")',
            "39":'(Line 37 – $7,307) × 36% (if negative, enter "0")',"40":"Line 38 plus line 39",
            "41":"Line 40 × percentage from line 12","42":"Line 30 plus line 41",
            "43":"Residents of Ontario only: Ontario dividend tax credit from line 23 of the previous page",
            "44":'Line 42 minus line 43 (if negative, enter "0")',
            "45":"Ontario additional tax for minimum tax purposes: If you entered an amount on line 11 of Part 5 of Form T691, use Worksheet ON428MJ to calculate your additional tax for minimum tax purposes.",
            "46":"Line 44 plus line 45"}
        french = {
            "30":"Montant de la ligne 29 de la page précédente","31":"Montant de la ligne 11 de la page précédente",
            "32":"Montant de la ligne 11 de la page précédente","33":"Montant de la ligne 23 de la page précédente",
            "34":'Ligne 32 moins ligne 33 (si négatif, inscrivez « 0 »)',"35":"Montant de la ligne 25 de la page précédente",
            "36":"Inscrivez le montant le moins élevé : ligne 34 ou ligne 35.","37":"Ligne 31 moins ligne 36",
            "38":'(Ligne 37 – 5 710 $) × 20 % (si négatif, inscrivez « 0 »)',
            "39":'(Ligne 37 – 7 307 $) × 36 % (si négatif, inscrivez « 0 »)',"40":"Ligne 38 plus ligne 39",
            "41":"Ligne 40 × pourcentage de la ligne 12","42":"Ligne 30 plus ligne 41",
            "43":"Résidents de l'Ontario seulement : Crédit d'impôt de l'Ontario pour dividendes selon la ligne 23 de la page précédente",
            "44":'Ligne 42 moins ligne 43 (si négatif, inscrivez « 0 »)',
            "45":"Impôt supplémentaire de l'Ontario relatif à l'impôt minimum : Si vous avez inscrit un montant à la ligne 11 de la partie 5 du formulaire T691, utilisez la feuille de travail ON428MJ pour calculer votre impôt supplémentaire relatif à l'impôt minimum.",
            "46":"Ligne 44 plus ligne 45"}
        descriptions = english if language == "en" else french
        fields: list[dict[str, Any]] = []
        for line, base_x0, x1, divider, base_top, base_bottom, marker_x, marker_y, operator_gutter in specs:
            shift = 3. if language == "fr" and int(line) <= 37 else 0.
            top, bottom, expected_marker_y = base_top + shift, base_bottom + shift, marker_y + shift
            x0 = base_x0 + (12. if operator_gutter else 0.)
            markers = [word for word in words if word["text"] == line and abs(word["x0"] - marker_x) < .8
                       and abs(word["top"] - expected_marker_y) < .8]
            covered = x0
            for left, right in sorted((left, right) for y, left, right in horizontals
                                      if abs(y - bottom) < .2 and right >= x0 - .7 and left <= x1 + .7):
                if left > covered + .8:
                    break
                covered = max(covered, right)
            if (len(markers) != 1 or covered < x1 - .7 or not any(
                    abs(x - divider) < .2 and y0 - .2 <= top and y1 + 1.2 >= bottom
                    for x, y0, y1 in verticals)):
                raise ValueError(f"T2203 ON428MJ line {line} amount-cell geometry is missing")
            marker = markers[0]
            fields.append({
                "field_id": f"T2203:{edition_id}:on428mj:page47:line:{line}:0:decimal",
                "identifier_kind": "line", "printed_identifier": line,
                "section_id": "ON428MJ-ontario-surtax", "occurrence": 0, "value_type": "decimal",
                "description": f"ON428MJ line {line}: {descriptions[line]}", "page_index": 46,
                "bbox": [x0 + .5, top + .5, x1 - .5, bottom - .5],
                "label_bbox": [float(marker[key]) for key in ("x0", "top", "x1", "bottom")],
                "coordinate_space": "pymupdf_page_top_left_points",
                "extraction_method": "t2203-on428mj-page47-surtax-v1",
                "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
                "evidence": {"form_section": "ON428MJ Ontario surtax", "printed_line": line,
                    "cell_rule_y": bottom, "cell_x": [x0, x1], "decimal_divider_x": divider,
                    "operator_gutter_excluded": operator_gutter}})
        return fields


def _extract_t2203_nb428_family_income_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map NB428MJ's bilingual two-column family-income worksheet."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NB428MJ family-income extraction requires an official language")
    labels = {
        "en": {
            "heading": "Adjusted family income calculation for the New Brunswick low-income tax reduction",
            "34": 'Net income from line 23600 of the return (or the amount you would have entered if the instructions on line 23600 said "if negative, show in brackets")',
            "35": "Total of the universal child care benefit (UCCB) repayment (line 21300 of the return) and the registered disability savings plan (RDSP) income repayment (included on line 23200 of the return)",
            "36": "Line 34 plus line 35", "37": "Total of the UCCB income (line 11700 of the return) and the RDSP income (line 12500 of the return)",
            "38": 'Line 36 minus line 37 (if negative, enter "0")', "39": "Add the amounts from line 38 of columns 1 and 2, if any. Enter this amount on line 45.",
        },
        "fr": {
            "heading": "Calcul du revenu familial rajusté pour la réduction d'impôt du Nouveau-Brunswick",
            "34": 'Revenu net de la ligne 23600 de la déclaration (ou le montant que vous auriez inscrit si les instructions à la ligne 23600 avaient été « si négatif, indiquez le montant entre parenthèses »)',
            "35": "Total du remboursement de la prestation universelle pour la garde d'enfants (PUGE) (ligne 21300 de la déclaration) et du remboursement d'un régime enregistré d'épargne-invalidité (REEI) (inclus à la ligne 23200 de la déclaration)",
            "36": "Ligne 34 plus ligne 35", "37": "Total du revenu de la PUGE (ligne 11700 de la déclaration) et du REEI (ligne 12500 de la déclaration)",
            "38": 'Ligne 36 moins ligne 37 (si négatif, inscrivez « 0 »)', "39": "Additionnez les montants de la ligne 38 des colonnes 1 et 2, s'il y en a. Inscrivez ce montant à la ligne 45.",
        },
    }[language]
    page_index = 38
    with pdfplumber.open(BytesIO(pdf_bytes)) as document:
        if len(document.pages) <= page_index:
            raise ValueError("T2203 NB428MJ page 39 is missing")
        page = document.pages[page_index]
        words = page.extract_words(x_tolerance=1.5, y_tolerance=3)
        text = " ".join(word["text"] for word in words)
        if not _localized_label_tokens_present(list(labels.values()), text):
            raise ValueError("T2203 NB428MJ localized family-income labels do not match")
        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []

        def add_segment(x0: float, top: float, x1: float, bottom: float) -> None:
            if abs(top - bottom) < .1:
                horizontal.append((float(top), min(float(x0), float(x1)), max(float(x0), float(x1))))
            elif abs(x0 - x1) < .1:
                vertical.append((float(x0), min(float(top), float(bottom)), max(float(top), float(bottom))))

        for line in page.lines:
            add_segment(line["x0"], line["top"], line["x1"], line["bottom"])
        for rect in page.rects:
            x0, top, x1, bottom = (rect[key] for key in ("x0", "top", "x1", "bottom"))
            add_segment(x0, top, x1, top); add_segment(x1, top, x1, bottom)
            add_segment(x1, bottom, x0, bottom); add_segment(x0, bottom, x0, top)
        for curve in page.curves:
            points = [item[1] for item in curve.get("path", []) if item[0] in {"m", "l"}]
            for (x0, y0), (x1, y1) in zip(points, points[1:]):
                add_segment(x0, y0, x1, y1)

        row_geometry = {
            "34": ((333., 357.), (363., 396.), False),
            "35": ((357., 390.), (396., 429.), True),
            "36": ((390., 402.), (429., 441.), True),
            "37": ((402., 426.), (441., 465.), True),
            "38": ((426., 438.), (465., 477.), True),
        }
        columns = ((380.75, 462.25, 444.), (488.75, 570.25, 552.))
        candidates: list[dict[str, Any]] = []
        marker_y = {"34": 347.96, "35": 380.96, "36": 392.96,
                    "37": 416.96, "38": 428.96}
        for line, (en_geometry, fr_geometry, after_operator) in row_geometry.items():
            top, bottom = fr_geometry if language == "fr" else en_geometry
            expected_y = marker_y[line] + (39. if language == "fr" else 0.)
            markers = [word for word in words if word["text"] == line
                       and word["x0"] > 570 and abs(word["top"] - expected_y) < 1.]
            if len(markers) != 1:
                raise ValueError(f"T2203 NB428MJ line {line} marker is not unique")
            for occurrence, (left, right, divider) in enumerate(columns):
                x0 = left + (12. if after_operator else 0.)
                covered = x0
                for seg_left, seg_right in sorted((l, r) for y, l, r in horizontal
                                                  if abs(y - bottom) < .2 and r >= x0 - .7 and l <= right + .7):
                    if seg_left > covered + .8:
                        break
                    covered = max(covered, seg_right)
                if covered < right - .7 or not any(
                    abs(x - divider) < .35 and y0 - .2 <= top and y1 + .2 >= bottom
                    for x, y0, y1 in vertical
                ):
                    raise ValueError(f"T2203 NB428MJ line {line} column {occurrence + 1} geometry is missing")
                candidates.append({
                    "field_id": f"T2203:{edition_id}:nb428mj:family-income:line:{line}:{occurrence}:decimal",
                    "identifier_kind": "line", "printed_identifier": line,
                    "section_id": "NB428MJ-adjusted-family-income", "occurrence": occurrence,
                    "value_type": "decimal", "description": labels[line], "page_index": page_index,
                    "bbox": [x0 + .5, top + .5, right - .5, bottom - .5],
                    "label_bbox": [float(markers[0]["x0"]), float(markers[0]["top"]),
                                   float(markers[0]["x1"]), float(markers[0]["bottom"])],
                    "coordinate_space": "pymupdf_page_top_left_points",
                    "extraction_method": "t2203-nb428mj-family-income-page39-v1",
                    "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
                    "evidence": {"form_section": "NB428MJ low-income tax reduction",
                                 "printed_line": line, "column": occurrence + 1,
                                 "localized_source_text": labels[line], "cell_rule_y": bottom,
                                 "cell_x": [x0, right], "decimal_divider_x": divider},
                })
        line = "39"
        top, bottom = (438., 462.) if language == "en" else (477., 501.)
        expected_y = 452.96 + (39. if language == "fr" else 0.)
        markers = [word for word in words if word["text"] == line and word["x0"] > 570
                   and abs(word["top"] - expected_y) < 1.]
        left, right, divider = columns[1]
        covered = max((r for y, l, r in horizontal if abs(y - bottom) < .2
                       and l <= right + .7 and r >= left - .7), default=0.)
        if len(markers) != 1 or covered < right - .7 or not any(
            abs(x - divider) < .35 and y0 - .2 <= top and y1 + .2 >= bottom
            for x, y0, y1 in vertical
        ):
            raise ValueError("T2203 NB428MJ line 39 geometry is missing")
        candidates.append({
            "field_id": f"T2203:{edition_id}:nb428mj:family-income:line:39:0:decimal",
            "identifier_kind": "line", "printed_identifier": "39",
            "section_id": "NB428MJ-adjusted-family-income", "occurrence": 0,
            "value_type": "decimal", "description": labels["39"], "page_index": page_index,
            "bbox": [left + .5, top + .5, right - .5, bottom - .5],
            "label_bbox": [float(markers[0]["x0"]), float(markers[0]["top"]),
                           float(markers[0]["x1"]), float(markers[0]["bottom"])],
            "coordinate_space": "pymupdf_page_top_left_points",
            "extraction_method": "t2203-nb428mj-family-income-page39-v1",
            "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
            "evidence": {"form_section": "NB428MJ adjusted-family-income calculation",
                         "printed_line": line, "localized_source_text": labels[line],
                         "cell_rule_y": bottom, "cell_x": [left, right],
                         "decimal_divider_x": divider},
        })
        if len(candidates) != 11:
            raise ValueError("T2203 NB428MJ family-income worksheet must yield 11 cells")
        return candidates


def _extract_t2203_nb428_low_income_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map NB428MJ page 39 carryover and tax-reduction fields."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NB428MJ low-income extraction requires an official language")
    labels = {
        "en": {
            "heading": "New Brunswick low-income tax reduction",
            "31": "Amount from line 30 of the previous page",
            "32": "Unused low-income tax reduction from your spouse or common-law partner",
            "33": 'Line 31 minus line 32 (if negative, enter "0")',
            "40": "Amount from line 33 above", "41": "Basic reduction",
            "42": "Reduction for spouse or common-law partner",
            "43": "Reduction for an eligible dependant claimed on line 30400 of your return",
            "44": "Add lines 41 to 43. (maximum $1,604)",
            "45": "Adjusted family income: Amount from line 39 above",
            "47": 'Line 45 minus line 46 (if negative, enter "0")',
            "49": "Line 47 multiplied by the percentage from line 48",
            "50": 'New Brunswick low-income tax reduction Line 44 minus line 49 (if negative, enter "0")',
            "51": 'Line 40 minus line 50 (if negative, enter "0")',
        },
        "fr": {
            "heading": "Réduction d'impôt du Nouveau-Brunswick pour les personnes à faible revenu",
            "31": "Montant de la ligne 30 de la page précédente",
            "32": "Réduction d'impôt pour les personnes à faible revenu inutilisé de votre époux ou conjoint de fait",
            "33": 'Ligne 31 moins ligne 32 (si négatif, inscrivez « 0 »)',
            "40": "Montant de la ligne 33 ci-dessus", "41": "Réduction de base",
            "42": "Réduction pour époux ou conjoint de fait",
            "43": "Réduction pour une personne à charge admissible demandée à la ligne 30400 de votre déclaration",
            "44": "Additionnez les lignes 41 à 43. (maximum 1 604 $)",
            "45": "Revenu familial rajusté : Montant de la ligne 39 ci-dessus",
            "47": 'Ligne 45 moins ligne 46 (si négatif, inscrivez « 0 »)',
            "49": "Ligne 47 multipliée par le pourcentage de la ligne 48",
            "50": 'Réduction d\'impôt du Nouveau-Brunswick pour les personnes à faible revenu Ligne 44 moins ligne 49 (si négatif, inscrivez « 0 »)',
            "51": 'Ligne 40 moins ligne 50 (si négatif, inscrivez « 0 »)',
        },
    }[language]
    rows = [
        ("31", 488.75, 570.51, (42.,54.), (39.,51.), 576., (44.96,41.96), 552., False),
        ("32", 488.75, 570.51, (129.,153.), (135.,168.), 576., (143.96,158.96), 552., True),
        ("33", 488.75, 570.51, (153.,177.), (168.,192.), 576., (167.96,182.96), 552., True),
        ("40", 488.75, 570.51, (489.,501.), (519.,531.), 576., (491.96,521.96), 552., False),
        ("41", 380.75, 462.51, (501.,513.), (531.,543.), 468., (503.96,533.96), 444., False),
        ("42", 380.75, 462.51, (513.,525.), (543.,555.), 468., (515.96,545.96), 444., True),
        ("43", 380.75, 462.51, (537.,549.), (567.,579.), 468., (539.96,569.96), 444., True),
        ("44", 380.75, 462.51, (549.,561.), (579.,591.), 468., (551.96,581.96), 444., True),
        ("45", 272.75, 354.51, (561.,585.), (591.,615.), 361., (574.46,605.96), 336., False),
        ("47", 272.75, 354.51, (597.,609.), (627.,639.), 361., (598.46,629.96), 336., True),
        ("49", 380.75, 462.51, (621.,633.), (651.,663.), 468., (623.96,653.96), 444., True),
        ("50", 488.75, 570.51, (645.,657.), (675.,687.), 576., (647.96,677.96), 552., True),
        ("51", 488.75, 570.51, (657.,669.), (687.,699.), 576., (659.96,689.96), 552., True),
    ]
    with pdfplumber.open(BytesIO(pdf_bytes)) as document:
        if len(document.pages) <= 38:
            raise ValueError("T2203 NB428MJ page 39 is missing")
        page = document.pages[38]
        words = page.extract_words(x_tolerance=1.5, y_tolerance=3)
        text = " ".join(word["text"] for word in words)
        if not _localized_label_tokens_present(list(labels.values()), text):
            raise ValueError("T2203 NB428MJ low-income localized labels do not match")
        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []

        def add_segment(x0: float, top: float, x1: float, bottom: float) -> None:
            if abs(top - bottom) < .1:
                horizontal.append((float(top), min(float(x0), float(x1)), max(float(x0), float(x1))))
            elif abs(x0 - x1) < .1:
                vertical.append((float(x0), min(float(top), float(bottom)), max(float(top), float(bottom))))

        for line in page.lines:
            add_segment(line["x0"], line["top"], line["x1"], line["bottom"])
        for rect in page.rects:
            x0, top, x1, bottom = (rect[key] for key in ("x0", "top", "x1", "bottom"))
            add_segment(x0, top, x1, top); add_segment(x1, top, x1, bottom)
            add_segment(x1, bottom, x0, bottom); add_segment(x0, bottom, x0, top)
        for curve in page.curves:
            points = [item[1] for item in curve.get("path", []) if item[0] in {"m", "l"}]
            for (x0, y0), (x1, y1) in zip(points, points[1:]):
                add_segment(x0, y0, x1, y1)
        found = []
        for line, left, right, en_y, fr_y, marker_x, marker_ys, divider, exclude in rows:
            top, bottom = fr_y if language == "fr" else en_y
            marker_y = marker_ys[1] if language == "fr" else marker_ys[0]
            markers = [word for word in words if word["text"] == line
                       and abs(word["x0"] - marker_x) < 1.
                       and abs(word["top"] - marker_y) < 1.]
            x0 = left + (12. if exclude else 0.)
            covered = max((r for y, l, r in horizontal if abs(y - bottom) < .2
                           and l <= right + .7 and r >= x0 - .7), default=0.)
            if len(markers) != 1 or covered < right - .7 or not any(
                abs(x - divider) < .35 and y0 - .2 <= top and y1 + .2 >= bottom
                for x, y0, y1 in vertical
            ):
                raise ValueError(f"T2203 NB428MJ line {line} cell geometry is missing")
            found.append({
                "field_id": f"T2203:{edition_id}:nb428mj:line:{line}:0:decimal",
                "identifier_kind": "line", "printed_identifier": line,
                "section_id": "NB428MJ-low-income-tax-reduction", "occurrence": 0,
                "value_type": "decimal", "description": labels[line], "page_index": 38,
                "bbox": [x0 + .5, top + .5, right - .5, bottom - .5],
                "label_bbox": [float(markers[0]["x0"]), float(markers[0]["top"]),
                               float(markers[0]["x1"]), float(markers[0]["bottom"])],
                "coordinate_space": "pymupdf_page_top_left_points",
                "extraction_method": "t2203-nb428mj-low-income-page39-v1",
                "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
                "evidence": {
                    "form_section": "NB428MJ low-income tax reduction", "printed_line": line,
                    "localized_source_text": labels[line], "cell_x": [x0, right],
                    "cell_y": [top, bottom], "decimal_divider_x": divider,
                    "printed_box_number": {"41":"61570", "42":"61580", "43":"61590"}.get(line),
                    "fixed_constants": {"41":"$802", "42":"$802", "43":"$802",
                        "44":"$1,604 maximum", "47":"$21,920.00", "49":"3%"}.get(line),
                    "operator_excluded": exclude,
                },
            })
        if len(found) != 13:
            raise ValueError("T2203 NB428MJ low-income extraction must yield 13 cells")
        return found


def _extract_t2203_nb428_tax_payable_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map NB428MJ Part 4 tax payable and spouse carryover cells."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NB428MJ tax-payable extraction requires an official language")
    labels = {
        "en": {
            "heading": "Unused low-income tax reduction that your spouse or common-law partner can claim",
            "52": "Amount from line 51 of the previous page (line 20 if you were not a resident of New Brunswick)",
            "53": "Amount from line 50 of the previous page", "54": "Amount from line 40 of the previous page",
            "55": 'Unused amount Line 53 minus line 54 (if negative, enter "0")',
            "56": "New Brunswick political contributions made in 2025",
            "57": "New Brunswick political contribution tax credit (use Worksheet NB428MJ) (maximum $500)",
            "58": 'Line 52 minus line 57 (if negative, enter "0")',
            "59": "Labour-sponsored venture capital fund tax credit from NB-LSVC-1 certificate(s) (maximum $2,000)",
            "60": 'Line 58 minus line 59 (if negative, enter "0")',
            "61": "Small business investor tax credit (complete Form T1258) (maximum $125,000)",
            "62": 'New Brunswick tax Line 60 minus line 61 (if negative, enter "0") Enter this amount on line 4 in Part 5 of your Form T2203.',
        },
        "fr": {
            "heading": "Réduction d'impôt pour les personnes à faible revenu inutilisée que votre époux ou conjoint de fait peut demander",
            "52": "Montant de la ligne 51 de la page précédente (ligne 20 si vous n'êtes pas résident du Nouveau-Brunswick).",
            "53": "Montant de la ligne 50 de la page précédente", "54": "Montant de la ligne 40 de la page précédente",
            "55": 'Montant inutilisé Ligne 53 moins ligne 54 (si négatif, inscrivez « 0 »)',
            "56": "Contributions politiques du Nouveau-Brunswick versées en 2025",
            "57": "Crédit d'impôt du Nouveau-Brunswick pour contributions politiques (utilisez la feuille de travail NB428MJ) (maximum 500 $)",
            "58": 'Ligne 52 moins ligne 57 (si négatif, inscrivez « 0 »)',
            "59": "Crédit d'impôt pour capital de risque de travailleurs selon le ou les certificats NB-LSVC-1 (maximum 2 000 $)",
            "60": 'Ligne 58 moins ligne 59 (si négatif, inscrivez « 0 »)',
            "61": "Crédit d'impôt pour les investisseurs dans les petites entreprises (remplissez le formulaire T1258) (maximum 125 000 $)",
            "62": 'Impôt du Nouveau-Brunswick Ligne 60 moins ligne 61 (si négatif, inscrivez « 0 ») Inscrivez ce montant à la ligne 4 de la partie 5 de votre formulaire T2203.',
        },
    }[language]
    rows = [
        ("52",488.75,570.51,(39.,51.),(42.,54.),576.,(41.96,44.96),552.,False),
        ("53",380.75,462.51,(84.,96.),(93.,105.),468.,(86.96,95.96),444.,False),
        ("54",380.75,462.51,(96.,108.),(105.,117.),468.,(98.96,107.96),444.,True),
        ("55",380.75,462.51,(108.,120.),(117.,129.),468.,(110.96,119.96),444.,True),
        ("56",380.75,462.51,(135.,147.),(144.,156.),468.,(137.96,146.96),444.,False),
        ("57",488.75,570.51,(147.,159.),(168.,180.),576.,(149.96,170.96),552.,True),
        ("58",488.75,570.51,(159.,171.),(180.,192.),576.,(161.96,182.96),552.,True),
        ("59",488.75,570.51,(171.,183.),(192.,204.),576.,(173.96,194.96),552.,True),
        ("60",488.75,570.51,(183.,195.),(204.,216.),576.,(185.96,206.96),552.,True),
        ("61",488.75,570.51,(195.,207.),(216.,240.),576.,(197.96,230.96),552.,True),
        ("62",488.75,570.51,(207.,231.),(240.,264.),576.,(221.96,254.96),552.,True),
    ]
    with pdfplumber.open(BytesIO(pdf_bytes)) as document:
        if len(document.pages) <= 39:
            raise ValueError("T2203 NB428MJ page 40 is missing")
        page = document.pages[39]
        words = page.extract_words(x_tolerance=1.5, y_tolerance=3)
        text = " ".join(word["text"] for word in words)
        if not _localized_label_tokens_present(list(labels.values()), text):
            raise ValueError("T2203 NB428MJ tax-payable localized labels do not match")
        horizontal: list[tuple[float,float,float]] = []
        vertical: list[tuple[float,float,float]] = []

        def add_segment(x0: float, top: float, x1: float, bottom: float) -> None:
            if abs(top-bottom) < .1:
                horizontal.append((float(top),min(float(x0),float(x1)),max(float(x0),float(x1))))
            elif abs(x0-x1) < .1:
                vertical.append((float(x0),min(float(top),float(bottom)),max(float(top),float(bottom))))

        for line in page.lines:
            add_segment(line["x0"],line["top"],line["x1"],line["bottom"])
        for rect in page.rects:
            x0,top,x1,bottom=(rect[key] for key in ("x0","top","x1","bottom"))
            add_segment(x0,top,x1,top); add_segment(x1,top,x1,bottom)
            add_segment(x1,bottom,x0,bottom); add_segment(x0,bottom,x0,top)
        for curve in page.curves:
            points=[item[1] for item in curve.get("path",[]) if item[0] in {"m","l"}]
            for (x0,y0),(x1,y1) in zip(points,points[1:]): add_segment(x0,y0,x1,y1)
        found=[]
        for line,left,right,en_y,fr_y,marker_x,marker_ys,divider,exclude in rows:
            top,bottom=fr_y if language=="fr" else en_y
            marker_y=marker_ys[1] if language=="fr" else marker_ys[0]
            x0=left+(12. if exclude else 0.)
            markers=[word for word in words if word["text"]==line
                     and abs(word["x0"]-marker_x)<1 and abs(word["top"]-marker_y)<1]
            covered=max((r for y,l,r in horizontal if abs(y-bottom)<.2
                         and l<=right+.7 and r>=x0-.7),default=0.)
            if len(markers)!=1 or covered<right-.7 or not any(
                abs(x-divider)<.35 and y0-.2<=top and y1+.2>=bottom
                for x,y0,y1 in vertical
            ):
                raise ValueError(f"T2203 NB428MJ line {line} cell geometry is missing")
            found.append({
                "field_id":f"T2203:{edition_id}:nb428mj:line:{line}:0:decimal",
                "identifier_kind":"line","printed_identifier":line,"section_id":"NB428MJ-tax-payable",
                "occurrence":0,"value_type":"decimal","description":labels[line],"page_index":39,
                "bbox":[x0+.5,top+.5,right-.5,bottom-.5],
                "label_bbox":[float(markers[0]["x0"]),float(markers[0]["top"]),
                              float(markers[0]["x1"]),float(markers[0]["bottom"])],
                "coordinate_space":"pymupdf_page_top_left_points",
                "extraction_method":"t2203-nb428mj-tax-payable-page40-v1",
                "status":"geometry_candidate_review_required","decimal_divider_x":divider,
                "evidence":{"form_section":"NB428MJ Part 4 tax payable","printed_line":line,
                    "localized_source_text":labels[line],"cell_x":[x0,right],"cell_y":[top,bottom],
                    "decimal_divider_x":divider,"operator_excluded":exclude,
                    "fixed_constants":{"57":"$500 maximum","59":"$2,000 maximum",
                        "61":"$125,000 maximum"}.get(line)},
            })
        if len(found)!=11: raise ValueError("T2203 NB428MJ tax-payable extraction must yield 11 cells")
        return found


def _extract_t2203_ns428_family_income_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map Nova Scotia's two-column adjusted-family-income worksheet."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NS428MJ family-income extraction requires an official language")
    labels = {
        "en": {
            "heading": "Adjusted family income calculation for the Nova Scotia low-income tax reduction",
            "34": 'Net income from line 23600 of the return (or the amount you would have entered if the instructions on line 23600 said "if negative, show in brackets")',
            "35": "Total of the universal child care benefit (UCCB) repayment (line 21300 of the return) and the registered disability savings plan (RDSP) income repayment (included on line 23200 of the return)",
            "36": "Line 34 plus line 35", "37": "Total of the UCCB income (line 11700 of the return) and the RDSP income (line 12500 of the return)",
            "38": 'Line 36 minus line 37 (if negative, enter "0")',
            "39": "Add the amounts from line 38 of columns 1 and 2, if any. Enter this amount on line 47 below.",
        },
        "fr": {
            "heading": "Calcul du revenu familial rajusté pour la réduction d'impôt de la Nouvelle-Écosse pour les personnes à faible revenu",
            "34": 'Revenu net de la ligne 23600 de la déclaration (ou le montant que vous auriez inscrit si les instructions à la ligne 23600 avaient été « si négatif, indiquez le montant entre parenthèses »)',
            "35": "Total du remboursement de la prestation universelle pour la garde d'enfants (PUGE) (ligne 21300 de la déclaration) et du remboursement d'un régime enregistré d'épargne-invalidité (REEI) (inclus à la ligne 23200 de la déclaration)",
            "36": "Ligne 34 plus ligne 35", "37": "Total du revenu de la PUGE (ligne 11700 de la déclaration) et du REEI (ligne 12500 de la déclaration)",
            "38": 'Ligne 36 moins ligne 37 (si négatif, inscrivez « 0 »)',
            "39": "Additionnez les montants de la ligne 38 des colonnes 1 et 2, s'il y a lieu. Inscrivez ce montant à la ligne 47 ci-dessous.",
        },
    }[language]
    row_geometry = {
        "34": ((231.,255.),(240.,273.),False), "35": ((255.,288.),(273.,306.),True),
        "36": ((288.,300.),(306.,318.),True), "37": ((300.,324.),(318.,342.),True),
        "38": ((324.,336.),(342.,354.),True),
    }
    columns = ((380.75,462.25,444.),(488.75,570.25,552.))
    with pdfplumber.open(BytesIO(pdf_bytes)) as document:
        if len(document.pages)<=30: raise ValueError("T2203 NS428MJ page 31 is missing")
        page=document.pages[30]
        words=page.extract_words(x_tolerance=1.5,y_tolerance=3)
        text=" ".join(word["text"] for word in words)
        if not _localized_label_tokens_present(list(labels.values()),text):
            raise ValueError("T2203 NS428MJ family-income localized labels do not match")
        horizontal=[]; vertical=[]
        def add_segment(x0,top,x1,bottom):
            if abs(top-bottom)<.1: horizontal.append((float(top),min(float(x0),float(x1)),max(float(x0),float(x1))))
            elif abs(x0-x1)<.1: vertical.append((float(x0),min(float(top),float(bottom)),max(float(top),float(bottom))))
        for line in page.lines: add_segment(line["x0"],line["top"],line["x1"],line["bottom"])
        for rect in page.rects:
            x0,top,x1,bottom=(rect[key] for key in ("x0","top","x1","bottom"))
            add_segment(x0,top,x1,top); add_segment(x1,top,x1,bottom)
            add_segment(x1,bottom,x0,bottom); add_segment(x0,bottom,x0,top)
        for curve in page.curves:
            pts=[item[1] for item in curve.get("path",[]) if item[0] in {"m","l"}]
            for (x0,y0),(x1,y1) in zip(pts,pts[1:]): add_segment(x0,y0,x1,y1)
        found=[]
        for line,(en_geometry,fr_geometry,after_operator) in row_geometry.items():
            top,bottom=fr_geometry if language=="fr" else en_geometry
            expected_y={"34":245.96,"35":278.96,"36":290.96,"37":314.96,"38":326.96}[line]
            if language=="fr": expected_y+=18.
            markers=[word for word in words if word["text"]==line and word["x0"]>570
                     and abs(word["top"]-expected_y)<1.]
            if len(markers)!=1: raise ValueError(f"T2203 NS428MJ line {line} marker is not unique")
            for occurrence,(left,right,divider) in enumerate(columns):
                x0=left+(12. if after_operator else 0.); covered=x0
                for a,b in sorted((l,r) for y,l,r in horizontal if abs(y-bottom)<.2 and r>=x0-.7 and l<=right+.7):
                    if a>covered+.8: break
                    covered=max(covered,b)
                if covered<right-.7 or not any(abs(x-divider)<.35 and y0-.2<=top and y1+.2>=bottom for x,y0,y1 in vertical):
                    raise ValueError(f"T2203 NS428MJ line {line} column {occurrence+1} geometry is missing")
                found.append({
                    "field_id":f"T2203:{edition_id}:ns428mj:family-income:line:{line}:{occurrence}:decimal",
                    "identifier_kind":"line","printed_identifier":line,"section_id":"NS428MJ-adjusted-family-income",
                    "occurrence":occurrence,"value_type":"decimal","description":labels[line],
                    "page_index":30,"bbox":[x0+.5,top+.5,right-.5,bottom-.5],
                    "label_bbox":[float(markers[0]["x0"]),float(markers[0]["top"]),float(markers[0]["x1"]),float(markers[0]["bottom"])],
                    "coordinate_space":"pymupdf_page_top_left_points",
                    "extraction_method":"t2203-ns428mj-family-income-page31-v1",
                    "status":"geometry_candidate_review_required","decimal_divider_x":divider,
                    "evidence":{"form_section":"NS428MJ low-income tax reduction","printed_line":line,
                        "column":occurrence+1,"localized_source_text":labels[line],"cell_rule_y":bottom,
                        "cell_x":[x0,right],"decimal_divider_x":divider},
                })
        line="39"; top,bottom=(336.,360.) if language=="en" else (354.,378.)
        expected_y=350.96+(18. if language=="fr" else 0.)
        markers=[word for word in words if word["text"]==line and word["x0"]>570 and abs(word["top"]-expected_y)<1.]
        left,right,divider=columns[1]
        covered=max((r for y,l,r in horizontal if abs(y-bottom)<.2 and l<=right+.7 and r>=left-.7),default=0.)
        if len(markers)!=1 or covered<right-.7 or not any(abs(x-divider)<.35 and y0-.2<=top and y1+.2>=bottom for x,y0,y1 in vertical):
            raise ValueError("T2203 NS428MJ adjusted-family-income line 39 geometry is missing")
        found.append({
            "field_id":f"T2203:{edition_id}:ns428mj:family-income:line:39:0:decimal",
            "identifier_kind":"line","printed_identifier":"39","section_id":"NS428MJ-adjusted-family-income",
            "occurrence":0,"value_type":"decimal","description":labels["39"],"page_index":30,
            "bbox":[left+.5,top+.5,right-.5,bottom-.5],
            "label_bbox":[float(markers[0]["x0"]),float(markers[0]["top"]),float(markers[0]["x1"]),float(markers[0]["bottom"])],
            "coordinate_space":"pymupdf_page_top_left_points","extraction_method":"t2203-ns428mj-family-income-page31-v1",
            "status":"geometry_candidate_review_required","decimal_divider_x":divider,
            "evidence":{"form_section":"NS428MJ adjusted-family-income calculation","printed_line":line,
                "localized_source_text":labels[line],"cell_rule_y":bottom,"cell_x":[left,right],"decimal_divider_x":divider},
        })
        if len(found)!=11: raise ValueError("T2203 NS428MJ family-income worksheet must yield 11 cells")
        return found


def _extract_t2203_ns428_adjustments_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map Nova Scotia lines 29–33 on page 31."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NS428MJ adjustment extraction requires an official language")
    labels = {
        "en": {
            "29": "Amount from line 28 of the previous page",
            "30": "Residents of Nova Scotia only: Provincial foreign tax credit (complete Form T2036)",
            "31": 'Line 29 minus line 30 (if negative, enter "0")',
            "32": "Nova Scotia research and development tax credit recapture",
            "33": "Line 31 plus line 32",
        },
        "fr": {
            "29": "Montant de la ligne 28 de la page précédente",
            "30": "Résidents de la Nouvelle-Écosse seulement : Crédit provincial pour impôt étranger (remplissez le formulaire T2036)",
            "31": 'Ligne 29 moins ligne 30 (si négatif, inscrivez « 0 »)',
            "32": "Récupération du crédit d'impôt de la Nouvelle-Écosse pour la recherche et le développement",
            "33": "Ligne 31 plus ligne 32",
        },
    }[language]
    rows = {"29":(39.,51.,42.),"30":(51.,75.,66.),"31":(75.,87.,78.),
            "32":(87.,99.,90.),"33":(99.,111.,102.)}
    with pdfplumber.open(BytesIO(pdf_bytes)) as document:
        if len(document.pages)<=30: raise ValueError("T2203 NS428MJ page 31 is missing")
        page=document.pages[30]
        words=page.extract_words(x_tolerance=1.5,y_tolerance=3)
        text=" ".join(word["text"] for word in words)
        if not _localized_label_tokens_present(list(labels.values()),text):
            raise ValueError("T2203 NS428MJ adjustment labels do not match")
        horizontal=[]; vertical=[]
        def add_segment(x0,top,x1,bottom):
            if abs(top-bottom)<.1: horizontal.append((float(top),min(float(x0),float(x1)),max(float(x0),float(x1))))
            elif abs(x0-x1)<.1: vertical.append((float(x0),min(float(top),float(bottom)),max(float(top),float(bottom))))
        for line in page.lines: add_segment(line["x0"],line["top"],line["x1"],line["bottom"])
        for rect in page.rects:
            x0,top,x1,bottom=(rect[key] for key in ("x0","top","x1","bottom"))
            add_segment(x0,top,x1,top);add_segment(x1,top,x1,bottom)
            add_segment(x1,bottom,x0,bottom);add_segment(x0,bottom,x0,top)
        for curve in page.curves:
            pts=[item[1] for item in curve.get("path",[]) if item[0] in {"m","l"}]
            for (x0,y0),(x1,y1) in zip(pts,pts[1:]): add_segment(x0,y0,x1,y1)
        found=[]
        for line,(top,bottom,marker_y) in rows.items():
            markers=[word for word in words if word["text"]==line and abs(word["x0"]-576.)<1.
                     and abs(word["top"]-marker_y)<1.]
            if len(markers)!=1: raise ValueError(f"T2203 NS428MJ line {line} marker is not unique")
            left,right,divider=488.75,570.51,552.
            x0=left+(12. if line in {"30","31","32","33"} else 0.)
            covered=x0
            for a,b in sorted((l,r) for y,l,r in horizontal if abs(y-bottom)<.2 and r>=x0-.7 and l<=right+.7):
                if a>covered+.8: break
                covered=max(covered,b)
            if covered<right-.7 or not any(abs(x-divider)<.25 and y0-.2<=top and y1+.2>=bottom for x,y0,y1 in vertical):
                raise ValueError(f"T2203 NS428MJ line {line} amount-cell geometry is missing")
            found.append({
                "field_id":f"T2203:{edition_id}:ns428mj:line:{line}:0:decimal",
                "identifier_kind":"line","printed_identifier":line,"section_id":"NS428MJ",
                "occurrence":0,"value_type":"decimal","description":labels[line],"page_index":30,
                "bbox":[x0+.5,top+.5,right-.5,bottom-.5],
                "label_bbox":[float(markers[0]["x0"]),float(markers[0]["top"]),float(markers[0]["x1"]),float(markers[0]["bottom"])],
                "coordinate_space":"pymupdf_page_top_left_points",
                "extraction_method":"t2203-ns428mj-adjustments-page31-v1",
                "status":"geometry_candidate_review_required","decimal_divider_x":divider,
                "evidence":{"form_section":"NS428MJ Part 4","localized_source_text":labels[line],
                    "printed_line":line,"cell_x":[x0,right],"cell_rule_y":bottom,
                    "decimal_divider_x":divider,"printed_box_number":"52480" if line=="32" else None,
                    "operator_excluded":line in {"30","31","32","33"}},
            })
        if len(found)!=5: raise ValueError("T2203 NS428MJ page-31 adjustments must yield five fields")
        return found


def _extract_t2203_ns428_low_income_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map NS428MJ low-income reduction fields on page 31."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NS428MJ low-income extraction requires an official language")
    labels = {
        "en": {
            "heading":"Nova Scotia low-income tax reduction",
            "40":"Amount from line 33 above","41":"Basic reduction",
            "42":"Reduction for spouse or common-law partner",
            "43":"Reduction for an eligible dependant claimed on line 58160",
            "44":"Add lines 41 to 43.",
            "45":"Reduction for dependent children born in 2007 or later:",
            "45_count":"Number of dependent children (do not include a child claimed on line 43)",
            "46":"Line 44 plus line 45","47":"Adjusted family income: Amount from line 39 above",
            "49":'Line 47 minus line 48 (if negative, enter "0")',
            "51":"Line 49 multiplied by the percentage from line 50",
            "52":'Nova Scotia low-income tax reduction: Line 46 minus line 51 (if negative, enter "0")',
            "53":'Line 40 minus line 52 (if negative, enter "0")',
            "nonresident":"If you were not a resident of Nova Scotia at the end of the year",
        },
        "fr": {
            "heading":"Réduction d'impôt de la Nouvelle-Écosse pour les personnes à faible revenu",
            "40":"Montant de la ligne 33 ci-dessus","41":"Réduction de base",
            "42":"Réduction pour époux ou conjoint de fait",
            "43":"Réduction pour une personne à charge admissible selon la ligne 58160",
            "44":"Additionnez les lignes 41 à 43.",
            "45":"Réduction pour enfants à charge nés en 2007 ou après :",
            "45_count":"Nombre d'enfants à charge (n'incluez pas un enfant demandé à la ligne 43)",
            "46":"Ligne 44 plus ligne 45","47":"Revenu familial rajusté : Montant de la ligne 39 ci-dessus",
            "49":'Ligne 47 moins ligne 48 (si négatif, inscrivez « 0 »)',
            "51":"Ligne 49 multipliée par le pourcentage de la ligne 50",
            "52":'Réduction d\'impôt de la Nouvelle-Écosse pour les personnes à faible revenu : Ligne 46 moins ligne 51 (si négatif, inscrivez « 0 »)',
            "53":'Ligne 40 moins ligne 52 (si négatif, inscrivez « 0 »)',
            "nonresident":"Si vous n'étiez pas résident de la Nouvelle-Écosse à la fin de l'année",
        },
    }[language]
    rows = [
        ("40","decimal",488.75,570.51,(381.,393.),(405.,417.),576.,(383.96,407.96),552.,False),
        ("41","decimal",380.75,462.51,(393.,405.),(417.,429.),468.,(395.96,419.96),444.,False),
        ("42","decimal",380.75,462.51,(405.,417.),(429.,441.),468.,(407.96,431.96),444.,True),
        ("43","decimal",380.75,462.51,(417.,429.),(453.,465.),468.,(419.96,455.96),444.,True),
        ("44","decimal",380.75,462.51,(429.,441.),(465.,477.),468.,(431.96,467.96),444.,True),
        ("45","integer",272.75,303.25,(450.,474.),(486.,510.),468.,(464.96,500.96),None,False),
        ("45","decimal",380.75,462.51,(450.,474.),(486.,510.),468.,(464.96,500.96),444.,True),
        ("46","decimal",380.75,462.51,(474.,486.),(510.,522.),468.,(476.96,512.96),444.,True),
        ("47","decimal",272.75,354.51,(486.,510.),(522.,546.),360.,(500.96,536.96),None,False),
        ("49","decimal",272.75,354.51,(522.,534.),(558.,570.),360.,(524.96,560.96),None,True),
        ("51","decimal",380.75,462.51,(546.,558.),(582.,594.),468.,(548.96,584.96),444.,True),
        ("52","decimal",488.75,570.51,(570.,582.),(606.,618.),576.,(572.96,608.96),552.,True),
        ("53","decimal",488.75,570.51,(582.,594.),(618.,630.),576.,(584.96,620.96),552.,True),
    ]
    with pdfplumber.open(BytesIO(pdf_bytes)) as document:
        if len(document.pages)<=30: raise ValueError("T2203 NS428MJ page 31 is missing")
        page=document.pages[30]
        words=page.extract_words(x_tolerance=1.5,y_tolerance=3)
        text=" ".join(word["text"] for word in words)
        if not _localized_label_tokens_present(list(labels.values()),text):
            raise ValueError("T2203 NS428MJ low-income worksheet labels do not match")
        horizontal=[];vertical=[]
        def add_segment(x0,top,x1,bottom):
            if abs(top-bottom)<.1: horizontal.append((float(top),min(float(x0),float(x1)),max(float(x0),float(x1))))
            elif abs(x0-x1)<.1: vertical.append((float(x0),min(float(top),float(bottom)),max(float(top),float(bottom))))
        for line in page.lines: add_segment(line["x0"],line["top"],line["x1"],line["bottom"])
        for rect in page.rects:
            x0,top,x1,bottom=(rect[key] for key in ("x0","top","x1","bottom"))
            add_segment(x0,top,x1,top);add_segment(x1,top,x1,bottom)
            add_segment(x1,bottom,x0,bottom);add_segment(x0,bottom,x0,top)
        for curve in page.curves:
            points=[item[1] for item in curve.get("path",[]) if item[0] in {"m","l"}]
            for (x0,y0),(x1,y1) in zip(points,points[1:]): add_segment(x0,y0,x1,y1)
        found=[]
        for line,value_type,left,right,en_y,fr_y,marker_x,marker_ys,divider,exclude in rows:
            top,bottom=fr_y if language=="fr" else en_y
            marker_y=marker_ys[1] if language=="fr" else marker_ys[0]
            if line=="40" and language=="fr": marker_x=574.
            if line=="45" and value_type=="integer" and language=="fr": right=300.51
            markers=[word for word in words if word["text"]==line and abs(word["x0"]-marker_x)<1.
                     and abs(word["top"]-marker_y)<1.]
            if len(markers)!=1: raise ValueError(f"T2203 NS428MJ line {line} marker is not unique")
            x0=left+(12. if exclude else 0.)
            covered=max((r for y,l,r in horizontal if abs(y-bottom)<.2 and l<=right+.7 and r>=x0-.7),default=0.)
            if covered<right-.7 or (divider is not None and not any(
                abs(x-divider)<.35 and y0-.2<=top and y1+.2>=bottom for x,y0,y1 in vertical
            )): raise ValueError(f"T2203 NS428MJ line {line} cell geometry is missing")
            field_label=labels["45_count"] if line=="45" and value_type=="integer" else labels[line]
            occurrence=0 if value_type=="integer" else (1 if line=="45" else 0)
            found.append({
                "field_id":f"T2203:{edition_id}:ns428mj:line:{line}:{occurrence}:{value_type}",
                "identifier_kind":"line","printed_identifier":line,
                "section_id":"NS428MJ-low-income-tax-reduction","occurrence":occurrence,
                "value_type":value_type,"description":field_label,"page_index":30,
                "bbox":[x0+.5,top+.5,right-.5,bottom-.5],
                "label_bbox":[float(markers[0]["x0"]),float(markers[0]["top"]),float(markers[0]["x1"]),float(markers[0]["bottom"])],
                "coordinate_space":"pymupdf_page_top_left_points",
                "extraction_method":"t2203-ns428mj-low-income-page31-v1",
                "status":"geometry_candidate_review_required","decimal_divider_x":divider,
                "evidence":{"form_section":"NS428MJ low-income tax reduction","printed_line":line,
                    "localized_source_text":field_label,"cell_x":[x0,right],"cell_y":[top,bottom],
                    "decimal_divider_x":divider,
                    "printed_box_number":{"41":"61950","42":"61970","43":"61990"}.get(line) if value_type=="decimal" else ("60999" if value_type=="integer" else None),
                    "fixed_constants":{"41":"$300","42":"$300","43":"$300","44":"$600","45":"$165","48":"$15,000.00","50":"5%"}.get(line),
                    "operator_excluded":exclude},
            })
        if len(found)!=13: raise ValueError("T2203 NS428MJ low-income worksheet must yield 13 fields")
        return found


def _extract_t2203_ns428_page32_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map NS428MJ Part 4 credit inputs and results on page 32."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NS428MJ page-32 extraction requires an official language")
    labels = {
        "en": {
            "heading":"Nova Scotia political contribution tax credit",
            "54":"Amount from line 53 of the previous page",
            "55_input":"Total political contributions made in 2025",
            "55":"Nova Scotia political contribution tax credit",
            "56":'Line 54 minus line 55 (if negative, enter "0")',
            "57_input":"Enter the amount of qualifying donations that have also been claimed as charitable donations",
            "57":"Food bank tax credit for farmers",
            "58":'Line 56 minus line 57 (if negative, enter "0")',
            "59_input":"Cost of shares from Form NSLSV",
            "59":"Labour-sponsored venture-capital tax credit",
            "60":'Line 58 minus line 59 (if negative, enter "0")',
            "61":"Equity tax credit (complete Form T1285)",
            "62":'Line 60 minus line 61 (if negative, enter "0")',
            "63":"Innovation equity tax credit (complete Form T225)",
            "64":'Line 62 minus line 63 (if negative, enter "0")',
            "65":"Venture capital tax credit (complete Form T224)",
            "66":'Line 64 minus line 65 (if negative, enter "0")',
            "67":"Age tax credit (if born in 1960 or earlier and your taxable income is less than $24,000)",
            "68":'Line 66 minus line 67 (if negative, enter "0")',
            "resident":"Residents of Nova Scotia only",
            "transfer":"Enter this amount on line 3 in Part 5 of your Form T2203",
        },
        "fr": {
            "heading":"Crédit d'impôt de la Nouvelle-Écosse pour contributions politiques",
            "54":"Montant de la ligne 53 de la page précédente",
            "55_input":"Total des contributions politiques versées en 2025",
            "55":"Crédit d'impôt de la Nouvelle-Écosse pour contributions politiques",
            "56":'Ligne 54 moins ligne 55 (si négatif, inscrivez « 0 »)',
            "57_input":"Inscrivez le montant des dons admissibles qui ont aussi été demandés comme dons de bienfaisance",
            "57":"Crédit d'impôt aux agriculteurs pour dons alimentaires",
            "58":'Ligne 56 moins ligne 57 (si négatif, inscrivez « 0 »)',
            "59_input":"Coût des actions acquises selon le formulaire NSLSV",
            "59":"Crédit d'impôt pour capital de risque de travailleurs",
            "60":'Ligne 58 moins ligne 59 (si négatif, inscrivez « 0 »)',
            "61":"Crédit d'impôt pour placement en capital de risque (remplissez le formulaire T1285)",
            "62":'Ligne 60 moins ligne 61 (si négatif, inscrivez « 0 »)',
            "63":"Crédit d'impôt pour capital de risque lié à l'innovation (remplissez le formulaire T225)",
            "64":'Ligne 62 moins ligne 63 (si négatif, inscrivez « 0 »)',
            "65":"Crédit d'impôt pour le capital de risque (remplissez le formulaire T224)",
            "66":'Ligne 64 moins ligne 65 (si négatif, inscrivez « 0 »)',
            "67":"Crédit d'impôt en raison de l'âge (si vous êtes né en 1960 ou avant et que votre revenu imposable est moins de 24 000 $)",
            "68":'Ligne 66 moins ligne 67 (si négatif, inscrivez « 0 »)',
            "resident":"Résidents de la Nouvelle-Écosse seulement",
            "transfer":"Inscrivez ce montant à la ligne 3 de la partie 5 de votre formulaire T2203",
        },
    }[language]
    rows = [
        ("54",0,488.75,570.51,39.,51.,39.,51.,552.,41.96,41.96,False),
        ("55",0,254.75,336.51,63.,75.,63.,75.,318.,65.96,65.96,False),
        ("55",1,488.75,570.51,51.,75.,51.,75.,552.,65.96,65.96,True),
        ("56",0,488.75,570.51,75.,87.,75.,87.,552.,77.96,77.96,True),
        ("57",0,323.75,405.51,120.,132.,120.,132.,387.,122.96,122.96,False),
        ("57",1,488.75,570.51,108.,132.,108.,132.,552.,122.96,122.96,True),
        ("58",0,488.75,570.51,132.,144.,132.,144.,552.,134.96,134.96,True),
        ("59",0,245.75,327.51,156.,168.,156.,168.,309.,158.96,158.96,False),
        ("59",1,488.75,570.51,144.,168.,144.,168.,552.,158.96,158.96,True),
        ("60",0,488.75,570.51,168.,180.,168.,180.,552.,170.96,170.96,True),
        ("61",0,488.75,570.51,180.,192.,180.,192.,552.,182.96,182.96,True),
        ("62",0,488.75,570.51,192.,204.,192.,204.,552.,194.96,194.96,True),
        ("63",0,488.75,570.51,204.,216.,204.,216.,552.,206.96,206.96,True),
        ("64",0,488.75,570.51,216.,228.,216.,228.,552.,218.96,218.96,True),
        ("65",0,488.75,570.51,228.,240.,228.,240.,552.,230.96,230.96,True),
        ("66",0,488.75,570.51,240.,252.,240.,252.,552.,242.96,242.96,True),
        ("67",0,488.75,570.51,252.,276.,261.,285.,552.,266.96,275.96,True),
        ("68",0,488.75,570.51,276.,300.,285.,309.,552.,290.96,299.96,True),
    ]
    required = [labels[key] for key in ("heading","54","55_input","56","57_input","58",
        "59_input","60","61","62","63","64","65","66","67","68","resident","transfer")]
    with pdfplumber.open(BytesIO(pdf_bytes)) as document:
        if len(document.pages)<=31: raise ValueError("T2203 NS428MJ page 32 is missing")
        page=document.pages[31]
        words=page.extract_words(x_tolerance=1.5,y_tolerance=3)
        text=" ".join(word["text"] for word in words)
        if not _localized_label_tokens_present(required,text):
            raise ValueError("T2203 NS428MJ page-32 localized labels do not match")
        horizontal=[];vertical=[]
        def add_segment(x0,top,x1,bottom):
            if abs(top-bottom)<.1: horizontal.append((float(top),min(float(x0),float(x1)),max(float(x0),float(x1))))
            elif abs(x0-x1)<.1: vertical.append((float(x0),min(float(top),float(bottom)),max(float(top),float(bottom))))
        for line in page.lines: add_segment(line["x0"],line["top"],line["x1"],line["bottom"])
        for rect in page.rects:
            x0,top,x1,bottom=(rect[key] for key in ("x0","top","x1","bottom"))
            add_segment(x0,top,x1,top);add_segment(x1,top,x1,bottom)
            add_segment(x1,bottom,x0,bottom);add_segment(x0,bottom,x0,top)
        for curve in page.curves:
            pts=[item[1] for item in curve.get("path",[]) if item[0] in {"m","l"}]
            for (x0,y0),(x1,y1) in zip(pts,pts[1:]): add_segment(x0,y0,x1,y1)
        found=[]
        for line,occ,left,right,en_top,en_bottom,fr_top,fr_bottom,divider,en_marker,fr_marker,operator in rows:
            top,bottom=(fr_top,fr_bottom) if language=="fr" else (en_top,en_bottom)
            marker_y=fr_marker if language=="fr" else en_marker
            if language=="fr" and line in {"55","57","59"} and occ==0:
                left+=3.;right+=3.;divider+=3.
            markers=[word for word in words if word["text"]==line and abs(word["x0"]-576.)<1.
                     and abs(word["top"]-marker_y)<1.]
            if len(markers)!=1: raise ValueError(f"T2203 NS428MJ page-32 line {line} marker is not unique")
            x0=left+(12. if operator else 0.)
            covered=max((r for y,l,r in horizontal if abs(y-bottom)<.2 and l<=right+.7 and r>=x0-.7),default=0.)
            if covered<right-.7 or not any(abs(x-divider)<.35 and y0-.2<=top and y1+.2>=bottom for x,y0,y1 in vertical):
                raise ValueError(f"T2203 NS428MJ page-32 line {line} cell geometry is missing")
            if line in {"55","57","59"} and occ==0:
                cell_top=63. if line=="55" else (120. if line=="57" else 156.)
                cell_bottom=75. if line=="55" else (132. if line=="57" else 168.)
                description={"55":labels["55_input"],"57":labels["57_input"],"59":labels["59_input"]}[line]
                bbox=[left+.5,cell_top+.5,right-.5,cell_bottom-.5]
                box_number={"55":"62100","57":"62150","59":None}[line]
                fixed_constant=None
            else:
                description=labels[line]
                bbox=[x0+.5,top+.5,right-.5,bottom-.5]
                box_number={"55":"62100","57":"62150","59":"62180"}.get(line)
                fixed_constant={"55":"75% and $750 maximum","57":"25%",
                    "59":"20% and $2,000 maximum","67":"$1,000"}.get(line)
            field_id=f"T2203:{edition_id}:ns428mj:line:{line}:{occ}:decimal"
            found.append({
                "field_id":field_id,"identifier_kind":"line","printed_identifier":line,
                "section_id":"NS428MJ","occurrence":occ,"value_type":"decimal",
                "description":description,"page_index":31,"bbox":bbox,
                "label_bbox":[float(markers[0]["x0"]),float(markers[0]["top"]),float(markers[0]["x1"]),float(markers[0]["bottom"])],
                "coordinate_space":"pymupdf_page_top_left_points",
                "extraction_method":"t2203-ns428mj-page32-v1",
                "status":"geometry_candidate_review_required","decimal_divider_x":divider,
                "evidence":{"form_section":"NS428MJ Part 4","printed_line":line,
                    "localized_source_text":description,"cell_x":[left,right],"cell_y":[top,bottom],
                    "decimal_divider_x":divider,"printed_box_number":box_number,
                    "fixed_constants":fixed_constant,"operator_excluded":operator},
            })
        if len(found)!=18: raise ValueError("T2203 NS428MJ page 32 must yield 18 fields")
        return found


def _extract_t2203_nss2mj_page33_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map Nova Scotia spouse-transfer Schedule NS(S2)MJ on page 33."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NS(S2)MJ extraction requires an official language")
    labels = {
        "en": {
            "title":"Schedule NS(S2)MJ",
            "1":"Age amount from line 58080 of spouse's Form NS428",
            "2":"Pension income amount from line 58360 of spouse's Form NS428",
            "3":"Disability amount from line 58440 of spouse's Form NS428",
            "4":"Provincial tuition and education amounts designated from forms T2202, TL11A, or TL11C",
            "5":"Add lines 1 to 4",
            "6_source":"Amount from line 8 of spouse's Form NS428",
            "6":"Spouse's or common-law partner's taxable income",
            "7":"Amount from line 58040 of spouse's Form NS428",
            "8":"Amount from line 20 of spouse's Form NS428",
            "9":"Amount from line 58560 of spouse's Form NS428",
            "10":"Add lines 7 to 9",
            "11":"Spouse's or common-law partner's adjusted taxable income: Line 6 minus line 10",
            "12":"Nova Scotia amounts transferred from your spouse or common-law partner: Line 5 minus line 11",
        },
        "fr": {
            "title":"Annexe NS(S2)MJ",
            "1":"Montant en raison de l'âge de la ligne 58080 du formulaire NS428 de l'époux",
            "2":"Montant pour revenu de pension de la ligne 58360 du formulaire NS428 de l'époux",
            "3":"Montant pour personnes handicapées de la ligne 58440 du formulaire NS428 de l'époux",
            "4":"Montant provincial pour frais de scolarité et études désigné selon les formulaires T2202, TL11A ou TL11C",
            "5":"Additionnez les lignes 1 à 4",
            "6_source":"Montant de la ligne 8 du formulaire NS428 de l'époux",
            "6":"Revenu imposable de l'époux ou conjoint de fait",
            "7":"Montant de la ligne 58040 de son formulaire NS428",
            "8":"Montant de la ligne 20 de son formulaire NS428",
            "9":"Montant de la ligne 58560 de son formulaire NS428",
            "10":"Additionnez les lignes 7 à 9",
            "11":"Revenu imposable rajusté de l'époux ou conjoint de fait : Ligne 6 moins ligne 10",
            "12":"Montants de la Nouvelle-Écosse transférés de votre époux ou conjoint de fait : Ligne 5 moins ligne 11",
        },
    }[language]
    specs = [
        ("1",0,488.75,570.30,213.,237.,213.,237.,552.,576.,228.,False,"1"),
        ("2",0,488.75,570.30,237.,261.,237.,261.,552.,576.,252.,True,"2"),
        ("3",0,488.75,570.30,261.,285.,261.,285.,552.,576.,276.,True,"3"),
        ("4",0,488.75,570.30,306.,330.,306.,330.,552.,576.,321.,True,"4"),
        ("5",0,488.75,570.30,330.,342.,330.,342.,552.,576.,333.,True,"5"),
        ("6",0,230.75,312.25,384.,396.,381.,393.,294.,477.,386.96,False,"6_source"),
        ("6",1,389.75,471.25,384.,396.,381.,393.,453.,477.,386.96,False,"6"),
        ("7",0,290.75,372.25,396.,408.,393.,405.,354.,378.,398.96,False,"7"),
        ("8",0,290.75,372.25,408.,420.,405.,417.,354.,378.,410.96,True,"8"),
        ("9",0,290.75,372.25,420.,432.,417.,429.,354.,378.,422.96,True,"9"),
        ("10",0,290.75,372.25,432.,444.,429.,441.,354.,477.,434.96,True,"10"),
        ("10",1,389.75,471.25,432.,444.,429.,441.,453.,477.,434.96,True,"10"),
        ("11",0,389.75,471.25,444.,468.,441.,465.,453.,576.,458.96,True,"11"),
        ("11",1,488.75,570.25,456.,468.,453.,465.,552.,576.,458.96,True,"11"),
        ("12",0,488.75,570.50,468.,501.,465.,498.,552.,576.,491.96,True,"12"),
    ]
    required = [labels[key] for key in ("title","1","2","3","4","5","6_source","6",
        "7","8","9","10","11","12")]
    required.extend(["30,507" if language=="en" else "30 507",
                     "8.79%" if language=="en" else "8,79 %", "58640"])
    with pdfplumber.open(BytesIO(pdf_bytes)) as document:
        if len(document.pages)<=32: raise ValueError("T2203 NS(S2)MJ page 33 is missing")
        page=document.pages[32]
        words=page.extract_words(x_tolerance=1.5,y_tolerance=3)
        text=" ".join(word["text"] for word in words)
        if not _localized_label_tokens_present(required,text):
            raise ValueError("T2203 NS(S2)MJ page-33 localized content does not match")
        horizontal=[];vertical=[]
        def add_segment(x0,top,x1,bottom):
            if abs(top-bottom)<.1: horizontal.append((float(top),min(float(x0),float(x1)),max(float(x0),float(x1))))
            elif abs(x0-x1)<.1: vertical.append((float(x0),min(float(top),float(bottom)),max(float(top),float(bottom))))
        for line in page.lines: add_segment(line["x0"],line["top"],line["x1"],line["bottom"])
        for rect in page.rects:
            x0,top,x1,bottom=(rect[key] for key in ("x0","top","x1","bottom"))
            add_segment(x0,top,x1,top);add_segment(x1,top,x1,bottom)
            add_segment(x1,bottom,x0,bottom);add_segment(x0,bottom,x0,top)
        for curve in page.curves:
            pts=[item[1] for item in curve.get("path",[]) if item[0] in {"m","l"}]
            for (x0,y0),(x1,y1) in zip(pts,pts[1:]): add_segment(x0,y0,x1,y1)
        candidates=[]
        for line,occ,left,right,en_top,en_bottom,fr_top,fr_bottom,divider,marker_x,en_marker,operator,label_key in specs:
            top,bottom=(fr_top,fr_bottom) if language=="fr" else (en_top,en_bottom)
            marker_y=en_marker-(3. if language=="fr" and line not in {"1","2","3","4","5"} else 0.)
            markers=[word for word in words if word["text"]==line and abs(word["x0"]-marker_x)<1.
                     and abs(word["top"]-marker_y)<1.5]
            if len(markers)!=1: raise ValueError(f"T2203 NS(S2)MJ line {line} marker is not unique")
            if language=="fr" and line=="6" and occ==0: left,right,divider=221.75,303.25,288.
            x0=left+(12. if operator else 0.)
            covered=max((r for y,l,r in horizontal if abs(y-bottom)<.25 and l<=right+.7 and r>=x0-.7),default=0.)
            has_divider=any(abs(x-divider)<.4 and y0-.25<=top and y1+.25>=bottom for x,y0,y1 in vertical)
            if covered<right-.7 or not has_divider:
                raise ValueError(f"T2203 NS(S2)MJ line {line} occurrence {occ} cell geometry is missing")
            description=labels[label_key]
            if line=="10" and occ==1:
                description="Line 10 amount carried to the line-11 calculation" if language=="en" else "Montant de la ligne 10 reporté au calcul de la ligne 11"
            if line=="11" and occ==1:
                description="Line 11 amount carried to the line-12 calculation" if language=="en" else "Montant de la ligne 11 reporté au calcul de la ligne 12"
            field_id=f"T2203:{edition_id}:nss2mj:line:{line}:{occ}:decimal"
            candidates.append({
                "field_id":field_id,"identifier_kind":"line","printed_identifier":line,
                "section_id":"NS(S2)MJ","occurrence":occ,"value_type":"decimal","description":description,
                "page_index":32,"bbox":[x0+.5,top+.5,right-.5,bottom-.5],
                "label_bbox":[float(markers[0]["x0"]),float(markers[0]["top"]),float(markers[0]["x1"]),float(markers[0]["bottom"])],
                "coordinate_space":"pymupdf_page_top_left_points","extraction_method":"t2203-nss2mj-page33-v1",
                "status":"geometry_candidate_review_required","decimal_divider_x":divider,
                "evidence":{"form_section":"Schedule NS(S2)MJ","printed_line":line,"occurrence":occ,
                    "localized_source_text":description,"cell_x":[left,right],"cell_y":[top,bottom],
                    "decimal_divider_x":divider,
                    "source_line_reference":{"1":"58080","2":"58360","3":"58440","7":"58040","8":"20","9":"58560"}.get(line) if occ==0 else None,
                    "fixed_constants":{"2":"$1,173 maximum","6":"$30,507 threshold and 8.79% divisor"}.get(line),
                    "operator_excluded":operator},
            })
        if len(candidates)!=15: raise ValueError("T2203 NS(S2)MJ page 33 must yield 15 fields")
        return candidates


def _f32(value: float) -> float:
    return struct.unpack("f", struct.pack("f", float(value)))[0]


def extract_t2203_part1_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Extract the two allocation columns, requiring all bilingual source cues."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 Part 1 extraction requires an official language")
    with pdfplumber.open(BytesIO(pdf_bytes)) as document:
        if len(document.pages) < 3:
            raise ValueError("T2203 Part 1 page is missing")
        page = document.pages[2]
        text = " ".join((page.extract_text() or "").split())
        if language == "en":
            section = "Part 1 – Allocating income to multiple jurisdictions"
            headings = ("Column 2", "Column 3")
            header_cues = ("Allocation of business income earned in the year", "Excess income")
            jurisdictions = dict(zip((code for _, code in ROWS), (
                "Newfoundland and Labrador", "Prince Edward Island", "Nova Scotia", "New Brunswick",
                "Quebec", "Ontario", "Manitoba", "Saskatchewan", "Alberta", "British Columbia",
                "Yukon", "Northwest Territories", "Nunavut", "Other (Outside Canada)",
            )))
            rules_rx = (r"Column 2\s*:.*?(?=Column 3\s*:)", r"Column 3\s*:.*?(?=Column 4\s*:)")
            part, column, admin = "Part 1", "Column", "Jurisdiction"
        else:
            section = "Partie 1 – Allocation du revenu aux administrations multiples"
            headings = ("Colonne 2", "Colonne 3")
            header_cues = ("Allocation du revenu d'entreprise gagné", "Excédent de revenu")
            jurisdictions = dict(zip((code for _, code in ROWS), (
                "Terre-Neuve-et-Labrador", "Île-du-Prince-Édouard", "Nouvelle-Écosse", "Nouveau-Brunswick",
                "Québec", "Ontario", "Manitoba", "Saskatchewan", "Alberta", "Colombie-Britannique",
                "Yukon", "Territoires du Nord-Ouest", "Nunavut", "Autres (extérieur du Canada)",
            )))
            rules_rx = (r"Colonne 2\s*:.*?(?=Colonne 3\s*:)", r"Colonne 3\s*:.*?(?=Colonne 4\s*:)")
            part, column, admin = "Partie 1", "Colonne", "Administration"
        if section not in text:
            raise ValueError("T2203 Part 1 heading does not match the selected language")

        words = [{**w, "x0": _f32(w["x0"]), "x1": _f32(w["x1"]),
                  "top": _f32(w["top"]), "bottom": _f32(w["bottom"])}
                 for w in page.extract_words(x_tolerance=1.5, y_tolerance=3)]
        row_words: dict[str, tuple[float, float, float, float]] = {}
        for code, _ in ROWS:
            matches = [w for w in words if w["text"] == code and w["x0"] > 350 and w["top"] > 400]
            if len(matches) != 1:
                raise ValueError(f"T2203 Part 1 row code {code} is not unique")
            w = matches[0]
            row_words[code] = tuple(w[key] for key in ("x0", "top", "x1", "bottom"))

        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []
        def segment(a: tuple[float, float], b: tuple[float, float]) -> None:
            x0, y0 = map(_f32, a); x1, y1 = map(_f32, b)
            if abs(y0-y1) < .1: horizontal.append((y0, min(x0,x1), max(x0,x1)))
            elif abs(x0-x1) < .1: vertical.append((x0, min(y0,y1), max(y0,y1)))
        for line in page.lines:
            segment((line["x0"], line["top"]), (line["x1"], line["bottom"]))
        for rect in page.rects:
            x0,y0,x1,y1=(rect[key] for key in ("x0","top","x1","bottom"))
            segment((x0,y0),(x1,y0)); segment((x1,y0),(x1,y1))
            segment((x1,y1),(x0,y1)); segment((x0,y1),(x0,y0))
        for curve in page.curves:
            path = curve.get("path", [])
            pts = [item[1] for item in path if item[0] in {"m", "l"}]
            for a,b in zip(pts, pts[1:]): segment(a,b)
            if pts and any(item[0] == "h" for item in path): segment(pts[-1],pts[0])

        def text_box(box: tuple[float,float,float,float]) -> str:
            x0,y0,x1,y1=box
            selected=[w for w in words if w["x0"]>=x0-.2 and w["x1"]<=x1+.2
                      and w["top"]>=y0-.2 and w["bottom"]<=y1+.2]
            selected.sort(key=lambda w:(w["top"],w["x0"]))
            return " ".join(w["text"] for w in selected)

        candidates=[]; headers={}
        for code, region in ROWS:
            label_box=row_words[code]; cy=(label_box[1]+label_box[3])/2
            ys=sorted({y for y,x0,x1 in horizontal if 100<=x0<=370 and 90<=x1-x0<=120 and abs(y-cy)<=8})
            above=[y for y in ys if y<cy]; below=[y for y in ys if y>cy]
            if not above or not below: raise ValueError(f"T2203 Part 1 row {code} has no vector boundaries")
            top,bottom=max(above),min(below)
            if not 11.5<=bottom-top<=12.5: raise ValueError(f"T2203 Part 1 row {code} has unexpected height")
            cell_lines=[(x0,x1) for y,x0,x1 in horizontal if abs(y-top)<.1 and 90<=x1-x0<=120
                        and any(abs(y2-bottom)<.1 and abs(a-x0)<.1 and abs(b-x1)<.1
                                for y2,a,b in horizontal)]
            cell_lines=sorted(set(c for c in cell_lines if c[0]<361 and c[1]<361))
            groups=[]
            for c in cell_lines:
                if groups and abs(groups[-1][0][0]-c[0])<=.5 and abs(groups[-1][0][1]-c[1])<=.5: groups[-1].append(c)
                else: groups.append([c])
            cell_lines=[(min(c[0] for c in g),max(c[1] for c in g)) for g in groups]
            if len(cell_lines)!=2 or abs(cell_lines[0][1]-cell_lines[1][0])>1:
                raise ValueError(f"T2203 Part 1 row {code} does not have two adjacent amount cells")
            row_box=(24,top,cell_lines[0][0]-.5,bottom); row_label=text_box(row_box)
            if jurisdictions[region].casefold() not in row_label.casefold():
                raise ValueError(f"T2203 Part 1 row label for {code} does not match the expected jurisdiction")
            for col,(left,right) in zip((2,3),cell_lines):
                dividers=sorted({round(x,2) for x,y0,y1 in vertical if left+.5<x<right-.5 and abs(y0-top)<=.5 and abs(y1-bottom)<=.5})
                if len(dividers)!=1: raise ValueError(f"T2203 Part 1 row {code} column {col} has no unique cents divider")
                if col not in headers:
                    hb=(left,top-42,right,top); ht=text_box(hb)
                    if headings[col-2] not in ht or header_cues[col-2].casefold() not in ht.casefold():
                        raise ValueError(f"T2203 Part 1 column {col} heading is not verified")
                    headers[col]=(ht,hb)
                ht,hb=headers[col]; fid=f"T2203:{edition_id}:line_column:{code}.{col}:0:decimal"
                candidates.append({"field_id":fid,"identifier_kind":"line_column","printed_identifier":code,
                    "occurrence":0,"value_type":"decimal","description":f"{part}. {column} {col}: {ht}. {admin}: {row_label}.",
                    "page_index":2,"bbox":[left+.5,top+.5,right-.5,bottom-.5],"label_bbox":list(label_box),
                    "coordinate_space":"pymupdf_page_top_left_points","extraction_method":"t2203-part1-row-grid-v1",
                    "status":"geometry_candidate_review_required","decimal_divider_x":dividers[0],
                    "evidence":{"row_code_bbox":list(label_box),"jurisdiction_label":row_label,
                    "jurisdiction_label_bbox":list(row_box),"column_header":ht,"column_header_bbox":list(hb),
                    "row_top_rule_y":top,"row_bottom_rule_y":bottom,"cell_border_x":[left,right],
                    "decimal_divider_x":dividers[0],"source_page_index":2}})
        if len(candidates)!=28: raise ValueError("T2203 Part 1 extraction did not produce all 28 amount cells")
        rules=[]
        for col,pattern in zip((2,3),rules_rx):
            match=re.search(pattern,text,re.IGNORECASE)
            if not match: raise ValueError(f"T2203 Part 1 column {col} instruction is missing")
            inputs=[c["field_id"] for c in candidates if c["field_id"].split(":")[-3].endswith(f".{col}")]
            rules.append({"rule_id":f"T2203:{edition_id}:part1:column{col}-allocation","rule_kind":"allocation_instruction",
                "rule_text":match.group(0),"logic_status":"written_only","extraction_method":"t2203-part1-instruction-text-v1",
                "source_page_index":2,"input_field_ids":inputs,"output_field_ids":[]})
        return candidates,rules


def extract_t2203_nl428_first_page_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract NL428MJ summary cells using permissive PDFPlumber geometry."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NL428MJ extraction requires an official language")
    with pdfplumber.open(BytesIO(pdf_bytes)) as document:
        if len(document.pages) <= 13:
            raise ValueError("T2203 NL428MJ first page is missing")
        page = document.pages[13]
        words_raw = page.extract_words(x_tolerance=1.5, y_tolerance=3)
        text = " ".join(w["text"] for w in words_raw)
        title = "Part 4 – Newfoundland and Labrador Tax" if language == "en" else "Partie 4 – Impôt de Terre-Neuve-et-Labrador"
        subtitle = "(multiple jurisdictions)" if language == "en" else "(administrations multiples)"
        form_name = "Form NL428MJ" if language == "en" else "Formulaire NL428MJ"
        if title not in text or subtitle not in text or form_name not in text:
            raise ValueError("T2203 NL428MJ page heading does not match the selected language")
        specs = [
            ("1", "Enter your taxable income from line 26000 of your return." if language=="en" else "Inscrivez votre revenu imposable selon la ligne 26000 de votre déclaration.", "decimal",488.8,570.5,552.,-3.,0.),
            ("16", "Newfoundland and Labrador tax on taxable income from line 8 or 15" if language=="en" else "Impôt de Terre-Neuve-et-Labrador sur le revenu imposable selon la ligne 8 ou 15", "decimal",488.8,570.5,552.,-3.,0.),
            ("17", "Newfoundland and Labrador unallocated tax on split income" if language=="en" else "Impôt non-attribué de Terre-Neuve-et-Labrador sur le revenu fractionné", "decimal",488.8,570.5,552.,-3.,0.),
            ("18", "Line 16 plus line 17" if language=="en" else "Ligne 16 plus ligne 17", "decimal",488.8,570.5,552.,-3.,0.),
            ("19", "Newfoundland and Labrador non-refundable tax credits" if language=="en" else "Crédits d'impôt non remboursables de Terre-Neuve-et-Labrador", "decimal",380.8,462.5,444.,-15.,0.),
            ("20", "Newfoundland and Labrador dividend tax credit" if language=="en" else "Crédit d'impôt de Terre-Neuve-et-Labrador pour dividendes", "decimal",380.8,462.5,444.,-15.,0.),
            ("21", "Amount from line 40427 of your return" if language=="en" else "Montant de la ligne 40427 de votre déclaration", "decimal",215.8,297.5,279.,-3.,0.),
            ("21", "Amount from line 40427 of your return" if language=="en" else "Montant de la ligne 40427 de votre déclaration", "decimal",380.8,462.5,444.,-15.,0.),
            ("22", "Add lines 19 to 21." if language=="en" else "Additionnez les lignes 19 à 21.", "decimal",380.8,462.5,444.,-3.,0.),
            ("23", "Line 18 minus line 22" if language=="en" else "Ligne 18 moins ligne 22", "decimal",488.8,570.5,552.,-3.,0.),
            ("24", "Amount from line 14 of Part 7 of Form T691" if language=="en" else "Montant de la ligne 14 de la partie 7 du formulaire T691", "decimal",326.8,405.5,387.,-3.,0.),
            ("24", "Amount from line 14 of Part 7 of Form T691" if language=="en" else "Montant de la ligne 14 de la partie 7 du formulaire T691", "decimal",488.8,570.5,552.,-15.,0.),
            ("25", "Line 23 plus line 24" if language=="en" else "Ligne 23 plus ligne 24", "decimal",488.8,570.5,552.,-3.,0.),
            ("26", "Percentage of income allocated to NL in Part 1" if language=="en" else "Pourcentage du revenu alloué à NL de la partie 1", "percentage",488.8,559.,None,-3.,0.),
            ("27", "Line 25 multiplied by the percentage from line 26" if language=="en" else "Ligne 25 multipliée par le pourcentage de la ligne 26", "decimal",488.8,570.5,552.,-3.,0.),
        ]
        expected = ({"1":102.,"16":489.,"17":501.,"18":513.,"19":537.,"20":561.,"21":585.,"22":597.,"23":609.,"24":633.,"25":645.,"26":657.,"27":669.} if language=="en" else {"1":102.,"16":492.,"17":504.,"18":516.,"19":540.,"20":573.,"21":597.,"22":609.,"23":621.,"24":645.,"25":657.,"26":669.,"27":681.})
        words=[{**w,"x0":_f32(w["x0"]),"x1":_f32(w["x1"]),"top":_f32(w["top"]),"bottom":_f32(w["bottom"])} for w in words_raw]
        horizontal=[];vertical=[]
        def segment(a,b):
            x0,y0=map(_f32,a);x1,y1=map(_f32,b)
            if abs(y0-y1)<.1:horizontal.append((y0,min(x0,x1),max(x0,x1)))
            elif abs(x0-x1)<.1:vertical.append((x0,min(y0,y1),max(y0,y1)))
        for item in page.lines:segment((item["x0"],item["top"]),(item["x1"],item["bottom"]))
        for item in page.rects:
            x0,y0,x1,y1=(item[k] for k in ("x0","top","x1","bottom"))
            for a,b in (((x0,y0),(x1,y0)),((x1,y0),(x1,y1)),((x1,y1),(x0,y1)),((x0,y1),(x0,y0))):segment(a,b)
        for item in page.curves:
            path=item.get("path",[]);pts=[p[1] for p in path if p[0] in {"m","l"}]
            for a,b in zip(pts,pts[1:]):segment(a,b)
            if pts and any(p[0]=="h" for p in path):segment(pts[-1],pts[0])
        candidates=[];occurrences={"1":1}
        for line_id,label,value_type,x0,x1,divider,top_offset,bottom_offset in specs:
            if label.casefold() not in text.casefold():raise ValueError(f"T2203 NL428MJ line {line_id} localized label is missing")
            y=expected[line_id];matches=[w for w in words if w["text"]==line_id and w["x0"]>=460 and abs(w["top"]-y)<=1.]
            if len(matches)!=1:raise ValueError(f"T2203 NL428MJ line {line_id} number is not unique")
            word=matches[0];label_bbox=tuple(word[k] for k in ("x0","top","x1","bottom"))
            if language=="fr" and line_id=="20":top_offset=-24.
            y0=word["top"]+top_offset;y1=word["bottom"]+bottom_offset
            occurrence=occurrences.get(line_id,0);occurrences[line_id]=occurrence+1
            cell_x0,cell_x1,cell_divider=x0,x1,divider
            if language=="fr" and line_id=="21" and occurrence==0:cell_x0,cell_x1,cell_divider=212.8,294.5,276.
            elif language=="fr" and line_id=="24" and occurrence==0:cell_x0,cell_x1,cell_divider=320.8,402.5,384.
            if line_id in {"17","18"}:cell_x0=500.8
            elif line_id in {"20","22"} or (line_id=="21" and occurrence==1):cell_x0=392.8
            elif line_id in {"23","25","26","27"} or (line_id=="24" and occurrence==1):cell_x0=500.8
            segments=sorted((left,right) for yy,left,right in horizontal if abs(yy-y1)<=.2 and right>=cell_x0-.7 and left<=cell_x1+.7)
            covered=cell_x0
            for left,right in segments:
                if left>covered+.8:break
                covered=max(covered,right)
            if covered<cell_x1-.7:raise ValueError(f"T2203 NL428MJ line {line_id} cell boundary is missing")
            if cell_divider is not None and not any(abs(x-cell_divider)<=.2 and top-.2<=y0 and bottom+.2>=y1 for x,top,bottom in vertical):
                raise ValueError(f"T2203 NL428MJ line {line_id} decimal divider is missing")
            field_id=f"T2203:{edition_id}:line:{line_id}:{occurrence}:{value_type}"
            candidates.append({"field_id":field_id,"identifier_kind":"line","printed_identifier":line_id,"occurrence":occurrence,
                "value_type":value_type,"description":f"Form NL428MJ, line {line_id}: {label}.","page_index":13,
                "bbox":[cell_x0+.5,y0+.5,cell_x1-.5,y1-.5],"label_bbox":list(label_bbox),
                "coordinate_space":"pymupdf_page_top_left_points","extraction_method":"t2203-nl428mj-summary-v1",
                "status":"geometry_candidate_review_required","decimal_divider_x":cell_divider,
                "evidence":{"localized_label":label,"line_number_bbox":list(label_bbox),"cell_rule_y":y1,"cell_x":[cell_x0,cell_x1],"decimal_divider_x":cell_divider}})
        if len(candidates)!=15:raise ValueError("T2203 NL428MJ extraction did not produce all 15 fields")
        return candidates


def extract_t2203_nl428_tax_table_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract NL428MJ's 32 progressive-tax amount cells."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NL428MJ extraction requires an official language")
    with pdfplumber.open(BytesIO(pdf_bytes)) as document:
        page=document.pages[13]
        words_raw=page.extract_words(x_tolerance=1.5,y_tolerance=3)
        text=" ".join(w["text"] for w in words_raw)
        title="Part 4 – Newfoundland and Labrador Tax" if language=="en" else "Partie 4 – Impôt de Terre-Neuve-et-Labrador"
        if title not in text or "NL428MJ" not in text:raise ValueError("T2203 NL428MJ tax table heading is missing")
        headers=(
            ("Line 1 is $44,192 or less","Line 1 is more than $44,192 but not more than $88,382","Line 1 is more than $88,382 but not more than $157,792","Line 1 is more than $157,792 but not more than $220,910","Line 1 is more than $220,910 but not more than $282,214","Line 1 is more than $282,214 but not more than $564,429","Line 1 is more than $564,429 but not more than $1,128,858","Line 1 is more than $1,128,858") if language=="en" else
            ("La ligne 1 est de 44 192 $ ou moins","La ligne 1 est plus de 44 192 $ mais pas plus que 88 382 $","La ligne 1 est plus de 88 382 $ mais pas plus que 157 792 $","La ligne 1 est plus de 157 792 $ mais pas plus que 220 910 $","La ligne 1 est plus de 220 910 $ mais pas plus que 282 214 $","La ligne 1 est plus de 282 214 $ mais pas plus que 564 429 $","La ligne 1 est plus de 564 429 $ mais pas plus que 1 128 858 $","La ligne 1 est plus de 1 128 858 $"))
        heading_cues=("Line 1 is more than","but not","more than") if language=="en" else ("La ligne 1 est plus de","mais pas","plus que")
        if not all(cue.casefold() in text.casefold() for cue in heading_cues):
            raise ValueError("T2203 NL428MJ localized bracket-heading cues do not match")
        all_digits="".join(re.findall(r"\d",text))
        for header in headers:
            for amount in re.findall(r"\d[\d, ]*",header):
                digits="".join(re.findall(r"\d",amount))
                if digits and digits not in all_digits:
                    raise ValueError("T2203 NL428MJ printed bracket threshold is missing")
        descriptions={"2":"Amount from line 1" if language=="en" else "Montant de la ligne 1",
            "4":"Line 2 minus line 3 (cannot be negative)" if language=="en" else "Ligne 2 moins ligne 3 (ne peut pas être négatif)",
            "6":"Line 4 multiplied by the percentage from line 5" if language=="en" else "Ligne 4 multipliée par le pourcentage de la ligne 5",
            "8":"Line 6 plus line 7" if language=="en" else "Ligne 6 plus ligne 7",
            "9":"Amount from line 1" if language=="en" else "Montant de la ligne 1",
            "11":"Line 9 minus line 10 (cannot be negative)" if language=="en" else "Ligne 9 moins ligne 10 (ne peut pas être négatif)",
            "13":"Line 11 multiplied by the percentage from line 12" if language=="en" else "Ligne 11 multipliée par le pourcentage de la ligne 12",
            "15":"Line 13 plus line 14" if language=="en" else "Ligne 13 plus ligne 14"}
        columns=((218.75,300.51,282.),(308.75,390.51,372.),(398.75,480.51,462.),(488.75,570.51,552.))
        rows=(("2",168.,180.),("4",198.,210.),("6",228.,240.),("8",258.,282.),("9",348.,360.),("11",378.,390.),("13",408.,420.),("15",438.,462.))
        shift=3. if language=="fr" else 0.
        words=[{**w,"x0":_f32(w["x0"]),"x1":_f32(w["x1"]),"top":_f32(w["top"]),"bottom":_f32(w["bottom"])} for w in words_raw]
        horizontal=[];vertical=[]
        def segment(a,b):
            x0,y0=map(_f32,a);x1,y1=map(_f32,b)
            if abs(y0-y1)<.1:horizontal.append((y0,min(x0,x1),max(x0,x1)))
            elif abs(x0-x1)<.1:vertical.append((x0,min(y0,y1),max(y0,y1)))
        for item in page.lines:segment((item["x0"],item["top"]),(item["x1"],item["bottom"]))
        for item in page.rects:
            x0,y0,x1,y1=(item[k] for k in ("x0","top","x1","bottom"))
            for a,b in (((x0,y0),(x1,y0)),((x1,y0),(x1,y1)),((x1,y1),(x0,y1)),((x0,y1),(x0,y0))):segment(a,b)
        for item in page.curves:
            path=item.get("path",[]);pts=[p[1] for p in path if p[0] in {"m","l"}]
            for a,b in zip(pts,pts[1:]):segment(a,b)
            if pts and any(p[0]=="h" for p in path):segment(pts[-1],pts[0])
        candidates=[]
        for line_id,base_top,base_bottom in rows:
            expected=base_top+(14.96 if line_id in {"8","15"} else 2.96)+shift
            markers=[w for w in words if w["text"]==line_id and w["x0"]>570 and abs(w["top"]-expected)<.7]
            if len(markers)!=1:raise ValueError(f"NL428MJ tax-table line {line_id} marker is not unique")
            marker=markers[0]
            for occurrence,(x0,x1,divider) in enumerate(columns):
                vx0=x0+(12. if line_id not in {"2","9"} else 0.)
                top=base_top+shift;bottom=base_bottom+shift
                segments=sorted((left,right) for y,left,right in horizontal if abs(y-bottom)<.2 and right>=vx0-.7 and left<=x1+.7)
                covered=vx0
                for left,right in segments:
                    if left>covered+.8:break
                    covered=max(covered,right)
                if covered<x1-.7 or not any(abs(x-divider)<.2 and y0-.2<=top and y1+.2>=bottom for x,y0,y1 in vertical):
                    raise ValueError(f"NL428MJ line {line_id} column {occurrence} cell geometry is incomplete")
                header=headers[occurrence+(4 if line_id in {"9","11","13","15"} else 0)]
                field_id=f"T2203:{edition_id}:nl428mj:line:{line_id}:{occurrence}:decimal"
                candidates.append({"field_id":field_id,"identifier_kind":"line","printed_identifier":line_id,"occurrence":occurrence,"value_type":"decimal",
                    "description":f"{descriptions[line_id]}; {header}.","page_index":13,"bbox":[vx0+.5,top+.5,x1-.5,bottom-.5],
                    "label_bbox":[marker["x0"],marker["top"],marker["x1"],marker["bottom"]],"coordinate_space":"pymupdf_page_top_left_points",
                    "extraction_method":"t2203-nl428mj-tax-table-v1","status":"geometry_candidate_review_required","decimal_divider_x":divider,
                    "evidence":{"localized_line_marker":line_id,"cell_rule_y":bottom,"cell_x":[vx0,x1],"decimal_divider_x":divider,
                    "bracket_column":occurrence+1,"bracket_header":header,"localized_row_description":descriptions[line_id]}})
        if len(candidates)!=32:raise ValueError("NL428MJ tax table must yield 32 writable cells")
        return candidates


def extract_t2203_part2_candidates(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Extract the entered amount and percentage cells on T2203 Part 2."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 Part 2 extraction requires an official language")
    with pdfplumber.open(BytesIO(pdf_bytes)) as document:
        if len(document.pages) < 4:
            raise ValueError("T2203 Part 2 page is missing")
        page = document.pages[3]
        extracted_words = page.extract_words(x_tolerance=1.5, y_tolerance=3)
        normalized = " ".join(word["text"] for word in extracted_words)
        marker = ("Part 2 – Federal surtax and refundable Quebec abatement" if language == "en"
                  else "Partie 2 – Surtaxe fédérale et abattement du Québec remboursable")
        if marker not in normalized:
            raise ValueError("T2203 Part 2 heading does not match the selected language")
        layouts = {
            4:(488.75,570.25,552.0,"decimal"), 5:(488.75,570.25,552.0,"decimal"),
            6:(488.75,570.25,552.0,"decimal"), 7:(500.75,570.25,None,"percentage"),
            8:(500.75,570.25,552.0,"decimal"), 10:(500.75,570.5,552.0,"decimal"),
            11:(488.75,570.25,552.0,"decimal"), 12:(500.75,570.25,None,"percentage"),
            13:(500.75,570.25,552.0,"decimal"), 15:(500.75,570.5,552.0,"decimal"),
        }
        lines = {
            4:("Basic federal tax from line 42900 of your return" if language=="en" else "Impôt fédéral de base de la ligne 42900 de votre déclaration"),
            5:("amount from line 22 of your Form T1206" if language=="en" else "montant de la ligne 22 de votre formulaire T1206"),
            6:("Enter whichever is more: amount from line 4 or line 5." if language=="en" else "Inscrivez le montant le plus élevé : ligne 4 ou ligne 5."),
            7:("percentage of income" if language=="en" else "pourcentage du revenu"),
            8:("Line 6 multiplied by the percentage from line 7" if language=="en" else "Ligne 6 multipliée par le pourcentage de la ligne 7"),
            10:("Federal surtax on income allocated" if language=="en" else "Surtaxe fédérale sur le revenu alloué"),
            11:("Enter whichever is more: amount from line 4 or line 5." if language=="en" else "Inscrivez le montant le plus élevé : ligne 4 ou ligne 5."),
            12:("percentage of income" if language=="en" else "pourcentage du revenu"),
            13:("Line 11 multiplied by the percentage from line 12" if language=="en" else "Ligne 11 multipliée par le pourcentage de la ligne 12"),
            15:("Refundable Quebec abatement" if language=="en" else "Abattement du Québec remboursable"),
        }
        words=[{**w,"x0":_f32(w["x0"]),"x1":_f32(w["x1"]),"top":_f32(w["top"]),"bottom":_f32(w["bottom"])}
               for w in extracted_words]
        horizontal=[];vertical=[]
        def segment(a,b):
            x0,y0=map(_f32,a);x1,y1=map(_f32,b)
            if abs(y0-y1)<.1:horizontal.append((y0,min(x0,x1),max(x0,x1)))
            elif abs(x0-x1)<.1:vertical.append((x0,min(y0,y1),max(y0,y1)))
        for item in page.lines:segment((item["x0"],item["top"]),(item["x1"],item["bottom"]))
        for item in page.rects:
            x0,y0,x1,y1=(item[k] for k in ("x0","top","x1","bottom"))
            for a,b in (((x0,y0),(x1,y0)),((x1,y0),(x1,y1)),((x1,y1),(x0,y1)),((x0,y1),(x0,y0))):segment(a,b)
        for curve in page.curves:
            path=curve.get("path",[]);pts=[item[1] for item in path if item[0] in {"m","l"}]
            for a,b in zip(pts,pts[1:]):segment(a,b)
            if pts and any(item[0]=="h" for item in path):segment(pts[-1],pts[0])
        candidates=[]
        for number,(x0,x1,divider,value_type) in layouts.items():
            labels=[w for w in words if w["text"]==str(number) and w["x0"]>570]
            if len(labels)!=1:raise ValueError(f"T2203 Part 2 line {number} is not uniquely identified")
            label=labels[0];label_bbox=tuple(label[k] for k in ("x0","top","x1","bottom"));cy=(label_bbox[1]+label_bbox[3])/2
            if divider is not None:
                found=[(x,y0,y1) for x,y0,y1 in vertical if abs(x-divider)<.6 and y0-.6<=cy<=y1+.6]
                if len(found)!=1:raise ValueError(f"T2203 Part 2 line {number} has no unique cents divider")
                _,top,bottom=found[0]
                if not any(abs(y-bottom)<.6 and left<=x0+.5 and right>=x1-.5 for y,left,right in horizontal):
                    raise ValueError(f"T2203 Part 2 line {number} has no verified lower cell boundary")
            else:
                edges=[y for y,left,right in horizontal if left<=x0+.5 and right>=x1-.5 and abs(y-cy)<=30]
                upper=[y for y in edges if y<=cy];lower=[y for y in edges if y>=cy]
                if not upper or not lower:raise ValueError(f"T2203 Part 2 line {number} percentage cell is not bounded")
                top,bottom=max(upper),min(lower)
                marks=[w for w in words if w["text"]=="%" and w["x0"]>560 and top<=w["top"]<=bottom]
                if len(marks)!=1:raise ValueError(f"T2203 Part 2 line {number} percent symbol is not verified")
            bbox=[x0+.5,top+.5,x1-(11.0 if value_type=="percentage" else .5),bottom-.5]
            source=lines[number]
            if source.casefold() not in normalized.casefold():raise ValueError(f"T2203 Part 2 line {number} source description is missing")
            fid=f"T2203:{edition_id}:line:{number}:0:{value_type}";line_label="line" if language=="en" else "ligne"
            candidates.append({"field_id":fid,"identifier_kind":"line","printed_identifier":str(number),"occurrence":0,
                "value_type":value_type,"description":f"{'Part' if language=='en' else 'Partie'} 2 {line_label} {number}: {source}.",
                "page_index":3,"bbox":bbox,"label_bbox":list(label_bbox),"coordinate_space":"pymupdf_page_top_left_points",
                "extraction_method":"t2203-part2-line-cell-v1","status":"geometry_candidate_review_required",
                "decimal_divider_x":divider,"evidence":{"source_text":source,"source_page_index":3,
                "row_top_rule_y":top,"row_bottom_rule_y":bottom,"cell_border_x":[x0,x1],"decimal_divider_x":divider}})
        if len(candidates)!=10:raise ValueError("T2203 Part 2 extraction did not produce all 10 entered fields")
        by_line={c["printed_identifier"]:c["field_id"] for c in candidates}
        select11=("Enter whichever is more: amount from line 4 or line 5. (If you are subject to minimum tax, enter the amount from line 7 of Part 6 of your Form T691 instead.)" if language=="en" else
            "Inscrivez le montant le plus élevé : ligne 4 ou ligne 5. (Si vous êtes assujetti à l'impôt minimum, inscrivez le montant de la ligne 7 de la partie 6 de votre formulaire T691.)")
        rule_texts={"select-line11":select11,"calculation-line8":lines[8],
            "calculation-line10":("Line 8 multiplied by the percentage from line 9 (1)" if language=="en" else "Ligne 8 multipliée par le pourcentage de la ligne 9 (1)"),
            "calculation-line13":lines[13],
            "calculation-line15":("Line 13 multiplied by the percentage from line 14" if language=="en" else "Ligne 13 multipliée par le pourcentage de la ligne 14")}
        rules=[]
        for suffix,source,inputs,output in (("select-line6",lines[6],["4","5"],"6"),
            ("calculation-line8",rule_texts["calculation-line8"],["6","7"],"8"),
            ("calculation-line10",rule_texts["calculation-line10"],["8"],"10"),
            ("select-line11",rule_texts["select-line11"],["4","5"],"11"),
            ("calculation-line13",rule_texts["calculation-line13"],["11","12"],"13"),
            ("calculation-line15",rule_texts["calculation-line15"],["13"],"15")):
            if source.casefold() not in normalized.casefold():raise ValueError(f"T2203 Part 2 instruction {suffix} is missing")
            rules.append({"rule_id":f"T2203:{edition_id}:part2:{suffix}","rule_kind":"calculation_instruction","rule_text":source,
                "logic_status":"written_only","extraction_method":"t2203-part2-instruction-text-v1","source_page_index":3,
                "input_field_ids":[by_line[n] for n in inputs],"output_field_ids":[by_line[output]]})
        return candidates,rules


def _extract_t2203_nl428_second_page_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract evidenced writable cells on the second NL428MJ page (lines 28–49)."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NL428MJ extraction requires an official language")
    labels = {
        "28": "Amount from line 27 of the previous page" if language == "en" else "Montant de la ligne 27 de la page précédente",
        "29": ("Total of amounts from lines 58315, 58316, 58320, 58330, and 58360 in the NL column in Part 3 of your Form T2203" if language == "en" else "Total des montants selon les lignes 58315, 58316, 58320, 58330 et 58360 de la colonne NL de la partie 3 de votre formulaire T2203"),
        "30": "Newfoundland and Labrador dividend tax credit from line 20 above" if language == "en" else "Crédit d'impôt de Terre-Neuve-et-Labrador pour dividendes selon la ligne 20 ci-dessus",
        "31": "Line 29 plus line 30" if language == "en" else "Ligne 29 plus ligne 30",
        "33": "Percentage from line 26" if language == "en" else "Pourcentage de la ligne 26",
        "34": "Line 32 minus line 33" if language == "en" else "Ligne 32 moins ligne 33",
        "35": "Line 31 multiplied by the percentage from line 34" if language == "en" else "Ligne 31 multipliée par le pourcentage de la ligne 34",
        "36": 'Line 28 minus line 35 (if negative, enter "0")' if language == "en" else 'Ligne 28 moins ligne 35 (si négatif, inscrivez « 0 »)',
        "37": "Provincial foreign tax credit (complete Form T2036)" if language == "en" else "Crédit provincial pour impôt étranger (remplissez le formulaire T2036)",
        "38": 'Line 36 minus line 37 (if negative, enter "0")' if language == "en" else 'Ligne 36 moins ligne 37 (si négatif, inscrivez « 0 »)',
        "40": ("Newfoundland and Labrador political contribution tax credit (use Worksheet NL428MJ)" if language == "en" else "Crédit d'impôt de Terre-Neuve-et-Labrador pour contributions politiques (utilisez la feuille de travail NL428MJ)"),
        "41": 'Line 38 minus line 40 (if negative, enter "0")' if language == "en" else 'Ligne 38 moins ligne 40 (si négatif, inscrivez « 0 »)',
        "42": "Direct equity tax credit (complete Form T1272)" if language == "en" else "Crédit d'impôt pour placements directs en capital de risque (remplissez le formulaire T1272)",
        "43": 'Line 41 minus line 42 (if negative, enter "0")' if language == "en" else 'Ligne 41 moins ligne 42 (si négatif, inscrivez « 0 »)',
        "44": "Resort property investment tax credit (complete Form T1297)" if language == "en" else "Crédit d'impôt pour investissement dans un centre de villégiature (remplissez le formulaire T1297)",
        "45": 'Line 43 minus line 44 (if negative, enter "0")' if language == "en" else 'Ligne 43 moins ligne 44 (si négatif, inscrivez « 0 »)',
        "47": ("Unused Newfoundland and Labrador venture capital tax credit from your most recent notice of assessment or reassessment" if language == "en" else "Crédit d'impôt pour capital de risque de Terre-Neuve-et-Labrador inutilisé selon votre dernier avis de cotisation ou de nouvelle cotisation"),
        "48": "Line 46 plus line 47" if language == "en" else "Ligne 46 plus ligne 47",
        "49": 'Line 45 minus line 48 (if negative, enter "0")' if language == "en" else 'Ligne 45 moins ligne 48 (si négatif, inscrivez « 0 »)',
    }
    with pdfplumber.open(BytesIO(pdf_bytes)) as document:
        if len(document.pages) <= 14:
            raise ValueError("T2203 NL428MJ second page is missing")
        page = document.pages[14]
        text = " ".join((page.extract_text() or "").split())
        protected = "Protected B" if language == "en" else "Protégé B"
        if "NL428MJ" not in text or protected not in text:
            raise ValueError("T2203 NL428MJ continuation page heading is missing")
        if not all(label.casefold() in text.casefold() for label in labels.values()):
            raise ValueError("T2203 NL428MJ continuation row text does not match the selected language")
        # Printed 61750/61820 codes obscure the apparent lines 39/46 value
        # cells. Keep those rows out of the writable set pending review.
        specs = [
            ("28", 0, "decimal", 488.75, 570.51, 552.0, 39.0, 51.0, 576.0, 41.96),
            ("29", 0, "decimal", 215.8, 297.5, 279.0, 96.0, 108.0, 468.0, 98.96),
            ("29", 1, "decimal", 380.8, 462.5, 444.0, 84.0, 108.0, 468.0, 98.96),
            ("30", 0, "decimal", 392.8, 462.5, 444.0, 108.0, 120.0, 468.0, 110.96),
            ("31", 0, "decimal", 392.8, 462.5, 444.0, 120.0, 132.0, 468.0, 122.96),
            ("33", 0, "percentage", 284.7, 344.3, None, 144.0, 156.0, 360.0, 146.96),
            ("34", 0, "percentage", 284.7, 344.3, None, 156.0, 168.0, 468.0, 158.96),
            ("34", 1, "percentage", 392.8, 452.3, None, 156.0, 168.0, 468.0, 158.96),
            ("35", 0, "decimal", 500.8, 570.51, 552.0, 168.0, 180.0, 576.0, 170.96),
            ("36", 0, "decimal", 500.8, 570.51, 552.0, 180.0, 192.0, 576.0, 182.96),
            ("37", 0, "decimal", 500.8, 570.51, 552.0, 192.0, 204.0, 576.0, 194.96),
            ("38", 0, "decimal", 500.8, 570.51, 552.0, 204.0, 216.0, 576.0, 206.96),
            ("40", 0, "decimal", 500.8, 570.51, 552.0, 231.0, 243.0, 576.0, 233.96),
            ("41", 0, "decimal", 500.8, 570.51, 552.0, 243.0, 255.0, 576.0, 245.96),
            ("42", 0, "decimal", 500.8, 570.51, 552.0, 264.0, 276.0, 576.0, 266.96),
            ("43", 0, "decimal", 500.8, 570.51, 552.0, 276.0, 288.0, 576.0, 278.96),
            ("44", 0, "decimal", 500.8, 570.51, 552.0, 297.0, 309.0, 576.0, 299.96),
            ("45", 0, "decimal", 500.8, 570.51, 552.0, 309.0, 321.0, 576.0, 311.96),
            ("47", 0, "decimal", 392.8, 462.5, 444.0, 342.0, 366.0, 468.0, 356.96),
            ("48", 0, "decimal", 500.8, 570.51, 552.0, 366.0, 378.0, 576.0, 368.96),
            ("49", 0, "decimal", 500.8, 570.51, 552.0, 378.0, 390.0, 576.0, 380.96),
        ]
        default_shift = 12.0 if language == "fr" else 0.0
        shift_by_line = ({"28": 0.0, "29": 0.0, "36": 24.0, "37": 24.0, "38": 24.0, "40": 36.0,
                          "41": 36.0, "42": 36.0, "43": 36.0, "44": 36.0,
                          "45": 36.0, "47": 36.0, "48": 36.0, "49": 36.0}
                         if language == "fr" else {})
        words = page.extract_words(x_tolerance=1.5, y_tolerance=3)
        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []
        for edge in page.edges:
            x0, x1 = float(edge["x0"]), float(edge["x1"])
            y0, y1 = float(edge["top"]), float(edge["bottom"])
            if abs(y0-y1) < 0.1:
                horizontal.append((y0, *sorted((x0, x1))))
            elif abs(x0-x1) < 0.1:
                vertical.append((x0, *sorted((y0, y1))))
        candidates = []
        for line_id, occurrence, value_type, x0, x1, divider, base_top, base_bottom, marker_x, marker_y in specs:
            shift = shift_by_line.get(line_id, default_shift)
            top, bottom, marker_y = base_top+shift, base_bottom+shift, marker_y+shift
            markers = [w for w in words if w["text"] == line_id and abs(w["x0"]-marker_x) < 0.8
                       and abs(w["top"]-marker_y) < 0.8]
            if len(markers) != 1:
                raise ValueError(f"T2203 NL428MJ continuation line {line_id} marker is not unique")
            marker = markers[0]
            segments = sorted((left, right) for y, left, right in horizontal
                              if abs(y-bottom) < 0.2 and right >= x0-0.7 and left <= x1+0.7)
            covered = x0
            for left, right in segments:
                if left > covered+0.8:
                    break
                covered = max(covered, right)
            if covered < x1-0.7:
                raise ValueError(f"T2203 NL428MJ continuation line {line_id} cell boundary is missing")
            if divider is not None and not any(
                abs(x-divider) < 0.2 and y0-0.2 <= top and y1+0.2 >= bottom
                for x, y0, y1 in vertical
            ):
                raise ValueError(f"T2203 NL428MJ continuation line {line_id} decimal divider is missing")
            field_id = f"T2203:{edition_id}:nl428mj-page15:line:{line_id}:{occurrence}:{value_type}"
            candidates.append({
                "field_id": field_id, "identifier_kind": "line", "printed_identifier": line_id,
                "occurrence": occurrence, "value_type": value_type,
                "description": f"NL428MJ line {line_id}: {labels[line_id]}.",
                "page_index": 14, "bbox": [x0+0.5, top+0.5, x1-0.5, bottom-0.5],
                "label_bbox": [float(marker["x0"]), float(marker["top"]), float(marker["x1"]), float(marker["bottom"])],
                "coordinate_space": "pymupdf_page_top_left_points",
                "extraction_method": "t2203-nl428mj-page15-v1",
                "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
                "evidence": {"localized_line_marker": line_id, "localized_row_description": labels[line_id],
                             "cell_rule_y": bottom, "cell_x": [x0, x1],
                             "decimal_divider_x": divider},
            })
        if len(candidates) != 21:
            raise ValueError("T2203 NL428MJ continuation page must yield 21 reviewed cells")
        return candidates



def _extract_t2203_nl428_third_page_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract the reviewed low-income-reduction cells on NL428MJ page 16."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NL428MJ extraction requires an official language")
    labels = {
        "50": "Unused low-income tax reduction from your spouse or common-law partner" if language == "en" else "Réduction d'impôt pour les personnes à faible revenu inutilisée de votre époux ou conjoint de fait",
        "51": 'Line 49 minus line 50 (if negative, enter "0")' if language == "en" else 'Ligne 49 moins ligne 50 (si négatif, inscrivez « 0 »)',
        "52": "Net income from line 23600 of the return" if language == "en" else "Revenu net de la ligne 23600 de votre déclaration",
        "53": "Total of the universal child care benefit (UCCB) repayment" if language == "en" else "Total du remboursement de la prestation universelle pour la garde d'enfants",
        "54": "Line 52 plus line 53" if language == "en" else "Ligne 52 plus ligne 53",
        "55": "Total of the UCCB income (line 11700 of the return)" if language == "en" else "Total du revenu de la PUGE (ligne 11700 de la déclaration)",
        "56": 'Line 54 minus line 55 (if negative, enter "0")' if language == "en" else 'Ligne 54 moins ligne 55 (si négatif, inscrivez « 0 »)',
        "57": "Adjusted family income" if language == "en" else "Revenu familial rajusté",
        "58": "Amount from line 51 above" if language == "en" else "Montant de la ligne 51 ci-dessus",
        "59": "Basic reduction" if language == "en" else "Réduction de base",
        "60": "Reduction for spouse or common-law partner" if language == "en" else "Réduction pour époux ou conjoint de fait",
        "61": "Reduction for an eligible dependant claimed on line 58160" if language == "en" else "Réduction pour une personne à charge admissible",
        "62": "Add lines 59 to 61." if language == "en" else "Additionnez les lignes 59 à 61.",
        "63": "Amount from line 57 above" if language == "en" else "Montant de la ligne 57 ci-dessus.",
        "64": "If you claimed an amount on line 60 or line 61" if language == "en" else "Si vous avez demandé un montant à la ligne 60 ou",
        "65": 'Line 63 minus line 64 (if negative, enter "0")' if language == "en" else 'Ligne 63 moins ligne 64 (si négatif, inscrivez « 0 »)',
        "67": "Line 65 multiplied by the percentage from line 66" if language == "en" else "Ligne 65 multipliée par le pourcentage de la ligne 66",
        "68": 'Line 62 minus line 67 (if negative, enter "0")' if language == "en" else 'Ligne 62 moins ligne 67 (si négatif, inscrivez « 0 »)',
        "69": 'Line 58 minus line 68 (if negative, enter "0")' if language == "en" else 'Ligne 58 moins ligne 68 (si négatif, inscrivez « 0 »)',
        "70": "Amount from line 68 above" if language == "en" else "Montant de la ligne 68 ci-dessus",
        "71": "Amount from line 49 of the previous page" if language == "en" else "Montant de la ligne 49 à la page précédente",
        "72": "Line 70 minus line 71 (if negative, enter \"0\")" if language == "en" else 'Ligne 70 moins ligne 71 (si négatif, inscrivez « 0 »)',
    }
    with pdfplumber.open(BytesIO(pdf_bytes)) as document:
        if len(document.pages) <= 15:
            raise ValueError("T2203 NL428MJ low-income page is missing")
        page = document.pages[15]
        text = " ".join((page.extract_text() or "").split())
        protected = "Protected B" if language == "en" else "Protégé B"
        heading = "Newfoundland and Labrador low-income tax reduction" if language == "en" else "Réduction de l'impôt pour les personnes à faible revenu"
        if protected not in text or heading not in text:
            raise ValueError("T2203 NL428MJ low-income page heading is missing")
        # PDFPlumber may interleave adjacent columns. Check all localized label
        # words without relying on their page-wide order; exact marker positions
        # and vector-cell geometry below bind the candidates to the intended rows.
        if not _localized_label_tokens_present(list(labels.values()), text):
            raise ValueError("T2203 NL428MJ low-income page localized words do not match")
        # line, occurrence, x0, x1, divider, top, bottom, right-edge marker x
        specs = []
        for line, top, bottom, x0, x1, divider, marker_x, occurrences in [
            ("50", 135, 147, 500.75, 570.51, 552.0, 576.0, 1),
            ("51", 147, 159, 500.75, 570.51, 552.0, 576.0, 1),
            ("52", 243, 255, 380.75, 462.51, 444.0, 573.0, 2),
            ("53", 276, 288, 392.75, 462.51, 444.0, 573.0, 2),
            ("54", 288, 300, 392.75, 462.51, 444.0, 573.0, 2),
            ("55", 312, 324, 392.75, 462.51, 444.0, 573.0, 2),
            ("56", 324, 336, 392.75, 462.51, 444.0, 573.0, 2),
            ("57", 348, 360, 488.75, 570.51, 552.0, 573.0, 1),
            ("58", 381, 393, 500.75, 570.51, 552.0, 576.0, 1),
            ("59", 393, 405, 392.75, 462.51, 444.0, 468.0, 1),
            ("60", 405, 417, 392.75, 462.51, 444.0, 468.0, 1),
            ("61", 417, 429, 392.75, 462.51, 444.0, 468.0, 1),
            ("62", 429, 441, 392.75, 462.51, 444.0, 468.0, 1),
            ("63", 462, 474, 272.75, 354.51, 336.0, 360.0, 1),
            ("64", 486, 498, 284.75, 354.51, 336.0, 360.0, 1),
            ("65", 498, 510, 284.75, 354.51, 336.0, 360.0, 1),
            ("67", 522, 534, 392.75, 462.51, 444.0, 468.0, 1),
            ("68", 546, 558, 500.75, 570.51, 552.0, 576.0, 1),
            ("69", 558, 582, 500.75, 570.51, 552.0, 576.0, 1),
            ("70", 612, 624, 488.75, 570.51, 552.0, 574.0, 1),
            ("71", 624, 636, 500.75, 570.51, 552.0, 574.0, 1),
            ("72", 636, 648, 500.75, 570.51, 552.0, 574.0, 1),
        ]:
            for occurrence in range(occurrences):
                column_shift = 108.0 if occurrences == 2 and occurrence == 1 else 0.0
                specs.append((line, occurrence, x0+column_shift, x1+column_shift,
                              divider+column_shift, top, bottom, marker_x))
        french_offsets = {"52": 9, "53": 9, "54": 9, "55": 9, "56": 9, "57": 9,
                          "58": 12, "59": 12, "60": 12, "61": 24, "62": 24,
                          "63": 24, "64": 24, "65": 24, "67": 24, "68": 24,
                          "69": 24, "70": 30, "71": 30, "72": 30}
        words = page.extract_words(x_tolerance=1.5, y_tolerance=3)
        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []
        for edge in page.edges:
            x0, x1 = float(edge["x0"]), float(edge["x1"])
            y0, y1 = float(edge["top"]), float(edge["bottom"])
            if abs(y0-y1) < 0.1:
                horizontal.append((y0, *sorted((x0, x1))))
            elif abs(x0-x1) < 0.1:
                vertical.append((x0, *sorted((y0, y1))))
        candidates = []
        for line, occurrence, x0, x1, divider, base_top, base_bottom, marker_x in specs:
            shift = french_offsets.get(line, 0) if language == "fr" else 0
            top, bottom = base_top + shift, base_bottom + shift
            markers = [w for w in words if w["text"] == line and abs(w["x0"]-marker_x) < 0.8
                       and abs(w["top"]-(bottom-9)) < 0.8]
            if len(markers) != 1:
                raise ValueError(f"T2203 NL428MJ low-income line {line} marker is not unique")
            marker = markers[0]
            segments = sorted((left, right) for y, left, right in horizontal
                              if abs(y-bottom) < 0.2 and right >= x0-0.7 and left <= x1+0.7)
            covered = x0
            for left, right in segments:
                if left > covered+0.8:
                    break
                covered = max(covered, right)
            if covered < x1-0.7:
                raise ValueError(f"T2203 NL428MJ low-income line {line} cell boundary is missing")
            if not any(abs(x-divider) < 0.2 and y0-0.2 <= top and y1+0.2 >= bottom
                       for x, y0, y1 in vertical):
                raise ValueError(f"T2203 NL428MJ low-income line {line} cents divider is missing")
            field_id = f"T2203:{edition_id}:nl428mj-page16:line:{line}:{occurrence}:decimal"
            candidates.append({
                "field_id": field_id, "identifier_kind": "line", "printed_identifier": line,
                "occurrence": occurrence, "value_type": "decimal",
                "description": f"NL428MJ line {line}: {labels[line]}.", "page_index": 15,
                "bbox": [x0+0.5, top+0.5, x1-0.5, bottom-0.5],
                "label_bbox": [float(marker["x0"]), float(marker["top"]), float(marker["x1"]), float(marker["bottom"])],
                "coordinate_space": "pymupdf_page_top_left_points",
                "extraction_method": "t2203-nl428mj-page16-v1",
                "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
                "evidence": {"localized_line_marker": line, "localized_row_description": labels[line],
                             "cell_rule_y": bottom, "cell_x": [x0, x1],
                             "decimal_divider_x": divider},
            })
        if len(candidates) != 27:
            raise ValueError("T2203 NL428MJ low-income page must yield 27 reviewed cells")
        return candidates


def _extract_t2203_nls2mj_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract the 12 reviewed amount cells on Schedule NL(S2)MJ."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NL(S2)MJ extraction requires an official language")
    labels = {
        "1": "Age amount" if language == "en" else "Montant en raison de l'âge",
        "2": "Pension income amount" if language == "en" else "Montant pour revenu de pension",
        "3": "Disability amount" if language == "en" else "Montant pour personnes handicapées",
        "4": "Tuition and education amounts" if language == "en" else "Frais de scolarité et montant relatif aux études",
        "5": "Add lines 1 to 4." if language == "en" else "Additionnez les lignes 1 à 4.",
        "6": "Spouse's or common-law partner's taxable income" if language == "en" else "Revenu imposable de votre époux ou conjoint de fait",
        "7": "Amount from line 58040 of their Form NL428" if language == "en" else "Montant de la ligne 58040 de son formulaire NL428",
        "8": "Amount from line 35 of their Form NL428" if language == "en" else "Montant de la ligne 35 de son formulaire NL428",
        "9": "Amount from line 58560 of their Form NL428" if language == "en" else "Montant de la ligne 58560 de son formulaire NL428",
        "10": "Add lines 7 to 9." if language == "en" else "Additionnez les lignes 7 à 9.",
        "11": "Spouse's or common-law partner's adjusted taxable income" if language == "en" else "Revenu imposable rajusté de votre époux ou conjoint de fait",
        "12": "Newfoundland and Labrador amounts transferred" if language == "en" else "Montants de Terre-Neuve-et-Labrador transférés",
    }
    with pdfplumber.open(BytesIO(pdf_bytes)) as document:
        if len(document.pages) <= 16:
            raise ValueError("T2203 Schedule NL(S2)MJ page is missing")
        page = document.pages[16]
        text = " ".join((page.extract_text() or "").split())
        if ("Schedule NL(S2)MJ" if language == "en" else "Annexe NL(S2)MJ") not in text:
            raise ValueError("T2203 Schedule NL(S2)MJ heading is missing")
        protected = "Protected B" if language == "en" else "Protégé B"
        if protected not in text:
            raise ValueError("T2203 Schedule NL(S2)MJ localized heading does not match")
        # Column reading order can vary, so check localized wording as an
        # unordered token set; marker coordinates and cell geometry below bind rows.
        if not _localized_label_tokens_present(list(labels.values()), text):
            raise ValueError("T2203 Schedule NL(S2)MJ localized words do not match")
        specs = [
            ("1", 228, 240, 500.75, 570.51, 552.0, 576.0),
            ("2", 252, 264, 500.75, 570.51, 552.0, 576.0),
            ("3", 276, 288, 500.75, 570.51, 552.0, 576.0),
            ("4", 321, 333, 500.75, 570.51, 552.0, 576.0),
            ("5", 333, 345, 500.75, 570.51, 552.0, 576.0),
            ("6", 396, 408, 389.75, 471.26, 453.0, 477.0),
            ("7", 408, 420, 290.75, 372.26, 354.0, 378.0),
            ("8", 420, 432, 302.75, 372.26, 354.0, 378.0),
            ("9", 432, 444, 302.75, 372.26, 354.0, 378.0),
            ("10", 444, 456, 401.75, 471.26, 453.0, 477.0),
            ("11", 468, 480, 500.75, 570.51, 552.0, 576.0),
            ("12", 489, 513, 500.75, 570.51, 552.0, 576.0),
        ]
        horizontal, vertical = [], []
        for edge in page.edges:
            x0, x1 = float(edge["x0"]), float(edge["x1"])
            y0, y1 = float(edge["top"]), float(edge["bottom"])
            if abs(y0-y1) < 0.1:
                horizontal.append((y0, *sorted((x0, x1))))
            elif abs(x0-x1) < 0.1:
                vertical.append((x0, *sorted((y0, y1))))
        words, candidates = page.extract_words(x_tolerance=1.5, y_tolerance=3), []
        for line, base_top, base_bottom, x0, x1, divider, marker_x in specs:
            shift = -6.0 if language == "fr" else 0.0
            top, bottom = base_top+shift, base_bottom+shift
            if line == "12" and language == "fr":
                top, bottom = 475.0, 507.0
            markers = [w for w in words if w["text"] == line and abs(w["x0"]-marker_x) < 0.8
                       and abs(w["top"]-(bottom-9)) < 0.8]
            if len(markers) != 1:
                raise ValueError(f"T2203 Schedule NL(S2)MJ line {line} marker is not unique")
            covered = x0
            for left, right in sorted((left, right) for y, left, right in horizontal
                                      if abs(y-bottom) < 0.2 and right >= x0-0.7 and left <= x1+0.7):
                if left > covered+0.8:
                    break
                covered = max(covered, right)
            if covered < x1-0.7 or not any(
                abs(x-divider) < 0.2 and y0-0.2 <= top and y1+1.2 >= bottom
                for x, y0, y1 in vertical
            ):
                raise ValueError(f"T2203 Schedule NL(S2)MJ line {line} cell geometry is missing")
            candidates.append({
                "field_id": f"T2203:{edition_id}:nls2mj:line:{line}:0:decimal",
                "identifier_kind": "line", "printed_identifier": line, "occurrence": 0,
                "value_type": "decimal", "description": f"Schedule NL(S2)MJ, line {line}: {labels[line]}.",
                "page_index": 16, "bbox": [x0+0.5, top+0.5, x1-0.5, bottom-0.5],
                "label_bbox": [float(markers[0]["x0"]), float(markers[0]["top"]), float(markers[0]["x1"]), float(markers[0]["bottom"])],
                "coordinate_space": "pymupdf_page_top_left_points",
                "extraction_method": "t2203-nls2mj-page17-v1",
                "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
                "evidence": {"localized_line_marker": line, "localized_row_description": labels[line],
                             "cell_rule_y": bottom, "cell_x": [x0, x1], "decimal_divider_x": divider},
            })
        if len(candidates) != 12:
            raise ValueError("T2203 Schedule NL(S2)MJ must yield 12 reviewed cells")
        return candidates


def _extract_t2203_nls11mj_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract the writable inputs and amounts on Schedule NL(S11)MJ."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NL(S11)MJ extraction requires an official language")
    heading = "Schedule NL(S11)MJ" if language == "en" else "Annexe NL(S11)MJ"
    if language == "en":
        labels = {"1":"Unused tuition and education amounts","2":"federal Schedule 11",
          "3":"Number of months from line 32010","4":"Number of months from line 32020",
          "5":"Total 2025 tuition and education amounts","6":"Total available tuition and education amounts",
          "7":"As the student, enter the amount from line 26000","8":"Subtotal (S11)MJ",
          "9":"Line 7 minus line 8","10":"Unused tuition and education amounts claimed for 2025",
          "11":"Line 9 minus line 10","12":"2025 tuition and education amounts",
          "13":"Newfoundland and Labrador tuition and education amounts claimed by the student",
          "14":"Amount from line 5 above","15":"Amount from line 12 above",
          "16":"Unused provincial tuition and education amounts available to transfer",
          "17":"Newfoundland and Labrador tuition and education amounts transferred"}
    else:
        labels = {"1":"Montants inutilisés des frais de scolarité","2":"annexe 11 fédérale",
          "3":"Nombre de mois selon la ligne 32010","4":"Nombre de mois selon la ligne 32020",
          "5":"Total des frais de scolarité et du montant relatif aux études pour 2025",
          "6":"Total disponible des frais de scolarité et du montant relatif aux études",
          "7":"En tant qu'étudiant, inscrivez le montant de la ligne 26000","8":"total partiel (S11)MJ",
          "9":"Ligne 7 moins ligne 8","10":"Montants inutilisés des frais de scolarité",
          "11":"Ligne 9 moins ligne 10","12":"Frais de scolarité et montant relatif aux études de 2025",
          "13":"Frais de scolarité et montant relatif aux études de Terre-Neuve-et-Labrador demandés par l'étudiant",
          "14":"Montant de la ligne 5 ci-dessus","15":"Montant de la ligne 12 ci-dessus",
          "16":"Frais de scolarité et montant relatif aux études provinciaux inutilisés disponibles à transférer",
          "17":"Frais de scolarité et montant relatif aux études de Terre-Neuve-et-Labrador transférés"}
    with pdfplumber.open(BytesIO(pdf_bytes)) as document:
        if len(document.pages) <= 17:
            raise ValueError("T2203 Schedule NL(S11)MJ page is missing")
        page=document.pages[17]; text=" ".join((page.extract_text() or "").split())
        protected="Protected B" if language=="en" else "Protégé B"
        if heading not in text or protected not in text:
            raise ValueError("T2203 Schedule NL(S11)MJ localized heading does not match")
        # Column reading order can vary, so check localized wording as an
        # unordered token set; marker coordinates and cell geometry below bind rows.
        if not _localized_label_tokens_present(list(labels.values()), text):
            raise ValueError("T2203 Schedule NL(S11)MJ localized words do not match")
        specs=[
          ("1",0,"decimal",500.75,570.51,552.,234,246,576.),
          ("2",0,"decimal",401.75,471.26,453.,246,258,477.),
          ("3",0,"integer",284.75,312.26,None,306,318,477.),
          ("3",1,"decimal",401.75,471.26,453.,306,318,477.),
          ("4",0,"integer",284.75,312.26,None,318,330,477.),
          ("4",1,"decimal",401.75,471.26,453.,318,330,477.),
          ("5",0,"decimal",500.75,570.51,552.,330,342,576.),
          ("6",0,"decimal",500.75,570.51,552.,342,354,576.),
          ("7",0,"decimal",401.75,471.26,453.,393,405,477.),
          ("8",0,"decimal",401.75,471.26,453.,405,417,477.),
          ("9",0,"decimal",401.75,471.26,453.,417,429,477.),
          ("10",0,"decimal",500.75,570.51,552.,441,453,576.),
          ("11",0,"decimal",401.75,471.26,453.,453,465,477.),
          ("12",0,"decimal",500.75,570.51,552.,477,489,576.),
          ("13",0,"decimal",500.75,570.51,552.,489,513,576.),
          ("14",0,"decimal",500.75,570.51,552.,558,570,576.),
          ("15",0,"decimal",500.75,570.51,552.,570,582,576.),
          ("16",0,"decimal",500.75,570.51,552.,582,606,576.),
          ("17",0,"decimal",500.75,570.51,552.,612,642,576.)]
        fr_offsets={"3":12,"4":12,"5":24,"6":24,"7":33,"8":45,"9":45,"10":45,"11":45,"12":45,"13":45,"14":48,"15":48,"16":48,"17":57}
        hs,vs=[],[]
        for edge in page.edges:
            x0,x1=float(edge["x0"]),float(edge["x1"])
            y0,y1=float(edge["top"]),float(edge["bottom"])
            if abs(y0-y1)<.1: hs.append((y0,*sorted((x0,x1))))
            elif abs(x0-x1)<.1: vs.append((x0,*sorted((y0,y1))))
        words=page.extract_words(x_tolerance=1.5,y_tolerance=3); out=[]
        for line,occ,typ,x0,x1,div,base_top,base_bot,mx in specs:
            shift=fr_offsets.get(line,0) if language=="fr" else 0
            top,bot=base_top+shift,base_bot+shift
            if line=="17" and language=="fr": top,bot=657.,699.
            marks=[w for w in words if w["text"]==line and abs(w["x0"]-mx)<.8 and abs(w["top"]-(bot-9))<.8]
            if len(marks)!=1: raise ValueError(f"T2203 Schedule NL(S11)MJ line {line} marker is not unique")
            covered=x0
            for left,right in sorted((l,r) for y,l,r in hs if abs(y-bot)<.2 and r>=x0-.7 and l<=x1+.7):
                if left>covered+.8: break
                covered=max(covered,right)
            if covered<x1-.7: raise ValueError(f"T2203 Schedule NL(S11)MJ line {line} lower cell rule is missing")
            if div is not None and not any(abs(x-div)<.2 and y0-.2<=top and y1+1.2>=bot for x,y0,y1 in vs):
                raise ValueError(f"T2203 Schedule NL(S11)MJ line {line} cents divider is missing")
            desc=labels[line]; fixed_factor=None
            if line in {"3","4"} and occ==1:
                fixed_factor=("$60" if language=="en" else "60 $") if line=="3" else ("$200" if language=="en" else "200 $")
                desc="Calculated amount from the month count." if language=="en" else "Montant calculé selon le nombre de mois."
            out.append({"field_id":f"T2203:{edition_id}:nls11mj:line:{line}:{occ}:{typ}",
              "identifier_kind":"line","printed_identifier":line,"occurrence":occ,"value_type":typ,
              "description":f"Schedule NL(S11)MJ, line {line}: {desc}.","page_index":17,
              "bbox":[x0+.5,top+.5,x1-.5,bot-.5],"label_bbox":[float(marks[0]["x0"]),float(marks[0]["top"]),float(marks[0]["x1"]),float(marks[0]["bottom"])],
              "coordinate_space":"pymupdf_page_top_left_points","extraction_method":"t2203-nls11mj-page18-v1",
              "status":"geometry_candidate_review_required","decimal_divider_x":div,
              "evidence":{"localized_line_marker":line,"localized_row_description":labels[line],
                "cell_rule_y":bot,"cell_x":[x0,x1],"decimal_divider_x":div,
                "printed_fixed_factor":fixed_factor}})
        if len(out)!=19: raise ValueError("T2203 Schedule NL(S11)MJ must yield 19 reviewed cells")
        return out


def _extract_t2203_nl428_worksheet_page19_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str, *, jurisdiction: str = "NL",
) -> list[dict[str, Any]]:
    """Extract bounded age/dependant worksheet cells for NL, PE, or NU428MJ."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NL428MJ worksheet extraction requires an official language")
    if jurisdiction not in {"NL", "PE", "NU"}:
        raise ValueError("T2203 worksheet extraction supports NL, PE, and NU jurisdictions")
    sections = ([("58080", "Age amount"), ("58120", "Spouse or common-law partner amount"),
                 ("58160", "Amount for an eligible dependant"),
                 ("58200", "Amount for infirm dependants age 18 or older")]
                if language == "en" else
                [("58080", "Montant en raison de l'âge"),
                 ("58120", "Montant pour époux ou conjoint de fait"),
                 ("58160", "Montant pour une personne à charge admissible"),
                 ("58200", "Montant pour personnes à charge âgées de 18 ans ou plus ayant une déficience")])
    with pdfplumber.open(BytesIO(pdf_bytes)) as doc:
        page_index = {"NL": 18, "PE": 26, "NU": 103}[jurisdiction]
        if len(doc.pages) <= page_index:
            raise ValueError(f"T2203 {jurisdiction}428MJ worksheet page is missing")
        page = doc.pages[page_index]
        text = " ".join((page.extract_text() or "").split())
        heading_name = f"{jurisdiction}428MJ"
        heading = f"Worksheet {heading_name}" if language == "en" else f"Feuille de travail {heading_name}"
        if heading not in text or "2025" not in text or not _localized_label_tokens_present([title for _, title in sections], text):
            raise ValueError("T2203 NL428MJ worksheet localized page text does not match")
        # Each tuple is (section, worksheet step, occurrence, type, x0, x1, divider, top, bottom, marker x).
        specs = []
        def add(section, step, occ, typ, x0, x1, div, top, bottom, marker):
            specs.append((section, str(step), occ, typ, x0, x1, div, top, bottom, marker))
        # Age amount, worksheet lines 1–7.
        age_rows = ([(2,389.8,471.3,453.,198.,210.,477.),
                     (4,401.8,471.3,453.,222.,234.,477.),
                     (6,500.8,570.5,552.,246.,258.,576.),
                     (7,500.8,570.5,552.,258.,282.,576.)] if jurisdiction == "NU" else
                    [(2,389.8,471.3,453.,201.,213.,477.),
                     (4,401.8,471.3,453.,225.,237.,477.),
                     (6,500.8,570.5,552.,249.,261.,576.),
                     (7,500.8,570.5,552.,273.,285.,576.)])
        for step, x0, x1, div, top, bot, marker in age_rows:
            add("58080",step,0,"decimal",x0,x1,div,top,bot,marker)
        # Spouse and eligible-dependant calculations, three amount cells each.
        section_ys = {
            "NL": (("58120", ((2,348.),(3,372.))), ("58160", ((2,435.),(3,459.)))),
            "PE": (("58120", ((2,348.),(3,372.))), ("58160", ((2,435.),(3,459.)))),
            "NU": (("58120", ((2,339.),(3,363.))), ("58160", ((2,420.),(3,444.)))),
        }
        for section, ys in section_ys[jurisdiction]:
            if jurisdiction == "PE":
                ys = tuple((step, bot-(3. if section == "58120" else 6.)) for step, bot in ys)
            for step, bot in ys:
                x0,x1,div,marker=(500.8,570.5,552.,576.)
                add(section,step,0,"decimal",x0,x1,div,bot-12,bot,marker)
        # Infirm-dependant table: 3 dependants × 4 steps, then total step 6.
        table_rows = ((552.,576.,600.,624.) if jurisdiction == "NL" else
                      (549.,573.,597.,621.) if jurisdiction == "PE" else
                      (534.,558.,582.,606.))
        for col,(x0,x1,div,marker) in enumerate(((302.8,372.3,354.,576.),
                                                  (401.8,471.3,453.,576.),
                                                  (500.8,570.5,552.,576.)),1):
            for step,bot in enumerate(table_rows,2):
                add("58200",step,col-1,"decimal",x0,x1,div,bot-12,bot,marker)
        total_top, total_bottom = ((621.,645.) if jurisdiction == "PE" else
                                   (609.,633.) if jurisdiction == "NU" else (627.,651.))
        add("58200",6,0,"decimal",500.8,570.5,552.,total_top,total_bottom,576.)
        words=page.extract_words(x_tolerance=1.5,y_tolerance=3); hlines=[]; vlines=[]
        for edge in page.edges:
            x0,x1=float(edge["x0"]),float(edge["x1"])
            y0,y1=float(edge["top"]),float(edge["bottom"])
            if abs(y0-y1)<.1: hlines.append((y0,*sorted((x0,x1))))
            elif abs(x0-x1)<.1: vlines.append((x0,*sorted((y0,y1))))
        out=[]
        for section,step,occ,typ,x0,x1,divider,top,bottom,marker_x in specs:
            # French worksheet cells use a measured language-specific vertical offset.
            shift = 0.
            if language == "fr":
                if jurisdiction == "NL" and section == "58200": shift = 15.
                elif jurisdiction == "PE" and section == "58200": shift = 9.
                elif jurisdiction == "NU" and section in {"58080", "58120", "58160"}: shift = 3.
                elif jurisdiction == "NU" and section in {"58200", "58200-total"}: shift = 15.
            top+=shift; bottom+=shift
            if section=="58080" and step in {"2","4"}:
                marker_x=(480.5 if language=="fr" else 477.) if jurisdiction == "NL" else 477.
            else:
                marker_x=(579.5 if language=="fr" else 576.) if jurisdiction == "NL" else 576.
            markers=[w for w in words if w["text"]==step and abs(w["x0"]-marker_x)<.8
                     and abs(w["top"]-(bottom-9))<5.]
            if len(markers)!=1:
                raise ValueError(f"T2203 worksheet {section} step {step} marker is not unique")
            covered=x0
            for left,right in sorted((l,r) for y,l,r in hlines if abs(y-bottom)<.2 and r>=x0-.7 and l<=x1+.7):
                if left>covered+.8: break
                covered=max(covered,right)
            if covered<x1-.7 or (divider is not None and not any(
                abs(x-divider)<.2 and y0-.2<=top and y1+1.2>=bottom for x,y0,y1 in vlines
            )):
                raise ValueError(f"T2203 worksheet {section} step {step} cell geometry is missing")
            title=dict(sections)[section]
            out.append({"field_id":f"T2203:{edition_id}:{jurisdiction.lower()}428mj-worksheet:{section}:step:{step}:{occ}:{typ}",
                "identifier_kind":"worksheet_step","printed_identifier":step,"section_id":section,
                "occurrence":occ,"value_type":typ,
                "description":(f"{heading_name} worksheet, line {section}, step {step}, occurrence {occ+1}: {title}."
                    if language == "en" else
                    f"Feuille de travail {heading_name}, ligne {section}, étape {step}, occurrence {occ+1} : {title}."),
                "page_index":page_index,"bbox":[x0+.5,top+.5,x1-.5,bottom-.5],
                "label_bbox":[float(markers[0]["x0"]),float(markers[0]["top"]),float(markers[0]["x1"]),float(markers[0]["bottom"])],
                "coordinate_space":"pymupdf_page_top_left_points",
                "extraction_method":"t2203-nl428mj-worksheet-page19-v1",
                "status":"geometry_candidate_review_required","decimal_divider_x":divider,
                "evidence":{"section_line":section,"worksheet_step":step,"occurrence":occ,
                    "localized_section_title":title,"cell_rule_y":bottom,"cell_x":[x0,x1],
                    "decimal_divider_x":divider}})
        if len(out)!=21: raise ValueError(f"T2203 {jurisdiction}428MJ worksheet must yield 21 reviewed cells")
        return out




def _extract_t2203_on428mj_worksheet_page52_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract writable ON428MJ worksheet amounts from PDF page 52."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 ON428MJ worksheet extraction requires an official language")
    en = language == "en"
    section_titles = ({
        "58080": "Age amount", "58120": "Spouse or common-law partner amount",
        "58160": "Amount for an eligible dependant", "58185": "Ontario caregiver amount",
    } if en else {
        "58080": "Montant en raison de l'âge", "58120": "Montant pour époux ou conjoint de fait",
        "58160": "Montant pour une personne à charge admissible",
        "58185": "Montant pour aidants naturels de l'Ontario",
    })
    with pdfplumber.open(BytesIO(pdf_bytes)) as doc:
        if len(doc.pages) <= 51:
            raise ValueError("T2203 ON428MJ worksheet page 52 is missing")
        page = doc.pages[51]
        source = " ".join((page.extract_text() or "").split())
        heading = "Worksheet ON428MJ" if en else "Feuille de travail ON428MJ"
        if heading not in source or not _localized_label_tokens_present(list(section_titles.values()), source):
            raise ValueError("T2203 ON428MJ worksheet localized page text does not match")
        # section, printed step, occurrence, bbox x0/x1/divider, top/bottom, marker x
        specs: list[tuple[str, str, int, float, float, float, float, float, float]] = []
        for step, x0, top, bottom, marker_x in (
            ("2", 389.8, 207., 219., 477.),
            ("4", 401.8, 231., 243., 477.),
        ):
            shift = -6. if not en else 0.
            specs.append(("58080", step, 0, x0, 471.3, 453., top + shift, bottom + shift, marker_x))
        specs.append(("58080", "6", 0, 500.8, 570.3, 552., 255. if en else 249.,
                      267. if en else 261., 576.))
        specs.append(("58080", "7", 0, 500.8, 570.3, 552., 267. if en else 261.,
                      291. if en else 285., 576.))
        for section, top, bottom in (("58120", 336., 348.), ("58120", 348., 372.),
                                     ("58160", 417., 429.), ("58160", 429., 453.)):
            if section == "58120": step = "2" if top == 336. else "3"
            else: step = "2" if top == 417. else "3"
            shift = -6. if not en else 0.
            specs.append((section, step, 0, 500.8, 570.3, 552., top + shift, bottom + shift, 576.))
        caregiver_rows = (("2", 531., 543.), ("3", 543., 567.),
                          ("4", 567., 591.), ("5", 591., 615.))
        caregiver_columns = ((302.8, 372.3, 354.), (401.8, 471.3, 453.), (500.8, 570.3, 552.))
        for step, top, bottom in caregiver_rows:
            if not en:
                if step == "2": top, bottom = 522., 546.
                else: top, bottom = top + 3., bottom + 3.
            for occurrence, (x0, x1, divider) in enumerate(caregiver_columns):
                specs.append(("58185", step, occurrence, x0, x1, divider, top, bottom, 576.))
        specs.append(("58185", "6", 0, 500.8, 570.3, 552., 618. if en else 621.,
                      642. if en else 645., 576.))

        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []
        for edge in page.edges:
            x0,x1=float(edge["x0"]),float(edge["x1"])
            y0,y1=float(edge["top"]),float(edge["bottom"])
            if abs(y0-y1)<.1: horizontal.append((y0,*sorted((x0,x1))))
            elif abs(x0-x1)<.1: vertical.append((x0,*sorted((y0,y1))))
        words = page.extract_words(x_tolerance=1.5,y_tolerance=3)
        result = []
        for section, step, occurrence, x0, x1, divider, top, bottom, marker_x in specs:
            markers = [word for word in words if word["text"] == step
                       and abs(word["x0"] - marker_x) < .8 and abs(word["top"] - (bottom - 9.)) < 1.2]
            if len(markers) != 1:
                raise ValueError(f"T2203 ON428MJ worksheet line {section} step {step} marker is not unique")
            # CRA leaves the lower rule open on the final caregiver transfer
            # cell. Its shared row rule sits 3pt above the amount region.
            open_transfer_cell = section == "58185" and step == "6"
            edge_y = top - 3. if open_transfer_cell else bottom
            covered = x0
            for left, right in sorted((left, right) for y, left, right in horizontal
                                      if abs(y - edge_y) < (3.2 if open_transfer_cell else .2)
                                      and right >= x0 - .7 and left <= x1 + .7):
                if left > covered + .8:
                    break
                covered = max(covered, right)
            if covered < x1 - .7 or not any(
                abs(x - divider) < .2
                and y0 - (3.2 if open_transfer_cell else .2) <= top
                and y1 + 1.2 >= bottom
                for x, y0, y1 in vertical
            ):
                raise ValueError(f"T2203 ON428MJ worksheet line {section} step {step} cell geometry is missing")
            result.append({
                "field_id": f"T2203:{edition_id}:on428mj-worksheet:{section}:step:{step}:{occurrence}:decimal",
                "identifier_kind": "worksheet_step", "printed_identifier": step,
                "section_id": section, "occurrence": occurrence, "value_type": "decimal",
                "description": (
                    f"ON428MJ worksheet, line {section}, step {step}, occurrence {occurrence + 1}: {section_titles[section]}."
                    if en else
                    f"Feuille de travail ON428MJ, ligne {section}, étape {step}, occurrence {occurrence + 1} : {section_titles[section]}."
                ),
                "page_index": 51, "bbox": [x0 + .5, top + .5, x1 - .5, bottom - .5],
                "label_bbox": [float(markers[0]["x0"]),float(markers[0]["top"]),float(markers[0]["x1"]),float(markers[0]["bottom"])],
                "coordinate_space": "pymupdf_page_top_left_points",
                "extraction_method": "t2203-on428mj-worksheet-page52-v1",
                "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
                "evidence": {"section_line": section, "worksheet_step": step,
                    "occurrence": occurrence, "localized_section_title": section_titles[section],
                    "cell_rule_y": edge_y, "cell_x": [x0, x1], "decimal_divider_x": divider,
                    **({"open_cell_boundary": "lower"} if open_transfer_cell else {}),
                    "operator_gutter_excluded": x0 in {401.8, 500.8, 302.8}},
            })
        if len(result) != 21:
            raise ValueError("T2203 ON428MJ worksheet page 52 must yield 21 writable cells")
        return result


def _extract_t2203_pe428_tax_table_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map the writable cells in PE428MJ's five-bracket tax calculation table."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 PE428MJ extraction requires an official language")
    title = ("Part 4 – Prince Edward Island Tax (multiple jurisdictions)" if language == "en"
             else "Partie 4 – Impôt de l'Île-du-Prince-Édouard (administrations multiples)")
    branches = (
        ["Line 1 is $33,328 or less",
         "Line 1 is more than $33,328 but not more than $64,656",
         "Line 1 is more than $64,656 but not more than $105,000",
         "Line 1 is more than $105,000 but not more than $140,000",
         "Line 1 is more than $140,000"] if language == "en" else
        ["La ligne 1 est de 33 328 $ ou moins",
         "La ligne 1 est plus de 33 328 $ mais pas plus que 64 656 $",
         "La ligne 1 est plus de 64 656 $ mais pas plus que 105 000 $",
         "La ligne 1 est plus de 105 000 $ mais pas plus que 140 000 $",
         "La ligne 1 est plus de 140 000 $"]
    )
    thresholds = (["0.00", "33,328.00", "64,656.00", "105,000.00", "140,000.00"]
                  if language == "en" else
                  ["0,00", "33 328,00", "64 656,00", "105 000,00", "140 000,00"])
    rates = (["9.5%", "13.47%", "16.6%", "17.62%", "19%"] if language == "en" else
             ["9,5 %", "13,47 %", "16,6 %", "17,62 %", "19 %"])
    base_taxes = (["0.00", "3,166.16", "7,386.04", "14,083.15", "20,250.15"]
                  if language == "en" else
                  ["0,00", "3 166,16", "7 386,04", "14 083,15", "20 250,15"])
    with pdfplumber.open(BytesIO(pdf_bytes)) as doc:
        if len(doc.pages) <= 21:
            raise ValueError("T2203 PE428MJ page 22 is missing")
        page = doc.pages[21]
        text = " ".join((page.extract_text() or "").split())
        if not _localized_label_tokens_present([title, *branches], text):
            raise ValueError("T2203 PE428MJ tax table localized labels do not match")
        horizontal, vertical, words = [], [], page.extract_words(x_tolerance=1.5, y_tolerance=3)
        for edge in page.edges:
            x0,x1=float(edge["x0"]),float(edge["x1"])
            y0,y1=float(edge["top"]),float(edge["bottom"])
            if abs(y0-y1)<.1: horizontal.append((y0,*sorted((x0,x1))))
            elif abs(x0-x1)<.1: vertical.append((x0,*sorted((y0,y1))))
        lefts = [140.75, 227.75, 314.75, 401.75, 488.75]
        rights = [222.51, 309.51, 396.51, 483.51, 570.51]
        dividers = [204., 291., 378., 465., 552.]
        row_specs = {
            "2": (168., 180., 171., False),
            "4": (192., 204., 195., True),
            "6": (216., 228., 219., True),
            "8": (240., 261., 252., True),
        }
        out = []
        for step, (base_top, base_bottom, base_marker_y, after_operator) in row_specs.items():
            for col, (x_left, x_right, divider) in enumerate(zip(lefts, rights, dividers)):
                y_shift = 6. if language == "fr" else 0.
                top = base_top + y_shift
                bottom = base_bottom + y_shift + (3. if language == "fr" and step == "8" else 0.)
                marker_y = base_marker_y + y_shift + (3. if language == "fr" and step == "8" else 0.)
                x0 = x_left + (12. if after_operator else 0.)
                marker_x = 576.
                markers = [w for w in words if w["text"] == step and abs(w["x0"] - marker_x) < 1.
                           and abs(w["top"] - marker_y) < 1.]
                if len(markers) != 1:
                    raise ValueError(f"T2203 PE428MJ step {step} marker is not unique")
                covered = x0
                for left, right in sorted((l, r) for y, l, r in horizontal
                                          if abs(y - bottom) < .2 and r >= x0 - .7 and l <= x_right + .7):
                    if left > covered + .8:
                        break
                    covered = max(covered, right)
                if (covered < x_right - .7 or not any(abs(x - divider) < .2
                        and y0 - .2 <= top and y1 + 1.2 >= bottom
                        for x, y0, y1 in vertical)):
                    raise ValueError(f"T2203 PE428MJ step {step} column {col + 1} geometry is missing")
                descriptions = {
                    "2": ("Amount from line 1" if language == "en" else "Montant de la ligne 1"),
                    "4": ("Line 2 minus line 3" if language == "en" else "Ligne 2 moins ligne 3"),
                    "6": ("Line 4 multiplied by the percentage from line 5" if language == "en"
                          else "Ligne 4 multipliée par le pourcentage de la ligne 5"),
                    "8": ("Line 6 plus line 7" if language == "en" else "Ligne 6 plus ligne 7"),
                }
                out.append({
                    "field_id": f"T2203:{edition_id}:pe428mj:table:line:{step}:column:{col + 1}:decimal",
                    "identifier_kind": "worksheet_step", "printed_identifier": step,
                    "section_id": f"PE428MJ-tax-table-bracket-{col + 1}", "occurrence": col,
                    "value_type": "decimal",
                    "description": f"PE428MJ taxable-income tax table, bracket {col + 1}, step {step}: {descriptions[step]}.",
                    "page_index": 21, "bbox": [x0 + .5, top + .5, x_right - .5, bottom - .5],
                    "label_bbox": [float(markers[0]["x0"]),float(markers[0]["top"]),float(markers[0]["x1"]),float(markers[0]["bottom"])],
                    "coordinate_space": "pymupdf_page_top_left_points",
                    "extraction_method": "t2203-pe428mj-tax-table-page22-v1",
                    "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
                    "evidence": {"form_section": "PE428MJ Part 4", "worksheet_step": step,
                                 "bracket_occurrence": col, "localized_branch_heading": branches[col],
                                 "fixed_threshold": thresholds[col], "fixed_rate": rates[col],
                                 "fixed_base_tax": base_taxes[col], "cell_rule_y": bottom,
                                 "cell_x": [x0, x_right], "decimal_divider_x": divider},
                })
        line1_marker_x = 576.
        line1_marker = [w for w in words if w["text"] == "1" and abs(w["x0"] - line1_marker_x) < 1.
                        and abs(w["top"] - 102.) < 1.]
        if len(line1_marker) != 1 or not any(abs(y - 111.) < .2 and l <= 488.8 and r >= 570.
                                             for y, l, r in horizontal) \
                or not any(abs(x - 552.) < .2 and y0 <= 99.2 and y1 >= 110.8
                           for x, y0, y1 in vertical):
            raise ValueError("T2203 PE428MJ taxable-income line 1 geometry is missing")
        out.append({
            "field_id": f"T2203:{edition_id}:pe428mj:line:1:0:decimal",
            "identifier_kind": "line", "printed_identifier": "1", "section_id": "PE428MJ",
            "occurrence": 0, "value_type": "decimal",
            "description": ("PE428MJ line 1: Enter your taxable income from line 26000 of your return."
                           if language == "en" else
                           "PE428MJ ligne 1 : Inscrivez votre revenu imposable selon la ligne 26000 de votre déclaration."),
            "page_index": 21, "bbox": [489.3, 99.5, 570., 110.5],
            "label_bbox": [float(line1_marker[0]["x0"]),float(line1_marker[0]["top"]),float(line1_marker[0]["x1"]),float(line1_marker[0]["bottom"])],
            "coordinate_space": "pymupdf_page_top_left_points",
            "extraction_method": "t2203-pe428mj-tax-table-page22-v1",
            "status": "geometry_candidate_review_required", "decimal_divider_x": 552.,
            "evidence": {"form_section": "PE428MJ Part 4", "printed_line": "1",
                         "localized_source_text": ("Enter your taxable income from line 26000 of your return."
                                                    if language == "en" else
                                                    "Inscrivez votre revenu imposable selon la ligne 26000 de votre déclaration."),
                         "cell_rule_y": 111., "cell_x": [488.8, 570.5],
                         "decimal_divider_x": 552.},
        })
        # PE428MJ line 13 receives the result of the page-29 dividend worksheet.
        line13_y = 375. if language == "fr" else 354.
        line13_top, line13_bottom = ((360., 384.) if language == "fr" else (339., 363.))
        line13_marker = [w for w in words if w["text"] == "13" and 468. <= w["x0"] <= 480.
                         and abs(w["top"] - line13_y) < 1.]
        covered = 392.8
        for left, right in sorted((l, r) for y, l, r in horizontal
                                  if abs(y - line13_bottom) < .2 and r >= 392.1 and l <= 463.2):
            if left > covered + .8:
                break
            covered = max(covered, right)
        if len(line13_marker) != 1 or covered < 462.0 \
                or not any(abs(x - 444.) < .2 and y0 <= line13_top + .2 and y1 >= line13_bottom - .2
                           for x, y0, y1 in vertical):
            raise ValueError("T2203 PE428MJ dividend-credit line 13 geometry is missing")
        out.append({
            "field_id": f"T2203:{edition_id}:pe428mj:line:13:0:decimal",
            "identifier_kind": "line", "printed_identifier": "13", "section_id": "PE428MJ",
            "occurrence": 0, "value_type": "decimal",
            "description": ("PE428MJ line 13: Prince Edward Island dividend tax credit from Worksheet PE428MJ."
                            if language == "en" else
                            "PE428MJ ligne 13 : Crédit d'impôt de l'Île-du-Prince-Édouard pour dividendes selon la feuille de travail PE428MJ."),
            "page_index": 21, "bbox": [393.3, line13_top + .5, 462.0, line13_bottom - .5],
            "label_bbox": [float(line13_marker[0]["x0"]),float(line13_marker[0]["top"]),float(line13_marker[0]["x1"]),float(line13_marker[0]["bottom"])],
            "coordinate_space": "pymupdf_page_top_left_points",
            "extraction_method": "t2203-pe428mj-tax-table-page22-v1",
            "status": "geometry_candidate_review_required", "decimal_divider_x": 444.,
            "evidence": {"form_section": "PE428MJ Part 4", "printed_line": "13",
                         "localized_source_text": ("Prince Edward Island dividend tax credit (use Worksheet PE428MJ)"
                                                    if language == "en" else
                                                    "Crédit d'impôt de l'Île-du-Prince-Édouard pour dividendes (utilisez la feuille de travail PE428MJ)"),
                         "cell_rule_y": line13_bottom, "cell_x": [392.8, 462.5],
                         "decimal_divider_x": 444.},
        })
        if len(out) != 22:
            raise ValueError("T2203 PE428MJ Part 4 must yield 22 writable cells")
        return out


def _extract_t2203_ns428_tax_table_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map NS428MJ's taxable-income input and five bracket calculation columns."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NS428MJ extraction requires an official language")
    title = ("Part 4 – Nova Scotia Tax" if language == "en"
             else "Partie 4 – Impôt de la Nouvelle-Écosse")
    branches = (
        ["Line 1 is $30,507 or less",
         "Line 1 is more than $30,507 but not more than $61,015",
         "Line 1 is more than $61,015 but not more than $95,883",
         "Line 1 is more than $95,883 but not more than $154,650",
         "Line 1 is more than $154,650"] if language == "en" else
        ["La ligne 1 est de 30 507 $ ou moins",
         "La ligne 1 est plus de 30 507 $ mais pas plus que 61 015 $",
         "La ligne 1 est plus de 61 015 $ mais pas plus que 95 883 $",
         "La ligne 1 est plus de 95 883 $ mais pas plus que 154 650 $",
         "La ligne 1 est plus de 154 650 $"]
    )
    thresholds = (["0.00", "30,507.00", "61,015.00", "95,883.00", "154,650.00"]
                  if language == "en" else
                  ["0,00", "30 507,00", "61 015,00", "95 883,00", "154 650,00"])
    rates = (["8.79%", "14.95%", "16.67%", "17.5%", "21%"] if language == "en" else
             ["8,79 %", "14,95 %", "16,67 %", "17,5 %", "21 %"])
    base_taxes = (["0.00", "2,681.57", "7,242.51", "13,055.01", "23,339.23"]
                  if language == "en" else
                  ["0,00", "2 681,57", "7 242,51", "13 055,01", "23 339,23"])
    with pdfplumber.open(BytesIO(pdf_bytes)) as doc:
        if len(doc.pages) <= 29:
            raise ValueError("T2203 NS428MJ page 30 is missing")
        page = doc.pages[29]
        text = " ".join((page.extract_text() or "").split())
        if not _localized_label_tokens_present([title, *branches], text):
            raise ValueError("T2203 NS428MJ tax table localized labels do not match")
        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []
        for edge in page.edges:
            x0,x1=float(edge["x0"]),float(edge["x1"])
            y0,y1=float(edge["top"]),float(edge["bottom"])
            if abs(y0-y1)<.1: horizontal.append((y0,*sorted((x0,x1))))
            elif abs(x0-x1)<.1: vertical.append((x0,*sorted((y0,y1))))
        words = page.extract_words(x_tolerance=1.5,y_tolerance=3)
        columns = ((140.75, 222.51, 204.), (227.75, 309.51, 291.),
                   (314.75, 396.51, 378.), (401.75, 483.51, 465.),
                   (488.75, 570.51, 552.))
        rows = {"2": (165., 177., 168., False), "4": (189., 201., 192., True),
                "6": (213., 225., 216., True), "8": (237., 258., 249., True)}
        descriptions = {
            "2": "Amount from line 1" if language == "en" else "Montant de la ligne 1",
            "4": "Line 2 minus line 3 (cannot be negative)" if language == "en" else
                 "Ligne 2 moins ligne 3 (ne peut pas être négatif)",
            "6": "Line 4 multiplied by the percentage from line 5" if language == "en" else
                 "Ligne 4 multipliée par le pourcentage de la ligne 5",
            "8": "Line 6 plus line 7" if language == "en" else "Ligne 6 plus ligne 7",
        }
        candidates: list[dict[str, Any]] = []
        for step, (top, bottom, marker_y, after_operator) in rows.items():
            top += 6. if language == "fr" else 0.
            bottom += 6. if language == "fr" else 0.
            marker_y += 6. if language == "fr" else 0.
            for col, (left, right, divider) in enumerate(columns):
                x0 = left + (12. if after_operator else 0.)
                markers = [w for w in words if w["text"] == step and abs(w["x0"]-576.) < 1.
                           and abs(w["top"]-marker_y) < 1.]
                covered = x0
                for seg_left, seg_right in sorted((l, r) for y, l, r in horizontal
                        if abs(y-bottom) < .2 and r >= x0-.7 and l <= right+.7):
                    if seg_left > covered+.8:
                        break
                    covered = max(covered, seg_right)
                if (len(markers) != 1 or covered < right-.7
                        or not any(abs(x-divider)<.2 and y0-.2<=top and y1+1.2>=bottom
                                   for x,y0,y1 in vertical)):
                    raise ValueError(f"T2203 NS428MJ step {step} column {col+1} geometry is missing")
                candidates.append({
                    "field_id": f"T2203:{edition_id}:ns428mj:table:line:{step}:column:{col+1}:decimal",
                    "identifier_kind": "worksheet_step", "printed_identifier": step,
                    "section_id": f"NS428MJ-tax-table-bracket-{col+1}", "occurrence": col,
                    "value_type": "decimal",
                    "description": f"NS428MJ taxable-income tax table, bracket {col+1}, step {step}: {descriptions[step]}.",
                    "page_index": 29, "bbox": [x0+.5, top+.5, right-.5, bottom-.5],
                    "label_bbox": [float(markers[0]["x0"]),float(markers[0]["top"]),float(markers[0]["x1"]),float(markers[0]["bottom"])],
                    "coordinate_space": "pymupdf_page_top_left_points",
                    "extraction_method": "t2203-ns428mj-tax-table-page30-v1",
                    "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
                    "evidence": {"form_section": "NS428MJ Part 4", "worksheet_step": step,
                                 "bracket_occurrence": col, "localized_branch_heading": branches[col],
                                 "fixed_threshold": thresholds[col], "fixed_rate": rates[col],
                                 "fixed_base_tax": base_taxes[col], "cell_rule_y": bottom,
                                 "cell_x": [x0, right], "decimal_divider_x": divider},
                })
        marker = [w for w in words if w["text"] == "1" and abs(w["x0"]-576.)<1 and abs(w["top"]-102.)<1]
        if len(marker)!=1 or not any(abs(y-111.)<.2 and l<=488.8 and r>=570.
                                     for y,l,r in horizontal) \
                or not any(abs(x-552.)<.2 and y0<=99.2 and y1>=110.8 for x,y0,y1 in vertical):
            raise ValueError("T2203 NS428MJ taxable-income line 1 geometry is missing")
        candidates.append({
            "field_id": f"T2203:{edition_id}:ns428mj:line:1:0:decimal",
            "identifier_kind": "line", "printed_identifier": "1", "section_id": "NS428MJ",
            "occurrence": 0, "value_type": "decimal",
            "description": ("NS428MJ line 1: Enter your taxable income from line 26000 of your return."
                            if language == "en" else
                            "NS428MJ ligne 1 : Inscrivez votre revenu imposable selon la ligne 26000 de votre déclaration."),
            "page_index": 29, "bbox": [489.3, 99.5, 570., 110.5],
            "label_bbox": [float(marker[0]["x0"]),float(marker[0]["top"]),float(marker[0]["x1"]),float(marker[0]["bottom"])],
            "coordinate_space": "pymupdf_page_top_left_points",
            "extraction_method": "t2203-ns428mj-tax-table-page30-v1",
            "status": "geometry_candidate_review_required", "decimal_divider_x": 552.,
            "evidence": {"form_section": "NS428MJ Part 4", "printed_line": "1",
                         "localized_source_text": ("Enter your taxable income from line 26000 of your return."
                                                    if language == "en" else
                                                    "Inscrivez votre revenu imposable selon la ligne 26000 de votre déclaration."),
                         "cell_rule_y": 111., "cell_x": [488.8, 570.5], "decimal_divider_x": 552.},
        })
        if len(candidates) != 21:
            raise ValueError("T2203 NS428MJ tax table must yield 21 writable cells")
        return candidates


def _extract_t2203_on428_tax_table_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map ON428MJ's taxable-income input and five bracket calculation columns."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 ON428MJ extraction requires an official language")
    branches = (
        ["Line 1 is $52,886 or less", "Line 1 is more than $52,886 but not more than $105,775",
         "Line 1 is more than $105,775 but not more than $150,000",
         "Line 1 is more than $150,000 but not more than $220,000", "Line 1 is more than $220,000"]
        if language == "en" else
        ["La ligne 1 est de 52 886 $ ou moins", "La ligne 1 est plus de 52 886 $ mais pas plus que 105 775 $",
         "La ligne 1 est plus de 105 775 $ mais pas plus que 150 000 $",
         "La ligne 1 est plus de 150 000 $ mais pas plus que 220 000 $", "La ligne 1 est plus de 220 000 $"]
    )
    thresholds = (["0.00", "52,886.00", "105,775.00", "150,000.00", "220,000.00"] if language == "en"
                  else ["0,00", "52 886,00", "105 775,00", "150 000,00", "220 000,00"])
    rates = (["5.05%", "9.15%", "11.16%", "12.16%", "13.16%"] if language == "en"
             else ["5,05 %", "9,15 %", "11,16 %", "12,16 %", "13,16 %"])
    base = (["0.00", "2,670.74", "7,510.09", "12,445.60", "20,957.60"] if language == "en"
            else ["0,00", "2 670,74", "7 510,09", "12 445,60", "20 957,60"])
    title = ("Part 4 – Ontario Tax (multiple jurisdictions)" if language == "en"
             else "Partie 4 – Impôt de l'Ontario (administrations multiples)")
    step_text = {
        "2": ("Amount from line 1" if language == "en" else "Montant de la ligne 1"),
        "4": ("Line 2 minus line 3 (cannot be negative)" if language == "en"
              else "Ligne 2 moins ligne 3 (ne peut pas être négatif)"),
        "6": ("Line 4 multiplied by the percentage from line 5" if language == "en"
              else "Ligne 4 multipliée par le pourcentage de la ligne 5"),
        "8": ("Line 6 plus line 7" if language == "en" else "Ligne 6 plus ligne 7"),
    }
    with pdfplumber.open(BytesIO(pdf_bytes)) as doc:
        if len(doc.pages) <= 45:
            raise ValueError("T2203 ON428MJ page 46 is missing")
        page = doc.pages[45]
        text = " ".join((page.extract_text() or "").split())
        if not _localized_label_tokens_present([title, *branches], text):
            raise ValueError("T2203 ON428MJ tax table localized labels do not match")
        horizontal, vertical, words = [], [], page.extract_words(x_tolerance=1.5,y_tolerance=3)
        for edge in page.edges:
            x0,x1=float(edge["x0"]),float(edge["x1"])
            y0,y1=float(edge["top"]),float(edge["bottom"])
            if abs(y0-y1)<.1: horizontal.append((y0,*sorted((x0,x1))))
            elif abs(x0-x1)<.1: vertical.append((x0,*sorted((y0,y1))))
        columns = ((140.75, 222.51, 204.), (227.75, 309.51, 291.),
                   (314.75, 396.51, 378.), (401.75, 483.51, 465.),
                   (488.75, 570.51, 552.))
        rows = {"2": (171., 183., 174., False), "4": (195., 207., 198., True),
                "6": (219., 231., 222., True), "8": (243., 267., 258., True)}
        out = []
        for step, (top, bottom, marker_y, after_operator) in rows.items():
            for col, (left, right, divider) in enumerate(columns):
                x0 = left + (12. if after_operator else 0.)
                markers = [w for w in words if w["text"] == step and abs(w["x0"] - 576.) < 1.
                           and abs(w["top"] - marker_y) < 1.]
                covered = x0
                for l, r in sorted((l, r) for y, l, r in horizontal
                                   if abs(y - bottom) < .2 and r >= x0 - .7 and l <= right + .7):
                    if l > covered + .8:
                        break
                    covered = max(covered, r)
                if (len(markers) != 1 or covered < right - .7
                        or not any(abs(x - divider) < .2 and y0 - .2 <= top and y1 + 1.2 >= bottom
                                   for x, y0, y1 in vertical)):
                    raise ValueError(f"T2203 ON428MJ step {step} column {col + 1} geometry is missing")
                out.append({
                    "field_id": f"T2203:{edition_id}:on428mj:table:line:{step}:column:{col + 1}:decimal",
                    "identifier_kind": "worksheet_step", "printed_identifier": step,
                    "section_id": f"ON428MJ-tax-table-bracket-{col + 1}", "occurrence": col,
                    "value_type": "decimal",
                    "description": f"ON428MJ taxable-income tax table, bracket {col + 1}, step {step}: {step_text[step]}.",
                    "page_index": 45, "bbox": [x0 + .5, top + .5, right - .5, bottom - .5],
                    "label_bbox": [float(markers[0]["x0"]),float(markers[0]["top"]),float(markers[0]["x1"]),float(markers[0]["bottom"])],
                    "coordinate_space": "pymupdf_page_top_left_points",
                    "extraction_method": "t2203-on428mj-tax-table-page46-v1",
                    "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
                    "evidence": {"form_section": "ON428MJ Part 4", "worksheet_step": step,
                                 "bracket_occurrence": col, "localized_branch_heading": branches[col],
                                 "fixed_threshold": thresholds[col], "fixed_rate": rates[col],
                                 "fixed_base_tax": base[col], "cell_rule_y": bottom,
                                 "cell_x": [x0, right], "decimal_divider_x": divider},
                })
        source = ("Enter your taxable income from line 26000 of your return." if language == "en"
                  else "Inscrivez votre revenu imposable de la ligne 26000 de votre déclaration.")
        marker = [w for w in words if w["text"] == "1" and abs(w["x0"] - 576.) < 1. and abs(w["top"] - 102.) < 1.]
        if (len(marker) != 1 or not any(abs(y - 111.) < .2 and l <= 488.8 and r >= 570.
                                         for y, l, r in horizontal)
                or not any(abs(x - 552.) < .2 and y0 <= 99.2 and y1 >= 110.8
                           for x, y0, y1 in vertical)):
            raise ValueError("T2203 ON428MJ taxable-income line 1 geometry is missing")
        out.append({
            "field_id": f"T2203:{edition_id}:on428mj:line:1:0:decimal",
            "identifier_kind": "line", "printed_identifier": "1", "section_id": "ON428MJ",
            "occurrence": 0, "value_type": "decimal",
            "description": f"ON428MJ line 1: {source}", "page_index": 45,
            "bbox": [489.3, 99.5, 570., 110.5], "label_bbox": [float(marker[0]["x0"]),float(marker[0]["top"]),float(marker[0]["x1"]),float(marker[0]["bottom"])],
            "coordinate_space": "pymupdf_page_top_left_points",
            "extraction_method": "t2203-on428mj-tax-table-page46-v1",
            "status": "geometry_candidate_review_required", "decimal_divider_x": 552.,
            "evidence": {"form_section": "ON428MJ Part 4", "printed_line": "1",
                         "localized_source_text": source, "cell_rule_y": 111.,
                         "cell_x": [488.8, 570.5], "decimal_divider_x": 552.},
        })
        if len(out) != 21:
            raise ValueError("T2203 ON428MJ tax table must yield 21 writable cells")
        return out


def _extract_t2203_mb428mj_tax_table_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract the Manitoba three-bracket taxable-income calculation on PDF page 56."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 MB428MJ tax table requires an official language")
    with pdfplumber.open(BytesIO(pdf_bytes)) as doc:
        if len(doc.pages) <= 55:
            raise ValueError("T2203 MB428MJ page 56 is missing")
        page=doc.pages[55]; text=" ".join((page.extract_text() or "").split()); words=page.extract_words(x_tolerance=1.5,y_tolerance=3)
        heading=("Part 4 – Manitoba Tax (multiple jurisdictions)" if language=="en" else
                 "Partie 4 – Impôt du Manitoba (administrations multiples)")
        line1_source=("Enter your taxable income from line 26000 of your return." if language=="en" else
                      "Inscrivez votre revenu imposable selon la ligne 26000 de votre déclaration.")
        if not _localized_label_tokens_present([heading,line1_source,"MB428MJ"], text):
            raise ValueError("T2203 MB428MJ tax-table localized source is missing")
        branches=(
            ["Line 1 is $47,000 or less",
             "Line 1 is more than $47,000 but not more than $100,000",
             "Line 1 is more than $100,000"] if language=="en" else
            ["La ligne 1 est de 47 000 $ ou moins",
             "La ligne 1 est plus de 47 000 $ mais pas plus que 100 000 $",
             "La ligne 1 est plus de 100 000 $"])
        if not _localized_label_tokens_present(branches, text):
            raise ValueError("T2203 MB428MJ tax-table branch headings do not match")
        horizontals=[];verticals=[]
        for edge in page.edges:
            x0,x1=float(edge["x0"]),float(edge["x1"])
            y0,y1=float(edge["top"]),float(edge["bottom"])
            if abs(y0-y1)<.1: horizontals.append((y0,*sorted((x0,x1))))
            elif abs(x0-x1)<.1: verticals.append((x0,*sorted((y0,y1))))
        def horizontal_cell(y: float, x0: float, x1: float) -> bool:
            covered=x0
            for left,right in sorted((l,r) for yy,l,r in horizontals
                                     if abs(yy-y)<.2 and r>=x0-.7 and l<=x1+.7):
                if left>covered+.8: break
                covered=max(covered,right)
            return covered>=x1-.7
        def divider_cell(x: float, top: float, bottom: float) -> bool:
            return any(abs(xx-x)<.2 and y0<=top+.2 and y1>=bottom-.2
                       for xx,y0,y1 in verticals)
        # The top taxable-income amount and line 9 destination are cents-split
        # underlines; the bracket cells share the same three measured columns.
        top_line=(488.75,99.,570.51,111.,552.)
        y_offset=6. if language=="fr" else 0.
        destination_line=(488.75,270.+y_offset,570.51,282.+y_offset,552.)
        for x0,top,x1,bottom,divider in (top_line,destination_line):
            marker_number="1" if top==99. else "9"
            marker_y=102. if top==99. else 273.+y_offset
            if not horizontal_cell(bottom,x0,x1) or not divider_cell(divider,top,bottom) or len([
                w for w in words if w["text"]==marker_number and abs(w["x0"]-576.)<1.5
                and abs(w["top"]-marker_y)<2
            ])!=1:
                raise ValueError(f"T2203 MB428MJ line {marker_number} geometry is missing")
        columns=[(284.75,354.51,336.),(392.75,462.51,444.),(500.75,570.51,552.)]
        steps=(("2",165.,177.,168.),("4",189.,201.,192.),
               ("6",213.,225.,216.),("8",237.,261.,252.))
        out=[]
        top_marker=[w for w in words if w["text"]=="1" and abs(w["x0"]-576.)<1.5 and abs(w["top"]-102.)<2]
        out.append({"field_id":f"T2203:{edition_id}:mb428mj:tax-table:line:1:0:decimal",
            "identifier_kind":"worksheet_step","printed_identifier":"1","section_id":"MB428MJ-tax-table",
            "occurrence":0,"value_type":"decimal","description":line1_source,
            "page_index":55,"bbox":[top_line[0]+.5,top_line[1]+.5,top_line[2]-.5,top_line[3]-.5],
            "label_bbox":[float(top_marker[0]["x0"]),float(top_marker[0]["top"]),float(top_marker[0]["x1"]),float(top_marker[0]["bottom"])],"coordinate_space":"pymupdf_page_top_left_points",
            "extraction_method":"t2203-mb428mj-tax-table-page56-v1",
            "status":"geometry_candidate_review_required","decimal_divider_x":top_line[4],
            "evidence":{"form_section":"MB428MJ Manitoba tax on taxable income","printed_line":"1",
                "worksheet_role":"taxable_income","localized_heading":heading,
                "localized_source_text":line1_source,"cell_rule_y":top_line[3],
                "cell_x":[top_line[0],top_line[2]],"decimal_divider_x":top_line[4]}})
        descriptions=(
            {"2":"Amount from line 1","4":"Line 2 minus line 3 (cannot be negative)",
             "6":"Line 4 multiplied by the percentage from line 5","8":"Line 6 plus line 7"}
            if language=="en" else
            {"2":"Montant de la ligne 1","4":"Ligne 2 moins ligne 3 (ne peut pas être négatif)",
             "6":"Ligne 4 multipliée par le pourcentage de la ligne 5","8":"Ligne 6 plus ligne 7"})
        for step,base_top,base_bottom,base_marker in steps:
            top=base_top+y_offset; bottom=base_bottom+y_offset; marker_y=base_marker+y_offset
            for occurrence,(x0,x1,divider) in enumerate(columns):
                markers=[w for w in words if w["text"]==step and abs(w["x0"]-576.)<1.5
                         and abs(w["top"]-marker_y)<2]
                if len(markers)!=1 or not horizontal_cell(bottom,x0-.25,x1) \
                        or not divider_cell(divider,top,bottom):
                    raise ValueError(f"T2203 MB428MJ step {step}, bracket {occurrence+1} geometry is missing")
                out.append({"field_id":f"T2203:{edition_id}:mb428mj:tax-table:line:{step}:{occurrence}:decimal",
                    "identifier_kind":"worksheet_step","printed_identifier":step,"section_id":"MB428MJ-tax-table",
                    "occurrence":occurrence,"value_type":"decimal",
                    "description":f"MB428MJ line {step}, {branches[occurrence]}: {descriptions[step]}.",
                    "page_index":55,"bbox":[x0,top+.5,x1-.5,bottom-.5],
                    "label_bbox":[float(markers[0]["x0"]),float(markers[0]["top"]),float(markers[0]["x1"]),float(markers[0]["bottom"])],
                    "coordinate_space":"pymupdf_page_top_left_points",
                    "extraction_method":"t2203-mb428mj-tax-table-page56-v1",
                    "status":"geometry_candidate_review_required","decimal_divider_x":divider,
                    "evidence":{"form_section":"MB428MJ Manitoba tax on taxable income",
                        "printed_line":step,"worksheet_role":f"bracket{occurrence+1}-line{step}",
                        "localized_heading":heading,"localized_branch_heading":branches[occurrence],
                        "localized_source_text":descriptions[step],"cell_rule_y":bottom,
                        "cell_x":[x0,x1],"decimal_divider_x":divider}})
        destination_marker=[w for w in words if w["text"]=="9" and abs(w["x0"]-576.)<1.5
                            and abs(w["top"]-(273.+y_offset))<2]
        if len(destination_marker)!=1:
            raise ValueError("T2203 MB428MJ line-9 marker is missing")
        out.append({"field_id":f"T2203:{edition_id}:mb428mj:tax-table:line:9:0:decimal",
            "identifier_kind":"line","printed_identifier":"9","section_id":"MB428MJ-tax-table",
            "occurrence":0,"value_type":"decimal",
            "description":("Manitoba tax on taxable income from line 8" if language=="en" else
                           "Impôt du Manitoba sur le revenu imposable selon la ligne 8"),
            "page_index":55,"bbox":[destination_line[0]+.5,destination_line[1]+.5,
                                      destination_line[2]-.5,destination_line[3]-.5],
            "label_bbox":[float(destination_marker[0]["x0"]),float(destination_marker[0]["top"]),float(destination_marker[0]["x1"]),float(destination_marker[0]["bottom"])],
            "coordinate_space":"pymupdf_page_top_left_points",
            "extraction_method":"t2203-mb428mj-tax-table-page56-v1",
            "status":"geometry_candidate_review_required","decimal_divider_x":destination_line[4],
            "evidence":{"form_section":"MB428MJ Manitoba tax on taxable income",
                "printed_line":"9","worksheet_role":"selected_bracket_tax",
                "localized_heading":heading,"anchor_text":"9","cell_rule_y":destination_line[3],
                "cell_x":[destination_line[0],destination_line[2]],
                "decimal_divider_x":destination_line[4]}})
        if len(out)!=14: raise ValueError("T2203 MB428MJ tax table must yield 14 cells")
        return out


def _extract_t2203_sk428mj_tax_table_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract the Saskatchewan three-bracket tax calculation on PDF page 66."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 SK428MJ tax table requires an official language")
    with pdfplumber.open(BytesIO(pdf_bytes)) as doc:
        if len(doc.pages) <= 65:
            raise ValueError("T2203 SK428MJ page 66 is missing")
        page = doc.pages[65]
        text = " ".join((page.extract_text() or "").split())
        words = page.extract_words(x_tolerance=1.5,y_tolerance=3)
        en = language == "en"
        heading = ("Part 4 – Saskatchewan Tax (multiple jurisdictions)" if en else
                   "Partie 4 – Impôt de la Saskatchewan (administrations multiples)")
        line1_source = ("Enter your taxable income from line 26000 of your return." if en else
                        "Inscrivez votre revenu imposable selon la ligne 26000 de votre déclaration.")
        if not _localized_label_tokens_present([heading,line1_source,"SK428MJ"], text):
            raise ValueError("T2203 SK428MJ tax-table localized source is missing")
        branches = (
            ["Line 1 is $53,463 or less",
             "Line 1 is more than $53,463 but not more than $152,750",
             "Line 1 is more than $152,750"] if en else
            ["La ligne 1 est de 53 463 $ ou moins",
             "La ligne 1 est plus de 53 463 $ mais pas plus que 152 750 $",
             "La ligne 1 est plus de 152 750 $"]
        )
        if not _localized_label_tokens_present(branches, text):
            raise ValueError("T2203 SK428MJ tax-table branch headings do not match")

        horizontals: list[tuple[float, float, float]] = []
        verticals: list[tuple[float, float, float]] = []
        for edge in page.edges:
            x0,x1=float(edge["x0"]),float(edge["x1"])
            y0,y1=float(edge["top"]),float(edge["bottom"])
            if abs(y0-y1)<.1: horizontals.append((y0,*sorted((x0,x1))))
            elif abs(x0-x1)<.1: verticals.append((x0,*sorted((y0,y1))))
        def horizontal_cell(y: float, x0: float, x1: float) -> bool:
            covered = x0
            for left, right in sorted((left, right) for yy, left, right in horizontals
                                      if abs(yy - y) < .2 and right >= x0 - .7 and left <= x1 + .7):
                if left > covered + .8:
                    break
                covered = max(covered, right)
            return covered >= x1 - .7

        def divider_cell(x: float, top: float, bottom: float) -> bool:
            return any(abs(xx - x) < .2 and y0 <= top + .2 and y1 >= bottom - .2
                       for xx, y0, y1 in verticals)

        top_line = (488.75, 99., 570.51, 111., 552.)
        destination_line = (488.75, 270., 570.51, 282., 552.)
        for marker, marker_y, cell in (("1", 102., top_line), ("9", 273., destination_line)):
            x0, top, x1, bottom, divider = cell
            if (not horizontal_cell(bottom, x0, x1) or not divider_cell(divider, top, bottom)
                    or len([w for w in words if w["text"] == marker and abs(w["x0"] - 576.) < 1.5
                            and abs(w["top"] - marker_y) < 2]) != 1):
                raise ValueError(f"T2203 SK428MJ line {marker} geometry is missing")

        columns = [(284.75, 354.51, 336.), (392.75, 462.51, 444.),
                   (500.75, 570.51, 552.)]
        steps = (("2", 165., 177., 168.), ("4", 189., 201., 192.),
                 ("6", 213., 225., 216.), ("8", 237., 261., 252.))
        descriptions = (
            {"2": "Amount from line 1", "4": "Line 2 minus line 3 (cannot be negative)",
             "6": "Line 4 multiplied by the percentage from line 5", "8": "Line 6 plus line 7"}
            if en else
            {"2": "Montant de la ligne 1", "4": "Ligne 2 moins ligne 3 (ne peut pas être négatif)",
             "6": "Ligne 4 multipliée par le pourcentage de la ligne 5", "8": "Ligne 6 plus ligne 7"}
        )
        out: list[dict[str, Any]] = []
        line1_marker = next(w for w in words if w["text"] == "1" and abs(w["x0"] - 576.) < 1.5
                            and abs(w["top"] - 102.) < 2)
        out.append({
            "field_id": f"T2203:{edition_id}:sk428mj:tax-table:line:1:0:decimal",
            "identifier_kind": "worksheet_step", "printed_identifier": "1",
            "section_id": "SK428MJ-tax-table", "occurrence": 0, "value_type": "decimal",
            "description": line1_source, "page_index": 65,
            "bbox": [top_line[0] + .5, top_line[1] + .5, top_line[2] - .5, top_line[3] - .5],
            "label_bbox": [float(line1_marker["x0"]),float(line1_marker["top"]),float(line1_marker["x1"]),float(line1_marker["bottom"])],
            "coordinate_space": "pymupdf_page_top_left_points",
            "extraction_method": "t2203-sk428mj-tax-table-page66-v1",
            "status": "geometry_candidate_review_required", "decimal_divider_x": top_line[4],
            "evidence": {"form_section": "SK428MJ Saskatchewan tax on taxable income",
                         "printed_line": "1", "worksheet_role": "taxable_income",
                         "localized_heading": heading, "localized_source_text": line1_source,
                         "cell_rule_y": top_line[3], "cell_x": [top_line[0], top_line[2]],
                         "decimal_divider_x": top_line[4]},
        })
        for step, base_top, base_bottom, marker_y in steps:
            for occurrence, (x0, x1, divider) in enumerate(columns):
                marker = [w for w in words if w["text"] == step and abs(w["x0"] - 576.) < 1.5
                          and abs(w["top"] - marker_y) < 2]
                if (len(marker) != 1 or not horizontal_cell(base_bottom, x0 - .25, x1)
                        or not divider_cell(divider, base_top, base_bottom)):
                    raise ValueError(
                        f"T2203 SK428MJ step {step}, bracket {occurrence + 1} geometry is missing"
                    )
                out.append({
                    "field_id": f"T2203:{edition_id}:sk428mj:tax-table:line:{step}:{occurrence}:decimal",
                    "identifier_kind": "worksheet_step", "printed_identifier": step,
                    "section_id": "SK428MJ-tax-table", "occurrence": occurrence,
                    "value_type": "decimal",
                    "description": f"SK428MJ line {step}, {branches[occurrence]}: {descriptions[step]}.",
                    "page_index": 65,
                    "bbox": [x0, base_top + .5, x1 - .5, base_bottom - .5],
                    "label_bbox": [float(marker[0]["x0"]),float(marker[0]["top"]),float(marker[0]["x1"]),float(marker[0]["bottom"])],
                    "coordinate_space": "pymupdf_page_top_left_points",
                    "extraction_method": "t2203-sk428mj-tax-table-page66-v1",
                    "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
                    "evidence": {"form_section": "SK428MJ Saskatchewan tax on taxable income",
                                 "printed_line": step, "worksheet_role": f"bracket{occurrence + 1}-line{step}",
                                 "localized_heading": heading,
                                 "localized_branch_heading": branches[occurrence],
                                 "localized_source_text": descriptions[step],
                                 "cell_rule_y": base_bottom, "cell_x": [x0, x1],
                                 "decimal_divider_x": divider},
                })
        line9_marker = next(w for w in words if w["text"] == "9" and abs(w["x0"] - 576.) < 1.5
                            and abs(w["top"] - 273.) < 2)
        out.append({
            "field_id": f"T2203:{edition_id}:sk428mj:tax-table:line:9:0:decimal",
            "identifier_kind": "line", "printed_identifier": "9", "section_id": "SK428MJ-tax-table",
            "occurrence": 0, "value_type": "decimal",
            "description": ("Saskatchewan tax on taxable income from line 8" if en else
                            "Impôt de la Saskatchewan sur le revenu imposable selon la ligne 8"),
            "page_index": 65,
            "bbox": [destination_line[0] + .5, destination_line[1] + .5,
                     destination_line[2] - .5, destination_line[3] - .5],
            "label_bbox": [float(line9_marker["x0"]),float(line9_marker["top"]),float(line9_marker["x1"]),float(line9_marker["bottom"])],
            "coordinate_space": "pymupdf_page_top_left_points",
            "extraction_method": "t2203-sk428mj-tax-table-page66-v1",
            "status": "geometry_candidate_review_required", "decimal_divider_x": destination_line[4],
            "evidence": {"form_section": "SK428MJ Saskatchewan tax on taxable income",
                         "printed_line": "9", "worksheet_role": "selected_bracket_tax",
                         "localized_heading": heading, "anchor_text": "9",
                         "cell_rule_y": destination_line[3],
                         "cell_x": [destination_line[0], destination_line[2]],
                         "decimal_divider_x": destination_line[4]},
        })
        if len(out) != 14:
            raise ValueError("T2203 SK428MJ tax table must yield 14 cells")
        return out


def _extract_t2203_nb428_tax_table_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map NB428MJ's taxable-income input and four bracket calculation columns."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NB428MJ extraction requires an official language")
    title = ("Part 4 – New Brunswick Tax (multiple jurisdictions)" if language == "en"
             else "Partie 4 – Impôt du Nouveau-Brunswick (administrations multiples)")
    branches = (
        ["Line 1 is $51,306 or less",
         "Line 1 is more than $51,306 but not more than $102,614",
         "Line 1 is more than $102,614 but not more than $190,060",
         "Line 1 is more than $190,060"] if language == "en" else
        ["La ligne 1 est de 51 306 $ ou moins",
         "La ligne 1 est plus de 51 306 $ mais pas plus que 102 614 $",
         "La ligne 1 est plus de 102 614 $ mais pas plus que 190 060 $",
         "La ligne 1 est plus de 190 060 $"]
    )
    thresholds = (["0.00", "51,306.00", "102,614.00", "190,060.00"] if language == "en"
                  else ["0,00", "51 306,00", "102 614,00", "190 060,00"])
    rates = (["9.40%", "14%", "16%", "19.50%"] if language == "en"
             else ["9,40 %", "14 %", "16 %", "19,50 %"])
    base = (["0.00", "4,822.76", "12,005.88", "25,997.24"] if language == "en"
            else ["0,00", "4 822,76", "12 005,88", "25 997,24"])
    with pdfplumber.open(BytesIO(pdf_bytes)) as doc:
        if len(doc.pages) <= 37:
            raise ValueError("T2203 NB428MJ page 38 is missing")
        page = doc.pages[37]
        text = " ".join((page.extract_text() or "").split())
        if not _localized_label_tokens_present([title, *branches], text):
            raise ValueError("T2203 NB428MJ tax table localized labels do not match")
        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []
        for edge in page.edges:
            x0,x1=float(edge["x0"]),float(edge["x1"])
            y0,y1=float(edge["top"]),float(edge["bottom"])
            if abs(y0-y1)<.1: horizontal.append((y0,*sorted((x0,x1))))
            elif abs(x0-x1)<.1: vertical.append((x0,*sorted((y0,y1))))
        words = page.extract_words(x_tolerance=1.5,y_tolerance=3)
        columns = ((218.5, 300.5, 282.), (308.5, 390.5, 372.),
                   (398.5, 480.5, 462.), (488.5, 570.5, 552.))
        rows = {"2": (171., 183., 174., False), "4": (195., 207., 198., True),
                "6": (219., 231., 222., True), "8": (243., 267., 258., True)}
        descriptions = {
            "2": "Amount from line 1" if language == "en" else "Montant de la ligne 1",
            "4": "Line 2 minus line 3 (cannot be negative)" if language == "en" else
                 "Ligne 2 moins ligne 3 (ne peut pas être négatif)",
            "6": "Line 4 multiplied by the percentage from line 5" if language == "en" else
                 "Ligne 4 multipliée par le pourcentage de la ligne 5",
            "8": "Line 6 plus line 7" if language == "en" else "Ligne 6 plus ligne 7",
        }
        candidates: list[dict[str, Any]] = []
        yshift = 3. if language == "fr" else 0.
        for step, (top0, bottom0, marker0, after_operator) in rows.items():
            top, bottom, marker_y = top0+yshift, bottom0+yshift, marker0+yshift
            for col, (left, right, divider) in enumerate(columns):
                x0 = left + (12. if after_operator else 0.)
                markers = [w for w in words if w["text"] == step and abs(w["x0"]-576.) < 1.
                           and abs(w["top"]-marker_y) < 1.]
                covered = x0
                for seg_left, seg_right in sorted((l, r) for y, l, r in horizontal
                        if abs(y-bottom) < .2 and r >= x0-.7 and l <= right+.7):
                    if seg_left > covered+.8:
                        break
                    covered = max(covered, seg_right)
                if (len(markers) != 1 or covered < right-.7
                        or not any(abs(x-divider)<.2 and y0-.2<=top and y1+1.2>=bottom
                                   for x,y0,y1 in vertical)):
                    raise ValueError(f"T2203 NB428MJ step {step} column {col+1} geometry is missing")
                candidates.append({
                    "field_id": f"T2203:{edition_id}:nb428mj:table:line:{step}:column:{col+1}:decimal",
                    "identifier_kind": "worksheet_step", "printed_identifier": step,
                    "section_id": f"NB428MJ-tax-table-bracket-{col+1}", "occurrence": col,
                    "value_type": "decimal",
                    "description": f"NB428MJ taxable-income tax table, bracket {col+1}, step {step}: {descriptions[step]}.",
                    "page_index": 37, "bbox": [x0+.5, top+.5, right-.5, bottom-.5],
                    "label_bbox": [float(markers[0]["x0"]),float(markers[0]["top"]),float(markers[0]["x1"]),float(markers[0]["bottom"])],
                    "coordinate_space": "pymupdf_page_top_left_points",
                    "extraction_method": "t2203-nb428mj-tax-table-page38-v1",
                    "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
                    "evidence": {"form_section": "NB428MJ Part 4", "worksheet_step": step,
                                 "bracket_occurrence": col, "localized_branch_heading": branches[col],
                                 "fixed_threshold": thresholds[col], "fixed_rate": rates[col],
                                 "fixed_base_tax": base[col], "cell_rule_y": bottom,
                                 "cell_x": [x0, right], "decimal_divider_x": divider},
                })
        line1_marker = [w for w in words if w["text"] == "1" and abs(w["x0"]-576.)<1 and abs(w["top"]-102.)<1]
        if (len(line1_marker) != 1 or not any(abs(y-111.)<.2 and l<=488.8 and r>=570.
                                               for y,l,r in horizontal)
                or not any(abs(x-552.)<.2 and y0<=99.2 and y1>=110.8
                           for x,y0,y1 in vertical)):
            raise ValueError("T2203 NB428MJ taxable-income line 1 geometry is missing")
        candidates.append({
            "field_id": f"T2203:{edition_id}:nb428mj:line:1:0:decimal",
            "identifier_kind": "line", "printed_identifier": "1", "section_id": "NB428MJ",
            "occurrence": 0, "value_type": "decimal",
            "description": ("NB428MJ line 1: Enter your taxable income from line 26000 of your return."
                            if language == "en" else "NB428MJ ligne 1 : Inscrivez votre revenu imposable selon la ligne 26000 de votre déclaration."),
            "page_index": 37, "bbox": [489.3, 99.5, 570., 110.5],
            "label_bbox": [float(line1_marker[0]["x0"]),float(line1_marker[0]["top"]),float(line1_marker[0]["x1"]),float(line1_marker[0]["bottom"])],
            "coordinate_space": "pymupdf_page_top_left_points",
            "extraction_method": "t2203-nb428mj-tax-table-page38-v1",
            "status": "geometry_candidate_review_required", "decimal_divider_x": 552.,
            "evidence": {"form_section": "NB428MJ Part 4", "printed_line": "1",
                         "localized_source_text": ("Enter your taxable income from line 26000 of your return."
                                                    if language == "en" else
                                                    "Inscrivez votre revenu imposable selon la ligne 26000 de votre déclaration."),
                         "cell_rule_y": 111.,
                         "cell_x": [488.8, 570.5], "decimal_divider_x": 552.},
        })
        dividend_heading = ("New Brunswick dividend tax credit (use Worksheet NB428MJ)" if language == "en"
                            else "Crédit d'impôt du Nouveau-Brunswick pour dividendes (utilisez la feuille de travail NB428MJ)")
        if not _localized_label_tokens_present([dividend_heading], text):
            raise ValueError("T2203 NB428MJ dividend-credit heading is missing")
        line13_y = 363. if language == "fr" else 351.
        line13_top, line13_bottom = (339., 372.) if language == "fr" else (336., 360.)
        line13_marker = [w for w in words if w["text"] == "13" and abs(w["x0"] - 468.) < 1.
                         and abs(w["top"] - line13_y) < 1.]
        cell_left, cell_right, divider = 392.8, 462.5, 444.
        covered = cell_left
        for left, right in sorted((l, r) for y, l, r in horizontal
                                  if abs(y - line13_bottom) < .2 and r >= cell_left - .7
                                  and l <= cell_right + .7):
            if left > covered + .8:
                break
            covered = max(covered, right)
        if (len(line13_marker) != 1 or covered < cell_right - .7
                or not any(abs(x - divider) < .2 and y0 - .2 <= line13_top
                           and y1 + 1.2 >= line13_bottom for x, y0, y1 in vertical)):
            raise ValueError("T2203 NB428MJ dividend-credit line 13 geometry is missing")
        candidates.append({
            "field_id": f"T2203:{edition_id}:nb428mj:line:13:0:decimal",
            "identifier_kind": "line", "printed_identifier": "13", "section_id": "NB428MJ",
            "occurrence": 0, "value_type": "decimal",
            "description": ("NB428MJ line 13: New Brunswick dividend tax credit from Worksheet NB428MJ."
                            if language == "en" else
                            "NB428MJ ligne 13 : Crédit d'impôt du Nouveau-Brunswick pour dividendes selon la feuille de travail NB428MJ."),
            "page_index": 37, "bbox": [cell_left + .5, line13_top + .5, cell_right - .5, line13_bottom - .5],
            "label_bbox": [float(line13_marker[0]["x0"]),float(line13_marker[0]["top"]),float(line13_marker[0]["x1"]),float(line13_marker[0]["bottom"])],
            "coordinate_space": "pymupdf_page_top_left_points",
            "extraction_method": "t2203-nb428mj-tax-table-page38-v1",
            "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
            "evidence": {"form_section": "NB428MJ Part 4", "printed_line": "13",
                         "localized_source_text": dividend_heading, "cell_rule_y": line13_bottom,
                         "cell_x": [cell_left, cell_right], "decimal_divider_x": divider},
        })
        if len(candidates) != 18:
            raise ValueError("T2203 NB428MJ tax table must yield 17 bracket cells, line 1, and line 13")
        return candidates


def _extract_t2203_yt428mj_tax_table_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map the four writable calculation rows across Yukon tax brackets (PDF page 89)."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 YT428MJ extraction requires an official language")
    with pdfplumber.open(BytesIO(pdf_bytes)) as document:
        if len(document.pages) <= 88:
            raise ValueError("T2203 YT428MJ page 89 is missing")
        page = document.pages[88]
        text = " ".join((page.extract_text() or "").split())
        en = language == "en"
        heading = ("Part 4 – Yukon Tax (multiple jurisdictions)" if en else
                   "Partie 4 – Impôt du Yukon (administrations multiples)")
        branches = (
            ["Line 1 is $57,375 or less", "Line 1 is more than $57,375 but not more than $114,750",
             "Line 1 is more than $114,750 but not more than $177,882",
             "Line 1 is more than $177,882 but not more than $500,000",
             "Line 1 is more than $500,000"] if en else
            ["La ligne 1 est de 57 375 $ ou moins",
             "La ligne 1 est plus de 57 375 $ mais pas plus que 114 750 $",
             "La ligne 1 est plus de 114 750 $ mais pas plus que 177 882 $",
             "La ligne 1 est plus de 177 882 $ mais pas plus que 500 000 $",
             "La ligne 1 est plus de 500 000 $"])
        if not _localized_label_tokens_present([heading,"YT428MJ",*branches], text):
            raise ValueError("T2203 YT428MJ localized tax-table labels do not match")
        columns = [(140.75, 222.51, 204.), (227.75, 309.51, 291.),
                   (314.75, 396.51, 378.), (401.75, 483.51, 465.),
                   (488.75, 570.51, 552.)]
        rows = {"2": (171., 183., 174.), "4": (195., 207., 198.),
                "6": (219., 231., 222.), "8": (243., 267., 258.)}
        shift = -3. if language == "fr" else 0.
        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []
        for edge in page.edges:
            x0,x1=float(edge["x0"]),float(edge["x1"])
            y0,y1=float(edge["top"]),float(edge["bottom"])
            if abs(y0-y1)<.1: horizontal.append((y0,*sorted((x0,x1))))
            elif abs(x0-x1)<.1: vertical.append((x0,*sorted((y0,y1))))
        words = page.extract_words(x_tolerance=1.5,y_tolerance=3)
        out: list[dict[str, Any]] = []
        descriptions = {
            "2": "Amount from line 1" if en else "Montant de la ligne 1",
            "4": "Line 2 minus line 3 (cannot be negative)" if en else "Ligne 2 moins ligne 3 (ne peut pas être négatif)",
            "6": "Line 4 multiplied by the percentage from line 5" if en else "Ligne 4 multipliée par le pourcentage de la ligne 5",
            "8": "Line 6 plus line 7" if en else "Ligne 6 plus ligne 7",
        }
        for step, (base_top, base_bottom, marker_y) in rows.items():
            top, bottom = base_top+shift, base_bottom+shift
            markers = [w for w in words if w["text"] == step and w["x0"] > 570 and abs(w["top"]-(marker_y+shift)) < 1]
            if len(markers) != 1:
                raise ValueError(f"T2203 YT428MJ line {step} marker is not unique")
            for occurrence, (left, right, divider) in enumerate(columns):
                x0 = left + (12. if step != "2" else 0.)
                covered = x0
                for a, b in sorted((a, b) for y, a, b in horizontal
                                   if abs(y-bottom) < .2 and b >= x0-.7 and a <= right+.7):
                    if a > covered+.8:
                        break
                    covered = max(covered, b)
                if covered < right-.7 or not any(abs(x-divider)<.2 and y0-.2 <= top and y1+.2 >= bottom
                                                for x, y0, y1 in vertical):
                    raise ValueError(f"T2203 YT428MJ line {step} bracket {occurrence+1} cell geometry is missing")
                out.append({
                    "field_id": f"T2203:{edition_id}:yt428mj:tax-table:line:{step}:{occurrence}:decimal",
                    "identifier_kind": "worksheet_step", "printed_identifier": step,
                    "section_id": "YT428MJ-tax-table", "occurrence": occurrence, "value_type": "decimal",
                    "description": f"YT428MJ taxable-income tax table, bracket {occurrence+1}: {descriptions[step]}. {branches[occurrence]}.",
                    "page_index": 88, "bbox": [x0+.5, top+.5, right-.5, bottom-.5],
                    "label_bbox": [float(markers[0]["x0"]),float(markers[0]["top"]),float(markers[0]["x1"]),float(markers[0]["bottom"])],
                    "coordinate_space": "pymupdf_page_top_left_points",
                    "extraction_method": "t2203-yt428mj-tax-table-page89-v1",
                    "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
                    "evidence": {"localized_heading": heading, "localized_branch_heading": branches[occurrence],
                                 "localized_row_description": descriptions[step], "printed_step": step,
                                 "cell_rule_y": bottom, "cell_x": [x0, right], "decimal_divider_x": divider},
                })
        if len(out) != 20:
            raise ValueError("T2203 YT428MJ tax table must yield 20 writable cells")
        return out


def _extract_t2203_nss11mj_page34_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map the Nova Scotia tuition and education schedule on PDF page 34."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NS(S11)MJ extraction requires an official language")
    labels = {
        "en": {
            "title": "Schedule NS(S11)MJ", "1": "Unused tuition and education amounts",
            "2": "Enter the amount from line 8 of your federal Schedule 11",
            "3in": "Number of months from line 32010 of your federal Schedule 11",
            "3": "Education amount for 2025: line 32010 months multiplied by $60",
            "4in": "Number of months from line 32020 of your federal Schedule 11",
            "4": "Education amount for 2025: line 32020 months multiplied by $200",
            "5a": "Add lines 2 to 4", "5b": "Total 2025 tuition and education amounts",
            "6": "Total available tuition and education amounts: line 1 plus line 5",
            "7in": "Amount from line 8 of Form NS428MJ in Part 4 of Form T2203",
            "7": "Student taxable income amount for line 7",
            "8": "Amount from subtotal (S11)MJ in the NS column in Part 3 of Form T2203",
            "9": "Line 7 minus line 8", "10": "Unused tuition and education amounts claimed for 2025",
            "11": "Line 9 minus line 10", "12": "2025 tuition and education amounts you are claiming",
            "13": "Nova Scotia tuition and education amounts claimed by the student for 2025",
            "14": "Amount from line 5 above (maximum $5,000)",
            "15": "Amount from line 12 above",
            "16": "Unused provincial tuition and education amounts available to transfer",
            "17": "Nova Scotia tuition and education amounts transferred",
        },
        "fr": {
            "title": "Annexe NS(S11)MJ", "1": "Montants inutilisés des frais de scolarité",
            "2": "Inscrivez le montant de la ligne 8 de votre annexe 11 fédérale",
            "3in": "Nombre de mois de la ligne 32010 de votre annexe 11 fédérale",
            "3": "Montant relatif aux études de 2025 : mois de la ligne 32010 multipliés par 60 $",
            "4in": "Nombre de mois de la ligne 32020 de votre annexe 11 fédérale",
            "4": "Montant relatif aux études de 2025 : mois de la ligne 32020 multipliés par 200 $",
            "5a": "Additionnez les lignes 2 à 4", "5b": "Total des frais de scolarité et du montant relatif aux études pour 2025",
            "6": "Total disponible des frais de scolarité et du montant relatif aux études : ligne 1 plus ligne 5",
            "7in": "Montant de la ligne 8 du formulaire NS428MJ de la partie 4 du formulaire T2203",
            "7": "Montant du revenu imposable de l'étudiant pour la ligne 7",
            "8": "Montant du total partiel (S11)MJ selon la colonne NS de la partie 3 du formulaire T2203",
            "9": "Ligne 7 moins ligne 8", "10": "Montants inutilisés des frais de scolarité demandés en 2025",
            "11": "Ligne 9 moins ligne 10", "12": "Frais de scolarité et montant relatif aux études de 2025 que vous demandez",
            "13": "Frais de scolarité et montant relatif aux études de la Nouvelle-Écosse demandés par l'étudiant pour 2025",
            "14": "Montant de la ligne 5 ci-dessus (maximum 5 000 $)",
            "15": "Montant de la ligne 12 ci-dessus",
            "16": "Frais de scolarité et montant relatif aux études provinciaux inutilisés disponibles à transférer",
            "17": "Frais de scolarité et montant relatif aux études de la Nouvelle-Écosse transférés",
        },
    }[language]
    # Printed line, occurrence, type, cell bounds EN / FR, divider, marker x/y,
    # operator at left, and localized description key.
    specs = [
        ("1",0,"decimal",488.75,570.25,207,231,222,243,552,576,221.96,False,"1"),
        ("2",0,"decimal",389.75,471.25,231,243,243,255,453,477,233.96,False,"2"),
        ("3",0,"integer",284.75,312.25,291,303,315,327,None,477,293.96,False,"3in"),
        ("3",1,"decimal",389.75,471.25,291,303,315,327,453,477,293.96,True,"3"),
        ("4",0,"integer",284.75,312.25,303,315,327,339,None,477,305.96,False,"4in"),
        ("4",1,"decimal",389.75,471.25,303,315,327,339,453,477,305.96,True,"4"),
        ("5",0,"decimal",389.75,471.25,315,327,351,363,453,576,317.96,True,"5a"),
        ("5",1,"decimal",488.75,570.25,315,327,351,363,552,576,317.96,True,"5b"),
        ("6",0,"decimal",488.75,570.25,327,339,363,375,552,576,329.96,True,"6"),
        ("7",0,"decimal",230.75,312.25,378,390,411,423,291,477,380.96,False,"7in"),
        ("7",1,"decimal",389.75,471.25,378,390,411,423,453,477,380.96,False,"7"),
        ("8",0,"decimal",389.75,471.25,390,402,435,447,453,477,392.96,True,"8"),
        ("9",0,"decimal",389.75,471.25,402,414,447,459,453,477,404.96,True,"9"),
        ("10",0,"decimal",488.75,570.25,426,438,480,492,552,576,428.96,True,"10"),
        ("11",0,"decimal",389.75,471.25,438,450,492,504,453,477,440.96,True,"11"),
        ("12",0,"decimal",488.75,570.25,450,474,504,528,552,576,464.96,True,"12"),
        ("13",0,"decimal",488.75,570.50,474,498,528,552,552,576,488.96,True,"13"),
        ("14",0,"decimal",488.75,570.25,537,549,594,606,552,576,539.96,False,"14"),
        ("15",0,"decimal",488.75,570.25,549,561,606,618,552,576,551.96,True,"15"),
        ("16",0,"decimal",488.75,570.25,561,585,618,642,552,576,575.96,True,"16"),
        ("17",0,"decimal",488.75,570.25,600,624,657,681,552,576,614.96,False,"17"),
    ]
    with pdfplumber.open(BytesIO(pdf_bytes)) as doc:
        if len(doc.pages) <= 33:
            raise ValueError("T2203 NS(S11)MJ page 34 is missing")
        page = doc.pages[33]
        words = page.extract_words(x_tolerance=1.5, y_tolerance=3)
        text = " ".join(word["text"] for word in words)
        required = [labels["title"], labels["3in"], "58600", "58560",
                    "30,507" if language == "en" else "30 507",
                    "8.79%" if language == "en" else "8,79 %"]
        if not _localized_label_tokens_present(required, text):
            raise ValueError("T2203 NS(S11)MJ page-34 localized content does not match")
        horizontal, vertical = [], []
        for edge in page.edges:
            x0, x1 = float(edge["x0"]), float(edge["x1"])
            y0, y1 = float(edge["top"]), float(edge["bottom"])
            if abs(y0-y1) < .1:
                horizontal.append((y0, *sorted((x0,x1))))
            elif abs(x0-x1) < .1:
                vertical.append((x0, *sorted((y0,y1))))
        candidates=[]
        for line,occ,value_type,left,right,et,eb,ft,fb,divider,mx,my,operator,key in specs:
            top,bottom=(ft,fb) if language=="fr" else (et,eb)
            if language=="fr" and line=="7" and occ==0:
                divider=294
            marker_y=my+(12 if language=="fr" and line in {"1","2"} else
                        24 if language=="fr" and line in {"3","4"} else
                        36 if language=="fr" and line in {"5","6"} else
                        33 if language=="fr" and line=="7" else
                        45 if language=="fr" and line in {"8","9"} else
                        54 if language=="fr" and line in {"10","11","12","13"} else
                        57 if language=="fr" and line in {"14","15","16","17"} else 0)
            marker=[w for w in words if w["text"]==line and abs(w["x0"]-mx)<1 and abs(w["top"]-marker_y)<1.5]
            if len(marker)!=1:
                raise ValueError(f"T2203 NS(S11)MJ line {line} marker is not unique")
            x0=left+(12 if operator else 0)
            covered=max((r for y,l,r in horizontal if abs(y-bottom)<.3 and l<=right+.8 and r>=x0-.8),default=0)
            has_divider=(divider is None or any(abs(x-divider)<.4 and y0-.3<=top and y1+.3>=bottom for x,y0,y1 in vertical))
            if covered<right-.8 or not has_divider:
                raise ValueError(f"T2203 NS(S11)MJ line {line} occurrence {occ} cell geometry is missing")
            fid=f"T2203:{edition_id}:nss11mj:line:{line}:{occ}:{value_type}"
            candidates.append({"field_id":fid,"page_index":33,"identifier_kind":"line",
                "printed_identifier":line,"occurrence":occ,"value_type":value_type,
                "description":labels[key],"bbox":[x0+.5,top+.5,right-.5,bottom-.5],
                "label_bbox":[float(marker[0]["x0"]),float(marker[0]["top"]),float(marker[0]["x1"]),float(marker[0]["bottom"])],
                "decimal_divider_x":divider,
                "coordinate_space":"pymupdf_page_top_left_points","extraction_method":"t2203-nss11mj-page34-v1",
                "status":"geometry_candidate_review_required","evidence":{"form_section":"Schedule NS(S11)MJ",
                "printed_line":line,"occurrence":occ,"localized_source_text":labels[key],
                "cell_x":[left,right],"cell_y":[top,bottom],"decimal_divider_x":divider,
                "fixed_constants":{"3":"$60 per month","4":"$200 per month","7":"$30,507 and 8.79%",
                    "14":"$5,000 maximum"}.get(line),"operator_excluded":operator}})
    if len(candidates)!=21:
        raise ValueError("T2203 NS(S11)MJ page 34 must yield 21 fields")
    return candidates


def _extract_t2203_ns428mj_page35_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map writable inputs and results in the NS428MJ worksheet on PDF page 35."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NS428MJ page-35 extraction requires an official language")
    labels = {
        "en": {
            "title": "Worksheet NS428MJ",
            "age2": "Amount from line 23600 of your return",
            "age4": 'Line 2 minus line 3 (if negative, enter "0")',
            "age6": "Line 4 multiplied by the percentage from line 5",
            "age7": 'Line 1 minus line 6 (if negative, enter "0")',
            "spouse2": "Enter whichever is more: $874 or your spouse's or common-law partner's net income from line 23600 of their return",
            "dep2": "Enter whichever is more: $874 or your dependant's net income from line 23600 of their return",
            "dep3": 'Line 1 minus line 2 (if negative, enter "0")',
            "dep4": "Amount claimed for this dependant on line 58160",
            "dep5": 'Allowable amount for this dependant: line 3 minus line 4 (if negative, enter "0")',
            "total6": "Add the amounts from line 5 of columns 1, 2, and 3",
        },
        "fr": {
            "title": "Feuille de travail NS428MJ",
            "age2": "Montant de la ligne 23600 de votre déclaration",
            "age4": 'Ligne 2 moins ligne 3 (si négatif, inscrivez « 0 »)',
            "age6": "Ligne 4 multipliée par le pourcentage de la ligne 5",
            "age7": 'Ligne 1 moins ligne 6 (si négatif, inscrivez « 0 »)',
            "spouse2": "Inscrivez le montant le plus élevé : 874 $ ou le revenu net de votre époux ou conjoint de fait de la ligne 23600 de sa déclaration",
            "dep2": "Inscrivez le montant le plus élevé : 874 $ ou le revenu net de la personne à charge de la ligne 23600 de sa déclaration",
            "dep3": 'Ligne 1 moins ligne 2 (si négatif, inscrivez « 0 »)',
            "dep4": "Montant demandé pour cette personne à charge à la ligne 58160",
            "dep5": 'Montant admissible pour cette personne à charge : ligne 3 moins ligne 4 (si négatif, inscrivez « 0 »)',
            "total6": "Additionnez les montants de la ligne 5 des colonnes 1, 2 et 3",
        },
    }[language]
    # line, occurrence, description key, x bounds, EN y bounds, FR y bounds,
    # cents divider, printed marker x/y, and whether a left-side operator is excluded.
    specs: list[tuple[str, int, str, float, float, float, float, float, float, float | None, float, float, bool]] = [
        ("2",0,"age2",389.75,471.25,213,225,216,228,453,477,215.959 if language=="en" else 218.961,False),
        ("4",0,"age4",401.75,471.25,237,249,240,252,453,477,239.960 if language=="en" else 242.959,True),
        ("6",0,"age6",401.75,471.25,261,273,264,276,453,576,263.961 if language=="en" else 266.960,True),
        ("7",0,"age7",500.75,570.25,273,297,276,300,552,576,287.959 if language=="en" else 290.958,True),
        ("2",0,"spouse2",389.75,471.25,342,366,345,369,453,477,356.960 if language=="en" else 359.959,True),
        ("3",0,"dep3",401.75,471.50,366,390,369,393,453,477,380.961 if language=="en" else 383.960,True),
        ("2",0,"dep2",389.75,471.25,435,459,438,462,453,477,449.959 if language=="en" else 452.958,True),
        ("3",0,"dep3",401.75,471.50,459,483,462,486,453,477,473.960 if language=="en" else 476.959,True),
    ]
    # The three repeated dependant columns each carry lines 2–5.
    col_specs = ((290.75,372.25,354,1),(389.75,471.25,453,2),(488.75,570.25,552,3))
    for col,(left,right,divider,occ) in enumerate(col_specs):
        for line,key,ey0,ey1,fy0,fy1,my,op in (
            ("2","dep2",561,573,564,588,563.958 if language=="en" else 578.966,True),
            ("3","dep3",573,597,588,612,587.961 if language=="en" else 602.960,True),
            ("4","dep4",597,621,612,636,611.964 if language=="en" else 626.963,True),
            ("5","dep5",621,645,636,660,635.958 if language=="en" else 650.966,True),
        ):
            # Line markers are printed once at the far right of the three-column grid.
            specs.append((line,occ,key,left,right,ey0,ey1,fy0,fy1,divider,576,my,op))
    specs.append(("6",0,"total6",500.75,570.25,648,672,663,687,552,576,
                  662.958 if language=="en" else 677.966,True))
    with pdfplumber.open(BytesIO(pdf_bytes)) as doc:
        if len(doc.pages) <= 34:
            raise ValueError("T2203 NS428MJ worksheet page 35 is missing")
        page = doc.pages[34]
        words = page.extract_words(x_tolerance=1.5, y_tolerance=3)
        text = " ".join(word["text"] for word in words)
        required = [labels[key] for key in ("title", "age2", "spouse2", "dep4")]
        required.extend(["58080", "58120", "58160", "58200"])
        if not _localized_label_tokens_present(required, text):
            raise ValueError("T2203 NS428MJ page-35 localized content does not match")
        horizontal: list[tuple[float,float,float]] = []
        vertical: list[tuple[float,float,float]] = []
        for edge in page.edges:
            x0, x1 = float(edge["x0"]), float(edge["x1"])
            y0, y1 = float(edge["top"]), float(edge["bottom"])
            if abs(y0-y1) < .1:
                horizontal.append((y0,*sorted((x0,x1))))
            elif abs(x0-x1) < .1:
                vertical.append((x0,*sorted((y0,y1))))
        candidates=[]
        for spec_index,(line,occ,key,left,right,et,eb,ft,fb,divider,mx,my,operator) in enumerate(specs):
            group=("age" if spec_index<4 else "spouse" if spec_index<6 else
                   "eligible" if spec_index<8 else f"dependant{occ}" if spec_index<20 else "dependant-total")
            top,bottom=(ft,fb) if language=="fr" else (et,eb)
            marker=[w for w in words if w["text"]==line and abs(w["x0"]-mx)<1 and abs(w["top"]-my)<1.5]
            if len(marker)!=1:
                raise ValueError(f"T2203 NS428MJ line {line} occurrence {occ} marker is not unique")
            x0=left+(12 if operator else 0)
            covered=max((r for y,l,r in horizontal if abs(y-bottom)<.35 and l<=right+.8 and r>=x0-.8),default=0)
            has_divider=any(abs(x-divider)<.5 and y0-.4<=top and y1+.4>=bottom for x,y0,y1 in vertical)
            if covered<right-.8 or not has_divider:
                raise ValueError(f"T2203 NS428MJ line {line} occurrence {occ} cell geometry is missing")
            semantic_occ=(4 if group=="spouse" else 5 if group=="eligible" else
                          1 if group=="dependant-total" else occ)
            fid=f"T2203:{edition_id}:ns428mj-page35:{group}:line:{line}:{semantic_occ}:decimal"
            description=labels[key]
            candidates.append({"field_id":fid,"page_index":34,"identifier_kind":"line",
                "printed_identifier":line,"occurrence":semantic_occ,"value_type":"decimal","description":description,
                "bbox":[x0+.5,top+.5,right-.5,bottom-.5],"label_bbox":[float(marker[0]["x0"]),float(marker[0]["top"]),float(marker[0]["x1"]),float(marker[0]["bottom"])],
                "decimal_divider_x":divider,"coordinate_space":"pymupdf_page_top_left_points",
                "extraction_method":"t2203-ns428mj-page35-v1","status":"geometry_candidate_review_required",
                "evidence":{"form_section":"Worksheet NS428MJ","printed_line":line,"occurrence":occ,
                    "localized_source_text":description,"cell_x":[left,right],"cell_y":[top,bottom],
                    "decimal_divider_x":divider,"operator_excluded":operator,"worksheet_group":group,
                    "jurisdiction_heading":"Nova Scotia (NS)" if language=="en" else "Nouvelle-Écosse (NS)"}})
    if len(candidates)!=21:
        raise ValueError("T2203 NS428MJ page 35 must yield 21 writable fields")
    return candidates


def _extract_t2203_nb428mj_page43_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map the NB428MJ age, dependant, and infirm-dependant worksheet on page 43."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NB428MJ page-43 extraction requires an official language")
    labels = ({
        "title": "Worksheet NB428MJ", "age2": "Amount from line 23600 of your return",
        "age4": 'Line 2 minus line 3 (if negative, enter "0")',
        "age6": "Line 4 multiplied by the percentage from line 5",
        "age7": 'Line 1 minus line 6 (if negative, enter "0")',
        "spouse2": "Your spouse's or common-law partner's net income from line 23600 of their return",
        "eligible2": "Your eligible dependant's net income from line 23600 of their return",
        "line3": 'Line 1 minus line 2 (if negative, enter "0")',
        "infirm2": "Dependant's net income from line 23600 of their return",
        "infirm4": "Amount claimed for this dependant on line 58160",
        "infirm5": 'Allowable amount for this dependant: line 3 minus line 4 (if negative, enter "0")',
        "total6": "Add the amounts from line 5 of columns 1, 2, and 3",
    } if language == "en" else {
        "title": "Feuille de travail NB428MJ", "age2": "Montant de la ligne 23600 de votre déclaration",
        "age4": 'Ligne 2 moins ligne 3 (si négatif, inscrivez « 0 »)',
        "age6": "Ligne 4 multipliée par le pourcentage de la ligne 5",
        "age7": 'Ligne 1 moins ligne 6 (si négatif, inscrivez « 0 »)',
        "spouse2": "Revenu net de votre époux ou conjoint de fait selon la ligne 23600 de sa déclaration",
        "eligible2": "Revenu net de la personne à charge admissible selon la ligne 23600 de sa déclaration",
        "line3": 'Ligne 1 moins ligne 2 (si négatif, inscrivez « 0 »)',
        "infirm2": "Revenu net de la personne à charge de la ligne 23600 de sa déclaration",
        "infirm4": "Montant demandé pour cette personne à charge à la ligne 58160",
        "infirm5": 'Montant admissible pour cette personne à charge : ligne 3 moins ligne 4 (si négatif, inscrivez « 0 »)',
        "total6": "Additionnez les montants de la ligne 5 des colonnes 1, 2 et 3",
    })
    # (line, occurrence, description, box, EN top/bottom, FR top/bottom,
    # cents divider, printed marker x/y, printed operator to exclude)
    specs = [
        ("2",0,"age2",389.75,471.25,201,213,201,213,453,477,203.96,False,"age"),
        ("4",0,"age4",401.75,471.25,225,237,225,237,453,477,227.96,True,"age"),
        ("6",0,"age6",401.75,471.25,249,261,249,261,453,576,251.96,True,"age"),
        ("7",0,"age7",500.75,570.25,261,285,261,285,552,576,275.96,True,"age"),
        ("2",0,"spouse2",488.75,570.25,336,348,336,348,552,576,338.96,True,"spouse"),
        ("3",0,"line3",500.75,570.25,348,372,348,372,552,576,362.96,True,"spouse"),
        ("2",0,"eligible2",488.75,570.25,423,435,423,435,552,576,425.96,True,"eligible"),
        ("3",0,"line3",500.75,570.25,435,459,435,459,552,576,449.96,True,"eligible"),
    ]
    for occurrence, (left,right,divider) in enumerate(((290.75,372.25,354.),(389.75,471.25,453.),(488.75,570.25,552.)), 1):
        for line,key,ey0,ey1,fy0,fy1,mark_y,operator in (
            ("2","infirm2",543,555,555,567,545.96,True),
            ("3","line3",555,579,567,591,569.96,True),
            ("4","infirm4",579,603,591,615,593.96,True),
            ("5","infirm5",603,627,615,639,617.96,True),
        ):
            specs.append((line,occurrence,key,left,right,ey0,ey1,fy0,fy1,divider,576,mark_y,operator,f"infirm{occurrence}"))
    specs.append(("6",0,"total6",488.75,570.25,627,651,639,663,552,576,641.96,True,"infirm-total"))
    with pdfplumber.open(BytesIO(pdf_bytes)) as doc:
        if len(doc.pages) <= 42:
            raise ValueError("T2203 NB428MJ worksheet page 43 is missing")
        page = doc.pages[42]
        words = page.extract_words(x_tolerance=1.5, y_tolerance=3)
        text = " ".join(word["text"] for word in words)
        required = [labels[key] for key in ("title", "age2", "spouse2", "eligible2", "infirm4")]
        required.extend(["58080", "58120", "58160", "58200"])
        if not _localized_label_tokens_present(required, text):
            raise ValueError("T2203 NB428MJ page-43 localized content does not match")
        horizontal: list[tuple[float,float,float]] = []
        vertical: list[tuple[float,float,float]] = []
        for edge in page.edges:
            x0,x1=float(edge["x0"]),float(edge["x1"])
            y0,y1=float(edge["top"]),float(edge["bottom"])
            if abs(y0-y1)<.1: horizontal.append((y0,*sorted((x0,x1))))
            elif abs(x0-x1)<.1: vertical.append((x0,*sorted((y0,y1))))
        fields=[]
        for line,occ,key,left,right,et,eb,ft,fb,divider,mx,my,operator,group in specs:
            top,bottom=(ft,fb) if language=="fr" else (et,eb)
            expected_y=my+(12 if language=="fr" and group.startswith("infirm") else 0)
            markers=[w for w in words if w["text"]==line and abs(w["x0"]-mx)<1 and abs(w["top"]-expected_y)<1.5]
            if len(markers)!=1:
                raise ValueError(f"T2203 NB428MJ page-43 line {line} occurrence {occ} marker is not unique")
            x0=left+(12 if operator else 0)
            covered=max((r for y,l,r in horizontal if abs(y-bottom)<.4 and l<=right+.8 and r>=x0-.8),default=0.)
            if covered<right-.8 or not any(abs(x-divider)<.6 and y0-.4<=top and y1+.5>=bottom for x,y0,y1 in vertical):
                raise ValueError(f"T2203 NB428MJ page-43 line {line} occurrence {occ} cell geometry is missing")
            semantic_occ=(4 if group=="spouse" else 5 if group=="eligible" else occ)
            fid=f"T2203:{edition_id}:nb428mj-page43:{group}:line:{line}:{semantic_occ}:decimal"
            description=labels[key]
            fields.append({"field_id":fid,"identifier_kind":"line","printed_identifier":line,
                "section_id":group,"occurrence":semantic_occ,"value_type":"decimal","description":description,
                "page_index":42,"bbox":[x0+.5,top+.5,right-.5,bottom-.5],"label_bbox":[float(markers[0]["x0"]),float(markers[0]["top"]),float(markers[0]["x1"]),float(markers[0]["bottom"])],
                "coordinate_space":"pymupdf_page_top_left_points","extraction_method":"t2203-nb428mj-page43-v1",
                "status":"geometry_candidate_review_required","decimal_divider_x":divider,
                "evidence":{"form_section":"Worksheet NB428MJ","printed_line":line,"occurrence":occ,
                    "localized_source_text":description,"cell_x":[left,right],"cell_y":[top,bottom],
                    "decimal_divider_x":divider,"operator_excluded":operator,"worksheet_group":group,
                    "jurisdiction_heading":"New Brunswick (NB)" if language=="en" else "Nouveau-Brunswick (NB)"}})
    if len(fields)!=21:
        raise ValueError("T2203 NB428MJ page 43 must yield 21 writable fields")
    return fields


def _extract_t2203_nl428_caregiver_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str, *, jurisdiction: str = "NL",
) -> list[dict[str, Any]]:
    """Extract the repeated dependant cells for the NL or PE line-58400 worksheet."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 caregiver worksheet extraction requires an official language")
    if jurisdiction not in {"NL", "PE", "NS", "NB", "MB", "NU"}:
        raise ValueError("T2203 caregiver worksheet supports NL, PE, NS, NB, MB, and NU jurisdictions")
    heading="Line 58400 – Caregiver amount" if language=="en" else "Ligne 58400 – Montant pour aidants naturels"
    row_text=("Dependant's net income from line 23600 of their return" if language=="en" else
              "Revenu net de la personne à charge de la ligne 23600 de sa déclaration" if jurisdiction=="NB" else
              "Revenu net de la personne à charge selon la ligne 23600 de sa déclaration")
    page_index={"NL":19,"PE":27,"NS":35,"NB":43,"MB":63,"NU":104}[jurisdiction]
    with pdfplumber.open(BytesIO(pdf_bytes)) as doc:
        if len(doc.pages)<=page_index: raise ValueError("T2203 caregiver worksheet page is missing")
        page=doc.pages[page_index]
        words=page.extract_words(x_tolerance=1.5,y_tolerance=3)
        text=" ".join(word["text"] for word in words)
        if not _localized_label_tokens_present([heading,row_text,"58400"],text):
            raise ValueError("T2203 caregiver worksheet localized text does not match")
        shift=(12. if jurisdiction in {"NL","NB","MB","NU"} else 15.) if language=="fr" else 0.
        columns=(((302.75,372.25,354.),(401.75,471.25,453.),(500.75,570.25,552.))
                 if jurisdiction=="MB" else
                 ((302.8,372.3,354.),(401.8,471.3,453.),(500.8,570.5,552.)))
        specs=[]
        row_bottoms=((2,105.),(3,129.),(4,153.),(5,177.)) if jurisdiction=="MB" else (
            ((2,108.),(3,132.),(4,156.),(5,180.)) if jurisdiction=="NU" else
            ((2,111.),(3,135.),(4,159.),(5,183.)))
        for occ,(x0,x1,divider) in enumerate(columns):
            for step,bottom in row_bottoms:
                if jurisdiction=="PE": bottom-=3.
                elif jurisdiction=="NS": bottom-=6.
                specs.append((step,occ,x0,x1,divider,bottom+shift))
        total_bottom=(204. if jurisdiction=="MB" else 207. if jurisdiction in {"NB","NU"} else 210.)-(6. if jurisdiction in {"PE","NS"} else 0.)
        total_x0,total_x1,total_divider=columns[2]
        total_shift=(12. if language=="fr" else 0.) if jurisdiction=="NU" else shift
        specs.append((6,0,total_x0,total_x1,total_divider,total_bottom+total_shift))
        horizontal=[]; vertical=[]
        for edge in page.edges:
            x0,x1=float(edge["x0"]),float(edge["x1"])
            y0,y1=float(edge["top"]),float(edge["bottom"])
            if abs(y0-y1)<.1: horizontal.append((y0,*sorted((x0,x1))))
            elif abs(x0-x1)<.1: vertical.append((x0,*sorted((y0,y1))))
        out=[]
        for step,occ,x0,x1,divider,bottom in specs:
            marker_x=(579.5 if language=="fr" else 576.) if jurisdiction=="NL" else 576.
            markers=[w for w in words if w["text"]==str(step) and abs(w["x0"]-marker_x)<.8 and abs(w["top"]-(bottom-9))<5.]
            if len(markers)!=1: raise ValueError(f"T2203 caregiver line 58400 step {step}, column {occ+1} marker is not unique")
            top=bottom-12.; covered=x0
            for left,right in sorted((l,r) for y,l,r in horizontal if abs(y-bottom)<.2 and r>=x0-.7 and l<=x1+.7):
                if left>covered+.8: break
                covered=max(covered,right)
            if covered<x1-.7 or not any(abs(x-divider)<.2 and y0-.2<=top and y1+1.2>=bottom for x,y0,y1 in vertical):
                raise ValueError(f"T2203 caregiver line 58400 step {step}, column {occ+1} geometry is missing")
            out.append({"field_id":f"T2203:{edition_id}:{jurisdiction.lower()}428mj-worksheet:58400:step:{step}:{occ}:decimal",
                "identifier_kind":"worksheet_step","printed_identifier":str(step),"section_id":"58400",
                "occurrence":occ,"value_type":"decimal",
                "description":f"{jurisdiction}428MJ caregiver worksheet, line 58400, step {step}, dependant {occ+1}.",
                "page_index":page_index,"bbox":[x0+.5,top+.5,x1-.5,bottom-.5],
                "label_bbox":[float(markers[0]["x0"]),float(markers[0]["top"]),float(markers[0]["x1"]),float(markers[0]["bottom"])],
                "coordinate_space":"pymupdf_page_top_left_points",
                "extraction_method":f"t2203-{jurisdiction.lower()}428mj-caregiver-v1",
                "status":"geometry_candidate_review_required","decimal_divider_x":divider,
                "evidence":{"section_line":"58400","worksheet_step":str(step),"occurrence":occ,
                    "localized_row_text":row_text,"cell_rule_y":bottom,"cell_x":[x0,x1],
                    "decimal_divider_x":divider,"fixed_base_amount_excluded":step==1}})
        if len(out)!=13: raise ValueError("T2203 caregiver worksheet must yield 13 reviewed cells")
        return out


def _extract_t2203_nl428_disability_self_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str, *, jurisdiction: str = "NL",
) -> list[dict[str, Any]]:
    """Extract the writable disability-for-self calculation cells for line 58440."""
    if language not in {"en","fr"}: raise ValueError("T2203 disability worksheet requires an official language")
    if jurisdiction not in {"NL","PE","NS","NB","ON","BC","NU"}: raise ValueError("T2203 disability worksheet supports NL, PE, NS, NB, ON, BC, and NU")
    heading=("Line 58440 – Disability amount for self" if language=="en" else
             "Ligne 58440 – Montant pour personnes handicapées pour soi-même")
    with pdfplumber.open(BytesIO(pdf_bytes)) as doc:
        page_index={"NL":19,"PE":27,"NS":35,"NB":43,"ON":52,"BC":86,"NU":104}[jurisdiction]
        if len(doc.pages)<=page_index: raise ValueError("T2203 disability worksheet page is missing")
        page=doc.pages[page_index]; words=page.extract_words(x_tolerance=1.5,y_tolerance=3); text=" ".join(w["text"] for w in words)
        if not _localized_label_tokens_present([heading, "December 31, 2025" if language=="en" else "31 décembre 2025"], text):
            raise ValueError("T2203 disability-for-self localized text does not match")
        shift=18. if language=="fr" else 0.
        specs=([
            ("3",0,290.8,372.3,354.,282.,306.,378.),
            ("5",0,302.8,372.3,354.,318.,330.,477.),
            ("6",0,401.8,471.3,453.,330.,342.,576.),
            ("7",0,500.8,570.5,552.,342.,366.,576.),
        ] if jurisdiction=="NU" else [
            ("3",0,290.8,372.3,354.,108.,120.,378.),
            ("5",0,302.8,372.3,354.,132.,144.,477.),
            ("6",0,401.8,471.3,453.,144.,156.,576.),
            ("7",0,500.8,570.5,552.,156.,180.,576.),
        ] if jurisdiction=="BC" else [
            ("3",0,290.8,372.3,354.,90.,114.,378.),
            ("5",0,401.8,471.3,453.,126.,138.,477.),
            ("6",0,500.8,570.5,552.,138.,150.,576.),
            ("7",0,500.8,570.5,552.,150.,174.,576.),
        ] if jurisdiction=="ON" else [
            ("3",0,290.8,372.3,354.,285.,309.,378.),
            ("5",0,302.8,372.3,354.,321.,333.,477.),
            ("6",0,401.8,471.3,453.,333.,345.,576.),
            ("7",0,500.8,570.5,552.,345.,369.,576.),
        ] if jurisdiction=="NB" else [
            ("3",0,290.8,372.3,354.,273.,297.,378.),
            ("5",0,302.8,372.3,354.,309.,321.,477.),
            ("6",0,401.8,471.3,453.,321.,333.,576.),
            ("7",0,500.8,570.5,552.,333.,357.,576.),
        ] if jurisdiction=="NS" else [
            ("3",0,290.8,372.3,354.,282.,306.,381.5),
            ("5",0,302.8,372.3,354.,318.,330.,480.5),
            ("6",0,401.8,471.3,453.,330.,342.,579.5),
            ("7",0,500.8,570.5,552.,342.,366.,579.5),
        ])
        horizontal=[];vertical=[]
        for edge in page.edges:
            x0,x1=float(edge["x0"]),float(edge["x1"]); y0,y1=float(edge["top"]),float(edge["bottom"])
            if abs(y0-y1)<.1: horizontal.append((y0,*sorted((x0,x1))))
            elif abs(x0-x1)<.1: vertical.append((x0,*sorted((y0,y1))))
        out=[]
        for step,occ,x0,x1,divider,base_top,base_bottom,marker_x in specs:
            if language != "fr":
                row_shift=0.
            elif jurisdiction == "ON":
                row_shift=12. if step!="3" else 0.
            elif jurisdiction == "BC":
                row_shift={"3":-6., "5":6., "6":6., "7":6.}[step]
            elif jurisdiction == "NB":
                row_shift=12. if step=="3" else 24.
            elif jurisdiction in {"NL","NS"}:
                row_shift=18. if step=="3" else 30.
            else:
                row_shift=12. if step=="3" else 24.
            top,bottom=base_top+row_shift,base_bottom+row_shift
            if jurisdiction in {"PE","NS","NB","ON"}:
                marker_x={"3":378.,"5":477.,"6":576.,"7":576.}[step]
            if jurisdiction=="ON":
                marker_y={"3":105.,"5":129.,"6":141.,"7":165.}[step]
                if language=="fr" and step!="3": marker_y+=12.
            else:
                marker_y=bottom-9.
            markers=[w for w in words if w["text"]==step and abs(w["x0"]-marker_x)<.8 and abs(w["top"]-marker_y)<6.]
            if len(markers)!=1: raise ValueError(f"T2203 line 58440 step {step} marker is not unique")
            covered=x0
            for left,right in sorted((l,r) for y,l,r in horizontal if abs(y-bottom)<.2 and r>=x0-.7 and l<=x1+.7):
                if left>covered+.8: break
                covered=max(covered,right)
            if covered<x1-.7 or not any(abs(x-divider)<.2 and y0-.2<=top and y1+1.2>=bottom for x,y0,y1 in vertical):
                raise ValueError(f"T2203 line 58440 step {step} cell geometry is missing")
            description=("Disability amount for self" if language=="en" else "Montant pour personnes handicapées pour soi-même")
            out.append({"field_id":f"T2203:{edition_id}:{jurisdiction.lower()}428mj-worksheet:58440:step:{step}:0:decimal",
                "identifier_kind":"worksheet_step","printed_identifier":step,"section_id":"58440",
                "occurrence":0,"value_type":"decimal","description":(
                f"{jurisdiction}428MJ disability worksheet, line 58440, step {step}: {description}." if language=="en" else
                    f"Feuille de travail d'invalidité {jurisdiction}428MJ, ligne 58440, étape {step} : {description}."),
                "page_index":page_index,"bbox":[x0+.5,top+.5,x1-.5,bottom-.5],"label_bbox":[float(markers[0]["x0"]),float(markers[0]["top"]),float(markers[0]["x1"]),float(markers[0]["bottom"])],
                "coordinate_space":"pymupdf_page_top_left_points","extraction_method":f"t2203-{jurisdiction.lower()}428mj-disability-self-v1",
                "status":"geometry_candidate_review_required","decimal_divider_x":divider,
                "evidence":{"section_line":"58440","worksheet_step":step,"localized_heading":heading,
                    "cell_rule_y":bottom,"cell_x":[x0,x1],"decimal_divider_x":divider}})
        if len(out)!=4: raise ValueError("T2203 line 58440 must yield four writable cells")
        return out


def _extract_t2203_nl428_disability_transfer_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str, *, jurisdiction: str = "NL",
) -> list[dict[str, Any]]:
    """Extract the writable repeated-dependant calculation cells for line 58480."""
    if language not in {"en","fr"}: raise ValueError("T2203 disability-transfer worksheet requires an official language")
    if jurisdiction not in {"NL","PE","NS","NB","BC","NU"}: raise ValueError("T2203 disability-transfer worksheet supports NL, PE, NS, NB, BC, and NU")
    heading=("Line 58480 – Disability amount transferred from a dependant" if language=="en" else
             "Ligne 58480 – Montant pour personnes handicapées transféré d'une personne à charge")
    step3_text=("Total child care and attendant care expenses for this dependant claimed by you or another person" if language=="en" else
                "Total des frais de garde d'enfants et de préposé aux soins pour cette personne à charge demandés par vous ou par une autre personne")
    with pdfplumber.open(BytesIO(pdf_bytes)) as doc:
        page_index={"NL":19,"PE":27,"NS":35,"NB":43,"BC":86,"NU":104}[jurisdiction]
        if len(doc.pages)<=page_index: raise ValueError("T2203 disability-transfer worksheet page is missing")
        page=doc.pages[page_index]; words=page.extract_words(x_tolerance=1.5,y_tolerance=3); text=" ".join(w["text"] for w in words)
        if not _localized_label_tokens_present([heading,step3_text],text):
            raise ValueError("T2203 disability-transfer localized source text does not match")
        # Store each writable printed row. Additional dependants use a separate sheet.
        specs=({
            "3":(290.8,372.3,354.,-15.,9.,378.),
            "5":(302.8,372.3,354.,-3.,9.,477.),
            "6":(401.8,471.3,453.,-3.,9.,576.),
            "7":(500.8,570.5,552.,-3.,9.,576.),
            "8":(500.8,570.5,552.,-3.,9.,576.),
            "9":(500.8,570.5,552.,-3.,9.,576.),
            "10":(500.8,570.5,552.,-3.,9.,576.),
            "11":(500.8,570.5,552.,-3.,9.,576.),
            "12":(500.8,570.5,552.,-15.,9.,576.),
        } if jurisdiction in {"BC","NU"} else {
            "3":(290.8,372.3,354.,-15.,9.,378.),
            "5":(302.8,372.3,354.,-3.,9.,477.),
            "6":(401.8,471.3,453.,-3.,9.,576.),
            "7":(500.8,570.5,552.,-3.,9.,576.),
            "8":(500.8,570.5,552.,-3.,9.,576.),
            "9":(500.8,570.5,552.,-3.,9.,576.),
            "10":(500.8,570.5,552.,-3.,9.,576.),
            "11":(500.8,570.5,552.,-3.,9.,576.),
            "12":(500.8,570.5,552.,-15.,9.,576.),
        } if jurisdiction=="NS" else {
            "3":(290.8,372.3,354.,-15.,9.,381.5),
            "5":(302.8,372.3,354.,-3.,9.,480.5),
            "6":(401.8,471.3,453.,-3.,9.,477. if language=="en" else 477.),
            "7":(500.8,570.5,552.,-3.,9.,576. if language=="en" else 579.5),
            "8":(500.8,570.5,552.,-3.,9.,576. if language=="en" else 579.5),
            "9":(500.8,570.5,552.,-3.,9.,576. if language=="en" else 579.5),
            "10":(500.8,570.5,552.,-3.,9.,576. if language=="en" else 577.),
            "11":(500.8,570.5,552.,-3.,9.,576. if language=="en" else 577.),
            "12":(500.8,570.5,552.,-15.,9.,576. if language=="en" else 577.),
        })
        marker_y=({"3":513.,"5":537.,"6":549.,"7":561.,"8":573.,"9":585.,"10":597.,"11":609.,"12":636.}
                  if jurisdiction=="NU" and language=="en" else
                  {"3":552.,"5":588.,"6":600.,"7":612.,"8":624.,"9":636.,"10":648.,"11":660.,"12":687.}
                  if jurisdiction=="NU" else
                  {"3":330.,"5":354.,"6":366.,"7":378.,"8":390.,"9":402.,"10":414.,"11":426.,"12":450.}
                  if jurisdiction=="BC" and language=="en" else
                  {"3":354.,"5":390.,"6":402.,"7":414.,"8":426.,"9":438.,"10":450.,"11":462.,"12":486.}
                  if jurisdiction=="BC" else
                  {"3":498.,"5":522.,"6":534.,"7":546.,"8":558.,"9":570.,"10":582.,"11":594.,"12":621.}
                  if jurisdiction=="NS" else
                  {"3":516.,"5":540.,"6":552.,"7":564.,"8":576.,"9":588.,"10":600.,"11":612.,"12":639.}
                  if language=="en" else
                  {"3":564.,"5":600.,"6":612.,"7":624.,"8":636.,"9":648.,"10":660.,"11":672.,"12":699.})
        if jurisdiction=="NB":
            marker_y["12"]=636. if language=="en" else 696.
        if jurisdiction=="PE":
            marker_y=({"3":513.,"5":537.,"6":549.,"7":561.,"8":573.,"9":585.,"10":597.,"11":609.,"12":633.}
                      if language=="en" else
                      {"3":555.,"5":591.,"6":603.,"7":615.,"8":627.,"9":639.,"10":651.,"11":663.,"12":687.})
        h=[];v=[]
        for edge in page.edges:
            x0,x1=float(edge["x0"]),float(edge["x1"]); y0,y1=float(edge["top"]),float(edge["bottom"])
            if abs(y0-y1)<.1:h.append((y0,*sorted((x0,x1))))
            elif abs(x0-x1)<.1:v.append((x0,*sorted((y0,y1))))
        out=[]
        marker_xs=({"3":378.,"5":477.,"6":576.,"7":576.,"8":576.,"9":576.,"10":576.,"11":576.,"12":576.}
                   if jurisdiction=="BC" else
                   {"3":378.,"5":477.,"6":576.,"7":576.,"8":576.,"9":576.,"10":576.,"11":576.,"12":576.}
                   if jurisdiction=="NS" else
                   {"3":381.5,"5":480.5,"6":579.5,"7":579.5,"8":579.5,"9":579.5,
                    "10":577.,"11":577.,"12":577.} if language=="fr" else
                   {"3":378.,"5":477.,"6":576.,"7":576.,"8":576.,"9":576.,
                    "10":576.,"11":576.,"12":576.})
        if jurisdiction in {"PE","NB","NU"}:
            marker_xs={step:({"3":378.,"5":477.,"6":576.,"7":576.,"8":576.,"9":576.,"10":576.,"11":576.,"12":576.}[step])
                         for step in specs}
        for step,(x0,x1,divider,top_offset,bottom_offset,_marker_x) in specs.items():
            y=marker_y[step]
            if jurisdiction=="NS" and language=="fr":
                y += 42. if step=="3" else 54.
            top=y+top_offset; bottom=y+bottom_offset
            marker_x=marker_xs[step]
            markers=[w for w in words if w["text"]==step and abs(w["x0"]-marker_x)<1.0 and abs(w["top"]-y)<.8]
            if len(markers)!=1: raise ValueError(f"T2203 line 58480 step {step} marker is not unique")
            covered=x0
            for left,right in sorted((l,r) for yy,l,r in h if abs(yy-bottom)<.2 and r>=x0-.7 and l<=x1+.7):
                if left>covered+.8:break
                covered=max(covered,right)
            if covered<x1-.7 or not any(abs(xx-divider)<.2 and y0-.2<=top and y1+1.2>=bottom for xx,y0,y1 in v):
                raise ValueError(f"T2203 line 58480 step {step} cell geometry is missing")
            title="Disability amount transferred from a dependant" if language=="en" else "Montant pour personnes handicapées transféré d'une personne à charge"
            out.append({"field_id":f"T2203:{edition_id}:{jurisdiction.lower()}428mj-worksheet:58480:step:{step}:0:decimal",
                "identifier_kind":"worksheet_step","printed_identifier":step,"section_id":"58480",
                "occurrence":0,"value_type":"decimal","description":f"{jurisdiction}428MJ disability-transfer worksheet, line 58480, step {step}: {title}.",
                "page_index":page_index,"bbox":[x0+.5,top+.5,x1-.5,bottom-.5],"label_bbox":[float(markers[0]["x0"]),float(markers[0]["top"]),float(markers[0]["x1"]),float(markers[0]["bottom"])],
                "coordinate_space":"pymupdf_page_top_left_points","extraction_method":f"t2203-{jurisdiction.lower()}428mj-disability-transfer-v1",
                "status":"geometry_candidate_review_required","decimal_divider_x":divider,
                "evidence":{"section_line":"58480","worksheet_step":step,"localized_heading":heading,
                    "repeated_occurrence":"additional dependants use a separate sheet","cell_rule_y":bottom,
                    "cell_x":[x0,x1],"decimal_divider_x":divider}})
        if len(out)!=9: raise ValueError("T2203 line 58480 must yield nine writable cells")
        return out


def _extract_t2203_nl428_medical_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str, *, jurisdiction: str = "NL",
) -> list[dict[str, Any]]:
    """Extract ME/FM and line-58729 worksheet cells for NL, PE, or NS."""
    if language not in {"en","fr"}: raise ValueError("T2203 medical worksheet requires an official language")
    if jurisdiction not in {"NL", "PE", "NS", "NB", "ON", "MB", "BC"}: raise ValueError("T2203 medical worksheet jurisdiction is unsupported")
    page_index = {"NL": 20, "PE": 28, "NS": 36, "NB": 44, "ON": 53, "MB": 64, "BC": 86}[jurisdiction]
    me_heading=(("Line ME – Allowable amount of medical expenses" if jurisdiction == "NL" else "Line ME – Allowable amount of medical expenses for self, spouse or common-law partner, and your dependent children born in 2008 or later") if language=="en" else
                ("Ligne FM – Montant admissible des frais médicaux" if jurisdiction == "NL" else "Ligne FM – Montant admissible des frais médicaux pour vous-même, votre époux ou conjoint de fait et vos enfants à charge nés en 2008 ou après"))
    dep_heading=("Line 58729 – Allowable amount of medical expenses for other dependants" if language=="en" else
                 "Ligne 58729 – Montant admissible des frais médicaux pour d'autres personnes à charge")
    with pdfplumber.open(BytesIO(pdf_bytes)) as doc:
        if len(doc.pages)<=page_index: raise ValueError("T2203 medical worksheet page is missing")
        page=doc.pages[page_index]; words=page.extract_words(x_tolerance=1.5,y_tolerance=3); text=" ".join(w["text"] for w in words)
        if not _localized_label_tokens_present(([me_heading] if jurisdiction != "ON" else [])+[dep_heading],text):
            raise ValueError("T2203 medical worksheet localized headings do not match")
        h=[];v=[]
        for edge in page.edges:
            x0,x1=float(edge["x0"]),float(edge["x1"]); y0,y1=float(edge["top"]),float(edge["bottom"])
            if abs(y0-y1)<.1:h.append((y0,*sorted((x0,x1))))
            elif abs(x0-x1)<.1:v.append((x0,*sorted((y0,y1))))
        # section, printed step, repeated column, x0/x1/divider, top/bottom, marker position.
        specs=[]
        if jurisdiction == "BC":
            me_rows = (("1",522.,534.),("2",534.,546.),("3",546.,570.)) if language == "en" else (("1",558.,570.),("2",570.,582.),("3",582.,606.))
        else:
            me_rows = () if jurisdiction == "ON" else (("1",54.,66.),("2",66.,78.),("3",78.,102.)) if jurisdiction == "MB" and language == "en" else (("1",66.,78.),("2",78.,90.),("3",90.,114.)) if jurisdiction == "MB" else (("1",66.,78.),("2",78.,90.),("3",90.,114.)) if jurisdiction in {"NL", "NB"} and language == "en" else (("1",69.,81.),("2",81.,93.),("3",93.,117.)) if jurisdiction == "NB" else (("1",66.,78.),("2",78.,90.),("3",90.,114.)) if jurisdiction == "NL" else (("1",60.,72.),("2",72.,84.),("3",84.,108.)) if jurisdiction == "NS" and language == "fr" else (("1",63.,75.),("2",75.,87.),("3",87.,111.))
        for step,top,bottom in me_rows:
            specs.append(("ME",step,0,500.8,570.5,552.,top,bottom,576.))
        col_specs=(((302.8,372.3,354.),(401.8,471.3,453.),(500.8,570.5,552.)) if jurisdiction == "NL" else
                   ((290.8,372.5,354.),(389.8,471.5,453.),(488.8,570.5,552.)) if jurisdiction in {"NS", "ON"} else
                   ((290.8,372.5,354.),(389.8,471.5,453.),(488.8,570.5,552.)) if jurisdiction in {"NB", "BC"} else
                   ((290.8,372.5,354.),(389.8,471.5,453.),(488.8,570.5,552.)) if jurisdiction == "MB" else
                   ((290.8,372.5,354.),(389.8,471.5,456. if language == "fr" else 453.),(488.8,570.5,552.)))
        shift=0. if jurisdiction in {"ON", "MB", "BC"} else 12. if language=="fr" and jurisdiction == "NB" else 9. if language=="fr" and jurisdiction != "NS" else 0.
        if jurisdiction == "BC":
            dep_rows = (("1",642.,654.),("2",654.,678.),("3",678.,690.)) if language == "en" else (("1",678.,690.),("2",690.,714.),("3",714.,726.))
        else:
            dep_rows = (("1",165.,177.),("2",177.,201.),("3",201.,213.)) if jurisdiction == "MB" and language == "en" else (("1",183.,195.),("2",195.,228.),("3",228.,240.)) if jurisdiction == "MB" else (("1",81.,93.),("2",93.,117.),("3",117.,141.)) if jurisdiction == "ON" and language == "en" else (("1",93.,105.),("2",105.,138.),("3",138.,162.)) if jurisdiction == "ON" else (("1",177.,189.),("2",189.,213.),("3",213.,225.)) if jurisdiction == "NS" else (("1",186.,198.),("2",198.,222.),("3",222.,234.)) if jurisdiction in {"NL", "NB"} else (("1",180.,192.),("2",192.,216.),("3",216.,228.))
        if jurisdiction == "NS" and language == "fr": dep_rows = (("1",174.,186.),("2",198.,222.),("3",222.,234.))
        for occ,(x0,x1,divider) in enumerate(col_specs):
            for step,top,bottom in dep_rows:
                row_shift=(3. if language == "fr" and jurisdiction == "NB" and step == "1" else
                           shift if step in {"2","3"} else 0.)
                cell_x0 = x0 + (12. if jurisdiction in {"PE", "NS", "NB", "ON", "MB", "BC"} and step in {"2", "3"} else 0.)
                specs.append(("58729",step,occ,cell_x0,x1,divider,top+row_shift,bottom+row_shift,576.))
        if jurisdiction == "BC":
            total_top,total_bottom = (690.,714.) if language == "en" else (726.,750.)
        else:
            total_top,total_bottom = ((165.,189.) if language == "fr" else (144.,168.)) if jurisdiction == "ON" else ((237.,261.) if language == "fr" else (228.,252.)) if jurisdiction == "NS" else ((246.,270.) if language == "fr" else (234.,258.)) if jurisdiction == "NB" else ((237.,261.) if jurisdiction == "NL" else ((243.,267.) if language == "fr" else (216.,240.)) if jurisdiction == "MB" else ((228.,252.) if language == "en" else (237.,261.)))
        if jurisdiction in {"NL"} and language == "fr": total_top += 9.; total_bottom += 9.
        total_x0=488.75 if jurisdiction=="MB" else 500.8
        specs.append(("58729","4",0,total_x0,570.5,552.,total_top,total_bottom,576.))
        out=[]
        for section,step,occ,x0,x1,divider,top,bottom,base_marker_x in specs:
            marker_x=579.5 if language=="fr" and jurisdiction=="NL" else base_marker_x
            if language=="fr" and jurisdiction=="NL" and section=="ME": marker_x=579.5
            marker_y=bottom-9
            if jurisdiction == "PE":
                    if section == "ME":
                        marker_y = top + (15. if step == "3" and language == "fr" else 12. if step == "3" else 3.)
                    else:
                        marker_y = top + (3. if step in {"1", "3"} else 15. if step == "2" else 12. if language == "en" else 15.)
            markers=[w for w in words if w["text"]==step and abs(w["x0"]-marker_x)<.8 and abs(w["top"]-marker_y)<.8]
            if len(markers)!=1: raise ValueError(f"T2203 medical line {section} step {step} column {occ+1} marker is not unique")
            covered=x0
            for left,right in sorted((l,r) for y,l,r in h if abs(y-bottom)<.2 and r>=x0-.7 and l<=x1+.7):
                if left>covered+.8:break
                covered=max(covered,right)
            if covered<x1-.7 or not any(abs(x-divider)<.2 and y0-.2<=top and y1+1.2>=bottom for x,y0,y1 in v):
                raise ValueError(f"T2203 medical line {section} step {step} column {occ+1} geometry is missing")
            text_desc=("Allowable Ontario medical expenses" if language=="en" and jurisdiction=="ON" else
                       "Frais médicaux admissibles de l'Ontario" if language=="fr" and jurisdiction=="ON" else
                       "Allowable medical expenses" if language=="en" else "Frais médicaux admissibles")
            printed="ME/FM" if section=="ME" else "58729"
            out.append({"field_id":f"T2203:{edition_id}:{jurisdiction.lower()}428mj-medical:{section}:step:{step}:{occ}:decimal",
                "identifier_kind":"worksheet_step","printed_identifier":step,"section_id":section,
                "occurrence":occ,"value_type":"decimal","description":f"{jurisdiction}428MJ medical worksheet line {printed}, step {step}, column {occ+1}: {text_desc}.",
                "page_index":page_index,"bbox":[x0+.5,top+.5,x1-.5,bottom-.5],"label_bbox":[float(markers[0]["x0"]),float(markers[0]["top"]),float(markers[0]["x1"]),float(markers[0]["bottom"])],
                "coordinate_space":"pymupdf_page_top_left_points","extraction_method":f"t2203-{jurisdiction.lower()}428mj-medical-page{page_index+1}-v1",
                "status":"geometry_candidate_review_required","decimal_divider_x":divider,
                "evidence":{"section_line":printed,"worksheet_step":step,"occurrence":occ,
                    "localized_heading":me_heading if section=="ME" else dep_heading,
                    "cell_rule_y":bottom,"cell_x":[x0,x1],"decimal_divider_x":divider}})
        if len(out)!=(10 if jurisdiction=="ON" else 13): raise ValueError("T2203 medical worksheets yielded an unexpected cell count")
        return out


def _extract_t2203_nl428_dividend_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str, *, jurisdiction: str = "NL",
) -> list[dict[str, Any]]:
    """Extract writable dividend-credit worksheet cells for a mapped jurisdiction."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 dividend worksheet requires an official language")
    if jurisdiction not in {"NL", "PE", "NS", "NB", "ON", "MB", "BC"}:
        raise ValueError("T2203 dividend worksheet jurisdiction is unsupported")
    page_index = {"NL": 20, "PE": 28, "NS": 36, "NB": 44, "ON": 53, "MB": 64, "BC": 87}[jurisdiction]
    line = 20 if jurisdiction in {"NL", "BC"} else 23 if jurisdiction == "ON" else 13
    heading = (("Line 20 – Newfoundland and Labrador dividend tax credit" if jurisdiction == "NL" else
                "Line 13 – Nova Scotia dividend tax credit" if jurisdiction == "NS" else
                "Line 13 – New Brunswick dividend tax credit" if jurisdiction == "NB" else
                "Line 23 – Ontario dividend tax credit" if jurisdiction == "ON" else
                "Line 20 – British Columbia dividend tax credit" if jurisdiction == "BC" else
                "Line 13 – Manitoba dividend tax credit" if jurisdiction == "MB" else
                "Line 13 – Prince Edward Island dividend tax credit") if language == "en" else
               ("Ligne 20 – Crédit d'impôt de Terre-Neuve-et-Labrador pour dividendes" if jurisdiction == "NL" else
                "Ligne 13 – Crédit d'impôt de la Nouvelle-Écosse pour dividendes" if jurisdiction == "NS" else
                "Ligne 13 – Crédit d'impôt du Nouveau-Brunswick pour dividendes" if jurisdiction == "NB" else
                "Ligne 23 – Crédit d'impôt de l'Ontario pour dividendes" if jurisdiction == "ON" else
                "Ligne 20 – Crédit d'impôt de la Colombie-Britannique pour dividendes" if jurisdiction == "BC" else
                "Ligne 13 – Crédit d'impôt du Manitoba pour dividendes" if jurisdiction == "MB" else
                "Ligne 13 – Crédit d'impôt de l'Île-du-Prince-Édouard pour dividendes"))
    with pdfplumber.open(BytesIO(pdf_bytes)) as doc:
        if len(doc.pages) <= page_index:
            raise ValueError("T2203 dividend worksheet page is missing")
        page = doc.pages[page_index]
        words = page.extract_words(x_tolerance=1.5,y_tolerance=3)
        text = " ".join(word["text"] for word in words)
        if not _localized_label_tokens_present([heading], text):
            raise ValueError("T2203 dividend worksheet localized heading does not match")
        h, v = [], []
        for edge in page.edges:
            x0,x1=float(edge["x0"]),float(edge["x1"]); y0,y1=float(edge["top"]),float(edge["bottom"])
            if abs(y0-y1)<.1: h.append((y0,*sorted((x0,x1))))
            elif abs(x0-x1)<.1: v.append((x0,*sorted((y0,y1))))
        # Printed identifiers A/B/C and 1/2/3 identify the six writable amounts;
        # fixed percentages and arithmetic symbols are deliberately excluded.
        if jurisdiction == "BC":
            specs = [
                ("A", "source_amount", 290.75, 372.51, 354., 255., 267., 258.),
                ("B", "source_amount", 302.75, 372.51, 354., 267., 279., 270.),
                ("C", "worksheet_step", 302.75, 372.51, 354., 279., 291., 282.),
                ("1", "worksheet_step", 488.75, 570.51, 552., 267., 279., 270.),
                ("2", "worksheet_step", 500.75, 570.51, 552., 279., 291., 282.),
                ("3", "worksheet_step", 500.75, 570.50, 552., 291., 315., 306.),
            ]
        elif jurisdiction == "MB":
            base = [
                ("A", "source_amount", 290.75, 372.51, 354., 273., 285., 276.),
                ("B", "source_amount", 302.75, 372.51, 354., 285., 297., 288.),
                ("C", "worksheet_step", 302.75, 372.51, 354., 297., 309., 300.),
                ("1", "worksheet_step", 488.75, 570.51, 552., 285., 297., 288.),
                ("2", "worksheet_step", 500.75, 570.51, 552., 297., 309., 300.),
                ("3", "worksheet_step", 500.75, 570.50, 552., 309., 333., 324.),
            ]
            specs = [(identifier, kind, x0, x1, divider, top + (30. if language == "fr" else 0.),
                      bottom + (30. if language == "fr" else 0.), marker_y + (30. if language == "fr" else 0.))
                     for identifier, kind, x0, x1, divider, top, bottom, marker_y in base]
        elif jurisdiction == "ON":
            specs = ([
                ("A", "source_amount", 290.75, 372.51, 354., 303., 315., 306.),
                ("B", "source_amount", 302.75, 372.51, 354., 315., 327., 318.),
                ("C", "worksheet_step", 302.75, 372.51, 354., 327., 339., 330.),
                ("1", "worksheet_step", 488.75, 570.51, 552., 315., 327., 318.),
                ("2", "worksheet_step", 500.75, 570.51, 552., 327., 339., 330.),
                ("3", "worksheet_step", 500.75, 570.50, 552., 339., 363., 354.),
            ] if language == "en" else [
                ("A", "source_amount", 290.75, 372.51, 354., 354., 366., 357.),
                ("B", "source_amount", 302.75, 372.51, 354., 366., 378., 369.),
                ("C", "worksheet_step", 302.75, 372.51, 354., 378., 390., 381.),
                ("1", "worksheet_step", 488.75, 570.51, 552., 366., 378., 369.),
                ("2", "worksheet_step", 500.75, 570.51, 552., 378., 390., 381.),
                ("3", "worksheet_step", 500.75, 570.50, 552., 390., 414., 405.),
            ])
        else:
            specs = ([
            ("A", "source_amount", 290.75, 372.51, 354., 297., 309., 300.),
            ("B", "source_amount", 302.75, 372.51, 354., 309., 321., 312.),
            ("C", "worksheet_step", 302.75, 372.51, 354., 321., 333., 324.),
            ("1", "worksheet_step", 488.75, 570.51, 552., 309., 321., 312.),
            # The plus sign before line 2 is outside its writable amount cell.
            ("2", "worksheet_step", 500.75, 570.51, 552., 321., 333., 324.),
            # The equals sign sits in the left gutter of the result row; exclude
            # it so readback sees only the monetary value.
            ("3", "worksheet_step", 500.75, 570.50, 552., 333., 357., 348.),
        ] if jurisdiction in {"NL", "NB"} else ([
            ("A", "source_amount", 290.75, 372.51, 354., 285., 297., 288.),
            ("B", "source_amount", 302.75, 372.51, 354., 297., 309., 300.),
            ("C", "worksheet_step", 302.75, 372.51, 354., 309., 321., 312.),
            ("1", "worksheet_step", 488.75, 570.51, 552., 297., 309., 300.),
            ("2", "worksheet_step", 500.75, 570.51, 552., 309., 321., 312.),
            ("3", "worksheet_step", 500.75, 570.50, 552., 321., 345., 336.),
        ] if jurisdiction == "NS" else [
            ("A", "source_amount", 290.75, 372.51, 354., 288., 300., 291.),
            ("B", "source_amount", 302.75, 372.51, 354., 300., 312., 303.),
            ("C", "worksheet_step", 302.75, 372.51, 354., 312., 324., 315.),
            ("1", "worksheet_step", 488.75, 570.51, 552., 300., 312., 303.),
            ("2", "worksheet_step", 500.75, 570.51, 552., 312., 324., 315.),
            ("3", "worksheet_step", 500.75, 570.50, 552., 324., 348., 336.),
        ]))
        y_shift = (12. if jurisdiction == "NB" else 9.) if language == "fr" and jurisdiction not in {"ON", "MB"} else 0.
        out = []
        for identifier, kind, x0, x1, divider, top, bottom, marker_y in specs:
            top += y_shift
            bottom += y_shift
            marker_y += y_shift
            if jurisdiction == "PE" and language == "fr" and identifier == "3":
                marker_y += 3.
            if jurisdiction == "BC" and language == "fr" and identifier == "3":
                marker_y -= 12.
            marker_x = ((380.8 if language == "fr" else 378.) if jurisdiction == "NL" else 378.) if identifier in {"A", "B", "C"} else (
                579.5 if language == "fr" and jurisdiction == "NL" else 576.
            )
            markers = [w for w in words if w["text"] == identifier and abs(w["x0"] - marker_x) < 1.
                       and abs(w["top"] - marker_y) < 1.]
            if len(markers) != 1:
                raise ValueError(f"T2203 dividend worksheet marker {identifier} is not unique")
            covered = x0
            for left, right in sorted((l, r) for y, l, r in h
                                      if abs(y - bottom) < .2 and r >= x0 - .7 and l <= x1 + .7):
                if left > covered + .8:
                    break
                covered = max(covered, right)
            if (covered < x1 - .7 or not any(abs(x - divider) < .2
                    and y0 - .2 <= top and y1 + 1.2 >= bottom for x, y0, y1 in v)):
                raise ValueError(f"T2203 dividend worksheet cell {identifier} geometry is missing")
            descriptions = {
                "A": ("Amount from line 12000 of your return" if language == "en"
                      else "Montant de la ligne 12000 de votre déclaration"),
                "B": ("Amount from line 12010 of your return" if language == "en"
                      else "Montant de la ligne 12010 de votre déclaration"),
                "C": ("Amount A minus amount B" if language == "en"
                      else "Montant A moins montant B"),
                "1": (("Dividend tax credit at 2.9863%" if jurisdiction == "ON" else "Dividend tax credit at 3.2%" if jurisdiction == "NL" else "Dividend tax credit at 1.5%" if jurisdiction == "NS" else "Dividend tax credit at 2.75%" if jurisdiction == "NB" else "Dividend tax credit at 0.7835%" if jurisdiction == "MB" else "Dividend tax credit at 1.96%" if jurisdiction == "BC" else "Dividend tax credit at 1.30%") if language == "en"
                      else ("Crédit d'impôt pour dividendes à 2,9863 %" if jurisdiction == "ON" else "Crédit d'impôt pour dividendes à 3,2 %" if jurisdiction == "NL" else "Crédit d'impôt pour dividendes à 1,5 %" if jurisdiction == "NS" else "Crédit d'impôt pour dividendes à 2,75 %" if jurisdiction == "NB" else "Crédit d'impôt pour dividendes à 0,7835 %" if jurisdiction == "MB" else "Crédit d'impôt pour dividendes à 1,96 %" if jurisdiction == "BC" else "Crédit d'impôt pour dividendes à 1,30 %")),
                "2": (("Dividend tax credit at 10%" if jurisdiction == "ON" else "Dividend tax credit at 6.3%" if jurisdiction == "NL" else "Dividend tax credit at 8.85%" if jurisdiction == "NS" else "Dividend tax credit at 14%" if jurisdiction == "NB" else "Dividend tax credit at 8%" if jurisdiction == "MB" else "Dividend tax credit at 12%" if jurisdiction == "BC" else "Dividend tax credit at 10.5%") if language == "en"
                      else ("Crédit d'impôt pour dividendes à 10 %" if jurisdiction == "ON" else "Crédit d'impôt pour dividendes à 6,3 %" if jurisdiction == "NL" else "Crédit d'impôt pour dividendes à 8,85 %" if jurisdiction == "NS" else "Crédit d'impôt pour dividendes à 14 %" if jurisdiction == "NB" else "Crédit d'impôt pour dividendes à 8 %" if jurisdiction == "MB" else "Crédit d'impôt pour dividendes à 12 %" if jurisdiction == "BC" else "Crédit d'impôt pour dividendes à 10,5 %")),
                "3": ("Line 1 plus line 2" if language == "en"
                      else "Ligne 1 plus ligne 2"),
            }
            out.append({
                "field_id": f"T2203:{edition_id}:{jurisdiction.lower()}428mj-dividend:line{line}:{identifier}:0:decimal",
                "identifier_kind": kind, "printed_identifier": identifier,
                "section_id": f"{jurisdiction}428MJ-line{line}", "occurrence": 0, "value_type": "decimal",
                "description": f"{jurisdiction}428MJ line {line} dividend worksheet, {identifier}: {descriptions[identifier]}.",
                "page_index": page_index, "bbox": [x0 + .5, top + .5, x1 - .5, bottom - .5],
                "label_bbox": [float(markers[0]["x0"]),float(markers[0]["top"]),float(markers[0]["x1"]),float(markers[0]["bottom"])],
                "coordinate_space": "pymupdf_page_top_left_points",
                "extraction_method": f"t2203-{jurisdiction.lower()}428mj-dividend-page{page_index + 1}-v1",
                "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
                "evidence": {"printed_line": str(line), "worksheet_step": identifier,
                             "localized_heading": heading, "cell_rule_y": bottom,
                             "cell_x": [x0, x1], "decimal_divider_x": divider},
            })
        if len(out) != 6:
            raise ValueError("T2203 dividend worksheet must yield six writable cells")
        return out


def _extract_t2203_ns428mj_dividend_destination_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map NS428MJ line 13, the destination of the NS dividend worksheet."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 NS428MJ dividend destination requires an official language")
    heading = ("Nova Scotia dividend tax credit (use Worksheet NS428MJ)" if language == "en"
               else "Crédit d'impôt de la Nouvelle-Écosse pour dividendes")
    page_index = 29
    top, bottom, marker_y = (342., 366., 357.) if language == "fr" else (327., 351., 342.)
    with pdfplumber.open(BytesIO(pdf_bytes)) as doc:
        if len(doc.pages) <= page_index:
            raise ValueError("T2203 NS428MJ Part 4 page 30 is missing")
        page = doc.pages[page_index]
        words = page.extract_words(x_tolerance=1.5,y_tolerance=3)
        text = " ".join(word["text"] for word in words)
        if not _localized_label_tokens_present([heading], text):
            raise ValueError("T2203 NS428MJ line-13 localized heading does not match")
        markers = [word for word in words if word["text"] == "13" and abs(word["x0"] - 468.) < .8
                   and abs(word["top"] - marker_y) < .8]
        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []
        for edge in page.edges:
            ex0,ex1=float(edge["x0"]),float(edge["x1"]); ey0,ey1=float(edge["top"]),float(edge["bottom"])
            if abs(ey0-ey1)<.1: horizontal.append((ey0,*sorted((ex0,ex1))))
            elif abs(ex0-ex1)<.1: vertical.append((ex0,*sorted((ey0,ey1))))
        x0, x1, divider = 392.8, 462.5, 444.
        markers = [word for word in words if word["text"] == "13" and abs(word["x0"] - 468.) < .8
                   and abs(word["top"] - marker_y) < .8]
        covered = x0
        for left, right in sorted((left, right) for y, left, right in horizontal
                                  if abs(y - bottom) < .2 and right >= x0 - .7 and left <= x1 + .7):
            if left > covered + .8:
                break
            covered = max(covered, right)
        if (len(markers) != 1 or covered < x1 - .7
                or not any(abs(x - divider) < .2 and y0 - .2 <= top and y1 + 1.2 >= bottom
                           for x, y0, y1 in vertical)):
            raise ValueError("T2203 NS428MJ line-13 amount-cell geometry is missing")
        description = ("NS428MJ line 13: Nova Scotia dividend tax credit from the NS428MJ worksheet."
                       if language == "en" else
                       "NS428MJ ligne 13 : Crédit d'impôt de la Nouvelle-Écosse pour dividendes selon la feuille de travail NS428MJ.")
        return [{
            "field_id": f"T2203:{edition_id}:ns428mj:line:13:0:decimal",
            "identifier_kind": "line", "printed_identifier": "13", "section_id": "NS428MJ",
            "occurrence": 0, "value_type": "decimal", "description": description,
            "page_index": page_index, "bbox": [x0 + .5, top + .5, x1 - .5, bottom - .5],
            "label_bbox": [float(markers[0]["x0"]),float(markers[0]["top"]),float(markers[0]["x1"]),float(markers[0]["bottom"])],
            "coordinate_space": "pymupdf_page_top_left_points",
            "extraction_method": "t2203-ns428mj-dividend-destination-page30-v1",
            "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
            "evidence": {"form_section": "NS428MJ Part 4", "printed_line": "13",
                         "localized_heading": heading, "cell_rule_y": bottom,
                         "cell_x": [x0, x1], "decimal_divider_x": divider},
        }]


def _extract_t2203_bc428mj_donations_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map the writable BC donations worksheet cells on T2203 PDF page 88."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 BC donations worksheet requires an official language")
    en = language == "en"
    title = "Line 58969 – Donations and gifts" if en else "Ligne 58969 – Dons"
    source_phrases = (
        ("Enter the amount from line 12 of your federal Schedule 9.",
         "Enter your taxable income from line 26000 of your return.",
         "Income threshold", "Enter this amount on line 58969 in the BC column in Part 3.") if en else
        ("Inscrivez le montant de la ligne 12 de votre annexe 9 fédérale.",
         "Inscrivez votre revenu imposable selon la ligne 26000 de votre déclaration.",
         "Seuil du revenu", "Inscrivez ce montant à la ligne 58969 de la colonne BC de la partie 3.")
    )
    with pdfplumber.open(BytesIO(pdf_bytes)) as doc:
        if len(doc.pages) <= 87:
            raise ValueError("T2203 BC donations worksheet page 88 is missing")
        page = doc.pages[87]
        words = page.extract_words(x_tolerance=1.5,y_tolerance=3)
        text = " ".join(word["text"] for word in words)
        if not _localized_label_tokens_present([title,*source_phrases],text):
            raise ValueError("T2203 BC donations worksheet localized text does not match")
        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []
        for edge in page.edges:
            ex0,ex1=float(edge["x0"]),float(edge["x1"]); ey0,ey1=float(edge["top"]),float(edge["bottom"])
            if abs(ey0-ey1)<.1: horizontal.append((ey0,*sorted((ex0,ex1))))
            elif abs(ex0-ex1)<.1: vertical.append((ex0,*sorted((ey0,ey1))))
        # (step, kind, printed marker, x0, x1, divider, top, bottom, marker x, y)
        french_shift = 9. if not en else 0.
        specs = [
            ("1", "worksheet_step", "1", 488.75, 570.51, 552., 57. + ( -3. if not en else 0.), 69. + (-3. if not en else 0.), 576., 60. + (-3. if not en else 0.)),
            ("2", "worksheet_step", "2", 500.75, 570.51, 552., 69. + (-3. if not en else 0.), 81. + (-3. if not en else 0.), 576., 72. + (-3. if not en else 0.)),
            ("3", "worksheet_step", "3", 500.75, 570.51, 552., 81. + (-3. if not en else 0.), 93. + (-3. if not en else 0.), 576., 84. + (-3. if not en else 0.)),
            ("4", "worksheet_step", "4", 290.75, 372.51, 354., 102. + french_shift, 114. + french_shift, 378., 105. + french_shift),
            ("6", "worksheet_step", "6", 302.75, 372.51, 354., 126. + french_shift, 138. + french_shift, 378., 129. + french_shift),
            ("A", "source_amount", "A", 290.75, 372.51, 354., 144. + french_shift, 156. + french_shift, 378., 147. + french_shift),
            ("B", "source_amount", "B", 302.75, 372.51, 354., 156. + french_shift, 168. + french_shift, 378., 159. + french_shift),
            ("C", "worksheet_step", "C", 302.75, 372.51, 354., 168. + french_shift, 180. + french_shift, 378., 171. + french_shift),
            ("D", "source_amount", "D", 290.75, 372.51, 354., 180. + french_shift, 192. + french_shift, 378., 183. + french_shift),
            ("7", "worksheet_step", "7", 500.75, 570.51, 552., 156. + french_shift, 168. + french_shift, 576., 159. + french_shift),
            ("8", "worksheet_step", "8", 500.75, 570.51, 552., 168. + french_shift, 180. + french_shift, 576., 171. + french_shift),
            ("9", "worksheet_step", "9", 500.75, 570.51, 552., 180. + french_shift, 192. + french_shift, 576., 183. + french_shift),
            ("10", "worksheet_step", "10", 500.75, 570.51, 552., 192. + french_shift, 216. + french_shift, 576., 207. + french_shift),
        ]
        # French text wrapping shifts the first amount rows slightly upward;
        # the numbered lines 4–10 are nine points lower than English.
        out: list[dict[str, Any]] = []
        descriptions = ({
            "1": "Amount from line 12 of federal Schedule 9", "2": "Lesser of line 1 or $200",
            "3": "Line 1 minus line 2", "4": "Taxable income from line 26000",
            "6": "Line 4 minus line 5, floored at zero", "A": "Amount from line 3",
            "B": "Lesser of amount A or line 6", "C": "Amount A minus amount B",
            "D": "Amount from line 2", "7": "Amount B multiplied by 20.5%",
            "8": "Amount C multiplied by 16.8%", "9": "Amount D multiplied by 5.06%",
            "10": "Sum of lines 7 to 9, transferred to line 58969 in BC Part 3",
        } if en else {
            "1": "Montant de la ligne 12 de l'annexe 9 fédérale", "2": "Moins élevé de la ligne 1 ou 200 $",
            "3": "Ligne 1 moins ligne 2", "4": "Revenu imposable selon la ligne 26000",
            "6": "Ligne 4 moins ligne 5, avec un minimum de zéro", "A": "Montant de la ligne 3",
            "B": "Moins élevé du montant A ou de la ligne 6", "C": "Montant A moins montant B",
            "D": "Montant de la ligne 2", "7": "Montant B multiplié par 20,5 %",
            "8": "Montant C multiplié par 16,8 %", "9": "Montant D multiplié par 5,06 %",
            "10": "Somme des lignes 7 à 9, transférée à la ligne 58969 de la partie 3 de la colonne BC",
        })
        for step, kind, marker, x0, x1, divider, top, bottom, mx, my in specs:
            markers = [w for w in words if w["text"] == marker and abs(float(w["x0"])-mx) < 1.2 and abs(float(w["top"])-my) < 1.2]
            if len(markers) != 1:
                raise ValueError(f"T2203 BC donations step {step} marker is not unique")
            covered = x0
            for left, right in sorted((l, r) for y, l, r in horizontal
                                      if abs(y-bottom) < .25 and r >= x0-.7 and l <= x1+.7):
                if left > covered + .8:
                    break
                covered = max(covered, right)
            if covered < x1-.7 or not any(abs(x-divider)<.25 and y0-.3 <= top and y1+.8 >= bottom
                                          for x,y0,y1 in vertical):
                raise ValueError(f"T2203 BC donations step {step} cell boundary is missing")
            # The printed minus/equal sign in these rows is outside the amount box.
            if step in {"2", "3", "6", "B", "C", "7", "8", "9", "10"}:
                x0 += 12.
            out.append({
                "field_id": f"T2203:{edition_id}:bc428mj-donations:line58969:{step}:0:decimal",
                "identifier_kind": kind, "printed_identifier": step,
                "section_id": "BC428MJ-line58969-donations", "occurrence": 0, "value_type": "decimal",
                "description": f"BC donations worksheet {step}: {descriptions[step]}.",
                "page_index": 87, "bbox": [x0+.5, top+.5, x1-.5, bottom-.5],
                "label_bbox": [float(markers[0]["x0"]),float(markers[0]["top"]),float(markers[0]["x1"]),float(markers[0]["bottom"])],
                "coordinate_space": "pymupdf_page_top_left_points", "decimal_divider_x": divider,
                "extraction_method": "t2203-bc428mj-donations-page88-v1",
                "status": "geometry_candidate_review_required",
                "evidence": {"localized_heading": title, "worksheet_step": step,
                    "localized_description": descriptions[step], "cell_bounds": [x0- (12. if step in {"2","3","6","B","C","7","8","9","10"} else 0.),top,x1,bottom],
                    "decimal_divider_x": divider, "printed_operators_excluded": True,
                    "printed_threshold_259829_excluded": True},
            })
        if len(out) != 13:
            raise ValueError(f"T2203 BC donations worksheet expected 13 cells, found {len(out)}")
        return out


def _extract_t2203_on428mj_minimum_tax_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract the ON428MJ line-45 additional-minimum-tax worksheet cells."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 ON428MJ minimum-tax worksheet requires an official language")
    with pdfplumber.open(BytesIO(pdf_bytes)) as doc:
        if len(doc.pages) <= 53:
            raise ValueError("T2203 ON428MJ minimum-tax worksheet page 54 is missing")
        page=doc.pages[53]
        raw_words=page.extract_words(x_tolerance=1.5,y_tolerance=3)
        words=[(w["x0"],w["top"],w["x1"],w["bottom"],w["text"],0,0,0) for w in raw_words]
        text=" ".join(w["text"] for w in raw_words)
        heading=("Line 45 – Ontario additional tax for minimum tax purposes" if language=="en" else
                 "Ligne 45 – Impôt supplémentaire de l'Ontario relatif à l'impôt minimum")
        if heading not in text:
            raise ValueError("T2203 ON428MJ minimum-tax worksheet localized heading does not match")
        horizontals=[];verticals=[]
        def add_segment(x0,y0,x1,y1):
            if abs(y0-y1)<.1: horizontals.append((float(y0),*sorted((float(x0),float(x1)))))
            elif abs(x0-x1)<.1: verticals.append((float(x0),*sorted((float(y0),float(y1)))))
        for line_item in page.lines:
            add_segment(line_item["x0"],line_item["top"],line_item["x1"],line_item["bottom"])
        for rect in page.rects:
            x0,y0,x1,y1=(rect[key] for key in ("x0","top","x1","bottom"))
            add_segment(x0,y0,x1,y0); add_segment(x1,y0,x1,y1)
            add_segment(x1,y1,x0,y1); add_segment(x0,y1,x0,y0)
        for curve in page.curves:
            points=[(float(x),float(y)) for x,y in curve.get("pts",[])]
            for (x0,y0),(x1,y1) in zip(points,points[1:]): add_segment(x0,y0,x1,y1)
        rows=(
            {"t691_amount":("1",224.8,306.2,288.,423.,435.,477.,426.,"decimal"),
             "step1_result":("1",389.8,471.5,453.,423.,435.,477.,426.,"decimal"),
             "step2_percent":("2",401.8,450.3,None,435.,447.,477.,438.,"percentage"),
             "step3_result":("3",488.8,570.5,552.,447.,459.,576.,450.,"decimal"),
             "step4_amount":("4",389.8,471.5,453.,474.,486.,477.,477.,"decimal"),
             "step5_amount":("5",401.8,471.5,453.,486.,498.,477.,489.,"decimal"),
             "step6_amount":("6",401.8,471.5,453.,498.,510.,477.,501.,"decimal"),
             "step7_line6_copy":("7",65.8,147.3,129.,540.,552.,477.,543.,"decimal"),
             "step7_amount":("7",389.8,471.5,453.,540.,552.,477.,543.,"decimal"),
             "step8_line6_copy":("8",65.8,147.3,129.,552.,564.,477.,555.,"decimal"),
             "step8_amount":("8",389.8,471.5,453.,552.,564.,477.,555.,"decimal"),
             "step9_amount":("9",401.8,471.5,453.,564.,576.,477.,567.,"decimal"),
             "step10_amount":("10",401.8,471.5,453.,576.,588.,477.,579.,"decimal"),
             "step11_amount":("11",401.8,471.5,453.,588.,600.,477.,591.,"decimal"),
             "step12_percent":("12",401.8,450.3,None,600.,612.,477.,603.,"percentage"),
             "step13_result":("13",401.8,471.5,453.,612.,624.,576.,615.,"decimal"),
             "step13_line3_copy":("13",500.8,570.5,552.,612.,624.,576.,615.,"decimal"),
             "step14_result":("14",500.8,570.5,552.,624.,648.,576.,639.,"decimal")}
            if language=="en" else
            {"t691_amount":("1",224.8,306.2,288.,486.,498.,477.,489.,"decimal"),
             "step1_result":("1",389.8,471.5,453.,486.,498.,477.,489.,"decimal"),
             "step2_percent":("2",401.8,450.3,None,498.,510.,477.,501.,"percentage"),
             "step3_result":("3",488.8,570.5,552.,510.,522.,576.,513.,"decimal"),
             "step4_amount":("4",389.8,471.5,453.,537.,549.,477.,540.,"decimal"),
             "step5_amount":("5",401.8,471.5,453.,549.,561.,477.,552.,"decimal"),
             "step6_amount":("6",401.8,471.5,453.,561.,573.,477.,564.,"decimal"),
             "step7_line6_copy":("7",65.8,147.3,129.,606.,618.,477.,609.,"decimal"),
             "step7_amount":("7",389.8,471.5,453.,606.,618.,477.,609.,"decimal"),
             "step8_line6_copy":("8",65.8,147.3,129.,618.,630.,477.,621.,"decimal"),
             "step8_amount":("8",389.8,471.5,453.,618.,630.,477.,621.,"decimal"),
             "step9_amount":("9",401.8,471.5,453.,630.,642.,477.,633.,"decimal"),
             "step10_amount":("10",401.8,471.5,453.,642.,654.,477.,645.,"decimal"),
             "step11_amount":("11",401.8,471.5,453.,654.,666.,477.,657.,"decimal"),
             "step12_percent":("12",401.8,450.3,None,666.,678.,477.,669.,"percentage"),
             "step13_result":("13",401.8,471.5,453.,678.,690.,576.,681.,"decimal"),
             "step13_line3_copy":("13",500.8,570.5,552.,678.,690.,576.,681.,"decimal"),
             "step14_result":("14",500.8,570.5,552.,690.,714.,576.,705.,"decimal")})
        descriptions={
            "t691_amount":("Amount from line 11 of Part 5 of Form T691","Montant de la ligne 11 de la partie 5 du formulaire T691"),
            "step1_result":("Ontario basic additional tax after applying 24.63%","Impôt de base supplémentaire de l'Ontario après application de 24,63 %"),
            "step2_percent":("Percentage of income allocated to ON in Part 1 of Form T2203","Pourcentage du revenu alloué à ON dans la partie 1 du formulaire T2203"),
            "step3_result":("Line 1 multiplied by the percentage from line 2","Ligne 1 multipliée par le pourcentage de la ligne 2"),
            "step4_amount":("Amount from line 1 above","Montant de la ligne 1 ci-dessus"),
            "step5_amount":("Amount from line 37 of Form ON428MJ in Part 4","Montant de la ligne 37 du formulaire ON428MJ de la partie 4"),
            "step6_amount":("Line 4 plus line 5","Ligne 4 plus ligne 5"),
            "step7_line6_copy":("Line 6 amount used for the $5,710 threshold calculation","Montant de la ligne 6 utilisé pour le calcul du seuil de 5 710 $"),
            "step7_amount":('(Line 6 – $5,710) × 20% (if negative, enter "0")','(Ligne 6 – 5 710 $) × 20 % (si négatif, inscrivez « 0 »)'),
            "step8_line6_copy":("Line 6 amount used for the $7,307 threshold calculation","Montant de la ligne 6 utilisé pour le calcul du seuil de 7 307 $"),
            "step8_amount":('(Line 6 – $7,307) × 36% (if negative, enter "0")','(Ligne 6 – 7 307 $) × 36 % (si négatif, inscrivez « 0 »)'),
            "step9_amount":("Line 7 plus line 8","Ligne 7 plus ligne 8"),
            "step10_amount":("Amount from line 40 of Form ON428MJ in Part 4","Montant de la ligne 40 du formulaire ON428MJ de la partie 4"),
            "step11_amount":("Line 9 minus line 10","Ligne 9 moins ligne 10"),
            "step12_percent":("Percentage from line 2 above","Pourcentage de la ligne 2 ci-dessus"),
            "step13_result":("Line 11 multiplied by the percentage from line 12","Ligne 11 multipliée par le pourcentage de la ligne 12"),
            "step13_line3_copy":("Line 3 amount carried to the line-14 total","Montant de la ligne 3 reporté au total de la ligne 14"),
            "step14_result":("Line 3 plus line 13","Ligne 3 plus ligne 13"),
        }
        markers={(step,mx,my):[w for w in words if w[4]==step and abs(w[0]-mx)<.8 and abs(w[1]-my)<.8]
                 for step,*rest in rows.values() for mx,my in [(rest[5],rest[6])]}
        out=[]
        for role,(step,x0,x1,divider,top,bottom,mx,my,value_type) in rows.items():
            marker=markers[(step,mx,my)]
            covered=x0
            for left,right in sorted((l,r) for y,l,r in horizontals if abs(y-bottom)<.2 and r>=x0-.7 and l<=x1+.7):
                if left>covered+.8: break
                covered=max(covered,right)
            divider_ok=(divider is None or any(abs(x-divider)<.2 and y0-.2<=top and y1+1.2>=bottom for x,y0,y1 in verticals))
            percent_ok=(value_type!="percentage" or any(w[4]=="%" and abs(w[1]-(top+1.8))<1.5 and x1<w[0]<x1+18 for w in words))
            if len(marker)!=1 or covered<x1-.7 or not divider_ok or not percent_ok:
                raise ValueError(f"T2203 ON428MJ minimum-tax step {step} role {role} geometry is missing")
            description=descriptions[role][0 if language=="en" else 1]
            out.append({"field_id":f"T2203:{edition_id}:on428mj-minimum-tax:step:{step}:{role}:0:{value_type}",
                "identifier_kind":"worksheet_step","printed_identifier":step,"section_id":"ON428MJ-line45",
                "occurrence":0,"value_type":value_type,
                "description":f"ON428MJ line 45, step {step}: {description}.",
                "page_index":53,"bbox":[x0+.5,top+.5,x1-.5,bottom-.5],"label_bbox":list(map(float,marker[0][:4])),
                "coordinate_space":"pymupdf_page_top_left_points","extraction_method":"t2203-on428mj-minimum-tax-page54-v1",
                "status":"geometry_candidate_review_required","decimal_divider_x":divider,
                "evidence":{"form_section":"ON428MJ line 45 minimum-tax worksheet","printed_line":"45",
                    "worksheet_step":step,"worksheet_role":role,"localized_heading":heading,
                    "cell_rule_y":bottom,"cell_x":[x0,x1],"decimal_divider_x":divider}})
        if len(out)!=18: raise ValueError("T2203 ON428MJ line-45 minimum-tax worksheet must yield 18 cells")
        return out


def _extract_t2203_on428mj_health_premium_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract the line-68 Ontario health-premium chart cells on PDF page 55."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 ON428MJ health-premium worksheet requires an official language")
    with pdfplumber.open(BytesIO(pdf_bytes)) as doc:
        if len(doc.pages) <= 54:
            raise ValueError("T2203 ON428MJ health-premium worksheet page 55 is missing")
        page=doc.pages[54]
        raw_words=page.extract_words(x_tolerance=1.5,y_tolerance=3)
        words=[(w["x0"],w["top"],w["x1"],w["bottom"],w["text"],0,0,0) for w in raw_words]
        text=" ".join(w["text"] for w in raw_words)
        heading=("Line 68 – Ontario health premium" if language=="en" else
                 "Ligne 68 – Contribution-santé de l'Ontario")
        intro=("Go to the line on the chart below that corresponds to your taxable income from line 1 to determine your Ontario health premium."
               if language=="en" else
               "Allez à la ligne de la grille de calcul ci-dessous qui correspond à votre revenu imposable selon la ligne 1 pour déterminer votre contribution-santé de l'Ontario.")
        line1_source=("Enter your taxable income from line 26000 of your return."
                      if language=="en" else
                      "Inscrivez votre revenu imposable selon la ligne 26000 de votre déclaration.")
        transfer=("Enter the result on line 68 of Form ON428MJ in Part 4."
                  if language=="en" else
                  "Inscrivez le résultat à la ligne 68 du formulaire ON428MJ de la partie 4.")
        if not _localized_label_tokens_present([heading,intro,line1_source,transfer],text):
            raise ValueError("T2203 ON428MJ health-premium localized source text does not match")
        english_rows=[
            ("20,000 or less", "0", None),
            ("more than $20,000 but not more than $25,000", None, "20000"),
            ("more than $25,000 but not more than $36,000", "300", None),
            ("more than $36,000 but not more than $38,500", None, "36000"),
            ("more than $38,500 but not more than $48,000", "450", None),
            ("more than $48,000 but not more than $48,600", None, "48000"),
            ("more than $48,600 but not more than $72,000", "600", None),
            ("more than $72,000 but not more than $72,600", None, "72000"),
            ("more than $72,600 but not more than $200,000", "750", None),
            ("more than $200,000 but not more than $200,600", None, "200000"),
            ("more than $200,600", "900", None),
        ]
        french_rows=[
            ("de 20 000 $ ou moins", "0", None),
            ("plus de 20 000 $ mais pas plus que 25 000 $", None, "20000"),
            ("plus de 25 000 $ mais pas plus que 36 000 $", "300", None),
            ("plus de 36 000 $ mais pas plus que 38 500 $", None, "36000"),
            ("plus de 38 500 $ mais pas plus que 48 000 $", "450", None),
            ("plus de 48 000 $ mais pas plus que 48 600 $", None, "48000"),
            ("plus de 48 600 $ mais pas plus que 72 000 $", "600", None),
            ("plus de 72 000 $ mais pas plus que 72 600 $", None, "72000"),
            ("plus de 72 600 $ mais pas plus que 200 000 $", "750", None),
            ("plus de 200 000 $ mais pas plus que 200 600 $", None, "200000"),
            ("plus de 200 600 $", "900", None),
        ]
        row_source=french_rows if language=="fr" else english_rows
        if any(not _localized_label_tokens_present([label],text) for label,_,_ in row_source):
            raise ValueError("T2203 ON428MJ health-premium chart is missing a localized income band")
        rectangles=[]; horizontals=[]; verticals=[]
        for rect in page.rects:
            x0,y0,x1,y1=(float(rect[key]) for key in ("x0","top","x1","bottom"))
            if 59.5<=y0<=72.5 and 80<=x1-x0<=83:
                rectangles.append((x0,y0,x1,y1))
            elif 11.5<=y1-y0<=12.5 and 59.5<y0<470:
                rectangles.append((x0,y0,x1,y1))
            horizontals.extend(((y0,x0,x1),(y1,x0,x1)))
            verticals.extend(((x0,y0,y1),(x1,y0,y1)))
        for line_item in page.lines:
            x0,y0,x1,y1=(float(line_item[key]) for key in ("x0","top","x1","bottom"))
            if abs(y0-y1)<.1: horizontals.append((y0,*sorted((x0,x1))))
            elif abs(x0-x1)<.1: verticals.append((x0,*sorted((y0,y1))))
        for curve in page.curves:
            points=[(float(x),float(y)) for x,y in curve.get("pts",[])]
            for (x0,y0),(x1,y1) in zip(points,points[1:]):
                if abs(y0-y1)<.1: horizontals.append((y0,*sorted((x0,x1))))
                elif abs(x0-x1)<.1: verticals.append((x0,*sorted((y0,y1))))
        # The top line-1 amount is underlined rather than drawn as a rectangle.
        topbox=(488.75,60.,570.51,72.); divider=552.
        top_line=any(abs(y-72.)<.2 and x0<=topbox[0]+.2 and x1>=topbox[2]-.2
                     for y,x0,x1 in horizontals)
        top_divider=any(abs(x-divider)<.2 and y0<=60.2 and y1>=71.8 for x,y0,y1 in verticals)
        marker=[w for w in words if w[4]=="1" and abs(w[0]-576.)<1.5 and abs(w[1]-63.)<2]
        if not top_line or not top_divider or len(marker)!=1:
            raise ValueError("T2203 ON428MJ health-premium line-1 amount geometry is missing")
        y_offset=9. if language=="fr" else 0.
        expected=[(x,159.+y_offset+72.*i,x+60.,171.+y_offset+72.*i)
                  for i in range(5) for x in (141.,282.,522.)]
        expected.extend((399.,231.+y_offset+72.*i,459.,243.+y_offset+72.*i) for i in range(4))
        if len(rectangles)!=19 or any(not any(all(abs(a-b)<.03 for a,b in zip(rect,seen))
                                           for seen in rectangles) for rect in expected):
            raise ValueError("T2203 ON428MJ health-premium chart cell rectangles do not match")
        cell_specs=[]
        # Row 0 calculates the first progressive band; four later bands also
        # add the fixed premium carried from the preceding bracket.
        row_roles=[("income_copy","Taxable income from line 1","Revenu imposable selon la ligne 1"),
                   ("difference","Income minus the band threshold","Revenu moins le seuil de la tranche"),
                   ("incremental_premium","Incremental health premium","Contribution-santé supplémentaire")]
        for band in range(1,6):
            roles=row_roles if band==1 else [*row_roles,("total_premium","Total health premium for the band","Contribution-santé totale pour la tranche")]
            row_index=2*band-1; x_positions=(141.,282.,522.) if band==1 else (141.,282.,399.,522.)
            y0=159.+y_offset+72.*(band-1); y1=y0+12.
            branch=row_source[row_index][0]
            for role,(key,desc_en,desc_fr),x in zip((r[0] for r in roles),roles,x_positions):
                # role labels in the two aligned lists are intentionally independent of translation.
                desc=desc_en if language=="en" else desc_fr
                cell_specs.append((band,role,desc,x,y0,y1,branch))
        out=[]
        out.append({"field_id":f"T2203:{edition_id}:on428mj-health-premium:line1:0:decimal",
            "identifier_kind":"worksheet_step","printed_identifier":"1","section_id":"ON428MJ-line68-health-premium",
            "occurrence":0,"value_type":"decimal","description":line1_source,
            "page_index":54,"bbox":[topbox[0]+.5,topbox[1]+.5,topbox[2]-.5,topbox[3]-.5],
            "label_bbox":[575.5,62.5,581.5,72.5],"coordinate_space":"pymupdf_page_top_left_points",
            "extraction_method":"t2203-on428mj-health-premium-page55-v1",
            "status":"geometry_candidate_review_required","decimal_divider_x":divider,
            "evidence":{"form_section":"ON428MJ line 68 Ontario health premium","printed_line":"68",
                "worksheet_role":"taxable_income","localized_heading":heading,"anchor_text":line1_source,
                "cell_rule_y":72.,"cell_x":[topbox[0],topbox[2]],"decimal_divider_x":divider}})
        for occurrence,(band,role,description,x,y0,y1,branch) in enumerate(cell_specs):
            x1=x+60.; label_y0=y0-5.; label_y1=y1+2.
            out.append({"field_id":f"T2203:{edition_id}:on428mj-health-premium:band:{band}:{role}:0:decimal",
                "identifier_kind":"worksheet_cell","printed_identifier":None,"section_id":"ON428MJ-line68-health-premium",
                "occurrence":0,"value_type":"decimal","description":f"ON428MJ line 68, {branch}: {description}.",
                "page_index":54,"bbox":[x+.5,y0+.5,x1-.5,y1-.5],
                "label_bbox":[29.75,label_y0,130.,label_y1],"coordinate_space":"pymupdf_page_top_left_points",
                "extraction_method":"t2203-on428mj-health-premium-page55-v1",
                "status":"geometry_candidate_review_required","decimal_divider_x":None,
                "evidence":{"form_section":"ON428MJ line 68 Ontario health premium","printed_line":"68",
                    "worksheet_role":role,"band_index":band,"localized_heading":heading,
                    "localized_income_band":branch,"anchor_text":branch,"cell_rule_y":y1,
                    "cell_x":[x,x1],"box_occurrence":occurrence}})
        if len(out)!=20:
            raise ValueError("T2203 ON428MJ health-premium worksheet must yield 20 cells")
        return out


def _extract_t2203_sk428mj_tax_payable_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract Saskatchewan Part 4 lines 33–46 from PDF page 67."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 SK428MJ tax-payable extraction requires an official language")
    en = language == "en"
    labels = {
        "33": ("Amount from line 32 of the previous page" if en else "Montant de la ligne 32 de la page précédente"),
        "34": ("Saskatchewan political contributions made in 2025" if en else "Contributions politiques de la Saskatchewan versées en 2025"),
        "35": ("Saskatchewan political contribution tax credit (use Worksheet SK428MJ)" if en else "Crédit d'impôt de la Saskatchewan pour contributions politiques (utilisez la feuille de travail SK428MJ)"),
        "36": ('Line 33 minus line 35 (if negative, enter "0")' if en else 'Ligne 33 moins ligne 35 (si négatif, inscrivez « 0 »)'),
        "37": ("For investments in venture capital corporations registered in Saskatchewan" if en else "Pour les placements dans des sociétés de capital de risque de travailleurs enregistrées auprès du gouvernement de la Saskatchewan"),
        "38": ("For investments in venture capital corporations registered federally" if en else "Pour les placements dans des sociétés de capital de risque de travailleurs enregistrées auprès du gouvernement fédéral"),
        "39": ("Line 37 plus line 38 (maximum $875)" if en else "Ligne 37 plus ligne 38 (maximum 875 $)"),
        "40": ('Line 36 minus line 39 (if negative, enter "0")' if en else 'Ligne 36 moins ligne 39 (si négatif, inscrivez « 0 »)'),
        "41": ("Saskatchewan mineral exploration tax credit (complete Form T1279)" if en else "Crédit d'impôt de la Saskatchewan pour exploration minière (remplissez le formulaire T1279)"),
        "42": ('Line 40 minus line 41 (if negative, enter "0")' if en else 'Ligne 40 moins ligne 41 (si négatif, inscrivez « 0 »)'),
        "43": ("Saskatchewan graduate tuition tax credit (complete Form RC360)" if en else "Crédit d'impôt pour frais de scolarité des diplômés de la Saskatchewan (remplissez le formulaire RC360)"),
        "44": ('Line 42 minus line 43 (if negative, enter "0")' if en else 'Ligne 42 moins ligne 43 (si négatif, inscrivez « 0 »)'),
        "45": ("Enter your Saskatchewan qualifying environmental trust tax credit." if en else "Inscrivez votre crédit d'impôt de la Saskatchewan relatif à une fiducie pour l'environnement admissible."),
        "46": ('Saskatchewan tax Line 44 minus line 45 (if negative, enter "0")' if en else 'Impôt de la Saskatchewan Ligne 44 moins ligne 45 (si négatif, inscrivez « 0 »)'),
    }
    en_rows = {
        "33": (488.75, 39., 570.51, 51., 552.), "34": (380.75, 51., 462.51, 63., 444.),
        "35": (500.75, 63., 570.51, 75., 552.), "36": (500.75, 75., 570.51, 87., 552.),
        "37": (380.75, 108., 462.51, 120., 444.), "38": (392.75, 132., 462.51, 144., 444.),
        "39": (500.75, 144., 570.51, 156., 552.), "40": (500.75, 156., 570.51, 168., 552.),
        "41": (500.75, 168., 570.51, 180., 552.), "42": (500.75, 180., 570.51, 192., 552.),
        "43": (500.75, 204., 570.51, 216., 552.), "44": (500.75, 216., 570.51, 228., 552.),
        "45": (500.75, 228., 570.51, 240., 552.), "46": (500.75, 252., 570.51, 264., 552.),
    }
    fr_rows = {
        "33": en_rows["33"], "34": en_rows["34"], "35": (500.75, 75., 570.51, 87., 552.),
        "36": (500.75, 87., 570.51, 99., 552.), "37": (380.75, 132., 462.51, 144., 444.),
        "38": (392.75, 165., 462.51, 177., 444.), "39": (500.75, 177., 570.51, 189., 552.),
        "40": (500.75, 189., 570.51, 201., 552.), "41": (500.75, 201., 570.51, 213., 552.),
        "42": (500.75, 213., 570.51, 225., 552.), "43": (500.75, 237., 570.51, 249., 552.),
        "44": (500.75, 249., 570.51, 261., 552.), "45": (500.75, 261., 570.51, 273., 552.),
        "46": (500.75, 285., 570.51, 297., 552.),
    }
    expected = {
        "33": (576., 42.), "34": (468., 54.), "35": (576., 66. if en else 78.),
        "36": (576., 78. if en else 90.), "37": (468., 111. if en else 135.),
        "38": (468., 135. if en else 168.), "39": (576., 147. if en else 180.),
        "40": (576., 159. if en else 192.), "41": (576., 171. if en else 204.),
        "42": (576., 183. if en else 216.), "43": (576., 207. if en else 240.),
        "44": (576., 219. if en else 252.), "45": (576., 231. if en else 264.),
        "46": (576., 255. if en else 288.),
    }
    rows = en_rows if en else fr_rows
    with pdfplumber.open(BytesIO(pdf_bytes)) as doc:
        if len(doc.pages) <= 66:
            raise ValueError("T2203 SK428MJ page 67 is missing")
        page = doc.pages[66]
        raw_words = page.extract_words(x_tolerance=1.5, y_tolerance=3)
        words = [(w["x0"],w["top"],w["x1"],w["bottom"],w["text"],0,0,0) for w in raw_words]
        text = " ".join(w["text"] for w in raw_words)
        if not _localized_label_tokens_present(["SK428MJ", *labels.values()], text):
            raise ValueError("T2203 SK428MJ page-67 localized sources are incomplete")
        horizontals, verticals = [], []
        def add_segment(x0,y0,x1,y1):
            if abs(y0-y1)<.1: horizontals.append((float(y0),*sorted((float(x0),float(x1)))))
            elif abs(x0-x1)<.1: verticals.append((float(x0),*sorted((float(y0),float(y1)))))
        for line_item in page.lines:
            add_segment(line_item["x0"],line_item["top"],line_item["x1"],line_item["bottom"])
        for rect in page.rects:
            x0,y0,x1,y1=(rect[key] for key in ("x0","top","x1","bottom"))
            add_segment(x0,y0,x1,y0); add_segment(x1,y0,x1,y1)
            add_segment(x1,y1,x0,y1); add_segment(x0,y1,x0,y0)
        for curve in page.curves:
            points=[(float(x),float(y)) for x,y in curve.get("pts",[])]
            for (x0,y0),(x1,y1) in zip(points,points[1:]): add_segment(x0,y0,x1,y1)

        def bottom_covers(y: float, x0: float, x1: float) -> bool:
            spans = sorted((lo, hi) for yy, lo, hi in horizontals
                           if abs(yy - y) < .3 and hi >= x0 - .6 and lo <= x1 + .6)
            covered = x0
            for lo, hi in spans:
                if lo > covered + .8:
                    break
                covered = max(covered, hi)
            return covered >= x1 - .8

        out = []
        for line, (x0, top, x1, bottom, divider) in rows.items():
            ax, ay = expected[line]
            markers = [w for w in words if w[4] == line and abs(w[0] - ax) < 1.5 and abs(w[1] - ay) < 1.5]
            if len(markers) != 1 or not bottom_covers(bottom, x0, x1):
                raise ValueError(f"T2203 SK428MJ line {line} anchor or cell boundary is missing")
            if not any(abs(x - divider) < .3 and y0 <= top + .3 and y1 >= bottom - .3
                       for x, y0, y1 in verticals):
                raise ValueError(f"T2203 SK428MJ line {line} cents divider is missing")
            out.append({
                "field_id": f"T2203:{edition_id}:sk428mj:tax-payable:line:{line}:0:decimal",
                "identifier_kind": "line", "printed_identifier": line,
                "section_id": "SK428MJ-tax-payable", "occurrence": 0, "value_type": "decimal",
                "description": labels[line] + ".", "page_index": 66,
                "bbox": [x0 + .5, top + .5, x1 - .5, bottom - .5],
                "label_bbox": list(map(float, markers[0][:4])),
                "coordinate_space": "pymupdf_page_top_left_points",
                "extraction_method": "t2203-sk428mj-tax-payable-page67-v1",
                "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
                "evidence": {"form_section": "SK428MJ Saskatchewan tax payable",
                             "printed_line": line, "box_number": {"34":"63554","39":"63557","43":"63640"}.get(line),
                             "localized_source_text": labels[line], "cell_rule_y": bottom,
                             "cell_x": [x0, x1], "decimal_divider_x": divider},
            })
        if len(out) != 14:
            raise ValueError("T2203 SK428MJ tax payable must yield fourteen fields")
        return out


def _extract_t2203_sk428mj_dependent_children_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Extract the two-row Saskatchewan dependent-child table on PDF page 67."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 SK428MJ dependent-child extraction requires an official language")
    en = language == "en"
    title = ("Details of dependent children born in 2007 or later" if en else
             "Détails sur les enfants à votre charge nés en 2007 ou après")
    labels = {
        "name": (("Child's name" if en else "Nom de l'enfant"), "Child's" if en else "Nom"),
        "relationship": (("Relationship to you" if en else "Lien de parenté avec vous"), "Relationship" if en else "Lien"),
        "year": (("Year" if en else "Année"), "Year" if en else "Année"),
        "month": (("Month" if en else "Mois"), "Month" if en else "Mois"),
        "day": (("Day" if en else "Jour"), "Day" if en else "Jour"),
        "sin": (("Social insurance number" if en else "Numéro d'assurance sociale"), "insurance" if en else "assurance"),
    }
    xs = ([30., 231., 342., 387., 432., 465., 582.] if en else
          [30., 219., 333., 381., 423., 456., 582.])
    row_edges = ([360., 372., 384.] if en else [405., 417., 429.])
    with pdfplumber.open(BytesIO(pdf_bytes)) as doc:
        if len(doc.pages) <= 66:
            raise ValueError("T2203 SK428MJ dependent-child page 67 is missing")
        page = doc.pages[66]
        raw_words = page.extract_words(x_tolerance=1.5, y_tolerance=3)
        text = " ".join(word["text"] for word in raw_words)
        if not _localized_label_tokens_present([title, *(label for label, _ in labels.values())], text):
            raise ValueError("T2203 SK428MJ localized dependent-child labels are incomplete")
        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []
        def add_segment(x0,y0,x1,y1):
            if abs(y0-y1)<.1: horizontal.append((float(y0),*sorted((float(x0),float(x1)))))
            elif abs(x0-x1)<.1: vertical.append((float(x0),*sorted((float(y0),float(y1)))))
        for line_item in page.lines:
            add_segment(line_item["x0"],line_item["top"],line_item["x1"],line_item["bottom"])
        for rect in page.rects:
            x0,y0,x1,y1=(rect[key] for key in ("x0","top","x1","bottom"))
            add_segment(x0,y0,x1,y0); add_segment(x1,y0,x1,y1)
            add_segment(x1,y1,x0,y1); add_segment(x0,y1,x0,y0)
        for curve in page.curves:
            points=[(float(x),float(y)) for x,y in curve.get("pts",[])]
            for (x0,y0),(x1,y1) in zip(points,points[1:]): add_segment(x0,y0,x1,y1)

        def covered(spans, target, lo, hi):
            relevant = sorted((a, b) for pos, a, b in spans
                              if abs(pos - target) < .35 and b >= lo - .6 and a <= hi + .6)
            end = lo
            for a, b in relevant:
                if a > end + .8:
                    break
                end = max(end, b)
            return end >= hi - .8

        words = [(w["x0"],w["top"],w["x1"],w["bottom"],w["text"],0,0,0) for w in raw_words]
        anchors = {}
        for col, (header, needle) in enumerate(labels.values()):
            lo, hi = xs[col], xs[col + 1]
            matches = [w for w in words if needle.casefold() in w[4].casefold()
                       and w[1] < row_edges[0] - 5
                       and lo - 1 <= (w[0] + w[2]) / 2 <= hi + 1]
            if len(matches) != 1:
                raise ValueError(f"T2203 SK428MJ child-table {header} anchor is not unique")
            anchors[list(labels)[col]] = list(map(float, matches[0][:4]))
        for edge in row_edges:
            if not covered(horizontal, edge, xs[0], xs[-1]):
                raise ValueError("T2203 SK428MJ dependent-child row boundary is incomplete")
        for x in xs:
            if not covered(vertical, x, row_edges[0], row_edges[-1]):
                raise ValueError("T2203 SK428MJ dependent-child column boundary is incomplete")
        localized = {
            "name": "child's name" if en else "nom de l'enfant",
            "relationship": "relationship to you" if en else "lien de parenté avec vous",
            "year": "date of birth, year" if en else "date de naissance, année",
            "month": "date of birth, month" if en else "date de naissance, mois",
            "day": "date of birth, day" if en else "date de naissance, jour",
            "sin": "social insurance number (if available)" if en else "numéro d'assurance sociale (s'il y a lieu)",
        }
        out = []
        for row in range(2):
            for col, key in enumerate(labels):
                x0, x1 = xs[col], xs[col + 1]
                top, bottom = row_edges[row:row + 2]
                if not covered(horizontal, top, x0, x1) or not covered(horizontal, bottom, x0, x1):
                    raise ValueError(f"T2203 SK428MJ dependent-child row {row + 1} {key} is not bounded")
                out.append({
                    "field_id": f"T2203:{edition_id}:sk428mj:dependent_child:{row + 1}:{key}:0:text",
                    "identifier_kind": "table_cell", "printed_identifier": None,
                    "section_id": "SK428MJ-dependent-children", "occurrence": row,
                    "value_type": "text", "description": f"SK428MJ dependent child {row + 1}: {localized[key]}.",
                    "page_index": 66, "bbox": [x0 + .7, top + .7, x1 - .7, bottom - .7],
                    "label_bbox": anchors[key], "coordinate_space": "pymupdf_page_top_left_points",
                    "extraction_method": "t2203-sk428mj-dependent-children-page67-v1",
                    "status": "geometry_candidate_review_required",
                    "evidence": {"form_section": "SK428MJ Saskatchewan tax payable",
                                 "table_title": title, "table_row": row + 1,
                                 "table_column": key, "localized_column_header": labels[key][0],
                                 "anchor_text": labels[key][1],
                                 "optional": key == "sin", "preserve_as_text": True,
                                 "source_page_index": 66},
                })
        if len(out) != 12:
            raise ValueError("T2203 SK428MJ dependent-child table must yield twelve cells")
        return out


def _extract_t2203_sks2mj_page68_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map Saskatchewan spouse-transfer Schedule SK(S2)MJ on PDF page 68."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 SK(S2)MJ page-68 extraction requires an official language")
    en = language == "en"
    title = ("Saskatchewan Amounts Transferred from your Spouse or Common-Law Partner" if en else
             "Montants de la Saskatchewan transférés de votre époux ou conjoint de fait")
    labels = ({
        "1": "Amount for dependent children born in 2007 or later",
        "2": "Age amount", "3": "Senior supplementary amount", "4": "Pension income amount",
        "5": "Disability amount", "6": "Add lines 1 to 5", "7": "Spouse's or common-law partner's taxable income",
        "8": "Amount from line 58040 of their Form SK428", "9": "Amount from line 31 of their Form SK428",
        "10": "Amount from line 58560 of their Form SK428", "11": "Add lines 8 to 10",
        "12": "Spouse's or common-law partner's adjusted taxable income",
        "13": "Saskatchewan amounts transferred from your spouse or common-law partner",
    } if en else {
        "1": "Montant pour enfants à charge nés en 2007 ou après", "2": "Montant en raison de l'âge",
        "3": "Montant supplémentaire en raison de l'âge", "4": "Montant pour revenu de pension",
        "5": "Montant pour personnes handicapées", "6": "Additionnez les lignes 1 à 5",
        "7": "Revenu imposable de votre époux ou conjoint de fait",
        "8": "Montant de la ligne 58040 de son formulaire SK428",
        "9": "Montant de la ligne 31 de son formulaire SK428",
        "10": "Montant de la ligne 58560 de son formulaire SK428",
        "11": "Additionnez les lignes 8 à 10",
        "12": "Revenu imposable rajusté de votre époux ou conjoint de fait",
        "13": "Montants de la Saskatchewan transférés de votre époux ou conjoint de fait",
    })
    # Printed line, value rectangle, cents divider, top/bottom, marker origin,
    # and whether an operator gutter must be excluded from the writable area.
    specs = [
        ("1", 488.8, 570.3, 552., 198., 222., 576., 213., False),
        ("2", 488.8, 570.3, 552., 222., 246., 576., 237., True),
        ("3", 488.8, 570.3, 552., 246., 270., 576., 261., True),
        ("4", 488.8, 570.3, 552., 270., 294., 576., 285., True),
        ("5", 488.8, 570.3, 552., 294., 318., 576., 309., True),
        ("6", 488.8, 570.3, 552., 318., 330., 576., 321., True),
        ("7", 389.8, 471.3, 453., 357., 381., 477., 372., False),
        ("8", 290.8, 372.3, 354., 384., 396., 378., 387., False),
        ("9", 290.8, 372.3, 354., 396., 408., 378., 399., True),
        ("10", 290.8, 372.3, 354., 408., 420., 378., 411., True),
        ("11", 389.8, 471.3, 453., 420., 432., 477., 423., True),
        ("12", 488.8, 570.3, 552., 432., 456., 576., 447., True),
        ("13", 488.5, 570.5, 552., 456., 489., 576., 480., True),
    ]
    if not en:
        # The first six amount rows and markers are three points higher in French.
        specs = [(line, x0, x1, div, top - 3., bottom - 3., mx, my - 3., op)
                 if line in {"1", "2", "3", "4", "5", "6"} else
                 (line, x0, x1, div, top, bottom, mx, my, op)
                 for line, x0, x1, div, top, bottom, mx, my, op in specs]
    with pdfplumber.open(BytesIO(pdf_bytes)) as doc:
        if len(doc.pages) <= 67:
            raise ValueError("T2203 SK(S2)MJ page 68 is missing")
        page = doc.pages[67]
        raw_words = page.extract_words(x_tolerance=1.5, y_tolerance=3)
        text = " ".join(w["text"] for w in raw_words)
        required = [title, "53,463" if en else "53 463 $", "10.5%" if en else "10,5 %", "58640", *labels.values()]
        if not _localized_label_tokens_present(required, text):
            raise ValueError("T2203 SK(S2)MJ page-68 localized content does not match")
        horizontals: list[tuple[float, float, float]] = []
        verticals: list[tuple[float, float, float]] = []
        def add_segment(x0,y0,x1,y1):
            if abs(y0-y1)<.1: horizontals.append((float(y0),*sorted((float(x0),float(x1)))))
            elif abs(x0-x1)<.1: verticals.append((float(x0),*sorted((float(y0),float(y1)))))
        for line_item in page.lines:
            add_segment(line_item["x0"],line_item["top"],line_item["x1"],line_item["bottom"])
        for rect in page.rects:
            x0,y0,x1,y1=(rect[key] for key in ("x0","top","x1","bottom"))
            add_segment(x0,y0,x1,y0); add_segment(x1,y0,x1,y1)
            add_segment(x1,y1,x0,y1); add_segment(x0,y1,x0,y0)
        for curve in page.curves:
            points=[(float(x),float(y)) for x,y in curve.get("pts",[])]
            for (x0,y0),(x1,y1) in zip(points,points[1:]): add_segment(x0,y0,x1,y1)
        words = [(w["x0"],w["top"],w["x1"],w["bottom"],w["text"],0,0,0) for w in raw_words]
        out = []
        for line, left, right, divider, top, bottom, marker_x, marker_y, operator in specs:
            x0 = left + (12. if operator else 0.)
            markers = [w for w in words if w[4] == line and abs(w[0] - marker_x) < 1.
                       and abs(w[1] - marker_y) < 1.5]
            covered = x0
            for lo, hi in sorted((lo, hi) for y, lo, hi in horizontals
                                 if abs(y - bottom) < .3 and hi >= x0 - .7 and lo <= right + .7):
                if lo > covered + .8:
                    break
                covered = max(covered, hi)
            has_divider = any(abs(x - divider) < .3 and y0 - .3 <= top and y1 + 1.3 >= bottom
                              for x, y0, y1 in verticals)
            if len(markers) != 1 or covered < right - .8 or not has_divider:
                raise ValueError(f"T2203 SK(S2)MJ line {line} geometry is missing")
            occurrence = 1 if line == "7" else 0
            out.append({
                "field_id": f"T2203:{edition_id}:sks2mj:page68:line:{line}:{occurrence}:decimal",
                "identifier_kind": "line", "printed_identifier": line,
                "section_id": "SK(S2)MJ-spouse-transfer", "occurrence": occurrence,
                "value_type": "decimal", "description": f"SK(S2)MJ line {line}: {labels[line]}.",
                "page_index": 67, "bbox": [x0 + .5, top + .5, right - .5, bottom - .5],
                "label_bbox": list(map(float, markers[0][:4])),
                "coordinate_space": "pymupdf_page_top_left_points",
                "extraction_method": "t2203-sks2mj-page68-v1",
                "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
                "evidence": {"form_section": "Schedule SK(S2)MJ Saskatchewan spouse transfer",
                             "printed_line": line, "localized_source_text": labels[line],
                             "cell_x": [x0, right], "cell_y": [top, bottom],
                             "decimal_divider_x": divider, "operator_excluded": operator,
                             "fixed_constants": {"4": ["$1,000 maximum" if en else "maximum 1 000 $"],
                                                 "7": ["$53,463 threshold", "10.5% divisor"] if en else
                                                      ["seuil de 53 463 $", "diviseur de 10,5 %"]}.get(line, [])},
            })
        # The high-income branch has a separate handwritten input for the
        # spouse's SK428 line 8 amount, followed by the calculated line-7
        # result. Both share the printed line-7 marker.
        source_left, source_right = ((230.75, 312.25) if en else (221.75, 303.25))
        source_divider = 294. if en else 285.
        source_top, source_bottom = 369., 381.
        source_markers = [w for w in words if w[4] == "7" and abs(w[0] - 477.) < 1.
                          and abs(w[1] - (372. if en else 372.)) < 1.5]
        source_covered = max((hi for y, lo, hi in horizontals
                              if abs(y - source_bottom) < .3 and lo <= source_left + .8
                              and hi >= source_right - .8), default=0.)
        source_has_divider = any(abs(x - source_divider) < .3
                                 and y0 - .3 <= source_top and y1 + 1.3 >= source_bottom
                                 for x, y0, y1 in verticals)
        if (len(source_markers) != 1 or source_covered < source_right - .8
                or not source_has_divider):
            raise ValueError("T2203 SK(S2)MJ line-7 branch source geometry is missing")
        out.append({
            "field_id": f"T2203:{edition_id}:sks2mj:page68:line:7:0:decimal",
            "identifier_kind": "line", "printed_identifier": "7",
            "section_id": "SK(S2)MJ-spouse-transfer", "occurrence": 0,
            "value_type": "decimal",
            "description": ("SK(S2)MJ line 7 branch input: amount from line 8 of spouse's Form SK428." if en else
                            "Entrée de la ligne 7 de l'annexe SK(S2)MJ : montant de la ligne 8 du formulaire SK428 de l'époux."),
            "page_index": 67, "bbox": [source_left + .5, source_top + .5, source_right - .5, source_bottom - .5],
            "label_bbox": list(map(float, source_markers[0][:4])),
            "coordinate_space": "pymupdf_page_top_left_points",
            "extraction_method": "t2203-sks2mj-page68-v1",
            "status": "geometry_candidate_review_required", "decimal_divider_x": source_divider,
            "evidence": {"form_section": "Schedule SK(S2)MJ Saskatchewan spouse transfer",
                         "printed_line": "7", "occurrence": 0,
                         "localized_source_text": "Amount from line 8 of their Form SK428" if en else
                                                  "Montant de la ligne 8 de son formulaire SK428",
                         "cell_x": [source_left, source_right], "cell_y": [source_top, source_bottom],
                         "decimal_divider_x": source_divider, "operator_excluded": False,
                         "branch_role": "high_income_source_amount"},
        })
        if len(out) != 14:
            raise ValueError("T2203 SK(S2)MJ page 68 must yield fourteen amount fields")
        return out


def _extract_t2203_sks12mj_page70_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map the receipt grid and writable amounts on Saskatchewan Schedule SK(S12)MJ."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 SK(S12)MJ page-70 extraction requires an official language")
    en = language == "en"
    headers = ({
        "date": "Date on sales slip or contract",
        "supplier": "Supplier or contractor Name",
        "gst_hst": "GST/HST No. (if applicable)",
        "description": "Description",
        "amount": "Amount paid (including all applicable taxes)",
    } if en else {
        "date": "Date sur la facture ou le contrat",
        "supplier": "Fournisseur ou entrepreneur Nom",
        "gst_hst": "Numéro de la TPS/TVH (s'il y a lieu)",
        "description": "Description",
        "amount": "Montant payé (toutes taxes comprises)",
    })
    labels = ({
        "1": "Total eligible expenses", "3": "Line 1 minus line 2",
        "4": "Amount of eligible expenses included in the amount on line 3 being claimed by other eligible family members",
        "5": "Home renovation expenses",
    } if en else {
        "1": "Total des dépenses admissibles", "3": "Ligne 1 moins ligne 2",
        "4": "Montant des dépenses admissibles inclus à la ligne 3 et demandé par d'autres membres admissibles de votre famille",
        "5": "Dépenses pour la rénovation domiciliaire",
    })
    title = "Saskatchewan Home Renovation Tax Credit" if en else "Crédit d'impôt de la Saskatchewan pour la rénovation domiciliaire"
    row_count = 21 if en else 24
    table_top = 213. if en else 219.
    table_bottom = table_top + 12. * row_count
    calc_specs = ([
        ("1", 468., 492., 483.), ("3", 504., 516., 507.),
        ("4", 516., 540., 531.), ("5", 540., 564., 555.),
    ] if en else [
        ("1", 510., 534., 525.), ("3", 546., 558., 549.),
        ("4", 558., 570., 561.), ("5", 570., 603., 594.),
    ])
    column_ranges = {
        "date": (24., 96.), "supplier": (96., 225.), "gst_hst": (225., 303.),
        "description": (303., 489.), "amount": (489., 570.),
    }
    with pdfplumber.open(BytesIO(pdf_bytes)) as doc:
        if len(doc.pages) <= 69:
            raise ValueError("T2203 SK(S12)MJ page 70 is missing")
        page = doc.pages[69]
        raw_words=page.extract_words(x_tolerance=1.5,y_tolerance=3)
        words=[(w["x0"],w["top"],w["x1"],w["bottom"],w["text"],0,0,0) for w in raw_words]
        text=" ".join(w["text"] for w in raw_words)
        required=[title,headers["date"].split()[0],headers["description"],labels["1"],labels["3"],"58340","5,000" if en else "5 000"]
        if not _localized_label_tokens_present(required,text):
            raise ValueError("T2203 SK(S12)MJ page-70 localized text does not match")
        horizontals: list[tuple[float,float,float]]=[]
        verticals: list[tuple[float,float,float]]=[]
        def add_segment(x0,y0,x1,y1):
            if abs(y0-y1)<.1: horizontals.append((float(y0),*sorted((float(x0),float(x1)))))
            elif abs(x0-x1)<.1: verticals.append((float(x0),*sorted((float(y0),float(y1)))))
        for line_item in page.lines:
            add_segment(line_item["x0"],line_item["top"],line_item["x1"],line_item["bottom"])
        for rect in page.rects:
            x0,y0,x1,y1=(rect[key] for key in ("x0","top","x1","bottom"))
            add_segment(x0,y0,x1,y0); add_segment(x1,y0,x1,y1)
            add_segment(x1,y1,x0,y1); add_segment(x0,y1,x0,y0)
        for curve in page.curves:
            points=[(float(x),float(y)) for x,y in curve.get("pts",[])]
            for (x0,y0),(x1,y1) in zip(points,points[1:]): add_segment(x0,y0,x1,y1)

        def header_bbox(key: str) -> list[float]:
            left, right = column_ranges[key]
            selected = [w for w in words if 165. <= w[1] < table_top and
                        w[0] >= left - .1 and w[2] <= right + .1]
            if not selected:
                raise ValueError(f"T2203 SK(S12)MJ {key} column heading is missing")
            return [min(w[0] for w in selected), min(w[1] for w in selected),
                    max(w[2] for w in selected), max(w[3] for w in selected)]

        label_boxes = {key: header_bbox(key) for key in headers}
        anchor_labels = ({"date": "Date", "supplier": "Name", "gst_hst": "GST/HST",
                          "description": "Description", "amount": "Amount paid"} if en else
                         {"date": "Date", "supplier": "Nom", "gst_hst": "TPS/TVH",
                          "description": "Description", "amount": "Montant payé"})
        # Check each actual row rule and amount cents divider before emitting any cells.
        for row in range(row_count + 1):
            y = table_top + 12. * row
            for left, right in ((24., 96.), (96., 225.), (225., 303.), (303., 489.), (489., 570.)):
                covered = max((hi for yy, lo, hi in horizontals
                               if abs(yy - y) < .35 and lo <= left + .5 and hi >= right - .5), default=0.)
                if covered < right - .5:
                    raise ValueError(f"T2203 SK(S12)MJ receipt row boundary {row} is missing")
        plus_words = [w for w in words if w[4] == "+" and abs(w[0] - 491.8) < 1.]
        if len(plus_words) != row_count - 1:
            raise ValueError("T2203 SK(S12)MJ receipt-row count differs from the localized PDF")
        fields: list[dict[str, Any]] = []
        method = "t2203-sks12mj-page70-v1"
        for row in range(row_count):
            top = table_top + 12. * row
            bottom = top + 12.
            for key in ("date", "supplier", "gst_hst", "description", "amount"):
                left, right = column_ranges[key]
                if key == "amount" and row:
                    left = 500.75
                if key == "amount":
                    divider_ok = any(abs(x - 552.) < .35 and y0 <= top + .5 and y1 >= bottom - .5
                                     for x, y0, y1 in verticals)
                    if not divider_ok:
                        raise ValueError(f"T2203 SK(S12)MJ receipt amount row {row + 1} has no cents divider")
                field_type = "decimal" if key == "amount" else "text"
                row_no = row + 1
                description = (f"Receipt row {row_no}: {headers[key]}." if en else
                               f"Ligne de reçu {row_no} : {headers[key]}.")
                fields.append({
                    "field_id": f"T2203:{edition_id}:sks12mj:page70:receipt:row:{row_no:02d}:{key}:0:{field_type}",
                    "identifier_kind": "table_cell", "printed_identifier": f"receipt-row-{row_no:02d}-{key}",
                    "section_id": "SK(S12)MJ-receipts", "occurrence": 0,
                    "value_type": field_type, "description": description,
                    "page_index": 69, "bbox": [left + .5, top + .5, right - .5, bottom - .5],
                    "label_bbox": label_boxes[key], "coordinate_space": "pymupdf_page_top_left_points",
                    "extraction_method": method, "status": "geometry_candidate_review_required",
                    "decimal_divider_x": 552. if key == "amount" else None,
                    "evidence": {"form_section": "Schedule SK(S12)MJ eligible renovation receipts",
                                 "localized_source_text": headers[key], "runtime_anchor_text": anchor_labels[key],
                                 "row": row_no,
                                 "row_count": row_count, "cell_x": [left, right],
                                 "cell_y": [top, bottom], "decimal_divider_x": 552. if key == "amount" else None,
                                 "operator_excluded": key == "amount" and row > 0},
                })
        line_labels = {
            "1": "Total eligible expenses" if en else "Total des dépenses admissibles",
            "3": "Line 1 minus line 2" if en else "Ligne 1 moins ligne 2",
            "4": labels["4"],
            "5": "Line 3 minus line 4 (if negative, enter \"0\")" if en else
                 "Ligne 3 moins ligne 4 (si négatif, inscrivez « 0 »)",
        }
        for line, top, bottom, marker_y in calc_specs:
            markers = [w for w in words if w[4] == line and abs(w[0] - 576.) < 1.
                       and abs(w[1] - marker_y) < 1.5]
            right = 570.25 if en else 570.5
            left = 500.75
            if len(markers) != 1 or not any(abs(y - bottom) < .35 and lo <= left + .1 and hi >= right - .5
                                            for y, lo, hi in horizontals):
                raise ValueError(f"T2203 SK(S12)MJ line {line} cell or marker is missing")
            if not any(abs(x - 552.) < .35 and y0 <= top + .5 and y1 >= bottom - .5
                       for x, y0, y1 in verticals):
                raise ValueError(f"T2203 SK(S12)MJ line {line} cents divider is missing")
            fields.append({
                "field_id": f"T2203:{edition_id}:sks12mj:page70:line:{line}:0:decimal",
                "identifier_kind": "line", "printed_identifier": line,
                "section_id": "SK(S12)MJ-renovation-credit", "occurrence": 0,
                "value_type": "decimal", "description": f"SK(S12)MJ line {line}: {line_labels[line]}.",
                "page_index": 69, "bbox": [left + .5, top + .5, right - .5, bottom - .5],
                "label_bbox": list(map(float, markers[0][:4])),
                "coordinate_space": "pymupdf_page_top_left_points",
                "extraction_method": method, "status": "geometry_candidate_review_required",
                "decimal_divider_x": 552.,
                "evidence": {"form_section": "Schedule SK(S12)MJ Saskatchewan home renovation tax credit",
                             "printed_line": line, "localized_source_text": line_labels[line],
                             "cell_x": [left, right], "cell_y": [top, bottom],
                             "decimal_divider_x": 552., "operator_excluded": True,
                             "fixed_constants": (["$5,000 standard maximum", "$6,000 if all eligible family members are age 65+", "$1,000 base amount"] if en else
                                                 ["maximum standard de 5 000 $", "maximum de 6 000 $ si tous les membres admissibles ont 65 ans ou plus", "montant de base de 1 000 $"]) if line in {"1", "3", "5"} else []},
            })
        if len(fields) != row_count * 5 + 4:
            raise ValueError("T2203 SK(S12)MJ page 70 candidate count is inconsistent")
        return fields


def _extract_t2203_sk428mj_page71_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map writable age, spouse, dependant, and infirm-dependant cells on SK428MJ."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 SK428MJ page 71 requires an official language")
    en = language == "en"
    with pdfplumber.open(BytesIO(pdf_bytes)) as doc:
        if len(doc.pages) <= 70:
            raise ValueError("T2203 SK428MJ worksheet page 71 is missing")
        page = doc.pages[70]
        raw_words=page.extract_words(x_tolerance=1.5,y_tolerance=3)
        text=" ".join(word["text"] for word in raw_words)
        required = (("Worksheet SK428MJ", "Age amount", "Spouse or common-law partner amount",
                     "Amount for an eligible dependant", "Amount for infirm dependants age 18 or older",
                     "58080", "58120", "58160", "58200") if en else
                    ("Feuille de travail SK428MJ", "Montant en raison de l'âge",
                     "Montant pour époux ou conjoint de fait", "Montant pour une personne à charge admissible",
                     "personnes à charge âgées de 18 ans ou plus ayant une déficience",
                     "58080", "58120", "58160", "58200"))
        if not _localized_label_tokens_present(list(required),text):
            raise ValueError("T2203 SK428MJ page 71 localized worksheet text does not match")

        # Each tuple is section, printed step, occurrence, box, cents divider,
        # lower rule, and printed step marker. Fixed printed amounts/rates are
        # deliberately excluded. French rows are measured independently.
        rows: list[tuple[str, str, int, tuple[float,float,float,float], float, float, float]] = []
        def add(section, step, occurrence, box, divider, bottom, marker_y):
            rows.append((section, step, occurrence, box, divider, bottom, marker_y))
        age = [
            ("2", (389.75,198.,471.25,210.),453.),
            ("4", (401.75,222.,471.25,234.),453.),
            ("6", (500.75,246.,570.25,258.),552.),
            ("7", (500.75,258.,570.5,282.),552.),
        ]
        for step, box, divider in age:
            dy = -3. if not en else 0.
            add("58080", step, 0, (box[0],box[1]+dy,box[2],box[3]+dy), divider, box[3]+dy,
                {"2":205.5,"4":229.5,"6":253.5,"7":277.5}[step] + dy)
        for section, top in (("58120",330.),("58160",414.)):
            dy = -3. if not en else 0.
            for step, box, divider in (
                ("2",(500.75,top,570.25,top+12),552.),
                ("3",(500.75,top+12,570.5,top+36),552.),
            ):
                add(section,step,0,(box[0],box[1]+dy,box[2],box[3]+dy),divider,box[3]+dy,
                (top+7.5 if step=="2" else top+31.5)+dy)
        dep_rows = (("2",525.,549.,544.5),("3",549.,573.,568.5),
                    ("4",573.,597.,592.5),("5",597.,621.,616.5)) if not en else (
                    ("2",531.,543.,538.5),("3",543.,564.,559.5),
                    ("4",564.,585.,580.5),("5",585.,606.,601.5))
        dep_boxes = [(290.75,372.25,354.),(389.75,471.25,453.),(488.75,570.25,552.)]
        for occurrence,(x0,x1,divider) in enumerate(dep_boxes):
            for step, y0, y1, marker_y in dep_rows:
                add("58200",step,occurrence,(x0+12.,y0,x1,y1),divider,y1,marker_y)
        total = (488.5,606. if en else 621.,570.5,630. if en else 645.)
        add("58200","6",0,total,552.,total[3],625.5 if en else 640.5)

        horizontal: list[tuple[float,float,float]] = []
        vertical: list[tuple[float,float,float]] = []
        def add_segment(x0,y0,x1,y1):
            if abs(y0-y1)<.1: horizontal.append((float(y0),*sorted((float(x0),float(x1)))))
            elif abs(x0-x1)<.1: vertical.append((float(x0),*sorted((float(y0),float(y1)))))
        for line_item in page.lines:
            add_segment(line_item["x0"],line_item["top"],line_item["x1"],line_item["bottom"])
        for rect in page.rects:
            x0,y0,x1,y1=(rect[key] for key in ("x0","top","x1","bottom"))
            add_segment(x0,y0,x1,y0); add_segment(x1,y0,x1,y1)
            add_segment(x1,y1,x0,y1); add_segment(x0,y1,x0,y0)
        for curve in page.curves:
            points=[(float(x),float(y)) for x,y in curve.get("pts",[])]
            for (x0,y0),(x1,y1) in zip(points,points[1:]): add_segment(x0,y0,x1,y1)
        words=[(w["x0"],w["top"],w["x1"],w["bottom"],w["text"],0,0,0) for w in raw_words]
        out=[]
        for section,step,occurrence,box,divider,bottom,marker_y in rows:
            x0,y0,x1,y1=box
            matching=sorted((left,right) for y,left,right in horizontal if abs(y-bottom)<.2)
            covered=x0+.5
            for left,right in matching:
                if left<=covered+.2:
                    covered=max(covered,right)
            if covered < x1-.5:
                raise ValueError(f"T2203 SK428MJ {section} step {step} occurrence {occurrence} lower edge is missing")
            if not any(abs(x-divider)<.2 and a<=y1+.2 and b>=y1-.2 for x,a,b in vertical):
                # The final result cells have a separate vertical decimal divider.
                raise ValueError(f"T2203 SK428MJ {section} step {step} decimal divider is missing")
            marker_x = (477. if section=="58080" and step in {"2","4"} else 576.)
            marker = [w for w in words if w[4]==step and abs((w[1]+w[3])/2-marker_y)<4
                      and (w[0]>=marker_x-3 if section != "58200" else abs(w[0]-marker_x)<12)]
            # Repeated table rows share printed step numbers across columns;
            # row identity and column occurrence are preserved independently.
            if not marker and section == "58200":
                marker = [w for w in words if w[4]==step and abs((w[1]+w[3])/2-marker_y)<4]
            if not marker:
                raise ValueError(f"T2203 SK428MJ {section} step {step} printed marker is missing")
            label=list(map(float,marker[0][:4]))
            descriptions = {
                "58080": (f"SK428MJ age amount worksheet step {step}." if en else f"Étape {step} du calcul du montant en raison de l'âge du SK428MJ."),
                "58120": (f"SK428MJ spouse amount worksheet step {step}." if en else f"Étape {step} du calcul du montant pour époux du SK428MJ."),
                "58160": (f"SK428MJ eligible dependant worksheet step {step}." if en else f"Étape {step} du calcul du montant pour personne à charge admissible du SK428MJ."),
                "58200": (f"SK428MJ infirm dependant {occurrence+1}, worksheet step {step}." if en else f"Personne à charge ayant une déficience {occurrence+1}, étape {step}, du SK428MJ."),
            }
            out.append({
                "field_id":f"T2203:{edition_id}:sk428mj-page71:{section}:{step}:{occurrence}:decimal",
                "identifier_kind":"worksheet_step","printed_identifier":step,"section_id":section,
                "occurrence":occurrence,"value_type":"decimal","description":descriptions[section],
                "page_index":70,"bbox":[x0+.5,y0+.5,x1-.5,y1-.5],"label_bbox":label,
                "coordinate_space":"pymupdf_page_top_left_points","decimal_divider_x":divider,
                "extraction_method":"t2203-sk428mj-page71-v1","status":"geometry_candidate_review_required",
                "evidence":{"form_section":section,"worksheet_step":step,"localized_source_text":text,
                    "cell_bounds":[x0,y0,x1,y1],"decimal_divider_x":divider,"fixed_values_excluded":True,
                    "occurrence_context":f"dependant_{occurrence+1}" if section=="58200" else None},
            })
        if len(out)!=21:
            raise ValueError(f"T2203 SK428MJ page 71 expected 21 writable values, found {len(out)}")
        return out


def _extract_t2203_sk428mj_page72_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map Saskatchewan caregiver and disability worksheet cells on PDF page 72."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 SK428MJ page 72 requires an official language")
    en = language == "en"
    with pdfplumber.open(BytesIO(pdf_bytes)) as doc:
        if len(doc.pages) <= 71:
            raise ValueError("T2203 SK428MJ worksheet page 72 is missing")
        page = doc.pages[71]
        raw_words=page.extract_words(x_tolerance=1.5,y_tolerance=3)
        text=" ".join(word["text"] for word in raw_words)
        headings = (
            ("Line 58400 – Caregiver amount", "Line 58440 – Disability amount for self",
             "Line 58480 – Disability amount transferred from a dependant") if en else
            ("Ligne 58400 – Montant pour aidants naturels",
             "Ligne 58440 – Montant pour personnes handicapées pour soi-même",
             "Ligne 58480 – Montant pour personnes handicapées transféré d'une personne à charge")
        )
        if any(not _localized_label_tokens_present([heading],text) for heading in headings):
            raise ValueError("T2203 SK428MJ page 72 localized worksheet text does not match")

        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []
        def add_segment(x0,y0,x1,y1):
            if abs(y0-y1)<.1: horizontal.append((float(y0),*sorted((float(x0),float(x1)))))
            elif abs(x0-x1)<.1: vertical.append((float(x0),*sorted((float(y0),float(y1)))))
        for line_item in page.lines:
            add_segment(line_item["x0"],line_item["top"],line_item["x1"],line_item["bottom"])
        for rect in page.rects:
            x0,y0,x1,y1=(rect[key] for key in ("x0","top","x1","bottom"))
            add_segment(x0,y0,x1,y0); add_segment(x1,y0,x1,y1)
            add_segment(x1,y1,x0,y1); add_segment(x0,y1,x0,y0)
        for curve in page.curves:
            points=[(float(x),float(y)) for x,y in curve.get("pts",[])]
            for (x0,y0),(x1,y1) in zip(points,points[1:]): add_segment(x0,y0,x1,y1)
        words=[(w["x0"],w["top"],w["x1"],w["bottom"],w["text"],0,0,0) for w in raw_words]
        specs: list[tuple[str, int, float, float, float, float, float, float]] = []
        # The French caregiver grid is 12 points lower. The three dependant
        # columns repeat steps 2–5; line 6 is the single total cell.
        columns = ((302.8, 372.3, 354.), (401.8, 471.3, 453.), (500.8, 570.5, 552.))
        caregiver_shift = 12. if not en else 0.
        for occurrence, (x0, x1, divider) in enumerate(columns):
            for step, bottom in zip(("2", "3", "4", "5"), (114., 138., 162., 186.)):
                specs.append(("58400", occurrence, x0, x1, divider,
                              bottom - 12. + caregiver_shift, bottom + caregiver_shift,
                              bottom - 9. + caregiver_shift))
        specs.append(("58400", 0, *columns[2], 198. + caregiver_shift,
                      210. + caregiver_shift, 198. if en else 213.))

        # Row 3 is 24 points tall in English and 33 in French because its
        # localized instruction wraps. Later rows are 12 points tall.
        self_rows = {
            "en": {"3": (290.8, 372.3, 354., 300., 312., 303.),
                   "5": (302.8, 372.3, 354., 324., 336., 327.),
                   "6": (401.8, 471.3, 453., 336., 348., 339.),
                   "7": (500.8, 570.5, 552., 360., 372., 363.)},
            "fr": {"3": (290.8, 372.3, 354., 312., 324., 315.),
                   "5": (302.8, 372.3, 354., 348., 360., 351.),
                   "6": (401.8, 471.3, 453., 360., 372., 363.),
                   "7": (500.8, 570.5, 552., 384., 396., 387.)},
        }[language]
        for step, (x0, x1, divider, top, bottom, marker_y) in self_rows.items():
            specs.append(("58440", 0, x0, x1, divider, top, bottom, marker_y))

        transfer_rows = {
            "en": {"3": (290.8, 372.3, 354., 504., 528., 519.),
                   "5": (302.8, 372.3, 354., 540., 552., 543.),
                   "6": (401.8, 471.3, 453., 552., 564., 555.),
                   "7": (500.8, 570.5, 552., 564., 576., 567.),
                   "8": (500.8, 570.5, 552., 576., 588., 579.),
                   "9": (500.8, 570.5, 552., 588., 600., 591.),
                   "10": (500.8, 570.5, 552., 600., 612., 603.),
                   "11": (500.8, 570.5, 552., 612., 624., 615.),
                   "12": (500.8, 570.5, 552., 624., 648., 639.)},
            "fr": {"3": (290.8, 372.3, 354., 546., 570., 561.),
                   "5": (302.8, 372.3, 354., 594., 606., 597.),
                   "6": (401.8, 471.3, 453., 606., 618., 609.),
                   "7": (500.8, 570.5, 552., 618., 630., 621.),
                   "8": (500.8, 570.5, 552., 630., 642., 633.),
                   "9": (500.8, 570.5, 552., 642., 654., 645.),
                   "10": (500.8, 570.5, 552., 654., 666., 657.),
                   "11": (500.8, 570.5, 552., 666., 678., 669.),
                   "12": (500.8, 570.5, 552., 678., 702., 693.)},
        }[language]
        for step, (x0, x1, divider, top, bottom, marker_y) in transfer_rows.items():
            specs.append(("58480", 0, x0, x1, divider, top, bottom, marker_y))

        out: list[dict[str, Any]] = []
        for section, occurrence, x0, x1, divider, top, bottom, marker_y in specs:
            # Recover the printed step from the localized step-marker geometry.
            marker_x = 576. if section == "58400" else (
                378. if section == "58440" and x0 < 300 else
                477. if section == "58440" and x0 < 400 else
                576. if section == "58440" else
                378. if x0 < 300 else 477. if x0 < 400 else 576.
            )
            marker = [word for word in words if word[4] in {str(i) for i in range(1, 13)}
                      and abs(word[0] - marker_x) < 1.1 and abs(word[1] - marker_y) < 1.1]
            if len(marker) != 1:
                raise ValueError(f"T2203 SK428MJ page 72 {section} step marker is not unique at {marker_y}")
            step = str(marker[0][4])
            covered = x0
            for left, right in sorted((left, right) for y, left, right in horizontal
                                      if abs(y - bottom) < .2 and right >= x0 - .7 and left <= x1 + .7):
                if left > covered + .8:
                    break
                covered = max(covered, right)
            if covered < x1 - .7 or not any(abs(x - divider) < .25 and y0 - .2 <= top
                                            and y1 + 1.2 >= bottom for x, y0, y1 in vertical):
                raise ValueError(f"T2203 SK428MJ page 72 {section} step {step} cell geometry is missing")
            localized_section = {"58400": headings[0], "58440": headings[1], "58480": headings[2]}[section]
            title = {"58400": "caregiver amount", "58440": "disability amount for self",
                     "58480": "disability amount transferred from a dependant"}[section]
            if not en:
                title = {"58400": "montant pour aidants naturels",
                         "58440": "montant pour personnes handicapées pour soi-même",
                         "58480": "montant pour personnes handicapées transféré d'une personne à charge"}[section]
            out.append({
                "field_id": f"T2203:{edition_id}:sk428mj-page72:{section}:step:{step}:{occurrence}:decimal",
                "identifier_kind": "worksheet_step", "printed_identifier": step,
                "section_id": section, "occurrence": occurrence, "value_type": "decimal",
                "description": f"SK428MJ {title}, line {section}, step {step}"
                              + (f", dependant {occurrence + 1}." if section == "58400" else "."),
                "page_index": 71, "bbox": [x0 + .5, top + .5, x1 - .5, bottom - .5],
                "label_bbox": list(map(float, marker[0][:4])),
                "coordinate_space": "pymupdf_page_top_left_points",
                "decimal_divider_x": divider, "extraction_method": "t2203-sk428mj-page72-v1",
                "status": "geometry_candidate_review_required",
                "evidence": {"form_section": localized_section, "worksheet_step": step,
                    "occurrence": occurrence, "cell_bounds": [x0, top, x1, bottom],
                    "decimal_divider_x": divider, "fixed_amount_rows_excluded": True},
            })
        if len(out) != 26:
            raise ValueError(f"T2203 SK428MJ page 72 expected 26 writable values, found {len(out)}")
        return out


def _extract_t2203_sk428mj_page73_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map the Saskatchewan medical, dividend, and political worksheets on page 73."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 SK428MJ page 73 requires an official language")
    en = language == "en"
    headings = (("Line ME – Allowable amount of medical expenses for self, spouse or common-law partner, and your dependent children born in 2008 or later",
                 "Line 15 – Saskatchewan dividend tax credit", "Line 35 – Saskatchewan political contribution tax credit") if en else
                ("Ligne FM – Montant admissible des frais médicaux pour vous-même, votre époux ou conjoint de fait et vos enfants à charge nés en 2008 ou après",
                 "Ligne 15 – Crédit d'impôt de la Saskatchewan pour dividendes", "Ligne 35 – Crédit d'impôt de la Saskatchewan pour contributions politiques"))
    with pdfplumber.open(BytesIO(pdf_bytes)) as doc:
        if len(doc.pages) <= 72:
            raise ValueError("T2203 SK428MJ page 73 is missing")
        page = doc.pages[72]
        raw_words=page.extract_words(x_tolerance=1.5,y_tolerance=3)
        text=" ".join(word["text"] for word in raw_words)
        if any(not _localized_label_tokens_present([heading],text) for heading in headings):
            raise ValueError("T2203 SK428MJ page-73 localized headings do not match")
        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []
        words=[(w["x0"],w["top"],w["x1"],w["bottom"],w["text"],0,0,0) for w in raw_words]
        def add_segment(x0,y0,x1,y1):
            if abs(y0-y1)<.1: horizontal.append((float(y0),*sorted((float(x0),float(x1)))))
            elif abs(x0-x1)<.1: vertical.append((float(x0),*sorted((float(y0),float(y1)))))
        for line_item in page.lines:
            add_segment(line_item["x0"],line_item["top"],line_item["x1"],line_item["bottom"])
        for rect in page.rects:
            x0,y0,x1,y1=(rect[key] for key in ("x0","top","x1","bottom"))
            add_segment(x0,y0,x1,y0); add_segment(x1,y0,x1,y1)
            add_segment(x1,y1,x0,y1); add_segment(x0,y1,x0,y0)
        for curve in page.curves:
            points=[(float(x),float(y)) for x,y in curve.get("pts",[])]
            for (x0,y0),(x1,y1) in zip(points,points[1:]): add_segment(x0,y0,x1,y1)

        # section, printed step, occurrence/branch, left/right/divider, top/bottom,
        # printed marker x/y, identifier kind, branch key.
        specs: list[tuple[str, str, int, float, float, float, float, float, float, float, str, str]] = []
        for step, top, bottom, marker_y in (
            ("1", 69., 81., 72.), ("2", 81., 93., 84.),
            ("3", 93., 114. if en else 117., 105. if en else 108.),
        ):
            specs.append(("ME", step, 0, 500.8, 570.5, 552., top, bottom, 576., marker_y,
                          "worksheet_step", "medical"))
        dividend_rows = {
            "en": {"A": (290.8, 372.5, 354., 153., 165., 378., 156.),
                   "B": (302.8, 372.5, 354., 165., 177., 378., 168.),
                   "C": (302.8, 372.5, 354., 177., 189., 378., 180.),
                   "1": (500.8, 570.5, 552., 165., 177., 576., 168.),
                   "2": (500.8, 570.5, 552., 177., 189., 576., 180.),
                   "3": (500.8, 570.5, 552., 189., 210., 576., 201.)},
            "fr": {"A": (290.8, 372.5, 354., 153., 165., 378., 156.),
                   "B": (302.8, 372.5, 354., 165., 177., 378., 168.),
                   "C": (302.8, 372.5, 354., 177., 189., 378., 180.),
                   "1": (500.8, 570.5, 552., 165., 177., 576., 168.),
                   "2": (500.8, 570.5, 552., 177., 189., 576., 180.),
                   "3": (500.8, 570.5, 552., 189., 213., 576., 204.)},
        }[language]
        for identifier, (x0, x1, divider, top, bottom, marker_x, marker_y) in dividend_rows.items():
            specs.append(("DIV", identifier, 0, x0, x1, divider, top, bottom, marker_x, marker_y,
                          "source_amount" if identifier in {"A", "B"} else "worksheet_step", "dividend"))
        political_rows = {"en": {"1": (318., 330., 321.), "3": (342., 354., 345.),
                                 "5": (366., 378., 369.), "7": (390., 414., 405.)},
                          "fr": {"1": (318., 330., 321.), "3": (342., 354., 345.),
                                 "5": (366., 378., 369.), "7": (390., 420., 411.)}}[language]
        political_columns = (("up_to_400", 290.8, 372.5, 354.),
                             ("over_400_to_750", 389.8, 471.5, 453.),
                             ("over_750", 488.8, 570.5, 552.))
        for occurrence, (branch, x0, x1, divider) in enumerate(political_columns):
            for step, (top, bottom, marker_y) in political_rows.items():
                write_x = x0 if step == "1" else x0 + 12.
                specs.append(("POL", step, occurrence, write_x, x1, divider, top, bottom,
                              576., marker_y, "worksheet_step", branch))

        out: list[dict[str, Any]] = []
        for section, step, occurrence, x0, x1, divider, top, bottom, marker_x, marker_y, kind, branch in specs:
            markers = [word for word in words if word[4] == step and abs(word[0] - marker_x) < 1.1
                       and abs(word[1] - marker_y) < 1.1]
            if len(markers) != 1:
                raise ValueError(f"T2203 SK428MJ page 73 {section} step {step} marker is not unique")
            covered = x0
            for left, right in sorted((left, right) for y, left, right in horizontal
                                      if abs(y - bottom) < .2 and right >= x0 - .7 and left <= x1 + .7):
                if left > covered + .8:
                    break
                covered = max(covered, right)
            if (covered < x1 - .7 or not any(abs(x - divider) < .25 and y0 - .2 <= top
                                             and y1 + 1.2 >= bottom for x, y0, y1 in vertical)):
                raise ValueError(f"T2203 SK428MJ page 73 {section} step {step} cell geometry is missing")
            if section == "ME":
                section_id = "ME"
                identifier = step
                description = {"1": "Medical expenses from line 33099 of your return",
                               "2": "Allowable medical-expense threshold amount",
                               "3": "Line 1 minus line 2, to the zero floor"}[step] if en else {
                               "1": "Frais médicaux selon la ligne 33099 de votre déclaration",
                               "2": "Montant du seuil des frais médicaux admissibles",
                               "3": "Ligne 1 moins ligne 2, sans montant négatif"}[step]
                field_id = f"T2203:{edition_id}:sk428mj-page73:medical:step:{step}:0:decimal"
            elif section == "DIV":
                section_id = "SK428MJ-line15"
                identifier = step
                description = {"A": "Amount from line 12000 of your return", "B": "Amount from line 12010 of your return",
                               "C": "Amount A minus amount B", "1": "Dividend credit at 2.519%",
                               "2": "Dividend credit at 11%", "3": "Line 1 plus line 2"}[step] if en else {
                               "A": "Montant de la ligne 12000 de votre déclaration", "B": "Montant de la ligne 12010 de votre déclaration",
                               "C": "Montant A moins montant B", "1": "Crédit d'impôt pour dividendes à 2,519 %",
                               "2": "Crédit d'impôt pour dividendes à 11 %", "3": "Ligne 1 plus ligne 2"}[step]
                field_id = f"T2203:{edition_id}:sk428mj-page73:dividend:step:{step}:0:decimal"
            else:
                section_id = f"SK428MJ-line35-{branch}"
                identifier = step
                description = {"1": "Political contributions from line 63554 of Form SK428MJ",
                               "3": "Line 1 minus line 2, not below zero",
                               "5": "Line 3 multiplied by the percentage from line 4",
                               "7": "Line 5 plus line 6"}[step] if en else {
                               "1": "Contributions politiques selon la ligne 63554 du formulaire SK428MJ",
                               "3": "Ligne 1 moins ligne 2, sans montant négatif",
                               "5": "Ligne 3 multipliée par le pourcentage de la ligne 4",
                               "7": "Ligne 5 plus ligne 6"}[step]
                field_id = f"T2203:{edition_id}:sk428mj-page73:political:{branch}:step:{step}:decimal"
            out.append({"field_id": field_id, "identifier_kind": kind, "printed_identifier": identifier,
                "section_id": section_id, "occurrence": occurrence, "value_type": "decimal",
                "description": description, "page_index": 72,
                "bbox": [x0 + .5, top + .5, x1 - .5, bottom - .5],
                "label_bbox": list(map(float, markers[0][:4])),
                "coordinate_space": "pymupdf_page_top_left_points", "decimal_divider_x": divider,
                "extraction_method": "t2203-sk428mj-page73-v1", "status": "geometry_candidate_review_required",
                "evidence": {"form_section": headings[0] if section == "ME" else headings[1] if section == "DIV" else headings[2],
                    "worksheet_step": step, "branch_id": branch if section == "POL" else None,
                    "cell_bounds": [x0, top, x1, bottom], "decimal_divider_x": divider,
                    "printed_operators_excluded": True}})
        if len(out) != 21:
            raise ValueError(f"T2203 SK428MJ page 73 expected 21 writable fields, found {len(out)}")
        return out


def _extract_t2203_sks11mj_page69_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map Saskatchewan tuition SK(S11)MJ writable cells from PDF page 69."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 SK(S11)MJ page-69 extraction requires an official language")
    en = language == "en"
    title = "Saskatchewan Tuition and Education Amounts" if en else \
        "Frais de scolarité et montant relatif aux études de la Saskatchewan"
    labels = ({
        "1": "Unused tuition and education amounts",
        "2": "Student taxable income amount",
        "2source": "Amount from line 8 of Form SK428MJ in Part 4 of your Form T2203",
        "3": "Amount from subtotal (S11)MJ in the SK column in Part 3 of your Form T2203",
        "4": "Line 2 minus line 3",
        "5": "Your unused Saskatchewan tuition and education amounts claimed for 2025",
    } if en else {
        "1": "Montants inutilisés des frais de scolarité et du montant relatif aux études",
        "2": "Montant du revenu imposable de l'étudiant",
        "2source": "Montant de la ligne 8 du formulaire SK428MJ de la partie 4 de votre formulaire T2203",
        "3": "Montant du total partiel (S11)MJ de la colonne SK de la partie 3 de votre formulaire T2203",
        "4": "Ligne 2 moins ligne 3",
        "5": "Frais de scolarité et montant relatif aux études de la Saskatchewan inutilisés demandés pour 2025",
    })
    specs = [
        ("1", 0, 488.75, 570.25, 552., 168., 192., 576., 183., False),
        ("2", 0, 230.75, 312.25, 294., 231., 243., 477., 234., False),
        ("2", 1, 389.75, 471.25, 453., 219., 243., 477., 234., False),
        ("3", 0, 389.75, 471.25, 453., 243., 255., 477., 246., True),
        ("4", 0, 389.75, 471.25, 453., 255., 267., 477., 258., True),
        ("5", 0, 489., 570., 552., 273., 297., 576., 288., False),
    ]
    if not en:
        specs = [
            ("1", 0, 488.75, 570.25, 552., 189., 213., 576., 204., False),
            ("2", 0, 224.75, 306.25, 288., 249., 261., 477., 252., False),
            ("2", 1, 389.75, 471.25, 453., 240., 261., 477., 252., False),
            ("3", 0, 389.75, 471.25, 453., 267., 285., 477., 276., True),
            ("4", 0, 389.75, 471.25, 453., 285., 297., 477., 288., True),
            ("5", 0, 489., 570., 552., 303., 327., 576., 318., False),
        ]
    with pdfplumber.open(BytesIO(pdf_bytes)) as doc:
        if len(doc.pages) <= 68:
            raise ValueError("T2203 SK(S11)MJ page 69 is missing")
        page = doc.pages[68]
        words = page.extract_words(x_tolerance=1.5, y_tolerance=3)
        text = " ".join(word["text"] for word in words)
        required = [title, "53,463" if en else "53 463", "10.5%" if en else "10,5 %", "58560"]
        if any(fragment.casefold() not in text.casefold() for fragment in required):
            raise ValueError("T2203 SK(S11)MJ page-69 localized title, threshold, rate, or destination is missing")
        if any(key != "2" and not _localized_label_tokens_present([value], text)
               for key, value in labels.items()):
            raise ValueError("T2203 SK(S11)MJ page-69 localized labels do not match")
        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []

        def add_segment(x0: float, y0: float, x1: float, y1: float) -> None:
            if abs(y0 - y1) < .1:
                horizontal.append((float(y0), *sorted((float(x0), float(x1)))))
            elif abs(x0 - x1) < .1:
                vertical.append((float(x0), *sorted((float(y0), float(y1)))))

        for line in page.lines:
            add_segment(line["x0"], line["top"], line["x1"], line["bottom"])
        for rect in page.rects:
            x0, y0, x1, y1 = (float(rect[key]) for key in ("x0", "top", "x1", "bottom"))
            for segment in ((x0, y0, x1, y0), (x1, y0, x1, y1),
                            (x1, y1, x0, y1), (x0, y1, x0, y0)):
                add_segment(*segment)
        for curve in page.curves:
            points = [(float(x), float(y)) for x, y in curve.get("pts", [])]
            for (x0, y0), (x1, y1) in zip(points, points[1:]):
                add_segment(x0, y0, x1, y1)
        fields: list[dict[str, Any]] = []
        for line, occurrence, left, right, divider, top, bottom, marker_x, marker_y, operator in specs:
            x0 = left + (12. if operator else 0.)
            anchors = [word for word in words if word["text"] == line
                       and abs(word["x0"] - marker_x) < 1.
                       and abs(word["top"] - marker_y) < 1.5]
            covered = x0
            for lo, hi in sorted((lo, hi) for y, lo, hi in horizontal
                                 if abs(y - bottom) < .35 and hi >= x0 - .8 and lo <= right + .8):
                if lo > covered + .8:
                    break
                covered = max(covered, hi)
            has_divider = any(abs(x - divider) < .35 and y0 - .4 <= top and y1 + 1.3 >= bottom
                              for x, y0, y1 in vertical)
            if len(anchors) != 1 or covered < right - .8 or not has_divider:
                raise ValueError(f"T2203 SK(S11)MJ line {line} occurrence {occurrence} geometry is missing")
            key = "2source" if line == "2" and occurrence == 0 else line
            fields.append({
                "field_id": f"T2203:{edition_id}:sks11mj:page69:line:{line}:{occurrence}:decimal",
                "identifier_kind": "line", "printed_identifier": line,
                "section_id": "SK(S11)MJ-tuition", "occurrence": occurrence,
                "value_type": "decimal", "description": f"SK(S11)MJ line {line}: {labels[key]}.",
                "page_index": 68, "bbox": [x0 + .5, top + .5, right - .5, bottom - .5],
                "label_bbox": [float(anchors[0][key]) for key in ("x0", "top", "x1", "bottom")],
                "coordinate_space": "pymupdf_page_top_left_points",
                "extraction_method": "t2203-sks11mj-page69-v1",
                "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
                "evidence": {"form_section": "Schedule SK(S11)MJ Saskatchewan tuition and education",
                    "printed_line": line, "occurrence": occurrence, "localized_source_text": labels[key],
                    "cell_x": [left, right], "cell_y": [top, bottom], "decimal_divider_x": divider,
                    "operator_excluded": operator,
                    "branch_role": "high_income_source_amount" if key == "2source" else None,
                    "fixed_constants": {"2": ["$53,463 threshold", "10.5% divisor"] if en else
                                        ["seuil de 53 463 $", "diviseur de 10,5 %"]}.get(line, [])},
            })
        if len(fields) != 6:
            raise ValueError("T2203 SK(S11)MJ page 69 must yield six amount cells")
        return fields


def _extract_t2203_sk428mj_page66_dividend_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map the Saskatchewan Part 4 line-15 dividend credit on PDF page 66."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 SK428MJ line 15 requires an official language")
    en = language == "en"
    top, bottom, marker_y = (378., 390., 381.) if en else (396., 408., 399.)
    heading = ("Residents of Saskatchewan only: Saskatchewan dividend tax credit (use Worksheet SK428MJ)"
               if en else "Résidents de la Saskatchewan seulement : Crédit d'impôt de la Saskatchewan pour dividendes (utilisez la feuille de travail SK428MJ)")
    with pdfplumber.open(BytesIO(pdf_bytes)) as doc:
        if len(doc.pages) <= 65:
            raise ValueError("T2203 SK428MJ page 66 is missing")
        page = doc.pages[65]
        words = page.extract_words(x_tolerance=1.5, y_tolerance=3)
        text = " ".join(word["text"] for word in words)
        if not _localized_label_tokens_present([heading], text):
            raise ValueError("T2203 SK428MJ line-15 localized instruction is missing")
        markers = [word for word in words if word["text"] == "15"
                   and abs(word["x0"] - 468.) < .8 and abs(word["top"] - marker_y) < .8]
        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []

        def add_segment(x0: float, y0: float, x1: float, y1: float) -> None:
            if abs(y0 - y1) < .1:
                horizontal.append((float(y0), *sorted((float(x0), float(x1)))))
            elif abs(x0 - x1) < .1:
                vertical.append((float(x0), *sorted((float(y0), float(y1)))))

        for line in page.lines:
            add_segment(line["x0"], line["top"], line["x1"], line["bottom"])
        for rect in page.rects:
            x0, y0, x1, y1 = (float(rect[key]) for key in ("x0", "top", "x1", "bottom"))
            for segment in ((x0, y0, x1, y0), (x1, y0, x1, y1),
                            (x1, y1, x0, y1), (x0, y1, x0, y0)):
                add_segment(*segment)
        for curve in page.curves:
            points = [(float(x), float(y)) for x, y in curve.get("pts", [])]
            for (x0, y0), (x1, y1) in zip(points, points[1:]):
                add_segment(x0, y0, x1, y1)
        x0, x1, divider = 392.75, 462.51, 444.
        covered = x0
        for left, right in sorted((left, right) for y, left, right in horizontal
                                  if abs(y - bottom) < .2 and right >= x0 - .7 and left <= x1 + .7):
            if left > covered + .8:
                break
            covered = max(covered, right)
        has_divider = any(abs(x - divider) < .2 and y0 - .2 <= top and y1 + 1.2 >= bottom
                          for x, y0, y1 in vertical)
        if len(markers) != 1 or covered < x1 - .7 or not has_divider:
            raise ValueError("T2203 SK428MJ line-15 amount cell geometry is missing")
        description = ("SK428MJ Part 4 line 15: Saskatchewan dividend tax credit from the SK428MJ worksheet."
                       if en else "SK428MJ partie 4, ligne 15 : crédit d'impôt de la Saskatchewan pour dividendes selon la feuille de travail SK428MJ.")
        marker = markers[0]
        return [{"field_id": f"T2203:{edition_id}:sk428mj:part4:line:15:0:decimal",
            "identifier_kind": "line", "printed_identifier": "15", "section_id": "SK428MJ-Part4",
            "occurrence": 0, "value_type": "decimal", "description": description,
            "page_index": 65, "bbox": [x0 + .5, top + .5, x1 - .5, bottom - .5],
            "label_bbox": [float(marker[key]) for key in ("x0", "top", "x1", "bottom")],
            "coordinate_space": "pymupdf_page_top_left_points",
            "extraction_method": "t2203-sk428mj-dividend-destination-page66-v1",
            "status": "geometry_candidate_review_required", "decimal_divider_x": divider,
            "evidence": {"form_section": "SK428MJ Part 4", "printed_line": "15",
                "localized_instruction": heading, "cell_bounds": [x0, top, x1, bottom],
                "decimal_divider_x": divider}}]


def _extract_t2203_ab428mj_prior_page_pdfplumber(
    pdf_bytes: bytes, edition_id: str, language: str,
) -> list[dict[str, Any]]:
    """Map Alberta dividend, allocation, and carry-forward cells on page 74."""
    if language not in {"en", "fr"}:
        raise ValueError("T2203 Alberta carry-forward extraction requires an official language")
    en = language == "en"
    labels = (
        "Residents of Alberta only: Alberta dividend tax credit (use Worksheet AB428MJ)"
        if en else "Résidents de l'Alberta seulement : Crédit d'impôt de l'Alberta pour dividendes (utilisez la feuille de travail AB428MJ)",
        "Percentage of income allocated to AB in Part 1 of your Form T2203"
        if en else "Pourcentage du revenu alloué à AB dans la partie 1 de votre formulaire T2203",
        "Line 25 multiplied by the percentage from line 26"
        if en else "Ligne 25 multipliée par le pourcentage de la ligne 26",
    )
    specs = (
        ("20", "decimal", 392.8, 462.5, 444., 522., 534., 468., 525.1, labels[0]),
        ("26", "percentage", 500.8, 559., None, 618., 630., 576., 621., labels[1]),
        ("27", "decimal", 500.8, 570.5, None, 630., 642., 576., 633., labels[2]),
    )
    shift = 0. if en else 12.
    with pdfplumber.open(BytesIO(pdf_bytes)) as doc:
        if len(doc.pages) <= 73:
            raise ValueError("T2203 Alberta Part 4 page 74 is missing")
        page = doc.pages[73]
        words = page.extract_words(x_tolerance=1.5, y_tolerance=3)
        text = " ".join(word["text"] for word in words)
        if not _localized_label_tokens_present(list(labels), text):
            raise ValueError("T2203 Alberta carry-forward labels do not match the selected language")
        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []

        def add_segment(x0: float, y0: float, x1: float, y1: float) -> None:
            if abs(y0 - y1) < .1:
                horizontal.append((float(y0), *sorted((float(x0), float(x1)))))
            elif abs(x0 - x1) < .1:
                vertical.append((float(x0), *sorted((float(y0), float(y1)))))

        for line in page.lines:
            add_segment(line["x0"], line["top"], line["x1"], line["bottom"])
        for rect in page.rects:
            x0, y0, x1, y1 = (float(rect[key]) for key in ("x0", "top", "x1", "bottom"))
            for segment in ((x0, y0, x1, y0), (x1, y0, x1, y1),
                            (x1, y1, x0, y1), (x0, y1, x0, y0)):
                add_segment(*segment)
        for curve in page.curves:
            points = [(float(x), float(y)) for x, y in curve.get("pts", [])]
            for (x0, y0), (x1, y1) in zip(points, points[1:]):
                add_segment(x0, y0, x1, y1)
        candidates = []
        for line, value_type, x0, x1, divider, base_top, base_bottom, marker_x, base_marker_y, label in specs:
            top, bottom, marker_y = base_top + shift, base_bottom + shift, base_marker_y + shift
            markers = [word for word in words if word["text"] == line
                       and abs(word["x0"] - marker_x) < .8 and abs(word["top"] - marker_y) < .8]
            if len(markers) != 1:
                raise ValueError(f"T2203 Alberta carry-forward line {line} marker is not unique")
            covered = x0
            for left, right in sorted((left, right) for y, left, right in horizontal
                                      if abs(y - bottom) < .25 and right >= x0 - .8 and left <= x1 + .8):
                if left > covered + .9:
                    break
                covered = max(covered, right)
            if covered < x1 - .8:
                raise ValueError(f"T2203 Alberta carry-forward line {line} cell boundary is missing")
            if divider is not None and not any(abs(x - divider) < .3 and y0 - .3 <= top and y1 + .3 >= bottom
                                               for x, y0, y1 in vertical):
                raise ValueError(f"T2203 Alberta carry-forward line {line} cents divider is missing")
            candidates.append({
                "field_id": f"T2203:{edition_id}:ab428mj:part4:line:{line}:0:{value_type}",
                "identifier_kind": "line", "printed_identifier": line,
                "section_id": f"AB428MJ-line{line}", "occurrence": 0,
                "value_type": value_type, "description": label, "page_index": 73,
                "bbox": [x0 + .5, top + .5, x1 - .5, bottom - .5],
                "label_bbox": [float(markers[0][key]) for key in ("x0", "top", "x1", "bottom")],
                "coordinate_space": "pymupdf_page_top_left_points", "decimal_divider_x": divider,
                "extraction_method": "t2203-ab428mj-carryforward-v1",
                "status": "geometry_candidate_review_required",
                "evidence": {"form_section": "AB428MJ Part 4", "printed_line_or_step": line,
                    "localized_source_text": label, "cell_bounds": [x0, top, x1, bottom],
                    "decimal_divider_x": divider, "printed_operators_excluded": True},
            })
        return candidates
