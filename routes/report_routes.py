from io import BytesIO

from flask import Blueprint, abort, render_template, request, send_file

from database import db
from models.screening import Screening
from routes.auth_routes import login_required
from services.audit_service import log_action
from services.report_data import build_report
from services.report_service import render_pdf
from services.reviews import revision

report_bp = Blueprint("report", __name__)


def _load(screening_id):
    mode = request.args.get("mode", "detail")
    if mode not in {"detail", "summary"} or len(request.args.getlist("mode")) > 1:
        abort(400, "Choose detail or summary.")
    screening = db.get_or_404(Screening, screening_id)
    return screening, build_report(screening, screening.document, mode)


def _preview(screening, report, warning=None):
    log_action("Report Viewed", screening_id=screening.id,
               details=f"Opened {report.mode} preview for case #{screening.id}.")
    return render_template("report.html", report=report, screening_id=screening.id,
                           revision=revision(screening), warning=warning)


@report_bp.get("/report/<int:screening_id>")
@login_required
def view_report(screening_id):
    screening, report = _load(screening_id)
    return _preview(screening, report)


@report_bp.get("/report/<int:screening_id>/download")
@login_required
def download_pdf_report(screening_id):
    screening, report = _load(screening_id)
    if "revision" in request.args and request.args["revision"] != revision(screening):
        return _preview(screening, report, "The case changed. Check this updated preview before exporting."), 409
    if report.needs_browser_fonts:
        return _preview(screening, report)
    content = render_pdf(report)
    log_action("Report Generated", screening_id=screening.id,
               details=f"Generated {report.mode} PDF for case #{screening.id}.")
    kind = "Summary" if report.mode == "summary" else "Report_Screening"
    return send_file(BytesIO(content), mimetype="application/pdf", as_attachment=True,
                     download_name=f"VeriShield_{kind}_{screening.id:06d}.pdf")
