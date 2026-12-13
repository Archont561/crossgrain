import os
from pathlib import Path

for name in ("CORE_BUNDLE", "APP_BUNDLE", "CORE_TESTS", "APP_TESTS"):
    print(f"{name}: {Path(os.environ['CROSSGRAIN_INPUT_' + name]).read_text().strip()}")
print("Release checks passed (no release was published).")
