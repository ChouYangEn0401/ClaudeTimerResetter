# HumanTestList

要人親手做、自動測試碰不到的檢查。一行一件：`- [ ] 日期 · 什麼 · 怎麼測 · 看到什麼算過`。
測過了打 `[x]`、寫日期與結果，搬到「測過了」。電腦自己能跑的檢查在 `VerifyList.json`。

## 待測

- [ ] 2026-12-01 · ClaudeLogin 0.5.1 下真的刷新一次 · 先跑 `scripts\setup.bat`（會把 `claude_subscription` 升到 0.5.1），再跑 `scripts\test.bat --force`（會真的呼叫 Claude，約 US$0.03） · 印出 `[OK] 已刷新`、結束碼 0；`.venv\Scripts\python -m pip show claude-subscription` 顯示 0.5.1
- [ ] 2026-12-01 · 背景派工（resume／接續）在 0.5.1 下照常送出 · 用 CLI 對一個測試用的對話排一筆立刻送出（會真的跑 Claude Code），等它做完 · job 變成已送出、對話裡多出那一段，`--json` 輸出的欄位跟升級前一樣
- [ ] 2026-12-01 · 重新打包的 exe 帶的是新版套件 · 跑 `scripts\build.bat` 重打 ClaudeTimerResetter 與 ClaudeResumer，從工具列常駐版按一次刷新 · 刷新成功，而且不會閃出黑色主控台視窗（0.3.2 的修正）
- [ ] 2026-12-01 · 額度用完時的提示 · 等到某次真的額度用完時看一次 `scripts\test.bat --force` · 結束碼 1、訊息以「呼叫失敗（額度用完 / 逾時 / 模型錯誤 / 超過單次上限 …）」開頭，不會當掉

## 測過了
