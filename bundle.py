"""Build the dependency-free pairing engine as one reproducible Python zipapp."""

import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

MODULES = ("bpdraw.py", "compact.py", "sampler.py", "engine.py")


def build(path):
    entries = {
        name: Path(__file__).with_name(name).read_text(encoding="utf8") for name in MODULES
    }
    entries["__main__.py"] = "from engine import main\nraise SystemExit(main())\n"
    with ZipFile(path, "x") as out:
        for name, text in entries.items():
            file = ZipInfo(name, (2026, 12, 26, 0, 0, 0))
            file.create_system = 3
            file.external_attr = 0o100644 << 16
            out.writestr(
                file, text.encode("utf8"), compress_type=ZIP_DEFLATED, compresslevel=9
            )


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) == 2 else Path("bpdraw.pyz"))
