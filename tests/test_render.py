import os
import sys
import tempfile
import unittest

try:
    import PIL  # noqa: F401
except ImportError:  # pragma: no cover
    PIL = None

from termstill.ansi import parse


@unittest.skipIf(PIL is None, "Pillow not installed")
class TestRender(unittest.TestCase):
    def test_render_colors(self):
        from termstill.render import RenderOptions, render
        opts = RenderOptions(scale=1, padding=0)
        img = render(parse("\x1b[41m  \x1b[0m").rows(), opts)
        # background of the red cells is painted
        self.assertEqual(img.getpixel((1, 1)), (0xE0, 0x5A, 0x4F))

    def test_empty_input(self):
        from termstill.render import render
        img = render(parse("").rows())
        self.assertGreater(img.width, 0)


@unittest.skipIf(PIL is None, "Pillow not installed")
@unittest.skipUnless(os.name == "posix", "needs a pty")
class TestCLI(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.out = os.path.join(self.tmp, "o.png")

    def test_command_exit_code_and_output(self):
        from termstill.cli import main
        rc = main(["-c", "-f", self.out, "--", sys.executable, "-c",
                   "import sys,os; print(os.isatty(1)); sys.exit(3)"])
        self.assertEqual(rc, 3)
        self.assertTrue(os.path.exists(self.out))

    def test_missing_command(self):
        from termstill.cli import main
        rc = main(["-f", self.out, "--", "definitely-not-a-command-xyz"])
        self.assertEqual(rc, 127)

    def test_raw_read(self):
        from termstill.cli import main
        src = os.path.join(self.tmp, "in.ansi")
        with open(src, "wb") as fh:
            fh.write(b"\x1b[32mok\x1b[0m\n")
        self.assertEqual(main(["-r", src, "-f", self.out]), 0)
        self.assertTrue(os.path.exists(self.out))


if __name__ == "__main__":
    unittest.main()
