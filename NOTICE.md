# Notices

VIN-AI. Copyright © 2026 YOUR NAME. Licensed under the GNU General Public License v3.0 (see `LICENSE`).

## Code adapted from other projects

- **computer-use-preview** by Google LLC: <https://github.com/google/computer-use-preview>.
  - **Licence:** Apache License 2.0; the full text is in `licenses/Apache-2.0.txt`.
  - **What was adapted:** the agent loop (`vin_agent/agent.py`) and the browser layer (`vin_agent/browser.py`).
  - **What was changed:** they now drive a VMware Horizon remote desktop through an existing Chrome window, add
    key guards, VIN read-back, screenshot pruning, catalog knowledge and reporting.

## Libraries used (installed by pip, not included in this repository)

| Library | Licence |
|---|---|
| google-genai | Apache 2.0 |
| playwright | Apache 2.0 |
| python-dotenv | BSD 3-Clause |
| pillow | MIT-CMU (HPND) |
| pytest (tests only) | MIT |
| pyinstaller (building the .exe only) | GPL 2.0 with a bootloader exception |

## Trademarks

VinSearch, ETKA, VMware Horizon, Asana, Gemini and all vehicle brands are trademarks of their owners.
VIN-AI is an independent project. It is not affiliated with or endorsed by any of them, and names them only to
describe what it works with.
