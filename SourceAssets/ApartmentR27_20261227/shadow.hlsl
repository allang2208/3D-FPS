// Five colour reads at most. All taps use the post-process input's own viewport and texel size.
// No history buffer, exposure manipulation or colour change to distant pixels.
float3 Y = float3(.2126,.7152,.0722);
float y = dot(Scene.rgb,Y);
float need = (1.-smoothstep(.145,.415,y))*(1.-smoothstep(485.,725.,Depth.r))*Amount;
[branch] if(need<.003) return Scene.rgb;
float3 a=SceneTextureFetchFunc(Parameters,14,float2(1,0)).rgb;
float3 b=SceneTextureFetchFunc(Parameters,14,float2(-1,0)).rgb;
float3 c=SceneTextureFetchFunc(Parameters,14,float2(0,1)).rgb;
float3 d=SceneTextureFetchFunc(Parameters,14,float2(0,-1)).rgb;
float4 l=float4(dot(a,Y),dot(b,Y),dot(c,Y),dot(d,Y));
float4 q=abs(l-y);
float sigma=.046+.082*y;
float4 w=1.-smoothstep(sigma*.53,sigma*1.71,q);
float2 spread=abs(l.xz-l.yw);
float2 ridge=1.-smoothstep(.029,.134,spread);
w*=ridge.xxyy;
float3 filtered=(Scene.rgb*1.18+a*w.x+b*w.y+c*w.z+d*w.w)/(1.18+dot(w,1.));
float edge=smoothstep(.042,.139,max(max(q.x,q.y),max(q.z,q.w)));
float3 delta=clamp(filtered-Scene.rgb,-.052,.052);
return Scene.rgb+delta*(need*(1.-edge*.79));
