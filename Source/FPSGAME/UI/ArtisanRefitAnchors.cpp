#include "ArtisanRefitAnchors.h"
#include "../Weapons/A762Amethyst.h"
#include "../Weapons/A762EMRail.h"
#include "../Weapons/AKMBodyExterior.h"
#include "../Weapons/AKMRedRidge.h"
#include "../Weapons/ASH12Eclipse.h"
#include "../Weapons/HK416HeavyHydraulic.h"
#include "../Weapons/HK416SilentHunter.h"
#include "../Weapons/M16AstralOrrery.h"
#include "../Weapons/M16DawnVerdict.h"
#include "../Weapons/M4EnergyAccelerator.h"
#include "../Weapons/M4FrostArcane.h"
#include "../Weapons/QBZ191Argent.h"
#include "../Weapons/QBZ191Obsidian.h"
#include "Components/SkeletalMeshComponent.h"

namespace ArtisanRefitAnchors
{
FTransform FirearmRootFrameCM(const USkeletalMeshComponent& Skinned)
{
    const FTransform Raw = Skinned.DoesSocketExist(TEXT("WPN_root"))
        ? Skinned.GetSocketTransform(TEXT("WPN_root"))
        : Skinned.GetComponentTransform();
    return FTransform(Raw.GetRotation(), Raw.GetLocation(), Skinned.GetComponentScale());
}

bool M16CardPlacement(const FString& Key, bool bFlipped, int32& OutSide, int32& OutRank)
{
    const int32 FrontSide = bFlipped ? 1 : -1;
    const int32 RearSide = -FrontSide;
    if (Key == TEXT("optic"))       { OutSide = FrontSide; OutRank = 0; return true; }
    if (Key == TEXT("muzzle"))      { OutSide = FrontSide; OutRank = 1; return true; }
    if (Key == TEXT("tactical"))    { OutSide = FrontSide; OutRank = 2; return true; }
    if (Key == TEXT("underbarrel")) { OutSide = FrontSide; OutRank = 3; return true; }
    if (Key == TEXT("body"))        { OutSide = RearSide;  OutRank = 0; return true; }
    if (Key == TEXT("stock"))       { OutSide = RearSide;  OutRank = 1; return true; }
    if (Key == TEXT("reargrip"))    { OutSide = RearSide;  OutRank = 2; return true; }
    if (Key == TEXT("magazine"))    { OutSide = RearSide;  OutRank = 3; return true; }
    return false;
}

bool ResolveFirearmAnchorCM(const FString& Def, const FString& Body, const FString& Key, FVector& OutCM)
{
    auto Set = [&](double X, double Y, double Z) -> bool
    {
        OutCM = FVector(X, Y, Z);
        return true;
    };

    // ── 1. Assault Rifles (7 guns, 14 legendary bodies) ──────────────────────

    if (Def == TEXT("ue_m16a2"))
    {
        const bool bDawn = Body == M16DawnVerdict::Id;
        const bool bAstral = Body == M16AstralOrrery::Id;
        if (Key == TEXT("muzzle"))      return Set(0.0, bAstral ? 78.50 : 76.85, 9.17);
        if (Key == TEXT("tactical"))    return Set(0.0, 44.50, (bDawn || bAstral) ? 5.35 : 5.95);
        if (Key == TEXT("underbarrel")) return Set(0.0, 30.50, (bDawn || bAstral) ? 5.35 : 5.75);
        if (Key == TEXT("magazine"))    return Set(0.0, 14.80, -2.40);
        if (Key == TEXT("optic"))       return Set(0.0, 10.50, 17.60);
        // Astral Orrery anchors directly onto the star-sapphire gyroscopic core (CoreCenterInWpnRoot * 100).
        if (Key == TEXT("body"))        return bAstral ? Set(0.0, 17.20, 9.35) : Set(0.0, 7.50, 9.20);
        if (Key == TEXT("reargrip"))    return Set(0.0, -1.76, -3.10);
        if (Key == TEXT("stock"))       return Set(0.0, -18.42, 3.02);
        return false;
    }

    if (Def == TEXT("ue_m4a1"))
    {
        const bool bFrost = Body == M4FrostArcane::Id;
        const bool bEnergy = Body == M4EnergyAccelerator::Id;
        if (Key == TEXT("optic"))       return Set(0.0, 11.20, 11.40);
        if (Key == TEXT("muzzle"))      return Set(0.0, 44.50, 7.20);
        if (Key == TEXT("tactical"))    return Set(bEnergy ? -2.60 : -2.40, bEnergy ? 29.66 : (bFrost ? 32.65 : 32.80), 7.18);
        if (Key == TEXT("underbarrel")) return Set(0.0, 30.53, 4.30);
        if (Key == TEXT("body"))        return bEnergy ? Set(0.0, 13.60, 6.20) : Set(0.0, bFrost ? 11.50 : 10.50, 6.80);
        if (Key == TEXT("magazine"))    return Set(0.0, 12.60, -4.30);
        if (Key == TEXT("reargrip"))    return Set(0.0, -1.76, -3.30);
        if (Key == TEXT("stock"))       return Set(0.0, -15.50, 3.00);
        return false;
    }

    if (Def == TEXT("ue_hk416"))
    {
        const bool bSilent = Body == HK416SilentHunter::Id;
        const bool bHyd = Body == HK416HeavyHydraulic::Id;
        if (Key == TEXT("optic"))              return Set(0.0, 11.31, 12.60);
        if (Key == TEXT("muzzle"))             return Set(0.0, bHyd ? 57.50 : 48.20, 7.65);
        if (Key == TEXT("tactical"))           return bHyd ? Set(0.0, 40.55, 4.20) : Set(bSilent ? -3.00 : -2.80, bSilent ? 29.84 : 34.84, bSilent ? 7.80 : 7.61);
        if (Key == TEXT("tactical_secondary")) return Set(2.80, 39.00, 7.61);
        if (Key == TEXT("underbarrel"))        return Set(0.0, 26.40, 4.30);
        if (Key == TEXT("body"))               return Set(0.0, bHyd ? 12.00 : 10.50, 7.50);
        if (Key == TEXT("magazine"))           return Set(0.0, 14.08, -5.94);
        if (Key == TEXT("reargrip"))           return Set(-0.01, -1.76, -3.09);
        if (Key == TEXT("stock"))              return Set(0.29, -15.47, 3.24);
        return false;
    }

    if (Def == TEXT("ue_akm"))
    {
        const bool bRed = Body == AKMRedRidge::Id;
        const bool bFalcon = Body == AKMBlackFalcon::Id;
        if (Key == TEXT("optic"))              return Set(0.08, bRed ? 11.19 : 6.00, bRed ? 10.20 : 9.60);
        if (Key == TEXT("muzzle"))             return Set(0.08, bRed ? 60.50 : 57.50, bRed ? 4.26 : 5.20);
        if (Key == TEXT("tactical"))           return bRed ? Set(0.08, 43.21, 1.40) : bFalcon ? Set(0.08, 43.01, 1.20) : Set(-2.00, 40.21, 5.80);
        if (Key == TEXT("tactical_secondary")) return Set(-2.90, 42.01, 4.10);
        if (Key == TEXT("underbarrel"))        return Set(0.08, 30.00, bRed ? 1.12 : bFalcon ? 0.76 : 1.50);
        // Fire Lance anchors directly onto the glowing rotary furnace core (SM_AKM_FireLance_Rotor).
        if (Key == TEXT("body"))               return bRed ? Set(0.08, 2.35, 4.95) : Set(0.08, bFalcon ? 11.50 : 10.00, bFalcon ? 5.60 : 5.20);
        if (Key == TEXT("magazine"))           return Set(0.08, 13.50, -5.80);
        if (Key == TEXT("reargrip"))           return Set(0.08, -4.95, -4.26);
        if (Key == TEXT("stock"))              return Set(0.08, -19.91, 0.01);
        return false;
    }

    if (Def == TEXT("ue_a762"))
    {
        const bool bEM = Body == A762EMRail::Id;
        const bool bAm = Body == A762Amethyst::Id;
        if (Key == TEXT("optic"))              return Set(0.06, 5.67, 10.60);
        if (Key == TEXT("muzzle"))             return Set(0.06, 58.20, 5.44);
        if (Key == TEXT("tactical"))           return bAm ? Set(0.06, 42.28, 2.20) : Set(2.60, bEM ? 41.84 : 30.20, bEM ? 4.90 : 5.90);
        if (Key == TEXT("tactical_secondary")) return Set(-2.60, bEM ? 46.50 : 38.50, bEM ? 4.90 : 5.90);
        if (Key == TEXT("underbarrel"))        return Set(0.06, 30.00, 2.00);
        if (Key == TEXT("body"))               return Set(0.06, 11.00, 5.60);
        if (Key == TEXT("magazine"))           return Set(0.06, 11.50, -6.04);
        if (Key == TEXT("reargrip"))           return Set(0.08, -4.27, -4.34);
        if (Key == TEXT("stock"))              return Set(0.04, -23.08, 2.60);
        return false;
    }

    if (Def == TEXT("ue_qbz191"))
    {
        const bool bObs = Body == QBZ191Obsidian::Id;
        const bool bArg = Body == QBZ191Argent::Id;
        if (Key == TEXT("optic"))              return Set(0.07, 7.68, 10.40);
        if (Key == TEXT("muzzle"))             return Set(0.08, bObs ? 59.80 : bArg ? 58.00 : 55.60, bObs || bArg ? 6.08 : 5.85);
        if (Key == TEXT("tactical"))           return bArg ? Set(0.07, 43.82, 2.60) : Set(bObs ? 2.80 : 2.60, 34.05, bObs ? 7.92 : 6.31);
        if (Key == TEXT("tactical_secondary")) return Set(bObs ? -2.80 : -2.60, 40.50, bObs ? 7.91 : 6.31);
        if (Key == TEXT("underbarrel"))        return Set(0.07, 29.50, bArg ? 2.20 : bObs ? 2.80 : 3.40);
        if (Key == TEXT("body"))               return Set(0.07, 11.50, 6.20);
        if (Key == TEXT("magazine"))           return Set(0.07, 13.00, -5.10);
        if (Key == TEXT("reargrip"))           return Set(0.06, -2.69, -3.08);
        if (Key == TEXT("stock"))              return Set(0.07, -17.17, 1.88);
        return false;
    }

    if (Def == TEXT("ue_ash12"))
    {
        const bool bEclipse = Body == ASH12Eclipse::Id;
        const bool bRose = Body == ASH12Eclipse::RoseId;
        if (Key == TEXT("optic"))              return Set(0.26, -0.66, 15.60);
        if (Key == TEXT("muzzle"))             return Set(0.26, 37.55, 6.41);
        if (Key == TEXT("tactical"))           return Set(3.00, bRose ? 22.52 : 23.75, (bEclipse || bRose) ? 8.30 : 7.14);
        if (Key == TEXT("tactical_secondary")) return bRose ? Set(0.27, 33.37, 1.80) : Set(-3.00, 29.00, bEclipse ? 8.28 : 7.14);
        if (Key == TEXT("underbarrel"))        return Set(0.26, 18.67, 1.50);
        // Eclipse X & Roseline body artwork anchor is handled dynamically by sight-frame artwork formula.
        if (Key == TEXT("body") && !bEclipse && !bRose) return Set(0.26, -4.00, 6.80);
        // Bullpup magazine sits behind the pistol grip.
        if (Key == TEXT("magazine"))           return Set(0.20, -14.80, -7.50);
        if (Key == TEXT("stock"))              return Set(0.30, -34.50, 9.40);
        return false;
    }

    // ── 2. Snipers & DMRs (3 guns, 1 chassis body) ───────────────────────────

    if (Def == TEXT("ue_svd"))
    {
        if (Key == TEXT("optic"))              return Set(0.0, 3.17, 11.20);
        if (Key == TEXT("muzzle"))             return Set(0.0, 87.20, 3.89);
        if (Key == TEXT("tactical"))           return Set(2.60, 39.61, 5.70);
        if (Key == TEXT("tactical_secondary")) return Set(-2.60, 47.00, 5.80);
        if (Key == TEXT("underbarrel"))        return Set(0.0, 33.50, 0.80);
        if (Key == TEXT("magazine"))           return Set(0.0, 12.27, -5.50);
        if (Key == TEXT("stock"))              return Set(0.0, -22.97, 0.61);
        return false;
    }

    if (Def == TEXT("ue_svch"))
    {
        if (Key == TEXT("optic"))              return Set(-1.40, 11.10, 11.80);
        if (Key == TEXT("muzzle"))             return Set(-0.84, 66.80, 6.14);
        if (Key == TEXT("tactical"))           return Set(2.20, 40.51, 5.50);
        if (Key == TEXT("tactical_secondary")) return Set(-3.20, 48.00, 5.70);
        if (Key == TEXT("underbarrel"))        return Set(0.0, 33.50, 2.20);
        if (Key == TEXT("magazine"))           return Set(-0.05, 15.57, -1.67);
        if (Key == TEXT("stock"))              return Set(-0.50, -12.92, 5.26);
        return false;
    }

    // M24 skeleton uses -Z forward, -Y up in WPN_root space.
    if (Def == TEXT("ue_m24"))
    {
        if (Key == TEXT("optic"))    return Set(0.0, -13.50, -21.00);
        if (Key == TEXT("muzzle"))   return Set(0.0, -7.63, -86.20);
        if (Key == TEXT("tactical")) return Set(2.80, -8.24, -54.03);
        if (Key == TEXT("bipod"))    return Set(0.0, -1.50, -45.82);
        if (Key == TEXT("body"))     return Set(0.37, -4.43, -32.52);
        if (Key == TEXT("magazine")) return Set(0.0, 0.24, -19.29);
        if (Key == TEXT("bolt"))     return Set(1.50, -7.63, -9.36);
        if (Key == TEXT("reargrip")) return Set(0.0, 0.28, -2.39);
        if (Key == TEXT("stock"))    return Set(0.0, -3.64, 14.84);
        return false;
    }

    // ── 3. Light Machine Guns (3 guns) ───────────────────────────────────────

    if (Def == TEXT("ue_m249"))
    {
        if (Key == TEXT("optic"))       return Set(-0.80, 10.24, 14.80);
        if (Key == TEXT("muzzle"))      return Set(-0.80, 62.50, 8.23);
        if (Key == TEXT("bipod"))       return Set(-0.36, 41.72, 3.55);
        if (Key == TEXT("underbarrel")) return Set(0.37, 25.70, 0.80);
        if (Key == TEXT("magazine"))    return Set(0.0, 7.50, -3.50);
        if (Key == TEXT("reargrip"))    return Set(0.49, -0.98, -2.76);
        if (Key == TEXT("stock"))       return Set(-0.40, -22.31, 4.42);
        return false;
    }

    if (Def == TEXT("ue_pkm_lowpoly"))
    {
        if (Key == TEXT("optic"))              return Set(0.0, 16.77, 13.90);
        if (Key == TEXT("muzzle"))             return Set(0.0, 84.50, 7.79);
        if (Key == TEXT("tactical"))           return Set(2.60, 47.60, 6.98);
        if (Key == TEXT("tactical_secondary")) return Set(-2.60, 55.00, 6.99);
        if (Key == TEXT("bipod"))              return Set(0.0, 54.97, 3.47);
        if (Key == TEXT("underbarrel"))        return Set(0.0, 36.09, 1.50);
        if (Key == TEXT("reargrip"))           return Set(0.0, -2.38, -3.11);
        if (Key == TEXT("stock"))              return Set(0.0, -17.81, 3.69);
        return false;
    }

    if (Def == TEXT("ue_lmg201"))
    {
        if (Key == TEXT("optic"))              return Set(0.08, 3.17, 9.20);
        if (Key == TEXT("muzzle"))             return Set(0.08, 76.20, 4.87);
        if (Key == TEXT("tactical"))           return Set(2.80, 42.06, 3.65);
        if (Key == TEXT("tactical_secondary")) return Set(-2.80, 49.50, 3.65);
        if (Key == TEXT("bipod"))              return Set(0.07, 46.49, -0.30);
        if (Key == TEXT("underbarrel"))        return Set(0.08, 33.50, 0.80);
        if (Key == TEXT("magazine"))           return Set(0.08, 15.00, -5.27);
        if (Key == TEXT("reargrip"))           return Set(0.10, -3.13, -5.94);
        if (Key == TEXT("stock"))              return Set(0.08, -19.06, 0.99);
        return false;
    }

    // ── 4. Shotguns (3 guns) ─────────────────────────────────────────────────

    // M870 & Super90 skeletons use -Z forward, -Y up in WPN_root space.
    if (Def == TEXT("ue_m870"))
    {
        if (Key == TEXT("optic"))         return Set(0.0, -5.20, 3.50);
        if (Key == TEXT("muzzle"))        return Set(0.0, -2.69, -48.50);
        if (Key == TEXT("magazine"))      return Set(0.0, 0.29, -39.50);
        if (Key == TEXT("tactical"))      return Set(0.0, 2.00, -33.41);
        if (Key == TEXT("underbarrel"))   return Set(0.0, 3.20, -19.57);
        if (Key == TEXT("reload_device")) return Set(0.0, 1.19, 4.11);
        if (Key == TEXT("trigger"))       return Set(0.0, 2.56, 15.76);
        if (Key == TEXT("stock"))         return Set(0.0, 6.68, 38.83);
        return false;
    }

    if (Def == TEXT("ue_super90"))
    {
        if (Key == TEXT("optic"))         return Set(0.0, -5.00, 2.50);
        if (Key == TEXT("muzzle"))        return Set(0.0, -0.09, -47.50);
        if (Key == TEXT("magazine"))      return Set(0.0, 1.54, -39.00);
        if (Key == TEXT("tactical"))      return Set(2.00, 0.23, -33.39);
        if (Key == TEXT("underbarrel"))   return Set(-0.01, 4.20, -13.87);
        if (Key == TEXT("reload_device")) return Set(0.0, 2.63, 3.61);
        if (Key == TEXT("stock"))         return Set(0.0, 5.85, 34.72);
        return false;
    }

    if (Def == TEXT("ue_saiga12k"))
    {
        if (Key == TEXT("optic"))              return Set(0.08, 7.06, 9.00);
        if (Key == TEXT("muzzle"))             return Set(0.08, 59.00, 3.95);
        if (Key == TEXT("tactical"))           return Set(2.40, 40.41, 4.40);
        if (Key == TEXT("tactical_secondary")) return Set(-2.40, 46.50, 4.40);
        if (Key == TEXT("underbarrel"))        return Set(0.09, 30.00, 0.20);
        if (Key == TEXT("magazine"))           return Set(0.08, 15.79, -8.15);
        if (Key == TEXT("reargrip"))           return Set(0.08, -4.27, -4.58);
        if (Key == TEXT("stock"))              return Set(0.08, -19.44, 0.01);
        return false;
    }

    // ── 5. Pistols & Revolvers (6 guns) ──────────────────────────────────────

    if (Def == TEXT("ue_m1911"))
    {
        if (Key == TEXT("optic"))    return Set(0.0, -1.90, 4.35);
        if (Key == TEXT("muzzle"))   return Set(0.0, 15.50, 2.90);
        if (Key == TEXT("tactical")) return Set(0.0, 9.40, 0.30);
        if (Key == TEXT("trigger"))  return Set(0.0, 1.29, -1.64);
        if (Key == TEXT("reargrip")) return Set(0.0, -3.50, -4.50);
        if (Key == TEXT("magazine")) return Set(0.0, -5.20, -9.20);
        return false;
    }

    if (Def == TEXT("ue_pit_viper2011"))
    {
        if (Key == TEXT("optic"))    return Set(0.0, -3.96, 4.10);
        if (Key == TEXT("muzzle"))   return Set(0.0, 13.30, 2.61);
        if (Key == TEXT("tactical")) return Set(0.0, 10.00, -0.20);
        if (Key == TEXT("trigger"))  return Set(0.0, 1.22, -1.53);
        if (Key == TEXT("reargrip")) return Set(0.0, -4.16, -5.00);
        if (Key == TEXT("magazine")) return Set(0.0, -5.60, -9.80);
        return false;
    }

    if (Def == TEXT("ue_g18"))
    {
        if (Key == TEXT("optic"))    return Set(0.0, -3.48, 4.10);
        if (Key == TEXT("muzzle"))   return Set(0.0, 13.15, 2.86);
        if (Key == TEXT("tactical")) return Set(0.0, 9.80, 0.20);
        if (Key == TEXT("trigger"))  return Set(0.0, 1.97, 0.20);
        if (Key == TEXT("reargrip")) return Set(0.0, -3.71, -4.80);
        if (Key == TEXT("magazine")) return Set(0.0, -5.00, -10.20);
        return false;
    }

    if (Def == TEXT("ue_desert_eagle"))
    {
        if (Key == TEXT("trigger"))  return Set(0.0, 1.47, 1.25);
        return false;
    }

    if (Def == TEXT("ue_dan_wesson715"))
    {
        if (Key == TEXT("optic"))         return Set(0.0, 11.89, 6.40);
        if (Key == TEXT("muzzle"))        return Set(0.0, 22.40, 4.31);
        if (Key == TEXT("tactical"))      return Set(0.0, 14.50, 2.20);
        if (Key == TEXT("reload_device")) return Set(0.0, 4.84, 3.09);
        if (Key == TEXT("trigger"))       return Set(-0.01, 3.49, -0.16);
        if (Key == TEXT("reargrip"))      return Set(0.0, -3.60, -3.72);
        return false;
    }

    if (Def == TEXT("ue_rsh12"))
    {
        if (Key == TEXT("optic"))         return Set(-0.01, 18.47, 5.80);
        if (Key == TEXT("muzzle"))        return Set(-0.06, 27.90, 1.10);
        if (Key == TEXT("tactical"))      return Set(-1.80, 23.68, 2.36);
        if (Key == TEXT("underbarrel"))   return Set(0.0, 20.76, -0.80);
        if (Key == TEXT("reload_device")) return Set(-0.01, 5.92, 3.67);
        if (Key == TEXT("trigger"))       return Set(-0.01, 2.99, -0.20);
        if (Key == TEXT("reargrip"))      return Set(-0.01, -2.20, -2.00);
        if (Key == TEXT("grip_body"))     return Set(-0.10, -3.10, -6.20);
        return false;
    }

    return false;
}

bool ResolveBowAnchorCM(const FString& Def, const FString& Key, FVector& OutCM)
{
    auto Set = [&](double X, double Y, double Z) -> bool
    {
        OutCM = FVector(X, Y, Z);
        return true;
    };

    if (Def == TEXT("bow_dark"))
    {
        if (Key == TEXT("riser"))      return Set(-4.50, 0.0, -28.00);
        if (Key == TEXT("grip"))       return Set(-0.10, 0.0, 0.02);
        if (Key == TEXT("arrow_rest")) return Set(-2.27, -3.30, 8.35);
        if (Key == TEXT("sight") || Key == TEXT("sight_zoom")) return Set(-1.25, -3.46, 16.44);
        if (Key == TEXT("string"))     return Set(-24.08, 0.14, -30.55);
        return false;
    }

    if (Def == TEXT("bow_woodsteel"))
    {
        if (Key == TEXT("riser"))      return Set(-3.20, 0.0, -34.00);
        if (Key == TEXT("grip"))       return Set(-0.13, 0.0, 0.0);
        if (Key == TEXT("arrow_rest")) return Set(-0.06, -1.09, 8.32);
        if (Key == TEXT("sight") || Key == TEXT("sight_zoom")) return Set(-0.22, -6.26, 17.52);
        if (Key == TEXT("string"))     return Set(-17.37, 0.0, -34.31);
        return false;
    }

    if (Def == TEXT("bow_frontier_compound"))
    {
        if (Key == TEXT("riser"))      return Set(-4.20, 0.0, 26.50);
        if (Key == TEXT("grip"))       return Set(1.21, 0.02, 0.16);
        if (Key == TEXT("arrow_rest")) return Set(-4.96, -1.31, 9.53);
        if (Key == TEXT("sight") || Key == TEXT("sight_zoom")) return Set(-0.48, -5.24, 16.10);
        if (Key == TEXT("stabilizer")) return Set(14.50, 0.02, -7.85);
        if (Key == TEXT("string"))     return Set(-23.72, 0.0, -13.35);
        return false;
    }

    return false;
}

bool ResolveStaffAnchorCM(const FString& Def, const FString& Key, FVector& OutCM)
{
    if (Def != TEXT("ue_apprentice_staff")) return false;
    auto Set = [&](double X, double Y, double Z) -> bool
    {
        OutCM = FVector(X, Y, Z);
        return true;
    };
    if (Key == TEXT("head_crystal")) return Set(-0.11, 0.08, 73.10);
    if (Key == TEXT("crown"))        return Set(0.24, 0.03, 64.65);
    if (Key == TEXT("shaft_rune"))   return Set(1.49, -0.03, 50.00);
    if (Key == TEXT("mana_line"))    return Set(-0.08, 0.00, 35.63);
    if (Key == TEXT("tail_charm"))   return Set(1.69, 0.03, -70.44);
    return false;
}

bool ResolveShieldAnchorCM(const FString& Def, const FString& Key, FVector& OutCM)
{
    if (Def != TEXT("ue_wooden_buckler")) return false;
    if (Key == TEXT("wood_material"))
    {
        // Upper-left oak plank face on SM_WoodenBuckler_WoodBody, clear of center boss and outer rim.
        OutCM = FVector(5.73, 12.20, 11.40);
        return true;
    }
    return false;
}
}
