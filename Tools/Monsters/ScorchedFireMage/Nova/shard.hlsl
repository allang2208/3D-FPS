// Crystal scales have actual bevels and a fine etched inner edge.
float2 p=abs(UV*2-1);
float d=max(p.x,p.y);
float rim=smoothstep(.79,.98,d);
float edge=exp2(-abs(d-.68)*63);
float4 flake=Texture2DSample(Field,FieldSampler,UV*.17+.14);
float f=saturate(abs(dot(normalize(VNorm),normalize(Sight))));
float glint=pow(f,18);
float flash=step(0,Burst)*exp2(-max(Burst,0)*5);
float3 c=lerp(float3(.009,.032,.33),float3(.018,.26,.96),flake.a*.64+glint*.36);
c+=float3(.037,.57,1.34)*(rim*.85+edge*.75+flake.r*.69);
c+=float3(.37,1.,1.4)*(.56*glint+rim*pow(1-f,3)*1.45+flake.b*1.6);
return float4(c*(1.12+.65*Charge+1.7*flash)*clamp(Inv.x,.45,1.64),
              (.51+.32*rim+.1*glint)*smoothstep(28,125,DepthCM));
