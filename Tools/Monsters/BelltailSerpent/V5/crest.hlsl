// UV sections are the bow, vortices, entrained dust, grit and torn lips.
// Motion = fraction of flight, gain, beat, seconds since the authoritative launch.
float band=floor(Field.x*.5);
float2 uv=saturate(float2(Field.x-band*2.,Field.y));
float2 p=uv*2.-1.;
float age=saturate(Motion.x);
float timeAir=Motion.w;
float travel=length(AbsPos.xy-Origin.xy);
float gate=1.-smoothstep(Origin.a-18.,Origin.a,travel);
float2 border=min(AbsPos.xy-Bounds.xy,Bounds.zw-AbsPos.xy);
if(Bounds.z>Bounds.x && Bounds.w>Bounds.y)gate*=smoothstep(0.,22.,min(border.x,border.y));
float gain=Motion.y*gate*smoothstep(18.,106.,EyeDistance);
float phase=Motion.z*2.75+timeAir*8.6;
float3 verdigris=float3(.068,.61,.53);
float3 gilt=float3(2.55,.86,.11);
float3 hot=float3(2.78,1.79,.69);
if(band>2.5 && band<3.5)
{
    float spark=pow(saturate(1.-dot(p,p)),1.6);
    float ember=smoothstep(.1,.94,sin(AbsPos.z*.51+phase*2.4));
    return float4(lerp(gilt,hot,ember),spark*gain*(.25+.72*ember)*smoothstep(.08,.36,age));
}
struct RollingAir
{
    float noise(float2 v)
    {
        float2 i=floor(v);
        float2 f=frac(v); f=f*f*(3.-2.*f);
        float4 n=frac(sin(dot(i,float2(12.9898,78.233))+float4(0.,12.9898,78.233,91.2228))*43758.55);
        return lerp(lerp(n.x,n.y,f.x),lerp(n.z,n.w,f.x),f.y);
    }
};
RollingAir air;
float2 root=float2(p.x*(8.+age*4.),p.y*3.6);
float whirl=sin(6.*p.x+phase+.84*sin(13.*p.x-phase));
float2 v=root+float2(.49*cos(p.y*4.-phase),.69*whirl-5.2*timeAir);
float large=air.noise(v);
float med=air.noise(v*2.27+float2(large*1.44,phase*.31));
float fine=air.noise(v*5.18+float2(phase*.29,med));
float fog=large*.49+med*.33+fine*.18;
float tips=1.-smoothstep(.78,1.,abs(p.x));
// Keep the same footprint in passes without screen-space derivatives.
float aa=clamp(EyeDistance*.000012,.004,.092);
float3 airTint=lerp(verdigris,gilt,.17+.56*age);
if(band>1.5 && band<2.5)
{
    float roll=uv.y-.42*(fog-.48);
    float dirt=smoothstep(.21,.69,fog)*(1.-smoothstep(.09,.93,roll))*smoothstep(.0,.12,uv.y);
    float flecks=pow(saturate(fine*.69+med*.71),6.)*exp2(-9.*abs(roll-.19));
    return float4(lerp(float3(.21,.123,.066),float3(.89,.59,.32),large)+.58*gilt*flecks,
                  gain*tips*(dirt*.47+flecks*.36)*smoothstep(.09,.37,age));
}
if(band>.5)
{
    float y=p.y+.39*(fog-.48)+.2*whirl;
    float coilRidge=1.-smoothstep(.015,.076+aa,abs(y));
    float eddy=exp2(-4.6*abs(y));
    float lobe=smoothstep(.0,.22,uv.x)*(1.-smoothstep(.72,1.,uv.x));
    float3 hue=lerp(verdigris,hot,.11+.52*coilRidge+.17*eddy);
    float filament=sin(26.*y+6.2*med-2.8*phase)*.5+.5;
    float opacity=band>3.5 ? .5*coilRidge+.37*eddy : .22*coilRidge+.36*eddy;
    opacity*=.71+.29*filament;
    return float4(hue,gain*opacity*lobe*(.17+.83*med)*smoothstep(.02,.15,age));
}
// Thin leading glint on the actual collision radius with a mottled wake.
// Deliberately leave openings between the ridges instead of filling a wall.
float rim=pow(saturate(1.-abs(dot(normalize(EyeVector.xyz),normalize(SurfaceNormal.xyz)))),2.4);
float t=abs(p.y-.042*whirl-(fog-.5)*.16);
float knife=1.-smoothstep(.009,.031+aa,t);
float crest=exp2(-21.*t);
float diffuse=exp2(-5.2*t);
float echo=exp2(-36.*abs(t-(.23+.14*large+.075*age)));
float veil=smoothstep(.31,.77,fog)*(1.-smoothstep(.41,.99,abs(p.y)));
float breaks=.48+.52*smoothstep(.18,.75,med);
float3 tint=airTint*(.18+.41*veil+rim*.32)+hot*(.52*knife+.38*crest)+gilt*.37*echo;
float a=(.66*knife+.23*crest+.23*echo)*breaks+.13*diffuse+.11*veil+.095*rim;
float side=1.-smoothstep(.84,1.,abs(p.y));
return float4(tint,gain*saturate(a)*side*(.24+.76*tips)*(1.-smoothstep(.963,1.,abs(p.x))));
