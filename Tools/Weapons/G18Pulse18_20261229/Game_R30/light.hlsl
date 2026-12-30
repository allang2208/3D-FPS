// Straight radiance and extinction. The material graph applies exposure,
// soft depth contact and premultiplication once. Each sample fades inside the UV.
float r2=dot(card,card);
float mask=1.-smoothstep(.68,.985,r2);
[branch] if(mask<=0.)return float4(0.,0.,0.,0.);
float proximity=smoothstep(10.,85.,DepthCM)*lerp(.50,1.,smoothstep(55.,205.,ViewCM));
float3 base=IonTint.rgb;
float3 cool=lerp(float3(.030,.17,.63),float3(.51,.005,.079),exec);
float3 hot=lerp(float3(.53,.99,1.),float3(1.,.30,.084),exec);
float3 pearl=lerp(float3(.94,1.,1.),float3(1.,.87,.61),exec);
float3 night=lerp(float3(.006,.022,.069),float3(.069,.007,.026),exec);

[branch] if(groupID==0u)
{
    // An irregular flash, not a persistent fire sprite. A soft dark edge
    // separates the cyan light from the background in bright daylight.
    float age=max(0.,seconds-releaseTime);
    float kick=1.-smoothstep(.021,.157,age);
    float2 flow=card*.39+float2(salt,.29)-float2(.14,.95)*seconds;
    float4 tex=Texture2DSampleLevel(Plasma,PlasmaSampler,frac(flow),0);
    float2 q=card+(tex.rg-.5)*(.054+.17*age);
    float rr=dot(q,q);
    float core=exp2(-rr*lerp(29.,12.,smoothstep(0.,.05,age)));
    float penumbra=exp2(-5.*rr)*(.53+.47*tex.r);
    float ignite=kick*(1.-.73*gather);
    float3 beam=lerp(night,base,saturate(penumbra*1.91+core));
    beam+=base*(1.48*tex.r+1.19)*penumbra+pearl*(6.25*core+.46*tex.g*penumbra);
    float alpha=saturate(.94*core+.66*penumbra+.10*tex.r);
    return float4(beam*ignite,alpha*mask*proximity*kick);
}
[branch] if(groupID==1u)
{
    // Airborne ionised residue behind the individual grains. Only this thin
    // layer uses two texture taps. Roughen both edges of each small cloud.
    float2 uv=card*float2(.28,.32)+dice.xy;
    float2 travel=float2(.12,-.23)*fraction;
    float4 a=Texture2DSampleLevel(Cloud,CloudSampler,frac(uv+travel),0);
    float4 b=Texture2DSampleLevel(Plasma,PlasmaSampler,frac(uv*1.43+(a.rg-.5)*.19-travel),0);
    float v=.68*a.r+.32*b.g;
    float rim=1.-smoothstep(.12,.97,r2+.41*(v-.5));
    float body=smoothstep(.18+.38*fraction,.81+.22*fraction,v+.28*rim);
    float lit=saturate(.46*b.r+.42*a.b+.22*(1.-card.y));
    float3 vapor=lerp(night,cool,.16+.40*lit);
    vapor+=base*lit*(.44+.96*body)*(1.-fraction);
    return float4(vapor,mask*proximity*envelope*rim*body*.39);
}

// Fine point spread with a sharply focused inner kernel. Brief facet glints
// and the larger fragment silhouettes stay distinct from the drifting ash.
float sparkle=saturate(.5+.5*cos(seconds*(22.+31.*dice.z)+42.*dice.w));
float glint=pow(sparkle,8.);
float heat=1.-fraction;
float hueShift=saturate(dice.x*.71+heat*.29);
float3 hue=lerp(cool,base,hueShift);
float3 tint=lerp(hue,hot,.69*heat*heat+.27*glint);
float3 warm=lerp(float3(1.,.68,.24),float3(1.,.47,.105),exec);
tint=lerp(tint,warm,step(.898,dice.y)*(.66+.24*exec));
float focus=exp2(-r2*(groupID==4u?12.:18.));
float halo=exp2(-4.6*r2);
float3 rgb;
float alpha;
if(groupID==2u)
{
    // Asymmetric chipped crystal. Faces rotate through a hard white reflection
    // while the silhouette loses energy at the edges.
    float2 p=card*float2(1.25,1.58);
    float planeA=dot(p,float2(.79,.47))-.43;
    float planeB=dot(p,float2(-.48,.85))-.25-.14*dice.w;
    float planeC=dot(p,float2(-.71,-.60))-.36;
    float planeD=dot(p,float2(.32,-.94))-.36;
    float sd=max(max(planeA,planeB),max(planeC,planeD));
    float aa=clamp(.58*fwidth(sd),.018,.26);
    float facet=1.-smoothstep(-aa,aa,sd);
    float ridge=exp2(-58.*pow(abs(p.x+.48*p.y-.042),2.))*facet;
    float shine=saturate(.31+.72*glint-.42*p.y+.26*p.x);
    rgb=lerp(hue,tint,shine)*(.8+1.84*facet)+pearl*(.61*facet+2.9*ridge+1.43*glint*halo);
    alpha=saturate(.93*facet+.43*halo);
}
else
{
    float dust=groupID==4u?1.:0.;
    float burn=(.74+1.86*heat+1.64*glint)*(1.-.44*dust);
    rgb=tint*(.65+burn*halo)+pearl*focus*(1.1+2.6*heat+glint);
    alpha=saturate(.94*focus+(.56-.23*dust)*halo)*(.84+.16*sparkle);
}
return float4(rgb,mask*alpha*envelope*proximity);
