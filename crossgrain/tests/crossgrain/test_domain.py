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


from crossgrain.domain import TaskKey


def test_task_key_formats_root_and_project_tasks():
    assert TaskKey.for_task(project=None, name="release").value == "release"
    assert TaskKey.for_task(project="core", name="build").value == "core:build"
    assert str(TaskKey(project="app", name="test")) == "app:test"


def test_task_key_parse_canonical_forms():
    assert TaskKey.parse("release") == TaskKey(project=None, name="release")
    assert TaskKey.parse("core:build") == TaskKey(project="core", name="build")
    assert TaskKey.parse(":release") == TaskKey(project=None, name="release")


def test_task_key_resolves_dependency_refs():
    assert TaskKey.resolve_dependency("build", project="app") == "app:build"
    assert TaskKey.resolve_dependency("release", project=None) == "release"
    assert TaskKey.resolve_dependency(":release", project="app") == "release"
    assert TaskKey.resolve_dependency("core:build", project="app") == "core:build"


def test_task_key_split_preserves_empty_scope():
    # Empty scope is preserved so selectors can interpret ":name" as any-project.
    assert TaskKey.split(":test") == ("", "test")
    assert TaskKey.split("core:test") == ("core", "test")
    assert TaskKey.split("release") == (None, "release")
