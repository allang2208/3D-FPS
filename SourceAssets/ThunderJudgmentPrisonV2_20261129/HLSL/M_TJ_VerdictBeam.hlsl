float span = max(abs(TopZ - BotZ), 1.0);
float tDown = (span > 5.0) ? saturate((TopZ - WPos.z) / span) : saturate(UV.y);

float across = UV.x * 2.0 - 1.0;

// Subtle smooth entry flare ONLY in the top cloud-eye neck (tDown 0.04..0.24); shaft below 0.28 is 100% classic LanceBeam!
float topMouth = exp(-pow((tDown - 0.15) / 0.095, 2.0));
float topBlend = 1.0 - smoothstep(0.06, 0.28, tDown);
float wobble = (0.10 * sin(tDown * 28.0 - Clock * 4.5) + 0.045 * sin(tDown * 63.0 + Clock * 2.5)) * (1.0 - topBlend * 0.65);

float widthMul = 1.0 + 0.28 * topMouth;
float a = (across - wobble) / widthMul;
float edgeLimit = lerp(0.56, 1.0, smoothstep(0.04, 0.24, tDown));

// Classic M_ThunderLanceBeam crisp Gaussian plasma sheath + internal sinusoidal strands + white-hot core spine!
float soft = exp(-5.5 * pow(a, 2.0)) * (1.0 - smoothstep(edgeLimit * 0.70, edgeLimit, abs(across)));
float strands = 0.66 + 0.17 * sin(tDown * 46.0 - Clock * 9.0 + a * 5.0) + 0.09 * sin(tDown * 91.0 - Clock * 12.0 - a * 9.0);
float core = exp(-14.0 * pow((across - wobble * 0.6) / (1.0 + 0.20 * topMouth), 2.0));

// Top-only smooth cloud-eye dissolve (strictly 0 for top 4% -> silky ramp 0.04..0.24; zero flat cap / zero V-notch!)
float topFade = pow(smoothstep(0.04, 0.24, tDown), 1.55);
float botFade = 1.0 - smoothstep(0.985, 1.0, tDown);
float tips = topFade * botFade;

// Top-only grazing attenuation removes crossed-plane seams looking up into the sky eye while keeping lower shaft 100% crisp!
float ndv = saturate(abs(dot(normalize(NWS), normalize(Cam))));
float topViewSoft = lerp(pow(ndv, 0.65), 1.0, smoothstep(0.06, 0.28, tDown));

float3 tint = lerp(float3(0.07, 0.22, 0.62), float3(0.38, 0.72, 1.0), saturate(0.5 + 0.5 * sin(tDown * 13.0 - Clock * 1.6 + a)));
float3 coreTint = float3(0.82, 0.95, 1.0);
float glow = 1.8 + FirePower * 1.6 + topMouth * 0.40 * FirePower;

float warning = 1.0 - smoothstep(0.02, 0.18, FirePower);
float warningSoft = exp(-3.2 * pow((across - wobble * 0.55) / widthMul, 2.0)) * (1.0 - smoothstep(edgeLimit * 0.82, edgeLimit, abs(across)));
float warningCore = exp(-28.0 * across * across);
float warningFlow = 0.94 + 0.06 * sin(tDown * 18.0 - Clock * 5.0);

float activeProf = soft * strands * topViewSoft + core * 0.55 * lerp(topViewSoft, 1.0, 0.55);
float warnProf   = (warningSoft * 0.88 * topViewSoft + warningCore * 0.12) * warningFlow;
float profile = lerp(activeProf, warnProf, warning);

tint = lerp(lerp(tint, coreTint, saturate(core * 0.8 + topMouth * 0.16)), float3(0.45, 0.62, 1.0), warning * 0.8);
glow += warning * 0.7;

// Apply tips strictly AFTER warning multiplier so fade-out dispersal never exposes flat top corners!
float op = saturate(Strength * 0.58 * profile * lerp(1.0, 3.2, warning)) * tips;
return float4((tint * glow * tips) / max(Exposure, 0.25), op);
