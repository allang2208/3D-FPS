// Swept strip. UV.x winds six times around its circumference, UV.y follows
// the wake, crest and lip. Break up the crest without flattening it to a wall.
float b=max(Burst,0);
float u=UV.x, v=UV.y;
float curl=Texture2DSample(Field,FieldSampler,float2(u*.5,v*.57-b*.28)).a-.5;
float mist=Texture2DSample(Field,FieldSampler,float2(u*2+curl*.24,v*1.12-b*1.38)).a;
float4 fine=Texture2DSample(Field,FieldSampler,float2(u*5+curl*.31,v*2.8-b*.65));
float turbulence=curl*.24+(mist-.5)*.082;
float r=v+turbulence;
float ridge=exp2(-abs(r-.782)*56);
float foam=exp2(-abs(r-.715)*10.5)*(.31+mist*1.3);
float lip=exp2(-abs(v-.89+curl*.046)*110);
float ridge2=exp2(-abs(v-.33+turbulence*.7)*68);
float spray=exp2(-abs(r-.60)*6.8)*pow(saturate(mist*1.22+fine.a*.33),3);
float wind=pow(saturate(.5+.5*cos(74*r+curl*8+b*8)),4);
float3 L=float3(.006,.048,.66)*(foam*1.18+spray*.58);
L+=float3(.023,.21,1.25)*(foam*.74+ridge2*1.3+spray*wind+.13*mist);
L+=float3(.13,.72,1.51)*(ridge*1.52+lip+spray*fine.b*3);
float fade=smoothstep(0,.42,v)*(1-smoothstep(.87,.993,v))*(1-smoothstep(.80,1.16,b));
fade*=smoothstep(16,150,DepthCM);
float alpha=saturate(.15*foam+.1*spray+.2*ridge+.12*lip+.05*mist);
return float4(min(14,L/max(.105,alpha))*clamp(Inv.x,.46,1.52),alpha*fade);
