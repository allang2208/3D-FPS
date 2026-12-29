// Per-vertex sleeve transport. CPD is shared by shell, piping and return.
// Two 11-bit values per float. Channel 0 is the mid ring, 1 the free hem.
float w = saturate(Mask.r + Mask.g);
if (w <= 0.0001) return float3(0,0,0);
bool rightSide = Mask.g > Mask.r;
float3 lag = rightSide ? LagR : LagL;
float3 axis = rightSide ? AxisR : AxisL;
float3 delta = RelPos - (rightSide ? AnchorR : AnchorL);
axis *= rsqrt(max(dot(axis,axis),1e-6));
float3 radial = delta - dot(delta,axis)*axis;
radial *= rsqrt(max(dot(radial,radial),1e-5));
float along = min(0.0,dot(lag,axis));
float3 swing = lag - dot(lag,axis)*axis;
float drive = dot(swing,radial);
float3 shear = swing - radial*drive;
float fallback = max(-0.18,min(drive,0.0)*0.14) + max(0.0,drive);
float aux = rightSide ? Extra.y : Extra.x;
if (aux < 1.0) return w*(radial*fallback + 0.68*shear + axis*along);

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

// Invert the authored nonlinear sleeve weight approximately. Quadratic
// interpolation is continuous over the UV/section cuts and the rolled lip.
float t = saturate(sqrt(w)*(0.729+0.271*w));
float sag = t*((4.0-4.0*t)*mid+(2.0*t-1.0)*tip);
float compression = saturate((-drive*0.94-along*2.7)/scale);
float bunch = compression*t*(1.0-t);
float bias = cs2.y*0.93 + cs3.x*0.47;
float crease = bunch*(0.23+0.53*sin(14.6*t+bias+compression*1.1));
float spread = lerp(sag, fallback*w,0.17) + crease;
float outward = clamp(spread,-0.15*min(1.0,scale),1.46);
float tuck = clamp(along*w - 0.21*bunch,-0.31,0.0);
float3 result = radial*outward + axis*tuck + shear*(0.48*w);
return result*min(1.0,2.30*rsqrt(max(dot(result,result),1e-4)));
