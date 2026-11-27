"use strict";

const state = {
  dayFilter: "all",
  weights: {
    w1: 2.0,
    w2: 0.15,
    w3: 50.0,
    daily_hours: 4.0,
  },
  data: null,
};

function escapeHtml(value) {
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function showToast(message, type = "success") {
  const toast = document.getElementById("toast");
  toast.textContent = message;
  toast.className = `toast ${type}`;
  clearTimeout(showToast._timer);
  showToast._timer = setTimeout(() => {
    toast.classList.add("hidden");
  }, 4000);
}

function setFormAlert(elementId, message) {
  const box = document.getElementById(elementId);
  if (!message) {
    box.textContent = "";
    box.classList.add("hidden");
    return;
  }
  box.textContent = message;
  box.classList.remove("hidden");
}

async function apiRequest(url, options = {}) {
  const response = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new Error(payload.error || `Request failed (${response.status})`);
    error.status = response.status;
    error.payload = payload;
    throw error;
  }
  return payload;
}

async function refreshState() {
  const params = new URLSearchParams({
    day: state.dayFilter,
    w1: String(state.weights.w1),
    w2: String(state.weights.w2),
    w3: String(state.weights.w3),
    daily_hours: String(state.weights.daily_hours),
  });
  state.data = await apiRequest(`/api/state?${params.toString()}`);
  renderAll();
}

function activityBadgeClass(activityType) {
  if (activityType === "Lecture") return "badge badge-lecture";
  if (activityType === "Lab") return "badge badge-lab";
  return "badge badge-self-study";
}

function renderKpis() {
  const { analytics, subjects, tasks } = state.data;
  document.getElementById("kpi-weekly-hours").textContent =
    `${Number(analytics.total_weekly_hours || 0).toFixed(1)} hrs`;
  document.getElementById("kpi-hours-split").textContent =
    `${Number(analytics.lecture_hours || 0).toFixed(1)}h Lecture · ` +
    `${Number(analytics.lab_hours || 0).toFixed(1)}h Lab · ` +
    `${Number(analytics.self_study_hours || 0).toFixed(1)}h Self-Study`;

  document.getElementById("kpi-avg-completion").textContent =
    `${Number(analytics.avg_completion_pct || 0).toFixed(1)}%`;
  document.getElementById("kpi-subject-count").textContent =
    `${subjects.length} active ${subjects.length === 1 ? "course" : "courses"}`;

  const pendingCount = tasks.filter((t) => !t.is_completed).length;
  document.getElementById("kpi-pending-tasks").textContent = String(pendingCount);
  document.getElementById("kpi-total-tasks").textContent =
    `${tasks.length} total ${tasks.length === 1 ? "task" : "tasks"}`;

  const risk = analytics.highest_risk_subject;
  const riskNameEl = document.getElementById("kpi-risk-subject");
  const riskMetaEl = document.getElementById("kpi-risk-meta");
  if (risk) {
    riskNameEl.textContent = `${risk.subject_code} · ${risk.name}`;
    riskMetaEl.textContent =
      `${risk.completion_pct.toFixed(0)}% done · Exam in ${risk.days_until_exam}d`;
  } else {
    riskNameEl.textContent = "—";
    riskMetaEl.textContent = "No courses added yet";
  }
}

function renderSubjectDatalist() {
  const datalist = document.getElementById("subject-code-options");
  datalist.innerHTML = state.data.subjects
    .map(
      (s) =>
        `<option value="${escapeHtml(s.code)}">${escapeHtml(s.code)} — ${escapeHtml(s.name)}</option>`
    )
    .join("");
}

function renderTimetable() {
  const tbody = document.getElementById("timetable-tbody");
  const slots = state.data.slots;
  const totalLabel =
    state.dayFilter === "all"
      ? `${slots.length} slots`
      : `${slots.length} on ${state.dayFilter}`;
  document.getElementById("timetable-total-badge").textContent = totalLabel;

  if (!slots.length) {
    tbody.innerHTML =
      `<tr><td colspan="7" class="empty-cell">No timetable slots entered yet. Enter your classes, labs, or self-study blocks on the right.</td></tr>`;
    return;
  }

  tbody.innerHTML = slots
    .map(
      (slot) => `
      <tr>
        <td class="mono">${escapeHtml(slot.slot_id)}</td>
        <td>${escapeHtml(slot.day)}</td>
        <td class="mono">${escapeHtml(slot.start_time)} – ${escapeHtml(slot.end_time)}</td>
        <td>${Number(slot.duration_hours).toFixed(2)}h</td>
        <td>
          <div class="sub-name-cell">
            <strong class="mono">${escapeHtml(slot.subject_code)}</strong>
            <small>${escapeHtml(slot.subject_name)}</small>
          </div>
        </td>
        <td><span class="${activityBadgeClass(slot.activity_type)}">${escapeHtml(slot.activity_type)}</span></td>
        <td class="text-right">
          <button class="btn btn-danger-ghost" data-delete-slot="${escapeHtml(slot.slot_id)}" type="button">
            Delete
          </button>
        </td>
      </tr>
    `
    )
    .join("");
}

function formatExamCountdown(days) {
  if (days < 0) return `${Math.abs(days)}d ago`;
  if (days === 0) return "Exam today";
  return `${days}d to exam`;
}

function renderSubjects() {
  const grid = document.getElementById("subjects-grid");
  const subjects = state.data.subjects;

  if (!subjects.length) {
    grid.innerHTML = `<p class="muted">No subjects entered yet. Enter your course details and syllabus units using the form on the right.</p>`;
    return;
  }

  grid.innerHTML = subjects
    .map((subj) => {
      const unitEntries = Object.entries(subj.units || {});
      const doneCount = unitEntries.filter(([, done]) => done).length;
      const unitsHtml = unitEntries.length
        ? unitEntries
            .map(
              ([unitName, done]) => `
            <li class="unit-item">
              <label>
                <input
                  type="checkbox"
                  data-unit-code="${escapeHtml(subj.code)}"
                  data-unit-name="${escapeHtml(unitName)}"
                  ${done ? "checked" : ""}
                />
                <span class="${done ? "unit-done" : ""}">${escapeHtml(unitName)}</span>
              </label>
              <button
                class="unit-remove-btn"
                type="button"
                data-delete-unit-code="${escapeHtml(subj.code)}"
                data-delete-unit-name="${escapeHtml(unitName)}"
                title="Delete unit"
                aria-label="Delete ${escapeHtml(unitName)}"
              >
                &times;
              </button>
            </li>
          `
            )
            .join("")
        : `<li class="muted" style="font-size:0.82rem;">No syllabus units yet.</li>`;

      const daysBadge =
        subj.days_until_exam <= 7 ? "badge badge-urgent" : "badge badge-neutral";

      return `
        <article class="subject-card">
          <div class="subject-card-head">
            <div>
              <span class="mono muted">${escapeHtml(subj.code)} · Diff ${subj.difficulty}/5</span>
              <h3>${escapeHtml(subj.name)}</h3>
            </div>
            <div class="subject-card-meta">
              <span class="${daysBadge}">${formatExamCountdown(subj.days_until_exam)}</span>
              <button
                class="btn btn-danger-ghost"
                data-delete-subject="${escapeHtml(subj.code)}"
                type="button"
                title="Delete subject"
              >
                Delete
              </button>
            </div>
          </div>

          <div class="progress-row">
            <div class="progress-meta">
              <span>${doneCount}/${unitEntries.length} units</span>
              <span>${Number(subj.completion_pct).toFixed(1)}%</span>
            </div>
            <div class="progress-track">
              <div class="progress-fill" style="width:${Math.min(100, Math.max(0, subj.completion_pct))}%"></div>
            </div>
          </div>

          <ul class="unit-list">${unitsHtml}</ul>

          <form class="add-unit-form" data-add-unit-code="${escapeHtml(subj.code)}">
            <input type="text" name="unit_name" placeholder="Add new unit..." required />
            <button class="btn btn-outline btn-sm" type="submit">Add</button>
          </form>
        </article>
      `;
    })
    .join("");
}

function renderTasks() {
  const tbody = document.getElementById("tasks-tbody");
  const tasks = state.data.tasks;

  if (!tasks.length) {
    tbody.innerHTML =
      `<tr><td colspan="7" class="empty-cell">No assignments entered yet. Use the form on the right to add your deadlines.</td></tr>`;
    return;
  }

  tbody.innerHTML = tasks
    .map((task) => {
      const countdown =
        task.days_until_due < 0
          ? `${Math.abs(task.days_until_due)}d overdue`
          : task.days_until_due === 0
            ? "Due today"
            : `${task.days_until_due}d left`;

      const statusBadge = task.is_completed
        ? `<span class="badge badge-done">Completed</span>`
        : `<span class="badge ${task.days_until_due <= 2 ? "badge-urgent" : "badge-pending"}">${escapeHtml(countdown)}</span>`;

      return `
        <tr>
          <td>
            <input
              class="task-check"
              type="checkbox"
              data-toggle-task="${escapeHtml(task.task_id)}"
              ${task.is_completed ? "checked" : ""}
              aria-label="Toggle ${escapeHtml(task.title)}"
            />
          </td>
          <td class="mono">${escapeHtml(task.task_id)}</td>
          <td class="mono">${escapeHtml(task.subject_code)}</td>
          <td class="${task.is_completed ? "task-title-done" : ""}">${escapeHtml(task.title)}</td>
          <td class="mono">${escapeHtml(task.due_date)}</td>
          <td>${statusBadge}</td>
          <td class="text-right">
            <button class="btn btn-danger-ghost" data-delete-task="${escapeHtml(task.task_id)}" type="button">
              Delete
            </button>
          </td>
        </tr>
      `;
    })
    .join("");
}

function renderRecommender() {
  const tbody = document.getElementById("recommender-tbody");
  const recs = state.data.recommendations;

  if (!recs.length) {
    tbody.innerHTML =
      `<tr><td colspan="7" class="empty-cell">Add subjects to generate exam study recommendations.</td></tr>`;
    return;
  }

  const maxHours = Math.max(...recs.map((r) => r.recommended_daily_hours), 1);
  tbody.innerHTML = recs
    .map((rec) => {
      const pctWidth = Math.round((rec.recommended_daily_hours / maxHours) * 100);
      const examText =
        rec.days_until_exam < 0
          ? `${Math.abs(rec.days_until_exam)}d ago`
          : rec.days_until_exam === 0
            ? "Today"
            : `${rec.days_until_exam} days`;
      return `
        <tr>
          <td><strong>#${rec.rank}</strong></td>
          <td>
            <div class="sub-name-cell">
              <strong>${escapeHtml(rec.name)}</strong>
              <small class="mono">${escapeHtml(rec.code)}</small>
            </div>
          </td>
          <td>${rec.difficulty} / 5</td>
          <td>${Number(rec.pending_pct).toFixed(1)}%</td>
          <td>${examText}</td>
          <td><strong>${Number(rec.priority_score).toFixed(2)}</strong></td>
          <td>
            <div class="study-bar-wrap">
              <strong class="mono">${Number(rec.recommended_daily_hours).toFixed(2)}h/day</strong>
              <div class="study-bar-track">
                <div class="progress-fill" style="width:${pctWidth}%"></div>
              </div>
            </div>
          </td>
        </tr>
      `;
    })
    .join("");
}

function renderAnalytics() {
  const { analytics } = state.data;
  const barsContainer = document.getElementById("activity-bars");
  const total = Math.max(Number(analytics.total_weekly_hours || 0), 0.01);

  const items = [
    { label: "Lecture", hours: Number(analytics.lecture_hours || 0), cls: "bar-fill-lecture" },
    { label: "Lab", hours: Number(analytics.lab_hours || 0), cls: "bar-fill-lab" },
    { label: "Self-Study", hours: Number(analytics.self_study_hours || 0), cls: "bar-fill-self" },
  ];

  barsContainer.innerHTML =
    items
      .map((item) => {
        const pct = analytics.total_weekly_hours > 0 ? (item.hours / total) * 100 : 0;
        return `
          <div class="bar-row">
            <div class="bar-label">
              <span>${item.label}</span>
              <span class="mono">${item.hours.toFixed(2)} hrs (${pct.toFixed(0)}%)</span>
            </div>
            <div class="bar-track">
              <div class="${item.cls}" style="width:${pct.toFixed(1)}%;height:100%"></div>
            </div>
          </div>
        `;
      })
      .join("") +
    `<div class="analytics-ratio">
      Self-Study / Lecture Ratio: <strong>${
        analytics.lecture_vs_self_ratio !== null
          ? `${Number(analytics.lecture_vs_self_ratio).toFixed(2)}x`
          : "N/A"
      }</strong> · Average Syllabus Completion: <strong>${Number(
        analytics.avg_completion_pct || 0
      ).toFixed(1)}%</strong>
    </div>`;

  const riskBox = document.getElementById("risk-callout");
  const risk = analytics.highest_risk_subject;
  if (!risk) {
    riskBox.innerHTML = `<p class="muted" style="margin:0;">No subjects available to analyze risk.</p>`;
  } else {
    riskBox.innerHTML = `
      <h3>${escapeHtml(risk.subject_code)} — ${escapeHtml(risk.name)}</h3>
      <p style="margin:0;font-size:0.86rem;color:#78350f;">
        Flagged for immediate focus based on exam proximity, difficulty, pending syllabus, and weekly self-study allocation.
      </p>
      <div class="risk-stats">
        <div><strong>Risk Score:</strong> ${Number(risk.risk_score).toFixed(2)}</div>
        <div><strong>Exam In:</strong> ${risk.days_until_exam} days</div>
        <div><strong>Syllabus Done:</strong> ${Number(risk.completion_pct).toFixed(1)}%</div>
        <div><strong>Self-Study:</strong> ${Number(risk.self_study_hours).toFixed(2)} hrs/wk</div>
      </div>
    `;
  }

  const tbody = document.getElementById("analytics-tbody");
  const rows = analytics.subject_breakdown || [];
  if (!rows.length) {
    tbody.innerHTML =
      `<tr><td colspan="8" class="empty-cell">No analytics data available yet.</td></tr>`;
    return;
  }

  tbody.innerHTML = rows
    .map((row) => `
      <tr>
        <td class="mono">${escapeHtml(row.subject_code)}</td>
        <td>${escapeHtml(row.name || "—")}</td>
        <td class="mono">${Number(row.Lecture || 0).toFixed(2)}h</td>
        <td class="mono">${Number(row.Lab || 0).toFixed(2)}h</td>
        <td class="mono">${Number(row["Self-Study"] || 0).toFixed(2)}h</td>
        <td class="mono"><strong>${Number(row.total_weekly_hours || 0).toFixed(2)}h</strong></td>
        <td>${row.completion_pct !== undefined ? `${Number(row.completion_pct).toFixed(1)}%` : "—"}</td>
        <td><strong>${row.risk_score !== undefined ? Number(row.risk_score).toFixed(2) : "—"}</strong></td>
      </tr>
    `)
    .join("");
}

function renderAll() {
  if (!state.data) return;
  renderKpis();
  renderSubjectDatalist();
  renderTimetable();
  renderSubjects();
  renderTasks();
  renderRecommender();
  renderAnalytics();
}

function setupEventListeners() {
  // Navigation tabs
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = btn.dataset.tab;
      document.querySelectorAll(".tab-btn").forEach((b) => {
        b.classList.toggle("active", b === btn);
        b.setAttribute("aria-selected", b === btn ? "true" : "false");
      });
      document.querySelectorAll(".tab-panel").forEach((panel) => {
        panel.classList.toggle("active", panel.id === `tab-${target}`);
      });
    });
  });

  // Day filter pills
  document.getElementById("day-filters").addEventListener("click", async (event) => {
    const pill = event.target.closest(".filter-pill");
    if (!pill) return;
    state.dayFilter = pill.dataset.day;
    document.querySelectorAll(".filter-pill").forEach((p) => {
      p.classList.toggle("active", p === pill);
    });
    try {
      await refreshState();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  // Header actions
  document.getElementById("btn-refresh").addEventListener("click", async () => {
    try {
      await refreshState();
      showToast("Refreshed workspace data.");
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  document.getElementById("btn-clear-all").addEventListener("click", async (event) => {
    const btn = event.currentTarget;
    if (
      state.data &&
      state.data.total_slots_count === 0 &&
      state.data.subjects.length === 0 &&
      state.data.tasks.length === 0
    ) {
      showToast("Workspace is already empty.");
      return;
    }
    if (btn.dataset.armed !== "true") {
      btn.dataset.armed = "true";
      btn.textContent = "Confirm Clear All?";
      btn.classList.add("btn-danger-armed");
      clearTimeout(btn._armTimer);
      btn._armTimer = setTimeout(() => {
        btn.dataset.armed = "false";
        btn.textContent = "Clear All Data";
        btn.classList.remove("btn-danger-armed");
      }, 4000);
      return;
    }
    clearTimeout(btn._armTimer);
    btn.dataset.armed = "false";
    btn.textContent = "Clear All Data";
    btn.classList.remove("btn-danger-armed");
    try {
      const res = await apiRequest("/api/clear", { method: "POST", body: "{}" });
      setFormAlert("slot-error", "");
      setFormAlert("subject-error", "");
      setFormAlert("task-error", "");
      await refreshState();
      showToast(res.message);
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  // Add schedule slot
  document.getElementById("form-add-slot").addEventListener("submit", async (event) => {
    event.preventDefault();
    setFormAlert("slot-error", "");
    const form = event.currentTarget;
    const payload = {
      slot_id: form.slot_id.value.trim(),
      day: form.day.value,
      start_time: form.start_time.value,
      end_time: form.end_time.value,
      subject_code: form.subject_code.value.trim(),
      activity_type: form.activity_type.value,
    };

    try {
      const res = await apiRequest("/api/slots", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      form.slot_id.value = "";
      if (state.dayFilter !== "all" && state.dayFilter !== payload.day) {
        state.dayFilter = "all";
        document.querySelectorAll(".filter-pill").forEach((p) => {
          p.classList.toggle("active", p.dataset.day === "all");
        });
      }
      await refreshState();
      showToast(res.message);
    } catch (err) {
      setFormAlert("slot-error", err.message);
    }
  });

  // Delete schedule slot
  document.getElementById("timetable-tbody").addEventListener("click", async (event) => {
    const btn = event.target.closest("[data-delete-slot]");
    if (!btn) return;
    const slotId = btn.dataset.deleteSlot;
    try {
      const res = await apiRequest("/api/slots/delete", {
        method: "POST",
        body: JSON.stringify({ slot_id: slotId }),
      });
      setFormAlert("slot-error", "");
      await refreshState();
      showToast(res.message);
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  // Add subject
  document.getElementById("form-add-subject").addEventListener("submit", async (event) => {
    event.preventDefault();
    setFormAlert("subject-error", "");
    const form = event.currentTarget;
    const unitsList = form.units.value
      .split(/\r?\n/)
      .map((line) => line.trim())
      .filter(Boolean);

    const payload = {
      code: form.code.value.trim(),
      name: form.name.value.trim(),
      difficulty: Number(form.difficulty.value),
      exam_date: form.exam_date.value,
      units: unitsList,
    };

    try {
      const res = await apiRequest("/api/subjects", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      form.reset();
      await refreshState();
      showToast(res.message);
    } catch (err) {
      setFormAlert("subject-error", err.message);
    }
  });

  // Toggle unit checkbox or add unit on a subject card
  const subjectsGrid = document.getElementById("subjects-grid");
  subjectsGrid.addEventListener("change", async (event) => {
    const checkbox = event.target.closest("input[data-unit-code]");
    if (!checkbox) return;
    try {
      const res = await apiRequest("/api/subjects/unit", {
        method: "POST",
        body: JSON.stringify({
          action: "set",
          code: checkbox.dataset.unitCode,
          unit_name: checkbox.dataset.unitName,
          completed: checkbox.checked,
        }),
      });
      await refreshState();
      showToast(res.message);
    } catch (err) {
      showToast(err.message, "error");
      await refreshState();
    }
  });

  subjectsGrid.addEventListener("submit", async (event) => {
    const form = event.target.closest("form[data-add-unit-code]");
    if (!form) return;
    event.preventDefault();
    const unitName = form.unit_name.value.trim();
    if (!unitName) return;
    try {
      const res = await apiRequest("/api/subjects/unit", {
        method: "POST",
        body: JSON.stringify({
          action: "add",
          code: form.dataset.addUnitCode,
          unit_name: unitName,
          completed: false,
        }),
      });
      await refreshState();
      showToast(res.message);
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  subjectsGrid.addEventListener("click", async (event) => {
    const unitDeleteBtn = event.target.closest("[data-delete-unit-code]");
    if (unitDeleteBtn) {
      try {
        const res = await apiRequest("/api/subjects/unit", {
          method: "POST",
          body: JSON.stringify({
            action: "delete",
            code: unitDeleteBtn.dataset.deleteUnitCode,
            unit_name: unitDeleteBtn.dataset.deleteUnitName,
          }),
        });
        await refreshState();
        showToast(res.message);
      } catch (err) {
        showToast(err.message, "error");
      }
      return;
    }

    const btn = event.target.closest("[data-delete-subject]");
    if (!btn) return;
    if (btn.dataset.armed !== "true") {
      btn.dataset.armed = "true";
      btn.textContent = "Confirm?";
      btn.classList.add("btn-danger-armed");
      clearTimeout(btn._armTimer);
      btn._armTimer = setTimeout(() => {
        btn.dataset.armed = "false";
        btn.textContent = "Delete";
        btn.classList.remove("btn-danger-armed");
      }, 4000);
      return;
    }
    clearTimeout(btn._armTimer);
    const code = btn.dataset.deleteSubject;
    try {
      const res = await apiRequest("/api/subjects/delete", {
        method: "POST",
        body: JSON.stringify({ code }),
      });
      setFormAlert("subject-error", "");
      await refreshState();
      showToast(res.message);
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  // Add assignment task
  document.getElementById("form-add-task").addEventListener("submit", async (event) => {
    event.preventDefault();
    setFormAlert("task-error", "");
    const form = event.currentTarget;
    try {
      const res = await apiRequest("/api/tasks", {
        method: "POST",
        body: JSON.stringify({
          task_id: form.task_id.value.trim(),
          subject_code: form.subject_code.value.trim(),
          title: form.title.value.trim(),
          due_date: form.due_date.value,
        }),
      });
      form.reset();
      await refreshState();
      showToast(res.message);
    } catch (err) {
      setFormAlert("task-error", err.message);
    }
  });

  // Toggle or delete task
  const tasksTbody = document.getElementById("tasks-tbody");
  tasksTbody.addEventListener("change", async (event) => {
    const checkbox = event.target.closest("input[data-toggle-task]");
    if (!checkbox) return;
    try {
      const res = await apiRequest("/api/tasks/toggle", {
        method: "POST",
        body: JSON.stringify({ task_id: checkbox.dataset.toggleTask }),
      });
      await refreshState();
      showToast(res.message);
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  tasksTbody.addEventListener("click", async (event) => {
    const btn = event.target.closest("[data-delete-task]");
    if (!btn) return;
    const taskId = btn.dataset.deleteTask;
    try {
      const res = await apiRequest("/api/tasks/delete", {
        method: "POST",
        body: JSON.stringify({ task_id: taskId }),
      });
      setFormAlert("task-error", "");
      await refreshState();
      showToast(res.message);
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  // Recommender weights
  document.getElementById("form-weights").addEventListener("submit", async (event) => {
    event.preventDefault();
    state.weights = {
      w1: Number(document.getElementById("weight-w1").value),
      w2: Number(document.getElementById("weight-w2").value),
      w3: Number(document.getElementById("weight-w3").value),
      daily_hours: Number(document.getElementById("weight-hours").value),
    };
    try {
      await refreshState();
      showToast("Updated study recommender weights.");
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  document.getElementById("btn-reset-weights").addEventListener("click", async () => {
    state.weights = { w1: 2.0, w2: 0.15, w3: 50.0, daily_hours: 4.0 };
    document.getElementById("weight-w1").value = "2.0";
    document.getElementById("weight-w2").value = "0.15";
    document.getElementById("weight-w3").value = "50.0";
    document.getElementById("weight-hours").value = "4.0";
    try {
      await refreshState();
      showToast("Restored default weights.");
    } catch (err) {
      showToast(err.message, "error");
    }
  });
}

document.addEventListener("DOMContentLoaded", async () => {
  setupEventListeners();
  try {
    await refreshState();
  } catch (err) {
    showToast(`Failed to connect to SlotWise server: ${err.message}`, "error");
  }
});
