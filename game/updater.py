"""Self-update for a git clone: ``python3 touhou.py --update`` / ``--check-update``.

The game ships as a plain git clone from GitHub.  Updating is a fast-forward
pull of the tracked branch; local edits are never overwritten.  A copy that was
downloaded as a ZIP (no ``.git``) gets instructions for a fresh clone instead.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

from . import i18n

REPO_URL = "https://github.com/familychores/touhou-terminal.git"
ROOT = Path(__file__).resolve().parent.parent

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_AVAILABLE = 10

_VERSION_RE = re.compile(r'^VERSION\s*=\s*["\']([^"\']+)["\']', re.M)


class UpdateError(Exception):
    """A failed check/update; ``key`` is an i18n key and ``kw`` its arguments."""

    def __init__(self, key: str, **kw) -> None:
        super().__init__(key)
        self.key = key
        self.kw = kw


def parse_version(source: str) -> str:
    """Extract ``VERSION`` from the text of ``game/app.py``."""
    match = _VERSION_RE.search(source or "")
    return match.group(1) if match else "?"


def _git(root: Path, *args: str, timeout: float = 60.0) -> subprocess.CompletedProcess:
    git = shutil.which("git")
    if git is None:
        raise UpdateError("update.err_nogit")
    try:
        return subprocess.run(
            [git, "-C", str(root), *args],
            capture_output=True, text=True, timeout=timeout,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise UpdateError("update.err_network", detail=str(exc)[:160]) from exc


def _detail(proc: subprocess.CompletedProcess) -> str:
    text = (proc.stderr or proc.stdout or "").strip()
    return text[-200:] if text else "git error"


def _ensure_repo(root: Path) -> None:
    proc = _git(root, "rev-parse", "--is-inside-work-tree")
    if proc.returncode != 0 or proc.stdout.strip() != "true":
        raise UpdateError("update.err_nogit")


def _remote_ref(root: Path) -> str:
    """Prefer ``origin/<current branch>``, fall back to ``origin/main``."""
    branch = _git(root, "symbolic-ref", "--quiet", "--short", "HEAD")
    candidates: list[str] = []
    if branch.returncode == 0 and branch.stdout.strip():
        candidates.append(f"origin/{branch.stdout.strip()}")
    candidates.append("origin/main")
    for ref in candidates:
        probe = _git(root, "rev-parse", "--verify", "--quiet", f"refs/remotes/{ref}")
        if probe.returncode == 0:
            return ref
    raise UpdateError("update.err_network", detail="origin/main not found")


def _version_at(root: Path, ref: str) -> str:
    proc = _git(root, "show", f"{ref}:game/app.py")
    return parse_version(proc.stdout) if proc.returncode == 0 else "?"


def run(*, check: bool = False, lang: str | None = None, current_version: str = "?",
        root: Path | str | None = None, out=None, err=None) -> int:
    """Check for or install the latest version.

    Returns ``EXIT_OK`` (up to date or updated), ``EXIT_AVAILABLE`` (a newer
    commit exists, only for ``check=True``) or ``EXIT_ERROR``.
    """
    root_path = Path(root) if root is not None else ROOT
    out = out if out is not None else sys.stdout
    err = err if err is not None else sys.stderr
    code = i18n.normalize_lang(lang) if lang else i18n.get_lang()

    def say(key: str, **kw) -> None:
        print(i18n.t(key, code, **kw), file=out)

    def fail(key: str, **kw) -> None:
        print(i18n.t(key, code, **kw), file=err)

    try:
        _ensure_repo(root_path)
        say("update.checking")
        fetch = _git(root_path, "fetch", "--quiet", "origin", timeout=45)
        if fetch.returncode != 0:
            raise UpdateError("update.err_network", detail=_detail(fetch))
        target = _remote_ref(root_path)
        head_p = _git(root_path, "rev-parse", "HEAD")
        if head_p.returncode != 0:
            raise UpdateError("update.err_failed", detail=_detail(head_p))
        head = head_p.stdout.strip()
        remote_p = _git(root_path, "rev-parse", target)
        if remote_p.returncode != 0:
            raise UpdateError("update.err_failed", detail=_detail(remote_p))
        remote = remote_p.stdout.strip()
        if head == remote:
            say("update.up_to_date", version=current_version)
            return EXIT_OK
        behind_p = _git(root_path, "rev-list", "--count", f"HEAD..{target}")
        ahead_p = _git(root_path, "rev-list", "--count", f"{target}..HEAD")
        behind = int(behind_p.stdout.strip() or 0) if behind_p.returncode == 0 else 0
        ahead = int(ahead_p.stdout.strip() or 0) if ahead_p.returncode == 0 else 0
        newest = _version_at(root_path, target)
        if behind == 0:
            # Only local commits ahead of the remote: nothing to install.
            say("update.up_to_date", version=current_version)
            return EXIT_OK
        if check:
            say("update.available", current=current_version, latest=newest)
            return EXIT_AVAILABLE
        dirty = _git(root_path, "status", "--porcelain", "--untracked-files=no")
        if dirty.returncode == 0 and dirty.stdout.strip():
            raise UpdateError("update.err_dirty")
        say("update.updating", current=current_version, latest=newest)
        merge = _git(root_path, "merge", "--ff-only", target, timeout=60)
        if merge.returncode != 0:
            text = f"{merge.stdout}\n{merge.stderr}"
            if "Not possible to fast-forward" in text or "diverg" in text or "would be overwritten" in text:
                raise UpdateError("update.err_diverged", ahead=ahead)
            raise UpdateError("update.err_failed", detail=_detail(merge))
        say("update.updated", version=_version_at(root_path, "HEAD"))
        say("update.restart")
        return EXIT_OK
    except UpdateError as exc:
        fail(exc.key, **exc.kw)
        if exc.key == "update.err_nogit":
            print(i18n.t("update.manual", code, url=REPO_URL), file=err)
        return EXIT_ERROR


__all__ = ["REPO_URL", "EXIT_OK", "EXIT_ERROR", "EXIT_AVAILABLE", "UpdateError",
           "parse_version", "run"]
