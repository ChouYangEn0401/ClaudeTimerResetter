# 資安說明與回報

## 怎麼回報資安問題

請用 GitHub 的 **Private vulnerability reporting**（repo 的 Security 分頁 → Report a vulnerability）私下回報。
如果那個功能沒開，就開一個 issue，**只寫「我想私下回報一個資安問題」**，不要在 issue 裡貼細節、
金鑰、token 或可被直接利用的步驟，等維護者回應後再改走私下管道。

回報時請不要附真的 token、憑證檔內容或你的對話內容；用假資料重現。

## 這個專案的風險在哪

這個專案的 resumer／task_opener 本質上是**替你在背景操作 `claude`**。使用前請先理解：

| 風險 | 說明 |
|---|---|
| **Prompt injection** | `resume --prompt`、`new --prompt` 送出的內容會變成 claude 的指令。如果這段文字來自不可信的來源（訊息、網頁、別的 AI 的輸出），它可能被夾帶指令。**只傳固定的 `continue`** 能大幅降低這個風險，但不是零：被接回的對話仍帶著它原本的工具權限繼續做事。 |
| **背景無人看守** | 排程到點時沒有人在螢幕前，沒有人能回答問題或按核准。被權限擋住的工具會直接被拒、被允許的工具會直接執行。`job <id>` 的 `error` 欄位會記下「被擋了幾種」，請看結果、不要只看結束碼。 |
| **`claude -p` 的權限規則不是沙箱** | `--permission-mode`、`--allowed-tools`、`--disallowed-tools` 是 Claude Code 的權限規則，能降低誤傷，但**不是**作業系統層級的隔離。允許 shell 指令就等於允許那些指令能做的一切。`new` 預設在獨立的 git worktree 跑，那是為了不弄亂你的工作目錄，也**不是**安全邊界。 |
| **會關掉別人的行程** | `release` 與 `resume --take-over` 會結束正在持有該對話的 Claude Code 行程（連子程序），沒存的東西會一起沒掉。預設只等不搶；到點的接管不關正在跑的、不關程式開的（`claude -p`）。 |
| **沒有身分驗證** | 這個專案本身**不驗證誰在下令**：誰能執行 CLI／Python API，誰就能叫它。驗證（例如手機驗證器）、白名單資料夾、稽核、預算上限必須由呼叫端負責，見 [docs/integration.md](docs/integration.md#6-呼叫端該負責什麼)。 |
| **本機憑證** | 查用量（`usage`、以及探針前的用量檢查）會讀 `~/.claude/.credentials.json` 裡的訂閱 OAuth access token（或環境變數 `CLAUDE_CODE_OAUTH_TOKEN`），只拿來對 Anthropic 的用量端點做一次 HTTPS GET。token **只在本機使用**，不寫進紀錄、不傳給別的服務。 |
| **本機通知** | `--notify` 或接管時，做完會對**本機**的通知入口（ClawBot 的本機 HTTP、或 Notifier_TB 的本機 socket）送一則含結果前 300 字的文字；找不到就不送。可用環境變數 `CLAUDE_RESUMER_NOTIFY=0` 全關。 |
| **紀錄會留在本機** | job 內容（含你下的 prompt）與 claude 輸出存在 `%LOCALAPPDATA%\ClaudeTimerResetter\`（`resume_jobs.json`、`job-<id>.log`）。prompt 也會出現在 `claude` 行程的命令列參數裡。不要把機密寫進 prompt。 |

## `inherit` 不沿用 `bypassPermissions`

`resume` 預設 `--permission-mode=inherit`：照那個對話最後一次**互動**（VSCode 或終端機）時的權限模式、模型、effort 來接。
如果原本的模式是 `bypassPermissions`（什麼都不問），**不會沿用**：`claude_timer/resumer/inherit.py` 的
`NEVER_INHERIT = {"bypassPermissions": "auto"}` 會把它換成 `auto`（由分類器擋危險的動作），並在 log 寫一句原因。
讀不到對話紀錄、或紀錄裡沒有互動時的權限模式時，退回 `acceptEdits`（會自動放行檔案編輯，**不是**什麼都問）。

這只擋「靠沿用而來的 bypass」。如果呼叫端明確寫 `--permission-mode=bypassPermissions`，程式會照做——所以呼叫端不該把這個值放進白名單。
程式裡也沒有任何地方加 `--dangerously-skip-permissions`。

## 支援的版本

只維護最新版（見 [CHANGELOG.md](CHANGELOG.md)）。
