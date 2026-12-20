# Using VIN-AI with Asana

VIN-AI reads part requests from an Asana board, finds the OEM codes in VinSearch online, writes them back on
each card and moves the card. It reads and writes through the Asana API, so Asana does not need to be open in
a browser.

## Set up (once)

1. **Create a token.** In Asana, click your profile picture, then **Settings** > **Apps** > **Manage developer
   apps** (or open [app.asana.com/0/my-apps](https://app.asana.com/0/my-apps)), then **+ Create new token**.
   The token acts as you: keep it out of git, screenshots and chats.
2. **Add it to VIN-AI.** Paste the token in the app's Settings, or in `.env` after `ASANA_TOKEN=`.
3. **Pick the board.** Paste the board's link in Settings, or put the number after `/project/` in its URL in
   `ASANA_PROJECT_GID`.
4. **Name the columns.** The board needs four columns. The names are yours, set in Settings (Advanced) or
   `.env`:

   | Setting | Default | Meaning |
   |---|---|---|
   | `ASANA_COLUMN_TODO` | `Pendientes` | Cards waiting for the agent |
   | `ASANA_COLUMN_FOUND` | `Encontrados` | Every part has a code |
   | `ASANA_COLUMN_PARTIAL` | `+- / Encontrados` | Some parts found, or a DUDA |
   | `ASANA_COLUMN_NOT_FOUND` | `No encontrados` | No part found, or the VIN is invalid |

5. **Check it.** Press **Check setup** in the app, or run `run_demo.py --check`. It must say
   `[ok] Asana: ... all 4 columns found`.

## What a card looks like

The card's description holds optional `#tags`, then the vehicle and VIN on one line, then one part per line
(a bullet list or typed `•` lines):

```
#tag1
Audi Q3 2014 WAUZZZ8U0ER000001
• FENDER DELANTERO RH (TEXTURIZADO)
• MOLDURA DE PUERTA DELANTERA RH (TEXTURIZADO)
```

VIN-AI writes `codigo …` under each part, where a person would write it:

- `codigo X` when one code fits.
- `codigo X (DUDA, otras opciones: Y, Z)` when several codes fit.
- `codigo: NO ENCONTRADO …` when none does.

Then it moves the card:

| Outcome | Column |
|---|---|
| Every part found | Found |
| Some parts found, or any DUDA | Partly found |
| No part found, or the VIN is invalid | Not found |
| Technical problem (catalog down, error, run stopped) | Stays in "to do", untouched. The next run tries again; a card that fails twice is skipped |

## Good to know

- **Quiet period.** A card edited in the last 2 minutes waits for the next check, so a card someone is still
  typing is not picked up half-written.
- **Edits during a run are kept.** The description is read again just before writing. If a part's text was
  changed meanwhile, its code goes at the end under "Resultados del agente".
- **Dry run.** `run_demo.py --asana --all --dry-run` writes what it would put on each card to
  `output/<run>/asana_preview.txt` and changes nothing in Asana.
- **Other boards.** Trello, ClickUp, Monday.com and Google Sheets are planned. The board code is one file
  (`vin_agent/asana.py`), so another board means one more file like it. Open an issue to say which one you need.
