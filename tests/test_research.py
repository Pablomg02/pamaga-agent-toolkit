"""Tests for skills/run-research/scripts/research.py."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import os
import re
import sys
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "skills" / "run-research" / "scripts" / "research.py"

# Keep __pycache__ out of the skill folders, which get installed as symlinks.
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("research", SCRIPT)
research = importlib.util.module_from_spec(spec)
spec.loader.exec_module(research)


class ResearchTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(tmp.name)
        self.base = Path("research/x")

    def run_(self, *args, code=0):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            got = research.main(list(args))
        self.assertEqual(got, code, out.getvalue())
        return out.getvalue()

    def fill(self, file):
        file.write_text(re.sub(r"\[\[.*?\]\]", "ok", file.read_text(), flags=re.S))

    def start(self, rounds="10"):
        self.run_("new", "x")
        self.fill(self.base / "brief.md")
        (self.base / "sota.md").write_text("# S\n\n- a\n")
        self.run_("approve", "x", "--said", "adelante", "--rounds", rounds, "--days", "20", "--hours", "50")

    def round(self, name, kind="map", outcome="answered", level="none", learned="yes", hours="1", code=0, extra=()):
        self.run_("open", "x", name, "--type", kind, *extra)
        self.fill(next((self.base / "rounds").glob(f"*-{name}.md")))
        return self.run_("close", "x", "--outcome", outcome, "--level", level,
                         "--learned", learned, "--hours", hours, code=code)

    def test_needs_filled_and_approved_brief(self):
        self.run_("new", "x")
        self.run_("open", "x", "a", "--type", "map", code=3)
        self.run_("approve", "x", "--said", "ok", "--rounds", "1", "--days", "1", "--hours", "1", code=2)

    def test_first_round_is_map_and_reserve_is_required(self):
        self.start()
        self.run_("open", "x", "a", "--type", "test", code=2)
        self.round("a")
        self.assertIn("reserve", self.run_("open", "x", "b", "--type", "test", code=2))
        self.fill(self.base / "reserve.md")
        self.run_("open", "x", "b", "--type", "test")

    def test_three_rounds_stop_until_review(self):
        self.start()
        self.round("a")
        self.round("b")
        self.assertIn("without a review", self.round("c", code=3))
        self.run_("open", "x", "d", "--type", "map", code=3)
        self.run_("review", "x", "--said", "sigue", "--decision", "continue")
        self.run_("open", "x", "d", "--type", "map")

    def test_brief_change_stops(self):
        self.start()
        with open(self.base / "brief.md", "a") as f:
            f.write("more scope")
        self.assertIn("changed", self.run_("status", "x", code=3))

    def test_budgets(self):
        self.start(rounds="1")
        self.assertIn("rounds spent", self.round("a", code=3))
        self.run_("review", "x", "--said", "sigue", "--decision", "continue")
        self.run_("status", "x", code=3)

    def test_hours_and_days(self):
        self.start()
        self.assertIn("compute hours spent", self.round("a", hours="50", code=3))
        real = research.now
        with mock.patch.object(research, "now", lambda: real() + timedelta(days=21)):
            self.assertIn("20 days spent", self.run_("status", "x", code=3))

    def test_two_rounds_without_learning(self):
        self.start()
        self.round("a", learned="no")
        self.assertIn("taught nothing", self.round("b", learned="no", code=3))

    def test_reject_twice_only_if_consecutive(self):
        self.start()
        self.round("a")
        self.run_("reject", "x")
        self.round("b")
        self.run_("reject", "x")
        self.run_("reject", "x", code=3)

    def test_solved_waits_for_user(self):
        self.start()
        self.round("a", outcome="solved")
        self.run_("open", "x", "b", "--type", "map", code=3)
        self.run_("open", "x", "b", "--type", "map", "--independent", "other part")

    def test_contradicted_and_ask(self):
        self.start()
        self.assertIn("contradicts", self.round("a", outcome="contradicted", code=3))
        self.run_("review", "x", "--said", "sigue", "--decision", "continue")
        self.run_("ask", "x", "--reason", "publish", code=3)

    def test_levels(self):
        self.start()
        self.round("a")
        self.fill(self.base / "reserve.md")
        self.run_("open", "x", "b", "--type", "confirm", code=2)
        self.round("b", kind="test", level="verified")
        self.run_("review", "x", "--said", "ok", "--decision", "continue", "--accept", "01", code=2)
        self.run_("review", "x", "--said", "ok", "--decision", "continue", "--accept", "02")
        self.assertIn("accepted", self.run_("status", "x"))
        self.round("c", kind="confirm", level="confirmed")

    def test_close_needs_the_page(self):
        self.start()
        self.run_("open", "x", "a", "--type", "map")
        self.run_("close", "x", "--outcome", "answered", "--level", "none", "--learned", "yes", "--hours", "0", code=2)

    def test_later_verification(self):
        self.start()
        self.round("a")
        self.fill(self.base / "reserve.md")
        self.round("b", kind="test", level="provisional")
        self.run_("verify", "x", "01", "--result", "verified", code=2)
        self.assertIn("answered, verified", self.run_("verify", "x", "02", "--result", "verified"))
        self.run_("verify", "x", "02", "--result", "verified", code=2)

    def test_later_contradiction_stops(self):
        self.start()
        self.round("a")
        self.fill(self.base / "reserve.md")
        self.round("b", kind="test", level="provisional")
        self.assertIn("contradicts", self.run_("verify", "x", "02", "--result", "contradicted", code=3))

    def test_map_needs_state_of_the_art(self):
        self.start()
        (self.base / "sota.md").write_text("# S\n")
        self.round("a", code=2)

    def test_adjust_needs_new_approval_and_finish_ends(self):
        self.start()
        self.round("a")
        self.run_("review", "x", "--said", "cambia", "--decision", "adjust")
        self.run_("status", "x", code=3)
        self.run_("approve", "x", "--said", "ok", "--rounds", "9", "--days", "9", "--hours", "9")
        self.run_("status", "x")
        self.run_("review", "x", "--said", "fin", "--decision", "finish")
        self.assertIn("finished", self.run_("open", "x", "z", "--type", "map", code=3))


if __name__ == "__main__":
    unittest.main()
