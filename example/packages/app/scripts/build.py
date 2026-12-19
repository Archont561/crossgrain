import os
from pathlib import Path

core = Path(os.environ["CROSSGRAIN_INPUT_CORE_BUNDLE"]).read_text().strip()
out = Path(os.environ["CROSSGRAIN_OUTPUT_APP_BUNDLE"])
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(f"{Path('src.txt').read_text().strip()} using {core}\n")
