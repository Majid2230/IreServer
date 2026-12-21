"""Regression: the native HP and finisher paths must not be intercepted."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class PracticeRetired(unittest.TestCase):
    def test_native_player_damage_is_not_replaced(self):
        patch = (ROOT / "tools/Patch.cs").read_text()
        self.assertNotIn("PracticeHP.", patch)
        self.assertNotIn("Journey.Title", patch)
        self.assertFalse((ROOT / "expansion/PracticeHP.cs").exists())
        self.assertIn('Arg(Method("PlayerController","OnDamage",1),"CombatView.Evaded"', patch)
        self.assertIn('Method("HP","OnDamage",2)', patch)

    def test_no_visible_developer_controls(self):
        panel = (ROOT / "expansion/JourneyPanel.cs").read_text()
        self.assertNotIn("Developer controls", panel)
        self.assertNotIn("Unlimited HP", panel)
        self.assertNotIn("Unlimited resources", panel)
        self.assertIn("Battle report", panel)
