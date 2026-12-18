"""Test convenience around Narthex's public in-process command runner."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

from narthex.testing import run


@dataclass(frozen=True)
class CLIResult:
    code: int
    out: str
    err: str

    @property
    def exit_code(self) -> int:
        return self.code

    @property
    def stdout(self) -> str:
        return self.out

    @property
    def output(self) -> str:
        return self.out + self.err


class NarthexTestRunner:
    """Run the application using Narthex's own test harness."""

    def invoke(
        self,
        app: Any,
        args: Sequence[str],
        *,
        env: dict[str, str] | None = None,
        input: str = "",
        **kwargs: Any,
    ) -> CLIResult:
        result = run(
            app,
            *args,
            cwd=Path.cwd(),
            env=os.environ.copy() if env is None else env,
            stdin=input,
            width=160,
            **kwargs,
        )
        return CLIResult(result.code, result.out, result.err)
