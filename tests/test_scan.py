import importlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from streamlit.testing.v1 import AppTest

scanner = importlib.import_module("screener.scan")


class ScanTests(unittest.TestCase):
    def test_progress_includes_non_candidates_and_failures(self):
        universe = {"updated_at": "2026-01-01", "count": 3, "stocks": [
            {"ticker": t, "name": t, "sector": "Technology"}
            for t in ["GOOD", "NOHIT", "FAIL"]
        ]}
        progress = Mock()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "results.json"
            with patch.object(scanner, "load_universe", return_value=universe), \
                 patch.object(scanner.config, "RESULTS_FILE", str(path)), \
                 patch.object(scanner.yf, "Ticker", side_effect=[
                     Mock(info={"currentPrice": 50, "fiftyTwoWeekHigh": 100}),
                     Mock(info={"currentPrice": 100, "fiftyTwoWeekHigh": 100}),
                     Mock(info={}),
                 ]), patch.object(scanner, "compute_per_percentile", return_value=None), \
                 patch.object(scanner, "detect_flags", return_value=[]), \
                 patch.object(scanner.time, "sleep"):
                scanner.scan(progress)
            result = json.loads(path.read_text())
            self.assertEqual(result["candidate_count"], 1)
            self.assertEqual(result["checked_count"], 2)
            self.assertEqual(result["failures"][0]["ticker"], "FAIL")
            self.assertEqual(progress.call_count, 3)

    def test_total_failure_preserves_results(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "results.json"
            path.write_text("previous results")
            with patch.object(scanner, "load_universe", return_value={
                "updated_at": "2026-01-01", "stocks": [{"ticker": "FAIL"}]
            }), patch.object(scanner.config, "RESULTS_FILE", str(path)), \
                 patch.object(scanner.yf, "Ticker", side_effect=RuntimeError("offline")), \
                 patch.object(scanner.time, "sleep"):
                with self.assertRaises(RuntimeError):
                    scanner.scan()
            self.assertEqual(path.read_text(), "previous results")

    def test_first_run_button_loads_new_results(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "results.json"

            def fake_scan(progress):
                progress(1, 1, "TEST")
                path.write_text(json.dumps({
                    "scanned_at": "2026-09-11T12:00:00+09:00",
                    "universe_updated_at": "2026-09-11", "universe_count": 1,
                    "candidate_count": 0, "results": [], "all_results": [],
                }))

            with patch.object(scanner.config, "RESULTS_FILE", str(path)), \
                 patch.object(scanner.config, "UNIVERSE_FILE", str(Path(directory) / "universe.json")), \
                 patch("screener.universe.build_universe") as build, \
                 patch("screener.scan.scan", side_effect=fake_scan) as scan:
                app = AppTest.from_file("app.py").run()
                self.assertEqual(len(app.exception), 0)
                app.button[0].click().run()
                self.assertEqual(len(app.exception), 0)
                build.assert_called_once()
                scan.assert_called_once()
                self.assertEqual(app.metric[2].value, "0개")


if __name__ == "__main__":
    unittest.main()
