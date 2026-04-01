"""Command-line interface settings source."""
from __future__ import annotations as _annotations
import copy
import json
import re
import shlex
import sys
import typing
from argparse import SUPPRESS, ArgumentParser, BooleanOptionalAction, Namespace, RawDescriptionHelpFormatter, _SubParsersAction
from collections import defaultdict
from collections.abc import Callable, Mapping, Sequence
from enum import Enum
from functools import cached_property
from itertools import chain
from textwrap import dedent
from types import SimpleNamespace
from typing import TYPE_CHECKING, Annotated, Any, Generic, Literal, NoReturn, TypeVar, cast, get_args, get_origin, overload
from pydantic import AliasChoices, AliasPath, BaseModel, Field, PrivateAttr, TypeAdapter, ValidationError
from pydantic._internal._repr import Representation
from pydantic._internal._utils import is_model_class
from pydantic.dataclasses import is_pydantic_dataclass
from pydantic.fields import FieldInfo
from pydantic_core import PydanticUndefined
from typing_inspection import typing_objects
from typing_inspection.introspection import is_union_origin
from ...exceptions import SettingsError
from ...utils import _lenient_issubclass, _typing_base, _WithArgsTypes
from ..types import ForceDecode, NoDecode, PydanticModel, _CliDualFlag, _CliExplicitFlag, _CliImplicitFlag, _CliPositionalArg, _CliSubCommand, _CliToggleFlag, _CliUnknownArgs
from ..utils import _annotation_contains_types, _annotation_enum_val_to_name, _get_alias_names, _get_model_fields, _is_function, _strip_annotated, parse_env_vars
from .env import EnvSettingsSource
if TYPE_CHECKING:
    from pydantic_settings.main import BaseSettings

class _CliInternalArgParser(ArgumentParser):

    def __init__(self, cli_exit_on_error: bool=True, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._cli_exit_on_error = cli_exit_on_error

    def error(self, message: str) -> NoReturn:
        pass

class CliMutuallyExclusiveGroup(BaseModel):
    pass

def _collect_sub_models(type_: Any, sub_models: list[type[BaseModel]]) -> None:
    """Recursively collect BaseModel subclasses from possibly nested union types."""
    pass

class _CliArg(BaseModel):
    model: Any
    parser: Any
    field_name: str
    arg_prefix: str
    case_sensitive: bool
    hide_none_type: bool
    kebab_case: bool | Literal['all', 'no_enums'] | None
    enable_decoding: bool | None
    env_prefix_len: int
    args: list[str] = []
    kwargs: dict[str, Any] = {}
    _alias_names: tuple[str, ...] = PrivateAttr(())
    _alias_paths: dict[str, int | None] = PrivateAttr({})
    _is_alias_path_only: bool = PrivateAttr(False)
    _field_info: FieldInfo = PrivateAttr()

    def __init__(self, field_info: FieldInfo, parser_map: defaultdict[str | FieldInfo, dict[int | None | str | type[BaseModel], _CliArg]], **values: Any) -> None:
        super().__init__(**values)
        self._field_info = field_info
        self._alias_names, self._is_alias_path_only = _get_alias_names(self.field_name, self.field_info, alias_path_args=self._alias_paths, case_sensitive=self.case_sensitive)
        alias_path_dests = {f'{self.arg_prefix}{name}': index for name, index in self._alias_paths.items()}
        if self.subcommand_dest:
            for sub_model in self.sub_models:
                subcommand_alias = self.subcommand_alias(sub_model)
                parser_map[self.subcommand_dest][subcommand_alias] = self.model_copy(update={'args': [], 'kwargs': {}})
                parser_map[self.subcommand_dest][sub_model] = parser_map[self.subcommand_dest][subcommand_alias]
                parser_map[self.field_info][subcommand_alias] = parser_map[self.subcommand_dest][subcommand_alias]
        elif self.dest not in alias_path_dests:
            parser_map[self.dest][None] = self
            parser_map[self.field_info][None] = parser_map[self.dest][None]
        for alias_path_dest, index in alias_path_dests.items():
            parser_map[alias_path_dest][index] = self.model_copy(update={'args': [], 'kwargs': {}})
            parser_map[self.field_info][index] = parser_map[alias_path_dest][index]

    @classmethod
    def get_kebab_case(cls, name: str, kebab_case: bool | Literal['all', 'no_enums'] | None) -> str:
        pass

    @classmethod
    def get_enum_names(cls, annotation: type[Any], kebab_case: bool | Literal['all', 'no_enums'] | None) -> tuple[str, ...]:
        pass

    def subcommand_alias(self, sub_model: type[BaseModel]) -> str:
        pass

    @cached_property
    def field_info(self) -> FieldInfo:
        pass

    @cached_property
    def subcommand_dest(self) -> str | None:
        pass

    @cached_property
    def dest(self) -> str:
        pass

    @cached_property
    def preferred_arg_name(self) -> str:
        pass

    @cached_property
    def sub_models(self) -> list[type[BaseModel]]:
        pass

    @cached_property
    def alias_names(self) -> tuple[str, ...]:
        pass

    @cached_property
    def alias_paths(self) -> dict[str, int | None]:
        pass

    @cached_property
    def preferred_alias(self) -> str:
        pass

    @cached_property
    def is_alias_path_only(self) -> bool:
        pass

    @cached_property
    def is_append_action(self) -> bool:
        pass

    @cached_property
    def is_parser_submodel(self) -> bool:
        pass

    @cached_property
    def is_no_decode(self) -> bool:
        pass
T = TypeVar('T')
CliSubCommand = Annotated[T | None, _CliSubCommand]
CliPositionalArg = Annotated[T, _CliPositionalArg]
_CliBoolFlag = TypeVar('_CliBoolFlag', bound=bool)
CliImplicitFlag = Annotated[_CliBoolFlag, _CliImplicitFlag]
CliExplicitFlag = Annotated[_CliBoolFlag, _CliExplicitFlag]
CliToggleFlag = Annotated[_CliBoolFlag, _CliToggleFlag]
CliDualFlag = Annotated[_CliBoolFlag, _CliDualFlag]
CLI_SUPPRESS = SUPPRESS
CliSuppress = Annotated[T, CLI_SUPPRESS]
CliUnknownArgs = Annotated[list[str], Field(default=[]), _CliUnknownArgs, NoDecode]

class CliSettingsSource(EnvSettingsSource, Generic[T]):
    """
    Source class for loading settings values from CLI.

    Note:
        A `CliSettingsSource` connects with a `root_parser` object by using the parser methods to add
        `settings_cls` fields as command line arguments. The `CliSettingsSource` internal parser representation
        is based upon the `argparse` parsing library, and therefore, requires the parser methods to support
        the same attributes as their `argparse` library counterparts.

    Args:
        cli_prog_name: The CLI program name to display in help text. Defaults to `None` if cli_parse_args is `None`.
            Otherwise, defaults to sys.argv[0].
        cli_parse_args: The list of CLI arguments to parse. Defaults to None.
            If set to `True`, defaults to sys.argv[1:].
        cli_parse_none_str: The CLI string value that should be parsed (e.g. "null", "void", "None", etc.) into `None`
            type(None). Defaults to "null" if cli_avoid_json is `False`, and "None" if cli_avoid_json is `True`.
        cli_hide_none_type: Hide `None` values in CLI help text. Defaults to `False`.
        cli_avoid_json: Avoid complex JSON objects in CLI help text. Defaults to `False`.
        cli_enforce_required: Enforce required fields at the CLI. Defaults to `False`.
        cli_use_class_docs_for_groups: Use class docstrings in CLI group help text instead of field descriptions.
            Defaults to `False`.
        cli_exit_on_error: Determines whether or not the internal parser exits with error info when an error occurs.
            Defaults to `True`.
        cli_prefix: Prefix for command line arguments added under the root parser. Defaults to "".
        cli_flag_prefix_char: The flag prefix character to use for CLI optional arguments. Defaults to '-'.
        cli_implicit_flags: Controls how `bool` fields are exposed as CLI flags.

            - False (default): no implicit flags are generated; booleans must be set explicitly (e.g. --flag=true).
            - True / 'dual': optional boolean fields generate both positive and negative forms (--flag and --no-flag).
            - 'toggle': required boolean fields remain in 'dual' mode, while optional boolean fields generate a single
              flag aligned with the default value (if default=False, expose --flag; if default=True, expose --no-flag).
        cli_ignore_unknown_args: Whether to ignore unknown CLI args and parse only known ones. Defaults to `False`.
        cli_kebab_case: CLI args use kebab case. Defaults to `False`.
        cli_shortcuts: Mapping of target field name to alias names. Defaults to `None`.
        case_sensitive: Whether CLI "--arg" names should be read with case-sensitivity. Defaults to `True`.
            Note: Case-insensitive matching is only supported on the internal root parser and does not apply to CLI
            subcommands.
        root_parser: The root parser object.
        parse_args_method: The root parser parse args method. Defaults to `argparse.ArgumentParser.parse_args`.
        add_argument_method: The root parser add argument method. Defaults to `argparse.ArgumentParser.add_argument`.
        add_argument_group_method: The root parser add argument group method.
            Defaults to `argparse.ArgumentParser.add_argument_group`.
        add_parser_method: The root parser add new parser (sub-command) method.
            Defaults to `argparse._SubParsersAction.add_parser`.
        add_subparsers_method: The root parser add subparsers (sub-commands) method.
            Defaults to `argparse.ArgumentParser.add_subparsers`.
        format_help_method: The root parser format help method. Defaults to `argparse.ArgumentParser.format_help`.
        formatter_class: A class for customizing the root parser help text. Defaults to `argparse.RawDescriptionHelpFormatter`.
    """

    def __init__(self, settings_cls: type[BaseSettings], cli_prog_name: str | None=None, cli_parse_args: bool | list[str] | tuple[str, ...] | None=None, cli_parse_none_str: str | None=None, cli_hide_none_type: bool | None=None, cli_avoid_json: bool | None=None, cli_enforce_required: bool | None=None, cli_use_class_docs_for_groups: bool | None=None, cli_exit_on_error: bool | None=None, cli_prefix: str | None=None, cli_flag_prefix_char: str | None=None, cli_implicit_flags: bool | Literal['dual', 'toggle'] | None=None, cli_ignore_unknown_args: bool | None=None, cli_kebab_case: bool | Literal['all', 'no_enums'] | None=None, cli_shortcuts: Mapping[str, str | list[str]] | None=None, case_sensitive: bool | None=True, root_parser: Any=None, parse_args_method: Callable[..., Any] | None=None, add_argument_method: Callable[..., Any] | None=ArgumentParser.add_argument, add_argument_group_method: Callable[..., Any] | None=ArgumentParser.add_argument_group, add_parser_method: Callable[..., Any] | None=_SubParsersAction.add_parser, add_subparsers_method: Callable[..., Any] | None=ArgumentParser.add_subparsers, format_help_method: Callable[..., Any] | None=ArgumentParser.format_help, formatter_class: Any=RawDescriptionHelpFormatter) -> None:
        self.cli_prog_name = cli_prog_name if cli_prog_name is not None else settings_cls.model_config.get('cli_prog_name', sys.argv[0])
        self.cli_hide_none_type = cli_hide_none_type if cli_hide_none_type is not None else settings_cls.model_config.get('cli_hide_none_type', False)
        self.cli_avoid_json = cli_avoid_json if cli_avoid_json is not None else settings_cls.model_config.get('cli_avoid_json', False)
        if not cli_parse_none_str:
            cli_parse_none_str = 'None' if self.cli_avoid_json is True else 'null'
        self.cli_parse_none_str = cli_parse_none_str
        self.cli_enforce_required = cli_enforce_required if cli_enforce_required is not None else settings_cls.model_config.get('cli_enforce_required', False)
        self.cli_use_class_docs_for_groups = cli_use_class_docs_for_groups if cli_use_class_docs_for_groups is not None else settings_cls.model_config.get('cli_use_class_docs_for_groups', False)
        self.cli_exit_on_error = cli_exit_on_error if cli_exit_on_error is not None else settings_cls.model_config.get('cli_exit_on_error', True)
        self.cli_prefix = cli_prefix if cli_prefix is not None else settings_cls.model_config.get('cli_prefix', '')
        self.cli_flag_prefix_char = cli_flag_prefix_char if cli_flag_prefix_char is not None else settings_cls.model_config.get('cli_flag_prefix_char', '-')
        self._cli_flag_prefix = self.cli_flag_prefix_char * 2
        if self.cli_prefix:
            if cli_prefix.startswith('.') or cli_prefix.endswith('.') or (not cli_prefix.replace('.', '').isidentifier()):
                raise SettingsError(f'CLI settings source prefix is invalid: {cli_prefix}')
            self.cli_prefix += '.'
        self.cli_implicit_flags = cli_implicit_flags if cli_implicit_flags is not None else settings_cls.model_config.get('cli_implicit_flags', False)
        self.cli_ignore_unknown_args = cli_ignore_unknown_args if cli_ignore_unknown_args is not None else settings_cls.model_config.get('cli_ignore_unknown_args', False)
        self.cli_kebab_case = cli_kebab_case if cli_kebab_case is not None else settings_cls.model_config.get('cli_kebab_case', False)
        self.cli_shortcuts = cli_shortcuts if cli_shortcuts is not None else settings_cls.model_config.get('cli_shortcuts', None)
        case_sensitive = case_sensitive if case_sensitive is not None else True
        if not case_sensitive and root_parser is not None:
            raise SettingsError('Case-insensitive matching is only supported on the internal root parser')
        super().__init__(settings_cls, env_nested_delimiter='.', env_parse_none_str=self.cli_parse_none_str, env_parse_enums=True, env_prefix=self.cli_prefix, case_sensitive=case_sensitive, env_nested_max_split=0)
        root_parser = _CliInternalArgParser(cli_exit_on_error=self.cli_exit_on_error, prog=self.cli_prog_name, description=None if settings_cls.__doc__ is None else dedent(settings_cls.__doc__), formatter_class=formatter_class, prefix_chars=self.cli_flag_prefix_char, allow_abbrev=False, add_help=False) if root_parser is None else root_parser
        self._connect_root_parser(root_parser=root_parser, parse_args_method=parse_args_method, add_argument_method=add_argument_method, add_argument_group_method=add_argument_group_method, add_parser_method=add_parser_method, add_subparsers_method=add_subparsers_method, format_help_method=format_help_method, formatter_class=formatter_class)
        if cli_parse_args not in (None, False):
            if cli_parse_args is True:
                cli_parse_args = sys.argv[1:]
            elif not isinstance(cli_parse_args, (list, tuple)):
                raise SettingsError(f'cli_parse_args must be a list or tuple of strings, received {type(cli_parse_args)}')
            self._load_env_vars(parsed_args=self._parse_args(self.root_parser, cli_parse_args))

    @overload
    def __call__(self) -> dict[str, Any]:
        ...

    @overload
    def __call__(self, *, args: list[str] | tuple[str, ...] | bool) -> CliSettingsSource[T]:
        """
        Parse and load the command line arguments list into the CLI settings source.

        Args:
            args:
                The command line arguments to parse and load. Defaults to `None`, which means do not parse
                command line arguments. If set to `True`, defaults to sys.argv[1:]. If set to `False`, does
                not parse command line arguments.

        Returns:
            CliSettingsSource: The object instance itself.
        """
        ...

    @overload
    def __call__(self, *, parsed_args: Namespace | SimpleNamespace | dict[str, Any]) -> CliSettingsSource[T]:
        """
        Loads parsed command line arguments into the CLI settings source.

        Note:
            The parsed args must be in `argparse.Namespace`, `SimpleNamespace`, or vars dictionary
            (e.g., vars(argparse.Namespace)) format.

        Args:
            parsed_args: The parsed args to load.

        Returns:
            CliSettingsSource: The object instance itself.
        """
        ...

    def __call__(self, *, args: list[str] | tuple[str, ...] | bool | None=None, parsed_args: Namespace | SimpleNamespace | dict[str, list[str] | str] | None=None) -> dict[str, Any] | CliSettingsSource[T]:
        if args is not None and parsed_args is not None:
            raise SettingsError('`args` and `parsed_args` are mutually exclusive')
        elif args is not None:
            if args is False:
                return self._load_env_vars(parsed_args={})
            if args is True:
                args = sys.argv[1:]
            return self._load_env_vars(parsed_args=self._parse_args(self.root_parser, args))
        elif parsed_args is not None:
            return self._load_env_vars(parsed_args=copy.copy(parsed_args))
        else:
            return super().__call__()

    @overload
    def _load_env_vars(self) -> Mapping[str, str | None]:
        pass

    @overload
    def _load_env_vars(self, *, parsed_args: Namespace | SimpleNamespace | dict[str, Any]) -> CliSettingsSource[T]:
        """
        Loads the parsed command line arguments into the CLI environment settings variables.

        Note:
            The parsed args must be in `argparse.Namespace`, `SimpleNamespace`, or vars dictionary
            (e.g., vars(argparse.Namespace)) format.

        Args:
            parsed_args: The parsed args to load.

        Returns:
            CliSettingsSource: The object instance itself.
        """
        pass

    def _load_env_vars(self, *, parsed_args: Namespace | SimpleNamespace | dict[str, list[str] | str] | None=None) -> Mapping[str, str | None] | CliSettingsSource[T]:
        pass

    def _resolve_parsed_args(self, parsed_args: dict[str, list[str] | str]) -> list[str]:
        pass

    def _is_nested_alias_path_only_workaround(self, parsed_args: dict[str, list[str] | str], field_name: str, val: list[str]) -> bool:
        """
        Workaround for nested alias path environment variables not being handled.
        See https://github.com/pydantic/pydantic-settings/issues/670
        """
        pass

    def _get_merge_parsed_list_types(self, parsed_list: list[str], field_name: str) -> tuple[type | None, type | None]:
        pass

    def _merged_list_to_str(self, merged_list: list[str], field_name: str) -> str:
        pass

    def _merge_parsed_list(self, parsed_list: list[str], field_name: str) -> str:
        pass

    def _consume_comma(self, item: str, merged_list: list[str], is_last_consumed_a_value: bool) -> str:
        pass

    def _consume_object_or_array(self, item: str, merged_list: list[str]) -> str:
        pass

    def _consume_string_or_number(self, item: str, merged_list: list[str], merge_type: type[Any] | None) -> str:
        pass

    def _verify_cli_flag_annotations(self, model: type[BaseModel], field_name: str, field_info: FieldInfo) -> None:
        pass

    def _sort_arg_fields(self, model: type[BaseModel]) -> list[tuple[str, FieldInfo]]:
        pass

    @property
    def root_parser(self) -> T:
        """The connected root parser instance."""
        pass

    def _connect_parser_method(self, parser_method: Callable[..., Any] | None, method_name: str, *args: Any, **kwargs: Any) -> Callable[..., Any]:
        pass

    def _connect_group_method(self, add_argument_group_method: Callable[..., Any] | None) -> Callable[..., Any]:
        pass

    def _connect_root_parser(self, root_parser: T, parse_args_method: Callable[..., Any] | None, add_argument_method: Callable[..., Any] | None=ArgumentParser.add_argument, add_argument_group_method: Callable[..., Any] | None=ArgumentParser.add_argument_group, add_parser_method: Callable[..., Any] | None=_SubParsersAction.add_parser, add_subparsers_method: Callable[..., Any] | None=ArgumentParser.add_subparsers, format_help_method: Callable[..., Any] | None=ArgumentParser.format_help, formatter_class: Any=RawDescriptionHelpFormatter) -> None:
        pass

    def _add_default_help(self) -> None:
        pass

    def _add_parser_args(self, parser: Any, model: type[BaseModel], added_args: list[str], arg_prefix: str, subcommand_prefix: str, group: Any, alias_prefixes: list[str], model_default: Any, is_model_suppressed: bool=False, discriminator_vals: dict[str, set[Any]]={}, is_last_discriminator: bool=True, model_path: set[type[BaseModel]] | None=None) -> ArgumentParser:
        pass

    def _convert_append_action(self, kwargs: dict[str, Any], field_info: FieldInfo, is_append_action: bool) -> None:
        pass

    def _convert_bool_flag(self, kwargs: dict[str, Any], field_info: FieldInfo, model_default: Any) -> None:
        pass

    def _convert_positional_arg(self, kwargs: dict[str, Any], field_info: FieldInfo, preferred_alias: str, model_default: Any) -> tuple[list[str], str]:
        pass

    def _get_arg_names(self, arg: _CliArg, subcommand_prefix: str, alias_prefixes: list[str], added_args: list[str], discriminator_vals: dict[str, set[Any]], is_last_discriminator: bool) -> list[str]:
        pass

    def _add_parser_submodels(self, parser: Any, model: type[BaseModel], sub_models: list[type[BaseModel]], added_args: list[str], arg_prefix: str, subcommand_prefix: str, flag_prefix: str, arg_names: list[str], kwargs: dict[str, Any], field_name: str, field_info: FieldInfo, alias_names: tuple[str, ...], model_default: Any, is_model_suppressed: bool, model_path: set[type[BaseModel]] | None=None) -> None:
        pass

    def _add_parser_alias_paths(self, parser: Any, alias_path_args: dict[str, int | None], added_args: list[str], arg_prefix: str, subcommand_prefix: str, group: Any) -> None:
        pass

    def _get_modified_args(self, obj: Any) -> tuple[str, ...]:
        pass

    def _metavar_format_choices(self, args: list[str], obj_qualname: str | None=None) -> str:
        pass

    def _metavar_format_recurse(self, obj: Any) -> str:
        """Pretty metavar representation of a type. Adapts logic from `pydantic._repr.display_as_type`."""
        pass

    def _metavar_format(self, obj: Any) -> str:
        pass

    def _help_format(self, field_name: str, field_info: FieldInfo, model_default: Any, is_model_suppressed: bool) -> str:
        pass

    def _is_field_suppressed(self, field_info: FieldInfo) -> bool:
        pass

    def _update_alias_path_only_default(self, arg_name: str, value: Any, field_info: FieldInfo, alias_path_only_defaults: dict[str, Any]) -> list[Any] | dict[str, Any]:
        pass

    def _coerce_value_styles(self, model_default: Any, value: str | list[Any] | dict[str, Any], list_style: Literal['json', 'argparse', 'lazy']='json', dict_style: Literal['json', 'env']='json') -> list[str | list[Any] | dict[str, Any]]:
        pass

    @staticmethod
    def _flatten_serialized_args(serialized_args: dict[str, list[str]], positionals_first: bool) -> list[str]:
        pass

    def _serialized_args(self, model: PydanticModel, list_style: Literal['json', 'argparse', 'lazy']='json', dict_style: Literal['json', 'env']='json', positionals_first: bool=False, _is_submodel: bool=False) -> dict[str, list[str]]:
        pass