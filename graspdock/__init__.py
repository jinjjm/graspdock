"""Local G1 teleoperation in MuJoCo."""

from pathlib import Path

# Wheels carry their own data, source checkouts use the top-level directories.
PACKAGE = Path(__file__).resolve().parent
ROOT = PACKAGE if (PACKAGE / "assets").is_dir() else PACKAGE.parent
