# SlotWise

A timetable, syllabus, and study planner built in Python for college students. It sorts your weekly classes chronologically, catches scheduling overlaps before saving, tracks unit-by-unit syllabus progress and assignment deadlines, ranks exams by urgency and difficulty, and summarizes weekly study hours with `pandas` and `numpy`.

## Files

```text
.
├── main.py             # Console menu interface with ASCII tables
├── web_app.py          # Local HTTP server & JSON API for the browser UI
├── frontend/           # Browser UI (index.html, styles.css, app.js)
├── models.py           # ScheduleSlot, Subject, and StudyTask classes
├── engine.py           # Sorting, clash detection, exam recommender, and analytics
├── storage.py          # JSON + CSV persistence under data/
├── sample_data.py      # Optional sample semester dataset for testing
├── requirements.txt    # pandas & numpy
└── data/               # Created automatically when you save your first item
    ├── academic_data.json
    └── timetable.csv
```

## Setup

1. **Create and activate a virtual environment (recommended):**

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   On macOS/Linux:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

2. **Install dependencies:**

   ```bash
   pip install -r requirements.txt
   ```

3. **Run SlotWise:**

   - **Browser UI (recommended):**

     ```bash
     python web_app.py
     ```

     Starts the local server on `http://127.0.0.1:8000` and opens your default browser automatically. Pass `--no-browser` if you only want the server, or `--port 8080` to pick another port.

   - **Terminal CLI:**

     ```bash
     python main.py
     ```

## Workflow

- SlotWise starts with a clean slate so you can enter your own **Subjects & Syllabus Units**, **Weekly Timetable Slots**, and **Assignments**.
- Overlapping slots on the same day are blocked automatically with conflict details.
- Exam priorities use:
  `Priority = (w1 * difficulty) + (w2 * pending_syllabus_pct) + (w3 / max(days_until_exam, 1))`
- Both the browser UI and terminal CLI read and write to the same `data/` folder.
