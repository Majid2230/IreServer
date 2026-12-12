"""Headless tests of the Mac viewer's optional touch shortcuts."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "android_x86"))
import display


def press(x, y):
    return [x * 32767 // 799, y * 32767 // 599, True, 0]


UP = [0, 0, False, 0]


class CombatKeys(unittest.TestCase):
    def setUp(self):
        self.pad = display.ViewerControls()

    def tap(self, name, char=""):
        self.pad.key(name, True, char)
        self.pad.key(name, False)

    def test_typing_is_default_and_tab_does_not_reach_android(self):
        self.assertFalse(self.pad.combat)
        for key in ("A", "s", "D", "f", "q", "w", "e", "9", "Return", "space"):
            self.tap(key, key)
        self.assertEqual(self.pad.drain(), [*"AsDfqwe9", "Return", "space"])
        self.tap("Tab")
        self.assertTrue(self.pad.combat)
        self.tap("ISO_Left_Tab")
        self.assertFalse(self.pad.combat)
        self.tap("a", "A")
        self.assertEqual(self.pad.drain(), ["A"])

    def test_aker_and_campaign_button_centers(self):
        self.tap("Tab")
        for key, x, y in (("a", 735, 484), ("s", 620, 537), ("d", 729, 376),
                          ("f", 624, 428), ("q", 500, 540), ("w", 520, 449), ("e", 729, 272)):
            with self.subTest(key=key):
                self.pad.key(key.upper(), True, key.upper())
                self.assertEqual(self.pad.drain(), [press(x, y)])
                self.pad.key(key, False)
                self.assertEqual(self.pad.drain(), [UP])

    def test_no_repeat_for_tab_or_combat_even_with_paired_tk_events(self):
        for key in ("Tab", "f"):
            self.pad.key(key, True)
            self.pad.key(key, True)
            self.pad.key(key, False, timestamp=12)
            self.pad.key(key, True, timestamp=12)
        self.assertTrue(self.pad.combat)
        self.assertEqual(self.pad.drain(), [press(624, 428)])
        self.pad.key("F", True)
        self.assertEqual(self.pad.drain(), [])
        # Fast distinct taps in a single frame still reach the game.
        self.pad.key("f", False, timestamp=20)
        self.pad.key("f", True, timestamp=21)
        self.pad.key("F", False, timestamp=22)
        self.assertEqual(self.pad.drain(), [UP, press(624, 428), UP])

    def test_mac_shortcuts_do_not_consume_a_potion_or_leave_guard_held(self):
        self.tap("Tab")
        for modifier in (0x04, 0x08):
            self.pad.key("w", True, state=modifier)
            self.pad.key("w", False, state=modifier)
            self.pad.key("F", True, state=0x02)
            self.pad.key("f", False, state=modifier)
            self.assertEqual(self.pad.drain(), [press(624, 428), UP])

    def test_switch_button_while_holding_previous_then_toggle_off(self):
        self.tap("Tab")
        self.pad.key("f", True)
        self.pad.key("d", True)
        self.pad.key("f", False)
        self.assertEqual(self.pad.drain(), [press(624, 428), UP, press(729, 376)])
        self.tap("Tab")
        self.pad.key("D", True)  # repeat of the key still down at mode change
        self.pad.key("D", False)
        self.assertEqual(self.pad.drain(), [UP])
        self.tap("d")
        self.assertEqual(self.pad.drain(), ["d"])

    def test_mouse_drag_and_combat_key_do_not_take_over_each_other(self):
        self.tap("Tab")
        self.pad.pointer(11, 12, True)
        self.pad.key("a", True)
        self.pad.pointer(12, 13, None)
        self.pad.pointer(14, 15, None)
        self.pad.key("A", False)
        self.pad.pointer(14, 15, False)
        self.assertEqual(self.pad.drain(), [[11, 12, True, 0], [14, 15, None, 0], UP])
        self.pad.key("e", True)
        for down in (True, None, False):
            self.pad.pointer(10, 20, down)
        self.assertEqual(self.pad.drain(), [press(729, 272)])
        self.pad.key("e", False)
        self.assertEqual(self.pad.drain(), [UP])

    def test_unfocus_clears_both_contacts_and_held_keys(self):
        self.tap("Tab")
        self.pad.key("Up", True)
        self.pad.key("f", True)
        self.pad.unfocus()
        self.pad.unfocus()
        events = self.pad.drain()
        self.assertEqual(events, [*display.joystick(set(), {"Up"}), press(624, 428),
                                  *display.joystick({"Up"}, set()), UP])
        self.assertEqual(self.pad.held, set())
        self.tap("F")
        self.assertEqual(self.pad.drain(), [press(624, 428), UP])
        self.pad.pointer(10, 20, True)
        self.pad.unfocus()
        self.pad.pointer(20, 30, None)
        self.pad.pointer(20, 30, False)
        self.assertEqual(self.pad.drain(), [[10, 20, True, 0], UP])

    def test_unchanged_guest_protocol_keeps_the_stick_down_through_a_combo(self):
        self.tap("Tab")
        self.pad.key("Right", True)
        self.tap("a")
        self.tap("s")
        self.pad.key("Right", False)
        active = {}
        with patch.object(display, "qmp") as send, patch.object(display.time, "sleep"):
            for event in self.pad.drain():
                display.send_input(None, event, active)
        self.assertEqual(active, {})
        commands = [cmd for call in send.call_args_list for cmd in call.kwargs["events"]]
        self.assertEqual([cmd["data"]["down"] for cmd in commands if cmd["type"] == "btn"], [True, False])
        contacts = [cmd["data"] for cmd in commands if cmd["type"] == "mtt"]
        self.assertEqual([(c["slot"], c["type"]) for c in contacts if c["type"] in ("begin", "end")],
                         [(1, "begin"), (0, "begin"), (0, "end"), (0, "begin"), (0, "end"), (1, "end")])
