"""Validate a release ref and generate release notes from the checked-out Git history."""

from pathlib import Path

from crossgrain_tools._utils.release_notes import (
    generate_changelog,
    load_release_settings,
    load_task_context,
    validate_changelog_output,
    validate_distributions,
    validate_release_ref,
)

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    settings = load_release_settings()
    context = load_task_context()
    head = validate_release_ref(ROOT, settings)
    validate_distributions(ROOT, context)
    output = validate_changelog_output(ROOT, context)
    generate_changelog(ROOT, output)
    print(f"Generated release notes for {head} (rehearsal={settings.rehearsal})")


if __name__ == "__main__":
    main()
