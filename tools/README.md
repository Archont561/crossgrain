# Repository tools

The `tools` module is the repository-local Narthex command app. Crossgrain remains
responsible for task orchestration; use the app only as a command adapter. The
installed `crossgrain` user CLI is a separate application and is not provided by
this package.

The app provides repository lint and validation commands (`lint-changed`,
`lint-repo`, `lint-staged`, `lint-jinja`, `check-links`, `prose`,
`backlog-config-check`, `tox-config-check`, and `json-schema-check`), Pixi lock
checking, Isolock profile restoration, and a `release-ci` group for release
workflow operations. The artifact-aware `release-notes` command receives
Crossgrain's public `TaskContext` through Narthex `Depends`. It reads only declared task artifacts;
release workflow variables continue to come from explicit environment options
or typed settings. Running this command outside a Crossgrain task fails when no
artifact context is available. Commands that do not consume artifacts do not
require task context.

The package exposes the unique `crossgrain-tools` console command for direct
interactive use, for example `crossgrain-tools --help`. `python -m tools COMMAND`
remains supported and is the form used by Crossgrain task declarations so they
use the task environment's active Python. During local development before
installing the Pixi environment, use
`PYTHONPATH=.:tools/src python -m tools COMMAND`.
