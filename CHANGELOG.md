# Changelog

## 1.0: first public release

- **The agent.** It finds OEM part numbers in VinSearch online with Gemini computer use: it picks the catalog
  from the VIN, finds each part and marks DUDA when several codes fit.
- **Catalogs.** There are playbooks for ETKA (Audi, VW), BMW, the Toyota, Lexus, Nissan, Ford and Mazda dealer
  catalogs, Snap-on (Kia, Hyundai), Service Box (Peugeot, Citroën), Dialogys (Renault), Mitsubishi, Mercedes,
  Honda, EPER (Jeep), GMIO (Chevrolet) and JLR (basic).
- **Asana.** It reads cards from a column, writes `codigo …` under each part and moves the card. It also works
  from a text file.
- **Desktop app.** It has Open/Close Chrome, Start/Stop/Look now, Settings for the keys and the board, and an
  activity log. It builds into one `VIN-AI.exe` with `build_exe.bat`.
- **Safety.** It never logs in, refuses F-keys and shortcuts, reads VINs back before searching, answers the
  language dialog and keyboard layout by picture, and leaves Gemini's safety confirmations to a person.
