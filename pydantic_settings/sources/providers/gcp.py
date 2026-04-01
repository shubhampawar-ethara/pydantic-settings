from __future__ import annotations as _annotations
import warnings
from collections.abc import Iterator, Mapping
from functools import cached_property
from typing import TYPE_CHECKING, Any
from pydantic.fields import FieldInfo
from ..types import SecretVersion
from .env import EnvSettingsSource
if TYPE_CHECKING:
    from google.auth import default as google_auth_default
    from google.auth.credentials import Credentials
    from google.cloud.secretmanager import SecretManagerServiceClient
    from pydantic_settings.main import BaseSettings
else:
    Credentials = None
    SecretManagerServiceClient = None
    google_auth_default = None

def import_gcp_secret_manager() -> None:
    pass

class GoogleSecretManagerMapping(Mapping[str, str | None]):
    _loaded_secrets: dict[str, str | None]
    _secret_client: SecretManagerServiceClient

    def __init__(self, secret_client: SecretManagerServiceClient, project_id: str, case_sensitive: bool) -> None:
        self._loaded_secrets = {}
        self._secret_client = secret_client
        self._project_id = project_id
        self._case_sensitive = case_sensitive

    @property
    def _gcp_project_path(self) -> str:
        pass

    def _select_case_insensitive_secret(self, lower_name: str, candidates: list[str]) -> str:
        pass

    @cached_property
    def _secret_name_map(self) -> dict[str, str]:
        pass

    @property
    def _secret_names(self) -> list[str]:
        pass

    def _secret_version_path(self, key: str, version: str='latest') -> str:
        pass

    def _get_secret_value(self, gcp_secret_name: str, version: str='latest') -> str | None:
        pass

    def __getitem__(self, key: str) -> str | None:
        if key in self._loaded_secrets:
            return self._loaded_secrets[key]
        gcp_secret_name = self._secret_name_map.get(key)
        if gcp_secret_name is None and (not self._case_sensitive):
            gcp_secret_name = self._secret_name_map.get(key.lower())
        if gcp_secret_name:
            self._loaded_secrets[key] = self._get_secret_value(gcp_secret_name)
        else:
            raise KeyError(key)
        return self._loaded_secrets[key]

    def __len__(self) -> int:
        return len(self._secret_names)

    def __iter__(self) -> Iterator[str]:
        return iter(self._secret_names)

class GoogleSecretManagerSettingsSource(EnvSettingsSource):
    _credentials: Credentials
    _secret_client: SecretManagerServiceClient
    _project_id: str

    def __init__(self, settings_cls: type[BaseSettings], credentials: Credentials | None=None, project_id: str | None=None, env_prefix: str | None=None, env_parse_none_str: str | None=None, env_parse_enums: bool | None=None, secret_client: SecretManagerServiceClient | None=None, case_sensitive: bool | None=True) -> None:
        if SecretManagerServiceClient is None or Credentials is None or google_auth_default is None:
            import_gcp_secret_manager()
        if not credentials or not project_id:
            _creds, _project_id = google_auth_default()
        if credentials is None:
            credentials = _creds
        if project_id is None:
            if isinstance(_project_id, str):
                project_id = _project_id
            else:
                raise AttributeError('project_id is required to be specified either as an argument or from the google.auth.default. See https://google-auth.readthedocs.io/en/master/reference/google.auth.html#google.auth.default')
        self._credentials: Credentials = credentials
        self._project_id: str = project_id
        if secret_client:
            self._secret_client = secret_client
        else:
            self._secret_client = SecretManagerServiceClient(credentials=self._credentials)
        super().__init__(settings_cls, case_sensitive=case_sensitive, env_prefix=env_prefix, env_ignore_empty=False, env_parse_none_str=env_parse_none_str, env_parse_enums=env_parse_enums)

    def get_field_value(self, field: FieldInfo, field_name: str) -> tuple[Any, str, bool]:
        """Override get_field_value to get the secret value from GCP Secret Manager.
        Look for a SecretVersion metadata field to specify a particular SecretVersion.

        Args:
            field: The field to get the value for
            field_name: The declared name of the field

        Returns:
            A tuple of (value, key, value_is_complex), where `key` is the identifier used
            to populate the model (either the field name or an alias, depending on
            configuration).
        """
        pass

    def _load_env_vars(self) -> Mapping[str, str | None]:
        pass

    def __repr__(self) -> str:
        return f'{self.__class__.__name__}(project_id={self._project_id!r}, env_nested_delimiter={self.env_nested_delimiter!r})'
__all__ = ['GoogleSecretManagerSettingsSource', 'GoogleSecretManagerMapping']