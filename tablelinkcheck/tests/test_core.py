import json
import tempfile
import unittest
from pathlib import Path
from tablelinkcheck import validate, ContractError


class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.p = Path(self.tmp.name)
        self.spec = json.loads(Path("examples/contract.json").read_text())
        self.write()
    def write(self, people="id,age,group\n01,50,A\n", visits="visit_id,participant_id,visit_date\n1,01,2026-01-01\n"):
        (self.p / "contract.json").write_text(json.dumps(self.spec))
        (self.p / "participants.csv").write_text(people)
        (self.p / "visits.csv").write_text(visits)
    def count(self, code):
        return sum(x["code"] == code for x in validate(self.p / "contract.json")["issues"])
    def test_valid(self):
        self.assertTrue(validate(self.p / "contract.json")["valid"])
    def test_duplicate(self):
        self.write(people="id,age,group\n01,50,A\n01,55,B\n")
        self.assertEqual(self.count("duplicate_primary_key"), 1)
    def test_orphan(self):
        self.write(visits="visit_id,participant_id,visit_date\n1,1,2026-01-01\n")
        self.assertEqual(self.count("orphan_foreign_key"), 1)
    def test_type(self):
        self.write(people="id,age,group\n01,abc,A\n")
        self.assertEqual(self.count("type"), 1)
    def test_range(self):
        self.write(people="id,age,group\n01,150,A\n")
        self.assertEqual(self.count("range"), 1)
    def test_choice(self):
        self.write(people="id,age,group\n01,50,C\n")
        self.assertEqual(self.count("choice"), 1)
    def test_required(self):
        self.write(people="id,age,group\n01,,A\n")
        self.assertEqual(self.count("required"), 1)
    def test_date(self):
        self.write(visits="visit_id,participant_id,visit_date\n1,01,2026-02-30\n")
        self.assertEqual(self.count("type"), 1)
    def test_header(self):
        self.write(people="id,age,age\n01,50,50\n")
        self.assertEqual(self.count("invalid_header"), 1)
        self.assertEqual(self.count("foreign_key_check_incomplete"), 1)
    def test_width(self):
        self.write(people="id,age,group\n01,50\n")
        self.assertEqual(self.count("row_width"), 1)
    def test_missing_file(self):
        (self.p / "participants.csv").unlink()
        self.assertEqual(self.count("unreadable_csv"), 1)
    def test_no_cell_values(self):
        self.write(visits="visit_id,participant_id,visit_date\n1,PRIVATE-VALUE,2026-01-01\n")
        self.assertNotIn("PRIVATE-VALUE", json.dumps(validate(self.p / "contract.json")))
    def test_path_escape(self):
        self.spec["tables"]["participants"]["file"] = "../outside.csv"
        self.write()
        with self.assertRaises(ContractError):
            validate(self.p / "contract.json")
    def test_bad_contract(self):
        self.spec["tables"]["participants"]["columns"]["age"]["min"] = 150
        self.write()
        with self.assertRaises(ContractError):
            validate(self.p / "contract.json")
    def test_composite_key(self):
        t = self.spec["tables"]["participants"]
        t["primary_key"] = ["id", "group"]
        self.spec["foreign_keys"][0]["columns"] = ["participant_id", "visit_id"]
        self.spec["foreign_keys"][0]["target_columns"] = ["id", "group"]
        self.write(visits="visit_id,participant_id,visit_date\nA,01,2026-01-01\n")
        self.assertTrue(validate(self.p / "contract.json")["valid"])
    def test_nan(self):
        self.spec["tables"]["participants"]["columns"]["age"]["type"] = "number"
        self.write(people="id,age,group\n01,NaN,A\n")
        self.assertEqual(self.count("type"), 1)


if __name__ == "__main__":
    unittest.main()
