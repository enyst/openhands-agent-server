from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

from markdown_sections import find_headings, without_fenced_code_blocks


# Reject placeholders while allowing a concise human-written sentence.
MIN_HUMAN_NOTE_CHARS = 20
# These are the only PR-template sections that must remain and contain content.
REQUIRED_TEMPLATE_FIELDS: tuple[str, ...] = ("Why", "Summary", "How to Test")

HTML_COMMENT_RE = re.compile(r"<!--[\s\S]*?-->")
HEADING_RE = re.compile(r"(?m)^##\s+(.+?)\s*$")
HUMAN_HEADING_RE = re.compile(r"(?im)^\s*HUMAN:\s*$")
AGENT_HEADING_RE = re.compile(r"(?im)^\s*AGENT:\s*$")
ISSUE_REF_RE = re.compile(r"(?i)\b(?:fix|clos|resolv)(?:e?(?:s|d)?|ing)?\s+#(\d+)")
BARE_ISSUE_REF_RE = re.compile(r"(?<!\w)#(\d+)")
READY_FOR_DEV_LABEL = "ready-for-dev"
# Older issues are exempt: the rollout did not evaluate them retroactively.
# The cutoff is the UTC day after deployment (2026-08-12), so issues opened
# earlier on deployment day are also exempt. Issues from 2026-08-13 need the label.
READY_FOR_DEV_ROLLOUT_ISO = "2026-08-13"
EXPERIMENTAL_REPO = "enyst/openhands-agent-server"
VERIFIER_MARKER = "Experimental Verify nightly: verifier-only"
RUN_DATE = r"[0-9]{4}-[0-9]{2}-[0-9]{2}"
VERIFIER_BRANCH = re.compile(rf"verify/nightly-({RUN_DATE})")
VERIFIER_PATHS = (".agents/skills/verify-agent-server/", ".agents/skills/verify-sdk/")
VERIFIER_EVIDENCE = re.compile(rf"\.pr/experimental-verify-({RUN_DATE})/.+")
COMMIT_SHA = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")


def visible_text(text: str) -> str:
    """Return PR body content that should count as author-provided text."""
    lines = []
    for line in HTML_COMMENT_RE.sub("", text).splitlines():
        stripped = line.strip()
        if stripped and stripped != "-":
            lines.append(stripped)
    return "\n".join(lines).strip()


def first_visible_line(text: str) -> str:
    for line in HTML_COMMENT_RE.sub("", text).splitlines():
        stripped = line.strip()
        if stripped:
            return stripped
    return ""


def extract_sections(body: str) -> dict[str, str]:
    matches = find_headings(body, HEADING_RE)
    sections: dict[str, str] = {}
    for index, match in enumerate(matches):
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(body)
        sections[match.group(1).strip()] = body[start:end]
    return sections


def extract_human_note(body: str) -> str:
    """Return human-written text in the required location before `AGENT:`.

    The markers are located outside fenced code blocks so that quoting the
    template does not stand in for filling it out. Offsets are preserved by the
    masking, so the note itself is still read from the original body.
    """
    outside_fences = without_fenced_code_blocks(body)

    human_match = HUMAN_HEADING_RE.search(outside_fences)
    if human_match is None:
        return ""

    agent_match = AGENT_HEADING_RE.search(outside_fences, human_match.end())
    if agent_match is None:
        return ""

    return visible_text(body[human_match.end() : agent_match.start()])


def extract_linked_issue_numbers(body: str) -> list[int]:
    numbers: list[int] = []
    seen: set[int] = set()
    for match in ISSUE_REF_RE.finditer(body):
        number = int(match.group(1))
        if number not in seen:
            numbers.append(number)
            seen.add(number)

    sections = extract_sections(body)
    issue_section = sections.get("Issue Number", "")
    for match in BARE_ISSUE_REF_RE.finditer(issue_section):
        number = int(match.group(1))
        if number not in seen:
            numbers.append(number)
            seen.add(number)
    return numbers


def fetch_issue_details(
    repo: str, issue_number: int, token: str
) -> tuple[list[str], str]:
    """Return an issue's (labels, created_at) from the GitHub API."""
    request = urllib.request.Request(
        f"https://api.github.com/repos/{repo}/issues/{issue_number}",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
        },
    )
    with urllib.request.urlopen(request, timeout=10) as response:  # noqa: S310 - trusted HTTPS API
        issue = json.loads(response.read().decode())
    labels = [
        label["name"] for label in issue.get("labels", []) if isinstance(label, dict)
    ]
    created_at = issue.get("created_at", "")
    return labels, created_at


def validate_linked_issue_ready(
    body: str, repo: str | None = None, token: str | None = None
) -> list[str]:
    numbers = extract_linked_issue_numbers(body)
    if not numbers:
        return [
            "Link an issue in the `## Issue Number` section (e.g. `Fixes #123`). "
            "Newly opened issues must carry the `ready-for-dev` label."
        ]
    if not repo or not token:
        return []

    checked: list[int] = []
    not_ready_new: list[int] = []
    for number in numbers:
        try:
            labels, created_at = fetch_issue_details(repo, number, token)
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                continue
            raise
        checked.append(number)
        if READY_FOR_DEV_LABEL in (label.lower() for label in labels):
            continue
        if created_at[:10] < READY_FOR_DEV_ROLLOUT_ISO:
            # Predates the rollout; grandfathered to avoid retroactive blocking.
            continue
        not_ready_new.append(number)

    if not checked:
        refs = ", ".join(f"#{number}" for number in numbers)
        return [f"Referenced issue(s) {refs} could not be found in this repository."]
    if not_ready_new:
        refs = ", ".join(f"#{number}" for number in not_ready_new)
        return [
            f"Linked issue(s) ({refs}) carry neither `ready-for-dev` nor a "
            "pre-rollout creation date. Newly referenced issues must meet the "
            "readiness criteria before a PR can be opened."
        ]
    return []


def validate_pr_body(body: str, *, experimental_verifier: bool = False) -> list[str]:
    errors: list[str] = []

    if not experimental_verifier and first_visible_line(body) != "HUMAN:":
        errors.append("The first visible line of the PR description must be `HUMAN:`.")

    if (
        not experimental_verifier
        and len(extract_human_note(body)) < MIN_HUMAN_NOTE_CHARS
    ):
        errors.append("Add a short human-written note between `HUMAN:` and `AGENT:`.")

    if AGENT_HEADING_RE.search(without_fenced_code_blocks(body)) is None:
        errors.append("Keep the `AGENT:` marker from the PR template.")

    sections = extract_sections(body)
    for section in REQUIRED_TEMPLATE_FIELDS:
        if section not in sections:
            errors.append(f"Keep the `## {section}` section from the PR template.")
        elif not visible_text(sections[section]):
            errors.append(f"Fill in the `## {section}` section of the PR template.")

    return errors


def fetch_pr_files(number: int, token: str) -> list[dict]:
    files: list[dict] = []
    for page in range(1, 31):  # GitHub returns at most 3,000 PR files.
        request = urllib.request.Request(
            f"https://api.github.com/repos/{EXPERIMENTAL_REPO}/pulls/{number}/files"
            f"?per_page=100&page={page}",
            headers={"Authorization": f"Bearer {token}"},
        )
        with urllib.request.urlopen(request, timeout=10) as response:  # noqa: S310 - trusted HTTPS API
            batch = json.load(response)
        files.extend(batch)
        if len(batch) < 100:
            break
    return files


def validate_experimental_verifier(
    body: str, pr: dict, files_file: Path | None, token: str | None
) -> list[str]:
    """Validate the Experimental verifier format from trusted GitHub metadata."""
    head, base = pr.get("head", {}), pr.get("base", {})
    branch = VERIFIER_BRANCH.fullmatch(head.get("ref", ""))
    if (
        pr.get("user", {}).get("login") not in {"enyst", "smolpaws"}
        or (head.get("repo") or {}).get("full_name") != EXPERIMENTAL_REPO
        or (base.get("repo") or {}).get("full_name") != EXPERIMENTAL_REPO
        or base.get("ref") != "main"
        or not branch
    ):
        return [
            "The verifier-only format requires an owned Experimental nightly PR "
            "to main."
        ]

    if files_file is not None:
        files = json.loads(files_file.read_text())
    elif token and isinstance(pr.get("number"), int):
        files = fetch_pr_files(pr["number"], token)
    else:
        return ["Supply the GitHub PR file list to validate verifier-only scope."]
    if (
        not isinstance(files, list)
        or not files
        or len(files) != pr.get("changed_files")
    ):
        return [
            "The verifier-only format requires the complete, nonempty PR file list."
        ]

    visible_body = without_fenced_code_blocks(HTML_COMMENT_RE.sub("", body))
    run_dates = re.findall(rf"(?m)^Run date ({RUN_DATE})\.[ \t]*\r?$", visible_body)
    if len(run_dates) != 1 or run_dates[0] < branch[1]:
        return ["Record the current run date on or after the nightly branch date."]
    run_date = run_dates[0]
    evidence_index = f".pr/experimental-verify-{run_date}/README.md"
    for file in files:
        paths = [file["filename"]]
        if file.get("status") == "renamed":
            paths.append(file.get("previous_filename", ""))
        for path in paths:
            if path.startswith(VERIFIER_PATHS):
                continue
            evidence = VERIFIER_EVIDENCE.fullmatch(path)
            if not evidence or not branch[1] <= evidence[1] <= run_date:
                return [
                    "The verifier-only format permits only Server/SDK Verify files "
                    "and dated evidence for this rolling PR."
                ]

    errors = validate_pr_body(body, experimental_verifier=True)
    for label in ("Exact base main", "Canvas source pin", "Server and SDK source pin"):
        pin = re.search(
            rf"(?m)^- {label} `({COMMIT_SHA.pattern})`(?:\s|$)", visible_body
        )
        if not pin or (label == "Exact base main" and pin[1] != base.get("sha")):
            errors.append(
                f"Record the full commit SHA for {label} in the verifier description."
            )

    head_sha = head.get("sha", "")
    evidence_url = (
        f"https://github.com/{EXPERIMENTAL_REPO}/blob/{head_sha}/{evidence_index}"
    )
    if (
        not COMMIT_SHA.fullmatch(head_sha)
        or f"]({evidence_url})" not in visible_body
        or not any(
            file["filename"] == evidence_index and file.get("status") != "removed"
            for file in files
        )
    ):
        errors.append("Link this run's evidence README at the exact PR head SHA.")
    return errors


def body_from_event(event_path: Path) -> tuple[str, str | None]:
    """Return the (pull request body, repository full name) from an event payload."""
    payload = json.loads(event_path.read_text())
    pull_request = payload.get("pull_request")
    if not isinstance(pull_request, dict):
        raise ValueError("GitHub event payload does not contain a pull_request object")
    body = pull_request.get("body")
    body = body if isinstance(body, str) else ""
    repo = payload.get("repository", {}).get("full_name")
    return body, repo if isinstance(repo, str) else None


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Validate pull request description readiness from --body-file "
            "or a GitHub event payload."
        )
    )
    parser.add_argument(
        "--body-file", type=Path, help="Read a PR description body from a file."
    )
    parser.add_argument(
        "--event-path",
        type=Path,
        default=Path(os.environ["GITHUB_EVENT_PATH"])
        if "GITHUB_EVENT_PATH" in os.environ
        else None,
        help="Read the PR description body from a GitHub event payload.",
    )
    parser.add_argument(
        "--files-file",
        type=Path,
        help="Read the complete GitHub PR files JSON array for a local verifier check.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.body_file is not None:
        body = args.body_file.read_text()
        repo = None
    elif args.event_path is not None:
        body, repo = body_from_event(args.event_path)
    else:
        raise SystemExit("Pass --body-file or set GITHUB_EVENT_PATH.")

    token = os.environ.get("GITHUB_TOKEN")
    if repo == EXPERIMENTAL_REPO and first_visible_line(body) == VERIFIER_MARKER:
        pr = json.loads(args.event_path.read_text())["pull_request"]
        errors = validate_experimental_verifier(body, pr, args.files_file, token)
    else:
        errors = validate_pr_body(body)
        errors.extend(validate_linked_issue_ready(body, repo, token))

    for error in errors:
        print(f"::error::{error}")

    if errors:
        print(f"PR description validation failed with {len(errors)} error(s).")
        return 1

    print("PR description validation passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
