"""Typer CLI entry point and command registration."""

from ._app import app

# Import command modules once so their decorators register commands and groups.
from . import workspace as _workspace
from . import tasks as _tasks
from . import report as _report
from . import project as _project
from . import graph as _graph
from . import artifact as _artifact
from . import check as _check
from . import release as _release
from . import impact as _impact
from . import generate as _generate

__all__ = ["app"]
