// Per-vertex sleeve transport. CPD is shared by shell, piping and return.
// Two 11-bit values per float. Channel 0 is the mid ring, 1 the free hem.
float w = saturate(Mask.r + Mask.g);
if (w <= 0.0001) return float4(0,0,0,0);
bool rightSide = Mask.g > Mask.r;
float3 lag = rightSide ? LagR.xyz : LagL.xyz;
float3 axis = rightSide ? AxisR.xyz : AxisL.xyz;
float3 delta = RelPos - (rightSide ? AnchorR.xyz : AnchorL.xyz);
axis *= rsqrt(max(dot(axis,axis),1e-6));
float3 radial = delta - dot(delta,axis)*axis;
radial *= rsqrt(max(dot(radial,radial),1e-5));
float along = min(0.0,dot(lag,axis));
float3 swing = lag - dot(lag,axis)*axis;
float drive = dot(swing,radial);
float3 shear = swing - radial*drive;
float fallback = max(-0.18,min(drive,0.0)*0.14) + max(0.0,drive);
float aux = rightSide ? Extra.y : Extra.x;
if (aux < 1.0) return float4(w*(radial*fallback + 0.68*shear + axis*along),0);

float4 p = rightSide ? R0 : L0;
float4 q = rightSide ? R1 : L1;
float4 hi = floor(p/2048.0);
float4 lo = (p-hi*2048.0-1024.0)/512.0;
hi = (hi-1024.0)/512.0;
float4 upper = floor(q/2048.0);
float4 lower = (q-upper*2048.0-1024.0)/512.0;
upper = (upper-1024.0)/512.0;
float s = floor(aux/2048.0);
float3 basis = float3(lower.w,upper.w,(aux-2048.0*s-1024.0)/512.0);
float scale = clamp((s-1024.0)/512.0,0.55,1.4);
basis -= axis*dot(axis,basis);
basis *= rsqrt(max(1e-5,dot(basis,basis)));
float2 cs = float2(dot(radial,basis),dot(radial,cross(axis,basis)));
float2 cs2 = float2(cs.x*cs.x-cs.y*cs.y,2.0*cs.x*cs.y);
float2 cs3 = float2(cs.x*cs2.x-cs.y*cs2.y,cs.x*cs2.y+cs.y*cs2.x);
float4 first = float4(1.0,cs,cs2.x);
float3 last = float3(cs2.y,cs3);
float mid = dot(first,lo)+dot(last,lower.xyz);
float tip = dot(first,hi)+dot(last,upper.xyz);

// The extra lanes encode the damped shortening and flexion vector.
// Weight uses the same distance field on both sides of the rolled lip.
float t = saturate(sqrt(w)*(0.729+0.271*w));
float sag = t*((4.0-4.0*t)*mid+(2.0*t-1.0)*tip);
float shortening = rightSide ? LagR.w : LagL.w;
float2 bend = rightSide ? float2(AnchorR.w,AxisR.w) : float2(AnchorL.w,AxisL.w);
float inside = dot(cs,bend);
float across = dot(float2(-cs.y,cs.x),bend);
float press = saturate(0.16 + shortening + 0.54*inside - 0.28*drive/scale);
float slack = saturate(0.24 + 0.76*press + 0.11*cs3.y);
float loose = saturate(0.5 - drive/scale);
float depth = 0.18 + 0.82*slack;

// Oblique folds gather just behind the stitched band. Only one narrower
// return reaches the trim. Peaks move as the sleeve is shortened.
float a = t - (0.365 + 0.104*cs.y - 0.041*cs2.x + 0.045*across - 0.062*press);
float b = t - (0.637 - 0.075*cs.x + 0.036*cs3.y - 0.053*press);
float c = t - (0.831 - 0.034*cs2.y + 0.044*across - 0.039*press);
float foldA = exp2(-a*a*70.0);
float foldB = exp2(-b*b*142.0);
float foldC = exp2(-c*c*201.0);
float valley = saturate(0.98*exp2(-pow(abs(b+0.107),2.0)*189.0) +
                        0.76*exp2(-pow(abs(c+0.081),2.0)*300.0));
float taper = smoothstep(0.0,0.24,t)*(1.0-smoothstep(0.84,1.0,t));
float folds = taper*depth*(foldA*(0.42+0.19*cs2.x)+foldB*(0.52-0.19*cs.y)
                         +foldC*(0.19+0.11*loose)-0.16*valley);
// Torsion and off-axis load corrugate the free rim rather than sliding
// a rigid ring. The inner clearance is relative to each authored rig.
float rim = smoothstep(0.46,1.0,t);
float flutter = (0.10 + press*0.17)*(cs3.y+0.38*cs2.x)*rim;
float spread = 0.88*sag + 0.22*fallback*w + scale*(folds+flutter+rim*0.17);
float floorCm = -0.145*min(scale,1.0);
float outward = clamp(spread,floorCm,1.87*min(scale,1.0));
float tuck = scale*(w*(0.07 + 0.68*press + 0.16*inside + 0.12*cs2.y)
                  + 0.17*depth*foldB*taper);
float slide = clamp(along*w-tuck,-1.16*scale,0.0);
float3 result = radial*outward + axis*slide + shear*(0.52*w);
float shade = depth*taper*(0.44*valley-0.075*foldA-0.105*foldB-0.065*foldC);
return float4(result*min(1.0,2.38*rsqrt(max(dot(result,result),1e-4))),shade);
