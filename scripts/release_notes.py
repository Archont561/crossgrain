"""Validate a release ref and generate release notes from the checked-out Git history."""

from pathlib import Path

from _utils.release_notes import (
    generate_changelog,
    load_release_settings,
    validate_changelog_output,
    validate_distributions,
    validate_release_ref,
)

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    settings = load_release_settings()
    head = validate_release_ref(ROOT, settings)
    validate_distributions(ROOT, settings)
    output = validate_changelog_output(ROOT, settings)
    generate_changelog(ROOT, output)
    print(f"Generated release notes for {head} (rehearsal={settings.rehearsal})")


if __name__ == "__main__":
    main()
