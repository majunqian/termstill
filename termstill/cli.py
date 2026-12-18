"""Command line interface."""

import argparse
import os
import shlex
import shutil
import sys

from . import __version__
from .ansi import Screen


def _parser():
    p = argparse.ArgumentParser(
        prog="termstill",
        usage="termstill [options] [--] command [args...]\n"
              "       command | termstill [options]\n"
              "       termstill [options] -r FILE",
        description="Render terminal output (with ANSI colors) to a PNG image.",
    )
    p.add_argument("-f", "--filename", default="out.png", help="output PNG file (default: out.png)")
    p.add_argument("-c", "--show-cmd", action="store_true", help="include '$ command' line in the image")
    p.add_argument("-r", "--raw-read", metavar="FILE", help="read ANSI text from FILE ('-' for stdin)")
    p.add_argument("-C", "--columns", type=int, help="terminal width in columns (default: current terminal or 80)")
    p.add_argument("--font", metavar="PATH", help="TrueType/OpenType font file to use")
    p.add_argument("--font-size", type=float, default=14, help="font size in points (default: 14)")
    p.add_argument("--padding", type=int, default=16, help="padding around the text (default: 16)")
    p.add_argument("--scale", type=int, default=2, help="pixel scale factor (default: 2)")
    p.add_argument("-p", "--passthrough", action="store_true", help="also print command output to this terminal")
    p.add_argument("-V", "--version", action="version", version="%(prog)s " + __version__)
    p.add_argument("command", nargs=argparse.REMAINDER, help="command to run")
    return p


def main(argv=None):
    args = _parser().parse_args(argv)
    cmd = args.command
    if cmd and cmd[0] == "--":
        cmd = cmd[1:]

    columns = args.columns or shutil.get_terminal_size((80, 24)).columns
    if columns < 1:
        print("termstill: --columns must be positive", file=sys.stderr)
        return 2

    exit_code = 0
    if cmd and args.raw_read:
        print("termstill: use either a command or --raw-read, not both", file=sys.stderr)
        return 2
    if cmd:
        from .capture import run
        out = sys.stdout.buffer if args.passthrough else None
        data, exit_code = run(cmd, columns=columns, passthrough=out)
    elif args.raw_read and args.raw_read != "-":
        try:
            with open(args.raw_read, "rb") as fh:
                data = fh.read()
        except OSError as e:
            print("termstill: %s: %s" % (args.raw_read, e.strerror), file=sys.stderr)
            return 1
    elif args.raw_read == "-" or not sys.stdin.isatty():
        data = sys.stdin.buffer.read()
    else:
        _parser().print_usage(sys.stderr)
        print("termstill: no command given and stdin is a terminal", file=sys.stderr)
        return 2

    screen = Screen(columns)
    if args.show_cmd and cmd:
        screen.feed("\x1b[1;32m$\x1b[0m " + " ".join(shlex.quote(a) for a in cmd) + "\r\n\r\n")
    screen.feed(data)

    try:
        from .render import RenderOptions, render
    except ImportError as e:
        print("termstill: Pillow is required (pip install Pillow): %s" % e, file=sys.stderr)
        return 1
    opts = RenderOptions(font_path=args.font, font_size=args.font_size,
                         padding=args.padding, scale=max(1, args.scale))
    if args.font and not os.path.exists(args.font):
        print("termstill: font not found: %s" % args.font, file=sys.stderr)
        return 1
    img = render(screen.rows(), opts)
    img.save(args.filename)
    if not args.passthrough:
        print("termstill: wrote %s (%dx%d)" % (args.filename, img.width, img.height), file=sys.stderr)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
