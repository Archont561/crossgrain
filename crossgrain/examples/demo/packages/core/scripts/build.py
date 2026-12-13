import os
from pathlib import Path

out = Path(os.environ["CROSSGRAIN_OUTPUT_CORE_BUNDLE"])
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(Path("src.txt").read_text())
