"""Color theme and xterm palette helpers.

A color value inside a parsed screen is one of:
  * ``None``            -> terminal default (theme fg/bg)
  * ``int`` 0..255      -> xterm palette index
  * ``(r, g, b)`` tuple -> 24-bit truecolor
"""

DEFAULT_FG = (0xDC, 0xDC, 0xDC)
DEFAULT_BG = (0x15, 0x15, 0x15)

# Standard 16 ANSI colors (normal 0-7, bright 8-15).
ANSI16 = [
    (0x1E, 0x1E, 0x1E),  # black
    (0xE0, 0x5A, 0x4F),  # red
    (0x8C, 0xC2, 0x65),  # green
    (0xE5, 0xC0, 0x7B),  # yellow
    (0x52, 0x9C, 0xE0),  # blue
    (0xC6, 0x78, 0xDD),  # magenta
    (0x56, 0xB6, 0xC2),  # cyan
    (0xC8, 0xC8, 0xC8),  # white
    (0x5C, 0x63, 0x70),  # bright black
    (0xFF, 0x6E, 0x67),  # bright red
    (0xA9, 0xDC, 0x76),  # bright green
    (0xFF, 0xD8, 0x66),  # bright yellow
    (0x6C, 0xB6, 0xFF),  # bright blue
    (0xE1, 0x96, 0xF2),  # bright magenta
    (0x7F, 0xD8, 0xE6),  # bright cyan
    (0xFF, 0xFF, 0xFF),  # bright white
]

_CUBE_LEVELS = (0, 95, 135, 175, 215, 255)


def xterm256(n):
    """Return the RGB tuple for xterm palette index ``n`` (0..255)."""
    if n < 16:
        return ANSI16[n]
    if n < 232:
        n -= 16
        return (_CUBE_LEVELS[n // 36], _CUBE_LEVELS[(n // 6) % 6], _CUBE_LEVELS[n % 6])
    v = 8 + (n - 232) * 10
    return (v, v, v)


def resolve(color, default):
    """Turn a screen color value into an RGB tuple."""
    if color is None:
        return default
    if isinstance(color, int):
        return xterm256(color)
    return color


def blend(a, b, t=0.5):
    """Linear blend from ``a`` toward ``b`` by ``t``."""
    return tuple(int(round(x + (y - x) * t)) for x, y in zip(a, b))
