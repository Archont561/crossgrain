from crossgrain.domain import Project, Task
from crossgrain.models import ProjectMetadata, TaskDefinition


def test_project_exposes_declared_metadata(tmp_path):
    metadata = ProjectMetadata(name="example")
    project = Project("example", tmp_path, [], ["library"], ["src/**/*"], metadata)
    assert project.name == project.metadata.name
    assert project.path == tmp_path and project.tags == ["library"]


def test_task_dependency_lists_are_independent(tmp_path):
    definition = TaskDefinition(command="true")

    def task(name):
        return Task(
            name, name, None, tmp_path, "true", [], None, {}, [], {}, False, definition
        )

    first, second = task("a"), task("b")
    first.deps.append("prerequisite")
    assert second.deps == []
