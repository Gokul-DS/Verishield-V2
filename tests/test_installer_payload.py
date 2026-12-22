"""Verify portable source ZIP and Windows payload rules without starting a compiler."""
from importlib.util import module_from_spec, spec_from_file_location
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile, ZipInfo

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = spec_from_file_location("installer_builder", ROOT / "packaging/build.py")
builder = module_from_spec(spec)
spec.loader.exec_module(builder)
NAMES = (ROOT / "packaging/runtime-files.txt").read_text().splitlines()


def fixture_zip(root="VeriShield", omit=None, extra=None):
    stream = BytesIO()
    with ZipFile(stream, "w") as archive:
        for name in NAMES:
            if name != omit:
                archive.writestr(root + "/" + name, (ROOT / name).read_bytes())
        for entry in extra or []:
            archive.writestr(entry, b"fixture")
    return ZipFile(BytesIO(stream.getvalue()))


@pytest.mark.parametrize("root", ["VeriShield", "Verishield-V2-rijo-verishield-2.6"])
def test_runtime_manifest(root):
    extra = [f"{root}/{name}" for name in (
        "uploads/scan.png", "demo_data/test.png", ".env", "profile.vault", "live.db",
        "reports/report.pdf", "tests/test_report.py", "qa/notes.txt", "unexpected.py"
    )]
    with fixture_zip(root, extra=extra) as archive:
        files = {str(path): data for path, data in builder.payload(archive)}
    assert set(files) == set(NAMES)
    assert all(files[name] == (ROOT / name).read_bytes() for name in files)
    for folder, suffixes in {
        "services": {".py"}, "models": {".py"}, "routes": {".py"},
        "templates": {".html"}, "static": {".js", ".css"},
    }.items():
        for path in (ROOT / folder).rglob("*"):
            if path.is_file() and path.suffix in suffixes:
                assert path.relative_to(ROOT).as_posix() in files
    assert all(name in files for name in (
        "Start-VeriShield.bat", "requirements.txt", "desktop.py", "database.py",
        "config.py", "app.py", "vault.py", "samples/expired.png", "samples/blank.png",
    ))


def test_missing_and_duplicate_runtime_paths():
    with fixture_zip(omit="templates/_session.html") as archive:
        with pytest.raises(ValueError, match="Missing runtime"):
            list(builder.payload(archive))
    with fixture_zip(extra=["VeriShield/./app.py"]) as archive:
        with pytest.raises(ValueError, match="Duplicate"):
            list(builder.payload(archive))


def test_links_and_multiple_roots_rejected():
    link = ZipInfo("VeriShield/app.py")
    link.external_attr = 0o120777 << 16
    with fixture_zip(omit="app.py", extra=[link]) as archive:
        with pytest.raises(ValueError, match="linked"):
            list(builder.payload(archive))
    with fixture_zip(extra=["other/README.md"]) as archive:
        with pytest.raises(ValueError, match="root folder"):
            list(builder.payload(archive))
