// WaterImpactV2 Photorealistic Ballistic Micro-Droplets & Pinch-Off Liquid Ligaments.
// UV.y = 0 trailing tail .. 1 leading head.
// Renders a crisp glassy leading bead PLUS a tiny trailing pinch-off satellite droplet on ligament
// variants so each lightweight sprite reads as an organic breaking water spray cluster (never uniform teardrops).
float2 p = (UV - 0.5) * 2.0;
float ligament = smoothstep(0.30, 0.88, Variant);

// Primary glassy droplet bead (compact rounded front, sharp tapered pinch behind)
float headY = lerp(0.14, 0.44, ligament);
float dy1 = (p.y - headY) / ((p.y > headY) ? max(0.54 - headY * 0.35, 0.28) : lerp(0.58, 0.92, ligament));
float w1 = lerp(lerp(0.46, 0.19, ligament), 0.78, smoothstep(-0.75, headY, p.y));
float dx1 = p.x / max(w1 * lerp(0.88, 0.62, ligament), 0.14);
float r1 = length(float2(dx1, dy1));
float aa1 = max(fwidth(r1), 0.04);
float body1 = 1.0 - smoothstep(0.48 - aa1, 0.92 + aa1, r1);

// Tiny detached satellite micro-bead pinched off behind liquid ligaments (Rayleigh-Plateau breakup!)
float satX = (frac(Variant * 13.7) - 0.5) * 0.42;
float satY = -0.36 - frac(Variant * 7.3) * 0.34;
float2 sp = (p - float2(satX, satY)) / float2(0.24, 0.32);
float r2 = length(sp);
float aa2 = max(fwidth(r2), 0.05);
float body2 = (1.0 - smoothstep(0.42 - aa2, 0.90 + aa2, r2)) * smoothstep(0.22, 0.68, Variant);

// Second tiny speckle bead on opposite flank for chaotic fine spray density
float sp2X = -(frac(Variant * 23.1) - 0.5) * 0.52;
float sp2Y = 0.02 + (frac(Variant * 19.3) - 0.5) * 0.56;
float r3 = length((p - float2(sp2X, sp2Y)) / float2(0.17, 0.22));
float body3 = (1.0 - smoothstep(0.40, 0.88, r3)) * smoothstep(0.45, 0.92, Variant);

float body = saturate(max(body1, max(body2 * 0.90, body3 * 0.78)));

// Physical glassy droplet optics: semi-transparent inner core + bright refracted rim + pinpoint sun glint!
float rim = exp(-pow((r1 - 0.64) / 0.15, 2.0)) * body1 + exp(-pow((r2 - 0.58) / 0.18, 2.0)) * body2 * 0.7;
float glint = exp(-dot(float2(dx1 + 0.18, dy1 - 0.20), float2(dx1 + 0.18, dy1 - 0.20)) * 32.0) * body1;
float alpha = saturate(body * (0.42 + 0.42 * saturate(rim) + 0.36 * glint) * Alpha);
return float4(saturate(rim), saturate(glint), body, alpha);
