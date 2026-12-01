# -*- coding: utf-8 -*-
"""ping.run_probe 跟 ClaudeLogin（claude_subscription）的接頭：升級套件時先跑這支。

    .venv\\Scripts\\python -m unittest discover -s tests -v

完全離線：ask()／find_claude_binary() 換成假的，不呼叫 claude、不花訂閱額度。
驗的是兩件事——我們傳給 ask() 的參數新版還收得下；新版的每一種錯誤都對到原本的結束碼
（0 好 / 1 呼叫失敗 / 2 找不到 claude / 3 未登入），CLI 的結束碼契約不因升級而變。
"""
from __future__ import annotations

import inspect
import unittest
from types import SimpleNamespace
from unittest import mock

import claude_subscription as cs

from claude_timer.core import ping


class PingProbeTest(unittest.TestCase):
    def _probe(self, ask):
        with mock.patch.object(cs, "ask", ask), \
                mock.patch.object(cs, "find_claude_binary", lambda: "claude-fake"):
            return ping.run_probe()

    def test_ask_still_accepts_our_arguments(self):
        seen = {}

        def fake_ask(prompt, **kw):
            seen.update(kw)
            inspect.signature(cs.ask).bind(prompt, **kw)   # 新版不收的參數在這裡就會 TypeError
            return SimpleNamespace(text=" k \n", cost_usd=0.00025)

        r = self._probe(fake_ask)
        self.assertTrue(r["ok"])
        self.assertEqual(r["exit_code"], ping.EXIT_OK)
        self.assertEqual(r["reply"], "k")
        self.assertEqual(r["binary"], "claude-fake")
        self.assertEqual(seen["tools"], "")
        self.assertFalse(seen["persist"])
        self.assertEqual(seen["model"], ping.MODEL)

    def test_every_error_keeps_its_exit_code(self):
        cases = [
            (cs.ClaudeNotFoundError("no claude"), ping.EXIT_NO_BIN),
            (cs.ClaudeAuthError("not logged in"), ping.EXIT_AUTH),
            (cs.ClaudeError("model error"), ping.EXIT_FAIL),
        ]
        # 0.3.1 起額度用完是 ClaudeUsageLimitError、0.5.0 起逾時是 ClaudeTimeoutError，都是 ClaudeError 的子類別
        for name in ("ClaudeUsageLimitError", "ClaudeTimeoutError"):
            if hasattr(cs, name):
                cases.append((getattr(cs, name)("x"), ping.EXIT_FAIL))
        for err, code in cases:
            with self.subTest(error=type(err).__name__):
                def boom(prompt, _err=err, **kw):
                    raise _err
                r = self._probe(boom)
                self.assertFalse(r["ok"])
                self.assertEqual(r["exit_code"], code)
                self.assertIn("reason", r)
                self.assertIn("detail", r)


if __name__ == "__main__":
    unittest.main()
