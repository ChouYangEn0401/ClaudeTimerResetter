# -*- coding: utf-8 -*-
"""usage／ping 的 --json 輸出欄位合約（docs/integration.md 第 3、4 節）。

不連網、不叫 claude：用假的 HTTP 回應與假的 run_probe。

    python -m unittest discover -s tests -v
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

from claude_timer.core import ping, usage


class _Resp:
    def __init__(self, payload):
        self._b = json.dumps(payload).encode("utf-8")

    def read(self):
        return self._b

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _payload(resets_in=None):
    five = {"utilization": 12.0, "resets_at": None}
    if resets_in is not None:
        five["resets_at"] = (datetime.now(timezone.utc) + timedelta(seconds=resets_in)).isoformat()
    return {"five_hour": five, "seven_day": None, "something_else": {"x": 1}}


def _run(module, argv):
    out = io.StringIO()
    with mock.patch.object(sys, "argv", ["x", *argv]), contextlib.redirect_stdout(out):
        code = module.main()
    return code, json.loads(out.getvalue().strip().splitlines()[-1])


class JsonContractTest(unittest.TestCase):
    def setUp(self):
        env = mock.patch.dict(os.environ, {"CLAUDE_CODE_OAUTH_TOKEN": "fake-token"})
        env.start()
        self.addCleanup(env.stop)

    def _http(self, payload):
        p = mock.patch("urllib.request.urlopen", return_value=_Resp(payload))
        p.start()
        self.addCleanup(p.stop)

    def test_usage_json_fields(self):
        self._http(_payload(resets_in=3600))
        code, data = _run(usage, ["--json"])
        self.assertEqual(code, 0)
        self.assertEqual(set(data), {"ok", "window_open", "windows"})
        self.assertTrue(data["ok"] and data["window_open"])
        self.assertEqual(set(data["windows"]), {"five_hour", "seven_day"})
        self.assertIsNone(data["windows"]["seven_day"])
        self.assertEqual(set(data["windows"]["five_hour"]), {"percent", "resets_at", "resets_local", "seconds_left"})
        self.assertGreater(data["windows"]["five_hour"]["seconds_left"], 3000)

    def test_usage_window_not_started(self):
        self._http(_payload(resets_in=None))
        code, data = _run(usage, ["--json"])
        self.assertEqual(code, 0)
        self.assertFalse(data["window_open"])
        self.assertIsNone(data["windows"]["five_hour"]["resets_at"])

    def test_usage_without_credentials_is_exit_4(self):
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_OAUTH_TOKEN": ""}), \
                mock.patch.object(usage, "_credentials_path", return_value=usage.Path("/nonexistent/.credentials.json")):
            code, data = _run(usage, ["--json"])
        self.assertEqual(code, 4)
        self.assertEqual(set(data), {"ok", "reason", "detail"})
        self.assertFalse(data["ok"])

    def test_ping_skipped_when_window_running(self):
        self._http(_payload(resets_in=3 * 3600))
        with mock.patch.object(ping, "run_probe") as probe:
            code, data = _run(ping, ["--json", "--no-wait"])
        probe.assert_not_called()
        self.assertEqual(code, 0)
        self.assertEqual(set(data), {"ok", "action", "reason", "waited_seconds", "usage", "probe"})
        self.assertEqual(data["action"], "skipped")
        self.assertIsNone(data["probe"])
        self.assertEqual(set(data["usage"]), {"windows", "window_open"})

    def test_ping_waiting_near_reset_with_no_wait(self):
        self._http(_payload(resets_in=300))
        with mock.patch.object(ping, "run_probe") as probe:
            code, data = _run(ping, ["--json", "--no-wait"])
        probe.assert_not_called()
        self.assertEqual((code, data["action"]), (0, "waiting"))

    def test_ping_refreshed_has_probe_fields(self):
        self._http(_payload(resets_in=None))
        fake = {"ok": True, "exit_code": 0, "model": ping.MODEL, "reply": "k", "cost_usd": 0.00025,
                "seconds": 4.0, "binary": "claude"}
        with mock.patch.object(ping, "run_probe", return_value=fake) as probe:
            code, data = _run(ping, ["--json", "--no-wait"])
        probe.assert_called_once()
        self.assertEqual((code, data["action"]), (0, "refreshed"))
        self.assertEqual(set(data["probe"]), {"model", "reply", "cost_usd", "seconds", "binary"})

    def test_ping_force_always_probes(self):
        self._http(_payload(resets_in=3 * 3600))
        fake = {"ok": True, "exit_code": 0, "model": ping.MODEL, "reply": "k", "cost_usd": 0.0,
                "seconds": 1.0, "binary": "claude"}
        with mock.patch.object(ping, "run_probe", return_value=fake) as probe:
            _, data = _run(ping, ["--json", "--force"])
        probe.assert_called_once()
        self.assertEqual(data["action"], "refreshed")

    def test_ping_probe_failure_shape_and_exit_code(self):
        self._http(_payload(resets_in=None))
        fake = {"ok": False, "exit_code": 3, "reason": "未登入", "detail": "x"}
        with mock.patch.object(ping, "run_probe", return_value=fake):
            code, data = _run(ping, ["--json", "--no-wait"])
        self.assertEqual(code, 3)
        self.assertEqual(set(data), {"ok", "action", "reason", "detail"})


if __name__ == "__main__":
    unittest.main()
