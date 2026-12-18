"""Render a parsed Screen into a PIL Image."""

import math

from PIL import Image, ImageDraw

from . import colors
from .fonts import FontSet


class RenderOptions(object):
    def __init__(self, font_path=None, font_size=14, padding=16, scale=2,
                 line_height=1.2, fg=colors.DEFAULT_FG, bg=colors.DEFAULT_BG,
                 columns=None):
        self.font_path = font_path
        self.font_size = font_size
        self.padding = padding
        self.scale = scale
        self.line_height = line_height
        self.fg = fg
        self.bg = bg
        self.columns = columns  # fixed width in cells; None = fit content


def _cell_colors(style, opts):
    fg = colors.resolve(style.fg, opts.fg)
    bg = colors.resolve(style.bg, opts.bg)
    if style.reverse:
        fg, bg = bg, fg
    if style.dim:
        fg = colors.blend(fg, bg, 0.45)
    return fg, bg


def render(rows, opts=None, fonts=None):
    """Render ``rows`` (list of lists of Cell, see Screen.rows()) to an Image."""
    opts = opts or RenderOptions()
    s = opts.scale
    fonts = fonts or FontSet(int(round(opts.font_size * s)), opts.font_path)
    font = fonts.regular

    ascent, descent = font.getmetrics()
    if font.getlength("i") == font.getlength("M"):
        cell_w = font.getlength("M")
    else:  # not monospace: use the (tabular) digit width as a compromise
        cell_w = font.getlength("0") * 1.05
    cell_w = max(1, int(math.ceil(cell_w)))
    line_h = max(1, int(math.ceil((ascent + descent) * opts.line_height)))
    baseline = (line_h - (ascent + descent)) // 2 + ascent
    pad = int(round(opts.padding * s))

    ncols = opts.columns or max([len(r) for r in rows] + [1])
    nrows = max(1, len(rows))
    width = pad * 2 + ncols * cell_w
    height = pad * 2 + nrows * line_h

    img = Image.new("RGB", (width, height), opts.bg)
    draw = ImageDraw.Draw(img)
    stroke = max(1, s // 2)

    for r, line in enumerate(rows):
        top = pad + r * line_h
        # backgrounds: merge runs of the same color
        x0 = 0
        while x0 < len(line):
            _, bg = _cell_colors(line[x0].style, opts)
            x1 = x0 + 1
            while x1 < len(line) and _cell_colors(line[x1].style, opts)[1] == bg:
                x1 += 1
            if bg != opts.bg:
                draw.rectangle([pad + x0 * cell_w, top,
                                pad + x1 * cell_w - 1, top + line_h - 1], fill=bg)
            x0 = x1

        for c, cell in enumerate(line):
            if not cell.char:
                continue
            st = cell.style
            fg, _ = _cell_colors(st, opts)
            left = pad + c * cell_w
            span = cell_w * max(1, cell.width)
            if cell.char != " ":
                face = fonts.face(st.bold, st.italic)
                f = fonts.font_for(cell.char, face)
                glyph_w = f.getlength(cell.char)
                # center glyphs so non-monospace / fallback fonts still line up
                x = left + (span - glyph_w) / 2.0
                kw = {}
                if st.bold and (fonts.fake_bold or f is not face):
                    kw = {"stroke_width": stroke, "stroke_fill": fg}
                draw.text((x, top + baseline), cell.char, font=f, fill=fg,
                          anchor="ls", **kw)
            if st.underline:
                y = top + baseline + max(1, descent // 2)
                draw.line([(left, y), (left + span - 1, y)], fill=fg, width=stroke)
            if st.strike:
                y = top + baseline - ascent // 3
                draw.line([(left, y), (left + span - 1, y)], fill=fg, width=stroke)
    return img
