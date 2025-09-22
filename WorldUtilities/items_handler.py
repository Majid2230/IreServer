"""Compatibility wrapper importing the split item handler modules."""
from . import item_handler as _item_handler_module
from .item_handler import *  # noqa: F401,F403

# Re-export helpers that start with an underscore (not pulled in by *)
_ok_base = _item_handler_module._ok_base
