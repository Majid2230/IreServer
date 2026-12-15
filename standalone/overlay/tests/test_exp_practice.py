"""Player-facing release assembly inputs must have no practice or private item hooks."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ReleaseControls(unittest.TestCase):
    def test_no_pause_or_title_test_hooks(self):
        for name in ("PracticeHP.cs", "EclipsePanel.cs"):
            self.assertFalse((ROOT / "expansion"/ name).exists())
        sources = [*list((ROOT / "expansion").glob("*.cs")), ROOT / "tools/Patch.cs"]
        for source in sources:
            text = source.read_text()
            for marker in ("PracticeHP", "TestKatana", "TestBlade", "Journey.Title", "EclipsePanel",
                           "Unlimited HP", "Unlimited resources", "ire.solo.practice.hp", "Developer controls"):
                self.assertNotIn(marker, text, source)

    def test_no_server_side_resource_switches(self):
        from expansion import journey
        for helper in ("issue", "snapshot", "replenish", "refill_slots", "reclaim"):
            self.assertFalse(hasattr(journey, helper))
        self.assertFalse((ROOT / "admin_handler.py").exists())
        self.assertNotIn("IRE_TEST_UNLIMITED", (ROOT / "Shop_Handler/budget.py").read_text())
