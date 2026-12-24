"""Real player packets with controlled elapsed time, reboots and one-time claims."""
from copy import deepcopy
import json
import os
from unittest.mock import patch

from expansion import shop_clock
from Shop_Handler import budget
from test_server import EncryptedBMNet


class BankedClock(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ,IRE_SOLO="1",IRE_EDITION_SOLO="1"))
        self.enterContext(patch.object(shop_clock,"_clock",None))
        self.wall = 1797343200
        self.tick = 7*86400
        self.path = self.save.with_suffix('.clock')
        self.boot()
        self.client = self.create()

    def boot(self, token='1', network=0):
        from player_db import _AtomicFile
        shop_clock._clock=shop_clock.Elapsed(self.path,_AtomicFile.write,
            lambda: self.tick*1000,token,network*1000,lambda: self.wall*1000)

    def player(self):
        return self.db.get_player('guest-A')

    def funds(self):
        return budget.balance(self.player())['remaining_cents']

    def test_ten_days_closed_and_no_reinstall_windfall(self):
        self.assertEqual(self.funds(),4000)
        self.tick+=86400*9
        self.wall+=86400*900
        for _ in range(3):
            self.boot()
            self.db._load()
            self.login('guest-A')
            self.assertEqual(self.funds(),40000)
        for _ in range(4):
            self.send(self.client,80803,index=125160)
        self.assertEqual(self.funds(),4)
        self.assert_rejected(self.client,80803,901,index=125105)
        self.assertEqual(self.player()['gem_gift_70'],0)

    def test_calendar_wall_edits_do_not_trigger_offers_or_attendance(self):
        self.send(self.client,80803,index=128650)
        self.send(self.client,80803,index=125100)
        self.send(self.client,80803,index=126300)
        self.send(self.client,82301)
        saved=deepcopy(self.player())
        for delta in (365,1,-1,200,-333,0):
            self.wall+=delta*86400
            with patch('time.time',return_value=self.wall):
                self.boot()
                self.db._load()
                c,_=self.login('guest-A')
                self.assert_rejected(c,80803,907,index=128650)
                self.assertEqual(self.send(c,82507)['freebuy_remind_sec'],86400)
                self.assertEqual(self.send(c,82301)['remaind_sec'],3600)
                for field in ('currency','virtual_shop','subscriptions','calendar','blackmarket'):
                    self.assertEqual(self.player()[field],saved[field],field)
        self.tick+=86400
        self.assertEqual(self.funds(),6502)
        self.send(c,80803,index=128650)

    def test_sleep_and_offline_reboot_preserve_the_remainder(self):
        self.tick+=80000
        self.assertEqual(self.funds(),4000)
        self.wall+=100*86400
        self.tick=6399
        self.boot("2")
        self.assertEqual(self.funds(),4000)
        self.assertEqual(budget.balance(self.player())["seconds_left"],1)
        self.tick+=1
        self.assertEqual(self.funds(),8000)
        self.boot("2")
        self.assertEqual(self.funds(),8000)
        self.tick=3
        self.boot("3")
        self.assertEqual(self.funds(),8000)

    def test_reboot_with_two_system_samples_only_counts_time_once(self):
        net=self.wall
        self.boot(network=net)
        self.tick+=86400
        self.assertEqual(self.funds(),8000)
        self.wall+=86400*500
        self.tick=12
        self.boot("2")
        self.assertEqual(self.funds(),8000)
        for _ in range(3):
            self.boot("2",net+4*86400)
            self.assertEqual(self.funds(),20000)
        self.boot("2",net-20*86400)
        self.assertEqual(self.funds(),20000)

    def test_first_network_sample_never_compares_to_user_date(self):
        self.wall+=86400*900
        self.tick+=900
        self.boot(network=self.wall)
        self.assertEqual(self.funds(),4000)
        self.boot(network=self.wall)
        self.assertEqual(self.funds(),4000)

    def test_old_gift_replay_and_new_gems_use_independent_claims(self):
        from expansion.campaign_repair import receipt_path
        receipt = receipt_path(self.db,'guest-A')
        for old in ({'new':True},{'amber':6,'rift_access':3}):
            with self.subTest(old=old):
                receipt.write_text(json.dumps(old))
                with self.db.packet():
                    p=self.player()
                    p['campaign_repair_69']=old.copy()
                    p.pop('gem_gift_70')
                    p.pop('virtual_shop',None)
                    p['quests']['cleared_map']['20001:6']=True
                before=self.save.read_bytes()
                start=self.player()['currency']['gem']
                for _ in range(3):
                    self.login('guest-A')
                    self.db._load()
                    self.assertEqual(self.player()['currency']['gem'],start+1000)
                    self.assertEqual(self.player()['campaign_repair_69'],old)
                    self.assertTrue(self.player()['quests']['cleared_map']['20001:6'])
                    self.assertEqual(self.player()['gem_gift_70'],1000)
                    self.assertEqual(self.funds(),4000)
                self.save.write_bytes(before)
                self.db._load()
                self.login('guest-A')
                self.assertEqual(self.player()['currency']['gem'],start)
                self.assertEqual(self.player()['gem_gift_70'],1000)

    def test_legacy_window_is_charged_once_on_entry(self):
        with self.db.packet():
            self.player()['virtual_shop']=dict(reset_at=self.wall+20,spent_cents=1999)
        self.wall+=500*86400
        self.login('guest-A')
        self.assertEqual(self.funds(),2001)
        self.tick+=86400
        self.login('guest-A')
        self.assertEqual(self.funds(),6001)
        self.db._load()
        self.login('guest-A')
        self.assertEqual(self.funds(),6001)
