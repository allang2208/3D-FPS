// The existing silver star braid is the primary design. Use finer twisted
// plies in the embroidery, broader slubs on the twill. UVs follow the cloth.
float2 yarn = UV * float2(THREADS_U, THREADS_V);
float2 span = fwidth(yarn);
float2 resolve = 1.0-smoothstep(float2(0.14,0.14),float2(0.68,0.68),span);
float2 pitch = 6.2831853*yarn;
float course = 0.5+0.5*sin(1.57079633*(yarn.x-yarn.y));
float2 ridge = sin(pitch)*resolve;
float2 slopes = ridge*float2(0.28+0.72*course,1.0-0.72*course);
float ply = sin(pitch.x+1.8*pitch.y)*(1.0-smoothstep(0.13,0.6,span.x+1.8*span.y));
float glint = dot(cos(pitch)*resolve,float2(0.48,0.52));
float metal = saturate(MetalMask*1.54);
float2 n = slopes*0.105+ply*float2(0.026,-0.042);
float value = 1.0 + 0.036*glint + 0.014*ply;
float roughDelta = -0.036*glint;
#if CUFF_BRAID
    // Basted borders lie just inside the woven silver rails.
    float rail = (min(UV.y,1.0-UV.y)-0.061)*145.0;
    float stitch = UV.x*128.0;
    float along = frac(stitch)-0.5;
    float aa = (1.0-smoothstep(0.20,0.72,fwidth(stitch)))*
               (1.0-smoothstep(0.38,1.65,fwidth(UV.y)*145.0));
    float thread = exp2(-9.0*along*along-1.4*rail*rail)*aa;
    float2 borderSlope = float2(0.52*along,0.26*rail*sign(0.5-UV.y))*thread;
    float rope = 6.2831853*(UV.x*352.0+UV.y*13.0);
    float twist = sin(rope)*metal*(1.0-smoothstep(0.9,3.7,fwidth(rope)));
    n = lerp(n,0.52*n+float2(0.115,-0.065)*twist,metal)+borderSlope;
    value += 0.17*thread+0.086*twist;
    roughDelta -= 0.083*thread+0.039*twist;
#endif
return float4(n,value,roughDelta);
