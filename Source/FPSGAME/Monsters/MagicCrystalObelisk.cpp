#include "MagicCrystalObelisk.h"

#include "MonsterCombatComponent.h"
#include "ObeliskResearcher.h"
#include "PavelCrystalNovaFX.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "MonsterSpellAim.h"
#include "MonsterTargeting.h"
#include "../Skills/MagicOcclusion.h"
#include "NavigationSystem.h"
#include "Kismet/GameplayStatics.h"
#include "AIController.h"
#include "Animation/AnimSequence.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Materials/MaterialInterface.h"
#include "GameFramework/GameStateBase.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "../Multiplayer/FPSStatusReplicationComponent.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "Components/CapsuleComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/DamageEvents.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/Controller.h"
#include "GameFramework/DamageType.h"
#include "Net/UnrealNetwork.h"

namespace Obelisk
{
    constexpr float HalfHeight = 360.f;
    // Same frame as SM_MCO_Iris. Leave the low-opacity outer fade and
    // basalt rim out of the hit ellipse. Base applies the 2x model scale.
    const FVector EyeCentre(13,0,240);
    constexpr double IrisHalfWidth = 26.;
    constexpr double IrisHalfHeight = 33.;
    constexpr float Afterglow = 210.f;
    constexpr float Afterglow = 210.f;
    constexpr float CollapseDuration = 4.65f;
    constexpr float Charge = 1.5f;
    constexpr float RiseSeconds = 1.5f;
    constexpr float DropSeconds = .18f;
    constexpr float ImpactAt = RiseSeconds + DropSeconds;
    const FName ChargeParam(TEXT("SlamCharge"));
    constexpr TCHAR ShockSurface[] = TEXT("/Game/Monsters/MineZombies/MagicCrystalObelisk/ShockRingV7/Materials/M_MCO_ShockSapphire.M_MCO_ShockSapphire");
    constexpr TCHAR ImpactSound[] = TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Audio/S_CrystalResearcher_ResonancePulse.S_CrystalResearcher_ResonancePulse");
    constexpr TCHAR SpellAtten[] = TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/Audio/ATT_Anna_CrystalSpell_3D.ATT_Anna_CrystalSpell_3D");
    constexpr float BeamSeconds = 5.f;
    constexpr float Interval = .5f;
    constexpr float Radius = 44.f;
    constexpr int32 Threads = 76;
    constexpr TCHAR Emerge[] = TEXT("/Game/Monsters/MineZombies/MagicCrystalObelisk/CombatV5/Animations/A_MCO_ResearcherEmerge.A_MCO_ResearcherEmerge");
    constexpr TCHAR Line[] = TEXT("/Game/Monsters/ScorchedFireMage/Meshes/SM_Pavel_EnergyLine.SM_Pavel_EnergyLine");
    constexpr TCHAR LineMat[] = TEXT("/Game/Monsters/ScorchedFireMage/Materials/M_Pavel_LeftPunchLine.M_Pavel_LeftPunchLine");
    constexpr TCHAR BeamMat[] = TEXT("/Game/Monsters/MineZombies/MagicCrystalObelisk/LanceV6/Materials/M_MCO_VortexLance.M_MCO_VortexLance");
    constexpr TCHAR FocusMat[] = TEXT("/Game/Monsters/MineZombies/MagicCrystalObelisk/LanceV6/Materials/M_MCO_EyeFlare.M_MCO_EyeFlare");
    constexpr TCHAR Cylinder[] = TEXT("/Engine/BasicShapes/Cylinder.Cylinder");
    constexpr TCHAR Sphere[] = TEXT("/Engine/BasicShapes/Sphere.Sphere");
    struct FPart { const TCHAR* Name; int32 Sort; };
    constexpr FPart Model[] = {
        {TEXT("Foot"),0}, {TEXT("Body"),0}, {TEXT("CrystalWindow"),0},
        {TEXT("Iris"),3}, {TEXT("Drift"),0}
    };

    FSoftObjectPath MeshPath(const FPart& Part)
    {
        return FSoftObjectPath(FString::Printf(
            TEXT("/Game/Monsters/MineZombies/MagicCrystalObelisk/CombatV5/Meshes/SM_MCO_%s.SM_MCO_%s"), Part.Name, Part.Name));
    }
}

void AObeliskResearcher::PostInitializeComponents()
{
    Super::PostInitializeComponents();
    if (GetWorld() && GetWorld()->IsGameWorld())
    {
        EmergeClip = Cast<UAnimSequence>(FSoftObjectPath(Obelisk::Emerge).ResolveObject());
        // A late client may receive the minion before its owner's async request.
        if (!EmergeClip) EmergeClip = LoadObject<UAnimSequence>(nullptr,Obelisk::Emerge);
    }
}

AMagicCrystalObelisk::AMagicCrystalObelisk()
{
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.bStartWithTickEnabled = true;
    SetNetUpdateFrequency(25.f);
    SetMinNetUpdateFrequency(5.f);
    bReplicates = true;
    SetReplicateMovement(false);
    SetNetCullDistanceSquared(FMath::Square(8500.f));
    AutoPossessAI = EAutoPossessAI::PlacedInWorldOrSpawned;
    AIControllerClass = AAIController::StaticClass();
    bUseControllerRotationYaw = false;
    Tags.AddUnique(TEXT("MagicCrystalObelisk"));
    Tags.AddUnique(TEXT("Boss"));
    Tags.AddUnique(TEXT("KnockdownImmune"));

    GetCapsuleComponent()->InitCapsuleSize(110.f, Obelisk::HalfHeight);
    GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
    GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
    GetMesh()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    GetMesh()->SetVisibility(false);
    GetCharacterMovement()->DefaultLandMovementMode = MOVE_None;
    GetCharacterMovement()->DefaultWaterMovementMode = MOVE_None;
    GetCharacterMovement()->GravityScale = 0.f;
    GetCharacterMovement()->MaxWalkSpeed = 0.f;
    GetCharacterMovement()->bEnablePhysicsInteraction = false;
    Combat = CreateDefaultSubobject<UMonsterCombatComponent>(TEXT("Combat"));
    CreateDefaultSubobject<UCombatStatusFormula>(TEXT("CombatStatus"));
    CreateDefaultSubobject<UFPSStatusReplicationComponent>(TEXT("NetworkCombatStatus"));

    Base = CreateDefaultSubobject<USceneComponent>(TEXT("ObeliskBase"));
    Base->SetupAttachment(RootComponent);
    Base->SetRelativeLocation(FVector(0,0,-Obelisk::HalfHeight));
    Base->SetRelativeScale3D(FVector(2.));
    Crystal = CreateDefaultSubobject<USceneComponent>(TEXT("FloatingCrystal"));
    Crystal->SetupAttachment(Base);
    Debris = CreateDefaultSubobject<USceneComponent>(TEXT("FloatingDebris"));
    Debris->SetupAttachment(Crystal);
    for (const auto& Part : Obelisk::Model)
    {
        auto* Piece = CreateDefaultSubobject<UStaticMeshComponent>(FName(Part.Name));
        Piece->SetupAttachment(Piece->GetFName() == TEXT("Foot") ? Base.Get() :
            (Piece->GetFName() == TEXT("Drift") ? Debris.Get() : Crystal.Get()));
        Piece->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Piece->SetGenerateOverlapEvents(false);
        Piece->SetCanEverAffectNavigation(false);
        Piece->SetTranslucentSortPriority(Part.Sort);
        Piece->SetCastShadow(Part.Sort == 0);
        Piece->bReceivesDecals = false;
        if (Piece->GetFName()!=TEXT("Foot"))
        {
            // Do not update a moving distance field on every hover step.
            Piece->bAffectDistanceFieldLighting = false;
            if (Part.Sort>0 || Piece->GetFName()==TEXT("Drift"))
            {
                Piece->SetVisibleInRayTracing(false);
                Piece->SetCullDistance(6500.f);
            }
        }
        Parts.Add(Piece);
    }

    Filaments = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("PavelFilaments"));
    Beam = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("AzureLance"));
    Flare = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("EyeCharge"));
    ContactGlow = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("LanceContact"));
    auto InitFX = [this](UStaticMeshComponent* FX)
    {
        FX->SetupAttachment(RootComponent);
        FX->SetAbsolute(true,true,true);
        FX->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        FX->SetGenerateOverlapEvents(false);
        FX->SetCanEverAffectNavigation(false);
        FX->SetCastShadow(false);
        FX->SetVisibleInRayTracing(false);
        FX->bAffectDistanceFieldLighting = false;
        FX->bAffectDynamicIndirectLighting = false;
        FX->SetCullDistance(8500.f);
        FX->SetTranslucentSortPriority(5);
        FX->bReceivesDecals = false;
        FX->SetVisibility(false);
    };
    InitFX(Filaments);
    InitFX(Beam);
    InitFX(Flare);
    InitFX(ContactGlow);
    EyeGlow = CreateDefaultSubobject<UPointLightComponent>(TEXT("EyeGlow"));
    EyeGlow->SetupAttachment(Crystal);
    EyeGlow->SetRelativeLocation(FVector(43,0,240));
    EyeGlow->SetLightColor(FLinearColor(.11f,.48f,1.f));
    EyeGlow->SetIntensity(Obelisk::Afterglow);
    EyeGlow->SetAttenuationRadius(208.f);
    EyeGlow->SetCastShadows(false);
    EyeGlow->SetCastVolumetricShadow(false);
    EyeGlow->SetVolumetricScatteringIntensity(0.f);
    EyeGlow->MaxDrawDistance = 5200.f;
    EyeGlow->MaxDistanceFadeRange = 780.f;
}

void AMagicCrystalObelisk::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
    ABlueCrystalResearcher::GatherAssetPaths(Out,bIncludeVisuals);
    Out.AddUnique(FSoftObjectPath(Obelisk::Emerge));
    if (!bIncludeVisuals) return;
    UPavelCrystalNovaFX::GatherAssetPaths(Out);
    GatherGateAssets(Out);
    GatherAttackAudio(Out);
    GatherDeathAssets(Out);
    for (const TCHAR* Path : {Obelisk::ShockSurface,Obelisk::ImpactSound,Obelisk::SpellAtten})
        Out.AddUnique(FSoftObjectPath(Path));
    for (const auto& Part : Obelisk::Model) Out.AddUnique(Obelisk::MeshPath(Part));
    for (const TCHAR* Path : {Obelisk::Line, Obelisk::LineMat, Obelisk::BeamMat, Obelisk::FocusMat, Obelisk::Cylinder, Obelisk::Sphere,
        TEXT("/Engine/BasicShapes/Plane.Plane"),
        TEXT("/Game/Monsters/ForemanZombie/VFX/M_ForemanSummonBlackSmoke.M_ForemanSummonBlackSmoke"),
        TEXT("/Game/Monsters/ForemanZombie/VFX/M_ForemanSummonFissure.M_ForemanSummonFissure")})
        Out.AddUnique(FSoftObjectPath(Path));
}

void AMagicCrystalObelisk::BindMeshes()
{
    if (GetNetMode() != NM_DedicatedServer) for (int32 I = 0; I < Parts.Num(); ++I)
    {
        const FSoftObjectPath Path = Obelisk::MeshPath(Obelisk::Model[I]);
        if (auto* PartMesh = Cast<UStaticMesh>(Path.ResolveObject())) Parts[I]->SetStaticMesh(PartMesh);
        else UE_LOG(LogTemp, Warning, TEXT("MagicCrystalObelisk missing %s"), *Path.ToString());
    }
    if (GetNetMode() != NM_DedicatedServer)
    {
        if (auto* Surface = Cast<UMaterialInterface>(FSoftObjectPath(Obelisk::ShockSurface).ResolveObject()))
        {
            // A single per-boss material drives all and only the deep sapphire slots.
            ShockMaterial = UMaterialInstanceDynamic::Create(Surface,this);
            static const FName Navy(TEXT("M_MCO_DeepNavy"));
            for (UStaticMeshComponent* Part : Parts)
                for (int32 Slot=0; Slot<Part->GetNumMaterials(); ++Slot)
                    if (auto* Original = Part->GetMaterial(Slot); Original && Original->GetFName()==Navy)
                        Part->SetMaterial(Slot,ShockMaterial);
        }
        auto GetMeshAsset = [](const TCHAR* Path) { return Cast<UStaticMesh>(FSoftObjectPath(Path).ResolveObject()); };
        auto* Luminous = Cast<UMaterialInterface>(FSoftObjectPath(Obelisk::BeamMat).ResolveObject());
        Filaments->SetStaticMesh(GetMeshAsset(Obelisk::Line));
        Filaments->SetMaterial(0, Cast<UMaterialInterface>(FSoftObjectPath(Obelisk::LineMat).ResolveObject()));
        FilamentPoses.Init(FTransform(FQuat::Identity,FVector::ZeroVector,FVector::ZeroVector),Obelisk::Threads);
        Filaments->AddInstances(FilamentPoses,false,false,false);
        Beam->SetStaticMesh(GetMeshAsset(Obelisk::Cylinder));
        Flare->SetStaticMesh(GetMeshAsset(Obelisk::Sphere));
        ContactGlow->SetStaticMesh(GetMeshAsset(Obelisk::Sphere));
        Beam->SetMaterial(0,Luminous);
        auto* Orb = Cast<UMaterialInterface>(FSoftObjectPath(Obelisk::FocusMat).ResolveObject());
        Flare->SetMaterial(0,Orb);
        ContactGlow->SetMaterial(0,Orb);
        BuildGateWalls();
        BindAttackAudio();
        BuildDeathShatter();
    }
    // The handle also keeps the summoned pair's shared animations resident.
    bLoaded = true;
}

void AMagicCrystalObelisk::OnConstruction(const FTransform& Transform)
{
    Super::OnConstruction(Transform);
#if WITH_EDITOR
    if (GetWorld() && !GetWorld()->IsGameWorld())
    {
        for (int32 I = 0; I < Parts.Num(); ++I)
            Parts[I]->SetStaticMesh(Cast<UStaticMesh>(Obelisk::MeshPath(Obelisk::Model[I]).TryLoad()));
    }
#endif
}

void AMagicCrystalObelisk::BeginPlay()
{
    if (HasAuthority())
    {
        MaxHealth = FMath::Max(1.f, MaxHealth * float(MonsterCoreStats::HealthMultiplier()));
        Health = MaxHealth;
    }
    Super::BeginPlay();
    GetCharacterMovement()->DisableMovement();
    GetCharacterMovement()->SetComponentTickEnabled(false);
    if (GetNetMode()==NM_DedicatedServer) EyeGlow->SetVisibility(false);
    if (IsDead())
    {
        SetActorEnableCollision(false);
        if (CollapseAt<0. || Clock()-CollapseAt>=Obelisk::CollapseDuration)
        {
            Base->SetVisibility(false,true);
            SetActorTickEnabled(false);
            return;
        }
    }
    if (HasAuthority())
    {
        NextAction = Clock() + 1.;
        Combat->RegisterInterruptHandler([this](float Time){ Interrupt(Time); });
    }
    TArray<FSoftObjectPath> Paths;
    GatherAssetPaths(Paths, GetNetMode() != NM_DedicatedServer);
    VisualLoad = UAssetManager::GetStreamableManager().RequestAsyncLoad(
        Paths, FStreamableDelegate::CreateUObject(this, &ThisClass::BindMeshes));
}

void AMagicCrystalObelisk::EndPlay(const EEndPlayReason::Type Reason)
{
    StopAttackAudio(false);
    if (HasAuthority() && Reason == EEndPlayReason::Destroyed) ReleaseSummons();
    if (VisualLoad) VisualLoad->CancelHandle();
    VisualLoad.Reset();
    Super::EndPlay(Reason);
}

FVector AMagicCrystalObelisk::GetEyeLocation() const
{
    return Crystal->GetComponentTransform().TransformPosition(Obelisk::EyeCentre);
}

bool AMagicCrystalObelisk::IsWeakpointHit(const FHitResult& Hit) const
{
    if (IsDead() || !Crystal || Hit.GetActor()!=this || !Hit.bBlockingHit || Hit.bStartPenetrating ||
        Hit.TraceStart.Equals(Hit.TraceEnd)) return false;
    // The gameplay capsule is wider than the recessed eye. A server-accepted
    // remote contact may have no component. Never trust a client bone or
    // add a second, overlapping collision body to the projectile path.
    if (Hit.GetComponent() && Hit.GetComponent()!=GetCapsuleComponent()) return false;
    const FTransform& Frame=Crystal->GetComponentTransform();
    const FVector P=Frame.InverseTransformPosition(Hit.ImpactPoint)-Obelisk::EyeCentre;
    const FVector Start=Frame.InverseTransformPosition(Hit.TraceStart)-Obelisk::EyeCentre;
    const FVector Direction=(P-Start).GetSafeNormal();
    if (Start.X<=0. || Direction.X>=-.25 || P.X < -1.) return false;
    // Project the incoming ray from the capsule surface to the iris plane.
    // Both hover and slam motion are evaluated on the authority, even on DS.
    const FVector OnEye=P-Direction*(P.X/Direction.X);
    return FMath::Square(OnEye.Y/Obelisk::IrisHalfWidth)+
           FMath::Square(OnEye.Z/Obelisk::IrisHalfHeight)<=1.;
}

void AMagicCrystalObelisk::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AMagicCrystalObelisk, MaxHealth);
    DOREPLIFETIME(AMagicCrystalObelisk, Health);
    DOREPLIFETIME(AMagicCrystalObelisk, CollapseAt);
    DOREPLIFETIME(AMagicCrystalObelisk, CastState);
}

float AMagicCrystalObelisk::TakeDamage(float Damage, const FDamageEvent& Event, AController* InstigatorCtrl, AActor* Causer)
{
    if (!HasAuthority() || IsDead() || !CanBeDamaged() || Damage <= 0.f) return 0.f;
    APawn* Attacker = InstigatorCtrl ? InstigatorCtrl->GetPawn().Get() : Cast<APawn>(Causer);
    const AActor* Source = Attacker ? Attacker : Causer;
    if (Source && Source->FindComponentByClass<UMonsterCombatComponent>() && !Source->ActorHasTag(TEXT("Friendly"))) return 0.f;
    const float Effective = UDevelopmentTuningSubsystem::ShouldOneHitKill(this, InstigatorCtrl, Causer)
        ? Health : CombatFormulaRuntime::MitigateMonster(this, Damage,
            Event.DamageTypeClass ? Event.DamageTypeClass->GetDefaultObject<UDamageType>() : nullptr, Causer);
    if (Effective <= 0.f) return 0.f;
    const float Previous = Health;
    Health = FMath::Max(0.f, Previous - Effective);
    const float Applied = Previous - Health;
    if (IsDead()) CollapseAt = Clock();
    OnRep_Health(Previous);
    if (IsDead())
    {
        StopCast(Clock(),0.f);
        ReleaseSummons();
        ColdSteelSkills::NotifyKillByOwner(GetGameInstance(), InstigatorCtrl, this);
        SetLifeSpan(Obelisk::CollapseDuration + .3f);
    }
    else Combat->ReceiveHit(Applied, Attacker, MonsterToughness::FormOf(Event.DamageTypeClass));
    ForceNetUpdate();
    return Applied;
}

void AMagicCrystalObelisk::OnRep_Health(float PreviousHealth)
{
    if (IsDead()) { SetActorEnableCollision(false); HideCast(); }
    if (GetNetMode() == NM_DedicatedServer || (!IsDead() && (Health >= PreviousHealth || Health >= MaxHealth))) return;
    ReactionTime = 0.f;
    SetActorTickEnabled(true);
}

double AMagicCrystalObelisk::Clock() const
{
    const auto* State = GetWorld()->GetGameState();
    return State ? State->GetServerWorldTimeSeconds() : GetWorld()->GetTimeSeconds();
}

void AMagicCrystalObelisk::UpdateFloat(double Now, float Dt)
{
    const float T = float(FMath::Fmod(Now, 120.0) * (2.0 * UE_PI / 120.0));
    VisualYaw = HasAuthority() ? CastState.Yaw :
        FMath::FixedTurn(VisualYaw, CastState.Yaw, 270.f * Dt);
    float Z = 6.2f*FMath::Sin(29*T)+1.3f*FMath::Sin(51*T);
    float Drift = 4.2f*FMath::Sin(45*T+1.1f);
    if (CastState.Spell == EObeliskSpell::ShockRing)
    {
        const float Age = FMath::Max(0.f,float(Now-CastState.Start));
        // Crystal is parented to the 2x base. Its lowest vertex is 44.7 local
        // centimetres above the origin and the centre of the shelf is at 13 cm.
        const float Top = .5f*CastState.LiftCM;
        constexpr float Strike = -31.7f;
        if (Age<Obelisk::RiseSeconds)
        {
            Z = FMath::Lerp(Z,Top,FMath::SmoothStep(0.f,Obelisk::RiseSeconds,Age));
        }
        else if (Age<Obelisk::ImpactAt)
        {
            const float Drop = (Age-Obelisk::RiseSeconds)/Obelisk::DropSeconds;
            Z = FMath::Lerp(Top,Strike,Drop*Drop);
        }
        else
        {
            const float Since = Age-Obelisk::ImpactAt;
            const float Bounce = FMath::SmoothStep(.065f,.39f,Since);
            const float Settle = FMath::SmoothStep(.39f,.88f,Since);
            Z = FMath::Lerp(FMath::Lerp(Strike,FMath::Min(Top,7.f),Bounce),Z,Settle);
            Drift += 12.f*FMath::Sin(UE_PI*FMath::Clamp(Since/.52f,0.f,1.f));
        }
        // The loose chips trail the rise and kick upwards instead of going through the floor.
        Drift -= Z*(Z<0.f ? .88f : .26f);
    }
    else
    {
        // Smoothly rejoin idle if a break interrupted the lift.
        Z = FMath::FInterpConstantTo(float(Crystal->GetRelativeLocation().Z),Z,Dt,245.f);
    }
    Crystal->SetRelativeLocationAndRotation(FVector(0,0,Z),FRotator(0,VisualYaw,0));
    Debris->SetRelativeLocationAndRotation(FVector(1.6*FMath::Sin(35*T),2.2*FMath::Cos(31*T),Drift),
        FRotator(0,6.f*FMath::Sin(23*T),0));
}

void AMagicCrystalObelisk::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    ReactionTime += DeltaSeconds;
    const double Now = Clock();
    if (!IsDead())
    {
        UpdateFloat(Now, DeltaSeconds);
        if (HasAuthority() && bLoaded) AdvanceCast(Now, DeltaSeconds);
        if (IsDead() || GetNetMode() == NM_DedicatedServer || !bLoaded) return;
        PresentCast(Now);
        return;
    }
    if (GetNetMode()==NM_DedicatedServer)
    {
        SetActorTickEnabled(false);
        return;
    }
    const float DeathAge = CollapseAt>=0. ? float(Now-CollapseAt) : ReactionTime;
    if (DeathAge >= Obelisk::CollapseDuration)
    {
        Base->SetVisibility(false,true);
        UpdateDeathShatter(Obelisk::CollapseDuration, DeltaSeconds);
        SetActorTickEnabled(false);
        return;
    }
    UpdateDeathShatter(FMath::Max(0.f, DeathAge), DeltaSeconds);
}

// The server owns targeting, spell transitions, hit cadence, cover and spawn placement.
// Replicas consume a single timed cast and its clipped end point.
bool AMagicCrystalObelisk::IsControlled() const
{
    return Combat->bStunned || Clock() < InterruptedUntil;
}

FVector AMagicCrystalObelisk::TraceMagicPath(const FVector& From, const FVector& To) const
{
    FCollisionQueryParams Query(SCENE_QUERY_STAT(ObeliskMagicSight),true,this);
    // Bodies are resolved once per pulse below. A summoned ally must never shield its caster.
    for (int32 Pass=0; Pass<24; ++Pass)
    {
        FHitResult Block;
        if (!MagicOcclusion::TraceBlocker(GetWorld(),From,To,Query,Block,this)) return To;
        if (!Cast<APawn>(Block.GetActor())) return Block.ImpactPoint;
        Query.AddIgnoredActor(Block.GetActor());
    }
    return From;
}

APawn* AMagicCrystalObelisk::FindOpponent() const
{
    const FVector Eye = GetEyeLocation();
    TArray<APawn*> Candidates;
    MonsterTargeting::GatherAreaOpponents(GetWorld(),Eye,AttackRange,Candidates);
    APawn* Best = nullptr;
    double BestDistance = FMath::Square(double(AttackRange));
    for (APawn* Candidate : Candidates)
    {
        if (!MonsterTargeting::IsLivingOpponent(Candidate)) continue;
        const FVector Point = MonsterTargeting::ContactBody(Candidate)->GetActorLocation();
        const double D = FVector::DistSquared(Point,Eye);
        if (D < BestDistance && TraceMagicPath(Eye,Point).Equals(Point,1.))
        {
            Best = Candidate;
            BestDistance = D;
        }
    }
    return Best;
}

bool AMagicCrystalObelisk::CanAttackTarget(APawn* Victim) const
{
    if (!bLoaded || IsDead() || IsCasting() || IsControlled() || Clock()<NextAction
        || !MonsterTargeting::IsLivingOpponent(Victim)) return false;
    const FVector Eye = GetEyeLocation();
    const FVector Point = MonsterTargeting::ContactBody(Victim)->GetActorLocation();
    return FVector::DistSquared(Eye,Point)<=FMath::Square(AttackRange) && TraceMagicPath(Eye,Point).Equals(Point,1.);
}

bool AMagicCrystalObelisk::TryStartAttack(APawn* Victim)
{
    if (!HasAuthority() || !CanAttackTarget(Victim)) return false;
    Researchers.RemoveAll([](const TWeakObjectPtr<AObeliskResearcher>& Minion)
    {
        return !Minion.IsValid() || Minion->Combat->IsDead();
    });
    Focus = Victim;
    const double Now = Clock();
    CastState.Spell = NextSpell;
    if (NextSpell==EObeliskSpell::Summon && (!Researchers.IsEmpty() || Now<NextSummon))
        CastState.Spell = EObeliskSpell::ShockRing;
    CastState.LiftCM = CastState.Spell==EObeliskSpell::ShockRing ? AvailableLiftCM() : 0;
    ++CastState.Serial;
    CastState.Start = Now;
    if (CastState.Spell==EObeliskSpell::RotatingGate) StartGate(Victim);
    CastState.bEmitting = false;
    CastState.End = GetEyeLocation();
    Aim = FVector::ZeroVector;
    Pulses = 0;
    ForceNetUpdate();
    return true;
}

void AMagicCrystalObelisk::StopCast(double Now, float Recovery)
{
    Focus.Reset();
    CastState.Spell = EObeliskSpell::Idle;
    CastState.bEmitting = false;
    WavePending.Reset();
    GateContacts.Reset();
    NextAction = Now + Recovery;
    HideCast();
    ForceNetUpdate();
}

void AMagicCrystalObelisk::Interrupt(float Seconds)
{
    if (!HasAuthority() || IsDead()) return;
    const double Now = Clock();
    InterruptedUntil = FMath::Max(InterruptedUntil,Now+Seconds);
    // A launched wave travels independently of a subsequent stagger.
    if (CastState.Spell==EObeliskSpell::ShockRing && CastState.bEmitting) return;
    if (IsCasting()) StopCast(Now,Seconds+.75f);
}

void AMagicCrystalObelisk::AdvanceCast(double Now, float Dt)
{
    if (CastState.Spell==EObeliskSpell::ShockRing && CastState.bEmitting)
    {
        AdvanceShock(Now,float(Now-CastState.Start));
        return;
    }
    if (IsControlled())
    {
        if (IsCasting()) StopCast(Now,.75f);
        return;
    }
    if (!IsCasting())
    {
        if (Now >= NextAction)
        {
            APawn* Opponent = FindOpponent();
            if (!Opponent || !Combat->TryAttack(Opponent)) NextAction = Now + .24;
        }
        return;
    }
    const double Elapsed = Now-CastState.Start;
    if (CastState.Spell==EObeliskSpell::RotatingGate)
    {
        AdvanceGate(Now,float(Elapsed));
        return;
    }
    // A ground-centred cast finishes even if the original target ducks behind cover.
    if (CastState.Spell==EObeliskSpell::ShockRing)
    {
        AdvanceShock(Now,float(Elapsed));
        return;
    }
    const bool bRaise = CastState.Spell == EObeliskSpell::Summon;
    APawn* Target = Focus.Get();
    if (!MonsterTargeting::IsLivingOpponent(Target) ||
        FVector::DistSquared(GetEyeLocation(),Target->GetActorLocation())>FMath::Square(AttackRange+180.f))
    {
        Focus = FindOpponent();
        Target = Focus.Get();
        if (!Target)
        {
            StopCast(Now,.8f);
            return;
        }
    }

    const APawn* Body = MonsterTargeting::ContactBody(Target);
    const bool bCharging = Elapsed < Obelisk::Charge;
    const FVector TargetCenter = Body->GetActorLocation();
    const float Anticipation = FMath::Clamp(float(Obelisk::Charge-Elapsed)+.11f,.11f,.42f);
    FVector Point = MonsterSpellAim::PredictTargetPosition(this,Body,Anticipation,175.f,.9f);
    if (!TraceMagicPath(GetEyeLocation(),Point).Equals(Point,1.)) Point = TargetCenter;

    const FVector Desired = (Point-GetEyeLocation()).GetSafeNormal();
    // The eye turns with the floating shell, never the grounded collision capsule.
    const float Rate = bCharging ? 195.f : 48.f;
    Aim = Aim.IsNearlyZero() ? Desired :
        FMath::RInterpConstantTo(Aim.Rotation(),Desired.Rotation(),Dt,Rate).Vector();
    const float DesiredYaw = float(Aim.Rotation().Yaw-GetActorRotation().Yaw);
    CastState.Yaw = FMath::FixedTurn(CastState.Yaw,DesiredYaw,Rate*Dt);
    Crystal->SetRelativeRotation(FRotator(0,CastState.Yaw,0));
    if (bCharging) return;

    if (bRaise)
    {
        const bool bSpawned = SummonPair();
        NextSummon = Now+(bSpawned ? 20. : 3.);
        NextSpell = EObeliskSpell::ShockRing;
        StopCast(Now,2.4f);
        return;
    }

    const FVector From = GetEyeLocation();
    const FVector To = TraceMagicPath(From,From+Aim*AttackRange);
    CastState.End = To;
    if (!CastState.bEmitting)
    {
        CastState.bEmitting = true;
        ForceNetUpdate();
    }
    const double Active = Elapsed-Obelisk::Charge;
    const int32 Due = FMath::FloorToInt(FMath::Min(Active,double(Obelisk::BeamSeconds))/Obelisk::Interval);
    while (Pulses<Due && !IsDead() && CastState.Spell==EObeliskSpell::Lance)
    {
        ++Pulses;
        DamageBeam(From,To);
    }
    if (Active>=Obelisk::BeamSeconds && CastState.Spell==EObeliskSpell::Lance)
    {
        NextSpell = EObeliskSpell::Summon;
        StopCast(Now,1.9f);
    }
}

void AMagicCrystalObelisk::DamageBeam(const FVector& From, const FVector& To)
{
    if (From.Equals(To,1.)) return;
    TArray<APawn*> Victims;
    MonsterTargeting::GatherAreaOpponents(GetWorld(),From,AttackRange+Obelisk::Radius,Victims);
    const FVector Direction = (To-From).GetSafeNormal();
    for (APawn* Victim : Victims)
    {
        if (IsDead() || !IsCasting()) return;
        if (!MonsterTargeting::IsLivingOpponent(Victim)) continue;
        const APawn* Body = MonsterTargeting::ContactBody(Victim);
        const FVector Center = Body->GetActorLocation();
        const float R = Body->GetSimpleCollisionRadius();
        const FVector Axis(0,0,FMath::Max(0.f,Body->GetSimpleCollisionHalfHeight()-R));
        FVector BeamPoint, BodyPoint;
        FMath::SegmentDistToSegmentSafe(From,To,Center-Axis,Center+Axis,BeamPoint,BodyPoint);
        if (FVector::DistSquared(BeamPoint,BodyPoint)>FMath::Square(R+Obelisk::Radius)) continue;
        // A thick beam grazing a wall may overlap a capsule that's entirely behind cover.
        if (!TraceMagicPath(From,BodyPoint).Equals(BodyPoint,1.)) continue;
        FHitResult Hit(Victim,Cast<UPrimitiveComponent>(Victim->GetRootComponent()),BeamPoint,-Direction);
        Hit.TraceStart = From;
        Hit.TraceEnd = To;
        Hit.bBlockingHit = true;
        UGameplayStatics::ApplyPointDamage(Victim,MagicDamagePerPulse,Direction,Hit,GetController(),this,
            UStatusMagicDamage::StaticClass());
    }
}

bool AMagicCrystalObelisk::SummonPair()
{
    UWorld* World = GetWorld();
    if (!HasAuthority() || !World || !Focus.IsValid() || !Researchers.IsEmpty()) return false;
    const auto* Defaults = GetDefault<AObeliskResearcher>();
    const float Half = Defaults->GetCapsuleComponent()->GetUnscaledCapsuleHalfHeight();
    const float R = Defaults->GetCapsuleComponent()->GetUnscaledCapsuleRadius();
    auto* Nav = FNavigationSystem::GetCurrent<UNavigationSystemV1>(World);
    const FVector Floor = Base->GetComponentLocation();
    const FVector Forward = (Focus->GetActorLocation()-Floor).GetSafeNormal2D(UE_SMALL_NUMBER, GetActorForwardVector());
    const FCollisionQueryParams Query(SCENE_QUERY_STAT(ObeliskGround),false,this);
    TArray<FVector,TInlineAllocator<2>> Spots;
    for (float Dist : {360.f,475.f,270.f})
    {
        for (float Angle : {-54.f,54.f,-90.f,90.f,-24.f,24.f,-133.f,133.f,180.f,0.f})
        {
            FVector Point = Floor+Forward.RotateAngleAxis(Angle,FVector::UpVector)*Dist;
            if (Nav && Nav->GetDefaultNavDataInstance(FNavigationSystem::DontCreate))
            {
                FNavLocation Projected;
                if (!Nav->ProjectPointToNavigation(Point,Projected,FVector(85,85,155))) continue;
                Point = Projected.Location;
            }
            FHitResult Ground;
            if (!World->LineTraceSingleByChannel(Ground,Point+FVector(0,0,145),Point-FVector(0,0,180),ECC_Pawn,Query)
                || Cast<APawn>(Ground.GetActor()) || Ground.ImpactNormal.Z<.73f
                || FMath::Abs(Ground.ImpactPoint.Z-Floor.Z)>145.f) continue;
            const FVector P = Ground.ImpactPoint+FVector(0,0,Half+3.f+R*(1./Ground.ImpactNormal.Z-1.));
            if (FVector::Dist2D(P,Floor)<227. || (!Spots.IsEmpty() && FVector::Dist2D(Spots[0],P)<205.)) continue;
            if (World->OverlapBlockingTestByChannel(P,FQuat::Identity,ECC_Pawn,FCollisionShape::MakeCapsule(R+2.f,Half),Query)
                || !TraceMagicPath(Floor+FVector(0,0,145),P).Equals(P,1.)) continue;
            Spots.Add(P);
            if (Spots.Num()==2) break;
        }
        if (Spots.Num()==2) break;
    }
    if (Spots.Num()!=2) return false;
    FActorSpawnParameters Params;
    Params.Owner = this;
    Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::DontSpawnIfColliding;
    for (const FVector& P : Spots)
    {
        const FRotator Facing(0,(Focus->GetActorLocation()-P).Rotation().Yaw,0);
        auto* Agent = World->SpawnActor<AObeliskResearcher>(AObeliskResearcher::StaticClass(),P,Facing,Params);
        if (!Agent)
        {
            ReleaseSummons();
            return false;
        }
        Researchers.Add(Agent);
    }
    for (const auto& Agent : Researchers)
    {
        Agent->Tags.AddUnique(TEXT("ObeliskSummon"));
        Agent->BeginUndergroundEmerge(2.4f);
        Agent->Combat->SetTarget(Focus.Get());
    }
    return true;
}

void AMagicCrystalObelisk::ReleaseSummons()
{
    for (const auto& Agent : Researchers)
        if (Agent.IsValid() && !Agent->Combat->IsDead()) Agent->Destroy();
    Researchers.Reset();
}

uint8 AMagicCrystalObelisk::AvailableLiftCM() const
{
    // Only the visual shell rises. The collision capsule stays planted.
    constexpr float Lift = 145.f;
    const FVector Tip = Base->GetComponentLocation()+FVector(0,0,Obelisk::HalfHeight*2.f-26.f);
    FCollisionQueryParams Query(SCENE_QUERY_STAT(ObeliskHeadroom),false,this);
    FHitResult Hit;
    if (!GetWorld()->SweepSingleByChannel(Hit,Tip,Tip+FVector(0,0,Lift),FQuat::Identity,
        ECC_WorldStatic,FCollisionShape::MakeSphere(26.f),Query)) return uint8(Lift);
    return uint8(FMath::Clamp(Hit.Distance-5.f,0.f,Lift));
}

FVector AMagicCrystalObelisk::ShockCenter() const
{
    // The shared wake mesh sits just above ground. Trace from torso height so
    // low rubble doesn't shield a standing target and a full pillar does.
    return Base->GetComponentLocation()+FVector(0,0,UPavelCrystalNovaFX::OriginHeightCM);
}

void AMagicCrystalObelisk::AdvanceShock(double Now, float Age)
{
    const float WaveAge = Age-Obelisk::ImpactAt;
    if (WaveAge<0.f) return;
    const FVector Center = ShockCenter();
    if (!CastState.bEmitting)
    {
        CastState.bEmitting = true;
        ForceNetUpdate();
        // One broad phase at impact. Include runners who can enter from just outside.
        TArray<APawn*> Targets;
        MonsterTargeting::GatherAreaOpponents(GetWorld(),Center,AttackRange+1200.f,Targets);
        WavePending.Reset(Targets.Num());
        for (APawn* Victim : Targets)
            if (MonsterTargeting::IsLivingOpponent(Victim)) WavePending.AddUnique(Victim);
    }

    const float Radius = UPavelCrystalNovaFX::WaveRadiusAt(WaveAge,AttackRange);
    for (int32 I=WavePending.Num()-1; I>=0; --I)
    {
        APawn* Victim = WavePending[I].Get();
        if (!MonsterTargeting::IsLivingOpponent(Victim))
        {
            WavePending.RemoveAtSwap(I,1,EAllowShrinking::No);
            continue;
        }
        const APawn* Body = MonsterTargeting::ContactBody(Victim);
        const FVector Point = Body->GetActorLocation();
        const float Distance = float(FVector::Dist2D(Center,Point));
        if (Distance>Radius) continue;

        // Consume even a blocked or evaded contact. Neither the echo nor leaving
        // cover after the wave passes may deliver a second hit.
        WavePending.RemoveAtSwap(I,1,EAllowShrinking::No);
        if (FMath::Abs(Point.Z-Center.Z)>260. || !TraceMagicPath(Center,Point).Equals(Point,1.)) continue;
        const FVector Dir = (Point-Center).GetSafeNormal(UE_SMALL_NUMBER,FVector::UpVector);
        FHitResult Hit(Victim,Cast<UPrimitiveComponent>(Victim->GetRootComponent()),Point,-Dir);
        Hit.TraceStart = Center;
        Hit.TraceEnd = Point;
        Hit.bBlockingHit = true;
        const float Applied = UGameplayStatics::ApplyPointDamage(Victim,ShockDamage,Dir,Hit,
            GetController(),this,UStatusMagicDamage::StaticClass());
        // Apply after resolving this contact: the new stacks affect subsequent spells.
        if (Applied>0.f && MonsterTargeting::IsLivingOpponent(Victim))
            if (auto* Status = UCombatStatusFormula::GetOrAdd(Victim))
                Status->AddMagicVulnerabilityUncapped(5,10.f);
        if (IsDead() || CastState.Spell!=EObeliskSpell::ShockRing) return;
    }
    if (WaveAge>=UPavelCrystalNovaFX::WaveSeconds)
    {
        NextSpell = EObeliskSpell::RotatingGate;
        StopCast(Now,1.65f);
    }
}

void AMagicCrystalObelisk::PresentShock(float Age)
{
    if (!bShowingShock)
    {
        HideCast();
        bShowingShock = true;
        if (!ShockFX)
        {
            ShockFX = NewObject<UPavelCrystalNovaFX>(this);
            ShockFX->SetupAttachment(RootComponent);
            ShockFX->SetAbsolute(true,true,true);
            ShockFX->RegisterComponent();
            ShockFX->Build(false);
        }
    }
    const float WaveAge = Age-Obelisk::ImpactAt;
    const float Rise = FMath::SmoothStep(0.f,Obelisk::RiseSeconds,Age);
    const float Heat = WaveAge<0.f ? Rise*(.94f+.06f*FMath::Cos(19.f*Age)) :
        1.65f*(1.f-FMath::SmoothStep(.035f,.64f,WaveAge));
    SetCrystalHeat(Heat);
    EyeGlow->SetIntensity(Obelisk::Afterglow + Heat*1320.f);
    if (!CastState.bEmitting || WaveAge<0.f) return;
    if (WaveAge>=UPavelCrystalNovaFX::WaveSeconds)
    {
        ShockFX->HideEffect();
        return;
    }
    const FVector Center = ShockCenter();
    if (ShockFX->ShowBurst(Center,float(CastState.Start+Obelisk::ImpactAt),WaveAge,AttackRange)
        && WaveAge<.3f)
    {
        auto* Sound = Cast<USoundBase>(FSoftObjectPath(Obelisk::ImpactSound).ResolveObject());
        auto* Atten = Cast<USoundAttenuation>(FSoftObjectPath(Obelisk::SpellAtten).ResolveObject());
        if (Sound && Atten) UGameplayStatics::PlaySoundAtLocation(this,Sound,Center,1.2f,.75f,0.f,Atten);
    }
}

void AMagicCrystalObelisk::SetCrystalHeat(float Heat)
{
    if (!ShockMaterial || Heat==LastCrystalHeat) return;
    ShockMaterial->SetScalarParameterValue(Obelisk::ChargeParam,Heat);
    LastCrystalHeat = Heat;
}

void AMagicCrystalObelisk::ResetShock()
{
    if (!bShowingShock) return;
    bShowingShock = false;
    SetCrystalHeat(0.f);
    if (ShockFX) ShockFX->HideEffect();
    EyeGlow->SetIntensity(Obelisk::Afterglow);
}

void AMagicCrystalObelisk::HideCast()
{
    StopAttackAudio(!IsDead());
    HideGate();
    ResetShock();
    Filaments->SetVisibility(false);
    Beam->SetVisibility(false);
    ContactGlow->SetVisibility(false);
    Flare->SetVisibility(false);
}

void AMagicCrystalObelisk::GatherLines(float Alpha)
{
    // Pavel's three groups of 52 incoming streaks, 18 orbiting strands, and 6 core wisps.
    // Bias the intake toward the visible hemisphere of the recessed eye.
    const FVector Eye = GetEyeLocation();
    const FQuat Frame = Crystal->GetComponentQuat();
    Filaments->SetWorldLocation(Eye);
    for (int32 I=0; I<Obelisk::Threads; ++I)
    {
        const bool bCore = I>=70;
        const bool bOuter = I<52;
        const float Seed = FMath::Frac((I+1)*.618034f);
        const float Phase = FMath::Frac((I+1)*.754878f + Alpha*(bOuter ? 2.7f+Seed*1.8f : 6.2f));
        const float Ease = Phase*Phase;
        const float Angle = I*2.399963f + (I%2 ? -1.f : 1.f)*(Ease*1.27f+Alpha*(bOuter ? 2.8f : 8.f));
        const float X = bCore ? FMath::Cos(Angle*2.f) : .09f+.84f*Seed;
        const float Radial = FMath::Sqrt(FMath::Max(0.f,1.f-X*X));
        const FVector Out = Frame.RotateVector(FVector(X,Radial*FMath::Cos(Angle),Radial*FMath::Sin(Angle)));
        const FVector Swirl = FVector::CrossProduct(Crystal->GetForwardVector(),Out);
        const float Radius = bCore ? 5.f : FMath::Lerp(bOuter ? 228.f-61.f*Alpha : 76.f,6.f,Ease);
        const FVector Direction = (-Out + Swirl*(bOuter ? .33 : .91)).GetSafeNormal();
        const float Length = bCore ? 20.f+38.f*Alpha : FMath::Lerp(bOuter ? 86.f : 43.f,14.f,Ease);
        const float Width = bCore ? 1.2f+1.8f*Alpha :
            (.6f+1.15f*Alpha)*(.65f+.55f*Seed)*FMath::Sin(Phase*UE_PI);
        FilamentPoses[I] = FTransform(Direction.ToOrientationQuat(),Out*Radius,
            FVector(Length,Width,Width));
    }
    Filaments->BatchUpdateInstancesTransforms(0,FilamentPoses,false,true,true);
}

void AMagicCrystalObelisk::LanceLines(const FVector& Eye, const FVector& Direction, float Length, float Time, bool bHit)
{
    // Continuous wavefronts are shaded directly on the cylinder. Recycle the charge
    // batch exclusively for wisps entering the eye and splinters leaving the impact.
    const FVector Up = FVector::CrossProduct(Direction,Crystal->GetRightVector()).GetSafeNormal(UE_SMALL_NUMBER,FVector::UpVector);
    const FVector Right = FVector::CrossProduct(Up,Direction).GetSafeNormal();
    Filaments->SetWorldLocation(Eye);
    for (int32 I=0; I<Obelisk::Threads; ++I)
    {
        const bool Impact = bHit && I>=34;
        const float Seed = FMath::Frac(I*.618034f);
        const float P = FMath::Frac(Time*(Impact ? 2.85f+1.35f*Seed : 1.7f+.76f*Seed)+I*.754878f);
        const float Angle = I*2.399963f + (Impact ? 0.f : 1.41f*P + .57f*Time);
        float S,C;
        FMath::SinCos(&S,&C,Angle);
        const FVector Radial = Right*C+Up*S;
        const FVector Tangent = Up*C-Right*S;
        const float R = Impact ? 28.f+(62.f+52.f*Seed)*P : 54.f+(1.f-P*P)*(36.f+52.f*Seed);
        const float Offset = Impact ? Length-18.f-P*(18.f+48.f*Seed) : 24.f+P*38.f;
        const FVector Axis = Impact ? Radial-Direction*(.26f+.45f*Seed) : -Radial+Tangent*.53f+Direction*.32f;
        const float Width = (1.35f+1.84f*Seed)*FMath::Sin(P*UE_PI);
        const float Span = (Impact ? 26.f : 59.f)*(.46f+.57f*Seed)*(1.f-.42f*P);
        FilamentPoses[I] = FTransform(Axis.ToOrientationQuat(),Direction*Offset+Radial*R,
            FVector(Span,Width,Width));
    }
    Filaments->BatchUpdateInstancesTransforms(0,FilamentPoses,false,true,true);
}

void AMagicCrystalObelisk::PresentCast(double Now)
{
    const float Age = FMath::Max(0.f,float(Now-CastState.Start));
    if (CastState.Spell==EObeliskSpell::RotatingGate)
    {
        PresentGate(Age);
        return;
    }
    HideGate();
    if (CastState.Spell==EObeliskSpell::ShockRing)
    {
        PresentShock(Age);
        return;
    }
    ResetShock();
    const bool bLance = CastState.Spell==EObeliskSpell::Lance;
    const float Time = FMath::Max(0.f,Age-Obelisk::Charge);
    const bool bBeam = bLance && CastState.bEmitting && Age>=Obelisk::Charge && Time<Obelisk::BeamSeconds;
    if (bBeam) StartAttackAudio(Time);
    else if (bToneActive) StopAttackAudio(true);
    // Do not draw to the stale wind-up origin while awaiting the first replicated end point.
    const bool bGather = IsCasting() && (Age<Obelisk::Charge ||
        (bLance && !CastState.bEmitting && Time<.25f));
    const float Alpha = FMath::Clamp(Age/Obelisk::Charge,0.f,1.f);
    const float Pulse = FMath::Max(0.f,1.f-ReactionTime/.18f);
    const float Beat = bBeam ? FMath::Square(1.f-FMath::Frac(Time/Obelisk::Interval)) : 0.f;
    EyeGlow->SetIntensity(Obelisk::Afterglow + 520.f*Pulse +
        (bGather ? 1050.f*Alpha*Alpha : bBeam ? 1580.f+920.f*Beat : 0.f));
    if (!bGather && !bBeam)
    {
        if (Flare->IsVisible() || Filaments->IsVisible() || Beam->IsVisible()) HideCast();
        return;
    }
    const FVector Eye = GetEyeLocation();
    const FVector Segment = FVector(CastState.End)-Eye;
    const float Length = float(Segment.Size());
    const bool bLit = bBeam && Length>8.f;
    const bool bHit = bLit && Length < AttackRange-2.f;
    Flare->SetWorldLocation(Eye);
    Flare->SetWorldScale3D(FVector(bGather ? .15f+1.12f*Alpha*Alpha : 1.18f+.19f*Beat));
    Flare->SetVisibility(true);
    Beam->SetVisibility(bLit);
    ContactGlow->SetVisibility(bHit);
    Filaments->SetVisibility(bGather || bLit);
    if (bGather) GatherLines(Alpha);
    if (bLit)
    {
        const FVector Direction = Segment/Length;
        // Only the soft fringe extends beyond the 44 cm gameplay radius.
        const float Thickness = (Obelisk::Radius*1.16f)/50.f;
        Beam->SetWorldTransform(FTransform(FRotationMatrix::MakeFromZ(Direction).ToQuat(),Eye+.5*Segment,
            FVector(Thickness,Thickness,Length/100.)));
        static const FName PulseOffset(TEXT("PulseOffset"));
        Beam->SetScalarParameterValueOnMaterials(PulseOffset,Length*.5f-Time*505.f);
        LanceLines(Eye,Direction,Length,Time,bHit);
        if (bHit)
        {
            ContactGlow->SetWorldLocation(CastState.End-Direction*8.);
            ContactGlow->SetWorldScale3D(FVector(1.29f+.23f*Beat));
        }
    }
}

#if WITH_EDITOR
bool AMagicCrystalObelisk::PreviewLance(const FVector& Impact, float Age)
{
    if (!IsRunningCommandlet() || !GetWorld() || GetWorld()->IsGameWorld() || !HasAnyFlags(RF_Transient)) return false;
    if (!bLoaded)
    {
        for (const TCHAR* Path : {Obelisk::Line, Obelisk::LineMat, Obelisk::BeamMat, Obelisk::FocusMat,
                                  Obelisk::Cylinder, Obelisk::Sphere})
            if (!FSoftObjectPath(Path).TryLoad()) return false;
        BindMeshes();
    }
    CastState.Spell = EObeliskSpell::Lance;
    CastState.Start = 0.;
    CastState.End = Impact;
    CastState.bEmitting = Age>=Obelisk::Charge;
    PresentCast(Age);
    return true;
}
#endif
