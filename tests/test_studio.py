"""Offline tests for studio.py. IDs refer to dev/specs/002-slide-studio."""

import contextlib
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import studio
from tests import fixtures


class TempDirTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        quiet = contextlib.redirect_stdout(io.StringIO())
        quiet.__enter__()
        self.addCleanup(quiet.__exit__, None, None, None)


class QuizTests(TempDirTest):
    def test_good_quizzes_pass(self):
        """ST-02"""
        self.assertEqual(studio.check_quiz(fixtures.quiz(), fixtures.content()), [])
        sample = json.loads(studio.v1.SAMPLE.read_text(encoding="utf-8"))
        quiz = json.loads(studio.SAMPLE_QUIZ.read_text(encoding="utf-8"))
        self.assertEqual(studio.check_quiz(quiz, sample), [])

    def test_each_defect_is_reported(self):
        """ST-02"""
        cases = [
            ("does not exist", {"claim_id": "C99"}),
            ("not verified", {"claim_id": "C3"}),
            ("not in the source list", {"source_id": "S9"}),
            ("exactly 4 different options", {"options": ["The same plant"] * 4}),
            ("not one of the options", {"answer": "Something else"}),
            ("used by another question", {"claim_id": "C2"}),
        ]
        for expected, change in cases:
            with self.subTest(expected):
                quiz = fixtures.quiz()
                quiz[0].update(change)
                self.assertIn(expected, "\n".join(studio.check_quiz(quiz, fixtures.content())))

    def test_make_quiz_replaces_a_bad_question(self):
        """ST-02"""
        bad, good = fixtures.quiz()
        bad["options"] = ["Only one"]
        fixed = fixtures.quiz()[0]
        with mock.patch.object(studio.v1, "ask", side_effect=[
                ({"quiz": [bad, good]}, []), ({"quiz": [fixed]}, [])]) as ask:
            quiz = studio.make_quiz(None, "test-model", fixtures.content())
        self.assertEqual([q["id"] for q in quiz], ["Q1", "Q2"])
        self.assertEqual({q["claim_id"] for q in quiz}, {"C1", "C2"})
        retry_prompt = ask.call_args_list[1].args[2]
        self.assertIn("C1 [S1]", retry_prompt)
        self.assertNotIn("C2 [S2]", retry_prompt)

    def test_no_verified_claims_means_no_quiz_or_call(self):
        content = fixtures.content()
        for section in ("intro", "key_points"):
            for c in content[section]["citations"]:
                c["status"] = "unverified"
        with mock.patch.object(studio.v1, "ask") as ask:
            self.assertEqual(studio.make_quiz(None, "test-model", content), [])
        ask.assert_not_called()

    def test_doubtful_answer_is_tagged(self):
        """ST-08"""
        issues = [{"slide": 0, "kind": "quiz_ambiguous", "severity": "app", "message": "Q2: unsure"}]
        flagged = studio.flagged_quiz(fixtures.quiz(), issues)
        self.assertEqual(flagged, {"Q2"})
        path = self.tmp / "quiz.md"
        sources = {s["id"]: s for s in fixtures.content()["sources"]}
        studio.write_quiz_md(fixtures.quiz(), sources, path, flagged)
        text = path.read_text(encoding="utf-8")
        self.assertIn("2. [CHECK] **It is oxidized more**", text)
        self.assertEqual(text.count("[CHECK]"), 1)


class BriefAndFeedbackTests(TempDirTest):
    def test_brief_has_only_usable_claims(self):
        """ST-03"""
        path = self.tmp / "brief.md"
        studio.write_brief(fixtures.content(), fixtures.quiz(), path)
        text = path.read_text(encoding="utf-8")
        self.assertIn("Most tea is grown at altitude. [S2]", text)
        self.assertNotIn("Tuesday", text)

    def test_feedback_leaves_out_app_issues(self):
        """ST-08"""
        path = self.tmp / "feedback.md"
        studio.write_feedback([
            {"slide": 3, "kind": "overflow", "severity": "medium", "message": "Too long"},
            {"slide": 0, "kind": "quiz_ambiguous", "severity": "app", "message": "Q1: unsure"},
        ], path)
        text = path.read_text(encoding="utf-8")
        self.assertIn("## Slide 3\n- [medium] Too long", text)
        self.assertNotIn("unsure", text)


class ReviewTests(TempDirTest):
    """Each single defect is covered by evals/run.py."""

    def test_missing_and_broken_files(self):
        """ST-04"""
        path = self.tmp / "deck.pptx"
        review = lambda: [i["kind"] for i in studio.review(path, fixtures.content(),
                                                           fixtures.quiz())]
        self.assertEqual(review(), ["no_deck"])
        path.write_text("not a deck")
        self.assertEqual(review(), ["broken_deck"])

    def test_content_check_severities(self):
        """ST-05, ST-08"""
        reply = {"statements": [
            {"slide": 3, "text": "Fine", "verdict": "supported"},
            {"slide": 4, "text": "Made up", "verdict": "unsupported"},
            {"slide": 5, "text": "Reversed", "verdict": "contradicts"}],
            "quiz": [{"id": "Q1", "answer_ok": False, "ambiguous": False},
                     {"id": "Q2", "answer_ok": True, "ambiguous": True}],
            "uncovered": ["C3", "C99"]}
        deck = fixtures.save_deck(fixtures.good_slides(), self.tmp / "deck.pptx")
        with mock.patch.object(studio.v1, "ask", return_value=(reply, [])):
            issues = studio.content_check(None, "test-model", deck, fixtures.content(),
                                          fixtures.quiz())
        self.assertEqual([(i["slide"], i["kind"], i["severity"]) for i in issues],
                         [(4, "unsupported", "high"), (5, "contradicts", "high"),
                          (0, "quiz_answer_wrong", "app"), (0, "quiz_ambiguous", "app"),
                          (0, "uncovered", "low")])


class GeneratorTests(TempDirTest):
    def test_missing_tool(self):
        with mock.patch.object(studio.shutil, "which", return_value=None):
            self.assertIn("not found", studio.run_cli("claude", self.tmp, False))

    def test_timeout_and_failure_are_reported(self):
        with mock.patch.object(studio.shutil, "which", return_value="claude"):
            with mock.patch.object(studio.subprocess, "run",
                                   side_effect=subprocess.TimeoutExpired("claude", 5)):
                self.assertIn("timed out after 5 s",
                              studio.run_cli("claude", self.tmp, False, timeout=5))
            failed = subprocess.CompletedProcess([], 3, stdout="", stderr="sign in first")
            with mock.patch.object(studio.subprocess, "run", return_value=failed):
                self.assertIn("code 3", studio.run_cli("claude", self.tmp, False))
        self.assertIn("sign in first", (self.tmp / "generator.log").read_text(encoding="utf-8"))


class FinalPickTests(TempDirTest):
    def final_round(self, high_counts, **kwargs):
        rounds = []
        for n, high in enumerate(high_counts, 1):
            folder = self.tmp / f"round-{n}"
            folder.mkdir()
            if high is not None:   # None = this round made no deck
                (folder / "deck.pptx").write_text(f"deck {n}")
            rounds.append({"n": n, "error": None, "issues": [
                {"slide": 0, "kind": "k", "severity": "high", "message": "m"}] * (high or 0)})
        studio.finalize(self.tmp, rounds, fixtures.content(), fixtures.quiz(), "mock", True,
                        **kwargs)
        return (self.tmp / "final" / "deck.pptx").read_text()

    def test_fewest_high_issues_wins(self):
        """ST-07"""
        self.assertEqual(self.final_round([3, 1, 2]), "deck 2")
        report = (self.tmp / "final" / "report.md").read_text(encoding="utf-8")
        for n in (1, 2, 3):
            self.assertIn(f"| {n} | issues |", report)

    def test_later_round_wins_a_tie(self):
        """ST-07"""
        self.assertEqual(self.final_round([1, 1]), "deck 2")

    def test_round_without_a_deck_is_skipped(self):
        """ST-07"""
        self.assertEqual(self.final_round([2, None]), "deck 1")

    def test_teacher_round_wins_even_if_worse(self):
        """ST-10"""
        self.assertEqual(self.final_round([0, 5], prefer_last=True), "deck 2")


class WorkflowTests(TempDirTest):
    """The whole command, with a scripted generator, no Gemini and no real template."""

    def setUp(self):
        super().setUp()
        self.out = self.tmp / "out"
        template = self.tmp / "template.pptx"
        template.write_text("stand-in")
        bad = fixtures.good_slides()
        bad[2]["text"] = bad[2]["text"].replace(" [S1]", "")
        self.decks = {"good": fixtures.good_slides(), "bad": bad}
        self.plan = []
        for target, name, value in (
                (studio.v1, "TEMPLATE", template),
                (studio.v1, "gemini_client", mock.Mock()),
                (studio.v1, "research", mock.Mock(side_effect=lambda *a: fixtures.content())),
                (studio, "make_quiz", mock.Mock(side_effect=lambda *a: fixtures.quiz())),
                (studio, "content_check", mock.Mock(return_value=[])),
                (studio, "run_cli", self.generate)):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def generate(self, name, folder, has_feedback, timeout):
        fixtures.save_deck(self.decks[self.plan.pop(0)], folder / "deck.pptx")

    def run_studio(self, *plan, args=()):
        self.plan = list(plan)
        argv = ["studio.py", "--topic", "Tea", "--generator", "claude", "--out", str(self.out)]
        with mock.patch("sys.argv", [*argv, *args]):
            studio.main()
        self.assertEqual(self.plan, [], "fewer rounds ran than expected")

    def state(self):
        return json.loads((self.out / "final" / "state.json").read_text(encoding="utf-8"))

    def test_stops_after_a_passing_round(self):
        """ST-01, ST-06"""
        self.run_studio("good")
        self.assertEqual(studio.round_numbers(self.out), [1])
        self.assertEqual({p.name for p in (self.out / "final").iterdir()},
                         {"deck.pptx", "quiz.md", "sources.md", "report.md", "state.json"})

    def test_failing_round_sends_feedback(self):
        """ST-06"""
        self.run_studio("bad", "good")
        feedback = (self.out / "round-2" / "feedback.md").read_text(encoding="utf-8")
        self.assertIn("## Slide 3", feedback)
        self.assertEqual((self.out / "round-2" / "previous.pptx").read_bytes(),
                         (self.out / "round-1" / "deck.pptx").read_bytes())
        self.assertEqual(self.state()["round"], 2)

    def test_stops_at_the_round_limit(self):
        """ST-06"""
        self.run_studio("bad", "bad")
        self.assertEqual(studio.round_numbers(self.out), [1, 2])

    def test_research_is_reused_until_fresh(self):
        """ST-09"""
        self.run_studio("good")
        self.run_studio("good")
        self.assertEqual(studio.v1.research.call_count, 1)
        self.assertEqual(studio.make_quiz.call_count, 1)
        self.run_studio("good", args=["--fresh"])
        self.assertEqual(studio.v1.research.call_count, 2)

    def test_teacher_feedback_adds_a_final_round(self):
        """ST-10"""
        self.run_studio("good")
        self.run_studio("bad", args=["--feedback", "Use fewer words"])
        feedback = (self.out / "round-2" / "feedback.md").read_text(encoding="utf-8")
        self.assertTrue(feedback.startswith("# Teacher feedback"))
        self.assertLess(feedback.index("Use fewer words"), feedback.index("from the reviewer"))
        self.assertEqual(self.state()["round"], 2)

    def test_feedback_needs_a_finished_build(self):
        """ST-10"""
        with self.assertRaises(SystemExit):
            self.run_studio(args=["--feedback", "Anything"])


if __name__ == "__main__":
    unittest.main()
