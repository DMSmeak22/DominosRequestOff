// Copyright © 2026 Dylan Smeak. See LICENSE.txt for permitted use.
// Initialize the interactive draft editor when its model and JSON data are present.
// Inputs: No arguments; requires ScheduleEditorModel, schedule-editor-data JSON, and builder DOM controls.
// Output: Returns undefined; renders controls and registers handlers that edit the local draft and submit serialized data.
(function () {
    'use strict';
    const M = window.ScheduleEditorModel,
        source = document.getElementById('schedule-editor-data');
    if (!source || !M) return;
    const data = JSON.parse(source.textContent),
        form = document.getElementById('draft-form');
    const editor = document.getElementById('visual-editor'),
        timeline = document.getElementById('day-timeline');
    const panel = document.getElementById('constraint-panel'),
        state = document.getElementById('draft-state');
    // Choose the requested weekday while initializing the local editor state.
    // Inputs: Find callback takes d: day object from data.days; captures data.selectedDay; other declarations use employee/shift data.
    // Output: Callback returns a boolean match; the selected day falls back to the first day and draft selection/dirty flags are initialized.
    let shifts = data.shifts,
        day = data.days.find(d => d.key === data.selectedDay) || data.days[0],
        selected = data.employees[0],
        selectedShift = null,
        dirty = data.unsaved || false,
        submitting = false;
    const saved = JSON.parse(JSON.stringify(data.savedShifts || shifts));
    const labels = { driver: 'Driver', insider: 'Insider', shift_lead: 'Shift Lead' };
    // Create a DOM element with optional text and CSS class.
    // Inputs: tag: HTML tag name; text: optional textContent; cls: optional className; requires document.
    // Output: Returns the detached element; text is assigned through textContent.
    function node(tag, text, cls) {
        const el = document.createElement(tag);
        if (text !== undefined) el.textContent = text;
        if (cls) el.className = cls;
        return el;
    }
    // Create a non-submit button and attach its click action.
    // Inputs: text: label; action: click callback receiving the event; cls: optional CSS class string.
    // Output: Returns a detached button with type=button and the registered listener.
    function button(text, action, cls = 'button secondary') {
        const el = node('button', text, cls);
        el.type = 'button';
        el.addEventListener('click', action);
        return el;
    }
    // Select an employee shifts on the currently selected day.
    // Inputs: employee: object with id; list: optional shift array defaulting to the current draft; captures day.
    // Output: Returns a filtered shift array without changing the source list.
    function daily(employee, list = shifts) {
        return list.filter(s => s.employee === employee.id && s.day === day.key);
    }
    // Calculate an employee total weekly draft hours.
    // Inputs: employee: object with id; captures the current shifts array and shared model M.
    // Output: Returns numeric wall-clock hours across all days for that employee.
    function weekly(employee) {
        return M.hours(shifts.filter(s => s.employee === employee.id));
    }
    // Format editor minutes with an explicit day-end midnight label.
    // Inputs: value: numeric clock minutes; uses M.format.
    // Output: Returns an AM/PM string, appending the end-of-day note when value is 1440.
    function clock(value) {
        return M.format(value) + (value === 1440 ? ' (midnight, end of day)' : '');
    }
    // Combine live time/availability checks with position and manager qualifications.
    // Inputs: employee: editor employee object with positions, manager, availability, requests, and hour limits; captures day/shifts.
    // Output: Returns {kind, text} issues for that employee selected-day shifts using full-week hours and reasons.
    function checks(employee) {
        const list = daily(employee);
        // Limit weekly validation context to the employee being checked.
        // Inputs: Filter callback takes s: current draft row; captures employee.id, shifts, day, list, weekly, and M.
        // Output: Callback returns whether s belongs to employee; the enclosing model call returns daily issues with that employee weekly context.
        const issues = M.issues(
            employee,
            day.key,
            day.date,
            list,
            weekly(employee),
            '',
            shifts.filter(s => s.employee === employee.id)
        );
        // Check each selected-day shift for role and manager-coverage eligibility.
        // Inputs: s: shift row; captures employee.positions, employee.manager, and the local issues array.
        // Output: Returns undefined; appends hard issues for unqualified assignments.
        list.forEach(s => {
            if (!employee.positions.includes(s.position))
                issues.push({ kind: 'hard', text: 'Employee is not qualified for this position.' });
            if (s.manager_coverage && s.position === 'driver')
                issues.push({ kind: 'hard', text: 'Driver shifts count toward driver coverage only.' });
            if (s.manager_coverage && !employee.manager)
                issues.push({
                    kind: 'hard',
                    text: 'Only Assistant Managers and General Managers qualify for manager coverage.',
                });
        });
        return issues;
    }
    // Synchronize the hidden draft payload, save state, and weekly-hour summaries.
    // Inputs: No arguments; captures shifts, dirty, data.employees, state, and M; requires builder payload/summary DOM nodes.
    // Output: Returns undefined; writes JSON with formatted times and updates saved/preview labels and hour totals.
    function sync() {
        // Serialize local shift times through a mapping callback for the hidden form payload.
        // Inputs: Map callback takes s: minute-based draft row; captures M.format and the current shifts array.
        // Output: Returns a copied row with AM/PM start/end text; the enclosing expression stores the JSON payload in the form.
        document.getElementById('shift-payload').value = JSON.stringify(
            shifts.map(s => ({ ...s, start: M.format(s.start), end: M.format(s.end) }))
        );
        state.textContent = dirty
            ? 'Unsaved preview. Save Draft to keep changes.'
            : 'Showing saved draft.';
        document.getElementById('coverage-state').textContent = dirty
            ? 'Coverage reflects the saved draft. Unsaved edits are not counted; save the draft to refresh these checks.'
            : 'Saved draft coverage. Each gap is a continuous shortage of the same position and number of employees. See All coverage checks for detailed staffing totals.';
        // Refresh any rendered weekly-hour cell for each employee.
        // Inputs: e: editor employee object; captures weekly and the document with optional data-weekly-employee cells.
        // Output: Returns undefined; writes two-decimal hour totals to matching cells.
        data.employees.forEach(e => {
            const cell = document.querySelector(`[data-weekly-employee="${e.id}"]`);
            if (cell) cell.textContent = weekly(e).toFixed(2);
        });
        document.getElementById('weekly-hours-state').textContent = dirty
            ? 'Live preview of weekly hours (not yet saved)'
            : 'Saved draft totals';
        // Count employees below target and above maximum for the weekly summary.
        // Inputs: Filter callbacks take e: employee with target/maximum; capture weekly totals and dirty state.
        // Output: Each callback returns a boolean; the enclosing expression writes counts and an optional preview suffix.
        document.getElementById('hours-summary').textContent =
            `${data.employees.filter(e => weekly(e) < e.target).length} below target · ${data.employees.filter(e => weekly(e) > e.maximum).length} over maximum${dirty ? ' (preview)' : ''}`;
    }
    // Mark a local shift edit as unsaved and refresh affected controls.
    // Inputs: No arguments; uses the current draft state and editor DOM through sync/render helpers.
    // Output: Returns undefined; sets dirty=true and redraws payload, timeline, and side panel.
    function change() {
        dirty = true;
        sync();
        renderTimeline();
        renderPanel();
    }
    // Rebuild weekday tabs and the clear-day confirmation context.
    // Inputs: No arguments; captures data.days, day, editor, timeline, and clear-day DOM nodes.
    // Output: Returns undefined; replaces tabs, registers keyboard navigation, and updates selection/accessibility attributes.
    function renderTabs() {
        const tabs = editor.querySelector('.editor-tabs');
        tabs.replaceChildren();
        // Build one accessible day tab and its activation callbacks.
        // Inputs: d/i: weekday data and index; captures day, tabs, data.days, and activate.
        // Output: Returns undefined; appends a button whose click selects d and whose keydown navigates between days.
        data.days.forEach((d, i) => {
            // Activate this weekday when its tab is clicked.
            // Inputs: Click callback ignores the event and captures d: day object plus activate; the enclosing call supplies the tab label/style.
            // Output: Callback returns undefined after changing the selected day and refreshing/focusing the editor; the expression returns the tab button.
            const tab = button(`${d.label} ${d.date.slice(5)}`, () => activate(d), 'day-tab');
            tab.id = `day-tab-${d.key}`;
            tab.setAttribute('role', 'tab');
            tab.setAttribute('aria-selected', String(d === day));
            tab.setAttribute('aria-controls', 'day-timeline');
            tab.tabIndex = d === day ? 0 : -1;
            // Navigate weekday tabs with the arrow, Home, and End keys.
            // Inputs: event: KeyboardEvent; captures i, data.days, and activate.
            // Output: Returns undefined; prevents handled keys and activates/focuses the resulting weekday.
            tab.addEventListener('keydown', event => {
                let next;
                if (event.key === 'ArrowRight') next = (i + 1) % 7;
                if (event.key === 'ArrowLeft') next = (i + 6) % 7;
                if (event.key === 'Home') next = 0;
                if (event.key === 'End') next = 6;
                if (next !== undefined) {
                    event.preventDefault();
                    activate(data.days[next]);
                }
            });
            tabs.append(tab);
        });
        timeline.setAttribute('aria-labelledby', `day-tab-${day.key}`);
        document.getElementById('clear-day-value').value = day.key;
        document.getElementById('clear-day-description').textContent =
            `Remove all saved draft shifts for ${day.label}, ${day.date}. Staffing requirements and published shifts are retained.`;
    }
    // Select a different weekday and move focus to its tab.
    // Inputs: d: day object from data.days; uses render and the matching day-tab DOM element.
    // Output: Returns undefined; changes day, clears the selected shift, redraws, and focuses the tab.
    function activate(d) {
        day = d;
        selectedShift = null;
        render();
        document.getElementById(`day-tab-${d.key}`).focus();
    }
    // Position and label a shift bar on the full-day timeline.
    // Inputs: bar: element with employee-name dataset and .bar-label child; shift: minute-based row with position.
    // Output: Returns undefined; updates bar geometry, tooltip, accessible label, and visible clock text.
    function place(bar, shift) {
        bar.style.left = `${(100 * (shift.start - M.OPEN)) / (M.CLOSE - M.OPEN)}%`;
        bar.style.width = `${(100 * (shift.end - shift.start)) / (M.CLOSE - M.OPEN)}%`;
        bar.title = `${clock(shift.start)} - ${clock(shift.end)} / ${labels[shift.position]}`;
        bar.setAttribute(
            'aria-label',
            `${bar.dataset.employeeName}: ${bar.title}. Arrow keys move, Shift adjusts end, Alt adjusts start.`
        );
        bar.querySelector('.bar-label').textContent =
            `${M.format(shift.start)} - ${M.format(shift.end)} / ${labels[shift.position]}`;
    }
    // Select an employee and shift for side-panel editing.
    // Inputs: employee: editor employee object; shift: associated draft row; requires the constraint-panel DOM.
    // Output: Returns undefined; updates selection state and rebuilds the panel.
    function select(employee, shift) {
        selected = employee;
        selectedShift = shift;
        renderPanel();
    }
    // Rebuild employee tracks and interactive shift bars for the selected day.
    // Inputs: No arguments; captures data.employees, day, shifts, selected, M, timeline, and panel.
    // Output: Returns undefined; renders hours/bars and attaches keyboard and pointer editing handlers.
    function renderTimeline() {
        timeline.replaceChildren(node('h3', `${day.label}, ${day.date}`));
        const scroll = node('div', undefined, 'timeline-scroll');
        scroll.tabIndex = 0;
        scroll.setAttribute('role', 'region');
        scroll.setAttribute('aria-label', 'Full-day shift timeline');
        const axis = node('div', undefined, 'timeline-axis');
        axis.append(node('span', 'Employee / daily hours'));
        const ticks = node('div', undefined, 'timeline-ticks');
        // Place clock-axis markers across the permitted daily interval.
        // Inputs: value: one marker minute; captures M, ticks, and node.
        // Output: Returns undefined; appends a labeled marker at its percentage position.
        [M.OPEN, 360, 720, 1080, M.CLOSE].forEach(value => {
            const tick = node('span', value === M.CLOSE ? 'Midnight (end)' : M.format(value));
            tick.style.left = `${(100 * (value - M.OPEN)) / (M.CLOSE - M.OPEN)}%`;
            ticks.append(tick);
        });
        axis.append(ticks);
        scroll.append(axis);
        // Build an employee row with daily hours and stacked shift bars.
        // Inputs: employee: editor employee object; captures selected/day/shifts, scroll, M, and DOM/render helpers.
        // Output: Returns undefined; appends the track and registers a label click that selects the employee and redraws.
        data.employees.forEach(employee => {
            const row = node(
                'div',
                undefined,
                `timeline-row${selected?.id === employee.id ? ' selected' : ''}`
            );
            // Select an employee without retaining a previously selected shift.
            // Inputs: Click callback ignores the event; captures employee, selected, selectedShift, and render.
            // Output: Returns undefined after updating selection and redrawing; the enclosing call creates the employee label button.
            const label = button(
                `${employee.name} · ${M.hours(daily(employee)).toFixed(2)}h today${dirty ? ' (preview)' : ''}`,
                () => {
                    selected = employee;
                    selectedShift = null;
                    render();
                },
                'employee-select'
            );
            label.append(
                node('small', `${employee.role}${employee.active ? '' : ' · Inactive / archived'}`)
            );
            row.append(label);
            const track = node('div', undefined, 'shift-track'),
                list = daily(employee);
            track.style.height = `${Math.max(1, list.length) * 46 + 8}px`;
            // Create a focusable bar and its editing handlers for one daily shift.
            // Inputs: shift/index: daily row and stack index; captures employee, track, M, panel, and selection helpers.
            // Output: Returns undefined; appends a bar with selection, keyboard, and drag behavior.
            list.forEach((shift, index) => {
                const bar = node('div', undefined, 'shift-bar');
                bar.tabIndex = 0;
                bar.setAttribute('role', 'button');
                bar.dataset.employeeName = employee.name;
                bar.dataset.employeeId = employee.id;
                bar.dataset.index = index;
                bar.style.top = `${index * 46 + 4}px`;
                // Create the resize handles and move label within a shift bar.
                // Inputs: mode: start, label, or end; captures bar and node.
                // Output: Returns undefined; appends a child with a pointer-editing mode in its dataset.
                ['start', 'label', 'end'].forEach(mode => {
                    const handle = node(
                        'span',
                        mode === 'label' ? '' : '⋮',
                        mode === 'label' ? 'bar-label' : 'bar-handle'
                    );
                    handle.dataset.mode = mode === 'label' ? 'move' : mode;
                    bar.append(handle);
                });
                // Select this employee and shift when its positioned bar is clicked.
                // Inputs: Click callback takes no arguments; captures employee, shift, bar, and select.
                // Output: Returns undefined; place updates geometry and clicking rebuilds the selected-shift panel.
                place(bar, shift);
                bar.addEventListener('click', () => select(employee, shift));
                // Select a bar or adjust its times using the keyboard.
                // Inputs: event: KeyboardEvent; captures employee/shift/index, M, timeline, and panel; Shift resizes end and Alt resizes start.
                // Output: Returns undefined; handles activation/arrow keys, changes the local draft when adjusted, and restores focus.
                bar.addEventListener('keydown', event => {
                    if (event.key === 'Enter' || event.key === ' ') {
                        event.preventDefault();
                        select(employee, shift);
                        return;
                    }
                    if (!['ArrowLeft', 'ArrowRight'].includes(event.key)) return;
                    event.preventDefault();
                    select(employee, shift);
                    Object.assign(
                        shift,
                        M.adjust(
                            shift,
                            (event.key === 'ArrowRight' ? 1 : -1) * M.STEP,
                            event.shiftKey ? 'end' : event.altKey ? 'start' : 'move'
                        )
                    );
                    change();
                    timeline
                        .querySelector(`[data-employee-id="${employee.id}"][data-index="${index}"]`)
                        ?.focus();
                });
                // Start a primary-pointer move or resize with a captured original shift.
                // Inputs: event: PointerEvent; captures bar, shift, employee, track, and M; reads the clicked handle mode.
                // Output: Returns undefined; captures the pointer and installs move, finish, and cancel handlers.
                bar.addEventListener('pointerdown', event => {
                    if (event.button !== 0) return;
                    event.preventDefault();
                    select(employee, shift);
                    const original = { ...shift },
                        origin = event.clientX,
                        width = track.getBoundingClientRect().width,
                        mode = event.target.dataset.mode || 'move';
                    let next = original;
                    bar.setPointerCapture(event.pointerId);
                    // Preview a snapped shift move or resize during a pointer drag.
                    // Inputs: e: pointermove event; captures origin, width, original shift, mode, M, and bar from pointerdown.
                    // Output: Returns undefined; updates the tentative next shift and bar position without committing the draft row.
                    function move(e) {
                        const delta =
                            Math.round(
                                (((e.clientX - origin) / width) * (M.CLOSE - M.OPEN)) / M.STEP
                            ) * M.STEP;
                        next = M.adjust(original, delta, mode);
                        place(bar, next);
                    }
                    // Release drag handlers and commit a changed tentative shift.
                    // Inputs: e: pointerup/cancel event with pointerId; captures bar, original, next, shift, and drag handlers.
                    // Output: Returns undefined; releases pointer capture and copies changed times into the draft before refreshing it.
                    function finish(e) {
                        bar.removeEventListener('pointermove', move);
                        bar.removeEventListener('pointerup', finish);
                        bar.removeEventListener('pointercancel', cancel);
                        if (bar.hasPointerCapture(e.pointerId))
                            bar.releasePointerCapture(e.pointerId);
                        if (next.start !== original.start || next.end !== original.end) {
                            Object.assign(shift, next);
                            change();
                        }
                    }
                    // Restore the original bar when a pointer drag is cancelled.
                    // Inputs: e: pointercancel event; captures original, next, bar, and finish.
                    // Output: Returns undefined; restores the preview and cleans up through finish without committing changed times.
                    function cancel(e) {
                        next = original;
                        place(bar, original);
                        finish(e);
                    }
                    bar.addEventListener('pointermove', move);
                    bar.addEventListener('pointerup', finish);
                    bar.addEventListener('pointercancel', cancel);
                });
                track.append(bar);
            });
            row.append(track);
            scroll.append(row);
        });
        timeline.append(scroll);
        if (!data.employees.length)
            timeline.append(node('p', 'Create employee accounts to begin scheduling.'));
    }
    // Build selected-employee shift controls, hours, validation notes, and requests.
    // Inputs: No arguments; captures selected/day/shifts/saved data, panel, labels, and the shared time model.
    // Output: Returns undefined; reconciles selectedShift and registers local add/remove/override/position/coverage edits.
    function renderPanel() {
        panel.replaceChildren();
        if (!selected) {
            panel.append(node('p', 'Select an employee.'));
            return;
        }
        const availability = selected.availability[day.key],
            list = daily(selected);
        if (!list.includes(selectedShift)) selectedShift = list[0] || null;
        panel.append(node('h3', selected.name), node('p', `${selected.role} · ${day.label}`));
        const hours = node('p');
        hours.id = 'panel-hours';
        panel.append(hours);
        panel.append(
            node(
                'p',
                availability?.available
                    ? `Available ${clock(availability.start)} - ${clock(availability.end)}`
                    : 'Unavailable on this day.'
            )
        );
        // List existing daily shifts as side-panel selection buttons.
        // Inputs: s/i: daily shift and index; captures panel, labels, clock, and selectedShift.
        // Output: Returns undefined; appends buttons whose callbacks select s and rebuild the panel.
        list.forEach((s, i) =>
            panel.append(
                button(
                    `Shift ${i + 1}: ${M.format(s.start)} - ${clock(s.end)} · ${labels[s.position]}`,
                    () => {
                        selectedShift = s;
                        renderPanel();
                    }
                )
            )
        );
        // Add a one-hour shift in the next available gap when clicked.
        // Inputs: Click callback takes no arguments; captures selected, day, availability, list, shifts, M, and state.
        // Output: Returns undefined; adds/selects an unsaved row and refreshes, or displays a no-gap message.
        panel.append(
            button('Add one-hour shift', () => {
                let start = M.snapUp(
                    Math.max(M.OPEN, availability?.available ? availability.start : 570)
                );
                // Search daily shifts chronologically for the next one-hour insertion gap.
                // Inputs: Comparator receives a/b: shift rows with numeric start; captures list, start, and M.snapUp in the enclosing loop.
                // Output: Comparator returns the start-minute difference; the loop advances the proposed start past occupied intervals.
                for (const shift of [...list].sort((a, b) => a.start - b.start)) {
                    if (start + 60 <= shift.start) break;
                    start = M.snapUp(Math.max(start, shift.end));
                }
                if (start + 60 > M.CLOSE) {
                    state.textContent = 'No one-hour gap remains. Adjust an existing shift.';
                    return;
                }
                selectedShift = {
                    employee: selected.id,
                    day: day.key,
                    start,
                    end: start + 60,
                    position: selected.defaultPosition,
                    manager_coverage: selected.manager,
                    override_reason: '',
                };
                shifts.push(selectedShift);
                change();
            })
        );
        if (selectedShift) {
            const shift = selectedShift;
            // Remove the selected draft row when its button is clicked.
            // Inputs: Click callback takes no arguments; captures shift, shifts, selectedShift, and change.
            // Output: Returns undefined; filters the row out, clears selection, and refreshes the unsaved draft.
            panel.append(
                button('Remove selected shift', () => {
                    shifts = shifts.filter(s => s !== shift);
                    selectedShift = null;
                    change();
                })
            );
            const reasonLabel = node('label', 'Manual override reason');
            reasonLabel.htmlFor = 'panel-override';
            const reason = node('input');
            reason.id = 'panel-override';
            reason.maxLength = 300;
            reason.value = shift.override_reason;
            // Update the selected shift manual-exception reason as it is typed.
            // Inputs: Input callback takes no arguments; captures reason input, shift, sync, and refreshPanel.
            // Output: Returns undefined; stores the input value, marks dirty, and refreshes payload and issue messages.
            reason.addEventListener('input', () => {
                shift.override_reason = reason.value;
                dirty = true;
                sync();
                refreshPanel();
            });
            panel.append(reasonLabel, reason);
            panel.append(
                node(
                    'p',
                    'A reason permits manual exceptions to availability, approved time off, overlaps, and maximum weekly hours. Saved exceptions count toward staffing coverage.',
                    'muted'
                )
            );
            panel.append(node('h4', 'Position for this shift'));
            const posLabel = node('label', 'Position');
            posLabel.htmlFor = 'panel-position';
            const position = node('select');
            position.id = 'panel-position';
            // Create position options and disable qualifications the employee lacks.
            // Inputs: value/text: position entry; captures selected.positions, position select, labels, and node.
            // Output: Returns undefined; appends each option; the following assignment selects the shift current position.
            Object.entries(labels).forEach(([value, text]) => {
                const option = node(
                    'option',
                    text + (selected.positions.includes(value) ? '' : ' (not qualified)')
                );
                option.value = value;
                option.disabled = !selected.positions.includes(value);
                position.append(option);
            });
            position.value = shift.position;
            // Apply a newly selected shift position.
            // Inputs: Change callback takes no arguments; captures position select, shift, and change.
            // Output: Returns undefined; updates the local position and refreshes the unsaved draft.
            position.addEventListener('change', () => {
                shift.position = position.value;
                if (shift.position === 'driver') shift.manager_coverage = false;
                change();
            });
            panel.append(posLabel, position);
            // Offer manager-coverage editing for a manager employee.
            // Inputs: Change callback takes no arguments; captures coverage checkbox, shift, selected.manager, and change.
            // Output: Returns undefined; creates the checkbox and saves its checked state into the local draft on change.
            if (selected.manager && shift.position !== 'driver') {
                const wrap = node('label');
                const coverage = node('input');
                coverage.type = 'checkbox';
                coverage.checked = shift.manager_coverage;
                coverage.id = 'panel-manager-coverage';
                coverage.addEventListener('change', () => {
                    shift.manager_coverage = coverage.checked;
                    change();
                });
                wrap.append(coverage, document.createTextNode(' Count toward manager coverage'));
                panel.append(
                    wrap,
                    node('p', 'Select this when the shift fills a manager staffing requirement.')
                );
            }
        }
        panel.append(node('h4', 'Draft checks'));
        const checksBox = node('div');
        checksBox.id = 'panel-checks';
        panel.append(checksBox);
        refreshPanel();
        // Filter employee requests to the selected calendar day.
        // Inputs: Filter callback takes request r; captures selected.requests and day.date as ISO date strings.
        // Output: Returns matching request objects for inclusive startDate/endDate boundaries; also appends the section heading.
        panel.append(node('h4', 'Requests for this day'));
        const requests = selected.requests.filter(
            r => r.startDate <= day.date && day.date <= r.endDate
        );
        if (!requests.length) panel.append(node('p', 'No pending or approved requests.'));
        // Render the status and period label of each matching time-off request.
        // Inputs: r: request object with status and label; captures panel and node.
        // Output: Returns undefined; appends a text paragraph for each request.
        requests.forEach(r => panel.append(node('p', `${r.status}: ${r.label}`)));
    }
    // Refresh live panel hours and conflict messages.
    // Inputs: No arguments; requires a selected employee and rendered panel nodes; uses dirty, saved, and checks.
    // Output: Returns undefined; updates daily hours and validation notes.
    function refreshPanel() {
        document.getElementById('panel-hours').textContent =
            `Daily ${dirty ? 'preview' : 'saved'}: ${M.hours(daily(selected)).toFixed(2)} hours · Saved: ${M.hours(daily(selected, saved)).toFixed(2)} hours`;
        const box = document.getElementById('panel-checks');
        box.replaceChildren();
        const issues = checks(selected);
        if (!issues.length)
            box.append(
                node('p', 'No conflicts found for this day. Save Draft to check all shifts.')
            );
        // Render each live validation message with its severity styling.
        // Inputs: issue: {kind, text} result; captures the checks box and node helper.
        // Output: Returns undefined; appends a hard-issue or muted notice paragraph.
        issues.forEach(issue =>
            box.append(node('p', issue.text, issue.kind === 'hard' ? 'issue-note' : 'muted'))
        );
    }
    // Refresh all main editor views and serialized state.
    // Inputs: No arguments; uses current day, employee selection, shifts, and rendered builder DOM.
    // Output: Returns undefined; rebuilds tabs, timeline, panel, and hidden payload through the render/sync helpers.
    function render() {
        renderTabs();
        renderTimeline();
        renderPanel();
        sync();
    }
    // Prepare permitted draft/clear submissions and guard other actions with unsaved edits.
    // Inputs: event: submit event; captures form, dirty, submitting, state, sync, and payload/clear-preview DOM nodes.
    // Output: Returns undefined; serializes edits, sets submitting, or prevents submission and displays a save-first message.
    document.addEventListener('submit', event => {
        if (event.target === form) {
            sync();
            submitting = true;
            return;
        }
        if (event.target.id === 'clear-schedule-form') {
            submitting = true;
            return;
        }
        if (event.target.id === 'clear-day-form') {
            sync();
            document.getElementById('clear-day-preview').value = dirty
                ? document.getElementById('shift-payload').value
                : '';
            submitting = true;
            return;
        }
        if (dirty) {
            event.preventDefault();
            state.textContent =
                'Save Draft before loading a week, changing requirements, generating, or publishing.';
            state.scrollIntoView({ block: 'center' });
        }
    });
    // Confirm link navigation while draft edits are unsaved.
    // Inputs: event: click event; captures dirty and uses closest(anchor) plus window.confirm.
    // Output: Returns undefined; prevents link navigation if the user declines to discard edits.
    document.addEventListener('click', event => {
        if (
            dirty &&
            event.target.closest('a') &&
            !window.confirm('You have unsaved draft changes. Leave without saving?')
        )
            event.preventDefault();
    });
    // Request the browser leave-page warning for unsaved draft changes.
    // Inputs: event: beforeunload event; captures dirty and submitting.
    // Output: Returns undefined; sets the browser warning signal only for dirty, non-submitting state.
    window.addEventListener('beforeunload', event => {
        if (dirty && !submitting) {
            event.preventDefault();
            event.returnValue = '';
        }
    });
    render();
    editor.hidden = false;
    document.getElementById('save-draft').disabled = false;
    document.getElementById('clear-day').disabled = false;
})();
