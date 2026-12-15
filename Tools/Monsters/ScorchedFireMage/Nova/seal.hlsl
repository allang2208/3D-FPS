// Three rings rotate at constant and opposite speeds. Atlas channels are
// separated by radius to keep halo ghosts out of the adjacent engravings.
float2 p=UV*2-1;
float r=length(p), a=atan2(p.y,p.x);
float t=saturate(Charge), b=max(Burst,0);
float s=5*t+b;
float r1=s*.17, r2=-s*.285, r3=s*.117;
float2 uv1=.5+.5*mul(float2x2(cos(r1),-sin(r1),sin(r1),cos(r1)),p);
float2 uv2=.5+.5*mul(float2x2(cos(r2),-sin(r2),sin(r2),cos(r2)),p);
float2 uv3=.5+.5*mul(float2x2(cos(r3),-sin(r3),sin(r3),cos(r3)),p);
float4 outside=Texture2DSample(Arc,ArcSampler,uv1);
float4 letters=Texture2DSample(Arc,ArcSampler,uv2);
float4 inside=Texture2DSample(Arc,ArcSampler,uv3);
float4 m=lerp(lerp(inside,letters,smoothstep(.623,.632,r)),outside,smoothstep(.861,.87,r));
float g=m.r+m.g+m.b;
float wind=Texture2DSample(Field,FieldSampler,p*.72+s*.064).a;
float shimmer=pow(saturate(.5+.5*cos(a*6+s*4.2)),10);
float inlay=saturate(1-abs(r-.754)*310);
float rim=exp2(-abs(r-.754)*26);
float pool=exp2(-abs(r-.722)*9)*(.23+.72*wind);
float flash=exp2(-b*12)*step(0,Burst);
float show=smoothstep(.0,.072,t)*(1-smoothstep(.14,.66,b));
float fill=smoothstep(r-.16,r+.06,t*6.8);
float brighten=.48+smoothstep(.11,.83,t)*.32+smoothstep(.88,1,t)*.28+flash*.64;
float3 L=float3(.005,.095,.65)*(pool+.5*rim)*1.3;
L+=float3(.032,.32,1.3)*(m.a*.85+rim*(.48+shimmer));
L+=lerp(float3(.035,.33,1.4),float3(.19,.92,1.63),shimmer)*(g*1.5+inlay*.83);
float mask=show*fill*(1-smoothstep(.964,.999,r))*smoothstep(7,40,DepthCM);
return float4(L*brighten*clamp(Inv.x,.45,1.83),mask);
