#include "DrownedNunLord.h"
#include "MonsterAIController.h"
#include "MonsterTargeting.h"
#include "MonsterCharacterMovementComponent.h"
#include "MonsterCombatComponent.h"
#include "MonsterCorpseRagdollComponent.h"
#include "DrownedNunWater.h"
#include "DrownedNunTuning.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Components/StaticMeshComponent.h"
#include "Materials/MaterialInterface.h"
#include "Engine/StaticMesh.h"
#include "FatZombieAnimInstance.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "../Multiplayer/FPSStatusReplicationComponent.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "Animation/AnimSequence.h"
#include "Components/AudioComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/DamageEvents.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StreamableManager.h"
#include "GameFramework/GameStateBase.h"
#include "Net/UnrealNetwork.h"
#include "TimerManager.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundAttenuation.h"


namespace DNAssets
{
    constexpr const TCHAR* Mesh=TEXT("/Game/Monsters/DrownedNun/SK_DrownedNun.SK_DrownedNun");
    constexpr const TCHAR* Lance=TEXT("/Game/Monsters/DrownedNun/Water/SM_DN_Lance.SM_DN_Lance");
    constexpr const TCHAR* Cache=TEXT("/Game/Monsters/DrownedNun/Water/DA_DN_Flow.DA_DN_Flow");
    constexpr const TCHAR* Flow=TEXT("/Game/Monsters/DrownedNun/Materials/M_DN_Flow.M_DN_Flow");
    constexpr const TCHAR* WardMaterial=TEXT("/Game/Monsters/DrownedNun/Materials/M_DN_Ward.M_DN_Ward");
    constexpr const TCHAR* WardDropletMaterial=TEXT("/Game/Monsters/DrownedNun/Materials/M_DN_WardDroplet.M_DN_WardDroplet");
    constexpr const TCHAR* WardDropletMesh=TEXT("/Game/Skills/IceSpike/SM_IceShard.SM_IceShard");
    constexpr const TCHAR* Sphere=TEXT("/Engine/BasicShapes/Sphere.Sphere");
    constexpr const TCHAR* Names[]={TEXT("Idle"),TEXT("Move"),TEXT("Hit"),TEXT("Stun"),TEXT("Push"),TEXT("Death"),
        TEXT("Drive"),TEXT("Crescent"),TEXT("Votive"),TEXT("Volley")};
    constexpr const TCHAR* Sounds[]={TEXT("Hush"),TEXT("Drip"),TEXT("WetL"),TEXT("WetR"),TEXT("Slip"),
        TEXT("Hem"),TEXT("Beads"),TEXT("Raise"),TEXT("Rim"),TEXT("Crash"),TEXT("Slump"),TEXT("Psalm"),
        TEXT("Inhale"),TEXT("Tide"),TEXT("Fall"),TEXT("Font"),TEXT("FontDeep"),TEXT("Prime"),TEXT("Lance"),
        TEXT("LanceHeavy"),TEXT("Splash"),TEXT("Contact"),TEXT("Ache"),TEXT("Drown"),TEXT("Vertigo")};
    FSoftObjectPath Path(const TCHAR* Id,bool Audio)
    {
        const FString Name=FString(Audio?TEXT("S_DN_"):TEXT("A_DN_"))+Id;
        return FSoftObjectPath(FString::Printf(TEXT("/Game/Monsters/DrownedNun/%s/%s.%s"),
            Audio?TEXT("Audio"):TEXT("Animations"),*Name,*Name));
    }
}

ADrownedNunLord::ADrownedNunLord(const FObjectInitializer& Init)
    :Super(Init.SetDefaultSubobjectClass<UMonsterCharacterMovementComponent>(ACharacter::CharacterMovementComponentName))
{
    PrimaryActorTick.bCanEverTick=true;bReplicates=true;SetReplicateMovement(true);
    SetNetCullDistanceSquared(10000.f*10000.f);
    AIControllerClass=AMonsterAIController::StaticClass();AutoPossessAI=EAutoPossessAI::PlacedInWorldOrSpawned;
    Combat=CreateDefaultSubobject<UMonsterCombatComponent>(TEXT("CombatExecution"));
    CreateDefaultSubobject<UFPSStatusReplicationComponent>(TEXT("NetworkCombatStatus"));
    GetCapsuleComponent()->InitCapsuleSize(34.f,96.f);
    auto* M=GetMesh();
    M->SetRelativeLocation(FVector(0,0,-98.15));M->SetRelativeRotation(FRotator(0,-90,0));
    M->SetCollisionEnabled(ECollisionEnabled::QueryOnly);M->SetCollisionObjectType(ECC_Pawn);
    M->SetCollisionResponseToAllChannels(ECR_Ignore);M->SetCollisionResponseToChannel(ECC_Visibility,ECR_Block);
    M->SetAnimInstanceClass(UFatZombieAnimInstance::StaticClass());
    M->bReceivesDecals=false;M->bAffectDistanceFieldLighting=false;M->bVisibleInRayTracing=false;
    M->SetBoundsScale(1.45f);
    BaseEyeHeight=73.f;bUseControllerRotationYaw=false;
    Corpse=CreateDefaultSubobject<UMonsterCorpseRagdollComponent>(TEXT("Corpse"));
    Corpse->Rig=EMonsterCorpseRig::Humanoid;Corpse->bAllowClientPresentation=true;Corpse->bEnableMuscleDecay=true;Corpse->OverrideMassKg=64.f;
    auto* Move=GetCharacterMovement();Move->bOrientRotationToMovement=true;
    Move->MaxWalkSpeed=WalkSpeed;Move->RotationRate=FRotator(0,280,0);Move->bCanWalkOffLedges=false;Move->MaxStepHeight=40.f;
    for(FName Tag:{FName(TEXT("Enemy")),FName(TEXT("Lord")),FName(TEXT("DrownedNun")),FName(TEXT("Trait.Humanoid")),FName(TEXT("KnockdownImmune"))})
        Tags.AddUnique(Tag);
    Water=CreateDefaultSubobject<UDNWaterSurface>(TEXT("SpringWater"));
    Water->SetupAttachment(GetRootComponent());Water->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Water->SetCanEverAffectNavigation(false);Water->SetCastShadow(false);Water->SetVisibility(false);
    BurstWater=CreateDefaultSubobject<UDNWaterSurface>(TEXT("WardBreakWater"));
    BurstWater->SetupAttachment(GetRootComponent());
    BurstWater->SetAbsolute(true,true,true);
    BurstWater->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    BurstWater->SetCanEverAffectNavigation(false);BurstWater->SetCastShadow(false);BurstWater->SetVisibility(false);
    Ward=CreateDefaultSubobject<UStaticMeshComponent>(TEXT("DNWaterWard"));
    Ward->SetupAttachment(GetRootComponent());
    Ward->SetAbsolute(false,true,true);
    Ward->SetRelativeScale3D(DNBalance::WardAxes()/50.);
    Ward->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Ward->SetCollisionResponseToAllChannels(ECR_Ignore);
    Ward->SetCanEverAffectNavigation(false);Ward->SetGenerateOverlapEvents(false);
    Ward->SetCastShadow(false);Ward->SetVisibility(false);Ward->bReceivesDecals=false;
    Ward->SetTranslucentSortPriority(2);
    WardSplashISM=CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("DNWaterWardSplashISM"));
    WardSplashISM->SetupAttachment(GetRootComponent());
    WardSplashISM->SetAbsolute(true,true,true);
    WardSplashISM->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    WardSplashISM->SetCollisionResponseToAllChannels(ECR_Ignore);
    WardSplashISM->SetCanEverAffectNavigation(false);WardSplashISM->SetGenerateOverlapEvents(false);
    WardSplashISM->SetCastShadow(false);WardSplashISM->SetVisibility(false);
    WardSplashISM->SetCullDistances(2600,3800);
    for(UPrimitiveComponent* Surface:{static_cast<UPrimitiveComponent*>(Ward.Get()),static_cast<UPrimitiveComponent*>(WardSplashISM.Get()),static_cast<UPrimitiveComponent*>(Water.Get()),static_cast<UPrimitiveComponent*>(BurstWater.Get())})
    {
        Surface->bVisibleInRayTracing=false;Surface->bAffectDistanceFieldLighting=false;
        Surface->bReceivesDecals=false;Surface->SetCullDistance(4600.f);
    }
    BurstWater->SetCullDistance(5600.f);
    for(int32 I=0;I<3;++I)
    {
        auto* Bolt=CreateDefaultSubobject<UStaticMeshComponent>(FName(*FString::Printf(TEXT("Lance%d"),I)));
        Bolt->SetupAttachment(GetRootComponent());Bolt->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Bolt->bAffectDistanceFieldLighting=false;Bolt->bVisibleInRayTracing=false;
        Bolt->bReceivesDecals=false;Bolt->SetCullDistance(4600.f);
        Bolt->SetCanEverAffectNavigation(false);Bolt->SetCastShadow(false);Bolt->SetVisibility(false);Bolts.Add(Bolt);
    }
}
void ADrownedNunLord::GatherAssetPaths(TArray<FSoftObjectPath>& Out,bool bVisual)
{
    Out.AddUnique(FSoftObjectPath(DNAssets::Mesh));
    for(const TCHAR* N:DNAssets::Names)Out.AddUnique(DNAssets::Path(N,false));
    if(!bVisual)return;
    for(const TCHAR* N:DNAssets::Sounds)Out.AddUnique(DNAssets::Path(N,true));
    for(const TCHAR* P:{DNAssets::Flow,DNAssets::Cache,DNAssets::Lance,DNAssets::WardMaterial,DNAssets::WardDropletMaterial,DNAssets::WardDropletMesh,DNAssets::Sphere})Out.AddUnique(FSoftObjectPath(P));
}
void ADrownedNunLord::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(ADrownedNunLord,Health);DOREPLIFETIME(ADrownedNunLord,MaxHealth);
    DOREPLIFETIME(ADrownedNunLord,Motion);DOREPLIFETIME(ADrownedNunLord,Flights);
    DOREPLIFETIME(ADrownedNunLord,WardStart);
    DOREPLIFETIME(ADrownedNunLord,WardCapacity);DOREPLIFETIME(ADrownedNunLord,WardHealth);
    DOREPLIFETIME(ADrownedNunLord,Burst);
}
double ADrownedNunLord::Clock() const
{
    const double T=GetWorld()->GetTimeSeconds();
    auto* GS=GetWorld()->GetGameState();
    const double Global=GS?GS->GetServerWorldTimeSeconds():T;
    if(HasAuthority()||SampleAt<0.)return Global;
    const double Snap=Motion.Start+Motion.ElapsedMs*.001+FMath::Max(0.,T-SampleAt);
    return FMath::Clamp(Global,Snap,Snap+.135);
}
void ADrownedNunLord::BeginPlay()
{
    Home=GetActorLocation();
    if(HasAuthority())
    {
        Health=MaxHealth=FMath::Max(1.f,MaxHealth*float(MonsterCoreStats::HealthMultiplier()));
        Motion.Start=Clock();
    }
    Super::BeginPlay();
    GetMesh()->AddTickPrerequisiteActor(this);
    TArray<FSoftObjectPath> Paths;
    GatherAssetPaths(Paths,GetNetMode()!=NM_DedicatedServer&&!IsRunningDedicatedServer());
    Loading=UAssetManager::GetStreamableManager().RequestAsyncLoad(Paths,FStreamableDelegate::CreateUObject(this,&ADrownedNunLord::AssetsReady));
}
void ADrownedNunLord::EndPlay(const EEndPlayReason::Type Reason)
{
    ResetWard();
    GetWorldTimerManager().ClearTimer(DrapeTimer);
    if(Loading)Loading->CancelHandle();
    Loading.Reset();
    for(UAudioComponent* V:Voices)if(IsValid(V))V->Stop();
    Super::EndPlay(Reason);
}
void ADrownedNunLord::AssetsReady()
{
    if(IsActorBeingDestroyed())return;
    auto* Skin=Cast<USkeletalMesh>(FSoftObjectPath(DNAssets::Mesh).ResolveObject());
    if(!Skin){UE_LOG(LogTemp,Error,TEXT("DrownedNun: missing /Game/Monsters/DrownedNun/SK_DrownedNun"));return;}
    for(const TCHAR* Name:DNAssets::Names)Clips.Add(Cast<UAnimSequence>(DNAssets::Path(Name,false).ResolveObject()));
    if(GetNetMode()!=NM_DedicatedServer&&!IsRunningDedicatedServer())
    {
        for(const TCHAR* Name:DNAssets::Sounds)Waves.Add(FName(Name),Cast<USoundBase>(DNAssets::Path(Name,true).ResolveObject()));
        Attenuation=NewObject<USoundAttenuation>(this);
        Attenuation->Attenuation.bSpatialize=true;Attenuation->Attenuation.bAttenuate=true;
        Attenuation->Attenuation.DistanceAlgorithm=EAttenuationDistanceModel::NaturalSound;
        Attenuation->Attenuation.AttenuationShapeExtents=FVector(185.f);Attenuation->Attenuation.FalloffDistance=2600.f;
        Water->Cache=Cast<UDNWaterData>(FSoftObjectPath(DNAssets::Cache).ResolveObject());
        Water->SetMaterial(0,Cast<UMaterialInterface>(FSoftObjectPath(DNAssets::Flow).ResolveObject()));
        BurstWater->SetMaterial(0,Water->GetMaterial(0));
        auto* MeshAsset=Cast<UStaticMesh>(FSoftObjectPath(DNAssets::Lance).ResolveObject());
        for(UStaticMeshComponent* Bolt:Bolts)Bolt->SetStaticMesh(MeshAsset);
        auto* Shell=Cast<UStaticMesh>(FSoftObjectPath(DNAssets::Sphere).ResolveObject());
        auto* Optics=Cast<UMaterialInterface>(FSoftObjectPath(DNAssets::WardMaterial).ResolveObject());
        if(Shell&&Optics)
        {
            Ward->SetStaticMesh(Shell);
            WardOptics=Ward->CreateDynamicMaterialInstance(0,Optics);
        }
        else UE_LOG(LogTemp,Error,TEXT("DrownedNun: missing ward mesh or material"));
        if(WardSplashISM)
        {
            if(auto* DropSM=Cast<UStaticMesh>(FSoftObjectPath(DNAssets::WardDropletMesh).ResolveObject()))
            {
                WardSplashISM->SetStaticMesh(DropSM);
                if(auto* DropMat=Cast<UMaterialInterface>(FSoftObjectPath(DNAssets::WardDropletMaterial).ResolveObject()))
                    WardSplashISM->SetMaterial(0,DropMat);
                WardDroplets.SetNum(40);
                WardSplashISM->ClearInstances();
                for(int32 I=0;I<40;++I)
                    WardSplashISM->AddInstance(FTransform(FRotator::ZeroRotator,FVector::ZeroVector,FVector::ZeroVector),true);
            }
        }
    }
    // Derive forward from the actual imported feet, independent of FBX axis conversion.
    const auto& Ref=Skin->GetRefSkeleton();
    TArray<FTransform> Rest=Ref.GetRefBonePose();
    for(int32 I=0;I<Rest.Num();++I)
        if(Ref.GetParentIndex(I)>=0)Rest[I]*=Rest[Ref.GetParentIndex(I)];
    FVector Forward=FVector::ZeroVector;
    for(const TCHAR* Suffix:{TEXT("_l"),TEXT("_r")})
    {
        const int32 Foot=Ref.FindBoneIndex(FName(*(FString(TEXT("foot"))+Suffix)));
        const int32 Toe=Ref.FindBoneIndex(FName(*(FString(TEXT("ball"))+Suffix)));
        if(Foot!=INDEX_NONE&&Toe!=INDEX_NONE)Forward+=Rest[Toe].GetLocation()-Rest[Foot].GetLocation();
    }
    if(!Forward.IsNearlyZero())GetMesh()->SetRelativeRotation(FRotator(0,-Forward.Rotation().Yaw,0));
    CacheInitialMeshOffset(GetMesh()->GetRelativeLocation(),GetMesh()->GetRelativeRotation());
    GetMesh()->SetSkeletalMesh(Skin);
    GetMesh()->SetAnimInstanceClass(UFatZombieAnimInstance::StaticClass());
    GetMesh()->VisibilityBasedAnimTickOption=HasAuthority()?EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones:
        EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
    if(!IsMonsterDead())GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Visibility,ECR_Ignore);
    Combat->HitClip=Clips[int32(EDNAction::Hit)];
    GetMesh()->SuspendClothingSimulation();
    GetMesh()->ClothBlendWeight=0.f;
    bLoaded=true;Loading.Reset();UpdateWard();Present(0.f);
}
bool ADrownedNunLord::IsMonsterControlled() const
{
    const auto* S=Combat->ResolveStatusComponent();
    return Motion.Action==EDNAction::Hit||Motion.Action==EDNAction::Stun||Motion.Action==EDNAction::Push||
        Combat->StunSecondsRemaining()>0.f||(S&&(S->IsFrozen()||S->IsPetrified()||S->IsStunned()));
}
bool ADrownedNunLord::IsMonsterBusy() const {return !bLoaded||IsMonsterDead()||Casting()||IsMonsterControlled();}
bool ADrownedNunLord::GetMonsterVitals(float& Current,float& Max,FText& Name) const
{ Current=Health;Max=MaxHealth;Name=FText::FromString(TEXT("溺亡修女"));return true; }
void ADrownedNunLord::SetMonsterLocomotion(bool bMoving,bool bReturning)
{
    if(!HasAuthority()||IsMonsterBusy())return;
    GetCharacterMovement()->MaxWalkSpeed=WalkSpeed;
    EDNAction Next=bMoving?EDNAction::Move:EDNAction::Idle;
    if(Next!=Motion.Action)Enter(Next);
}
void ADrownedNunLord::OnMonsterReachedHome()
{
    if(!HasAuthority()||IsMonsterDead())return;
    Health=MaxHealth;Combat->ResetToughnessOnReturnHome();Target.Reset();
    ResetWard();NextArc=NextFont=0.;Flights.Reset();ForceNetUpdate();
    if(!IsMonsterControlled())Enter(EDNAction::Idle);
}
void ADrownedNunLord::Enter(EDNAction Next)
{
    if(!HasAuthority()||Motion.Action==EDNAction::Death)return;
    HitSet.Reset();LastAge=0.f;bContact=false;
    if(Next<EDNAction::Drive)Locked.Reset();
    Motion.Action=Next;Motion.Start=Clock();Motion.ElapsedMs=0;++Motion.Serial;
    Motion.Yaw=GetActorRotation().Yaw;
    Motion.Origin=GetActorLocation()-FVector(0,0,GetCapsuleComponent()->GetScaledCapsuleHalfHeight()+2.15f);
    Motion.Limits.Reset(); Motion.Bed.Reset();
    auto* Move=GetCharacterMovement();Move->bOrientRotationToMovement=Next<=EDNAction::Move;
    if(Next>=EDNAction::Hit)
    {
        if(auto* AI=Cast<AMonsterAIController>(GetController()))AI->StopMovement();
        if(Move->IsMovingOnGround())Move->StopMovementImmediately();
    }
    if(Next==EDNAction::Death)
    {
        Target.Reset();Flights.Reset();Move->DisableMovement();GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        if(GetNetMode()==NM_DedicatedServer||IsRunningDedicatedServer())
            GetMesh()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        else
            GetMesh()->SetCollisionResponseToChannel(ECC_Visibility,ECR_Ignore);
        if(auto* AI=Cast<AMonsterAIController>(GetController()))AI->UpdateKnowledge();
        SetLifeSpan(FMath::Max(4.f,CorpseSeconds));
    }
    if(Casting())CaptureLimits();
    ForceNetUpdate();OnRep_Motion();
}
void ADrownedNunLord::CancelMonsterAttack()
{
    if(HasAuthority()&&Casting())Enter(EDNAction::Idle);
}
void ADrownedNunLord::InterruptMonsterAttack(float Seconds)
{
    if(!HasAuthority()||IsMonsterDead())return;
    const auto* S=Combat->ResolveStatusComponent();
    bool bStun=Combat->StunSecondsRemaining()>0.f||(S&&S->IsStunned());
    // While her water ward holds, light flinches never interrupt attacks or movement (only hard stun/CC does).
    if(!bStun&&IsWardActive())return;
    UnlockAt=FMath::Max(UnlockAt,Clock()+FMath::Max(.18f,Seconds));
    if(bStun&&Motion.Action==EDNAction::Stun)return;
    if(!bStun&&Motion.Action==EDNAction::Push)return;
    Enter(bStun?EDNAction::Stun:EDNAction::Hit);
}
void ADrownedNunLord::FinishMonsterHitReaction()
{
    if(HasAuthority()&&!IsMonsterDead()&&Clock()>=UnlockAt &&
        (Motion.Action==EDNAction::Hit||Motion.Action==EDNAction::Stun||Motion.Action==EDNAction::Push))Enter(EDNAction::Idle);
}
bool ADrownedNunLord::TryStartMonsterKnockdown(APawn* Attacker,const FVector& V,float)
{
    if(!HasAuthority()||IsMonsterDead()||IsWardActive())return false;
    Combat->ReceiveDirectedKnockback(Attacker,V.GetSafeNormal2D(),FMath::Clamp(float(V.Size2D())*.17f,84.f,220.f));
    return true;
}
void ADrownedNunLord::LaunchCharacter(FVector V,bool,bool)
{
    if(!V.ContainsNaN())TryStartMonsterKnockdown(nullptr,V,0.f);
}
void ADrownedNunLord::GroundedPush()
{
    if(!HasAuthority()||IsMonsterDead()||Motion.Action==EDNAction::Stun||IsWardActive())return;
    UnlockAt=FMath::Max(UnlockAt,Clock()+1.4);
    Enter(EDNAction::Push);
}
void ADrownedNunLord::Tick(float Dt)
{
    Super::Tick(Dt);
    if(!bLoaded)return;
    const double Now=Clock();
    if(bWardRegistered||WardBreakBurstRemaining>0.f||ActiveDropletCount>0)UpdateWard(Dt);
    if(bWaveLive)AdvanceBurst();
    const float Age=FMath::Max(0.f,float(Now-Motion.Start));
    if(HasAuthority()&&GetNetMode()!=NM_Standalone&&Age*1000.f>=Motion.ElapsedMs+230&&
        (!IsMonsterDead()||Motion.ElapsedMs<3600u))
        Motion.ElapsedMs=uint32(Age*1000.f);
    if(IsMonsterDead()&&GetNetMode()==NM_DedicatedServer&&Age>=3.6f)
    {
        // Keep enough age for late replicas to land on the final pose, then retire.
        Motion.ElapsedMs=3600u;
        ForceNetUpdate();GetMesh()->SetComponentTickEnabled(false);SetActorTickEnabled(false);
        return;
    }
    if(HasAuthority()&&!IsMonsterDead())
    {
        const auto* S=Combat->ResolveStatusComponent();
        const bool bFrozen=S&&(S->IsFrozen()||S->IsPetrified());
        const bool bStun=Combat->StunSecondsRemaining()>0.f||(S&&S->IsStunned());
        if(Casting())
        {
            if(bFrozen||bStun)InterruptMonsterAttack(.2f);
            else
            {
                const uint16 Before=Motion.Serial;
                const float ActionTime=Motion.Action==EDNAction::Votive?Age*DNBalance::RiseRate:Age;
                StepAttack(LastAge,ActionTime);
                if(Motion.Serial==Before)LastAge=ActionTime;
            }
        }
        else if(bStun&&Motion.Action!=EDNAction::Stun)InterruptMonsterAttack(.1f);
        else if(Motion.Action>=EDNAction::Hit&&!bFrozen&&!bStun&&Now>=UnlockAt)
        {
            Combat->FinishReaction();
            FinishMonsterHitReaction();
        }
        if(!Flights.IsEmpty())StepFlights();
    }
    Present(Dt);
}
float ADrownedNunLord::TakeDamage(float Damage,const FDamageEvent& Event,AController* EventInstigator,AActor* Causer)
{
    if(!HasAuthority()||IsMonsterDead()||Damage<=0.f||!CanBeDamaged())return 0.f;
    const bool bOneHit=UDevelopmentTuningSubsystem::ShouldOneHitKill(this,EventInstigator,Causer);
    if(bOneHit)
    {
        WardHealth=0.f;
        Damage=Health;
    }
    else
    {
        Damage=CombatFormulaRuntime::MitigateMonster(this,Damage,
            Event.DamageTypeClass?Event.DamageTypeClass->GetDefaultObject<UDamageType>():nullptr,Causer);
    }
    if(Damage<=0.f)return 0.f;

    float AbsorbedByWard=0.f;
    if(!bOneHit&&IsWardActive())
    {
        AbsorbedByWard=FMath::Min(WardHealth,Damage);
        WardHealth=FMath::Max(0.f,WardHealth-AbsorbedByWard);
        Damage-=AbsorbedByWard;

        APawn* Attacker=MonsterTargeting::DamageSourcePawn(EventInstigator,Causer);
        Combat->Threat.Record(this,Attacker,AbsorbedByWard);
        if(MonsterTargeting::CanAcquireOpponent(Attacker)&&!Target.IsValid())Target=Attacker;
        FVector HitPos=GetActorLocation()+GetActorForwardVector()*DNBalance::WardRadius;
        if(Event.IsOfType(FPointDamageEvent::ClassID))
        {
            const auto& Pt=static_cast<const FPointDamageEvent&>(Event);
            if(!Pt.HitInfo.ImpactPoint.IsNearlyZero())HitPos=Pt.HitInfo.ImpactPoint;
            else if(!Pt.ShotDirection.IsNearlyZero())HitPos=GetActorLocation()-Pt.ShotDirection.GetSafeNormal()*DNBalance::WardRadius;
        }
        else if(Event.IsOfType(FRadialDamageEvent::ClassID))
        {
            HitPos=static_cast<const FRadialDamageEvent&>(Event).Origin;
        }
        else if(IsValid(Attacker))
        {
            HitPos=Attacker->GetActorLocation()+FVector(0,0,50.f);
        }
        else if(IsValid(Causer))
        {
            HitPos=Causer->GetActorLocation();
        }
        const FVector Axis=DNBalance::WardAxes();
        const FVector Radial=((HitPos-GetActorLocation())/Axis).GetSafeNormal(UE_SMALL_NUMBER,GetActorForwardVector());
        LastWardHitRadial=Radial;
        const double Now=Clock();
        const bool bBroke=(WardHealth<=0.01f);
        if(bBroke||(Now-LastWardNonBulletRpc>=.045))
        {
            LastWardNonBulletRpc=Now;
            // Pass 0.f for Absorbed so MulticastWardContact drives visual/audio feedback without duplicating
            // the damage number already emitted by TakeDamage's caller.
            MulticastWardContact(Attacker,GetActorLocation()+Axis*Radial,Radial,Now,0.f);
        }
        if(bBroke)
        {
            WardHealth=0.f;
            UpdateWard();
            BeginBurst();
        }
        ForceNetUpdate();
        // Fully absorbed by Ward: keep moving and attacking normally without flinching!
        if(Damage<=0.01f)
        {
            if(auto* AI=Cast<AMonsterAIController>(GetController()))AI->RememberDamage(Attacker);
            return AbsorbedByWard;
        }
    }

    const float Applied=FMath::Min(Health,Damage);
    Health-=Applied;
    Super::TakeDamage(Applied,Event,EventInstigator,Causer);
    if(Health<=0.f)
    {
        if(Motion.Action!=EDNAction::Death)
        {
            Enter(EDNAction::Death);
            ColdSteelSkills::NotifyKillByOwner(GetGameInstance(),EventInstigator,this);
            ColdSteelSkills::AwardKillByOwner(GetGameInstance(),EventInstigator,this,ExperienceReward);
        }
    }
    else Combat->ReceiveHit(Applied,MonsterTargeting::DamageSourcePawn(EventInstigator,Causer),
        MonsterToughness::FormOf(Event.DamageTypeClass));
    return AbsorbedByWard+Applied;
}
