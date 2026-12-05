float r = length((UV - 0.5) * 2.0);
float core = exp(-r * r * 12.5);
float3 hot = lerp(RGB, float3(1.00, 0.98, 0.88), core * 0.68);
return hot * (2.2 + core * 3.6);
