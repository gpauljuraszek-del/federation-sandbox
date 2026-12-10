"""Public scaffold checks. Implementation tasks add behavioral tests of their own."""

from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class PilotContractTests(unittest.TestCase):
    def test_seats_share_one_instruction_source(self):
        for name in ("CLAUDE.md", "GEMINI.md", ".github/copilot-instructions.md"):
            with self.subTest(name=name):
                self.assertEqual((ROOT / name).read_text().strip(), "Follow AGENTS.md.")
        self.assertTrue((ROOT / "AGENTS.md").read_text().strip())

    def test_task_template_contains_the_contract(self):
        template = (ROOT / ".github/ISSUE_TEMPLATE/task.md").read_text()
        for field in ("Program", "Question", "Input", "Deliverable", "Acceptance test",
                      "Builder", "Reviewer family", "Budget", "Stop condition", "Reopen trigger"):
            with self.subTest(field=field):
                self.assertIn(f"**{field}**", template)
