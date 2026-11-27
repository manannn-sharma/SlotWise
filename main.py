"""Interactive CLI entry point for Student Productivity Manager & Timetable Sorter."""

from __future__ import annotations

import sys
from typing import Dict, List, Optional, Sequence

from engine import (
    DEFAULT_DAILY_STUDY_HOURS,
    DEFAULT_WEIGHTS,
    TimeClashError,
    add_slot,
    compute_study_analytics,
    delete_slot,
    filter_slots_by_day,
    generate_study_recommendations,
    sort_slots,
    sort_tasks,
)
from models import (
    VALID_ACTIVITY_TYPES,
    VALID_DAYS,
    ScheduleSlot,
    StudyTask,
    Subject,
)
from storage import StorageManager


def truncate_text(value: object, max_width: int) -> str:
    """Truncate text to fit cleanly inside fixed-width ASCII table columns."""
    text = str(value)
    if len(text) <= max_width:
        return text
    if max_width <= 3:
        return text[:max_width]
    return text[: max_width - 3] + "..."


def render_ascii_table(
    headers: Sequence[str],
    rows: Sequence[Sequence[object]],
    max_col_width: int = 36,
) -> str:
    """Format tabular data with pure ASCII borders and aligned columns."""
    str_headers = [truncate_text(h, max_col_width) for h in headers]
    str_rows = [
        [truncate_text(cell, max_col_width) for cell in row] for row in rows
    ]

    widths = [len(h) for h in str_headers]
    for row in str_rows:
        for idx, cell in enumerate(row):
            if idx < len(widths):
                widths[idx] = max(widths[idx], len(cell))

    border = "+" + "+".join("-" * (w + 2) for w in widths) + "+"
    header_line = (
        "| "
        + " | ".join(str_headers[i].ljust(widths[i]) for i in range(len(widths)))
        + " |"
    )

    lines = [border, header_line, border]
    if not str_rows:
        empty_width = sum(widths) + (3 * (len(widths) - 1))
        lines.append("| " + "No records to display.".center(empty_width) + " |")
    else:
        for row in str_rows:
            padded = [
                (row[i] if i < len(row) else "").ljust(widths[i])
                for i in range(len(widths))
            ]
            lines.append("| " + " | ".join(padded) + " |")
    lines.append(border)
    return "\n".join(lines)


def print_banner(title: str) -> None:
    """Print an ASCII section header."""
    line = "=" * 72
    print(f"\n{line}\n{title.center(72)}\n{line}")


def prompt_non_empty(prompt_text: str) -> str:
    """Prompt until the user enters a non-empty string."""
    while True:
        value = input(prompt_text).strip()
        if value:
            return value
        print("[!] Input cannot be empty. Please try again.")


def prompt_int(
    prompt_text: str,
    min_val: Optional[int] = None,
    max_val: Optional[int] = None,
) -> int:
    """Prompt until the user enters a valid integer within optional bounds."""
    while True:
        raw = input(prompt_text).strip()
        try:
            value = int(raw)
        except ValueError:
            print(f"[!] Invalid integer '{raw}'. Please enter a whole number.")
            continue

        if min_val is not None and value < min_val:
            print(f"[!] Value must be at least {min_val}.")
            continue
        if max_val is not None and value > max_val:
            print(f"[!] Value must be at most {max_val}.")
            continue
        return value


def prompt_float(
    prompt_text: str,
    min_val: Optional[float] = None,
    default: Optional[float] = None,
) -> float:
    """Prompt until the user enters a valid float (or accepts default on Enter)."""
    while True:
        raw = input(prompt_text).strip()
        if not raw and default is not None:
            return default
        try:
            value = float(raw)
        except ValueError:
            print(f"[!] Invalid number '{raw}'. Please enter a numeric value.")
            continue

        if min_val is not None and value < min_val:
            print(f"[!] Value must be >= {min_val}.")
            continue
        return value


def prompt_day(prompt_text: str) -> str:
    """Prompt until the user enters a valid weekday name."""
    while True:
        raw = input(prompt_text).strip()
        try:
            return ScheduleSlot.normalize_day(raw)
        except ValueError as exc:
            print(f"[!] {exc}")


def prompt_time_str(prompt_text: str) -> str:
    """Prompt until the user enters a valid HH:MM 24-hour time string."""
    while True:
        raw = input(prompt_text).strip()
        try:
            parsed = ScheduleSlot.parse_time(raw)
            return parsed.strftime("%H:%M")
        except ValueError as exc:
            print(f"[!] {exc}")


def prompt_date_str(prompt_text: str) -> str:
    """Prompt until the user enters a valid YYYY-MM-DD date string."""
    while True:
        raw = input(prompt_text).strip()
        try:
            parsed = Subject.parse_date(raw)
            return parsed.strftime("%Y-%m-%d")
        except ValueError as exc:
            print(f"[!] {exc}")


def prompt_activity_type(prompt_text: str) -> str:
    """Prompt until the user enters Lecture, Lab, or Self-Study."""
    while True:
        raw = input(prompt_text).strip()
        try:
            return ScheduleSlot.normalize_activity_type(raw)
        except ValueError as exc:
            print(f"[!] {exc}")


def next_generated_id(existing_ids: Sequence[str], prefix: str) -> str:
    """Generate the next sequential ID (e.g., S21, T05) avoiding collisions."""
    existing_lower = {item.lower() for item in existing_ids}
    num = len(existing_ids) + 1
    while f"{prefix}{num:02d}".lower() in existing_lower:
        num += 1
    return f"{prefix}{num:02d}"


class StudentProductivityCLI:
    """Main interactive CLI controller for managing timetable, subjects, and analytics."""

    def __init__(self, storage: Optional[StorageManager] = None) -> None:
        """Initialize the application state and load persisted data."""
        self.storage = storage if storage is not None else StorageManager()
        self.slots: List[ScheduleSlot] = []
        self.subjects: List[Subject] = []
        self.tasks: List[StudyTask] = []
        self.weights: Dict[str, float] = dict(DEFAULT_WEIGHTS)
        self.daily_study_hours: float = DEFAULT_DAILY_STUDY_HOURS

    def load_initial_data(self) -> None:
        """Load persisted JSON and CSV data at startup without crashing on missing files."""
        slots, subjects, tasks, warnings = self.storage.load_all()
        self.slots = sort_slots(slots)
        self.subjects = subjects
        self.tasks = sort_tasks(tasks)

        if warnings:
            print("\n[Startup Info]")
            for warning in warnings:
                print(f"  - {warning}")
        if not self.slots and not self.subjects and not self.tasks:
            print(
                "\n[Tip] Workspace is currently empty. "
                "Use options [2], [3], and [4] to enter your timetable, subjects & syllabus, and assignments."
            )

    def auto_save(self) -> None:
        """Persist current state to disk after every modification."""
        ok, messages = self.storage.save_all(self.slots, self.subjects, self.tasks)
        if not ok:
            for msg in messages:
                print(f"[!] {msg}")
        else:
            print("[Auto-saved changes to data/]")

    def _find_subject(self, code: str) -> Optional[Subject]:
        """Return Subject matching code (case-insensitive), or None."""
        target = code.strip().upper()
        for subject in self.subjects:
            if subject.code == target:
                return subject
        return None

    def _subject_name_map(self) -> Dict[str, str]:
        """Map subject codes to subject names for readable tables."""
        return {subject.code: subject.name for subject in self.subjects}

    # ------------------------------------------------------------------
    # Menu 1: View Sorted Weekly Timetable
    # ------------------------------------------------------------------
    def handle_view_timetable(self) -> None:
        """Display the chronologically sorted weekly timetable or filter by day."""
        print_banner("WEEKLY TIMETABLE VIEWER")
        print("1. Full Week (Monday - Sunday)")
        print("2. Filter by Specific Day")
        choice = prompt_int("Choose view option (1-2): ", min_val=1, max_val=2)

        if choice == 1:
            slots_to_show = sort_slots(self.slots)
            subtitle = "Full Weekly Timetable (Sorted Chronologically)"
        else:
            print(f"Valid days: {', '.join(VALID_DAYS)}")
            day = prompt_day("Enter day of week: ")
            slots_to_show = filter_slots_by_day(self.slots, day)
            subtitle = f"Timetable for {day}"

        name_map = self._subject_name_map()
        rows = [
            [
                slot.slot_id,
                slot.day,
                f"{slot.start_time} - {slot.end_time}",
                f"{slot.duration_hours():.2f}h",
                slot.subject_code,
                name_map.get(slot.subject_code, "-"),
                slot.activity_type,
            ]
            for slot in slots_to_show
        ]
        print(f"\n{subtitle}")
        print(
            render_ascii_table(
                ["ID", "Day", "Time", "Dur", "Code", "Subject", "Activity"],
                rows,
                max_col_width=24,
            )
        )
        total_hrs = sum(slot.duration_hours() for slot in slots_to_show)
        print(f"Total Slots: {len(slots_to_show)} | Scheduled Hours: {total_hrs:.2f} hrs")

    # ------------------------------------------------------------------
    # Menu 2: Add / Delete Schedule Slot
    # ------------------------------------------------------------------
    def handle_manage_slots(self) -> None:
        """Add a new slot with real-time clash detection, or delete an existing slot."""
        print_banner("ADD / DELETE SCHEDULE SLOT")
        print("1. Add New Schedule Slot")
        print("2. Delete Schedule Slot")
        print("3. Back to Main Menu")
        choice = prompt_int("Select action (1-3): ", min_val=1, max_val=3)

        if choice == 1:
            self._add_schedule_slot_flow()
        elif choice == 2:
            self._delete_schedule_slot_flow()

    def _add_schedule_slot_flow(self) -> None:
        """Interactively collect slot fields, check clashes, and add slot."""
        suggested_id = next_generated_id([s.slot_id for s in self.slots], "S")
        raw_id = input(f"Slot ID (press Enter for '{suggested_id}'): ").strip()
        slot_id = raw_id if raw_id else suggested_id
        if any(existing.slot_id.lower() == slot_id.lower() for existing in self.slots):
            print(f"[!] Slot ID '{slot_id}' already exists. Pick a different ID.")
            return

        print(f"Valid days: {', '.join(VALID_DAYS)}")
        day = prompt_day("Day of week: ")

        while True:
            start_time = prompt_time_str("Start time (HH:MM, 24-hr): ")
            end_time = prompt_time_str("End time   (HH:MM, 24-hr): ")
            try:
                ScheduleSlot(
                    slot_id=slot_id,
                    day=day,
                    start_time=start_time,
                    end_time=end_time,
                    subject_code="TEMP",
                    activity_type="Lecture",
                )
                break
            except ValueError as exc:
                print(f"[!] {exc} Please re-enter times.")

        if self.subjects:
            print(
                "Registered subjects: "
                + ", ".join(f"{s.code} ({s.name})" for s in self.subjects)
            )
        subject_code = prompt_non_empty("Subject code (e.g., 2026CSAE100): ").upper()
        if self._find_subject(subject_code) is None:
            print(
                f"[Note] '{subject_code}' is not in the Subject Manager yet. "
                "You can add it later in Menu [3]."
            )

        print(f"Activity types: {', '.join(VALID_ACTIVITY_TYPES)}")
        activity_type = prompt_activity_type("Activity type: ")

        try:
            new_slot = ScheduleSlot(
                slot_id=slot_id,
                day=day,
                start_time=start_time,
                end_time=end_time,
                subject_code=subject_code,
                activity_type=activity_type,
            )
            self.slots = add_slot(self.slots, new_slot)
            print(
                f"\n[OK] Added slot [{new_slot.slot_id}] {new_slot.day} "
                f"{new_slot.start_time}-{new_slot.end_time} ({new_slot.subject_code})."
            )
            self.auto_save()
        except TimeClashError as exc:
            print("\n[CLASH DETECTED] Cannot add slot!")
            print(f"  {exc}")
        except ValueError as exc:
            print(f"\n[!] Could not add slot: {exc}")

    def _delete_schedule_slot_flow(self) -> None:
        """Delete an existing schedule slot by its slot_id."""
        if not self.slots:
            print("\n[!] Timetable is currently empty.")
            return

        rows = [
            [
                s.slot_id,
                s.day,
                f"{s.start_time}-{s.end_time}",
                s.subject_code,
                s.activity_type,
            ]
            for s in sort_slots(self.slots)
        ]
        print(render_ascii_table(["ID", "Day", "Time", "Code", "Activity"], rows))
        slot_id = prompt_non_empty("Enter Slot ID to delete: ")
        try:
            self.slots = delete_slot(self.slots, slot_id)
            print(f"\n[OK] Deleted slot '{slot_id}'.")
            self.auto_save()
        except KeyError as exc:
            print(f"\n[!] {exc}")

    # ------------------------------------------------------------------
    # Menu 3: Syllabus & Subject Manager
    # ------------------------------------------------------------------
    def handle_subject_manager(self) -> None:
        """View subjects, add new subjects/units, or toggle unit completion."""
        while True:
            print_banner("SYLLABUS & SUBJECT MANAGER")
            self._display_subjects_table()
            print("\n1. Add New Subject")
            print("2. View / Update Units for a Subject")
            print("3. Add Unit to Existing Subject")
            print("4. Delete Unit from Subject")
            print("5. Delete Subject")
            print("6. Back to Main Menu")
            choice = prompt_int("Select action (1-6): ", min_val=1, max_val=6)

            if choice == 1:
                self._add_subject_flow()
            elif choice == 2:
                self._toggle_subject_unit_flow()
            elif choice == 3:
                self._add_unit_to_subject_flow()
            elif choice == 4:
                self._delete_unit_from_subject_flow()
            elif choice == 5:
                self._delete_subject_flow()
            else:
                break

    def _display_subjects_table(self) -> None:
        """Print formatted table of all subjects and their completion progress."""
        rows = []
        for subj in self.subjects:
            units = subj.units
            done_count = sum(1 for done in units.values() if done)
            rows.append(
                [
                    subj.code,
                    subj.name,
                    f"{subj.difficulty}/5",
                    subj.exam_date,
                    subj.days_until_exam(),
                    f"{done_count}/{len(units)}",
                    f"{subj.completion_percentage():.1f}%",
                ]
            )
        print(
            render_ascii_table(
                ["Code", "Subject Name", "Diff", "Exam Date", "Days Left", "Units", "Done %"],
                rows,
                max_col_width=28,
            )
        )

    def _add_subject_flow(self) -> None:
        """Prompt user to create a new Subject with optional initial units."""
        code = prompt_non_empty("Subject code (e.g., 2026CSAE100): ").upper()
        if self._find_subject(code) is not None:
            print(f"[!] Subject '{code}' already exists.")
            return

        name = prompt_non_empty("Subject name: ")
        difficulty = prompt_int("Difficulty rating (1=Easy, 5=Hard): ", min_val=1, max_val=5)
        exam_date = prompt_date_str("Exam date (YYYY-MM-DD): ")

        units: Dict[str, bool] = {}
        num_units = prompt_int(
            "How many syllabus units to add now? (0-20): ",
            min_val=0,
            max_val=20,
        )
        for idx in range(1, num_units + 1):
            unit_name = prompt_non_empty(f"  Unit {idx} name: ")
            units[unit_name] = False

        try:
            subject = Subject(
                code=code,
                name=name,
                difficulty=difficulty,
                exam_date=exam_date,
                units=units,
            )
            self.subjects.append(subject)
            print(f"\n[OK] Added subject {subject.code}: {subject.name}.")
            self.auto_save()
        except ValueError as exc:
            print(f"\n[!] Failed to add subject: {exc}")

    def _toggle_subject_unit_flow(self) -> None:
        """Display units for a selected subject and mark one completed or pending."""
        if not self.subjects:
            print("\n[!] No subjects available. Add a subject first.")
            return

        code = prompt_non_empty("Enter Subject Code to manage units: ").upper()
        subject = self._find_subject(code)
        if subject is None:
            print(f"[!] Subject '{code}' not found.")
            return

        unit_items = list(subject.units.items())
        if not unit_items:
            print(f"[!] Subject '{subject.code}' has no units yet. Use option [3] to add units.")
            return

        rows = [
            [idx, unit_name, "Completed" if done else "Pending"]
            for idx, (unit_name, done) in enumerate(unit_items, start=1)
        ]
        print(f"\nSyllabus Units for {subject.code} - {subject.name}:")
        print(render_ascii_table(["#", "Unit / Module", "Status"], rows, max_col_width=44))

        unit_num = prompt_int(
            f"Enter unit # to toggle status (1-{len(unit_items)}, 0 to cancel): ",
            min_val=0,
            max_val=len(unit_items),
        )
        if unit_num == 0:
            return

        unit_name, current_status = unit_items[unit_num - 1]
        new_status = not current_status
        subject.set_unit_status(unit_name, new_status)
        status_label = "Completed" if new_status else "Pending"
        print(
            f"\n[OK] Marked '{unit_name}' as {status_label}. "
            f"New completion: {subject.completion_percentage():.1f}%."
        )
        self.auto_save()

    def _add_unit_to_subject_flow(self) -> None:
        """Add a new syllabus unit to an existing subject."""
        if not self.subjects:
            print("\n[!] No subjects available.")
            return

        code = prompt_non_empty("Enter Subject Code: ").upper()
        subject = self._find_subject(code)
        if subject is None:
            print(f"[!] Subject '{code}' not found.")
            return

        unit_name = prompt_non_empty("New unit/module name: ")
        done_raw = input("Is this unit already completed? (y/N): ").strip().lower()
        is_done = done_raw in ("y", "yes")
        try:
            subject.add_unit(unit_name, completed=is_done)
            print(f"\n[OK] Added unit '{unit_name}' to {subject.code}.")
            self.auto_save()
        except ValueError as exc:
            print(f"\n[!] {exc}")

    def _delete_unit_from_subject_flow(self) -> None:
        """Delete a syllabus unit from an existing subject."""
        if not self.subjects:
            print("\n[!] No subjects available.")
            return

        code = prompt_non_empty("Enter Subject Code: ").upper()
        subject = self._find_subject(code)
        if subject is None:
            print(f"[!] Subject '{code}' not found.")
            return

        unit_items = list(subject.units.items())
        if not unit_items:
            print(f"[!] Subject '{subject.code}' has no units to delete.")
            return

        rows = [
            [idx, unit_name, "Completed" if done else "Pending"]
            for idx, (unit_name, done) in enumerate(unit_items, start=1)
        ]
        print(render_ascii_table(["#", "Unit / Module", "Status"], rows, max_col_width=44))
        unit_num = prompt_int(
            f"Enter unit # to delete (1-{len(unit_items)}, 0 to cancel): ",
            min_val=0,
            max_val=len(unit_items),
        )
        if unit_num == 0:
            return

        unit_name, _ = unit_items[unit_num - 1]
        subject.remove_unit(unit_name)
        print(f"\n[OK] Deleted unit '{unit_name}' from {subject.code}.")
        self.auto_save()

    def _delete_subject_flow(self) -> None:
        """Delete an existing subject by course code."""
        if not self.subjects:
            print("\n[!] No subjects available to delete.")
            return

        code = prompt_non_empty("Enter Subject Code to delete: ").upper()
        for idx, subject in enumerate(self.subjects):
            if subject.code == code:
                removed = self.subjects.pop(idx)
                print(f"\n[OK] Deleted subject {removed.code}: {removed.name}.")
                self.auto_save()
                return
        print(f"[!] Subject '{code}' not found.")

    # ------------------------------------------------------------------
    # Menu 4: Assignment & Deadline Tracker
    # ------------------------------------------------------------------
    def handle_task_tracker(self) -> None:
        """Add, view, or toggle completion of assignments and deadlines."""
        while True:
            print_banner("ASSIGNMENT & DEADLINE TRACKER")
            sorted_tasks = sort_tasks(self.tasks)
            rows = [
                [
                    task.task_id,
                    task.subject_code,
                    task.title,
                    task.due_date,
                    task.days_until_due(),
                    "Done" if task.is_completed else "Pending",
                ]
                for task in sorted_tasks
            ]
            print(
                render_ascii_table(
                    ["ID", "Subject", "Assignment / Deadline", "Due Date", "Days Left", "Status"],
                    rows,
                    max_col_width=36,
                )
            )
            print("\n1. Add Assignment / Deadline")
            print("2. Mark Task Completed / Pending")
            print("3. Delete Assignment / Deadline")
            print("4. Back to Main Menu")
            choice = prompt_int("Select action (1-4): ", min_val=1, max_val=4)

            if choice == 1:
                self._add_task_flow()
            elif choice == 2:
                self._toggle_task_flow()
            elif choice == 3:
                self._delete_task_flow()
            else:
                break

    def _add_task_flow(self) -> None:
        """Create a new StudyTask."""
        suggested_id = next_generated_id([t.task_id for t in self.tasks], "T")
        raw_id = input(f"Task ID (press Enter for '{suggested_id}'): ").strip()
        task_id = raw_id if raw_id else suggested_id
        if any(t.task_id.lower() == task_id.lower() for t in self.tasks):
            print(f"[!] Task ID '{task_id}' already exists.")
            return

        if self.subjects:
            print("Subjects: " + ", ".join(s.code for s in self.subjects))
        subject_code = prompt_non_empty("Subject code: ").upper()
        title = prompt_non_empty("Assignment / Task title: ")
        due_date = prompt_date_str("Due date (YYYY-MM-DD): ")

        try:
            task = StudyTask(
                task_id=task_id,
                subject_code=subject_code,
                title=title,
                due_date=due_date,
                is_completed=False,
            )
            self.tasks.append(task)
            self.tasks = sort_tasks(self.tasks)
            print(f"\n[OK] Added task [{task.task_id}] '{task.title}'.")
            self.auto_save()
        except ValueError as exc:
            print(f"\n[!] Failed to add task: {exc}")

    def _toggle_task_flow(self) -> None:
        """Toggle completion status of an assignment by task_id."""
        if not self.tasks:
            print("\n[!] No assignments found.")
            return

        task_id = prompt_non_empty("Enter Task ID to toggle status: ")
        target = task_id.strip().lower()
        for task in self.tasks:
            if task.task_id.lower() == target:
                task.mark_completed(not task.is_completed)
                state = "Completed" if task.is_completed else "Pending"
                print(f"\n[OK] Task [{task.task_id}] marked as {state}.")
                self.auto_save()
                return
        print(f"[!] No task found with ID '{task_id}'.")

    def _delete_task_flow(self) -> None:
        """Delete an assignment by task_id."""
        if not self.tasks:
            print("\n[!] No assignments found.")
            return

        task_id = prompt_non_empty("Enter Task ID to delete: ")
        target = task_id.strip().lower()
        for idx, task in enumerate(self.tasks):
            if task.task_id.lower() == target:
                removed = self.tasks.pop(idx)
                print(f"\n[OK] Deleted task [{removed.task_id}] '{removed.title}'.")
                self.auto_save()
                return
        print(f"[!] No task found with ID '{task_id}'.")

    # ------------------------------------------------------------------
    # Menu 5: Weighted Exam Study Recommender
    # ------------------------------------------------------------------
    def handle_study_recommender(self) -> None:
        """Display ranked exam priority scores and allow customizing formula weights."""
        while True:
            print_banner("WEIGHTED EXAM STUDY RECOMMENDER")
            if not self.subjects:
                print("[!] No subjects found. Enter subjects in Menu [3] first.")
                return

            print(
                "Formula: Priority = (w1 * difficulty) + (w2 * pending_syllabus_pct) "
                "+ (w3 / max(days_until_exam, 1))"
            )
            print(
                f"Active Weights: w1={self.weights['w1']}, w2={self.weights['w2']}, "
                f"w3={self.weights['w3']} | Daily Self-Study Budget: {self.daily_study_hours} hrs/day\n"
            )

            recommendations = generate_study_recommendations(
                self.subjects,
                w1=self.weights["w1"],
                w2=self.weights["w2"],
                w3=self.weights["w3"],
                daily_study_hours=self.daily_study_hours,
            )
            rows = [
                [
                    rec["rank"],
                    rec["code"],
                    rec["name"],
                    f"{rec['difficulty']}/5",
                    f"{rec['pending_pct']:.1f}%",
                    rec["days_until_exam"],
                    f"{rec['priority_score']:.2f}",
                    f"{rec['recommended_daily_hours']:.2f}h/day",
                ]
                for rec in recommendations
            ]
            print(
                render_ascii_table(
                    ["Rank", "Code", "Subject", "Diff", "Pending", "Days Left", "Priority", "Rec. Study"],
                    rows,
                    max_col_width=24,
                )
            )

            print("\n1. Customize Formula Weights & Daily Study Budget")
            print("2. Reset Weights to Defaults")
            print("3. Back to Main Menu")
            choice = prompt_int("Select action (1-3): ", min_val=1, max_val=3)

            if choice == 1:
                self.weights["w1"] = prompt_float(
                    f"Weight w1 for difficulty [current {self.weights['w1']}]: ",
                    min_val=0.0,
                    default=self.weights["w1"],
                )
                self.weights["w2"] = prompt_float(
                    f"Weight w2 for pending syllabus % [current {self.weights['w2']}]: ",
                    min_val=0.0,
                    default=self.weights["w2"],
                )
                self.weights["w3"] = prompt_float(
                    f"Weight w3 for exam urgency [current {self.weights['w3']}]: ",
                    min_val=0.0,
                    default=self.weights["w3"],
                )
                budget = prompt_float(
                    f"Daily self-study hours budget (>0) [current {self.daily_study_hours}]: ",
                    min_val=0.25,
                    default=self.daily_study_hours,
                )
                self.daily_study_hours = budget
                print("\n[OK] Updated recommender weights and study budget.")
            elif choice == 2:
                self.weights = dict(DEFAULT_WEIGHTS)
                self.daily_study_hours = DEFAULT_DAILY_STUDY_HOURS
                print("\n[OK] Restored default weights and daily study budget.")
            else:
                break

    # ------------------------------------------------------------------
    # Menu 6: Study Analytics Report (Pandas & NumPy)
    # ------------------------------------------------------------------
    def handle_analytics_report(self) -> None:
        """Compute and display Pandas & NumPy weekly study and syllabus analytics."""
        print_banner("STUDY ANALYTICS REPORT (PANDAS & NUMPY)")
        report = compute_study_analytics(self.slots, self.subjects)

        total_hrs = report["total_weekly_hours"]
        lecture_hrs = report["lecture_hours"]
        lab_hrs = report["lab_hours"]
        self_hrs = report["self_study_hours"]
        avg_comp = report["avg_completion_pct"]
        ratio = report["lecture_vs_self_ratio"]

        summary_rows = [
            ["Total Weekly Scheduled Hours", f"{total_hrs:.2f} hrs"],
            ["Lecture Hours", f"{lecture_hrs:.2f} hrs"],
            ["Lab Hours", f"{lab_hrs:.2f} hrs"],
            ["Self-Study Hours", f"{self_hrs:.2f} hrs"],
            [
                "Self-Study / Lecture Ratio",
                f"{ratio:.2f}x" if ratio is not None else "N/A (0 Lecture hrs)",
            ],
            ["Average Syllabus Completion", f"{avg_comp:.2f}%"],
        ]
        print("Overall Weekly Summary:")
        print(render_ascii_table(["Metric", "Value"], summary_rows, max_col_width=40))

        breakdown_df = report["subject_breakdown_df"]
        print("\nSubject-Wise Weekly Hours & Syllabus Breakdown:")
        if breakdown_df.empty:
            print(render_ascii_table(["Subject", "Details"], [], max_col_width=24))
        elif "name" in breakdown_df.columns:
            rows = [
                [
                    row["subject_code"],
                    row["name"],
                    f"{row['Lecture']:.2f}h",
                    f"{row['Lab']:.2f}h",
                    f"{row['Self-Study']:.2f}h",
                    f"{row['total_weekly_hours']:.2f}h",
                    f"{row['completion_pct']:.1f}%",
                    f"{row['risk_score']:.2f}",
                ]
                for _, row in breakdown_df.iterrows()
            ]
            print(
                render_ascii_table(
                    ["Code", "Subject", "Lecture", "Lab", "Self-Study", "Total", "Done %", "Risk"],
                    rows,
                    max_col_width=22,
                )
            )
        else:
            rows = [
                [
                    row["subject_code"],
                    f"{row['Lecture']:.2f}h",
                    f"{row['Lab']:.2f}h",
                    f"{row['Self-Study']:.2f}h",
                    f"{row['total_weekly_hours']:.2f}h",
                ]
                for _, row in breakdown_df.iterrows()
            ]
            print(
                render_ascii_table(
                    ["Code", "Lecture", "Lab", "Self-Study", "Total"],
                    rows,
                    max_col_width=22,
                )
            )

        risk_subject = report["highest_risk_subject"]
        if risk_subject is not None:
            print("\n[HIGHEST-RISK / MOST NEGLECTED SUBJECT]")
            print(
                f"  -> {risk_subject['subject_code']} ({risk_subject['name']}) | "
                f"Risk Score: {risk_subject['risk_score']:.2f}\n"
                f"     Syllabus Done: {risk_subject['completion_pct']:.1f}% | "
                f"Self-Study: {risk_subject['self_study_hours']:.2f} hrs/wk | "
                f"Exam In: {risk_subject['days_until_exam']} days"
            )

    # ------------------------------------------------------------------
    # Menu 7: Clear / Reset All Data
    # ------------------------------------------------------------------
    def handle_clear_data(self) -> None:
        """Clear all user timetable slots, subjects, and assignments."""
        print_banner("CLEAR / RESET ALL DATA")
        if not self.slots and not self.subjects and not self.tasks:
            print("[Info] Workspace is already empty.")
            return

        confirm = input(
            "This will permanently clear your timetable, subjects, and tasks. Continue? (y/N): "
        ).strip().lower()
        if confirm not in ("y", "yes"):
            print("[Cancelled] Existing data was kept unchanged.")
            return

        self.slots = []
        self.subjects = []
        self.tasks = []
        print("\n[OK] Cleared all timetable slots, subjects, and assignments.")
        self.auto_save()

    # ------------------------------------------------------------------
    # Main Loop
    # ------------------------------------------------------------------
    def run(self) -> None:
        """Run the interactive CLI menu loop."""
        print_banner("SlotWise")
        print("Designed for Students")
        self.load_initial_data()

        while True:
            print("\n" + "-" * 72)
            print("MAIN MENU")
            print("-" * 72)
            print("  1. View Sorted Weekly Timetable")
            print("  2. Add / Delete Schedule Slot")
            print("  3. Syllabus & Subject Manager")
            print("  4. Assignment & Deadline Tracker")
            print("  5. Weighted Exam Study Recommender")
            print("  6. Study Analytics Report (Pandas & NumPy)")
            print("  7. Clear / Reset All Data")
            print("  8. Save & Exit")
            print("-" * 72)

            try:
                choice = prompt_int("Enter choice (1-8): ", min_val=1, max_val=8)
                if choice == 1:
                    self.handle_view_timetable()
                elif choice == 2:
                    self.handle_manage_slots()
                elif choice == 3:
                    self.handle_subject_manager()
                elif choice == 4:
                    self.handle_task_tracker()
                elif choice == 5:
                    self.handle_study_recommender()
                elif choice == 6:
                    self.handle_analytics_report()
                elif choice == 7:
                    self.handle_clear_data()
                elif choice == 8:
                    ok, messages = self.storage.save_all(
                        self.slots, self.subjects, self.tasks
                    )
                    print("\n" + "\n".join(messages))
                    if ok:
                        print("Goodbye! Best of luck with your semester.")
                    break
            except (KeyboardInterrupt, EOFError):
                print("\n\n[Interrupted] Saving data before exit...")
                self.storage.save_all(self.slots, self.subjects, self.tasks)
                print("Saved. Exiting.")
                break
            except Exception as exc:  # Defensive catch-all so CLI never crashes abruptly.
                print(f"\n[!] Unexpected error: {exc}")


def main() -> None:
    """Application entry point."""
    try:
        cli = StudentProductivityCLI()
        cli.run()
    except (KeyboardInterrupt, EOFError):
        print("\nExiting SlotWise.")
        sys.exit(0)


if __name__ == "__main__":
    main()
