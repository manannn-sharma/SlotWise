"""Persistent storage layer for academic data (JSON) and timetable (CSV)."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import List, Optional, Tuple

from models import ScheduleSlot, StudyTask, Subject


TIMETABLE_FIELDNAMES: Tuple[str, ...] = (
    "slot_id",
    "day",
    "start_time",
    "end_time",
    "subject_code",
    "activity_type",
)


class StorageManager:
    """Manages reading and writing academic data and timetable CSV files."""

    def __init__(self, data_dir: Optional[Path] = None) -> None:
        """Initialize paths inside the data/ directory."""
        base_dir = data_dir if data_dir is not None else Path(__file__).resolve().parent / "data"
        self.data_dir: Path = Path(base_dir)
        self.academic_file: Path = self.data_dir / "academic_data.json"
        self.timetable_file: Path = self.data_dir / "timetable.csv"

    def ensure_data_dir(self) -> None:
        """Create the data/ directory if it does not already exist."""
        self.data_dir.mkdir(parents=True, exist_ok=True)

    def save_academic_data(
        self,
        subjects: List[Subject],
        tasks: List[StudyTask],
    ) -> Tuple[bool, str]:
        """Save Subject and StudyTask objects to data/academic_data.json."""
        self.ensure_data_dir()
        payload = {
            "subjects": [subject.to_dict() for subject in subjects],
            "tasks": [task.to_dict() for task in tasks],
        }
        try:
            with open(self.academic_file, mode="w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2)
            return True, f"Saved academic data to {self.academic_file}."
        except OSError as exc:
            return False, f"Failed to write academic data: {exc}"
        finally:
            pass

    def load_academic_data(self) -> Tuple[List[Subject], List[StudyTask], List[str]]:
        """Load Subject and StudyTask objects from data/academic_data.json."""
        subjects: List[Subject] = []
        tasks: List[StudyTask] = []
        warnings: List[str] = []

        try:
            with open(self.academic_file, mode="r", encoding="utf-8") as f:
                raw_data = json.load(f)
        except FileNotFoundError:
            warnings.append("No saved academic_data.json yet — starting fresh.")
            return subjects, tasks, warnings
        except json.JSONDecodeError as exc:
            warnings.append(
                f"Could not parse {self.academic_file.name} ({exc}) — starting with empty records."
            )
            return subjects, tasks, warnings
        except OSError as exc:
            warnings.append(f"Could not read {self.academic_file.name}: {exc}")
            return subjects, tasks, warnings
        finally:
            pass

        if not isinstance(raw_data, dict):
            warnings.append("Invalid JSON root structure in academic_data.json; expected an object.")
            return subjects, tasks, warnings

        for index, item in enumerate(raw_data.get("subjects", []), start=1):
            try:
                if not isinstance(item, dict):
                    raise ValueError("Subject entry must be a JSON object.")
                subjects.append(Subject.from_dict(item))
            except (KeyError, TypeError, ValueError) as exc:
                warnings.append(f"Skipped invalid subject record #{index}: {exc}")

        for index, item in enumerate(raw_data.get("tasks", []), start=1):
            try:
                if not isinstance(item, dict):
                    raise ValueError("Task entry must be a JSON object.")
                tasks.append(StudyTask.from_dict(item))
            except (KeyError, TypeError, ValueError) as exc:
                warnings.append(f"Skipped invalid task record #{index}: {exc}")

        return subjects, tasks, warnings

    def save_timetable(self, slots: List[ScheduleSlot]) -> Tuple[bool, str]:
        """Save flat ScheduleSlot records to data/timetable.csv."""
        self.ensure_data_dir()
        try:
            with open(
                self.timetable_file,
                mode="w",
                encoding="utf-8",
                newline="",
            ) as f:
                writer = csv.DictWriter(f, fieldnames=list(TIMETABLE_FIELDNAMES))
                writer.writeheader()
                for slot in slots:
                    writer.writerow(slot.to_dict())
            return True, f"Saved timetable to {self.timetable_file}."
        except OSError as exc:
            return False, f"Failed to write timetable CSV: {exc}"
        finally:
            pass

    def load_timetable(self) -> Tuple[List[ScheduleSlot], List[str]]:
        """Load ScheduleSlot records from data/timetable.csv, skipping corrupt rows."""
        slots: List[ScheduleSlot] = []
        warnings: List[str] = []

        try:
            with open(
                self.timetable_file,
                mode="r",
                encoding="utf-8",
                newline="",
            ) as f:
                reader = csv.DictReader(f)
                if reader.fieldnames is None:
                    warnings.append("timetable.csv is empty — loaded 0 slots.")
                    return slots, warnings

                missing_cols = [
                    col for col in TIMETABLE_FIELDNAMES if col not in reader.fieldnames
                ]
                if missing_cols:
                    warnings.append(
                        f"timetable.csv missing required columns {missing_cols}; loaded 0 slots."
                    )
                    return slots, warnings

                for row_num, row in enumerate(reader, start=2):
                    try:
                        if row is None or any(row.get(col) is None for col in TIMETABLE_FIELDNAMES):
                            raise ValueError("Row is missing one or more required fields.")
                        slots.append(ScheduleSlot.from_dict(row))
                    except (KeyError, TypeError, ValueError) as exc:
                        warnings.append(f"Skipped corrupt timetable CSV row {row_num}: {exc}")
        except FileNotFoundError:
            warnings.append("No saved timetable.csv yet — starting with an empty timetable.")
        except csv.Error as exc:
            warnings.append(f"CSV parsing error in {self.timetable_file.name}: {exc}")
        except OSError as exc:
            warnings.append(f"Could not read {self.timetable_file.name}: {exc}")
        finally:
            pass

        return slots, warnings

    def save_all(
        self,
        slots: List[ScheduleSlot],
        subjects: List[Subject],
        tasks: List[StudyTask],
    ) -> Tuple[bool, List[str]]:
        """Persist both academic data and timetable files."""
        ok_academic, msg_academic = self.save_academic_data(subjects, tasks)
        ok_timetable, msg_timetable = self.save_timetable(slots)
        return (ok_academic and ok_timetable), [msg_academic, msg_timetable]

    def load_all(self) -> Tuple[List[ScheduleSlot], List[Subject], List[StudyTask], List[str]]:
        """Load timetable, subjects, and tasks along with any non-fatal warnings."""
        subjects, tasks, academic_warnings = self.load_academic_data()
        slots, timetable_warnings = self.load_timetable()
        return slots, subjects, tasks, academic_warnings + timetable_warnings
