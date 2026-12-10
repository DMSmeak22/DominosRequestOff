// Copyright © 2026 Dylan Smeak. See LICENSE.txt for permitted use.
// Initialize the shared clock and shift-validation model.
// Inputs: root: globalThis; no DOM is required; CommonJS module.exports is used when available.
// Output: Exports model constants and functions through module.exports or root.ScheduleEditorModel.
(function (root) {
    'use strict';
    const OPEN = 1,
        CLOSE = 1440,
        STEP = 15;
    // Format a minute-of-day value as an explicit AM/PM time.
    // Inputs: minutes: numeric clock minutes; 1440 wraps to midnight.
    // Output: Returns an AM/PM string; callers add any end-of-day annotation.
    function format(minutes) {
        const clock = minutes % 1440;
        const hour = Math.floor(clock / 60);
        return `${hour % 12 || 12}:${String(clock % 60).padStart(2, '0')} ${hour < 12 ? 'AM' : 'PM'}`;
    }
    // Parse a 24-hour or AM/PM clock string into clock minutes.
    // Inputs: value: time text; end: whether a midnight result represents the day-end boundary.
    // Output: Returns numeric minutes, mapping a midnight end to 1440; throws Error for invalid text or clock values.
    function parse(value, end = false) {
        const match = value.trim().match(/^(\d{1,2}):(\d{2})\s*(am|pm)?$/i);
        if (!match) throw new Error('Use times such as 9:30 AM-5:00 PM.');
        let hour = Number(match[1]);
        const minute = Number(match[2]),
            period = match[3]?.toUpperCase();
        if (minute > 59 || hour > (period ? 12 : 23) || (period && hour < 1))
            throw new Error('Enter a valid hour and minute with AM or PM.');
        if (period) hour = (hour % 12) + (period === 'PM' ? 12 : 0);
        const result = hour * 60 + minute;
        return end && result === 0 ? CLOSE : result;
    }
    // Parse semicolon-separated shift ranges for the text-format helpers.
    // Inputs: text: time pairs separated by a hyphen or to, with semicolons between shifts.
    // Output: Returns {start, end} objects in minutes; throws Error for malformed or nonpositive ranges.
    function ranges(text) {
        // Decode each nonblank range with the map callback after filtering empty text.
        // Inputs: part: one semicolon-delimited range string; uses parse for each endpoint.
        // Output: Each callback returns a {start, end} range or throws Error; the enclosing expression returns the range array.
        return text
            .split(';')
            .filter(part => part.trim())
            .map(part => {
                const parts = part.trim().split(/\s+to\s+|-/i);
                if (parts.length !== 2)
                    throw new Error('Separate shifts with a semicolon, using AM/PM for each time.');
                const start = parse(parts[0]),
                    end = parse(parts[1], true);
                if (start >= end)
                    throw new Error('A shift must end after it starts, by 12:00 AM (midnight).');
                return { start, end };
            });
    }
    // Convert minute-based shift ranges to editable clock text.
    // Inputs: shifts: array of objects with numeric start and end minutes.
    // Output: Returns semicolon-separated AM/PM ranges; does not mutate shifts.
    function serialize(shifts) {
        return shifts.map(s => `${format(s.start)}-${format(s.end)}`).join('; ');
    }
    // Check whether two minute-based intervals overlap.
    // Inputs: a/b: objects with numeric start and end boundaries.
    // Output: Returns a boolean; intervals touching only at an endpoint do not overlap.
    function overlap(a, b) {
        return a.start < b.end && b.start < a.end;
    }
    // Sum the wall-clock duration of shift intervals.
    // Inputs: shifts: array of objects with numeric start/end minutes; caller supplies valid ranges.
    // Output: Returns numeric total hours, or zero for an empty array.
    function hours(shifts) {
        return shifts.reduce((total, s) => total + (s.end - s.start) / 60, 0);
    }
    // Round a clock value to the nearest editor increment.
    // Inputs: minutes: numeric clock minutes; uses the enclosing STEP of 15 minutes.
    // Output: Returns rounded minutes without enforcing daily bounds.
    function snap(minutes) {
        return Math.round(minutes / STEP) * STEP;
    }
    // Round a clock value upward to the next editor increment.
    // Inputs: minutes: numeric clock minutes; uses the enclosing STEP of 15 minutes.
    // Output: Returns aligned minutes, retaining an already aligned value; does not enforce daily bounds.
    function snapUp(minutes) {
        return Math.ceil(minutes / STEP) * STEP;
    }
    // Move or resize a shift while enforcing editor increments and daily bounds.
    // Inputs: shift: object with minute-based start/end; delta: minute change; mode: move, start, or end.
    // Output: Returns a copied shift on the 15-minute grid, at least one step long, starting at 12:15 AM or later and ending by 1440.
    function adjust(shift, delta, mode = 'move') {
        const firstStart = snapUp(OPEN);
        const start = Math.max(firstStart, Math.min(CLOSE - STEP, snap(shift.start)));
        const end = Math.max(start + STEP, Math.min(CLOSE, snap(shift.end)));
        if (mode === 'start')
            return {
                ...shift,
                start: Math.max(firstStart, Math.min(end - STEP, snap(shift.start + delta))),
                end,
            };
        if (mode === 'end')
            return {
                ...shift,
                start,
                end: Math.max(start + STEP, Math.min(CLOSE, snap(shift.end + delta))),
            };
        const moved = Math.max(firstStart - start, Math.min(CLOSE - end, snap(delta)));
        return { ...shift, start: start + moved, end: end + moved };
    }
    // Collect live assignment warnings and blocking conflicts for one employee/day.
    // Inputs: employee: active/maximum/availability/requests data; day/date: weekday key and ISO date; shifts: daily minute-based rows.
    // Inputs: weeklyHours: numeric week total; reason: optional fallback override text; weeklyShifts: week rows, defaulting to shifts.
    // Output: Returns deduplicated {kind, text} issues, with kind set to hard or notice according to applicable override reasons.
    function issues(employee, day, date, shifts, weeklyHours, reason = '', weeklyShifts = shifts) {
        const result = [];
        // Append a validation message only once.
        // Inputs: kind/text: severity and message strings; captures the outer result array.
        // Output: Returns undefined; appends a {kind, text} object unless that text already exists.
        const add = (kind, text) => {
            if (!result.some(i => i.text === text)) result.push({ kind, text });
        };
        if (shifts.length && !employee.active)
            add('hard', 'Inactive employee: remove assignments.');
        // Check whether a shift has an applicable manual-exception reason.
        // Inputs: shift: row with optional override_reason; captures the enclosing fallback reason string.
        // Output: Returns a boolean after trimming the shift reason or fallback.
        const hasReason = shift => Boolean((shift.override_reason || reason).trim());
        if (weeklyHours > employee.maximum) {
            const overridden = weeklyShifts.some(hasReason);
            add(
                overridden ? 'notice' : 'hard',
                `Weekly hours exceed the maximum of ${employee.maximum}.${overridden ? ' Manual override reason recorded.' : ' Enter a manual override reason to save this exception.'}`
            );
        }
        const availability = employee.availability[day];
        // Validate each daily shift against clock bounds, availability, overlaps, and requests.
        // Inputs: shift/index: current daily row and array index; captures employee, date, shifts, reason, and add.
        // Output: Returns undefined per row; appends deduplicated hard or notice messages to result.
        shifts.forEach((shift, index) => {
            if (shift.start < OPEN || shift.end > CLOSE || shift.end <= shift.start)
                add(
                    'hard',
                    'Shifts must stay between 12:01 AM and 12:00 AM (midnight ending this day).'
                );
            if (
                !availability?.available ||
                shift.start < availability.start ||
                shift.end > availability.end
            ) {
                const override = (shift.override_reason || reason).trim();
                add(
                    override ? 'notice' : 'hard',
                    override
                        ? 'Availability exception recorded. Save Draft to apply it.'
                        : 'Outside availability: adjust this shift or enter a manual override reason.'
                );
            }
            // Select other daily shifts that overlap the current shift.
            // Inputs: Filter callback takes other/j: candidate row and index; captures current shift/index and overlap.
            // Output: Returns a boolean excluding the current row; the enclosing expression returns the overlapping row array.
            const overlapping = shifts.filter((other, j) => j !== index && overlap(shift, other));
            if (overlapping.length) {
                const overridden = hasReason(shift) || overlapping.every(hasReason);
                add(
                    overridden ? 'notice' : 'hard',
                    overridden
                        ? 'Overlapping shifts: manual override reason recorded.'
                        : 'Overlapping shifts: adjust a shift or enter a manual override reason.'
                );
            }
            // Add a message for each overlapping request on the selected date.
            // Inputs: Filter/forEach callbacks take request r; captures date, shift, hasReason, and add.
            // Output: Filters by inclusive dates and time overlap, then appends a hard approved-request issue or a notice.
            employee.requests
                .filter(r => r.startDate <= date && date <= r.endDate && overlap(shift, r))
                .forEach(r => {
                    const approved = r.status === 'approved',
                        overridden = approved && hasReason(shift);
                    add(
                        approved && !overridden ? 'hard' : 'notice',
                        `${approved ? 'Approved time off' : 'Pending time-off request'}: ${r.label}${overridden ? ' · Manual override reason recorded.' : approved ? ' · Enter a manual override reason to save this exception.' : ''}`
                    );
                });
        });
        return result;
    }
    const model = {
        OPEN,
        CLOSE,
        STEP,
        format,
        parse,
        ranges,
        serialize,
        overlap,
        hours,
        snap,
        snapUp,
        adjust,
        issues,
    };
    if (typeof module !== 'undefined' && module.exports) module.exports = model;
    else root.ScheduleEditorModel = model;
})(globalThis);
