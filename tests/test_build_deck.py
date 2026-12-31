"""Offline tests for build_deck.py. IDs refer to dev/specs/001-verified-content-deck."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import httpx
from pptx import Presentation

import build_deck


def sample():
    return json.loads(build_deck.SAMPLE.read_text(encoding="utf-8"))


def citations(content):
    return [c for key in build_deck.DECK if key in content
            for c in content[key].get("citations", [])]


class UrlTests(unittest.TestCase):
    def test_status_codes(self):
        """VC-03"""
        for code, expected in [(200, "ok"), (403, "blocked"), (429, "blocked"), (500, "blocked"),
                               (404, "broken"), (410, "broken")]:
            with self.subTest(code=code), mock.patch.object(
                    build_deck, "http_get", return_value=SimpleNamespace(status_code=code)):
                self.assertEqual(build_deck.url_status("https://example.org"), expected)

    def test_connection_error_is_broken(self):
        """VC-03"""
        with mock.patch.object(build_deck, "http_get", side_effect=httpx.ConnectError("down")):
            self.assertEqual(build_deck.url_status("https://example.org"), "broken")

    def test_redirect_falls_back_to_original_url(self):
        """VC-02"""
        with mock.patch.object(build_deck, "http_get", side_effect=httpx.ConnectError("down")):
            self.assertEqual(build_deck.resolve_redirect("https://g/redirect"),
                             "https://g/redirect")


class ResearchTests(unittest.TestCase):
    PAGES = [{"title": "Paper", "url": "https://g/redirect"}]

    def research(self, content, results, url_status, first_calls=None):
        """Run research() with scripted Gemini replies; returns (content, the ask mock)."""
        replies = (first_calls or [("notes", self.PAGES)]) + [
            (content, []), ({"results": results}, [])]
        redirect = SimpleNamespace(headers={"location": "https://real.example/paper"})
        with mock.patch.object(build_deck, "gemini_client"), \
                mock.patch.object(build_deck, "ask", side_effect=replies) as ask, \
                mock.patch.object(build_deck, "http_get", return_value=redirect), \
                mock.patch.object(build_deck, "url_status", side_effect=url_status), \
                contextlib.redirect_stdout(io.StringIO()):
            return build_deck.research("Any topic", "test-model"), ask

    def test_claim_status_rules(self):
        """VC-04: broken or missing sources and unknown statuses are never trusted."""
        content = sample()
        cites = citations(content)
        broken, blocked = content["sources"][0], content["sources"][1]
        cites[0]["source_id"] = broken["id"]
        cites[1]["source_id"] = blocked["id"]
        cites[2]["source_id"] = "S999"
        cites[3]["source_id"] = blocked["id"]
        cites[4]["source_id"] = blocked["id"]
        statuses = ["verified", "verified", "verified", "probably", "partially_verified"]
        results = [{"id": i, "status": s, "note": ""} for i, s in enumerate(statuses)]
        out, _ = self.research(content, results,
                               lambda url: "broken" if url == broken["url"] else "blocked")
        self.assertEqual([c["status"] for c in citations(out)[:5]],
                         ["unverified", "verified", "unverified", "unverified",
                          "partially_verified"])
        self.assertIn("missing or broken", citations(out)[0]["note"])

    def test_claim_without_a_verdict_is_unverified(self):
        """VC-04"""
        content = sample()
        for c in citations(content):
            c["status"] = "unchecked"
        out, _ = self.research(content, [], lambda url: "ok")
        self.assertEqual({c["status"] for c in citations(out)}, {"unverified"})

    def test_records_real_page_urls_and_topic(self):
        """VC-01, VC-02"""
        out, _ = self.research(sample(), [], lambda url: "ok")
        self.assertEqual(out["search_results"],
                         [{"title": "Paper", "url": "https://real.example/paper"}])
        self.assertEqual(out["topic"], "Any topic")

    def test_retries_when_gemini_does_not_search(self):
        """VC-02, ADR-002"""
        _, ask = self.research(sample(), [], lambda url: "ok",
                               first_calls=[("no search", []), ("notes", self.PAGES)])
        self.assertEqual(ask.call_count, 4)
        self.assertIn("notes", ask.call_args_list[2].args[2])


class GeminiJsonTests(unittest.TestCase):
    def ask(self, *texts):
        replies = [SimpleNamespace(text=t, candidates=[SimpleNamespace(grounding_metadata=None)])
                   for t in texts]
        client = mock.Mock()
        client.models.generate_content.side_effect = replies
        return build_deck.ask(client, "test-model", "prompt", as_json=True)[0]

    def test_reads_fenced_json_after_a_bad_reply(self):
        self.assertEqual(self.ask("{broken}", '```json\n{"a": 1}\n```'), {"a": 1})

    def test_gives_up_after_three_bad_replies(self):
        with self.assertRaises(RuntimeError):
            self.ask("no", "{bad}", "still no")


class ContentShapeTests(unittest.TestCase):
    def test_sample_is_valid(self):
        """VC-07"""
        build_deck.check_shape(sample())
        self.assertEqual(build_deck.too_long(sample()), [])

    def test_missing_section_and_wrong_list_length(self):
        content = sample()
        del content["summary"]
        with self.assertRaises(ValueError):
            build_deck.check_shape(content)
        content = sample()
        content["key_points"]["points"].pop()
        with self.assertRaises(ValueError):
            build_deck.check_shape(content)

    def test_shorten_rewrites_only_long_fields(self):
        content = sample()
        expected = sample()
        content["key_points"]["points"][1] = "x" * 1000
        expected["key_points"]["points"][1] = "Short"
        with mock.patch.object(build_deck, "ask",
                               return_value=({"key_points.points[1]": "Short"}, [])), \
                contextlib.redirect_stdout(io.StringIO()):
            build_deck.shorten(None, "test-model", content)
        self.assertEqual(content, expected)

    def test_slugify(self):
        self.assertEqual(build_deck.slugify("Intro to RAG!"), "intro-to-rag")
        self.assertEqual(build_deck.slugify("???"), "deck")


@unittest.skipUnless(build_deck.TEMPLATE.exists(), "slide template is not in git")
class TemplateDeckTests(unittest.TestCase):
    def test_deck_text_and_check_tags(self):
        """VC-05, VC-07"""
        content = sample()
        content["intro"]["citations"][0]["status"] = "unverified"
        content["intro"]["body"] = "A sentence written by the test."
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "deck.pptx"
            build_deck.build_pptx(content, path)
            slides = list(Presentation(path).slides)
        self.assertEqual(len(slides), len(build_deck.DECK))
        intro = slides[list(build_deck.DECK).index("intro")]
        self.assertEqual(build_deck.find(intro, "TextBox 4").text_frame.text,
                         "A sentence written by the test.")
        self.assertIn("[CHECK] " + content["intro"]["citations"][0]["claim"],
                      intro.notes_slide.notes_text_frame.text)


if __name__ == "__main__":
    unittest.main()
