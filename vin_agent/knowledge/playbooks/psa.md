# Playbook: PSA Service Box (Peugeot, Citroën)

## Open and enter the VIN
- Tile → language dialog → OK → the Service Box web page opens inside the window ("Independent Operators - Peugeot" or "- Citroën").
- The VIN field at the top-left contains real TEXT "VIN/VIS" (not a placeholder). Call `clear_field` on it first.
- Type the VIN, read it back, then click the magnifier right next to the field.
- If an alert says "VIN/VIS invalid": press OK on it, read the field back. If you typed the VIN correctly, the VIN itself is invalid: report VIN_INVALID for every part. Never guess a corrected VIN.
- After the VIN: one line describing the vehicle (model, body, engine, gearbox). Check the model: the card may name a related model.

## Navigate
- Left menu: VEHICLE / JOB / DIAGNOSIS. Under JOB: Mechanical, Bodywork, Equipment, Electric unit, Accessory.
- The middle shows function groups as text links (e.g. Electric unit → "Lighting-signalling: Exterior lighting"; Bodywork → "Rear section: Rear wing", "Front doors and trims: Front door windows").
- A function link shows "Parts(n)": a list of plate titles. Click a title: the plate opens in a NEW TAB inside the catalog window (diagram + table).
- The top-right "Search" is a document search: useless for parts.
- "Erreur / Error – Unknown page – Try again": press Try again, then click the plate title again.
- Tabs pile up inside the window; close plate tabs you no longer need.

## Plate table
- Columns: ref no. | part number in spaced format "19 736 831 05" | qty | name with LEFT/RIGHT and notes.
- **Replacement numbers:** "RP 98 … " (or "RP 98…XT") next to a part number is the number that REPLACES it: the old number is no longer supplied and the shop orders the RP number. Report the **RP number as `code`** and the original number in `alternatives`, and say "replaced by RP" in the reason. Example (made-up numbers): "16 012 345 80 … RP 98 765 432 1X" → code 987654321X, alternative 1601234580. Zoom in on the row first: the RP number is often small, on the line under the part number or in the name column.
- Part numbers can end in letters ("19 734 337 XT"): keep them.
- "COMPLEMENTAIRE" = the inner lamp mounted on the tailgate. "FRONT LIGHT" on the lighting list is the mirror side-indicator, not the headlamp.
