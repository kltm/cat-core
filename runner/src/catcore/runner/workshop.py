"""The workshop: where the commands of a run that builds something are run.

A builder's commands are written by a model, and so is the product they
build and test. The harness that runs beside them holds the token for the
run's repository and the model's key. So a command is never run as the
harness is: it is run as another user, who owns one directory, with an
environment that names nothing the run was given. That user cannot read the
harness's memory or its environment, and nothing of the harness's is in the
directory.

Everything that touches the directory goes the same way: files are put
there, and taken from there, by a command run as that user. The harness
never opens a path inside it, so a link a command left there leads the
harness nowhere.

The network is open to a command: a product may call public services, and
so may its tests. What is closed, on a machine, is the cloud's own address
for a machine's data; the machine's start script closes it, and
`metadata_closed` says whether it is.
"""
from __future__ import annotations

import base64
import binascii
import errno
import json
import os
import re
import selectors
import signal
import socket
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

#: The user a command is run as, in the runner image.
BUILDER_UID = 10001
#: The directory that user owns, in the runner image.
ROOT = Path("/work")
#: How much of what a command printed is kept: its start and its end.
HEAD_BYTES, TAIL_BYTES = 20_000, 60_000
#: Where the cloud gives a machine its own data, and the address (and the two ports) a machine asks
#: its cloud's agent at.
METADATA = (("169.254.169.254", 80), ("168.63.129.16", 80), ("168.63.129.16", 32526))

#: Where the runner image keeps the browser a page is tested in.
BROWSERS = "/opt/browsers"

#: The most a product may hold, and the most one file of it may.
MAX_FILES, MAX_BYTES, MAX_FILE_BYTES = 300, 5_000_000, 1_000_000
#: Directories of a product that are made again wherever it is used, and are not part of it.
NOT_THE_PRODUCT = ("acceptance", ".venv", "venv", "node_modules", "__pycache__", ".git", ".pytest_cache")


#: One line of a product's `requirements.txt`: a package by name, with the parts of it wanted and
#: the versions allowed, and nothing else. No path, no address, no option.
_REQUIREMENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}(\[[A-Za-z0-9._,-]{1,100}\])?"
                          r"(\s*(==|>=|<=|~=|!=|<|>)\s*[A-Za-z0-9.*+!_-]{1,40}(\s*,\s*(==|>=|<=|~=|!=|<|>)\s*[A-Za-z0-9.*+!_-]{1,40})*)?")
#: The public registry of npm packages, and how a package and its version are written there.
NPM_REGISTRY = "https://registry.npmjs.org/"
_NPM_NAME = re.compile(r"(@[a-z0-9][a-z0-9._~-]{0,99}/)?[a-z0-9][a-z0-9._~-]{0,199}")
_NPM_VERSION = re.compile(r"[A-Za-z0-9^~<>=|.*+\- ]{1,80}")
#: The parts of a `package.json` that name packages to install; and the parts that would have one
#: package stand in for another, or bring packages from the product's own files.
_NPM_NAMED = ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies")
_NPM_REFUSED = ("overrides", "resolutions", "workspaces", "bundleDependencies", "bundledDependencies")
PACKAGES_REFUSED = ("package.json may name packages of the public npm registry and nothing else: under "
                    "`dependencies` or `devDependencies`, each a package's name with a version or a range of "
                    "versions (for example \"yaml\": \"^2.5.0\"). A path, an address, a git repository, another "
                    "name for a package (`npm:`), `overrides`, and `workspaces` are refused, and nothing was "
                    "installed. No package's install script is run.")
#: The most a picture of a page may hold.
PICTURE_MAX_BYTES = 2_000_000

_PICTURE = r"""
import os, sys
from playwright.sync_api import sync_playwright
page_file, out = sys.argv[1], sys.argv[2]
if not os.path.isfile(page_file):
    sys.exit(2)
with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    page.goto("file://" + os.path.abspath(page_file))
    try:
        page.wait_for_load_state("networkidle", timeout=8000)
    except Exception:
        pass
    page.screenshot(path=out, full_page=True)
    if os.path.getsize(out) > 2_000_000:
        page.screenshot(path=out, full_page=False)
    browser.close()
"""


def npm_packages(package_json: bytes) -> list[str] | None:
    """The packages a product's `package.json` names, each as `name@version`,
    when every one of them is a package of the public registry by a
    version or a range; None when the file is not one, or names anything
    else."""
    try:
        made = json.loads(package_json.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None
    if not isinstance(made, dict) or any(made.get(part) for part in _NPM_REFUSED):
        return None
    named: list[str] = []
    for part in _NPM_NAMED:
        listed = made.get(part)
        if listed is None:
            continue
        if not isinstance(listed, dict) or len(listed) > 100:
            return None
        for name, version in listed.items():
            if (not isinstance(name, str) or not isinstance(version, str) or not _NPM_NAME.fullmatch(name)
                    or not _NPM_VERSION.fullmatch(version.strip() or "*")):
                return None
            named.append(f"{name}@{version.strip() or '*'}")
    return named


REQUIREMENTS_REFUSED = ("requirements.txt may name packages and nothing else: each line a package's name, with the "
                        "versions allowed if any (for example `requests>=2.31`). A line that installs from a path "
                        "or an address, or gives an option, is refused, and nothing was installed.")


class NotSeparate(Exception):
    """A command cannot be run apart from the harness here."""


@dataclass
class Ran:
    #: The command's exit; None when it was ended for its time.
    exit: int | None
    #: What it printed, both streams together: the start and the end of it.
    output: str
    timed_out: bool = False
    seconds: float = 0.0
    truncated: bool = False


_PUT = r"""
import base64, json, os, sys
files = json.load(sys.stdin)
failed = []
for path, content in files.items():
    try:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "wb") as out:
            out.write(base64.b64decode(content))
    except OSError as err:
        failed.append([path, type(err).__name__])
print(json.dumps(failed))
"""

_TAKE = r"""
import base64, json, os, stat, sys
root, max_files, max_bytes, max_file, skip = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), set(sys.argv[5:])
kept, left, total = {}, [], 0
for at, dirs, names in os.walk(root, followlinks=False):
    dirs[:] = sorted(d for d in dirs if d not in skip and not os.path.islink(os.path.join(at, d)))
    for name in sorted(names):
        full = os.path.join(at, name)
        rel = os.path.relpath(full, root)
        try:
            info = os.lstat(full)
            if not stat.S_ISREG(info.st_mode):
                left.append(rel); continue
            if info.st_size > max_file or len(kept) >= max_files or total + info.st_size > max_bytes:
                left.append(rel); continue
            fd = os.open(full, os.O_RDONLY | os.O_NOFOLLOW)
            with os.fdopen(fd, "rb") as read:
                content = read.read(max_file + 1)
        except OSError:
            left.append(rel); continue
        if len(content) > max_file:
            left.append(rel); continue
        total += len(content)
        kept[rel] = base64.b64encode(content).decode()
print(json.dumps({"files": kept, "left": left[:200]}))
"""

_READ = r"""
import base64, json, os, stat, sys
out = {}
for path in json.load(sys.stdin):
    try:
        info = os.stat(path)
        if stat.S_ISDIR(info.st_mode):
            out[path] = [None, "is_directory"]
        else:
            with open(path, "rb") as read:
                out[path] = [base64.b64encode(read.read()).decode(), None]
    except FileNotFoundError:
        out[path] = [None, "file_not_found"]
    except PermissionError:
        out[path] = [None, "permission_denied"]
    except OSError:
        out[path] = [None, "invalid_path"]
print(json.dumps(out))
"""


class Workshop:
    """One directory, and the user its commands are run as.

    `separate` is the rule: commands are run as `uid`, which the harness
    must be root to do. With `separate=False` they are run as the harness
    itself is; that is for a test of this code and for nothing that holds
    a credential.
    """

    def __init__(self, root: Path = ROOT, *, uid: int = BUILDER_UID, separate: bool = True) -> None:
        if separate and os.geteuid() != 0:
            raise NotSeparate("the harness is not root, and cannot run a command as another user")
        self.root = Path(root)
        self.separate = separate
        self._uid = uid if separate else None
        self.venv = self.root / "venv"
        self.product = self.root / "product"
        self.env = {
            "PATH": f"{self.venv}/bin:/usr/local/bin:/usr/bin:/bin",
            "HOME": str(self.root),
            "LANG": "C.UTF-8",
            "TMPDIR": str(self.root / "tmp"),
            "VIRTUAL_ENV": str(self.venv),
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONUNBUFFERED": "1",
            "PIP_DISABLE_PIP_VERSION_CHECK": "1",
            "PIP_NO_INPUT": "1",
            "NO_COLOR": "1",
            # Where the runner image keeps the browser a page is tested in.
            "PLAYWRIGHT_BROWSERS_PATH": BROWSERS,
        }

    # ----- running ------------------------------------------------------------

    def run(self, command: str | list[str], *, cwd: Path | str | None = None, timeout: float = 120,
            stdin: bytes | None = None, keep: tuple[int, int] = (HEAD_BYTES, TAIL_BYTES)) -> Ran:
        """Run one command: a line for the shell, or a program with its
        arguments. It is ended, with everything it started, when its time
        is up. What it printed is kept at its start and its end."""
        argv = ["/bin/sh", "-c", command] if isinstance(command, str) else list(command)
        apart = {"user": self._uid, "group": self._uid, "extra_groups": []} if self._uid is not None else {}
        began = time.monotonic()
        try:
            process = subprocess.Popen(
                argv, cwd=str(cwd or self.root), env=self.env, stdin=subprocess.PIPE if stdin is not None else subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True, **apart)
        except OSError as err:
            return Ran(exit=127, output=f"could not be started: {type(err).__name__}", seconds=0.0)
        head, tail, more, timed_out = bytearray(), bytearray(), False, False
        deadline = began + timeout
        with selectors.DefaultSelector() as waiting:
            waiting.register(process.stdout, selectors.EVENT_READ)  # type: ignore[arg-type]
            if stdin is not None:
                # Given in full before anything is read: what is put in is small beside a pipe's room only
                # when it is small, so it is written from a thread of its own.
                import threading

                def give() -> None:
                    try:
                        process.stdin.write(stdin)  # type: ignore[union-attr]
                        process.stdin.close()  # type: ignore[union-attr]
                    except OSError:
                        pass

                threading.Thread(target=give, daemon=True).start()
            ended_at: float | None = None
            while True:
                left = deadline - time.monotonic()
                if left <= 0:
                    timed_out = True
                    break
                if ended_at is None and process.poll() is not None:
                    ended_at = time.monotonic()
                # The command has ended: what it printed is read out, and no longer than a moment
                # is waited for more, since something it left running may hold its output open.
                if ended_at is not None and time.monotonic() - ended_at > 1.0:
                    break
                if not waiting.select(0.2 if ended_at is not None else min(left, 1.0)):
                    if ended_at is not None:
                        break
                    continue
                piece = os.read(process.stdout.fileno(), 65536)  # type: ignore[union-attr]
                if not piece:
                    break
                room = keep[0] - len(head)
                if room > 0:
                    head += piece[:room]
                    piece = piece[room:]
                if piece:
                    tail += piece
                    if len(tail) > keep[1]:
                        more = True
                        del tail[: len(tail) - keep[1]]
        # Whatever the command started is ended with it, whether or not it ended itself.
        self._end(process)
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self._end(process)
        process.stdout.close()  # type: ignore[union-attr]
        text = head.decode("utf-8", errors="replace")
        if more:
            text += "\n[... some of what was printed is left out here ...]\n"
        text += tail.decode("utf-8", errors="replace")
        return Ran(exit=None if timed_out else process.returncode, output=text, timed_out=timed_out,
                   seconds=time.monotonic() - began, truncated=more)

    @staticmethod
    def _end(process: subprocess.Popen) -> None:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass

    def end_all(self) -> None:
        """End everything the commands left running. Only where commands are
        run as their own user: there it ends that user's processes, and
        nothing of the harness's."""
        if self._uid is not None:
            self.run(["/bin/sh", "-c", "kill -9 -1"], timeout=10)

    def _python(self, script: str, *arguments: str, stdin: bytes | None = None, timeout: float = 120,
                keep: tuple[int, int] = (HEAD_BYTES, TAIL_BYTES)) -> Ran:
        # The harness's own interpreter, alone: nothing of its packages is on the path it gives a script.
        return self.run([sys.executable, "-I", "-c", script, *arguments], stdin=stdin, timeout=timeout, keep=keep)

    # ----- the directory -------------------------------------------------------

    def open(self) -> bool:
        """Make the directory ready: its parts, and an interpreter's
        environment of its own, so that what a command installs is the
        directory's and not the harness's. The environment sees what the
        image's own Python has beside it, which is the driver of the
        browser and nothing of the harness's. False when it could not be
        made."""
        # The one thing the harness does to the directory itself: it is the user's from here on.
        self.root.mkdir(parents=True, exist_ok=True)
        if self._uid is not None:
            os.chown(self.root, self._uid, self._uid)
        made = self.run(["/bin/sh", "-c", 'mkdir -p "$HOME/product" "$HOME/tmp" "$HOME/given" "$HOME/agent"'], timeout=30)
        if made.exit != 0:
            return False
        # Asked by a command, like everything else about the directory: the harness looks at no path in it.
        if self.run(["/bin/sh", "-c", 'test -x "$1"', "sh", str(self.venv / "bin" / "python")], timeout=30).exit != 0:
            made = self.run([sys.executable, "-I", "-m", "venv", "--system-site-packages", str(self.venv)], timeout=180)
        return made.exit == 0

    def renew(self) -> bool:
        """Make the interpreter's environment again, empty: what a command
        installed and the product does not name is then no longer there, as
        it will not be where the product's tests are run again."""
        self.run(["/bin/sh", "-c", 'rm -rf -- "$1"', "sh", str(self.venv)], timeout=120)
        return self.run([sys.executable, "-I", "-m", "venv", "--system-site-packages", str(self.venv)], timeout=180).exit == 0

    def put(self, files: dict[str, bytes], under: Path | str | None = None) -> list[str]:
        """Write files, each by its path under `under` (the directory
        itself when none is named). The paths that could not be written."""
        base = Path(under) if under is not None else self.root
        payload = {str(base / name): base64.b64encode(content).decode() for name, content in files.items()}
        ran = self._python(_PUT, stdin=json.dumps(payload).encode(), timeout=120)
        try:
            failed = json.loads(ran.output) if ran.exit == 0 else None
        except ValueError:
            failed = None
        # What a helper printed is read as what it should be and nothing more: something a
        # command left running can write into a helper's output.
        if not isinstance(failed, list):
            return [str(base / name) for name in files]
        return [str(one[0]) for one in failed if isinstance(one, list) and one]

    def read(self, paths: list[str]) -> dict[str, tuple[bytes | None, str | None]]:
        """Files by their full paths: each one's content, or why it could not be read."""
        ran = self._python(_READ, stdin=json.dumps(paths).encode(), timeout=120, keep=(40_000_000, 0))
        try:
            found = json.loads(ran.output) if ran.exit == 0 else {}
        except ValueError:
            found = {}
        out: dict[str, tuple[bytes | None, str | None]] = {}
        for path in paths:
            said = found.get(path) if isinstance(found, dict) else None
            content, why = said if isinstance(said, list) and len(said) == 2 else (None, "invalid_path")
            try:
                raw = base64.b64decode(content, validate=True) if isinstance(content, str) else None
            except (binascii.Error, ValueError):
                raw = None
            out[path] = (raw, None) if raw is not None else (None, why if isinstance(why, str) else "invalid_path")
        return out

    def take(self, directory: Path | str | None = None) -> tuple[dict[str, bytes], list[str]]:
        """The product: every plain file under the directory, by its path
        there, up to the most a product may hold; and the paths left out
        (not a plain file, or past that most). A link is never followed."""
        ran = self._python(_TAKE, str(directory or self.product), str(MAX_FILES), str(MAX_BYTES), str(MAX_FILE_BYTES),
                           *NOT_THE_PRODUCT, timeout=120, keep=(12_000_000, 0))
        try:
            found = json.loads(ran.output) if ran.exit == 0 else {}
        except ValueError:
            found = {}
        files = found.get("files") if isinstance(found, dict) else None
        if not isinstance(files, dict):
            return {}, []
        left = found.get("left")
        taken: dict[str, bytes] = {}
        out = [str(name) for name in left] if isinstance(left, list) else []
        total = 0
        for name, content in files.items():
            # Held again here to what a product may be, whatever the helper printed: a plain path
            # under the product's directory, and no more files or bytes than a product may hold.
            try:
                raw = base64.b64decode(content, validate=True) if isinstance(content, str) else None
            except (binascii.Error, ValueError):
                raw = None
            if (raw is None or not _plain_name(name) or len(raw) > MAX_FILE_BYTES or len(taken) >= MAX_FILES
                    or total + len(raw) > MAX_BYTES):
                out.append(str(name)[:200])
                continue
            total += len(raw)
            taken[name] = raw
        return taken, out[:200]

    def clear(self, directory: Path | str) -> None:
        """Remove a directory under the workshop, and make it again, empty."""
        self.run(["/bin/sh", "-c", 'rm -rf -- "$1" && mkdir -p -- "$1"', "sh", str(directory)], timeout=60)

    def install(self, directory: Path | str | None = None, *, timeout: float = 300) -> Ran:
        """Install the packages the product names, where it names any: a
        `requirements.txt` at its root. Done the same way wherever the
        product's tests are run.

        The file may name packages and nothing else. A line that installs
        from a path or an address, or gives the installer an option, is
        refused, and nothing is installed: by such a line a product put a
        program of its own in place of one its tests call (seen on the
        first run of a builder, 2026-12-10)."""
        began = time.monotonic()
        where = str(Path(directory or self.product) / "requirements.txt")
        content, why = self.read([where])[where]
        if content is None and why != "file_not_found":
            # A file that cannot be read is not installed from. No such file is no packages.
            return Ran(exit=1, output=REQUIREMENTS_REFUSED)
        lines = [line.split(" #")[0].strip() for line in (content or b"").decode("utf-8", errors="replace").splitlines()]
        named = [line for line in lines if line and not line.startswith("#")]
        if len(named) > 100 or any(not _REQUIREMENT.fullmatch(line) for line in named):
            return Ran(exit=1, output=REQUIREMENTS_REFUSED)
        if named:
            installed = self.run(["python", "-m", "pip", "install", "--quiet", "--", *named],
                                 cwd=directory or self.product, timeout=timeout)
            if installed.exit != 0:
                return installed
        return self._install_npm(Path(directory or self.product), max(5.0, timeout - (time.monotonic() - began)))

    def _install_npm(self, directory: Path, timeout: float) -> Ran:
        """Install the npm packages the product names, where it names any:
        the dependencies of a `package.json` at its root, each by a
        version or a range of versions at the public registry. Anything
        else there (a path, an address, another registry's name for a
        package, a rule that replaces one package by another) is refused.
        No package's own install script is run, and neither a lock file
        nor a file of settings the product brought is used: what is
        installed is what the registry has for the names given."""
        where = str(directory / "package.json")
        content, why = self.read([where])[where]
        if content is None:
            return Ran(exit=0, output="") if why == "file_not_found" else Ran(exit=1, output=PACKAGES_REFUSED)
        named = npm_packages(content)
        if named is None:
            return Ran(exit=1, output=PACKAGES_REFUSED)
        # What was installed there before is the builder's own, and is made again from the names.
        self.run(["/bin/sh", "-c", 'rm -rf -- node_modules .npmrc package-lock.json'], cwd=directory, timeout=120)
        if not named:
            return Ran(exit=0, output="")
        return self.run(["npm", "install", "--ignore-scripts", "--no-audit", "--no-fund", "--no-package-lock",
                         "--no-update-notifier", f"--registry={NPM_REGISTRY}", "--userconfig=/dev/null",
                         "--loglevel=error"], cwd=directory, timeout=timeout)

    def picture(self, page: str = "index.html") -> bytes | None:
        """A picture of a page of the product as the browser shows it when
        it is opened: the whole page, as a PNG. None where there is no
        browser, the page is not there, or the picture is larger than one
        may be. The page's own requests go where the page sends them."""
        if not _plain_name(page) or not page.endswith((".html", ".htm")):
            return None
        out = str(self.root / "tmp" / "page.png")
        taken = self.run(["python", "-c", _PICTURE, page, out], cwd=self.product, timeout=90)
        if taken.exit != 0:
            return None
        content, _ = self.read([out])[out]
        if content is None or len(content) > PICTURE_MAX_BYTES or not content.startswith(b"\x89PNG\r\n\x1a\n"):
            return None
        return content


def _plain_name(name: object) -> bool:
    """A file's path under a directory, in its plainest form: relative,
    with no step up, no empty step, and nothing a shell or an address
    would read."""
    if not isinstance(name, str) or not name or len(name) > 400 or name.startswith(("/", "~")):
        return False
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in name) or "\\" in name:
        return False
    return all(part not in ("", ".", "..") for part in name.split("/"))


#: The ways a connection fails at once when nothing may be reached: refused, or no way there.
_CLOSED = (errno.ECONNREFUSED, errno.ENETUNREACH, errno.EHOSTUNREACH)


def metadata_closed(timeout: float = 3.0) -> bool:
    """Whether the cloud's addresses for a machine's own data are closed
    to this process: a connection to each is refused at once, as the
    machine's start script makes it be, or there is no way to the address
    at all. A connection that is made says open; one that only runs out
    of time says nothing, and is not taken for closed."""
    for address in METADATA:
        try:
            with socket.create_connection(address, timeout=timeout):
                return False
        except OSError as err:
            if isinstance(err, ConnectionRefusedError) or err.errno in _CLOSED:
                continue
            return False
    return True
