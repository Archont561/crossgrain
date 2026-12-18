"""Repository-local Crossgrain automation tools."""

import sys
from pathlib import Path

# This package is installed from the repository's tools/ project, while its
# reusable automation helpers intentionally remain in the root scripts/ tree.
# Console entry points do not put their caller's working directory on sys.path,
# so make the checkout root importable when running this editable repo package.
_repository_root = Path(__file__).resolve().parents[3]
if (_repository_root / "scripts" / "_utils").is_dir():
    root_string = str(_repository_root)
    if root_string not in sys.path:
        sys.path.insert(0, root_string)
