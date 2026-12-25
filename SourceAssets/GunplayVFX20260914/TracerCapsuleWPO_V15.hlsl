// Vertex shader WPO (local-space Z displacement) for SM_BallisticTracerCapsule.
// Authored mesh spans local Z in [-50, +50] with radius 50 cm:
//   - Cylinder body: local |Z| <= 30
//   - Hemispherical caps: local |Z| in (30, 50], s = (|Z| - 30) / 20 == sin(phi)
// Remaps local Z so each rounded cap keeps true world-space length
// min(Radius * CapStretch, 0.48 * LengthCM) regardless of how long the capsule is,
// preventing stretched needle tips while keeping exact [-50, +50] mesh bounds.
float L = max(LengthCM, 1.0);
float D = max(DiameterCM, 0.1);
float capFrac = clamp((D * CapStretch) / L, 0.04, 0.96);
float bodyHalf = 50.0 * (1.0 - capFrac);
float z0 = LocalPos.z;
float az = abs(z0);
float zNew;
if (az <= 30.0)
{
    zNew = (z0 / 30.0) * bodyHalf;
}
else
{
    float s = saturate((az - 30.0) / 20.0);
    float sgn = (z0 >= 0.0) ? 1.0 : -1.0;
    zNew = sgn * (bodyHalf + 50.0 * capFrac * s);
}
return float3(0.0, 0.0, zNew - z0);
