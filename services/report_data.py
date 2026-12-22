"""One source for report previews and PDF content. Summary fields are allowlisted."""
from collections import Counter
from dataclasses import dataclass

from flask import current_app

from clock_utc import utc_now
from services.reviews import STATUSES

NOTICE = (
    "Preliminary screening for human review. This report does not authenticate a document, "
    "verify a person's identity or establish fraud."
)


def mask_doc_number(value):
    if not value or value == "UNRECOGNIZED":
        return "Unavailable"
    value = str(value).strip()
    if len(value) < 4:
        return "****"
    if len(value) <= 6:
        return value[0] + "****" + value[-1]
    return value[:2] + "*" * (len(value) - 4) + value[-2:]


def stamp(value):
    return value.strftime("%Y-%m-%d %H:%M:%S UTC") if value else "Not recorded"


@dataclass(frozen=True)
class Section:
    title: str
    columns: tuple
    rows: tuple
    widths: tuple


@dataclass(frozen=True)
class Report:
    case: str
    mode: str
    demo: bool
    generated: str
    status: str
    assessment: str
    description: str
    sections: tuple
    notes: str | None
    notice: str = NOTICE

    @property
    def title(self):
        return "Case summary" if self.mode == "summary" else "Screening report"

    @property
    def source(self):
        return "Synthetic demo" if self.demo else "Local screening"

    @property
    def needs_browser_fonts(self):
        # Built-in PDF fonts cover Windows Latin text. Don't replace unsupported names
        # or notes with empty boxes. Browser printing can use installed system fonts.
        values = [self.notes or "", self.description, self.assessment, self.status]
        values.extend(str(value) for section in self.sections for row in section.rows for value in row)
        try:
            "".join(values).encode("cp1252")
        except UnicodeEncodeError:
            return True
        return False


def fields(title, *rows):
    return Section(title, ("Field", "Recorded value"), tuple(rows), (0.31, 0.69))


def counts(title, checks):
    # Do not emit a saved status label directly in a summary.
    groups = {"PASS": "Pass", "WARN": "Warning", "WARNING": "Warning",
              "FAIL": "Fail", "REVIEW": "Review", "INFO": "Information"}
    totals = Counter(groups.get(row.status, "Other") for row in checks)
    return (title, len(checks), totals["Pass"], totals["Warning"], totals["Fail"],
            totals["Review"], totals["Information"], totals["Other"])


def build_report(screening, document, mode="detail"):
    if mode not in ("detail", "summary"):
        raise ValueError("Unknown report format")
    demo = bool(current_app.config["DEMO_MODE"])
    status = screening.status if screening.status in STATUSES else "Unknown status"
    score = screening.reported_score
    if score is None:
        assessment = "UNRATED - No overall score"
    elif screening.risk_level in ("LOW", "MEDIUM", "HIGH") and isinstance(score, int) and 0 <= score <= 100:
        assessment = f"{screening.risk_level} RISK - {score} / 100"
    else:
        assessment = "Score unavailable"
    common = dict(
        case=f"#{screening.id:06d}", mode=mode, demo=demo, generated=stamp(utc_now()),
        status=status, assessment=assessment,
    )
    validations = screening.validation_results
    findings = screening.forensic_results
    if mode == "summary":
        return Report(
            **common,
            description=("Internal summary with case ID, review status and check totals. "
                         "The case ID can identify a record within the workspace."),
            sections=(
                Section("Recorded checks", ("Group", "Total", "Pass", "Warn", "Fail", "Review", "Info", "Other"),
                        (counts("Validation", validations), counts("Forensics", findings)),
                        (.21, .11, .11, .11, .11, .13, .11, .11)),
            ),
            notes=None,
        )

    face = screening.face_results[0] if screening.face_results else None
    face_text = "No comparison recorded"
    if face:
        face_text = face.message or "No comparison recorded"
        if demo and face.similarity_score is not None:
            face_text = f"Simulated comparison {face.similarity_score}%. {face_text}"
    watchlist = "Unavailable. No external database queried."
    if demo:
        watchlist = {True: "Synthetic match flagged", False: "No synthetic match flagged"}.get(
            screening.is_watchlist_match, "No result recorded")
    duplicate = {True: "Potential duplicate flagged in local history",
                 False: "No duplicate flag recorded"}.get(screening.is_duplicate, "No result recorded")

    def shown(value):
        return str(value) if value and value != "UNRECOGNIZED" else "Unavailable"

    checks = Section(
        "Document validation", ("Check", "Category", "Status", "Details"),
        tuple((row.check_name, row.category or "Unavailable", row.status, row.message)
              for row in validations), (.23, .18, .15, .44),
    )
    forensic = Section(
        "Image checks", ("Indicator", "Status", "Impact", "Details"),
        tuple((row.check_name, row.status,
               str(row.score_impact) if row.score_impact is not None else "N/A",
               row.message) for row in findings), (.25, .16, .12, .47),
    )
    return Report(
        **common, description=screening.recommendation or "No recommendation recorded.",
        sections=(
            fields("Screening record",
                   ("Screened", stamp(screening.created_at)),
                   ("Full name", shown(screening.full_name)),
                   ("Document type", shown(screening.document_type)),
                   ("Masked number", mask_doc_number(screening.document_number)),
                   ("Nationality", shown(screening.nationality)),
                   ("Date of birth", shown(screening.dob)),
                   ("Expiry date", shown(screening.expiry_date)),
                   ("File SHA-256", shown(document.file_hash if document else None))),
            checks, forensic,
            fields("Additional evidence", ("Face comparison", face_text),
                   ("Watchlist", watchlist), ("Duplicate check", duplicate)),
            fields("Human review", ("Decision", status),
                   ("Reviewed by", screening.reviewed_by or "Not recorded"),
                   ("Reviewed at", stamp(screening.reviewed_at))),
        ),
        notes=screening.reviewer_notes or "No notes recorded.",
    )
