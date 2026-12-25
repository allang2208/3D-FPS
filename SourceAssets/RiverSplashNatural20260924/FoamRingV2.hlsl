// WaterImpactV2 Horizontal Water-Surface Impact Froth + Expanding Concentric Broken Foam Ripples.
// Reuses resident T_Ocean_Foam (+0 MB VRAM). Organic cellular whitewater crater + lacy foam arcs.
float2 p = (UV - 0.5) * 2.0;
float r = length(p);
float2 dir = p / max(r, 0.001);
float theta = atan2(p.y, p.x);

// Organic wave distortion breaks geometric perfection
float distort = 0.032 * sin(theta * 5.0 + Variant * 6.283) + 0.020 * cos(theta * 9.0 - Variant * 11.3);
float rd = r + distort * smoothstep(0.05, 0.65, r);

// Multi-scale cellular whitewater foam from resident T_Ocean_Foam
float2 foamUV1 = UV * 2.6 + float2(Variant * 0.73, Variant * 0.41) - dir * (Age * 0.15);
float2 foamUV2 = UV * 5.2 - float2(Variant * 0.31, Variant * 0.67) + dir * (Age * 0.08);
float cellA = Texture2DSample(FoamTex, FoamTexSampler, foamUV1).r;
float cellB = Texture2DSample(FoamTex, FoamTexSampler, foamUV2).r;
float frothNoise = saturate(lerp(cellA, cellB, 0.48) * 1.45);

// 1) Bubbly central entry aeration burst (Age 0.0 -> 0.52)
float craterRadius = lerp(0.15, 0.38, smoothstep(0.0, 0.44, Age));
float craterMask = exp(-pow(rd / max(craterRadius, 0.08), 2.1)) * (1.0 - smoothstep(0.16, 0.56, Age));
float craterFroth = craterMask * smoothstep(0.14, 0.86, frothNoise * 1.15);

// 2) Expanding primary & secondary concentric lacy foam ripples (Age 0.04 -> 1.0)
float rPrimary = lerp(0.18, 0.90, pow(saturate(Age), 0.70));
float rSecondary = lerp(0.07, 0.66, pow(saturate(Age), 0.76));
float wPrimary = lerp(0.050, 0.090, Age);
float wSecondary = lerp(0.042, 0.072, Age);

float ring1 = exp(-pow((rd - rPrimary) / wPrimary, 2.0)) * (1.0 - smoothstep(0.40, 1.0, Age));
float ring2 = exp(-pow((rd - rSecondary) / wSecondary, 2.0)) * smoothstep(0.08, 0.24, Age) * (1.0 - smoothstep(0.36, 0.94, Age)) * 0.65;

// Lacy organic breakup so ripples read as natural frothy whitewater arcs
float lace = smoothstep(0.22, 0.80, frothNoise * 0.92 + 0.22 * sin(theta * 7.0 + Variant * 9.0));
float edgeClip = smoothstep(1.0, 0.90, r);
float ringFroth = (ring1 + ring2) * lerp(0.24, 1.0, lace) * edgeClip;

float combined = saturate((craterFroth * 0.92 + ringFroth * 0.74) * smoothstep(0.0, 0.02, Age) * Alpha);
return combined;
