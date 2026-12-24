import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from pipeline import costs, episode
from pipeline.render import __main__ as render_cli
from pipeline.render import audio, image, lexicon, publish, tts
from pipeline.tests.test_episode import META, SCRIPT

HAVE_FFMPEG = shutil.which("ffmpeg") and shutil.which("ffprobe")


def fake_synthesize(text, out):
    """Silent MP3 long enough to pass the truncation check."""
    secs = max(1.0, len(text) / 20)
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono",
                    "-t", f"{secs:.2f}", "-c:a", "libmp3lame", "-q:a", "9", str(out)],
                   check=True, capture_output=True)
    return len(text)


class LexiconTests(unittest.TestCase):
    def test_episode_terms_and_global_precedence(self):
        with tempfile.TemporaryDirectory() as tmp:
            g = Path(tmp) / "lex.json"
            g.write_text(json.dumps({"terms": [{"term": "Sade", "say": "shah-DAY"}]}))
            lex = lexicon.episode_lexicon(
                {"lexicon": [{"term": "Sade", "say": "SAD"}, {"term": "Kyiv", "say": "KEEV"},
                             {"term": "same", "say": "same"}]}, g)
            out, log = lexicon.normalize("Sade sang in Kyiv. sade again, 39-piece band.", lex)
        self.assertEqual(out, "shah-DAY sang in KEEV. shah-DAY again, thirty-nine-piece band.")
        self.assertEqual(len(lex.entries), 2)
        self.assertTrue(any("[rule]" in line for line in log))

    def test_longest_term_wins_and_no_rematch(self):
        lex = lexicon.resolve([lexicon.LexEntry("New York", "noo YORK"), lexicon.LexEntry("York", "yawk"),
                               lexicon.LexEntry("bass", "base"), lexicon.LexEntry("base", "BAYS")])
        out, _ = lexicon.normalize("New York bass in York", lex)
        self.assertEqual(out, "noo YORK base in Yawk")

    def test_real_global_lexicon_loads(self):
        lexicon.load_global()


class ChunkTests(unittest.TestCase):
    def test_short_text_one_chunk(self):
        self.assertEqual(tts.chunk_text("Hello there."), ["Hello there."])

    def test_long_text_splits_on_paragraphs_and_sentences(self):
        para = " ".join(f"Sentence number {i} is here." for i in range(400))
        chunks = tts.chunk_text(para + "\n\n" + "Short end.", max_chars=2000)
        self.assertTrue(all(len(c) <= 2000 for c in chunks))
        self.assertTrue(all(c.rstrip().endswith(".") for c in chunks))
        self.assertEqual("".join(chunks).count("Sentence number"), 400)

    def test_cache_skips_identical_text(self):
        calls = []
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "a.mp3"

            def synth(text, path):
                calls.append(text)
                path.write_bytes(b"x")
                return len(text)

            self.assertEqual(tts.synthesize_cached("hello", out, synth), 5)
            self.assertEqual(tts.synthesize_cached("hello", out, synth), 0)
            self.assertEqual(tts.synthesize_cached("hello!", out, synth), 6)
        self.assertEqual(calls, ["hello", "hello!"])

    def test_voice_id_prefers_config_over_env(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "voice.json"
            with mock.patch.dict("os.environ", {"ELEVENLABS_VOICE_ID": "from-env"}):
                self.assertEqual(tts.voice_id(path), "from-env")  # no file
                path.write_text('{"elevenlabs_voice_id": ""}')
                self.assertEqual(tts.voice_id(path), "from-env")  # empty
                path.write_text('{"elevenlabs_voice_id": " abc123 "}')
                self.assertEqual(tts.voice_id(path), "abc123")

    def test_repo_voice_config_is_valid_json(self):
        self.assertIsInstance(tts.voice_id(), str)

    def test_provider_and_voice_key(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "voice.json"
            self.assertEqual(tts.provider(path), "elevenlabs")  # no file
            path.write_text('{"provider": "Gemini", "gemini": {"voice": "Kore"}}')
            self.assertEqual(tts.provider(path), "gemini")
            self.assertEqual(tts.gemini_settings(path)["voice"], "Kore")
            self.assertEqual(tts.cost_service(path), "gemini-3.8-flash-tts")
            path.write_text('{"provider": "say"}')
            with self.assertRaises(RuntimeError):
                tts.provider(path)

    def test_repo_voice_config_is_priced(self):
        prices = json.loads((costs.REPO_ROOT / "config" / "prices.json").read_text())
        self.assertIn(tts.cost_service(), prices["services"])

    def test_changing_voice_changes_digest(self):
        a = tts.digest("hello")
        with mock.patch.object(tts, "gemini_settings",
                               return_value={"model": "m", "voice": "Other", "style": ""}), \
             mock.patch.object(tts, "provider", return_value="gemini"):
            self.assertNotEqual(tts.digest("hello"), a)

    @unittest.skipUnless(HAVE_FFMPEG, "needs ffmpeg")
    def test_gemini_wav_chunks_become_one_mp3(self):
        def fake_wav(text, settings):
            secs = max(1.0, len(text) / 20)
            r = subprocess.run(["ffmpeg", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono",
                                "-t", f"{secs:.2f}", "-f", "wav", "-"], check=True, capture_output=True)
            return r.stdout
        text = "\n\n".join("Sentence number %d is right here." % i for i in range(150))
        with tempfile.TemporaryDirectory() as tmp, \
             mock.patch.object(tts, "provider", return_value="gemini"), \
             mock.patch.object(tts, "_gemini_request", side_effect=fake_wav) as req:
            out = Path(tmp) / "seg.mp3"
            billed = tts.synthesize(text, out)
            self.assertEqual(billed, sum(len(c) for c in tts.chunk_text(text, tts.GEMINI_MAX_CHARS)))
            self.assertGreater(req.call_count, 1)
            self.assertGreater(audio.duration(out), len(text) / 40)


class CreditTests(unittest.TestCase):
    def test_model_name(self):
        self.assertEqual(render_cli.model_name("claude-opus-5-5"), "Claude Opus 5.5")
        self.assertEqual(render_cli.model_name("claude-sonnet-5"), "Claude Sonnet 5")

    def test_credit_only_for_reports(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp) / "ep"
            (d / "research").mkdir(parents=True)
            self.assertEqual(render_cli.credit(d, {}), "")
            (d / "research" / "report.md").write_text("# R\n")
            costs.CostLog(d).record("writer", "claude-sonnet-5-5", {"input_tokens": 1})
            with mock.patch.object(tts, "provider", return_value="gemini"), \
                 mock.patch.object(tts, "gemini_settings",
                                   return_value={"model": "m-tts", "voice": "Aoede", "style": ""}):
                c = render_cli.credit(d, {})
                self.assertIn("Claude Sonnet 5.5 adapted it for listening", c)
                self.assertIn("Google Gemini TTS (m-tts, voice Aoede)", c)
                (d / "outline.md").write_text("x")
                c = render_cli.credit(d, {"script_model": "claude-opus-5-5"})
                self.assertIn("Claude Opus 5.5 rewrote it as an audio narrative", c)
            notes = render_cli.show_notes({"show_notes": "N"}, [], c)
            self.assertTrue(notes.rstrip().endswith(c))


class ImagePromptTests(unittest.TestCase):
    def test_prompt_uses_fixed_style_and_episode_subject(self):
        p = image.build_prompt({"subject": "a ball of yarn", "marginal_sketches": ["a paw"], "accent": "teal"})
        self.assertIn("SUBJECT: a ball of yarn, drawn as a naturalist specimen subject", p)
        self.assertIn("watercolor wash accent in teal", p)
        self.assertIn("a paw", p)
        self.assertIn("deep indigo", image.build_prompt({"subject": "x", "accent": "pink"}))


class SavePngTests(unittest.TestCase):
    def test_jpeg_bytes_saved_as_png(self):
        import io

        from PIL import Image

        buf = io.BytesIO()
        Image.new("RGB", (8, 8), "white").save(buf, format="JPEG")
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "thumbnail.png"
            image.save_png(buf.getvalue(), out)
            self.assertEqual(out.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")

    def test_configured_model_has_a_price(self):
        prices = json.loads((costs.REPO_ROOT / "config" / "prices.json").read_text())
        self.assertIn(image.load_style()["model"], prices["services"])


class PublishRowTests(unittest.TestCase):
    def test_row_matches_existing_url_shapes(self):
        row = publish.article_row(META, "Why?", "2026-12-14", "test", 31, "https://questions.brenner.social")
        self.assertEqual(row["audio_url"], "https://questions.brenner.social/audio/why-cats-knead.mp3")
        self.assertEqual(row["thumbnail_url"], "/images/why-cats-knead/thumbnail.png")
        self.assertEqual(row["article_r2_path"], "articles/why-cats-knead/article.md")
        self.assertEqual(row["feed"], "test")
        self.assertEqual(json.loads(row["categories"]), ["Science"])

    def test_upsert_keeps_bluesky_uri(self):
        import sqlite3
        db = sqlite3.connect(":memory:")
        db.executescript((costs.REPO_ROOT / "schema" / "d1_init.sql").read_text())
        sent = []
        with mock.patch.object(publish, "d1", lambda sql, params=None: sent.append((sql, params)) or []):
            publish.write_article(publish.article_row(META, "Q", "2026-12-14", "main", 3, "https://x"))
        sql, params = sent[0]
        db.execute(sql, params)
        db.execute("UPDATE articles SET bluesky_uri = 'at://x' WHERE id = 'why-cats-knead'")
        db.execute(sql, params)
        self.assertEqual(db.execute("SELECT bluesky_uri, question FROM articles").fetchone(), ("at://x", "Q"))


@unittest.skipUnless(HAVE_FFMPEG, "ffmpeg not installed")
class RenderTests(unittest.TestCase):
    def test_render_end_to_end_with_fake_tts(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = episode.new_episode("why-cats-knead", "Why do cats knead?", root=Path(tmp))
            (d / "research" / "sources.md").write_text("| id |\n")
            (d / "outline.md").write_text("x\n")
            (d / "script.md").write_text(SCRIPT)
            (d / "article.md").write_text("## The Kitten\n")
            (d / "factcheck.md").write_text("VERDICT: PASS\n")
            (d / "episode.json").write_text(json.dumps(META))
            with mock.patch.object(tts, "synthesize", fake_synthesize):
                info = render_cli.render(d, skip_image=True)
                again = render_cli.render(d, skip_image=True)
            titles = [m["title"] for m in info["chapters"]]
            self.assertEqual(titles, ["Introduction", "The Kitten", "The Grown Cat", "Outro"])
            starts = [m["start_s"] for m in info["chapters"]]
            self.assertEqual(starts, sorted(starts))
            self.assertGreater(info["duration_s"], starts[-1])
            self.assertGreater(info["tts_characters_billed"], 0)
            self.assertEqual(again["tts_characters_billed"], 0)
            rows = costs.CostLog(d).rows()
            self.assertEqual([r["stage"] for r in rows], ["tts"])
            notes = (d / "audio" / "show_notes.md").read_text()
            self.assertIn("00:00:00 Introduction", notes)
            self.assertTrue((d / "render.json").exists())

    def test_render_refuses_to_cross_ceiling(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = episode.new_episode("why-cats-knead", "Why?", root=Path(tmp))
            for name, text in (("research/sources.md", "x"), ("outline.md", "x"), ("script.md", SCRIPT),
                               ("article.md", "x"), ("factcheck.md", "VERDICT: PASS"),
                               ("episode.json", json.dumps(META))):
                (d / name).write_text(text)
            log = costs.CostLog(d)
            log.record("writer", "claude-opus-5-5", {"output_tokens": 760_000}, check_ceiling=False)
            with mock.patch.object(tts, "synthesize", side_effect=AssertionError("should not run")):
                with self.assertRaises(costs.CostCeilingExceeded):
                    render_cli.render(d, skip_image=True)

    def test_verify_catches_truncation(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "short.mp3"
            fake_synthesize("hi", p)  # 1 second
            with self.assertRaises(RuntimeError):
                tts.verify("x" * 400, p)
            tts.verify("x" * 20, p)


if __name__ == "__main__":
    unittest.main()
