"""Run Pixi's lock consistency check through the active Pixi executable."""

import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    """Check the workspace lock using Pixi's injected executable path."""
    pixi_exe = os.environ.get("PIXI_EXE")
    if not pixi_exe:
        print("Run this check through Pixi so PIXI_EXE is available.", file=sys.stderr)
        return 1
    result = subprocess.run([pixi_exe, "lock", "--check"], cwd=ROOT, check=False)
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
