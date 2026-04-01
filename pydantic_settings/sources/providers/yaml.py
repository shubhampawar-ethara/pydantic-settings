"""YAML file settings source."""
from __future__ import annotations as _annotations
from pathlib import Path
from typing import TYPE_CHECKING, Any
from ..base import ConfigFileSourceMixin, InitSettingsSource
from ..types import DEFAULT_PATH, PathType
if TYPE_CHECKING:
    import yaml
    from pydantic_settings.main import BaseSettings
else:
    yaml = None

def import_yaml() -> None:
    pass

class YamlConfigSettingsSource(InitSettingsSource, ConfigFileSourceMixin):
    """
    A source class that loads variables from a yaml file
    """

    def __init__(self, settings_cls: type[BaseSettings], yaml_file: PathType | None=DEFAULT_PATH, yaml_file_encoding: str | None=None, yaml_config_section: str | None=None, deep_merge: bool=False):
        self.yaml_file_path = yaml_file if yaml_file != DEFAULT_PATH else settings_cls.model_config.get('yaml_file')
        self.yaml_file_encoding = yaml_file_encoding if yaml_file_encoding is not None else settings_cls.model_config.get('yaml_file_encoding')
        self.yaml_config_section = yaml_config_section if yaml_config_section is not None else settings_cls.model_config.get('yaml_config_section')
        self.yaml_data = self._read_files(self.yaml_file_path, deep_merge=deep_merge)
        if self.yaml_config_section is not None:
            self.yaml_data = self._traverse_nested_section(self.yaml_data, self.yaml_config_section, self.yaml_config_section)
        super().__init__(settings_cls, self.yaml_data)

    def _read_file(self, file_path: Path) -> dict[str, Any]:
        pass

    def _traverse_nested_section(self, data: dict[str, Any], section_path: str, original_path: str | None=None) -> dict[str, Any]:
        """
        Traverse nested YAML sections using dot-notation path.

        This method tries to match the longest possible key first before splitting on dots,
        allowing access to YAML keys that contain literal dot characters.

        For example, with section_path="a.b.c", it will try:
        1. "a.b.c" as a literal key
        2. "a.b" as a key, then traverse to "c"
        3. "a" as a key, then traverse to "b.c"
        4. "a" as a key, then "b" as a key, then "c" as a key
        """
        pass

    def __repr__(self) -> str:
        return f'{self.__class__.__name__}(yaml_file={self.yaml_file_path})'
__all__ = ['YamlConfigSettingsSource']