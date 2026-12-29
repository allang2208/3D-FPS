// UV0 follows the original continuous skirt from waist (0) to turned hem (1).
// Only detail displacement: the actual silhouette and contacts come from Chaos.
float t = saturate(ClothUV.y);
float weight = smoothstep(0.09,0.28,t)*(1.0-smoothstep(0.86,0.979,t))*saturate(Pose.w);
if (weight<1.e-5) return float4(0,0,0,0);
float az = 6.28318530718*ClothUV.x;
float2 ray = float2(sin(az),-cos(az));
float ca = ray.x, sa = ray.y;
float2 front = Forward.xy*rsqrt(max(dot(Forward.xy,Forward.xy),1.e-5));
// In the production body frame +X points toward the wearer's left.
float2 outward = float2(front.y,-front.x)*ca + front*sa;
float openness = saturate(dot(outward,SurfaceNormal.xy)*1.55);
float panel = smoothstep(-0.30,0.60,sa);
float knee = lerp(Pose.y,Pose.x,smoothstep(-0.32,0.32,ca));
float measured = lerp(Load.y,Load.x,smoothstep(-0.25,0.25,ca));
float ease = saturate(0.16 + 0.48*knee + 0.28*measured + 0.27*Load.z);
float bias = Pose.z*(t-0.22)*(0.43+0.31*ca);
float phase = az+bias+0.086*sin(3.0*az+2.3*t)+0.065*measured;
float free = smoothstep(0.21,0.70,t);
float fan = cos(8.0*phase+0.52*sin(2.0*az+3.2*t));
float narrow = cos(13.0*phase-1.7*t+0.62*ca);
float gather = 0.5+0.5*(fan*0.71+narrow*0.29);
float upper = t-(0.44-0.105*knee+0.083*ca+0.045*sin(4.0*phase));
float lower = t-(0.62-0.063*knee-0.094*ca-0.061*Pose.z);
float crest = exp2(-118.0*upper*upper) + 0.63*exp2(-151.0*lower*lower);
float trough = exp2(-172.0*(upper-0.105)*(upper-0.105));
float compression = panel*ease*(1.0-0.54*free);
float amplitude = (0.095+0.20*abs(Pose.z)+0.135*measured+0.085*Load.z)*free;
float travel = (0.37*compression*crest+gather*amplitude)*(1.0-0.62*Load.w*free);
// Attenuate folded or rear-facing normals. Never move toward the legs.
float shown = weight*openness*(0.54+0.46*panel);
float width = clamp(travel*shown*Forward.z,0.0,0.59);
float shade = shown*(0.22*compression*(trough-0.29*crest)+
                     0.10*(0.49-gather)*free*(0.4+ease));
return float4(float3(outward*width,0.0),clamp(shade,-0.056,0.145));
