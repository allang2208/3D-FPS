float r = length((UV - 0.5) * 2.0);
float core = exp(-r * r * 16.0);
float3 hot = lerp(RGB, float3(1.00, 0.99, 0.92), saturate(core * 0.78 + 0.16));
return hot * (2.6 + core * 4.2);
