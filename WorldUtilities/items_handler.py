"""Compatibility wrapper exposing item handler helpers under the legacy module name."""
from __future__ import annotations

# Re-export helpers that start with an underscore (they are not pulled in by import *)
_ok_base = _item_handler_module._ok_base
from . import item_handler as _item_handler_module
# Re-export helpers that start with an underscore (they are not pulled in by import *)
_ok_base = _item_handler_module._ok_base
from .item_handler import *  # noqa: F401,F403
from . import item_handler as _item_handler_module
from .item_handler import *  # noqa: F401,F403
_ok_base = _item_handler_module._ok_base

if hasattr(_item_handler_module, "__all__"):
    __all__ = list(_item_handler_module.__all__)
