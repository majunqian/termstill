"""Font discovery with fontconfig (if present) and per-glyph fallback."""

import os
import shutil
import subprocess

from PIL import ImageFont

_COMMON_MONO = [
    # Linux
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "/usr/share/fonts/dejavu/DejaVuSansMono.ttf",
    "/usr/share/fonts/dejavu-sans-mono-fonts/DejaVuSansMono.ttf",
    "/usr/share/fonts/TTF/DejaVuSansMono.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
    "/usr/share/fonts/liberation-mono/LiberationMono-Regular.ttf",
    "/usr/share/fonts/truetype/ubuntu/UbuntuMono-R.ttf",
    # macOS
    "/System/Library/Fonts/Menlo.ttc",
    "/System/Library/Fonts/Monaco.ttf",
    "/System/Library/Fonts/SFNSMono.ttf",
    # Windows
    "C:\\Windows\\Fonts\\consola.ttf",
    "C:\\Windows\\Fonts\\cour.ttf",
]

_COMMON_CJK = [
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/google-noto-cjk/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/wqy-microhei/wqy-microhei.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "C:\\Windows\\Fonts\\msyh.ttc",
    "C:\\Windows\\Fonts\\simsun.ttc",
]


_ALIASES = {
    "Bold": ("Bold",),
    "Italic": ("Italic", "Oblique"),
    "BoldItalic": ("BoldItalic", "BoldOblique", "Bold Italic", "Bold Oblique"),
}


def _fc(args):
    if not shutil.which("fc-match") and not shutil.which("fc-list"):
        return []
    try:
        out = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                             timeout=5, check=False).stdout.decode("utf-8", "replace")
    except (OSError, subprocess.SubprocessError):
        return []
    return [l.strip() for l in out.splitlines() if l.strip()]


def _fc_mono(style):
    """Best monospace font file for ``style`` via fontconfig, or None."""
    pattern = ":spacing=mono" + (":style=" + style if style else "")
    files = _fc(["fc-list", pattern, "file"])
    files = [f.rstrip(":") for f in files]
    if not files:
        return None
    # Prefer the file fc-match picks for "monospace" if it really is mono.
    best = _fc(["fc-match", "-f", "%{file}\n", "monospace" + (":" + style.lower() if style else "")])
    if best and best[0] in files:
        return best[0]
    files.sort(key=lambda f: ("DejaVu" not in f, len(f)))
    if style:
        key = style.lower().replace(" ", "")
        styled = [f for f in files if key in os.path.basename(f).lower()]
        if styled:
            return styled[0]
    return files[0]


def _fc_for_char(ch):
    res = _fc(["fc-match", "-f", "%{file}\n", ":charset=%x" % ord(ch)])
    return res[0] if res and os.path.exists(res[0]) else None


def _first_existing(paths):
    for p in paths:
        if os.path.exists(p):
            return p
    return None


def _load(path, size):
    try:
        return ImageFont.truetype(path, size)
    except (OSError, ValueError):
        return None


def _variation(path, size, name):
    """Load a variable font with a named instance (e.g. Bold), if possible."""
    f = _load(path, size)
    if f is None:
        return None
    try:
        names = [n.decode() if isinstance(n, bytes) else n for n in f.get_variation_names()]
        for n in names:
            if n.lower().replace(" ", "") == name.lower():
                f.set_variation_by_name(n)
                return f
    except Exception:  # not a variable font / FreeType without support
        pass
    return None


class FontSet(object):
    """Regular/bold/italic faces plus per-character fallback fonts."""

    def __init__(self, size, path=None):
        self.size = size
        self.path = path or _fc_mono(None) or _first_existing(_COMMON_MONO)
        if not self.path:
            m = _fc(["fc-match", "-f", "%{file}\n", "monospace"])
            self.path = m[0] if m else None
        self.regular = _load(self.path, size) if self.path else None
        if self.regular is None:
            self.path = None
            self.regular = ImageFont.load_default(size)

        self.fake_bold = False
        self.bold = self._styled("Bold", path is None)
        if self.bold is None:
            self.bold, self.fake_bold = self.regular, True
        self.italic = self._styled("Italic", path is None) or self.regular
        bi = self._styled("BoldItalic", path is None)
        self.bold_italic = bi or (self.italic if not self.fake_bold else self.regular)

        self._fallbacks = {}  # path -> font
        self._char_font = {}  # (face id, ch) -> font
        cjk = _first_existing(_COMMON_CJK)
        self._preferred_fallbacks = [cjk] if cjk else []

    def _styled(self, style, discover):
        if self.path:
            v = _variation(self.path, self.size, style)
            if v is not None:
                return v
            # sibling file guess: Foo-Regular.ttf -> Foo-Bold.ttf / FooBold.ttf
            base, ext = os.path.splitext(self.path)
            for name in _ALIASES[style]:
                for cand in (base.replace("Regular", name), base + "-" + name, base + name):
                    if cand != base and os.path.exists(cand + ext):
                        f = _load(cand + ext, self.size)
                        if f:
                            return f
        if discover:
            for name in _ALIASES[style]:
                p = _fc_mono(name)
                if p and p != self.path:
                    return _load(p, self.size)
        return None

    def face(self, bold, italic):
        if bold and italic:
            return self.bold_italic
        if bold:
            return self.bold
        if italic:
            return self.italic
        return self.regular

    # ------------------------------------------------------------- fallback
    @staticmethod
    def _missing_mask(font):
        key = "_termstill_notdef"
        m = getattr(font, key, None)
        if m is None:
            m = _mask_bytes(font, "\U0010FFFD")
            try:
                setattr(font, key, m)
            except AttributeError:
                pass
        return m

    @classmethod
    def has_glyph(cls, font, ch):
        if ch.isspace():
            return True
        m = _mask_bytes(font, ch)
        return m is not None and m != cls._missing_mask(font)

    def font_for(self, ch, face):
        key = (id(face), ch)
        f = self._char_font.get(key)
        if f is not None:
            return f
        f = face
        if not ch.isascii() and not self.has_glyph(face, ch):
            f = self._fallback(ch) or face
        self._char_font[key] = f
        return f

    def _fallback(self, ch):
        cands = list(self._preferred_fallbacks)
        p = _fc_for_char(ch[0])
        if p:
            cands.append(p)
        for path in cands:
            if path not in self._fallbacks:
                self._fallbacks[path] = _load(path, self.size)
            f = self._fallbacks[path]
            if f is not None and self.has_glyph(f, ch):
                return f
        return None


def _mask_bytes(font, ch):
    try:
        mask = font.getmask(ch)
        return (mask.size, bytes(mask))
    except Exception:
        return None
