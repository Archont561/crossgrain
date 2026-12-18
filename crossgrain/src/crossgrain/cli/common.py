"""Narthex dependencies shared by Crossgrain CLI commands."""

from __future__ import annotations

from functools import wraps
from pathlib import Path

from narthex import Depends, NarthexError

from ..errors import CrossgrainError
from ..services.artifacts import ArtifactService
from ..services.changes import git_changes
from ..services.checks import CheckService
from ..services.context import AppContext as ServiceContext
from ..services.documentation import DocumentationService
from ..services.execution import RunOptions
from ..services.execution import run as execute_tasks
from ..services.github_templates import GitHubTemplatesService
from ..services.impact import ImpactService
from ..services.project_mutation import ProjectMutationService
from ..services.projects import ProjectService
from ..services.release import ReleaseService
from ..services.reports import ReportService
from ..services.scaffold import init_workspace, scaffold_script
from ..services.script_utils import ScriptUtilsService
from ..services.watch import WatchService
from ..services.workspace import Workspace, WorkspaceService
from ._app import CrossgrainContext


def get_workspace(ctx: CrossgrainContext) -> Workspace:
    """Load the current workspace for one Narthex invocation."""
    return WorkspaceService().load(Path(ctx.cwd))


def get_workspace_service() -> WorkspaceService:
    """Provide the framework-independent workspace loader."""
    return WorkspaceService()


def get_workspace_initializer():
    """Provide the workspace creation operation as an injectable service port."""
    return init_workspace


def get_scaffold_script():
    """Provide the script scaffold operation as an injectable service port."""
    return scaffold_script


def get_git_changes():
    """Provide the Git changed-path reader as an injectable service port."""
    return git_changes


def get_task_executor():
    """Provide Crossgrain's framework-independent task execution service."""
    return execute_tasks


def get_sleep():
    """Provide the watch polling clock as an injectable process adapter."""
    import time

    return time.sleep


def get_watch_service(
    ctx: CrossgrainContext,
    workspace_service: WorkspaceService = Depends(get_workspace_service),
    execute_tasks_service=Depends(get_task_executor),
    sleep=Depends(get_sleep),
) -> WatchService:
    """Compose the watcher from injected Crossgrain services and Narthex output."""
    from ._app import Text

    def execute_watch_tasks(workspace, selected, jobs, fresh, emit, *, cache_enabled):
        options = RunOptions(jobs=jobs, fresh=fresh, cache_enabled=cache_enabled)
        return execute_tasks_service(workspace, selected, options, emit=emit)

    return WatchService(
        load=lambda: workspace_service.load(Path(ctx.cwd)),
        execute=execute_watch_tasks,
        sleep=sleep,
        emit=lambda message: ctx.output(Text(message)),
        warn=lambda message: ctx.console.print(message),
        planning=lambda ws: ServiceContext.for_workspace(ws).planning,
    )


def get_service_context(
    workspace: Workspace = Depends(get_workspace),
) -> ServiceContext:
    """Build Crossgrain's framework-independent service composition."""
    return ServiceContext.for_workspace(workspace)


def get_artifact_service(
    workspace: Workspace = Depends(get_workspace),
) -> ArtifactService:
    return ArtifactService(workspace)


def get_impact_service(
    services: ServiceContext = Depends(get_service_context),
) -> ImpactService:
    return ImpactService(services.workspace, graph=services.graph)


def get_check_service(workspace: Workspace = Depends(get_workspace)) -> CheckService:
    return CheckService(workspace)


def get_project_service(
    workspace: Workspace = Depends(get_workspace),
) -> ProjectService:
    return ProjectService(workspace)


def get_project_mutation_service(
    workspace: Workspace = Depends(get_workspace),
) -> ProjectMutationService:
    return ProjectMutationService(workspace)


def get_release_service(
    workspace: Workspace = Depends(get_workspace),
) -> ReleaseService:
    return ReleaseService(workspace)


def get_report_service(workspace: Workspace = Depends(get_workspace)) -> ReportService:
    return ReportService(workspace)


def get_documentation_service(
    workspace: Workspace = Depends(get_workspace),
) -> DocumentationService:
    return DocumentationService(workspace)


def get_builtin_documentation_renderer():
    """Provide workspace-independent built-in template rendering."""
    return DocumentationService.builtin


def get_github_templates_service(
    workspace: Workspace = Depends(get_workspace),
) -> GitHubTemplatesService:
    return GitHubTemplatesService(workspace)


def get_script_utils_service(
    workspace: Workspace = Depends(get_workspace),
) -> ScriptUtilsService:
    return ScriptUtilsService(workspace)


def checked(function):
    """Translate domain errors into concise Narthex-rendered CLI failures."""

    @wraps(function)
    def invoke(*args, **kwargs):
        try:
            return function(*args, **kwargs)
        except CrossgrainError as exc:
            raise NarthexError(str(exc)) from exc

    return invoke


def not_implemented(command: str) -> None:
    """Fail scaffolded operations without reporting success."""
    raise NarthexError(
        f"{command} is scaffolded but not implemented; no changes were made"
    )
