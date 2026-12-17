"""Stock Ire choreography tests. Optional real asset checks need UnityPy
and IRE_BOSS_AUDIT_DIR pointing to the supplied game audit directory.
"""
import csv
import json
import os
import re
import struct
import unittest
import zipfile
from collections import Counter, defaultdict
from copy import deepcopy
from pathlib import Path

from expansion import bosses, vanilla_bosses as vb

ROOT = Path(__file__).resolve().parents[1]
AUDIT = os.environ.get("IRE_BOSS_AUDIT_DIR")


def _stock(table):
    # This suite regenerates the stock rigs and compares with the original
    # Android tables. Use the verified pre-bake input for that step. Edition
    # 61 intentionally changes existing bindings as well as adding new ones.
    base = ROOT.parent / "src" if (ROOT / ".solo-build").exists() else ROOT
    with (base / "DB_Data" / f"SystemData_{table}.csv").open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if table == 'Monster':
        return [v for v in rows if not 181000 <= int(v["Index"]) < 183000]
    return [v for v in rows if not v.get('Key', v['Name']).startswith("Tide")]


def _typed(row):
    def convert(field, value):
        if field in ('Name', 'Key', 'ProjectileName', 'NextAction', 'EffectName',
                     'AffectName', 'EffectDummyName'):
            return value
        if field in ('Speed', 'HoldTime', 'Distance', 'Stick', 'OptimalDistance'):
            return struct.unpack('f', struct.pack('f', float(value)))[0]
        return int(value)
    return {k: convert(k, v) for k, v in row.items()}


def _inputs(early, real=None):
    db = {k: _stock(k) for k in ('Monster', 'MonsterAction', 'MonsterAffect')}
    if real:
        tt = {k: real["systemdata_" + k.lower()] for k in db}
    else:
        tt = {k: [_typed(a) for a in db[k]] for k in ('MonsterAction', 'MonsterAffect')}
        tt['Monster'] = [dict(a, Index=int(a['Index']), Level=int(a['Level'])) for a in db['Monster']]
    tt['Localize_EN'] = []
    db['Localize_EN'] = []
    bosses.apply(tt, db)
    if early:
        for source in tt, db:
            for i in range(3):
                v = next(v for v in source['Monster'] if int(v['Index']) == 181000 + i)
                source['Monster'].append(dict(v, Index=type(v['Index'])(182000 + i)))
    return tt, db


class StockCombat(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tt, cls.db = _inputs(True)
        cls.orig = deepcopy(cls.tt)
        vb.apply(cls.tt, cls.db)
        cls.actions = defaultdict(dict)
        for row in cls.tt['MonsterAction']:
            cls.actions[row['Key']][row['Name']] = row
        cls.effects = {a['Name']: a for a in cls.tt['MonsterAffect']}
        cls.byid = {m['Index']: m for m in cls.tt['Monster']}

    def test_group_and_trigger_integrity(self):
        groups = Counter()
        for ident, enc, i, band in vb._roster():
            row, model = self.byid[ident], self.byid[enc.model]
            self.assertEqual(row['Resource'], model['Resource'])
            groups[row['Name']] += 1
            original, new = self.actions[model['Name']], self.actions[row['Name']]
            self.assertTrue(set(original) < set(new))
            self.assertEqual(len(new), len(original) + 2)
            for event, old in original.items():
                if old['Type'] == 0 or old['Target'] == 1:
                    self.assertEqual(old['Type'], new[event]['Type'])
                    self.assertEqual(old['AffectName'], new[event]['AffectName'])
                if old['NextAction']:
                    self.assertEqual(old['NextAction'], new[event]['NextAction'])
        self.assertEqual(Counter(groups.values()), {1: 17, 2: 1, 5: 9})

    def test_safe_beacons_and_guard(self):
        for ident, enc, i, band in vb._roster():
            key = self.byid[ident]['Name']
            moves = self.actions[key]
            mark = moves[key + "_Mark"]
            hit = moves[mark["NextAction"]]
            self.assertTrue(1.25 <= mark['HoldTime'] <= 2.5)
            self.assertEqual((mark["Type"], mark["Target"], mark["NumDot"], mark["AffectName"]), (10, 0, 1, ''))
            self.assertEqual(hit["ProjectileName"], mark["ProjectileName"])
            self.assertEqual((hit['Type'], hit['Target'], hit['NumDot'], hit['HoldTime'], hit['NextAction']),
                             (10, 2, 1, 0., ''))
            self.assertTrue(hit['EffectName'] and mark['EffectName'])
            effect = self.effects[hit["AffectName"]]
            self.assertEqual((effect["Type"], effect["NumDot"], effect['HoldTime'], effect['Defensible']),
                             (0, 1, 0., 1))
            self.assertEqual((effect['AbnormalRate'], effect['Force'], effect['Fatal'], effect['Hitanistep']),
                             (0, 0, 0, 0))
            self.assertEqual(effect["AttackRate"], effect["ElementRate"])
            self.assertTrue(0 < effect["AttackRate"] <= (1000 if band < 0 else 2200))
            self.assertIn(mark['Name'], {r["NextAction"] for r in moves.values()})

    def test_distinct_moving_patterns_and_time_bounds(self):
        paths = set()
        for ident, enc, i, band in vb._roster():
            row, model = self.byid[ident], self.byid[enc.model]
            new = self.actions[row['Name']]
            changed = []
            for name, old in self.actions[model['Name']].items():
                a = new[name]
                if a['Type'] in (1, 2, 3):
                    self.assertTrue(a['EffectName'])
                    self.assertTrue(a['Distance'] > 0)
                    if a['Type'] in (1, 3):
                        self.assertGreater(a['Speed'], 0)
                    if a['Type'] == 3:
                        self.assertGreater(a['Angle'], 0)
                        self.assertLessEqual(a['Distance'] / a['Speed'], 5)
                    attrs = ('Name', 'ProjectileName', 'Type', 'Angle', 'Speed', 'Distance', 'Aim')
                    if any(a[k] != old[k] for k in attrs):
                        changed.append(tuple(a[k] for k in attrs))
            self.assertTrue(changed, row['Name'])
            paths.add(tuple(changed))
        self.assertEqual(len(paths), 27)

    def test_projectile_contact_limits_and_world_continuity(self):
        previous = {}
        for ident, enc, i, band in vb._roster():
            if band == -1:
                continue
            row = self.byid[ident]
            values = row.get('Ability', row)
            for name, action in self.actions[row['Name']].items():
                if action['Type'] not in (1, 2, 3) and not name.endswith(('_06_Explosion', '_Break')):
                    continue
                hit = self.effects[action['AffectName']]
                raw = (float(values['AttackPower']) * hit['AttackRate'] +
                       float(values['ElementPower']) * hit['ElementRate']) / 10000
                self.assertTrue(0 < raw <= (2700 if name.endswith('_Break') else 6900), (ident, name, raw))
                self.assertLessEqual(hit['Force'], 90)
                self.assertLessEqual(hit['Hitanistep'], 1)
                self.assertEqual(hit['Defensible'], 1)
                self.assertEqual(hit['Fatal'], 0)
                if i >= 15:
                    self.assertGreaterEqual(raw, previous.get((i, name), 0))
                    previous[i, name] = raw

    def test_output_parity_and_stock_isolation(self):
        for table in ('MonsterAction', 'MonsterAffect'):
            split = len(self.orig[table])
            self.assertEqual(self.orig[table], self.tt[table][:split])
            self.assertEqual(self.tt[table][split:], [_typed(v) for v in self.db[table][split:]])
        roster = {ident for ident, *_ in vb._roster()}
        for old, row, server in zip(self.orig['Monster'], self.tt['Monster'], self.db['Monster']):
            self.assertEqual(row['Name'], server['Name'])
            if row['Index'] in roster:
                self.assertEqual(row, dict(old, Name=row['Name']))
            else:
                self.assertEqual(row, old)
        self.assertEqual(self.tt['Localize_EN'], self.db['Localize_EN'])

    def test_managed_path_keeps_the_existing_forecasts(self):
        tt, db = _inputs(True)
        original = deepcopy(tt['Localize_EN'])
        vb.apply(tt, db, managed=True)
        self.assertEqual(tt['Localize_EN'], original)
        self.assertEqual(db['Localize_EN'], original)
        for a in tt['MonsterAction']:
            if not a['Key'].startswith("Tide"):
                continue
            self.assertFalse(a['Name'].endswith(('_Mark', '_Break')))
            self.assertFalse(a['NextAction'].endswith('_Mark'))
            if a['Type'] in (1, 2, 3):
                expected = self.actions[a['Key']][a['Name']]
                if expected['NextAction'].endswith('_Mark'):
                    expected = dict(expected, NextAction='')
                self.assertEqual(a, expected)
        self.assertFalse(any(v['Name'].endswith('_Pulse') for v in tt['MonsterAffect']
                             if v['Name'].startswith("Tide")))

    def test_build_order_and_reentry(self):
        tt, db = _inputs(False)
        vb.apply(tt, db)
        size = len(tt['MonsterAction'])
        with self.assertRaises(ValueError):
            vb.apply(tt, db)
        self.assertEqual(len(tt['MonsterAction']), size)
        tt, db = _inputs(True)
        tt['MonsterAction'].append(dict(tt['MonsterAction'][0], Key=vb._key(0, 0)))
        before = deepcopy(tt)
        with self.assertRaises(ValueError):
            vb.apply(tt, db)
        self.assertEqual(tt, before)

    @unittest.skipUnless(AUDIT, "Requires extracted event and action catalogs")
    def test_android_event_coverage(self):
        base = Path(AUDIT)
        tt, db = _inputs(True, json.loads((base / "ire-audit/tables.json").read_text()))
        vb.apply(tt, db)
        self.assertEqual(tt['MonsterAction'], self.tt['MonsterAction'])
        with (base / 'design-combat/boss-event-windows.csv').open(encoding='utf-8-sig') as f:
            events = list(csv.DictReader(f))
        for ident, enc, i, band in vb._roster():
            model = self.byid[ident]
            group = self.actions[model['Name']]
            emitted = set()
            for event in events:
                if event['Resource'] != model['Resource']:
                    continue
                name = event['Parameter']
                while name:
                    self.assertIn(name, group)
                    emitted.add(name)
                    name = group[name]['NextAction']
            self.assertIn(model['Name'] + '_Mark', emitted)
            self.assertIn(model['Name'] + '_Break', emitted)
            self.assertFalse({v['Name'] for v in group.values() if v['NextAction'].endswith('_Mark')} - emitted)

    @unittest.skipUnless(AUDIT, "Requires supplied game assets and UnityPy")
    def test_apk_obb_and_bundle_round_trip(self):
        import UnityPy
        root = Path(AUDIT) / "ire-audit"
        classes = json.loads((root / "scriptnames.json").read_text())

        def objects(archive, name):
            key = "assets/bin/Data/" + name
            if key in archive.namelist():
                blob = archive.read(key)
            else:
                parts = []
                while key + ".split" + str(len(parts)) in archive.namelist():
                    parts.append(archive.read(key + ".split" + str(len(parts))))
                blob = b"".join(parts)
            return {x.path_id: x for x in UnityPy.load(blob).objects}

        with zipfile.ZipFile(next(root.glob("*.apk"))) as apk:
            mgr = next(o for o in objects(apk, "globalgamemanagers").values()
                       if o.type.name == "ResourceManager")
            refs = {k: (mgr.assets_file.externals[v['m_FileID'] - 1].path, v['m_PathID'])
                    for k, v in mgr.read_typetree()['m_Container']}
        # Rift lists use vertical cards. Detail pages and world bounties
        # use the unmodified square icon. Check the two lookups separately.
        from expansion.world import HUNTS
        redirect = dict(re.findall(r'case "([^"]+)": return "([^"]+)";',
                                   (ROOT / 'expansion/BossPortrait.cs').read_text()))
        details, cards = [], []
        for ident, enc, i, band in vb._roster():
            icon = self.byid[ident]['Icon']
            if i < 15:
                path = "UI/Crack/" + icon
                cards.append(redirect.get(path, path))
            details.append("UI/Monster/" + icon)
        details.extend("UI/Monster/" + self.byid[ident]['Icon'] for ident, *_ in HUNTS)
        self.assertEqual((len(cards), len(details)), (19, 76))
        # Mot's raid portrait is a tall texture under UI/Monster. The other
        # returnees use a separate square texture for their detail panels.
        from expansion.returns import ROSTER
        for spec in ROSTER.values():
            icon = self.byid[spec.model]["Icon"]
            path = "UI/Crack/" + icon
            if spec.model == 179905:
                self.assertEqual(redirect[path], "UI/Monster/"+icon)
                cards.append(redirect[path])
            else:
                cards.append(redirect.get(path,path))
            details.append("UI/Monster/" + icon)
        self.assertEqual(set(redirect.values()) - set(cards+details), set())
        with zipfile.ZipFile(next(root.glob("*.obb"))) as obb:
            for name in set(cards + details):
                path, pid = refs[name.lower()]
                obj = objects(obb, path)[pid]
                self.assertEqual(obj.type.name, 'Texture2D')
                self.assertEqual(obj.peek_name(), name.split('/')[-1])
                raw = obj.read_typetree()
                ratio = raw['m_Width'] / raw['m_Height']
                if name in cards:
                    self.assertTrue(.49 <= ratio <= .58, name)
                else:
                    self.assertAlmostEqual(ratio, 1., msg=name)
        rigs = {}
        with zipfile.ZipFile(next(root.glob("*.obb"))) as obb:
            # A monster without BossController would lose its independent
            # HP and break meters. The room HUD must keep both gauges alive.
            def script(obj):
                if obj.type.name == "MonoBehaviour":
                    return classes.get(str(struct.unpack_from('<q', obj.get_raw_data(), 20)[0]))
            for actor in (bosses.CROWN, bosses.VEIL):
                path, _ = refs["monster/" + self.byid[actor]["Resource"].lower()]
                prefab = objects(obb, path)
                self.assertIn("BossController", {script(o) for o in prefab.values()})
            scenes = json.loads((root / "build.json").read_text())["scenes"]
            level, = [n for n, name in enumerate(scenes) if name.endswith("/175206.unity")]
            arena = objects(obb, "level" + str(level))
            self.assertIn("CrackHUD", {script(o) for o in arena.values()})
            lists = [o.get_raw_data() for o in arena.values() if script(o) == "ToastController"]
            gauges, = [block for block in lists if arena[struct.unpack_from("<q", block, 4)[0]].peek_name() == "BossHPList"]
            # In the supplied ToastController the last fields are max_line
            # and alive_time. Extra lines would evict an existing gauge.
            max_line, _ = struct.unpack_from("<if", gauges, len(gauges)-8)
            self.assertGreaterEqual(max_line, 2)
            for ident, enc, i, band in vb._roster():
                model = self.byid[ident]
                resource = model['Resource']
                if resource not in rigs:
                    path, _ = refs["monster/" + resource.lower()]
                    prefab = objects(obb, path)
                    anchors = set()
                    for obj in prefab.values():
                        if obj.type.name != "GameObject":
                            continue
                        components = [prefab[ref['m_PathID']] for _, ref in obj.read_typetree()['m_Component']]
                        scripts = [classes.get(str(struct.unpack_from('<q', o.get_raw_data(), 20)[0]))
                                   for o in components if o.type.name == 'MonoBehaviour']
                        if 'Projectile' in scripts and any(c.type.name.endswith("Collider") for c in components):
                            anchors.add(obj.peek_name())
                    rigs[resource] = anchors
                for name, a in self.actions[model['Name']].items():
                    if a["Type"] in (1, 2, 3) or name.startswith(model['Name']):
                        self.assertIn(a['ProjectileName'], rigs[resource])
                    if a["EffectName"]:
                        self.assertIn("actioneffect/" + a["EffectName"].lower(), refs)

        block = UnityPy.load(str(ROOT / "patch/Android/251/8/gamedata.10birds"))
        keys = {"SystemData_" + k: k for k in ('MonsterAction', 'MonsterAffect')}
        obj_rows = {o.peek_name(): o for o in block.objects if o.type.name == "MonoBehaviour"}
        for name, table in keys.items():
            obj = obj_rows[name]
            body = obj.read_typetree()
            body["data"] = self.tt[table]
            obj.save_typetree(body)
        check = UnityPy.load(block.file.save(packer="lz4"))
        by_key = {o.peek_name(): o for o in check.objects if o.type.name == "MonoBehaviour"}
        for name, table in keys.items():
            self.assertEqual(self.tt[table], by_key[name].read_typetree()['data'])


if __name__ == "__main__":
    unittest.main()
