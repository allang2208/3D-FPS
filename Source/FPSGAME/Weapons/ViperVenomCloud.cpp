#include "ViperVenomCloud.h"
#include "ColdSteelEnchantmentCombat.h"
#include "FPSMeleeLightningComponent.h"
#include "PitViperVenomBite.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/PoisonStackMath.h"
#include "../Monsters/BoundCongregate.h"
#include "../Monsters/MonsterTraits.h"
#include "../Monsters/PoisonMaggotProjectile.h"
#include "../Skills/ColdSteelSkillTypes.h"
#include "Components/SceneComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/EngineTypes.h"
#include "Engine/OverlapResult.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/Pawn.h"
#include "Net/UnrealNetwork.h"
#include "NiagaraComponent.h"
#include "NiagaraSystem.h"
#include "TimerManager.h"

namespace ViperCloud
{
    constexpr float Radius=500.f;
    constexpr float Lifetime=8.f;
    constexpr float ExposureInterval=.125f;
    constexpr float BiteChance=.40f;

    double Clock(const UWorld* World)
    {
        const auto* State=World->GetGameState();
        return State ? State->GetServerWorldTimeSeconds() : World->GetTimeSeconds();
    }

    bool ApplyStacks(AActor* Enemy,AActor* Source,int32 Amount)
    {
        if(Amount<=0 || !IsValid(Source) || !Source->HasAuthority()
            || !UFPSMeleeLightningComponent::IsEnemy(Enemy,Source) || MonsterTraits::IsPoisonImmune(Enemy))
            return false;
        if(const auto* Status=Enemy->FindComponentByClass<UCombatStatusFormula>();Status && Status->IsImmune())
            return false;
        auto* Poison=Enemy->FindComponentByClass<UMaggotPoisonComponent>();
        if(!Poison)
        {
            Poison=NewObject<UMaggotPoisonComponent>(Enemy);
            Enemy->AddInstanceComponent(Poison);
            Poison->RegisterComponent();
        }
        Poison->AddStacks(Source,Amount);
        return true;
    }
}

FViperVenomContact::FViperVenomContact(AActor* Shooter,const FHitResult& Hit,const FColdSteelSkillShot& Shot)
{
    if(!Shot.bVenomBite || Shot.ItemDefinition!=PitViperVenomBite::Weapon || Shot.bMelee || Shot.bMeleeStrike
        || Shot.bRicochet || !IsValid(Shooter) || !Shooter->HasAuthority() || ABoundCongregate::IsTentaclePart(Hit))
        return;
    AActor* Enemy=Hit.GetActor();
    if(!UFPSMeleeLightningComponent::IsEnemy(Enemy,Shooter))return;
    Victim=Enemy;
    Center=Enemy->GetActorLocation();
    // Bullet/skill poison and the Tarantula enchantment have independent counters.
    const auto* Ammo=Enemy->FindComponentByClass<UMaggotPoisonComponent>();
    const auto* Affix=Enemy->FindComponentByClass<UColdSteelPoisonComponent>();
    InheritedStacks=PoisonStackMath::Inherited(Ammo ? Ammo->Stacks : 0,Affix ? Affix->GetStacks() : 0);
}

void FViperVenomContact::Resolve(AActor* Shooter,bool bContact,bool bKilled) const
{
    if(InheritedStacks<0 || !bContact || !IsValid(Shooter) || !Shooter->HasAuthority())return;
    if(bKilled)
    {
        // Only stacks already present before the lethal hit are inherited. Never poison a corpse.
        AViperVenomCloud::Release(Shooter,Center,InheritedStacks);
    }
    else if(FMath::FRand()<ViperCloud::BiteChance)
    {
        ViperCloud::ApplyStacks(Victim.Get(),Shooter,1);
    }
}

AViperVenomCloud::AViperVenomCloud()
{
    PrimaryActorTick.bCanEverTick=false;
    bReplicates=true;
    bNetUseOwnerRelevancy=false;
    SetReplicateMovement(false);
    SetNetCullDistanceSquared(FMath::Square(7500.f));
    SetNetUpdateFrequency(2.f);
    SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("CloudCenter")));
}

void AViperVenomCloud::Release(AActor* Source,const FVector& Center,int32 Layers)
{
    if(!IsValid(Source) || !Source->HasAuthority() || !Source->GetWorld())return;
    const FTransform Spawn(FQuat::Identity,Center);
    auto* InstigatorPawn=Cast<APawn>(Source);
    auto* Cloud=Source->GetWorld()->SpawnActorDeferred<AViperVenomCloud>(StaticClass(),Spawn,Source,
        InstigatorPawn ? InstigatorPawn : Source->GetInstigator(),ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
    if(!Cloud)return;
    Cloud->Transfer=Layers;
    Cloud->ExpiresAt=ViperCloud::Clock(Source->GetWorld())+ViperCloud::Lifetime;
    Cloud->FinishSpawning(Spawn);
}

void AViperVenomCloud::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME_CONDITION(AViperVenomCloud,ExpiresAt,COND_InitialOnly);
}

void AViperVenomCloud::BeginPlay()
{
    Super::BeginPlay();
    if(HasAuthority())
    {
        SetLifeSpan(ViperCloud::Lifetime);
        if(Transfer>0)
        {
            // Include enemies already in the volume when the target bursts.
            Expose();
            GetWorldTimerManager().SetTimer(ExposureTimer,this,&ThisClass::Expose,ViperCloud::ExposureInterval,true);
        }
    }
    if(GetNetMode()==NM_DedicatedServer || IsRunningDedicatedServer())return;
    const FSoftObjectPath Asset(PitViperVenomBite::CloudFX);
    if(Asset.ResolveObject())StartMist();
    else PendingMist=UAssetManager::GetStreamableManager().RequestAsyncLoad(Asset,
        FStreamableDelegate::CreateUObject(this,&ThisClass::StartMist));
}

void AViperVenomCloud::Expose()
{
    if(!HasAuthority() || ViperCloud::Clock(GetWorld())>=ExpiresAt)return;
    AActor* Source=IsValid(GetOwner()) ? GetOwner() : this;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(ViperVenomCloud),false,Source);
    TArray<FOverlapResult> Hits;
    GetWorld()->OverlapMultiByObjectType(Hits,GetActorLocation(),FQuat::Identity,
        FCollisionObjectQueryParams(FCollisionObjectQueryParams::AllDynamicObjects),
        FCollisionShape::MakeSphere(ViperCloud::Radius),Query);
    for(const auto& Hit:Hits)
    {
        AActor* Enemy=Hit.GetActor();
        if(!IsValid(Enemy) || Exposed.Contains(Enemy))continue;
        if(ViperCloud::ApplyStacks(Enemy,Source,Transfer))Exposed.Add(Enemy);
    }
}

void AViperVenomCloud::StartMist()
{
    if(!HasActorBegunPlay() && !IsActorBeginningPlay())return;
    const float Remaining=FMath::Clamp(float(ExpiresAt-ViperCloud::Clock(GetWorld())),0.f,ViperCloud::Lifetime);
    auto* System=Cast<UNiagaraSystem>(FSoftObjectPath(PitViperVenomBite::CloudFX).ResolveObject());
    if(!System || Remaining<=0.f || Mist)return;
    // Reuse only the particle asset, never M10 gas's exposure, vision or player damage.
    Mist=NewObject<UNiagaraComponent>(this,TEXT("VenomMist"));
    Mist->SetAutoActivate(false);
    Mist->SetupAttachment(GetRootComponent());
    Mist->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Mist->SetCastShadow(false);
    Mist->SetAsset(System);
    Mist->RegisterComponent();
    Mist->SetVariableFloat(TEXT("User.Radius"),ViperCloud::Radius);
    Mist->SetVariableFloat(TEXT("User.DiffusionSpeed"),2.f);
    Mist->SetVariableFloat(TEXT("User.SmokeHoldTime"),2.4f);
    Mist->SetVariableFloat(TEXT("User.SmokeLifetime"),3.6f);
    Mist->SetVariableVec3(TEXT("User.EmitDrift"),FVector(0,0,12));
    const FVector Center=GetActorLocation();
    const FVector Offsets[]={FVector(55,0,0),FVector(-55,0,0),FVector(0,55,0),FVector(0,-55,0)};
    for(int32 I=0;I<static_cast<int32>(UE_ARRAY_COUNT(Offsets));++I)
    {
        Mist->SetVariablePosition(FName(*FString::Printf(TEXT("User.EmitOrigin%d"),I)),Center+Offsets[I]);
        Mist->SetVariableFloat(FName(*FString::Printf(TEXT("User.EmitFloor%d"),I)),float(Center.Z)-80.f);
    }
    // A late join consumes the remaining lifetime without replaying the death burst.
    // Fixed local bounds keep the world-space puffs visible at the edge of the camera.
    const FVector Extent(ViperCloud::Radius+80.f);
    Mist->SetSystemFixedBounds(FBox(-Extent,Extent));
    const bool bBurst=Remaining>ViperCloud::Lifetime-.6f;
    Mist->SetVariableFloat(TEXT("User.EmissionRate"),bBurst?120.f:8.f);
    Mist->Activate(true);
    if(bBurst)GetWorldTimerManager().SetTimer(BurstTimer,this,&ThisClass::SustainMist,.15f,false);
    GetWorldTimerManager().SetTimer(VisualExpiryTimer,this,&ThisClass::StopMist,Remaining,false);
}

void AViperVenomCloud::SustainMist()
{
    if(Mist)Mist->SetVariableFloat(TEXT("User.EmissionRate"),8.f);
}

void AViperVenomCloud::StopMist()
{
    if(Mist)Mist->DeactivateImmediate();
}

void AViperVenomCloud::EndPlay(const EEndPlayReason::Type Reason)
{
    if(PendingMist)PendingMist->CancelHandle();
    PendingMist.Reset();
    if(GetWorld())
    {
        GetWorldTimerManager().ClearTimer(ExposureTimer);
        GetWorldTimerManager().ClearTimer(BurstTimer);
        GetWorldTimerManager().ClearTimer(VisualExpiryTimer);
    }
    StopMist();
    Super::EndPlay(Reason);
}
