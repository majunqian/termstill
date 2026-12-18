"""Run a command inside a pseudo-terminal and collect its output."""

import os
import subprocess
import sys


def _exit_code(status):
    if os.WIFEXITED(status):
        return os.WEXITSTATUS(status)
    if os.WIFSIGNALED(status):
        return 128 + os.WTERMSIG(status)
    return 1


def _child_env(columns, rows):
    env = dict(os.environ)
    env.update({
        "TERM": "xterm-256color",
        "COLUMNS": str(columns),
        "LINES": str(rows),
        "FORCE_COLOR": "1",
        "CLICOLOR_FORCE": "1",
        # Nobody can interact with a pager here, so never start one.
        "PAGER": "cat",
        "GIT_PAGER": "cat",
    })
    env.pop("NO_COLOR", None)
    return env


def run(argv, columns=80, rows=24, passthrough=None):
    """Run ``argv`` and return (output_bytes, exit_code).

    ``passthrough`` may be a binary file object that receives output live.
    """
    if os.name != "posix":
        return _run_pipe(argv, columns, rows, passthrough)
    return _run_pty(argv, columns, rows, passthrough)


def _run_pty(argv, columns, rows, passthrough):
    import fcntl
    import pty
    import struct
    import termios

    env = _child_env(columns, rows)
    pid, master = pty.fork()
    if pid == 0:  # child: stdio is the pty slave, already the controlling tty
        try:
            fcntl.ioctl(0, termios.TIOCSWINSZ, struct.pack("HHHH", rows, columns, 0, 0))
            os.execvpe(argv[0], argv, env)
        except OSError as e:
            os.write(2, ("termstill: %s: %s\r\n" % (argv[0], e.strerror)).encode())
        os._exit(127)

    chunks = []
    try:
        while True:
            try:
                data = os.read(master, 65536)
            except OSError:  # EIO: slave side closed (Linux)
                break
            if not data:
                break
            chunks.append(data)
            if passthrough is not None:
                passthrough.write(data)
                passthrough.flush()
    finally:
        os.close(master)
        _, status = os.waitpid(pid, 0)
    return b"".join(chunks), _exit_code(status)


def _run_pipe(argv, columns, rows, passthrough):
    sys.stderr.write("termstill: no pty support on this platform; "
                     "some programs may disable colors\n")
    try:
        p = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           env=_child_env(columns, rows), check=False)
    except OSError as e:
        msg = ("termstill: %s: %s\n" % (argv[0], e.strerror)).encode()
        return msg, 127
    if passthrough is not None:
        passthrough.write(p.stdout)
        passthrough.flush()
    return p.stdout, p.returncode
