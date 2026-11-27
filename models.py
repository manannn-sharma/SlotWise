"""Data models for the Student Productivity Manager & Timetable Sorter."""

from __future__ import annotations

from datetime import date, datetime
from typing import Dict, Optional, Tuple


VALID_DAYS: Tuple[str, ...] = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)

DAY_ORDER: Dict[str, int] = {day: index for index, day in enumerate(VALID_DAYS)}

VALID_ACTIVITY_TYPES: Tuple[str, ...] = ("Lecture", "Lab", "Self-Study")

_DAY_LOOKUP: Dict[str, str] = {day.lower(): day for day in VALID_DAYS}
_ACTIVITY_LOOKUP: Dict[str, str] = {
    "lecture": "Lecture",
    "lab": "Lab",
    "self-study": "Self-Study",
    "self study": "Self-Study",
    "selfstudy": "Self-Study",
}


class ScheduleSlot:
    """Represents a weekly class, lab, or self-study block in the timetable."""

    def __init__(
        self,
        slot_id: str,
        day: str,
        start_time: str,
        end_time: str,
        subject_code: str,
        activity_type: str,
    ) -> None:
        """Initialize and validate a ScheduleSlot instance."""
        self.slot_id = slot_id
        self.day = day
        self.set_time_range(start_time, end_time)
        self.subject_code = subject_code
        self.activity_type = activity_type

    @staticmethod
    def parse_time(time_str: str) -> datetime:
        """Parse a 24-hour HH:MM string into a datetime object."""
        if not isinstance(time_str, str):
            raise ValueError("Please enter the time as text in HH:MM format.")
        cleaned = time_str.strip()
        try:
            return datetime.strptime(cleaned, "%H:%M")
        except ValueError as exc:
            raise ValueError(
                f"'{time_str}' isn't a valid time. Use 24-hour HH:MM format, like 09:30."
            ) from exc

    @staticmethod
    def normalize_day(day: str) -> str:
        """Validate and normalize a weekday name."""
        if not isinstance(day, str):
            raise ValueError("Day must be a valid weekday string.")
        normalized = _DAY_LOOKUP.get(day.strip().lower())
        if not normalized:
            raise ValueError(
                f"Invalid day '{day}'. Must be one of: {', '.join(VALID_DAYS)}."
            )
        return normalized

    @staticmethod
    def normalize_activity_type(activity_type: str) -> str:
        """Validate and normalize an activity type."""
        if not isinstance(activity_type, str):
            raise ValueError("Activity type must be a string.")
        normalized = _ACTIVITY_LOOKUP.get(activity_type.strip().lower())
        if not normalized:
            raise ValueError(
                f"Invalid activity type '{activity_type}'. "
                f"Must be one of: {', '.join(VALID_ACTIVITY_TYPES)}."
            )
        return normalized

    @property
    def slot_id(self) -> str:
        """Return the unique slot identifier."""
        return self._slot_id

    @slot_id.setter
    def slot_id(self, value: str) -> None:
        cleaned = str(value).strip()
        if not cleaned:
            raise ValueError("Slot ID cannot be empty.")
        self._slot_id = cleaned

    @property
    def day(self) -> str:
        """Return the normalized day of the week."""
        return self._day

    @day.setter
    def day(self, value: str) -> None:
        self._day = self.normalize_day(value)

    @property
    def start_time(self) -> str:
        """Return the start time in HH:MM format."""
        return self._start_time

    @property
    def end_time(self) -> str:
        """Return the end time in HH:MM format."""
        return self._end_time

    def set_time_range(self, start_time: str, end_time: str) -> None:
        """Validate and store start and end times together."""
        start_dt = self.parse_time(start_time)
        end_dt = self.parse_time(end_time)
        if end_dt <= start_dt:
            raise ValueError(
                f"End time ({end_time}) needs to be after start time ({start_time})."
            )
        self._start_time = start_dt.strftime("%H:%M")
        self._end_time = end_dt.strftime("%H:%M")

    @property
    def subject_code(self) -> str:
        """Return the course code linked to this slot."""
        return self._subject_code

    @subject_code.setter
    def subject_code(self, value: str) -> None:
        cleaned = str(value).strip().upper()
        if not cleaned:
            raise ValueError("Subject code cannot be empty.")
        self._subject_code = cleaned

    @property
    def activity_type(self) -> str:
        """Return the normalized activity type (Lecture, Lab, Self-Study)."""
        return self._activity_type

    @activity_type.setter
    def activity_type(self, value: str) -> None:
        self._activity_type = self.normalize_activity_type(value)

    def duration_hours(self) -> float:
        """Calculate the slot duration in hours."""
        start_dt = self.parse_time(self._start_time)
        end_dt = self.parse_time(self._end_time)
        seconds = (end_dt - start_dt).total_seconds()
        return round(seconds / 3600.0, 4)

    def overlaps_with(self, other: ScheduleSlot) -> bool:
        """Return True if this slot overlaps in time with another slot on the same day."""
        if self._day != other.day:
            return False
        start_a = self.parse_time(self._start_time)
        end_a = self.parse_time(self._end_time)
        start_b = self.parse_time(other.start_time)
        end_b = self.parse_time(other.end_time)
        # Strict inequality allows adjacent back-to-back slots (e.g., 10:00-11:00 and 11:00-12:00).
        return start_a < end_b and start_b < end_a

    def to_dict(self) -> Dict[str, str]:
        """Serialize the schedule slot into a flat dictionary."""
        return {
            "slot_id": self._slot_id,
            "day": self._day,
            "start_time": self._start_time,
            "end_time": self._end_time,
            "subject_code": self._subject_code,
            "activity_type": self._activity_type,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, str]) -> ScheduleSlot:
        """Deserialize a ScheduleSlot from a dictionary."""
        return cls(
            slot_id=data["slot_id"],
            day=data["day"],
            start_time=data["start_time"],
            end_time=data["end_time"],
            subject_code=data["subject_code"],
            activity_type=data["activity_type"],
        )

    def __repr__(self) -> str:
        return (
            f"ScheduleSlot(slot_id={self._slot_id!r}, day={self._day!r}, "
            f"start_time={self._start_time!r}, end_time={self._end_time!r}, "
            f"subject_code={self._subject_code!r}, activity_type={self._activity_type!r})"
        )


class Subject:
    """Represents an academic course with difficulty, exam date, and unit completion."""

    def __init__(
        self,
        code: str,
        name: str,
        difficulty: int,
        exam_date: str,
        units: Optional[Dict[str, bool]] = None,
    ) -> None:
        """Initialize and validate a Subject instance."""
        self.code = code
        self.name = name
        self.difficulty = difficulty
        self.exam_date = exam_date
        self.units = units if units is not None else {}

    @staticmethod
    def parse_date(date_str: str) -> date:
        """Parse a YYYY-MM-DD date string into a datetime.date object."""
        if not isinstance(date_str, str):
            raise ValueError("Date must be a string in YYYY-MM-DD format.")
        cleaned = date_str.strip()
        try:
            return datetime.strptime(cleaned, "%Y-%m-%d").date()
        except ValueError as exc:
            raise ValueError(
                f"Invalid date '{date_str}'. Expected YYYY-MM-DD format (e.g., 2026-12-15)."
            ) from exc

    @property
    def code(self) -> str:
        """Return the subject code."""
        return self._code

    @code.setter
    def code(self, value: str) -> None:
        cleaned = str(value).strip().upper()
        if not cleaned:
            raise ValueError("Subject code cannot be empty.")
        self._code = cleaned

    @property
    def name(self) -> str:
        """Return the subject title."""
        return self._name

    @name.setter
    def name(self, value: str) -> None:
        cleaned = str(value).strip()
        if not cleaned:
            raise ValueError("Subject name cannot be empty.")
        self._name = cleaned

    @property
    def difficulty(self) -> int:
        """Return the subject difficulty rating (1-5)."""
        return self._difficulty

    @difficulty.setter
    def difficulty(self, value: int) -> None:
        try:
            rating = int(value)
        except (TypeError, ValueError) as exc:
            raise ValueError("Difficulty must be an integer between 1 and 5.") from exc
        if not 1 <= rating <= 5:
            raise ValueError("Difficulty must be between 1 and 5 inclusive.")
        self._difficulty = rating

    @property
    def exam_date(self) -> str:
        """Return the exam date string in YYYY-MM-DD format."""
        return self._exam_date

    @exam_date.setter
    def exam_date(self, value: str) -> None:
        parsed = self.parse_date(value)
        self._exam_date = parsed.strftime("%Y-%m-%d")

    @property
    def units(self) -> Dict[str, bool]:
        """Return a copy of the unit-to-completion dictionary."""
        return dict(self._units)

    @units.setter
    def units(self, value: Dict[str, bool]) -> None:
        if not isinstance(value, dict):
            raise ValueError("Units must be a dictionary mapping unit names to booleans.")
        cleaned_units: Dict[str, bool] = {}
        for unit_name, status in value.items():
            name_str = str(unit_name).strip()
            if not name_str:
                raise ValueError("Unit name cannot be empty.")
            cleaned_units[name_str] = bool(status)
        self._units = cleaned_units

    def add_unit(self, unit_name: str, completed: bool = False) -> None:
        """Add a new syllabus unit if it doesn't already exist."""
        cleaned = str(unit_name).strip()
        if not cleaned:
            raise ValueError("Unit name cannot be empty.")
        if any(existing.lower() == cleaned.lower() for existing in self._units):
            raise ValueError(f"Unit '{cleaned}' already exists in {self._code}.")
        self._units[cleaned] = bool(completed)

    def set_unit_status(self, unit_name: str, completed: bool) -> None:
        """Update the completion boolean of an existing syllabus unit."""
        if unit_name not in self._units:
            raise KeyError(f"Unit '{unit_name}' not found in subject '{self._code}'.")
        self._units[unit_name] = bool(completed)

    def remove_unit(self, unit_name: str) -> None:
        """Delete an existing syllabus unit by name."""
        if unit_name not in self._units:
            raise KeyError(f"Unit '{unit_name}' not found in subject '{self._code}'.")
        del self._units[unit_name]

    def completion_percentage(self) -> float:
        """Return percentage of completed syllabus units (0.0 to 100.0)."""
        if not self._units:
            return 0.0
        completed_count = sum(1 for done in self._units.values() if done)
        return round((completed_count / len(self._units)) * 100.0, 2)

    def pending_percentage(self) -> float:
        """Return percentage of remaining incomplete syllabus units."""
        return round(100.0 - self.completion_percentage(), 2)

    def days_until_exam(self, reference_date: Optional[date] = None) -> int:
        """Return the number of days from reference_date (default today) until the exam."""
        today = reference_date if reference_date is not None else date.today()
        exam_dt = self.parse_date(self._exam_date)
        return (exam_dt - today).days

    def to_dict(self) -> Dict[str, object]:
        """Serialize the Subject into a JSON-compatible dictionary."""
        return {
            "code": self._code,
            "name": self._name,
            "difficulty": self._difficulty,
            "exam_date": self._exam_date,
            "units": dict(self._units),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, object]) -> Subject:
        """Deserialize a Subject from a dictionary."""
        units_raw = data.get("units", {})
        if not isinstance(units_raw, dict):
            raise ValueError("Subject 'units' field must be a dictionary.")
        return cls(
            code=str(data["code"]),
            name=str(data["name"]),
            difficulty=int(data["difficulty"]),  # type: ignore[arg-type]
            exam_date=str(data["exam_date"]),
            units={str(k): bool(v) for k, v in units_raw.items()},
        )

    def __repr__(self) -> str:
        return (
            f"Subject(code={self._code!r}, name={self._name!r}, "
            f"difficulty={self._difficulty}, exam_date={self._exam_date!r})"
        )


class StudyTask:
    """Represents a standalone assignment, lab submission, or study deadline."""

    def __init__(
        self,
        task_id: str,
        subject_code: str,
        title: str,
        due_date: str,
        is_completed: bool = False,
    ) -> None:
        """Initialize and validate a StudyTask instance."""
        self.task_id = task_id
        self.subject_code = subject_code
        self.title = title
        self.due_date = due_date
        self.is_completed = is_completed

    @property
    def task_id(self) -> str:
        """Return the unique task identifier."""
        return self._task_id

    @task_id.setter
    def task_id(self, value: str) -> None:
        cleaned = str(value).strip()
        if not cleaned:
            raise ValueError("Task ID cannot be empty.")
        self._task_id = cleaned

    @property
    def subject_code(self) -> str:
        """Return the associated course code."""
        return self._subject_code

    @subject_code.setter
    def subject_code(self, value: str) -> None:
        cleaned = str(value).strip().upper()
        if not cleaned:
            raise ValueError("Subject code cannot be empty.")
        self._subject_code = cleaned

    @property
    def title(self) -> str:
        """Return the task title or description."""
        return self._title

    @title.setter
    def title(self, value: str) -> None:
        cleaned = str(value).strip()
        if not cleaned:
            raise ValueError("Task title cannot be empty.")
        self._title = cleaned

    @property
    def due_date(self) -> str:
        """Return the task due date in YYYY-MM-DD format."""
        return self._due_date

    @due_date.setter
    def due_date(self, value: str) -> None:
        parsed = Subject.parse_date(value)
        self._due_date = parsed.strftime("%Y-%m-%d")

    @property
    def is_completed(self) -> bool:
        """Return whether the task has been completed."""
        return self._is_completed

    @is_completed.setter
    def is_completed(self, value: bool) -> None:
        self._is_completed = bool(value)

    def mark_completed(self, completed: bool = True) -> None:
        """Set the completion status of the task."""
        self._is_completed = bool(completed)

    def days_until_due(self, reference_date: Optional[date] = None) -> int:
        """Return days remaining until the task due date."""
        today = reference_date if reference_date is not None else date.today()
        due_dt = Subject.parse_date(self._due_date)
        return (due_dt - today).days

    def to_dict(self) -> Dict[str, object]:
        """Serialize the StudyTask into a JSON-compatible dictionary."""
        return {
            "task_id": self._task_id,
            "subject_code": self._subject_code,
            "title": self._title,
            "due_date": self._due_date,
            "is_completed": self._is_completed,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, object]) -> StudyTask:
        """Deserialize a StudyTask from a dictionary."""
        return cls(
            task_id=str(data["task_id"]),
            subject_code=str(data["subject_code"]),
            title=str(data["title"]),
            due_date=str(data["due_date"]),
            is_completed=bool(data.get("is_completed", False)),
        )

    def __repr__(self) -> str:
        return (
            f"StudyTask(task_id={self._task_id!r}, subject_code={self._subject_code!r}, "
            f"title={self._title!r}, due_date={self._due_date!r}, "
            f"is_completed={self._is_completed})"
        )
