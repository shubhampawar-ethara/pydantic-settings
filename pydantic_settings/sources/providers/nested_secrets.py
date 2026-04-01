import os
import warnings
from functools import reduce
from glob import iglob
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal, Optional
from ...exceptions import SettingsError
from ...utils import path_type_label
from ..base import PydanticBaseSettingsSource
from ..utils import parse_env_vars
from .env import EnvSettingsSource
from .secrets import SecretsSettingsSource
if TYPE_CHECKING:
    from ...main import BaseSettings
    from ...sources import PathType
SECRETS_DIR_MAX_SIZE = 16 * 2 ** 20

class NestedSecretsSettingsSource(EnvSettingsSource):

    def __init__(self, file_secret_settings: PydanticBaseSettingsSource | SecretsSettingsSource, secrets_dir: Optional['PathType']=None, secrets_dir_missing: Literal['ok', 'warn', 'error'] | None=None, secrets_dir_max_size: int | None=None, secrets_case_sensitive: bool | None=None, secrets_prefix: str | None=None, secrets_nested_delimiter: str | None=None, secrets_nested_subdir: bool | None=None, case_sensitive: bool | None=None, env_prefix: str | None=None) -> None:
        settings_cls: type[BaseSettings] = getattr(file_secret_settings, 'settings_cls', file_secret_settings)
        conf = settings_cls.model_config
        self.secrets_dir: PathType | None = first_not_none(getattr(file_secret_settings, 'secrets_dir', None), secrets_dir, conf.get('secrets_dir'))
        self.secrets_dir_missing: Literal['ok', 'warn', 'error'] = first_not_none(secrets_dir_missing, conf.get('secrets_dir_missing'), 'warn')
        if self.secrets_dir_missing not in ('ok', 'warn', 'error'):
            raise SettingsError(f'invalid secrets_dir_missing value: {self.secrets_dir_missing}')
        self.secrets_dir_max_size: int = first_not_none(secrets_dir_max_size, conf.get('secrets_dir_max_size'), SECRETS_DIR_MAX_SIZE)
        self.case_sensitive: bool = first_not_none(secrets_case_sensitive, conf.get('secrets_case_sensitive'), case_sensitive, conf.get('case_sensitive'), False)
        self.secrets_prefix: str = first_not_none(secrets_prefix, conf.get('secrets_prefix'), env_prefix, conf.get('env_prefix'), '')
        self.secrets_nested_delimiter: str | None = first_not_none(secrets_nested_delimiter, conf.get('secrets_nested_delimiter'), conf.get('env_nested_delimiter'))
        self.secrets_nested_subdir: bool = first_not_none(secrets_nested_subdir, conf.get('secrets_nested_subdir'), False)
        if self.secrets_nested_subdir:
            if secrets_nested_delimiter or conf.get('secrets_nested_delimiter'):
                raise SettingsError('Options secrets_nested_delimiter and secrets_nested_subdir are mutually exclusive')
            else:
                self.secrets_nested_delimiter = os.sep
        if self.secrets_dir is None:
            paths = []
        elif isinstance(self.secrets_dir, (Path, str)):
            paths = [self.secrets_dir]
        else:
            paths = list(self.secrets_dir)
        self.secrets_paths: list[Path] = [Path(p).expanduser().resolve() for p in paths]
        for path in self.secrets_paths:
            self.validate_secrets_path(path)
        super().__init__(settings_cls, case_sensitive=self.case_sensitive, env_prefix=self.secrets_prefix, env_nested_delimiter=self.secrets_nested_delimiter, env_ignore_empty=False, env_parse_enums=True, env_parse_none_str=None)
        self.env_parse_none_str = None
        if not len(self.secrets_paths):
            self.env_vars = {}
        else:
            secrets = reduce(lambda d1, d2: dict((*d1.items(), *d2.items())), (self.load_secrets(p) for p in self.secrets_paths))
            self.env_vars = parse_env_vars(secrets, self.case_sensitive, self.env_ignore_empty, self.env_parse_none_str)

    def validate_secrets_path(self, path: Path) -> None:
        pass

    @staticmethod
    def load_secrets(path: Path) -> dict[str, str]:
        pass

    def __repr__(self) -> str:
        return f'NestedSecretsSettingsSource(secrets_dir={self.secrets_dir!r})'

def first_not_none(*objs: Any) -> Any:
    pass