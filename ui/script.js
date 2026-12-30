const MONTHS = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
const FULL_MONTHS = ["January","February","March","April","May","June","July","August","September","October","November","December"];

// Project SVGs inlined cleanly for crisp hover action icons
const SVG_EDIT = `<svg viewBox="0 0 512 512"><path d="M471.6 21.7c-21.9-21.9-57.3-21.9-79.2 0L362.3 51.7l97.9 97.9 30.1-30.1c21.9-21.9 21.9-57.3 0-79.2L471.6 21.7zm-299.2 220c-6.1 6.1-10.8 13.6-13.5 21.9l-29.6 88.8c-2.9 8.6-.6 18.1 5.8 24.6s15.9 8.7 24.6 5.8l88.8-29.6c8.2-2.7 15.7-7.4 21.9-13.5L437.7 172.3 339.7 74.3 172.4 241.7zM96 64C43 64 0 107 0 160L0 416c0 53 43 96 96 96l256 0c53 0 96-43 96-96l0-96c0-17.7-14.3-32-32-32s-32 14.3-32 32l0 96c0 17.7-14.3 32-32 32L96 448c-17.7 0-32-14.3-32-32l0-256c0-17.7 14.3-32 32-32l96 0c17.7 0 32-14.3 32-32s-14.3-32-32-32L96 64z"/></svg>`;
const SVG_RESTORE = `<svg viewBox="0 0 512 512"><path d="M105.1 202.6c7.7-21.8 20.2-42.3 37.8-59.8c62.5-62.5 163.8-62.5 226.3 0L386.3 160 352 160c-17.7 0-32 14.3-32 32s14.3 32 32 32l111.5 0 .4 0c17.7 0 32-14.3 32-32l0-112c0-17.7-14.3-32-32-32s-32 14.3-32 32l0 35.2L414.4 97.6c-87.5-87.5-229.3-87.5-316.8 0C73.2 122 55.6 150.7 44.8 181.4c-5.9 16.7 2.9 34.9 19.5 40.8s34.9-2.9 40.8-19.5zM39 289.3c-5 1.5-9.8 4.2-13.7 8.2c-4 4-6.7 8.8-8.1 14c-.3 1.2-.6 2.5-.8 3.8c-.3 1.7-.4 3.4-.4 5.1L16 432c0 17.7 14.3 32 32 32s32-14.3 32-32l0-35.1 17.6 17.5c87.5 87.4 229.3 87.4 316.7 0c24.4-24.4 42.1-53.1 52.9-83.8c5.9-16.7-2.9-34.9-19.5-40.8s-34.9 2.9-40.8 19.5c-7.7 21.8-20.2 42.3-37.8 59.8c-62.5 62.5-163.8 62.5-226.3 0l-.1-.1L125.6 352l34.4 0c17.7 0 32-14.3 32-32s-14.3-32-32-32L48.4 288c-1.6 0-3.2 .1-4.8 .3s-3.1 .5-4.6 1z"/></svg>`;
const SVG_DELETE = `<svg viewBox="0 0 448 512"><path d="M135.2 17.7C140.6 6.8 151.7 0 163.8 0L284.2 0c12.1 0 23.2 6.8 28.6 17.7L320 32l96 0c17.7 0 32 14.3 32 32s-14.3 32-32 32L32 96C14.3 96 0 81.7 0 64S14.3 32 32 32l96 0 7.2-14.3zM32 128l384 0 0 320c0 35.3-28.7 64-64 64L96 512c-35.3 0-64-28.7-64-64l0-320zm96 64c-8.8 0-16 7.2-16 16l0 224c0 8.8 7.2 16 16 16s16-7.2 16-16l0-224c0-8.8-7.2-16-16-16zm96 0c-8.8 0-16 7.2-16 16l0 224c0 8.8 7.2 16 16 16s16-7.2 16-16l0-224c0-8.8-7.2-16-16-16zm96 0c-8.8 0-16 7.2-16 16l0 224c0 8.8 7.2 16 16 16s16-7.2 16-16l0-224c0-8.8-7.2-16-16-16z"/></svg>`;
const SVG_CALENDAR = `<svg viewBox="0 0 448 512" width="13" height="13" fill="currentColor"><path d="M128 0c17.7 0 32 14.3 32 32l0 32 128 0 0-32c0-17.7 14.3-32 32-32s32 14.3 32 32l0 32 48 0c26.5 0 48 21.5 48 48l0 48L0 160l0-48C0 85.5 21.5 64 48 64l48 0 0-32c0-17.7 14.3-32 32-32zM0 192l448 0 0 272c0 26.5-21.5 48-48 48L48 512c-26.5 0-48-21.5-48-48L0 192z"/></svg>`;

let appState = null;
let newLtDate = "TBD";
let calCallback = null;
let calMode = "precise";
let calViewYear = new Date().getFullYear();
let calViewMonth = new Date().getMonth();
let calSelectedDate = new Date();
let editCtx = null;
let maxTaskLen = 50;
let maxNoteLen = 100;

function updateEditCounters() {
    const taskInp = document.getElementById("editTaskInput");
    const noteInp = document.getElementById("editNoteInput");
    const tCount = document.getElementById("editTaskCount");
    const nCount = document.getElementById("editNoteCount");
    tCount.textContent = `${taskInp.value.length}/${maxTaskLen}`;
    nCount.textContent = `${noteInp.value.length}/${maxNoteLen}`;
    tCount.classList.toggle("near-limit", taskInp.value.length >= maxTaskLen - 5);
    nCount.classList.toggle("near-limit", noteInp.value.length >= maxNoteLen - 10);
}

function initStaticControls() {
    document.querySelectorAll(".cal-icon-slot").forEach(el => el.innerHTML = SVG_CALENDAR);
    const pm = document.getElementById("partialMonth");
    MONTHS.forEach(m => {
    const opt = document.createElement("option");
    opt.value = m;
    opt.textContent = m;
    pm.appendChild(opt);
    });

    document.getElementById("newTaskInput").addEventListener("keydown", e => {
    if (e.key === "Enter") addActiveTask();
    });
    document.getElementById("newTaskNoteInput").addEventListener("keydown", e => {
    if (e.key === "Enter") addActiveTask();
    });
    document.getElementById("ltTaskInput").addEventListener("keydown", e => {
    if (e.key === "Enter") addLongTermTask();
    });
    document.getElementById("ltNoteInput").addEventListener("keydown", e => {
    if (e.key === "Enter") addLongTermTask();
    });
    document.getElementById("editTaskInput").addEventListener("keydown", e => {
    if (e.key === "Enter") saveEditModal();
    });
    document.getElementById("editNoteInput").addEventListener("keydown", e => {
    if (e.key === "Enter") {
        e.preventDefault();
        saveEditModal();
    }
    });
    document.getElementById("editTaskInput").addEventListener("input", updateEditCounters);
    document.getElementById("editNoteInput").addEventListener("input", updateEditCounters);
    initActiveDragReorder();
    initLongTermDragReorder();
}

function applyState(state) {
    if (!state) return;
    appState = state;
    if (state.limits) {
    maxTaskLen = state.limits.task || 50;
    maxNoteLen = state.limits.note || 100;
    document.getElementById("newTaskInput").maxLength = maxTaskLen;
    document.getElementById("newTaskNoteInput").maxLength = maxNoteLen;
    document.getElementById("ltTaskInput").maxLength = maxTaskLen;
    document.getElementById("ltNoteInput").maxLength = maxNoteLen;
    document.getElementById("editTaskInput").maxLength = maxTaskLen;
    document.getElementById("editNoteInput").maxLength = maxNoteLen;
    }
    document.getElementById("jsonPath").value = state.data_path || "";
    document.getElementById("imagePath").value = state.image_path || "";
    document.getElementById("widthInput").value = state.width;
    document.getElementById("heightInput").value = state.height;
    document.getElementById("unitInput").value = state.unit;
    document.getElementById("keepImage").checked = !!state.keep_image;

    if (state.status) setStatus(state.status, state.status_color || "#3b82f6");
    renderLists();
}

function setStatus(msg, dotColor = "#3b82f6") {
    document.getElementById("statusText").textContent = msg;
    const dot = document.getElementById("statusDot");
    dot.style.background = dotColor;
    dot.style.boxShadow = `0 0 8px ${dotColor}`;
}

function escapeHtml(str) {
    const div = document.createElement("div");
    div.textContent = str;
    return div.innerHTML;
}

function renderLists() {
    const activeEl = document.getElementById("activeList");
    const completedEl = document.getElementById("completedList");
    const ltEl = document.getElementById("longTermList");

    const pending = appState.pending || [];
    const completed = appState.completed || [];
    const longTerm = appState.long_term || [];

    document.getElementById("activeCount").textContent = pending.length;
    document.getElementById("completedCount").textContent = completed.length;
    document.getElementById("longTermCount").textContent = longTerm.length;

    activeEl.innerHTML = pending.length ? pending.map((item, idx) => `
    <div class="task-row draggable-row" data-active-idx="${idx}" ondblclick="openEditActive(${idx})">
        <div class="cb-slot">
        <button class="cb-btn" title="Mark complete" onclick="completeActive(${idx})"></button>
        </div>
        <div class="task-content">
        <span class="task-text">${escapeHtml(item.text)}</span>
        ${item.note ? `<span class="task-note">${escapeHtml(item.note)}</span>` : ""}
        </div>
        <div class="row-actions">
        <button class="icon-btn edit" title="Edit" onclick="openEditActive(${idx})">${SVG_EDIT}</button>
        <button class="icon-btn move" title="To Long-Term" onclick="moveActiveToLongTerm(${idx}, ${item.has_hidden_date})">${SVG_CALENDAR}</button>
        <button class="icon-btn delete" title="Delete" onclick="deleteActive(${idx})">${SVG_DELETE}</button>
        </div>
    </div>
    `).join("") : `<div class="empty-state">No active tasks.</div>`;

    completedEl.innerHTML = completed.length ? completed.map((item, idx) => `
    <div class="task-row completed">
        <span class="task-text">${escapeHtml(item.text)}</span>
        <div class="row-actions">
        <button class="icon-btn revert" title="Revert to Active" onclick="revertCompleted(${item.index ?? idx})">${SVG_RESTORE}</button>
        <button class="icon-btn delete" title="Delete" onclick="deleteCompleted(${item.index ?? idx})">${SVG_DELETE}</button>
        </div>
    </div>
    `).join("") : `<div class="empty-state">No completed tasks.</div>`;

    const ltGroupCounts = {};
    longTerm.forEach(item => {
        const key = item.sort_key || "";
        ltGroupCounts[key] = (ltGroupCounts[key] || 0) + 1;
    });

    ltEl.innerHTML = longTerm.length ? longTerm.map((item, idx) => {
        const sortKey = item.sort_key || "";
        const canDrag = (ltGroupCounts[sortKey] || 0) > 1;
        return `
    <div class="task-row${canDrag ? " draggable-row" : ""}" data-lt-idx="${idx}" data-sort-key="${escapeHtml(sortKey)}" ondblclick="openEditLongTerm(${idx})">
        <div class="cb-slot">
        <button class="cb-btn" title="Mark complete" onclick="completeLongTerm(${idx})"></button>
        </div>
        <span class="date-chip${item.overdue ? " overdue" : item.due_today ? " due-today" : ""}">${escapeHtml(item.date)}</span>
        <div class="task-content">
        <span class="task-text">${escapeHtml(item.task)}</span>
        ${item.note ? `<span class="task-note">${escapeHtml(item.note)}</span>` : ""}
        </div>
        <div class="row-actions">
        <button class="icon-btn move" title="Move to Active" onclick="moveLongTermToActive(${idx})">${SVG_RESTORE}</button>
        <button class="icon-btn edit" title="Edit" onclick="openEditLongTerm(${idx})">${SVG_EDIT}</button>
        <button class="icon-btn delete" title="Delete" onclick="deleteLongTerm(${idx})">${SVG_DELETE}</button>
        </div>
    </div>
    `;
    }).join("") : `<div class="empty-state">No long-term tasks.</div>`;
}

// API Actions
async function pickJson() { applyState(await window.pywebview.api.pick_json()); }
async function newJson() { applyState(await window.pywebview.api.new_json()); }
async function pickImagePath() { applyState(await window.pywebview.api.pick_image_path()); }
async function pickImageFolder() { applyState(await window.pywebview.api.pick_image_folder()); }
async function saveRatio() {
    const w = document.getElementById("widthInput").value;
    const h = document.getElementById("heightInput").value;
    const u = document.getElementById("unitInput").value;
    applyState(await window.pywebview.api.save_aspect_ratio(w, h, u));
}
async function exportWallpaper() {
    const w = document.getElementById("widthInput").value;
    const h = document.getElementById("heightInput").value;
    const u = document.getElementById("unitInput").value;
    applyState(await window.pywebview.api.export_wallpaper(w, h, u));
}
async function toggleKeepImage() {
    const checked = document.getElementById("keepImage").checked;
    await window.pywebview.api.set_keep_image(checked);
}

async function reorderActiveTask(fromIdx, toIdx) {
    if (!appState || !Array.isArray(appState.pending)) return;
    const items = appState.pending;
    if (fromIdx < 0 || fromIdx >= items.length || toIdx < 0 || toIdx >= items.length || fromIdx === toIdx) return;
    const [moved] = items.splice(fromIdx, 1);
    items.splice(toIdx, 0, moved);
    renderLists();
    applyState(await window.pywebview.api.reorder_active_task(fromIdx, toIdx));
}

function initActiveDragReorder() {
    const listEl = document.getElementById("activeList");
    let drag = null;

    function updateDropPosition(clientY) {
    const listRect = listEl.getBoundingClientRect();
    if (clientY < listRect.top + 28) listEl.scrollTop -= 8;
    else if (clientY > listRect.bottom - 28) listEl.scrollTop += 8;

    if (drag.ghost) {
        drag.ghost.style.top = `${clientY - drag.offsetY}px`;
    }

    const rows = Array.from(listEl.querySelectorAll(".task-row.draggable-row"));
    let insertPos = rows.length;
    for (let i = 0; i < rows.length; i++) {
        const r = rows[i].getBoundingClientRect();
        if (clientY < r.top + r.height / 2) {
        insertPos = i;
        break;
        }
    }
    drag.insertPos = insertPos;

    let lineY = listRect.top + 6;
    if (rows.length > 0) {
        lineY = insertPos < rows.length
        ? rows[insertPos].getBoundingClientRect().top - 1.5
        : rows[rows.length - 1].getBoundingClientRect().bottom + 1.5;
    }
    const clampedY = Math.max(listRect.top + 3, Math.min(lineY, listRect.bottom - 3));
    drag.indicator.style.left = `${listRect.left + 8}px`;
    drag.indicator.style.width = `${Math.max(0, listRect.width - 16)}px`;
    drag.indicator.style.top = `${clampedY}px`;
    }

    function onPointerMove(e) {
    if (!drag) return;
    if (!drag.active) {
        if (Math.hypot(e.clientX - drag.startX, e.clientY - drag.startY) < 5) return;
        drag.active = true;
        document.body.classList.add("is-dragging");
        window.getSelection()?.removeAllRanges();
        drag.row.classList.add("dragging-source");

        const ghost = drag.row.cloneNode(true);
        ghost.classList.remove("dragging-source");
        ghost.classList.add("drag-ghost");
        ghost.style.left = `${drag.rect.left}px`;
        ghost.style.top = `${drag.rect.top}px`;
        ghost.style.width = `${drag.rect.width}px`;
        document.body.appendChild(ghost);
        drag.ghost = ghost;

        const indicator = document.createElement("div");
        indicator.className = "drop-indicator";
        document.body.appendChild(indicator);
        drag.indicator = indicator;
    }
    updateDropPosition(e.clientY);
    }

    function cleanupDrag(cancelled) {
    if (!drag) return;
    const current = drag;
    drag = null;
    window.removeEventListener("pointermove", onPointerMove);
    window.removeEventListener("pointerup", onPointerUp);
    window.removeEventListener("pointercancel", onPointerCancel);

    document.body.classList.remove("is-dragging");
    current.row.classList.remove("dragging-source");
    if (current.ghost) current.ghost.remove();
    if (current.indicator) current.indicator.remove();

    if (!current.active || cancelled) return;
    const toIdx = current.insertPos > current.fromIdx ? current.insertPos - 1 : current.insertPos;
    if (toIdx !== current.fromIdx) {
        reorderActiveTask(current.fromIdx, toIdx);
    }
    }

    function onPointerUp() { cleanupDrag(false); }
    function onPointerCancel() { cleanupDrag(true); }

    listEl.addEventListener("pointerdown", e => {
    if (e.button !== 0 || e.target.closest("button")) return;
    const row = e.target.closest(".task-row.draggable-row");
    if (!row || !appState || (appState.pending || []).length < 2) return;
    const fromIdx = parseInt(row.dataset.activeIdx, 10);
    if (Number.isNaN(fromIdx)) return;

    const rect = row.getBoundingClientRect();
    drag = {
        fromIdx,
        row,
        rect,
        startX: e.clientX,
        startY: e.clientY,
        offsetY: e.clientY - rect.top,
        active: false,
        insertPos: fromIdx,
        ghost: null,
        indicator: null,
    };
    window.addEventListener("pointermove", onPointerMove);
    window.addEventListener("pointerup", onPointerUp);
    window.addEventListener("pointercancel", onPointerCancel);
    });
}

async function reorderLongTermTask(fromIdx, toIdx) {
    if (!appState || !Array.isArray(appState.long_term)) return;
    const items = appState.long_term;
    if (fromIdx < 0 || fromIdx >= items.length || toIdx < 0 || toIdx >= items.length || fromIdx === toIdx) return;
    if (items[fromIdx].sort_key !== items[toIdx].sort_key) return;
    const [moved] = items.splice(fromIdx, 1);
    items.splice(toIdx, 0, moved);
    renderLists();
    applyState(await window.pywebview.api.reorder_long_term_task(fromIdx, toIdx));
}

function initLongTermDragReorder() {
    const listEl = document.getElementById("longTermList");
    let drag = null;

    function updateDropPosition(clientY) {
    const listRect = listEl.getBoundingClientRect();
    if (clientY < listRect.top + 28) listEl.scrollTop -= 8;
    else if (clientY > listRect.bottom - 28) listEl.scrollTop += 8;

    const rows = Array.from(listEl.querySelectorAll(".task-row"));
    if (rows.length === 0) return;

    const groupStart = Math.max(0, Math.min(drag.groupStart, rows.length - 1));
    const groupEnd = Math.max(groupStart, Math.min(drag.groupEnd, rows.length - 1));

    if (drag.ghost) {
        const minTop = rows[groupStart].getBoundingClientRect().top;
        const maxTop = Math.max(minTop, rows[groupEnd].getBoundingClientRect().bottom - drag.rect.height);
        const clampedGhostTop = Math.max(minTop, Math.min(clientY - drag.offsetY, maxTop));
        drag.ghost.style.top = `${clampedGhostTop}px`;
    }

    let insertPos = groupEnd + 1;
    for (let i = groupStart; i <= groupEnd; i++) {
        const r = rows[i].getBoundingClientRect();
        if (clientY < r.top + r.height / 2) {
        insertPos = i;
        break;
        }
    }
    drag.insertPos = insertPos;

    const lineY = insertPos <= groupEnd
        ? rows[insertPos].getBoundingClientRect().top - 1.5
        : rows[groupEnd].getBoundingClientRect().bottom + 1.5;
    const clampedY = Math.max(listRect.top + 3, Math.min(lineY, listRect.bottom - 3));
    drag.indicator.style.left = `${listRect.left + 8}px`;
    drag.indicator.style.width = `${Math.max(0, listRect.width - 16)}px`;
    drag.indicator.style.top = `${clampedY}px`;
    }

    function onPointerMove(e) {
    if (!drag) return;
    if (!drag.active) {
        if (Math.hypot(e.clientX - drag.startX, e.clientY - drag.startY) < 5) return;
        drag.active = true;
        document.body.classList.add("is-dragging");
        window.getSelection()?.removeAllRanges();
        drag.row.classList.add("dragging-source");

        const ghost = drag.row.cloneNode(true);
        ghost.classList.remove("dragging-source");
        ghost.classList.add("drag-ghost");
        ghost.style.left = `${drag.rect.left}px`;
        ghost.style.top = `${drag.rect.top}px`;
        ghost.style.width = `${drag.rect.width}px`;
        document.body.appendChild(ghost);
        drag.ghost = ghost;

        const indicator = document.createElement("div");
        indicator.className = "drop-indicator";
        document.body.appendChild(indicator);
        drag.indicator = indicator;
    }
    updateDropPosition(e.clientY);
    }

    function cleanupDrag(cancelled) {
    if (!drag) return;
    const current = drag;
    drag = null;
    window.removeEventListener("pointermove", onPointerMove);
    window.removeEventListener("pointerup", onPointerUp);
    window.removeEventListener("pointercancel", onPointerCancel);

    document.body.classList.remove("is-dragging");
    current.row.classList.remove("dragging-source");
    if (current.ghost) current.ghost.remove();
    if (current.indicator) current.indicator.remove();

    if (!current.active || cancelled) return;
    const toIdx = current.insertPos > current.fromIdx ? current.insertPos - 1 : current.insertPos;
    if (toIdx !== current.fromIdx) {
        reorderLongTermTask(current.fromIdx, toIdx);
    }
    }

    function onPointerUp() { cleanupDrag(false); }
    function onPointerCancel() { cleanupDrag(true); }

    listEl.addEventListener("pointerdown", e => {
    if (e.button !== 0 || e.target.closest("button")) return;
    const row = e.target.closest(".task-row.draggable-row");
    if (!row || !appState || (appState.long_term || []).length < 2) return;
    const fromIdx = parseInt(row.dataset.ltIdx, 10);
    const sortKey = row.dataset.sortKey || "";
    if (Number.isNaN(fromIdx) || !sortKey) return;

    const rows = Array.from(listEl.querySelectorAll(".task-row"));
    let groupStart = fromIdx;
    let groupEnd = fromIdx;
    while (groupStart > 0 && rows[groupStart - 1].dataset.sortKey === sortKey) groupStart--;
    while (groupEnd < rows.length - 1 && rows[groupEnd + 1].dataset.sortKey === sortKey) groupEnd++;
    if (groupStart === groupEnd) return;

    const rect = row.getBoundingClientRect();
    drag = {
        fromIdx,
        sortKey,
        groupStart,
        groupEnd,
        row,
        rect,
        startX: e.clientX,
        startY: e.clientY,
        offsetY: e.clientY - rect.top,
        active: false,
        insertPos: fromIdx,
        ghost: null,
        indicator: null,
    };
    window.addEventListener("pointermove", onPointerMove);
    window.addEventListener("pointerup", onPointerUp);
    window.addEventListener("pointercancel", onPointerCancel);
    });
}

async function addActiveTask() {
    const inp = document.getElementById("newTaskInput");
    const noteInp = document.getElementById("newTaskNoteInput");
    const text = inp.value.trim();
    if (!text) return;
    const note = noteInp.value.trim();
    if (text.length > maxTaskLen || note.length > maxNoteLen) {
    setStatus(`Task max ${maxTaskLen} chars, note max ${maxNoteLen} chars.`, "#ef4444");
    return;
    }
    inp.value = "";
    noteInp.value = "";
    applyState(await window.pywebview.api.add_active_task(text, note));
}
async function completeActive(idx) { applyState(await window.pywebview.api.complete_active_task(idx)); }
async function deleteActive(idx) { applyState(await window.pywebview.api.delete_active_task(idx)); }
async function moveActiveToLongTerm(idx, hasHiddenDate) {
    if (hasHiddenDate) {
    applyState(await window.pywebview.api.move_active_to_long_term(idx, ""));
    } else {
    openCalendarModal("TBD", async chosen => {
        applyState(await window.pywebview.api.move_active_to_long_term(idx, chosen));
    });
    }
}
async function revertCompleted(idx) { applyState(await window.pywebview.api.revert_completed_to_active(idx)); }
async function deleteCompleted(idx) { applyState(await window.pywebview.api.delete_completed_task(idx)); }

async function addLongTermTask() {
    const inp = document.getElementById("ltTaskInput");
    const noteInp = document.getElementById("ltNoteInput");
    const text = inp.value.trim();
    if (!text) return;
    const note = noteInp.value.trim();
    if (text.length > maxTaskLen || note.length > maxNoteLen) {
    setStatus(`Task max ${maxTaskLen} chars, note max ${maxNoteLen} chars.`, "#ef4444");
    return;
    }
    const d = newLtDate || "TBD";
    inp.value = "";
    noteInp.value = "";
    newLtDate = "TBD";
    document.getElementById("ltDateLabel").textContent = "TBD";
    applyState(await window.pywebview.api.add_long_term_task(text, d, note));
}
async function completeLongTerm(idx) { applyState(await window.pywebview.api.complete_long_term_task(idx)); }
async function moveLongTermToActive(idx) { applyState(await window.pywebview.api.move_long_term_to_active(idx)); }
async function deleteLongTerm(idx) { applyState(await window.pywebview.api.delete_long_term_task(idx)); }

// Calendar Modal
function openCalendarForNew() {
    openCalendarModal(newLtDate, chosen => {
    newLtDate = chosen;
    document.getElementById("ltDateLabel").textContent = chosen;
    });
}

function openCalendarForEdit() {
    const lbl = document.getElementById("editDateLabel");
    openCalendarModal(lbl.textContent, chosen => {
    lbl.textContent = chosen;
    });
}

function openCalendarModal(initialDate, onSelect) {
    calCallback = onSelect;
    const now = new Date();
    calMode = "precise";
    calViewYear = now.getFullYear();
    calViewMonth = now.getMonth();
    calSelectedDate = new Date(now.getFullYear(), now.getMonth(), now.getDate());
    document.getElementById("partialMonth").value = MONTHS[now.getMonth()];
    document.getElementById("partialQuarter").value = `Q${Math.floor(now.getMonth() / 3) + 1}`;
    document.getElementById("partialYear").value = now.getFullYear();
    document.querySelector('input[name="partialKind"][value="month_year"]').checked = true;

    const txt = (initialDate || "").trim();
    const preciseM = txt.match(/^(\d{2})-([A-Za-z]{3})-(\d{4})$/);
    const yearM = txt.match(/^(\d{4})$/);
    const qM = txt.match(/^Q([1-4])\s+(\d{4})$/i);
    const myM = txt.match(/^([A-Za-z]{3})\s+(\d{4})$/);

    if (preciseM) {
    const mi = MONTHS.findIndex(m => m.toLowerCase() === preciseM[2].toLowerCase());
    if (mi >= 0) {
        calMode = "precise";
        calViewYear = parseInt(preciseM[3], 10);
        calViewMonth = mi;
        calSelectedDate = new Date(calViewYear, mi, parseInt(preciseM[1], 10));
    }
    } else if (yearM) {
    calMode = "partial";
    document.querySelector('input[name="partialKind"][value="year"]').checked = true;
    document.getElementById("partialYear").value = parseInt(yearM[1], 10);
    } else if (qM) {
    calMode = "partial";
    document.querySelector('input[name="partialKind"][value="quarter_year"]').checked = true;
    document.getElementById("partialQuarter").value = `Q${qM[1]}`;
    document.getElementById("partialYear").value = parseInt(qM[2], 10);
    } else if (myM) {
    const mi = MONTHS.findIndex(m => m.toLowerCase() === myM[1].toLowerCase());
    if (mi >= 0) {
        calMode = "partial";
        document.querySelector('input[name="partialKind"][value="month_year"]').checked = true;
        document.getElementById("partialMonth").value = MONTHS[mi];
        document.getElementById("partialYear").value = parseInt(myM[2], 10);
    }
    }

    setCalMode(calMode);
    onPartialKindChange();
    renderCalDays();
    document.getElementById("calModal").classList.add("open");
}

function setCalMode(mode) {
    calMode = mode;
    document.getElementById("modePreciseBtn").classList.toggle("active", mode === "precise");
    document.getElementById("modePartialBtn").classList.toggle("active", mode === "partial");
    document.getElementById("calPrecisePane").style.display = mode === "precise" ? "block" : "none";
    document.getElementById("calPartialPane").style.display = mode === "partial" ? "block" : "none";
    updateCalPreview();
}

function shiftCalMonth(delta) {
    const d = new Date(calViewYear, calViewMonth + delta, 1);
    if (d.getFullYear() >= 1900 && d.getFullYear() <= 2199) {
    calViewYear = d.getFullYear();
    calViewMonth = d.getMonth();
    renderCalDays();
    }
}

function renderCalDays() {
    document.getElementById("calMonthTitle").textContent = `${FULL_MONTHS[calViewMonth]} ${calViewYear}`;
    const grid = document.getElementById("calDaysGrid");
    grid.innerHTML = "";
    const firstDay = (new Date(calViewYear, calViewMonth, 1).getDay() + 6) % 7; // Mon=0
    const daysInMonth = new Date(calViewYear, calViewMonth + 1, 0).getDate();
    const today = new Date();
    const todayStart = new Date(today.getFullYear(), today.getMonth(), today.getDate());
    const allowPast = !!(appState && appState.is_testing);

    for (let i = 0; i < firstDay; i++) {
    const blank = document.createElement("button");
    blank.className = "cal-day";
    blank.disabled = true;
    grid.appendChild(blank);
    }
    for (let day = 1; day <= daysInMonth; day++) {
    const btn = document.createElement("button");
    btn.className = "cal-day";
    btn.textContent = day;
    const cellDate = new Date(calViewYear, calViewMonth, day);
    const isPastDay = !allowPast && cellDate < todayStart;
    if (calViewYear === today.getFullYear() && calViewMonth === today.getMonth() && day === today.getDate()) {
        btn.classList.add("today");
    }
    if (calViewYear === calSelectedDate.getFullYear() && calViewMonth === calSelectedDate.getMonth() && day === calSelectedDate.getDate()) {
        btn.classList.add("selected");
    }
    if (isPastDay) {
        btn.disabled = true;
        btn.classList.add("past-disabled");
    } else {
        btn.onclick = () => {
        calSelectedDate = new Date(calViewYear, calViewMonth, day);
        renderCalDays();
        updateCalPreview();
        };
        btn.ondblclick = () => {
        calSelectedDate = new Date(calViewYear, calViewMonth, day);
        confirmCalModal();
        };
    }
    grid.appendChild(btn);
    }
}

function onPartialKindChange() {
    const kind = document.querySelector('input[name="partialKind"]:checked').value;
    document.getElementById("partialMonth").disabled = kind !== "month_year";
    document.getElementById("partialQuarter").disabled = kind !== "quarter_year";
    updateCalPreview();
}

function currentCalValue() {
    if (calMode === "precise") {
    const dd = String(calSelectedDate.getDate()).padStart(2, "0");
    const mmm = MONTHS[calSelectedDate.getMonth()];
    const yyyy = calSelectedDate.getFullYear();
    return `${dd}-${mmm}-${yyyy}`;
    }
    const kind = document.querySelector('input[name="partialKind"]:checked').value;
    let yr = parseInt(document.getElementById("partialYear").value, 10);
    if (isNaN(yr) || yr < 1900 || yr > 2199) yr = new Date().getFullYear();
    if (kind === "month_year") return `${document.getElementById("partialMonth").value} ${yr}`;
    if (kind === "quarter_year") return `${document.getElementById("partialQuarter").value} ${yr}`;
    return String(yr);
}

function isPastDateChoice(val) {
    const txt = (val || "").trim();
    if (!txt || txt.toUpperCase() === "TBD") return false;
    const now = new Date();
    const todayStart = new Date(now.getFullYear(), now.getMonth(), now.getDate());

    const preciseM = txt.match(/^(\d{2})-([A-Za-z]{3})-(\d{4})$/);
    if (preciseM) {
    const mi = MONTHS.findIndex(m => m.toLowerCase() === preciseM[2].toLowerCase());
    if (mi >= 0) {
        return new Date(parseInt(preciseM[3], 10), mi, parseInt(preciseM[1], 10)) < todayStart;
    }
    }
    const myM = txt.match(/^([A-Za-z]{3})\s+(\d{4})$/);
    if (myM) {
    const mi = MONTHS.findIndex(m => m.toLowerCase() === myM[1].toLowerCase());
    if (mi >= 0) {
        const yr = parseInt(myM[2], 10);
        return new Date(yr, mi + 1, 0) < todayStart;
    }
    }
    const qM = txt.match(/^Q([1-4])\s+(\d{4})$/i);
    if (qM) {
    const q = parseInt(qM[1], 10);
    const yr = parseInt(qM[2], 10);
    return new Date(yr, q * 3, 0) < todayStart;
    }
    const yM = txt.match(/^(\d{4})$/);
    if (yM) {
    return new Date(parseInt(yM[1], 10), 11, 31) < todayStart;
    }
    return false;
}

function updateCalPreview() {
    const val = currentCalValue();
    const blocked = !(appState && appState.is_testing) && isPastDateChoice(val);
    const preview = document.getElementById("calPreview");
    const applyBtn = document.getElementById("calApplyBtn");
    preview.textContent = blocked ? `Past date not allowed: ${val}` : `Selected: ${val}`;
    preview.classList.toggle("error", blocked);
    if (applyBtn) applyBtn.disabled = blocked;
}

function chooseCalTbd() {
    if (calCallback) calCallback("TBD");
    closeCalModal();
}

function confirmCalModal() {
    const val = currentCalValue();
    if (!(appState && appState.is_testing) && isPastDateChoice(val)) {
    updateCalPreview();
    return;
    }
    if (calCallback) calCallback(val);
    closeCalModal();
}

function closeCalModal() {
    document.getElementById("calModal").classList.remove("open");
    calCallback = null;
}

// Edit Modal
function openEditActive(idx) {
    editCtx = { type: "active", idx };
    document.getElementById("editModalTitle").textContent = "Edit Active Task";
    document.getElementById("editTaskInput").value = appState.pending[idx].text;
    document.getElementById("editNoteInput").value = appState.pending[idx].note || "";
    document.getElementById("editDateRow").style.display = "none";
    updateEditCounters();
    document.getElementById("editModal").classList.add("open");
    document.getElementById("editTaskInput").focus();
}

function openEditLongTerm(idx) {
    editCtx = { type: "long_term", idx };
    document.getElementById("editModalTitle").textContent = "Edit Long-Term Task";
    document.getElementById("editTaskInput").value = appState.long_term[idx].task;
    document.getElementById("editNoteInput").value = appState.long_term[idx].note || "";
    document.getElementById("editDateLabel").textContent = appState.long_term[idx].date;
    document.getElementById("editDateRow").style.display = "flex";
    updateEditCounters();
    document.getElementById("editModal").classList.add("open");
    document.getElementById("editTaskInput").focus();
}

function closeEditModal() {
    document.getElementById("editModal").classList.remove("open");
    editCtx = null;
}

async function saveEditModal() {
    if (!editCtx) return;
    const txt = document.getElementById("editTaskInput").value.trim();
    const note = document.getElementById("editNoteInput").value.replace(/\r?\n/g, " ").trim();
    if (!txt) return;
    if (txt.length > maxTaskLen || note.length > maxNoteLen) {
    setStatus(`Task max ${maxTaskLen} chars, note max ${maxNoteLen} chars.`, "#ef4444");
    return;
    }
    const ctx = editCtx;
    closeEditModal();
    if (ctx.type === "active") {
    applyState(await window.pywebview.api.edit_active_task(ctx.idx, txt, note));
    } else {
    const d = document.getElementById("editDateLabel").textContent || "TBD";
    applyState(await window.pywebview.api.edit_long_term_task(ctx.idx, txt, d, note));
    }
}

window.addEventListener("keydown", e => {
    if (e.key === "Escape") {
    if (document.getElementById("calModal").classList.contains("open")) closeCalModal();
    else if (document.getElementById("editModal").classList.contains("open")) closeEditModal();
    }
});

window.addEventListener("pywebviewready", async () => {
    initStaticControls();
    applyState(await window.pywebview.api.get_initial_state());
});