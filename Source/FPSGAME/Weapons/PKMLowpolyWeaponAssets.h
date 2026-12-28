#pragma once
#include "CoreMinimal.h"
#include "M249WeaponAssets.h"
#include "M249MW19Assets.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Actor.h"
#include "Rendering/SkeletalMeshRenderData.h"

namespace PKMLowpolyWeaponAssets
{
inline constexpr const TCHAR* Definition = TEXT("ue_pkm_lowpoly");
inline constexpr const TCHAR* MeshPath = TEXT("/Game/Weapons/PKMLowpoly20260922/Accessories14/SK_PKM_Manny_Modular.SK_PKM_Manny_Modular");
inline constexpr const TCHAR* WetMaterialsPath = TEXT("/Game/Weapons/PKMLowpoly20260922/Finish20/DA_PKM_WetMaterials.DA_PKM_WetMaterials");
// PKM uses the mastered MW19 4-variant firing & 4-variant suppressed bank under
// /Game/Weapons/PKM_MW19_R2/Audio/ (legacy /Game/Weapons/PKMLowpoly20260922/Audio/S_PKM_Fire
// remains intact on disk for rollback).
inline constexpr const TCHAR* FireSoundPath = TEXT("/Game/Weapons/PKM_MW19_R2/Audio/S_PKM_MW19_Fire_01.S_PKM_MW19_Fire_01");
inline FString ReloadSoundPath(const TCHAR* Contact)
{
    return FString::Printf(TEXT("/Game/Weapons/PKMLowpoly20260922/ReloadAudio22/S_PKM_%s.S_PKM_%s"),Contact,Contact);
}
inline FString ChargeSoundPath(const TCHAR* Contact)
{
    return FString::Printf(TEXT("/Game/Weapons/PKMLowpoly20260922/ChargeAudio35/S_PKM_%s.S_PKM_%s"),Contact,Contact);
}
inline bool Matches(const USkeletalMeshComponent* Mesh)
{
    return Mesh && Mesh->GetSkeletalMeshAsset() && Mesh->GetSkeletalMeshAsset()->GetPathName().StartsWith(TEXT("/Game/Weapons/PKMLowpoly20260922/"));
}
inline bool SharesFeedMotion(const USkeletalMeshComponent* Mesh)
{
    return M249WeaponAssets::Matches(Mesh) || Matches(Mesh);
}
inline FString AnimationPath(const TCHAR* Clip)
{
    return FString::Printf(TEXT("/Game/Weapons/PKMLowpoly20260922/Animations/A_PKM_%s.A_PKM_%s"), Clip, Clip);
}
// Reload16 bypasses the spent-belt handling in the empty branch. Every
// mechanical event after the handoff shares the same shortened source clock.
inline float ReloadEventTime(float OriginalSeconds, bool Empty)
{
    return OriginalSeconds - (Empty && OriginalSeconds >= 2.3f ? .9f : 0.f);
}
// PKM hybrid MW19 reload prepends 1.000s (60f) of start charging-handle pull+push
// ahead of the preserved existing reload body; M249 remains unshifted (+0.0s).
inline constexpr float PKMHybridReloadShift = 1.0f;
inline float PKMReloadEventTime(float OriginalSeconds, bool Empty)
{
    return PKMHybridReloadShift + ReloadEventTime(OriginalSeconds, Empty);
}
inline UStaticMeshComponent* FindBipod(AActor* Owner)
{
    if (!Owner) return nullptr;
    TInlineComponentArray<UStaticMeshComponent*> Parts(Owner);
    for (auto* Part : Parts)
        if (Part->ComponentHasTag(TEXT("PKMBipod"))) return Part;
    return nullptr;
}
inline void RemoveBipod(AActor* Owner)
{
    if (auto* Part=FindBipod(Owner)) Part->DestroyComponent();
}
void ConfigureBipod(AActor* Owner, USkeletalMeshComponent* Weapon, bool Enabled, bool bM24AdvancedAction = false);
// Shared logical visibility predicate for PKM/M249 dual-box & dual-belt feed sections.
// Used by both 1P SetSections and Dedicated Server (-NullRHI) motion section capture so
// coplanar __OldBox and __NewBox (1,030 identical faces) can never render simultaneously.
inline bool EvaluateFeedSectionVisibility(const USkeletalMeshComponent* Mesh, const FString& Name,
    bool Reloading, bool Empty, float SourceTime, int32 Rounds, bool FeedEnabled, bool& OutVisible)
{
    const bool bM249 = M249WeaponAssets::Matches(Mesh);
    const float Shift = Matches(Mesh) ? PKMHybridReloadShift : 0.f;
    const float M249OldHide = Empty ? M249MW19Assets::BoxReloadEmptyOldHidden : M249MW19Assets::BoxReloadOldHidden;
    const float M249NewVis  = Empty ? M249MW19Assets::BoxReloadEmptyNewVisible : M249MW19Assets::BoxReloadNewVisible;
    bool Visible = true;
    if (Name.Contains(TEXT("__New"))) Visible = Reloading && SourceTime >= (bM249 ? M249NewVis : Shift + ReloadEventTime(3.55f, Empty));
    else if (Name.Contains(TEXT("__OldBox"))) Visible = !Reloading || SourceTime < (bM249 ? M249OldHide : Shift + ReloadEventTime(3.2f, Empty));
    else if (Name.Contains(TEXT("__OldBelt"))) Visible = Rounds > 0 && (!Reloading || (!Empty && SourceTime < (bM249 ? M249OldHide : Shift + ReloadEventTime(3.2f, Empty))));
    else return false;
    OutVisible = Visible && FeedEnabled;
    return true;
}
// Animated props move at their authored size. Hidden parked duplicates never
// participate in item framing or appear during the action-to-idle handoff.
inline void SetSections(USkeletalMeshComponent* Mesh, bool Reloading, bool Empty, float SourceTime, int32 Rounds, bool FeedEnabled=true)
{
    if (!SharesFeedMotion(Mesh)) return;
    const auto* Asset=Mesh->GetSkeletalMeshAsset();
    const auto* Render=Asset->GetResourceForRendering();
    if (!Render) return;
    for (int32 L=0; L<Render->LODRenderData.Num(); ++L)
        for (int32 S=0; S<Render->LODRenderData[L].RenderSections.Num(); ++S)
        {
            const int32 M=Render->LODRenderData[L].RenderSections[S].MaterialIndex;
            const FString Name=Asset->GetMaterials()[M].MaterialSlotName.ToString();
            bool Visible=true;
            if (!EvaluateFeedSectionVisibility(Mesh, Name, Reloading, Empty, SourceTime, Rounds, FeedEnabled, Visible))
                continue;
            if (Mesh->IsMaterialSectionShown(M,L)!=Visible) Mesh->ShowMaterialSection(M,S,Visible,L);
        }
}
}
