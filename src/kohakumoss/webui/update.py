"""Update of a git clone: merge origin's branch, install what pyproject.toml newly needs,
rebuild webui/dist; a step that fails restores the code. See docs/guides/webui.md.

    python -m kohakumoss.webui.update [--live]
"""

import argparse
import importlib.metadata as metadata
import os
import re
import shutil
import signal
import subprocess
import sys
from functools import partial
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CONFLICT, LOCAL_EDITS, IN_USE = 3, 4, 5  # exit codes the web UI explains
FETCH_TIMEOUT_S = 40
SHOWN_COMMITS = 50
TORCH_INDEX = "https://download.pytorch.org/whl/"
QUIET = {"GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"}

say = partial(print, flush=True)


class UpdateError(RuntimeError):
    """A failed check or update step; `code` is the process exit code."""

    def __init__(self, message: str, code: int = 1):
        super().__init__(message)
        self.code = code


def captured(argv: list[str], cwd: Path, timeout: float | None = None):
    """The finished process of `argv` run in `cwd`, output as text; UpdateError with
    that output when it fails."""
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    try:
        out = subprocess.run(
            argv,
            cwd=cwd,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            env={**os.environ, **QUIET},
            creationflags=flags,
        )
    except FileNotFoundError as err:
        raise UpdateError(f"{argv[0]} is not installed") from err
    except subprocess.TimeoutExpired as err:
        raise UpdateError(f"no answer from the server in {timeout} s") from err
    if out.returncode:
        text = (out.stderr + out.stdout).strip()
        raise UpdateError(text or f"{' '.join(argv[:2])} failed")
    return out


def git(root: Path, *args: str, timeout: float | None = None) -> str:
    """Output of one git command in `root`."""
    return captured(["git", *args], root, timeout).stdout.strip()


def source_branch(root: Path) -> str:
    """The branch updates come from, freshly fetched: the current branch's upstream when
    it is on origin, else origin's default branch."""
    if not (root / ".git").exists():
        raise UpdateError("not a git clone")
    git(root, "fetch", "--quiet", "origin", timeout=FETCH_TIMEOUT_S)
    try:
        upstream = git(root, "rev-parse", "--abbrev-ref", "@{upstream}")
    except UpdateError:
        upstream = ""
    if upstream.startswith("origin/"):
        return upstream
    return git(root, "rev-parse", "--abbrev-ref", "origin/HEAD")


def status(root: Path) -> dict:
    """The current version, the update source and the commits an update would bring."""
    branch = source_branch(root)
    fmt, new = "--format=%h%x09%cs%x09%s", f"HEAD..{branch}"
    head, date, _ = git(root, "log", "-1", fmt).split("\t", 2)
    rows = git(root, "log", fmt, f"-{SHOWN_COMMITS}", new).splitlines()
    url = git(root, "remote", "get-url", "origin").removesuffix(".git")
    return {
        "commit": head,
        "date": date,
        "source": "/".join(re.split(r"[/:\\]", url)[-2:]),
        "branch": branch.removeprefix("origin/"),
        "behind": int(git(root, "rev-list", "--count", new)),
        "commits": [dict(zip(("id", "date", "title"), r.split("\t", 2))) for r in rows],
    }


def merging(root: Path) -> bool:
    """True while a merge is unfinished in `root`."""
    return (root / git(root, "rev-parse", "--git-path", "MERGE_HEAD")).exists()


def merge(root: Path, branch: str) -> None:
    """Merge `branch`; UpdateError, with the checkout as it was, when git cannot."""
    if merging(root):
        raise UpdateError("a merge is already in progress in this clone", LOCAL_EDITS)
    try:
        git(root, "merge", "--no-edit", "--no-stat", branch)
    except UpdateError as err:
        if not merging(root):
            raise UpdateError(str(err), LOCAL_EDITS) from err
        files = git(root, "diff", "--name-only", "--diff-filter=U").splitlines()
        git(root, "merge", "--abort")
        text = "your commits and the update change the same lines: " + ", ".join(files)
        raise UpdateError(text, CONFLICT) from err


def step(what: str, argv: list[str], cwd: Path) -> None:
    """Run one update step with its output on this console."""
    say(f">> {what}")
    if subprocess.run(argv, cwd=cwd).returncode:
        raise UpdateError(f"{what} failed")


def install(root: Path, live: bool) -> None:
    """Install what pyproject.toml needs, from the index of the installed torch build.
    `live`: the web UI runs from this environment, so on Windows only additions pass."""
    uv = shutil.which("uv")
    tag = metadata.version("torch").partition("+")[2]
    extra = {"xpu": "xpu", "cpu": ""}.get(tag, "cuda")
    index = ["--extra-index-url", TORCH_INDEX + tag] if tag else []
    if uv:
        argv = [
            uv,
            "pip",
            "install",
            "--python",
            sys.executable,
            "-r",
            "pyproject.toml",
        ]
        argv += ["--extra", extra] if extra else []
        argv += [*index, "--index-strategy", "unsafe-best-match"]
    else:
        package = f".[{extra}]" if extra else "."
        argv = [sys.executable, "-m", "pip", "install", "-e", package, *index]
    if live and os.name == "nt" and (not uv or replaces([*argv, "--dry-run"], root)):
        text = "installed packages must be replaced while the web UI is closed"
        raise UpdateError(f"{text}: close it, then start.bat -> 10", IN_USE)
    step("installing packages", argv, root)


def replaces(dry_run: list[str], root: Path) -> bool:
    """True when the uv `dry_run` would remove an installed package version."""
    plan = captured(dry_run, root).stderr.splitlines()
    return any(line.startswith(" - ") for line in plan)


def build(root: Path, fresh: bool) -> None:
    """Rebuild webui/dist; `fresh` reinstalls the front end's packages first."""
    npm, web = shutil.which("npm"), root / "webui"
    if npm is None:
        say("WARNING: npm (Node.js) not found, the pages keep their old version")
        return
    if fresh or not (web / "node_modules").is_dir():
        step("installing the front end's packages", [npm, "ci"], web)
    step("building the pages", [npm, "run", "build"], web)


def update(root: Path, live: bool = False) -> None:
    """Bring `root` to its source branch; UpdateError with the code as it was."""
    say(">> looking for updates")
    branch = source_branch(root)
    old = git(root, "rev-parse", "HEAD")
    if git(root, "rev-list", "--count", f"HEAD..{branch}") == "0":
        say("already up to date")
        return
    say(f">> merging {branch}")
    merge(root, branch)
    try:
        changed = git(root, "diff", "--name-only", old, "HEAD").splitlines()
        if "pyproject.toml" in changed:
            install(root, live)
        if any(p.startswith("webui/") for p in changed):
            build(root, "webui/package-lock.json" in changed)
    except BaseException:
        git(root, "reset", "--keep", old)
        say("the code is back at the version before the update")
        raise
    say(f"updated {old[:7]} -> {git(root, 'rev-parse', '--short', 'HEAD')}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m kohakumoss.webui.update")
    parser.add_argument("--live", action="store_true", help="the web UI is running")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(errors="replace")
    # a stop request unwinds through update()'s restore
    stop = getattr(signal, "SIGBREAK", signal.SIGTERM)
    signal.signal(stop, signal.default_int_handler)
    try:
        update(ROOT, args.live)
    except UpdateError as err:
        say(f"error: {err}")
        return err.code
    return 0


if __name__ == "__main__":
    sys.exit(main())
