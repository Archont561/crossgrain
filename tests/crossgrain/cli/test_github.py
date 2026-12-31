"""Built-in GitHub template CLI command behavior."""

from narthex_cli import NarthexTestRunner

from crossgrain.cli import app


def test_github_template_command_is_available_without_plugin_setup():
    result = NarthexTestRunner().invoke(app, ["github", "template", "pull-request"])
    assert result.exit_code == 0, result.output
    assert "## Summary" in result.stdout
