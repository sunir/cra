import pytest
import sqlite3

from cra_forms.geometry import pdf_rect_to_canonical_top_left
from cra_forms.ingest import _initialize


@pytest.mark.parametrize(
    ("rotation", "expected"),
    [
        (0, [10, 250, 30, 280]),
        (90, [20, 10, 50, 30]),
        (180, [170, 20, 190, 50]),
        (270, [250, 170, 280, 190]),
    ],
)
def test_pdf_rect_transform_applies_crop_offset_and_page_rotation(rotation, expected):
    assert pdf_rect_to_canonical_top_left(
        [110, 220, 130, 250], [100, 200, 300, 500], rotation
    ) == expected


@pytest.mark.parametrize(
    "rect,crop,rotation",
    [
        ([100, 200, 300, 500], [100, 200, 300, 500], 0),
        ([100, 200, 300, 500], [100, 200, 300, 500], 90),
        ([110, 220, 130, 250], [100, 200, 300, 500], 180),
        ([110, 220, 130, 250], [100, 200, 300, 500], 270),
    ],
)
def test_transformed_rectangles_stay_inside_display_page(rect, crop, rotation):
    left, top, right, bottom = pdf_rect_to_canonical_top_left(rect, crop, rotation)
    width, height = crop[2] - crop[0], crop[3] - crop[1]
    if rotation in {90, 270}:
        width, height = height, width
    assert 0 <= left <= right <= width
    assert 0 <= top <= bottom <= height


@pytest.mark.parametrize(
    "rect,crop,rotation",
    [
        ([2, 1, 1, 3], [0, 0, 4, 4], 0),
        ([0, 0, 1, 1], [0, 0, 0, 1], 0),
        ([0, 0, 1, 1], [0, 0, 2, 2], 45),
    ],
)
def test_invalid_geometry_is_rejected(rect, crop, rotation):
    with pytest.raises(ValueError):
        pdf_rect_to_canonical_top_left(rect, crop, rotation)


def test_existing_catalogs_gain_nullable_canonical_widget_coordinates(tmp_path):
    database = tmp_path / "legacy.sqlite"
    with sqlite3.connect(database) as db:
        db.execute(
            "CREATE TABLE pages (sha256 TEXT, page_index INTEGER, width REAL, height REAL, rotation INTEGER, "
            "media_x0 REAL, media_y0 REAL, media_x1 REAL, media_y1 REAL, crop_x0 REAL, crop_y0 REAL, "
            "crop_x1 REAL, crop_y1 REAL, text_content TEXT, text_status TEXT)"
        )
        db.execute(
            "CREATE TABLE widgets (sha256 TEXT, widget_index INTEGER, field_name TEXT, "
            "field_type TEXT, page_index INTEGER, x0 REAL, y0 REAL, x1 REAL, y1 REAL, "
            "coordinate_space TEXT, export_state TEXT, appearance_states_json TEXT)"
        )
        db.execute(
            "INSERT INTO pages VALUES ('legacy', 0, 200, 300, 90, 100, 200, 300, 500, "
            "100, 200, 300, 500, '', 'extracted')"
        )
        db.execute(
            "INSERT INTO widgets VALUES ('legacy', 0, 'f', '/Tx', 0, 110, 220, 130, 250, "
            "'pdf_user_space_bottom_left_points', NULL, NULL)"
        )
        _initialize(db)
        columns = {row[1] for row in db.execute("PRAGMA table_info(widgets)")}
        migrated = db.execute(
            "SELECT canonical_x0, canonical_y0, canonical_x1, canonical_y1 FROM widgets"
        ).fetchone()
    assert {"canonical_x0", "canonical_y0", "canonical_x1", "canonical_y1"} <= columns
    assert migrated == (20.0, 10.0, 50.0, 30.0)
