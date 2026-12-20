# How VIN-AI works

VIN-AI finds OEM part numbers in VinSearch online with an AI agent that sees the screen. This page explains
the parts and the safety rules.

## Why an agent that looks at the screen

VinSearch shows the manufacturer catalogs (ETKA, Service Box, Dialogys, dealer EPCs and others) through a
VMware Horizon remote desktop in the browser. The browser only receives a streamed picture: there are no
buttons, fields or text that a normal program could read. So VIN-AI works the way a person does: it looks at a
screenshot, decides where to click or what to type, does it, and looks again.

## Three blocks

| Block | What happens | Code |
|---|---|---|
| 1. Get the card | Read the cards waiting in the Asana "to do" column, or in a text file | `asana.py`, `cards.py` |
| 2. Look the parts up | Pick the catalog from the VIN, open it in VinSearch, find each part | `brands.py`, `agent.py`, `browser.py` |
| 3. Put it back | Write `codigo …` under each part, move the card, save the proof | `asana.py`, `results.py` |

`pipeline.py` runs one card through the three blocks.

## The agent loop

- **The model.** Gemini's built-in computer use receives the card, the general rules
  (`knowledge/rules.md`), the glossary and the playbook for that catalog, plus a screenshot.
- **Each step.** It proposes one action, such as a click, typing, scrolling or zooming into part of the screen.
  The program carries it out in the VinSearch tab through Playwright, waits for the remote screen to settle,
  and sends the next screenshot.
- **Reporting.** When the model has the answer, it reports each part as **FOUND**, **DOUBT** (best code plus the
  other options), **NOT_FOUND** or **CATALOG_UNAVAILABLE**, with the catalog path and its reasoning. A VIN that
  is not 17 characters is reported as **VIN_INVALID** without searching.
- **Cost control.** Old screenshots are dropped in batches, so most of each request hits Gemini's cheaper cached
  rate.
- **A time limit.** After `WRAP_UP_AFTER_STEPS` the agent must give its best answer now, and
  `MAX_STEPS_PER_CASE` is a hard stop, so a card never runs on for ever.

## Knowledge files (plain text, no code)

- `knowledge/rules.md`: how to behave in VinSearch, how to read codes, when to say DOUBT.
- `knowledge/glossary.md`: regional (Peruvian and Latin American) Spanish part names → catalog wording, and
  the usual wrong turns.
- `knowledge/playbooks/*.md`: one per catalog type: where the VIN goes, how to navigate, which column has the
  code, and the catalog's quirks.

If the agent keeps making the same mistake in one catalog, add a line to its playbook. If a part name keeps
being misread, add it to the glossary.

## Safety rules built in

- **No passwords.** The agent never logs in and no password is stored. You log in to VinSearch yourself in the
  agent's Chrome window.
- **No dangerous keys.** F-keys and Ctrl, Alt and Win shortcuts are refused (F5 would reload the remote
  desktop), and browser navigation is switched off.
- **Careful typing.** A typed VIN is read back before it is submitted. Fields are cleared with End and
  Backspace, and typing is slowed down, because the remote desktop can reorder fast keystrokes.
- **Read only.** The agent is told never to click baskets, order fields, "Select" boxes or enquiries.
- **A person decides.** When Gemini's safety check flags an action, a window asks a person. The program never
  answers it.
- **Two known dialogs handled by the program:**
  - The catalog language dialog ("English" + "OK") is recognised by picture and answered by the program
    (`dialogs.py`), so Gemini never proposes that click. Anything that looks different is left to Gemini.
  - If the remote keyboard is on Russian, a typed VIN would come out in Cyrillic. The program reads the small
    EN/RU label next to the VinSearch logo and switches it to EN before typing.
- **Clean stops.** A card stopped half-way, or one that hits a technical error, is never written to the board.
  It stays in the "to do" column for the next run.

## Project layout

```
app.py                  desktop app entry point
run_demo.py             command line
vin_agent/
  cards.py              Block 1: Card / Part, reading a cards text file
  asana.py              Blocks 1 and 3 with Asana
  brands.py             brand → VinSearch tile, catalog and playbook; VIN checks
  agent.py              Block 2: the Gemini computer-use loop
  browser.py            clicks and typing into the VinSearch tab; key guard
  dialogs.py            language dialog and keyboard layout, by picture (assets/)
  prompts.py            builds the instructions for each card
  pipeline.py           one card through blocks 1 → 2 → 3
  results.py            Block 3: result files and score
  control.py            Stop button and status for the desktop app
  chrome.py             opens and closes the agent's Chrome
  gui.py                the desktop app (Tkinter)
  config.py             settings from .env
  knowledge/            rules, glossary, playbooks
tests/                  tests that need no browser or API key
```

## Known limits

- **Thin playbooks.** Suzuki's catalog is not mapped yet, and the Land Rover/Jaguar playbook is thin.
- **Some VINs are not in the catalog.** ETKA (Audi and VW) then says "Chassis number unknown". The agent picks
  model, model year and options by hand and always reports **DOUBT**, saying the codes were not checked against
  the VIN.
- **One window, one agent.** It needs a Windows desktop session with Chrome, and one agent per VinSearch window.
