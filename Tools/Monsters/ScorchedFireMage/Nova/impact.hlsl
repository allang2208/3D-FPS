// A contact-locked floor pulse. The three data channels drive the ignited
// branches, a broken halo of powder and bright nodes on the outward front.
float2 p = UV * 2 - 1;
float r = length(p);
float t = max(0, Burst);
float4 mark = Texture2DSample(Arc,ArcSampler,UV);
float4 stone = Texture2DSample(Field,FieldSampler,p*.64+.32);
float warp = (stone.a-.5)*.075;
float3 violet = float3(.068,.024,.52);
float3 blue = float3(.008,.127,.98);
float3 hot = float3(.21,.88,1.75);
float s = t*5.9-r-warp;
float arrive = smoothstep(-.060,.025,s);
float ignite = arrive * (1-smoothstep(.018,.58,t));
float streak = exp2(-abs(s)*8.8);
float outer = exp2(-abs(s)*69.);
float bloom = exp2(-r*7.5)*exp2(-t*9);
float heart = exp2(-r*r*243.)*exp2(-t*11.);
float a = atan2(p.y,p.x);
float rays = pow(saturate(.5+.5*sin(a*27+cos(8*a)*4+stone.a*1.6)),18);
float after = exp2(-abs(s-.49)*17);
float tail = max(0,1-r);
// Separate glowing branches from their soft halo; the ground between cracks
// stays visible through both the strike and the trailing pulse.
float filigree = smoothstep(.26,.86,mark.r) * (.21+.79*stone.a);
float front = smoothstep(.52,.95,mark.b) * pow(saturate(stone.a+.27),3);
float3 L = hot*(3.45*heart + .34*outer + front*.62*streak);
L += blue*(1.85*bloom + .12*streak*mark.g + .26*after*stone.a);
L += lerp(violet,hot,saturate(.08+streak))*(filigree*1.15*ignite + mark.a*front*.31*ignite);
L += (hot*filigree*.56+blue*stone.r*.44+violet*rays*.86)*streak;
L += blue*pow(tail,2)*rays*ignite*.38;
float opacity=(1-smoothstep(.78,.99,r))*(1-smoothstep(.44,.74,t))*smoothstep(7,48,DepthCM);
return float4(L*clamp(Inv.x,.43,1.66),opacity);
