"""The command line: what it prints, and the exit code a script reads."""

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

from contactsearch import cli


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = cli.main(list(argv))
    return code, out.getvalue(), err.getvalue()


class CliTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = self.folder.name
        self.csv = os.path.join(self.root, "contacts.csv")
        with open(self.csv, "w", encoding="utf-8") as handle:
            handle.write("name,phone,email\n"
                         "Hamza Ahmed,0100,hamza@example.test\n"
                         "Mona Fahmy,0101,mona@example.test\n"
                         "أحمد زكي,0102,ahmed@example.test\n")
        self.index = os.path.join(self.root, "contacts.index.json")

    def tearDown(self):
        self.folder.cleanup()

    def build(self):
        return run("build", "--in", self.csv, "--index", self.index)

    def test_build_writes_an_index_and_says_how_many_names(self):
        code, out, _ = self.build()
        self.assertEqual(code, 0)
        self.assertTrue(os.path.exists(self.index))
        self.assertIn("3 names", out)

    def test_build_json_carries_the_count_and_the_source(self):
        code, out, _ = run("build", "--in", self.csv, "--index", self.index, "--json")
        payload = json.loads(out)
        self.assertEqual(code, 0)
        self.assertEqual(payload["count"], 3)
        self.assertEqual(payload["source"]["path"], os.path.abspath(self.csv))

    def test_find_prints_the_person_and_what_the_search_cost(self):
        self.build()
        code, out, _ = run("find", "--index", self.index, "--q", "mona")
        self.assertEqual(code, 0)
        self.assertIn("Mona Fahmy", out)
        self.assertIn("comparisons", out)

    def test_find_json_gives_the_position_in_the_list(self):
        self.build()
        code, out, _ = run("find", "--index", self.index, "--q", "hamza", "--json")
        payload = json.loads(out)
        self.assertEqual(code, 0)
        self.assertEqual(payload["matches"][0]["name"], "Hamza Ahmed")
        self.assertGreaterEqual(payload["matches"][0]["position"], 1)
        self.assertIsInstance(payload["comparisons"], int)
        self.assertEqual(payload["linear"], 3)

    def test_find_that_matches_nothing_exits_one(self):
        self.build()
        code, out, _ = run("find", "--index", self.index, "--q", "qqq")
        self.assertEqual(code, 1)
        self.assertIn("Nobody by that name", out)

    def test_a_prefix_search_can_be_asked_for(self):
        self.build()
        code, out, _ = run("find", "--index", self.index, "--q", "احمد", "--mode", "prefix")
        self.assertEqual(code, 0)
        self.assertIn("أحمد زكي", out)

    def test_a_bigger_list_costs_far_fewer_comparisons_than_reading_it(self):
        rows = ["name"] + [f"Person{index:03d} Family{index % 7}" for index in range(300)]
        with open(self.csv, "w", encoding="utf-8") as handle:
            handle.write("\n".join(rows) + "\n")
        self.build()
        code, out, _ = run("find", "--index", self.index, "--q", "person2", "--mode", "prefix", "--json")
        payload = json.loads(out)
        self.assertEqual(code, 0)
        self.assertLess(payload["comparisons"], 40)
        self.assertEqual(payload["linear"], 300)

    def test_near_prints_the_neighbours(self):
        self.build()
        code, out, _ = run("near", "--index", self.index, "--q", "Hamza Ahmet")
        self.assertEqual(code, 0)
        self.assertIn("Hamza Ahmed", out)

    def test_a_stale_index_is_refused_rather_than_answered(self):
        self.build()
        with open(self.csv, "a", encoding="utf-8") as handle:
            handle.write("Youssef Nabil,0103,youssef@example.test\n")
        code, out, err = run("find", "--index", self.index, "--q", "mona", "--source", self.csv)
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("out of date", err)

    def test_a_missing_index_exits_two_with_one_sentence(self):
        code, _, err = run("find", "--index", os.path.join(self.root, "nope.json"), "--q", "mona")
        self.assertEqual(code, 2)
        self.assertIn("cannot read", err)

    def test_show_reports_what_was_skipped(self):
        with open(self.csv, "a", encoding="utf-8") as handle:
            handle.write(",0104,nobody@example.test\n")
        self.build()
        code, out, _ = run("show", "--index", self.index)
        self.assertEqual(code, 0)
        self.assertIn("Rows skipped: 1", out)
        self.assertIn("line 5", out)

    def test_arabic_output_is_a_real_language(self):
        self.build()
        code, out, _ = run("find", "--index", self.index, "--q", "mona", "--lang", "ar")
        self.assertEqual(code, 0)
        self.assertIn("مقارنات", out)

    def test_help_names_every_command_and_the_exit_codes(self):
        code, out, _ = run("--help")
        self.assertEqual(code, 0)
        for word in ("build", "find", "near", "show", "exit"):
            self.assertIn(word, out)

    def test_an_unknown_command_exits_two(self):
        code, _, err = run("delete-everything")
        self.assertEqual(code, 2)
        self.assertIn("unknown command", err)


if __name__ == "__main__":
    unittest.main()
