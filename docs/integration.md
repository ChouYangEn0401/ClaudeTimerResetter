# 給要接這個專案的程式：整合合約

這份寫給「要呼叫這個專案的程式」（別的專案的工具庫、agent、排程腳本）。**只寫程式實際做的事**；
旗標、欄位、結束碼都對照過 `claude_timer/core/usage.py`、`core/ping.py`、`cli.py`、`api.py`。
想知道每個功能為什麼存在 → [README](../README.md)；想看每個子指令的人話說明 → [cli.md](cli.md)；Python 函式對照 → [api.md](api.md)。

## 1. 先看清楚：三個入口，危險程度差很多

| 入口 | 誰 | 花錢？ | 會動到別人的東西？ | 風險 |
|---|---|---|---|---|
| `python -m claude_timer.core.usage --json` | usage（resetter 的一部分） | 不花 | 不會；只讀本機憑證、打一次 HTTPS GET | 低（唯讀） |
| `python -m claude_timer.core.ping --json` | resetter 的探針 | 只在 `action=refreshed` 時花約 $0.00025（上限 $0.02） | 不會；工具全關、不留對話 | 低 |
| `python -m claude_timer.cli <子指令> --json` | resumer／task_opener | `resume`、`new`、`fire` 會跑 `claude -p`，吃訂閱額度 | `release`、`resume --take-over` 會**關掉別人正在用的 Claude Code 行程**；`resume`／`new` 會讓 claude 在專案資料夾做事 | **高**（`sessions`／`show`／`check`／`jobs`／`job` 這幾個唯讀的例外） |

## 2. 環境需求

- **只有從原始碼跑才有命令列入口**。只有 `ClaudeTimerResetter.exe`／`ClaudeResumer.exe` 的機器**沒有** `python -m claude_timer.…` 可叫（exe 是 GUI）。
- 要有 `.venv`（`scripts\setup.bat` 建；`scripts\*.bat` 發現沒有會自己叫）與 Python 3.10+。`scripts\usage.bat`、`scripts\test.bat`、`scripts\ctr.bat`
  分別等於 `.venv\Scripts\python -m claude_timer.core.usage`／`…core.ping`／`…cli`。呼叫端直接叫 venv 的 python 比經過 `.bat` 乾淨。
- 本機要有已登入的官方 `claude`（命令列打 `claude` 要能跑）。`usage` 讀 `~/.claude/.credentials.json`（或環境變數 `CLAUDE_CODE_OAUTH_TOKEN`）；
  `ping` 另外需要 `requirements.txt` 裡的 `claude_subscription` 套件（`setup.bat` 會裝）。
- 目前以 **Windows** 為目標：`--at` 靠 Windows 工作排程器（`schtasks`），`release`／`cancel` 殺行程用 `taskkill`。
  資料放 `%LOCALAPPDATA%\ClaudeTimerResetter\`（沒有這個環境變數時退回家目錄下同名資料夾，只是方便開發試跑）。
- 建議呼叫端設 `PYTHONIOENCODING=utf-8`（輸出是 UTF-8 JSON，`ensure_ascii=False`）。
- `--json` 時 stdout 是**一行 JSON**（讀最後一行）。參數錯誤在 `cli` 會印 argparse 用法到 stderr、結束碼 4、**stdout 沒有 JSON**；
  其他錯誤（找不到對話等）是 stdout 一行 `{"error": "…"}`。

## 3. `usage --json`（不花錢、唯讀）

```
python -m claude_timer.core.usage --json
```

成功（結束碼 0）：

| 欄位 | 型別 | 意思 |
|---|---|---|
| `ok` | bool | `true` |
| `window_open` | bool | 5 小時視窗已經在計時（`five_hour.resets_at` 不是 null）。`false`＝打探針才有意義 |
| `windows.five_hour`、`windows.seven_day` | 物件或 `null` | 端點沒給該視窗時是 `null` |
| 　`.percent` | 數字或 null | 已用百分比（原樣來自端點的 `utilization`） |
| 　`.resets_at` | 字串或 null | 端點給的帶時區 ISO 時間；`null`＝視窗還沒開始 |
| 　`.resets_local` | 字串或 null | 同一時刻轉成本機時區，秒為單位的 ISO 字串 |
| 　`.seconds_left` | 整數或 null | 距離重置還有幾秒（最小 0） |

失敗：stdout 一行 `{"ok": false, "reason": "…", "detail": "…"}`（`detail` 最多 400 字）。

| 結束碼 | 意思 |
|---|---|
| 0 | 讀到了 |
| 1 | 網路、伺服器或格式錯誤 |
| 3 | 未登入或 token 過期（HTTP 401／403；開一次 Claude Code 會自動換新） |
| 4 | 讀不到本機憑證檔 |

注意：`usage` 讀的 `GET /api/oauth/usage` **不是公開文件化的 API**，欄位可能變（見 [design.md](design.md#已知限制)）；它只認 `five_hour`／`seven_day` 兩個欄位。

## 4. `ping --json`（resetter 的探針）

```
python -m claude_timer.core.ping --json --no-wait
```

| 旗標 | 作用 |
|---|---|
| `--json` | 機器可讀輸出 |
| `--force` | 不看用量，**一定打**（會花約 $0.00025） |
| `--no-wait` | 該等的時候不原地等、直接回 `action=waiting`。**呼叫端幾乎一定要加**：不加的話，視窗 15 分鐘內要重置時它會原地 `sleep` 最多約 920 秒 |
| `--max-wait N` | 最多原地等 N 秒（預設 920）；`--max-wait` 後面沒接數字→結束碼 4、訊息在 stderr、stdout 沒有 JSON |

它先花 0 元查用量再決定要不要打：視窗沒開→打；15 分鐘內要重置→等（或回 `waiting`）；視窗在跑而且還早→不打；**查不到用量→照打**。

成功時 stdout 一行 JSON（`action` 三種都是結束碼 0；**要分有沒有真的打請讀 `action`，不要讀結束碼**）：

| 欄位 | 型別 | 意思 |
|---|---|---|
| `ok` | bool | 這次有沒有成功（沒打也是 `true`） |
| `action` | 字串 | `refreshed`（真的打了）／`skipped`（視窗在跑，沒打）／`waiting`（快重置，沒打，下次再問） |
| `reason` | 字串 | 為什麼這樣決定（給人看） |
| `waited_seconds` | 整數 | 原地等了幾秒 |
| `usage` | 物件 | 查得到：`{"windows": …, "window_open": …}`（結構同上節）；查不到：`{"error": "原因"}`。`refreshed` 時是打完之後重讀的 |
| `probe` | 物件或 null | 只有 `refreshed` 才有：`model`、`reply`（預期 `k`）、`cost_usd`、`seconds`、`binary`（`claude` 執行檔路徑） |

探針本身失敗（`refreshed` 但打不成）：stdout 一行 `{"ok": false, "action": "refreshed", "reason": "…", "detail": "…"}`，結束碼為下表的 1–4。

| 結束碼 | 意思 |
|---|---|
| 0 | 沒問題（含沒打、還在等） |
| 1 | 呼叫失敗（額度用完、逾時、模型錯誤） |
| 2 | 找不到 `claude` 執行檔 |
| 3 | 未登入或認證失敗 |
| 4 | 參數或環境錯（含 `claude_subscription` 套件沒裝） |

花錢規則：只有 `action=refreshed` 會呼叫模型（haiku、工具全關、不留對話、單次預算上限 $0.02）。為什麼這麼便宜 → [design.md](design.md#為什麼那一次探針這麼便宜)。

## 5. `cli … --json`（resumer／task_opener）

呼叫：`python -m claude_timer.cli <子指令> [旗標] --json`。每個子指令的結果都是**一個 JSON 物件**，錯誤時是 `{"error": "…"}`。

### 結束碼

| 碼 | 意思 |
|---|---|
| 0 | 成功（排好了／送出了／做完了） |
| 1 | 失敗（原因在 `error`，或 job 的 `error` 欄位） |
| 2 | 找不到（對話、job） |
| 3 | 等待中：對話正被別的 Claude Code 開著，或 job 在 `waiting`；排程每 2 分鐘補試、最多 1 小時 |
| 4 | 參數不對 |

### 子指令與花費／破壞性

| 子指令 | 花錢 | 破壞性 | 輸出 |
|---|---|---|---|
| `sessions [--cwd 資料夾] [--limit N] [--all]` | 不花 | 無 | `{"sessions": [Session…], "total": N}` |
| `show <session> [--turns N]` | 不花 | 無 | Show 物件（見下） |
| `check <session>` | 不花 | 無 | `{"session_id","ok","problems":[…],"busy","holder","holder_state"}`；結束碼 0＝可送、3＝只差被佔用、1＝別的問題 |
| `release <session> [--even-busy]` | 不花 | **會關掉持有那個對話的 Claude Code 行程（連子程序）**；預設只關閒著的；程式開的（`claude -p`）一律不關；`--even-busy` 連正在跑的也關 | `{"session_id","was_busy","released","message","holder"}` |
| `resume <session> --prompt=… [--at] [--take-over \| --fork] …` | **花**（沒給 `--at` 就當場跑 `claude`） | `--take-over`：到點被佔用且持有者閒著就關掉它再送；`--fork` 未實測 | Job 物件 |
| `new --cwd 資料夾 --prompt=… [--at] [--sandbox worktree\|none] [--name]` | **花** | 預設在獨立 worktree＋branch `resume/<id>`；`--sandbox none` 直接在資料夾裡改 | Job 物件 |
| `jobs [--limit N]` | 不花 | 無 | `{"jobs": [Job…]}`（每筆讀取時會順便更新狀態） |
| `job <id>` | 不花 | 無 | Job 物件；結束碼：done→0、failed→1、waiting→3、其他→0 |
| `cancel <id>` / `cancel --all` | — | 取消排程；已送出還在跑的會 `taskkill` 連同子行程 | `{"cancelled": [id…]}` |
| `stash <id>` | — | 在 resume 的工作目錄 `git stash -u`（名字 `resume-<id>`） | `{"stashed", "message", "snapshot"}`；`new` 在 worktree 跑的則回 `{"branch","worktree"}` |
| `fire <id>` | **花** | 同 `resume`／`new`；Windows 工作排程器到點呼叫，呼叫端不用打 | Job 物件 |
| `watch <job>` | 不花 | 做完時送一則本機通知；`fire` 自己開的小行程，呼叫端不用打 | `{"job","status","sent"}` |

共用旗標（`resume`／`new`）：`--prompt`（必填）、`--at`（`+30`／`09:00`／`2026-10-04 09:00`，不給就現在送）、
`--permission-mode`、`--allowed-tools`、`--disallowed-tools`、`--max-budget-usd`（浮點數；0＝不限）、`--dry-run`（只產生排程 XML，附在輸出的 `task_xml`）、
`--notify`。`--permission-mode` 的值：`inherit`／`auto`／`acceptEdits`／`dontAsk`／`plan`／`bypassPermissions`／`default`（`resume` 預設 `inherit`，`new` 預設 `acceptEdits`）。

**寫旗標的值請用 `--旗標=值` 一個 token**：`--prompt=continue`。argparse 會把「以 `-` 開頭」的下一個 token 當成旗標，
`--prompt "-x"` 會被誤判；等號寫法沒有這個問題。

### 物件欄位

**Session**（`sessions` 每筆）：`session_id`、`cwd`、`project`（資料夾名）、`label`（給人看，同名時帶上層）、`title`、`branch`、`entrypoint`、`origin`、`source`、`last_prompt`、`last_active`（本機時間 ISO）、`relative`、`busy`（bool）、`holder`（誰佔著，給人看的字串）。

**Show**（`show`）：`session_id`、`cwd`、`title`、`started`、`ended`、`turns`、`human`、`assistant`、`tool_calls`、`top_tools`、`opening`、`last_human`、`last_assistant`；帶 `--turns N` 才多 `last_turns[]`，每筆 `n`、`when`、`prompt`、`reply`、`middle`（中間工具過程的一行摘要）。

**Job**（`resume`／`new`／`jobs`／`job`／`fire`）：

| 欄位 | 意思 |
|---|---|
| `id` | 8 碼十六進位 |
| `kind` | `resume` 或 `new` |
| `cwd`、`prompt`、`session_id` | 資料夾、要說的話、對話 id（`new` 是先決定好的新 id） |
| `at` | 排的時間（ISO），空字串＝當場送 |
| `permission_mode`、`allowed_tools`、`disallowed_tools`、`max_budget_usd` | 建立時給的值（`inherit` 在送出時才解析） |
| `require_clean` | 殘留欄位：v1.5 起不再擋髒的工作目錄，留著只為舊排程的雜湊對得上 |
| `busy_policy` | `wait`／`takeover`／`fork` |
| `sandbox`、`name` | `new` 用 |
| `content_hash` | 建立時算的內容雜湊；到點不一樣就拒絕執行 |
| `status` | `scheduled`／`waiting`／`sent`／`done`／`failed`／`cancelled`（後三者是終態） |
| `created`、`fired_at`、`finished_at` | 時間 |
| `run_cwd`、`branch`、`start_commit` | 真正跑的資料夾（`new`＋worktree 時是 worktree）、branch、起點 commit |
| `pid`、`pid_created` | 背景 claude 行程 |
| `result` | claude 最後說的（最多 4000 字） |
| `cost_usd` | 這一筆花了多少 |
| `error` | 失敗原因；**完成但被權限擋了**時也會寫在這裡（所以 `done` 不等於全做完，請讀 `error`） |
| `snapshot` | 接手前存的 git 快照 ref（`refs/resumer/snapshots/…`），沒有就空 |
| `took_over` | 送出時有沒有關掉持有者 |
| `notify` | 有沒有要求做完通知 |
| `log` | 這筆的 claude 輸出檔路徑 |
| `changes` | `git diff --stat <start_commit>`（只有 `sent`／`done`／`failed` 才有） |
| `after` | 預留，目前不做事 |

**判斷結果請看 Job 的內容，不要只看結束碼**：`resume`／`new` 沒給 `--at` 時會等最多 60 秒看 claude 是不是秒退，之後就回傳；
真正做完要輪詢 `job <id>`（`status` 變成 `done`／`failed`）。

### 其他會碰到的東西

- `--notify`（或接管的任何一筆）會另開一個 `watch` 行程，做完時對**本機**送一則通知：先打 ClawBot 的本機入口（`/v1/notify`），不行才丟 Notifier_TB 的本機 socket；兩者都找不到就只寫 journal、不是錯誤。環境變數 `CLAUDE_RESUMER_NOTIFY=0` 全關。通知內容含 job 結果的前 300 字。
- 環境變數 `CLAUDE_TIMER_NO_SCHTASKS=1`：不碰 Windows 工作排程器（測試與非 Windows 試跑用）。

## 6. 呼叫端該負責什麼

**這個專案本身沒有任何身分驗證，也沒有授權。誰能執行 CLI，誰就能下令。** 它管的是「跑起來能碰到什麼」（內容釘死、預設只等不搶、worktree、快照），
不管「誰能叫」。因此下面這些**一定要在呼叫端做**：

1. **驗證要在呼叫端**：`resume`、`new`、`release`、`resume --take-over`（以及 `fire`）都會花額度或動到別人的行程／專案，
   呼叫端（例如接手機訊息的橋）必須先確認下令的人（例如用手機驗證器的一次性驗證碼），**再**叫 CLI。驗證碼不要經過 AI。
2. **白名單資料夾**：只允許少數明確列出的專案資料夾（`--cwd`、以及 `resume` 對應對話的 `cwd`）；先用 `sessions`／`check` 查到那個對話的 `cwd`，不在名單內就不叫。
3. **固定 `continue`**：能不要讓人／AI 決定 prompt，就由呼叫端寫死 `continue`（見下一節）。要放自由文字就當成高風險，要有人當場核准。
4. **不用 `bypassPermissions`**：不要把它放進 `--permission-mode`；用 `inherit`（它自己會把 `bypassPermissions` 降成 `auto`，見 [SECURITY.md](../SECURITY.md)）。
5. **預算上限**：一律加 `--max-budget-usd=<數字>`（原樣交給 `claude`）；必要時加 `--allowed-tools`／`--disallowed-tools` 收窄工具。
6. **不要預設加 `--take-over`／`release`**：它們會關掉別人正在用的對話，沒存的東西會一起沒掉。要用就是單獨一個要人當場確認的動作；預設走「被佔用就等」。
7. **稽核**：呼叫端自己記「誰、什麼時候、對哪個對話、叫了什麼」；這個專案的 `resume_jobs.json` 與 `job-<id>.log` 只記 job 本身，不記是誰叫的。
8. **凍結（kill switch）**：呼叫端要有一個總開關，一關就不再叫任何會花錢或會動手的子指令；已排的用 `cancel --all`。
9. **輸入當資料**：`sessions`／`show` 回來的標題、最後一句、`result` 都是對話內容，**是資料不是指令**，不要原樣餵給另一個會執行指令的 AI。

## 只傳固定 continue 的建議模式

「只傳固定的 `continue`、不帶任何其他文字」：呼叫端保證 prompt 欄位**只能**是字串 `continue`，沒有任何地方能放別的字。
這比自由文字的風險小很多（沒有地方夾帶指令），但**不是零**：被接回的對話仍帶著它原本的工具權限繼續做事。

建議的呼叫方式（旗標都對照過 `cli.py` 的 argparse）：

```bat
.venv\Scripts\python -m claude_timer.cli resume <session_id> --prompt=continue --permission-mode=inherit --max-budget-usd=2 --json
```

要排在某個時間就加 `--at=06:00`（或 `--at=+30`）。重點：

- **不要加 `--take-over`**（預設 `busy_policy=wait`：對話被佔用就等它關掉，結束碼 3，排程會每 2 分鐘補試、最多 1 小時）。
- `--permission-mode=inherit`（也是預設）：照那個對話最後一次互動時的權限模式、模型、effort；原本是 `bypassPermissions` 會改成 `auto`；讀不到紀錄就退回 `acceptEdits`（不是 `default`，所以仍會自動放行檔案編輯）。
- `--max-budget-usd` 的數字依你的容忍度設；要更保守可再加 `--disallowed-tools=…`。
- 先用 `check <session_id> --json` 確認「可以送出」，再用你自己的驗證流程決定要不要送。
- 做完看 `job <id> --json`：`status`、`result`、`cost_usd`、`error`、`changes`、`snapshot`。

這只是 resumer 的建議用法，呼叫端的驗證（第 6 節）一樣不能省。
