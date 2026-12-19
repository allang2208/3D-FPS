#pragma once
#include "CoreMinimal.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "WeaponReloadStages.h"
#include "G18X13Audio.h"

namespace G18WeaponAssets
{
    inline constexpr const TCHAR* Definition = TEXT("ue_g18");
    inline constexpr const TCHAR* Root = TEXT("/Game/Weapons/G18/Integrated20260929");
    inline constexpr const TCHAR* Motion = TEXT("/Game/Weapons/G18/X13_R2_20261218");
    inline constexpr const TCHAR* MeshPath = TEXT("/Game/Weapons/G18/X13_R2_20261218/Single/SK_G18_Manny.SK_G18_Manny");
    inline constexpr const TCHAR* WetMaterials = TEXT("/Game/Weapons/G18/Integrated20260929/DA_G18_WetMaterials");
    inline constexpr const TCHAR* Drum50Id = TEXT("g18_drum_50");
    inline constexpr const TCHAR* Drum50Mesh = TEXT("/Game/Weapons/G18/Drum50_20261003/Meshes/SM_G18_Drum50");
    inline constexpr const TCHAR* Drum50ReloadProfile = TEXT("/Game/Weapons/G18/Drum50_20261003/Reload/DA_G18_Drum50");
    // Measured from the active magazine and slide records in X13. All times are source seconds.
    // A drum comes back on mag1. The two straight magazines exchange mag1 and mag2.
    struct FContacts
    {
        float Out,Guide;
        FWeaponReloadStages Stages;
    };
    inline FContacts Contacts(bool Empty, float Seconds)
    {
        const bool Drum=Seconds>2.8f, Extended=Seconds>2.35f;
        const float Seat=(Drum?(Empty?52.f:56.f):Extended?(Empty?43.f:48.f):(Empty?26.f:36.f))/30.f;
        const float Close=(Drum?73.f:Extended?59.f:42.f)/30.f;
        return {Drum?.5f:Empty?.3f:.6f,Seat-(Drum?2.f:1.f)/30.f,{Seat,Empty?Close-.24f:Seat,Empty?Close:Seat}};
    }
    // X13 MDL event 5004, in 30 Hz source time. The old draw sample's
    // 225 ms trim would cut into the actual raise on this bank.
    inline constexpr float DrawRaiseTime = 1.f/30.f;
    inline constexpr const TCHAR* DrawRaise = TEXT("/Game/Weapons/G18/X13Equip_20261218/S_G18_X13_Raise.S_G18_X13_Raise");
    inline constexpr const TCHAR* DrawPull = TEXT("/Game/Weapons/G18/X13Equip_20261218/S_G18_X13_Pull.S_G18_X13_Pull");
    inline constexpr const TCHAR* DrawRelease = TEXT("/Game/Weapons/G18/X13Equip_20261218/S_G18_X13_Release.S_G18_X13_Release");
    // Existing import of the base pack's Viewmodel.Small (gear_rattle_weap_small_01).
    inline constexpr const TCHAR* DrawGear = TEXT("/Game/Weapons/AKM_MW19_R1/Audio/S_AKM_MW19_Viewmodel_Small.S_AKM_MW19_Viewmodel_Small");
    inline constexpr const TCHAR* FirstDrawSounds[] = {DrawPull, DrawRelease, DrawGear};
    inline float ShotRate(double Interval, float Haste, bool Last)
    {
        // The straight-through slide reaches battery at frame 5 of the 60 Hz source.
        // Fit just that mechanical window before the next round. Gunplay retains the
        // interrupted recovery. Last round must finish its own locked endpoint.
        return Last?Haste:FMath::Max(Haste,(5.f/60.f)/FMath::Max(.001f,float(Interval)));
    }
    inline float SourceLength(bool Empty,const FString& Magazine)
    {
        return (Magazine==Drum50Id?(Empty?95.f:88.f):Magazine==TEXT("ext_mag")?(Empty?80.f:77.f):(Empty?63.f:62.f))/30.f;
    }
    inline FString Variant(const FString& Role,const FString& Magazine)
    {
        if(!Role.StartsWith(TEXT("reload")) && !Role.StartsWith(TEXT("inspect")))return Role;
        if(Magazine==Drum50Id)return Role+TEXT("_drum");
        if(Magazine==TEXT("ext_mag"))return Role+TEXT("_xmaglrg");
        return Role;
    }
    inline bool Matches(const USkeletalMeshComponent* Mesh)
    {
        return Mesh && Mesh->GetSkeletalMeshAsset() && Mesh->GetSkeletalMeshAsset()->GetPathName().Contains(TEXT("/Weapons/G18/"));
    }
    inline FString AnimationPath(const TCHAR* Clip)
    {
        return FString::Printf(TEXT("%s/Single/Animations/A_G18_%s.A_G18_%s"), Motion, Clip, Clip);
    }
    inline FString DualRoot(int32 Side) { return FString::Printf(TEXT("%s/Dual/%s"), Motion, Side ? TEXT("l") : TEXT("r")); }
    inline FString DualStem(int32 Side) { return FString::Printf(TEXT("Dual_G18_%s"), Side ? TEXT("l") : TEXT("r")); }
    inline FString DualAnimationPath(int32 Side, const FString& Clip)
    {
        const bool Revised=Clip.StartsWith(TEXT("quickcombat")) || Clip.StartsWith(TEXT("yield")) ||
            Clip.StartsWith(TEXT("equip")) || Clip.StartsWith(TEXT("holster"));
        const FString Folder=Revised?FString::Printf(TEXT("/Game/Weapons/G18/DualActions_20261218/%s"),Side?TEXT("l"):TEXT("r")):DualRoot(Side);
        return Folder + TEXT("/Animations/A_") + DualStem(Side) + TEXT("_") + Clip;
    }
    inline FString AttachmentPath(const FString& Part) { return FString(Root) + TEXT("/Attachments/SM_G18_") + Part; }
    inline FString SoundPath(const FString& Cue)
    {
        if (Cue == TEXT("Equip")) return DrawRaise;
        // Legacy binding slots also feed attachment refreshes and the replicated fallback.
        if (Cue == TEXT("Fire")) return G18X13Audio::Fire01.Path;
        if (Cue == TEXT("Suppressed")) return G18X13Audio::Sup01.Path;
        if (Cue == TEXT("MagOut")) return G18X13Audio::Reload03.Path;
        if (Cue == TEXT("MagInsert")) return G18X13Audio::Reload04.Path;
        if (Cue == TEXT("MagSeat")) return G18X13Audio::Reload045.Path;
        if (Cue == TEXT("ChargePull")) return DrawPull;
        if (Cue == TEXT("ChargeRelease")) return G18X13Audio::ReloadEmpty055.Path;
        return FString(Root) + TEXT("/Audio/S_G18_") + Cue;
    }
}
