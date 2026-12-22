"""Run the workspace regression selection. This does not evaluate OCR models."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
MODULES = (
    "api", "auth", "assignment_profile", "assignments", "browse", "duplicate",
    "installer_payload", "queue", "queue_matrix", "removal_preview", "report", "report_views",
    "review_navigation", "risk_engine", "session_warning", "validation", "watchlist",
)
LIVE_CASES = (
    "live_pages_and_no_scenario_shortcut", "live_form_protection",
    "private_headers_and_post_logout", "expire_session", "password_change_revokes_both_sessions",
    "throttle_and_recovery", "untracked_files_hidden", "delete_and_retry", "role_change_ends_access",
    "last_reference_cleanup", "team_boundaries", "role_update_revokes_access",
    "retention_rechecks_pending_cases", "invalid_member_creation",
    "member_password_change_keeps_admin_signed_in", "retention_removes_last_reference",
)
PROFILE_CASES = (
    "profile_integrity", "interrupted_save_preserves_previous_file", "invalid_workspace_name",
)


def run():
    tests = [f"tests/test_{name}.py" for name in MODULES]
    tests.extend(f"tests/test_live_screening.py::test_{name}" for name in LIVE_CASES)
    tests.extend(f"tests/test_profiles.py::test_{name}" for name in PROFILE_CASES)
    return subprocess.call(
        [sys.executable, "-m", "pytest", "-q", "--tb=short", *tests], cwd=ROOT,
    )


if __name__ == "__main__":
    sys.exit(run())
