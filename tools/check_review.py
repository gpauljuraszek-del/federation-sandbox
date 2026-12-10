"""Require a machine-checked review record on the current PR head.

Reads the pull request body, issue comments and review bodies through the
GitHub API (read-only GITHUB_TOKEN) and looks for fenced blocks like:

    ```review-record
    builder: Jim  builder_family: gemini
    reviewer: Roux  reviewer_family: claude
    reviewed_sha: <40 hex characters>
    verdict: approve
    commands: python3 -m unittest discover -s tests; python3 tools/check_task.py 4
    ```

The latest valid record wins. It passes only if the families differ and are
both known, reviewed_sha equals the PR's current head SHA, and the verdict is
approve. All seats share one GitHub account, so a passing check means a record
*claiming* a family-different review of the exact head exists, not who wrote it,
which model ran, or that the commands were run.

A source (body, comment or review) that has a line opening a review-record fence must be
plain: that closed column-0 fence is the only fence in it, with no raw HTML (a '<' followed
by a letter, '/', '!' or '?'), no invisible or control characters (BOM, zero-width space),
and no quoted, indented or second copy. Otherwise the source
is unreadable, and an unreadable source after the latest valid record makes the check fail,
so markup cannot hide or swallow a withdrawal. The scan does not emulate Markdown.

Exit status: 0 pass, 1 fail, 2 error (missing input or API failure).
"""
import argparse
import json
import os
import re
import sys
import unicodedata
import urllib.error
import urllib.request

FAMILIES = ("claude", "gpt", "gemini", "grok", "muse", "other")
VERDICTS = ("approve", "request-changes")
KEYS = ("builder_family", "reviewer_family", "builder", "reviewer", "reviewed_sha", "verdict", "commands")
REQUIRED = KEYS
KEY_AT = re.compile(r"(?:^| {2,})(" + "|".join(KEYS) + r"):[ \t]*")
UNKNOWN_KEY = re.compile(r"^\s*[A-Za-z_][\w-]*:\s")
FENCE_RUN = re.compile(r"`{3,}|~{3,}")
OPEN_FENCE = re.compile(r"^ {0,3}(?:(`{3,})[ \t]*([^`\s]*)[^`]*|(~{3,})[ \t]*(\S*).*)$")
RAW_HTML = re.compile(r"<[A-Za-z/!?]")
LOOKS_LIKE_RECORD = re.compile(r"[`~]{3,}[ \t]*review-record")
HIDDEN = {"Cc", "Cf", "Cs", "Co", "Cn", "Zl", "Zp"}
SHA = re.compile(r"^[0-9a-f]{40}$")


class RecordError(ValueError):
    """A review-record block that cannot be used."""


def read_source(text):
    """Strictly read one source (PR body, comment or review).

    Returns (blocks, problem). Text that does not look like it carries a record (no
    line that opens a review-record fence, even indented or quoted) yields ([], None).
    Otherwise it must be plain: no raw HTML, and exactly one fence, a column-0
    closed ```review-record fence. Anything else is a problem, so a withdrawal that
    is hidden or swallowed by other markup cannot be skipped silently. The scan
    does not emulate Markdown beyond that.
    """
    text = re.sub(r"\r\n|\r", "\n", text or "")  # CommonMark treats a bare CR as a line ending
    if not LOOKS_LIKE_RECORD.search(text):
        return [], None
    odd = sorted({f"U+{ord(c):04X}" for c in text if unicodedata.category(c) in HIDDEN and c not in "\n\t"})
    if odd:
        return [], "ignored because it contains invisible or control characters: " + ", ".join(odd[:5])
    if RAW_HTML.search(text):
        return [], "ignored because it contains raw HTML (any '<' followed by a letter, '/', '!' or '?')"
    lines, blocks, others, i = text.split("\n"), [], 0, 0
    while i < len(lines):
        match = OPEN_FENCE.match(lines[i])
        is_column_zero = not lines[i].startswith(" ")
        i += 1
        if not match:
            continue
        fence = match.group(1) or match.group(3)
        info = match.group(2) if match.group(1) else match.group(4)
        close = re.compile(r"^ {0,3}" + re.escape(fence[0]) + "{" + str(len(fence)) + r",}[ \t]*$")
        body = []
        while i < len(lines) and not close.match(lines[i]):
            body.append(lines[i])
            i += 1
        closed = i < len(lines)
        i += 1
        if info == "review-record" and is_column_zero and closed:
            blocks.append("\n".join(body))
        else:
            others += 1
    # Any line that holds a run of three backticks or tildes after optional blockquote
    # markers, list markers and whitespace is a fence line, wherever it is nested. The one
    # record is made of exactly two: its opening and its closing fence.
    # A run of three or more backticks or tildes anywhere (any nesting, any container,
    # any line) can be a fence. The one record consists of exactly two such runs.
    fence_runs = len(FENCE_RUN.findall(text))
    if others or len(blocks) != 1 or len(LOOKS_LIKE_RECORD.findall(text)) != 1 or fence_runs != 2:
        return [], "must contain exactly one fence, a closed column-0 review-record fence, and no quoted, indented, unclosed or other fences"
    return blocks, None


def parse_record(block):
    """Parse one block into a dict, or raise RecordError."""
    fields, current = {}, None
    for line in block.split("\n"):
        line = line.strip()
        if not line:
            continue
        if current == "commands" and not KEY_AT.match(line) and not UNKNOWN_KEY.match(line):
            fields["commands"] += " " + line.strip()
            continue
        if not KEY_AT.match(line):
            raise RecordError(f"line must start with a known key (keys are case-sensitive): {line[:60]}")
        position = 0
        while True:
            match = KEY_AT.search(line, position)
            if not match:
                break
            key = match.group(1)
            if key in fields:
                raise RecordError(f"duplicate key: {key}")
            start = match.end()
            following = KEY_AT.search(line, start)
            end = following.start() if following else len(line)
            fields[key] = line[start:end].strip()
            current, position = key, end
    missing = [k for k in REQUIRED if not fields.get(k)]
    if missing:
        raise RecordError("missing or empty: " + ", ".join(missing))
    for key in ("builder_family", "reviewer_family", "verdict", "reviewed_sha"):
        fields[key] = fields[key].lower()
    for key in ("builder_family", "reviewer_family"):
        if fields[key] not in FAMILIES:
            raise RecordError(f"{key} must be one of {', '.join(FAMILIES)}")
    if fields["verdict"] not in VERDICTS:
        raise RecordError("verdict must be approve or request-changes")
    if not SHA.match(fields["reviewed_sha"]):
        raise RecordError("reviewed_sha must be 40 lowercase hex characters")
    return fields


def judge(record, head_sha, where):
    """Apply the pass rules to one parsed record. Returns (ok, message)."""
    if record["verdict"] != "approve":
        return False, f"{where}: verdict is {record['verdict']}."
    if "other" in (record["builder_family"], record["reviewer_family"]):
        return False, f"{where}: family 'other' cannot establish independence."
    if record["reviewer_family"] == record["builder_family"]:
        return False, f"{where}: reviewer family equals builder family ({record['builder_family']})."
    if record["reviewed_sha"] != head_sha.lower():
        return False, f"{where}: reviewed {record['reviewed_sha'][:12]} but the PR head is {head_sha[:12]}."
    return True, f"{where}: approved head {head_sha[:12]}; builder family {record['builder_family']}."


def evaluate(head_sha, items):
    """Decide pass/fail. items is a list of (sort_key, source, text), any order.
    sort_key is (timestamp, rank, id); the PR body has rank 0, comments 1, reviews 2.

    Returns (ok, message). The latest valid record decides. Fail closed when:
    an unreadable record or raw HTML source comes after it, or another source with
    the same timestamp would decide differently (order cannot be established).
    Unreadable records before the latest valid one are ignored and reported.
    """
    records, problems, position = [], [], 0
    for sort_key, source, text in sorted(items, key=lambda item: item[0]):
        stamp = sort_key[0]
        blocks, problem = read_source(text)
        position += 1
        if problem:
            problems.append((stamp, position, source, problem))
            continue
        for block in blocks:
            try:
                records.append((stamp, position, source, parse_record(block)))
            except RecordError as error:
                problems.append((stamp, position, source, str(error)))
    if not records:
        if problems:
            return False, "No valid review-record. " + "; ".join(f"{src}: {msg}" for _, _, src, msg in problems)
        return False, "No review-record block found in the PR body, comments or reviews."
    stamp, found_at, source, record = records[-1]
    body_records = [r for r in records if r[2] == "PR body"]
    body_problems = [p for p in problems if p[2] == "PR body"]
    if (body_records or body_problems) and any(r[2] != "PR body" for r in records):
        # The PR body's last edit time is unknown, so it may be the newest record.
        others = [judge(r[3], head_sha, "x")[0] for r in records if r[2] != "PR body"]
        if body_problems or any(judge(r[3], head_sha, "x")[0] != others[-1] for r in body_records):
            return False, "The PR body holds a review record whose edit time is unknown and that could change the outcome; post the record as a PR review instead."
        records = [r for r in records if r[2] != "PR body"]
        stamp, found_at, source, record = records[-1]
    unreadable = [f"{src}: {msg}" for st, at, src, msg in problems if at > found_at or (st == stamp and src != source)]
    if unreadable:
        # A newer (or same-instant) record that cannot be read may have been meant to withdraw the approval.
        return False, "A later review-record cannot be read, so the earlier approval is not trusted: " + "; ".join(unreadable)
    where = f"latest valid record ({source}, reviewer {record['reviewer']}, {record['reviewer_family']})"
    result = judge(record, head_sha, where)
    for st, at, src, other in records[:-1]:
        if st == stamp and src != source and judge(other, head_sha, "x")[0] != result[0]:
            return False, f"{where}: {src} has the same timestamp and would decide differently, so the order cannot be established; post a new record."
    if problems:
        ok, message = result
        return ok, message + " [ignored earlier unreadable: " + "; ".join(f"{src}: {msg}" for _, _, src, msg in problems) + "]"
    return result


def api_get(url, token):
    """GET url and follow Link pagination; returns the combined JSON list/object."""
    results = []
    while url:
        request = urllib.request.Request(url, headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "federation-sandbox-check-review",
        })
        with urllib.request.urlopen(request, timeout=30) as response:
            data = json.load(response)
            link = response.headers.get("Link", "")
        if not isinstance(data, list):
            return data
        results.extend(data)
        found = re.search(r'<([^>]+)>;\s*rel="next"', link)
        url = found.group(1) if found else None
    return results


def pr_number(event_name, event, override=None):
    """Return the PR number, or None if the event is not about a PR."""
    if override:
        return int(override)
    if event_name == "issue_comment":
        issue = event.get("issue", {})
        return issue.get("number") if "pull_request" in issue else None
    return (event.get("pull_request") or {}).get("number")


def collect(repo, number, token, base="https://api.github.com"):
    """Fetch (head_sha, items) for the PR through the API.

    Order is by timestamp: the PR body counts as posted when the PR was created, a comment
    as of its last edit, a review when it was submitted. Pending and dismissed reviews are
    skipped.
    """
    prefix = f"{base}/repos/{repo}"
    pr = api_get(f"{prefix}/pulls/{number}", token)
    # The API has no time for the last edit of a PR body, so a record in it has no known
    # position. evaluate() treats a record-bearing PR body as a possible later record.
    items = [(("", 0, 0), "PR body", pr.get("body") or "")]
    for c in api_get(f"{prefix}/issues/{number}/comments?per_page=100", token):
        stamp = c.get("updated_at") or c["created_at"]
        items.append(((stamp, 1, c["id"]), f"comment {c['id']}", c.get("body") or ""))
    for r in api_get(f"{prefix}/pulls/{number}/reviews?per_page=100", token):
        if r.get("state") not in ("DISMISSED", "PENDING") and r.get("submitted_at"):
            items.append(((r["submitted_at"], 2, r["id"]), f"review {r['id']}", r.get("body") or ""))
    return pr["head"]["sha"], items


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--pr", help="PR number (default: taken from the GitHub event)")
    args = parser.parse_args(argv)
    token, repo = os.environ.get("GITHUB_TOKEN"), os.environ.get("GITHUB_REPOSITORY")
    if not token or not repo:
        print("GITHUB_TOKEN and GITHUB_REPOSITORY are required.", file=sys.stderr)
        return 2
    event_name = os.environ.get("GITHUB_EVENT_NAME", "")
    event = {}
    if os.environ.get("GITHUB_EVENT_PATH"):
        with open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8") as handle:
            event = json.load(handle)
    number = pr_number(event_name, event, args.pr)
    if number is None:
        print("Not a pull request event; nothing to check.")
        return 0
    try:
        head, items = collect(repo, number, token, os.environ.get("GITHUB_API_URL", "https://api.github.com"))
    except (urllib.error.URLError, KeyError, ValueError) as error:
        print(f"Could not read PR #{number}: {error}", file=sys.stderr)
        return 2
    event_head = ((event.get("pull_request") or {}).get("head") or {}).get("sha")
    if event_head and event_head.lower() != head.lower():
        # The run was triggered for an older head; a newer run covers the current one.
        ok, message = False, f"this run was triggered for head {event_head[:12]} but the PR head is now {head[:12]}."
    else:
        ok, message = evaluate(head, items)
    print(f"PR #{number}: {'PASS' if ok else 'FAIL'}: {message}")
    if event_name == "issue_comment":
        # An issue_comment run reports against the default branch commit, not the PR head,
        # so it cannot gate the PR. The gating run is the pull_request or pull_request_review one.
        print("::notice::issue_comment run is informational; post the record as a PR review to re-run the gating check.")
        return 0
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
