"""Exercise the keyboard mapping all the way down to the guest contacts."""
from pathlib import Path
import sys, unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts/android_x86"))
import display

class MacKeyboard(unittest.TestCase):
    def setUp(self):
        self.c=display.ViewerControls(wasd=True)
        self.c.combat=True
    def tap(self,key):
        self.c.key(key,True)
        self.c.key(key,False)
        return self.c.drain()
    def test_buttons(self):
        for key,x,y in [('j',735,484),('i',620,537),('l',729,376),('o',624,428),('semicolon',500,540),(';',500,540),('h',520,449),('u',729,272)]:
            with self.subTest(key=key):
                self.assertEqual(self.tap(key),[[x*32767//799,y*32767//599,True,0],[0,0,False,0]])
    def test_walk(self):
        for key,arrow in zip("wasd",["Up","Left","Down","Right"]):
            self.assertEqual(self.tap(key),display.joystick(set(),{arrow})+display.joystick({arrow},set()))
    def test_circle_and_guard(self):
        self.c.key("W",True)
        self.c.key("a",True)
        self.c.key("o",True)
        self.c.key("o",True)
        v=self.c.drain()
        self.assertEqual([e[3] for e in v],[1,1,1,0])
        self.assertLess(v[2][0],v[0][0])
        self.assertLess(v[2][1],v[0][1])
        self.c.key("a",False)
        self.assertEqual([v[3] for v in self.c.drain()],[1])
        self.c.unfocus()
        self.assertEqual(set((x[2],x[3]) for x in self.c.drain()),{(False,0),(False,1)})
    def test_toggle_typing(self):
        self.c.key("w",True)
        self.c.key("j",True)
        self.c.drain()
        self.assertEqual(sorted(x[3] for x in self.tap("Tab")),[0,1])
        self.assertFalse(self.c.combat)
        self.c.key("w",False)
        self.c.key("j",False)
        for letter in "wasdijolhu":
            self.assertEqual(self.tap(letter),[letter])
        self.assertEqual(self.tap("semicolon"),[])
    def test_arrow_alias(self):
        self.c.key("Up",True)
        self.c.key("w",True)
        self.c.key("Up",False)
        self.assertEqual(self.c.drain(),display.joystick(set(),{"Up"}))
        self.c.key("w",False)
        self.assertEqual(self.c.drain(),display.joystick({"Up"},set()))
    def test_no_potion_on_meta_or_w(self):
        self.c.key("h",True,state=0x08)
        self.c.key("h",False)
        self.assertEqual(self.c.drain(),[])
        self.assertTrue(all(v[3]==1 for v in self.tap("w")))

class AndroidSize(unittest.TestCase):
    def test_only_clear_old_guest_size(self):
        import solo_device as guest, graphics
        from unittest.mock import patch,call
        with patch.object(graphics,'WIDTH',800),patch.object(graphics,'HEIGHT',600):
            with patch.object(guest.device,'adb',side_effect=['Physical size: 800x600\nOverride size: 400x300','Override density: 92','','']) as call_adb:
                guest.restore_display()
                self.assertEqual(call_adb.call_args_list[-2:],[call('shell','wm','size','reset'),call('shell','wm','density','reset')])
            with patch.object(guest.device,'adb',side_effect=['Override size: 640x480','Override density: 92']) as call_adb:
                guest.restore_display()
                self.assertEqual(call_adb.call_count,2)
