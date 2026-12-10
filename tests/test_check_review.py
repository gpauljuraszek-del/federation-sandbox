import io
import json
import os
import unittest
from contextlib import redirect_stdout
from unittest import mock

from tools import check_review
from tools.check_review import RecordError, evaluate, parse_record, read_source

HEAD = "a" * 40
OLD = "b" * 40


def block(builder_family="gemini", reviewer_family="claude", sha=HEAD, verdict="approve", extra=""):
    return (
        "Review done.\n\n```review-record\n"
        f"builder: Jim  builder_family: {builder_family}\n"
        f"reviewer: Roux  reviewer_family: {reviewer_family}\n"
        f"reviewed_sha: {sha}\n"
        f"verdict: {verdict}\n"
        "commands: python3 -m unittest discover -s tests; python3 tools/check_task.py 4\n"
        f"{extra}```\n"
    )


def item(n, text, source=None):
    return ((f"2026-12-10T12:{n:02d}:00Z", 1, n), source or f"comment {n}", text)


class EvaluateTests(unittest.TestCase):
    def test_pass(self):
        ok, message = evaluate(HEAD, [item(1, block())])
        self.assertTrue(ok, message)

    def test_same_family_fails(self):
        ok, message = evaluate(HEAD, [item(1, block("claude", "claude"))])
        self.assertFalse(ok)
        self.assertIn("equals builder family", message)

    def test_stale_sha_fails(self):
        ok, message = evaluate(HEAD, [item(1, block(sha=OLD))])
        self.assertFalse(ok)
        self.assertIn("PR head", message)

    def test_missing_block_fails(self):
        ok, message = evaluate(HEAD, [item(1, "Looks good to me, approve."), (("", 0, 0), "PR body", None)])
        self.assertFalse(ok)
        self.assertIn("No review-record", message)

    def test_request_changes_fails(self):
        ok, message = evaluate(HEAD, [item(1, block(verdict="request-changes"))])
        self.assertFalse(ok)
        self.assertIn("request-changes", message)

    def test_malformed_block_fails(self):
        ok, message = evaluate(HEAD, [item(1, "```review-record\nbuilder: Jim\nverdict: approve\n```")])
        self.assertFalse(ok)
        self.assertIn("missing or empty", message)

    def test_latest_valid_record_wins_in_either_direction(self):
        self.assertTrue(evaluate(HEAD, [item(1, block(sha=OLD)), item(2, block())])[0])
        self.assertFalse(evaluate(HEAD, [item(1, block()), item(2, block(verdict="request-changes"))])[0])
        self.assertFalse(evaluate(HEAD, [item(1, block()), item(2, block(sha=OLD))])[0])

    def test_input_order_does_not_matter(self):
        self.assertTrue(evaluate(HEAD, [item(2, block()), item(1, block(sha=OLD))])[0])

    def test_unreadable_later_block_fails_but_earlier_one_is_ignored(self):
        bad = "```review-record\nnonsense\n```"
        ok, message = evaluate(HEAD, [item(1, block()), item(2, bad)])
        self.assertFalse(ok)
        self.assertIn("later review-record cannot be read", message)
        ok, message = evaluate(HEAD, [item(1, bad), item(2, block())])
        self.assertTrue(ok, message)
        self.assertIn("ignored earlier unreadable", message)

    def test_request_changes_sharing_a_line_with_commands_is_read(self):
        later = block(verdict="request-changes").replace(
            "python3 tools/check_task.py 4\n", "python3 tools/check_task.py 4  verdict: request-changes\n"
        ).replace("verdict: request-changes\ncommands", "commands")
        self.assertIn("verdict: request-changes\n", later)
        ok, message = evaluate(HEAD, [item(1, block()), item(2, later)])
        self.assertFalse(ok)
        self.assertIn("request-changes", message)

    def test_unknown_family_other_cannot_pass(self):
        self.assertFalse(evaluate(HEAD, [item(1, block("other", "claude"))])[0])
        self.assertFalse(evaluate(HEAD, [item(1, block("other", "other"))])[0])

    def test_uppercase_values_are_accepted(self):
        text = block("Gemini", "CLAUDE", sha=HEAD.upper()).replace("approve", "APPROVE")
        self.assertTrue(evaluate(HEAD, [item(1, text)])[0])

    def test_record_in_pr_body_counts(self):
        self.assertTrue(evaluate(HEAD, [(("", 0, 0), "PR body", block())])[0])


class ParseTests(unittest.TestCase):
    def test_one_key_per_line_and_commands_continuation(self):
        text = (
            "builder: Jim\nbuilder_family: gemini\nreviewer: Codex\nreviewer_family: gpt\n"
            f"reviewed_sha: {HEAD}\nverdict: approve\ncommands: python3 -m unittest\n  python3 tools/check_task.py 4\n"
        )
        record = parse_record(text)
        self.assertEqual(record["reviewer_family"], "gpt")
        self.assertEqual(record["commands"], "python3 -m unittest python3 tools/check_task.py 4")

    def test_seat_names_may_contain_spaces(self):
        text = block().split("```review-record\n")[1].split("```")[0].replace("Roux", "Claude Duet / Roux")
        record = parse_record(text)
        self.assertEqual(record["reviewer"], "Claude Duet / Roux")
        self.assertEqual(record["reviewer_family"], "claude")

    def test_rejections(self):
        base = block().split("```review-record\n")[1].split("```")[0]
        for label, text in [
            ("bad family", base.replace("claude", "llama")),
            ("bad verdict", base.replace("approve", "lgtm")),
            ("short sha", base.replace(HEAD, "abc123")),
            ("duplicate key", base + "verdict: approve\n"),
            ("unknown line", base + "notes: ok\n"),
            ("text before a key", base.replace("verdict:", "example  verdict:")),
            ("uppercase key", base.replace("verdict:", "Verdict:")),
            ("empty commands", base.replace("commands: ", "commands:")
                .replace("python3 -m unittest discover -s tests; python3 tools/check_task.py 4", "")),
        ]:
            with self.subTest(label), self.assertRaises(RecordError):
                parse_record(text)


class ReadSourceTests(unittest.TestCase):
    def unreadable_after_approval(self, text):
        """A genuine approval followed by this later source must not pass."""
        ok, message = evaluate(HEAD, [item(1, block()), item(2, text)])
        self.assertFalse(ok, text)
        return message

    def test_plain_record_is_read_and_prose_is_ignored(self):
        self.assertEqual(len(read_source(block())[0]), 1)
        self.assertEqual(read_source("Please see the review-record docs."), ([], None))
        self.assertEqual(read_source(None), ([], None))
        self.assertTrue(evaluate(HEAD, [item(1, block()), item(2, "Thanks, see the review-record docs.")])[0])

    def test_quoted_indented_nested_and_listed_records_fail_closed(self):
        indented = "\n".join("  " + line for line in block().split("\n"))
        cases = [
            "> ```review-record\n> builder: x\n> ```\n",
            "````md\n" + block() + "````\n",
            "```text\n```review-record\n```\n",
            indented,
            "- Item\n\n" + indented,
            "~~~~ example `literal`\n" + block() + "~~~~\n",
        ]
        for text in cases:
            self.unreadable_after_approval(text)
            self.assertFalse(evaluate(HEAD, [item(1, text)])[0], text)

    def test_unclosed_other_fence_cannot_swallow_a_withdrawal(self):
        withdrawal = block(verdict="request-changes")
        self.unreadable_after_approval("- Example\n\n  ```text\n  sample\n\n" + withdrawal)
        self.unreadable_after_approval("```text\nsample\n" + withdrawal)

    def test_raw_html_fails_closed(self):
        cases = [
            "<!--\n" + block() + "-->\n",
            "The HTML opener is `<!--`.\n\n" + block(),
            "<pre>\n" + block() + "</pre>\n",
            "<div>Example only\n" + block() + "</div>",
            "<details><code>\n" + block() + "</code></details>",
            "~~~review-record<!-- note -->\n" + block().split("```review-record\n")[1].split("```")[0] + "~~~\n",
        ]
        for text in cases:
            self.assertIn("raw HTML", self.unreadable_after_approval(text))
            self.assertFalse(evaluate(HEAD, [item(1, text)])[0], text)
        self.assertTrue(evaluate(HEAD, [item(1, block()), item(2, "<!-- bot marker -->\nthanks")])[0])

    def test_two_records_in_one_source_fail_closed(self):
        self.unreadable_after_approval(block() + "\n" + block(verdict="request-changes"))

    def test_unclosed_record_fence_is_reported_not_dropped(self):
        unclosed = block(verdict="request-changes").rsplit("```", 1)[0]
        self.assertIn("exactly one fence", self.unreadable_after_approval(unclosed))
        self.assertTrue(evaluate(HEAD, [item(1, unclosed), item(2, block())])[0])

    def test_bare_carriage_returns_are_line_endings(self):
        withdrawal = block(verdict="request-changes")
        self.unreadable_after_approval("Withdrawing my approval.\r\r" + withdrawal)
        approval = block().split("Review done.\n\n")[1]
        wrapped = "Example only\r````text\n" + approval + "End example\r````\n"
        self.assertFalse(evaluate(HEAD, [item(1, wrapped)])[0])
        self.assertEqual(len(read_source(block().replace("\n", "\r"))[0]), 1)

    def test_invisible_characters_fail_closed(self):
        withdrawal = block(verdict="request-changes")
        approval = block().split("Review done.\n\n")[1]
        for char in ("\ufeff", "\u200b", "\u2028", "\x00", "\x0b"):
            message = self.unreadable_after_approval(char + withdrawal)
            self.assertIn("invisible or control", message, repr(char))
            wrapped = char + "````text\nExample only\n" + approval
            self.assertFalse(evaluate(HEAD, [item(1, wrapped)])[0], repr(char))

    def test_extra_quoted_or_indented_copy_beside_a_valid_record_fails_closed(self):
        approval = block().split("Review done.\n\n")[1]
        extra = block(verdict="request-changes").split("Review done.\n\n")[1]
        for prefix in ("> ", "\t", "  ", "- "):
            copy = "".join(prefix + line + "\n" for line in extra.split("\n") if line)
            text = approval + "\n" + copy
            self.assertFalse(evaluate(HEAD, [item(1, text)])[0], repr(prefix))
            self.assertIn("exactly one fence", evaluate(HEAD, [item(1, text)])[1])

    def test_pr_body_record_with_unknown_edit_time_fails_closed_on_disagreement(self):
        body = (("", 0, 0), "PR body", block(verdict="request-changes"))
        review = (("2026-12-10T12:02:00Z", 2, 5), "review 5", block())
        ok, message = evaluate(HEAD, [body, review])
        self.assertFalse(ok)
        self.assertIn("edit time is unknown", message)
        agree = (("", 0, 0), "PR body", block())
        self.assertTrue(evaluate(HEAD, [agree, review])[0])
        self.assertTrue(evaluate(HEAD, [body])[0] is False)
        self.assertTrue(evaluate(HEAD, [(("", 0, 0), "PR body", block())])[0])

    def test_tab_separated_keys_do_not_supply_a_missing_verdict(self):
        text = block().replace("verdict: approve\n", "").replace(
            "python3 tools/check_task.py 4", "echo\t\tverdict: approve")
        self.assertNotIn("verdict: approve\ncommands", text)
        self.assertFalse(evaluate(HEAD, [item(1, text)])[0])

    def test_extra_fence_nested_in_quote_or_list_fails_closed(self):
        approval = block().split("Review done.\n\n")[1]
        quoted = "> ```text\n> unrelated\n> ````\n\n" + approval
        listed = "-   item\n\n    ```text\n    unrelated\n    ````\n\n" + approval
        for text in (quoted, listed):
            self.assertFalse(evaluate(HEAD, [item(1, text)])[0], text)
            self.unreadable_after_approval(text)
        self.assertTrue(evaluate(HEAD, [item(1, approval)])[0])

    def test_fence_in_nested_list_blockquote_list_fails_closed(self):
        approval = block().split("Review done.\n\n")[1]
        nested = "- > - ```text\n  >   unrelated\n\n" + approval
        self.assertFalse(evaluate(HEAD, [item(1, nested)])[0])
        self.unreadable_after_approval(nested)

    def test_empty_commands_followed_by_second_verdict_is_a_duplicate(self):
        text = block().replace("commands: python3 -m unittest discover -s tests; python3 tools/check_task.py 4",
                               "commands:  verdict: request-changes")
        self.assertIn("commands:  verdict: request-changes", text)
        ok, message = evaluate(HEAD, [item(1, text)])
        self.assertFalse(ok)
        self.assertIn("duplicate key", message)

    def test_crlf_and_tilde_fences(self):
        self.assertEqual(len(read_source(block().replace("\n", "\r\n"))[0]), 1)
        self.assertEqual(len(read_source(block().replace("```", "~~~"))[0]), 1)


class TieTests(unittest.TestCase):
    def test_same_timestamp_with_different_outcomes_fails_closed(self):
        stamp = "2026-12-10T12:00:00Z"
        review = ((stamp, 2, 5), "review 5", block())
        comment = ((stamp, 1, 9), "comment 9", block(verdict="request-changes"))
        ok, message = evaluate(HEAD, [review, comment])
        self.assertFalse(ok)
        self.assertIn("same timestamp", message)
        agree = ((stamp, 1, 9), "comment 9", block())
        self.assertTrue(evaluate(HEAD, [review, agree])[0])

    def test_same_timestamp_unreadable_record_fails_closed(self):
        stamp = "2026-12-10T12:00:00Z"
        review = ((stamp, 2, 5), "review 5", block())
        comment = ((stamp, 1, 9), "comment 9", "```review-record\nnonsense\n```")
        self.assertFalse(evaluate(HEAD, [review, comment])[0])


class CollectTests(unittest.TestCase):
    def collect(self, pr, comments, reviews):
        with mock.patch.object(check_review, "api_get", side_effect=[pr, comments, reviews]):
            return check_review.collect("o/r", 1, "t")

    def test_order_edits_pending_and_dismissed(self):
        pr = {"head": {"sha": HEAD}, "body": block(), "created_at": "2026-12-10T12:00:00Z"}
        comments = [{"id": 1, "created_at": "2026-12-10T12:01:00Z", "updated_at": "2026-12-10T12:05:00Z",
                     "body": block(verdict="request-changes")}]
        reviews = [
            {"id": 2, "state": "COMMENTED", "submitted_at": "2026-12-10T12:02:00Z", "body": block()},
            {"id": 3, "state": "PENDING", "submitted_at": None, "body": block(verdict="request-changes")},
            {"id": 4, "state": "DISMISSED", "submitted_at": "2026-12-10T12:09:00Z", "body": block(verdict="request-changes")},
        ]
        head, items = self.collect(pr, comments, reviews)
        self.assertEqual(head, HEAD)
        self.assertEqual(sorted(i[1] for i in items), ["PR body", "comment 1", "review 2"])
        ok, message = evaluate(head, items)  # the comment was edited to request-changes after the approval
        self.assertFalse(ok, message)
        reviews[0]["submitted_at"] = "2026-12-10T12:06:00Z"  # a later approval review supersedes it
        self.assertTrue(evaluate(*self.collect(pr, comments, reviews))[0])

    def test_null_bodies_are_tolerated(self):
        pr = {"head": {"sha": HEAD}, "body": None, "created_at": "2026-12-10T12:00:00Z"}
        head, items = self.collect(pr, [{"id": 1, "created_at": "t", "body": None}], [])
        self.assertFalse(evaluate(head, items)[0])

    def test_api_get_follows_pagination(self):
        class Response(io.BytesIO):
            def __init__(self, data, link=""):
                super().__init__(json.dumps(data).encode())
                self.headers = {"Link": link}

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

        pages = [Response([1], '<https://api.example/p2>; rel="next"'), Response([2])]
        with mock.patch.object(check_review.urllib.request, "urlopen", side_effect=pages) as opened:
            self.assertEqual(check_review.api_get("https://api.example/p1", "t"), [1, 2])
        self.assertEqual(opened.call_count, 2)


class EventTests(unittest.TestCase):
    def test_pr_number(self):
        self.assertEqual(check_review.pr_number("pull_request", {"pull_request": {"number": 7}}), 7)
        self.assertEqual(check_review.pr_number("pull_request_review", {"pull_request": {"number": 8}}), 8)
        self.assertEqual(check_review.pr_number("issue_comment", {"issue": {"number": 9, "pull_request": {}}}), 9)
        self.assertIsNone(check_review.pr_number("issue_comment", {"issue": {"number": 9}}))
        self.assertEqual(check_review.pr_number("push", {}, "12"), 12)

    def run_main(self, event_name, event, tmp_path, items=None):
        path = os.path.join(tmp_path, "event.json")
        with open(path, "w") as handle:
            json.dump(event, handle)
        env = {"GITHUB_TOKEN": "t", "GITHUB_REPOSITORY": "o/r", "GITHUB_EVENT_NAME": event_name, "GITHUB_EVENT_PATH": path}
        out = io.StringIO()
        with mock.patch.dict(os.environ, env), mock.patch.object(
            check_review, "collect", return_value=(HEAD, items or [])
        ), redirect_stdout(out):
            return check_review.main([]), out.getvalue()

    def test_exit_codes(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            pr = {"pull_request": {"number": 1}}
            self.assertEqual(self.run_main("pull_request", pr, tmp, [item(1, block())])[0], 0)
            self.assertEqual(self.run_main("pull_request", pr, tmp, [])[0], 1)
            self.assertEqual(self.run_main("pull_request_review", pr, tmp, [item(1, block(sha=OLD))])[0], 1)
            code, out = self.run_main("issue_comment", {"issue": {"number": 1, "pull_request": {}}}, tmp, [])
            self.assertEqual(code, 0)
            self.assertIn("FAIL", out)
            self.assertEqual(self.run_main("issue_comment", {"issue": {"number": 1}}, tmp)[0], 0)

    def test_event_head_mismatch_fails(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            event = {"pull_request": {"number": 1, "head": {"sha": OLD}}}
            code, out = self.run_main("pull_request", event, tmp, [item(1, block())])
            self.assertEqual(code, 1)
            self.assertIn("triggered for head", out)
            event["pull_request"]["head"]["sha"] = HEAD
            self.assertEqual(self.run_main("pull_request", event, tmp, [item(1, block())])[0], 0)

    def test_missing_credentials_exit_2(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            with mock.patch("sys.stderr", io.StringIO()):
                self.assertEqual(check_review.main([]), 2)


if __name__ == "__main__":
    unittest.main()
