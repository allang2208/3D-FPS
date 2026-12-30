// Pulse 18 / Cold Steel. Local design units are pixels at 1080p.
// Draw the union of finite, round-ended segments. Coverage is a function
// of the actual pixel footprint, even for an almost vertical QRS complex.
struct FTraceInk
{
    float Seg2(float2 p,float2 a,float2 b)
    {
        float2 v=b-a;
        float2 q=p-a-v*saturate(dot(p-a,v)/max(dot(v,v),0.000001));
        return dot(q,q);
    }
    float RoundRect(float2 p,float2 halfSize,float radius)
    {
        float2 v=abs(p)-halfSize+radius;
        return length(max(v,0.))+min(max(v.x,v.y),0.)-radius;
    }
    float Edge(float dist,float aa)
    {
        return 1.-smoothstep(-aa,aa,dist);
    }
    void Coat(inout float4 surface,float3 rgb,float coverage)
    {
        float a=saturate(coverage);
        surface=lerp(surface,float4(rgb,1.),a);
    }
};
FTraceInk ink;
float2 p=UV*float2(196.,54.)-float2(98.,27.);
float aa=clamp(.58*max(fwidth(p.x),fwidth(p.y)),.22,1.20);
float ax=abs(p.x);
float phase=frac(Beat);
float3 tone=Signal.rgb;
float3 white=float3(.96,.99,1.);
float3 gold=float3(.80,.646,.323);
float3 charcoal=float3(.007,.010,.012);
float stack=saturate(Count/15.);
float pulseHit=stack*(1.-smoothstep(.018,.148,HitAge));
float release=step(.5,EventKind);
float finisher=step(1.5,EventKind);
float flash=release*(1.-smoothstep(.028,.34,ReleaseAge));
float discharge=release*(1.-smoothstep(.06,.40,ReleaseAge));
float collapse=release*(1.-smoothstep(.13,.405,ReleaseAge));
float radius=90.*(1.-pow(max(.0,1.-saturate(ReleaseAge/.38)),2.05));
float shock=discharge*exp2(-.015*pow(abs(ax-radius),2.));
float3 chroma=lerp(tone,lerp(float3(.54,.96,1.),float3(1.,.048,.078),finisher),release);
float3 light=lerp(chroma,white,.15+.43*flash);
float4 col=float4(0,0,0,0);
// Feathered, neutral contrast. No hard rectangular backplate.
ink.Coat(col,charcoal,.34*exp2(-.006*p.y*p.y)*(1.-smoothstep(58.,97.,ax)));
float envelope=1.-smoothstep(63.,83.,ax);
float cycle=116.-9.0*Stage;
float amp=(12.4+.95*Stage)*(1.-collapse);
float dx=(frac(p.x/cycle+phase+.405)-.405)*cycle;
float2 local=float2(dx,-p.y);
// Taper the actual anchors at the two terminals, not the fragment's
// distance field. This keeps the line width constant on entry and exit.
float centerX=p.x-dx;
float2 dims=float2(cycle,amp);
// Main lead with an asymmetric rise, a rounded R tip and a slower T wave.
// The terminal stage inserts a distinct second contraction at 95 ms.
float twin=smoothstep(3.15,4.,Stage);
float2 anchors[29]={
    float2(-.44,0.),float2(-.34,0.),float2(-.31,.017),float2(-.275,.104),
    float2(-.247,.131),float2(-.216,.092),float2(-.184,.012),float2(-.153,0.),
    float2(-.094,0.),float2(-.078,-.025),float2(-.062,-.137),float2(-.048,-.145),
    float2(-.035,.052),float2(-.018,.71),float2(-.008,.955),float2(0.,1.),
    float2(.009,.924),float2(.023,.42),float2(.048,-.315),float2(.059,-.361),
    float2(.071,-.267),float2(.092,-.032),float2(.107,0.),float2(.156,.004),
    float2(.195,.06),float2(.237,.183),float2(.272,.236),float2(.313,.208),
    float2(.377,.036)
};
float2 a=anchors[0]*dims;
float dist2=65536.;
// Corner cutting rounds the wave lobes and the turn into the R spike,
// while keeping the tip and each zero crossing on the designed timeline.
float2 prev=a;
[unroll] for(int k=1;k<29;++k)
{
    float2 b=anchors[k]*dims;
    b.y*=1.-smoothstep(63.,82.,abs(centerX+b.x));
    float trim=(k>=13 && k<=17)?.125:.2375;
    float2 first=lerp(prev,b,trim);
    float2 last=lerp(prev,b,1.-trim);
    dist2=min(dist2,ink.Seg2(local,a,first));
    dist2=min(dist2,ink.Seg2(local,first,last));
    a=last;
    prev=b;
}
float2 endT=float2(.405*cycle,0.);
dist2=min(dist2,ink.Seg2(local,a,endT));
a=endT;
float2 tail[8]={float2(.415,0.),float2(.432,-.06),float2(.452,.51),float2(.462,.59),
    float2(.472,.54),float2(.498,-.18),float2(.523,0.),float2(.64,0.)};
[unroll] for(int j=0;j<8;++j)
{
    float2 b=tail[j]*float2(cycle,amp*twin);
    b.y*=1.-smoothstep(63.,82.,abs(centerX+b.x));
    dist2=min(dist2,ink.Seg2(local,a,b));a=b;
}
float d=sqrt(max(0.,dist2));
float window=1.-smoothstep(81.,85.,ax);
float tipGlow=exp2(-.022*dot(local-float2(0.,amp),local-float2(0.,amp)))*envelope;
float hit=exp2(-104.*pow(min(phase,1.-phase),2.));
float echo=twin*exp2(-240.*pow(abs(phase-.288),2.));
float beatLight=saturate(hit+.62*echo);
float sweep=exp2(-.006*pow(abs(p.x-(phase-.5)*172.),2.))*(1.-release);
float peak=beatLight*(1.-release)*exp2(-.0028*ax*ax);
float energy=saturate(.38*tipGlow+.64*sweep+.64*peak+shock+.24*flash+.22*pulseHit);
float lineWidth=.83+.23*energy+.28*flash;
ink.Coat(col,charcoal,window*.74*ink.Edge(d-lineWidth-1.04,aa));
ink.Coat(col,chroma,window*(.12+.19*energy)*exp2(-.085*d*d));
ink.Coat(col,chroma,window*(.46+.30*energy)*exp2(-.54*d*d));
ink.Coat(col,lerp(chroma,white,.22*energy),window*ink.Edge(d-lineWidth,aa));
ink.Coat(col,lerp(light,white,.68),window*(.64+.36*energy)*ink.Edge(d-.33-.27*energy,aa));
// The glint travels with its crest. Discharge divides into two travelling
// highlights, without a full-field flash. Preserve the line under the glow.
float trigger=phase>.5?phase-1.:phase;
float2 flPos=lerp(float2(-trigger*cycle,-amp*.995),float2(radius*sign(p.x),0.),release);
float2 delta=p-flPos;
float hot=lerp(exp2(-(trigger<0.?460.:80.)*trigger*trigger),discharge,release);
float spark=exp2(-.17*dot(delta,delta));
float streak=exp2(-.013*delta.x*delta.x-1.7*delta.y*delta.y);
ink.Coat(col,chroma,window*hot*.42*exp2(-.032*dot(delta,delta)));
ink.Coat(col,white,window*hot*saturate(spark+streak*.77));
// Restrained machined end contacts, separate from the drawing area.
float2 e=float2(ax-85.,p.y);
float pad=abs(e.x)+abs(e.y);
ink.Coat(col,charcoal,ink.Edge(pad-3.25,aa));
ink.Coat(col,lerp(gold,white,shock),ink.Edge(pad-2.13,aa));
ink.Coat(col,charcoal,ink.Edge(pad-.89,aa));
float edge=ink.RoundRect(float2(ax-90.,p.y),float2(1.6,.46),.34);
ink.Coat(col,gold,.80*ink.Edge(edge,aa));
// R26. The marker meter is submitted separately below the trace with
// a dedicated MID. Feather the lower halo before the metal frame.
float falloff=1.-smoothstep(8.,12.,p.y);
return float4(col.rgb/max(.0001,col.a),saturate(col.a)*falloff);
