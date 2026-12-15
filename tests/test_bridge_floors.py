"""Check all late Bridge scene bindings and the managed strike geometry."""
import csv
from importlib.util import find_spec
import os
from pathlib import Path
import runpy
import struct
import subprocess
import unittest
from zipfile import ZipFile

from expansion import bridge_floors as floors, world_rules
from QuestsHandlers import scene_index

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "expansion"
AUDIT = os.getenv("IRE_BOSS_AUDIT_DIR")
IMAGE = os.getenv("IRE_BOSS_MONO_IMAGE")


def rows(table):
    with (ROOT / "DB_Data" / f"SystemData_{table}.csv").open(encoding="utf-8-sig", newline="") as fp:
        return list(csv.DictReader(fp))


class BridgeRooms(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scenes = scene_index.levels()
        cls.quests = {(int(q['QuestLevel']), int(q['Index'])-270000): q
                      for q in rows('Quest') if q['QuestType']=='Despair'}
        if (8,50) not in cls.quests:
            raise unittest.SkipTest("Requires the generated Bridge catalog")
        cls.mob = {int(x['Index']):x for x in rows('Monster')}

    def test_bind_actual_scene_uids_and_every_preview(self):
        original = {x['Resource'] for k,x in self.mob.items() if k<350000}
        seen = set()
        for league in (6,7,8):
            base = 300000 + 10000*(league-1)
            for f in range(1,51):
                q = self.quests[league,f]
                self.assertEqual(q['Scene'],self.quests[5,f]['Scene'])
                self.assertEqual(int(q['RecommendLevel']), floors.recommended(league,f))
                points = self.scenes[str(270000+f)]
                mobs = [p for p in points if p['type']=='Monster']
                slots = list(map(int, q['Monsters'].split(',')))
                select = world_rules.roster(270000+f,league,mobs,slots)
                self.assertEqual(select,world_rules.roster(270000+f,league,reversed(mobs),slots))
                self.assertEqual(set(select),{p['guid'] for p in mobs})
                if f%10==9:
                    self.assertTrue(any(p['type']=='Corrupt' for p in points))
                    self.assertEqual(slots[0],300000)
                    self.assertFalse(select)
                    continue
                self.assertEqual(set(select.values()),set(slots)-{0})
                for k in set(select.values()):
                    actor = self.mob[k]
                    self.assertIn(actor['Resource'],original)
                    self.assertTrue(actor['Resource'] and actor['Icon'])
                    self.assertGreater(int(actor['MaxHP']),0)
                    self.assertGreater(int(actor['AttackPower'])+int(actor['ElementPower']),0)
                    self.assertNotIn(k,seen)
                    seen.add(k)
                for p in points:
                    if p['parent'].startswith('KeyMother') and f%10==0:
                        self.assertEqual(select[p['guid']],base+10*f+6)
                    if p['type']=='Fairy':
                        self.assertEqual(self.mob[base+1+(f-1)//10]['Name'],'Fairy')
                    if p['script']=='SealStoneSpawner':
                        self.assertEqual(self.mob[base+floors.STONES[f]]['Group'],'SealStone')
                self.assertIsNone(world_rules.roster(270000+f,5,mobs,slots))
        # No accidental spares, duplicate room aliases or stranded enemies.
        self.assertEqual(seen,{k for k,v in self.mob.items() if 350000<=k<371000
                               and v['Name'] not in ('Fairy','SealStone')})

    def test_finalists_counters_and_progression(self):
        labels={r['Keyword']:r for r in rows('Localize_EN')}
        for league in (6,7,8):
            base=300000+10000*(league-1)
            final=self.mob[base+506]
            spec=floors.FINALS[league-6]
            self.assertEqual(labels[final['Localize']]['Name'],spec[0])
            self.assertEqual((final['ElementType'],final['AbnormalType']),spec[1:3])
            self.assertEqual(min(floors.bosses._RESIST,
                key=lambda x:int(final[floors.bosses._RESIST[x]])),spec[3])
            self.assertEqual(min(('Stun','Poison','Explosion','Weak'),
                key=lambda x:int(final[x+'Resist'])),spec[4])
            for f in (30,40,50):
                k=base+10*f+6
                self.assertGreater(int(self.mob[k]['GroggyResist']),0)
                self.assertGreater(int(self.mob[k]['Stability']),0)
                if league>6:
                    self.assertGreater(int(self.mob[k]['MaxHP']),int(self.mob[k-10000]['MaxHP']))
                if f>30:
                    self.assertGreater(int(self.mob[k]['MaxHP']),int(self.mob[k-100]['MaxHP']))
                self.assertLess(int(self.mob[k]['MaxHP']),int(self.mob[181000]['MaxHP']))

    def test_corrupt_loadouts_have_native_npc_parts(self):
        items={int(r['Index']):r for r in rows('Item')}
        for weapons, sets in floors.RIVAL_GEAR:
            self.assertEqual({items[i]['Type'] for i in weapons},{'Gauntlet','Lance','Blade','Dual'})
            for i in sets:
                self.assertEqual([items[i+5000*j]['Type'] for j in range(5)],
                                 ['Head','Upper','Lower','Gloves','Boots'])

    @unittest.skipUnless(AUDIT and find_spec('UnityPy'), 'Requires original Bridge scene')
    def test_pair_scene_has_one_shot_key_and_native_death_link(self):
        import UnityPy
        path=Path(AUDIT)/'ire-audit/main.132.com.tenbirds.ire.obb'
        if not path.exists():
            self.skipTest("Requires original Android OBB")
        points={p['parent']:p for p in self.scenes['270020'] if p['type']=='Monster'}
        level=points['NormalMobMother2']['build_index']
        with ZipFile(path) as archive:
            view=UnityPy.load(scene_index._unity_file(archive,'level'+str(level)))
        objects={o.path_id:o for o in view.objects}
        # Unity 5 build 132 stores game object references as 12-byte PPtrs.
        def read(raw,offset):
            return struct.unpack_from('<i',raw,offset)[0]
        def name(raw):
            return objects[read(raw,4)].read().m_Name
        # Resolve the escort and follow its death event into the actual key.
        guard,=[o.get_raw_data() for o in objects.values() if o.type.name=='MonoBehaviour'
                and read(o.get_raw_data(),20)==2501 and name(o.get_raw_data())=='NormalMobMother2']
        self.assertEqual((read(guard,32),read(guard,76),read(guard,128),read(guard,132)),(0,-1,0,1))
        self.assertEqual(read(guard,96),points['NormalMobMother2']['local_object_id'])
        self.assertEqual(guard[152:160],b'InAttack')
        key=objects[read(guard,140)].get_raw_data()
        self.assertEqual(name(key),'KeyMother1')
        self.assertEqual((read(key,32),read(key,68),read(key,84),read(key,104)),(1,0,-1,1))
        self.assertEqual(read(key,112),points['KeyMother1']['local_object_id'])
        self.assertEqual(key[124:135],b'OnEncounter')

    @unittest.skipUnless(find_spec('UnityPy'),'Requires UnityPy')
    def test_deserialized_game_rows_and_counters(self):
        import UnityPy
        base=ROOT/'patch/Android/251'
        path=base/(base/'0/bundle_version.txt').read_text().strip()
        def table(name, key):
            env=UnityPy.load(str(path/(name+'.10birds')))
            return next(o for o in env.objects if o.type.name=='MonoBehaviour' and
                        o.peek_name()=='SystemData_'+key).read_typetree()['data']
        actors={r['Index']:r for r in table('defaultdata','Monster')}
        data=table('despair','Despair')
        self.assertEqual(len(data),400)
        for floor in range(1,51):
            group=[q for q in data if q['QuestIndex']==270000+floor]
            self.assertEqual([q['QuestLevel'] for q in group],list(range(1,9)))
            for q in group[5:]:
                raw=self.quests[q['QuestLevel'],floor]
                self.assertEqual(q['Monsters'],list(map(int,raw['Monsters'].split(','))))
                self.assertIn(q['Boss'],q['Monsters'])
                for k in set(q['Monsters'])-{0}:
                    for key in ('Level','MaxHP','GroggyResist','Stability','AttackPower','ElementPower'):
                        self.assertEqual(int(self.mob[k][key]),actors[k][key] if key in actors[k]
                                         else actors[k]['Ability'][key])
                if floor%10!=9:
                    self.assertEqual((q['RecommendAttack'],q['RecommendDefense']),
                                     floors.bosses.counters(actors[q['Boss']]))


@unittest.skipUnless(AUDIT and IMAGE, "Requires Unity references and local Mono")
class BridgeGeometry(unittest.TestCase):
    def compile(self, harness, rest):
        p=subprocess.run(['docker','run','--pull=never','--rm','-i','--network','none',
            '--read-only','--cap-drop','ALL','--security-opt','no-new-privileges',
            '--tmpfs','/tmp:rw,size=96m','-v',f'{Path(AUDIT).resolve() / "ire-audit"}:/refs:ro',
            '-v',f'{SRC}:/src:ro',IMAGE,'sh','-ec',
            'cat >/tmp/check.cs; ln -s /refs/UnityEngine.dll /tmp/UnityEngine.dll; '
            'mcs -out:/tmp/check.exe -r:/refs/UnityEngine.dll /tmp/check.cs '
            '/src/BridgePatterns.cs /src/StrikePlan.cs /src/Combinations.cs '+rest+'; mono /tmp/check.exe'],
            input=harness,text=True,capture_output=True,timeout=60)
        self.assertEqual(p.returncode,0,p.stdout+p.stderr)
        return p

    def test_keepers_have_valid_mesh_and_animation(self):
        harness=runpy.run_path(str(Path(__file__).with_name('test_exp_motion.py')))['code']
        src=(SRC/'BridgeFights.cs').read_text()
        extension=src[src.index('        void BridgeCrest('):src.rindex('    }')]
        harness=harness.replace('Silhouette(id);','Silhouette(id);BridgeCrest(id);')
        harness=harness.replace('        void Run(int d){',extension+"""
        sealed class Proxy { public int MonsterIndex; }
        Proxy actor=new Proxy();
        void Run(int d){
            actor.MonsterIndex=d==4?350506:d==6?360506:d==10?370506:0;
            if(actor.MonsterIndex!=0 && Design(actor.MonsterIndex)!=d)throw new Exception("wrong skeleton");
        """)
        p=self.compile(harness,'/src/*Forms.cs')
        self.assertEqual(p.stderr.count('pitch travel '),31)

    def test_keeper_and_hazard_windows(self):
        p=self.compile(PROBE,'')
        self.assertIn('54 grounded beats', p.stdout)

    def test_pair_help_and_lethal_fallback(self):
        code=(SRC/'BridgeFights.cs').read_text()
        link=code[code.index('        internal static void LinkPair('):code.index('    public sealed class BridgeTrap')]
        self.compile(PAIR.replace('// LINK',link),'')


PAIR = r"""
using System;
class Mother {
    public string name;
    public bool is_key;
    public float help_per;
    public int OnHelpCutscene=-1,InAttackCutscene=-1,respawn_count;
    public Binding[] OnHelpFriend, OnDieFriend;
}
class Binding {
    public string method="InAttack";
    public object component;
}
class BridgeFights {
// LINK
class Check {
    static void Assert(bool b){if(!b)throw new Exception("Invalid reinforcement");}
    static void Main(){
        foreach(int league in new[]{5,6,7,8,9})foreach(int floor in new[]{10,20,30})
        foreach(int respawns in new[]{-1,0})foreach(bool lethal in new[]{true,false}){
            var key=new Mother{name="KeyMother1",is_key=true,respawn_count=respawns};
            var original=new[]{new Binding{component=key}};
            var guard=new Mother{OnDieFriend=original};
            BridgeFights.LinkPair(league,floor,guard);
            bool link=league>=6&&league<=8&&floor==20&&respawns==0;
            Assert((guard.OnHelpFriend==original)==link);
            Assert(guard.OnDieFriend==original&&key.is_key&&!guard.is_key);
            Assert(guard.help_per==(link?.8f:0));
            // Model Mother.Hit, DieSpawner and the one-shot PlayInAttack.
            int calls=0;
            foreach(float hp in lethal?new[]{0f}:new[]{.81f,.8f,.45f,0f}){
                if(guard.OnHelpFriend!=null&&hp>0&&hp<=guard.help_per){
                    calls++;guard.OnHelpFriend=null;
                }
                if(hp==0&&guard.OnDieFriend!=null&&(calls==0||key.respawn_count!=0))calls++;
                Assert(calls==((hp==0||link&&hp<=.8f)?1:0));
            }
        }
    }
}
"""


PROBE = r"""
using System;
using Ire;
using UnityEngine;
class Probe {
    static void Check(bool v){if(!v)throw new Exception("Bridge test failed");}
    static void Main(){
        int n=0;
        var plan=new StrikePlan();
        var p=Vector3.zero;
        var t=Vector3.forward*3;
        foreach(int id in new[]{350506,360506,370506}){
            for(int phase=0;phase<3;phase++)foreach(int turn in new[]{0,3}){
                for(int beat=0;beat<phase+2;beat++){
                    Check(BridgePatterns.Cast(id,turn,phase,beat,p,t,plan));
                    Check(!plan.melee&&!plan.ReaimNext()&&plan.count>0&&plan.beats==phase+2);
                    plan.Tune(4+(id-350506)/10000*5,phase,false);
                    Check(plan.warning>=.7f&&plan.recovery>.24f&&plan.power>0);
                    int safe=0,inside=0;
                    for(int x=-6;x<=6;x++)for(int z=-3;z<=7;z++){
                        if(plan.Hits(new Vector3(x,0,z)))inside++;else safe++;
                    }
                    Check(safe>0&&inside>0);
                    foreach(int rate in new[]{30,60}){
                        var c=new BeatClock();int hits=0;
                        for(int f=0;f<rate*3;f++)
                            if(c.Advance(1f/rate,plan.warning,true)==BeatClock.Event.Land)hits++;
                        Check(hits==1);
                    }
                    n++;
                }
            }
            Check(!BridgePatterns.Cast(id,1,0,0,p,t,plan));
        }
        Check(!BridgePatterns.Cast(181004,0,0,0,p,t,plan));
        foreach(int league in new[]{6,7,8})foreach(int floor in new[]{11,20,41})
            for(int k=0;k<3;k++){
                var z=BridgePatterns.Trap(league,floor,k,p,t);
                Check(z.Contains(floor==20?t*.5f:t)&&!z.Contains(Vector3.right*13));
            }
        Console.WriteLine(n+" grounded beats");
    }
}
"""
