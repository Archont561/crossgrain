"""Per-artifact summaries, without output formatting or CLI dependencies."""

from dataclasses import dataclass
import json
import xml.etree.ElementTree as ET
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
                try:
                    if role == "diagnostics" and fmt == "sarif":
                        d = json.loads(p.read_text())
                        val = sum(len(r.get("results", [])) for r in d.get("runs", []))
                        summary = f"{val} results"
                    elif role == "tests" and fmt == "junit":
                        root = ET.parse(p).getroot()
                        suites = (
                            [root]
                            if root.tag == "testsuite"
                            else list(root.findall("testsuite"))
                        )
                        summary = ", ".join(
                            f"{x}={sum(int(s.get(x, 0)) for s in suites)}"
                            for x in ["tests", "failures", "errors", "skipped"]
                        )
                    elif role == "coverage" and fmt == "cobertura":
                        root = ET.parse(p).getroot()
                        summary = f"lines covered={root.get('lines-covered', '?')}, valid={root.get('lines-valid', '?')}, rate={root.get('line-rate', '?')}"
                    elif role == "coverage" and fmt == "lcov":
                        text = p.read_text().splitlines()
                        lh = sum(int(x[3:]) for x in text if x.startswith("LH:"))
                        lf = sum(int(x[3:]) for x in text if x.startswith("LF:"))
                        summary = f"lines covered={lh}, valid={lf}"
                    else:
                        items.append(
                            ReportItem(
                                f"{k}:{name}: unsupported role/format {role}/{fmt}",
                                True,
                            )
                        )
                        continue
                    items.append(
                        ReportItem(f"{k}:{name} ({p.relative_to(ws.root)}): {summary}")
                    )
                except (OSError, ValueError, ET.ParseError, TypeError) as e:
                    items.append(ReportItem(f"{k}:{name}: invalid artifact: {e}", True))
        if not items:
            raise CrossgrainError(f"no declared artifacts with role {role!r} in plan")
        return ReportResult(tuple(items))
