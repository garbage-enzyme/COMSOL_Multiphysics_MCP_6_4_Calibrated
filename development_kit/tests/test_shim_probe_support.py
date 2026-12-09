"""The source section of a probe record names its tree, or says it cannot.

The solver-free probes read the commit and the dirty paths of their tree
with ``shim_probe_support.source_identity``. When git cannot read the tree,
the record used to carry an empty head and no dirty paths, which reads like
a clean tree at no commit. These controls keep the two answers apart.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from development_kit.scripts import shim_probe_support as sp

KEYS = {"head", "dirty_paths", "python", "readable", "error"}


def _git(directory: Path, *arguments: str) -> str:
    git = shutil.which("git")
    assert git is not None
    return subprocess.run(
        [
            git,
            "-c",
            "user.name=probe",
            "-c",
            "user.email=probe@example.invalid",
            "-C",
            str(directory),
            *arguments,
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
        timeout=60,
    ).stdout.strip()


@pytest.fixture
def repository(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """One commit, then one modified and one untracked path."""
    _git(tmp_path, "init")
    (tmp_path / "tracked.txt").write_text("first\n", encoding="utf-8")
    _git(tmp_path, "add", "tracked.txt")
    _git(tmp_path, "commit", "-m", "first")
    (tmp_path / "tracked.txt").write_text("second\n", encoding="utf-8")
    (tmp_path / "untracked.txt").write_text("later\n", encoding="utf-8")
    monkeypatch.setattr(sp, "ROOT", tmp_path)
    return tmp_path


def test_a_readable_source_names_the_commit_and_the_dirty_paths(repository: Path) -> None:
    source = sp.source_identity()
    assert set(source) == KEYS
    assert source["readable"] is True
    assert source["error"] is None
    assert source["head"] == _git(repository, "rev-parse", "HEAD")
    assert source["dirty_paths"] == [" M tracked.txt", "?? untracked.txt"]
    assert source["python"] == sys.executable


def test_a_tree_git_cannot_read_is_recorded_as_unreadable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    plain = tmp_path / "plain"
    plain.mkdir()
    monkeypatch.setattr(sp, "ROOT", plain)
    # Insurance that no repository above the directory answers instead.
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    # git answers in English whatever the language of the machine.
    monkeypatch.setenv("LC_ALL", "C")
    source = sp.source_identity()
    assert set(source) == KEYS
    assert source["readable"] is False
    assert source["head"] is None
    assert source["dirty_paths"] is None
    assert source["python"] == sys.executable
    assert "not a git repository" in source["error"]
    # What a reader of the record on disk sees.
    stored = json.loads(json.dumps(source))
    assert stored["readable"] is False
    assert stored["head"] is None


def test_an_unborn_repository_has_no_commit_to_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _git(tmp_path, "init")
    monkeypatch.setattr(sp, "ROOT", tmp_path)
    source = sp.source_identity()
    assert source["readable"] is False
    assert source["head"] is None
    assert source["dirty_paths"] is None
    assert source["error"]


def test_a_missing_git_is_recorded_as_unreadable(monkeypatch: pytest.MonkeyPatch) -> None:
    def missing(*arguments: str) -> None:
        raise FileNotFoundError("git is not installed")

    monkeypatch.setattr(sp, "_git", missing)
    source = sp.source_identity()
    assert source["readable"] is False
    assert source["head"] is None
    assert source["dirty_paths"] is None
    assert source["error"].startswith("FileNotFoundError: git is not installed")


def test_a_failing_step_makes_the_whole_source_unreadable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    answered = subprocess.CompletedProcess(["git"], 0, stdout="a" * 40 + "\n", stderr="")
    refused = subprocess.CompletedProcess(
        ["git"], 128, stdout="", stderr="fatal: not a git repository\n"
    )

    def git(*arguments: str) -> subprocess.CompletedProcess[str]:
        return answered if arguments[0] == "rev-parse" else refused

    monkeypatch.setattr(sp, "_git", git)
    source = sp.source_identity()
    # A head read before a failing status is not kept on its own.
    assert source["readable"] is False
    assert source["head"] is None
    assert source["dirty_paths"] is None
    assert source["error"] == "fatal: not a git repository"


def test_the_warning_is_one_line_on_stderr(capsys: pytest.CaptureFixture[str]) -> None:
    sp.warn_unreadable_source({"readable": True, "error": None})
    quiet = capsys.readouterr()
    assert quiet.out == ""
    assert quiet.err == ""
    sp.warn_unreadable_source({"readable": False, "error": "fatal: not a git repository"})
    loud = capsys.readouterr()
    assert loud.out == ""
    assert loud.err == (
        "warning: the source of this record could not be read: fatal: not a git repository\n"
    )
