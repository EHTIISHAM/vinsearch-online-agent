# VIN-AI for VinSearch online: an AI agent that finds OEM part numbers by VIN

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)
![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D4)
![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB)

**VIN-AI** is an open-source AI agent that looks up **OEM part numbers in VinSearch online** for you.
Give it a vehicle's VIN and the part names, in Spanish or English. It opens the right electronic parts
catalogue (EPC) inside VinSearch, such as ETKA for Audi and Volkswagen, BMW, Toyota, Nissan, Hyundai, Kia,
Peugeot, Renault, Mercedes-Benz and more. It finds each part and writes the OEM code back to your Asana board.

*Leer en español: [README.es.md](README.es.md)*

> **Unofficial.** VIN-AI is not made by, affiliated with or endorsed by VinSearch. It works with your own
> VinSearch subscription, in your own browser. It never logs in for you and never stores your password.

---

## What it does

- **Reads the job.** It takes a card from Asana, or a line from a text file, with the vehicle, the VIN and
  one part per line, for example `FENDER DELANTERO RH` or `STOP TRASERO DERECHO`.
- **Opens the right catalog.** It picks the catalog from the VIN's manufacturer code and opens that brand's
  catalog in VinSearch. It enters the VIN, then reads the VIN back to check it before searching.
- **Finds each part.** It translates regional part names (Latin American Spanish, Peru first) into catalog
  terms, and checks left and right, front and rear, and model-year ranges.
- **Never guesses.** When more than one code fits the car, it marks the part **DUDA** (doubt) and lists the
  other options.
- **Writes the result back.** It writes `codigo …` under each part on the card, the way a person would, and
  moves the card to *Found*, *Partly found* or *Not found*.
- **Keeps proof.** It saves a screenshot and the catalog path for every code, so anyone can check it.

## Who it is for

Auto-parts shops, parts counters and workshops that use **VinSearch online** to look up genuine (OEM) part
numbers and spend hours a day doing it by hand. VIN-AI does the lookups while your team does other work.

## Get the ready-to-run app

The code here is free under the GPL-3.0 licence. Running it from source needs Python and a little setup (see
below).

**VIN-AI.exe** is the ready-to-run Windows app, available as a **monthly subscription**. It needs no Python and
no terminal. You get one window with Start and Stop buttons, plus updates when VinSearch or a catalog changes,
and setup help. To ask about it: **YOUR-EMAIL-OR-WEBSITE**

## Run it from source (free)

You need Windows 10 or 11, Google Chrome, Python 3.11 or newer, a Gemini API key
([aistudio.google.com/apikey](https://aistudio.google.com/apikey)) and a VinSearch subscription.

```powershell
git clone https://github.com/YOUR-GITHUB-USERNAME/vin-ai-for-vinsearch.git
cd vin-ai-for-vinsearch
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env
notepad .env                                   # paste your GEMINI_API_KEY
start_chrome.bat                               # log in to VinSearch in this window
.\.venv\Scripts\python.exe run_demo.py --check # Chrome, VinSearch tab, Gemini key, Asana
.\.venv\Scripts\pythonw.exe app.py             # the desktop app (or use run_demo.py, below)
```

The full guide is in [docs/setup.md](docs/setup.md). The Asana guide is in [docs/asana.md](docs/asana.md).

## How it works

VinSearch shows the manufacturer catalogs through a remote desktop (VMware Horizon) in the browser. That is
one streamed picture, with no buttons or text a program can read. So VIN-AI works like a person: it looks at
a screenshot, decides where to click or what to type, and looks again.

| Part | Role |
|---|---|
| **Gemini computer use** | Looks at the screen, clicks and types, translates part names, judges which row fits the car |
| **Playwright** | Passes the clicks and keystrokes to the VinSearch tab in your own Chrome |
| **Playbooks** (`vin_agent/knowledge/playbooks/`) | One per catalog type: where the VIN goes, how to navigate, which column holds the code |
| **Glossary** (`vin_agent/knowledge/glossary.md`) | Regional Spanish part names → catalog wording, and the usual wrong turns |
| **Asana connector** (`vin_agent/asana.py`) | Reads cards from a column, writes the codes back, moves the card |

More detail: [docs/how-it-works.md](docs/how-it-works.md).

## Supported catalogs

| Brands | Catalog in VinSearch | Playbook |
|---|---|---|
| Audi, Volkswagen | ETKA | `etka` |
| BMW | BMW dealer catalog | `bmw` |
| Toyota, Lexus, Nissan, Ford, Mazda | Dealer catalogs | `dealer` |
| Kia, Hyundai | Snap-on catalog | `snapon` |
| Peugeot, Citroën | Service Box | `psa` |
| Renault | Dialogys | `renault` |
| Mitsubishi | Mitsubishi Professional | `mitsubishi` |
| Mercedes-Benz | Mercedes dealer catalog | `mercedes` |
| Honda | Honda dealer catalog | `honda` |
| Jeep | EPER (Dealer and Brasil) | `eper` |
| Chevrolet | GMIO | `gmio` |
| Land Rover, Jaguar | JLR Parts Catalogue (basic) | `jlr` |
| Suzuki and others | Not mapped yet: the agent explores carefully | `unknown` |

A playbook is a plain text file. If the agent struggles in a catalog, improving its playbook usually fixes it,
with no code changes.

## Boards and inputs

- **Asana** works today: cards in a "to do" column, codes written back, the card moved on.
- **A text file** works too, with no board at all: `run_demo.py --input my_cards.txt --all`. See
  [examples/](examples/).
- **Trello, ClickUp, Monday.com and Google Sheets** are planned. Open an issue to say which one you need.

## Safety

- It never logs in, never stores a password and never types one. You log in to VinSearch yourself.
- It refuses F-keys and Ctrl, Alt and Win shortcuts (F5 would reload the remote desktop), and browser
  navigation is switched off.
- It is told never to click baskets, order fields or enquiry buttons. It only reads.
- When Gemini's own safety check flags an action, a person answers. The agent never answers for you.

## Speed, cost and accuracy

- **Speed:** a card usually takes 1–3 minutes, and long catalog lists up to 7.
- **Cost:** with `gemini-3.8-flash` at January 2027 prices, a card cost about **US$0.16** on average
  (US$0.07–0.30), paid to Google on your own Gemini key.
- **Accuracy:** in the first full run on 24 real shop cards, 22 got the shop's own code as the best answer. The
  other two stopped on purpose: an invalid 16-character VIN, and a catalog that was down. The playbooks were
  written from those same catalogs, so results on new cards vary.
- **Always check a code before you order a part.** That is why every code comes with its screenshot and its
  catalog path.

## FAQ

**What is VinSearch online?**
An online service that gives access to manufacturer parts catalogs (EPCs) through a remote desktop in the
browser. VIN-AI is a separate, unofficial tool that works inside your own VinSearch session.

**Does VIN-AI need my VinSearch password?**
No. You log in yourself in the agent's Chrome window. VIN-AI only sees the screen after you have logged in.

**Can I use it without Asana?**
Yes. Put the cards in a text file and run `run_demo.py --input file.txt --all`. The results go to
`output/<date_time>/`.

**Which languages does it understand?**
Part names in Spanish, tuned for Peru and Latin America, and in English. The catalogs themselves are used in
English.

**Is it free?**
The source code is free (GPL-3.0). You pay Google for the Gemini API you use. The ready-to-run app,
VIN-AI.exe, is a paid subscription with updates and support.

**Can it run on a server or in the cloud?**
It needs a Windows desktop with Chrome, where you log in to VinSearch. It does not have to be in front of
you, but someone must log in and answer the occasional "VIN agent needs you" window.

## Project layout

```
app.py                  desktop app (Tkinter): Open Chrome, Start/Stop, Settings
run_demo.py             command line: --check, --list, --cases, --all, --asana, --watch
start_chrome.bat        opens the agent's own Chrome window
run_asana_agent.bat     runs the Asana loop on its own
build_exe.bat           builds VIN-AI.exe with PyInstaller
vin_agent/              the agent: cards, brands, agent loop, browser, dialogs, results, Asana, GUI
vin_agent/knowledge/    rules, glossary and one playbook per catalog (plain text)
tests/                  tests that need no browser or API key: python -m pytest
examples/               a sample cards file
docs/                   setup, how it works, Asana, and the project web page
```

## Contributing

Better playbooks and glossary lines help most. See [CONTRIBUTING.md](CONTRIBUTING.md). Never post real
customer VINs, codes or screenshots in issues.

## Licence and credits

- **Licence:** VIN-AI is free software under the [GNU General Public License v3.0](LICENSE). Copyright ©
  2026 YOUR NAME.
- **Credits:** the agent loop and browser layer are adapted from Google's
  [computer-use-preview](https://github.com/google/computer-use-preview) (Apache License 2.0). See
  [NOTICE.md](NOTICE.md).
- **Trademarks:** VinSearch, ETKA and all vehicle brands are trademarks of their owners and are named here only
  to describe compatibility.
