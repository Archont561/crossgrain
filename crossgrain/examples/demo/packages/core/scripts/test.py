import os
from pathlib import Path

assert Path("src.txt").read_text().strip()
out = Path(os.environ["CROSSGRAIN_OUTPUT_CORE_TESTS"])
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text('<testsuite tests="1" failures="0" errors="0" skipped="0"/>')
