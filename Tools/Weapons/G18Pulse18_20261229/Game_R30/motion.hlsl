// World-space positions relative to the server hit, in cm. Rest positions
// match the 8 x 8 x 5 lattice in PulsePlasmaGeometry.inl. Its native bounds
// contain the entire deformed cloud, including a tangent hit at a wall.
float3 home=float3(float(ionID&7u)*96.,float((ionID>>3u)&7u)*96.,float(ionID>>6u)*168.)-336.;
home.xy+=card;
float distScale=clamp(ViewCM/1280.,1.,2.30);
float nearScale=lerp(.44,1.,smoothstep(32.,205.,ViewCM));
float3 n=normalize(HitAxis.xyz+float3(0.,0.,.00001));
float3 viewX=ResolvedView.ViewRight;
float3 viewY=ResolvedView.ViewUp;
[branch] if(groupID==0u)
{
    // Rapid luminous ignition. Gives way to the open centre within a few frames.
    float k=max(0.,seconds-releaseTime);
    float radius=(23.+51.*(1.-exp(-21.*k))+37.*gather)*nearScale;
    radius*=1.-smoothstep(.135,.192,k);
    return n*4.+(viewX*card.x+viewY*card.y)*radius-home;
}
// Reject detail in the vertex stage. Keep a stable subset at all quality levels.
float count=groupID==1u?3.+8.*Detail:groupID==2u?13.+19.*Detail:
            groupID==3u?30.+138.*Detail:16.+92.*Detail;
uint startID=groupID==1u?1u:groupID==2u?12u:groupID==3u?44u:212u;
[branch] if(float(ionID-startID)>=floor(count+.5) || envelope<=0.)return -home;

float3 tangent=normalize(cross(abs(n.z)<.94?float3(0.,0.,1.):float3(0.,1.,0.),n));
float3 up=cross(n,tangent);
// Nine uneven ejection sectors, each carrying a moving bank of smaller
// satellites. Vary the angular momentum with the event, not with the camera.
float fan=float(ionID%9u);
float2 cluster=frac((fan+.5)*float2(.381966,.715497)+salt*float2(9.176,5.773));
float spin=cluster.y>.50?1.:-1.;
float spread=groupID==3u?.58:groupID==4u?1.85:.94;
float az=(fan+.74*(cluster.x-.5))*.6981317+salt*6.2831853+spread*(dice.x-.5);
float lift=clamp(.13+.60*cluster.y+.62*(dice.z-.5),.04,.92);
float speed,drag,weight,size;
if(groupID==1u) { speed=240.+410.*dice.x; drag=5.2; weight=.02; size=20.+20.*dice.z; }
else if(groupID==2u) { speed=670.+695.*dice.z; drag=3.5+1.65*dice.y; weight=.74; size=3.4+4.25*dice.x; }
else if(groupID==3u) { speed=(595.+520.*cluster.x)*(.66+.60*dice.x); drag=3.8+2.45*dice.z; weight=.28+.48*dice.w; size=1.45+2.9*dice.z; }
else { speed=178.+402.*dice.z; drag=3.85+3.05*dice.y; weight=.065; size=1.38+2.0*dice.w; }

float clock=flight*(1.+.12*exec);
float ease=(1.-exp(-drag*clock))/drag;
float reach=speed*ease;
float spiral=spin*(groupID==4u?1.92:.76)*smoothstep(0.,.54,clock);
az+=spiral+.48*spin*(1.-gather)*exec;
float3 radial=tangent*cos(az)+up*sin(az);
float3 side=cross(n,radial);
float3 direction=radial*sqrt(saturate(1.-lift*lift))+n*lift;
float3 pos=direction*(reach+(34.+97.*dice.w)*pull)+n*(2.+4.*dice.x);
// Transverse, correlated eddies separate the packets gradually. The
// execution opens from an inward spiral rather than reversing gravity.
float tumble=11.*clock+6.2831853*cluster.x+1.1*dice.y;
pos+=side*(sin(tumble)*(.11+.12*dice.y)*reach);
pos+=n*(sin(tumble*1.37)*min(.077*reach,9.));
pos.z+=GravityZ*weight*(clock-ease)/drag;
if(groupID==4u)pos.z+=(29.+73.*dice.x)*clock;
if(groupID==1u)pos.z+=64.*clock*clock;
float plane=dot(pos,n);
pos+=n*max(0.,1.5-plane);
pos*=min(1.,287.*rsqrt(max(dot(pos,pos),1.)));
float theta=dice.w*6.2831853+spin*flight*(6.+10.*dice.z);
float2 axis=float2(cos(theta),sin(theta));
float stretch=1.;
if(groupID==2u)
{
    stretch=.81+.77*dice.z;
    size*=.72+.28*abs(cos(theta*1.68));
}
if(groupID==3u)
{
    // Finite shutter footprint. No rods, ribbons or long screen rays.
    float3 velocity=direction*speed*exp(-drag*clock)+side*(50.*spin)+float3(0.,0.,GravityZ*weight*ease);
    float2 screen=float2(dot(velocity,viewX),dot(velocity,viewY));
    axis=normalize(screen+.01*axis);
    stretch=1.+min(1.1,length(screen)*.0011);
}
float2 xy=card;
xy.x*=stretch;
xy=axis*xy.x+float2(-axis.y,axis.x)*xy.y;
float grow=groupID==1u?.67+.77*fraction:1.-.36*fraction;
size*=nearScale*grow*sqrt(envelope);
if(groupID!=1u)size*=distScale;
return pos+(viewX*xy.x+viewY*xy.y)*size-home;
