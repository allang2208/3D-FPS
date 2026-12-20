#include "HedgeWhisperStele.h"
#include "Components/AudioComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "Net/UnrealNetwork.h"
#include "NiagaraComponent.h"
#include "NiagaraSystem.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundWave.h"
#include "Materials/MaterialInstanceDynamic.h"

namespace WhisperGarden
{
    constexpr double TurnSeconds = 2.8;
    constexpr int32 VentCount = 4;
}

AHedgeWhisperStele::AHedgeWhisperStele()
{
    bReplicates = true;
    SetCanBeDamaged(false);
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.bStartWithTickEnabled = false;
    SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Bearing")));
    // The stationary obstacle remains the same on all peers. The bronze track is walkable.
    auto* Core = CreateDefaultSubobject<UCapsuleComponent>(TEXT("ShaftCollision"));
    Core->SetupAttachment(RootComponent);
    Core->InitCapsuleSize(51.f,177.f);
    Core->SetRelativeLocation(FVector(0,0,174));
    Core->SetCollisionProfileName(TEXT("BlockAllDynamic"));
    Core->SetGenerateOverlapEvents(false);
    Core->SetCanEverAffectNavigation(true);

    Stone = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Oracle"));
    Stone->SetupAttachment(RootComponent);
    Stone->SetMobility(EComponentMobility::Movable);
    Stone->SetRelativeLocation(FVector(0,0,1.));
    Stone->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Stone->SetCanEverAffectNavigation(false);
    Stone->SetVisibleInRayTracing(false);
    Stone->bAffectDistanceFieldLighting=false;
    Stone->SetReceivesDecals(false);
    Stone->SetCullDistance(14500.f);
    Grinding = CreateDefaultSubobject<UAudioComponent>(TEXT("BearingFriction"));
    Grinding->SetupAttachment(RootComponent);
    Grinding->SetAutoActivate(false);
    Grinding->SetRelativeLocation(FVector(0,0,7));
    Grinding->bStopWhenOwnerDestroyed = true;
}

void AHedgeWhisperStele::BeginPlay()
{
    Super::BeginPlay();
    if (GetNetMode()!=NM_DedicatedServer)
    {
        Stone->SetStaticMesh(LoadObject<UStaticMesh>(nullptr,TEXT("/Game/Dungeons/HedgeMaze/WhisperGardenR1/SM_WG_Oracle.SM_WG_Oracle")));
        Smoke = LoadObject<UNiagaraSystem>(nullptr,TEXT("/Game/Weapons/GunplayFX/NS_FPS_MuzzleSmokeStreamV15.NS_FPS_MuzzleSmokeStreamV15"));
        Grinding->SetSound(LoadObject<USoundWave>(nullptr,TEXT("/Game/Dungeons/HedgeMaze/WhisperGardenR1/SW_WG_StoneTurn.SW_WG_StoneTurn")));
        FSoundAttenuationSettings Settings;
        Settings.bAttenuate = true;
        Settings.bSpatialize = true;
        Settings.AttenuationShapeExtents = FVector(250,0,0);
        Settings.FalloffDistance = 1850.f;
        Grinding->AdjustAttenuation(Settings);
        SetUpBreathVisuals();
    }
    OnRep_Turn();
}

void AHedgeWhisperStele::SetUpBreathVisuals()
{
    // Offset only the visual breath pulses using the four initial facings,
    // independently of actor replication order and subsequent quarter turns.
    const double Heading=GetActorRotation().Yaw;
    const int32 Index=(Heading>0.?2:0)+(FMath::Abs(Heading)>125.?1:0);
    const float Delay=1.1f+Index*2.7f;
    const float Phase=-GetWorld()->GetTimeSeconds()-Delay;
    if (auto* Face=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Dungeons/HedgeMaze/WhisperGardenR3/M_WG3_Oracle.M_WG3_Oracle")))
    {
        if (auto* Skin=Stone->CreateDynamicMaterialInstance(0,Face))
            Skin->SetScalarParameterValue(TEXT("WGPhase"),Phase);
    }

    // The scanned lip recess is at +63.5 cm forward, 202 cm above the bearing.
    // The effect follows the rotating mesh. The stationary dust race is independent.
    auto* Veil=NewObject<UStaticMeshComponent>(this,TEXT("WhisperMist"));
    Veil->SetupAttachment(Stone);
    Veil->SetMobility(EComponentMobility::Movable);
    Veil->SetStaticMesh(LoadObject<UStaticMesh>(nullptr,TEXT("/Game/Dungeons/HedgeMaze/WhisperGardenR3/SM_WG3_Breath.SM_WG3_Breath")));
    Veil->SetRelativeLocation(FVector(63.5,0.,202.));
    Veil->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Veil->SetCanEverAffectNavigation(false);
    Veil->SetGenerateOverlapEvents(false);
    Veil->SetCastShadow(false);
    Veil->SetReceivesDecals(false);
    Veil->SetVisibleInRayTracing(false);
    Veil->bAffectDistanceFieldLighting=false;
    Veil->SetCullDistance(3200.f);
    Veil->RegisterComponent();
    if (auto* Mist=Veil->CreateDynamicMaterialInstance(0))
        Mist->SetScalarParameterValue(TEXT("WGPhase"),Phase);

}

void AHedgeWhisperStele::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AHedgeWhisperStele,Turn);
}

double AHedgeWhisperStele::Clock() const
{
    const AGameStateBase* GS=GetWorld()->GetGameState();
    return GS ? GS->GetServerWorldTimeSeconds() : GetWorld()->GetTimeSeconds();
}

void AHedgeWhisperStele::TurnQuarter(bool bClockwise)
{
    if (GetNetMode()==NM_Client || !HasAuthority() || !HasActorBegunPlay()) return;
    const double Now=Clock();
    if (Turn.Direction && Now-Turn.StartTime<WhisperGarden::TurnSeconds) return;
    Turn.FromQuarter=(Turn.FromQuarter+Turn.Direction+4)%4;
    Turn.Direction=bClockwise?1:-1;
    Turn.StartTime=Now;
    ForceNetUpdate();
    OnRep_Turn();
}

void AHedgeWhisperStele::OnRep_Turn()
{
    if (!HasActorBegunPlay() && !IsActorBeginningPlay()) return;
    // Settled turns replicate an explicit resting quarter. A late, unsynchronised
    // client must not start historical grind/dust from an old server timestamp.
    if (!Turn.Direction)
    {
        Stone->SetRelativeRotation(FRotator(0.,90.*Turn.FromQuarter,0.));
        UpdateDust(0.,0.f);
        SetActorTickEnabled(false);
        return;
    }
    double Age=FMath::Max(0.,Clock()-Turn.StartTime);
    if (GetNetMode()==NM_Client)
    {
        // During level streaming the client's first GameState time sample may be
        // seconds off. A nonzero direction is a live turn, resting poses use zero.
        if (Age>=WhisperGarden::TurnSeconds) Age=0.;
        LocalTurnStartSeconds=GetWorld()->GetTimeSeconds()-Age;
    }
    if (Age<WhisperGarden::TurnSeconds && GetNetMode()!=NM_DedicatedServer)
        Grinding->Play(float(Age));
    UpdatePose(Age);
}

void AHedgeWhisperStele::UpdateDust(double Yaw,float Speed)
{
    if (!Smoke) return;
    if (Speed<=0.f)
    {
        for (auto& Vent : Vents)
        {
            Vent->SetVariableFloat(TEXT("User.SpawnRate"),0.f);
            Vent->Deactivate();
        }
        return;
    }
    if (Vents.IsEmpty())
    {
        for (int32 I=0; I<WhisperGarden::VentCount; ++I)
        {
            auto* Vent=NewObject<UNiagaraComponent>(this);
            Vent->SetAutoActivate(false);
            Vent->SetAutoDestroy(false);
            Vent->SetAsset(Smoke);
            Vent->SetCastShadow(false);
            Vent->SetCullDistance(2900.f);
            Vent->SetReceivesDecals(false);
            Vent->SetVisibleInRayTracing(false);
            Vent->bAffectDistanceFieldLighting=false;
            Vent->SetVariableFloat(TEXT("User.SmokeSpreadScale"),1.65f);
            Vent->SetVariableFloat(TEXT("User.SmokeTailBlend"),.12f);
            Vent->SetVariableFloat(TEXT("User.SightProtection"),0.f);
            Vent->SetVariableVec3(TEXT("User.SmokeDrift"),FVector(2.,-1.,3.));
            Vent->SetVariableLinearColor(TEXT("User.Smoke Color"),FLinearColor(.64f,.52f,.37f,.46f));
            Vent->RegisterComponent();
            Vents.Add(Vent);
        }
    }
    for (int32 I=0; I<Vents.Num(); ++I)
    {
        // The stream uses world-space particles; only newly born dust follows the lip.
        const FRotator R(0.,GetActorRotation().Yaw+Yaw+I*90.+13.,0.);
        auto* Vent=Vents[I].Get();
        Vent->SetWorldLocationAndRotation(GetActorLocation()+R.Vector()*53.+FVector(0,0,5.),
            FRotator(7., R.Yaw+Turn.Direction*29.,0.));
        Vent->SetVariableFloat(TEXT("User.SmokeScale"),.26f+.20f*Speed);
        Vent->SetVariableFloat(TEXT("User.SmokeForwardSpeed"),18.f+28.f*Speed);
        Vent->SetVariableFloat(TEXT("User.SpawnRate"),Speed*(I%2?13.f:17.f));
        if (!Vent->IsActive()) Vent->Activate(true);
    }
}

void AHedgeWhisperStele::UpdatePose(double Age)
{
    const double T=FMath::Clamp(Age/WhisperGarden::TurnSeconds,0.,1.);
    const double Yaw=90.*(Turn.FromQuarter+Turn.Direction*T*T*(3.-2.*T));
    Stone->SetRelativeRotation(FRotator(0.,Yaw,0.));
    UpdateDust(Yaw,float(4.*T*(1.-T)));
    if (T>=1. && HasAuthority() && GetNetMode()!=NM_Client && Turn.Direction)
    {
        Turn.FromQuarter=(Turn.FromQuarter+Turn.Direction+4)%4;
        Turn.Direction=0;
        Turn.StartTime=0.;
        ForceNetUpdate();
    }
    // The server has no dust, but must still finish the authoritative turn.
    SetActorTickEnabled(T<1. && Turn.Direction!=0);
}

void AHedgeWhisperStele::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    UpdatePose(GetNetMode()==NM_Client
        ? GetWorld()->GetTimeSeconds()-LocalTurnStartSeconds
        : Clock()-Turn.StartTime);
}
