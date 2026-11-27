"""Core timetable sorting, clash detection, study recommender, and analytics engine."""

from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from models import DAY_ORDER, ScheduleSlot, StudyTask, Subject


DEFAULT_WEIGHTS: Dict[str, float] = {
    "w1": 2.0,   # Difficulty weight (1-5)
    "w2": 0.15,  # Pending syllabus percentage weight (0-100)
    "w3": 50.0,  # Urgency weight (1 / max(days_until_exam, 1))
}

DEFAULT_DAILY_STUDY_HOURS: float = 4.0


class TimeClashError(Exception):
    """Raised when a schedule slot overlaps with an existing slot on the same day."""

    def __init__(
        self,
        new_slot: ScheduleSlot,
        conflicting_slots: List[ScheduleSlot],
    ) -> None:
        """Initialize TimeClashError with detailed conflict context."""
        self.new_slot = new_slot
        self.conflicting_slots = conflicting_slots
        conflict_desc = "; ".join(
            f"[{s.slot_id}] {s.subject_code} ({s.activity_type}) "
            f"{s.start_time}-{s.end_time}"
            for s in conflicting_slots
        )
        message = (
            f"Schedule clash on {new_slot.day} for {new_slot.subject_code} "
            f"({new_slot.start_time}-{new_slot.end_time}) — overlaps with {conflict_desc}."
        )
        super().__init__(message)


def sort_slots(slots: List[ScheduleSlot]) -> List[ScheduleSlot]:
    """Sort schedule slots chronologically by day (Mon-Sun) and start_time."""
    # Sort key maps weekday to 0..6 and parses HH:MM strings so times compare chronologically.
    return sorted(
        slots,
        key=lambda slot: (
            DAY_ORDER[slot.day],
            ScheduleSlot.parse_time(slot.start_time),
            ScheduleSlot.parse_time(slot.end_time),
        ),
    )


def detect_clashes(
    candidate_slot: ScheduleSlot,
    existing_slots: List[ScheduleSlot],
    ignore_slot_id: Optional[str] = None,
) -> List[ScheduleSlot]:
    """Return all existing slots that overlap in time with candidate_slot."""
    clashes: List[ScheduleSlot] = []
    for slot in existing_slots:
        if ignore_slot_id is not None and slot.slot_id == ignore_slot_id:
            continue
        if candidate_slot.overlaps_with(slot):
            clashes.append(slot)
    return sort_slots(clashes)


def add_slot(slots: List[ScheduleSlot], new_slot: ScheduleSlot) -> List[ScheduleSlot]:
    """Validate for duplicate IDs and time clashes, then add and return sorted slots."""
    if any(existing.slot_id.lower() == new_slot.slot_id.lower() for existing in slots):
        raise ValueError(f"Slot ID '{new_slot.slot_id}' already exists.")

    clashes = detect_clashes(new_slot, slots)
    if clashes:
        raise TimeClashError(new_slot, clashes)

    updated = list(slots)
    updated.append(new_slot)
    return sort_slots(updated)


def delete_slot(slots: List[ScheduleSlot], slot_id: str) -> List[ScheduleSlot]:
    """Remove a slot by slot_id (case-insensitive) and return remaining sorted slots."""
    target = slot_id.strip().lower()
    remaining = [slot for slot in slots if slot.slot_id.lower() != target]
    if len(remaining) == len(slots):
        raise KeyError(f"No schedule slot found with ID '{slot_id}'.")
    return sort_slots(remaining)


def filter_slots_by_day(slots: List[ScheduleSlot], day: str) -> List[ScheduleSlot]:
    """Filter schedule slots for a specific weekday and return them sorted by time."""
    normalized_day = ScheduleSlot.normalize_day(day)
    filtered = [slot for slot in slots if slot.day == normalized_day]
    return sort_slots(filtered)


def sort_tasks(tasks: List[StudyTask]) -> List[StudyTask]:
    """Sort study tasks by completion status (pending first) and due date."""
    return sorted(
        tasks,
        key=lambda task: (task.is_completed, Subject.parse_date(task.due_date), task.task_id),
    )


def generate_study_recommendations(
    subjects: List[Subject],
    w1: float = DEFAULT_WEIGHTS["w1"],
    w2: float = DEFAULT_WEIGHTS["w2"],
    w3: float = DEFAULT_WEIGHTS["w3"],
    daily_study_hours: float = DEFAULT_DAILY_STUDY_HOURS,
    reference_date: Optional[date] = None,
) -> List[Dict[str, Any]]:
    """Rank subjects by weighted Priority Score and recommend daily study hours.

    Formula:
        Priority = (w1 * difficulty) + (w2 * pending_syllabus_pct)
                   + (w3 / max(days_until_exam, 1))
    """
    if not subjects:
        return []
    if w1 < 0 or w2 < 0 or w3 < 0:
        raise ValueError("Formula weights (w1, w2, w3) must be non-negative.")
    if daily_study_hours <= 0:
        raise ValueError("Daily study hours budget must be greater than zero.")

    scored_entries: List[Dict[str, Any]] = []
    for subject in subjects:
        completion_pct = subject.completion_percentage()
        pending_pct = subject.pending_percentage()
        days_left = subject.days_until_exam(reference_date=reference_date)
        urgency_denominator = max(days_left, 1)

        # Weighted sum balancing inherent difficulty, unfinished syllabus, and exam proximity.
        priority_score = (
            (w1 * subject.difficulty)
            + (w2 * pending_pct)
            + (w3 / urgency_denominator)
        )

        scored_entries.append(
            {
                "code": subject.code,
                "name": subject.name,
                "difficulty": subject.difficulty,
                "exam_date": subject.exam_date,
                "days_until_exam": days_left,
                "completion_pct": round(completion_pct, 2),
                "pending_pct": round(pending_pct, 2),
                "priority_score": round(priority_score, 2),
            }
        )

    scored_entries.sort(
        key=lambda entry: (-entry["priority_score"], entry["days_until_exam"], entry["code"])
    )

    total_priority = sum(entry["priority_score"] for entry in scored_entries)
    for rank, entry in enumerate(scored_entries, start=1):
        entry["rank"] = rank
        if total_priority > 0:
            share = entry["priority_score"] / total_priority
        else:
            share = 1.0 / len(scored_entries)
        entry["recommended_daily_hours"] = round(share * daily_study_hours, 2)

    return scored_entries


def slots_to_dataframe(slots: List[ScheduleSlot]) -> pd.DataFrame:
    """Convert ScheduleSlot objects into a pandas DataFrame with calculated durations."""
    columns = [
        "slot_id",
        "day",
        "start_time",
        "end_time",
        "subject_code",
        "activity_type",
        "duration_hours",
    ]
    if not slots:
        return pd.DataFrame(columns=columns)

    records = []
    for slot in sort_slots(slots):
        record = slot.to_dict()
        record["duration_hours"] = slot.duration_hours()
        records.append(record)

    df = pd.DataFrame(records, columns=columns)
    df["duration_hours"] = df["duration_hours"].astype(float)
    return df


def subjects_to_dataframe(
    subjects: List[Subject],
    reference_date: Optional[date] = None,
) -> pd.DataFrame:
    """Convert Subject objects into a pandas DataFrame with syllabus and exam metrics."""
    columns = [
        "subject_code",
        "name",
        "difficulty",
        "exam_date",
        "days_until_exam",
        "total_units",
        "completed_units",
        "completion_pct",
        "pending_pct",
    ]
    if not subjects:
        return pd.DataFrame(columns=columns)

    records = []
    for subject in subjects:
        units = subject.units
        records.append(
            {
                "subject_code": subject.code,
                "name": subject.name,
                "difficulty": subject.difficulty,
                "exam_date": subject.exam_date,
                "days_until_exam": subject.days_until_exam(reference_date=reference_date),
                "total_units": len(units),
                "completed_units": sum(1 for done in units.values() if done),
                "completion_pct": subject.completion_percentage(),
                "pending_pct": subject.pending_percentage(),
            }
        )

    return pd.DataFrame(records, columns=columns)


def compute_study_analytics(
    slots: List[ScheduleSlot],
    subjects: List[Subject],
    reference_date: Optional[date] = None,
) -> Dict[str, Any]:
    """Compute Pandas & NumPy analytics for timetable hours, syllabus progress, and risk."""
    slots_df = slots_to_dataframe(slots)
    subjects_df = subjects_to_dataframe(subjects, reference_date=reference_date)

    # 1. Activity-type breakdown (Lecture vs. Lab vs. Self-Study).
    activity_hours: Dict[str, float] = {"Lecture": 0.0, "Lab": 0.0, "Self-Study": 0.0}
    total_weekly_hours = 0.0
    if not slots_df.empty:
        grouped_activity = slots_df.groupby("activity_type")["duration_hours"].sum()
        for act_type, hours in grouped_activity.items():
            activity_hours[str(act_type)] = round(float(hours), 2)
        total_weekly_hours = round(float(np.sum(slots_df["duration_hours"].to_numpy())), 2)

    lecture_hours = activity_hours["Lecture"]
    self_study_hours = activity_hours["Self-Study"]
    lab_hours = activity_hours["Lab"]
    lecture_vs_self_ratio = (
        round(self_study_hours / lecture_hours, 2) if lecture_hours > 0 else None
    )

    # 2. Weekly hours per subject across all activity types.
    if not slots_df.empty:
        subject_hours_df = (
            slots_df.pivot_table(
                index="subject_code",
                columns="activity_type",
                values="duration_hours",
                aggfunc="sum",
                fill_value=0.0,
            )
            .reset_index()
        )
        for act in ("Lecture", "Lab", "Self-Study"):
            if act not in subject_hours_df.columns:
                subject_hours_df[act] = 0.0
        subject_hours_df["total_weekly_hours"] = (
            subject_hours_df["Lecture"]
            + subject_hours_df["Lab"]
            + subject_hours_df["Self-Study"]
        ).round(2)
    else:
        subject_hours_df = pd.DataFrame(
            columns=["subject_code", "Lecture", "Lab", "Self-Study", "total_weekly_hours"]
        )

    # 3. Merge subject metadata with weekly hours and compute risk/neglect metrics.
    avg_completion = 0.0
    highest_risk_subject: Optional[Dict[str, Any]] = None

    if not subjects_df.empty:
        avg_completion = round(float(np.mean(subjects_df["completion_pct"].to_numpy())), 2)
        merged_df = subjects_df.merge(subject_hours_df, on="subject_code", how="left")
        for col in ("Lecture", "Lab", "Self-Study", "total_weekly_hours"):
            merged_df[col] = merged_df[col].fillna(0.0).round(2)

        # Risk score combines priority (difficulty + pending% + exam urgency) and low self-study hours.
        urgency = 50.0 / np.maximum(merged_df["days_until_exam"].to_numpy(dtype=float), 1.0)
        base_priority = (
            (DEFAULT_WEIGHTS["w1"] * merged_df["difficulty"].to_numpy(dtype=float))
            + (DEFAULT_WEIGHTS["w2"] * merged_df["pending_pct"].to_numpy(dtype=float))
            + urgency
        )
        # Penalize subjects receiving minimal dedicated self-study time.
        self_study_penalty = 5.0 / (merged_df["Self-Study"].to_numpy(dtype=float) + 1.0)
        merged_df["risk_score"] = np.round(base_priority + self_study_penalty, 2)
        merged_df = merged_df.sort_values(
            by=["risk_score", "completion_pct", "Self-Study"],
            ascending=[False, True, True],
        ).reset_index(drop=True)

        top_row = merged_df.iloc[0]
        highest_risk_subject = {
            "subject_code": str(top_row["subject_code"]),
            "name": str(top_row["name"]),
            "completion_pct": float(top_row["completion_pct"]),
            "self_study_hours": float(top_row["Self-Study"]),
            "total_weekly_hours": float(top_row["total_weekly_hours"]),
            "days_until_exam": int(top_row["days_until_exam"]),
            "risk_score": float(top_row["risk_score"]),
        }
        subject_breakdown_df = merged_df
    else:
        subject_breakdown_df = subject_hours_df

    return {
        "total_weekly_hours": total_weekly_hours,
        "activity_hours": activity_hours,
        "lecture_hours": lecture_hours,
        "lab_hours": lab_hours,
        "self_study_hours": self_study_hours,
        "lecture_vs_self_ratio": lecture_vs_self_ratio,
        "avg_completion_pct": avg_completion,
        "highest_risk_subject": highest_risk_subject,
        "subject_breakdown_df": subject_breakdown_df,
        "slots_df": slots_df,
        "subjects_df": subjects_df,
    }
