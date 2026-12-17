// Rose pollen: soft point, coloured fringe and a short glint at birth.
float2 p=LocalPos.xy*.02;
float age=saturate(Phase);
p.y*=lerp(1.22,.96,age);
float r=length(p);
float bright=1.-smoothstep(.10,.32+min(.18,fwidth(r)*.34),r);
float outer=exp2(-5.6*r*r)*(1.-smoothstep(.73,1.,r));
float rays=exp2(-41.*abs(p.y)-4.*abs(p.x))+exp2(-41.*abs(p.x)-5.*abs(p.y));
rays*=1.-smoothstep(.0,.42,age);
float flicker=.9+.1*cos(6.283185*(age*1.5+Variety));
float3 base=lerp(float3(1.,.008,.18),float3(1.,.085,.48),Variety);
float3 color=lerp(base,float3(1.,.50,.72),bright*.56);
float aim=smoothstep(.008,.038,length((Viewport.xy-.5)*float2(1.5,1.)));
float alpha=saturate(bright*.62+.56*outer+.32*rays)*Strength*lerp(.22,1.,aim);
return float4(color*(1.48+bright*.89+rays*.34)*flicker/max(Eye,.01),saturate(alpha));
