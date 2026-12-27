"""Editable SVG typesetting for the draw diagrams. All positions are in viewBox units."""

from html import escape
from math import hypot

PAPER = "#ffffff"
INK = "#19161d"
VIOLET = "#593594"
OCHRE = "#875407"
FAINT = "#aaa1b4"
ROMAN = "Cambria, Georgia, Times New Roman, serif"
CODE = "Consolas, Liberation Mono, monospace"
WIDTH = 1090


class Plate:
    def __init__(self, height, title, desc):
        self.parts = [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {height}" width="{WIDTH}" height="{height}" role="img" aria-labelledby="title desc">',
            f'<title id="title">{escape(title)}</title><desc id="desc">{escape(desc)}</desc>',
            '<rect width="100%" height="100%" fill="white"/>',
            f'<g font-family="{ROMAN}" fill="{INK}">',
        ]

    def type(
        self,
        x,
        y,
        label,
        size=17,
        anchor="middle",
        *,
        italic=False,
        bold=False,
        code=False,
        ink=INK,
    ):
        style = ' font-style="italic"' if italic else ""
        if bold:
            style += ' font-weight="bold"'
        if code:
            style += f' font-family="{CODE}"'
        self.parts.append(
            f'<text x="{x}" y="{y}" text-anchor="{anchor}" fill="{ink}" font-size="{size}"{style}>{escape(str(label))}</text>'
        )

    def line(self, x1, y1, x2, y2, stroke=INK, weight=1):
        self.parts.append(
            f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{stroke}" stroke-width="{weight}"/>'
        )

    def path(self, d, color=INK, weight=1.5, fill="none"):
        self.parts.append(
            f'<path d="{d}" stroke="{color}" fill="{fill}" stroke-width="{weight}"/>'
        )

    def arrow(self, a, b, ink, double=False):
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = hypot(dx, dy)
        if length < 34:
            raise ValueError("Not enough space for arrow")
        dx, dy = dx / length, dy / length
        start = (a[0] + 12 * dx, a[1] + 12 * dy)
        end = (b[0] - 12 * dx, b[1] - 12 * dy)
        self.line(*start, *end, ink, 1.8)

        def tip(pt, d, e):
            x, y = pt
            self.path(
                f"M{x - 7 * d - 3 * e} {y - 7 * e + 3 * d} L{x} {y} L{x - 7 * d + 3 * e} {y - 7 * e - 3 * d}",
                ink,
                1.5,
            )

        tip(end, dx, dy)
        if double:
            tip(start, -dx, -dy)

    def svg(self):
        return "\n".join(self.parts + ["</g></svg>"]) + "\n"
