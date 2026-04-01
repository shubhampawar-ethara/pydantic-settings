from __future__ import annotations as _annotations
import json
from collections.abc import Mapping
from typing import TYPE_CHECKING
from ..utils import parse_env_vars
from .env import EnvSettingsSource
if TYPE_CHECKING:
    from pydantic_settings.main import BaseSettings
boto3_client = None
SecretsManagerClient = None

def import_aws_secrets_manager() -> None:
    pass

class AWSSecretsManagerSettingsSource(EnvSettingsSource):
    _secret_id: str
    _secretsmanager_client: SecretsManagerClient

    def __init__(self, settings_cls: type[BaseSettings], secret_id: str, region_name: str | None=None, endpoint_url: str | None=None, case_sensitive: bool | None=True, env_prefix: str | None=None, env_nested_delimiter: str | None='--', env_parse_none_str: str | None=None, env_parse_enums: bool | None=None, version_id: str | None=None) -> None:
        import_aws_secrets_manager()
        self._secretsmanager_client = boto3_client('secretsmanager', region_name=region_name, endpoint_url=endpoint_url)
        self._secret_id = secret_id
        self._version_id = version_id
        super().__init__(settings_cls, case_sensitive=case_sensitive, env_prefix=env_prefix, env_nested_delimiter=env_nested_delimiter, env_ignore_empty=False, env_parse_none_str=env_parse_none_str, env_parse_enums=env_parse_enums)

    def _load_env_vars(self) -> Mapping[str, str | None]:
        pass

    def __repr__(self) -> str:
        return f'{self.__class__.__name__}(secret_id={self._secret_id!r}, env_nested_delimiter={self.env_nested_delimiter!r})'
__all__ = ['AWSSecretsManagerSettingsSource']