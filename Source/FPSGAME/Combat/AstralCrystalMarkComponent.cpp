#include "AstralCrystalMarkComponent.h"
#include "../Audio/ColdSteelSpatialAudio.h"
#include "../Skills/IlluminationMarkComponent.h"
#include "CombatStatusFormula.h"
#include "CoreCombatFormula.h"
#include "CombatFormulaRuntime.h"
#include "FPSAttackQuery.h"
#include "../Skills/MagicOcclusion.h"
#include "../Weapons/Kukri/AstralEclipseRune.h"
#include "../Weapons/FPSMeleeLightningComponent.h"
#include "../Skills/ColdSteelSkillTypes.h"
#include "../Skills/ShadowStepTypes.h"
#include "../Skills/SwordUppercutTuning.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../UI/StatusEffectsComponent.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "Engine/OverlapResult.h"
#include "GameFramework/Character.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/Pawn.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundBase.h"
#include "TimerManager.h"

namespace
{
bool IsTargetAlive(const AActor* Actor)
{
    if(!IsValid(Actor)||Actor->IsActorBeingDestroyed())return false;
    if(const auto* Combat=Actor->FindComponentByClass<UMonsterCombatComponent>();Combat&&Combat->IsDead())return false;
    if(const auto* Health=Actor->FindComponentByClass<UFPSCombatHealthComponent>();Health&&Health->IsDead())return false;
    return true;
}

UStaticMeshComponent* MakeTransientVFXMesh(AActor* Owner,UStaticMesh* Mesh,UMaterialInterface* Mat)
{
    if(!Owner||!Mesh||!Mat||Owner->GetNetMode()==NM_DedicatedServer)return nullptr;
    auto* Comp=NewObject<UStaticMeshComponent>(Owner,NAME_None,RF_Transient);
    Owner->AddInstanceComponent(Comp);
    Comp->SetStaticMesh(Mesh);
    Comp->SetMaterial(0,Mat);
    Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Comp->SetGenerateOverlapEvents(false);
    Comp->SetCanEverAffectNavigation(false);
    Comp->SetCastShadow(false);
    Comp->SetReceivesDecals(false);
    Comp->bVisibleInRayTracing=false;
    Comp->bAffectDistanceFieldLighting=false;
    Comp->bAffectDynamicIndirectLighting=false;
    Comp->LDMaxDrawDistance=3500.f;
    Comp->RegisterComponent();
    return Comp;
}
}

UAstralCrystalMarkComponent::UAstralCrystalMarkComponent()
{
    SetIsReplicatedByDefault(true);
    PrimaryComponentTick.bCanEverTick=true;
    PrimaryComponentTick.bStartWithTickEnabled=false;
    PrimaryComponentTick.TickGroup=TG_PostUpdateWork;
}

void UAstralCrystalMarkComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(UAstralCrystalMarkComponent,Stacks);
    DOREPLIFETIME(UAstralCrystalMarkComponent,ExpiresAt);
    DOREPLIFETIME(UAstralCrystalMarkComponent,LocalAnchor);
    DOREPLIFETIME(UAstralCrystalMarkComponent,DetonationRevision);
    DOREPLIFETIME(UAstralCrystalMarkComponent,LastDetonationServerTime);
    DOREPLIFETIME(UAstralCrystalMarkComponent,LastDetonationStacks);
    DOREPLIFETIME(UAstralCrystalMarkComponent,LastRefractTargets);
    DOREPLIFETIME(UAstralCrystalMarkComponent,LastDetonationAttacker);
}

UAstralCrystalMarkComponent* UAstralCrystalMarkComponent::GetOrAdd(AActor* Target)
{
    if(!IsValid(Target))return nullptr;
    if(auto* Existing=Target->FindComponentByClass<UAstralCrystalMarkComponent>())return Existing;
    auto* Created=NewObject<UAstralCrystalMarkComponent>(Target);
    Target->AddInstanceComponent(Created);
    Created->RegisterComponent();
    return Created;
}

double UAstralCrystalMarkComponent::Clock() const
{
    const auto* World=GetWorld();
    if(const auto* GS=World?World->GetGameState():nullptr)return GS->GetServerWorldTimeSeconds();
    return World?World->GetTimeSeconds():0.;
}

uint8 UAstralCrystalMarkComponent::StackCount() const
{
    return Remaining()>0.f?Stacks:0;
}

float UAstralCrystalMarkComponent::Remaining() const
{
    return Stacks>0?float(FMath::Max(0.,ExpiresAt-Clock())):0.f;
}

float UAstralCrystalMarkComponent::ToughnessMultiplier(const AActor* Victim)
{
    if(!IsValid(Victim))return 1.f;
    const auto* Mark=Victim->FindComponentByClass<UAstralCrystalMarkComponent>();
    const uint8 Count=Mark?Mark->StackCount():0;
    return Count>0?(1.f+AstralEclipseRune::ToughnessPerStack*float(Count)):1.f;
}

bool UAstralCrystalMarkComponent::IsDetonatingMeta(uint8 AttackMeta)
{
    return AttackMeta==0x10
        ||AttackMeta==SwordUppercut::AttackMeta
        ||AttackMeta==0x16
        ||ShadowStep::IsMeta(AttackMeta)
        ||AttackMeta==0x20
        ||(AttackMeta&0x80)!=0;
}

bool UAstralCrystalMarkComponent::IsDuplicateAttack(uint32 Serial,const FString& Instance) const
{
    if(!Serial)return false;
    return SeenAttacks.ContainsByPredicate([&](const FSeenAttack& Entry)
    {return Entry.Serial==Serial&&Entry.Instance==Instance;});
}

void UAstralCrystalMarkComponent::RecordAttack(uint32 Serial,const FString& Instance)
{
    if(!Serial)return;
    if(SeenAttacks.Num()>=12)SeenAttacks.RemoveAt(0);
    SeenAttacks.Add({Serial,Instance});
}

void UAstralCrystalMarkComponent::AddRefractedStacks(int32 Count)
{
    AActor* Victim=GetOwner();
    if(!IsTargetAlive(Victim)||!Victim->HasAuthority()||Count<=0)return;
    if(const auto* Status=Victim->FindComponentByClass<UCombatStatusFormula>();Status&&Status->IsImmune())return;
    const double Now=Clock();
    if(Stacks>0&&ExpiresAt<=Now)Stacks=0;
    const float Duration=FMath::Max(0.1f,AstralEclipseRune::MarkDurationSeconds*UCombatStatusFormula::DebuffDurationMultiplier(Victim));
    Stacks=uint8(FMath::Min<int32>(AstralEclipseRune::MaxStacks,int32(Stacks)+Count));
    ExpiresAt=Now+Duration;
    if(LocalAnchor.IsNearlyZero())LocalAnchor=FVector(0.f,0.f,35.f);
    if(UWorld* World=GetWorld())
        World->GetTimerManager().SetTimer(ExpireTimer,this,&UAstralCrystalMarkComponent::Clear,Duration,false);
    UStatusEffectsComponent::GetOrCreate(Victim)->SetTimed(AstralEclipseRune::StatusEffectType,Duration,Stacks);
    OnRep_State();
    Victim->ForceNetUpdate();
}

void UAstralCrystalMarkComponent::OnAstralHit(AActor* Victim,AActor* Shooter,UColdSteelStatusModel* ShooterModel,
    const FColdSteelSkillShot& Shot,const FHitResult& Hit,bool bCritical,const FVector& Direction)
{
    if(!IsTargetAlive(Victim)||!Victim->HasAuthority()||!Shooter||!Shooter->HasAuthority())return;
    if(const auto* Status=Victim->FindComponentByClass<UCombatStatusFormula>();Status&&Status->IsImmune())return;
    if(!UFPSMeleeLightningComponent::IsEnemy(Victim,Shooter))return;

    auto* Mark=GetOrAdd(Victim);
    if(!Mark)return;

    const double Now=Mark->Clock();
    if(Mark->Stacks>0&&Mark->ExpiresAt<=Now)Mark->Stacks=0;

    const uint32 Serial=Shot.MasteryAttackSerial?Shot.MasteryAttackSerial:(Shot.KukriAttackSerial?Shot.KukriAttackSerial:Shot.ShadowStepSerial);
    if(Mark->IsDuplicateAttack(Serial,Shot.ItemInstance))return;
    Mark->RecordAttack(Serial,Shot.ItemInstance);

    const float Duration=FMath::Max(0.1f,AstralEclipseRune::MarkDurationSeconds*UCombatStatusFormula::DebuffDurationMultiplier(Victim));
    const int32 Gain=bCritical?2:1;
    Mark->Stacks=uint8(FMath::Min<int32>(AstralEclipseRune::MaxStacks,int32(Mark->Stacks)+Gain));
    Mark->ExpiresAt=Now+Duration;
    if(!Hit.ImpactPoint.IsNearlyZero())
        Mark->LocalAnchor=Victim->GetActorTransform().InverseTransformPosition(Hit.ImpactPoint);
    else if(Mark->LocalAnchor.IsNearlyZero())
        Mark->LocalAnchor=FVector(0.f,0.f,35.f);

    if(UWorld* World=Mark->GetWorld())
        World->GetTimerManager().SetTimer(Mark->ExpireTimer,Mark,&UAstralCrystalMarkComponent::Clear,Duration,false);

    const bool bFull=(Mark->Stacks>=AstralEclipseRune::MaxStacks);
    const bool bManual=(Mark->Stacks>=AstralEclipseRune::ManualDetonateMinStacks&&IsDetonatingMeta(Shot.AttackMeta));
    const bool bCooldownReady=(Now-Mark->LastDetonationAt)>=AstralEclipseRune::DetonateCooldownSeconds;

    if((bFull||bManual)&&bCooldownReady)
    {
        const uint8 Consumed=Mark->Stacks;
        Mark->Stacks=0;
        Mark->ExpiresAt=0.;
        Mark->LastDetonationAt=Now;
        if(UWorld* World=Mark->GetWorld())World->GetTimerManager().ClearTimer(Mark->ExpireTimer);
        if(auto* Display=Victim->FindComponentByClass<UStatusEffectsComponent>())
            Display->Remove(AstralEclipseRune::StatusEffectType);

        const double PanelSum=Shot.DamagePanel.BasePhysical+Shot.DamagePanel.BaseMagic;
        const float BasePanel=float(PanelSum>0.?PanelSum:Shot.DamagePanel.Total());
        const float RawBurst=AstralEclipseRune::DetonateDamagePerStackRatio*float(Consumed)*BasePanel;
        const float CritChancePct=CoreCombatFormula::CriticalChance(Shot.CriticalChance,CombatFormulaRuntime::MonsterCriticalResistance(Victim));
        const bool bBurstCrit=UIlluminationMarkComponent::IsCalibrated(Victim)||(CritChancePct>0.f)&&(FMath::FRand()*100.f<CritChancePct);
        const float BurstDamage=RawBurst*(bBurstCrit&&Shot.CriticalDamageBonus>0.f?(1.f+Shot.CriticalDamageBonus):1.f);
        Mark->LastDetonationDamage=BurstDamage;

        auto* InstigatorCtrl=Cast<APawn>(Shooter)?Cast<APawn>(Shooter)->GetController():nullptr;
        const FVector StrikeDir=Direction.IsNearlyZero()?FVector::ForwardVector:Direction.GetSafeNormal();
        const float FixedPoise=AstralEclipseRune::DetonateToughnessPerStack*float(Consumed);
        UWorld* BurstWorld=Victim->GetWorld();
        const FVector Origin=Victim->GetActorLocation();

        if(BurstDamage>0.f||FixedPoise>0.f)
        {
            CombatFormulaRuntime::WeaponHit MagicHit;
            MagicHit.Target=Victim;
            MagicHit.bMelee=true;
            MagicHit.Incoming.AddedMagic=BurstDamage;
            MagicHit.MagicPenetration=Shot.MagicPenetration;
            TGuardValue<CombatFormulaRuntime::WeaponHit*> MagicScope(CombatFormulaRuntime::ActiveWeaponHit,&MagicHit);
            auto ApplyMagic=[&]()
            {
                return UGameplayStatics::ApplyPointDamage(Victim,BurstDamage,StrikeDir,Hit,InstigatorCtrl,Shooter,nullptr);
            };
            if(auto* Combat=Victim->FindComponentByClass<UMonsterCombatComponent>())
                Combat->ApplyHitWithToughnessScale(1.f,ApplyMagic,FixedPoise);
            else
                ApplyMagic();
        }

        TArray<FVector_NetQuantize10> RefractTargets;
        if(Consumed>=AstralEclipseRune::MaxStacks)
        {
            const float MaxDistSq=FMath::Square(AstralEclipseRune::RefractRadiusCM);
            struct FCandidate { AActor* Actor; float DistSq; };
            TArray<FCandidate> Candidates;
            if(BurstWorld)
            {
                FFPSAttackQuery Sight(SCENE_QUERY_STAT(AstralRefraction),true,Shooter);
                if(IsValid(Victim))Sight.AddIgnoredActor(Victim);
                TArray<FOverlapResult> Bodies;
                BurstWorld->OverlapMultiByObjectType(Bodies,Origin,FQuat::Identity,
                    FCollisionObjectQueryParams(FCollisionObjectQueryParams::AllDynamicObjects),
                    FCollisionShape::MakeSphere(AstralEclipseRune::RefractRadiusCM),Sight);
                TSet<AActor*> Seen;
                for(const auto& Body:Bodies)
                {
                    AActor* Cand=Body.GetActor();
                    if(!Cand||Cand==Victim||Cand==Shooter||Seen.Contains(Cand))continue;
                    Seen.Add(Cand);
                    const float DistSq=float(FVector::DistSquared(Cand->GetActorLocation(),Origin));
                    if(DistSq<=MaxDistSq&&UFPSMeleeLightningComponent::IsEnemy(Cand,Shooter)
                        &&MagicOcclusion::HasExposure(BurstWorld,Cand,Origin,Sight,Shooter))
                        Candidates.Add({Cand,DistSq});
                }
            }
            Candidates.Sort([](const FCandidate& A,const FCandidate& B){return A.DistSq<B.DistSq;});
            const int32 RefractCount=FMath::Min(AstralEclipseRune::RefractMaxTargets,Candidates.Num());
            const float BaseRefract=BurstDamage*AstralEclipseRune::RefractDamageRatio;
            for(int32 I=0;I<RefractCount;++I)
            {
                AActor* Cand=Candidates[I].Actor;
                if(!IsTargetAlive(Cand))continue;
                const float RefractDmg=!bBurstCrit && UIlluminationMarkComponent::IsCalibrated(Cand)
                    ? BaseRefract*(1.f+FMath::Max(0.f,Shot.CriticalDamageBonus)):BaseRefract;
                RefractTargets.Add(FVector_NetQuantize10(Cand->GetActorLocation()+FVector(0.f,0.f,40.f)));
                const FVector BeamDir=(Cand->GetActorLocation()-Origin).GetSafeNormal();
                FHitResult RefractHit(Cand,nullptr,Cand->GetActorLocation(),-BeamDir);
                CombatFormulaRuntime::WeaponHit RefractScopeHit;
                RefractScopeHit.Target=Cand;
                RefractScopeHit.bMelee=true;
                RefractScopeHit.Incoming.AddedMagic=RefractDmg;
                RefractScopeHit.MagicPenetration=Shot.MagicPenetration;
                TGuardValue<CombatFormulaRuntime::WeaponHit*> RefractScope(CombatFormulaRuntime::ActiveWeaponHit,&RefractScopeHit);
                auto ApplyRefract=[&]()
                {
                    return UGameplayStatics::ApplyPointDamage(Cand,RefractDmg,BeamDir.IsNearlyZero()?FVector::ForwardVector:BeamDir,
                        RefractHit,InstigatorCtrl,Shooter,nullptr);
                };
                if(auto* CandCombat=Cand->FindComponentByClass<UMonsterCombatComponent>())
                {
                    CandCombat->ApplyHitWithReactionScale(0.f,[&]()
                    {return CandCombat->ApplyHitWithToughnessScale(1.f,ApplyRefract,AstralEclipseRune::RefractToughness);});
                }
                else ApplyRefract();

                if(IsTargetAlive(Cand))
                {
                    if(auto* CandMark=GetOrAdd(Cand))
                        CandMark->AddRefractedStacks(AstralEclipseRune::RefractGrantStacks);
                }
            }
        }

        // Astral Reflux: once per detonation, refund stamina & reduce running martial cooldowns.
        if(ShooterModel)
        {
            ShooterModel->RestoreCombatStamina(AstralEclipseRune::RefluxStamina);
            ShooterModel->ReduceMartialCooldowns(AstralEclipseRune::RefluxCooldownSeconds);
        }
        if(const auto* ShooterPawn=Cast<APawn>(Shooter);ShooterPawn&&!ShooterPawn->IsLocallyControlled())
        {
            if(auto* PS=const_cast<APawn*>(ShooterPawn)->GetPlayerState<AColdSteelPlayerState>())
                PS->ClientAstralEclipseReward(AstralEclipseRune::RefluxStamina,AstralEclipseRune::RefluxCooldownSeconds);
        }

        if(!IsValid(Victim)||!IsValid(Mark))return;
        Mark->LastRefractTargets=MoveTemp(RefractTargets);
        Mark->LastDetonationStacks=Consumed;
        Mark->LastDetonationServerTime=Now;
        Mark->LastDetonationAttacker=Shooter;
        ++Mark->DetonationRevision;
        if(Mark->DetonationRevision==0)Mark->DetonationRevision=1;
        Mark->OnRep_State();
        Victim->ForceNetUpdate();
        return;
    }

    UStatusEffectsComponent::GetOrCreate(Victim)->SetTimed(AstralEclipseRune::StatusEffectType,Duration,Mark->Stacks);
    Mark->OnRep_State();
    Victim->ForceNetUpdate();
}

void UAstralCrystalMarkComponent::Clear()
{
    AActor* Owner=GetOwner();
    if(!Owner)return;
    if(Owner->HasAuthority())
    {
        Stacks=0;
        ExpiresAt=0.;
        if(UWorld* World=GetWorld())World->GetTimerManager().ClearTimer(ExpireTimer);
        if(auto* Display=Owner->FindComponentByClass<UStatusEffectsComponent>())
            Display->Remove(AstralEclipseRune::StatusEffectType);
        ShownDetonationRevision=DetonationRevision;
        ClearBurstFX();
        OnRep_State();
        Owner->ForceNetUpdate();
        return;
    }
    HidePersistentVisuals();
    ShownDetonationRevision=DetonationRevision;
    ClearBurstFX();
    SetComponentTickEnabled(ShouldTickVisuals());
}

void UAstralCrystalMarkComponent::OnRep_State()
{
    AActor* Owner=GetOwner();
    if(!Owner)return;
    const float Left=Remaining();
    const bool bHasActiveMark=(Stacks>0&&Left>0.f);

    if(!Owner->HasAuthority())
    {
        if(bHasActiveMark)
            UStatusEffectsComponent::GetOrCreate(Owner)->SetTimed(AstralEclipseRune::StatusEffectType,Left,Stacks);
        else if(auto* Display=Owner->FindComponentByClass<UStatusEffectsComponent>())
            Display->Remove(AstralEclipseRune::StatusEffectType);
    }

    if(GetNetMode()==NM_DedicatedServer)
    {
        SetComponentTickEnabled(false);
        return;
    }

    if(!bHasActiveMark)
    {
        HidePersistentVisuals();
        if(ShownDetonationRevision!=DetonationRevision&&LastDetonationServerTime>0.&&(Clock()-LastDetonationServerTime)>1.0)
            ShownDetonationRevision=DetonationRevision;
    }
    if(bHasActiveMark||ShownDetonationRevision!=DetonationRevision)
    {
        if(!bAssetsReady)RequestVisuals();
        EnsureVisuals();
    }
    SetComponentTickEnabled(ShouldTickVisuals());
}

bool UAstralCrystalMarkComponent::ShouldTickVisuals() const
{
    if(GetNetMode()==NM_DedicatedServer)return false;
    return (Remaining()>0.f&&Stacks>0)||BurstAge>=0.f||(ShownDetonationRevision!=DetonationRevision);
}

void UAstralCrystalMarkComponent::RequestVisuals()
{
    if(bAssetsRequested||GetNetMode()==NM_DedicatedServer)return;
    bAssetsRequested=true;
    TArray<FSoftObjectPath> Paths{
        FSoftObjectPath(AstralEclipseRune::ClusterSMesh),
        FSoftObjectPath(AstralEclipseRune::ClusterMMesh),
        FSoftObjectPath(AstralEclipseRune::CrownLMesh),
        FSoftObjectPath(AstralEclipseRune::CrescentRingMesh),
        FSoftObjectPath(AstralEclipseRune::ShardNeedleMesh),
        FSoftObjectPath(AstralEclipseRune::ShockRingMesh),
        FSoftObjectPath(AstralEclipseRune::CrystalMarkMaterial),
        FSoftObjectPath(AstralEclipseRune::CrescentRingMaterial),
        FSoftObjectPath(AstralEclipseRune::ShatterWaveMaterial),
        FSoftObjectPath(AstralEclipseRune::PrismNeedleMaterial),
        FSoftObjectPath(AstralEclipseRune::ImpactSound),
    };
    auto ResolveAll=[](UAstralCrystalMarkComponent* Self)->bool
    {
        Self->MeshClusterS=Cast<UStaticMesh>(FSoftObjectPath(AstralEclipseRune::ClusterSMesh).ResolveObject());
        Self->MeshClusterM=Cast<UStaticMesh>(FSoftObjectPath(AstralEclipseRune::ClusterMMesh).ResolveObject());
        Self->MeshCrownL=Cast<UStaticMesh>(FSoftObjectPath(AstralEclipseRune::CrownLMesh).ResolveObject());
        Self->MeshCrescentRing=Cast<UStaticMesh>(FSoftObjectPath(AstralEclipseRune::CrescentRingMesh).ResolveObject());
        Self->MeshShardNeedle=Cast<UStaticMesh>(FSoftObjectPath(AstralEclipseRune::ShardNeedleMesh).ResolveObject());
        Self->MeshShockRing=Cast<UStaticMesh>(FSoftObjectPath(AstralEclipseRune::ShockRingMesh).ResolveObject());
        Self->MatCrystalMark=Cast<UMaterialInterface>(FSoftObjectPath(AstralEclipseRune::CrystalMarkMaterial).ResolveObject());
        Self->MatCrescentRing=Cast<UMaterialInterface>(FSoftObjectPath(AstralEclipseRune::CrescentRingMaterial).ResolveObject());
        Self->MatShatterWave=Cast<UMaterialInterface>(FSoftObjectPath(AstralEclipseRune::ShatterWaveMaterial).ResolveObject());
        Self->MatPrismNeedle=Cast<UMaterialInterface>(FSoftObjectPath(AstralEclipseRune::PrismNeedleMaterial).ResolveObject());
        Self->ShatterSound=Cast<USoundBase>(FSoftObjectPath(AstralEclipseRune::ImpactSound).ResolveObject());
        return Self->MeshClusterS&&Self->MeshClusterM&&Self->MeshCrownL&&Self->MeshCrescentRing
            &&Self->MeshShardNeedle&&Self->MeshShockRing&&Self->MatCrystalMark&&Self->MatCrescentRing
            &&Self->MatShatterWave&&Self->MatPrismNeedle;
    };
    if(ResolveAll(this))
    {
        bAssetsReady=true;
        EnsureVisuals();
        return;
    }
    TWeakObjectPtr<UAstralCrystalMarkComponent> Weak(this);
    AssetLoad=UAssetManager::GetStreamableManager().RequestAsyncLoad(Paths,FStreamableDelegate::CreateLambda([Weak,ResolveAll]()
    {
        if(!Weak.IsValid())return;
        auto* Self=Weak.Get();
        ResolveAll(Self);
        Self->bAssetsReady=true;
        Self->EnsureVisuals();
    }));
}

void UAstralCrystalMarkComponent::EnsureVisuals()
{
    if(GetNetMode()==NM_DedicatedServer||!bAssetsReady)return;
    AActor* Owner=GetOwner();
    if(!Owner)return;

    const float Left=Remaining();
    if(Stacks>0&&Left>0.f&&IsTargetAlive(Owner))
    {
        const uint8 DesiredTier=(Stacks>=5)?3:((Stacks>=3)?2:1);
        UStaticMesh* DesiredMesh=(DesiredTier==3)?MeshCrownL.Get():((DesiredTier==2)?MeshClusterM.Get():MeshClusterS.Get());
        if(!ClusterVisual&&DesiredMesh&&MatCrystalMark)
        {
            ClusterVisual=MakeTransientVFXMesh(Owner,DesiredMesh,MatCrystalMark);
            if(ClusterVisual)
            {
                ClusterMID=UMaterialInstanceDynamic::Create(MatCrystalMark,this);
                ClusterVisual->SetMaterial(0,ClusterMID);
                VisualTier=DesiredTier;
            }
        }
        else if(ClusterVisual&&VisualTier!=DesiredTier&&DesiredMesh)
        {
            ClusterVisual->SetStaticMesh(DesiredMesh);
            VisualTier=DesiredTier;
        }
        if(Stacks>=5&&!CrescentRingVisual&&MeshCrescentRing&&MatCrescentRing)
        {
            CrescentRingVisual=MakeTransientVFXMesh(Owner,MeshCrescentRing,MatCrescentRing);
            if(CrescentRingVisual)
            {
                CrescentRingMID=UMaterialInstanceDynamic::Create(MatCrescentRing,this);
                CrescentRingVisual->SetMaterial(0,CrescentRingMID);
            }
        }
        UpdatePersistentVisuals(Left);
    }

    if(ShownDetonationRevision!=DetonationRevision)
    {
        ShownDetonationRevision=DetonationRevision;
        const bool bStaleDetonation=LastDetonationServerTime>0.&&(Clock()-LastDetonationServerTime)>1.0;
        if(!bStaleDetonation)SpawnBurstFX();
    }
}

void UAstralCrystalMarkComponent::SpawnBurstFX()
{
    AActor* Owner=GetOwner();
    if(!Owner||GetNetMode()==NM_DedicatedServer||!bAssetsReady)return;
    ClearBurstFX();

    const FVector Origin=Owner->GetActorTransform().TransformPosition(LocalAnchor);
    if(ShatterSound)
        ColdSteelSpatialAudio::PlayAtLocation(this, ShatterSound, Origin, EColdSteelAudioTier::SkillAndMagic, LastDetonationStacks>=6?0.78f:0.55f, LastDetonationStacks>=6?1.04f:1.15f);

    if(MeshShockRing&&MatShatterWave)
    {
        BurstWaveVisual=MakeTransientVFXMesh(Owner,MeshShockRing,MatShatterWave);
        if(BurstWaveVisual)
        {
            BurstWaveVisual->SetWorldLocation(Origin);
            BurstWaveVisual->SetWorldRotation(FRotator(0.f,0.f,0.f));
            BurstWaveMID=UMaterialInstanceDynamic::Create(MatShatterWave,this);
            BurstWaveVisual->SetMaterial(0,BurstWaveMID);
        }
    }

    if(MeshShardNeedle&&MatPrismNeedle)
    {
        BurstBeamMID=UMaterialInstanceDynamic::Create(MatPrismNeedle,this);
        constexpr int32 ShardCount=10;
        for(int32 I=0;I<ShardCount;++I)
        {
            if(auto* S=MakeTransientVFXMesh(Owner,MeshShardNeedle,BurstBeamMID))
            {
                const float Ang=(float(I)/float(ShardCount))*2.f*PI;
                const FVector Dir(FMath::Cos(Ang)*0.88f,FMath::Sin(Ang)*0.88f,0.28f+0.25f*float(I%3));
                S->SetWorldLocation(Origin);
                S->SetWorldRotation(Dir.GetSafeNormal().Rotation());
                S->SetWorldScale3D(FVector(0.18f,0.03f,0.03f));
                BurstShards.Add(S);
                BurstShardDirs.Add(Dir.GetSafeNormal());
            }
        }
        for(const FVector_NetQuantize10& TargetPos:LastRefractTargets)
        {
            if(auto* Beam=MakeTransientVFXMesh(Owner,MeshShardNeedle,BurstBeamMID))
            {
                const FVector Delta=FVector(TargetPos)-Origin;
                const float Len=FMath::Max(10.f,float(Delta.Size()));
                Beam->SetWorldLocation(Origin);
                Beam->SetWorldRotation(Delta.GetSafeNormal().Rotation());
                Beam->SetWorldScale3D(FVector(Len/100.f,0.065f,0.065f));
                BurstBeams.Add(Beam);
            }
        }
        if(IsValid(LastDetonationAttacker))
        {
            for(int32 W=0;W<4;++W)
            {
                if(auto* Wisp=MakeTransientVFXMesh(Owner,MeshShardNeedle,BurstBeamMID))
                {
                    const FVector Start=Origin+FVector(FMath::Cos(W*1.57f)*28.f,FMath::Sin(W*1.57f)*28.f,18.f*float(W%2));
                    Wisp->SetWorldLocation(Start);
                    Wisp->SetWorldScale3D(FVector(0.12f,0.025f,0.025f));
                    RefluxWisps.Add(Wisp);
                    RefluxWispStarts.Add(Start);
                }
            }
        }
    }
    BurstAge=0.f;
    SetComponentTickEnabled(true);
}

void UAstralCrystalMarkComponent::UpdatePersistentVisuals(float Left)
{
    AActor* Owner=GetOwner();
    if(!Owner||!IsTargetAlive(Owner))return;
    const FVector Origin=Owner->GetActorTransform().TransformPosition(LocalAnchor);
    const float Fade=FMath::Clamp(Left/0.75f,0.f,1.f);
    const float Pulse=1.f+0.12f*FMath::Sin(float(FMath::Fmod(Clock(),1000.))*5.2f);
    if(ClusterVisual)
    {
        const float Scale=(Stacks>=5)?0.85f:((Stacks>=3)?0.72f:0.55f);
        ClusterVisual->SetWorldLocation(Origin);
        ClusterVisual->SetWorldScale3D(FVector(Scale));
        ClusterVisual->SetVisibility(true);
        if(ClusterMID)
        {
            ClusterMID->SetScalarParameterValue(TEXT("PulseStrength"),Pulse*(0.75f+0.15f*float(Stacks)));
            ClusterMID->SetScalarParameterValue(TEXT("OpacityScale"),0.88f*Fade);
        }
    }
    if(CrescentRingVisual)
    {
        const bool bShowRing=(Stacks>=5);
        CrescentRingVisual->SetVisibility(bShowRing);
        if(bShowRing)
        {
            FVector RingPos=Origin+FVector(0.f,0.f,45.f);
            if(const auto* Ch=Cast<ACharacter>(Owner))
                if(const auto* Cap=Ch->GetCapsuleComponent())
                    RingPos=Cap->GetComponentLocation()+FVector(0.f,0.f,Cap->GetScaledCapsuleHalfHeight()+24.f);
            CrescentRingVisual->SetWorldLocation(RingPos);
            CrescentRingVisual->SetWorldRotation(FRotator(0.f,float(FMath::Fmod(Clock(),1000.))*135.f,0.f));
            CrescentRingVisual->SetWorldScale3D(FVector(Stacks>=6?0.62f:0.48f));
            if(CrescentRingMID)CrescentRingMID->SetScalarParameterValue(TEXT("RingAlpha"),Fade);
        }
    }
}

void UAstralCrystalMarkComponent::UpdateBurstFX(float Delta)
{
    if(BurstAge<0.f)return;
    BurstAge+=Delta;
    constexpr float BurstDuration=0.55f;
    const float T=FMath::Clamp(BurstAge/BurstDuration,0.f,1.f);
    if(T>=1.f){ClearBurstFX();return;}

    AActor* Owner=GetOwner();
    const FVector Origin=Owner?Owner->GetActorTransform().TransformPosition(LocalAnchor):FVector::ZeroVector;
    if(BurstWaveVisual)
    {
        const float MaxScale=(LastDetonationStacks>=6)?2.9f:1.65f;
        const float S=FMath::Lerp(0.30f,MaxScale,FMath::Pow(T,0.55f));
        BurstWaveVisual->SetWorldScale3D(FVector(S,S,0.45f));
        if(BurstWaveMID)
        {
            BurstWaveMID->SetScalarParameterValue(TEXT("WaveProgress"),T);
            BurstWaveMID->SetScalarParameterValue(TEXT("WaveAlpha"),1.f-T);
        }
    }
    for(int32 I=0;I<BurstShards.Num();++I)
    {
        if(auto* S=BurstShards[I].Get();S&&BurstShardDirs.IsValidIndex(I))
        {
            const FVector Pos=Origin+BurstShardDirs[I]*(T*145.f);
            S->SetWorldLocation(Pos);
            S->SetWorldScale3D(FVector(0.18f*(1.f-0.5f*T),0.028f*(1.f-T),0.028f*(1.f-T)));
        }
    }
    if(BurstBeamMID)
    {
        BurstBeamMID->SetScalarParameterValue(TEXT("BeamProgress"),T);
        BurstBeamMID->SetScalarParameterValue(TEXT("BeamAlpha"),1.f-T*T);
    }
    const FVector AttackerPos=IsValid(LastDetonationAttacker)?(LastDetonationAttacker->GetActorLocation()+FVector(0.f,0.f,55.f)):Origin;
    for(int32 W=0;W<RefluxWisps.Num();++W)
    {
        if(auto* Wisp=RefluxWisps[W].Get();Wisp&&RefluxWispStarts.IsValidIndex(W))
        {
            const float U=FMath::Clamp((T-0.06f*float(W))/0.78f,0.f,1.f);
            const float Ease=U*U*(3.f-2.f*U);
            const FVector Pos=FMath::Lerp(RefluxWispStarts[W],AttackerPos,Ease)+FVector(0.f,0.f,FMath::Sin(Ease*PI)*45.f);
            Wisp->SetWorldLocation(Pos);
            const FVector Dir=(AttackerPos-RefluxWispStarts[W]).GetSafeNormal();
            if(!Dir.IsNearlyZero())Wisp->SetWorldRotation(Dir.Rotation());
            Wisp->SetVisibility(U>0.f&&U<1.f);
        }
    }
}

void UAstralCrystalMarkComponent::HidePersistentVisuals()
{
    if(ClusterVisual)ClusterVisual->SetVisibility(false);
    if(CrescentRingVisual)CrescentRingVisual->SetVisibility(false);
}

void UAstralCrystalMarkComponent::ClearBurstFX()
{
    BurstAge=-1.f;
    auto DestroyComp=[&](UStaticMeshComponent* Comp)
    {
        if(!IsValid(Comp))return;
        if(auto* Owner=Comp->GetOwner())Owner->RemoveInstanceComponent(Comp);
        Comp->DestroyComponent();
    };
    DestroyComp(BurstWaveVisual);BurstWaveVisual=nullptr;BurstWaveMID=nullptr;
    for(auto& S:BurstShards)DestroyComp(S);BurstShards.Reset();BurstShardDirs.Reset();
    for(auto& B:BurstBeams)DestroyComp(B);BurstBeams.Reset();BurstBeamMID=nullptr;
    for(auto& W:RefluxWisps)DestroyComp(W);RefluxWisps.Reset();RefluxWispStarts.Reset();
}

void UAstralCrystalMarkComponent::TickComponent(float Delta,ELevelTick Type,FActorComponentTickFunction* Function)
{
    Super::TickComponent(Delta,Type,Function);
    if(GetNetMode()==NM_DedicatedServer){SetComponentTickEnabled(false);return;}

    const float Left=Remaining();
    AActor* Owner=GetOwner();
    if((Stacks>0&&(Left<=0.f||!IsTargetAlive(Owner))))
    {
        if(Owner&&Owner->HasAuthority())Clear();
        HidePersistentVisuals();
    }
    else if(Stacks>0&&Left>0.f)
    {
        UpdatePersistentVisuals(Left);
    }

    UpdateBurstFX(Delta);
    if(!ShouldTickVisuals())SetComponentTickEnabled(false);
}

void UAstralCrystalMarkComponent::EndPlay(const EEndPlayReason::Type Reason)
{
    if(UWorld* World=GetWorld())World->GetTimerManager().ClearTimer(ExpireTimer);
    if(AssetLoad)AssetLoad->CancelHandle();
    AssetLoad.Reset();
    auto DestroyComp=[&](UStaticMeshComponent* Comp)
    {
        if(!IsValid(Comp))return;
        if(auto* Owner=Comp->GetOwner())Owner->RemoveInstanceComponent(Comp);
        Comp->DestroyComponent();
    };
    DestroyComp(ClusterVisual);ClusterVisual=nullptr;ClusterMID=nullptr;
    DestroyComp(CrescentRingVisual);CrescentRingVisual=nullptr;CrescentRingMID=nullptr;
    ClearBurstFX();
    Super::EndPlay(Reason);
}
