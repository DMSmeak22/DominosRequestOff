(function () {
    'use strict';
    const M = window.ScheduleEditorModel, source = document.getElementById('schedule-editor-data');
    if (!source || !M) return;
    const data = JSON.parse(source.textContent), form = document.getElementById('draft-form');
    const editor = document.getElementById('visual-editor'), timeline = document.getElementById('day-timeline');
    const panel = document.getElementById('constraint-panel'), state = document.getElementById('draft-state');
    let shifts = data.shifts, day = data.days[0], selected = data.employees[0], selectedShift = null, dirty = data.unsaved || false, submitting = false;
    const saved = JSON.parse(JSON.stringify(data.savedShifts || shifts));
    const labels = {driver: 'Driver', insider: 'Insider', shift_lead: 'Shift Lead'};
    function node(tag, text, cls) { const el = document.createElement(tag); if (text !== undefined) el.textContent = text; if (cls) el.className = cls; return el; }
    function button(text, action, cls = 'button secondary') { const el = node('button', text, cls); el.type = 'button'; el.addEventListener('click', action); return el; }
    function daily(employee, list = shifts) { return list.filter(s => s.employee === employee.id && s.day === day.key); }
    function weekly(employee) { return M.hours(shifts.filter(s => s.employee === employee.id)); }
    function clock(value) { return M.format(value) + (value === 1440 ? ' (midnight, end of day)' : ''); }
    function checks(employee) {
        const list = daily(employee);
        const issues = M.issues(employee, day.key, day.date, list, weekly(employee));
        list.forEach(s => {
            if (!employee.positions.includes(s.position)) issues.push({kind: 'hard', text: 'Employee is not qualified for this position.'});
            if (s.manager_coverage && !employee.manager) issues.push({kind: 'hard', text: 'Only Assistant Managers and General Managers qualify for manager coverage.'});
        });
        return issues;
    }
    function sync() {
        document.getElementById('shift-payload').value = JSON.stringify(shifts.map(s => ({...s, start: M.format(s.start), end: M.format(s.end)})));
        state.textContent = dirty ? 'Unsaved preview. Save Draft to keep changes.' : 'Showing saved draft.';
        data.employees.forEach(e => { const cell = document.querySelector(`[data-weekly-employee="${e.id}"]`); if (cell) cell.textContent = weekly(e).toFixed(2); });
        document.getElementById('weekly-hours-state').textContent = dirty ? 'Live preview of weekly hours (not yet saved)' : 'Saved draft totals';
    }
    function change() { dirty = true; sync(); renderTimeline(); renderPanel(); }
    function renderTabs() {
        const tabs = editor.querySelector('.editor-tabs'); tabs.replaceChildren();
        data.days.forEach((d, i) => {
            const tab = button(`${d.label} ${d.date.slice(5)}`, () => activate(d), 'day-tab');
            tab.id = `day-tab-${d.key}`; tab.setAttribute('role', 'tab'); tab.setAttribute('aria-selected', String(d === day)); tab.setAttribute('aria-controls', 'day-timeline'); tab.tabIndex = d === day ? 0 : -1;
            tab.addEventListener('keydown', event => { let next; if (event.key === 'ArrowRight') next = (i + 1) % 7; if (event.key === 'ArrowLeft') next = (i + 6) % 7; if (event.key === 'Home') next = 0; if (event.key === 'End') next = 6; if (next !== undefined) { event.preventDefault(); activate(data.days[next]); } });
            tabs.append(tab);
        });
        timeline.setAttribute('aria-labelledby', `day-tab-${day.key}`);
    }
    function activate(d) { day = d; selectedShift = null; render(); document.getElementById(`day-tab-${d.key}`).focus(); }
    function place(bar, shift) {
        bar.style.left = `${100 * (shift.start - M.OPEN) / (M.CLOSE - M.OPEN)}%`;
        bar.style.width = `${100 * (shift.end - shift.start) / (M.CLOSE - M.OPEN)}%`;
        bar.title = `${clock(shift.start)} - ${clock(shift.end)} / ${labels[shift.position]}`;
        bar.setAttribute('aria-label', `${bar.dataset.employeeName}: ${bar.title}. Arrow keys move, Shift adjusts end, Alt adjusts start.`);
        bar.querySelector('.bar-label').textContent = `${M.format(shift.start)} - ${M.format(shift.end)} / ${labels[shift.position]}`;
    }
    function select(employee, shift) { selected = employee; selectedShift = shift; renderPanel(); }
    function renderTimeline() {
        timeline.replaceChildren(node('h3', `${day.label}, ${day.date}`));
        const scroll = node('div', undefined, 'timeline-scroll'); scroll.tabIndex = 0; scroll.setAttribute('role', 'region'); scroll.setAttribute('aria-label', 'Full-day shift timeline');
        const axis = node('div', undefined, 'timeline-axis'); axis.append(node('span', 'Employee / daily hours'));
        const ticks = node('div', undefined, 'timeline-ticks');
        [M.OPEN, 360, 720, 1080, M.CLOSE].forEach(value => { const tick = node('span', value === M.CLOSE ? 'Midnight (end)' : M.format(value)); tick.style.left = `${100 * (value - M.OPEN) / (M.CLOSE - M.OPEN)}%`; ticks.append(tick); });
        axis.append(ticks); scroll.append(axis);
        data.employees.forEach(employee => {
            const row = node('div', undefined, `timeline-row${selected?.id === employee.id ? ' selected' : ''}`);
            const label = button(`${employee.name} · ${M.hours(daily(employee)).toFixed(2)}h today${dirty ? ' (preview)' : ''}`, () => { selected = employee; selectedShift = null; render(); }, 'employee-select');
            label.append(node('small', `${employee.role}${employee.active ? '' : ' · Inactive / archived'}`)); row.append(label);
            const track = node('div', undefined, 'shift-track'), list = daily(employee); track.style.height = `${Math.max(1, list.length) * 46 + 8}px`;
            list.forEach((shift, index) => {
                const bar = node('div', undefined, 'shift-bar'); bar.tabIndex = 0; bar.setAttribute('role', 'button'); bar.dataset.employeeName = employee.name; bar.dataset.employeeId = employee.id; bar.dataset.index = index; bar.style.top = `${index * 46 + 4}px`;
                ['start', 'label', 'end'].forEach(mode => { const handle = node('span', mode === 'label' ? '' : '⋮', mode === 'label' ? 'bar-label' : 'bar-handle'); handle.dataset.mode = mode === 'label' ? 'move' : mode; bar.append(handle); });
                place(bar, shift); bar.addEventListener('click', () => select(employee, shift));
                bar.addEventListener('keydown', event => {
                    if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); select(employee, shift); panel.querySelector('input[type=range]')?.focus(); return; }
                    if (!['ArrowLeft', 'ArrowRight'].includes(event.key)) return;
                    event.preventDefault(); select(employee, shift); Object.assign(shift, M.adjust(shift, (event.key === 'ArrowRight' ? 1 : -1) * (event.ctrlKey ? 1 : M.STEP), event.shiftKey ? 'end' : event.altKey ? 'start' : 'move')); change();
                    timeline.querySelector(`[data-employee-id="${employee.id}"][data-index="${index}"]`)?.focus();
                });
                bar.addEventListener('pointerdown', event => {
                    if (event.button !== 0) return;
                    event.preventDefault(); select(employee, shift);
                    const original = {...shift}, origin = event.clientX, width = track.getBoundingClientRect().width, mode = event.target.dataset.mode || 'move'; let next = original;
                    bar.setPointerCapture(event.pointerId);
                    function move(e) { const delta = Math.round((e.clientX - origin) / width * (M.CLOSE - M.OPEN) / M.STEP) * M.STEP; next = M.adjust(original, delta, mode); place(bar, next); }
                    function finish(e) { bar.removeEventListener('pointermove', move); bar.removeEventListener('pointerup', finish); bar.removeEventListener('pointercancel', cancel); if (bar.hasPointerCapture(e.pointerId)) bar.releasePointerCapture(e.pointerId); if (next.start !== original.start || next.end !== original.end) { Object.assign(shift, next); change(); } }
                    function cancel(e) { next = original; place(bar, original); finish(e); }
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
        if (!selected) { panel.append(node('p', 'Select an employee.')); return; }
        const availability = selected.availability[day.key], list = daily(selected);
        if (!list.includes(selectedShift)) selectedShift = list[0] || null;
        panel.append(node('h3', selected.name), node('p', `${selected.role} · ${day.label}`));
        const hours = node('p'); hours.id = 'panel-hours'; panel.append(hours);
        panel.append(node('p', availability?.available ? `Available ${clock(availability.start)} - ${clock(availability.end)}` : 'Unavailable on this day.'));
        list.forEach((s, i) => panel.append(button(`Shift ${i + 1}: ${M.format(s.start)} - ${clock(s.end)} · ${labels[s.position]}`, () => { selectedShift = s; renderPanel(); })));
        panel.append(button('Add one-hour shift', () => {
            let start = Math.max(M.OPEN, availability?.available ? availability.start : 570);
            for (const shift of [...list].sort((a, b) => a.start - b.start)) { if (start + 60 <= shift.start) break; start = Math.max(start, shift.end); }
            if (start + 60 > M.CLOSE) { state.textContent = 'No one-hour gap remains. Adjust an existing shift.'; return; }
            selectedShift = {employee: selected.id, day: day.key, start, end: start + 60, position: selected.defaultPosition, manager_coverage: selected.manager, override_reason: ''}; shifts.push(selectedShift); change();
        }));
        if (selectedShift) {
            const shift = selectedShift;
            ['start', 'end'].forEach(kind => {
                const label = node('label'); label.htmlFor = `panel-${kind}`; label.id = `${kind}-label`;
                const slider = node('input'); slider.id = `panel-${kind}`; slider.type = 'range'; slider.min = kind === 'start' ? M.OPEN : shift.start + 1; slider.max = kind === 'start' ? shift.end - 1 : M.CLOSE; slider.step = 1; slider.value = shift[kind];
                slider.addEventListener('input', () => { shift[kind] = Number(slider.value); dirty = true; sync(); renderTimeline(); refreshPanel(); });
                panel.append(label, slider);
            });
            panel.append(button('Remove selected shift', () => { shifts = shifts.filter(s => s !== shift); selectedShift = null; change(); }));
            const reasonLabel = node('label', 'Availability override reason'); reasonLabel.htmlFor = 'panel-override';
            const reason = node('input'); reason.id = 'panel-override'; reason.maxLength = 300; reason.value = shift.override_reason;
            reason.addEventListener('input', () => { shift.override_reason = reason.value; dirty = true; sync(); refreshPanel(); }); panel.append(reasonLabel, reason);
            panel.append(node('h4', 'Position for this shift'));
            const posLabel = node('label', 'Position'); posLabel.htmlFor = 'panel-position'; const position = node('select'); position.id = 'panel-position';
            Object.entries(labels).forEach(([value, text]) => { const option = node('option', text + (selected.positions.includes(value) ? '' : ' (not qualified)')); option.value = value; option.disabled = !selected.positions.includes(value); position.append(option); }); position.value = shift.position;
            position.addEventListener('change', () => { shift.position = position.value; change(); }); panel.append(posLabel, position);
            if (selected.manager) { const wrap = node('label'); const coverage = node('input'); coverage.type = 'checkbox'; coverage.checked = shift.manager_coverage; coverage.id = 'panel-manager-coverage'; coverage.addEventListener('change', () => { shift.manager_coverage = coverage.checked; change(); }); wrap.append(coverage, document.createTextNode(' Count toward manager coverage')); panel.append(wrap, node('p', 'Select this when the shift fills a manager staffing requirement.')); }
        }
        panel.append(node('h4', 'Draft checks')); const checksBox = node('div'); checksBox.id = 'panel-checks'; panel.append(checksBox); refreshPanel();
        panel.append(node('h4', 'Requests for this day')); const requests = selected.requests.filter(r => r.startDate <= day.date && day.date <= r.endDate);
        if (!requests.length) panel.append(node('p', 'No pending or approved requests.'));
        requests.forEach(r => panel.append(node('p', `${r.status}: ${r.label}`)));
    }
    function refreshPanel() {
        document.getElementById('panel-hours').textContent = `Daily ${dirty ? 'preview' : 'saved'}: ${M.hours(daily(selected)).toFixed(2)} hours · Saved: ${M.hours(daily(selected, saved)).toFixed(2)} hours`;
        if (selectedShift) {
            for (const kind of ['start', 'end']) {
                document.getElementById(`${kind}-label`).textContent = `${kind === 'start' ? 'Start' : 'End'}: ${clock(selectedShift[kind])}`;
                document.getElementById(`panel-${kind}`).setAttribute('aria-valuetext', clock(selectedShift[kind]));
            }
            document.getElementById('panel-start').max = selectedShift.end - 1; document.getElementById('panel-end').min = selectedShift.start + 1;
        }
        const box = document.getElementById('panel-checks'); box.replaceChildren(); const issues = checks(selected);
        if (!issues.length) box.append(node('p', 'No conflicts found for this day. Save Draft to check all shifts.'));
        issues.forEach(issue => box.append(node('p', issue.text, issue.kind === 'hard' ? 'issue-note' : 'muted')));
    }
    function render() { renderTabs(); renderTimeline(); renderPanel(); sync(); }
    document.addEventListener('submit', event => { if (event.target === form) { sync(); submitting = true; return; } if (dirty) { event.preventDefault(); state.textContent = 'Save Draft before loading a week, changing requirements, generating, or publishing.'; state.scrollIntoView({block: 'center'}); } });
    document.addEventListener('click', event => { if (dirty && event.target.closest('a') && !window.confirm('You have unsaved draft changes. Leave without saving?')) event.preventDefault(); });
    window.addEventListener('beforeunload', event => { if (dirty && !submitting) { event.preventDefault(); event.returnValue = ''; } });
    render(); editor.hidden = false; document.getElementById('save-draft').disabled = false;
})();
