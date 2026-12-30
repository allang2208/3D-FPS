// P18 R26. All inputs except UV and depth are uniform for this draw.
// Unlit straight alpha. Depth fade and inverse exposure live in the material graph.
float t=max(0.,AgeSec);
float red=saturate(Execution);
float nearGain=lerp(.27,1.,smoothstep(48.,205.,SceneDepthCM));
float3 hue=ExplosionTint.rgb;
float3 cobalt=lerp(float3(.035,.108,.53),float3(.41,.004,.072),red);
float3 graphite=lerp(float3(.008,.019,.043),float3(.036,.005,.022),red);
float3 frost=lerp(float3(.70,.985,1.),float3(1.,.45,.19),red);
float3 pearl=lerp(float3(.985,.995,1.),float3(1.,.90,.66),red);

// Surface charge. Five short, overlapping folds anchored to the contact.
// Variant is charge fraction here and Execution carries the pulse envelope.
[branch] if(LayerKind>2.5)
{
    float patchID=floor(UV.x);
    float2 uv=float2(frac(UV.x),UV.y);
    float2 q=uv*2.-1.;
    float2 coord=uv*float2(.28,.43)+patchID*float2(.24,.47);
    float4 n=Texture2DSampleLevel(Plasma,PlasmaSampler,frac(coord+float2(-t*.38,t*.25)),0);
    float ribbon=abs(q.y+.32*(n.r-.52)+.24*q.x*q.x);
    float shell=exp2(-3.*ribbon*ribbon)*(1.-smoothstep(.34,1.,abs(q.x)));
    float glint=exp2(-47.*ribbon*ribbon)*saturate(.18+n.g+n.r*.55);
    float3 glass=lerp(hue*(.23+1.14*n.r),float3(.89,.98,1.),.63*glint);
    float feather=1.-smoothstep(.58,.99,abs(q.y));
    return float4(glass*(1.5+Variant*2.45+glint*1.6),nearGain*shell*feather*red*(.51+.45*Variant));
}

[branch] if(t>=.72)return float4(0.,0.,0.,0.);

// Fractured metallic grains. Each small prism has a short, directional
// specular catch followed by a much longer, tinted afterglow.
[branch] if(LayerKind>1.5)
{
    float age=saturate((t-.035*red)/(.48+.22*UV.x));
    float light=saturate(.50+.50*cos((24.+17.*UV.x)*t+UV.x*46.+UV.y*2.8));
    float spark=pow(light,9.);
    float3 face=lerp(cobalt,hue,.2+.8*UV.y);
    float3 edge=lerp(frost,float3(1.,.62,.20),step(.81,UV.x)*(1.-red));
    float3 color=lerp(face,edge,saturate(.56+.4*UV.y-.8*age));
    color=lerp(color,pearl,.89*spark);
    float alpha=smoothstep(0.,.06,age)*(1.-smoothstep(.46,1.,age));
    return float4(color*(1.2+2.9*(1.-age)+5.2*spark),nearGain*alpha*(.65+.34*UV.y));
}

// Two speeds of curling gas. The folds are oriented in the hit plane,
// so the wake lifts off walls as well as ground. Light their turning edges.
[branch] if(LayerKind>.5)
{
    float patchID=floor(UV.x);
    float inner=step(7.5,patchID);
    float seed=frac(.618034*patchID+Variant);
    float2 uv=float2(frac(UV.x),UV.y);
    float age=saturate((t-.013-.038*red-.038*seed-.066*inner)/(.43+.11*seed+.09*inner));
    float alive=smoothstep(0.,.17,age)*(1.-smoothstep(.41,1.,age));
    float2 feather=smoothstep(float2(.0,.0),float2(.155,.13),min(uv,1.-uv));
    float coverage=alive*feather.x*feather.y;
    [branch] if(coverage<.001)return float4(0.,0.,0.,0.);
    float2 q=uv-.5;
    float2 flow=uv*float2(.53,.39)+seed*float2(1.65,.49)+float2((inner-.5)*.39,-.46)*age;
    float4 a=Texture2DSampleLevel(Cloud,CloudSampler,frac(flow),0);
    float2 warp=(a.gr-.5)*float2(.25,.32);
    float4 b=Texture2DSampleLevel(Cloud,CloudSampler,frac(flow*1.93+warp+float2(.045,.27)*age),0);
    float4 heat=Texture2DSampleLevel(Plasma,PlasmaSampler,frac(flow*1.21-warp+float2(.09,-.28)*age),0);
    float turb=a.r*.49+b.r*.30+heat.r*.21;
    float curve=uv.y+.22*q.x*q.x+warp.y*.46+.13*(b.g-.5);
    float crest=.52+.23*age+.065*sin(seed*16.+2.6*q.x);
    float lip=curve-crest;
    float ash=smoothstep(.2,.94,age);
    float bulb=1.-length(q*float2(1.56,1.63)+warp);
    float density=.63*bulb+.91*turb-.39*ash;
    float extinction=smoothstep(.24,.86,density);
    float lit=saturate(.51*a.b+.44*b.b+.35*heat.g+.25-.33*curve);
    float edge=exp2(-117.*lip*lip)*(.21+.79*lit);
    float bloom=exp2(-17.*lip*lip)*lit;
    float torn=smoothstep(.25,.68,turb+.18*b.g-.22*ash);
    float3 shadow=lerp(graphite,cobalt,.13+.52*lit);
    float3 body=lerp(shadow,hue,.10+.46*lit+.35*bloom);
    body*=.44+.62*lit;
    body+=hue*(1.35*bloom+.47*heat.r)*torn;
    body+=lerp(hue,frost,.65)*edge*(.66+2.35*torn)*(1.-ash);
    float alpha=coverage*saturate(extinction*.62+edge*torn*.32);
    return float4(lerp(body,shadow,.77*ash),nearGain*alpha);
}

// A hot compressed kernel followed by an open flow field. Warp the
// simulation UVs, not the screen, to keep its silhouette pinned to the victim.
float2 p=UV*2.-1.;
float r2=dot(p,p);
float feather=1.-smoothstep(.55,.97,r2);
[branch] if(feather<=0.)return float4(0.,0.,0.,0.);
float pre=red*(1.-smoothstep(.002,.044,t));
float impact=max(0.,t-.038*red);
float life=saturate(impact/(.72-.038*red));
float rise=1.-exp2(-19.*impact);
float turn=(Variant-.5)*1.18+(.5-Variant)*rise*.55;
float sn=sin(turn),cs=cos(turn);
float2 q=float2(cs*p.x-sn*p.y,sn*p.x+cs*p.y);
q.x*=Variant>.5?-1.:1.;
float4 mist=Texture2DSampleLevel(Cloud,CloudSampler,frac(q*.43+float2(Variant+.027*t,.38+.39*Variant-.32*t)),0);
float2 offset=(mist.gr-.5)*(.069+.106*life);
float4 plasma=Texture2DSampleLevel(Plasma,PlasmaSampler,frac(q*.53+float2(.41+Variant,.50-.26*impact)+offset),0);
float2 curl=offset+(plasma.rg-.5)*.069;
float radius=length(q+curl);
float size=.38+.65*rise+.17*pre;
float2 st=(q+curl)*float2(.342,.273)/size+float2(.5,.726-.052*life);
float2 pad=smoothstep(float2(0.,0.),float2(.042,.042),min(st,1.-st));
float frame=63.*(.68*life+.32*life*life);
float i=floor(frame),j=min(i+1.,63.);
float2 tile0=float2(fmod(i,8.),floor(i/8.));
float2 tile1=float2(fmod(j,8.),floor(j/8.));
float2 tileUV=(4.5+saturate(st)*247.)/256.;
float4 a=Texture2DSampleLevel(Atlas,AtlasSampler,(tile0+tileUV)*.125,0);
float4 b=Texture2DSampleLevel(Atlas,AtlasSampler,(tile1+tileUV)*.125,0);
float4 f=lerp(a,b,frac(frame));
float flame=saturate(f.r);
float smoke=saturate(f.b);
float shade=saturate((f.a-.19)*1.49);
float heat=saturate(f.g*.56+.25*sqrt(flame)+.19*plasma.r);
float vein=smoothstep(.21,.78,plasma.r*.64+plasma.g*.30+mist.r*.38);
float decay=1.-smoothstep(.43,.985,life);
float cool=smoothstep(.09,.40,impact);
float breakup=1.-.89*smoothstep(.09,.27,impact)*exp2(-10.*r2);
float density=1.-exp(-4.*flame-1.9*smoke);
float flow=saturate(.70*flame+.34*smoke+.32*heat+.19*vein);
float folds=exp2(-84.*(flow-.51)*(flow-.51))*smoothstep(.12,.72,vein+.3*shade);
float3 shadow=lerp(graphite,cobalt,.08+.37*shade);
float3 vapor=lerp(shadow,hue,.16+.56*shade+.21*vein)*(.46+.85*shade);
float3 shell=lerp(vapor,shadow,.86*cool)+hue*folds*(1.08-.85*cool);
float luminous=pow(saturate(.89*heat+.25*vein),2.)*sqrt(saturate(flame*2.05));
float3 fire=lerp(hue,frost,smoothstep(.47,.86,heat+.21*vein))*luminous*(2.+2.7*shade+1.5*vein);
float3 color=(shell+fire)*(.34+.66*rise);
float coverage=saturate(density*(.66+.31*vein))*decay*breakup*pad.x*pad.y;
// A sub-frame hit must still read at 30 Hz. Keep the strongest values
// inside a narrow moving caustic and let the centre reopen quickly.
float pressure=1.-smoothstep(.036,.164,impact);
float core=exp2(-r2*lerp(132.,33.,rise))*pressure*(1.-.69*pre);
float pocket=radius-(.047+.315*rise+.128*pre)+.053*(vein-.5);
float caustic=exp2(-196.*pocket*pocket)*pressure*(.16+.84*vein);
float halo=exp2(-11.*r2)*pressure;
float flash=saturate(core+.79*caustic+.26*halo);
color=lerp(color,lerp(hue,pearl,saturate(.22+1.3*core+.7*caustic))*(1.8+5.7*core+2.8*caustic),flash);
return float4(color,nearGain*feather*saturate(coverage+flash*(1.-coverage)));
