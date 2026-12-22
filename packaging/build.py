"""Build the unsigned per-user Windows installer from the reviewed source ZIP."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path, PurePosixPath
from zipfile import ZipFile


def build(source, output):
    with tempfile.TemporaryDirectory() as tmp, ZipFile(source) as archive:
        header = Path(tmp) / "payload.h"
        files = []
        directories = set()
        with header.open("w") as writer:
            for i, item in enumerate(archive.infolist()):
                path = PurePosixPath(item.filename)
                if (
                    path.parts[0] != "VeriShield"
                    or ".." in path.parts
                    or any(c in item.filename for c in (":", chr(92)))
                ):
                    raise ValueError(item.filename)
                relative = path.relative_to("VeriShield")
                if item.is_dir() or relative.parts[0] in (
                    "packaging",
                    "tests",
                    "qa",
                    "evaluation",
                ):
                    continue
                directories.update(str(p) for p in relative.parents if str(p) != ".")
                data = archive.read(item)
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
