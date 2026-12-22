"""Build the unsigned per-user Windows installer from the reviewed source ZIP."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path, PurePosixPath
from zipfile import ZipFile
from stat import S_ISLNK


def payload(archive):
    """Read the reviewed runtime list from this checkout, never from the input ZIP."""
    manifest = Path(__file__).with_name("runtime-files.txt")
    names = manifest.read_text(encoding="utf-8").splitlines()
    required = set(names)
    if not required or len(names) != len(required):
        raise ValueError("Empty or duplicate runtime manifest")
    found = {}
    root = None
    for item in archive.infolist():
        path = PurePosixPath(item.filename)
        if (not path.parts or path.is_absolute() or ".." in path.parts
                or any(c in item.filename for c in (":", chr(92)))):
            raise ValueError("Invalid archive path")
        if root is None:
            root = path.parts[0]
            if root != "VeriShield" and not root.lower().startswith("verishield-v2-"):
                raise ValueError("Expected a VeriShield project ZIP")
        if path.parts[0] != root:
            raise ValueError("The project ZIP must have one root folder")
        if item.is_dir():
            continue
        relative = path.relative_to(root).as_posix()
        if relative not in required:
            continue
        if relative in found or S_ISLNK(item.external_attr >> 16):
            raise ValueError(f"Duplicate or linked runtime file: {relative}")
        if item.file_size > 2 * 1024 * 1024:
            raise ValueError(f"Unexpectedly large runtime file: {relative}")
        found[relative] = item
    missing = required.difference(found)
    if missing:
        raise ValueError("Missing runtime files: " + ", ".join(sorted(missing)))
    for name in names:
        yield PurePosixPath(name), archive.read(found[name])


def build(source, output):
    with tempfile.TemporaryDirectory() as tmp, ZipFile(source) as archive:
        header = Path(tmp) / "payload.h"
        files = []
        directories = set()
        with header.open("w") as writer:
            for i, (relative, data) in enumerate(payload(archive)):
                directories.update(str(p) for p in relative.parents if str(p) != ".")
                writer.write(
                    f"static const unsigned char file{i}[]={{"
                    + ",".join(map(str, data or bytes(1)))
                    + "};\n"
                )
                files.append((str(relative), f"file{i}", len(data)))
            writer.write("static const Entry entries[]={\n")
            for name, symbol, size in [
                (d, "NULL", 0) for d in sorted(directories)
            ] + files:
                writer.write(
                    "{L"
                    + json.dumps(name.replace("/", chr(92)))
                    + f",{symbol},{size}"
                    + "},\n"
                )
            writer.write("};\n")
        subprocess.run(
            [
                sys.executable,
                "-m",
                "ziglang",
                "cc",
                "-target",
                "x86_64-windows-gnu",
                "-Os",
                "-I",
                tmp,
                str(Path(__file__).with_name("setup.c")),
                "-lshell32",
                "-luser32",
                "-o",
                str(output),
            ],
            check=True,
        )


if __name__ == "__main__":
    build(*sys.argv[1:])
