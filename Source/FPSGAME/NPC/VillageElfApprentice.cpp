#include "VillageElfApprentice.h"
#include "VillageResidentDetail.h"
#include "../UI/ResidentHighlightSubsystem.h"

#include "Animation/AnimSequence.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/Pawn.h"
#include "Net/UnrealNetwork.h"

namespace ElfApprenticeAssets
{
    const FSoftObjectPath Mesh(TEXT("/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Apprentice/SK_ElfApprentice.SK_ElfApprentice"));
    const FSoftObjectPath Idle(TEXT("/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Apprentice/A_ElfApprentice_Idle.A_ElfApprentice_Idle"));

    // Exact distances from the R4 1F counter station (-55, 728, 0) cm across the counter at (-55, 625, 0) cm.
    constexpr double HalfLength = 138.;
    constexpr double StandingOffset = 103.;
    constexpr double CounterHalfDepth = 48.;
    constexpr double GuestEdge = StandingOffset + CounterHalfDepth;
}

FTransform AVillageElfApprentice::GetStandingTransform(const AActor& MagicShopSite)
{
    // Exact R4-audited 1F Counter Clerk Mat station: (-55, 728, 0) cm, Yaw -90 deg (+X faces -Y across the counter!).
    return FTransform(FRotator(0., -90., 0.), FVector(-55., 728., 0.)) * MagicShopSite.GetActorTransform();
}

AVillageElfApprentice::AVillageElfApprentice()
{
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.bStartWithTickEnabled = false;
    bReplicates = true;
    SetCanBeDamaged(false);
    Tags.Append({TEXT("NPC"), TEXT("Friendly"), TEXT("VillageElfApprentice")});

    auto* Feet = CreateDefaultSubobject<USceneComponent>(TEXT("StandingPoint"));
    SetRootComponent(Feet);

    auto* Capsule = CreateDefaultSubobject<UCapsuleComponent>(TEXT("StandingCapsule"));
    Capsule->SetupAttachment(Feet);
    Capsule->InitCapsuleSize(30.f, 83.f);
    Capsule->SetRelativeLocation(FVector(0., 0., 83.));
    Capsule->SetCollisionObjectType(ECC_WorldDynamic);
    Capsule->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    Capsule->SetCollisionResponseToAllChannels(ECR_Ignore);
    Capsule->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
    Capsule->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
    Capsule->SetGenerateOverlapEvents(false);
    Capsule->SetCanEverAffectNavigation(false);

    auto* ServiceTarget = CreateDefaultSubobject<UBoxComponent>(TEXT("CounterTalkTarget"));
    ServiceTarget->SetupAttachment(Feet);
    ServiceTarget->InitBoxExtent(FVector(4., ElfApprenticeAssets::HalfLength - 6., 48.));
    ServiceTarget->SetRelativeLocation(FVector(ElfApprenticeAssets::GuestEdge + 2., 0., 118.));
    ServiceTarget->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    ServiceTarget->SetCollisionObjectType(ECC_WorldDynamic);
    ServiceTarget->SetCollisionResponseToAllChannels(ECR_Ignore);
    ServiceTarget->SetCollisionResponseToChannel(ECC_Visibility, ECR_Overlap);
    ServiceTarget->SetGenerateOverlapEvents(false);
    ServiceTarget->SetCanEverAffectNavigation(false);

    Body = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("ElfApprenticeBody"));
    Body->SetupAttachment(Feet);
    Body->SetRelativeRotation(FRotator(0., FResidentConversationFacing::RestYaw, 0.));
    Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Body->SetGenerateOverlapEvents(false);
    Body->SetCanEverAffectNavigation(false);
}

void AVillageElfApprentice::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AVillageElfApprentice, bCaptive);
    DOREPLIFETIME(AVillageElfApprentice, bRescueFadingOut);
}

void AVillageElfApprentice::BeginRescueFadeOut(float DurationSec)
{
    if (bRescueFadingOut) return;
    bRescueFadingOut = true;
    RescueFade.Start(*this, Body.Get(), DurationSec);
    if (HasAuthority())
    {
        ForceNetUpdate();
        SetLifeSpan(FMath::Max(0.4f, DurationSec) + 0.35f);
    }
}

void AVillageElfApprentice::OnRep_RescueFadingOut()
{
    if (bRescueFadingOut)
    {
        RescueFade.Start(*this, Body.Get(), 1.85f);
    }
}

void AVillageElfApprentice::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    RescueFade.Tick(*this, Body.Get(), DeltaSeconds);
}

void AVillageElfApprentice::SetCaptiveMode(bool bInCaptive)
{
    bCaptive = bInCaptive;
    OnRep_Captive();
    if (HasAuthority())
    {
        ForceNetUpdate();
    }
}

void AVillageElfApprentice::OnRep_Captive()
{
    if (bCaptive)
    {
        Tags.AddUnique(TEXT("WitchHut.Captive"));
        if (auto* Box = FindComponentByClass<UBoxComponent>())
        {
            Box->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        }
    }
    else
    {
        Tags.Remove(TEXT("WitchHut.Captive"));
        if (auto* Box = FindComponentByClass<UBoxComponent>())
        {
            Box->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
        }
    }
}

void AVillageElfApprentice::BeginPlay()
{
    Super::BeginPlay();
    if (bCaptive)
    {
        Tags.AddUnique(TEXT("WitchHut.Captive"));
        if (auto* Box = FindComponentByClass<UBoxComponent>())
        {
            Box->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        }
    }
    else
    {
        UResidentHighlightSubsystem::RegisterShopkeeper(*this);
    }
    if (GetNetMode() != NM_DedicatedServer)
    {
        UVillageResidentDetail::Attach(*this,
            TArray<FSoftObjectPath>{ElfApprenticeAssets::Mesh, ElfApprenticeAssets::Idle},
            FStreamableDelegate::CreateUObject(this, &AVillageElfApprentice::ApplyAppearance), {Body.Get()},
            FSimpleDelegate::CreateUObject(this, &AVillageElfApprentice::ReleaseAppearance));
    }
}

void AVillageElfApprentice::ReleaseAppearance()
{
    RescueFade.ResetMIDs();
}

void AVillageElfApprentice::ApplyAppearance()
{
    auto* Mesh = Cast<USkeletalMesh>(ElfApprenticeAssets::Mesh.ResolveObject());
    auto* Idle = Cast<UAnimSequence>(ElfApprenticeAssets::Idle.ResolveObject());
    if (!Mesh || !Idle)
    {
        UE_LOG(LogTemp, Error, TEXT("VillageElfApprentice could not load mesh or idle (mesh=%d idle=%d)"), Mesh != nullptr, Idle != nullptr);
        return;
    }
    Body->SetSkeletalMeshAsset(Mesh);
    float Phase = 0.f;
    if (const auto* State = GetWorld()->GetGameState(); State && Idle->GetPlayLength() > 0.f)
    {
        Phase = FMath::Fmod(State->GetServerWorldTimeSeconds(), double(Idle->GetPlayLength()));
    }
    Facing.StartIdle(*Body, *Idle, Phase);
}

bool AVillageElfApprentice::GetCounterTalkPoint(const APawn& Guest, FVector& Point) const
{
    if (bCaptive) return false;
    FVector Feet = Guest.GetActorLocation();
    if (const auto* Capsule = Guest.FindComponentByClass<UCapsuleComponent>())
    {
        Feet = Capsule->GetComponentLocation() - FVector::UpVector * Capsule->GetScaledCapsuleHalfHeight();
    }
    const FTransform& Frame = GetActorTransform();
    const FVector Local = Frame.InverseTransformPosition(Feet);
    // Allow talking both from guest side across the counter AND from beside/behind the counter!
    const bool bFrontGuest = Local.X >= ElfApprenticeAssets::GuestEdge - 10. && Local.X <= ElfApprenticeAssets::GuestEdge + 145.
        && FMath::Abs(Local.Y) <= ElfApprenticeAssets::HalfLength && Local.Z >= -45. && Local.Z <= 55.;
    const bool bDirectNear = Local.SizeSquared2D() <= FMath::Square(260.) && FMath::Abs(Local.Z) <= 55.;
    if (!bFrontGuest && !bDirectNear) return false;
    Point = Frame.TransformPosition(FVector(0., 0., 148.));
    return true;
}

bool AVillageElfApprentice::CanServe(const APawn* Pawn) const
{
    return ResidentConversation::CanReach(Pawn, this);
}

void AVillageElfApprentice::SetLocalConversation(APlayerController* Player)
{
    Facing.SetLocalPlayer(Player);
}
