# Generate Pledge Reminders

A Windows desktop app that turns a donor CSV into individual two-page pledge reminder PDFs and one merged print batch.

Created by Diego Guevara

## Run locally

Install Python 3.14, then:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe pledge_reminders_app.py
```

Running `generate_pledge_reminders.py` without arguments also opens the desktop app. For a terminal batch, pass both the donor CSV and destination folder:

```powershell
.\.venv\Scripts\python.exe generate_pledge_reminders.py "INPUT_CSV\donors.csv" "C:\Users\diego\Downloads"
```

Drop one donor CSV onto the app or click the drop area to browse. The file check shows its donor count and whether each signature image named in the `Signatory_Signature_Image` column was found. Keep image files beside the CSV or in the app's `docs` folder. The app also needs `docs/Pledge Reminder Blank Template.pdf`. These office assets and donor data are intentionally excluded from this public repository.

## Build the Windows app

After placing the approved template and signature image in `docs`, install PyInstaller and run:

```powershell
.\.venv\Scripts\python.exe -m pip install pyinstaller
.\build_windows.ps1
```

The build creates `dist/PledgeReminders.exe`. See [OFFICE_USE.md](OFFICE_USE.md) for coworker testing and sharing instructions.

To run the PDF checks with the office's approved sample CSV in `INPUT_CSV`, use `.\.venv\Scripts\python.exe -m unittest discover -s tests`. The tests skip when that sample is absent.
