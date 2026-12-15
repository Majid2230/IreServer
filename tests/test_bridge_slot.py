"""Check the signed client's exchange contract using a disposable solo profile."""
import os
from unittest.mock import patch
from test_server import EncryptedBMNet


class DespairExchange(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1", IRE_EDITION_SOLO="1"))
        self.enterContext(patch("time.time", return_value=1780000000))
        self.c = self.create()
        with self.db.packet():
            self.sn = self.db.get_player('guest-A')['character_sn']

    def tap(self, action=-1, revision=0, balance=300, status=200, **override):
        packet = dict(profile='guest-A', character=self.sn, action=action, revision=revision, balance=balance)
        packet.update(override)
        res = self.c.post('/patch/', json=dict(pid=91546, packet=packet))
        self.assertEqual(res.status_code,status,res.data)
        if status == 200:
            fields = res.get_data(as_text=True).split('|')
            self.assertEqual(len(fields),8)
            self.assertEqual(fields[0],'46')
            return tuple(map(int, fields[1:7]))

    def test_read_purchase_replay_equip_and_reload(self):
        self.assertEqual(self.tap(),(0,0,0,0,0,0))
        self.tap(character=self.sn+1,status=400)
        for invalid in (18, -2, None, True, "0"):
            self.tap(invalid,status=400)
        self.send(self.c,83101)
        with self.db.packet():
            st = self.db.get_player('guest-A')['despair']
            st.update(league=6, fragments=300, bridge_weekly=dict(week=(1780000000//86400+3)//7,
                milestones=[10,30], seals=True, packages={'6':[5,15]}))
        self.assertEqual(self.tap(6),(1,100,32,6,37,5))
        self.assertEqual(self.tap(0),(1,100,32,6,37,5))
        self.assertEqual(self.tap(10,1,100),(1,100,32,6,37,5))
        self.assertEqual(self.tap(9,1,100),(2,100,32,0,37,5))
        result=self.tap(0,2,100)
        self.assertEqual(result[:2],(3,0))
        self.assertTrue(result[2] & 32 and result[3] != 6)
        self.db._load()
        self.assertEqual(self.tap(0,2,100),result)
        self.assertEqual(self.tap(15,3,0)[3],6)
