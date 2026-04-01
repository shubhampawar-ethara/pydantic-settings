import types
from pathlib import Path
from typing import Any, _Final, _GenericAlias, get_origin
_PATH_TYPE_LABELS = {Path.is_dir: 'directory', Path.is_file: 'file', Path.is_mount: 'mount point', Path.is_symlink: 'symlink', Path.is_block_device: 'block device', Path.is_char_device: 'char device', Path.is_fifo: 'FIFO', Path.is_socket: 'socket'}

def path_type_label(p: Path) -> str:
    """
    Find out what sort of thing a path is.
    """
    pass

def _lenient_issubclass(cls: Any, class_or_tuple: Any) -> bool:
    pass
_WithArgsTypes = (_GenericAlias, types.GenericAlias, types.UnionType)
_typing_base: Any = _Final