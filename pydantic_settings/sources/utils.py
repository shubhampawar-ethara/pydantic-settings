"""Utility functions for pydantic-settings sources."""
from __future__ import annotations as _annotations
from collections import deque
from collections.abc import Mapping, Sequence
from dataclasses import is_dataclass
from enum import Enum
from typing import Any, TypeVar, cast, get_args, get_origin
from pydantic import BaseModel, Json, RootModel, Secret
from pydantic._internal._utils import is_model_class
from pydantic.dataclasses import is_pydantic_dataclass
from pydantic.fields import FieldInfo
from pydantic.types import Strict
from typing_inspection import typing_objects
from typing_inspection.introspection import is_union_origin
from ..exceptions import SettingsError
from ..utils import _lenient_issubclass
from .types import EnvNoneType

def _get_env_var_key(key: str, case_sensitive: bool=False) -> str:
    pass

def _parse_env_none_str(value: str | None, parse_none_str: str | None=None) -> str | None | EnvNoneType:
    pass

def parse_env_vars(env_vars: Mapping[str, str | None], case_sensitive: bool=False, ignore_empty: bool=False, parse_none_str: str | None=None) -> Mapping[str, str | None]:
    pass

def _substitute_typevars(tp: Any, param_map: dict[Any, Any]) -> Any:
    """Substitute TypeVars in a type annotation with concrete types from param_map."""
    pass

def _resolve_type_alias(annotation: Any) -> Any:
    """Resolve a TypeAliasType to its underlying value, substituting type params if parameterized."""
    pass

def _annotation_is_complex(annotation: Any, metadata: list[Any]) -> bool:
    pass

def _get_field_metadata(field: FieldInfo) -> list[Any]:
    pass

def _annotation_is_complex_inner(annotation: type[Any] | None) -> bool:
    pass

def _union_is_complex(annotation: type[Any] | None, metadata: list[Any]) -> bool:
    """Check if a union type contains any complex types."""
    pass

def _union_has_strict_types(annotation: type[Any] | None) -> bool:
    """Check if a union type contains any strict-annotated types."""
    pass

def _annotation_contains_types(annotation: type[Any] | None, types: tuple[Any, ...], is_include_origin: bool=True, is_strip_annotated: bool=False, is_instance: bool=False, collect: set[Any] | None=None) -> bool:
    """Check if a type annotation contains any of the specified types."""
    pass

def _strip_annotated(annotation: Any) -> Any:
    pass

def _annotation_enum_val_to_name(annotation: type[Any] | None, value: Any) -> str | None:
    pass

def _annotation_enum_name_to_val(annotation: type[Any] | None, name: Any) -> Any:
    pass

def _literal_has_numeric_enum(annotation: type[Any] | None) -> bool:
    """Check if annotation is a Literal type containing numeric Enum members (IntEnum, (int, Enum), (float, Enum))."""
    pass

def _get_model_fields(model_cls: type[Any]) -> dict[str, Any]:
    """Get fields from a pydantic model or dataclass."""
    pass

def _get_alias_names(field_name: str, field_info: Any, alias_path_args: dict[str, int | None] | None=None, case_sensitive: bool=True) -> tuple[tuple[str, ...], bool]:
    """Get alias names for a field, handling alias paths and case sensitivity."""
    pass

def _is_function(obj: Any) -> bool:
    """Check if an object is a function."""
    pass
__all__ = ['_annotation_contains_types', '_annotation_enum_name_to_val', '_annotation_enum_val_to_name', '_annotation_is_complex', '_annotation_is_complex_inner', '_get_alias_names', '_get_env_var_key', '_get_model_fields', '_is_function', '_literal_has_numeric_enum', '_parse_env_none_str', '_resolve_type_alias', '_strip_annotated', '_union_has_strict_types', '_union_is_complex', 'parse_env_vars']