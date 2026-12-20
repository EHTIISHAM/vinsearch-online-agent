"""Starts the VIN-AI desktop app (the window with Open Chrome, Start/Stop and Settings).

From the source:  .venv\\Scripts\\pythonw.exe app.py
As a program:     build_exe.bat makes dist\\VIN-AI.exe from this file.
"""

from vin_agent.gui import main

if __name__ == "__main__":
    main()
