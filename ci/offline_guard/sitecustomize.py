"""CI-only network/exec guard for followerdiff's tests (never installed or shipped).

Python audit hooks see every socket, HTTP, mail, browser, subprocess and ctypes
call. Network activity is always blocked and logged. A subprocess is allowed only
when it is the test suite's own "<this python> -m followerdiff ..." check
(seen as subprocess.Popen and, on Python 3.13+, os.posix_spawn).
The job fails if the log contains any BLOCKED line.
"""
import os
import sys

_LOG = os.open(os.environ["FD_GUARD_LOG"], os.O_WRONLY | os.O_CREAT | os.O_APPEND)
_NET = ("socket.", "http.client.", "urllib.", "ftplib.", "smtplib.", "nntplib.",
        "imaplib.", "poplib.", "telnetlib.", "webbrowser.")
_EXEC = ("subprocess.Popen", "os.system", "os.exec", "os.spawn", "os.posix_spawn",
         "os.startfile", "ctypes.dlopen", "ctypes.call_function", "pty.spawn")
_busy = [False]


def _self_spawn(args):
    cmd = args[1] if isinstance(args[1], str) else " ".join(map(str, args[1] or []))
    return cmd.startswith(sys.executable + " -m followerdiff ")


def _hook(event, args):
    if _busy[0] or not (event.startswith(_NET) or event.startswith(_EXEC)):
        return
    _busy[0] = True
    try:
        # Python 3.13+ launches subprocesses through os.posix_spawn; both events carry argv at index 1.
        allowed = event in ("subprocess.Popen", "os.posix_spawn") and _self_spawn(args)
        os.write(_LOG, "{}\t{}\t{}\n".format(
            "ALLOWED-SELF" if allowed else "BLOCKED", event, repr(args)[:200]).encode())
        if not allowed:
            raise RuntimeError("blocked by the CI offline guard: " + event)
    finally:
        _busy[0] = False


sys.addaudithook(_hook)
