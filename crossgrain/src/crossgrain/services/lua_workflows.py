"""Trusted in-process Lua support for statically compiled workflow data steps.

This narrows the convenience API, not the operating-system trust boundary. Lua
runs in the Crossgrain process with the caller's permissions and is not a sandbox.
"""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Callable, Mapping
from typing import Any

import lupa
from lupa import LuaRuntime

from ..errors import CrossgrainError

LUA_RUNTIME_VERSION = (
    f"Lupa {lupa.__version__} / Lua {'.'.join(map(str, lupa.LUA_VERSION))}"
)

MAX_SOURCE_BYTES = 256 * 1024
MAX_DATA_BYTES = 1024 * 1024
MAX_NESTING = 32
MAX_LOG_MESSAGES = 64
MAX_LOG_BYTES = 32 * 1024
MAX_LOG_MESSAGE_BYTES = 4096
LUA_MEMORY_BYTES = 32 * 1024 * 1024
LUA_INSTRUCTION_INTERVAL = 100_000
MAX_LUA_INSTRUCTIONS = 10_000_000


def _attribute_filter(_obj: object, attr: str, _setting: bool) -> str:
    raise AttributeError(f"Python attribute access is disabled in Lua ({attr})")


def _plain_value(value: Any, *, depth: int = 0) -> Any:
    if depth > MAX_NESTING:
        raise CrossgrainError("Lua workflow data exceeds the maximum nesting depth")
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, (tuple, list)):
        return [_plain_value(item, depth=depth + 1) for item in value]
    if isinstance(value, Mapping):
        if not all(isinstance(key, str) for key in value):
            raise CrossgrainError("Lua workflow data mapping keys must be strings")
        return {key: _plain_value(item, depth=depth + 1) for key, item in value.items()}
    raise CrossgrainError("Lua workflow data contains an unsupported value")


def _check_data_size(value: Any, *, label: str) -> Any:
    try:
        encoded = json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode(
            "utf-8"
        )
    except (TypeError, ValueError, RecursionError) as exc:
        raise CrossgrainError(f"{label} is not valid closed workflow data") from exc
    if len(encoded) > MAX_DATA_BYTES:
        raise CrossgrainError(f"{label} exceeds the 1 MiB workflow data limit")
    return value


def validate_lua_source(source: str, *, label: str) -> None:
    """Parse a Lua chunk without executing it."""
    encoded = source.encode("utf-8")
    if len(encoded) > MAX_SOURCE_BYTES:
        raise CrossgrainError(f"{label}: Lua source exceeds the 256 KiB limit")
    runtime = LuaRuntime(
        unpack_returned_tuples=True,
        register_eval=False,
        register_builtins=False,
    )
    try:
        load = runtime.eval(
            "function(source, name) "
            "local chunk, err = load(source, name, 't', {}); "
            "if not chunk then return nil, err end; return true end"
        )
        result = load(source, "@" + label)
        if isinstance(result, tuple) and not result[0]:
            error = result[1]
            line = _error_line(str(error))
            suffix = f":{line}" if line is not None else ""
            raise CrossgrainError(f"{label}{suffix}: invalid Lua syntax")
    except CrossgrainError:
        raise
    except Exception as exc:  # noqa: BLE001 - native Lua parser boundary
        line = _error_line(str(exc))
        suffix = f":{line}" if line is not None else ""
        raise CrossgrainError(f"{label}{suffix}: could not parse Lua source") from None


def _error_line(message: str) -> int | None:
    match = re.search(r":(\d+):", message)
    return int(match.group(1)) if match else None


def _to_lua(runtime: LuaRuntime, value: Any) -> Any:
    if isinstance(value, Mapping):
        table = runtime.table()
        for key, item in value.items():
            table[key] = _to_lua(runtime, item)
        return table
    if isinstance(value, (list, tuple)):
        table = runtime.table()
        for index, item in enumerate(value, 1):
            table[index] = _to_lua(runtime, item)
        return table
    return value


def _from_lua(value: Any, *, depth: int = 0, seen: set[int] | None = None) -> Any:
    if depth > MAX_NESTING:
        raise CrossgrainError("Lua output exceeds the maximum nesting depth")
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if not hasattr(value, "items"):
        raise CrossgrainError("Lua output contains an unsupported value")
    seen = seen if seen is not None else set()
    identity = id(value)
    if identity in seen:
        raise CrossgrainError("Lua output contains a cyclic table")
    seen.add(identity)
    items = list(value.items())
    keys = [key for key, _item in items]
    if all(
        isinstance(key, int) and not isinstance(key, bool) and key > 0 for key in keys
    ):
        if sorted(keys) != list(range(1, len(keys) + 1)):
            raise CrossgrainError("Lua output arrays must use contiguous integer keys")
        result = [
            _from_lua(value[index], depth=depth + 1, seen=seen)
            for index in range(1, len(keys) + 1)
        ]
    elif all(isinstance(key, str) for key in keys):
        result = {
            key: _from_lua(item, depth=depth + 1, seen=seen) for key, item in items
        }
    else:
        raise CrossgrainError("Lua output tables must use string or array keys")
    seen.remove(identity)
    return result


def _readonly_proxy(runtime: LuaRuntime, backing: Any) -> Any:
    wrap = runtime.eval(
        "function(value) return setmetatable({}, {"
        "__index=value, __newindex=function() error('inputs are read-only', 2) end,"
        "__pairs=function() return pairs(value) end, __len=function() return #value end,"
        "__metatable=false}) end"
    )
    return wrap(backing)


def _readonly_lua_value(runtime: LuaRuntime, value: Any) -> Any:
    if hasattr(value, "items"):
        backing = runtime.table()
        for key, item in value.items():
            backing[key] = _readonly_lua_value(runtime, item)
        return _readonly_proxy(runtime, backing)
    return value


def run_lua_step(
    source: str,
    *,
    inputs: Mapping[str, Any],
    workflow: str,
    job: str,
    step: str,
    source_path: str,
    cancelled: Callable[[], bool] | None = None,
) -> dict[str, Any]:
    """Execute one fresh Lua runtime and return only closed output data."""
    label = f"{workflow}/{job}/{step} ({source_path})"
    plain_inputs = _check_data_size(_plain_value(inputs), label=f"{label} inputs")
    runtime = LuaRuntime(
        unpack_returned_tuples=True,
        register_eval=False,
        register_builtins=False,
        attribute_filter=_attribute_filter,
        max_memory=LUA_MEMORY_BYTES,
    )
    try:
        env = runtime.table()
        for name in (
            "assert",
            "error",
            "ipairs",
            "next",
            "pairs",
            "select",
            "tonumber",
            "tostring",
            "type",
        ):
            env[name] = runtime.eval(name)
        for library in ("math", "string", "utf8"):
            env[library] = runtime.eval(library)
        table_library = runtime.table()
        for function in ("concat", "pack", "unpack"):
            table_library[function] = runtime.eval(f"table.{function}")
        env["table"] = _readonly_proxy(runtime, table_library)

        inputs_table = _to_lua(runtime, plain_inputs)
        env["inputs"] = _readonly_lua_value(runtime, inputs_table)
        output_table = runtime.table()
        env["outputs"] = output_table

        log = runtime.table()
        emitted = 0
        emitted_bytes = 0
        logger = logging.getLogger("crossgrain.workflow")

        def emit(level: str, message: Any) -> None:
            nonlocal emitted, emitted_bytes
            if not isinstance(message, str):
                raise TypeError("Lua log messages must be strings")
            encoded = message.encode("utf-8")
            if len(encoded) > MAX_LOG_MESSAGE_BYTES:
                message = encoded[:MAX_LOG_MESSAGE_BYTES].decode("utf-8", "ignore")
                encoded = message.encode("utf-8")
            emitted += 1
            emitted_bytes += len(encoded)
            if emitted > MAX_LOG_MESSAGES or emitted_bytes > MAX_LOG_BYTES:
                raise ValueError("Lua workflow log limit exceeded")
            getattr(logger, level)(
                "workflow=%s job=%s step=%s %s", workflow, job, step, message
            )

        def log_function(level: str):
            def write(message: Any) -> None:
                emit(level, message)

            return write

        for level in ("debug", "info", "warning", "error"):
            log[level] = log_function(level)
        log["warn"] = log["warning"]
        env["log"] = _readonly_proxy(runtime, log)

        load = runtime.eval(
            "function(source, name, environment) "
            "local chunk, err = load(source, name, 't', environment); "
            "if not chunk then return nil, err end; return chunk end"
        )
        result = load(source, "@" + source_path, env)
        if isinstance(result, tuple):
            chunk, error = result
        else:
            chunk, error = result, None
        if chunk is None:
            line = _error_line(str(error))
            suffix = f":{line}" if line is not None else ""
            raise CrossgrainError(f"{label}{suffix}: invalid Lua syntax")
        instruction_count = 0

        def hook_status() -> str | None:
            nonlocal instruction_count
            if cancelled is not None and cancelled():
                return "workflow Lua cancellation requested"
            instruction_count += LUA_INSTRUCTION_INTERVAL
            if instruction_count > MAX_LUA_INSTRUCTIONS:
                return "workflow Lua instruction budget exceeded"
            return None

        install_hook = runtime.eval(
            "function(status, interval) debug.sethook(function() "
            "local reason = status(); if reason ~= nil then error(reason, 0) end "
            "end, '', interval) end"
        )
        install_hook(hook_status, LUA_INSTRUCTION_INTERVAL)
        chunk()
        outputs = _from_lua(output_table)
        if not isinstance(outputs, dict):
            raise CrossgrainError(f"{label}: Lua outputs must be a table")
        return _check_data_size(outputs, label=f"{label} outputs")
    except CrossgrainError:
        raise
    except Exception as exc:  # noqa: BLE001 - embedded Lua execution boundary
        line = _error_line(str(exc))
        suffix = f":{line}" if line is not None else ""
        detail = str(exc).lower()
        if "cancellation requested" in detail:
            kind = "cancelled"
        elif "instruction budget exceeded" in detail:
            kind = "instruction budget exceeded"
        elif "memory" in type(exc).__name__.lower():
            kind = "memory limit exceeded"
        else:
            kind = "runtime error"
        raise CrossgrainError(f"{label}{suffix}: Lua {kind}") from None
