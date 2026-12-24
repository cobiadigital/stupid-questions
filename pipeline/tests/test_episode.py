import json
import tempfile
import unittest
from pathlib import Path

from pipeline import episode

SCRIPT = """## Intro

Welcome to Ben Brenner Asks Stupid Questions.

Today's question: why do cats knead?

## Chapter 1: The Kitten

A kitten kneads to get milk flowing. <!-- S1 -->

## Chapter 2: The Grown Cat

Adults keep doing it. <!-- S2 S3 -->

## Outro

Comfort, it turns out, is a habit.

Thanks for listening! Tune in again next time for answers to more stupid questions.
"""

META = {
    "slug": "why-cats-knead",
    "title": "Making Biscuits",
    "subtitle": "Why cats knead.",
    "short_name": "Biscuits",
    "description_short": "Why do cats knead?",
    "description_long": "A longer description.",
    "categories": ["Science"],
    "tags": ["cats"],
    "theme": "Comfort is a habit.",
    "shape": "explainer",
    "research_date": "2026-12-14",
    "read_time_minutes": 1,
    "listen_time_minutes": 1,
    "youtube_title": "Why do cats knead?",
    "youtube_description": "Cats.",
    "youtube_tags": ["cats"],
    "chapters": [{"title": "The Kitten", "description": "x"}, {"title": "The Grown Cat", "description": "y"}],
    "show_notes": "Notes.",
    "unavailable_sources": [],
    "lexicon": [],
    "image": {"subject": "a ball of yarn", "marginal_sketches": ["a paw"], "accent": "vermillion"},
}


class ParseScriptTests(unittest.TestCase):
    def test_parses_sections_and_strips_comments(self):
        s = episode.parse_script(SCRIPT)
        self.assertTrue(s.intro.startswith("Welcome"))
        self.assertEqual([t for t, _ in s.chapters], ["The Kitten", "The Grown Cat"])
        self.assertNotIn("<!--", s.chapters[1][1])
        self.assertTrue(s.outro.endswith("stupid questions."))
        self.assertGreater(s.spoken_words(), 20)

    def test_rejects_bad_structure(self):
        for bad in (
            SCRIPT.replace("## Intro", "## Opening"),
            SCRIPT.replace("## Outro", "## Chapter 3: Outro bits"),
            SCRIPT.replace("Chapter 2", "Chapter 3"),
            "stray text\n" + SCRIPT,
        ):
            with self.assertRaises(ValueError):
                episode.parse_script(bad)

    def test_chapter_named_intro_is_still_a_chapter(self):
        s = episode.parse_script(SCRIPT.replace("The Kitten", "intro"))
        self.assertEqual(s.chapters[0][0], "intro")
        self.assertTrue(s.intro.startswith("Welcome"))


class EpisodeFolderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def make_ready(self):
        d = episode.new_episode("why-cats-knead", "Why do cats knead?", root=self.root)
        (d / "research" / "sources.md").write_text("| id |\n")
        (d / "outline.md").write_text("Theme: x\n")
        (d / "script.md").write_text(SCRIPT)
        (d / "article.md").write_text("# Making Biscuits\n")
        (d / "factcheck.md").write_text("# Fact-check\n\nVERDICT: PASS\n")
        (d / "episode.json").write_text(json.dumps(META))
        return d

    def test_new_creates_folder_and_cost_run(self):
        d = episode.new_episode("why-cats-knead", "Why do cats knead?\n", root=self.root)
        self.assertEqual((d / "question.md").read_text(), "Why do cats knead?\n")
        self.assertTrue(json.loads((d / "costs.json").read_text())["current_run"])
        with self.assertRaises(FileExistsError):
            episode.new_episode("why-cats-knead", "again", root=self.root)
        with self.assertRaises(ValueError):
            episode.new_episode("Bad Slug", "q", root=self.root)

    def test_ready_episode_passes(self):
        self.assertEqual(episode.check(self.make_ready()), [])

    def test_check_catches_problems(self):
        d = self.make_ready()
        (d / "factcheck.md").write_text("VERDICT: REVISE\n")
        meta = dict(META, chapters=[{"title": "The Kitten"}], image={"subject": "yarn", "accent": "pink"})
        (d / "episode.json").write_text(json.dumps(meta))
        (d / "stray.pdf").write_bytes(b"%PDF")
        probs = "\n".join(episode.check(d))
        self.assertIn("VERDICT: PASS", probs)
        self.assertIn("don't match script.md chapters", probs)
        self.assertIn("image.accent", probs)
        self.assertIn("PDFs outside sources/", probs)

    def test_report_mode_publishes_report_verbatim(self):
        report = "# **Sampling and the Law**\n\nBody with a footnote.[1]\n\n#### **Works cited**\n\n1. x\n"
        d = episode.new_episode("report-ep", "Why?", root=self.root, report=report)
        self.assertTrue(episode.is_report_mode(d))
        self.assertEqual((d / "article.md").read_text(), report)
        self.assertEqual((d / "research" / "report.md").read_text(), report)
        with self.assertRaises(ValueError):
            episode.new_episode("empty-report", "Why?", root=self.root, report="  ")

    def test_check_requires_article_to_match_report(self):
        d = self.make_ready()
        (d / "research" / "report.md").write_text("# Report\n")
        (d / "article.md").write_text("# Report\n")
        self.assertEqual(episode.check(d), [])
        (d / "article.md").write_text("# Report, edited\n")
        self.assertIn("verbatim", "\n".join(episode.check(d)))

    def test_report_mode_needs_no_outline(self):
        d = self.make_ready()
        (d / "research" / "report.md").write_text("# Report\n")
        (d / "article.md").write_text("# Report\n")
        (d / "outline.md").unlink()
        self.assertEqual(episode.check(d), [])
        (d / "research" / "report.md").unlink()
        self.assertIn("missing outline.md", episode.check(d))

    def test_status(self):
        d = episode.new_episode("why-cats-knead", "q", root=self.root)
        st = dict(episode.status(d))
        self.assertTrue(st["question"])
        self.assertFalse(st["writer"])


if __name__ == "__main__":
    unittest.main()
