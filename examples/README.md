# Example cards

`sample_cases.txt` shows the text-file format that `run_demo.py` reads when you don't use a board:

```
1. NISSAN
nissan kicks 2020 3N8CP5HD8ZL000001
TAPA DE REMOLQUE
codigo 1234567890
```

- **Heading:** `N. BRAND` starts a card (the number is the card's id).
- **Vehicle line:** the vehicle and its VIN on one line. The brand is read from the VIN when possible.
- **Parts:** one part name per line, as your team writes it.
- **Expected codes:** an optional `codigo …` line under a part gives the code you expect. The run then scores
  itself in `summary.txt`.

**The VINs and codes in `sample_cases.txt` are made up.** They have real brand prefixes, so the brand and
catalog are picked correctly, but they don't belong to real cars, and the expected codes will not match.
Use the file to see the format, and make your own file with your cards:

```powershell
.\.venv\Scripts\python.exe run_demo.py --input examples\my_cards.txt --list
.\.venv\Scripts\python.exe run_demo.py --input examples\my_cards.txt --all
```
