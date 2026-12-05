float2 p = (UV - 0.5) * 2.0;
float r = length(p);
float edgeKill = 1.0 - smoothstep(0.66, 0.96, r);
float w = Texture2DSample(W, WSampler, UV).r;
float core = exp(-r * r * 11.5);
float halo = exp(-r * r * 3.1) * (0.52 + 0.58 * w);
float nearCam = smoothstep(36.0, 98.0, D);
return saturate(core + halo * 0.55) * edgeKill * A * nearCam;
