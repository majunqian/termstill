"""Minimal ANSI/VT parser that turns a byte/str stream into a grid of cells.

Only what matters for a static screenshot is implemented: SGR attributes,
basic cursor movement, line erase, wrapping and wide (CJK) characters.
Everything else (OSC titles/hyperlinks, DCS, mode switches...) is dropped.
"""

import unicodedata
from collections import namedtuple

Style = namedtuple(
    "Style", "fg bg bold dim italic underline reverse strike"
)
DEFAULT_STYLE = Style(None, None, False, False, False, False, False, False)


class Cell(object):
    __slots__ = ("char", "style", "width")

    def __init__(self, char, style, width=1):
        self.char = char  # "" for the right half of a wide character
        self.style = style
        self.width = width

    def __repr__(self):
        return "Cell(%r, w=%d)" % (self.char, self.width)


def char_width(ch):
    """Number of terminal columns ``ch`` occupies (0, 1 or 2)."""
    if unicodedata.combining(ch) or unicodedata.category(ch) in ("Mn", "Me", "Cf"):
        return 0
    if unicodedata.east_asian_width(ch) in ("W", "F"):
        return 2
    return 1


class Screen(object):
    def __init__(self, columns=80):
        self.columns = max(1, int(columns))
        self.lines = [[]]
        self.row = 0
        self.col = 0
        self.style = DEFAULT_STYLE
        self._pending = ""  # incomplete escape sequence carried between feeds

    # ------------------------------------------------------------------ grid
    def _line(self, row=None):
        row = self.row if row is None else row
        while len(self.lines) <= row:
            self.lines.append([])
        return self.lines[row]

    def _pad(self, line, upto):
        while len(line) < upto:
            line.append(Cell(" ", DEFAULT_STYLE))

    def _newline(self):
        self.row += 1
        self.col = 0
        self._line()

    def _put(self, ch):
        w = char_width(ch)
        if w == 0:
            # combining mark: attach to previous visible cell
            line = self._line()
            idx = self.col - 1
            while idx >= 0 and idx < len(line) and line[idx].char == "":
                idx -= 1
            if 0 <= idx < len(line):
                line[idx].char += ch
            return
        if self.col + w > self.columns:
            self._newline()
        line = self._line()
        self._pad(line, self.col + w)
        # overwriting half of a wide char: blank out its other half
        for i in range(self.col, self.col + w):
            c = line[i]
            if c.width == 2 and i + 1 < len(line):
                line[i + 1] = Cell(" ", c.style)
            elif c.char == "" and i > 0:
                line[i - 1] = Cell(" ", line[i - 1].style)
        line[self.col] = Cell(ch, self.style, w)
        if w == 2:
            line[self.col + 1] = Cell("", self.style, 0)
        self.col += w

    # --------------------------------------------------------------- parsing
    def feed(self, data):
        if isinstance(data, bytes):
            data = data.decode("utf-8", errors="replace")
        data = self._pending + data
        self._pending = ""
        i, n = 0, len(data)
        while i < n:
            ch = data[i]
            if ch == "\x1b":
                j = self._escape(data, i)
                if j is None:  # incomplete sequence, wait for more input
                    self._pending = data[i:]
                    return
                i = j
                continue
            i += 1
            if ch == "\n":
                self._newline()
            elif ch == "\r":
                self.col = 0
            elif ch == "\t":
                target = min((self.col // 8 + 1) * 8, self.columns - 1)
                line = self._line()
                self._pad(line, target)
                self.col = max(self.col, target)
            elif ch == "\b":
                self.col = max(0, self.col - 1)
            elif ch < " " or ch == "\x7f":
                continue  # other C0 controls (BEL etc.)
            elif "\x80" <= ch <= "\x9f":
                continue  # C1 controls
            else:
                self._put(ch)

    def _escape(self, s, i):
        """Handle escape sequence at s[i]; return index after it or None."""
        n = len(s)
        if i + 1 >= n:
            return None
        k = s[i + 1]
        if k == "[":
            j = i + 2
            while j < n and "\x30" <= s[j] <= "\x3f":  # parameter bytes
                j += 1
            params = s[i + 2:j]
            while j < n and "\x20" <= s[j] <= "\x2f":  # intermediate bytes
                j += 1
            if j >= n:
                return None
            self._csi(params, s[j])
            return j + 1
        if k in "]PX^_":  # OSC / DCS / SOS / PM / APC: skip until BEL or ST
            j = i + 2
            while j < n:
                if s[j] == "\x07" and k == "]":
                    return j + 1
                if s[j] == "\x1b":
                    if j + 1 >= n:
                        return None
                    if s[j + 1] == "\\":
                        return j + 2
                j += 1
            return None
        if k in "()*+-./#%":  # charset designation etc: one more byte
            if i + 2 >= n:
                return None
            return i + 3
        return i + 2  # two-byte sequence (ESC 7, ESC =, ...)

    def _csi(self, params, final):
        if params[:1] in ("?", ">", "<", "="):
            return  # private modes: ignore
        nums = []
        for p in params.split(";") if params else []:
            p = p.split(":")[0]
            nums.append(int(p) if p.isdigit() else None)

        def arg(idx=0, default=1):
            v = nums[idx] if idx < len(nums) else None
            if v is None or (v == 0 and default == 1):
                return default
            return v

        if final == "m":
            self._sgr(params)
        elif final == "A":
            self.row = max(0, self.row - arg())
        elif final in ("B", "E"):
            self.row += arg()
            self._line()
            if final == "E":
                self.col = 0
        elif final == "F":
            self.row = max(0, self.row - arg())
            self.col = 0
        elif final == "C":
            self.col = min(self.columns - 1, self.col + arg())
        elif final == "D":
            self.col = max(0, self.col - arg())
        elif final == "G":
            self.col = min(self.columns - 1, arg() - 1)
        elif final in ("H", "f"):
            self.row = arg(0) - 1
            self.col = min(self.columns - 1, arg(1) - 1)
            self._line()
        elif final == "K":
            mode = arg(0, 0)
            line = self._line()
            if mode == 0:
                del line[self.col:]
            elif mode == 1:
                for c in range(min(self.col + 1, len(line))):
                    line[c] = Cell(" ", DEFAULT_STYLE)
            else:
                del line[:]
        elif final == "J":
            mode = arg(0, 0)
            if mode == 0:
                del self._line()[self.col:]
                del self.lines[self.row + 1:]
            elif mode in (2, 3):
                self.lines = [[]]
                self.row = self.col = 0
        # anything else is ignored

    def _sgr(self, params):
        st = self.style._asdict()
        # Each item is a list of colon-separated sub-params, e.g. "38:2::1:2:3".
        groups = []
        for p in params.split(";") if params else ["0"]:
            g = []
            for sub in p.split(":"):
                g.append(int(sub) if sub.isdigit() else None)
            groups.append(g)
        i = 0
        while i < len(groups):
            g = groups[i]
            i += 1
            p = g[0] if g[0] is not None else 0
            if p in (38, 48, 58):
                key = {38: "fg", 48: "bg", 58: None}[p]
                if len(g) > 1:  # colon form: everything is inside this group
                    sub = [v for v in g[1:]]
                    color = None
                    if sub[0] == 5 and len(sub) >= 2 and sub[1] is not None:
                        color = min(255, sub[1])
                    elif sub[0] == 2 and len(sub) >= 4:
                        rgb = sub[-3:]
                        color = tuple(min(255, v or 0) for v in rgb)
                else:  # semicolon form: consume following groups
                    rest = [x[0] for x in groups[i:]]
                    color = None
                    if rest[:1] == [5] and len(rest) >= 2:
                        color = min(255, rest[1] or 0)
                        i += 2
                    elif rest[:1] == [2] and len(rest) >= 4:
                        color = tuple(min(255, v or 0) for v in rest[1:4])
                        i += 4
                    else:
                        i = len(groups)
                if key and color is not None:
                    st[key] = color
            elif p == 0:
                st = DEFAULT_STYLE._asdict()
            elif p == 1:
                st["bold"] = True
            elif p == 2:
                st["dim"] = True
            elif p == 3:
                st["italic"] = True
            elif p in (4, 21):
                st["underline"] = not (p == 4 and len(g) > 1 and g[1] == 0)
            elif p == 7:
                st["reverse"] = True
            elif p == 9:
                st["strike"] = True
            elif p == 22:
                st["bold"] = st["dim"] = False
            elif p == 23:
                st["italic"] = False
            elif p == 24:
                st["underline"] = False
            elif p == 27:
                st["reverse"] = False
            elif p == 29:
                st["strike"] = False
            elif 30 <= p <= 37:
                st["fg"] = p - 30
            elif 40 <= p <= 47:
                st["bg"] = p - 40
            elif 90 <= p <= 97:
                st["fg"] = p - 90 + 8
            elif 100 <= p <= 107:
                st["bg"] = p - 100 + 8
            elif p == 39:
                st["fg"] = None
            elif p == 49:
                st["bg"] = None
        self.style = Style(**st)

    # ---------------------------------------------------------------- output
    def rows(self):
        """Return lines with trailing blank lines/spaces trimmed."""
        out = []
        for line in self.lines:
            end = len(line)
            while end and line[end - 1].char == " " and line[end - 1].style.bg is None \
                    and not line[end - 1].style.reverse:
                end -= 1
            out.append(line[:end])
        while out and not out[-1]:
            out.pop()
        return out

    def text(self):
        """Plain-text view of the screen (handy for tests)."""
        return "\n".join("".join(c.char for c in line) for line in self.rows())


def parse(data, columns=80, screen=None):
    screen = screen or Screen(columns)
    screen.feed(data)
    return screen
