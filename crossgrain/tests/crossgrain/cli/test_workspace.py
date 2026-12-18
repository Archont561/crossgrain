from crossgrain.cli import app
from narthex_cli import NarthexTestRunner


def test_init_validate_and_overwrite_refusal(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    runner = NarthexTestRunner()
    assert runner.invoke(app, ["init"]).exit_code == 0
    result = runner.invoke(app, ["validate"])
    assert result.exit_code == 0 and "Valid:" in result.stdout
    before = (tmp_path / "crossgrain.toml").read_bytes()
    assert runner.invoke(app, ["init"]).exit_code != 0
    assert (tmp_path / "crossgrain.toml").read_bytes() == before
