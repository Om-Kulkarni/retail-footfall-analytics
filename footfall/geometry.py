"""Small geometry helpers. Pure Python so they test without any ML dependencies."""
from __future__ import annotations

Point = tuple[float, float]


def side(a: Point, b: Point, p: Point) -> float:
    """Signed area test. Positive when p is on the right of the a->b direction in image
    coordinates (y grows downward), negative on the other side, zero on the line."""
    return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])


def segments_cross(p1: Point, p2: Point, a: Point, b: Point) -> bool:
    """True when segment p1-p2 crosses segment a-b.

    A point sitting exactly on the line counts as the non-positive side, so a track that
    lands on the line and then leaves is counted once, never twice.
    """
    d1, d2 = side(a, b, p1), side(a, b, p2)
    d3, d4 = side(p1, p2, a), side(p1, p2, b)
    return ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0))


def crossing_direction(a: Point, b: Point, p1: Point, p2: Point) -> str:
    """'entry' when the move goes from the non-positive side to the positive side, else 'exit'.

    For a line drawn left to right, moving down the picture is an entry.
    """
    return "entry" if side(a, b, p2) > 0 >= side(a, b, p1) else "exit"


def point_in_polygon(p: Point, polygon: list[Point]) -> bool:
    """Ray casting. A point exactly on an edge or corner is inside."""
    x, y = p
    inside = False
    n = len(polygon)
    for i in range(n):
        x1, y1 = polygon[i]
        x2, y2 = polygon[(i + 1) % n]
        on_edge = (side((x1, y1), (x2, y2), p) == 0
                   and min(x1, x2) <= x <= max(x1, x2) and min(y1, y2) <= y <= max(y1, y2))
        if on_edge:
            return True
        if (y1 > y) != (y2 > y):
            x_at_y = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x < x_at_y:
                inside = not inside
    return inside
