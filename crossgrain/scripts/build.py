"""Build exactly one wheel and source distribution into Crossgrain's declared output."""

from pathlib import Path

from crossgrain.task_context import TaskContext, TaskContextError

from _utils.build import (
    build_distributions,
    prepare_output,
    validate_distributions,
    validate_output,
)

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    try:
        context = TaskContext.from_env()
        output = context.output("distributions").path
    except TaskContextError as exc:
        raise SystemExit(str(exc)) from exc
    validate_output(ROOT, output)
    prepare_output(output)
    build_distributions(ROOT, output)
    validate_distributions(ROOT, output)


if __name__ == "__main__":
    main()
