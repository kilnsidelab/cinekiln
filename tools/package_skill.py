"""Build the standalone Skill, or verify it against the installer payload."""
import argparse
import hashlib
import io
from pathlib import Path
import sys
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import install

OUT = ROOT / "downloads"
ARCHIVE = OUT / "cinekiln-skill.zip"
CHECKSUM = OUT / "SHA256SUMS"


def checksum(data):
    return f"{hashlib.sha256(data).hexdigest()}  {ARCHIVE.name}\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    files = install.payload()
    files[install.MARKER] = install.manifest(files)
    expected = {f"cinekiln/{name}": body for name, body in files.items()}
    if args.check:
        data = ARCHIVE.read_bytes()
        if CHECKSUM.read_text(encoding="ascii") != checksum(data):
            sys.exit("Checksum mismatch")
        with ZipFile(io.BytesIO(data)) as archive:
            if sorted(expected) != sorted(archive.namelist()):
                sys.exit("Archive file list differs from installer")
            for name, body in expected.items():
                item = archive.getinfo(name)
                if item.external_attr >> 16 != 0o100644 or archive.read(item) != body:
                    sys.exit(f"Archive entry differs from installer: {name}")
        return

    buf = io.BytesIO()
    with ZipFile(buf, "w") as archive:
        for name, body in sorted(expected.items()):
            item = ZipInfo(name)
            item.create_system = 3
            item.external_attr = 0o100644 << 16
            archive.writestr(item, body, compress_type=ZIP_DEFLATED)
    data = buf.getvalue()
    OUT.mkdir(exist_ok=True)
    ARCHIVE.write_bytes(data)
    CHECKSUM.write_text(checksum(data), encoding="ascii", newline="\n")


if __name__ == "__main__":
    main()
