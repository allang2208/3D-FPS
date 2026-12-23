#include "AKMFireLanceRotorComponent.h"
#include "AKMRedRidge.h"
#include "GunsmithSystem.h"
#include "../FPSGAMECharacter.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../UI/ColdSteelInventoryTypes.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Misc/App.h"

namespace
{
    constexpr float IdleSpinDegPerSec      = 320.f;
    constexpr float OverdriveSpinDegPerSec = 2160.f; // 6 full rev/s under sustained fire
    constexpr float PreviewSpinDegPerSec   = 420.f;
    constexpr float Rotor3PNearDistCM      = 1200.f;
    constexpr float Rotor3PCullDistCM      = 3000.f;
    const FName ParamCoreHeat(TEXT("CoreHeat"));

    UStaticMeshComponent* FindFirstPersonExterior(const AFPSGAMECharacter* Char)
    {
        if (!Char || !IsValid(Char->AKMViewmodel))
            return nullptr;
        return AKMRedRidge::RailExterior(Char->AKMViewmodel);
    }

    bool IsChildOfComponent(const USceneComponent* Child, const USceneComponent* Ancestor)
    {
        for (const USceneComponent* Walk = Child; Walk; Walk = Walk->GetAttachParent())
            if (Walk == Ancestor)
                return true;
        return false;
    }

    UMaterialInstanceDynamic* EnsureSlotMID(UStaticMeshComponent* Comp, int32 SlotIndex)
    {
        if (!IsValid(Comp) || SlotIndex < 0 || SlotIndex >= Comp->GetNumMaterials())
            return nullptr;
        UMaterialInterface* Cur = Comp->GetMaterial(SlotIndex);
        if (!Cur)
            return nullptr;
        if (auto* Existing = Cast<UMaterialInstanceDynamic>(Cur))
            return Existing;
        return Comp->CreateDynamicMaterialInstance(SlotIndex, Cur);
    }
}

void FAKMFireLanceRotorRig::DestroyOwnedRotor()
{
    if (bOwnsRotorComponent && Rotor.IsValid())
        Rotor->DestroyComponent();
    Rotor.Reset();
    Exterior.Reset();
    RotorMID = nullptr;
    BodyMID = nullptr;
    bOwnsRotorComponent = false;
    LastCoreHeat = -1.f;
}

UAKMFireLanceRotorComponent::UAKMFireLanceRotorComponent()
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.bStartWithTickEnabled = false;
    PrimaryComponentTick.TickGroup = TG_PostUpdateWork;
}

bool UAKMFireLanceRotorComponent::ShouldRunPresentation() const
{
    const UWorld* World = GetWorld();
    const UGameInstance* GI = World ? World->GetGameInstance() : nullptr;
    return World && World->GetNetMode() != NM_DedicatedServer && !IsRunningDedicatedServer()
        && !(GI && GI->IsDedicatedServerInstance()) && FApp::CanEverRender();
}

bool UAKMFireLanceRotorComponent::HasFireLanceOnActor(const AActor* Actor)
{
    if (!IsValid(Actor))
        return false;
    if (const auto* Char = Cast<AFPSGAMECharacter>(Actor); Char && AKMRedRidge::InstalledOn(Char->AKMViewmodel))
        return true;
    if (const USceneComponent* Root = Actor->GetRootComponent())
    {
        TArray<USceneComponent*> Children;
        Root->GetChildrenComponents(true, Children);
        for (const USceneComponent* Child : Children)
        {
            if (const auto* SM = Cast<UStaticMeshComponent>(Child); SM && SM->GetStaticMesh())
            {
                if (AKMRedRidge::IsExteriorMeshPath(SM->GetStaticMesh()->GetPathName()))
                    return true;
            }
        }
    }
    return false;
}

void UAKMFireLanceRotorComponent::Configure(const UColdSteelStatusModel* InProfile, bool bWeaponSwitched)
{
    if (!ShouldRunPresentation())
    {
        SetComponentTickEnabled(false);
        return;
    }

    const FColdSteelItem* Item = InProfile && !InProfile->ActiveProductionTool() ? InProfile->ActiveFirearm() : nullptr;
    const UGunsmithSystem* Gunsmith = InProfile && InProfile->GetGameInstance()
        ? InProfile->GetGameInstance()->GetSubsystem<UGunsmithSystem>() : nullptr;
    const bool bNowEquipped = Item && Item->Definition == AKMRedRidge::Weapon
        && Gunsmith && Gunsmith->Installed(*Item).FindRef(AKMRedRidge::Slot) == AKMRedRidge::Id;

    if (bWeaponSwitched || bNowEquipped != bLocalEquipped)
    {
        bLocalEquipped = bNowEquipped;
        OverdriveAlpha = 0.f;
        OverdriveHold = 0.f;
        FirstPersonRig.Exterior.Reset();
        FirstPersonRig.Rotor.Reset();
        FirstPersonRig.RotorMID = nullptr;
        FirstPersonRig.BodyMID = nullptr;
        FirstPersonRig.LastCoreHeat = -1.f;
        bWorldDirty = true;
    }

    NotifyWorldWeaponChanged();
}

void UAKMFireLanceRotorComponent::NotifyShot()
{
    if (!ShouldRunPresentation())
        return;
    OverdriveAlpha = FMath::Min(1.f, OverdriveAlpha + 0.42f);
    OverdriveHold = 0.18f;
    if (WorldRigs.IsEmpty() && !FirstPersonRig.Exterior.IsValid())
        bWorldDirty = true;
    SetComponentTickEnabled(true);
}

void UAKMFireLanceRotorComponent::NotifyWorldWeaponChanged()
{
    if (!ShouldRunPresentation())
    {
        SetComponentTickEnabled(false);
        return;
    }

    bWorldDirty = true;
    RefreshWorldRigs();

    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    const bool bHas1P = Char && Char->IsLocallyControlled() && FindFirstPersonExterior(Char) != nullptr;
    const bool bAny = bHas1P || bLocalEquipped || !WorldRigs.IsEmpty();
    if (bAny)
    {
        SetComponentTickInterval(0.f);
        SetComponentTickEnabled(true);
    }
    else
    {
        OverdriveAlpha = 0.f;
        OverdriveHold = 0.f;
        SetComponentTickEnabled(false);
    }
}

void UAKMFireLanceRotorComponent::HandleOwnerDeath()
{
    OverdriveAlpha = 0.f;
    OverdriveHold = 0.f;
    if (ShouldRunPresentation())
    {
        if (FirstPersonRig.Exterior.IsValid())
            PushRigPresentation(FirstPersonRig, SpinAngleDeg, 0.08f, false);
        for (FAKMFireLanceRotorRig& Rig : WorldRigs)
            if (Rig.Exterior.IsValid())
                PushRigPresentation(Rig, SpinAngleDeg, 0.08f, true);
    }
    SetComponentTickEnabled(false);
}

void UAKMFireLanceRotorComponent::AdvancePreviewSpin(float DeltaTime)
{
    if (!ShouldRunPresentation() || DeltaTime <= 0.f)
        return;
    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    UStaticMeshComponent* Ext = FindFirstPersonExterior(Char);
    if (!IsValid(Ext))
        return;

    UStaticMeshComponent* Rotor = AKMRedRidge::EnsureRotorAttached(Ext, true);
    if (!IsValid(Rotor))
        return;

    PulseClock += DeltaTime;
    SpinAngleDeg = FMath::Fmod(SpinAngleDeg + PreviewSpinDegPerSec * DeltaTime, 360.f);

    FirstPersonRig.Exterior = Ext;
    FirstPersonRig.Rotor = Rotor;
    FirstPersonRig.bOwnsRotorComponent = false;
    const float PreviewHeat = 0.42f + 0.14f * FMath::Sin(PulseClock * 3.1f);
    PushRigPresentation(FirstPersonRig, SpinAngleDeg, PreviewHeat, false);
}

void UAKMFireLanceRotorComponent::DestroyWorldRigs()
{
    for (FAKMFireLanceRotorRig& Rig : WorldRigs)
        Rig.DestroyOwnedRotor();
    WorldRigs.Reset();
}

void UAKMFireLanceRotorComponent::RefreshWorldRigs()
{
    bWorldDirty = false;
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !Char->GetRootComponent())
    {
        DestroyWorldRigs();
        return;
    }

    TArray<UStaticMeshComponent*> Live3PExteriors;
    TArray<USceneComponent*> Children;
    Char->GetRootComponent()->GetChildrenComponents(true, Children);
    for (USceneComponent* Child : Children)
    {
        auto* SM = Cast<UStaticMeshComponent>(Child);
        if (!IsValid(SM) || !SM->GetStaticMesh())
            continue;
        if (Char->AKMViewmodel && IsChildOfComponent(SM, Char->AKMViewmodel))
            continue;
        if (AKMRedRidge::IsExteriorMeshPath(SM->GetStaticMesh()->GetPathName()))
            Live3PExteriors.AddUnique(SM);
    }

    // Prune rigs whose 3P exterior disappeared
    for (int32 I = WorldRigs.Num() - 1; I >= 0; --I)
    {
        if (!WorldRigs[I].Exterior.IsValid() || !Live3PExteriors.Contains(WorldRigs[I].Exterior.Get()))
        {
            WorldRigs[I].DestroyOwnedRotor();
            WorldRigs.RemoveAtSwap(I);
        }
    }

    // Attach lightweight transient 3P rotor onto each live 3P Fire Lance exterior
    for (UStaticMeshComponent* Ext3P : Live3PExteriors)
    {
        const bool bAlready = WorldRigs.ContainsByPredicate([Ext3P](const FAKMFireLanceRotorRig& R)
        {
            return R.Exterior.Get() == Ext3P && R.Rotor.IsValid();
        });
        if (bAlready)
            continue;

        UStaticMeshComponent* Rotor3P = AKMRedRidge::EnsureRotorAttached(Ext3P, false);
        if (!IsValid(Rotor3P))
            continue;
        Rotor3P->LDMaxDrawDistance = Rotor3PCullDistCM;

        FAKMFireLanceRotorRig NewRig;
        NewRig.Exterior = Ext3P;
        NewRig.Rotor = Rotor3P;
        NewRig.bOwnsRotorComponent = true;
        WorldRigs.Add(MoveTemp(NewRig));
    }

    if (const UWorld* W = GetWorld())
        NextWorldScanTime = static_cast<float>(W->GetTimeSeconds()) + 1.0f;
}

void UAKMFireLanceRotorComponent::EnsureRigMIDs(FAKMFireLanceRotorRig& Rig)
{
    UStaticMeshComponent* Rotor = Rig.Rotor.Get();
    if (IsValid(Rotor) && (!IsValid(Rig.RotorMID) || Rotor->GetMaterial(0) != Rig.RotorMID))
    {
        Rig.RotorMID = EnsureSlotMID(Rotor, 0);
        Rig.LastCoreHeat = -1.f;
    }
    UStaticMeshComponent* Ext = Rig.Exterior.Get();
    if (IsValid(Ext) && (!IsValid(Rig.BodyMID) || Ext->GetMaterial(0) != Rig.BodyMID))
    {
        Rig.BodyMID = EnsureSlotMID(Ext, 0);
        Rig.LastCoreHeat = -1.f;
    }
}

void UAKMFireLanceRotorComponent::PushRigPresentation(
    FAKMFireLanceRotorRig& Rig,
    float AngleDeg,
    float CoreHeat,
    bool bSyncVisibilityFromExterior)
{
    UStaticMeshComponent* Ext = Rig.Exterior.Get();
    UStaticMeshComponent* Rotor = Rig.Rotor.Get();
    if (!IsValid(Ext) || !IsValid(Rotor))
        return;

    if (bSyncVisibilityFromExterior)
    {
        const bool bVis = Ext->IsVisible();
        const bool bHid = Ext->bHiddenInGame;
        if (Rotor->IsVisible() != bVis)
            Rotor->SetVisibility(bVis, false);
        if (Rotor->bHiddenInGame != bHid)
            Rotor->SetHiddenInGame(bHid, false);
        if (Rotor->bOwnerNoSee != Ext->bOwnerNoSee)
            Rotor->SetOwnerNoSee(Ext->bOwnerNoSee);
        if (Rotor->bOnlyOwnerSee != Ext->bOnlyOwnerSee)
            Rotor->SetOnlyOwnerSee(Ext->bOnlyOwnerSee);
        if (Rotor->FirstPersonPrimitiveType != Ext->FirstPersonPrimitiveType)
            Rotor->SetFirstPersonPrimitiveType(Ext->FirstPersonPrimitiveType);
        if (!bVis || bHid)
            return;
    }

    // Coaxial high-speed rotation around the barrel longitudinal Y axis (zero wobble!)
    Rotor->SetRelativeRotation(FQuat(FVector::YAxisVector, FMath::DegreesToRadians(AngleDeg)));

    EnsureRigMIDs(Rig);
    if (FMath::Abs(CoreHeat - Rig.LastCoreHeat) > 0.004f)
    {
        if (IsValid(Rig.RotorMID))
            Rig.RotorMID->SetScalarParameterValue(ParamCoreHeat, CoreHeat);
        if (IsValid(Rig.BodyMID))
            Rig.BodyMID->SetScalarParameterValue(ParamCoreHeat, CoreHeat);
        Rig.LastCoreHeat = CoreHeat;
    }
}

void UAKMFireLanceRotorComponent::TickComponent(
    float DeltaTime,
    ELevelTick TickType,
    FActorComponentTickFunction* ThisTickFunction)
{
    Super::TickComponent(DeltaTime, TickType, ThisTickFunction);

    if (!ShouldRunPresentation())
    {
        SetComponentTickEnabled(false);
        return;
    }

    if (!CachedHealth.IsValid() && GetOwner())
        CachedHealth = GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>();
    if (const auto* Health = CachedHealth.Get(); Health && Health->IsDead())
    {
        HandleOwnerDeath();
        return;
    }

    // Decay post-shot electromagnetic overdrive smoothly over ~1.35 s
    if (OverdriveHold > 0.f)
        OverdriveHold = FMath::Max(0.f, OverdriveHold - DeltaTime);
    else if (OverdriveAlpha > 0.f)
        OverdriveAlpha = FMath::Max(0.f, OverdriveAlpha - DeltaTime * 0.78f);

    PulseClock += DeltaTime;
    const float SpinRate = FMath::Lerp(IdleSpinDegPerSec, OverdriveSpinDegPerSec, OverdriveAlpha * OverdriveAlpha * 0.35f + OverdriveAlpha * 0.65f);
    SpinAngleDeg = FMath::Fmod(SpinAngleDeg + SpinRate * DeltaTime, 360.f);

    const float IdleBreath = 0.28f + 0.08f * FMath::Sin(PulseClock * 2.8f);
    const float CoreHeat = FMath::Clamp(FMath::Lerp(IdleBreath, 1.0f, OverdriveAlpha), 0.f, 1.f);

    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    bool bAnyActive = false;
    bool bHas1PVisible = false;

    // 1. First-person viewmodel rotor
    if (Char && Char->IsLocallyControlled() && Char->bInventoryWeaponReady)
    {
        if (UStaticMeshComponent* Ext1P = FindFirstPersonExterior(Char))
        {
            UStaticMeshComponent* Rotor1P = AKMRedRidge::EnsureRotorAttached(Ext1P, true);
            if (IsValid(Rotor1P))
            {
                if (FirstPersonRig.Exterior.Get() != Ext1P || FirstPersonRig.Rotor.Get() != Rotor1P)
                {
                    FirstPersonRig.Exterior = Ext1P;
                    FirstPersonRig.Rotor = Rotor1P;
                    FirstPersonRig.RotorMID = nullptr;
                    FirstPersonRig.BodyMID = nullptr;
                    FirstPersonRig.LastCoreHeat = -1.f;
                    FirstPersonRig.bOwnsRotorComponent = false;
                }
                bAnyActive = true;
                if (Char->AKMViewmodel->IsVisible() && !Char->AKMViewmodel->bHiddenInGame)
                {
                    PushRigPresentation(FirstPersonRig, SpinAngleDeg, CoreHeat, false);
                    bHas1PVisible = true;
                }
            }
        }
    }

    // 2. Third-person world weapon rotor(s) with distance/occlusion gating
    if (Char && (bWorldDirty || (WorldRigs.IsEmpty() && bLocalEquipped && GetWorld() && GetWorld()->GetTimeSeconds() >= NextWorldScanTime)))
        RefreshWorldRigs();

    float DesiredTickInterval = bHas1PVisible ? 0.f : 0.25f;
    if (!WorldRigs.IsEmpty())
    {
        FVector ViewerLoc = FVector::ZeroVector;
        bool bHasViewer = false;
        if (const UWorld* W = GetWorld())
        {
            for (FConstPlayerControllerIterator It = W->GetPlayerControllerIterator(); It; ++It)
            {
                if (const APlayerController* PC = It->Get(); PC && PC->IsLocalController() && PC->PlayerCameraManager)
                {
                    ViewerLoc = PC->PlayerCameraManager->GetCameraLocation();
                    bHasViewer = true;
                    break;
                }
            }
        }

        for (int32 I = WorldRigs.Num() - 1; I >= 0; --I)
        {
            FAKMFireLanceRotorRig& Rig = WorldRigs[I];
            UStaticMeshComponent* Ext3P = Rig.Exterior.Get();
            if (!IsValid(Ext3P) || !Ext3P->GetStaticMesh()
                || !AKMRedRidge::IsExteriorMeshPath(Ext3P->GetStaticMesh()->GetPathName()))
            {
                Rig.DestroyOwnedRotor();
                WorldRigs.RemoveAtSwap(I);
                bWorldDirty = true;
                continue;
            }
            bAnyActive = true;

            const bool bVis = Ext3P->IsVisible() && !Ext3P->bHiddenInGame;
            const float DistCM = bHasViewer ? FVector::Dist(ViewerLoc, Ext3P->GetComponentLocation()) : 0.f;
            const bool bRecent = Ext3P->WasRecentlyRendered(0.35f);
            if (!bVis || !bRecent || DistCM >= Rotor3PCullDistCM)
            {
                if (UStaticMeshComponent* R = Rig.Rotor.Get(); IsValid(R) && (!bVis && R->IsVisible()))
                    R->SetVisibility(false, false);
                continue;
            }

            PushRigPresentation(Rig, SpinAngleDeg, CoreHeat, true);
            if (!bHas1PVisible)
            {
                const float RigInterval = (DistCM >= Rotor3PNearDistCM) ? 0.033f : 0.f;
                DesiredTickInterval = FMath::Min(DesiredTickInterval, RigInterval);
            }
        }
    }

    if (!bAnyActive && !bLocalEquipped)
    {
        OverdriveAlpha = 0.f;
        OverdriveHold = 0.f;
        SetComponentTickEnabled(false);
        return;
    }

    if (FMath::Abs(PrimaryComponentTick.TickInterval - DesiredTickInterval) > 1e-3f)
        SetComponentTickInterval(DesiredTickInterval);
}

void UAKMFireLanceRotorComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    DestroyWorldRigs();
    FirstPersonRig.Exterior.Reset();
    FirstPersonRig.Rotor.Reset();
    FirstPersonRig.RotorMID = nullptr;
    FirstPersonRig.BodyMID = nullptr;
    Super::EndPlay(EndPlayReason);
}
