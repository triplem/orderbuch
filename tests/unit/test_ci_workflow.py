"""The CI configuration under .github/ (ext-0021).

The files are read as text: a YAML parser would be a new dependency. The workflow therefore keeps
a plain form, one key per line, without anchors and without flow style.
"""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]
WORKFLOW = ROOT / ".github" / "workflows" / "ci.yml"
PAGES = ROOT / ".github" / "workflows" / "pages.yml"
DEPENDABOT = ROOT / ".github" / "dependabot.yml"

ACTIONS = {
    "actions/checkout",
    "astral-sh/setup-uv",
    "aquasecurity/trivy-action",
    "github/codeql-action/upload-sarif",
}
GITLEAKS_ARCHIVE = "gitleaks_8.30.1_linux_x64.tar.gz"
GITLEAKS_URL = f"https://github.com/gitleaks/gitleaks/releases/download/v8.30.1/{GITLEAKS_ARCHIVE}"
GITLEAKS_SHA256 = "551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb"


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip(" "))


def _block(lines: list[str], key: str, indent: int) -> list[str]:
    """The lines below `key:` at `indent`, without blank lines; empty if the key is missing."""
    header = " " * indent + key + ":"
    for start, line in enumerate(lines):
        if line.rstrip() == header:
            body: list[str] = []
            for inner in lines[start + 1 :]:
                if not inner.strip():
                    continue
                if _indent(inner) <= indent:
                    break
                body.append(inner.rstrip())
            return body
    return []


def _workflow(workflow: Path = WORKFLOW) -> list[str]:
    return workflow.read_text(encoding="utf-8").splitlines()


def _job(name: str, workflow: Path = WORKFLOW) -> list[str]:
    job = _block(_block(_workflow(workflow), "jobs", 0), name, 2)
    assert job, f"job {name} is missing"
    return job


def _steps(job: list[str]) -> list[list[str]]:
    steps: list[list[str]] = []
    for line in _block(job, "steps", 4):
        if line.startswith("      - "):
            steps.append([line.replace("- ", "  ", 1)])
        else:
            steps[-1].append(line)
    return steps


def _step(job: str, action: str, workflow: Path = WORKFLOW) -> list[str]:
    for step in _steps(_job(job, workflow)):
        if any(line.strip().startswith(f"uses: {action}@") for line in step):
            return step
    raise AssertionError(f"job {job} does not use {action}")


def _settings(lines: list[str]) -> dict[str, str]:
    return dict(line.strip().split(": ", 1) for line in lines)


def _runs(job: str, workflow: Path = WORKFLOW) -> str:
    return "\n".join(line for step in _steps(_job(job, workflow)) for line in step)


def _pinned_actions(text: str) -> set[str]:
    """The names of the actions in `text`; fails on a `uses:` without a full SHA and version."""
    pinned = re.compile(r"(?:- )?uses: ([\w.-]+/[\w./-]+)@[0-9a-f]{40} # v\d+\.\d+\.\d+")
    found: set[str] = set()
    for line in text.splitlines():
        if not line.strip().startswith(("uses:", "- uses:")):
            continue
        match = pinned.fullmatch(line.strip())
        assert match, f"not pinned to a full SHA with version comment: {line.strip()}"
        found.add(match[1])
    return found


def test_every_action_is_pinned_to_a_full_commit_sha_with_its_version_as_comment() -> None:
    found = _pinned_actions(WORKFLOW.read_text(encoding="utf-8"))
    assert found | _pinned_actions(DEPENDABOT.read_text(encoding="utf-8")) == ACTIONS


UPLOAD_SARIF_PIN = re.compile(r"upload-sarif@[0-9a-f]{40} # v\d+\.\d+\.\d+")
OTHER_SHA = "0123456789abcdef0123456789abcdef01234567"


def _pins_hold(text: str) -> bool:
    try:
        return _pinned_actions(text) == ACTIONS
    except AssertionError:
        return False


def _with_upload_sarif_pin(pin: str) -> str:
    text, count = UPLOAD_SARIF_PIN.subn(
        lambda _: f"upload-sarif@{pin}", WORKFLOW.read_text(encoding="utf-8")
    )
    assert count == 1
    return text


def test_a_dependabot_update_to_another_sha_and_version_keeps_the_pins_valid() -> None:
    assert _pins_hold(_with_upload_sarif_pin(f"{OTHER_SHA} # v4.39.7"))


@pytest.mark.parametrize(
    "pin",
    [
        pytest.param("v4 # v4.39.7", id="tag instead of sha"),
        pytest.param(f"{OTHER_SHA[:7]} # v4.39.7", id="short sha"),
        pytest.param(OTHER_SHA, id="no version comment"),
    ],
)
def test_a_pin_without_full_sha_and_version_comment_is_rejected(pin: str) -> None:
    assert not _pins_hold(_with_upload_sarif_pin(pin))


def test_a_further_action_is_rejected() -> None:
    text = (
        WORKFLOW.read_text(encoding="utf-8") + f"      - uses: actions/cache@{OTHER_SHA} # v4.2.0\n"
    )
    assert not _pins_hold(text)


def test_the_workflow_grants_only_contents_read_at_the_top() -> None:
    assert _block(_workflow(), "permissions", 0) == ["  contents: read"]


def test_only_the_trivy_job_may_write_security_events() -> None:
    assert _block(_job("trivy"), "permissions", 4) == [
        "      contents: read",
        "      security-events: write",
    ]
    assert _block(_job("check"), "permissions", 4) == []
    assert _block(_job("gitleaks"), "permissions", 4) == []
    assert len(re.findall(r":\s*write\b", WORKFLOW.read_text(encoding="utf-8"))) == 1


def test_push_pull_request_and_monday_six_utc_trigger_the_workflow() -> None:
    assert _block(_workflow(), "on", 0) == [
        "  push:",
        "  pull_request:",
        "  schedule:",
        "    - cron: '0 6 * * 1'",
    ]


@pytest.mark.parametrize("name", ["check", "gitleaks", "trivy"])
def test_every_job_runs_on_ubuntu_24_04(name: str) -> None:
    assert "    runs-on: ubuntu-24.04" in _job(name)


def test_only_check_is_skipped_on_the_schedule() -> None:
    assert "    if: github.event_name != 'schedule'" in _job("check")
    assert not any(line.startswith("    if:") for line in _job("gitleaks"))
    assert not any(line.startswith("    if:") for line in _job("trivy"))


def test_check_runs_the_build_with_the_python_of_python_version() -> None:
    setup = _step("check", "astral-sh/setup-uv")
    assert _settings(_block(setup, "with", 8)) == {"enable-cache": "true"}
    assert (ROOT / ".python-version").is_file()
    runs = _runs("check")
    assert "python-version" not in runs
    assert re.search(r"run: uv sync --locked\n.*run: uv run poe check$", runs)


def test_gitleaks_scans_the_whole_history_with_a_verified_binary() -> None:
    checkout = _step("gitleaks", "actions/checkout")
    assert _settings(_block(checkout, "with", 8)) == {"fetch-depth": "0"}
    runs = _runs("gitleaks")
    download = runs.index(f"curl -fsSL -o {GITLEAKS_ARCHIVE} {GITLEAKS_URL}")
    verify = runs.index(f"echo '{GITLEAKS_SHA256}  {GITLEAKS_ARCHIVE}' | sha256sum -c -")
    unpack = runs.index(f"tar -xzf {GITLEAKS_ARCHIVE} gitleaks")
    scan = runs.index("./gitleaks git --redact --verbose --exit-code 1 .")
    assert download < verify < unpack < scan


def test_trivy_fails_on_fixable_high_findings_and_writes_sarif() -> None:
    trivy = _step("trivy", "aquasecurity/trivy-action")
    assert _settings(_block(trivy, "with", 8)) == {
        "scan-type": "fs",
        "scanners": "vuln,secret,misconfig",
        "severity": "HIGH,CRITICAL",
        "ignore-unfixed": "true",
        "exit-code": "'1'",
        "format": "sarif",
        "output": "trivy.sarif",
        "limit-severities-for-sarif": "true",
        "version": "v0.77.0",
    }


def test_the_sarif_of_trivy_is_uploaded_even_when_trivy_fails() -> None:
    upload = _step("trivy", "github/codeql-action/upload-sarif")
    assert "        if: always()" in upload
    assert _settings(_block(upload, "with", 8)) == {"sarif_file": "trivy.sarif"}
    steps = ["".join(step) for step in _steps(_job("trivy"))]
    assert next(i for i, s in enumerate(steps) if "trivy-action@" in s) < next(
        i for i, s in enumerate(steps) if "upload-sarif@" in s
    )


def test_dependabot_proposes_new_action_versions_weekly() -> None:
    assert DEPENDABOT.read_text(encoding="utf-8").splitlines() == [
        "version: 2",
        "updates:",
        "  - package-ecosystem: github-actions",
        "    directory: /",
        "    schedule:",
        "      interval: weekly",
    ]


PAGES_ACTIONS = {
    "actions/checkout",
    "astral-sh/setup-uv",
    "actions/upload-pages-artifact",
    "actions/deploy-pages",
}


def test_every_action_of_pages_is_pinned_to_a_full_commit_sha_with_its_version_as_comment() -> None:
    assert _pinned_actions(PAGES.read_text(encoding="utf-8")) == PAGES_ACTIONS


def test_only_the_deploy_job_of_pages_may_write_pages_and_an_id_token() -> None:
    assert _block(_workflow(PAGES), "permissions", 0) == ["  contents: read"]
    assert _block(_job("deploy", PAGES), "permissions", 4) == [
        "      pages: write",
        "      id-token: write",
    ]
    assert _block(_job("build", PAGES), "permissions", 4) == []
    assert len(re.findall(r":\s*write\b", PAGES.read_text(encoding="utf-8"))) == 2


def test_a_push_to_main_and_a_manual_run_trigger_pages() -> None:
    assert _block(_workflow(PAGES), "on", 0) == [
        "  push:",
        "    branches:",
        "      - main",
        "  workflow_dispatch:",
    ]


def test_pages_deploys_only_after_the_build_and_only_from_main() -> None:
    deploy = _job("deploy", PAGES)
    assert "    needs: build" in deploy
    assert "    if: github.ref == 'refs/heads/main'" in deploy


def test_pages_builds_the_site_with_the_locked_dependencies_and_uploads_it() -> None:
    assert re.search(r"run: uv sync --locked\n.*run: uv run poe docs$", _runs("build", PAGES), re.M)
    upload = _step("build", "actions/upload-pages-artifact", PAGES)
    assert _settings(_block(upload, "with", 8)) == {"path": "site"}
