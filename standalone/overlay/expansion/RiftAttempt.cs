using System;
using System.Collections.Generic;
using BMNet;

namespace Ire
{
    // PurePacket derives the PID from ToString() and JsonFx serializes the
    // runtime fields, even when WebController drains its queue as object.
    // Keep the BMNet request type on the wire and add one optional JSON field.
    public static class RiftAttempt
    {
        [Serializable] public sealed class Start : Req_CreateCrack
        {
            public string ire_attempt = Guid.NewGuid().ToString("N");
            public override string ToString() { return typeof(Req_CreateCrack).FullName; }
        }
        [Serializable] public sealed class Victory : Req_SuccessCrack
        {
            public string ire_attempt = Token();
            public bool ire_repeat = RiftRepeat.Live(Util.GetGameManager());
            public override string ToString() { return typeof(Req_SuccessCrack).FullName; }
        }
        [Serializable] public sealed class Defeat : Req_FailCrack
        {
            public string ire_attempt = Token();
            public override string ToString() { return typeof(Req_FailCrack).FullName; }
        }

        // Camp shows a network error without logging back in. Only a lost
        // response can authorize the next identical start to reuse its ID.
        // Keep no player preference or callback reference across sessions.
        static Start pending;
        static bool lost;

        public static void Sending(object value)
        {
            if(value is Req_Login || value is Req_CrackOpen || value is Req_CrackJoin){
                pending=null;lost=false;
                return;
            }
            var start=value as Start;
            if(start==null || start==pending)return;
            // Snapshot before serialization. The Camp UI reuses its party list.
            if(start.friends!=null)start.friends=new List<long>(start.friends);
            if(lost && pending!=null && pending.crack_index==start.crack_index &&
               pending.crack_level==start.crack_level && SameParty(pending.friends,start.friends))
                start.ire_attempt=pending.ire_attempt;
            pending=start;lost=false;
        }

        static bool SameParty(List<long> a,List<long> b)
        {
            if(a==null || b==null)return a==b;
            if(a.Count!=b.Count)return false;
            for(int i=0;i<a.Count;i++)if(a[i]!=b[i])return false;
            return true;
        }

        public static void Dropped(object value)
        {
            if(pending!=null && Object.ReferenceEquals(pending,value))lost=true;
        }

        // The native CrackSection assigns the successful reply to GameMgr.response.
        // Keep the token on that exact scene, never on a global "last request".
        sealed class Scene : Res_CreateCrack { public string token; }

        public static Req_CreateCrack Create(ref Action<object> receiver)
        {
            var request = new Start();
            var receive = receiver;
            receiver = delegate(object value) {
                if(request==pending){pending=null;lost=false;}
                var reply = value as Res_CreateCrack;
                if(reply!=null && reply.error_code==0 && reply.crack_index==request.crack_index &&
                   reply.crack_level==request.crack_level)
                    value = Bind(reply, request.ire_attempt);
                receive(value);
            };
            return request;
        }

        internal static Res_CreateCrack Bind(Res_CreateCrack reply, string id)
        {
            return new Scene {
                token=id, crack_index=reply.crack_index, crack_level=reply.crack_level,
                boss_data=reply.boss_data, comrade_data=reply.comrade_data, character_buff=reply.character_buff
            };
        }

        internal static string Token()
        {
            var scene = GameMgr.response as Scene;
            return scene==null ? "" : scene.token;
        }
        public static Req_SuccessCrack Success() { return new Victory(); }
        public static Req_FailCrack Fail() { return new Defeat(); }
    }
}
