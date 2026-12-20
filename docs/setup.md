# Setup guide: run VIN-AI from source

This guide sets up VIN-AI, the AI agent that finds OEM part numbers in VinSearch online, on a Windows PC.
If you have the ready-to-run **VIN-AI.exe**, you don't need any of this: follow its `QUICK START.txt`.

## Requirements

- Windows 10 or 11 and Google Chrome.
- Python 3.11 or newer ([python.org](https://www.python.org/downloads/)). Tick "Add python.exe to PATH" when
  you install it.
- A Gemini API key from [aistudio.google.com/apikey](https://aistudio.google.com/apikey), with billing turned
  on. The free tier is too slow for this.
- A VinSearch subscription.
- For the board: an Asana account and a token (see [asana.md](asana.md)).

## Install (once)

```powershell
git clone https://github.com/YOUR-GITHUB-USERNAME/vin-ai-for-vinsearch.git
cd vin-ai-for-vinsearch
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env
notepad .env        # paste your GEMINI_API_KEY (and the Asana values, if you use Asana)
```

No browser download is needed: the agent uses your installed Chrome.

## Before each session

1. **Open the agent's Chrome.** Double-click `start_chrome.bat`, or press **Open Chrome** in the app. It opens
   a separate Chrome window with its own profile. Only programs on this PC can connect to it (port 9222 on
   127.0.0.1).
2. **Log in.** In that window, log in to VinSearch and open the remote desktop with the brand tiles. VinSearch
   does not keep the login when Chrome closes, so you log in each time you open this window.
3. **Leave the window open.**
   - Other windows may cover it.
   - Don't minimize it: the agent restores it, but loses about 10 seconds each time.
   - Don't use the mouse or keyboard in it while the agent works. Working in other windows is fine.
4. **Check that everything is ready:**
   ```powershell
   .\.venv\Scripts\python.exe run_demo.py --check
   ```

## The desktop app

```powershell
.\.venv\Scripts\pythonw.exe app.py
```

| Part | What it does |
|---|---|
| **1 VinSearch window** | **Open Chrome / Close Chrome**: the agent's own Chrome. Green when a VinSearch tab is open in it |
| **2 Asana agent** | **Start / Stop** the Asana loop. **Look now** checks for new cards at once. Stop takes effect after the current step; a card stopped half-way is left for next time |
| **Settings** | Gemini API key, Asana token, the board's link, minutes between checks. **Advanced**: model and column names |
| **Activity** | Everything the agent writes. **Check setup** tests Chrome, the Gemini key and Asana |

From source the app keeps its settings in `.env` in the project folder. Set `VIN_AI_HOME` to use another
folder. Only one copy of the app can run at a time, because two agents must never share a VinSearch window.

## The command line

```powershell
.\.venv\Scripts\python.exe run_demo.py --list                                # the cards in the sample file
.\.venv\Scripts\python.exe run_demo.py --cases 4                             # one card from it
.\.venv\Scripts\python.exe run_demo.py --input my_cards.txt --all            # your own file
.\.venv\Scripts\python.exe run_demo.py --asana --list                        # cards waiting in Asana
.\.venv\Scripts\python.exe run_demo.py --asana --all --dry-run               # run, but change nothing in Asana
.\.venv\Scripts\python.exe run_demo.py --asana --watch 5                     # keep going, check every 5 minutes
```

The sample file is `examples/sample_cases.txt`. Its VINs and codes are made up, so the score will not match.
Use it to see the format.

Each run creates `output/<date_time>/`:

- `cards.txt`: the cards with a `codigo` line under each part. It is the same text that goes on the Asana card.
- `results.txt`: per card, the code, status, alternatives, the catalog path and the reason.
- `summary.txt`: when the file has expected codes, how many matched.
- `screenshots/`: the screen at the moment each code was reported.
- `run.log`: every step the agent took, including its reasoning.

## Settings (`.env`)

| Variable | Default | Meaning |
|---|---|---|
| `GEMINI_API_KEY` | (required) | Your Gemini key |
| `VIN_AGENT_MODEL` | `gemini-3.8-flash` | Gemini model with computer use |
| `THINKING_LEVEL` | `low` | How long the model thinks before each action (minimal, low, medium, high) |
| `CHROME_CDP_URL` | `http://127.0.0.1:9222` | Where the agent's Chrome listens |
| `EPC_URL_HINT` | `vinsearch` | Text in the URL of the VinSearch tab |
| `MAX_STEPS_PER_CASE` | `80` | Hard limit on actions per card |
| `WRAP_UP_AFTER_STEPS` | `55` | From this step the agent must give its best answer now (0 = off) |
| `TYPE_DELAY_MS` | `120` | Pause between typed characters (the remote desktop can reorder fast keys) |
| `SETTLE_SECONDS` | `1.5` | Wait after each action before the next screenshot |
| `AUTO_LANGUAGE_OK` | `1` | Press OK on the catalog language dialog without a Gemini step |
| `AUTO_KEYBOARD_EN` | `1` | Switch the remote keyboard from RU to EN before typing |
| `WATCH_MINUTES` | `5` | Minutes between checks for new cards (the app's Start) |
| `ASANA_TOKEN` | | Asana personal access token ([asana.md](asana.md)) |
| `ASANA_PROJECT_GID` | | The board: the number after `/project/` in its URL |
| `ASANA_COLUMN_TODO` | `Pendientes` | Column the agent takes cards from |
| `ASANA_COLUMN_FOUND` | `Encontrados` | Every part has a code |
| `ASANA_COLUMN_PARTIAL` | `+- / Encontrados` | Some parts found, or a DUDA |
| `ASANA_COLUMN_NOT_FOUND` | `No encontrados` | No part found, or the VIN is invalid |

## Build VIN-AI.exe

```powershell
.\.venv\Scripts\python.exe -m pip install pyinstaller
build_exe.bat
```

This makes `dist\VIN-AI.exe`, one file of about 80 MB that needs only Chrome on the target PC. It keeps its
settings, results and Chrome profile in `%LOCALAPPDATA%\VIN-AI`, so a newer .exe keeps them. The .exe is not
signed, so Windows SmartScreen may warn the first time ("More info", then "Run anyway").

## While it runs: the "VIN agent needs you" window

Look at the VinSearch window before you answer.

- **Gemini's safety check wants a person to confirm a click.** Google requires a person to answer these, and the
  agent never answers for you. If the action is harmless, click **Yes**. **No** stops that card.
- **A catalog says the session ended.** Sign out of VinSearch in the agent's window, log back in, open the
  remote desktop, then click **Yes** to retry.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `Could not reach Chrome` | Open the agent's Chrome with `start_chrome.bat` or the app's Open Chrome, and leave it open |
| `--check` says VinSearch is not open | Log in to VinSearch in the agent's Chrome and open the remote desktop |
| A typed VIN comes out in Cyrillic | The remote keyboard is on RU. `AUTO_KEYBOARD_EN=1` switches it; check that the EN/RU label is visible |
| The agent is slow | Don't minimize the agent's Chrome. Check that your Gemini key has billing on |
| Gemini says the key is not valid | Copy it again from aistudio.google.com/apikey |
