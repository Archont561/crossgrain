import pytest
from crossgrain.errors import CrossgrainError
from crossgrain.services.reports import ReportService
from crossgrain.services.workspace import Workspace


def test_report_summarizes_junit_and_reports_missing(sample_workspace):
    service = ReportService(Workspace(sample_workspace))
    assert service.summarize("build", "tests").has_errors
    (sample_workspace / "results.xml").write_text(
        '<testsuite tests="3" failures="1" errors="0" skipped="0"/>'
    )
    result = service.summarize("build", "tests")
    assert not result.has_errors
    assert (
        "tests=3" in result.items[0].message and "failures=1" in result.items[0].message
    )
    with pytest.raises(CrossgrainError, match="no declared artifacts"):
        service.summarize("build", "coverage")
