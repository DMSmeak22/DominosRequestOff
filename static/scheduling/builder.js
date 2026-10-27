// Initialize progressive staffing-day filters and expandable anchor targets.
// Inputs: No arguments; requires document, location, and window; reads .staffing-days groups already in the DOM.
// Output: Returns undefined; registers click/hash handlers and reveals the initial selected staffing rows and anchor.
(function () {
    'use strict';
    // Set up one independent staffing weekday picker.
    // Inputs: group: .staffing-days element with picker buttons, data-block-day rows, status, and empty-state nodes.
    // Output: Returns undefined; captures group controls, wires button actions, applies the initial day, and reveals the picker.
    document.querySelectorAll('.staffing-days').forEach(group => {
        const picker = group.querySelector('.staffing-day-picker');
        const buttons = [...picker.querySelectorAll('button')];
        const rows = [...group.querySelectorAll('[data-block-day]')];
        const status = group.querySelector('.staffing-day-status');
        // Show one weekday of staffing blocks and update the picker summary.
        // Inputs: day: weekday key; captures group, buttons, rows, and status; requires at least one day button.
        // Output: Returns undefined; updates pressed states, row visibility, empty-state visibility, and matching-block count.
        function activate(day) {
            // Find the requested weekday button or use the first button as fallback.
            // Inputs: Find callback takes button; captures day and reads button.dataset.staffingDay.
            // Output: Returns the matching button or buttons[0] through the enclosing expression.
            const selected =
                buttons.find(button => button.dataset.staffingDay === day) || buttons[0];
            // Mark the selected day button for assistive technology.
            // Inputs: button: picker element; captures selected.
            // Output: Returns undefined; sets aria-pressed to true only for the selected button.
            buttons.forEach(button =>
                button.setAttribute('aria-pressed', String(button === selected))
            );
            // Show staffing rows belonging to the selected weekday.
            // Inputs: row: staffing block element; captures selected.dataset.staffingDay.
            // Output: Returns undefined; changes row.hidden according to its data-block-day value.
            rows.forEach(row => {
                row.hidden = row.dataset.blockDay !== selected.dataset.staffingDay;
            });
            // Count the staffing rows visible after weekday filtering.
            // Inputs: Filter callback takes row and checks row.hidden; captures rows.
            // Output: Returns the visible row count through the enclosing expression.
            const count = rows.filter(row => !row.hidden).length;
            group.querySelector('.staffing-day-empty').hidden = count > 0 || rows.length === 0;
            status.textContent = `${selected.textContent} · ${count} staffing block${count === 1 ? '' : 's'}`;
        }
        // Connect each weekday button to this group filter.
        // Inputs: button: picker element; its click callback takes no arguments and captures button plus activate.
        // Output: Returns undefined; registers a listener that activates button.dataset.staffingDay.
        buttons.forEach(button =>
            button.addEventListener('click', () => activate(button.dataset.staffingDay))
        );
        activate(group.dataset.initialDay);
        picker.hidden = false;
        status.hidden = false;
    });
    // Expand a details section targeted by the current URL fragment.
    // Inputs: No arguments; reads location.hash and finds the matching document element.
    // Output: Returns undefined; sets target.open=true when the target is a details element.
    function revealAnchor() {
        const target = document.getElementById(location.hash.slice(1));
        if (target?.matches('details')) target.open = true;
    }
    window.addEventListener('hashchange', revealAnchor);
    revealAnchor();
})();
