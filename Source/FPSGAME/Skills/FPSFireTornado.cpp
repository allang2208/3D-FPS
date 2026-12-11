#include "FPSFireTornado.h"
#include "FireTornadoAssets.h"
#include "FireTornadoDamage.h"
#include "FireTornadoPath.h"
#include "FPSFireballProjectile.h"
#include "FPSIceWall.h"
#include "HolyLightTargets.h"
#include "IceWallLandingCameraShake.h"
#include "MagicOcclusion.h"
#include "NetCastUtils.h"
#include "../Dungeons/WardBreakableGlass.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Monsters/UnknownSpellCombat.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../Weapons/ThermalTargetSubsystem.h"
#include "../WorldGeneration/GrassDeform/GrassDeformSubsystem.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/AudioComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/DecalComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/GameInstance.h"
#include "Engine/OverlapResult.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "NiagaraComponent.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundConcurrency.h"

static_assert(AFPSFireTornado::AssetCount == FireTornadoAssets::AssetCount, "AFPSFireTornado::AssetCount must match FireTornadoAssets::AssetCount");

const TCHAR* const* AFPSFireTornado::AssetPaths() { return FireTornadoAssets::Paths(); }

bool AFPSFireTornado::HasBasicAssets(const TArray<TObjectPtr<UObject>>& Assets)
{
    if (IsRunningDedicatedServer()) return true;
    return Assets.Num() >= 6 && (Cast<UNiagaraSystem>(Assets[1]) != nullptr || Cast<UStaticMesh>(Assets[2]) != nullptr);
}

AFPSFireTornado::AFPSFireTornado()
{
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.TickGroup = TG_PostUpdateWork;
    bReplicates = true;
    SetReplicateMovement(false);
    SetNetUpdateFrequency(20.f);
    SetMinNetUpdateFrequency(10.f);
    SetNetCullDistanceSquared(FMath::Square(15000.f));
    RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

void AFPSFireTornado::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AFPSFireTornado, NetCaster);
    DOREPLIFETIME(AFPSFireTornado, NetCast);
    DOREPLIFETIME(AFPSFireTornado, NetOrigin);
    DOREPLIFETIME(AFPSFireTornado, NetForward);
    DOREPLIFETIME(AFPSFireTornado, NetPosition);
    DOREPLIFETIME(AFPSFireTornado, NetStartedAt);
    DOREPLIFETIME(AFPSFireTornado, bNetActivated);
    DOREPLIFETIME(AFPSFireTornado, bNetBlocked);
    DOREPLIFETIME(AFPSFireTornado, bNetDissipating);
}

bool AFPSFireTornado::IsDedicatedServerHost() const
{
    if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()) return true;
    if (const auto* GI = GetGameInstance(); GI && GI->IsDedicatedServerInstance()) return true;
    return false;
}

bool AFPSFireTornado::InitializeTornado(APawn* Shooter, const FFireTornadoCast& Spell, const FVector& InOrigin,
    const FVector& InForward, const TArray<TObjectPtr<UObject>>& Assets)
{
    if ((HasAuthority() && !Shooter) || (!IsDedicatedServerHost() && !HasBasicAssets(Assets))) return false;
    Caster = Shooter;
    CastSnapshot = Spell;
    Origin = InOrigin;
    Forward = InForward;
    Forward.Z = 0.f;
    if (!Forward.Normalize()) Forward = FVector::ForwardVector;
    CurrentPosition = Origin;
    LastTrailStampPos = Origin;
    bHasLastTrailPos = true;
    ActiveAssets = Assets;
    SetActorLocation(CurrentPosition);

    if (HasAuthority())
    {
        RewardModel = NetCast::AuthorityModel(Shooter, GetGameInstance());
        NetCaster = Shooter;
        NetCast = Spell;
        NetOrigin = Origin;
        NetForward = Forward;
        NetPosition = CurrentPosition;
    }

    if (!IsDedicatedServerHost()) BuildVisualsAndAudio(Assets, 0.f);
    return true;
}

void AFPSFireTornado::BuildVisualsAndAudio(const TArray<TObjectPtr<UObject>>& Assets, float InitialAge)
{
    if (IsDedicatedServerHost() || Assets.Num() < 13) return;

    const float RadiusScale = FMath::Max(0.5f, CastSnapshot.Radius / 160.f);
    const float HeightScale = FMath::Max(0.5f, CastSnapshot.Height / 420.f);

    if (auto* Mesh = Cast<UStaticMesh>(Assets[2]))
    {
        FunnelMesh = NewObject<UStaticMeshComponent>(this, TEXT("FireTornadoFunnel"));
        AddInstanceComponent(FunnelMesh);
        FunnelMesh->SetupAttachment(RootComponent);
        FunnelMesh->SetStaticMesh(Mesh);
        FunnelMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        FunnelMesh->SetGenerateOverlapEvents(false);
        FunnelMesh->SetCastShadow(false);
        FunnelMesh->SetCanEverAffectNavigation(false);
        FunnelMesh->SetReceivesDecals(false);
        FunnelMesh->SetRelativeScale3D(FVector(RadiusScale * 0.35f, RadiusScale * 0.35f, HeightScale * 0.35f));
        if (auto* Mat = Cast<UMaterialInterface>(Assets[3]))
        {
            FunnelMesh->SetMaterial(0, Mat);
            FunnelMID = FunnelMesh->CreateDynamicMaterialInstance(0, Mat);
            if (FunnelMID)
            {
                FunnelMID->SetScalarParameterValue(TEXT("Fade"), 0.f);
                FunnelMID->SetScalarParameterValue(TEXT("SwirlSpeed"), 2.15f);
                FunnelMID->SetScalarParameterValue(TEXT("RiseSpeed"), 1.25f);
                FunnelMID->SetScalarParameterValue(TEXT("Intensity"), 1.15f);
            }
        }
        FunnelMesh->RegisterComponent();
        FunnelMesh->SetVisibility(false);
    }

    if (Assets.IsValidIndex(13) && Assets.IsValidIndex(14))
    {
        if (auto* HazeMeshObj = Cast<UStaticMesh>(Assets[13]))
        {
            HeatHazeMesh = NewObject<UStaticMeshComponent>(this, TEXT("FireTornadoHeatHaze"));
            AddInstanceComponent(HeatHazeMesh);
            HeatHazeMesh->SetupAttachment(RootComponent);
            HeatHazeMesh->SetStaticMesh(HazeMeshObj);
            HeatHazeMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            HeatHazeMesh->SetGenerateOverlapEvents(false);
            HeatHazeMesh->SetCastShadow(false);
            HeatHazeMesh->SetCanEverAffectNavigation(false);
            HeatHazeMesh->SetReceivesDecals(false);
            HeatHazeMesh->SetRelativeScale3D(FVector(RadiusScale * 0.35f, RadiusScale * 0.35f, HeightScale * 0.35f));
            if (auto* HazeMat = Cast<UMaterialInterface>(Assets[14]))
            {
                HeatHazeMesh->SetMaterial(0, HazeMat);
                HeatHazeMID = HeatHazeMesh->CreateDynamicMaterialInstance(0, HazeMat);
                if (HeatHazeMID)
                {
                    HeatHazeMID->SetScalarParameterValue(TEXT("Fade"), 0.f);
                    HeatHazeMID->SetScalarParameterValue(TEXT("HeatStrength"), 0.048f);
                }
            }
            HeatHazeMesh->RegisterComponent();
            HeatHazeMesh->SetVisibility(false);
        }
    }

    if (auto* ColumnSystem = Cast<UNiagaraSystem>(Assets[1]))
    {
        ColumnFX = UNiagaraFunctionLibrary::SpawnSystemAttached(ColumnSystem, RootComponent, NAME_None,
            FVector::ZeroVector, FRotator::ZeroRotator, EAttachLocation::KeepRelativeOffset, false, false);
        if (ColumnFX)
        {
            ColumnFX->SetAbsolute(false, true, true);
            ColumnFX->SetCastShadow(false);
            ColumnFX->AddTickPrerequisiteActor(this);
            ColumnFX->SetTickBehavior(ENiagaraTickBehavior::UsePrereqs);
            const float BoundR = CastSnapshot.Radius * 2.4f + 220.f;
            const float BoundH = CastSnapshot.Height * 1.65f + 220.f;
            ColumnFX->SetSystemFixedBounds(FBox(FVector(-BoundR, -BoundR, -160.f), FVector(BoundR, BoundR, BoundH)));
            ColumnFX->SetVariableFloat(TEXT("User.Radius"), CastSnapshot.Radius);
            ColumnFX->SetVariableFloat(TEXT("User.Height"), CastSnapshot.Height);
            ColumnFX->SetVariableFloat(TEXT("User.Intensity"), 0.f);
            ColumnFX->SetVariableVec3(TEXT("User.ForwardDir"), Forward);
            ColumnFX->SetVariableFloat(TEXT("User.MoveSpeed"), CastSnapshot.MoveSpeed);
            UThermalTargetSubsystem::RegisterFire(ColumnFX,
                FVector(CastSnapshot.Radius, CastSnapshot.Radius, CastSnapshot.Height * 0.55f),
                FVector(0.f, 0.f, CastSnapshot.Height * 0.50f));
        }
    }

    if (auto* ScorchMat = Cast<UMaterialInterface>(Assets[5]))
    {
        ScorchDecal = NewObject<UDecalComponent>(this, TEXT("FireTornadoScorch"));
        AddInstanceComponent(ScorchDecal);
        ScorchDecal->SetupAttachment(RootComponent);
        ScorchDecal->SetDecalMaterial(ScorchMat);
        ScorchDecal->SetRelativeLocation(FVector(0.f, 0.f, 12.f));
        ScorchDecal->SetWorldRotation(FRotator(-90.f, 0.f, 0.f));
        ScorchDecal->DecalSize = FVector(165.f, CastSnapshot.Radius * 1.25f, CastSnapshot.Radius * 1.25f);
        ScorchDecal->SetSortOrder(26);
        ScorchDecal->RegisterComponent();
        ScorchMID = ScorchDecal->CreateDynamicMaterialInstance();
        if (ScorchMID)
        {
            ScorchMID->SetVectorParameterValue(TEXT("Center"), FLinearColor(CurrentPosition));
            ScorchMID->SetScalarParameterValue(TEXT("Radius"), CastSnapshot.Radius);
            ScorchMID->SetScalarParameterValue(TEXT("Fade"), 0.f);
            ScorchMID->SetScalarParameterValue(TEXT("Heat"), 1.f);
        }
        ScorchDecal->SetVisibility(false);
        TrailScorches.SetNum(MaxTrailScorches);
    }

    WarmLight = NewObject<UPointLightComponent>(this, TEXT("FireTornadoLight"));
    AddInstanceComponent(WarmLight);
    WarmLight->SetupAttachment(RootComponent);
    WarmLight->SetRelativeLocation(FVector(0.f, 0.f, FMath::Min(220.f, CastSnapshot.Height * 0.38f)));
    WarmLight->SetLightColor(FLinearColor(1.f, 0.32f, 0.06f));
    WarmLight->SetIntensityUnits(ELightUnits::Lumens);
    WarmLight->SetUseInverseSquaredFalloff(true);
    WarmLight->SetSourceRadius(FMath::Clamp(CastSnapshot.Radius * 0.45f, 45.f, 150.f));
    WarmLight->SetCastShadows(false);
    WarmLight->SetAttenuationRadius(CastSnapshot.Radius * 3.4f + 280.f);
    WarmLight->SetIntensity(0.f);
    WarmLight->RegisterComponent();
    WarmLight->SetVisibility(false);

    // 4-state multiplayer audio contract: local 2D cast + remote 3D cast, attached moving loop, skip burst on late join.
    auto* Atten = Cast<USoundAttenuation>(Assets[9]);
    auto* Concur = Cast<USoundConcurrency>(Assets[10]);
    if (InitialAge <= 0.75f)
    {
        USoundBase* CastSfx = Cast<USoundBase>(Assets[6]);
        if (!CastSfx) CastSfx = Cast<USoundBase>(Assets[11]);
        if (CastSfx)
        {
            if (Caster.IsValid() && Caster->IsLocallyControlled())
                UGameplayStatics::PlaySound2D(this, CastSfx, 0.90f);
            else
                UGameplayStatics::PlaySoundAtLocation(this, CastSfx, CurrentPosition, 1.f, 1.f, 0.f, Atten, Concur);
        }
    }

    USoundBase* LoopSfx = Cast<USoundBase>(Assets[7]);
    if (!LoopSfx) LoopSfx = Cast<USoundBase>(Assets[12]);
    if (LoopSfx)
    {
        LoopAudio = UGameplayStatics::SpawnSoundAttached(LoopSfx, RootComponent, NAME_None,
            FVector(0.f, 0.f, FMath::Min(150.f, CastSnapshot.Height * 0.35f)),
            EAttachLocation::KeepRelativeOffset, true, 0.92f, 1.f, 0.f, Atten, Concur, false);
        if (LoopAudio) LoopAudio->FadeIn(0.22f, 0.92f);
    }
}

void AFPSFireTornado::TriggerLaunchBurstAndFeedback()
{
    if (IsDedicatedServerHost() || bLaunchEffectsPlayed) return;
    bLaunchEffectsPlayed = true;

    if (ActiveAssets.IsValidIndex(15))
    {
        if (auto* BurstSys = Cast<UNiagaraSystem>(ActiveAssets[15]))
        {
            if (auto* BurstFX = UNiagaraFunctionLibrary::SpawnSystemAtLocation(
                this, BurstSys, CurrentPosition, FRotator::ZeroRotator, FVector::OneVector,
                true, false, ENCPoolMethod::AutoRelease))
            {
                BurstFX->SetCastShadow(false);
                BurstFX->SetVariableFloat(TEXT("User.Radius"), CastSnapshot.Radius);
                BurstFX->SetVariableFloat(TEXT("User.Height"), CastSnapshot.Height);
                BurstFX->Activate(true);
            }
        }
    }

    if (auto* GrassDeform = GetWorld() ? GetWorld()->GetSubsystem<UGrassDeformSubsystem>() : nullptr)
    {
        GrassDeform->AddImpulse(CurrentPosition, CastSnapshot.Radius * 1.25f, 0.90f, 520.f);
    }

    TriggerProximityCameraRumble(0.42f, CastSnapshot.Radius * 3.5f + 460.f);
}

void AFPSFireTornado::StampTrailScorch(const FVector& Pos, float StampRadius)
{
    if (IsDedicatedServerHost() || TrailScorches.IsEmpty() || !ActiveAssets.IsValidIndex(5)) return;
    auto* ScorchMat = Cast<UMaterialInterface>(ActiveAssets[5]);
    if (!ScorchMat) return;

    FTrailScorchSlot& Slot = TrailScorches[NextTrailSlot];
    NextTrailSlot = (NextTrailSlot + 1) % MaxTrailScorches;

    UDecalComponent* Decal = Slot.Decal.Get();
    UMaterialInstanceDynamic* MID = Slot.MID.Get();
    if (!Decal)
    {
        Decal = NewObject<UDecalComponent>(this);
        AddInstanceComponent(Decal);
        Decal->SetupAttachment(RootComponent);
        Decal->SetAbsolute(true, true, true);
        Decal->SetDecalMaterial(ScorchMat);
        Decal->SetSortOrder(24);
        Decal->RegisterComponent();
        MID = Decal->CreateDynamicMaterialInstance();
        Slot.Decal = Decal;
        Slot.MID = MID;
    }
    if (!Decal || !MID) return;

    Slot.WorldPos = Pos;
    Slot.Radius = StampRadius;
    Slot.Age = 0.f;
    Slot.bActive = true;

    Decal->SetWorldLocation(Pos + FVector(0.f, 0.f, 12.f));
    Decal->SetWorldRotation(FRotator(-90.f, 0.f, 0.f));
    Decal->DecalSize = FVector(165.f, StampRadius * 1.18f, StampRadius * 1.18f);
    Decal->MarkRenderStateDirty();
    Decal->SetVisibility(true);

    MID->SetVectorParameterValue(TEXT("Center"), FLinearColor(Pos));
    MID->SetScalarParameterValue(TEXT("Radius"), StampRadius);
    MID->SetScalarParameterValue(TEXT("Heat"), 0.85f);
    MID->SetScalarParameterValue(TEXT("Fade"), 0.88f);
}

void AFPSFireTornado::UpdateTrailScorches(float Delta)
{
    if (TrailScorches.IsEmpty()) return;
    // Accelerate cooling fade during dissipate so stamped ground decals never pop off abruptly on Destroy()
    const float Rate = bDissipating ? 2.6f : 1.0f;
    for (FTrailScorchSlot& Slot : TrailScorches)
    {
        UDecalComponent* Decal = Slot.Decal.Get();
        UMaterialInstanceDynamic* MID = Slot.MID.Get();
        if (!Slot.bActive || !Decal || !MID) continue;
        Slot.Age += Delta * Rate;
        const float T = FMath::Clamp(Slot.Age / TrailScorchLifetime, 0.f, 1.f);
        if (T >= 1.f)
        {
            Slot.bActive = false;
            Decal->SetVisibility(false);
            continue;
        }
        const float CoolHeat = 0.85f * FMath::Exp(-Slot.Age * 1.55f);
        const float Fade = (1.f - T * T) * 0.88f;
        MID->SetScalarParameterValue(TEXT("Heat"), CoolHeat);
        MID->SetScalarParameterValue(TEXT("Fade"), Fade);
    }
}

void AFPSFireTornado::TriggerProximityCameraRumble(float BaseScale, float MaxRange)
{
    if (IsDedicatedServerHost() || !GetWorld() || BaseScale <= 0.f || MaxRange <= 1.f) return;
    const auto* Setting = IConsoleManager::Get().FindConsoleVariable(TEXT("fps.Camera.Shake"));
    const float UserScale = Setting ? FMath::Max(0.f, Setting->GetFloat()) : 1.f;
    if (UserScale <= 0.f) return;

    for (auto It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
    {
        auto* PC = It->Get();
        APawn* Pawn = PC ? PC->GetPawn() : nullptr;
        if (!PC || !PC->IsLocalController() || !PC->PlayerCameraManager || !Pawn) continue;

        const float Dist = FVector::Dist2D(Pawn->GetActorLocation(), CurrentPosition);
        const float Norm = FMath::Clamp(1.f - (Dist - CastSnapshot.Radius * 0.65f) / MaxRange, 0.f, 1.f);
        const float Strength = Norm * Norm * BaseScale * UserScale;
        if (Strength > 0.015f)
        {
            PC->PlayerCameraManager->StartCameraShake(UIceWallLandingCameraShake::StaticClass(), Strength);
        }
    }
}

void AFPSFireTornado::ActivateTornado()
{
    if (bActivated) return;
    bActivated = true;
    Age = 0.f;
    Travelled = 0.f;
    DamageScanClock = 0.f;
    GrassStampClock = 0.f;
    RumbleClock = 0.f;
    IceWallBurnClock = 0.f;
    bBlockedStationary = false;
    if (HasAuthority())
    {
        bNetActivated = true;
        bNetBlocked = false;
        if (const auto* GS = GetWorld()->GetGameState()) NetStartedAt = GS->GetServerWorldTimeSeconds();
        ForceNetUpdate();
    }
    if (FunnelMesh) FunnelMesh->SetVisibility(true);
    if (HeatHazeMesh) HeatHazeMesh->SetVisibility(true);
    if (ScorchDecal) ScorchDecal->SetVisibility(true);
    if (WarmLight) WarmLight->SetVisibility(true);
    if (ColumnFX) ColumnFX->Activate(true);
    TriggerLaunchBurstAndFeedback();
    UpdatePresentation(0.f);
    if (HasAuthority()) DamageScan();
}

void AFPSFireTornado::TriggerEndBlast()
{
    if (!HasAuthority() || bEndBlastTriggered || CastSnapshot.EndBlastDamage <= 0.f || CastSnapshot.EndBlastRadius <= 0.f) return;
    bEndBlastTriggered = true;
    if (!GetWorld() || !Caster.IsValid()) return;
    auto* Model = RewardModel.Get();
    if (!Model) return;

    const float BlastR = CastSnapshot.EndBlastRadius;
    UWardBreakableGlass::BreakInRadius(GetWorld(), CurrentPosition + FVector(0.f, 0.f, 90.f), BlastR, Caster.Get());

    const FVector Center = CurrentPosition + FVector(0.f, 0.f, 80.f);
    FCollisionQueryParams Query(SCENE_QUERY_STAT(FireTornadoEndBlast), false, Caster.Get());
    Query.AddIgnoredActor(this);
    TArray<FOverlapResult> Overlaps;
    GetWorld()->OverlapMultiByObjectType(Overlaps, Center, FQuat::Identity,
        FCollisionObjectQueryParams(ECC_Pawn), FCollisionShape::MakeSphere(BlastR + 90.f), Query);

    const bool bMonsterCaster = UnknownSpell::IsCaster(Caster.Get());
    TSet<AActor*> Candidates;
    for (const auto& O : Overlaps)
    {
        AActor* Target = O.GetActor();
        if (!IsValid(Target) || Target == Caster.Get()) continue;
        if (bMonsterCaster)
        {
            if (!UnknownSpell::IsTarget(Caster.Get(), Target)) continue;
        }
        else
        {
            if (HolyLightTargets::IsFriendly(Target)) continue;
            const auto* Combat = Target->FindComponentByClass<UMonsterCombatComponent>();
            if (!Combat || Combat->IsDead()) continue;
        }

        const FVector TargetLoc = Target->GetActorLocation();
        float CapsuleR = 32.f;
        float CapsuleH = 88.f;
        if (const auto* Cap = Target->FindComponentByClass<UCapsuleComponent>())
        {
            CapsuleR = Cap->GetScaledCapsuleRadius();
            CapsuleH = Cap->GetScaledCapsuleHalfHeight();
        }
        if (FVector::Dist2D(CurrentPosition, TargetLoc) > BlastR + CapsuleR) continue;
        if (TargetLoc.Z + CapsuleH < CurrentPosition.Z - 120.f || TargetLoc.Z - CapsuleH > CurrentPosition.Z + BlastR + 140.f)
            continue;
        Candidates.Add(Target);
    }

    for (AActor* Target : Candidates) Query.AddIgnoredActor(Target);
    const float MidZ = FMath::Min(260.f, CastSnapshot.Height * 0.55f);
    for (AActor* Target : Candidates)
    {
        const float TargetRelZ = FMath::Clamp(static_cast<float>(Target->GetActorLocation().Z - CurrentPosition.Z),
            35.f, FMath::Max(35.f, CastSnapshot.Height - 35.f));
        const FVector Probes[3] = {
            CurrentPosition + FVector(0.f, 0.f, 85.f),
            CurrentPosition + FVector(0.f, 0.f, TargetRelZ),
            CurrentPosition + FVector(0.f, 0.f, MidZ)
        };
        bool bExposed = false;
        for (const FVector& Probe : Probes)
        {
            if (MagicOcclusion::HasExposure(GetWorld(), Target, Probe, Query, Caster.Get()))
            {
                bExposed = true;
                break;
            }
        }
        if (!bExposed) continue;
        if (Model->ApplyFireTornadoEndBlastHit(Caster.Get(), Target, CastSnapshot, CurrentPosition, Rewards))
        {
            if (!Target->ActorHasTag(TEXT("Summoned")) && !Target->ActorHasTag(TEXT("NoSkillTraining")))
            {
                UniqueTargetsHit.Add(Target);
                if (UniqueTargetsHit.Num() >= 2) Rewards.bMultiHit = true;
            }
        }
    }
}

void AFPSFireTornado::PresentEndBlast()
{
    if (IsDedicatedServerHost() || bEndBlastPresented || CastSnapshot.EndBlastDamage <= 0.f || CastSnapshot.EndBlastRadius <= 0.f) return;
    bEndBlastPresented = true;

    const float BlastR = CastSnapshot.EndBlastRadius;
    if (ActiveAssets.IsValidIndex(16))
    {
        if (auto* ImpactSys = Cast<UNiagaraSystem>(ActiveAssets[16]))
        {
            const float ImpactScale = FMath::Clamp(BlastR / 240.f, 0.75f, 2.6f);
            if (auto* FX = UNiagaraFunctionLibrary::SpawnSystemAtLocation(
                this, ImpactSys, CurrentPosition + FVector(0.f, 0.f, 12.f), FRotator::ZeroRotator,
                FVector(ImpactScale), true, false, ENCPoolMethod::AutoRelease))
            {
                FX->SetCastShadow(false);
                FX->Activate(true);
            }
        }
    }

    if (ActiveAssets.IsValidIndex(15))
    {
        if (auto* BurstSys = Cast<UNiagaraSystem>(ActiveAssets[15]))
        {
            if (auto* BurstFX = UNiagaraFunctionLibrary::SpawnSystemAtLocation(
                this, BurstSys, CurrentPosition, FRotator::ZeroRotator, FVector::OneVector,
                true, false, ENCPoolMethod::AutoRelease))
            {
                BurstFX->SetCastShadow(false);
                BurstFX->SetVariableFloat(TEXT("User.Radius"), BlastR);
                BurstFX->SetVariableFloat(TEXT("User.Height"), CastSnapshot.Height * 0.85f);
                BurstFX->Activate(true);
            }
        }
    }

    if (ActiveAssets.IsValidIndex(17))
    {
        if (auto* WaveMat = Cast<UMaterialInterface>(ActiveAssets[17]))
        {
            if (auto* Wave = GetWorld()->SpawnActor<AFireballShockwave>(CurrentPosition + FVector(0.f, 0.f, 6.f), FRotator::ZeroRotator))
                Wave->Setup(WaveMat, BlastR, true);
        }
    }

    if (ActiveAssets.IsValidIndex(18))
    {
        if (auto* BoomSfx = Cast<USoundBase>(ActiveAssets[18]))
        {
            auto* Atten = ActiveAssets.IsValidIndex(9) ? Cast<USoundAttenuation>(ActiveAssets[9]) : nullptr;
            auto* Concur = ActiveAssets.IsValidIndex(10) ? Cast<USoundConcurrency>(ActiveAssets[10]) : nullptr;
            UGameplayStatics::PlaySoundAtLocation(this, BoomSfx, CurrentPosition, 1.0f, 1.f, 0.f, Atten, Concur);
        }
    }

    if (auto* GrassDeform = GetWorld() ? GetWorld()->GetSubsystem<UGrassDeformSubsystem>() : nullptr)
    {
        GrassDeform->AddImpulse(CurrentPosition, BlastR * 1.2f, 1.0f, 680.f);
    }

    StampTrailScorch(CurrentPosition, BlastR * 0.92f);
    TriggerProximityCameraRumble(0.72f, BlastR * 3.0f + 540.f);
}

void AFPSFireTornado::BeginDissipate()
{
    if (bDissipating) return;
    bDissipating = true;
    DissipateAge = 0.f;
    if (HasAuthority())
    {
        TriggerEndBlast();
        bNetDissipating = true;
        SubmitRewards();
        ForceNetUpdate();
    }
    PresentEndBlast();
    if (LoopAudio) LoopAudio->FadeOut(0.55f, 0.f);
    if (!IsDedicatedServerHost() && !bEndAudioPlayed && ActiveAssets.Num() >= 11)
    {
        bEndAudioPlayed = true;
        if (auto* EndSfx = Cast<USoundBase>(ActiveAssets[8]))
        {
            auto* Atten = Cast<USoundAttenuation>(ActiveAssets[9]);
            auto* Concur = Cast<USoundConcurrency>(ActiveAssets[10]);
            UGameplayStatics::PlaySoundAtLocation(this, EndSfx, CurrentPosition, 0.9f, 1.f, 0.f, Atten, Concur);
        }
    }
}

void AFPSFireTornado::SubmitRewards()
{
    if (bRewardsSubmitted || !HasAuthority()) return;
    bRewardsSubmitted = true;
    if (RewardModel.IsValid() && Caster.IsValid() && Caster->IsPlayerControlled()) RewardModel->FinishFireTornadoCast(Rewards);
}

void AFPSFireTornado::FinishForRemoval()
{
    if (!HasAuthority()) return;
    SubmitRewards();
    Destroy();
}

void AFPSFireTornado::DamageScan()
{
    if (!HasAuthority() || bDissipating || !GetWorld() || !Caster.IsValid()) return;
    auto* Model = RewardModel.Get();
    if (!Model) return;

    UWardBreakableGlass::BreakInRadius(GetWorld(), CurrentPosition + FVector(0, 0, 90.f), CastSnapshot.Radius, Caster.Get());

    const float HalfH = CastSnapshot.Height * 0.5f + 60.f;
    const FVector Center = CurrentPosition + FVector(0.f, 0.f, CastSnapshot.Height * 0.5f);
    const float SearchR = CastSnapshot.Radius + 90.f;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(FireTornadoOverlap), false, Caster.Get());
    Query.AddIgnoredActor(this);
    TArray<FOverlapResult> Overlaps;
    GetWorld()->OverlapMultiByObjectType(Overlaps, Center, FQuat::Identity,
        FCollisionObjectQueryParams(ECC_Pawn), FCollisionShape::MakeSphere(FMath::Max(SearchR, HalfH)), Query);

    const bool bMonsterCaster = UnknownSpell::IsCaster(Caster.Get());
    TSet<AActor*> Candidates;
    for (const auto& O : Overlaps)
    {
        AActor* Target = O.GetActor();
        if (!IsValid(Target) || Target == Caster.Get()) continue;
        if (bMonsterCaster)
        {
            if (!UnknownSpell::IsTarget(Caster.Get(), Target)) continue;
        }
        else
        {
            if (HolyLightTargets::IsFriendly(Target)) continue;
            const auto* Combat = Target->FindComponentByClass<UMonsterCombatComponent>();
            if (!Combat || Combat->IsDead()) continue;
        }

        const FVector TargetLoc = Target->GetActorLocation();
        float CapsuleR = 32.f;
        float CapsuleH = 88.f;
        if (const auto* Cap = Target->FindComponentByClass<UCapsuleComponent>())
        {
            CapsuleR = Cap->GetScaledCapsuleRadius();
            CapsuleH = Cap->GetScaledCapsuleHalfHeight();
        }
        const float HorzDist = FVector::Dist2D(CurrentPosition, TargetLoc);
        if (HorzDist > CastSnapshot.Radius + CapsuleR) continue;
        if (TargetLoc.Z + CapsuleH < CurrentPosition.Z - 75.f || TargetLoc.Z - CapsuleH > CurrentPosition.Z + CastSnapshot.Height + 55.f)
            continue;
        Candidates.Add(Target);
    }

    for (AActor* Target : Candidates) Query.AddIgnoredActor(Target);
    const float MidZ = FMath::Min(260.f, CastSnapshot.Height * 0.55f);

    for (AActor* Target : Candidates)
    {
        float& NextAllowed = NextTargetTickAt.FindOrAdd(Target);
        if (Age < NextAllowed) continue;
        const float TargetRelZ = FMath::Clamp(static_cast<float>(Target->GetActorLocation().Z - CurrentPosition.Z),
            35.f, FMath::Max(35.f, CastSnapshot.Height - 35.f));
        const FVector Probes[3] = {
            CurrentPosition + FVector(0.f, 0.f, 85.f),
            CurrentPosition + FVector(0.f, 0.f, TargetRelZ),
            CurrentPosition + FVector(0.f, 0.f, MidZ)
        };
        bool bExposed = false;
        for (const FVector& Probe : Probes)
        {
            if (MagicOcclusion::HasExposure(GetWorld(), Target, Probe, Query, Caster.Get()))
            {
                bExposed = true;
                break;
            }
        }
        if (!bExposed) continue;

        if (Model->ApplyFireTornadoHit(Caster.Get(), Target, CastSnapshot, CurrentPosition, Rewards))
        {
            NextAllowed = Age + FMath::Max(0.15f, CastSnapshot.TickSeconds);
            if (!Target->ActorHasTag(TEXT("Summoned")) && !Target->ActorHasTag(TEXT("NoSkillTraining")))
            {
                UniqueTargetsHit.Add(Target);
                if (UniqueTargetsHit.Num() >= 2) Rewards.bMultiHit = true;
            }
        }
    }
}

void AFPSFireTornado::UpdatePresentation(float Delta)
{
    if (IsDedicatedServerHost()) return;

    const float GrowAlpha = FMath::Clamp(Age / GrowInSeconds, 0.f, 1.f);
    const float FadeAlpha = bDissipating ? FMath::Clamp(1.f - DissipateAge / DissipateSeconds, 0.f, 1.f) : 1.f;
    const float Intensity = GrowAlpha * FadeAlpha;
    const float RadiusScale = FMath::Max(0.5f, CastSnapshot.Radius / 160.f);
    const float HeightScale = FMath::Max(0.5f, CastSnapshot.Height / 420.f);
    const float ActiveScale = FMath::Lerp(0.35f, 1.f, FMath::Sqrt(GrowAlpha)) * FMath::Lerp(0.74f, 1.f, FadeAlpha);

    SpinYaw = FMath::Fmod(SpinYaw + Delta * 320.f, 360.f);

    if (FunnelMesh)
    {
        FunnelMesh->SetRelativeRotation(FRotator(0.f, SpinYaw, 0.f));
        FunnelMesh->SetRelativeScale3D(FVector(RadiusScale * ActiveScale, RadiusScale * ActiveScale, HeightScale * ActiveScale));
        if (FunnelMID)
        {
            const float Pulse = 1.12f + 0.24f * FMath::Sin(Age * 15.f) + 0.12f * FMath::Cos(Age * 23.f);
            FunnelMID->SetScalarParameterValue(TEXT("Fade"), Intensity);
            FunnelMID->SetScalarParameterValue(TEXT("Intensity"), Pulse);
        }
    }

    if (HeatHazeMesh)
    {
        HeatHazeMesh->SetRelativeRotation(FRotator(0.f, -SpinYaw * 0.42f, 0.f));
        HeatHazeMesh->SetRelativeScale3D(FVector(RadiusScale * ActiveScale, RadiusScale * ActiveScale, HeightScale * ActiveScale));
        if (HeatHazeMID)
        {
            HeatHazeMID->SetScalarParameterValue(TEXT("Fade"), Intensity);
            HeatHazeMID->SetScalarParameterValue(TEXT("HeatStrength"), 0.048f * Intensity);
        }
    }

    if (ColumnFX)
    {
        const bool bStationary = bDissipating || bBlockedStationary || (!HasAuthority() && bNetBlocked);
        ColumnFX->SetVariableFloat(TEXT("User.Radius"), CastSnapshot.Radius * ActiveScale);
        ColumnFX->SetVariableFloat(TEXT("User.Height"), CastSnapshot.Height * ActiveScale);
        ColumnFX->SetVariableFloat(TEXT("User.Intensity"), Intensity);
        ColumnFX->SetVariableVec3(TEXT("User.ForwardDir"), Forward);
        ColumnFX->SetVariableFloat(TEXT("User.MoveSpeed"), bStationary ? 0.f : CastSnapshot.MoveSpeed);
    }

    if (ScorchDecal && ScorchMID)
    {
        ScorchDecal->SetWorldLocation(CurrentPosition + FVector(0.f, 0.f, 12.f));
        ScorchDecal->SetWorldRotation(FRotator(-90.f, 0.f, 0.f));
        ScorchMID->SetVectorParameterValue(TEXT("Center"), FLinearColor(CurrentPosition));
        ScorchMID->SetScalarParameterValue(TEXT("Radius"), CastSnapshot.Radius * ActiveScale);
        ScorchMID->SetScalarParameterValue(TEXT("Heat"), bDissipating ? FadeAlpha * FadeAlpha : 1.f);
        ScorchMID->SetScalarParameterValue(TEXT("Fade"), Intensity);
    }

    if (!bDissipating)
    {
        const float StampSpacing = FMath::Max(110.f, CastSnapshot.Radius * 0.82f);
        if (bHasLastTrailPos && FVector::Dist2D(CurrentPosition, LastTrailStampPos) >= StampSpacing)
        {
            StampTrailScorch(LastTrailStampPos, CastSnapshot.Radius * 0.90f);
            LastTrailStampPos = CurrentPosition;
        }

        GrassStampClock += Delta;
        if (GrassStampClock >= 0.12f)
        {
            GrassStampClock = 0.f;
            if (auto* GrassDeform = GetWorld() ? GetWorld()->GetSubsystem<UGrassDeformSubsystem>() : nullptr)
            {
                GrassDeform->StampDirectionalTrample(CurrentPosition, CastSnapshot.Radius * 0.95f, 0.72f, Forward);
            }
        }

        RumbleClock += Delta;
        if (RumbleClock >= 0.32f)
        {
            RumbleClock = 0.f;
            TriggerProximityCameraRumble(0.16f, CastSnapshot.Radius * 2.2f + 240.f);
        }
    }
    UpdateTrailScorches(Delta);

    if (WarmLight)
    {
        const float Flicker = 0.86f + 0.14f * FMath::Sin(Age * 23.f) + 0.08f * FMath::Cos(Age * 39.f);
        const float LaunchFlash = 7500.f * FMath::Exp(-Age * 7.5f);
        const float EndBlastFlash = (bDissipating && bEndBlastPresented) ? 16500.f * FMath::Exp(-DissipateAge * 8.5f) : 0.f;
        const float Sustained = (2800.f + 1600.f * RadiusScale) * Intensity * Flicker;
        WarmLight->SetIntensity(Sustained + LaunchFlash * FadeAlpha + EndBlastFlash);
        const float FlashT = FMath::Max(FMath::Exp(-Age * 8.f), (bDissipating && bEndBlastPresented) ? FMath::Exp(-DissipateAge * 9.f) : 0.f);
        WarmLight->SetLightColor(FMath::Lerp(FLinearColor(1.f, 0.28f, 0.05f), FLinearColor(1.f, 0.52f, 0.16f), FlashT));
    }
}

void AFPSFireTornado::NetInit()
{
    if (bNetInit || HasAuthority() || !bNetActivated) return;
    if (!bNetAssetsRequested)
    {
        bNetAssetsRequested = true;
        TArray<FSoftObjectPath> Req;
        const TCHAR* const* Paths = AssetPaths();
        for (int32 I = 0; I < AssetCount; ++I) Req.Emplace(Paths[I]);
        NetAssetLoad = UAssetManager::GetStreamableManager().RequestAsyncLoad(Req,
            FStreamableDelegate::CreateWeakLambda(this, [this, Req]()
            {
                ActiveAssets.Reset();
                for (const auto& P : Req) ActiveAssets.Add(P.ResolveObject());
                bNetAssetsReady = HasBasicAssets(ActiveAssets);
            }));
    }
    if (!bNetAssetsReady) return;

    bNetInit = true;
    Caster = NetCaster;
    CastSnapshot = NetCast;
    Origin = NetOrigin;
    Forward = NetForward;
    Forward.Z = 0.f;
    if (!Forward.Normalize()) Forward = FVector::ForwardVector;
    CurrentPosition = NetPosition.IsNearlyZero() ? Origin : FVector(NetPosition);
    LastTrailStampPos = CurrentPosition;
    bHasLastTrailPos = true;
    SetActorLocation(CurrentPosition);

    const double ServerNow = GetWorld()->GetGameState() ? GetWorld()->GetGameState()->GetServerWorldTimeSeconds() : NetStartedAt;
    Age = FMath::Max(0.f, float(ServerNow - NetStartedAt));
    Travelled = FMath::Min(CastSnapshot.Distance, Age * CastSnapshot.MoveSpeed);
    bActivated = true;

    BuildVisualsAndAudio(ActiveAssets, Age);
    if (FunnelMesh) FunnelMesh->SetVisibility(true);
    if (HeatHazeMesh) HeatHazeMesh->SetVisibility(true);
    if (ScorchDecal) ScorchDecal->SetVisibility(true);
    if (WarmLight) WarmLight->SetVisibility(true);
    if (ColumnFX) ColumnFX->Activate(true);
    if (Age <= 0.35f) TriggerLaunchBurstAndFeedback();
    if (bNetDissipating)
    {
        if (Age > CastSnapshot.Duration + 0.45f) bEndBlastPresented = true;
        BeginDissipate();
    }
    UpdatePresentation(0.f);
}

void AFPSFireTornado::Tick(float Delta)
{
    Super::Tick(Delta);
    if (!HasAuthority())
    {
        if (!bNetInit) { NetInit(); return; }
        Age += Delta;
        if (bNetDissipating && !bDissipating) BeginDissipate();
        if (bDissipating)
        {
            DissipateAge += Delta;
            UpdatePresentation(Delta);
            return;
        }
        // Smoothly follow authoritative terrain path while extrapolating between net updates.
        const FVector TargetPos = FVector(NetPosition);
        if (FVector::DistSquared(CurrentPosition, TargetPos) > FMath::Square(320.f))
            CurrentPosition = TargetPos;
        else
            CurrentPosition = FMath::VInterpTo(CurrentPosition, TargetPos, Delta, 12.f);
        SetActorLocation(CurrentPosition);
        UpdatePresentation(Delta);
        return;
    }

    if (!bActivated) return;
    Age += Delta;
    if (bDissipating)
    {
        DissipateAge += Delta;
        UpdatePresentation(Delta);
        if (DissipateAge >= DissipateSeconds) Destroy();
        return;
    }

    const float TotalDuration = FMath::Max(0.25f, CastSnapshot.Duration);
    if (Age >= TotalDuration)
    {
        BeginDissipate();
        UpdatePresentation(Delta);
        return;
    }

    const float Remaining = FMath::Max(0.f, CastSnapshot.Distance - Travelled);
    const float StepDist = FMath::Min(Remaining, CastSnapshot.MoveSpeed * Delta);
    if (StepDist > KINDA_SMALL_NUMBER)
    {
        FVector NextPos;
        AActor* Blocker = nullptr;
        if (FireTornadoPath::StepPlane(GetWorld(), Caster.Get(), this, CurrentPosition, Forward, StepDist, CastSnapshot.Radius, NextPos, &Blocker))
        {
            CurrentPosition = NextPos;
            Travelled += StepDist;
            if (bBlockedStationary)
            {
                bBlockedStationary = false;
                bNetBlocked = false;
                IceWallBurnClock = 0.f;
                ForceNetUpdate();
            }
            NetPosition = CurrentPosition;
            SetActorLocation(CurrentPosition);
        }
        else
        {
            // Advance any remaining safe clearance so the vortex lingers flush against the obstacle until full duration expires.
            const float Partial = FVector::Dist2D(CurrentPosition, NextPos);
            if (Partial > 0.5f)
            {
                CurrentPosition = NextPos;
                Travelled += Partial;
                NetPosition = CurrentPosition;
                SetActorLocation(CurrentPosition);
            }
            const bool bNewlyBlocked = !bBlockedStationary;
            if (bNewlyBlocked)
            {
                bBlockedStationary = true;
                bNetBlocked = true;
                IceWallBurnClock = CastSnapshot.TickSeconds;
                ForceNetUpdate();
            }
            if (auto* Wall = Cast<AFPSIceWall>(Blocker); Wall && Caster.IsValid() && CastSnapshot.Damage > 0.f)
            {
                IceWallBurnClock += bNewlyBlocked ? 0.f : Delta;
                const float BurnInterval = FMath::Max(0.15f, CastSnapshot.TickSeconds);
                if (IceWallBurnClock >= BurnInterval)
                {
                    IceWallBurnClock -= BurnInterval;
                    UGameplayStatics::ApplyDamage(Wall, CastSnapshot.Damage, Caster->GetController(), Caster.Get(), UFireTornadoDamage::StaticClass());
                }
            }
        }
    }
    else if (!bBlockedStationary)
    {
        // Reached max horizontal travel right at the end of duration.
        bBlockedStationary = true;
        bNetBlocked = true;
    }

    DamageScanClock += Delta;
    if (DamageScanClock >= 0.08f)
    {
        DamageScanClock = 0.f;
        DamageScan();
    }

    UpdatePresentation(Delta);
    if (Age >= TotalDuration)
        BeginDissipate();
}

void AFPSFireTornado::EndPlay(const EEndPlayReason::Type Reason)
{
    if (HasAuthority()) SubmitRewards();
    if (LoopAudio) { LoopAudio->Stop(); LoopAudio = nullptr; }
    if (ColumnFX) { ColumnFX->DeactivateImmediate(); ColumnFX = nullptr; }
    for (FTrailScorchSlot& Slot : TrailScorches)
    {
        if (UDecalComponent* Decal = Slot.Decal.Get()) Decal->DestroyComponent();
        Slot.Decal.Reset();
        Slot.MID.Reset();
        Slot.bActive = false;
    }
    TrailScorches.Reset();
    if (NetAssetLoad) NetAssetLoad->CancelHandle();
    NetAssetLoad.Reset();
    Super::EndPlay(Reason);
}
