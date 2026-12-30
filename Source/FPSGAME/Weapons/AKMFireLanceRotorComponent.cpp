#include "AKMFireLanceRotorComponent.h"
#include "AKMFireLanceKineticComponent.h"
#include "AKMRedRidge.h"
#include "GunsmithSystem.h"
#include "../FPSGAMECharacter.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../UI/ColdSteelInventoryTypes.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Misc/App.h"
#include "NiagaraComponent.h"
#include "NiagaraSystem.h"

namespace
{
    constexpr float IdleSpinDegPerSec      = 320.f;
    constexpr float OverdriveSpinDegPerSec = 2160.f; // 6 full rev/s under sustained fire
    constexpr float PreviewSpinDegPerSec   = 420.f;
    constexpr float Rotor3PNearDistCM      = 1200.f;
    constexpr float Rotor3PCullDistCM      = 3000.f;
    const FName ParamCoreHeat(TEXT("CoreHeat"));
    const FName ParamMachAlpha(TEXT("MachAlpha"));
    const FName ParamOverload01(TEXT("Overload01"));
    const FName ParamAdsDim(TEXT("AdsDim"));
    const FName ParamSwirlPhase(TEXT("SwirlPhase"));
    const FName ParamSurge01(TEXT("Surge01"));
    const FName ParamUserIntensity(TEXT("User.Intensity"));
    const FName ParamUserOverload(TEXT("User.Overload"));
    const FName ParamUserScale(TEXT("User.Scale"));
    const FName MuzzleSeatSocket(TEXT("RR_VisualMuzzleSeat"));
    const FVector MuzzleAnchorFallback(0.08f, 59.40f, 4.26f);
    const FRotator MuzzleForwardRot(0.f, 90.f, 0.f);

    FVector ResolveMuzzleSeatLocal(const UStaticMeshComponent* Ext)
    {
        if (IsValid(Ext) && Ext->DoesSocketExist(MuzzleSeatSocket))
            return Ext->GetSocketTransform(MuzzleSeatSocket, RTS_Component).GetLocation();
        return MuzzleAnchorFallback;
    }

    void ConfigureWeaponFXPrimitive(UPrimitiveComponent* Comp, const UStaticMeshComponent* Ext)
    {
        if (!Comp || !Ext) return;
        Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Comp->SetCastShadow(false);
        Comp->bReceivesDecals = false;
        Comp->bVisibleInRayTracing = false;
        Comp->bAffectDistanceFieldLighting = false;
        Comp->bAffectDynamicIndirectLighting = false;
        Comp->SetCanEverAffectNavigation(false);
        Comp->bUseAttachParentBound = false;
        Comp->LDMaxDrawDistance = Rotor3PCullDistCM;
        Comp->SetCachedMaxDrawDistance(Rotor3PCullDistCM);
        Comp->SetOwnerNoSee(Ext->bOwnerNoSee);
        Comp->SetOnlyOwnerSee(Ext->bOnlyOwnerSee);
        Comp->SetFirstPersonPrimitiveType(Ext->FirstPersonPrimitiveType);
        Comp->ComponentTags.AddUnique(TEXT("WeaponTransientFX"));
    }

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
    if (IsValid(MachCone))
        MachCone->DestroyComponent();
    if (IsValid(RefractSheath))
        RefractSheath->DestroyComponent();
    if (IsValid(LanceTipNiagara))
    {
        LanceTipNiagara->DeactivateImmediate();
        LanceTipNiagara->DestroyComponent();
    }
    if (IsValid(GunRimLight))
        GunRimLight->DestroyComponent();
    MachCone = nullptr;
    RefractSheath = nullptr;
    LanceTipNiagara = nullptr;
    GunRimLight = nullptr;
    Rotor.Reset();
    Exterior.Reset();
    RotorMID = nullptr;
    BodyMID = nullptr;
    MachMID = nullptr;
    RefractMID = nullptr;
    bOwnsRotorComponent = false;
    LastCoreHeat = -1.f;
    LastMachAlpha = -1.f;
    LastMachOverload = -1.f;
    LastMachAdsDim = -1.f;
    LastSwirlPhase = -1.f;
    LastSurge01 = -1.f;
    LastTipIntensity = -1.f;
    LastTipOverload = -1.f;
    LastRimLightIntensity = -1.f;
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
        SmoothedMachAlpha = 0.f;
        SmoothedOverload01 = 0.f;
        SmoothedSurge01 = 0.f;
        FirstPersonRig.DestroyOwnedRotor();
        bWorldDirty = true;
    }

    NotifyWorldWeaponChanged();
}

void UAKMFireLanceRotorComponent::NotifyShot()
{
    if (!ShouldRunPresentation())
        return;
    // Full-auto friendly thermal climb with smooth lingering afterglow hold (~0.30 s hold + ~2.2 s cool-down)
    OverdriveAlpha = FMath::Min(1.f, OverdriveAlpha + 0.34f);
    OverdriveHold = 0.30f;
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
    SmoothedMachAlpha = 0.f;
    SmoothedOverload01 = 0.f;
    SmoothedSurge01 = 0.f;
    if (ShouldRunPresentation())
    {
        if (FirstPersonRig.Exterior.IsValid())
            PushRigPresentation(FirstPersonRig, SpinAngleDeg, 0.08f, 0.f, 0.f, 0.f, SwirlPhase, SwirlAngleDeg, 0.f, false);
        for (FAKMFireLanceRotorRig& Rig : WorldRigs)
            if (Rig.Exterior.IsValid())
                PushRigPresentation(Rig, SpinAngleDeg, 0.08f, 0.f, 0.f, 0.f, SwirlPhase, SwirlAngleDeg, 0.f, true);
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
    PushRigPresentation(FirstPersonRig, SpinAngleDeg, PreviewHeat, 0.f, 0.f, 0.f, 0.f, 0.f, 0.f, false);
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
    float MachAlpha,
    float Overload01,
    float AdsDim,
    float SwirlPhaseVal,
    float SwirlDeg,
    float Surge01Val,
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
        if (IsValid(Rig.MachCone))
        {
            const bool bShowMach = bVis && !bHid && MachAlpha > 0.012f;
            if (Rig.MachCone->IsVisible() != bShowMach)
                Rig.MachCone->SetVisibility(bShowMach, false);
            Rig.MachCone->SetOwnerNoSee(Ext->bOwnerNoSee);
            Rig.MachCone->SetOnlyOwnerSee(Ext->bOnlyOwnerSee);
            Rig.MachCone->SetFirstPersonPrimitiveType(Ext->FirstPersonPrimitiveType);
        }
        if (IsValid(Rig.RefractSheath))
        {
            const bool bShowRef = bVis && !bHid && MachAlpha > 0.012f;
            if (Rig.RefractSheath->IsVisible() != bShowRef)
                Rig.RefractSheath->SetVisibility(bShowRef, false);
            Rig.RefractSheath->SetOwnerNoSee(Ext->bOwnerNoSee);
            Rig.RefractSheath->SetOnlyOwnerSee(Ext->bOnlyOwnerSee);
            Rig.RefractSheath->SetFirstPersonPrimitiveType(Ext->FirstPersonPrimitiveType);
        }
        if (IsValid(Rig.LanceTipNiagara))
        {
            Rig.LanceTipNiagara->SetOwnerNoSee(Ext->bOwnerNoSee);
            Rig.LanceTipNiagara->SetOnlyOwnerSee(Ext->bOnlyOwnerSee);
            Rig.LanceTipNiagara->SetFirstPersonPrimitiveType(Ext->FirstPersonPrimitiveType);
            if (!bVis || bHid)
                Rig.LanceTipNiagara->Deactivate();
        }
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

    const float TipIntensity = FMath::Clamp(FMath::Max(MachAlpha, OverdriveAlpha * 0.90f) * (1.f - AdsDim * 0.78f), 0.f, 1.f);
    const float TipOverload  = FMath::Clamp(Overload01 * (1.f - AdsDim * 0.82f), 0.f, 1.f);
    if ((MachAlpha > 0.012f || TipIntensity > 0.03f) && !bMachAssetsLoaded)
    {
        bMachAssetsLoaded = true;
        MachConeAsset        = LoadObject<UStaticMesh>(nullptr, UAKMFireLanceKineticComponent::MachConeMeshPath);
        MachConeMatAsset     = LoadObject<UMaterialInterface>(nullptr, UAKMFireLanceKineticComponent::MachConeMatPath);
        RefractSheathAsset   = LoadObject<UStaticMesh>(nullptr, UAKMFireLanceKineticComponent::RefractSheathMeshPath);
        RefractSheathMatAsset = LoadObject<UMaterialInterface>(nullptr, UAKMFireLanceKineticComponent::RefractSheathMatPath);
        LanceTipNiagaraAsset = LoadObject<UNiagaraSystem>(nullptr, UAKMFireLanceKineticComponent::LanceTipNiagaraPath);
    }

    // 1) Coaxial helical flame spiral cone + whisper-thin heat-distortion shroud (anchored to exact barrel bore RR_VisualMuzzleSeat!)
    const FVector MuzzleLoc = ResolveMuzzleSeatLocal(Ext);
    if (MachAlpha > 0.012f)
    {
        if (!IsValid(Rig.MachCone) && MachConeAsset && MachConeMatAsset && GetOwner())
        {
            auto* MC = NewObject<UStaticMeshComponent>(GetOwner());
            GetOwner()->AddInstanceComponent(MC);
            MC->SetStaticMesh(MachConeAsset);
            ConfigureWeaponFXPrimitive(MC, Ext);
            MC->AttachToComponent(Ext, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
            MC->SetRelativeLocation(MuzzleLoc);
            MC->SetRelativeRotation(MuzzleForwardRot);
            MC->SetRelativeScale3D(FVector::OneVector);
            MC->RegisterComponent();
            Rig.MachMID = UMaterialInstanceDynamic::Create(MachConeMatAsset, this);
            MC->SetMaterial(0, Rig.MachMID);
            Rig.MachCone = MC;
        }
        if (!IsValid(Rig.RefractSheath) && RefractSheathAsset && RefractSheathMatAsset && GetOwner())
        {
            auto* RS = NewObject<UStaticMeshComponent>(GetOwner());
            GetOwner()->AddInstanceComponent(RS);
            RS->SetStaticMesh(RefractSheathAsset);
            ConfigureWeaponFXPrimitive(RS, Ext);
            RS->AttachToComponent(Ext, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
            RS->SetRelativeLocation(MuzzleLoc);
            RS->SetRelativeRotation(MuzzleForwardRot);
            RS->SetRelativeScale3D(FVector::OneVector);
            RS->RegisterComponent();
            Rig.RefractMID = UMaterialInstanceDynamic::Create(RefractSheathMatAsset, this);
            RS->SetMaterial(0, Rig.RefractMID);
            Rig.RefractSheath = RS;
        }
        if (IsValid(Rig.MachCone))
        {
            if (!Rig.MachCone->IsVisible()) Rig.MachCone->SetVisibility(true, false);
            // Smooth coaxial spiral rotation coupled to furnace turbine + sleek forward surge stretch!
            const FQuat CoaxialSpin = MuzzleForwardRot.Quaternion() * FQuat(FVector::XAxisVector, FMath::DegreesToRadians(SwirlDeg));
            Rig.MachCone->SetRelativeRotation(CoaxialSpin);
            const float StretchX = 1.f + 0.14f * Surge01Val;
            const float PinchYZ  = 1.f - 0.06f * Surge01Val;
            Rig.MachCone->SetRelativeScale3D(FVector(StretchX, PinchYZ, PinchYZ));
        }
        if (IsValid(Rig.RefractSheath) && !Rig.RefractSheath->IsVisible()) Rig.RefractSheath->SetVisibility(true, false);

        if (FMath::Abs(MachAlpha - Rig.LastMachAlpha) > 0.005f
            || FMath::Abs(Overload01 - Rig.LastMachOverload) > 0.005f
            || FMath::Abs(AdsDim - Rig.LastMachAdsDim) > 0.01f
            || FMath::Abs(SwirlPhaseVal - Rig.LastSwirlPhase) > 0.002f
            || FMath::Abs(Surge01Val - Rig.LastSurge01) > 0.01f)
        {
            if (IsValid(Rig.MachMID))
            {
                Rig.MachMID->SetScalarParameterValue(ParamMachAlpha, MachAlpha);
                Rig.MachMID->SetScalarParameterValue(ParamOverload01, Overload01);
                Rig.MachMID->SetScalarParameterValue(ParamAdsDim, AdsDim);
                Rig.MachMID->SetScalarParameterValue(ParamSwirlPhase, SwirlPhaseVal);
                Rig.MachMID->SetScalarParameterValue(ParamSurge01, Surge01Val);
            }
            if (IsValid(Rig.RefractMID))
            {
                Rig.RefractMID->SetScalarParameterValue(ParamMachAlpha, MachAlpha);
                Rig.RefractMID->SetScalarParameterValue(ParamOverload01, Overload01);
                Rig.RefractMID->SetScalarParameterValue(ParamAdsDim, AdsDim);
                Rig.RefractMID->SetScalarParameterValue(ParamSwirlPhase, SwirlPhaseVal);
            }
            Rig.LastMachAlpha = MachAlpha;
            Rig.LastMachOverload = Overload01;
            Rig.LastMachAdsDim = AdsDim;
            Rig.LastSwirlPhase = SwirlPhaseVal;
            Rig.LastSurge01 = Surge01Val;
        }
    }
    else
    {
        if (IsValid(Rig.MachCone) && Rig.MachCone->IsVisible()) Rig.MachCone->SetVisibility(false, false);
        if (IsValid(Rig.RefractSheath) && Rig.RefractSheath->IsVisible()) Rig.RefractSheath->SetVisibility(false, false);
    }

    // 2) Muzzle helical orbit embers + fast sparks + 1.2-2.2 s lingering embers + fine dark smoke (NS_AKM_FireLance_LanceTip)
    if (TipIntensity > 0.03f)
    {
        if (!IsValid(Rig.LanceTipNiagara) && LanceTipNiagaraAsset && GetOwner())
        {
            auto* NC = NewObject<UNiagaraComponent>(GetOwner());
            GetOwner()->AddInstanceComponent(NC);
            NC->SetAutoActivate(false);
            NC->SetAutoDestroy(false);
            NC->SetAsset(LanceTipNiagaraAsset);
            ConfigureWeaponFXPrimitive(NC, Ext);
            NC->AttachToComponent(Ext, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
            NC->SetRelativeLocation(MuzzleLoc);
            NC->SetRelativeRotation(MuzzleForwardRot);
            NC->RegisterComponent();
            NC->SetVariableFloat(ParamUserScale, bSyncVisibilityFromExterior ? 1.0f : 0.85f);
            Rig.LanceTipNiagara = NC;
        }
        if (IsValid(Rig.LanceTipNiagara))
        {
            if (!Rig.LanceTipNiagara->IsActive())
                Rig.LanceTipNiagara->Activate(false);
            if (FMath::Abs(TipIntensity - Rig.LastTipIntensity) > 0.02f)
            {
                Rig.LanceTipNiagara->SetVariableFloat(ParamUserIntensity, TipIntensity);
                Rig.LastTipIntensity = TipIntensity;
            }
            if (FMath::Abs(TipOverload - Rig.LastTipOverload) > 0.02f)
            {
                Rig.LanceTipNiagara->SetVariableFloat(ParamUserOverload, TipOverload);
                Rig.LastTipOverload = TipOverload;
            }
        }
    }
    else if (IsValid(Rig.LanceTipNiagara) && Rig.LanceTipNiagara->IsActive())
    {
        Rig.LanceTipNiagara->SetVariableFloat(ParamUserIntensity, 0.f);
        Rig.LanceTipNiagara->SetVariableFloat(ParamUserOverload, 0.f);
        Rig.LanceTipNiagara->Deactivate();
        Rig.LastTipIntensity = 0.f;
        Rig.LastTipOverload = 0.f;
    }

    // 3) 1P-only warm metallic steel bounce rim-light (strictly ue5-lighting-workflow compliant: Unitless k=7.0, R=175cm, NoShadow!)
    if (!bSyncVisibilityFromExterior)
    {
        const float RimDrive = FMath::Clamp(FMath::Max(MachAlpha * 0.95f, OverdriveAlpha * 0.72f) * (1.f - AdsDim * 0.45f), 0.f, 1.f);
        const float DesiredIntensity = RimDrive * 3.4f;
        if (DesiredIntensity > 0.04f)
        {
            if (!IsValid(Rig.GunRimLight) && GetOwner())
            {
                auto* PL = NewObject<UPointLightComponent>(GetOwner());
                GetOwner()->AddInstanceComponent(PL);
                PL->SetIntensityUnits(ELightUnits::Unitless);
                PL->bUseInverseSquaredFalloff = false;
                PL->SetLightFalloffExponent(7.0f);
                PL->SetAttenuationRadius(175.f);
                PL->SetSourceRadius(10.f);
                PL->SetSoftSourceRadius(20.f);
                PL->SetInverseExposureBlend(0.74f);
                PL->SetSpecularScale(0.42f);
                PL->SetCastShadows(false);
                PL->SetCastVolumetricShadow(false);
                PL->SetVolumetricScatteringIntensity(0.f);
                PL->SetAffectTranslucentLighting(false);
                PL->ComponentTags.AddUnique(FName(TEXT("WeaponTransientFX")));
                PL->MaxDrawDistance = 1200.f;
                PL->MaxDistanceFadeRange = 300.f;
                PL->AttachToComponent(Ext, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
                PL->SetRelativeLocation(FVector(5.5f, 44.0f, 11.0f));
                PL->RegisterComponent();
                Rig.GunRimLight = PL;
            }
            if (IsValid(Rig.GunRimLight))
            {
                if (!Rig.GunRimLight->IsVisible()) Rig.GunRimLight->SetVisibility(true, false);
                if (FMath::Abs(DesiredIntensity - Rig.LastRimLightIntensity) > 0.04f)
                {
                    const FLinearColor RimCol = FMath::Lerp(FLinearColor(1.0f, 0.44f, 0.12f), FLinearColor(1.0f, 0.78f, 0.46f), Overload01);
                    Rig.GunRimLight->SetLightColor(RimCol, true);
                    Rig.GunRimLight->SetIntensity(DesiredIntensity);
                    Rig.LastRimLightIntensity = DesiredIntensity;
                }
            }
        }
        else if (IsValid(Rig.GunRimLight) && Rig.GunRimLight->IsVisible())
        {
            Rig.GunRimLight->SetVisibility(false, false);
            Rig.LastRimLightIntensity = 0.f;
        }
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

    // Decay post-shot electromagnetic overdrive slowly over ~2.2 s for realistic lingering barrel heat & embers
    if (OverdriveHold > 0.f)
        OverdriveHold = FMath::Max(0.f, OverdriveHold - DeltaTime);
    else if (OverdriveAlpha > 0.f)
        OverdriveAlpha = FMath::Max(0.f, OverdriveAlpha - DeltaTime * 0.45f);

    // 1:1 coupling with UAKMFireLanceKineticComponent flywheel velocity + dual-rate visual cool-down afterglow!
    float TargetSpin = FMath::Lerp(IdleSpinDegPerSec, OverdriveSpinDegPerSec, OverdriveAlpha * OverdriveAlpha * 0.35f + OverdriveAlpha * 0.65f);
    PulseClock += DeltaTime;
    const float IdleBreath = 0.28f + 0.08f * FMath::Sin(PulseClock * 2.8f);
    float TargetHeat = FMath::Clamp(FMath::Lerp(IdleBreath, 1.0f, OverdriveAlpha), 0.f, 1.f);
    float TargetMachAlpha = 0.f;
    float TargetOverload01 = 0.f;
    float TargetSurge01 = 0.f;
    if (!CachedKinetic.IsValid() && GetOwner())
        CachedKinetic = GetOwner()->FindComponentByClass<UAKMFireLanceKineticComponent>();
    if (const auto* Kinetic = CachedKinetic.Get())
    {
        float KSpin = 0.f, KHeat = 0.f;
        Kinetic->GetRotorTelemetry(KSpin, KHeat, TargetMachAlpha, TargetOverload01, &TargetSurge01);
        TargetSpin = FMath::Max(TargetSpin, KSpin);
        TargetHeat = FMath::Max(TargetHeat, KHeat);
    }
    // Sustained full-auto fire gently pre-ignites low-profile barrel wisps while accumulated heat leads full spiral ramp
    const float FullAutoAfterglow = FMath::Clamp((OverdriveAlpha - 0.35f) * 0.25f, 0.f, 0.16f);
    TargetMachAlpha = FMath::Max(TargetMachAlpha, FullAutoAfterglow);

    // Fast ignition / slow physical cool-down (~1.8 s retraction & charred ember dissolution, zero hard-pop!)
    SmoothedSpinRate   = FMath::FInterpTo(SmoothedSpinRate,   TargetSpin,       DeltaTime, TargetSpin > SmoothedSpinRate ? 12.f : 3.2f);
    SmoothedHeat       = FMath::FInterpTo(SmoothedHeat,       TargetHeat,       DeltaTime, TargetHeat > SmoothedHeat ? 10.f : 2.2f);
    SmoothedMachAlpha  = FMath::FInterpTo(SmoothedMachAlpha,  TargetMachAlpha,  DeltaTime, TargetMachAlpha > SmoothedMachAlpha ? 14.f : 1.75f);
    SmoothedOverload01 = FMath::FInterpTo(SmoothedOverload01, TargetOverload01, DeltaTime, TargetOverload01 > SmoothedOverload01 ? 12.f : 1.60f);
    SmoothedSurge01    = FMath::FInterpTo(SmoothedSurge01,    TargetSurge01,    DeltaTime, TargetSurge01 > SmoothedSurge01 ? 16.f : 2.10f);
    if (TargetMachAlpha <= 0.f && SmoothedMachAlpha < 0.008f) SmoothedMachAlpha = 0.f;
    if (TargetOverload01 <= 0.f && SmoothedOverload01 < 0.008f) SmoothedOverload01 = 0.f;
    if (TargetSurge01 <= 0.f && SmoothedSurge01 < 0.008f) SmoothedSurge01 = 0.f;
    const float MachAlpha = SmoothedMachAlpha;
    const float Overload01 = SmoothedOverload01;
    SpinAngleDeg = FMath::Fmod(SpinAngleDeg + SmoothedSpinRate * DeltaTime, 360.f);
    // Coupled silky helical flame rotation & integer-wrapped UV swirl phase (zero seam jump)
    const float SwirlDegPerSec = SmoothedSpinRate * (0.24f + 0.14f * SmoothedSurge01);
    SwirlAngleDeg = FMath::Fmod(SwirlAngleDeg + SwirlDegPerSec * DeltaTime, 360.f);
    SwirlPhase = FMath::Fmod(SwirlPhase + (SwirlDegPerSec / 360.f) * DeltaTime, 1000.f);
    const float CoreHeat = FMath::Clamp(SmoothedHeat, 0.f, 1.f);

    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    const float AdsDim1P = (Char && Char->IsLocallyControlled()) ? FMath::Clamp(Char->GetWeaponADSFactor(), 0.f, 1.f) : 0.f;
    bool bAnyActive = false;
    bool bHas1PVisible = false;

    // 1. First-person viewmodel rotor + Mach shock cone
    if (Char && Char->IsLocallyControlled() && Char->bInventoryWeaponReady)
    {
        if (UStaticMeshComponent* Ext1P = FindFirstPersonExterior(Char))
        {
            UStaticMeshComponent* Rotor1P = AKMRedRidge::EnsureRotorAttached(Ext1P, true);
            if (IsValid(Rotor1P))
            {
                if (FirstPersonRig.Exterior.Get() != Ext1P || FirstPersonRig.Rotor.Get() != Rotor1P)
                {
                    FirstPersonRig.DestroyOwnedRotor();
                    FirstPersonRig.Exterior = Ext1P;
                    FirstPersonRig.Rotor = Rotor1P;
                    FirstPersonRig.bOwnsRotorComponent = false;
                }
                bAnyActive = true;
                if (Char->AKMViewmodel->IsVisible() && !Char->AKMViewmodel->bHiddenInGame)
                {
                    PushRigPresentation(FirstPersonRig, SpinAngleDeg, CoreHeat, MachAlpha, Overload01, AdsDim1P, SwirlPhase, SwirlAngleDeg, SmoothedSurge01, false);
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
                if (IsValid(Rig.MachCone) && Rig.MachCone->IsVisible())
                    Rig.MachCone->SetVisibility(false, false);
                if (IsValid(Rig.RefractSheath) && Rig.RefractSheath->IsVisible())
                    Rig.RefractSheath->SetVisibility(false, false);
                if (IsValid(Rig.LanceTipNiagara) && Rig.LanceTipNiagara->IsActive())
                    Rig.LanceTipNiagara->Deactivate();
                continue;
            }

            PushRigPresentation(Rig, SpinAngleDeg, CoreHeat, MachAlpha, Overload01, 0.f, SwirlPhase, SwirlAngleDeg, SmoothedSurge01, true);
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
    FirstPersonRig.DestroyOwnedRotor();
    Super::EndPlay(EndPlayReason);
}
