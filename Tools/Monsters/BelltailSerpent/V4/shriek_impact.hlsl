// After tonemapping. Leave the reticle region bit-for-bit unchanged.
float2 uv = GetViewportUV(Parameters);
float2 size = View.ViewSizeAndInvSize.xy;
float shortSide = min(size.x, size.y);
float2 p = (uv - .5) * size / shortSide;
float radius = length(p);
float edge = smoothstep(.17, .57, radius);
float strength = saturate(Impact.x) * edge;
if (strength < .002)
    return InputColor.rgb;

// One outward compression followed by a soft rebound. Pull scene samples
// inwards so a bright screen edge cannot smear into an adjacent viewport.
float wave = radius - (.13 + 1.13 * Impact.y);
float bulge = exp2(-39 * wave * wave);
float2 reach = p / radius * (shortSide / size) * (.008 + .005*bulge) * strength;
float3 color = InputColor.rgb * .26;
[unroll]
for (int tap = 1; tap <= 4; ++tap)
{
    float2 sampleUV = uv - reach * (.25 * tap);
    float2 sceneUV = ClampSceneTextureUV(ViewportUVToSceneTextureUV(sampleUV, 14), 14);
    color += SceneTextureLookup(sceneUV, 14, true).rgb * (.26 - .03 * tap);
}
return color;
