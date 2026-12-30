// Compress only the periphery when the server confirms a hit. No persistent coloured vignette.
float2 uv=GetViewportUV(Parameters);
float2 sz=View.ViewSizeAndInvSize.xy;
float2 p=(uv-.5)*sz/min(sz.x,sz.y);
float r=length(p);
float strength=Impact.x*smoothstep(.185,.63,r);
if(strength<.001)return InputColor.rgb;
float k=r-(.18+Impact.y*1.17);
float front=exp2(-66.*k*k);
float2 v=p/max(.01,r)*min(sz.x,sz.y)/sz;
float move=(.0023+.0072*front)*strength;
float3 a=SceneTextureLookup(ClampSceneTextureUV(ViewportUVToSceneTextureUV(uv-v*move,14),14),14,true).rgb;
float3 b=SceneTextureLookup(ClampSceneTextureUV(ViewportUVToSceneTextureUV(uv-v*move*.44,14),14),14,true).rgb;
return lerp(InputColor.rgb,.44*a+.56*b,.82*strength)* (1.-.052*strength*(1.-front));
