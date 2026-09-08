(function () {
    'use strict';
    const M = window.ScheduleEditorModel;
    const source = document.getElementById('schedule-editor-data');
    if (!source || !M) return;
    const data = JSON.parse(source.textContent), editor = document.getElementById('visual-editor');
    const form = document.getElementById('draft-form'), timeline = document.getElementById('day-timeline');
    const panel = document.getElementById('constraint-panel'), tabs = editor.querySelector('.editor-tabs');
    const state = document.getElementById('draft-state');
    let day = data.days[0], selected = data.employees[0], dirty = data.unsaved, submitting = false;
    function node(tag, text, className) {
        const el = document.createElement(tag);
        if (text !== undefined) el.textContent = text;
        if (className) el.className = className;
        return el;
    }
    function button(text, action, className = 'button secondary') {
        const el = node('button', text, className); el.type = 'button'; el.addEventListener('click', action); return el;
    }
    function field(employee, selectedDay = day, override = false) {
        return document.getElementById(`${override ? 'override' : 'shift'}_${employee.id}_${selectedDay.key}`);
    }
    function read(employee, selectedDay = day) { return M.ranges(field(employee, selectedDay).value); }
    function total(employee) {
        let count = 0, invalid = false;
        data.days.forEach(d => { try { count += M.hours(read(employee, d)); } catch { invalid = true; } });
        return {hours: count, invalid};
    }
    function changed() { dirty = true; render(); }
    function write(employee, shifts) { field(employee).value = M.serialize(shifts); changed(); }
    function messages(employee) {
        try {
            return M.issues(employee, day.key, day.date, read(employee), total(employee).hours, field(employee, day, true).value);
        } catch (error) { return [{kind: 'hard', text: error.message}]; }
    }
    function place(bar, shift) {
        bar.style.left = `${100 * (shift.start - M.OPEN) / (M.CLOSE - M.OPEN)}%`;
        bar.style.width = `${100 * (shift.end - shift.start) / (M.CLOSE - M.OPEN)}%`;
        bar.title = `${M.format(shift.start)}-${M.format(shift.end)}`;
        bar.setAttribute('aria-label', `${bar.dataset.employeeName}: ${bar.title}. Arrow keys move, Shift adjusts end, Alt adjusts start.`);
        bar.querySelector('.bar-label').textContent = bar.title;
    }
    function activate(nextDay) {
        day = nextDay; render(); document.getElementById(`day-tab-${day.key}`).focus();
    }
    function renderTabs() {
        tabs.replaceChildren();
        data.days.forEach((d, index) => {
            const tab = button(`${d.label} ${d.date.slice(5)}`, () => activate(d), 'day-tab');
            tab.id = `day-tab-${d.key}`; tab.setAttribute('role', 'tab');
            tab.setAttribute('aria-selected', String(d.key === day.key));
            tab.setAttribute('aria-controls', 'day-timeline'); tab.tabIndex = d.key === day.key ? 0 : -1;
            tab.addEventListener('keydown', event => {
                let next;
                if (event.key === 'ArrowRight') next = (index + 1) % 7;
                if (event.key === 'ArrowLeft') next = (index + 6) % 7;
                if (event.key === 'Home') next = 0;
                if (event.key === 'End') next = 6;
                if (next !== undefined) { event.preventDefault(); activate(data.days[next]); }
            });
            tabs.append(tab);
        });
        timeline.setAttribute('aria-labelledby', `day-tab-${day.key}`);
    }
    function renderTimeline() {
        timeline.replaceChildren();
        timeline.append(node('h3', `${day.label}, ${day.date}`));
        const scroll = node('div', undefined, 'timeline-scroll'); scroll.tabIndex = 0;
        scroll.setAttribute('role', 'region'); scroll.setAttribute('aria-label', 'Scrollable shift timeline');
        const axis = node('div', undefined, 'timeline-axis');
        axis.append(node('span', 'Employee / weekly hours'));
        const ticks = node('div', undefined, 'timeline-ticks');
        [M.OPEN, 720, 900, 1080, 1260, M.CLOSE].forEach(value => {
            const tick = node('span', M.format(value));
            tick.style.left = `${100 * (value - M.OPEN) / (M.CLOSE - M.OPEN)}%`; ticks.append(tick);
        });
        axis.append(ticks); scroll.append(axis);
        data.employees.forEach(employee => {
            const row = node('div', undefined, `timeline-row${selected?.id === employee.id ? ' selected' : ''}`);
            const totals = total(employee);
            const label = button(`${employee.name} · ${totals.hours.toFixed(2)}h${totals.invalid ? ' + invalid entry' : ''}`, () => { selected = employee; render(); }, 'employee-select');
            label.append(node('small', `${employee.role}${employee.active ? '' : ' · Inactive'}`)); row.append(label);
            const track = node('div', undefined, 'shift-track');
            let shifts = [];
            try { shifts = read(employee); } catch (error) { track.append(node('span', error.message, 'timeline-error')); }
            track.style.height = `${Math.max(1, shifts.length) * 46 + 8}px`;
            shifts.forEach((shift, index) => {
                if (shift.start < M.OPEN || shift.end > M.CLOSE) { track.append(node('span', 'Outside store hours: correct using the side panel.', 'timeline-error')); return; }
                const bar = node('div', undefined, 'shift-bar'); bar.tabIndex = 0;
                bar.setAttribute('role', 'button'); bar.dataset.index = index; bar.dataset.employeeName = employee.name; bar.dataset.employeeId = employee.id;
                bar.style.top = `${index * 46 + 4}px`;
                ['start', 'label', 'end'].forEach(mode => {
                    const handle = node('span', mode === 'label' ? '' : '⋮', mode === 'label' ? 'bar-label' : 'bar-handle');
                    handle.dataset.mode = mode === 'label' ? 'move' : mode; bar.append(handle);
                });
                place(bar, shift);
                bar.addEventListener('click', () => { selected = employee; renderPanel(); });
                bar.addEventListener('keydown', event => {
                    if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); selected = employee; renderPanel(); panel.querySelector('input')?.focus(); return; }
                    if (!['ArrowLeft', 'ArrowRight'].includes(event.key)) return;
                    event.preventDefault(); selected = employee;
                    shifts[index] = M.adjust(shift, event.key === 'ArrowRight' ? M.STEP : -M.STEP, event.shiftKey ? 'end' : event.altKey ? 'start' : 'move');
                    write(employee, shifts);
                    timeline.querySelectorAll(`[data-employee-name]`).forEach(el => { if (Number(el.dataset.employeeId) === employee.id && Number(el.dataset.index) === index) el.focus(); });
                });
                bar.addEventListener('pointerdown', event => {
                    if (event.button !== 0) return;
                    event.preventDefault(); selected = employee; renderPanel();
                    const origin = event.clientX, width = track.getBoundingClientRect().width;
                    const mode = event.target.dataset.mode || 'move';
                    let next = shift;
                    bar.setPointerCapture(event.pointerId);
                    function move(e) {
                        const delta = Math.round((e.clientX - origin) / width * (M.CLOSE - M.OPEN) / M.STEP) * M.STEP;
                        next = M.adjust(shift, delta, mode); place(bar, next);
                    }
                    function finish(e) {
                        bar.removeEventListener('pointermove', move); bar.removeEventListener('pointerup', finish); bar.removeEventListener('pointercancel', cancel);
                        if (bar.hasPointerCapture(e.pointerId)) bar.releasePointerCapture(e.pointerId);
                        if (next.start !== shift.start || next.end !== shift.end) { shifts[index] = next; write(employee, shifts); }
                    }
                    function cancel(e) { next = shift; place(bar, shift); finish(e); }
                    bar.addEventListener('pointermove', move); bar.addEventListener('pointerup', finish); bar.addEventListener('pointercancel', cancel);
                });
                track.append(bar);
            });
            row.append(track); scroll.append(row);
        });
        timeline.append(scroll);
        if (!data.employees.length) timeline.append(node('p', 'Create employee accounts to begin scheduling.'));
    }
    function renderPanel() {
        panel.replaceChildren();
        if (!selected) { panel.append(node('p', 'Select an employee to review constraints.')); return; }
        const availability = selected.availability[day.key];
        panel.append(node('h3', selected.name), node('p', `${selected.role} · ${day.label}`));
        const liveHours = node('p'); liveHours.id = 'panel-hours'; panel.append(liveHours);
        panel.append(node('p', `Requested ${selected.requested} · Minimum ${selected.minimum} · Target ${selected.target} · Maximum ${selected.maximum}`));
        const goal = node('p'); goal.id = 'panel-goal'; panel.append(goal);
        panel.append(node('p', availability?.available ? `Available ${M.format(availability.start)}-${M.format(availability.end)}` : 'Unavailable on this day.'));
        const shiftsLabel = node('label', 'Shifts for this day (AM/PM)'); shiftsLabel.htmlFor = 'panel-shifts';
        const input = node('input'); input.id = 'panel-shifts'; input.value = field(selected).value; input.placeholder = '9:30 AM-5:00 PM';
        input.addEventListener('input', () => { field(selected).value = input.value; dirty = true; renderTimeline(); refreshPanel(); renderState(); });
        panel.append(shiftsLabel, input);
        panel.append(button('Add one-hour shift', () => {
            try {
                const shifts = read(selected).sort((a, b) => a.start - b.start);
                let start = Math.max(M.OPEN, availability?.available ? availability.start : M.OPEN);
                for (const shift of shifts) { if (start + 60 <= shift.start) break; start = Math.max(start, shift.end); }
                if (start + 60 > M.CLOSE) { state.textContent = 'No one-hour gap remains on this day. Edit an existing shift.'; return; }
                shifts.push({start, end: start + 60}); write(selected, shifts);
            } catch (error) { state.textContent = error.message; }
        }));
        panel.append(button('Clear this day', () => write(selected, [])));
        const reasonLabel = node('label', 'Availability override reason'); reasonLabel.htmlFor = 'panel-override';
        const reason = node('input'); reason.id = 'panel-override'; reason.maxLength = 300; reason.value = field(selected, day, true).value;
        reason.addEventListener('input', () => { field(selected, day, true).value = reason.value; dirty = true; refreshPanel(); renderState(); });
        panel.append(reasonLabel, reason, node('p', 'Time off, overlaps, maximum hours, and store hours cannot be overridden.', 'muted'));
        panel.append(node('h4', 'Draft checks'));
        const checks = node('div'); checks.id = 'panel-checks'; panel.append(checks);
        refreshPanel();
        panel.append(node('h4', 'Requests for this day'));
        const requests = selected.requests.filter(r => r.startDate <= day.date && day.date <= r.endDate);
        if (!requests.length) panel.append(node('p', 'No pending or approved requests.'));
        requests.forEach(r => panel.append(node('p', `${r.status}: ${r.label}${r.reason ? ' · ' + r.reason : ''}`)));
    }
    function refreshPanel() {
        const totals = total(selected);
        document.getElementById('panel-hours').textContent = `Weekly draft: ${totals.hours.toFixed(2)} hours${totals.invalid ? ' (some entries are invalid)' : ''}`;
        document.getElementById('panel-goal').textContent = totals.hours < selected.minimum ? 'Below minimum hours.' : totals.hours < selected.target ? 'Below target hours.' : 'Target hours reached.';
        const checks = document.getElementById('panel-checks'); checks.replaceChildren();
        const issues = messages(selected);
        if (!issues.length) checks.append(node('p', 'No conflicts detected for this day. Save Draft to validate all assignments.'));
        issues.forEach(issue => checks.append(node('p', issue.text, issue.kind === 'hard' ? 'issue-note' : 'muted')));
    }
    function renderState() {
        const conflicts = data.employees.reduce((count, e) => count + messages(e).filter(i => i.kind === 'hard').length, 0);
        state.textContent = `${dirty ? 'Unsaved draft changes. Save Draft to keep them.' : 'Showing saved draft.'} ${conflicts ? `${conflicts} issue(s) on ${day.label}; review employee constraints.` : ''}`;
    }
    function render() { renderTabs(); renderTimeline(); renderPanel(); renderState(); }
    form.querySelectorAll('.schedule-input, input[id^="override_"]').forEach(input => input.addEventListener('input', changed));
    document.addEventListener('submit', event => {
        if (event.target === form) { submitting = true; return; }
        if (dirty) { event.preventDefault(); state.textContent = 'Save Draft before loading a week, changing coverage, generating, or publishing.'; state.scrollIntoView({block: 'center'}); }
    });
    window.addEventListener('beforeunload', event => {
        if (dirty && !submitting) { event.preventDefault(); event.returnValue = ''; }
    });
    render(); editor.hidden = false; document.getElementById('text-grid').open = false;
})();
