"""Check maintained documentation links, including external network URLs."""

from pathlib import Path

from crossgrain_tools._utils import link_command, markdown_files, run_checks

ROOT = Path(__file__).resolve().parents[2]


def main() -> int:
    markdown = markdown_files(ROOT)
    if not markdown:
        return 0
    return run_checks(
        [link_command(markdown, root=ROOT, offline=False)], cwd=ROOT, verbose=True
    )


if __name__ == "__main__":
    raise SystemExit(main())
