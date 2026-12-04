# -*- coding: utf-8 -*-
"""防回歸：GitHub 帳號改名後，追蹤中的檔案不得再把舊帳號名當 repo owner 或 Pages 主機名。

舊帳號名一旦被別人註冊，GitHub 的轉址就失效，寫死的下載網址、安裝指令可能被冒名者接走，
所以網址、安裝指令、文件連結一律要用新帳號名。

會被抓的寫法（不分大小寫）：`<舊名>/<repo>`（含 github.com/、github.com:、raw 網址、
`-R`／`--repo` 後面那種）與 `<舊名>.github.io`。
不會被抓：git 作者用的 noreply 信箱字串（`…+<舊名>@users.noreply.github.com`，那不是
repo owner 的寫法）。本檔自己、ALLOW 列的檔案（講改名歷史的敘述）不掃。
"""
from __future__ import annotations

import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OLD = "ChouYangEn" + "0401"          # 拆開寫，本檔才不會自己命中
PATTERN = re.compile(re.escape(OLD) + r"(?:/|\.github\.io)", re.IGNORECASE)
SELF = Path(__file__).resolve().relative_to(ROOT).as_posix()
ALLOW: set[str] = set()              # 講改名歷史的檔案放這裡（相對 repo 根目錄的路徑）
MAX_BYTES = 20 * 1024 * 1024         # 太大的資料檔不掃


def _tracked() -> list[str]:
    out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT,
                         capture_output=True, check=True).stdout
    return [p for p in out.decode("utf-8").split("\0") if p]


class NoOldAccountOwner(unittest.TestCase):
    def test_tracked_files_do_not_use_old_owner(self):
        try:
            files = _tracked()
        except (OSError, subprocess.CalledProcessError):
            self.skipTest("不在 git checkout 裡，略過")
        hits = []
        for rel in files:
            if rel == SELF or rel in ALLOW:
                continue
            path = ROOT / rel
            try:
                if path.stat().st_size > MAX_BYTES:
                    continue
                data = path.read_bytes()
            except OSError:
                continue
            if b"\0" in data[:8192]:      # 二進位檔
                continue
            for n, line in enumerate(data.decode("utf-8", errors="replace").splitlines(), 1):
                if PATTERN.search(line):
                    hits.append(f"{rel}:{n}")
        self.assertEqual(hits, [], "這些地方還把舊帳號名當 repo owner／主機名，改成新帳號名：\n"
                         + "\n".join(hits))

    def test_pattern_catches_owner_forms_but_not_noreply(self):
        for s in (f"https://github.com/{OLD}/X", f"git+https://github.com/{OLD}/X.git@v1",
                  f"git@github.com:{OLD}/X.git", f"gh release view -R {OLD}/X",
                  f"https://{OLD.lower()}.github.io/app/"):
            self.assertTrue(PATTERN.search(s), s)
        self.assertIsNone(PATTERN.search(f"123+{OLD}@users.noreply.github.com"))


if __name__ == "__main__":
    unittest.main()
