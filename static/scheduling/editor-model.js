(function (root) {
    'use strict';
    const OPEN = 1, CLOSE = 1440, STEP = 15;
    function format(minutes) {
        const clock = minutes % 1440;
        const hour = Math.floor(clock / 60);
        return `${hour % 12 || 12}:${String(clock % 60).padStart(2, '0')} ${hour < 12 ? 'AM' : 'PM'}`;
    }
    function parse(value, end = false) {
        const match = value.trim().match(/^(\d{1,2}):(\d{2})\s*(am|pm)?$/i);
        if (!match) throw new Error('Use times such as 9:30 AM-5:00 PM.');
        let hour = Number(match[1]);
        const minute = Number(match[2]), period = match[3]?.toUpperCase();
        if (minute > 59 || hour > (period ? 12 : 23) || (period && hour < 1)) throw new Error('Enter a valid hour and minute with AM or PM.');
        if (period) hour = hour % 12 + (period === 'PM' ? 12 : 0);
        const result = hour * 60 + minute;
        return end && result === 0 ? CLOSE : result;
    }
    function ranges(text) {
        return text.split(';').filter(part => part.trim()).map(part => {
            const parts = part.trim().split(/\s+to\s+|-/i);
            if (parts.length !== 2) throw new Error('Separate shifts with a semicolon, using AM/PM for each time.');
            const start = parse(parts[0]), end = parse(parts[1], true);
            if (start >= end) throw new Error('A shift must end after it starts, by 12:00 AM (midnight).');
            return {start, end};
        });
    }
    function serialize(shifts) { return shifts.map(s => `${format(s.start)}-${format(s.end)}`).join('; '); }
    function overlap(a, b) { return a.start < b.end && b.start < a.end; }
    function hours(shifts) { return shifts.reduce((total, s) => total + (s.end - s.start) / 60, 0); }
    function adjust(shift, delta, mode = 'move') {
        if (mode === 'start') return {...shift, start: Math.max(OPEN, Math.min(shift.end - Math.min(STEP, shift.end - shift.start), shift.start + delta))};
        if (mode === 'end') return {...shift, end: Math.max(shift.start + Math.min(STEP, shift.end - shift.start), Math.min(CLOSE, shift.end + delta))};
        const moved = Math.max(OPEN - shift.start, Math.min(CLOSE - shift.end, delta));
        return {...shift, start: shift.start + moved, end: shift.end + moved};
    }
    function issues(employee, day, date, shifts, weeklyHours, reason = '') {
        const result = [];
        const add = (kind, text) => { if (!result.some(i => i.text === text)) result.push({kind, text}); };
        if (shifts.length && !employee.active) add('hard', 'Inactive employee: remove assignments.');
        if (weeklyHours > employee.maximum) add('hard', `Weekly hours exceed the maximum of ${employee.maximum}.`);
        const availability = employee.availability[day];
        shifts.forEach((shift, index) => {
            if (shift.start < OPEN || shift.end > CLOSE || shift.end <= shift.start) add('hard', 'Shifts must stay between 12:01 AM and 12:00 AM (midnight ending this day).');
            if (!availability?.available || shift.start < availability.start || shift.end > availability.end) {
                const override = (shift.override_reason || reason).trim();
                add(override ? 'notice' : 'hard', override ? 'Availability exception recorded. Save Draft to apply it.' : 'Outside availability: adjust this shift or enter an availability override reason.');
            }
            if (shifts.some((other, j) => j !== index && overlap(shift, other))) add('hard', 'Overlapping shifts: adjust or remove one.');
            employee.requests.filter(r => r.startDate <= date && date <= r.endDate && overlap(shift, r)).forEach(r => {
                add(r.status === 'approved' ? 'hard' : 'notice', `${r.status === 'approved' ? 'Approved time off blocks this shift' : 'Pending time-off request'}: ${r.label}`);
            });
        });
        return result;
    }
    const model = {OPEN, CLOSE, STEP, format, parse, ranges, serialize, overlap, hours, adjust, issues};
    if (typeof module !== 'undefined' && module.exports) module.exports = model;
    else root.ScheduleEditorModel = model;
})(globalThis);
