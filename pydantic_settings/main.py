from __future__ import annotations as _annotations
import asyncio
import inspect
import re
import threading
import warnings
from argparse import Namespace
from collections.abc import Mapping
from types import SimpleNamespace
from typing import Any, ClassVar, Literal, TextIO, TypeVar, cast
from pydantic import ConfigDict
from pydantic._internal._config import config_keys
from pydantic._internal._signature import _field_name_for_signature
from pydantic._internal._utils import deep_update, is_model_class
from pydantic.dataclasses import is_pydantic_dataclass
from pydantic.main import BaseModel
from .exceptions import SettingsError
from .sources import ENV_FILE_SENTINEL, CliSettingsSource, DefaultSettingsSource, DotEnvSettingsSource, DotenvType, EnvPrefixTarget, EnvSettingsSource, InitSettingsSource, JsonConfigSettingsSource, PathType, PydanticBaseSettingsSource, PydanticModel, PyprojectTomlConfigSettingsSource, SecretsSettingsSource, TomlConfigSettingsSource, YamlConfigSettingsSource, get_subcommand
from .sources.utils import _get_alias_names
T = TypeVar('T')

class SettingsConfigDict(ConfigDict, total=False):
    case_sensitive: bool
    nested_model_default_partial_update: bool | None
    env_prefix: str
    env_prefix_target: EnvPrefixTarget
    env_file: DotenvType | None
    env_file_encoding: str | None
    env_ignore_empty: bool
    env_nested_delimiter: str | None
    env_nested_max_split: int | None
    env_parse_none_str: str | None
    env_parse_enums: bool | None
    cli_prog_name: str | None
    cli_parse_args: bool | list[str] | tuple[str, ...] | None
    cli_parse_none_str: str | None
    cli_hide_none_type: bool
    cli_avoid_json: bool
    cli_enforce_required: bool
    cli_use_class_docs_for_groups: bool
    cli_exit_on_error: bool
    cli_prefix: str
    cli_flag_prefix_char: str
    cli_implicit_flags: bool | Literal['dual', 'toggle'] | None
    cli_ignore_unknown_args: bool | None
    cli_kebab_case: bool | Literal['all', 'no_enums'] | None
    cli_shortcuts: Mapping[str, str | list[str]] | None
    secrets_dir: PathType | None
    json_file: PathType | None
    json_file_encoding: str | None
    yaml_file: PathType | None
    yaml_file_encoding: str | None
    yaml_config_section: str | None
    "\n    Specifies the section in a YAML file from which to load the settings.\n    Supports dot-notation for nested paths (e.g., 'config.app.settings').\n    If provided, the settings will be loaded from the specified section.\n    This is useful when the YAML file contains multiple configuration sections\n    and you only want to load a specific subset into your settings model.\n    "
    pyproject_toml_depth: int
    '\n    Number of levels **up** from the current working directory to attempt to find a pyproject.toml\n    file.\n\n    This is only used when a pyproject.toml file is not found in the current working directory.\n    '
    pyproject_toml_table_header: tuple[str, ...]
    '\n    Header of the TOML table within a pyproject.toml file to use when filling variables.\n    This is supplied as a `tuple[str, ...]` instead of a `str` to accommodate for headers\n    containing a `.`.\n\n    For example, `toml_table_header = ("tool", "my.tool", "foo")` can be used to fill variable\n    values from a table with header `[tool."my.tool".foo]`.\n\n    To use the root table, exclude this config setting or provide an empty tuple.\n    '
    toml_file: PathType | None
    enable_decoding: bool
config_keys |= set(SettingsConfigDict.__annotations__.keys())

class BaseSettings(BaseModel):
    """
    Base class for settings, allowing values to be overridden by environment variables.

    This is useful in production for secrets you do not wish to save in code, it plays nicely with docker(-compose),
    Heroku and any 12 factor app design.

    All the below attributes can be set via `model_config`.

    Args:
        _case_sensitive: Whether environment and CLI variable names should be read with case-sensitivity.
            Defaults to `None`.
        _nested_model_default_partial_update: Whether to allow partial updates on nested model default object fields.
            Defaults to `False`.
        _env_prefix: Prefix for all environment variables. Defaults to `None`.
        _env_prefix_target: Targets to which `_env_prefix` is applied. Default: `variable`.
        _env_file: The env file(s) to load settings values from. Defaults to `Path('')`, which
            means that the value from `model_config['env_file']` should be used. You can also pass
            `None` to indicate that environment variables should not be loaded from an env file.
        _env_file_encoding: The env file encoding, e.g. `'latin-1'`. Defaults to `None`.
        _env_ignore_empty: Ignore environment variables where the value is an empty string. Default to `False`.
        _env_nested_delimiter: The nested env values delimiter. Defaults to `None`.
        _env_nested_max_split: The nested env values maximum nesting. Defaults to `None`, which means no limit.
        _env_parse_none_str: The env string value that should be parsed (e.g. "null", "void", "None", etc.)
            into `None` type(None). Defaults to `None` type(None), which means no parsing should occur.
        _env_parse_enums: Parse enum field names to values. Defaults to `None.`, which means no parsing should occur.
        _cli_prog_name: The CLI program name to display in help text. Defaults to `None` if _cli_parse_args is `None`.
            Otherwise, defaults to sys.argv[0].
        _cli_parse_args: The list of CLI arguments to parse. Defaults to None.
            If set to `True`, defaults to sys.argv[1:].
        _cli_settings_source: Override the default CLI settings source with a user defined instance. Defaults to None.
        _cli_parse_none_str: The CLI string value that should be parsed (e.g. "null", "void", "None", etc.) into
            `None` type(None). Defaults to _env_parse_none_str value if set. Otherwise, defaults to "null" if
            _cli_avoid_json is `False`, and "None" if _cli_avoid_json is `True`.
        _cli_hide_none_type: Hide `None` values in CLI help text. Defaults to `False`.
        _cli_avoid_json: Avoid complex JSON objects in CLI help text. Defaults to `False`.
        _cli_enforce_required: Enforce required fields at the CLI. Defaults to `False`.
        _cli_use_class_docs_for_groups: Use class docstrings in CLI group help text instead of field descriptions.
            Defaults to `False`.
        _cli_exit_on_error: Determines whether or not the internal parser exits with error info when an error occurs.
            Defaults to `True`.
        _cli_prefix: The root parser command line arguments prefix. Defaults to "".
        _cli_flag_prefix_char: The flag prefix character to use for CLI optional arguments. Defaults to '-'.
        _cli_implicit_flags: Controls how `bool` fields are exposed as CLI flags.

            - False (default): no implicit flags are generated; booleans must be set explicitly (e.g. --flag=true).
            - True / 'dual': optional boolean fields generate both positive and negative forms (--flag and --no-flag).
            - 'toggle': required boolean fields remain in 'dual' mode, while optional boolean fields generate a single
              flag aligned with the default value (if default=False, expose --flag; if default=True, expose --no-flag).
        _cli_ignore_unknown_args: Whether to ignore unknown CLI args and parse only known ones. Defaults to `False`.
        _cli_kebab_case: CLI args use kebab case. Defaults to `False`.
        _cli_shortcuts: Mapping of target field name to alias names. Defaults to `None`.
        _secrets_dir: The secret files directory or a sequence of directories. Defaults to `None`.
        _build_sources: Pre-initialized sources and init kwargs to use for building instantiation values.
            Defaults to `None`.
    """

    def __init__(__pydantic_self__, _case_sensitive: bool | None=None, _nested_model_default_partial_update: bool | None=None, _env_prefix: str | None=None, _env_prefix_target: EnvPrefixTarget | None=None, _env_file: DotenvType | None=ENV_FILE_SENTINEL, _env_file_encoding: str | None=None, _env_ignore_empty: bool | None=None, _env_nested_delimiter: str | None=None, _env_nested_max_split: int | None=None, _env_parse_none_str: str | None=None, _env_parse_enums: bool | None=None, _cli_prog_name: str | None=None, _cli_parse_args: bool | list[str] | tuple[str, ...] | None=None, _cli_settings_source: CliSettingsSource[Any] | None=None, _cli_parse_none_str: str | None=None, _cli_hide_none_type: bool | None=None, _cli_avoid_json: bool | None=None, _cli_enforce_required: bool | None=None, _cli_use_class_docs_for_groups: bool | None=None, _cli_exit_on_error: bool | None=None, _cli_prefix: str | None=None, _cli_flag_prefix_char: str | None=None, _cli_implicit_flags: bool | Literal['dual', 'toggle'] | None=None, _cli_ignore_unknown_args: bool | None=None, _cli_kebab_case: bool | Literal['all', 'no_enums'] | None=None, _cli_shortcuts: Mapping[str, str | list[str]] | None=None, _secrets_dir: PathType | None=None, _build_sources: tuple[tuple[PydanticBaseSettingsSource, ...], dict[str, Any]] | None=None, **values: Any) -> None:
        sources, init_kwargs = _build_sources if _build_sources is not None else __pydantic_self__.__class__._settings_init_sources(_case_sensitive=_case_sensitive, _nested_model_default_partial_update=_nested_model_default_partial_update, _env_prefix=_env_prefix, _env_prefix_target=_env_prefix_target, _env_file=_env_file, _env_file_encoding=_env_file_encoding, _env_ignore_empty=_env_ignore_empty, _env_nested_delimiter=_env_nested_delimiter, _env_nested_max_split=_env_nested_max_split, _env_parse_none_str=_env_parse_none_str, _env_parse_enums=_env_parse_enums, _cli_prog_name=_cli_prog_name, _cli_parse_args=_cli_parse_args, _cli_settings_source=_cli_settings_source, _cli_parse_none_str=_cli_parse_none_str, _cli_hide_none_type=_cli_hide_none_type, _cli_avoid_json=_cli_avoid_json, _cli_enforce_required=_cli_enforce_required, _cli_use_class_docs_for_groups=_cli_use_class_docs_for_groups, _cli_exit_on_error=_cli_exit_on_error, _cli_prefix=_cli_prefix, _cli_flag_prefix_char=_cli_flag_prefix_char, _cli_implicit_flags=_cli_implicit_flags, _cli_ignore_unknown_args=_cli_ignore_unknown_args, _cli_kebab_case=_cli_kebab_case, _cli_shortcuts=_cli_shortcuts, _secrets_dir=_secrets_dir, **values)
        super().__init__(**__pydantic_self__.__class__._settings_build_values(sources, init_kwargs))

    @classmethod
    def settings_customise_sources(cls, settings_cls: type[BaseSettings], init_settings: PydanticBaseSettingsSource, env_settings: PydanticBaseSettingsSource, dotenv_settings: PydanticBaseSettingsSource, file_secret_settings: PydanticBaseSettingsSource) -> tuple[PydanticBaseSettingsSource, ...]:
        """
        Define the sources and their order for loading the settings values.

        Args:
            settings_cls: The Settings class.
            init_settings: The `InitSettingsSource` instance.
            env_settings: The `EnvSettingsSource` instance.
            dotenv_settings: The `DotEnvSettingsSource` instance.
            file_secret_settings: The `SecretsSettingsSource` instance.

        Returns:
            A tuple containing the sources and their order for loading the settings values.
        """
        pass

    @classmethod
    def _settings_init_sources(cls, _case_sensitive: bool | None=None, _nested_model_default_partial_update: bool | None=None, _env_prefix: str | None=None, _env_prefix_target: EnvPrefixTarget | None=None, _env_file: DotenvType | None=ENV_FILE_SENTINEL, _env_file_encoding: str | None=None, _env_ignore_empty: bool | None=None, _env_nested_delimiter: str | None=None, _env_nested_max_split: int | None=None, _env_parse_none_str: str | None=None, _env_parse_enums: bool | None=None, _cli_prog_name: str | None=None, _cli_parse_args: bool | list[str] | tuple[str, ...] | None=None, _cli_settings_source: CliSettingsSource[Any] | None=None, _cli_parse_none_str: str | None=None, _cli_hide_none_type: bool | None=None, _cli_avoid_json: bool | None=None, _cli_enforce_required: bool | None=None, _cli_use_class_docs_for_groups: bool | None=None, _cli_exit_on_error: bool | None=None, _cli_prefix: str | None=None, _cli_flag_prefix_char: str | None=None, _cli_implicit_flags: bool | Literal['dual', 'toggle'] | None=None, _cli_ignore_unknown_args: bool | None=None, _cli_kebab_case: bool | Literal['all', 'no_enums'] | None=None, _cli_shortcuts: Mapping[str, str | list[str]] | None=None, _secrets_dir: PathType | None=None, **init_kwargs: dict[str, Any]) -> tuple[tuple[PydanticBaseSettingsSource, ...], dict[str, Any]]:
        pass

    @classmethod
    def _settings_build_values(cls, sources: tuple[PydanticBaseSettingsSource, ...], init_kwargs: dict[str, Any]) -> dict[str, Any]:
        pass

    @staticmethod
    def _settings_restore_init_kwarg_names(settings_cls: type[BaseSettings], init_kwargs: dict[str, Any], state: dict[str, Any]) -> None:
        """
        Restore the init_kwarg key names to the final merged state dictionary.

        This function renames keys in state to match the original init_kwargs key names,
        preserving the merged values from the source priority order.
        """
        pass

    @staticmethod
    def _settings_warn_unused_config_keys(sources: tuple[object, ...], model_config: SettingsConfigDict) -> None:
        """
        Warns if any values in model_config were set but the corresponding settings source has not been initialised.

        The list alternative sources and their config keys can be found here:
        https://docs.pydantic.dev/latest/concepts/pydantic_settings/#other-settings-source

        Args:
            sources: The tuple of configured sources
            model_config: The model config to check for unused config keys
        """
        pass
    model_config: ClassVar[SettingsConfigDict] = SettingsConfigDict(extra='forbid', arbitrary_types_allowed=True, validate_default=True, case_sensitive=False, env_prefix='', env_prefix_target='variable', nested_model_default_partial_update=False, env_file=None, env_file_encoding=None, env_ignore_empty=False, env_nested_delimiter=None, env_nested_max_split=None, env_parse_none_str=None, env_parse_enums=None, cli_prog_name=None, cli_parse_args=None, cli_parse_none_str=None, cli_hide_none_type=False, cli_avoid_json=False, cli_enforce_required=False, cli_use_class_docs_for_groups=False, cli_exit_on_error=True, cli_prefix='', cli_flag_prefix_char='-', cli_implicit_flags=False, cli_ignore_unknown_args=False, cli_kebab_case=False, cli_shortcuts=None, json_file=None, json_file_encoding=None, yaml_file=None, yaml_file_encoding=None, yaml_config_section=None, toml_file=None, secrets_dir=None, protected_namespaces=('model_validate', 'model_dump', 'settings_customise_sources'), enable_decoding=True)

class CliApp:
    """
    A utility class for running Pydantic `BaseSettings`, `BaseModel`, or `pydantic.dataclasses.dataclass` as
    CLI applications.
    """
    _subcommand_stack: ClassVar[dict[int, tuple[CliSettingsSource[Any], Any, str]]] = {}
    _ansi_color: ClassVar[re.Pattern[str]] = re.compile('\\x1b\\[[0-9;]*m')

    @staticmethod
    def _get_base_settings_cls(model_cls: type[Any]) -> type[BaseSettings]:
        pass

    @staticmethod
    def _run_cli_cmd(model: Any, cli_cmd_method_name: str, is_required: bool) -> Any:
        pass

    @staticmethod
    def run(model_cls: type[T], cli_args: list[str] | Namespace | SimpleNamespace | dict[str, Any] | None=None, cli_settings_source: CliSettingsSource[Any] | None=None, cli_exit_on_error: bool | None=None, cli_cmd_method_name: str='cli_cmd', **model_init_data: Any) -> T:
        """
        Runs a Pydantic `BaseSettings`, `BaseModel`, or `pydantic.dataclasses.dataclass` as a CLI application.
        Running a model as a CLI application requires the `cli_cmd` method to be defined in the model class.

        Args:
            model_cls: The model class to run as a CLI application.
            cli_args: The list of CLI arguments to parse. If `cli_settings_source` is specified, this may
                also be a namespace or dictionary of pre-parsed CLI arguments. Defaults to `sys.argv[1:]`.
            cli_settings_source: Override the default CLI settings source with a user defined instance.
                Defaults to `None`.
            cli_exit_on_error: Determines whether this function exits on error. If model is subclass of
                `BaseSettings`, defaults to BaseSettings `cli_exit_on_error` value. Otherwise, defaults to
                `True`.
            cli_cmd_method_name: The CLI command method name to run. Defaults to "cli_cmd".
            model_init_data: The model init data.

        Returns:
            The ran instance of model.

        Raises:
            SettingsError: If model_cls is not subclass of `BaseModel` or `pydantic.dataclasses.dataclass`.
            SettingsError: If model_cls does not have a `cli_cmd` entrypoint defined.
        """
        pass

    @staticmethod
    def run_subcommand(model: PydanticModel, cli_exit_on_error: bool | None=None, cli_cmd_method_name: str='cli_cmd') -> PydanticModel:
        """
        Runs the model subcommand. Running a model subcommand requires the `cli_cmd` method to be defined in
        the nested model subcommand class.

        Args:
            model: The model to run the subcommand from.
            cli_exit_on_error: Determines whether this function exits with error if no subcommand is found.
                Defaults to model_config `cli_exit_on_error` value if set. Otherwise, defaults to `True`.
            cli_cmd_method_name: The CLI command method name to run. Defaults to "cli_cmd".

        Returns:
            The ran subcommand model.

        Raises:
            SystemExit: When no subcommand is found and cli_exit_on_error=`True` (the default).
            SettingsError: When no subcommand is found and cli_exit_on_error=`False`.
        """
        pass

    @staticmethod
    def serialize(model: PydanticModel, list_style: Literal['json', 'argparse', 'lazy']='json', dict_style: Literal['json', 'env']='json', positionals_first: bool=False) -> list[str]:
        """
        Serializes the CLI arguments for a Pydantic data model.

        Args:
            model: The data model to serialize.
            list_style:
                Controls how list-valued fields are serialized on the command line.
                - 'json' (default):
                  Lists are encoded as a single JSON array.
                  Example: `--tags '["a","b","c"]'`
                - 'argparse':
                  Each list element becomes its own repeated flag, following
                  typical `argparse` conventions.
                  Example: `--tags a --tags b --tags c`
                - 'lazy':
                  Lists are emitted as a single comma-separated string without JSON
                  quoting or escaping.
                  Example: `--tags a,b,c`
            dict_style:
                Controls how dictionary-valued fields are serialized.
                - 'json' (default):
                  The entire dictionary is emitted as a single JSON object.
                  Example: `--config '{"host": "localhost", "port": 5432}'`
                - 'env':
                  The dictionary is flattened into multiple CLI flags using
                  environment-variable-style assignement.
                  Example: `--config host=localhost --config port=5432`
            positionals_first: Controls whether positional arguments should be serialized
                first compared to optional arguments. Defaults to `False`.

        Returns:
            The serialized CLI arguments for the data model.
        """
        pass

    @staticmethod
    def format_help(model: PydanticModel | type[T], cli_settings_source: CliSettingsSource[Any] | None=None, strip_ansi_color: bool=False) -> str:
        """
        Return a string containing a help message for a Pydantic model.

        Args:
            model: The model or model class.
            cli_settings_source: Override the default CLI settings source with a user defined instance.
                Defaults to `None`.
            strip_ansi_color: Strips ANSI color codes from the help message when set to `True`.

        Returns:
            The help message string for the model.
        """
        pass

    @staticmethod
    def print_help(model: PydanticModel | type[T], cli_settings_source: CliSettingsSource[Any] | None=None, file: TextIO | None=None, strip_ansi_color: bool=False) -> None:
        """
        Print a help message for a Pydantic model.

        Args:
            model: The model or model class.
            cli_settings_source: Override the default CLI settings source with a user defined instance.
                Defaults to `None`.
            file: A text stream to which the help message is written. If `None`, the output is sent to sys.stdout.
            strip_ansi_color: Strips ANSI color codes from the help message when set to `True`.
        """
        pass