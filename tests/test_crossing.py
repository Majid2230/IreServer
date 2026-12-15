"""Replay legal taps on the expedition maps and the ten-floor solo Bridge."""
import json
import os
import unittest
from unittest.mock import patch

from expansion import crossroads as board, gear, rifts
from test_server import EncryptedBMNet

NOW = 1780000000
DAY = 86400

# Destinations in the client's 9x5 grid, including waits and repeated attacks.
# Each pair here is upper splinter exit, then lower shred exit.
NORTH = (16, 7, 8)
SOUTH = (26, 35, 44)
FERRYMAN = (24, 25, 23, 22, 24, 25)
SCOUT = (9, 0, 1, 2, 3, 4, 5, 14, 15) + FERRYMAN
BELL = (19, 28, 37, 38, 39, 40, 41, 32, 23) + FERRYMAN
CHOIR = (9, 0, 1, 2, 3, 12, 21, 30, 39, 40, 41, 42, 33, 24, 25, 25, 25, 25)
SINGLE = (
    (BELL + NORTH, BELL + (34, 43, 44)),
    (CHOIR + NORTH, CHOIR + SOUTH),
    ((9, 0, 1, 2, 3, 4, 5, 6, 15, 24, 25, 25, 25, 15, 6, 7, 8),
     (19, 20, 29, 38, 39, 40, 41, 42, 33, 24, 25, 25, 25, 25) + SOUTH),
)
OPTIONAL = (
    (SCOUT + NORTH, SCOUT + (34, 43, 44)),
    ((9, 0, 1, 2, 3, 12, 3, 12, 21, 30, 29, 30, 39, 40, 41, 32, 23, 24, 25, 25, 25, 24, 25) + NORTH,
     (9, 0, 1, 2, 3, 12, 21, 30, 39, 40, 41, 42, 33, 24, 25, 25, 23, 24, 25, 25) + SOUTH),
    ((19, 20, 29, 38, 39, 40, 41, 42, 33, 24, 25, 25, 25, 15, 6, 5, 4, 3, 2, 3, 4, 5, 6, 7, 8),
     (19, 20, 29, 38, 39, 40, 31, 22, 13, 4, 3, 2, 3, 4, 5, 6, 15, 24, 25, 25, 25, 25) + SOUTH),
)
FLOORS = (
    (19, 20, 21, 22, 22, 23, 24, 25, 26),
    (19, 10, 11, 12, 13, 14, 23, 24, 24, 25, 26),
    (19, 19, 20, 21, 22, 23, 23, 24, 25, 26),
    (19, 20, 21, 22, 22, 23, 24, 25, 26),
    (19, 10, 11, 12, 21, 22, 23, 24, 24, 25, 26),
    (19, 19, 20, 21, 22, 23, 23, 24, 25, 26),
    (19, 20, 21, 22, 22, 23, 24, 25, 26),
    (19, 18, 27, 28, 28, 29, 20, 21, 21, 22, 23, 24, 25, 25, 26),
    (19, 28, 29, 28, 19, 20, 20, 21, 22, 23, 24, 15, 16, 17, 26),
    (19, 20, 21, 22, 23, 24, 25, 25, 25, 25, 25, 26),
)


class Crossing(unittest.TestCase):
    def setUp(self):
        self.now = NOW
        self.player = dict(quests=dict(cleared_map={"20063:6": True, "20035:6": True}),
                           despair=dict(floor=50, league=5), character_level=120)
        self.tap(-1)

    @property
    def state(self):
        return self.player["crossroads"]

    def tap(self, action):
        seq = self.player.get("crossroads", {}).get("seq", 0)
        packet = dict(tap=action, seq=seq)
        view = board.request_board(self.player, packet, self.now)
        self.assertEqual(self.state["seq"], seq + int(action != -1))
        self.assertEqual(len(view.split("|")), 14)
        return view

    def travel(self, path):
        for destination in path:
            self.assertEqual(self.state["page"], "map")
            current = self.state["run"]
            turns = current["time"]
            self.tap(100 + destination)
            self.assertEqual(current["time"], turns + 1, (destination, current))

    def route(self, k, path):
        self.tap(0)
        self.tap(k)
        self.travel(path)
        self.assertEqual(self.state["page"], "home")
        self.assertNotIn("run", self.state)

    def mail(self):
        return [(post["items"][0]["item_index"], post["items"][0]["item_count"])
                for post in self.player.get("posts", [])]

    def test_both_exits_with_and_without_every_optional_objective(self):
        for k in range(3):
            for kind in (0, 1):
                for extra in (False, True):
                    with self.subTest(route=k, exit=kind, bonus=extra):
                        self.setUp()
                        self.route(k, (OPTIONAL if extra else SINGLE)[k][kind])
                        self.assertEqual(self.mail(), [(gear.mats(k+4)[kind], 2 if extra else 1)])
                        self.assertEqual(bool(self.state.get("badges", {}).get(str(k))), extra)

    def test_limits_separate_by_route_and_persist_across_days(self):
        expected = []
        for k in range(3):
            self.route(k, OPTIONAL[k][0])
            self.route(k, OPTIONAL[k][1])
            self.route(k, SINGLE[k][1])
            expected.extend(zip(gear.mats(k+4), (2, 1)))
            self.assertEqual(self.mail(), expected)
        self.now += DAY
        self.route(0, OPTIONAL[0][0])
        self.assertEqual(self.mail()[-1], (gear.mats(4)[0], 1))
        self.now += 7*DAY
        self.route(0, OPTIONAL[0][0])
        self.assertEqual(self.mail()[-1], (gear.mats(4)[0], 2))

    def test_locked_maps_and_scout_shortcut(self):
        self.player["quests"]["cleared_map"] = {"20063:5": True}
        self.tap(0)
        self.tap(1)
        self.assertEqual(self.state["page"], "routes")
        self.tap(2)
        self.assertNotIn("run", self.state)
        self.tap(0)
        self.assertEqual(board.floor_tile(self.state["run"], 13), "#")
        self.travel(OPTIONAL[0][0])
        self.tap(0)
        self.tap(0)
        self.assertEqual(board.floor_tile(self.state["run"], 13), ".")

    def test_guardian_gates_and_illegal_steps_do_not_consume_turns(self):
        run = board.fresh(0)
        for dest in (-1, 45, 17, 20, 27, 28):
            self.assertEqual(board.step(run, dest), "")
            self.assertEqual((run["pos"], run["time"], run["hp"]), (18, 0, 12))
        for dest in (9, 0, 1, 2, 3, 4, 5, 14, 15, 16, 7, 8):
            self.assertEqual(board.step(run, dest), "")
        self.assertEqual((run["pos"], run["foe"]), (7, 2))
        run = board.fresh(1)
        for dest in (19, 20, 21):
            board.step(run, dest)
        self.assertEqual(run["pos"], 20)
        run = board.fresh(2)
        for dest in (19, 20):
            board.step(run, dest)
        self.assertEqual(board.threats(run), {18})

    def test_defeat_on_each_map_pays_nothing(self):
        self.tap(0)
        for k in range(3):
            self.tap(k)
            if k == 0:
                self.travel((19, 20, 21))
            for _ in range(75):
                if self.state["page"] != "map":
                    break
                self.tap(0)
            self.assertEqual(self.state["page"], "routes")
            self.assertNotIn("run", self.state)
            self.assertFalse(self.mail())

    def start_bridge(self):
        self.tap(1)
        self.tap(0)
        self.assertEqual(self.state["run"]["k"], 3)

    def test_ranked_run_resume_both_rewards_and_once_per_week(self):
        for attempt in (1, 2):
            self.start_bridge()
            for floor, path in enumerate(FLOORS, 1):
                self.assertEqual(self.state["run"]["floor"], floor)
                self.travel(path)
                self.assertEqual(self.state["best"], max(floor, 10 if attempt == 2 else 0))
                if floor in (3, 7):
                    self.assertEqual(self.state["checkpoint"], floor + 1)
                if floor in (5, 10) and attempt == 1:
                    self.assertEqual(self.state["page"], "choose")
                    old = self.tap(-1)
                    self.player = json.loads(json.dumps(self.player))
                    self.assertEqual(self.tap(-1), old)
                    self.tap(2)
                    if floor == 10:
                        self.assertEqual(self.state["page"], "shards")
                        self.tap(4)
                if floor == 5:
                    self.assertEqual(self.state["page"], "fork")
                    self.tap(0)
            self.assertEqual(self.state["page"], "home")
            self.assertEqual(self.state["record"], sum(map(len, FLOORS)))
            self.assertEqual(self.mail(), [(gear.mats(6)[0], 2), (rifts.offering(6, 4), 1)])

    def test_practice_is_separate_from_ranked_progress(self):
        self.player["despair"]["floor"] = 49
        self.start_bridge()
        self.assertTrue(self.state["trial"])
        for floor, path in enumerate(FLOORS, 1):
            self.travel(path)
            if floor == 5:
                self.tap(1)
        self.assertFalse(self.mail())
        self.assertNotIn("record", self.state)
        self.assertFalse(self.state.get("best"))
        self.player["despair"]["floor"] = 50
        self.start_bridge()
        self.assertFalse(self.state["trial"])
        self.assertEqual(self.state["run"]["floor"], 1)

    def test_death_keeps_checkpoint_and_consumed_turns(self):
        self.start_bridge()
        for floor, path in enumerate(FLOORS[:7], 1):
            self.travel(path)
            if floor == 5:
                self.tap(3)
                self.tap(0)
            if floor not in (3, 7):
                continue
            run = self.state["run"]
            for _ in range(60):
                self.tap(0)
                if run is not self.state["run"]:
                    break
            self.assertLessEqual(run["hp"], 0)
            retry = self.state["run"]
            self.assertEqual((retry["floor"], retry["hp"], retry["time"]), (floor + 1, 12, 0))
            self.assertGreaterEqual(retry["total"], run["total"])
        self.assertFalse(self.mail())

    def test_bell_is_mandatory_and_marked_first_turn_can_be_evaded(self):
        for f in range(1, 11):
            run = board.fresh(3, f)
            self.assertNotIn(18, board.threats(run))
        run = board.fresh(3, 4)
        for dest in (19, 20, 11, 12, 13, 14, 15, 16, 17, 26):
            self.assertEqual(board.step(run, dest), "")
        self.assertEqual(run["pos"], 17)
        self.assertNotIn("B", run["flags"])

    def test_practice_checkpoint_cannot_skip_early_ranked_floors(self):
        self.player["despair"]["floor"] = 49
        self.start_bridge()
        for path in FLOORS[:3]:
            self.travel(path)
        self.tap(1)
        self.tap(1)
        self.player["despair"]["floor"] = 50
        self.start_bridge()
        self.assertEqual(self.state["run"]["floor"], 1)
        for path in FLOORS[:3]:
            self.travel(path)
        self.travel(FLOORS[3][:4])
        consumed = self.state["run"]["total"]
        self.tap(1)
        self.tap(1)
        self.start_bridge()
        self.assertEqual(self.state["run"]["floor"], 4)
        self.assertGreaterEqual(self.state["run"]["total"], consumed)


class BridgePackets(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1", IRE_EDITION_SOLO="1"))
        self.enterContext(patch("time.time", return_value=NOW))
        self.c = self.create()
        with self.db.packet():
            p = self.db.get_player("guest-A")
            p["quests"]["cleared_map"]["20063:5"] = True
            p["beyond_unlocked"] = True
        self.seq = 0

    def tap(self, action, *, replay=False, status=200):
        packet = dict(profile="guest-A", tap=action, seq=self.seq - int(replay))
        result = self.c.post("/patch/", json={"pid": 91525, "packet": packet})
        self.assertEqual(result.status_code, status, result.data)
        if status == 200:
            fields = result.get_data(as_text=True).split("|")
            self.seq += int(action != -1 and not replay)
            self.assertEqual(len(fields), 14)
            self.assertEqual(int(fields[0]), self.seq)
            if fields[1] == "1":
                self.assertEqual((len(fields[7]), len(fields[8])), (45, 45))
            return fields

    def test_ranked_clear_over_91525_locked_depth_reconnect_and_replay(self):
        self.tap(-1)
        self.tap(1)
        first = self.tap(0)
        for invalid in (145, -2, True, "118"):
            self.tap(invalid, status=400)
            self.assertEqual(self.tap(-1), first)
        for floor, path in enumerate(FLOORS, 1):
            for dest in path:
                view = self.tap(100 + dest)
            if floor in (4, 5, 8, 10):
                self.db._load()
                self.c, _ = self.login("guest-A")
                self.assertEqual(self.tap(-1), view)
            if floor in (5, 10):
                self.assertIn("Locked", view[6])
                self.assertEqual(self.tap(2)[6], view[6])
                self.tap(0)
                if floor == 5:
                    self.tap(1)
                else:
                    self.tap(4)
                before = self.save.read_bytes()
                self.tap(1 if floor == 5 else 4, replay=True)
                self.assertEqual(self.save.read_bytes(), before)
        letters = self.send(self.c, 80701)["post_list"]
        expected = [gear.mats(4)[0], rifts.offering(4, 4)]
        earned = sorted((m["attach_item_index"], m["attach_item_count"])
                        for m in letters if m["attach_item_index"] in expected)
        self.assertEqual(earned, [(expected[0], 1), (expected[0], 2), (expected[1], 1)])
        state = self.db.get_player("guest-A")["crossroads"]
        self.assertEqual((state["best"], state["record"], state["page"]), (10, sum(map(len, FLOORS)), "home"))


class EarlyBridge(unittest.TestCase):
    def test_bell_detour_and_inherited_floor(self):
        for floor,index in [(1,21),(2,12),(3,21)]:
            run=board.fresh(3,floor)
            self.assertEqual(run['cells'][index],'B')
        run=board.fresh(3,2)
        for dest in range(19,27):self.assertFalse(board.step(run,dest))
        self.assertEqual(run['pos'],21)
        # An unfinished floor written before 26 must still have an exit.
        run=board.fresh(3,1)
        run['cells']=run['cells'].replace('B','.')
        run['pos']=25
        self.assertEqual(board.step(run,26),'win')

    def test_scout_unlock_is_independent_of_sharing_an_old_rescue(self):
        p=dict(quests=dict(cleared_map={"20063:5":True}),character_level=99)
        for lv,select,cap in ((99,False,12),(100,False,12),(109,False,12),(110,False,12),(110,True,15)):
            p['character_level']=lv
            s=dict(page='routes',badges={'0':True})
            self.assertEqual(len(board.controls(p,s,NOW)),4+int(lv>=110))
            if select:board.play(p,s,4,NOW)
            board.play(p,s,0,NOW)
            run=s['run']
            self.assertEqual(run['hp'],cap)
            self.assertEqual(run['cells'][13]=='.',lv>=100)
            self.assertEqual(bool(run.get('escort')),lv==110 and not select)
