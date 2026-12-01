# -*- coding: utf-8 -*-
"""ping 探針（claude_timer/core/ping.py）的離線測試：不碰真的 Claude。

    .venv\\Scripts\\python -m unittest tests.test_ping -v

v1.5.3（2026-12-01）：單次上限 0.02 不夠（claude CLI 自己帶的全域 CLAUDE.md／記憶寫進快取就要 ~US$0.03，
claude 以 error_max_budget_usd 結束 → 每次都「呼叫失敗」）。這裡鎖住：上限夠大、有帶省錢的參數、失敗訊息會提到上限。
"""
from __future__ import annotations

import sys
import types
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from claude_timer.core import ping  # noqa: E402


class _Err(Exception):
    pass


def _fake_module(calls: list, fail: bool = False) -> types.ModuleType:
    mod = types.ModuleType("claude_subscription")

    class ClaudeError(_Err):
        pass

    class ClaudeAuthError(ClaudeError):
        pass

    class ClaudeNotFoundError(ClaudeError):
        pass

    def ask(prompt, **kw):
        calls.append(kw)
        if fail:
            raise ClaudeError("claude 子程序失敗 (exit 1).\nstderr:\n")
        return types.SimpleNamespace(text="k", cost_usd=0.03, model=kw.get("model"))

    mod.ClaudeError, mod.ClaudeAuthError, mod.ClaudeNotFoundError = ClaudeError, ClaudeAuthError, ClaudeNotFoundError
    mod.ask = ask
    mod.find_claude_binary = lambda: "claude"
    return mod


class PingProbeTest(unittest.TestCase):
    def setUp(self):
        self._saved = sys.modules.get("claude_subscription")

    def tearDown(self):
        if self._saved is None:
            sys.modules.pop("claude_subscription", None)
        else:
            sys.modules["claude_subscription"] = self._saved

    def test_budget_covers_cli_overhead(self):
        # 實測一次 ~US$0.03；上限至少留兩倍以上的餘裕
        self.assertGreaterEqual(ping.BUDGET_USD, 0.06)

    def test_probe_passes_budget_and_trimming_flags(self):
        calls: list = []
        sys.modules["claude_subscription"] = _fake_module(calls)
        result = ping.run_probe()
        self.assertTrue(result["ok"], result)
        self.assertEqual(calls[0]["max_budget_usd"], ping.BUDGET_USD)
        self.assertIn("--disable-slash-commands", calls[0]["extra_args"])
        self.assertIn("--strict-mcp-config", calls[0]["extra_args"])
        self.assertEqual(calls[0]["tools"], "")

    def test_failure_reason_mentions_budget(self):
        sys.modules["claude_subscription"] = _fake_module([], fail=True)
        result = ping.run_probe()
        self.assertFalse(result["ok"])
        self.assertEqual(result["exit_code"], ping.EXIT_FAIL)
        self.assertIn("上限", result["reason"])


if __name__ == "__main__":
    unittest.main()
