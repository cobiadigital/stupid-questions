import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from pipeline import costs

PRICES = costs.load_prices()


class PriceTests(unittest.TestCase):
    def test_opus_tokens(self):
        usd = costs.price_usage(
            {"input_tokens": 1_000_000, "output_tokens": 100_000,
             "cache_read_tokens": 1_000_000, "cache_write_tokens": 0},
            "claude-opus-5-5", PRICES)
        self.assertAlmostEqual(usd, 4.0 + 2.0 + 0.2)

    def test_web_search_tts_images(self):
        self.assertAlmostEqual(costs.price_usage({"web_searches": 60}, "claude-sonnet-5-5", PRICES), 0.6)
        self.assertAlmostEqual(costs.price_usage({"tts_characters": 30_000}, "elevenlabs", PRICES), 2.4)
        self.assertAlmostEqual(costs.price_usage({"images": 3}, "gemini-3-pro-image", PRICES), 0.402)

    def test_unknown_model_raises(self):
        with self.assertRaises(costs.CostError):
            costs.price_usage({"input_tokens": 10}, "gpt-nope", PRICES)

    def test_every_claude_model_has_all_rates(self):
        for model, rates in PRICES["models"].items():
            self.assertEqual(set(rates), {"input", "output", "cache_write", "cache_read"}, model)


class LogTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ep = Path(self.tmp.name) / "episodes" / "test-episode"

    def tearDown(self):
        self.tmp.cleanup()

    def test_tracked_call_logs_anthropic_usage(self):
        log = costs.CostLog(self.ep, PRICES)
        fake = SimpleNamespace(
            model="claude-sonnet-5-5",
            usage=SimpleNamespace(input_tokens=1000, output_tokens=500,
                                  cache_creation_input_tokens=200, cache_read_input_tokens=3000,
                                  server_tool_use=SimpleNamespace(web_search_requests=4)),
        )
        out = costs.tracked_call(log, "research", lambda: fake)
        self.assertIs(out, fake)
        saved = json.loads((self.ep / "costs.json").read_text())
        row = saved["rows"][0]
        self.assertEqual(row["web_searches"], 4)
        self.assertEqual(row["cache_read_tokens"], 3000)
        expected = (1000 * 2 + 500 * 10 + 200 * 2.5 + 3000 * 0.1) / 1e6 + 0.04
        self.assertAlmostEqual(row["usd"], expected)
        self.assertEqual(row["prices_version"], PRICES["version"])

    def test_runs_are_separate_and_summary_orders_stages(self):
        log = costs.CostLog(self.ep, PRICES)
        log.record("tts", "elevenlabs", {"tts_characters": 1000})
        first = log.run_id
        log.new_run()
        log.record("tts", "elevenlabs", {"tts_characters": 30_000})
        log.record("research", "claude-sonnet-5-5", {"input_tokens": 100_000}, billing="subscription", estimated=True)
        self.assertNotEqual(first, log.run_id)
        self.assertAlmostEqual(log.total(), 2.6)
        self.assertAlmostEqual(log.total(first), 0.08)
        s = log.summary()
        self.assertTrue(s.startswith("$2.60: research $0.20, TTS $2.40"), s)
        self.assertIn("API-equivalent", s)
        self.assertIn("estimates", s)

    def test_ceiling_saves_then_raises(self):
        prices = dict(PRICES, ceiling_usd=1.0)
        log = costs.CostLog(self.ep, prices)
        with self.assertRaises(costs.CostCeilingExceeded):
            log.record("tts", "elevenlabs", {"tts_characters": 30_000})
        self.assertEqual(len(costs.CostLog(self.ep, prices).rows()), 1)

    def test_sql_escapes(self):
        log = costs.CostLog(self.ep, PRICES)
        log.record("writer", "claude-opus-5-5", {"output_tokens": 10}, note="x")
        sql = log.to_sql(article_id="it's-an-id")
        self.assertIn("'it''s-an-id'", sql)
        self.assertTrue(sql.startswith("INSERT INTO episode_costs"))

    def test_cli_estimate_and_check(self):
        src = Path(self.tmp.name) / "notes.md"
        src.write_text("x" * 4000)
        rc = costs.main(["estimate", str(self.ep), "--stage", "research", "--model",
                         "claude-sonnet-5-5", "--read", str(src), "--searches", "2"])
        self.assertEqual(rc, 0)
        row = costs.CostLog(self.ep, PRICES).rows()[0]
        self.assertEqual(row["input_tokens"], 1000)
        self.assertTrue(row["estimated"])
        self.assertEqual(row["billing"], "subscription")
        self.assertEqual(costs.main(["check", str(self.ep)]), 0)


class SchemaTests(unittest.TestCase):
    def test_sql_columns_match_migration(self):
        mig = (costs.REPO_ROOT / "schema" / "0003_question_and_costs.sql").read_text()
        for col in ("article_id", "run_id", "stage", "model", *costs.COUNT_FIELDS,
                    "usd", "billing", "estimated", "prices_version", "run_date"):
            self.assertIn(f"  {col} ", mig, col)

    def test_sql_runs_against_sqlite(self):
        import sqlite3
        db = sqlite3.connect(":memory:")
        db.executescript((costs.REPO_ROOT / "schema" / "d1_init.sql").read_text())
        with tempfile.TemporaryDirectory() as tmp:
            log = costs.CostLog(Path(tmp) / "ep", PRICES)
            log.record("writer", "claude-opus-5-5", {"input_tokens": 5, "output_tokens": 10})
            db.executescript(log.to_sql())
        self.assertEqual(db.execute("SELECT count(*) FROM episode_costs").fetchone()[0], 1)
        cols = [r[1] for r in db.execute("PRAGMA table_info(articles)")]
        self.assertIn("question", cols)


if __name__ == "__main__":
    unittest.main()
