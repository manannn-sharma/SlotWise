"""Sample B.Tech Semester 1 dataset for immediate demonstration and testing."""

from __future__ import annotations

from datetime import date, timedelta
from typing import List, Optional, Tuple

from models import ScheduleSlot, StudyTask, Subject


def get_sample_data(
    reference_date: Optional[date] = None,
) -> Tuple[List[ScheduleSlot], List[Subject], List[StudyTask]]:
    """Build realistic B.Tech CS Semester 1 subjects, timetable slots, and tasks."""
    today = reference_date if reference_date is not None else date.today()

    subjects: List[Subject] = [
        Subject(
            code="2026CSAE100",
            name="Python Programming",
            difficulty=3,
            exam_date=(today + timedelta(days=18)).strftime("%Y-%m-%d"),
            units={
                "Unit 1: Control Flow & Functions": True,
                "Unit 2: Data Structures (Lists, Dicts, Sets)": True,
                "Unit 3: Object-Oriented Programming": True,
                "Unit 4: File I/O & Exception Handling": False,
                "Unit 5: Pandas, NumPy & Mini Project": False,
            },
        ),
        Subject(
            code="2026CSDLD101",
            name="Digital Logic Design",
            difficulty=4,
            exam_date=(today + timedelta(days=11)).strftime("%Y-%m-%d"),
            units={
                "Unit 1: Number Systems & Boolean Algebra": True,
                "Unit 2: K-Maps & Logic Minimization": True,
                "Unit 3: Combinational Circuits (MUX, Adders)": False,
                "Unit 4: Flip-Flops & Sequential Circuits": False,
                "Unit 5: Counters, Registers & FSMs": False,
            },
        ),
        Subject(
            code="2026MA101",
            name="Real Analysis",
            difficulty=5,
            exam_date=(today + timedelta(days=9)).strftime("%Y-%m-%d"),
            units={
                "Unit 1: Completeness Axiom & Sequences": True,
                "Unit 2: Infinite Series & Convergence Tests": False,
                "Unit 3: Limits & Continuity": False,
                "Unit 4: Differentiability & Mean Value Theorems": False,
                "Unit 5: Riemann Integration": False,
            },
        ),
        Subject(
            code="2026EE101",
            name="Circuit Analysis",
            difficulty=4,
            exam_date=(today + timedelta(days=15)).strftime("%Y-%m-%d"),
            units={
                "Unit 1: Ohm's Law, KCL & KVL": True,
                "Unit 2: Nodal & Mesh Analysis": True,
                "Unit 3: Thevenin & Norton Theorems": True,
                "Unit 4: AC Steady-State & Phasors": False,
                "Unit 5: Transient RC/RL Circuits": False,
            },
        ),
    ]

    # Intentionally stored in mixed order to demonstrate chronological timetable sorting.
    slots: List[ScheduleSlot] = [
        ScheduleSlot("S01", "Wednesday", "14:00", "16:00", "2026EE101", "Lab"),
        ScheduleSlot("S02", "Monday", "09:00", "10:30", "2026CSAE100", "Lecture"),
        ScheduleSlot("S03", "Monday", "11:00", "12:30", "2026MA101", "Lecture"),
        ScheduleSlot("S04", "Monday", "14:00", "16:00", "2026CSAE100", "Lab"),
        ScheduleSlot("S05", "Monday", "18:00", "19:30", "2026MA101", "Self-Study"),
        ScheduleSlot("S06", "Tuesday", "09:00", "10:30", "2026CSDLD101", "Lecture"),
        ScheduleSlot("S07", "Tuesday", "11:00", "12:30", "2026EE101", "Lecture"),
        ScheduleSlot("S08", "Tuesday", "14:00", "16:00", "2026CSDLD101", "Lab"),
        ScheduleSlot("S09", "Tuesday", "18:30", "20:00", "2026CSAE100", "Self-Study"),
        ScheduleSlot("S10", "Wednesday", "09:00", "10:30", "2026MA101", "Lecture"),
        ScheduleSlot("S11", "Wednesday", "11:00", "12:30", "2026CSAE100", "Lecture"),
        ScheduleSlot("S12", "Thursday", "09:00", "10:30", "2026EE101", "Lecture"),
        ScheduleSlot("S13", "Thursday", "11:00", "12:30", "2026CSDLD101", "Lecture"),
        ScheduleSlot("S14", "Thursday", "17:30", "19:00", "2026CSDLD101", "Self-Study"),
        ScheduleSlot("S15", "Friday", "09:00", "10:30", "2026MA101", "Lecture"),
        ScheduleSlot("S16", "Friday", "11:00", "12:30", "2026EE101", "Lecture"),
        ScheduleSlot("S17", "Friday", "16:00", "18:00", "2026EE101", "Self-Study"),
        ScheduleSlot("S18", "Saturday", "10:00", "12:00", "2026CSAE100", "Self-Study"),
        ScheduleSlot("S19", "Saturday", "15:00", "16:30", "2026CSDLD101", "Self-Study"),
        ScheduleSlot("S20", "Sunday", "10:30", "12:30", "2026MA101", "Self-Study"),
    ]

    tasks: List[StudyTask] = [
        StudyTask(
            task_id="T01",
            subject_code="2026CSAE100",
            title="Submit OOP & File Handling Lab Assignment",
            due_date=(today + timedelta(days=3)).strftime("%Y-%m-%d"),
            is_completed=False,
        ),
        StudyTask(
            task_id="T02",
            subject_code="2026CSDLD101",
            title="Design 4-bit Ripple Carry Adder on Logisim",
            due_date=(today + timedelta(days=5)).strftime("%Y-%m-%d"),
            is_completed=False,
        ),
        StudyTask(
            task_id="T03",
            subject_code="2026MA101",
            title="Solve Cauchy Sequences & Ratio Test Problem Set",
            due_date=(today + timedelta(days=2)).strftime("%Y-%m-%d"),
            is_completed=False,
        ),
        StudyTask(
            task_id="T04",
            subject_code="2026EE101",
            title="Complete Thevenin Equivalent Lab Report",
            due_date=(today + timedelta(days=1)).strftime("%Y-%m-%d"),
            is_completed=True,
        ),
    ]

    return slots, subjects, tasks
