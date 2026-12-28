// Calibrated for the native tangent frame. The baked layers share UV0.
// R soft occlusion, G roughness, B micro-cavity, A local scatter.
float3 n = NormalSample;
n.xy *= NormalStrength;
float3 c = Colour * Tint;
float y = dot(c, float3(.2126,.7152,.0722));
OutColour = saturate(lerp(y.xxx,c,SkinChroma));
OutRoughness = clamp(Masks.g * RoughnessScale + RoughnessOffset,.29,.79);
OutSpecular = SkinSpecular * lerp(1., Masks.b, CavitySpecular);
OutAO = lerp(1., Masks.r * lerp(1., Masks.b, .36), AOStrength);
OutScatter = saturate(Masks.a * ScatterStrength);
return normalize(float3(n.xy,max(n.z,.05)));
