#include "TavernMirrorReflection.h"

#include "../Characters/FPSPlayerBodyComponent.h"
#include "../Weapons/TacticalDeviceComponent.h"
#include "Camera/CameraComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PrimitiveComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "SceneInterface.h"

namespace
{
static int32 GTavernLiveMirrors = 1;
static FAutoConsoleVariableRef CVarTavernLiveMirrors(
    TEXT("fps.Tavern.LiveMirrors"),
    GTavernLiveMirrors,
    TEXT("1 = enable proximity-gated real-time optical reflections on Tavern 2F/3F wall mirrors (default), 0 = static antique glass fallback."),
    ECVF_Default);

constexpr int32 MirrorRTWidth = 224;
constexpr int32 MirrorRTHeight = 320;
constexpr float MirrorMaxActivateDistCm = 300.0f;
constexpr float MirrorMaxDeactivateDistCm = 350.0f;
constexpr float MirrorActiveTickIntervalSec = 0.083f; // ~12 Hz while actively viewing a mirror
constexpr float MirrorIdleTickIntervalSec = 0.35f;    // ~2.8 Hz when inside tavern or facing away
constexpr float MirrorFarIdleTickIntervalSec = 0.65f; // ~1.5 Hz when >24 m away from tavern
constexpr double MirrorFarRejectDistCm = 2400.0;
constexpr double MirrorReleaseDistCm = 4500.0;
constexpr double MirrorReleaseDelaySec = 25.0;
constexpr double MirrorRemotePawnCullDistCm = 1200.0;
}

UTavernMirrorReflectionComponent::UTavernMirrorReflectionComponent()
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.TickInterval = MirrorIdleTickIntervalSec;
    PrimaryComponentTick.bStartWithTickEnabled = false;
    PrimaryComponentTick.bAllowTickOnDedicatedServer = false;
}

void UTavernMirrorReflectionComponent::SetRepairedState(bool bInRepaired)
{
    if (GetNetMode() == NM_DedicatedServer)
    {
        SetComponentTickEnabled(false);
        return;
    }

    bRepaired = bInRepaired;
    if (!bRepaired)
    {
        ReleaseCaptureResources();
        SetComponentTickEnabled(false);
        return;
    }

    if (!bMirrorsDiscovered)
    {
        DiscoverMirrors();
    }
    SetComponentTickEnabled(Mirrors.Num() > 0);
}

void UTavernMirrorReflectionComponent::DiscoverMirrors()
{
    Mirrors.Reset();
    bMirrorsDiscovered = true;
    AActor* Owner = GetOwner();
    if (!IsValid(Owner))
    {
        return;
    }

    TInlineComponentArray<UStaticMeshComponent*> Meshes(Owner);
    for (UStaticMeshComponent* SMC : Meshes)
    {
        if (!IsValid(SMC) || SMC->IsA<UInstancedStaticMeshComponent>())
        {
            continue;
        }
        if (!SMC->ComponentHasTag(TEXT("VillageTavern.LiveMirror")))
        {
            continue;
        }
        if (SMC->GetNumMaterials() < 3)
        {
            continue;
        }

        FMirrorSlot Slot;
        Slot.Mesh = SMC;
        // SM_InnMirror_JoineryR4 glass spans X=[-19.9..+19.9], Z=[4.3..62.9], front face at Y=-1.36 facing -Y!
        Slot.LocalCenter = FVector(0.0, -1.36, 33.6);
        Slot.LocalNormal = FVector(0.0, -1.0, 0.0);
        Slot.WidthCm = 39.8f;
        Slot.HeightCm = 58.6f;
        Slot.MID = SMC->CreateDynamicMaterialInstance(2, SMC->GetMaterial(2));
        if (Slot.MID)
        {
            OwnedMIDs.Add(Slot.MID);
            Slot.MID->SetScalarParameterValue(TEXT("LiveAlpha"), 0.0f);
            Slot.MID->SetVectorParameterValue(TEXT("MirrorSize"), FLinearColor(Slot.WidthCm, Slot.HeightCm, 0.0f, 1.0f));
        }
        Mirrors.Add(MoveTemp(Slot));
    }
}

bool UTavernMirrorReflectionComponent::EnsureCaptureResources()
{
    if (SharedRT && IsValid(CaptureComp))
    {
        return false;
    }
    AActor* Owner = GetOwner();
    if (!IsValid(Owner) || !GetWorld())
    {
        return false;
    }

    if (!SharedRT)
    {
        SharedRT = NewObject<UTextureRenderTarget2D>(this, TEXT("TavernMirrorSharedRT"), RF_Transient);
        SharedRT->RenderTargetFormat = RTF_RGBA16f;
        SharedRT->ClearColor = FLinearColor(0.04f, 0.04f, 0.045f, 1.0f);
        SharedRT->bAutoGenerateMips = false;
        SharedRT->AddressX = TA_Clamp;
        SharedRT->AddressY = TA_Clamp;
        SharedRT->InitAutoFormat(MirrorRTWidth, MirrorRTHeight);
        SharedRT->UpdateResourceImmediate(true);
    }

    if (!IsValid(CaptureComp))
    {
        CaptureComp = NewObject<USceneCaptureComponent2D>(Owner, TEXT("TavernLiveMirrorCapture"), RF_Transient);
        Owner->AddInstanceComponent(CaptureComp);
        CaptureComp->SetupAttachment(Owner->GetRootComponent());
        CaptureComp->SetMobility(EComponentMobility::Movable);
        CaptureComp->TextureTarget = SharedRT;
        CaptureComp->CaptureSource = ESceneCaptureSource::SCS_SceneColorHDR;
        CaptureComp->bCaptureEveryFrame = false;
        CaptureComp->bCaptureOnMovement = false;
        CaptureComp->bAlwaysPersistRenderingState = false;
        CaptureComp->MaxViewDistanceOverride = 950.0f;
        CaptureComp->FOVAngle = 54.0f;
        // Trim expensive secondary passes (Lumen GI/Reflections, DF-AO, HairStrands, Landscape/Foliage) inside
        // the small antique wall mirror capture so near-mirror GPU cost stays minimal.
        CaptureComp->ShowFlags.SetLumenGlobalIllumination(false);
        CaptureComp->ShowFlags.SetLumenReflections(false);
        CaptureComp->ShowFlags.SetDistanceFieldAO(false);
        CaptureComp->ShowFlags.SetScreenSpaceReflections(false);
        CaptureComp->ShowFlags.SetContactShadows(false);
        CaptureComp->ShowFlags.SetAtmosphere(false);
        CaptureComp->ShowFlags.SetFog(false);
        CaptureComp->ShowFlags.SetVolumetricFog(false);
        CaptureComp->ShowFlags.SetCloud(false);
        CaptureComp->ShowFlags.SetMotionBlur(false);
        CaptureComp->ShowFlags.SetBloom(false);
        CaptureComp->ShowFlags.SetAntiAliasing(false);
        CaptureComp->ShowFlags.SetTemporalAA(false);
        CaptureComp->ShowFlags.SetEyeAdaptation(false);
        CaptureComp->ShowFlags.SetLensFlares(false);
        CaptureComp->ShowFlags.SetAmbientOcclusion(false);
        CaptureComp->ShowFlags.SetDynamicShadows(false);
        CaptureComp->ShowFlags.SetDecals(false);
        CaptureComp->ShowFlags.SetParticles(false);
        // Keep HairStrands enabled ONLY on this tiny proximity-gated 224x320@12Hz mirror so the player's
        // 3P reflection shows full hair instead of a bald head!
        CaptureComp->ShowFlags.SetHair(true);
        CaptureComp->ShowFlags.SetLandscape(false);
        CaptureComp->ShowFlags.SetInstancedFoliage(false);
        CaptureComp->ShowFlags.SetInstancedGrass(false);
        CaptureComp->ShowFlags.SetLocalExposure(false);
        CaptureComp->ShowFlags.SetVolumetricLightmap(false);
        CaptureComp->PostProcessSettings.bOverride_DynamicGlobalIlluminationMethod = true;
        CaptureComp->PostProcessSettings.DynamicGlobalIlluminationMethod = EDynamicGlobalIlluminationMethod::None;
        CaptureComp->PostProcessSettings.bOverride_ReflectionMethod = true;
        CaptureComp->PostProcessSettings.ReflectionMethod = EReflectionMethod::None;
        CaptureComp->RegisterComponent();
    }

    for (FMirrorSlot& Slot : Mirrors)
    {
        if (Slot.MID && SharedRT)
        {
            Slot.MID->SetTextureParameterValue(TEXT("MirrorRT"), SharedRT);
        }
    }
    return true;
}

void UTavernMirrorReflectionComponent::SetActiveMirrorBody(UFPSPlayerBodyComponent* Body)
{
    UFPSPlayerBodyComponent* Prev = ActiveMirrorBody.Get();
    if (Prev == Body)
    {
        return;
    }
    if (IsValid(Prev))
    {
        Prev->SetMirrorReflectionActive(false);
    }
    ActiveMirrorBody = Body;
    if (IsValid(Body))
    {
        Body->SetMirrorReflectionActive(true);
        WarmupCapturesRemaining = FMath::Max(WarmupCapturesRemaining, 2);
    }
}

void UTavernMirrorReflectionComponent::CollectHiddenFirstPersonPrimitives(UWorld* World, APawn* LocalPawn, UStaticMeshComponent* ActiveMesh, const FVector& MirrorCenter)
{
    if (!IsValid(CaptureComp))
    {
        return;
    }
    CaptureComp->HiddenComponents.Reset();
    if (IsValid(ActiveMesh))
    {
        CaptureComp->HiddenComponents.Add(ActiveMesh);
    }
    if (!World)
    {
        return;
    }

    auto IsAttachedToCamera = [](const USceneComponent* Comp) -> bool
    {
        const USceneComponent* Parent = Comp ? Comp->GetAttachParent() : nullptr;
        while (Parent)
        {
            if (Parent->IsA<UCameraComponent>())
            {
                return true;
            }
            Parent = Parent->GetAttachParent();
        }
        return false;
    };

    // Hide ALL first-person-only primitives across player pawns ONLY (O(Players) instead of scanning every
    // monster, wildlife animal, horse and NPC in the world at 12 Hz!).
    TArray<APawn*, TInlineAllocator<8>> CandidatePawns;
    if (IsValid(LocalPawn))
    {
        CandidatePawns.Add(LocalPawn);
    }
    const double RemoteCullSq = FMath::Square(MirrorRemotePawnCullDistCm);
    for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
    {
        const APlayerController* Player = It->Get();
        APawn* Pawn = IsValid(Player) ? Player->GetPawn() : nullptr;
        if (!IsValid(Pawn) || Pawn == LocalPawn || CandidatePawns.Contains(Pawn))
        {
            continue;
        }
        if (FVector::DistSquared(Pawn->GetActorLocation(), MirrorCenter) <= RemoteCullSq)
        {
            CandidatePawns.Add(Pawn);
        }
    }

    TArray<UPrimitiveComponent*> TacticalFirstPersonPrims;
    for (APawn* Pawn : CandidatePawns)
    {
        const UFPSPlayerBodyComponent* BodyComp = Pawn->FindComponentByClass<UFPSPlayerBodyComponent>();
        const bool bPawnInThirdPerson = BodyComp && BodyComp->IsThirdPersonViewEnabled();

        TInlineComponentArray<UPrimitiveComponent*> Prims(Pawn);
        for (UPrimitiveComponent* Prim : Prims)
        {
            if (!IsValid(Prim))
            {
                continue;
            }
            const bool bIsFirstPerson =
                Prim->bOnlyOwnerSee
                || Prim->bHiddenInSceneCapture
                || Prim->FirstPersonPrimitiveType == EFirstPersonPrimitiveType::FirstPerson
                || Prim->ComponentHasTag(TEXT("FirstPersonLowerBody"))
                || Prim->ComponentHasTag(TEXT("SharedOwnerBody"))
                || IsAttachedToCamera(Prim);
            if (bIsFirstPerson)
            {
                CaptureComp->HiddenComponents.Add(Prim);
            }
        }

        // In 1P view, the local pawn's tactical laser Beam/Dot are unattached world primitives originating
        // from the 1P viewmodel barrel; hide them in the mirror so no floating 1P laser overlaps the 3P chest!
        if (!bPawnInThirdPerson)
        {
            TInlineComponentArray<UTacticalDeviceComponent*> Devices(Pawn);
            TacticalFirstPersonPrims.Reset();
            for (const UTacticalDeviceComponent* Device : Devices)
            {
                if (IsValid(Device))
                {
                    Device->CollectFirstPersonEffectPrimitives(TacticalFirstPersonPrims);
                }
            }
            for (UPrimitiveComponent* LaserPrim : TacticalFirstPersonPrims)
            {
                if (IsValid(LaserPrim))
                {
                    CaptureComp->HiddenComponents.Add(LaserPrim);
                }
            }
        }

        // Ensure local 3P cloth-draped robes (e.g. Blue Mage Robe whose tick is suspended while hidden in 1P)
        // evaluate CopyPoseFromMesh immediately before this capture so they never reflect in frozen A-pose!
        if (Pawn == LocalPawn && !bPawnInThirdPerson)
        {
            TInlineComponentArray<USkeletalMeshComponent*> Skels(Pawn);
            for (USkeletalMeshComponent* Skel : Skels)
            {
                if (IsValid(Skel) && Skel->ComponentHasTag(TEXT("OutfitRobeDrape")) && !Skel->bOnlyOwnerSee && Skel->IsVisible() && !Skel->bHiddenInGame)
                {
                    Skel->TickAnimation(0.0f, false);
                    Skel->RefreshBoneTransforms();
                }
            }
        }
    }
}

void UTavernMirrorReflectionComponent::DeactivateAll()
{
    SetActiveMirrorBody(nullptr);
    for (FMirrorSlot& Slot : Mirrors)
    {
        if (Slot.MID && Slot.CurrentAlpha > 0.0f)
        {
            Slot.CurrentAlpha = 0.0f;
            Slot.MID->SetScalarParameterValue(TEXT("LiveAlpha"), 0.0f);
        }
    }
    ActiveIndex = INDEX_NONE;
}

void UTavernMirrorReflectionComponent::ReleaseCaptureResources()
{
    DeactivateAll();
    for (FMirrorSlot& Slot : Mirrors)
    {
        if (Slot.MID)
        {
            Slot.MID->SetTextureParameterValue(TEXT("MirrorRT"), nullptr);
        }
    }
    if (IsValid(CaptureComp))
    {
        CaptureComp->TextureTarget = nullptr;
        CaptureComp->DestroyComponent();
        CaptureComp = nullptr;
    }
    SharedRT = nullptr;
}

void UTavernMirrorReflectionComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
    Super::TickComponent(DeltaTime, TickType, ThisTickFunction);

    if (!bRepaired || GTavernLiveMirrors == 0 || Mirrors.IsEmpty() || GetNetMode() == NM_DedicatedServer)
    {
        if (ActiveIndex != INDEX_NONE)
        {
            DeactivateAll();
        }
        return;
    }

    UWorld* World = GetWorld();
    APlayerController* PC = nullptr;
    if (World)
    {
        for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
        {
            APlayerController* Cand = It->Get();
            if (IsValid(Cand) && Cand->IsLocalController())
            {
                PC = Cand;
                break;
            }
        }
    }
    if (!PC)
    {
        return;
    }

    FVector EyeLoc = FVector::ZeroVector;
    FRotator EyeRot = FRotator::ZeroRotator;
    PC->GetPlayerViewPoint(EyeLoc, EyeRot);
    const double Now = World->GetTimeSeconds();

    // Fast tavern-distance reject: skip scanning mirrors and drop tick to ~1.5 Hz when >24 m away,
    // and release the transient RenderTarget + SceneCapture2D after leaving the tavern (>45 m for 25 s).
    if (const AActor* Owner = GetOwner())
    {
        const double OwnerDistSq = FVector::DistSquared(EyeLoc, Owner->GetActorLocation());
        if (OwnerDistSq > FMath::Square(MirrorFarRejectDistCm))
        {
            if (ActiveIndex != INDEX_NONE)
            {
                DeactivateAll();
            }
            if ((SharedRT || IsValid(CaptureComp))
                && OwnerDistSq > FMath::Square(MirrorReleaseDistCm)
                && (Now - LastActiveTimeSec) >= MirrorReleaseDelaySec)
            {
                ReleaseCaptureResources();
            }
            if (!FMath::IsNearlyEqual(PrimaryComponentTick.TickInterval, MirrorFarIdleTickIntervalSec))
            {
                SetComponentTickInterval(MirrorFarIdleTickIntervalSec);
            }
            return;
        }
    }

    const FVector CamFwd = EyeRot.Vector();

    int32 BestIdx = INDEX_NONE;
    float BestDistSq = TNumericLimits<float>::Max();
    FVector BestCenter = FVector::ZeroVector;
    FVector BestNormal = FVector::ForwardVector;

    for (int32 I = 0; I < Mirrors.Num(); ++I)
    {
        UStaticMeshComponent* SMC = Mirrors[I].Mesh.Get();
        if (!IsValid(SMC) || !SMC->IsVisible() || !Mirrors[I].MID)
        {
            continue;
        }
        // Never capture mirrors that are occluded behind walls/closed doors or outside the camera frustum.
        if (!SMC->WasRecentlyRendered(0.25f))
        {
            continue;
        }
        const FTransform& T = SMC->GetComponentTransform();
        const FVector Center = T.TransformPosition(Mirrors[I].LocalCenter);
        const FVector Normal = T.TransformVectorNoScale(Mirrors[I].LocalNormal).GetSafeNormal();
        const FVector ToEye = EyeLoc - Center;
        const float DistSq = ToEye.SizeSquared();
        const float MaxDist = (I == ActiveIndex) ? MirrorMaxDeactivateDistCm : MirrorMaxActivateDistCm;
        if (DistSq > MaxDist * MaxDist || DistSq < 100.0f)
        {
            continue;
        }
        // Must be on the reflective front side of the mirror glass AND within the same floor band
        const float FrontDist = FVector::DotProduct(ToEye, Normal);
        if (FrontDist < 10.0f || FMath::Abs(ToEye.Z) > 160.0f)
        {
            continue;
        }
        // Must be clearly facing toward the mirror
        const FVector ToMirrorDir = (-ToEye).GetSafeNormal();
        if (FVector::DotProduct(CamFwd, ToMirrorDir) < 0.35f)
        {
            continue;
        }
        if (DistSq < BestDistSq)
        {
            BestDistSq = DistSq;
            BestIdx = I;
            BestCenter = Center;
            BestNormal = Normal;
        }
    }

    // Single lightweight wall/door occlusion verify so adjacent-room mirrors never capture through masonry.
    if (BestIdx != INDEX_NONE && World)
    {
        FCollisionQueryParams Query(SCENE_QUERY_STAT(TavernMirrorLOS), false);
        if (const APawn* ViewerPawn = PC->GetPawn())
        {
            Query.AddIgnoredActor(ViewerPawn);
        }
        FHitResult Hit;
        const FVector MirrorProbe = BestCenter + BestNormal * 3.0f;
        if (World->LineTraceSingleByChannel(Hit, EyeLoc, MirrorProbe, ECC_Visibility, Query))
        {
            if (Hit.GetComponent() != Mirrors[BestIdx].Mesh.Get())
            {
                BestIdx = INDEX_NONE;
            }
        }
    }

    if (BestIdx == INDEX_NONE)
    {
        if (ActiveIndex != INDEX_NONE)
        {
            DeactivateAll();
        }
        if (!FMath::IsNearlyEqual(PrimaryComponentTick.TickInterval, MirrorIdleTickIntervalSec))
        {
            SetComponentTickInterval(MirrorIdleTickIntervalSec);
        }
        return;
    }

    if (!FMath::IsNearlyEqual(PrimaryComponentTick.TickInterval, MirrorActiveTickIntervalSec))
    {
        SetComponentTickInterval(MirrorActiveTickIntervalSec);
    }

    const bool bResourcesCreated = EnsureCaptureResources();
    if (!IsValid(CaptureComp) || !SharedRT)
    {
        return;
    }
    LastActiveTimeSec = Now;

    // Turn off any previously active mirror before redirecting the single shared RT
    const bool bMirrorSwitched = (ActiveIndex != BestIdx);
    if (bMirrorSwitched)
    {
        for (int32 I = 0; I < Mirrors.Num(); ++I)
        {
            if (I != BestIdx && Mirrors[I].MID && Mirrors[I].CurrentAlpha > 0.0f)
            {
                Mirrors[I].CurrentAlpha = 0.0f;
                Mirrors[I].MID->SetScalarParameterValue(TEXT("LiveAlpha"), 0.0f);
            }
        }
        ActiveIndex = BestIdx;
        WarmupCapturesRemaining = 2;
        LastCaptureTimeSec = -10.0;
    }

    FMirrorSlot& Active = Mirrors[BestIdx];
    UStaticMeshComponent* ActiveMesh = Active.Mesh.Get();
    APawn* LocalPawn = PC->GetPawn();
    SetActiveMirrorBody(IsValid(LocalPawn) ? LocalPawn->FindComponentByClass<UFPSPlayerBodyComponent>() : nullptr);

    if (Active.MID)
    {
        if (bMirrorSwitched || bResourcesCreated)
        {
            const FVector Scale = IsValid(ActiveMesh) ? ActiveMesh->GetComponentScale().GetAbs() : FVector::OneVector;
            // Viewer right vector when facing -BestNormal (UE left-handed: Cross(Up, Forward) = Right)
            const FVector ViewerRight = FVector::CrossProduct(FVector::UpVector, -BestNormal).GetSafeNormal();
            Active.MID->SetTextureParameterValue(TEXT("MirrorRT"), SharedRT);
            Active.MID->SetVectorParameterValue(TEXT("MirrorCenter"), FLinearColor(BestCenter.X, BestCenter.Y, BestCenter.Z, 1.0f));
            Active.MID->SetVectorParameterValue(TEXT("MirrorRight"), FLinearColor(ViewerRight.X, ViewerRight.Y, ViewerRight.Z, 0.0f));
            Active.MID->SetVectorParameterValue(TEXT("MirrorSize"), FLinearColor(Active.WidthCm * Scale.X, Active.HeightCm * Scale.Z, 0.0f, 1.0f));
        }
        if (Active.CurrentAlpha < 1.0f)
        {
            Active.CurrentAlpha = 1.0f;
            Active.MID->SetScalarParameterValue(TEXT("LiveAlpha"), 1.0f);
        }
    }

    // Adaptive capture cadence: ~12 Hz while viewer moves/turns (or warming up freshly unhidden 3P hair/LOD0), ~1.5 Hz when standing still.
    const bool bWarmup = WarmupCapturesRemaining > 0;
    const bool bCameraMoved = bMirrorSwitched || bWarmup
        || FVector::DistSquared(EyeLoc, LastCaptureEyeLoc) >= 1.0 // >= 1.0 cm
        || !EyeRot.Equals(LastCaptureEyeRot, 0.6f);
    if (!bCameraMoved && (Now - LastCaptureTimeSec) < 0.65)
    {
        return;
    }
    if (WarmupCapturesRemaining > 0)
    {
        --WarmupCapturesRemaining;
    }
    LastCaptureEyeLoc = EyeLoc;
    LastCaptureEyeRot = EyeRot;
    LastCaptureTimeSec = Now;

    // Specular reflection ray from mirror center back into the room (clamped so it never grazes into the wall!)
    const FVector Incoming = (BestCenter - EyeLoc).GetSafeNormal();
    FVector ReflDir = (Incoming - 2.0f * FVector::DotProduct(Incoming, BestNormal) * BestNormal).GetSafeNormal();
    // Blend slightly toward outward normal if viewing at extreme grazing angle to prevent stone-wall edge clipping
    const float OutDot = FVector::DotProduct(ReflDir, BestNormal);
    if (OutDot < 0.45f)
    {
        ReflDir = FMath::Lerp(BestNormal, ReflDir, 0.55f).GetSafeNormal();
    }

    const float Dist = FMath::Sqrt(BestDistSq);
    const float DynamicFov = FMath::Clamp(FMath::RadiansToDegrees(2.0f * FMath::Atan(72.0f / FMath::Max(Dist, 45.0f))), 36.0f, 66.0f);
    CaptureComp->FOVAngle = DynamicFov;
    CaptureComp->SetWorldLocationAndRotation(BestCenter + BestNormal * 4.0f, ReflDir.Rotation());
    CollectHiddenFirstPersonPrimitives(World, LocalPawn, ActiveMesh, BestCenter);
    CaptureComp->CaptureScene();
}

void UTavernMirrorReflectionComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    ReleaseCaptureResources();
    Super::EndPlay(EndPlayReason);
}
