float2 p = (UV - 0.5) * 2.0;
float r = length(p);
float edgeKill = 1.0 - smoothstep(0.62, 0.96, r);
float w = Texture2DSample(W, WSampler, UV).r;
float core = exp(-r * r * 9.5);
float halo = exp(-r * r * 2.8) * (0.45 + 0.65 * w);
return saturate(core + halo * 0.58) * edgeKill * A * saturate((D - 24.0) / 24.0);
