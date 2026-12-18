import unittest

from termstill.ansi import Screen, parse
from termstill.colors import xterm256


def cells(screen, row=0):
    return screen.rows()[row]


class TestSGR(unittest.TestCase):
    def test_basic_16_colors_and_reset(self):
        s = parse("\x1b[1;31mA\x1b[0mB\x1b[94mC\x1b[42mD")
        a, b, c, d = cells(s)
        self.assertEqual((a.style.fg, a.style.bold), (1, True))
        self.assertEqual((b.style.fg, b.style.bold), (None, False))
        self.assertEqual(c.style.fg, 12)
        self.assertEqual((d.style.fg, d.style.bg), (12, 2))

    def test_256_and_truecolor(self):
        s = parse("\x1b[38;5;208mA\x1b[48;2;1;2;3mB\x1b[38:2::4:5:6mC\x1b[38:5:99mD")
        a, b, c, d = cells(s)
        self.assertEqual(a.style.fg, 208)
        self.assertEqual(b.style.bg, (1, 2, 3))
        self.assertEqual(c.style.fg, (4, 5, 6))
        self.assertEqual(d.style.fg, 99)

    def test_truecolor_followed_by_more_params(self):
        (a,) = cells(parse("\x1b[38;2;10;20;30;1;4mA"))
        self.assertEqual(a.style.fg, (10, 20, 30))
        self.assertTrue(a.style.bold and a.style.underline)

    def test_attributes_on_off(self):
        s = parse("\x1b[2;3;4;7;9mA\x1b[22;23;24;27;29mB")
        a, b = cells(s)
        self.assertTrue(all([a.style.dim, a.style.italic, a.style.underline,
                             a.style.reverse, a.style.strike]))
        self.assertFalse(any([b.style.dim, b.style.italic, b.style.underline,
                              b.style.reverse, b.style.strike]))

    def test_empty_sgr_is_reset(self):
        a, b = cells(parse("\x1b[31mA\x1b[mB"))
        self.assertIsNone(b.style.fg)


class TestLayout(unittest.TestCase):
    def test_carriage_return_overwrite(self):
        self.assertEqual(parse("progress 10%\rprogress 99%\n").text(), "progress 99%")

    def test_crlf_and_trailing_blank_lines(self):
        self.assertEqual(parse("a\r\nb\r\n\r\n\r\n").text(), "a\nb")

    def test_wrap(self):
        self.assertEqual(parse("abcdefg", columns=3).text(), "abc\ndef\ng")

    def test_wide_chars(self):
        s = parse("中文ab", columns=10)
        line = cells(s)
        self.assertEqual([c.char for c in line], ["中", "", "文", "", "a", "b"])
        self.assertEqual(line[0].width, 2)

    def test_wide_char_wraps_at_edge(self):
        self.assertEqual(parse("abc中", columns=4).text(), "abc\n中")

    def test_overwrite_half_of_wide_char(self):
        self.assertEqual(parse("中\rx").text(), "x")
        self.assertEqual(parse("a中\r\x1b[2Cz").text(), "a z")

    def test_combining_mark(self):
        self.assertEqual(parse("e\u0301x").text(), "e\u0301x")

    def test_tab_and_backspace(self):
        self.assertEqual(parse("a\tb").text(), "a       b")
        self.assertEqual(parse("ab\bc").text(), "ac")

    def test_erase_line_and_cursor(self):
        self.assertEqual(parse("hello\r\x1b[Kbye").text(), "bye")
        self.assertEqual(parse("abcdef\x1b[3G\x1b[K").text(), "ab")
        self.assertEqual(parse("line1\nline2\x1b[1A\rX").text(), "Xine1\nline2")

    def test_osc_and_private_modes_dropped(self):
        data = "\x1b]0;title\x07\x1b[?25l\x1b]8;;http://x\x1b\\link\x1b]8;;\x1b\\\x1b(B!"
        self.assertEqual(parse(data).text(), "link!")

    def test_incremental_feed_split_escape(self):
        s = Screen(80)
        s.feed(b"\x1b[3")
        s.feed(b"1mA")
        s.feed("\u4e2d".encode()[:2])  # split utf-8 is replaced, not crashing
        self.assertEqual(cells(s)[0].style.fg, 1)


class TestColors(unittest.TestCase):
    def test_xterm256(self):
        self.assertEqual(xterm256(16), (0, 0, 0))
        self.assertEqual(xterm256(231), (255, 255, 255))
        self.assertEqual(xterm256(196), (255, 0, 0))
        self.assertEqual(xterm256(232), (8, 8, 8))
        self.assertEqual(xterm256(255), (238, 238, 238))


if __name__ == "__main__":
    unittest.main()
