"""Echo Replay integration tests against the standalone catalog and real save transaction."""
import os
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from unittest.mock import patch
from test_server import EncryptedBMNet


class EchoReplay(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ,IRE_SOLO='1',IRE_EDITION_SOLO='1',IRE_FESTIVALS='1'))
        self.c=self.create()
        from expansion import echo
        from player_db import _level_starts
        self.e=echo
        # Begin at midday so a test run cannot straddle attendance reset.
        self.echo_clock=self.enterContext(patch.object(echo.work,'_eco_now',
                                                       return_value=20500*86400+43200))
        self.levels=_level_starts()
        with self.db.packet():
            p=self.player()
            self.sn=p['character_sn']
            p['character_exp']=self.levels[119]  # legacy Grade 20 fixture
            p['quests']['cleared_map']={f'{i}:{l}':True for i in range(20000,20064) for l in range(1,7)}
            p['currency'].update(gem=5000,bone=10000)
            p['inven_index']=1000
            p['dungeon_state']=dict(runs={str(i):dict(cleared=True) for i in (215000,215010,215020)},session={})
            p['boss_marks']={str(i):{'wins':1,'badges':1} for i in echo.bosses.cracks.by_index}
            p['world_bosses']={str(i):self.boss(i,1) for i in (176050,176060)}
            for key in (97400,97510,97513,97516,3100000):
                self.db.add_item('guest-A',key,20)

    def player(self):
        return self.db.get_player('guest-A')

    @staticmethod
    def boss(i,l):
        return dict(index=i,grade=l,top=l,tries=1,clear_count=1,last_open=0,active=False,cleared=[l])

    def items(self,key):
        return sum(s['item_count'] for s in self.player()['inventory'] if s['item_index']==key)

    def packet(self,mode=0,index=185040,level=1,**extra):
        return dict(dict(profile='guest-A',character=self.sn,mode=mode,index=index,level=level,
                         preset=-1,action=0,count=0,revision=0,price=0,ticket=0),**extra)

    def post(self,pkt,client=None):
        r=(client or self.c).post('/patch/',json=dict(pid=91549,packet=pkt))
        self.assertEqual(r.status_code,200)
        return r.get_data(as_text=True).split('|')

    def view(self,*args,**kw):
        v=self.post(self.packet(*args,**kw))
        self.assertEqual(v[0],'V',(args,v))
        return v

    def order(self,*args,n=1,**kw):
        v=self.view(*args,**kw)
        a=self.packet(*args,**kw)
        return dict(a,action=2 if a['mode'] else 1,count=n,revision=int(v[1]),price=int(v[4]),ticket=int(v[6]))

    def play(self,*args,n=1,**kw):
        a=self.order(*args,n=n,**kw)
        v=self.post(a)
        self.assertEqual(v[0],'R',(a,v))
        self.assertEqual(int(v[3]),n if a['mode'] else 0)
        return v

    def reject(self,a):
        original=deepcopy(self.db.data)
        v=self.post(a)
        self.assertEqual(v[0],'E',(a,v))
        self.assertTrue(self.db.data==original,'rejection modified save')
        return v[1]

    def test_01_free_paid_cooldown_overflow_and_reopen(self):
        e=self.e
        a=self.order()
        self.assertEqual(a['price'],0)
        first=self.post(a)
        self.assertEqual(first[0],'R',first)
        self.assertEqual(tuple(map(int,first[2].split(','))),e.GRANT)
        self.assertEqual(first[14:],['0','0'])
        self.assertEqual(self.view()[13:],['0','43200','0'])
        self.db._load()
        self.assertEqual(first[:14],self.post(a)[:14])
        for cost in (200,500):
            self.assertEqual(int(self.view()[4]),cost)
            self.assertEqual(int(self.play()[7]),-cost)
        self.assertEqual(tuple(map(int,self.view()[2].split(','))),e.CAP)
        self.reject(self.order())
        self.play(1,20001,1,n=8)
        self.assertEqual(self.view()[10],'1')
        self.play()
        self.assertEqual(tuple(map(int,self.view()[2].split(','))),e.CAP)
        self.assertEqual(self.player()['currency']['gem'],2300)
        self.reject(a)

    def test_02_autoplay_and_refill_independent(self):
        free=self.order()
        self.assertEqual(self.view()[13:],['0','0','0'])
        result=self.send(self.c,82205,index=185040)
        self.assertEqual(result['task']['remain_sec'],21600)
        self.assertEqual(result['get_buff']['remain_sec'],7200)
        self.assertEqual(self.view()[13:],['21600','0','200'])
        self.assertEqual(self.post(free)[7],'0')
        self.assertEqual(self.view()[4],'200')
        self.assertEqual(self.view()[13:],['21600','43200','200'])
        self.assertEqual(self.send(self.c,82217)['remain_gem'],4800)
        self.assertEqual(self.view()[4],'200')
        self.assertEqual(self.view()[13:],['21600','43200','500'])
        self.assertEqual(self.play()[7],'-200')
        self.assertEqual(self.view()[4],'500')
        self.assertEqual(self.view()[15],'500')

    def test_paid_tiers_survive_reload_and_mixed_uses(self):
        self.play()
        self.send(self.c,82205,index=185040)
        order=self.order()
        self.assertEqual(order['price'],200)
        self.reject(dict(order,price=50))
        paid=self.post(order)
        self.assertEqual(paid[7],'-200')
        self.assertEqual(self.post(order)[:14],paid[:14])
        self.assertEqual(self.player()['currency']['gem'],4800)
        self.assertEqual(self.view()[4],'500')
        self.assertEqual(self.send(self.c,82217)['remain_gem'],4600)
        self.assertEqual(self.view()[4],'500')
        self.assertEqual(self.play()[7],'-500')
        self.db._load()
        self.assertEqual(self.view()[4],'2000')
        self.assertEqual(self.send(self.c,82217)['remain_gem'],3600)
        self.assertEqual(self.view()[15],'2000')
        # Full Replay storage cannot prevent buying Auto Play.
        self.assertEqual(self.send(self.c,82217)['remain_gem'],1600)
        self.assert_rejected(self.c,82217,302)
        self.play(1,20001,1)
        self.reject(self.order())
        self.assertEqual(self.player()['currency']['gem'],1600)
        self.assertEqual(self.player()['exped_state']['eco_purchases'],3)
        self.assertEqual(self.player()[self.e.KEY]['replay_paid'],2)

    def test_old_price_during_cooldown_and_exact_reset(self):
        self.echo_clock.return_value=20500*86400+86398
        self.play()
        self.play()
        self.send(self.c,82205,index=185040)
        self.send(self.c,82217)
        self.db._load()
        self.echo_clock.return_value+=1
        order=self.order()
        self.assertEqual(order['price'],500)
        self.assertEqual(self.view()[13:],['21599','1','500'])
        self.reject(dict(order,price=90))
        self.echo_clock.return_value+=1
        self.reject(order)
        self.assertEqual(self.view()[13:],['21598','0','500'])
        self.assertEqual(self.play()[7],'0')
        self.assertEqual(self.view()[4],'200')
        self.assertEqual(self.view()[13:],['21598','86400','500'])
        self.assertEqual(self.player()['currency']['gem'],4600)

    def test_six_hour_boundary_and_collect_all_leave_daily_price_intact(self):
        self.play()
        self.play()
        self.send(self.c,82205,index=185040)
        self.send(self.c,82217)
        self.send(self.c,82217)
        self.echo_clock.return_value+=21599
        self.assertEqual(self.view()[13:],['1','21601','2000'])
        self.assert_rejected(self.c,82205,1007,index=185040)
        self.echo_clock.return_value+=1
        self.assertEqual(self.view()[13:],['0','21600','0'])
        self.assert_rejected(self.c,82217,851)
        self.assertEqual(self.send(self.c,82501)['eco_expedition'],0)
        before=deepcopy(self.player()[self.e.KEY])
        with self.db.packet():
            self.e.checked(self.e.work.handle_expedition_complete_all('guest-A'))
        self.assertEqual(self.player()[self.e.KEY],before)
        self.assertEqual(self.view()[13:],['21600','21600','200'])
        self.assertEqual(self.view()[4],'500')

    def test_upgrade_preserves_legacy_allowances_and_autoplay(self):
        # Edition 89 saved a single counter. It stays with the native facility.
        uses=[19,2,10,8,4,1,0,1,1]
        st=self.e.work._ensure_exped_state('guest-A')
        with self.db.packet():
            self.player()[self.e.KEY]=dict(uses=uses[:],revision=12)
            st['last_collect']['5']=self.echo_clock.return_value-3600
            st['eco_purchases']=2
            st['buffs']['eco_end_ts']=int(time.time())+14000
        self.db._load()
        old=deepcopy(self.player()['exped_state'])
        view=self.view()
        self.assertEqual(view[1],'12')
        self.assertEqual(list(map(int,view[2].split(','))),uses)
        self.assertEqual(view[4],'0')
        self.assertEqual(view[13:],['18000','0','2000'])
        self.assertEqual(self.play()[7],'0')
        self.assertEqual(self.player()['exped_state'],old)
        self.assertEqual(self.player()[self.e.KEY]['uses'],[x+y for x,y in zip(uses,self.e.GRANT)])
        self.echo_clock.return_value+=18000
        self.assertEqual(self.view()[13:],['0','25200','0'])
        self.assertEqual(self.view()[4],'200')

    def test_full_pools_and_missed_days_never_consume_free_refill(self):
        for _ in range(3):
            self.play()
        self.echo_clock.return_value+=5*86400
        self.assertEqual(self.view()[4],'0')
        self.assertIn("full",self.view()[8])
        self.reject(self.order())
        self.send(self.c,82205,index=185040)
        self.play(1,20001,1,n=5)
        self.assertEqual(self.play()[7],'0')
        self.assertEqual(self.view()[4],'200')
        self.assertEqual(self.view()[15],'200')
        self.assertEqual(tuple(self.player()[self.e.KEY]['uses']),self.e.CAP)

    def test_replay_price_stays_capped_and_auto_can_be_free_with_no_gems(self):
        with self.db.packet():
            self.player()['currency']['gem']=6700
        for price in (0,200,500,2000,2000,2000):
            self.assertEqual(self.view()[4],str(price))
            self.assertEqual(int(self.play()[7]),-price)
            self.play(1,20001,1)
        self.assertEqual(self.view()[4],'2000')
        self.assertEqual(self.view()[7],'0')
        self.assertEqual(self.view()[15],'0')
        self.assertEqual(self.player()['currency']['gem'],0)
        self.send(self.c,82205,index=185040)
        self.assert_rejected(self.c,82217,302)
        self.reject(self.order())
        self.assertEqual(self.player()[self.e.KEY]['replay_paid'],5)

    def test_autoplay_spending_all_funds_does_not_block_free_replay(self):
        with self.db.packet():
            self.player()['currency']['gem']=200
        self.send(self.c,82205,index=185040)
        self.assertEqual(self.send(self.c,82217)['remain_gem'],0)
        self.assertEqual(self.view()[15],'500')
        self.assertEqual(self.view()[7],'1')
        self.assertEqual(self.play()[7],'0')
        self.assertEqual(self.view()[15],'500')

    def test_unity_echo_time_and_text_match_server(self):
        from test_exp_plus import unity_rows
        task,=(r for r in unity_rows('expedition.10birds','Expedition') if r['Index']==185040)
        self.assertEqual((task['PlayTime'],task['UpgradeGem']),(21600,200))
        self.assertEqual(self.e.work.exped.get(5,1)['play_time'],task['PlayTime'])
        for name in ('localize.en','localize.fallback'):
            labels={r['Keyword']:r['Contents'] for r in unity_rows(name,'Localize_EN')}
            self.assertIn("six hours",labels['187150'])
            self.assertIn("Auto Play",labels['BUYECOBUFF'])
            self.assertIn("2,000",labels['187155'])

    def test_03_campaign_entire_cycle_and_no_firsts(self):
        self.play()
        with self.db.packet():
            p=self.player()
            del p['quests']['cleared_map']['20063:6']
            p['quests']['best_rank']['20001']={'1':2}
            p['tutorial']['index']=123
        self.assertIn('62 / 63',self.view(1,20001,6)[8])
        self.reject(self.order(1,20001,6))
        r=self.play(1,20001,1,n=100)
        self.assertEqual(r[2],'0,7,20,15,10,5,3,2,1')
        self.assertGreater(int(r[4]),0)
        self.assertEqual(r[7],'0')
        self.assertEqual(self.player()['quests']['best_rank']['20001'],{'1':2})
        self.assertEqual(self.player()['tutorial']['index'],123)
        self.reject(self.order(1,20002,1))

    def test_04_world_first_grade_per_boss_and_no_promotion(self):
        self.play()
        with self.db.packet():
            p=self.player()
            p['world_bosses']={}
        for boss in (176050,176060):
            self.assertIn('exact grade',self.view(3,boss,1)[8])
            self.reject(self.order(3,boss,1))
            self.send(self.c,82704,boss_index=boss,boss_grade=1)
            self.send(self.c,82710,items_drop=[])
            self.assertIn(1,self.player()['world_bosses'][str(boss)]['cleared'])
            price=int(self.view(3,boss,1)[4])
            pre=self.player()['currency'].copy()
            result=self.play(3,boss,1,n=10)
            self.assertEqual(int(result[6]),-price*10)
            st=self.player()['world_bosses'][str(boss)]
            self.assertEqual((st['grade'],st['clear_count'],st['cleared']),(1,1,[1]))
            self.assertEqual(self.player()['currency']['gem'],pre['gem'])
            with self.db.packet():
                self.player()['world_bosses'][str(boss)].update(grade=2,top=2,clear_count=0)
            self.reject(self.packet(3,boss,1))
            self.reject(self.order(3,boss,2))
        self.assertEqual(self.view(3,176060,2)[2].split(',')[2],'0')

    def test_05_rift_shared_pool_eight_three_four(self):
        self.play()
        for i,n in enumerate((8,3,4)):
            key=97510+i*3
            start=self.items(key)
            result=self.play(4,175000+i,n=n)
            self.assertEqual(self.items(key),start-n)
            self.assertEqual(result[7],'0')
        self.assertEqual(result[2],'100,7,20,0,10,5,3,2,1')
        self.reject(self.order(4,175001))
        self.play(4,175300,n=3)
        self.reject(self.order(4,175300))

    def test_06_dungeon_requires_real_victory_across_three_rooms(self):
        self.play()
        with self.db.packet():
            self.player()['dungeon_state']=dict(runs={'215000':dict(tries=8)},session={})
        self.reject(self.order(2,215000,20))
        self.send(self.c,82812,dungeon_index=215000,dungeon_lev=20,buy_type='Item')
        self.reject(self.order(2,215000,20))
        self.send(self.c,82814,dungeon_index=215000,dungeon_level=20,items_drop=[])
        self.db._load()
        self.reject(self.order(2,215010,20))
        self.reject(self.packet(2,215000,19))
        before=self.items(97400)
        self.play(2,215000,20,n=7)
        self.assertEqual(self.items(97400),before-7)

    def test_07_missing_rift_and_distinct_depths(self):
        self.play()
        with self.db.packet():
            self.player()['boss_marks'].pop('175002')
        v=self.view(4,175000)
        self.assertEqual(v[9],'175002')
        self.reject(self.order(4,175000))
        self.play(4,175300)
        with self.db.packet():
            self.player().setdefault('exp_cards',{})['175002']=1
        self.play(4,175001)

    def test_08_prepaid_once_and_expired_quote(self):
        self.play()
        with self.db.packet():
            self.e.checked(self.e.bosses.handle_crack_open('guest-A',175000))
        a=self.order(4,175000,n=2)
        self.assertGreater(a['ticket'],0)
        self.reject(dict(a,ticket=0))
        before=self.items(97510)
        self.assertEqual(self.post(a)[0],'R')
        self.assertEqual(self.items(97510),before-1)
        self.assertEqual(self.view(4,175000)[6],'0')
        with self.db.packet():
            self.e.checked(self.e.bosses.handle_crack_open('guest-A',175000))
        a=self.order(4,175000)
        with self.db.packet():
            self.e.bosses._available('guest-A')[175000]['end_ts']=int(time.time())-1
        self.reject(a)
        self.assertEqual(self.view(4,175000)[6],'0')

    def test_09_locked_keys_insufficient_funds_and_price_tampering(self):
        self.play()
        with self.db.packet():
            p=self.player()
            p['currency'].update(bone=0,gem=0)
            for s in p['inventory']:
                if s['item_index'] in (97400,97510):s['is_lock']=True
        for spec in ((),(3,176050),(4,175000),(2,215000,20)):
            self.assertEqual(self.view(*spec)[7],'0')
            self.reject(self.order(*spec))
        self.reject(dict(self.order(3,176050),price=0))

    def test_10_bad_requests_and_profiles(self):
        self.play()
        a=self.order(1,20001)
        for change in (dict(count=101),dict(count=-1),dict(count=True),dict(count=1.0),
                dict(action=1),dict(index=20000),dict(index=20064),dict(index=175000),
                dict(mode=5),dict(preset=90),dict(level=7),dict(character=self.sn+1),
                dict(revision=-1),dict(price=12),dict(ticket=9),dict(items_drop=[]),
                dict(add_reward_gold=100),dict(index=None),dict(mode='1'),dict(profile='')):
            self.reject(dict(a,**change))

    def test_11_simultaneous_retries_and_stale_prices(self):
        def repeat(a):
            with ThreadPoolExecutor(4) as pool:
                out=list(pool.map(lambda _:self.post(a,self.server.app.test_client()),range(8)))
            self.assertTrue(all(v[:14]==out[0][:14] and v[0]=='R' for v in out))
        repeat(self.order())
        a=self.order(4,175000,n=4)
        repeat(a)
        self.assertEqual(self.items(97510),16)
        self.assertEqual(self.view()[2].split(',')[3],'11')
        self.reject(dict(a,count=5))
        self.play(1,20003)
        self.reject(a)

    def test_12_full_inventory_partial_and_rollback(self):
        self.play()
        with self.db.packet():
            p=self.player()
            p['inven_index']=60
            while len(p['inventory'])<60:
                self.db.add_item('guest-A',45005)
        a=self.order(1,20001)
        self.reject(a)
        with self.db.packet():
            self.player()['inven_index']=1000
        run=self.e._one
        calls=[]
        def overflow(*args):
            result=run(*args)
            calls.append(1)
            if len(calls)==2:
                args[1]['inven_index']=0
            return result
        with patch.object(self.e,'_one',side_effect=overflow):
            r=self.play_partial(4,175000,n=5)
        self.assertEqual(r[3],'1')
        self.assertTrue(r[9])
        self.assertEqual(self.items(97510),19)
        self.assertEqual(self.view()[2].split(',')[3],'14')
        self.assertEqual(self.player()['inven_index'],1000)

    def play_partial(self,*args,n):
        a=self.order(*args,n=n)
        r=self.post(a)
        self.assertEqual(r[0],'R',r)
        return r

    def test_13_suspended_encounters_and_handler_failure(self):
        self.play()
        a=self.order(4,175000,n=3)
        run=self.e._one
        def fail(*args):
            run(*args)
            raise self.e.Refused('test failure')
        with patch.object(self.e,'_one',side_effect=fail):
            self.reject(a)
        self.send(self.c,82704,boss_index=176050,boss_grade=1)
        self.assertIn('suspended',self.reject(a))
        self.assertIn('suspended',self.reject(self.order()))
        self.send(self.c,82710,items_drop=[])
        self.play(4,175000)

    def test_14_break_and_skill_caps(self):
        e=self.e
        part=dict(item_index=97201,item_count=1)
        actor=dict(parts1_item=part,parts2_item=part,parts3_item=part,drop_items=[part])
        for n in (0,1):
            with patch.object(e.random,'randrange',return_value=n):
                r=e._collect(dict(boss_data=[actor,actor]))
                self.assertEqual(r[0]['item_count'],4 if n==0 else 2)
        p=self.player()
        table={str(i['item_index']):[1000]*4 for i in p['inventory']}
        with patch.object(e,'_traits',return_value=table):
            self.assertEqual(e.skills(p,-1),(200,100,100,100))

    def test_15_complete_catalog(self):
        # All selectable combinations pass through the actual paid start and
        # success handlers, with fresh copies of the same QA save for isolation.
        e=self.e
        self.play()
        base=deepcopy(self.player())
        total=Counter()
        targets=[(1,i,l) for l in range(1,7) for i in range(20001,20064)]
        targets+=[(2,i,l) for i in (215000,215010,215020) for l in range(1,24)]
        targets+=[(3,i,l) for i,l in sorted(e.bosses.worldboss.by_grade)]
        targets+=[(4,i,1) for i in sorted(e.bosses.cracks.by_index)]
        with self.db.packet():
            for m,i,l in targets:
                with self.subTest(mode=m,index=i,level=l):
                    p=deepcopy(base)
                    self.db.data['players']['guest-A']=p
                    if m==2:
                        p['character_level']=6*l-5 if l<=20 else 121+(l-21)*10
                        p['character_exp']=self.levels[p['character_level']-1]
                    elif m==3:
                        p['world_bosses'][str(i)]=self.boss(i,l)
                    elif m==4:
                        row=e.bosses.cracks.get(i)
                        self.db.add_item('guest-A',row['offering_index'],row['offering_amount'])
                    a=self.packet(m,i,l)
                    q=e.request('guest-A',p,a).split('|')
                    self.assertEqual(q[8],'',q)
                    r=e.request('guest-A',p,dict(a,action=2,count=1,revision=int(q[1]),
                        price=int(q[4]),ticket=int(q[6]))).split('|')
                    self.assertEqual(r[3],'1')
                    self.assertEqual(int(r[7]),0)
                    self.assertEqual(int(r[12]),p['currency']['bone'])
                    self.assertEqual(p[e.KEY]['uses'][int(q[3])],e.GRANT[int(q[3])]-1)
                    self.assertFalse(p.get('battle'))
                    if m==1:
                        from WorldUtilities.item_handler import item_type_num_for_index
                        self.assertEqual(r[6],'0')
                        for pair in r[8].split(','):
                            if pair:
                                item=int(pair.split(':')[0])
                                self.assertTrue(item in (96200,97200,97201,97202,97203)
                                                or item_type_num_for_index(item) in (301,302))
                    total[m]+=1
        self.assertEqual(dict(total),{1:378,2:69,3:197,4:50})

    def test_16_disk_failure_rolls_back_both_actions(self):
        from player_db import _AtomicFile
        for spec in ((),(4,175000)):
            a=self.order(*spec)
            before=self.save.read_bytes()
            with patch.object(_AtomicFile,'write',side_effect=OSError("test disk full")):
                with patch.object(self.server.app.logger,"exception"):
                    self.reject(a)
            self.assertEqual(before,self.save.read_bytes())
            self.db._load()
            self.assertEqual(self.post(a)[0],'R')
        self.assertEqual(self.items(97510),19)

    def test_17_grade_change_in_the_middle_of_a_dungeon_batch(self):
        self.play()
        with self.db.packet():
            self.player()['character_exp']=self.levels[6]-1
        keys=self.items(97400)
        r=self.play_partial(2,215000,1,n=4)
        self.assertEqual(int(r[3]),1)
        self.assertGreater(int(r[5]),0)
        self.assertIn('grade',r[9])
        self.assertEqual(self.items(97400),keys-1)
        self.reject(self.packet(2,215000,1))
        self.assertEqual(self.view(2,215000,2)[8],'')

    def test_endgame_echo_level_boundaries(self):
        self.play()
        for level,grade in [(120,20),(130,21),(140,22)]:
            with self.db.packet():
                self.player()['character_exp']=self.levels[level]-1
            keys=self.items(97400)
            r=self.play_partial(2,215000,grade,n=2)
            self.assertEqual(int(r[3]),1)
            self.assertIn('grade',r[9])
            self.assertEqual(self.items(97400),keys-1)
            self.reject(self.packet(2,215000,grade))
            self.assertEqual(self.view(2,215000,grade+1)[8],'')

    def test_18_prelude_cost_and_no_second_unlock(self):
        self.play()
        with self.db.packet():
            self.db.add_item('guest-A',96200,90)
        for i,n in enumerate((3,4,5)):
            before=self.items(96200)
            v=self.view(4,175600+i)
            self.assertEqual((int(v[4]),int(v[5])),(n,96200))
            with patch.object(self.e.bosses.rifts,'klaus_bonus',return_value=None):
                r=self.play(4,175600+i)
            self.assertEqual(self.items(96200),before-n+3)
            self.assertFalse({25009,97600,97601,97602}.intersection(
                int(pair.split(':')[0]) for pair in r[8].split(',') if pair))
            self.assertEqual(self.player()['exp_cards'][str(175600+i)],2)

    def test_19_selectors_for_all_six_depths_conserve_entries(self):
        self.play()
        e=self.e
        for depth in range(1,7):
            cards=[i for i,row in e.bosses.cracks.by_index.items() if row['difficulty']==depth]
            self.assertEqual(len(cards),(9,7,6,9,10,9)[depth-1])
            key=str(cards[-1])
            with self.db.packet():
                self.player()['boss_marks'].pop(key)
            for card in cards:
                self.assertIn(key,self.view(4,card)[9].split(','))
            with self.db.packet():
                self.player()['boss_marks'][key]={'wins':1,'badges':1}
                row=e.bosses.cracks.get(cards[0])
                self.db.add_item('guest-A',row['offering_index'],row['offering_amount']*e.GRANT[depth+2])
            n=e.GRANT[depth+2]
            r=self.play(4,cards[0],n=n)
            self.assertEqual(r[2].split(',')[depth+2],'0')
            self.reject(self.order(4,cards[-1]))
        self.assertEqual(self.view()[2],'100,7,20,0,0,0,0,0,0')

    def test_20_native_autoplay_preserves_pending_replay_quote(self):
        self.play()
        a=self.order()
        self.assertEqual(a['price'],200)
        self.assert_rejected(self.c,82217,851)
        self.send(self.c,82205,index=185040)
        self.send(self.c,82217)
        expiry=self.player()['exped_state']['buffs']['eco_end_ts']
        self.assertEqual(self.post(a)[7],'-200')
        self.assertEqual(self.player()['exped_state']['buffs']['eco_end_ts'],expiry)
        self.assertEqual(self.player()['currency']['gem'],4600)
        self.assertEqual(self.view()[2],'200,14,40,30,20,10,6,4,2')
        self.assertEqual(self.view()[4],'500')
        self.assertEqual(self.view()[15],'500')

    def test_21_grade_advance_by_hand_but_not_by_replay(self):
        self.play()
        with self.db.packet():
            self.player()['world_bosses']['176050']['clear_count']=2
        n=len(self.player().get('posts',[]))
        self.play(3,176050,1,n=4)
        st=self.player()['world_bosses']['176050']
        self.assertEqual((st['grade'],st['clear_count']),(1,2))
        self.assertFalse(any(i.get('gem')==200 for i in self.player().get('posts',[])[n:]))
        self.send(self.c,82704,boss_index=176050,boss_grade=1)
        self.send(self.c,82710,items_drop=[])
        self.assertEqual(self.player()['world_bosses']['176050']['grade'],2)
        self.assertIn('exact grade',self.view(3,176050,2)[8])
        self.reject(self.order(3,176050,2))
        self.send(self.c,82704,boss_index=176050,boss_grade=2)
        self.send(self.c,82710,items_drop=[])
        self.play(3,176050,2)

    def test_22_preset_discovery_equipment_gems_and_bones(self):
        e=self.e
        self.play()
        from WorldUtilities.item_handler import item_type_num_for_index
        weapon=next(s for s in self.player()['inventory'] if item_type_num_for_index(s['item_index']) in range(7))
        with self.db.packet():
            self.player()['item_sets']=[dict(set_num=0,weapon=weapon['inven_sn'])]
            self.player()['character_exp']=self.levels[9]
        source=e.bosses.discovery
        with patch.object(e,'_traits',return_value={str(weapon['item_index']):[32,16,64,0]}):
            self.assertEqual(e.skills(self.player(),0),(32,16,64,0))
            with patch.object(source,'rewards',wraps=source.rewards) as record:
                for spec in ((1,20006),(2,215010,2),(3,176050),(4,175000)):
                    with self.db.packet():
                        self.player()['character_exp']=self.levels[9]
                    record.reset_mock()
                    r=self.play(*spec,preset=0)
                    self.assertGreater(int(r[4]),0)
                    self.assertGreater(int(r[5]),0)
                    self.assertTrue(any(c.args[0]==3200 for c in record.call_args_list),spec)
                    self.assertEqual(int(r[7]),0)
        with self.db.packet():
            self.player()['item_sets'][0]['weapon']=99999999
        self.reject(self.order(4,175001,preset=0))

    def test_23_journal_and_active_event_without_perfect_awards(self):
        self.play()
        e=self.e
        with self.db.packet():
            self.player()['boss_marks']['175000']={'wins':1,'badges':1}
        event=self.player()[e.festival.KEY]
        initial=event['wins']
        self.play(4,175000,n=4)
        self.assertEqual(self.player()[e.festival.KEY]['wins'],initial+4)
        self.assertEqual(self.player()['boss_marks']['175000'],dict(wins=5,badges=5))

    def test_24_rollbacks_after_a_guild_payout(self):
        self.play()
        self.send(self.c,84105,guild_name="Moonwake",emblem=1)
        run=self.e._one
        events=[]
        def second_full(*args):
            result=run(*args)
            events.append(deepcopy(self.db.data['guilds']))
            if len(events)==2:
                args[1]['inven_index']=0
            return result
        with patch.object(self.e,'_one',side_effect=second_full):
            r=self.play_partial(3,176050,n=5)
        self.assertEqual(r[3],'1')
        self.assertEqual(self.db.data['guilds'],events[0])

    def test_25_no_keys_after_preview_and_single_remaining_use(self):
        self.play()
        a=self.order(4,175000,n=3)
        with self.db.packet():
            next(s for s in self.player()['inventory'] if s['item_index']==97510)['item_count']=1
        self.reject(a)
        self.assertEqual(self.view(4,175000)[7],'1')
        self.play(4,175000)
        self.assertEqual(self.view(4,175000)[7],'0')
        self.assertEqual(self.player()['currency']['gem'],5000)

    def test_26_final_world_grade_respects_native_three_clear_limit(self):
        self.play()
        boss=176050
        maximum=max(l for (i,l) in self.e.bosses.worldboss.by_grade if i==boss)
        with self.db.packet():
            self.player()['world_bosses'][str(boss)]=self.boss(boss,maximum)
        self.assertEqual(self.view(3,boss,maximum)[7],'2')
        self.reject(self.order(3,boss,maximum,n=3))
        self.play(3,boss,maximum,n=2)
        self.assertIn('fully cleared',self.view(3,boss,maximum)[8])
        self.reject(self.order(3,boss,maximum))
        self.assertEqual(self.player()['world_bosses'][str(boss)]['clear_count'],3)
        self.assertEqual(self.view()[2].split(',')[2],'18')

    def test_27_failed_expedition_and_missing_summon_are_not_wins(self):
        self.play()
        with self.db.packet():
            p=self.player()
            p['dungeon_state']['runs'].pop('215010')
            p['boss_marks'].pop('175002')
            self.e.checked(self.e.bosses.handle_crack_open('guest-A',175002))
        self.assertIn('depth',self.view(4,175002)[8])
        self.send(self.c,82812,dungeon_index=215010,dungeon_lev=20,buy_type='Item')
        self.send(self.c,82816,dungeon_index=215010,dungeon_level=20)
        self.reject(self.order(2,215010,20))
        self.assertIn('three-room',self.view(2,215010,20)[8])
        self.assertEqual(self.items(97400),19)

    def test_94_refill_caps_original_wallet_and_final_world_limit(self):
        self.assertEqual(self.e.GRANT,(100,7,20,15,10,5,3,2,1))
        self.assertEqual(self.e.CAP,(300,21,60,45,30,15,9,6,3))
        old=[150,18,30,30,15,9,3,3,3]
        with self.db.packet():
            self.player()[self.e.KEY]=dict(uses=old[:],revision=6)
        self.db._load()
        self.assertEqual(list(map(int,self.view()[2].split(','))),old)
        self.play()
        expected=[min(a+b,c) for a,b,c in zip(old,self.e.GRANT,self.e.CAP)]
        self.assertEqual(self.player()[self.e.KEY]['uses'],expected)
        self.assertEqual(self.view(3,176050,1)[7],'20')
        self.reject(self.order(3,176050,1,n=21))
        cost=int(self.view(3,176050,1)[4])
        outcome=self.play(3,176050,1,n=20)
        self.assertEqual(int(outcome[6]),-20*cost)

    def test_94_campaign_recovery_discovery_no_equipment_and_manual_unchanged(self):
        # Force a weapon, armour, forge materials, offerings and bonus health items
        # through the recovery path. An extra request field must not enable a replay.
        q=self.e.quests
        self.play()
        before=Counter()
        for item in self.player()['inventory']:
            before[item["item_index"]]+=item["item_count"]
        products=[30005,55005,97201,97002,97102,96200,97510,98762]
        def victory(*,auto):
            p=self.player()
            self.e.checked(q.handle_create_quest("guest-A",20001,1))
            p['quests']['active']['boss_drop']=products
            with patch.object(q.discovery,'randrange',return_value=0),patch.object(q.discovery,'randint',return_value=3):
                return self.e.checked(q.handle_success_quest("guest-A",20001,quest_level=1,
                    extra=dict(add_reward_item=100,items_drop=[],echo_replay=not auto), echo_replay=auto))
        with self.db.packet():
            outcome=victory(auto=True)
            allowed={97200,97201,97202,97203,96200}
            from WorldUtilities.item_handler import item_type_num_for_index
            for key in ('get_items_drop','get_quest_Items','total_remain_items'):
                for item in outcome[key]:
                    i=item['item_index']
                    self.assertTrue(i in allowed or item_type_num_for_index(i) in (301,302),i)
            for i in (30005,55005,97510,98762):
                self.assertEqual(self.items(i),before[i])
            for i in (97201,97002,97102,96200):
                self.assertGreater(self.items(i),before[i])
            self.assertEqual(outcome['get_bone'],0)
            manual=victory(auto=False)
            self.assertTrue(set(products)<={r['item_index'] for r in manual['total_remain_items']})

    def test_94_campaign_100_use_repeat_and_exact_receipt(self):
        from WorldUtilities.item_handler import item_type_num_for_index
        self.play()
        f=self.order(1,20062,6,n=100)
        def counts():
            bag=Counter()
            for i in self.player()['inventory']:
                bag[i['item_index']]+=i['item_count']
            return bag
        before=counts()
        result=self.post(f)
        self.assertEqual(result[:1],['R'])
        self.assertEqual(result[3],'100')
        self.assertEqual(result[6:8],['0','0'])
        self.assertGreater(int(result[4]),0)
        drops=counts()-before
        self.assertTrue(drops)
        self.assertEqual(drops,{int(it.split(':')[0]):int(it.split(':')[1]) for it in result[8].split(',')})
        for i in drops:
            self.assertTrue(i in (97200,97201,97202,97203,96200) or item_type_num_for_index(i) in (301,302))
        self.db._load()
        self.assertEqual(self.post(f)[:14],result[:14])
        self.assertEqual(counts()-before,drops)
        self.assertEqual(self.player()[self.e.KEY]['uses'][0],0)
