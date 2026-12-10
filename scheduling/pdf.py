# Copyright © 2026 Dylan Smeak. See LICENSE.txt for permitted use.
"""Published schedule export: no draft data or account credentials are accepted."""

from datetime import timedelta
from io import BytesIO
from xml.sax.saxutils import escape

from django.conf import settings
from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate,
    LongTable,
    Paragraph,
    Spacer,
    TableStyle,
)

from availability.models import Availability
from core.time_utils import format_clock


# Render a landscape weekly calendar grouped by employee category.
# Inputs: schedule: published week; shifts: reusable collection of authorized PublishedShift rows; employees: optional visible profiles.
# Output: Returns PDF bytes; includes headers, page numbers, positions, and midnight labels; callers enforce publication/access scope.
def build_schedule_pdf(schedule, shifts, employees=None):
    stream = BytesIO()
    title = f"{getattr(settings, 'STORE_NAME', '') or 'Domino\u2019s'} - Published team schedule"
    week_label = f"{schedule.week_start:%B %d, %Y} - {schedule.week_start + timedelta(days=6):%B %d, %Y}"
    doc = SimpleDocTemplate(
        stream,
        pagesize=landscape(letter),
        leftMargin=28,
        rightMargin=28,
        topMargin=64,
        bottomMargin=32,
        title=title,
        author="Domino's Scheduler",
    )
    normal = ParagraphStyle(
        "Cell", fontName="Helvetica", fontSize=9, leading=12, spaceAfter=0
    )
    heading = ParagraphStyle(
        "Heading", parent=normal, fontName="Helvetica-Bold", textColor=colors.white
    )

    # Create a styled table-cell paragraph for the PDF story.
    # Inputs: value: ReportLab-compatible markup string; style: ParagraphStyle defaulting to the enclosing normal style.
    # Output: Returns a Paragraph flowable; callers escape untrusted text before passing markup.
    def p(value, style=normal):
        return Paragraph(value, style)

    employees = {e.pk: e for e in (employees or [])} | {
        s.employee_id: s.employee for s in shifts
    }
    groups = [
        ("Managers", {"assistant_man", "gen_man"}),
        ("Insiders", {"insider", "shift_lead"}),
        ("Drivers", {"driver"}),
    ]
    # Include any future/legacy category in Insiders instead of dropping employees.
    known = set.union(*(roles for _, roles in groups))
    groups[1][1].update(e.role for e in employees.values() if e.role not in known)
    story = []
    for label, roles in groups:
        # Sort employee rows within a PDF category by name with a stable identity tie-break.
        # Inputs: Sort-key callback takes e: visible EmployeeProfile with display_name and primary key.
        # Output: Callback returns (case-folded display name, primary key); the enclosing expression returns sorted category members.
        members = sorted(
            (e for e in employees.values() if e.role in roles),
            key=lambda e: (e.display_name.casefold(), e.pk),
        )
        section = [p(escape(label), heading)] + [""] * 7
        header = [p("Employee", heading)] + [
            p(
                f"{day_label[:3]}<br/>{schedule.week_start + timedelta(days=i):%m/%d}",
                heading,
            )
            for i, (_, day_label) in enumerate(Availability.DAY_CHOICES)
        ]
        rows = [section, header]
        for employee in members:
            row = [
                p(
                    escape(employee.display_name)
                    + "<br/>"
                    + escape(employee.get_role_display())
                )
            ]
            for day, _ in Availability.DAY_CHOICES:
                entries = []
                # Print an employee daily published shifts in start-time order.
                # Inputs: Sort-key callback takes s: a published shift selected for the current employee and weekday.
                # Output: Callback returns start_time; the enclosing loop renders the ordered shift entries.
                for shift in sorted(
                    (
                        s
                        for s in shifts
                        if s.employee_id == employee.pk and s.day == day
                    ),
                    key=lambda s: s.start_time,
                ):
                    start = (
                        escape(format_clock(shift.start_time))
                        .replace(" AM", "&nbsp;AM")
                        .replace(" PM", "&nbsp;PM")
                    )
                    end = (
                        "Midnight (end)"
                        if shift.end_time.hour == 0 and shift.end_time.minute == 0
                        else escape(format_clock(shift.end_time))
                        .replace(" AM", "&nbsp;AM")
                        .replace(" PM", "&nbsp;PM")
                    )
                    position = escape(shift.get_position_display())
                    if shift.manager_coverage:
                        position += '<br/><font size="8">Manager coverage</font>'
                    entries.append(start + "<br/>to " + end + "<br/>" + position)
                row.append(p("<br/><br/>".join(entries) or "-"))
            rows.append(row)
        if not members:
            rows.append([p("No published shifts")] + [p("-") for _ in range(7)])
        table = LongTable(
            rows, colWidths=[134] + [86] * 7, repeatRows=2, hAlign="LEFT", splitInRow=1
        )
        table.setStyle(
            TableStyle(
                [
                    ("SPAN", (0, 0), (-1, 0)),
                    ("BACKGROUND", (0, 0), (-1, 1), colors.HexColor("#006491")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("GRID", (0, 1), (-1, -1), 0.4, colors.HexColor("#c6d1da")),
                    (
                        "ROWBACKGROUNDS",
                        (0, 2),
                        (-1, -1),
                        [colors.white, colors.HexColor("#f1f5f8")],
                    ),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 7),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ]
            )
        )
        story.extend([table, Spacer(1, 14)])

    # Draw repeated PDF page headings, date range, and footer.
    # Inputs: canvas: ReportLab canvas; document: current document with page number; captures title and week_label.
    # Output: Returns None; draws on the canvas while preserving its graphics state.
    def page(canvas, document):
        canvas.saveState()
        canvas.setFont("Helvetica-Bold", 14)
        canvas.drawString(28, 581, title)
        canvas.setFont("Helvetica", 10)
        canvas.drawString(28, 565, week_label)
        canvas.setFont("Helvetica", 8)
        canvas.drawString(
            28,
            18,
            "Midnight ends the listed day. Shift Leads are grouped with Insiders. Published shifts only.",
        )
        canvas.drawRightString(764, 18, f"Page {document.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=page, onLaterPages=page)
    return stream.getvalue()
