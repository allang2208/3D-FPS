FoldSlopeWS = float3(0,0,0);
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


// Mid-body and piping travel independently. Project the three longitudinal
// modes at this meridian; one cloth field spans the three material charts.
float4 wave = rightSide ? WaveR : WaveL;
float3 endModes = rightSide ? float3(LagR.w,AnchorR.w,AxisR.w)
                            : float3(LagL.w,AnchorL.w,AxisL.w);
float3 meridian = float3(1,cs);
float centerDraw = clamp(dot(meridian,wave.xyz),0.0,0.67);
float edgeDraw = clamp(dot(meridian,endModes),0.0,1.25);
float twist = clamp(wave.w,-1.0,1.0);
float side = rightSide ? -1.0 : 1.0;
float t = saturate(sqrt(w)*(0.729+0.271*w));
float rim = smoothstep(0.58,1.0,t);
float t2 = t*t;
float t3 = t2*t;
float sag = t*((4.0-4.0*t)*mid+(2.0*t-1.0)*tip);
float draw = t*((4.0-4.0*t)*centerDraw+(2.0*t-1.0)*edgeDraw);
float catchUp = clamp(2.0*centerDraw-edgeDraw,-0.54,0.54);
float crossDraw = dot(endModes.yz,float2(-cs.y,cs.x));
float tension = saturate((tip-mid)*0.52/scale + drive*0.22/scale);
float rootLoad = saturate(1.78*centerDraw + 0.16*catchUp - 0.32*tension);
float lipLoad = saturate(1.53*(edgeDraw-centerDraw) - 0.18*catchUp - 0.2*tension);

// Localized bias creases: the gathers off the seam shorten and fade as
// they reach the stretched side. No clock, random reseed or moving UVs.
float h = cs.x*side;
float k = cs.y;
float diag = 0.82*cs2.y*side+0.47*cs3.x;
float under = saturate(0.48 - 0.44*k + 0.16*diag);
float course = twist*(0.075*h-0.038*k) + 0.09*crossDraw;
float lobeA = smoothstep(-0.59,0.72,0.82*h-0.47*k+0.36*diag);
float lobeB = smoothstep(-0.89,0.70,-0.5*h+0.73*k-0.49*diag);
float lobeC = smoothstep(-0.47,0.80,0.68*cs2.x+0.57*k+0.30*cs3.y);
float4 peak = float4(
    0.344 + 0.124*k + 0.044*diag - 0.073*rootLoad + 0.35*course,
    0.557 - 0.091*h + 0.069*cs2.y - 0.047*rootLoad - 0.6*course,
    0.731 + 0.057*diag + 0.045*k - 0.068*lipLoad + 0.67*course,
    0.835 - 0.065*cs2.x - 0.038*h - 0.033*lipLoad + 0.054*catchUp);
float4 height = float4(
    (0.095+0.49*rootLoad)*(0.26+0.74*lobeA),
    (0.14+0.51*rootLoad)*(0.30+0.70*lobeB),
    (0.08+0.36*lipLoad)*(0.15+0.85*lobeC),
    (0.04+0.21*lipLoad)*under*(1.0-0.7*lobeC));
float4 width = float4(49+24*rootLoad,78+39*lobeB,131+64*lipLoad,198+80*under);
float4 x = t-peak;
float4 ridge = exp2(-width*x*x);
float4 y = x + float4(0.126,0.106,-0.082,0.066);
float4 hollow = exp2(-width*1.52*y*y);
float4 profile = ridge - hollow*0.37;
float4 derivative = width*(hollow*y*0.77965-ridge*x*1.38629);
float gateIn = saturate(t/0.25);
float gateOut = saturate((1.0-t)/0.17);
float taper = gateIn*gateIn*(3-2*gateIn)*gateOut*gateOut*(3-2*gateOut);
float taperSlope = 24*gateIn*(1-gateIn)-35.2941*gateOut*(1-gateOut);
float folds = dot(profile,height)*taper;
float ridgeSlope = dot(derivative,height)*taper + dot(profile,height)*taperSlope;

// A bound and rolled hem resists high-frequency gathering. Shortening is
// always proximal; shear and rotation vanish at the sewn end.
float oval = (0.068+0.105*lipLoad)*cs2.y + (0.037+0.05*under)*cs3.x;
float freeEdge = 0.12 + 0.12*under + oval + 0.11*crossDraw;
float spread = 0.89*sag + 0.13*fallback*w + scale*(folds+rim*freeEdge);
float clearance = min(1.0,scale);
float outward = clamp(spread,-0.145*clearance,1.86*clearance);
float slide = clamp(0.42*along*w-scale*(max(draw,0.0)+0.05*w),-1.18*scale,0.0);
float3 tangent = cross(axis,radial);
float drag = twist*(0.15*t2 + 0.28*t3) + 0.115*crossDraw*rim;
float3 result = radial*outward + axis*slide + shear*(0.45*w) + tangent*(scale*drag);

// Smooth axial derivative for the outer shell; keep the rasterized slope
// near the turned lip and let the surface normal choose the lining sign.
float ds = 4.0*(1.0-2.0*t)*mid + (4.0*t-1.0)*tip;
float radialFacing = dot(RestNormal,radial);
float contact = smoothstep(-0.145*clearance,0.025*clearance,spread);
float axialSlope = clamp((0.89*ds/scale+ridgeSlope)/10.65,-0.72,0.72);
FoldSlopeWS = -axis * (axialSlope*radialFacing*contact*smoothstep(0,0.18,t));
float cavity = dot(height,hollow) - 0.22*dot(height,ridge);
float shade = clamp(cavity*taper*0.55,-0.065,0.31);
return float4(result*min(1.0,2.38*rsqrt(max(dot(result,result),1e-4))),shade);
