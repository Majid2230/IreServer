using System;
using UnityEngine;

namespace Ire
{
    // Inject three calls in MonsterController: Attach after Reset,
    // Steer before MoveTo, Sequence before Attack. All other rigs pass through.
    public sealed class BossDance : UnityEngine.MonoBehaviour
    {
        enum Route { Hook, Switch, Wake, Crescent, Pincer, Orbit, Spear, Cross }
        enum Shape { Wake, Bell, Gate, Well, Anvil, Crown, Cross, Orbit }

        // Beat selection follows the encounter’s phase. Each entry is a whole
        // sequence supported by that actor's behavior tree and rig. A/B = the
        // two light attacks, 1..6 = skill slots. Never append to a native queue.
        sealed class Score
        {
            public readonly Color color;
            public readonly Route route;
            public readonly Shape first, last;
            public readonly Command[][] beats;
            public readonly int side;
            public Score(int rgb, Route r, int s, Shape a, Shape b,
                         string opener, string middle, string end)
            {
                color = new Color(((rgb >> 16) & 255) / 255f, ((rgb >> 8) & 255) / 255f, (rgb & 255) / 255f);
                route = r; side = s; first = a; last = b;
                beats = new Command[][] { Decode(opener), Decode(middle), Decode(end) };
            }
            static Command[] Decode(string text)
            {
                var result = new Command[text.Length];
                for (int j = 0; j < text.Length; j++)
                {
                    char c = text[j];
                    result[j] = c == 'A' ? Command.Attack1 : c == 'B' ? Command.Attack2 :
                        (Command)((int)Command.Skill1 + c - '1');
                }
                return result;
            }
        }

        // Ordered exactly as RIFTS, WORLDS in bosses.py. Keep special phase,
        // summon and ranged selections outside the replacement schedule.
        static readonly Score[] scores = {
            new Score(0x42efd0, Route.Hook,     1, Shape.Wake,  Shape.Cross, "AA",  "2A",  "BAA"),  // Neris
            new Score(0xffc763, Route.Switch,  -1, Shape.Bell,  Shape.Bell,  "AB",  "11",  "33"),   // Torv
            new Score(0x95b9d1, Route.Pincer,   1, Shape.Gate,  Shape.Gate,  "BA",  "3A",  "3B"),   // Breakwater
            new Score(0x6ce5fb, Route.Wake,    -1, Shape.Well,  Shape.Wake,  "4",   "6",   "4"),    // Vey
            new Score(0x93e872, Route.Orbit,    1, Shape.Bell,  Shape.Orbit, "BA",  "2",   "BAA"),  // Bell
            new Score(0xff714f, Route.Spear,   -1, Shape.Wake,  Shape.Wake,  "AB",  "3B",  "1AA"),  // Serit
            new Score(0xffdb58, Route.Cross,    1, Shape.Anvil, Shape.Anvil, "1",   "2",   "6"),    // Orren
            new Score(0xff9152, Route.Crescent,-1, Shape.Bell,  Shape.Bell,  "AA",  "AB",  "3AA"),  // Crucible
            new Score(0xfc5879, Route.Pincer,   1, Shape.Gate,  Shape.Crown, "AB",  "3",   "ABA"),  // Cinder Bride
            new Score(0xfcb185, Route.Switch,   1, Shape.Cross, Shape.Wake,  "AA",  "BA",  "BBB"),  // Ashmouth
            new Score(0xb68afa, Route.Orbit,   -1, Shape.Crown, Shape.Orbit, "BA",  "4",   "6"),    // Ophir
            new Score(0xafedff, Route.Spear,    1, Shape.Wake,  Shape.Cross, "BB",  "BAA", "BAAA"), // Comet
            new Score(0xdd9bff, Route.Hook,    -1, Shape.Bell,  Shape.Well,  "AA",  "5",   "11"),   // Throne
            new Score(0x7e9eff, Route.Crescent, 1, Shape.Anvil, Shape.Orbit, "AA",  "BB",  "BBA"),  // Astronomer
            new Score(0xffde8b, Route.Cross,   -1, Shape.Bell,  Shape.Well,  "BA",  "6A",  "BBA"),  // Sun
            new Score(0x9bede6, Route.Wake,     1, Shape.Wake,  Shape.Cross, "AB",  "BB",  "AAA"),  // Salt
            new Score(0xf96c31, Route.Orbit,   -1, Shape.Gate,  Shape.Gate,  "BA",  "3",   "BAA"),  // Coals
            new Score(0xc6a1ff, Route.Switch,   1, Shape.Bell,  Shape.Well,  "BA",  "AA",  "AAB")   // Noon
        };

        static int Profile(int id)
        {
            if (id == 181018) return 12;
            if (id >= 181000 && id < 181015) return id - 181000;
            if (id >= 182000 && id < 182003) return id - 182000;
            int n = id - 181101;
            if (n >= 0 && n < 55 && n % 20 < 15) return 15 + n / 20;
            return -1;
        }

        MonsterController owner;
        GameMgr game;
        Score score;
        int id, profile, beat, cast;
        bool lesson, firstPaint;
        float elapsed, cooldown, lastProbe, warning, progress, linger;
        float assessAt, lastRange, releaseUntil;
        NavMeshPath path;
        Vector3 probe, lastGoal;
        bool probeOk;
        public float Casting { get { return count>0 && warning>0 && progress<warning ? progress/warning : 0f; } }
        public float Discharge { get { return count>0 && progress>=warning ? Mathf.Clamp01(linger/.29f) : 0f; } }
        public bool Direct,Holding;
        // Index order follows scenes and bounties. A zero final threshold
        // means the fight ends in its second form, including at zero HP.
        static readonly int[] middleAt={
            52,48,43,74,66, 58,65,78,64,59, 61,73,75,67,80,
            71,76,60, 55,44,50,60,47,53,45,58,78,65,74,66};
        static readonly int[] finalAt={
            0,0,0,40,29, 0,28,45,36,30, 27,33,25,42,40,
            32,44,20, 0,0,0,0,0,0,0,21,41,33,46,23};
        public static int FinalStage(int design){
            return design<0||design>=finalAt.Length?0:finalAt[design]==0?1:2;
        }
        public static int StageFor(int design,float hp,bool lesson){
            if(lesson || design<0 || design>=middleAt.Length)return 0;
            if(hp>middleAt[design]/100f)return 0;
            return finalAt[design]!=0&&hp<=finalAt[design]/100f?2:1;
        }
        public int Stage { get { return Phase; } }
        int Phase { get { return StageFor(profile,owner.HP.NormalizedHP,lesson); } }

        public static void Attach(MonsterController actor)
        {
            if (actor == null) return;
            int index = Profile(actor.MonsterIndex);
            var component = actor.GetComponent<BossDance>();
            if (index < 0)
            {
                if (component != null) component.enabled = false;
                return;
            }
            if (component == null) component = actor.gameObject.AddComponent<BossDance>();
            if (component == null) return;
            component.Initialize(actor, index);
        }

        void Initialize(MonsterController actor, int index)
        {
            Direct=Holding=false;
            owner = actor; id = actor.MonsterIndex; game = Util.GetGameManager();
            profile = index; score = scores[index]; lesson = id >= 182000;
            elapsed = warning = progress = linger = 0f;
            beat = cast = count = 0;
            cooldown = lesson ? 7f : 5f + (profile % 3) * .65f;
            lastProbe = -5f; assessAt = releaseUntil = 0f;
            lastRange = float.MaxValue; probeOk = false;
            enabled = true;
            firstPaint = true;
            CaptureSkin();
            UnityEngine.Debug.Log("[Ire] combat attached " + id);
        }

        bool Active()
        {
            return owner != null && owner.MonsterIndex == id && owner.HP != null &&
                owner.HP.IsAlive && owner.DetectDistance > 0f && game != null &&
                !game.IsSuspend && !owner.IsFalling && !owner.IsPartAttacking &&
                !owner.IsBackAttacking && owner.Status != null && !owner.Status.IsGroggy &&
                !owner.Status.IsAbnormalActivate(AbnormalType.Stun) &&
                !owner.Status.IsAbnormalActivate(AbnormalType.Explosion) &&
                owner.CharacterAnimation != null && !owner.CharacterAnimation.IsPause();
        }

        static BossDance Live(MonsterController actor)
        {
            if (actor == null || Profile(actor.MonsterIndex) < 0) return null;
            var b = actor.GetComponent<BossDance>();
            return b != null && b.enabled && b.Active() ? b : null;
        }

        public static Command[] Sequence(MonsterController actor, Command[] cmds)
        {
            if (cmds == null || cmds.Length == 0 ||
                (cmds[0] != Command.Attack1 && cmds[0] != Command.Attack2)) return cmds;
            BossDance b = Live(actor);
            if (b == null || b.Direct || actor.TargetController == null || !string.IsNullOrEmpty(actor.custom_state_name)
                || !actor.CharacterAnimation.IsNeutral() || !actor.TargetController.IsTargetable()
                || (actor.commandQueue.Count > 0 && actor.commandQueue.Peek() >= 0))
                return cmds;
            float range = (b.profile == 13 || b.profile == 17) ? 5f : 7f;
            if (actor.GetTargetDistance() > range) return cmds;
            Vector3 aim = actor.TargetController.CachedTransform.position - actor.CachedTransform.position;
            aim.y = 0;
            if (Vector3.Dot(actor.CachedTransform.forward, aim.normalized) < .5f) return cmds;
            // Alternate with the native repertoire. Allow the original tree
            // to keep its own phase transitions, positionals and punishments.
            int cycle = b.lesson ? 4 : b.Phase == 0 ? 3 : 2;
            if (b.beat++ % cycle != 0) return cmds;
            if (b.lesson && b.score.beats[0].Length > cmds.Length) return cmds;
            return b.score.beats[b.Phase];
        }

        // Only offset ordinary pursuit. Each curve returns to a straight
        // approach and fades near contact, so it cannot strand the enemy
        // outside its minimum attack range.
        float Bend()
        {
            float t = elapsed * (1f + Phase * .11f);
            float segment = t % 3.6f, sign = (beat + cast) % 2 == 0 ? 1 : -1;
            float value;
            switch (score.route)
            {
                case Route.Hook: value = segment < 1.8f ? 1.1f : -.22f; break;
                case Route.Switch: value = Mathf.Sin(t * 2.8f); break;
                case Route.Wake: value = Mathf.Sin(t * 1.75f + beat); break;
                case Route.Crescent: value = sign * Mathf.Sin(segment * .872665f); break;
                case Route.Pincer: value = sign * (segment < 1.4f ? .87f : .18f); break;
                case Route.Orbit: value = 1.1f * sign; break;
                case Route.Spear: value = segment < .95f ? sign * 1.25f : 0f; break;
                default: value = sign * Mathf.Cos(segment * 1.745329f); break;
            }
            return value * score.side * (lesson ? .52f : 1f);
        }

        public static Vector3 Steer(MonsterController actor, Vector3 pos)
        {
            BossDance b = Live(actor);
            if (b!=null && b.Direct && b.Holding) return actor.CachedTransform.position;
            if (b == null || actor.TargetController == null || actor.naviAgent == null ||
                !actor.naviAgent.enabled || !actor.naviAgent.isOnNavMesh ||
                (actor.TargetController.CachedTransform.position - pos).sqrMagnitude > .25f) return pos;
            return b.Pursue(pos);
        }

        Vector3 Pursue(Vector3 target)
        {
            Vector3 start = owner.CachedTransform.position;
            Vector3 delta = target - start;
            if (Mathf.Abs(delta.y) > 1.5f) return target;
            delta.y = 0;
            float distance = delta.magnitude;
            if (distance < 5.5f || distance > 32f) return target;
            // Never route around the target indefinitely. If a flank has not
            // closed the distance in 1.2s, give the native pursuit a full beat.
            if (elapsed < releaseUntil) return target;
            if (elapsed >= assessAt)
            {
                bool stalled = elapsed - lastProbe < .5f && distance >= lastRange - .3f;
                lastRange = distance;
                assessAt = elapsed + 1.2f;
                if (stalled)
                {
                    releaseUntil = assessAt;
                    probeOk = false;
                    return target;
                }
            }
            // BM_Chase submits a new destination every fixed step. Limit path
            // solves to four a second even when the target changes direction.
            if (elapsed - lastProbe < .25f)
                return probeOk && (target - lastGoal).sqrMagnitude < 1f ? probe : target;
            lastGoal = target; lastProbe = elapsed; probeOk = false;
            float offset = Mathf.Min(3.35f, (distance - 5.5f) * .56f) * Bend();
            if (Mathf.Abs(offset) < .2f) return target;
            Vector3 lateral = Vector3.Cross(Vector3.up, delta / distance);
            Vector3 waypoint = target + lateral * offset - delta.normalized * Mathf.Abs(offset) * .27f;
            NavMeshHit hit;
            if (!NavMesh.SamplePosition(waypoint, out hit, .9f, -1)) return target;
            if (Mathf.Abs(hit.position.y - target.y) > .9f || !Util.IsOnGround(hit.position)) return target;
            if (path == null) path = new NavMeshPath();
            if (!NavMesh.CalculatePath(start, hit.position, -1, path) ||
                path.status != NavMeshPathStatus.PathComplete) return target;
            Vector3[] points = path.corners;
            float length = 0f;
            for (int n = 1; n < points.Length; n++) length += Vector3.Distance(points[n-1], points[n]);
            if (length > distance * 1.45f || points.Length < 2) return target;
            probe = hit.position; probeOk = true;
            return probe;
        }

        // Marks are recorded once, in world space. Their positions cannot
        // follow a dodge. The outer ring and inner safe circle use the same
        // radii for the forecast and for the single contact check.
        struct Mark
        {
            public Vector3 center;
            public float radius;
            public bool hollow;
            public int seen, drawnFrame;
            public float visible;
        }
        readonly Mark[] marks = new Mark[4];
        const float Eye = .54f;
        int count;
        Texture2D disk, rim, halo;
        Material[] skins;
        Color[] baseColors, glints;
        int tintedPhase;

        void CaptureSkin()
        {
            SkinnedMeshRenderer[] pieces = owner.GetComponentsInChildren<SkinnedMeshRenderer>();
            skins = new Material[pieces.Length];
            baseColors = new Color[pieces.Length]; glints = new Color[pieces.Length];
            for (int i=0; i<pieces.Length; i++)
            {
                // The game already creates per-actor material instances here
                // for damage flashes. Do not change the source shared asset.
                if (pieces[i].sharedMaterial == null) continue;
                Material mat = pieces[i].material;
                skins[i] = mat;
                if (mat.HasProperty("_Color")) baseColors[i] = mat.GetColor("_Color");
                if (mat.HasProperty("_SpecColor")) glints[i] = mat.GetColor("_SpecColor");
            }
            Tint(0);
        }

        void Tint(int phase)
        {
            if (skins == null) return;
            tintedPhase = phase;
            for (int i=0; i<skins.Length; i++)
            {
                Material m = skins[i];
                if (m == null) continue;
                if (m.HasProperty("_Color"))
                {
                    Color c = baseColors[i];
                    Color accent = score.color * Mathf.Max(.75f, c.maxColorComponent);
                    accent.a = c.a;
                    m.SetColor("_Color", phase < 0 ? c : Color.Lerp(c, accent, .31f + .115f * phase));
                }
                if (m.HasProperty("_SpecColor"))
                    m.SetColor("_SpecColor", phase < 0 ? glints[i] : Color.Lerp(glints[i], score.color, .65f));
            }
        }

        void MarkAt(Vector3 place, float radius, bool hollow)
        {
            if (count >= marks.Length || !Util.IsOnGround(place)) return;
            marks[count++] = new Mark { center = Util.GetGroundContact(place), radius = radius, hollow = hollow };
        }

        void Cast(MoveController target)
        {
            int phase = Phase;
            Vector3 at = target.CachedTransform.position, source = owner.CachedTransform.position;
            Vector3 aim = at - source; aim.y = 0;
            if (aim.sqrMagnitude < .04f || aim.sqrMagnitude > 576f) return;
            aim.Normalize();
            Vector3 side = Vector3.Cross(Vector3.up, aim) * score.side;
            Shape shape = phase == 0 || (phase == 1 && cast % 2 == 0) ? score.first : score.last;
            if (phase == 2 && (profile == 12 || profile == 14 || profile == 17) && cast % 2 == 0)
                shape = Shape.Bell;
            count = 0;
            float r = lesson ? 1.3f : 1.55f + .12f * phase;
            switch (shape)
            {
                case Shape.Bell:
                    MarkAt(source, lesson ? 4.3f : 5.7f + phase * .3f, true);
                    break;
                case Shape.Gate:
                    // A walkable corridor remains between the two gates.
                    MarkAt(at + side * (r + .75f), r, false);
                    MarkAt(at - side * (r + .75f), r, false);
                    break;
                case Shape.Well:
                    MarkAt(profile == 12 || profile == 14 || profile == 17 ? source : at, r * 1.55f, false);
                    break;
                case Shape.Anvil:
                case Shape.Orbit:
                case Shape.Crown:
                    int points = shape == Shape.Crown ? 4 : 3;
                    Vector3 origin = shape == Shape.Crown ? source : at;
                    float orbit = shape == Shape.Crown ? 3.65f : 2.3f;
                    float angle = cast * 37f;
                    for (int i=0; i<points; i++)
                    {
                        float arc = (angle + i * 360f / points) * Mathf.Deg2Rad;
                        Vector3 dir = side * Mathf.Sin(arc) + aim * Mathf.Cos(arc);
                        MarkAt(origin + dir * orbit, r * (shape == Shape.Orbit ? .95f : 1.1f), false);
                    }
                    break;
                default:
                    Vector3 line = shape == Shape.Wake ? aim : side;
                    MarkAt(at, r, false);
                    MarkAt(at - line * r * 1.92f, r, false);
                    if (!lesson) MarkAt(at + line * r * 1.92f, r, false);
                    break;
            }
            if (count == 0) return;
            cast++;
            warning = lesson ? 2.75f : 2.15f - phase * .16f;
            progress = 0f; linger = 0f;
        }

        bool InMark(Vector3 position, int frame)
        {
            for (int i = 0; i < count; i++)
            {
                Mark m = marks[i];
                // A visible neighbor cannot authorize an off-camera mark.
                if (m.seen < 6 || m.visible < .8f || frame - m.drawnFrame > 2) continue;
                Vector3 diff = position - m.center;
                if (Mathf.Abs(diff.y) > 1.75f) continue;
                float ds = diff.x * diff.x + diff.z * diff.z;
                // Leave a small grace band on both projected edges.
                float outer = m.radius * .94f, inner = m.radius * (Eye + .05f);
                if (ds <= outer * outer && (!m.hollow || ds >= inner * inner)) return true;
            }
            return false;
        }

        // Run the same resistance, invulnerability, guard and critical
        // checks as an ordinary hit. A floor warning is pressure, never
        // a substitute for the boss's main damage.
        sealed class MarkDamage : Affect_Damage
        {
            readonly float cap;
            public MarkDamage(float maximum) { cap = maximum; }

            protected override void CalculateDamage()
            {
                base.CalculateDamage();
                if (physicalDamage > cap && physicalDamage > 0f)
                    DecreaseDamage(Mathf.FloorToInt(cap * 10000f / physicalDamage));
            }
        }

        void Resolve()
        {
            // Skip contact if the warning never rendered or the camera was
            // lost. A slow emulator gets the same chance to react as a phone.
            if (!Active() || game.Players == null || Camera.main == null) return;
            int power = lesson ? 700 : 1450 + 180 * Phase;
            SDataAffect data = new SDataAffect {
                Name = "TidalMark", Type = AffectType.Damage, NumDot = 1,
                AttackRate = power, ElementRate = power, AbnormalRate = 0, Force = 0,
                Hitanistep = 0, Defensible = true, GuardAttackLevel = 1,
                Parryable = false, Fatal = false, HoldTime = 0,
                EffectName = string.Empty, EffectDummyName = string.Empty
            };
            // Companions and the player can be caught in the same mark.
            // Overlapping marks resolve only once per character.
            var victims = game.Players.ToArray();
            for (int i=0; i<victims.Length; i++)
            {
                if (game == null || game.IsSuspend || owner == null || !owner.HP.IsAlive) break;
                var target = victims[i];
                if (target == null || target == owner || target.HP == null || !target.HP.IsAlive ||
                    target.Status == null || target.Status.IsGroggy ||
                    target.CharacterAnimation == null || target.CharacterAnimation.IsUntouchable() ||
                    target.IsNetPlayer() || target.IsBackAttacking || target.IsPartAttacking ||
                    target.IsFalling || !target.IsTargetable() || !InMark(target.CachedTransform.position, Time.frameCount)) continue;
                if (target.HP.IsInvincible)
                {
                    CombatView.ScriptedDodge(game, target, false);
                    continue;
                }
                Vector3 incoming = target.CachedTransform.position - owner.CachedTransform.position;
                // Helpers do not see player warnings or deliberately dodge
                // them. Their exposure is smaller than the player's.
                float limit = lesson ? .06f : target == game.LocalPlayer ? .17f : .08f;
                var damage = new MarkDamage(target.HP.maxHealth * limit);
                damage.Init(owner, target, ActionType.Floor, data, incoming, false);
                target.AddAffect(damage);
            }
        }

        void Update()
        {
            if (game != null && game.CurProcess == GameMgr.GameProcess.Pause) return;
            if (Time.deltaTime <= 0f) return;
            if (Direct){count=0; elapsed+=Time.deltaTime; return;}
            if (!Active())
            {
                count = 0;
                cooldown = Mathf.Max(3f, cooldown);
                return;
            }
            if (skins == null) CaptureSkin();
            if (Phase != tintedPhase) Tint(Phase);
            float dt = Mathf.Min(Time.deltaTime, .12f);
            elapsed += dt;
            if (count == 0)
            {
                cooldown -= dt;
                if (cooldown > 0 || owner.TargetController == null ||
                    owner.CharacterAnimation.IsUntouchable()) return;
                cooldown = 1f;
                Cast(owner.TargetController);
            }
            else if (progress < warning)
            {
                progress += dt;
                if (progress >= warning)
                {
                    Resolve();
                    linger = .29f;
                }
            }
            else if ((linger -= dt) <= 0f)
            {
                cooldown = lesson ? 13f : 10.5f + profile % 4 * .75f - Phase * 1.1f;
                count = 0;
            }
        }

        // Draw the forecast with IMGUI so it works on the original mobile
        // renderer without any new shader dependency. Texture alpha marks
        // a passable center, a glowing border and eight compass ticks.
        static Texture2D Seal(bool hollow, bool edgeOnly)
        {
            const int size = 96;
            Color[] pixels = new Color[size*size];
            for (int y=0; y<size; y++)
            for (int x=0; x<size; x++)
            {
                float dx = (x + .5f) / (size*.5f) - 1f;
                float dy = (y + .5f) / (size*.5f) - 1f;
                float d = Mathf.Sqrt(dx*dx+dy*dy);
                if (d > 1f || (hollow && d < Eye)) continue;
                bool tick = Mathf.Min(Mathf.Abs(dx),Mathf.Abs(dy)) < .014f ||
                            Mathf.Abs(Mathf.Abs(dx) - Mathf.Abs(dy)) < .02f;
                float alpha = d > .963f ? .97f : 0f;
                if (!edgeOnly)
                {
                    if (hollow && d < Eye + .024f) alpha = .91f;
                    else if (tick && d > .79f) alpha = 1f;
                    else if (d > .89f && d < .907f) alpha = .85f;
                    else alpha = Mathf.Max(alpha, .095f + d*d*.16f);
                }
                pixels[y * size + x] = new Color(1f, 1f, 1f, alpha);
            }
            var tex = new Texture2D(size, size, TextureFormat.RGBA32, false);
            tex.SetPixels(pixels);
            tex.Apply();
            return tex;
        }

        void OnGUI()
        {
            if (count == 0 || Event.current.type != EventType.Repaint || !Active()) return;
            Camera cam = Camera.main;
            if (cam == null) return;
            if (rim == null) rim = Seal(false, true);
            float fraction = Mathf.Clamp01(progress / warning);
            Color previous = GUI.color;
            Matrix4x4 previousMatrix = GUI.matrix;
            try
            {
                GUI.matrix = Matrix4x4.identity;
                for (int i=0; i<count; i++)
                {
                    Mark m = marks[i];
                    Vector3 mid = cam.WorldToScreenPoint(m.center);
                    if (mid.z <= .1f) continue;
                    Vector3 right = cam.transform.right;
                    right.y = 0; right.Normalize();
                    Vector3 ahead = Vector3.Cross(right, Vector3.up);
                    Vector3 far = cam.WorldToScreenPoint(m.center + ahead * m.radius);
                    Vector3 near = cam.WorldToScreenPoint(m.center - ahead * m.radius);
                    Vector3 side = cam.WorldToScreenPoint(m.center + right * m.radius);
                    if (near.z <= .1f || far.z <= .1f) continue;
                    // In perspective the projected center shifts toward
                    // the near edge and the two tangent points spread.
                    float factor = cam.orthographic ? 1f : mid.z / Mathf.Sqrt(far.z * near.z);
                    float w = Mathf.Abs(side.x - mid.x) * factor, h = Mathf.Abs(far.y - near.y) * .5f;
                    float x = (far.x + near.x) * .5f, y = Screen.height - (far.y + near.y) * .5f;
                    if (w < 3 || h < 2 || x+w < 0 || x-w > Screen.width || y+h < 0 || y-h > Screen.height)
                        continue;
                    if (m.hollow && halo == null) halo = Seal(true, false);
                    if (!m.hollow && disk == null) disk = Seal(false, false);
                    Color c = Color.Lerp(score.color, new Color(1f,.29f,.09f), fraction*fraction);
                    if (linger > 0) c = new Color(1f,.87f,.64f,linger / .29f);
                    GUI.color = c;
                    GUI.DrawTexture(new Rect(x-w,y-h,w*2f,h*2f), m.hollow ? halo : disk);
                    float scale = Mathf.Lerp(m.hollow ? Eye : .12f, 1f, fraction);
                    w *= scale; h *= scale;
                    GUI.color = Color.Lerp(c, Color.white, .5f);
                    GUI.DrawTexture(new Rect(x-w,y-h,w*2f,h*2f), rim);
                    // Track the warm-up per zone. Very slow frames cannot
                    // consume an entire warning before the next repaint.
                    if (m.drawnFrame != Time.frameCount)
                    {
                        if (Time.frameCount - m.drawnFrame > 2) { m.seen = 0; m.visible = 0f; }
                        m.drawnFrame = Time.frameCount;
                        m.seen++;
                        m.visible += Mathf.Min(Time.deltaTime, .12f);
                        marks[i] = m;
                        if (firstPaint)
                        {
                            firstPaint = false;
                            UnityEngine.Debug.Log("[Ire] combat forecast " + id);
                        }
                    }
                }
            }
            finally { GUI.color = previous; GUI.matrix = previousMatrix; }
        }

        void OnDisable()
        {
            count = 0;
            Tint(-1);
            skins = null; baseColors = null; glints = null;
            // Keep pooled actors free of generated texture allocations.
            ReleaseSeals();
        }

        void OnDestroy() { ReleaseSeals(); }

        void ReleaseSeals()
        {
            if (disk != null) Destroy(disk);
            if (rim != null) Destroy(rim);
            if (halo != null) Destroy(halo);
            disk = rim = halo = null;
        }
    }
}
