"""PDF user-space to visible-page coordinate transforms."""

from __future__ import annotations

from collections.abc import Sequence


def pdf_rect_to_canonical_top_left(
    rect: Sequence[float], crop_box: Sequence[float], rotation: int = 0
) -> list[float]:
    """Transform a PDF user-space rectangle to crop-relative display points.

    Inputs use PDF's bottom-left origin. Output uses a top-left origin after
    applying the page's clockwise /Rotate value. Rectangle order is
    ``[x0, y0, x1, y1]`` and output is ``[left, top, right, bottom]``.
    """
    if len(rect) != 4 or len(crop_box) != 4:
        raise ValueError("rect and crop_box must each contain four coordinates")
    x0, y0, x1, y1 = map(float, rect)
    cx0, cy0, cx1, cy1 = map(float, crop_box)
    if x0 > x1 or y0 > y1 or cx0 >= cx1 or cy0 >= cy1:
        raise ValueError("rectangle and crop box must have positive dimensions")
    rotation = int(rotation) % 360
    if rotation not in {0, 90, 180, 270}:
        raise ValueError("page rotation must be a multiple of 90 degrees")

    def point(x: float, y: float) -> tuple[float, float]:
        if rotation == 0:
            return x - cx0, cy1 - y
        if rotation == 90:
            return y - cy0, x - cx0
        if rotation == 180:
            return cx1 - x, y - cy0
        return cy1 - y, cx1 - x

    corners = [point(x, y) for x in (x0, x1) for y in (y0, y1)]
    xs, ys = zip(*corners)
    return [min(xs), min(ys), max(xs), max(ys)]
