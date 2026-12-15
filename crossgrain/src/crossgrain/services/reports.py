"""Per-artifact summaries, without output formatting or CLI dependencies."""

import json
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from ..domain import WorkspaceView
from ..errors import CrossgrainError
from .planning import PlanningService


@dataclass(frozen=True)
class ReportItem:
    message: str
    error: bool = False


@dataclass(frozen=True)
class ReportResult:
    items: tuple[ReportItem, ...]

    @property
    def has_errors(self) -> bool:
        return any(item.error for item in self.items)


class ReportParser(Protocol):
    role: str
    format: str

    def summarize(self, path: Path) -> str: ...


class _SarifDiagnosticsParser:
    role = "diagnostics"
    format = "sarif"

    def summarize(self, path: Path) -> str:
        d = json.loads(path.read_text())
        val = sum(len(r.get("results", [])) for r in d.get("runs", []))
        return f"{val} results"


class _JunitTestsParser:
    role = "tests"
    format = "junit"

    def summarize(self, path: Path) -> str:
        root = ET.parse(path).getroot()
        suites = [root] if root.tag == "testsuite" else list(root.findall("testsuite"))
        return ", ".join(
            f"{x}={sum(int(s.get(x, 0)) for s in suites)}"
            for x in ["tests", "failures", "errors", "skipped"]
        )


class _CoberturaCoverageParser:
    role = "coverage"
    format = "cobertura"

    def summarize(self, path: Path) -> str:
        root = ET.parse(path).getroot()
        return (
            f"lines covered={root.get('lines-covered', '?')}, "
            f"valid={root.get('lines-valid', '?')}, "
            f"rate={root.get('line-rate', '?')}"
        )


class _LcovCoverageParser:
    role = "coverage"
    format = "lcov"

    def summarize(self, path: Path) -> str:
        text = path.read_text().splitlines()
        lh = sum(int(x[3:]) for x in text if x.startswith("LH:"))
        lf = sum(int(x[3:]) for x in text if x.startswith("LF:"))
        return f"lines covered={lh}, valid={lf}"


_REGISTRY: dict[tuple[str, str], ReportParser] = {}


def register_report_parser(parser: ReportParser) -> ReportParser:
    _REGISTRY[(parser.role, parser.format)] = parser
    return parser


def report_parser_for(role: str, fmt: str) -> ReportParser | None:
    return _REGISTRY.get((role, fmt))


for _parser in (
    _SarifDiagnosticsParser(),
    _JunitTestsParser(),
    _CoberturaCoverageParser(),
    _LcovCoverageParser(),
):
    register_report_parser(_parser)


class ReportService:
    def __init__(self, workspace: WorkspaceView):
        self.workspace = workspace

    def summarize(self, selector: str, role: str) -> ReportResult:
        ws = self.workspace
        keys = PlanningService(ws).plan(selector).order
        items = []
        for k in keys:
            for name, spec in ws.tasks[k].outputs.items():
                if spec.get("role") != role:
                    continue
                p = spec["absolute"]
                fmt = spec.get("format", "")
                if not p.is_file():
                    items.append(ReportItem(f"{k}:{name}: missing {p}", True))
                    continue
                parser = report_parser_for(role, fmt)
                if parser is None:
                    items.append(
                        ReportItem(
                            f"{k}:{name}: unsupported role/format {role}/{fmt}",
                            True,
                        )
                    )
                    continue
                try:
                    summary = parser.summarize(p)
                    items.append(
                        ReportItem(f"{k}:{name} ({p.relative_to(ws.root)}): {summary}")
                    )
                except (OSError, ValueError, ET.ParseError, TypeError) as e:
                    items.append(ReportItem(f"{k}:{name}: invalid artifact: {e}", True))
        if not items:
            raise CrossgrainError(f"no declared artifacts with role {role!r} in plan")
        return ReportResult(tuple(items))
