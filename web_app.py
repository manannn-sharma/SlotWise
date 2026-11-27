"""Lightweight HTTP server and JSON API for the SlotWise web frontend."""

from __future__ import annotations

import argparse
import json
import mimetypes
import threading
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import parse_qs, unquote, urlparse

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
from models import ScheduleSlot, StudyTask, Subject
from storage import StorageManager


FRONTEND_DIR = Path(__file__).resolve().parent / "frontend"


class AppState:
    """Thread-safe container holding SlotWise data backed by StorageManager."""

    def __init__(self, storage: Optional[StorageManager] = None) -> None:
        """Load initial data from disk."""
        self.storage = storage if storage is not None else StorageManager()
        self.lock = threading.Lock()
        slots, subjects, tasks, warnings = self.storage.load_all()
        self.slots: List[ScheduleSlot] = sort_slots(slots)
        self.subjects: List[Subject] = subjects
        self.tasks: List[StudyTask] = sort_tasks(tasks)
        self.startup_warnings: List[str] = warnings

    def _subject_name_map(self) -> Dict[str, str]:
        return {subject.code: subject.name for subject in self.subjects}

    def _find_subject(self, code: str) -> Optional[Subject]:
        target = code.strip().upper()
        for subject in self.subjects:
            if subject.code == target:
                return subject
        return None

    def serialize_state(
        self,
        day_filter: Optional[str] = None,
        w1: float = DEFAULT_WEIGHTS["w1"],
        w2: float = DEFAULT_WEIGHTS["w2"],
        w3: float = DEFAULT_WEIGHTS["w3"],
        daily_hours: float = DEFAULT_DAILY_STUDY_HOURS,
    ) -> Dict[str, Any]:
        """Return a JSON-serializable snapshot of timetable, subjects, tasks, and analytics."""
        with self.lock:
            name_map = self._subject_name_map()
            if day_filter and day_filter.lower() != "all":
                visible_slots = filter_slots_by_day(self.slots, day_filter)
            else:
                visible_slots = sort_slots(self.slots)

            slots_payload = [
                {
                    **slot.to_dict(),
                    "duration_hours": round(slot.duration_hours(), 2),
                    "subject_name": name_map.get(slot.subject_code, "-"),
                }
                for slot in visible_slots
            ]

            subjects_payload = [
                {
                    **subject.to_dict(),
                    "completion_pct": subject.completion_percentage(),
                    "pending_pct": subject.pending_percentage(),
                    "days_until_exam": subject.days_until_exam(),
                }
                for subject in self.subjects
            ]

            tasks_payload = [
                {
                    **task.to_dict(),
                    "days_until_due": task.days_until_due(),
                    "subject_name": name_map.get(task.subject_code, "-"),
                }
                for task in sort_tasks(self.tasks)
            ]

            recommendations = generate_study_recommendations(
                self.subjects,
                w1=w1,
                w2=w2,
                w3=w3,
                daily_study_hours=daily_hours,
            )

            raw_analytics = compute_study_analytics(self.slots, self.subjects)
            breakdown_df = raw_analytics["subject_breakdown_df"]
            breakdown_rows = (
                breakdown_df.to_dict(orient="records") if not breakdown_df.empty else []
            )
            analytics_payload = {
                "total_weekly_hours": raw_analytics["total_weekly_hours"],
                "activity_hours": raw_analytics["activity_hours"],
                "lecture_hours": raw_analytics["lecture_hours"],
                "lab_hours": raw_analytics["lab_hours"],
                "self_study_hours": raw_analytics["self_study_hours"],
                "lecture_vs_self_ratio": raw_analytics["lecture_vs_self_ratio"],
                "avg_completion_pct": raw_analytics["avg_completion_pct"],
                "highest_risk_subject": raw_analytics["highest_risk_subject"],
                "subject_breakdown": breakdown_rows,
            }

            return {
                "slots": slots_payload,
                "total_slots_count": len(self.slots),
                "subjects": subjects_payload,
                "tasks": tasks_payload,
                "recommendations": recommendations,
                "analytics": analytics_payload,
                "weights": {"w1": w1, "w2": w2, "w3": w3, "daily_hours": daily_hours},
                "warnings": list(self.startup_warnings),
            }

    def _save(self) -> None:
        ok, messages = self.storage.save_all(self.slots, self.subjects, self.tasks)
        if not ok:
            raise OSError("; ".join(messages))

    def add_schedule_slot(self, data: Dict[str, Any]) -> ScheduleSlot:
        """Validate, detect clashes, add a ScheduleSlot, and persist."""
        with self.lock:
            slot_id = str(data.get("slot_id", "")).strip()
            if not slot_id:
                existing_lower = {s.slot_id.lower() for s in self.slots}
                num = len(self.slots) + 1
                while f"s{num:02d}" in existing_lower:
                    num += 1
                slot_id = f"S{num:02d}"

            new_slot = ScheduleSlot(
                slot_id=slot_id,
                day=str(data.get("day", "")),
                start_time=str(data.get("start_time", "")),
                end_time=str(data.get("end_time", "")),
                subject_code=str(data.get("subject_code", "")),
                activity_type=str(data.get("activity_type", "")),
            )
            self.slots = add_slot(self.slots, new_slot)
            self._save()
            return new_slot

    def remove_schedule_slot(self, slot_id: str) -> None:
        """Delete a ScheduleSlot by ID and persist."""
        with self.lock:
            self.slots = delete_slot(self.slots, slot_id)
            self._save()

    def add_subject(self, data: Dict[str, Any]) -> Subject:
        """Create and persist a new Subject."""
        with self.lock:
            code = str(data.get("code", "")).strip().upper()
            if self._find_subject(code) is not None:
                raise ValueError(f"Subject '{code}' already exists.")

            units_raw = data.get("units", [])
            units_dict: Dict[str, bool] = {}
            if isinstance(units_raw, list):
                for unit_name in units_raw:
                    cleaned = str(unit_name).strip()
                    if cleaned:
                        units_dict[cleaned] = False
            elif isinstance(units_raw, dict):
                units_dict = {str(k).strip(): bool(v) for k, v in units_raw.items() if str(k).strip()}

            raw_diff = data.get("difficulty")
            if raw_diff in (None, ""):
                raise ValueError("Please choose a difficulty rating from 1 to 5.")
            try:
                difficulty = int(raw_diff)
            except (TypeError, ValueError) as exc:
                raise ValueError("Difficulty must be a whole number from 1 to 5.") from exc

            subject = Subject(
                code=code,
                name=str(data.get("name", "")),
                difficulty=difficulty,
                exam_date=str(data.get("exam_date", "")),
                units=units_dict,
            )
            self.subjects.append(subject)
            self._save()
            return subject

    def update_subject_unit(self, data: Dict[str, Any]) -> Subject:
        """Add or update a syllabus unit status on an existing Subject."""
        with self.lock:
            code = str(data.get("code", "")).strip().upper()
            subject = self._find_subject(code)
            if subject is None:
                raise KeyError(f"Subject '{code}' not found.")

            action = str(data.get("action", "toggle")).strip().lower()
            unit_name = str(data.get("unit_name", "")).strip()
            if not unit_name:
                raise ValueError("Unit name cannot be empty.")

            if action == "add":
                subject.add_unit(unit_name, completed=bool(data.get("completed", False)))
            elif action == "delete":
                subject.remove_unit(unit_name)
            elif action == "set":
                subject.set_unit_status(unit_name, bool(data.get("completed", False)))
            else:
                current = subject.units.get(unit_name)
                if current is None:
                    raise KeyError(f"Unit '{unit_name}' not found in '{code}'.")
                subject.set_unit_status(unit_name, not current)

            self._save()
            return subject

    def add_task(self, data: Dict[str, Any]) -> StudyTask:
        """Create and persist a new StudyTask."""
        with self.lock:
            task_id = str(data.get("task_id", "")).strip()
            if not task_id:
                existing_lower = {t.task_id.lower() for t in self.tasks}
                num = len(self.tasks) + 1
                while f"t{num:02d}" in existing_lower:
                    num += 1
                task_id = f"T{num:02d}"

            if any(t.task_id.lower() == task_id.lower() for t in self.tasks):
                raise ValueError(f"Task ID '{task_id}' already exists.")

            task = StudyTask(
                task_id=task_id,
                subject_code=str(data.get("subject_code", "")),
                title=str(data.get("title", "")),
                due_date=str(data.get("due_date", "")),
                is_completed=bool(data.get("is_completed", False)),
            )
            self.tasks.append(task)
            self.tasks = sort_tasks(self.tasks)
            self._save()
            return task

    def toggle_task(self, task_id: str) -> StudyTask:
        """Toggle completion status of a StudyTask."""
        with self.lock:
            target = task_id.strip().lower()
            for task in self.tasks:
                if task.task_id.lower() == target:
                    task.mark_completed(not task.is_completed)
                    self.tasks = sort_tasks(self.tasks)
                    self._save()
                    return task
            raise KeyError(f"No task found with ID '{task_id}'.")

    def remove_subject(self, code: str) -> Subject:
        """Delete a Subject by code and persist."""
        with self.lock:
            target = code.strip().upper()
            for idx, subject in enumerate(self.subjects):
                if subject.code == target:
                    removed = self.subjects.pop(idx)
                    self._save()
                    return removed
            raise KeyError(f"Subject '{code}' not found.")

    def remove_task(self, task_id: str) -> StudyTask:
        """Delete a StudyTask by task_id and persist."""
        with self.lock:
            target = task_id.strip().lower()
            for idx, task in enumerate(self.tasks):
                if task.task_id.lower() == target:
                    removed = self.tasks.pop(idx)
                    self._save()
                    return removed
            raise KeyError(f"No task found with ID '{task_id}'.")

    def clear_all(self) -> None:
        """Clear all user-entered slots, subjects, and tasks."""
        with self.lock:
            self.slots = []
            self.subjects = []
            self.tasks = []
            self.startup_warnings = []
            self._save()


class SlotWiseHandler(BaseHTTPRequestHandler):
    """HTTP request handler serving the SlotWise frontend and JSON API."""

    app_state: AppState

    def log_message(self, format: str, *args: object) -> None:
        """Keep console logging clean and readable."""
        print(f"[Web] {self.address_string()} - {format % args}")

    def _send_json(self, status: int, payload: Dict[str, Any]) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> Dict[str, Any]:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError as exc:
            raise ValueError("Invalid Content-Length header.") from exc
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        parsed = json.loads(raw.decode("utf-8"))
        if not isinstance(parsed, dict):
            raise ValueError("Expected a JSON object in the request body.")
        return parsed

    def _serve_static(self, rel_path: str) -> None:
        target = (FRONTEND_DIR / rel_path).resolve()
        frontend_root = FRONTEND_DIR.resolve()
        if not str(target).startswith(str(frontend_root)) or not target.is_file():
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Static asset not found."})
            return

        content_type, _ = mimetypes.guess_type(str(target))
        if content_type is None:
            content_type = "application/octet-stream"
        data = target.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        """Handle static asset requests and GET /api/state."""
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/":
            self._serve_static("index.html")
            return
        if path in ("/styles.css", "/app.js", "/index.html"):
            self._serve_static(path.lstrip("/"))
            return

        if path == "/api/state":
            query = parse_qs(parsed.query)
            day_filter = query.get("day", ["all"])[0]
            try:
                w1 = float(query.get("w1", [DEFAULT_WEIGHTS["w1"]])[0])
                w2 = float(query.get("w2", [DEFAULT_WEIGHTS["w2"]])[0])
                w3 = float(query.get("w3", [DEFAULT_WEIGHTS["w3"]])[0])
                daily_hours = float(query.get("daily_hours", [DEFAULT_DAILY_STUDY_HOURS])[0])
                state = self.app_state.serialize_state(
                    day_filter=day_filter,
                    w1=w1,
                    w2=w2,
                    w3=w3,
                    daily_hours=daily_hours,
                )
                self._send_json(HTTPStatus.OK, state)
            except ValueError as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown route: {path}"})

    def do_POST(self) -> None:
        """Handle create/update actions via JSON API."""
        path = urlparse(self.path).path
        try:
            data = self._read_json_body()
        except (ValueError, json.JSONDecodeError) as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": f"Invalid JSON: {exc}"})
            return

        try:
            if path == "/api/slots":
                slot = self.app_state.add_schedule_slot(data)
                self._send_json(
                    HTTPStatus.CREATED,
                    {
                        "message": f"Added slot [{slot.slot_id}] {slot.day} {slot.start_time}-{slot.end_time}.",
                        "slot": slot.to_dict(),
                    },
                )
            elif path == "/api/slots/delete":
                slot_id = str(data.get("slot_id", "")).strip()
                if not slot_id:
                    raise ValueError("Slot ID is required.")
                self.app_state.remove_schedule_slot(slot_id)
                self._send_json(HTTPStatus.OK, {"message": f"Deleted slot '{slot_id}'."})
            elif path == "/api/subjects":
                subject = self.app_state.add_subject(data)
                self._send_json(
                    HTTPStatus.CREATED,
                    {
                        "message": f"Added subject {subject.code}: {subject.name}.",
                        "subject": subject.to_dict(),
                    },
                )
            elif path == "/api/subjects/delete":
                code = str(data.get("code", "")).strip()
                if not code:
                    raise ValueError("Subject code is required.")
                removed = self.app_state.remove_subject(code)
                self._send_json(
                    HTTPStatus.OK,
                    {"message": f"Deleted subject '{removed.code}'."},
                )
            elif path == "/api/subjects/unit":
                subject = self.app_state.update_subject_unit(data)
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "message": f"Updated syllabus units for {subject.code} ({subject.completion_percentage():.1f}% complete).",
                        "subject": subject.to_dict(),
                    },
                )
            elif path == "/api/tasks":
                task = self.app_state.add_task(data)
                self._send_json(
                    HTTPStatus.CREATED,
                    {
                        "message": f"Added task [{task.task_id}] {task.title}.",
                        "task": task.to_dict(),
                    },
                )
            elif path == "/api/tasks/delete":
                task_id = str(data.get("task_id", "")).strip()
                if not task_id:
                    raise ValueError("Task ID is required.")
                removed = self.app_state.remove_task(task_id)
                self._send_json(
                    HTTPStatus.OK,
                    {"message": f"Deleted task '{removed.task_id}'."},
                )
            elif path == "/api/tasks/toggle":
                task_id = str(data.get("task_id", ""))
                task = self.app_state.toggle_task(task_id)
                state_label = "Completed" if task.is_completed else "Pending"
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "message": f"Task [{task.task_id}] marked as {state_label}.",
                        "task": task.to_dict(),
                    },
                )
            elif path == "/api/clear":
                self.app_state.clear_all()
                self._send_json(
                    HTTPStatus.OK,
                    {"message": "Cleared all timetable, subject, and assignment data."},
                )
            else:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown route: {path}"})
        except TimeClashError as exc:
            self._send_json(
                HTTPStatus.CONFLICT,
                {
                    "error": str(exc),
                    "clash": True,
                    "conflicts": [s.to_dict() for s in exc.conflicting_slots],
                },
            )
        except KeyError as exc:
            self._send_json(HTTPStatus.NOT_FOUND, {"error": str(exc)})
        except (ValueError, TypeError) as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        except OSError as exc:
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})

    def do_DELETE(self) -> None:
        """Handle slot, subject, and task deletion requests."""
        path = urlparse(self.path).path

        try:
            if path.startswith("/api/slots/"):
                slot_id = unquote(path[len("/api/slots/") :]).strip()
                if not slot_id:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Slot ID is required."})
                    return
                self.app_state.remove_schedule_slot(slot_id)
                self._send_json(HTTPStatus.OK, {"message": f"Deleted slot '{slot_id}'."})
            elif path.startswith("/api/subjects/"):
                code = unquote(path[len("/api/subjects/") :]).strip()
                if not code:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Subject code is required."})
                    return
                removed = self.app_state.remove_subject(code)
                self._send_json(
                    HTTPStatus.OK,
                    {"message": f"Deleted subject '{removed.code}'."},
                )
            elif path.startswith("/api/tasks/"):
                task_id = unquote(path[len("/api/tasks/") :]).strip()
                if not task_id:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Task ID is required."})
                    return
                removed = self.app_state.remove_task(task_id)
                self._send_json(
                    HTTPStatus.OK,
                    {"message": f"Deleted task '{removed.task_id}'."},
                )
            else:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown route: {path}"})
        except KeyError as exc:
            self._send_json(HTTPStatus.NOT_FOUND, {"error": str(exc)})
        except OSError as exc:
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})


def create_server(
    host: str = "127.0.0.1",
    port: int = 8000,
    storage: Optional[StorageManager] = None,
) -> ThreadingHTTPServer:
    """Create and configure a ThreadingHTTPServer bound to host:port."""
    state = AppState(storage=storage)

    class BoundHandler(SlotWiseHandler):
        app_state = state

    return ThreadingHTTPServer((host, port), BoundHandler)


def main() -> None:
    """Run the SlotWise web server and open the browser automatically."""
    parser = argparse.ArgumentParser(description="Run the SlotWise web application.")
    parser.add_argument("--host", default="127.0.0.1", help="Host address to bind.")
    parser.add_argument("--port", type=int, default=8000, help="Port to listen on.")
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Start the server without opening the web browser automatically.",
    )
    args = parser.parse_args()

    try:
        server = create_server(host=args.host, port=args.port)
    except OSError as exc:
        print(
            f"[!] Could not start server on http://{args.host}:{args.port}: {exc}\n"
            f"    If port {args.port} is already in use, try: python web_app.py --port 8080"
        )
        return

    url = f"http://{args.host}:{args.port}"
    print(f"SlotWise Web UI running at {url}")
    print("Press Ctrl+C to stop the server.")

    if not args.no_browser:
        timer = threading.Timer(0.4, lambda: webbrowser.open(url))
        timer.daemon = True
        timer.start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping SlotWise server...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
