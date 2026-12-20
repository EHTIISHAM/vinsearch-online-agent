# Contributing to VIN-AI

Thank you for helping. The most useful contributions need no Python at all.

## Most helpful

1. **Playbooks** (`vin_agent/knowledge/playbooks/*.md`). Tell us how a catalog behaves inside VinSearch: where
   the VIN goes, which menu holds a part group, which column has the code, and the quirks.
2. **Glossary lines** (`vin_agent/knowledge/glossary.md`). Add your country's or region's part names and the
   catalog's wording for them.
3. **Catalogs not mapped yet**, such as Suzuki or a fuller Land Rover/Jaguar playbook.
4. **Board connectors**, such as Trello, ClickUp, Monday.com or Google Sheets. `vin_agent/asana.py` shows what a
   board needs: read the waiting cards, write the codes back, move the card.

## Privacy: please read

- Never post a real customer's VIN, number plate, name, Asana link or token in an issue, pull request or
  screenshot. Change the last 6 characters of a VIN, or use the made-up ones in `examples/`.
- Never post VinSearch login details, or screenshots that show them.
- Use made-up part codes in knowledge files. A real code is fine as an example of a format only.

## Code

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest
```

The tests need no browser and no API key. Keep pull requests small, add a test when you change behaviour, and
explain what you saw in VinSearch that made the change necessary.

## Licence

By contributing you agree that your contribution is published under the GNU General Public License v3.0, like
the rest of the project.
