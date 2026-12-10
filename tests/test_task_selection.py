from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools.check_task import selected


class TaskSelectionTests(unittest.TestCase):
    def test_linked_tickets_are_checked_even_if_files_are_missing(self):
        with TemporaryDirectory() as directory:
            self.assertEqual(selected("This PR closes #6, fixes #3.\nSee #2", Path(directory)), [3, 6])

    def test_existing_components_get_regression_checks(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            self.assertEqual(selected(None, root), [])
            (root / "window_peak.py").touch()
            self.assertEqual(selected("Closes #10", root), [4])
