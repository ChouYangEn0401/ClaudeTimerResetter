# ClaudeTimerResetter

給 Claude Code **訂閱用戶**的一組小工具，Windows 為主。它們都只做一件很窄的事：
把「5 小時額度視窗」這個你控制不了的時鐘，變成你排得動的東西。

> 為什麼需要：Claude 的額度是 5 小時一個視窗，而且倒數是從「第一次呼叫」那一刻才開始，不是整點對齊。
> 重度工作常常 2~3 小時就把額度用完，然後撞牆乾等，偏偏卡在最需要它的時候。
> 這個專案做兩件事：**在你開始重度工作之前，先花不到 $0.001 把時鐘催起來**；
> **被額度卡住的對話，在重置那一刻自動接回去**。

## 三個功能

| 功能 | 做什麼 | 解決什麼問題 | 危險程度 | 入口 |
|---|---|---|---|---|
| **resetter**（附帶 **usage**） | 時間到時先查用量，視窗還沒開才打**一次最便宜的探針**（約 $0.00025、約 4 秒），把重置時鐘提早啟動；**usage** 只是讀出用掉多少、幾點重置（純 HTTPS GET，不花錢、唯讀） | 工作到一半額度用完、只能乾等；token 的節奏被重置時間打斷 | **低**：探針工具全關、不留對話、單次預算上限 $0.02；usage 完全唯讀 | `ClaudeTimerResetter.exe`；命令列 `scripts\test.bat`（探針）、`scripts\usage.bat`（用量） |
| **resumer** | 把之前跑到一半的對話**接回**（continue），或在送出時帶一段話；可排時間、可設「被佔用時等／接管／分支」 | 對話被 session limit 卡住，要守在電腦前等它恢復 | **高**：直接操作 claude；送出的內容可能被夾帶指令（prompt injection），對話帶著**原本的工具權限**在背景繼續做事；`--take-over`／`release` 還會關掉別人正在用的行程 | `ClaudeResumer.exe`；命令列 `scripts\ctr.bat resume …` |
| **task_opener** | 用 CLI 的 `new` 在專案裡開一個**全新的對話**做新任務（`claude -p`，預設在獨立的 git worktree＋branch，你的工作目錄不被動到） | 想讓別的程式／agent 在某個時間點在專案上動工，而不是人在電腦前 | **高（同 resumer）**：新對話的提示詞由呼叫端決定，等於任何能叫 CLI 的人都能讓 claude 在你的專案資料夾做事 | `scripts\ctr.bat new --cwd … --prompt …`（只有命令列，沒有視窗） |

**更低風險的特例：只傳固定的 `continue`。** resumer 的接續如果由呼叫端保證「只傳固定的 `continue`、不帶任何其他文字」，
就沒有地方可以夾帶指令，風險小很多——但**不是零**：對話仍會帶著它原本的工具權限繼續做事。
建議搭配 `--permission-mode=inherit`（不沿用 `bypassPermissions`）、預算上限、不加 `--take-over`；
寫法見 [docs/integration.md](docs/integration.md#只傳固定-continue-的建議模式)。

三個功能是**獨立的**：resetter 與 resumer 是兩支 exe，各自使用、沒有先後關係、不需要都裝；
task_opener 是 resumer 命令列版的一個子指令。為什麼分成兩支而不是一個工具兩個分頁 → [docs/design.md](docs/design.md)。

目前版本 **v1.5.2**（單一來源是 `claude_timer/__init__.py` 的 `__version__`；更動見 [CHANGELOG.md](CHANGELOG.md)）。

---

## 應用範例

**1. 早上上班前先把時鐘催起來。** 你八點坐到位子、預計十點就會把額度用光。
在 resetter 設 `daily_times = 06:00, 11:00, 16:00`（提前量自己抓：意思是「預估到這時額度差不多要用完了，該催下一輪」，
不是「這時才開始工作」）。你一坐下，視窗早就在跑；用到見底時，下一輪重置剛好接上。每次只花約 $0.00025，而且視窗已經在跑時它**不會打**。
細節 → [docs/resetter.md](docs/resetter.md)。

**2. 被 session limit 卡住的對話，在重置時間接回去。** Claude 告訴你「17:00 重置」。
開 `ClaudeResumer.exe` 挑那個對話、填 17:00，或命令列：

```bat
scripts\ctr.bat sessions --cwd C:\path\to\project
scripts\ctr.bat resume <session> --prompt=continue --at 17:00
scripts\ctr.bat job <id>          :: 做完沒、最後說了什麼、花多少、改了什麼
```

對話不能同時開在別處（VSCode 開著會被佔用）；被佔用時預設只等不搶。細節 → [docs/resumer.md](docs/resumer.md)。

**3. 給別的程式或 agent 呼叫。** 一律加 `--json`、讀 stdout 最後一行、看結束碼。例如先看還剩多久再決定要不要排：

```bat
.venv\Scripts\python -m claude_timer.core.usage --json
.venv\Scripts\python -m claude_timer.cli resume <session> --prompt=continue --permission-mode=inherit --max-budget-usd=2 --at +30 --json
```

每個輸出欄位、結束碼、哪些會花錢、哪些會關別人的行程，以及**呼叫端必須自己做的驗證** → [docs/integration.md](docs/integration.md)。
Python 程式可直接 `from claude_timer import api` → [docs/api.md](docs/api.md)。

---

## 先決條件

那台電腦要先裝好官方 **Claude Code CLI 並登入過**（命令列打 `claude` 要能跑）。
這一步本專案管不到，只能偵測、不能取代。

其餘：Windows 10/11。用 exe 的話**不需要裝 Python**；要從原始碼跑才需要 Python 3.10+。

---

## 五分鐘上手

### 只想用 → 拿 exe

```bat
git clone https://github.com/ChouYangEn0401/ClaudeTimerResetter.git
cd ClaudeTimerResetter
scripts\build.bat
```

跑完 `dist\` 裡會有兩個檔案，複製到任何一台 Windows 都能雙擊執行：

- `ClaudeTimerResetter.exe` — 雙擊開主控台，設定排程規則後按「安裝／更新設定」。
  之後它會在背景自動跑，**不用開著視窗**。詳見 [docs/resetter.md](docs/resetter.md)
- `ClaudeResumer.exe` — 被卡住的當下雙擊打開，挑對話、填時間、加入佇列。
  用完關掉，不常駐、不需要安裝。詳見 [docs/resumer.md](docs/resumer.md)

只想單獨建其中一支、用雙擊就好，不想打指令：`scripts\build-resetter.bat`、
`scripts\build-resumer.bat`。

### 想改程式 → 從原始碼跑

```bat
scripts\setup.bat                          :: 只需跑一次：建 .venv、裝相依
.venv\Scripts\python resetter.py           :: 開 resetter 主控台
.venv\Scripts\python resumer.py            :: 開 resumer
```

另外兩個命令列工具（不需要 GUI）：

```bat
scripts\usage.bat        :: 現在用掉多少額度、幾點重置。一定不花錢（純 HTTPS GET，不經過模型）
scripts\test.bat         :: 該刷新就刷新一次，不該刷新就不打。跟排程走完全同一條路
```

`scripts\` 底下的 `.bat` 發現沒有 `.venv` 都會自己叫 `setup.bat`，第一次直接跑也行。
參數與結束碼見 [docs/resetter.md](docs/resetter.md#命令列工具)。

---

## 文件

| 想知道 | 看這裡 |
|---|---|
| 排程規則怎麼設？兩種背景執行方式差在哪？怎麼解除安裝？ | [docs/resetter.md](docs/resetter.md) |
| 怎麼排一筆接續？為什麼「對話不能開著」？權限模式選哪個？ | [docs/resumer.md](docs/resumer.md) |
| 每一顆按鈕在哪個函式？Python 怎麼叫？ | [docs/api.md](docs/api.md) |
| 要寫程式接這個專案？輸出欄位、結束碼、誰負責驗證？ | [docs/integration.md](docs/integration.md) |
| 命令列版每個子指令與旗標？ | [docs/cli.md](docs/cli.md) |
| 資安問題怎麼回報？風險在哪？ | [SECURITY.md](SECURITY.md) |
| 怎麼建 exe、發佈、改程式？ | [docs/build.md](docs/build.md) |
| 為什麼是兩支工具？為什麼這麼便宜（$0.00025）？當初踩過哪些坑？ | [docs/design.md](docs/design.md) |

---

## 專案結構

```
resetter.py / resumer.py     兩支 exe 的進入點（只做轉接，實作在套件裡）
claude_timer/
  core/       不帶畫面的核心：usage（查用量）、ping（探針）、rules（排程規則）、
              scheduler（Windows 工作排程器）、autostart（開機捷徑）、procs（pid 還是不是當初那個行程）
  ui/         兩個 GUI 共用的外觀：theme（配色字級）、scroll（可捲動版面）
  resetter/   app（主控台 GUI）、service（安裝與 tick）、tray（工具列常駐）
  resumer/    app（主視窗）、sessions（對話清單、來源、誰正開著）、transcript（對話分輪）、
              viewer（內容預覽）、tasks（一筆接續任務）、jobs（CLI 的排程紀錄）、launch（送出）
  cli.py      ClaudeResumer 命令列版（docs/cli.md）
  api.py      同一套功能的 Python API（docs/api.md）
packaging/    兩份手寫的 PyInstaller spec（進版控，理由見 docs/build.md）
docs/         說明文件
scripts/      setup / test / usage / build（含雙擊用的 build-resetter / build-resumer）
```

設定與紀錄統一放 `%LOCALAPPDATA%\ClaudeTimerResetter\`（規則、狀態、執行紀錄），
不放在 exe 旁邊——exe 可能被放在會被清掉的位置。

---

## 注意

`.bat` 檔請保持**純 ASCII**。cmd.exe 用 OEM codepage（繁中機器是 cp950）讀 `.bat`，
寫中文進去會讓整個腳本解析錯亂（實測踩過）。中文說明放在這份 README、`docs/` 與
Python 原始碼裡就好。

---

## 授權

[MIT](LICENSE)。著作權人 ClaudeTimerResetter contributors，2026。
