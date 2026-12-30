"""Strict YAML loading for Crossgrain's configuration-like documents."""

from __future__ import annotations

import re
from typing import Any, ClassVar

import yaml
from yaml.constructor import ConstructorError
from yaml.nodes import MappingNode


class StrictSafeLoader(yaml.SafeLoader):
    """Safe loader with YAML 1.2 booleans and duplicate-key rejection."""

    yaml_implicit_resolvers: ClassVar[dict[Any, Any]] = {
        first: [
            (tag, regexp)
            for tag, regexp in resolvers
            if tag != "tag:yaml.org,2002:bool"
        ]
        for first, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
    }

    def construct_mapping(
        self, node: MappingNode, deep: bool = False
    ) -> dict[Any, Any]:
        """Construct a mapping and reject duplicate or unhashable keys."""
        if not isinstance(node, MappingNode):
            raise ConstructorError(
                None,
                None,
                f"expected a mapping node, but found {node.id}",
                node.start_mark,
            )

        self.flatten_mapping(node)
        return self._construct_mapping_entries(node, deep)

    def _construct_mapping_entries(
        self, node: MappingNode, deep: bool
    ) -> dict[Any, Any]:
        mapping: dict[Any, Any] = {}
        for key_node, value_node in node.value:
            key = self.construct_object(key_node, deep=deep)
            self._validate_mapping_key(node, key_node, key, mapping)
            mapping[key] = self.construct_object(value_node, deep=deep)
        return mapping

    @staticmethod
    def _validate_mapping_key(
        node: MappingNode,
        key_node: Any,
        key: Any,
        mapping: dict[Any, Any],
    ) -> None:
        try:
            hash(key)
        except TypeError as exc:
            raise ConstructorError(
                "while constructing a mapping",
                node.start_mark,
                "found an unhashable key",
                key_node.start_mark,
            ) from exc
        if key in mapping:
            raise ConstructorError(
                "while constructing a mapping",
                node.start_mark,
                f"found duplicate key {key!r}",
                key_node.start_mark,
            )


StrictSafeLoader.add_implicit_resolver(
    "tag:yaml.org,2002:bool",
    re.compile(r"^(?:true|True|TRUE|false|False|FALSE)$"),
    list("tTfF"),
)


def safe_load(stream: str | bytes) -> Any:
    """Load safely, rejecting duplicate keys and using YAML 1.2 booleans."""
    return yaml.load(stream, Loader=StrictSafeLoader)
