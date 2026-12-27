"""Offline tests for Windows. No Codex session is needed."""
import json
import os
from pathlib import Path
import runpy
import sys
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "monitor.pyw"
with patch.object(sys, "argv", [str(SCRIPT), "--demo"]):
    monitor = runpy.run_path(str(SCRIPT))


class UsageTests(unittest.TestCase):
    def describe(self, seconds, used=25, duration=300):
        row = dict(usedPercent=used, windowDurationMins=duration, resetsAt=seconds)
        return monitor["describe"](row, 0)

    def test_independent_fractions(self):
        result = self.describe(9000)
        self.assertEqual(result[1], "75%")
        self.assertEqual(result[3:], ("02:30", .75, .5))

    def test_countdown_rounds_up(self):
        for seconds, expected in [(1, "00:01"), (60, "00:01"), (61, "00:02"),
                                  (86401, "1天 00:01")]:
            self.assertEqual(self.describe(seconds)[3], expected)

    def test_missing_or_expired(self):
        self.assertEqual(self.describe(None)[4:], (.75, None))
        self.assertIsNone(self.describe(1, duration=None)[5])
        self.assertEqual(self.describe(-1)[1], "—")

    def test_bounds(self):
        self.assertEqual(self.describe(36000, -5)[4:], (1, 1))
        self.assertEqual(self.describe(60, 110)[4], 0)

    def test_explicit_executable(self):
        with patch.dict(os.environ, CODEX_MONITOR_EXE=sys.executable):
            self.assertEqual(monitor["locate"](), sys.executable)
        with patch.dict(os.environ, CODEX_MONITOR_EXE="relative.exe"):
            with self.assertRaises(FileNotFoundError):
                monitor["locate"]()

    def test_app_server_responses(self):
        row = {"usedPercent": 25}
        bucket = {"primary": row}
        for result in ({"rateLimits": bucket}, {"rateLimitsByLimitId": {"codex": bucket}}):
            with patch("subprocess.Popen") as popen:
                proc = popen.return_value.__enter__.return_value
                proc.stdout = [json.dumps({"id": 1}), json.dumps({"id": 2, "result": result})]
                self.assertEqual(monitor["query"]("mock.exe"), ([row, None], None))
                methods = [json.loads(call.args[0])["method"]
                           for call in proc.stdin.write.call_args_list]
                self.assertEqual(methods, ["initialize", "initialized", "account/rateLimits/read"])

    def test_demo_controls(self):
        overlay = monitor["Overlay"]()
        root, canvas, px = overlay.root, overlay.cv, overlay.px
        self.addCleanup(root.destroy)
        root.attributes("-alpha", 0)
        root.update()
        for compact in (True, False):
            canvas.event_generate("<Button-1>", x=px(216), y=px(18))
            root.update_idletasks()
            self.assertEqual(root.winfo_height(), px(44 if compact else 222))
            dots = [i for i in canvas.find_all() if canvas.type(i) == "oval"]
            self.assertEqual(len(dots), 0 if compact else 2)
            if compact:
                bars = [canvas.coords(i) for i in canvas.find_all() if canvas.type(i) == "rectangle"]
                self.assertEqual(len(bars), 6)
                width, size = px(310), px(5)
                for i, quota in enumerate((0.76, 0.36)):
                    y = 0 if i == 0 else px(44)-size
                    track, fill, marker = bars[3*i:3*i+3]
                    self.assertEqual(track, [0, y, width, y+size])
                    self.assertEqual(fill, [0, y, round(width*quota), y+size])
                    self.assertEqual(marker, [marker[0], y, marker[0]+size, y+size])
            labels = [canvas.itemcget(i, "text") for i in canvas.find_all()
                      if canvas.type(i) == "text"]
            self.assertTrue({"76%", "36%"}.issubset(labels))
            canvas.event_generate("<Button-1>", x=10, y=10)
            canvas.event_generate("<B1-Motion>", x=15, y=15, rootx=90, rooty=80)
            root.update_idletasks()
            self.assertEqual((root.winfo_x(), root.winfo_y()), (80, 70))

    def test_compact_missing_reset_and_empty_quota(self):
        overlay = monitor["Overlay"]()
        self.addCleanup(overlay.root.destroy)
        canvas, px = overlay.cv, overlay.px
        overlay.root.attributes("-alpha", 0)
        overlay.root.update()
        canvas.event_generate("<Button-1>", x=px(216), y=px(18))
        overlay.rows[0] = {"usedPercent": 100, "windowDurationMins": 300}
        for reset, x in ((1, 0), (3600, px(310)-px(5))):
            overlay.rows[1] = dict(usedPercent=50, windowDurationMins=60, resetsAt=reset)
            with patch("time.time", return_value=0):
                overlay.draw()
            bars = [i for i in canvas.find_all() if canvas.type(i) == "rectangle"]
            self.assertEqual(len(bars), 4)
            self.assertEqual(canvas.itemcget(bars[-1], "fill"), "white")
            self.assertEqual(canvas.coords(bars[-1]),
                             [x, px(44)-px(5), x+px(5), px(44)])
