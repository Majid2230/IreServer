"""Play Outer Court through real controls. The only submitted result is a recording."""
from copy import deepcopy
import json
import os
import unittest
from unittest.mock import patch

from crypto_utils import aes_encode_urlsafe
from expansion import crossroads, frontier as f, gear
from test_server import EncryptedBMNet

DAY = 86400
MONDAY = (2980*7-3)*DAY
COIN = 96210


def strategy(r):
    # Collect both seals first. Close the distance and attack while moving.
    if r.marks != 3:
        i = int(bool(r.marks & 1))
        x,y = (-260,245)[i], (182,-182)[(i+r.room)%2]
    else:
        x,y = r.u,r.v
    dx = 1 if x-r.x>14 else -1 if x-r.x< -14 else 0
    dy = 1 if y-r.y>14 else -1 if y-r.y< -14 else 0
    direction = next(i for i in range(9) if (f.DX[i],f.DY[i])==(dx,dy))
    if r.wind==1 and r.dodge<=1:
        # Dodge into the sweep at contact to counter.
        if r.shape==1:
            direction = 1 if r.x<r.u else 5
        return 32+direction
    if r.lock<=1 and f.near(r.x,r.y,r.u,r.v,130):
        return 48+direction  # Plant, then recall.
    if f.near(r.x,r.y,r.u,r.v,f.REACH[r.cls]):
        return 16+direction
    return direction


def recording(fields, lose=False, delay=0):
    r=f.Round(*map(int,fields[7].split(',')[:5]))
    actions=[]
    while not r.result():
        b=0 if lose or r.t<delay else strategy(r)
        actions.append(f.CODES[b])
        r.tick(b)
    return r,''.join(actions)


class FrontierCircuit(unittest.TestCase):
    def setUp(self):
        self.p=dict(quests=dict(cleared_map={"20035:6":True,"20063:6":True}))
        self.s=self.p.setdefault("crossroads",dict(seq=0,page="home"))
        self.now=MONDAY
        self.press(200)

    def press(self,tap,moves=None):
        request=dict(tap=tap,seq=self.s['seq'],moves=moves)
        fields=crossroads.request_board(self.p, request, self.now).split('|')
        self.assertEqual(len(fields),14)
        if tap==220:
            after=deepcopy(self.p)
            self.assertEqual(crossroads.request_board(self.p, request, self.now).split('|'),fields)
            self.assertEqual(self.p,after)
        return fields

    def round(self,fields,lose=False,delay=0):
        self.assertEqual(fields[1],"3")
        r,moves=recording(fields,lose,delay)
        self.assertEqual(r.result(),-1 if lose else 1,(r.cls,r.op,r.room))
        if not lose:
            self.assertEqual(r.marks,3)
        return self.press(220,moves),r

    def posts(self,item):
        return [i["item_count"] for m in self.p.get("posts",[]) for i in m["items"]
                if i["item_index"]==item]

    def test_every_rival_finale_and_room_with_every_starter_class(self):
        # One low-grade equipped weapon. No armor, assists, or late gear.
        for cls,kind in enumerate(f.CLASSES):
            index=next(i for i,(k,g,_) in f.equipment().items() if k==kind and g<=5)
            self.p["inventory"]=[dict(item_index=index,item_state=1,item_count=1)]
            self.assertEqual(f.loadout(self.p),(cls,0,112 if cls==6 else 100))
            self.press(1)
            if cls==0:
                self.press(3)
                self.assertEqual(self.s["page"],"ring")
            for op in range(8):
                self.assertEqual(f.finale(self.s), cls>0 or op==7)
                _,r=self.round(self.press(3 if op==7 else 2))
                self.assertEqual((r.op,r.cls,r.boost),(op,cls,0))
                self.assertEqual(self.s["live_wins"][str(op)],cls+1)
                if op<7:
                    self.press(0)
            self.press(4)
            self.press(0)
            for route in range(3):
                fields=self.press(route)
                for room in range(3):
                    fields,r=self.round(fields)
                    self.assertEqual((r.op,r.room,r.cls),(route+8,room,cls))
                    if room<2:
                        self.assertEqual(self.s["live_wins"].get(str(route+8),0),cls)
                self.assertEqual(self.s["live_wins"][str(route+8)],cls+1)
            self.press(4)
        self.assertEqual(self.s["classes"],list(range(7)))
        self.assertEqual(self.s["week_wins"],list(range(11)))
        self.assertEqual(sum(self.posts(COIN)),50)

    def test_clean_expedition_three_rooms_one_credit_and_shared_daily_limit(self):
        self.press(0)
        # Delay departure to avoid the flood on the second and third rooms.
        for run in range(3):
            if run==1:
                self.press(3)  # Switch to shreds, sharing the same daily limit.
            fields=self.press(0)
            for room,delay in enumerate((0,27,27)):
                fields,r=self.round(fields,delay=delay)
                self.assertEqual(r.hit,0)
                if room<2:
                    self.assertEqual(self.s.get("flawless",0),run)
            self.assertEqual(self.s["flawless"],run+1)
            self.assertEqual(self.s["counters"],run+1)
        splinter,shred=gear.mats(4)
        self.assertEqual(self.posts(splinter),[2])
        self.assertEqual(self.posts(shred),[1])
        self.assertEqual(self.s["earn"]["0"]["qty"],3)
        self.now+=DAY
        fields=self.press(0)
        for _ in range(3):
            fields,r=self.round(fields)
        self.assertEqual(self.posts(shred),[1,1])
        self.assertEqual(self.s["flawless"],3)  # Hits from earlier rooms persist.

    def test_trial_retreat_loss_and_partial_final_award(self):
        self.press(1)
        self.press(1)  # Practice
        self.round(self.press(2))
        self.round(self.press(2),lose=True)
        self.press(1)
        self.press(2)
        self.press(1)  # Retreat
        self.assertNotIn("live_wins",self.s)
        self.assertNotIn("flawless",self.s)
        self.assertNotIn("counters",self.s)
        self.assertFalse(self.posts(COIN))
        self.round(self.press(2),lose=True)
        self.assertEqual(self.posts(COIN),[1])
        for _ in range(11):
            self.round(self.press(2))
        self.assertEqual(self.posts(COIN),[1]+[5]*9+[4])
        self.assertEqual(self.p["arena"]["remaining"],0)
        self.now+=DAY
        self.round(self.press(2))
        self.assertEqual(sum(self.posts(COIN)),55)

    def test_equipment_is_frozen_and_only_valid_complete_recordings_advance(self):
        self.press(1)
        fields=self.press(2)
        r,moves=recording(fields)
        self.assertEqual(r.result(),1)
        self.p["inventory"]=[dict(item_index=30030,item_state=1,item_count=1)]
        self.assertNotEqual(f.loadout(self.p),(r.cls,r.boost,100))
        self.assertEqual(self.press(-1)[7],fields[7])
        for bad in (None, [], 42, "", "?", f.CODES[9], "A"*1501, moves[:-1], moves+"A"):
            before=deepcopy(self.p)
            with self.assertRaises(ValueError):
                self.press(220,bad)
            self.assertEqual(self.p,before)
        self.press(220,moves)
        self.assertEqual(self.s["classes"],[r.cls])
        self.assertEqual(self.posts(COIN),[5])


class FrontierWire(EncryptedBMNet):
    def test_real_mail_and_reconnect_around_finishing_packet(self):
        self.enterContext(patch.dict(os.environ,IRE_SOLO="1",IRE_EDITION_SOLO="1"))
        self.enterContext(patch("time.time",return_value=MONDAY))
        c=self.create()
        def board(seq,tap,moves=None,expected=200):
            packet=dict(profile="guest-A",seq=seq,tap=tap,moves=moves)
            raw=json.dumps(dict(pid=91525,packet=json.dumps(packet))).encode()
            result=c.post("/patch/",data={"payload":aes_encode_urlsafe(raw)})
            self.assertEqual(result.status_code,expected)
            return result.get_data(as_text=True).split("|")
        board(0,200)
        board(1,1)
        fields=board(2,2)
        r,moves=recording(fields)
        self.assertEqual(r.result(),1)
        self.db._load()
        c,_=self.login("guest-A")
        self.assertEqual(board(3,-1),fields)
        board(3,220,moves[:-1],400)
        self.assertEqual(board(3,-1),fields)
        completed=board(3,220,moves)
        self.db._load()
        c,_=self.login("guest-A")
        self.assertEqual(board(3,220,moves),completed)
        coin,=[m for m in self.send(c,80701)["post_list"] if m["attach_item_index"]==COIN]
        claim=dict(sn_list=[coin["post_sn"]])
        item,=self.send(c,80703,**claim)["item_list"]
        self.assertEqual((item["item_index"],item["get_item_count"]),(COIN,5))
        self.assertEqual(self.send(c,80703,**claim)["item_list"],[])


class StationaryGuard(unittest.TestCase):
    def test_learning_rivals_require_more_than_holding_attack(self):
        for op in range(8):
            for cls in range(7):
                r=f.Round(op,0,cls,8,142)
                while not r.result():
                    r.tick(16)
                self.assertEqual(r.result(),1 if op==0 else -1,(op,cls))
