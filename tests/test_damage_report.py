"""Source contract for reporting actual, rather than nominal, combat damage."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class DamageReport(unittest.TestCase):
    def test_recording_at_native_hp_store(self):
        patch = (ROOT / "tools/Patch.cs").read_text()
        hook = patch[patch.index("var damageStore="):patch.index("// DotAction")]
        self.assertIn("damageStore.Next", hook)
        self.assertLess(hook.index('Link("Journey.Applied")'), hook.index('Link("ForgottenEffects.RecordDamage")'))
        source = (ROOT / "expansion/Journey.cs").read_text()
        entry = source[source.index("public static void Strike("):source.index("public static void Applied(")]
        applied = source[source.index("public static void Applied("):source.index("public static void Carve(")]
        self.assertNotIn("x.taken+=", entry)
        self.assertNotIn("x.total+=", entry)
        self.assertIn("before-Math.Max(0f,target.HP.health)", applied)
        self.assertIn("x.taken+=amount", applied)
        self.assertIn("x.total+=amount", applied)
