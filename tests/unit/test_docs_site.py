"""The documentation site built from README and docs/ with Zensical (ext-0025)."""

import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).parents[2]
BROKEN_TARGET = "gibt-es-nicht.md"
# Zensical colours its report character by character, even without a terminal.
ANSI_ESCAPE = re.compile(r"\x1b\[[0-9;]*m")


def _copy_sources(target: Path) -> None:
    # A copy keeps site/ and .cache/ out of the working tree; the symlink docs/index.md must stay
    # a link so the build reads the README through it.
    shutil.copy2(ROOT / "README.md", target / "README.md")
    shutil.copy2(ROOT / "zensical.toml", target / "zensical.toml")
    shutil.copytree(ROOT / "docs", target / "docs", symlinks=True)


def _build(cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "zensical", "build", "--strict"],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )


def _first_text_line(markdown: str) -> str:
    for line in markdown.splitlines():
        text = line.strip()
        if text and not text.startswith("#"):
            return text
    raise AssertionError("README has no text line")


def test_site_has_readme_as_start_page_and_one_page_per_markdown_file(tmp_path: Path) -> None:
    _copy_sources(tmp_path)

    result = _build(tmp_path)

    assert result.returncode == 0, result.stdout + result.stderr
    site = tmp_path / "site"
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert _first_text_line(readme) in (site / "index.html").read_text(encoding="utf-8")
    docs = tmp_path / "docs"
    missing = [
        source
        for source in docs.rglob("*.md")
        if source != docs / "index.md"
        and not (site / source.relative_to(docs).with_suffix("") / "index.html").is_file()
    ]
    assert missing == []


def test_link_to_missing_page_fails_the_build_and_names_it(tmp_path: Path) -> None:
    _copy_sources(tmp_path)
    page = next(
        source for source in sorted((tmp_path / "docs").rglob("*.md")) if not source.is_symlink()
    )
    with page.open("a", encoding="utf-8") as stream:
        stream.write(f"\n[kaputt]({BROKEN_TARGET})\n")

    result = _build(tmp_path)

    assert result.returncode != 0
    assert BROKEN_TARGET in ANSI_ESCAPE.sub("", result.stdout + result.stderr)


def test_start_page_is_a_link_to_the_readme() -> None:
    index = ROOT / "docs" / "index.md"

    assert index.is_symlink()
    assert os.readlink(index) == "../README.md"


def test_check_builds_the_docs_before_the_tests() -> None:
    tasks = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["poe"][
        "tasks"
    ]

    assert tasks["docs"] == "zensical build --strict"
    assert "docs" in tasks["check"]
    assert tasks["check"].index("docs") < tasks["check"].index("test")
