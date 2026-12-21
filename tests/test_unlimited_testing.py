"""Regression: retired testing flags cannot bypass ordinary limits."""
import os
import unittest
from unittest.mock import patch

from Shop_Handler import budget


class UnlimitedTestingRetired(unittest.TestCase):
    def test_legacy_environment_and_save_flags_have_no_effect(self):
        with patch.dict(os.environ, IRE_SOLO="1", IRE_EDITION_SOLO="1", IRE_TEST_UNLIMITED="1"):
            with patch("time.time", return_value=1_780_272_111):
                normal = budget.balance({})
                self.assertEqual(budget.balance({"journey": {"stock": True}}), normal)
                self.assertNotIn("unlimited", normal)
                self.assertFalse(budget.charge({"journey": {"stock": True}}, budget.LIMIT_CENTS + 1))
