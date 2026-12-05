#include "TavernMirrorReflection.h"

#include "../Characters/FPSPlayerBodyComponent.h"
#include "../Characters/FPSModularOutfitComponent.h"
#include "../Weapons/TacticalDeviceComponent.h"
#include "Camera/CameraComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PrimitiveComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerState.h"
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
constexpr int32 FacilityMirrorRTWidth = 296;
constexpr int32 MirrorRTHeight = 320;
constexpr int32 TailorMirrorRTHeight = 448;
constexpr float MirrorMaxActivateDistCm = 300.0f;
constexpr float MirrorMaxDeactivateDistCm = 350.0f;
constexpr float MirrorActiveTickIntervalSec = 0.083f; // ~12 Hz while actively viewing a mirror
constexpr float MirrorIdleTickIntervalSec = 0.35f;    // ~2.8 Hz when inside tavern or facing away
constexpr float MirrorFarIdleTickIntervalSec = 0.65f; // ~1.5 Hz when >24 m away from tavern
constexpr double MirrorFarRejectDistCm = 2400.0;
constexpr double MirrorReleaseDelaySec = 25.0;
constexpr double MirrorRemotePawnCullDistCm = 1200.0;

AActor* FacilityMirrorOwner(const UStaticMeshComponent* Glass)
{
    AActor* Surface = Glass ? Glass->GetOwner() : nullptr;
    return Surface && Surface->GetOwner() ? Surface->GetOwner() : Surface;
}
}

UTavernMirrorReflectionComponent::UTavernMirrorReflectionComponent()
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.TickGroup = TG_PostUpdateWork;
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
        const bool bIsTavernMirror = SMC->ComponentHasTag(TEXT("VillageTavern.LiveMirror"));
        const bool bIsTailorMirror = !bIsTavernMirror && SMC->ComponentHasTag(TEXT("VillageTailorShop.LiveMirror"));
        if (!bIsTavernMirror && !bIsTailorMirror)
        {
            continue;
        }

        if (bIsTailorMirror)
        {
            int32 LiveSlotIdx = SMC->GetMaterialIndex(TEXT("TailorLiveMirror"));
            if (LiveSlotIdx == INDEX_NONE)
            {
                for (int32 MIdx = 0; MIdx < SMC->GetNumMaterials(); ++MIdx)
                {
                    if (const UMaterialInterface* Mat = SMC->GetMaterial(MIdx))
                    {
                        if (Mat->GetName().Contains(TEXT("LiveMirror")))
                        {
                            LiveSlotIdx = MIdx;
                            break;
                        }
                    }
                }
            }
            if (LiveSlotIdx == INDEX_NONE || !SMC->GetMaterial(LiveSlotIdx))
            {
                continue;
            }
            FRoomMirrorSlot Slot;
            Slot.Mesh = SMC;
            Slot.GlassIndex = LiveSlotIdx;
            // SM_TailorShop_FittingMirror center full-length glass: X=[-32..+32], Z=[23..203], front plane Y=16.5 facing -Y!
            Slot.LocalCenter = FVector(0.0, 16.5, 113.0);
            Slot.LocalNormal = FVector(0.0, -1.0, 0.0);
            Slot.WidthCm = 64.0f;
            Slot.HeightCm = 180.0f;
            Slot.RestingGlass = SMC->GetMaterial(LiveSlotIdx);
            Mirrors.Add(MoveTemp(Slot));
            continue;
        }

        if (SMC->GetNumMaterials() < 3)
        {
            continue;
        }

        FRoomMirrorSlot Slot;
        Slot.Mesh = SMC;
        // SM_InnMirror_JoineryR4 glass spans X=[-19.9..+19.9], Z=[4.3..62.9], front face at Y=-1.36 facing -Y!
        Slot.LocalCenter = FVector(0.0, -1.36, 33.6);
        Slot.LocalNormal = FVector(0.0, -1.0, 0.0);
        Slot.WidthCm = 39.8f;
        Slot.HeightCm = 58.6f;
        Slot.RestingGlass = SMC->GetMaterial(Slot.GlassIndex);
        Mirrors.Add(MoveTemp(Slot));
    }
}

void UTavernMirrorReflectionComponent::RegisterFacilityMirror(UStaticMeshComponent* Glass)
{
    if (!IsValid(Glass) || !Glass->GetMaterial(1)) return;
    AActor* Owner = FacilityMirrorOwner(Glass);
    if (!IsValid(Owner) || Owner->GetNetMode() == NM_DedicatedServer) return;
    auto* Driver = Owner->FindComponentByClass<UTavernMirrorReflectionComponent>();
    if (!Driver)
    {
        Driver = NewObject<UTavernMirrorReflectionComponent>(Owner, NAME_None, RF_Transient);
        Driver->bFacility = true;
        Driver->bRepaired = true;
        Owner->AddInstanceComponent(Driver);
        Driver->RegisterComponent();
    }
    if (!Driver->bFacility || Driver->Mirrors.ContainsByPredicate([Glass](const auto& Slot){ return Slot.Mesh.Get() == Glass; })) return;
    FRoomMirrorSlot& Slot = Driver->Mirrors.AddDefaulted_GetRef();
    Slot.Mesh = Glass;
    Slot.GlassIndex = 1;
    Slot.RestingGlass = Glass->GetMaterial(1);
    // SM_Staff_Mirror_V4 uses a +Y silver face. Module rotation is applied by the mesh.
    Slot.LocalCenter = FVector(0.0, 4.7, 42.0);
    Slot.LocalNormal = FVector::RightVector;
    Slot.WidthCm = 71.8f;
    Slot.HeightCm = 77.5f;
    Driver->RequestFacilitySurface();
}

void UTavernMirrorReflectionComponent::RequestFacilitySurface()
{
    if (FacilityLiveSurface)
    {
        SetComponentTickEnabled(true);
        return;
    }
    static const FSoftObjectPath SurfacePath(TEXT("/Game/Dungeons/FacilityStaffLivingToneR6/Materials/M_StaffLiving_LiveMirror.M_StaffLiving_LiveMirror"));
    if (FacilitySurfaceLoad) return;
    FacilitySurfaceLoad = UAssetManager::GetStreamableManager().RequestAsyncLoad(SurfacePath,
        FStreamableDelegate::CreateWeakLambda(this, [this]()
        {
            FacilityLiveSurface = Cast<UMaterialInterface>(SurfacePath.ResolveObject());
            FacilitySurfaceLoad.Reset();
            SetComponentTickEnabled(FacilityLiveSurface && !Mirrors.IsEmpty());
            if (!FacilityLiveSurface) UE_LOG(LogTemp, Warning, TEXT("Missing facility mirror surface %s"), *SurfacePath.ToString());
        }));
}

void UTavernMirrorReflectionComponent::UnregisterFacilityMirror(UStaticMeshComponent* Glass)
{
    AActor* Owner = FacilityMirrorOwner(Glass);
    auto* Driver = Owner ? Owner->FindComponentByClass<UTavernMirrorReflectionComponent>() : nullptr;
    if (!Driver || !Driver->bFacility) return;
    const int32 Index = Driver->Mirrors.IndexOfByPredicate([Glass](const auto& Slot){ return Slot.Mesh.Get() == Glass; });
    if (Index != INDEX_NONE) Driver->RemoveMirrorAt(Index);
}

void UTavernMirrorReflectionComponent::RemoveMirrorAt(int32 Index)
{
    if (ActiveIndex == Index) DeactivateAll();
    else if (ActiveIndex > Index) --ActiveIndex;
    Mirrors.RemoveAt(Index);
    if (Mirrors.IsEmpty())
    {
        ReleaseCaptureResources();
        SetComponentTickEnabled(false);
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
        const bool bHasFullLengthMirror = Mirrors.ContainsByPredicate([](const FRoomMirrorSlot& S) { return S.HeightCm > 120.0f; });
        const int32 RTW = bFacility ? FacilityMirrorRTWidth : MirrorRTWidth;
        const int32 RTH = bHasFullLengthMirror ? TailorMirrorRTHeight : MirrorRTHeight;
        SharedRT->InitAutoFormat(RTW, RTH);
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
        // Keep dynamic shadows enabled on this single proximity-gated (<=3m, 12Hz) tiny mirror capture so
        // bright outdoor directional sunlight never leaks through solid indoor roofs/walls into the reflection!
        CaptureComp->ShowFlags.SetDynamicShadows(true);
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
        if (auto* Outfit = Prev->GetOwner()->FindComponentByClass<UFPSModularOutfitComponent>()) RemoveTickPrerequisiteComponent(Outfit);
        Prev->SetRoomMirrorSource(this, false);
    }
    ActiveMirrorBody = Body;
    if (IsValid(Body))
    {
        if (auto* Outfit = Body->GetOwner()->FindComponentByClass<UFPSModularOutfitComponent>()) AddTickPrerequisiteComponent(Outfit);
        Body->SetRoomMirrorSource(this, true);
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

    TArray<UPrimitiveComponent*> TacticalFirstPersonPrims;
    const auto HideViewmodels = [&](APawn* Pawn)
    {
        const UFPSPlayerBodyComponent* BodyComp = Pawn->FindComponentByClass<UFPSPlayerBodyComponent>();
        const bool bPawnInThirdPerson = BodyComp && BodyComp->IsThirdPersonViewEnabled();

        Pawn->ForEachComponent<UPrimitiveComponent>(false, [&](UPrimitiveComponent* Prim)
        {
            if (!IsValid(Prim))
            {
                return;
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
        });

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

    };
    if (IsValid(LocalPawn)) HideViewmodels(LocalPawn);
    // A network client only owns its own controller. PlayerState supplies the
    // other players' relevant pawns on clients as well as on the listen server.
    if (const auto* GameState = World->GetGameState())
    {
        for (const APlayerState* State : GameState->PlayerArray)
        {
            APawn* Pawn = IsValid(State) ? State->GetPawn() : nullptr;
            if (IsValid(Pawn) && Pawn != LocalPawn &&
                FVector::DistSquared(Pawn->GetActorLocation(), MirrorCenter) <= FMath::Square(MirrorRemotePawnCullDistCm))
                HideViewmodels(Pawn);
        }
    }
}

void UTavernMirrorReflectionComponent::RestoreActiveGlass()
{
    if (Mirrors.IsValidIndex(ActiveIndex))
    {
        auto& Slot = Mirrors[ActiveIndex];
        if (auto* Mesh = Slot.Mesh.Get(); Mesh && Slot.MID && Mesh->GetMaterial(Slot.GlassIndex) == Slot.MID)
            Mesh->SetMaterial(Slot.GlassIndex, Slot.RestingGlass);
    }
    ActiveIndex = INDEX_NONE;
}

void UTavernMirrorReflectionComponent::DeactivateAll()
{
    RestoreActiveGlass();
    SetActiveMirrorBody(nullptr);
}

void UTavernMirrorReflectionComponent::ReleaseCaptureResources()
{
    DeactivateAll();
    for (FRoomMirrorSlot& Slot : Mirrors)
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
    // All material and capture references have been detached. Return the GPU
    // allocation at the idle/teardown boundary instead of waiting for UObject GC.
    if (SharedRT) SharedRT->ReleaseResource();
    SharedRT = nullptr;
}

void UTavernMirrorReflectionComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
    Super::TickComponent(DeltaTime, TickType, ThisTickFunction);

    if (!bRepaired || (!bFacility && GTavernLiveMirrors == 0) || Mirrors.IsEmpty() || GetNetMode() == NM_DedicatedServer)
    {
        if (SharedRT || ActiveMirrorBody.IsValid())
        {
            ReleaseCaptureResources();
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
        if (SharedRT || ActiveMirrorBody.IsValid()) ReleaseCaptureResources();
        return;
    }

    FVector EyeLoc = FVector::ZeroVector;
    FRotator EyeRot = FRotator::ZeroRotator;
    PC->GetPlayerViewPoint(EyeLoc, EyeRot);
    const double Now = World->GetTimeSeconds();

    // A generated room may be hundreds of metres from its generator's origin.
    // Measure from the actual, streamed glass and prefer the mirror being looked at.
    for (int32 I = Mirrors.Num()-1; I >= 0; --I)
    {
        if (!Mirrors[I].Mesh.IsValid()) RemoveMirrorAt(I);
    }
    if (Mirrors.IsEmpty()) return;
    const FVector CamFwd = EyeRot.Vector();
    struct FCandidate { int32 Index; double Facing; double DistSq; FVector Center; FVector Normal; };
    TArray<FCandidate, TInlineAllocator<8>> Candidates;
    int32 BestIdx = INDEX_NONE;
    double NearestDistSq = TNumericLimits<double>::Max();
    FVector BestCenter = FVector::ZeroVector;
    FVector BestNormal = FVector::ForwardVector;

    for (int32 I = 0; I < Mirrors.Num(); ++I)
    {
        UStaticMeshComponent* SMC = Mirrors[I].Mesh.Get();
        if (!SMC->IsVisible() || SMC->bHiddenInGame || SMC->GetOwner()->IsHidden())
        {
            continue;
        }
        const FTransform& T = SMC->GetComponentTransform();
        const FVector Center = T.TransformPosition(Mirrors[I].LocalCenter);
        const FVector Normal = T.TransformVectorNoScale(Mirrors[I].LocalNormal).GetSafeNormal();
        const FVector ToEye = EyeLoc - Center;
        const double DistSq = ToEye.SizeSquared();
        NearestDistSq = FMath::Min(NearestDistSq, DistSq);
        const float MaxDist = (I == ActiveIndex) ? MirrorMaxDeactivateDistCm : MirrorMaxActivateDistCm;
        if (DistSq > MaxDist * MaxDist || DistSq < 100.0f || !SMC->WasRecentlyRendered(0.25f))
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
        const double Facing = FVector::DotProduct(CamFwd, ToMirrorDir);
        if (Facing >= 0.35) Candidates.Add({I, Facing, DistSq, Center, Normal});
    }

    Candidates.Sort([](const FCandidate& A, const FCandidate& B)
    {
        return A.Facing == B.Facing ? A.DistSq < B.DistSq : A.Facing > B.Facing;
    });
    if (!Candidates.IsEmpty())
    {
        FCollisionQueryParams Query(SCENE_QUERY_STAT(TavernMirrorLOS), false);
        if (const APawn* ViewerPawn = PC->GetPawn())
        {
            Query.AddIgnoredActor(ViewerPawn);
        }
        for (const FCandidate& Candidate : Candidates)
        {
            FHitResult Hit;
            const FVector Probe = Candidate.Center + Candidate.Normal * 3.0;
            if (World->LineTraceSingleByChannel(Hit, EyeLoc, Probe, ECC_Visibility, Query)
                && Hit.GetComponent() != Mirrors[Candidate.Index].Mesh.Get()) continue;
            BestIdx = Candidate.Index;
            BestCenter = Candidate.Center;
            BestNormal = Candidate.Normal;
            break;
        }
    }

    if (BestIdx == INDEX_NONE)
    {
        if (ActiveIndex != INDEX_NONE || ActiveMirrorBody.IsValid())
        {
            DeactivateAll();
        }
        if (SharedRT && Now-LastActiveTimeSec >= MirrorReleaseDelaySec)
            ReleaseCaptureResources();
        const float IdleInterval = NearestDistSq > FMath::Square(MirrorFarRejectDistCm) ? MirrorFarIdleTickIntervalSec : MirrorIdleTickIntervalSec;
        if (!FMath::IsNearlyEqual(PrimaryComponentTick.TickInterval, IdleInterval))
        {
            SetComponentTickInterval(IdleInterval);
        }
        return;
    }

    if (!FMath::IsNearlyEqual(PrimaryComponentTick.TickInterval, MirrorActiveTickIntervalSec))
    {
        SetComponentTickInterval(MirrorActiveTickIntervalSec);
    }

    APawn* LocalPawn = PC->GetPawn();
    auto* LocalBody = IsValid(LocalPawn) ? LocalPawn->FindComponentByClass<UFPSPlayerBodyComponent>() : nullptr;
    if (LocalBody != ActiveMirrorBody.Get())
    {
        RestoreActiveGlass();
        SetActiveMirrorBody(LocalBody);
        // Let a previously suspended CopyPose/cloth follower consume the body pose before exposing it.
        if (LocalBody) return;
    }
    const bool bResourcesCreated = EnsureCaptureResources();
    if (!IsValid(CaptureComp) || !SharedRT)
    {
        return;
    }
    LastActiveTimeSec = Now;

    // Turn off any previously active mirror before redirecting the single shared RT
    const bool bMirrorSwitched = (ActiveIndex != BestIdx);
    FRoomMirrorSlot& Active = Mirrors[BestIdx];
    UStaticMeshComponent* ActiveMesh = Active.Mesh.Get();
    if (bMirrorSwitched)
    {
        RestoreActiveGlass();
        if (!Active.MID)
        {
            auto* Parent = bFacility ? FacilityLiveSurface.Get() : Active.RestingGlass.Get();
            if (!Parent) return;
            Active.MID = UMaterialInstanceDynamic::Create(Parent, this);
        }
        if (!Active.MID) return;
        ActiveMesh->SetMaterial(Active.GlassIndex, Active.MID);
        Active.MID->SetScalarParameterValue(TEXT("LiveAlpha"), 1.0f);
        ActiveIndex = BestIdx;
    }

    const FVector Scale = ActiveMesh->GetComponentScale().GetAbs();
    const double Width = Active.WidthCm * Scale.X;
    const double Height = Active.HeightCm * Scale.Z;
    if (Width <= UE_SMALL_NUMBER || Height <= UE_SMALL_NUMBER)
    {
        DeactivateAll();
        return;
    }
    // The material flips U. A capture looking along the glass normal therefore
    // uses the opposite horizontal axis to the viewer facing the mirror.
    const FVector CaptureRight = FVector::CrossProduct(FVector::UpVector, BestNormal).GetSafeNormal();
    const FVector CaptureUp = FVector::CrossProduct(BestNormal, CaptureRight);
    // The texture projection on the glass changes with the surface transform.
    // Eye motion only changes the capture camera and its projection matrix.
    const FTransform& GlassTransform = ActiveMesh->GetComponentTransform();
    if (bMirrorSwitched || bResourcesCreated || !GlassTransform.Equals(LastGlassTransform))
    {
        LastGlassTransform = GlassTransform;
        Active.MID->SetTextureParameterValue(TEXT("MirrorRT"), SharedRT);
        Active.MID->SetVectorParameterValue(TEXT("MirrorCenter"), FLinearColor(BestCenter.X, BestCenter.Y, BestCenter.Z, 1.0f));
        Active.MID->SetVectorParameterValue(TEXT("MirrorRight"), FLinearColor(-CaptureRight.X, -CaptureRight.Y, -CaptureRight.Z, 0.0f));
        Active.MID->SetVectorParameterValue(TEXT("MirrorSize"), FLinearColor(Width, Height, 0.0f, 1.0f));
    }

    // The virtual eye sees the room through the four glass edges. In UE's
    // row-vector projection, the third row offsets NDC for an off-axis eye.
    // Reversed infinite Z gives the glass itself a depth of 1, clipping the
    // wall between the virtual eye and the glass without global clip planes.
    const double EyeDistance = FVector::DotProduct(EyeLoc - BestCenter, BestNormal);
    const FVector VirtualEye = EyeLoc - (2.0 * EyeDistance) * BestNormal;
    CaptureComp->MaxViewDistanceOverride = 950.0f + EyeDistance;
    const FVector EyeToCenter = BestCenter - VirtualEye;
    const double CenterX = FVector::DotProduct(EyeToCenter, CaptureRight);
    const double CenterY = FVector::DotProduct(EyeToCenter, CaptureUp);
    CaptureComp->bUseCustomProjectionMatrix = true;
    CaptureComp->CustomProjectionMatrix = FMatrix(
        FPlane(2.0 * EyeDistance / Width, 0.0, 0.0, 0.0),
        FPlane(0.0, 2.0 * EyeDistance / Height, 0.0, 0.0),
        FPlane(-2.0 * CenterX / Width, -2.0 * CenterY / Height, 0.0, 1.0),
        FPlane(0.0, 0.0, EyeDistance, 0.0));
    CaptureComp->bOverride_CustomNearClippingPlane = true;
    CaptureComp->CustomNearClippingPlane = EyeDistance;
    // Some scene-capture culling paths use the conventional symmetric FOV.
    // Enclose even the far edge when the eye is to one side of the glass.
    const double Aspect = double(SharedRT->SizeX) / SharedRT->SizeY;
    const double HalfX = (FMath::Abs(CenterX) + 0.5 * Width) / EyeDistance;
    const double HalfY = (FMath::Abs(CenterY) + 0.5 * Height) / EyeDistance;
    const double HalfTangent = FMath::Max(HalfX / FMath::Min(1.0, Aspect), HalfY * FMath::Max(1.0, Aspect));
    CaptureComp->FOVAngle = FMath::RadiansToDegrees(2.0 * FMath::Atan(HalfTangent));
    CaptureComp->SetWorldLocationAndRotation(VirtualEye, BestNormal.Rotation());
    // The viewer may stand still while armor, cloth or another pawn moves.
    // The active component tick already caps capture frequency at ~12 Hz.
    CollectHiddenFirstPersonPrimitives(World, LocalPawn, ActiveMesh, BestCenter);
    CaptureComp->CaptureScene();
}

void UTavernMirrorReflectionComponent::ClearMirrors()
{
    if (FacilitySurfaceLoad) FacilitySurfaceLoad->CancelHandle();
    FacilitySurfaceLoad.Reset();
    ReleaseCaptureResources();
    Mirrors.Reset();
    FacilityLiveSurface = nullptr;
}

void UTavernMirrorReflectionComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    ClearMirrors();
    Super::EndPlay(EndPlayReason);
}

void UTavernMirrorReflectionComponent::OnComponentDestroyed(bool bDestroyingHierarchy)
{
    // A registered preview or streamed-out driver can be destroyed without BeginPlay.
    // Its capture is owned by the room actor and would otherwise outlive the driver.
    if (!Mirrors.IsEmpty() || CaptureComp || SharedRT || FacilitySurfaceLoad) ClearMirrors();
    Super::OnComponentDestroyed(bDestroyingHierarchy);
}
