from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest


def _load(name: str, script_name: str):
    script_path = (
        Path(__file__).resolve().parents[2] / ".github" / "scripts" / script_name
    )
    spec = importlib.util.spec_from_file_location(name, script_path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


# Import markdown_sections first so check_pr_description can resolve its
# `from markdown_sections import ...` against the module we loaded above.
_load("markdown_sections", "markdown_sections.py")
_prod = _load("check_pr_description", "check_pr_description.py")
validate_pr_body = _prod.validate_pr_body
body_from_event = _prod.body_from_event
extract_human_note = _prod.extract_human_note
extract_linked_issue_numbers = _prod.extract_linked_issue_numbers
validate_linked_issue_ready = _prod.validate_linked_issue_ready
fetch_issue_details = _prod.fetch_issue_details


VALID_BODY = """<!-- Keep this PR as draft until it is ready for review. -->

HUMAN:

I reviewed the agent's changes and confirmed they do what the PR says.
The implementation is small and the validation output matches the goal.

AGENT:

---

## Why

The existing workflow did not make the missing human context visible enough.

## Summary

- Add a required PR description readiness check.

## Issue Number

N/A

## How to Test

Ran the new validation script against a passing and failing PR body.

## Video/Screenshots

N/A

## Type

- [ ] Bug fix
- [x] Feature
- [ ] Refactor
- [ ] Breaking change
- [ ] Docs / chore

## Notes

N/A
"""


def test_valid_pr_body_passes():
    assert validate_pr_body(VALID_BODY) == []


def test_human_section_must_be_first_visible_line_and_filled():
    body = VALID_BODY.replace("HUMAN:", "## Summary", 1)

    errors = validate_pr_body(body)

    assert "The first visible line of the PR description must be `HUMAN:`." in errors
    assert "Add a short human-written note between `HUMAN:` and `AGENT:`." in errors


def test_required_template_fields_must_be_present_and_filled():
    how_to_test = (
        "## How to Test\n\n"
        "Ran the new validation script against a passing and failing PR body."
    )
    body = VALID_BODY.replace(how_to_test, "## How to Test\n\n<!-- TODO -->")
    body = body.replace("## Summary", "## Details")

    errors = validate_pr_body(body)

    assert "Fill in the `## How to Test` section of the PR template." in errors
    assert "Keep the `## Summary` section from the PR template." in errors


def test_optional_template_sections_may_be_removed():
    body = VALID_BODY.replace("## Issue Number\n\nN/A\n\n", "")
    body = body.split("## Video/Screenshots", maxsplit=1)[0]

    assert validate_pr_body(body) == []


FENCED_TEMPLATE_BODY = """HUMAN:

Quoting the template I was asked to fill in:

```
HUMAN:
I really did test this thoroughly by hand, twice, on my own machine.
AGENT:
```
"""


def test_fenced_human_marker_does_not_supply_the_note():
    assert extract_human_note(FENCED_TEMPLATE_BODY) == ""


def test_fenced_agent_marker_does_not_satisfy_validation():
    errors = validate_pr_body(FENCED_TEMPLATE_BODY)
    assert "Add a short human-written note between `HUMAN:` and `AGENT:`." in errors
    assert "Keep the `AGENT:` marker from the PR template." in errors


def test_real_markers_still_supply_the_note():
    body = """HUMAN:

I ran the checker suite and reproduced the fenced-heading case by hand.

AGENT:

## Why
x
"""
    assert "reproduced the fenced-heading case" in extract_human_note(body)
    errors = validate_pr_body(body)
    assert "Keep the `AGENT:` marker from the PR template." not in errors
    assert "Add a short human-written note between `HUMAN:` and `AGENT:`." not in errors


def test_body_from_event_reads_pull_request_body(tmp_path: Path):
    event_path = tmp_path / "event.json"
    event_path.write_text(
        json.dumps(
            {
                "pull_request": {"body": VALID_BODY},
                "repository": {"full_name": "org/repo"},
            }
        )
    )

    body, repo = body_from_event(event_path)
    assert body == VALID_BODY
    assert repo == "org/repo"


@pytest.mark.parametrize("hash_length", [40, 64])
def test_experimental_verifier_cli(monkeypatch, tmp_path: Path, capsys, hash_length):
    repo = "enyst/openhands-agent-server"
    base_sha, head_sha, canvas_sha = (char * hash_length for char in "abc")
    evidence = ".pr/experimental-verify-2026-12-17/README.md"
    body = (
        "Experimental Verify nightly: verifier-only\n\nAGENT:\n\n"
        "Run date 2026-12-17.\n\n"
        f"- Exact base main `{base_sha}`\n"
        f"- Canvas source pin `{canvas_sha}`\n"
        f"- Server and SDK source pin `{base_sha}`\n\n"
        "## Why\n\nRefresh the verification map.\n\n"
        "## Summary\n\nUpdate a focused recipe.\n\n"
        "## How to Test\n\nRun the pinned recipe.\n\n"
        f"[Evidence](https://github.com/{repo}/blob/{head_sha}/{evidence})\n"
    )
    pr = {
        "number": 59,
        "body": body,
        "user": {"login": "enyst"},
        "base": {"repo": {"full_name": repo}, "ref": "main", "sha": base_sha},
        "head": {
            "repo": {"full_name": repo},
            "ref": "verify/nightly-2026-12-17",
            "sha": head_sha,
        },
        "changed_files": 2,
    }
    files = [
        {"filename": ".agents/skills/verify-sdk/SKILL.md", "status": "modified"},
        {"filename": evidence, "status": "added"},
    ]
    event_path = tmp_path / "event.json"
    files_path = tmp_path / "files.json"
    monkeypatch.setattr(
        sys,
        "argv",
        ["validator", "--event-path", str(event_path), "--files-file", str(files_path)],
    )
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)

    def run(pr=pr, files=files, repo=repo):
        event_path.write_text(
            json.dumps({"repository": {"full_name": repo}, "pull_request": pr})
        )
        files_path.write_text(json.dumps(files))
        result = _prod.main()
        return result, capsys.readouterr().out

    assert run() == (0, "PR description validation passed.\n")
    next_evidence = ".pr/experimental-verify-2026-12-18/README.md"
    next_body = body.replace("Run date 2026-12-17.", "Run date 2026-12-18.").replace(
        evidence, next_evidence
    )
    next_pr = {**pr, "body": next_body, "changed_files": 3}
    next_file = {"filename": next_evidence, "status": "added"}
    assert run(pr=next_pr, files=[*files, next_file]) == (
        0,
        "PR description validation passed.\n",
    )
    unrelated = {**next_file, "filename": next_evidence.replace("18/", "18-copy/")}
    assert (
        "dated evidence for this rolling PR"
        in run(pr=next_pr, files=[*files, unrelated])[1]
    )
    assert (
        "exact PR head SHA"
        in run(
            pr={**next_pr, "body": next_body.replace(next_evidence, evidence)},
            files=[*files, next_file],
        )[1]
    )
    other_author = {**pr, "user": {"login": "other-user"}}
    assert "owned Experimental nightly PR" in run(pr=other_author)[1]
    fork_head = {**pr, "head": {**pr["head"], "repo": {"full_name": "fork/repo"}}}
    assert "owned Experimental nightly PR" in run(pr=fork_head)[1]
    assert "complete, nonempty PR file list" in run(files=files[:1])[1]
    renamed_product = {
        **files[0],
        "status": "renamed",
        "previous_filename": "openhands-sdk/product.py",
    }
    assert (
        "permits only Server/SDK Verify files"
        in run(files=[renamed_product, files[1]])[1]
    )
    stale = {
        **pr,
        "base": {**pr["base"], "sha": "d" * hash_length},
        "head": {**pr["head"], "sha": "e" * hash_length},
    }
    code, output = run(pr=stale)
    assert code == 1 and "Exact base main" in output and "exact PR head SHA" in output
    code, output = run(repo="OpenHands/software-agent-sdk")
    assert code == 1 and "first visible line" in output and "Link an issue" in output
    product_fix = {**pr, "body": body.replace("verifier-only", "product-fix", 1)}
    code, output = run(pr=product_fix)
    assert code == 1 and "Link an issue" in output

    monkeypatch.setattr(sys, "argv", ["validator"])
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(event_path))
    monkeypatch.setenv("GITHUB_TOKEN", "test-token")
    monkeypatch.setattr(_prod, "fetch_pr_files", lambda number, token: files)
    assert run() == (0, "PR description validation passed.\n")


def test_extract_linked_issue_numbers_keyword_and_bare_ref():
    body = (
        "Fixes #12\n"
        "Closes #12 again\n"
        "resolves #34\n"
        "## Issue Number\n"
        "Issue: #56, see also #12\n"
    )
    assert extract_linked_issue_numbers(body) == [12, 34, 56]


def test_extract_linked_issue_numbers_only_bare_ref_in_issue_section():
    body = "## Summary\n\nSome work.\n\n## Issue Number\n\n#7\n"
    assert extract_linked_issue_numbers(body) == [7]


@pytest.mark.parametrize(
    "body",
    [
        pytest.param(
            "## Summary\n\nSee #42 for background.\n\n## Issue Number\n\nN/A\n",
            id="no_bare_ref_outside_issue_section",
        ),
        # "fix"/"clos"/"resolv" must not match inside larger words.
        pytest.param(
            "## Summary\n\n"
            "crucifixes #12, encloses #34, transfixes #56.\n\n"
            "## Issue Number\n\nN/A\n",
            id="keyword_inside_word_is_ignored",
        ),
    ],
)
def test_extract_linked_issue_numbers_finds_none(body):
    assert extract_linked_issue_numbers(body) == []


def test_validate_linked_issue_ready_requires_a_number():
    errors = validate_linked_issue_ready(
        "## Issue Number\n\nN/A\n", "org/repo", "token"
    )
    assert errors and "Link an issue" in errors[0]


def test_validate_linked_issue_ready_no_token_skips_network(monkeypatch):
    def _fail(*args, **kwargs):
        raise AssertionError("should not call the network without a token")

    monkeypatch.setattr(_prod, "fetch_issue_details", _fail)
    assert validate_linked_issue_ready("Fixes #12\n", None, None) == []


@pytest.mark.parametrize(
    ("labels", "created_at"),
    [
        pytest.param(
            ["ready-for-dev"], "2026-08-13T00:00:00Z", id="passes_with_ready_label"
        ),
        pytest.param(
            ["bug"], "2026-01-15T00:00:00Z", id="grandfathers_pre_rollout_issue"
        ),
        # Same issue as #4468/#4469: opened on the rollout day (2026-08-12) before
        # the workflow was deployed, so it was never labeled. It must be exempt.
        pytest.param(
            ["bug"],
            "2026-08-12T06:46:00Z",
            id="grandfathers_rollout_day_before_deployment",
        ),
    ],
)
def test_validate_linked_issue_ready_accepts(monkeypatch, labels, created_at):
    monkeypatch.setattr(
        _prod,
        "fetch_issue_details",
        lambda repo, num, token: (labels, created_at),
    )
    assert validate_linked_issue_ready("Fixes #12\n", "org/repo", "token") == []


def test_validate_linked_issue_ready_fails_for_new_not_ready_issue(monkeypatch):
    monkeypatch.setattr(
        _prod,
        "fetch_issue_details",
        lambda repo, num, token: (["bug"], "2026-08-13T00:00:00Z"),
    )
    errors = validate_linked_issue_ready("Fixes #12\n", "org/repo", "token")
    assert errors and "ready-for-dev" in errors[0]


def test_validate_linked_issue_ready_new_unready_not_masked_by_ready_sibling(
    monkeypatch,
):
    def _issues(repo, num, token):
        # #12 carries ready-for-dev; #34 is new and not ready.
        if num == 34:
            return ["bug"], "2026-08-13T00:00:00Z"
        return ["ready-for-dev"], "2026-08-13T00:00:00Z"

    monkeypatch.setattr(_prod, "fetch_issue_details", _issues)
    body = "Fixes #12 and Closes #34"
    errors = validate_linked_issue_ready(body, "org/repo", "token")
    assert "#34" in errors[0]
    assert "ready-for-dev" in errors[0]


def test_validate_linked_issue_ready_returns_error_when_all_issues_not_found(
    monkeypatch,
):
    import urllib.error
    from http.client import HTTPMessage

    def _missing(repo, num, token):
        raise urllib.error.HTTPError(
            "https://api.github.com", 404, "Not Found", HTTPMessage(), None
        )

    monkeypatch.setattr(_prod, "fetch_issue_details", _missing)
    errors = validate_linked_issue_ready("Fixes #12\n", "org/repo", "token")
    assert errors and "could not be found" in errors[0]
