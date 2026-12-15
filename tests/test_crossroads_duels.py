"""Android board, saved turns, daily limits and real Mail claim packets."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import os
from unittest.mock import patch

from crypto_utils import aes_encode_urlsafe
from expansion import gear, books
from test_server import EncryptedBMNet

DAY = 86400
MONDAY = (2980*7-3)*DAY
COIN = 96210
# Screen positions, including repeated hits and waits. These paths play from
# the entrance through both objectives on each field. No edited run states.
ROUTES = (
    ((9,0,1,2,3,4,5,14,15,24,25,23,22,24,25,16,7,8),
     (19,28,37,38,39,40,41,32,23,24,25,23,22,24,25,34,43,44)),
    ((27,18,9,0,1,1,2,3,12,21,20,21,30,39,40,41,32,33,24,25,25,25,25,16,7,8),
     (9,0,1,2,3,12,21,30,39,40,41,42,33,24,25,25,25,25,26,35,44)),
    ((19,20,29,38,39,40,41,42,33,24,25,25,25,15,6,5,4,3,2,3,4,5,6,7,8),
     (19,20,29,38,39,40,41,42,33,24,25,25,25,25,26,35,44)),
)
SWORD_WIN = (2,0,3,0,3,2,0)


class SoloBoard(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1", IRE_EDITION_SOLO="1"))
        self.now = self.enterContext(patch("time.time", return_value=MONDAY))
        self.c = self.create()
        self.seq = 0

    def player(self):
        return self.db.get_player("guest-A")

    def tap(self, button=-1, seq=None, expected=200):
        current = self.seq if seq is None else seq
        packet = dict(profile="guest-A", seq=current, tap=button)
        outer = json.dumps(dict(pid=91525,packet=json.dumps(packet))).encode()
        result = self.c.post("/patch/", data={"payload":aes_encode_urlsafe(outer)})
        self.assertEqual(result.status_code, expected, result.get_data(as_text=True))
        if expected != 200:
            return
        fields = result.get_data(as_text=True).split("|")
        self.assertEqual(len(fields),14)
        if current == self.seq and button != -1:
            self.seq += 1
        self.assertEqual(int(fields[0]), self.seq)
        return fields

    def resume(self):
        before = self.tap()
        vars(self.db).update(vars(type(self.db)(str(self.save))))
        self.c,_ = self.login("guest-A")
        self.assertEqual(self.tap(),before)

    def finish(self, button):
        seq = self.seq
        after = self.tap(button)
        before = self.save.read_bytes()
        self.assertEqual(self.tap(button,seq),after)
        self.assertEqual(self.save.read_bytes(),before)
        return after

    def inbox(self):
        letters = self.send(self.c,80701)["post_list"]
        self.assertEqual(len({m["post_sn"] for m in letters}),len(letters))
        return letters

    def win(self,light=False,resume=False):
        self.assertEqual(self.tap(3)[1],"2")
        moves = SWORD_WIN + ((2,) if light else ())
        for turn,button in enumerate(moves[:-1]):
            self.assertEqual(self.tap(button)[1],"2")
            if turn==1 and resume:
                self.resume()
        self.assertIn("Victory",self.finish(moves[-1])[4])

    def test_claim_coin_once_with_pending_starter_mail_and_relogin(self):
        starters = self.inbox()
        self.assertEqual(len(starters),2)
        self.tap(2)
        self.win(resume=True)
        self.resume()
        letter, = [m for m in self.inbox() if m["attach_item_index"] == COIN]
        self.assertEqual((letter["attach_type"],letter["attach_item_count"]),(4,5))
        sn = letter["post_sn"]
        got = self.send(self.c,80703,sn_list=[sn,sn])
        slot, = got["item_list"]
        self.assertEqual((slot["item_index"],slot["get_item_count"]),(COIN,5))
        self.assertEqual(got["post_list"],starters)
        self.resume()
        self.assertEqual(self.send(self.c,80703,sn_list=[sn])["item_list"],[])
        self.assertEqual(self.inbox(),starters)
        self.assertEqual(sum(i["item_count"] for i in self.inventory(self.c).values()
                             if i["item_index"]==COIN),5)

    def test_no_lost_starter_mail_if_board_is_played_first(self):
        self.tap(2)
        self.win()
        self.assertCountEqual([m["attach_item_index"] for m in self.inbox()], [56350,61350,COIN])

    def test_simultaneous_finishing_requests_settle_one_lobby_result(self):
        self.tap(2)
        self.tap(3)
        for move in SWORD_WIN[:-1]:
            self.tap(move)
        packet = dict(profile="guest-A",seq=self.seq,tap=SWORD_WIN[-1])
        encoded = aes_encode_urlsafe(json.dumps(dict(pid=91525,packet=packet)).encode())
        def submit(_):
            client = self.server.app.test_client()
            result = client.post("/patch/", data={"payload":encoded})
            self.assertEqual(result.status_code,200)
            return result.get_data(as_text=True)
        with ThreadPoolExecutor(max_workers=4) as group:
            results = list(group.map(submit,range(4)))
        self.assertEqual(len(set(results)),1)
        self.seq += 1
        self.assertEqual(results[0].split("|"),self.tap())
        self.resume()
        self.assertEqual(self.player()["arena"]["remaining"],45)
        coins = [m for m in self.inbox() if m["attach_item_index"]==COIN]
        self.assertEqual([m["attach_item_count"] for m in coins],[5])

    def test_arena_loss_partial_final_win_and_daily_cap_across_practice_and_kit(self):
        def coin_posts():
            return [m["attach_item_count"] for m in self.inbox() if m["attach_item_index"]==COIN]
        self.tap(2)
        self.tap(2)  # Practice
        self.win()
        self.tap(2)
        self.tap(3)
        self.tap(4)
        self.finish(1)  # Confirm forfeit
        self.assertEqual(coin_posts(),[])
        self.assertFalse(self.player()["crossroads"].get("rivals"))
        self.tap(3)
        for _ in range(5):
            self.tap(0)
        self.assertIn("Defeat",self.finish(0)[4])
        self.assertEqual(coin_posts(),[1])
        for _ in range(9):
            self.win()
        self.tap(1)
        self.win(light=True)
        self.win(light=True)
        self.assertEqual(coin_posts(),[1]+[5]*9+[4])
        self.assertEqual(self.player()["crossroads"]["rivals"],{"0":7})
        self.resume()
        self.assertEqual(self.player()["arena"]["remaining"],0)
        self.now.return_value += DAY
        self.win(light=True)
        self.assertEqual(sum(coin_posts()),55)
        self.assertEqual(self.player()["arena"]["remaining"],45)

    def route(self,k,exit_index,resume=False):
        self.tap(0)
        self.assertEqual(self.tap(k)[1],"1")
        path=ROUTES[k][exit_index]
        for n,cell in enumerate(path[:-1]):
            self.assertEqual(self.tap(100+cell)[1],"1")
            if resume and n==4:
                self.resume()
        self.assertEqual(self.finish(100+path[-1])[1],"0")

    def contract_progress(self):
        return next(r for r in self.send(self.c,80901)['achievement_list'] if r['index']==books.CONTRACT)['current_complete_count']

    def earn_bridge_and_scout(self):
        self.now.return_value=MONDAY+DAY*7-1800
        self.db.set_currency('guest-A',bone=5000)
        with self.db.packet():
            self.player()['quests']['cleared_map'].update({"20063:5":True, "20032:1":True})
        self.inbox()
        for stage in range(1,6):
            self.send(self.c,83103,despair_index=270000+stage,despair_lev=1)
            self.send(self.c,83105,despair_index=270000+stage,despair_level=1,clear_rank=3)
        self.route(0,0)
        self.assertEqual(self.contract_progress(),2)
        self.now.return_value+=3600

    def check_rollover(self,scout):
        self.earn_bridge_and_scout()
        if scout:self.route(0,0)
        self.assertEqual(self.contract_progress(),int(scout))
        keys=[m for m in self.inbox() if m['attach_item_index']==97400]
        self.assertEqual(len(keys),1)
        req=[keys[0]['post_sn']]
        self.assertEqual(self.send(self.c,80703,sn_list=req)['item_list'][0]['get_item_count'],1)
        self.assertEqual(self.send(self.c,80703,sn_list=req)['item_list'],[])

    def test_award_when_first_event_is_scout(self):
        self.check_rollover(True)

    def test_award_when_first_event_is_book(self):
        self.check_rollover(False)

    def test_both_exits_all_routes_weekly_bonus_daily_limits_and_mail(self):
        # Generated expansion material IDs are required to claim attachments.
        from WorldUtilities.item_handler import _item_master
        if not _item_master(gear.mats(4)[0]):
            self.skipTest("Generate expansion catalogs to test mail attachments")
        self.inbox()
        self.send(self.c,80703)
        with self.db.packet():
            self.player()["quests"]["cleared_map"].update({"20035:6":True,"20063:6":True})
        expected = Counter()
        for k in range(3):
            upper,lower=gear.mats(k+4)
            self.route(k,0,resume=True)
            self.route(k,1)
            self.route(k,0)
            expected[upper]=2
            expected[lower]=1
        self.assertEqual(self.player()["crossroads"]["badges"],{"0":True,"1":True,"2":True})
        self.assertEqual(len(self.inbox()),6)
        self.now.return_value += DAY
        self.route(0,0)
        expected[gear.mats(4)[0]]+=1
        self.now.return_value += 6*DAY
        self.route(0,0)
        expected[gear.mats(4)[0]]+=2
        self.resume()
        items = self.send(self.c,80703)["item_list"]
        self.assertEqual({i["item_index"]:i["get_item_count"] for i in items},expected)
        self.assertEqual(self.send(self.c,80703)["item_list"],[])

    def test_locked_route_bad_action_and_retreat_never_grant_materials(self):
        starters = self.inbox()
        self.tap(0)
        self.assertIn("Clear",self.tap(0)[4])
        self.tap(144,expected=400)
        self.tap(False,expected=400)
        with self.db.packet():
            self.player()["quests"]["cleared_map"]["20063:5"] = True
        self.tap(0)
        self.assertEqual(self.tap(144)[9],"18")  # Cannot jump across the field.
        self.tap(1)
        self.finish(1)
        self.assertEqual(self.inbox(),starters)
        self.assertNotIn("earn",self.player()["crossroads"])
