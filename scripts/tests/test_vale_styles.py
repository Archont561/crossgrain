"""Exercise vendored Vale styles, scope, and severity without network access."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = next(p for p in Path(__file__).resolve().parents if (p / ".vale.ini").is_file())


@pytest.fixture
def vale_tree(tmp_path):
    shutil.copyfile(ROOT / ".vale.ini", tmp_path / ".vale.ini")
    shutil.copytree(
        ROOT / "scripts/_utils",
        tmp_path / "scripts/_utils",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    shutil.copytree(ROOT / ".vale", tmp_path / ".vale")
    (tmp_path / "docs/src/content").mkdir(parents=True)
    return tmp_path


def vale(root, path, *args):
    return subprocess.run(
        ["vale", "--output=JSON", *args, str(path.relative_to(root))],
        check=False,
        cwd=root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def checks(result):
    return {
        alert["Check"]
        for alerts in json.loads(result.stdout).values()
        for alert in alerts
    }


def test_three_vendored_styles_apply_to_documentation(vale_tree):
    doc = vale_tree / "docs/src/content/example.mdx"
    doc.write_text(
        "# Test\n\nFirstly, open the file.\n\nThis works!\n\nThere is an example.\n\nThis is clearly useful.\n",
        newline="\n",
    )
    result = vale(vale_tree, doc)
    assert result.returncode != 0, result.stderr
    assert {
        "Microsoft.Ordinal",
        "Google.Exclamation",
        "write-good.ThereIs",
        "write-good.Weasel",
    } <= checks(result)


def test_styles_are_scoped_to_docs_and_warnings_are_advisory(vale_tree):
    body = "# Test\n\nThis is clearly useful.\n"
    doc = vale_tree / "docs/src/content/example.mdx"
    other = vale_tree / "other.md"
    doc.write_text(body, newline="\n")
    other.write_text(body, newline="\n")
    advice = vale(vale_tree, doc, "--no-exit")
    assert advice.returncode == 0 and "write-good.Weasel" in checks(advice)
    gate = vale(vale_tree, doc, "--minAlertLevel=error")
    assert gate.returncode == 0 and "write-good.Weasel" not in checks(gate)
    assert "write-good.Weasel" not in checks(vale(vale_tree, other, "--no-exit"))


def test_styles_remain_present_with_licenses_and_required_metadata(vale_tree):
    for style in ("Microsoft", "Google", "write-good"):
        root = vale_tree / ".vale/styles" / style
        assert (root / "LICENSE").is_file()
        assert list(root.glob("*.yml"))
    assert "Brian Ford" in (vale_tree / ".vale/styles/write-good/README.md").read_text()


def test_docs_prose_crossgrain_task_reports_warning_and_fails_on_error(vale_tree):
    for name in (
        "crossgrain.toml",
        "docs/crossgrain.toml",
        "crossgrain/crossgrain.toml",
        "scripts/prose.py",
    ):
        dest = vale_tree / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, dest)
    (vale_tree / "docs/README.md").write_text(
        "# Documentation\n\nThis is clearly useful.\n", newline="\n"
    )
    doc = vale_tree / "docs/src/content/example.mdx"
    doc.write_text("# Example\n\nThis works well.\n", newline="\n")
    result = subprocess.run(
        ["crossgrain", "run", "docs:prose"],
        check=False,
        cwd=vale_tree,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "write-good.Weasel" in result.stdout
    doc.write_text("# Example\n\nThis works!\n", newline="\n")
    failed = subprocess.run(
        ["crossgrain", "run", "docs:prose"],
        check=False,
        cwd=vale_tree,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert failed.returncode != 0
    assert "Google.Exclamation" in failed.stdout
