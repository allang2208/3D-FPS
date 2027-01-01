#include "StaffPendantEffects.h"
#include "../../Audio/ColdSteelSpatialAudio.h"
#include "../../FPSGAMECharacter.h"
#include "../../UI/ColdSteelStatusModel.h"
#include "../../UI/ColdSteelEnhancementSystem.h"
#include "../../Combat/CombatStatusFormula.h"
#include "../../Combat/CombatFormulaRuntime.h"
#include "../../Combat/RangedAttackQuery.h"
#include "../../Combat/WeaponDamageTypes.h"
#include "../../Monsters/MonsterCombatComponent.h"
#include "../../Monsters/FPSCombatHealthComponent.h"
#include "../../Multiplayer/ColdSteelAuthorityContext.h"
#include "../../Multiplayer/ColdSteelPlayerState.h"
#include "../../Skills/BlizzardEnvironment.h"
#include "../../Skills/FireMagicArea.h"
#include "../../Skills/FireMagicDamage.h"
#include "../../Skills/FPSLightningArc.h"
#include "../../Skills/FPSLightningHasteComponent.h"
#include "../../Skills/LightningDamage.h"
#include "../../Skills/MagicOcclusion.h"
#include "../../Skills/MeteorAssets.h"
#include "../../Weapons/MeleeWeaponStats.h"
#include "../../Weapons/ThermalTargetSubsystem.h"
#include "../../WorldGeneration/FluidPresentationSubsystem.h"
#include "../../WorldGeneration/VillagePresentationView.h"
#include "Components/AudioComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/GameInstance.h"
#include "Engine/OverlapResult.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "NiagaraComponent.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

namespace
{
inline constexpr const TCHAR* ThunderArcPath = TEXT("/Game/Skills/Lightning/NS_LightningChain.NS_LightningChain");
inline constexpr const TCHAR* ThunderSoundPath = TEXT("/Game/Skills/Lightning/S_LightningCast1.S_LightningCast1");
inline constexpr const TCHAR* ThunderAttenPath = TEXT("/Game/Skills/FireMagic20260921/ATT_FireMagic.ATT_FireMagic");

thread_local bool GPendantProcActive = false;

TMap<TWeakObjectPtr<APawn>, TArray<TWeakObjectPtr<AFPSStaffFlameGround>>> GActiveFlameGrounds;
TWeakObjectPtr<USoundAttenuation> GCachedThunderAttenuation;

double ServerClock(const UWorld* World)
{
    if (!World) return 0.;
    if (const AGameStateBase* GS = World->GetGameState()) return GS->GetServerWorldTimeSeconds();
    return World->GetTimeSeconds();
}

USoundAttenuation* GetThunderAttenuation()
{
    if (auto* Asset = Cast<USoundAttenuation>(FSoftObjectPath(ThunderAttenPath).ResolveObject()))
        return Asset;
    if (USoundAttenuation* Cached = GCachedThunderAttenuation.Get(); IsValid(Cached))
        return Cached;
    auto* Fallback = NewObject<USoundAttenuation>(GetTransientPackage(), NAME_None, RF_Transient);
    Fallback->Attenuation.bAttenuate = true;
    Fallback->Attenuation.bSpatialize = true;
    Fallback->Attenuation.AttenuationShapeExtents = FVector(320.f);
    Fallback->Attenuation.FalloffDistance = 2600.f;
    GCachedThunderAttenuation = Fallback;
    return Fallback;
}

void PruneFlameGrounds(TArray<TWeakObjectPtr<AFPSStaffFlameGround>>& List)
{
    List.RemoveAll([](const TWeakObjectPtr<AFPSStaffFlameGround>& Entry) { return !Entry.IsValid() || Entry->IsActorBeingDestroyed(); });
}

void NotifySecondaryHitFeedback(APawn* Caster, AActor* Target, float Applied, const UMonsterCombatComponent& Combat)
{
    if (Applied <= 0.f) return;
    if (auto* Player = Cast<AFPSGAMECharacter>(Caster))
    {
        FWeaponDamageResult HitResult;
        HitResult.bResolved = true;
        HitResult.Applied = FWeaponDamageParts::FromChannels(Applied, Applied);
        HitResult.bCritical = false;
        HitResult.bKilled = Combat.IsDead();
        Player->NotifyConfirmedWeaponHit(Target, Applied, &HitResult);
    }
}
}

// ============================================================================
// AFPSStaffThunderBurstFX
// ============================================================================
AFPSStaffThunderBurstFX::AFPSStaffThunderBurstFX()
{
    PrimaryActorTick.bCanEverTick = true;
    bReplicates = true;
    SetReplicateMovement(false);
    SetNetCullDistanceSquared(FMath::Square(6500.f));
    RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

void AFPSStaffThunderBurstFX::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AFPSStaffThunderBurstFX, NetCenter);
    DOREPLIFETIME(AFPSStaffThunderBurstFX, NetRadius);
    DOREPLIFETIME(AFPSStaffThunderBurstFX, NetSpawnServerTime);
    DOREPLIFETIME(AFPSStaffThunderBurstFX, bNetElectric);
    DOREPLIFETIME(AFPSStaffThunderBurstFX, bNetSetup);
}

void AFPSStaffThunderBurstFX::Setup(const FVector& InCenter, float InRadius, bool bInElectric)
{
    NetCenter = InCenter;
    NetRadius = FMath::Clamp(InRadius, 120.f, 800.f);
    NetSpawnServerTime = ServerClock(GetWorld());
    bNetElectric = bInElectric;
    bNetSetup = true;
    SetActorLocation(InCenter);
    SetLifeSpan(.75f);
    if (GetNetMode() == NM_DedicatedServer)
        SetActorTickEnabled(false);
    ForceNetUpdate();
    TryPresent();
}

void AFPSStaffThunderBurstFX::BeginPlay()
{
    Super::BeginPlay();
    if (GetNetMode() == NM_DedicatedServer)
    {
        SetActorTickEnabled(false);
        return;
    }
    if (bNetSetup) TryPresent();
}

void AFPSStaffThunderBurstFX::TryPresent()
{
    if (bPresented || !bNetSetup || GetNetMode() == NM_DedicatedServer || !GetWorld()) return;
    if (NetSpawnServerTime > 0. && (ServerClock(GetWorld()) - NetSpawnServerTime) > .45)
    {
        bPresented = true;
        SetActorTickEnabled(false);
        return;
    }
    if (!bAssetsRequested)
    {
        bAssetsRequested = true;
        TArray<FSoftObjectPath> Paths = { FSoftObjectPath(ThunderArcPath), FSoftObjectPath(ThunderSoundPath), FSoftObjectPath(ThunderAttenPath) };
        bool bAllReady = true;
        for (const FSoftObjectPath& P : Paths) bAllReady &= (P.ResolveObject() != nullptr);
        auto Retain = [this, Paths]()
        {
            for (const FSoftObjectPath& P : Paths)
                if (UObject* Obj = P.ResolveObject()) KeptAssets.Add(Obj);
            bAssetsReady = true;
        };
        if (bAllReady) Retain();
        else AssetLoad = UAssetManager::GetStreamableManager().RequestAsyncLoad(Paths, FStreamableDelegate::CreateWeakLambda(this, Retain));
    }
    if (!bAssetsReady) return;
    bPresented = true;

    const FVector Center(NetCenter);
    auto* ArcSys = Cast<UNiagaraSystem>(FSoftObjectPath(ThunderArcPath).ResolveObject());
    auto* Sound = Cast<USoundBase>(FSoftObjectPath(ThunderSoundPath).ResolveObject());
    if (Sound)
        UGameplayStatics::PlaySoundAtLocation(this, Sound, Center, bNetElectric ? .74f : .52f, bNetElectric ? .96f : 1.12f, 0.f, GetThunderAttenuation());

    if (ArcSys)
    {
        const int32 BoltCount = bNetElectric ? 6 : 4;
        FLightningCast Visual;
        Visual.Duration = bNetElectric ? .22f : .16f;
        Visual.Fade = .14f;
        Visual.Segments = 7;
        Visual.Jitter = .16f;
        const float BaseYaw = FMath::FRandRange(0.f, 2.f * PI);
        for (int32 I = 0; I < BoltCount; ++I)
        {
            const float Angle = BaseYaw + (2.f * PI * float(I)) / float(BoltCount) + FMath::FRandRange(-.22f, .22f);
            const float Reach = NetRadius * FMath::FRandRange(.76f, .96f);
            const FVector Start = Center + FVector(0.f, 0.f, 18.f);
            const FVector End = Center + FVector(FMath::Cos(Angle) * Reach, FMath::Sin(Angle) * Reach, FMath::FRandRange(-12.f, 44.f));
            FActorSpawnParameters Params;
            Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
            if (auto* Arc = GetWorld()->SpawnActor<AFPSLightningArc>(Start, FRotator::ZeroRotator, Params))
            {
                Arc->SetReplicates(false);
                Arc->InitializeArc(ArcSys, Start, End, Visual, bNetElectric ? .58f : .42f, false, bNetElectric ? 54.f : 38.f);
            }
        }
    }

    FlashLight = NewObject<UPointLightComponent>(this);
    AddInstanceComponent(FlashLight);
    FlashLight->SetCastShadows(false);
    FlashLight->SetVolumetricScatteringIntensity(0.f);
    FlashLight->SetUseInverseSquaredFalloff(false);
    FlashLight->SetIntensityUnits(ELightUnits::Unitless);
    FlashLight->SetLightFalloffExponent(7.2f);
    FlashLight->SetInverseExposureBlend(.72f);
    FlashLight->SetSourceRadius(10.f);
    FlashLight->SetSoftSourceRadius(22.f);
    FlashLight->SetSpecularScale(.28f);
    FlashLight->SetMaxDrawDistance(3600.f);
    FlashLight->SetMaxDistanceFadeRange(600.f);
    FlashLight->SetLightColor(bNetElectric ? FLinearColor(.52f, .80f, 1.f) : FLinearColor(.68f, .86f, 1.f));
    FlashLight->SetAttenuationRadius(FMath::Clamp(NetRadius * 1.45f, 320.f, 680.f));
    BaseLightIntensity = bNetElectric ? 14.f : 9.f;
    FlashLight->SetIntensity(BaseLightIntensity);
    FlashLight->RegisterComponent();
    FlashLight->SetWorldLocation(Center + FVector(0.f, 0.f, 36.f));
}

void AFPSStaffThunderBurstFX::Tick(float Delta)
{
    Super::Tick(Delta);
    if (!bPresented && bNetSetup) TryPresent();
    if (bPresented)
    {
        Age += Delta;
        if (FlashLight)
        {
            const float Alpha = FMath::Clamp(1.f - Age / .26f, 0.f, 1.f);
            FlashLight->SetIntensity(BaseLightIntensity * Alpha * Alpha);
            if (Age > .30f)
            {
                FlashLight->SetVisibility(false);
                SetActorTickEnabled(false);
            }
        }
        else if (Age > .30f)
        {
            SetActorTickEnabled(false);
        }
    }
}

// ============================================================================
// AFPSStaffFlameGround
// ============================================================================
AFPSStaffFlameGround::AFPSStaffFlameGround()
{
    PrimaryActorTick.bCanEverTick = true;
    bReplicates = true;
    SetReplicateMovement(false);
    SetNetCullDistanceSquared(FMath::Square(6500.f));
    RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

void AFPSStaffFlameGround::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AFPSStaffFlameGround, NetOrigin);
    DOREPLIFETIME(AFPSStaffFlameGround, NetNormal);
    DOREPLIFETIME(AFPSStaffFlameGround, NetRadius);
    DOREPLIFETIME(AFPSStaffFlameGround, NetDuration);
    DOREPLIFETIME(AFPSStaffFlameGround, NetSpawnServerTime);
    DOREPLIFETIME(AFPSStaffFlameGround, bNetFireEmpowered);
    DOREPLIFETIME(AFPSStaffFlameGround, bNetSetup);
}

void AFPSStaffFlameGround::EnforceActiveCap(APawn* Caster, int32 MaxActive)
{
    if (!Caster || MaxActive <= 0) return;
    if (GActiveFlameGrounds.Num() > 32)
    {
        for (auto It = GActiveFlameGrounds.CreateIterator(); It; ++It)
            if (!It.Key().IsValid()) It.RemoveCurrent();
    }
    auto& List = GActiveFlameGrounds.FindOrAdd(Caster);
    PruneFlameGrounds(List);
    while (List.Num() >= MaxActive)
    {
        if (AFPSStaffFlameGround* Oldest = List[0].Get())
            Oldest->Destroy();
        List.RemoveAt(0);
    }
}

void AFPSStaffFlameGround::SetupServer(APawn* InCaster, const FVector& InOrigin, const FVector& InNormal,
    float InRadius, float InDuration, float InTickInterval, float InTickDamage,
    float InMagicPenetration, float InMagicDamageBonus, bool bInFireEmpowered)
{
    CasterPawn = InCaster;
    NetOrigin = InOrigin;
    NetNormal = InNormal.GetSafeNormal().IsNearlyZero() ? FVector::UpVector : InNormal.GetSafeNormal();
    NetRadius = FMath::Clamp(InRadius, 120.f, 450.f);
    NetDuration = FMath::Clamp(InDuration, 1.f, 15.f);
    NetSpawnServerTime = ServerClock(GetWorld());
    bNetFireEmpowered = bInFireEmpowered;
    bNetSetup = true;

    TickInterval = FMath::Max(.2f, InTickInterval);
    TickDamage = FMath::Max(1.f, InTickDamage);
    MagicPenetration = FMath::Clamp(InMagicPenetration, 0.f, .95f);
    MagicDamageBonus = InMagicDamageBonus;
    TickAccum = TickInterval * .5f; // Prompt first tick at 0.25 s, then every 0.5 s.
    Age = 0.f;

    SetActorLocation(InOrigin);
    SetLifeSpan(NetDuration + .85f);
    if (InCaster)
    {
        auto& List = GActiveFlameGrounds.FindOrAdd(InCaster);
        PruneFlameGrounds(List);
        List.Add(this);
    }
    ForceNetUpdate();
    TryPresent();
}

void AFPSStaffFlameGround::BeginPlay()
{
    Super::BeginPlay();
    if (bNetSetup) TryPresent();
}

void AFPSStaffFlameGround::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    if (AssetLoad)
    {
        AssetLoad->CancelHandle();
        AssetLoad.Reset();
    }
    if (IsValid(BurnAudio))
    {
        BurnAudio->Stop();
        BurnAudio = nullptr;
    }
    if (IsValid(GroundFlames))
    {
        GroundFlames->DeactivateImmediate();
        GroundFlames->DestroyComponent();
        GroundFlames = nullptr;
    }
    if (IsValid(EmberLight))
    {
        EmberLight->DestroyComponent();
        EmberLight = nullptr;
    }
    if (APawn* Caster = CasterPawn.Get())
    {
        if (auto* List = GActiveFlameGrounds.Find(Caster))
        {
            List->Remove(this);
            PruneFlameGrounds(*List);
            if (List->IsEmpty()) GActiveFlameGrounds.Remove(Caster);
        }
    }
    Super::EndPlay(EndPlayReason);
}

void AFPSStaffFlameGround::TryPresent()
{
    if (bPresented || !bNetSetup || GetNetMode() == NM_DedicatedServer || !GetWorld()) return;
    const float Elapsed = NetSpawnServerTime > 0. ? FMath::Max(0.f, float(ServerClock(GetWorld()) - NetSpawnServerTime)) : Age;
    if (Elapsed >= NetDuration)
    {
        bPresented = true;
        return;
    }
    if (!bAssetsRequested)
    {
        bAssetsRequested = true;
        TArray<FSoftObjectPath> Paths = {
            FSoftObjectPath(MeteorSpellAssets::GroundFire),
            FSoftObjectPath(MeteorSpellAssets::BurnSound)
        };
        bool bAllReady = true;
        for (const FSoftObjectPath& P : Paths) bAllReady &= (P.ResolveObject() != nullptr);
        auto Retain = [this, Paths]()
        {
            for (const FSoftObjectPath& P : Paths)
                if (UObject* Obj = P.ResolveObject()) KeptAssets.Add(Obj);
            bAssetsReady = true;
        };
        if (bAllReady) Retain();
        else AssetLoad = UAssetManager::GetStreamableManager().RequestAsyncLoad(Paths, FStreamableDelegate::CreateWeakLambda(this, Retain));
    }
    if (!bAssetsReady) return;
    bPresented = true;

    const FVector Origin(NetOrigin);
    const FVector Normal = FVector(NetNormal).GetSafeNormal().IsNearlyZero() ? FVector::UpVector : FVector(NetNormal).GetSafeNormal();
    const FRotator GroundRot = FRotationMatrix::MakeFromZ(Normal).Rotator();

    if (auto* GroundSys = Cast<UNiagaraSystem>(FSoftObjectPath(MeteorSpellAssets::GroundFire).ResolveObject()))
    {
        GroundFlames = UNiagaraFunctionLibrary::SpawnSystemAttached(GroundSys, RootComponent, NAME_None,
            Origin + Normal * 2.f, GroundRot, EAttachLocation::KeepWorldPosition, false, false, ENCPoolMethod::None);
        if (GroundFlames)
        {
            GroundFlames->SetVariableFloat(TEXT("User.Radius"), NetRadius);
            GroundFlames->SetVariableFloat(TEXT("User.FuelLevel"), 1.f);
            GroundFlames->SetVariableFloat(TEXT("User.VisualFade"), 1.f);
            GroundFlames->SetVariableFloat(TEXT("User.FieldAge"), Elapsed);
            GroundFlames->SetVariableFloat(TEXT("User.FieldDuration"), FMath::Max(1.f, NetDuration));
            GroundFlames->SetVariableVec3(TEXT("User.Wind"), FVector::ZeroVector);
            GroundFlames->SetVariableVec4(TEXT("User.ViewEye"), FVector4(900.f, -1200.f, 430.f, .25f));
            GroundFlames->SetCastShadow(false);
            GroundFlames->SetSystemFixedBounds(FBox(FVector(-NetRadius * 1.35f, -NetRadius * 1.35f, -120.f),
                FVector(NetRadius * 1.35f, NetRadius * 1.35f, 450.f)));
            GroundFlames->Activate(true);
            UThermalTargetSubsystem::RegisterFire(GroundFlames, FVector(NetRadius, NetRadius, 100.f), FVector(0.f, 0.f, 55.f));
        }
    }

    EmberLight = NewObject<UPointLightComponent>(this);
    AddInstanceComponent(EmberLight);
    EmberLight->SetCastShadows(false);
    EmberLight->SetVolumetricScatteringIntensity(0.f);
    EmberLight->SetUseInverseSquaredFalloff(false);
    EmberLight->SetIntensityUnits(ELightUnits::Unitless);
    EmberLight->SetLightFalloffExponent(7.2f);
    EmberLight->SetInverseExposureBlend(.72f);
    EmberLight->SetSourceRadius(16.f);
    EmberLight->SetSoftSourceRadius(30.f);
    EmberLight->SetSpecularScale(.22f);
    EmberLight->SetMaxDrawDistance(3000.f);
    EmberLight->SetMaxDistanceFadeRange(500.f);
    EmberLight->SetLightColor(bNetFireEmpowered ? FLinearColor(1.f, .44f, .10f) : FLinearColor(1.f, .34f, .08f));
    EmberLight->SetAttenuationRadius(FMath::Clamp(NetRadius * 1.45f, 260.f, 480.f));
    BaseLightIntensity = bNetFireEmpowered ? 7.5f : 5.5f;
    EmberLight->SetIntensity(BaseLightIntensity);
    EmberLight->RegisterComponent();
    EmberLight->SetWorldLocation(Origin + Normal * 34.f);

    if (auto* BurnSnd = Cast<USoundBase>(FSoftObjectPath(MeteorSpellAssets::BurnSound).ResolveObject()))
    {
        BurnAudio = ColdSteelSpatialAudio::SpawnAtLocation(this, BurnSnd, Origin + Normal * 20.f, EColdSteelAudioTier::SkillAndMagic, .20f, bNetFireEmpowered ? .94f : 1.04f);
    }
}

void AFPSStaffFlameGround::UpdatePresentation(float Delta)
{
    if (!bPresented || GetNetMode() == NM_DedicatedServer) return;
    const float TotalDuration = FMath::Max(1.f, NetDuration);
    const float EffectiveAge = NetSpawnServerTime > 0. ? FMath::Max(0.f, float(ServerClock(GetWorld()) - NetSpawnServerTime)) : Age;
    const float Remaining = FMath::Max(0.f, TotalDuration - EffectiveAge);
    const float Fuel = FMath::SmoothStep(0.f, 1.15f, Remaining);
    const float Fade = FMath::Clamp(Remaining / .35f, 0.f, 1.f);

    if (GroundFlames)
    {
        WindAccum += Delta;
        if (WindAccum >= .2f)
        {
            WindAccum = 0.f;
            auto* Budget = GetWorld() ? GetWorld()->GetSubsystem<UFluidPresentationSubsystem>() : nullptr;
            const FVector Wind = Budget ? Budget->WindAt(FVector(NetOrigin)).GetClampedToMaxSize(120.f) : FVector::ZeroVector;
            GroundFlames->SetVariableVec3(TEXT("User.Wind"), Wind);
            FVector Eye;
            double FovScale = 1.;
            if (GetWorld() && VillagePresentationView::ClosestEye(*GetWorld(), FVector(NetOrigin), NetRadius, Eye, FovScale))
            {
                const FVector LocalEye = GroundFlames->GetComponentTransform().InverseTransformPosition(Eye);
                GroundFlames->SetVariableVec4(TEXT("User.ViewEye"), FVector4(LocalEye, .25 * FovScale));
            }
        }
        GroundFlames->SetVariableFloat(TEXT("User.FieldAge"), EffectiveAge);
        GroundFlames->SetVariableFloat(TEXT("User.FieldDuration"), TotalDuration);
        GroundFlames->SetVariableFloat(TEXT("User.FuelLevel"), Fuel);
        GroundFlames->SetVariableFloat(TEXT("User.VisualFade"), Fade);
    }
    if (EmberLight)
    {
        const float Flicker = .92f + .08f * FMath::Sin(EffectiveAge * 13.f);
        EmberLight->SetIntensity(BaseLightIntensity * Fuel * Fade * Flicker);
    }
    if (BurnAudio && Remaining <= .05f)
    {
        BurnAudio->FadeOut(.35f, 0.f);
        BurnAudio = nullptr;
    }
}

void AFPSStaffFlameGround::TickAuthorityDamage(float Delta)
{
    if (!HasAuthority() || !bNetSetup || Age > NetDuration) return;
    TickAccum += Delta;
    if (TickAccum < TickInterval) return;
    TickAccum -= TickInterval;

    APawn* Caster = CasterPawn.Get();
    UWorld* World = GetWorld();
    if (!World || !IsValid(Caster) || !Caster->IsPlayerControlled()) return;
    TGuardValue<bool> ProcGuard(GPendantProcActive, true);
    const FVector Origin(NetOrigin);
    const FVector Normal = FVector(NetNormal).GetSafeNormal().IsNearlyZero() ? FVector::UpVector : FVector(NetNormal).GetSafeNormal();

    FCollisionObjectQueryParams Objects;
    Objects.AddObjectTypesToQuery(ECC_Pawn);
    Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
    Objects.AddObjectTypesToQuery(ECC_PhysicsBody);
    FCollisionQueryParams OverlapQuery(SCENE_QUERY_STAT(StaffFlameGroundOverlap), false, Caster);
    TArray<FOverlapResult> Overlaps;
    World->OverlapMultiByObjectType(Overlaps, Origin + Normal * 50.f, FQuat::Identity, Objects,
        FCollisionShape::MakeSphere(NetRadius + 160.f), OverlapQuery);

    TSet<AActor*> Seen;
    Seen.Add(Caster);
    for (const FOverlapResult& Entry : Overlaps)
    {
        AActor* Target = Entry.GetActor();
        if (!IsValid(Target) || Seen.Contains(Target)) continue;
        Seen.Add(Target);
        if (RangedAttackQuery::IsFriendlyUnit(Caster, Target)) continue;
        auto* Combat = Target->FindComponentByClass<UMonsterCombatComponent>();
        if (!Combat || Combat->IsDead()) continue;

        float BodyRadius = 0.f;
        const FVector Feet = FireMagic::GroundPoint(Target, &BodyRadius);
        const FVector Offset = Feet - Origin;
        const float Height = FVector::DotProduct(Offset, Normal);
        if (FMath::Abs(Height) > FireMagic::GroundBand || (Offset - Normal * Height).SizeSquared() > FMath::Square(NetRadius + BodyRadius))
            continue;
        FCollisionQueryParams SightQuery(SCENE_QUERY_STAT(StaffFlameGroundSight), false, Caster);
        SightQuery.AddIgnoredActor(Target);
        if (!MagicOcclusion::HasExposure(World, Target, Origin + Normal * 35.f, SightQuery, Caster))
            continue;

        const CombatFormulaRuntime::MagicHit Context{ 0.f, 0.f, MagicPenetration, MagicDamageBonus, nullptr, false };
        TGuardValue<const CombatFormulaRuntime::MagicHit*> MagicScope(CombatFormulaRuntime::ActiveMagicHit, &Context);
        const float Applied = Combat->ApplyHitWithReactionScale(0.f, [&]()
        {
            return UGameplayStatics::ApplyDamage(Target, TickDamage, Caster->GetController(), Caster, UFireMagicDamage::StaticClass());
        });
        if (Applied > 0.f)
            NotifySecondaryHitFeedback(Caster, Target, Applied, *Combat);
    }
}

void AFPSStaffFlameGround::Tick(float Delta)
{
    Super::Tick(Delta);
    Age += Delta;
    if (!bPresented && bNetSetup) TryPresent();
    UpdatePresentation(Delta);
    TickAuthorityDamage(Delta);
}

// ============================================================================
// ColdSteelStaffPendant — Authoritative Pendant Proc Entrypoints
// ============================================================================
namespace ColdSteelStaffPendant
{
void OnSpellHit(AActor* Caster, AActor* Target, float Applied,
    const UMonsterCombatComponent& Combat, bool bCritical, EStaffSpellElement Element)
{
    if (GPendantProcActive || Applied <= 0.f || !IsValid(Target)) return;
    APawn* Pawn = Cast<APawn>(Caster);
    if (!Pawn && Caster) Pawn = Caster->GetInstigator();
    if (!Pawn || !Pawn->HasAuthority() || !Pawn->IsPlayerControlled()) return;
    UWorld* World = Pawn->GetWorld();
    UGameInstance* GI = Pawn->GetGameInstance();
    if (!World || !GI) return;

    UColdSteelStatusModel* Model = ColdSteelAuthority::ForPawn(Pawn);
    if (!Model && Pawn->IsLocallyControlled())
        Model = GI->GetSubsystem<UColdSteelStatusModel>();
    if (!Model || Model->ActiveProductionTool()) return;

    const FColdSteelItem* Item = Model->Equipped();
    if (!Item || ColdSteelInventory::Text(*Item, TEXT("weaponType")) != TEXT("staff")) return;
    auto* E = GI->GetSubsystem<UColdSteelEnhancementSystem>();
    if (!E) return;

    auto Craft = [&](const TCHAR* Key, double Default = 0.) { return E->CraftEffect(*Item, Key, Default); };
    TGuardValue<bool> ProcGuard(GPendantProcActive, true);

    // 1. 冰魄吊坠：冰系对寒/冻目标挂封顶 2 层虚弱（5 s CD） + 全系挂 3 s 寒冷（2 s CD）
    if (!Combat.IsDead())
    {
        const double ChillSec = Craft(TEXT("pendantChillSeconds"));
        const int32 WeakMax = FMath::RoundToInt(Craft(TEXT("pendantIceWeaknessMaxStacks")));
        if (ChillSec > 0. || WeakMax > 0)
        {
            if (auto* TargetStatus = UCombatStatusFormula::GetOrAdd(Target))
            {
                const bool bChilledOrFrozen = TargetStatus->ChillCount() > 0 || TargetStatus->FrozenRemaining() > 0.f;
                if (Element == EStaffSpellElement::Ice && WeakMax > 0 && bChilledOrFrozen && TargetStatus->WeaknessCount() <= WeakMax)
                {
                    if (TargetStatus->TryConsumePendantWeaknessCooldown(Craft(TEXT("pendantIceWeaknessCooldown"), 5.)))
                        TargetStatus->AddCappedWeakness(1, WeakMax);
                }
                if (ChillSec > 0.)
                {
                    if (TargetStatus->TryConsumePendantChillCooldown(Craft(TEXT("pendantChillCooldown"), 2.)))
                        TargetStatus->AddChill(1, float(ChillSec), false);
                }
            }
        }
    }

    auto* CasterStatus = UCombatStatusFormula::GetOrAdd(Pawn);
    if (!CasterStatus) return;

    const float BaseMagicPen = float(E->Effect(*Item, TEXT("magicPenetrationPercent")) + E->CraftEffect(*Item, TEXT("magicPenetrationPercent")));
    const auto Rune = ColdSteelMelee::EquippedModifiers(Model);
    const float MagicDamageBonus = (1.f + float(Model->SetEffect(TEXT("magicDamage")))) * Rune.MagicDamage - 1.f;
    const float Matk = Model->Derived(TEXT("matk"));

    // 2. 爆鸣雷铃：暴击或触发破韧时引爆 3.0 m（电系 4.0 m）雷鸣爆震
    if ((bCritical || Combat.WasBrokenJustNow()) && Craft(TEXT("pendantThunderMatkRatio")) > 0.)
    {
        const bool bElec = (Element == EStaffSpellElement::Electric);
        const double Cd = bElec ? Craft(TEXT("pendantThunderElecCooldown"), 3.) : Craft(TEXT("pendantThunderCooldown"), 4.);
        if (CasterStatus->TryConsumePendantThunderCooldown(Cd))
        {
            const float Radius = float(bElec ? Craft(TEXT("pendantThunderElecRadius"), 400.) : Craft(TEXT("pendantThunderRadius"), 300.));
            const float Ratio = float(bElec ? Craft(TEXT("pendantThunderElecMatkRatio"), .5) : Craft(TEXT("pendantThunderMatkRatio"), .3));
            const float Toughness = float(bElec ? Craft(TEXT("pendantThunderElecToughness"), 75.) : Craft(TEXT("pendantThunderToughness"), 45.));
            const float StunSec = bElec ? float(Craft(TEXT("pendantThunderElecStun"), .25)) : 0.f;
            const float RawDmg = FMath::Max(1.f, FMath::FloorToFloat(Matk * Ratio));
            const FVector Center = Target->GetActorLocation();

            FCollisionObjectQueryParams Objects;
            Objects.AddObjectTypesToQuery(ECC_Pawn);
            Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
            Objects.AddObjectTypesToQuery(ECC_PhysicsBody);
            FCollisionQueryParams Query(SCENE_QUERY_STAT(StaffThunderBellBurst), false, Pawn);
            TArray<FOverlapResult> Overlaps;
            World->OverlapMultiByObjectType(Overlaps, Center, FQuat::Identity, Objects, FCollisionShape::MakeSphere(Radius), Query);
            TSet<AActor*> Seen;
            Seen.Add(Pawn);
            for (const FOverlapResult& O : Overlaps)
            {
                AActor* Cand = O.GetActor();
                if (!IsValid(Cand) || Seen.Contains(Cand)) continue;
                Seen.Add(Cand);
                if (RangedAttackQuery::IsFriendlyUnit(Pawn, Cand)) continue;
                auto* CandCombat = Cand->FindComponentByClass<UMonsterCombatComponent>();
                if (!CandCombat || CandCombat->IsDead()) continue;
                FHitResult WallBlock;
                if (Cand != Target && FireMagic::TraceSurface(Pawn, Center + FVector(0.f, 0.f, 24.f), Cand->GetActorLocation() + FVector(0.f, 0.f, 40.f), WallBlock, true))
                    continue;
                const CombatFormulaRuntime::MagicHit Context{ 0.f, 0.f, BaseMagicPen, MagicDamageBonus, nullptr, false };
                TGuardValue<const CombatFormulaRuntime::MagicHit*> MagicScope(CombatFormulaRuntime::ActiveMagicHit, &Context);
                const float BurstApplied = CandCombat->ApplyHitWithToughnessScale(1.f, [&]()
                {
                    return UGameplayStatics::ApplyDamage(Cand, RawDmg, Pawn->GetController(), Pawn, ULightningDamage::StaticClass());
                }, Toughness);
                if (BurstApplied > 0.f)
                {
                    NotifySecondaryHitFeedback(Pawn, Cand, BurstApplied, *CandCombat);
                    if (bElec && !CandCombat->IsDead())
                    {
                        if (auto* CandStatus = UCombatStatusFormula::GetOrAdd(Cand))
                        {
                            if (StunSec > 0.f) CandStatus->AddStun(StunSec);
                            CandStatus->AddElectrified(1, 5.f, 5, .03f);
                        }
                    }
                }
            }

            FActorSpawnParameters SpawnParams;
            SpawnParams.Owner = Pawn;
            SpawnParams.Instigator = Pawn;
            SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
            if (auto* BurstFX = World->SpawnActor<AFPSStaffThunderBurstFX>(Center, FRotator::ZeroRotator, SpawnParams))
                BurstFX->Setup(Center, Radius, bElec);
        }
    }

    // 3. 烈焰吊坠：全系命中在目标脚下生成炽焰地面（5 s / 火系 8 s 且炽焰地面独享 +20% 魔法穿透）
    if (const double GroundRatio = Craft(TEXT("pendantFlameGroundMatkRatio")); GroundRatio > 0.)
    {
        if (CasterStatus->TryConsumePendantFlameGroundCooldown(Craft(TEXT("pendantFlameGroundCooldown"), 3.)))
        {
            const bool bFire = (Element == EStaffSpellElement::Fire);
            const float Radius = float(Craft(TEXT("pendantFlameGroundRadius"), 220.));
            const float Duration = float(Craft(TEXT("pendantFlameGroundDuration"), 5.))
                + (bFire ? float(Craft(TEXT("pendantFlameGroundFireBonusDuration"), 3.)) : 0.f);
            const float TickSec = FMath::Max(.2f, float(Craft(TEXT("pendantFlameGroundTickSeconds"), .5)));
            const float GroundPen = BaseMagicPen + (bFire ? float(Craft(TEXT("pendantFlameGroundFirePenetration"), .2)) : 0.f);
            const float StaffDmgScale = float(FMath::Max(0., 1. + Craft(TEXT("magicDamagePercent")) + Craft(TEXT("fireDamagePercent"))))
                * float(1. + double(CasterStatus->ChainSpellStacks()) * Craft(TEXT("chainSpellDamagePercent")));
            const float TickDmg = FMath::Max(1.f, FMath::FloorToFloat(Matk * float(GroundRatio) * StaffDmgScale));
            const int32 MaxActive = FMath::Clamp(FMath::RoundToInt(Craft(TEXT("pendantFlameGroundMaxActive"), 3.)), 1, 6);

            FVector GroundPos = FireMagic::GroundPoint(Target);
            FVector GroundNorm = FVector::UpVector;
            FHitResult FloorHit;
            if (BlizzardEnvironment::Floor(Pawn, Target->GetActorLocation(), 120.f, 360.f, FloorHit))
            {
                GroundPos = FloorHit.ImpactPoint;
                GroundNorm = FloorHit.ImpactNormal.GetSafeNormal();
            }

            AFPSStaffFlameGround::EnforceActiveCap(Pawn, MaxActive);
            FActorSpawnParameters SpawnParams;
            SpawnParams.Owner = Pawn;
            SpawnParams.Instigator = Pawn;
            SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
            if (auto* Ground = World->SpawnActor<AFPSStaffFlameGround>(GroundPos, FRotator::ZeroRotator, SpawnParams))
                Ground->SetupServer(Pawn, GroundPos, GroundNorm, Radius, Duration, TickSec, TickDmg, GroundPen, MagicDamageBonus, bFire);
        }
    }
}

void OnSpellReleased(UColdSteelStatusModel* Model, AFPSGAMECharacter* Pawn,
    const FColdSteelItem& Staff, FName SkillId)
{
    if (!Model || !Pawn || !Pawn->HasAuthority()) return;
    UGameInstance* GI = Pawn->GetGameInstance();
    if (!GI) return;
    auto* E = GI->GetSubsystem<UColdSteelEnhancementSystem>();
    if (!E) return;
    auto* Status = UCombatStatusFormula::GetOrAdd(Pawn);
    if (!Status) return;

    auto Craft = [&](const TCHAR* Key, double Default = 0.) { return E->CraftEffect(Staff, Key, Default); };
    const bool bLight = (SkillId == TEXT("holyLight") || SkillId == TEXT("sanctuaryDomain"));

    // 净厄藤坠 ①：施法回体 15 点（3 s 冷却，兼容单机与联机客端同步）
    if (const double StamRestore = Craft(TEXT("pendantCastStaminaRestore")); StamRestore > 0.)
    {
        if (Status->TryConsumePendantStaminaCooldown(Craft(TEXT("pendantCastStaminaCooldown"), 3.)))
        {
            const double Total = Model->RefundOathStamina(float(StamRestore));
            if (!Pawn->IsLocallyControlled())
            {
                if (auto* PS = Pawn->GetPlayerState<AColdSteelPlayerState>()) PS->MarkGuestProfileDirty();
                if (auto* Haste = Pawn->FindComponentByClass<UFPSLightningHasteComponent>())
                    Haste->ClientStaminaRefund(Total);
            }
        }
    }

    // 净厄藤坠 ②：施法自动净化自身 1 项负面状态（10 s / 光系 6 s 冷却；仅实际驱散时计冷却；光系成功净化回 4% 最大生命）
    if (const double BaseCleanseCd = Craft(TEXT("pendantSelfCleanseCooldown")); BaseCleanseCd > 0.)
    {
        const double CleanseCd = bLight ? Craft(TEXT("pendantLightSelfCleanseCooldown"), 6.) : BaseCleanseCd;
        if (Status->CanPendantSelfCleanse(CleanseCd) && Status->CleanseDebuffs(1) > 0)
        {
            Status->MarkPendantSelfCleansed();
            if (bLight)
            {
                const double HealPct = Craft(TEXT("pendantLightCleanseHealPercent"), .04);
                if (HealPct > 0.)
                {
                    const auto* Health = Pawn->FindComponentByClass<UFPSCombatHealthComponent>();
                    const float MaxHp = Health ? Health->MaxHealth : float(Model->Derived(TEXT("maxHp")));
                    const float HealAmt = FMath::Max(1.f, FMath::FloorToFloat(MaxHp * float(HealPct)));
                    Model->RestoreMagicCrystalResources(Pawn, HealAmt, 0.f);
                }
            }
        }
    }
}

void OnAllyHealed(AActor* Caster, AActor* Target)
{
    APawn* Pawn = Cast<APawn>(Caster);
    if (!Pawn && Caster) Pawn = Caster->GetInstigator();
    if (!Pawn || !Pawn->HasAuthority() || !Pawn->IsPlayerControlled() || !IsValid(Target) || Target == Pawn) return;
    UGameInstance* GI = Pawn->GetGameInstance();
    if (!GI) return;

    UColdSteelStatusModel* Model = ColdSteelAuthority::ForPawn(Pawn);
    if (!Model && Pawn->IsLocallyControlled())
        Model = GI->GetSubsystem<UColdSteelStatusModel>();
    if (!Model || Model->ActiveProductionTool()) return;

    const FColdSteelItem* Item = Model->Equipped();
    if (!Item || ColdSteelInventory::Text(*Item, TEXT("weaponType")) != TEXT("staff")) return;
    auto* E = GI->GetSubsystem<UColdSteelEnhancementSystem>();
    if (!E) return;

    const double AllyCd = E->CraftEffect(*Item, TEXT("pendantAllyCleanseCooldown"));
    if (AllyCd <= 0.) return;

    auto* TargetStatus = Target->FindComponentByClass<UCombatStatusFormula>();
    if (!TargetStatus || !TargetStatus->CanPendantAllyCleanse(AllyCd)) return;
    if (TargetStatus->CleanseDebuffs(1) > 0)
        TargetStatus->MarkPendantAllyCleansed();
}
}
