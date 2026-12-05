float2 p = (UV - 0.5) * 2.0;
float r = length(p);
float ax = abs(p.x);
float ay = abs(p.y);
// Crisp 4-point celestial diamond star-glint + soft circular bloom core
float rayH = exp(-ay * 15.0) * exp(-ax * 3.0);
float rayV = exp(-ax * 15.0) * exp(-ay * 3.0);
float diag = exp(-(ax + ay) * 6.5) * 0.55;
float core = exp(-r * r * 18.0);
float bloom = exp(-r * r * 4.5) * 0.34;
float edgeKill = 1.0 - smoothstep(0.76, 0.98, r);
float nearCam = smoothstep(38.0, 102.0, D);
return saturate(core + max(rayH, rayV) * 0.92 + diag + bloom) * edgeKill * A * nearCam;
