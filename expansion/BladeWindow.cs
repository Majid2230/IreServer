using UnityEngine;

namespace Ire
{
    // The actor's weapon dummy is replaced by mesh sockets. Keep only the
    // part of the moving blade that actually paints a trail. Evaluate once
    // on the advertised contact frame, never during charge or recovery.
    public sealed class BladeWindow
    {
        const float Span=.12f;
        struct Sample {
            public float time;
            public Vector3 tip,heel;
        }
        readonly Sample[] taps=new Sample[24];
        int count,head;
        public void Clear(){count=head=0;}

        public void Add(float time,Vector3 tip,Vector3 heel){
            if(count>0 && (time<taps[head].time || time-taps[head].time>.17f))Clear();
            if(count>0 && taps[head].time!=time)head=(head+1)%taps.Length;
            else if(count>0)count--;
            taps[head]=new Sample{time=time,tip=tip,heel=heel};
            if(count<taps.Length)count++;
        }

        // Closest point on a line segment to a vertical capsule's axis.
        // Project to the horizontal plane inside the cylinder, otherwise
        // project to the nearer end cap. This includes a zero-length stroke.
        static Vector3 Nearest(Vector3 a,Vector3 b,Vector3 center,float half){
            Vector3 d=b-a,v=center-a;
            float flat=d.x*d.x+d.z*d.z;
            float u=flat>0?Mathf.Clamp01((v.x*d.x+v.z*d.z)/flat):0;
            float dy=d.y*u-v.y;
            if(Mathf.Abs(dy)>half && d.sqrMagnitude>0){
                v.y+=dy>0?half:-half;
                u=Mathf.Clamp01(Vector3.Dot(d,v)/d.sqrMagnitude);
            }
            return a+d*u;
        }
        public bool Touch(Vector3 center,float height,float radius,float edge,out Vector3 point){
            point=Vector3.zero;
            if(count==0 || height<=0 || radius<=0)return false;
            float half=Mathf.Max(0,height*.5f-radius);
            float reach=radius+edge;
            float limit=taps[head].time-Span;
            Sample newer=taps[head];
            for(int i=0;i<count;i++){
                Sample older=taps[(head-i+taps.Length)%taps.Length];
                float t=older.time<limit?(limit-older.time)/(newer.time-older.time):0;
                Vector3 tip=Vector3.Lerp(older.tip,newer.tip,t);
                Vector3 heel=Vector3.Lerp(older.heel,newer.heel,t);
                // Sample strips along the moving contact edge. Sweep each
                // strip continuously in time so a fast hand cannot tunnel.
                float length=Mathf.Max((heel-tip).magnitude,(newer.heel-newer.tip).magnitude);
                int n=Mathf.Clamp(Mathf.CeilToInt(length/.1f),1,32);
                for(int j=0;j<=n;j++){
                    float s=j/(float)n;
                    Vector3 q=Nearest(Vector3.Lerp(newer.tip,newer.heel,s),
                                      Vector3.Lerp(tip,heel,s),center,half);
                    Vector3 gap=q-center;
                    gap.y-=Mathf.Clamp(gap.y,-half,half);
                    if(gap.sqrMagnitude<=reach*reach){point=q;return true;}
                }
                if(older.time<=limit)break;
                newer=older;
            }
            return false;
        }
    }
}
