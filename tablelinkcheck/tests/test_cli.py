import contextlib
import io
import json
import unittest
from tablelinkcheck.cli import main

class CLITests(unittest.TestCase):
    def test_demo(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = main(["examples/contract.json"])
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(out.getvalue())["issue_count"], 4)

    def test_missing_contract(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(["missing.json"]), 2)
