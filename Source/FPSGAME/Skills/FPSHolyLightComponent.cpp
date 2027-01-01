#include "FPSHolyLightComponent.h"
#include "../Audio/ColdSteelSpatialAudio.h"
#include "FPSHolyRenewalComponent.h"
#include "../Monsters/UnknownSpellCombat.h"
#include "../Monsters/UnknownHumanoid.h"
#include "PlayerSkillPreparation.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Monsters/BoundCongregateCaptureComponent.h"
#include "../Dungeons/WardBreakableGlass.h"
#include "FPSHolyLightEffect.h"
#include "HolyLightTargets.h"
#include "MagicOcclusion.h"
#include "FPSFireballComponent.h"
#include "../FPSGAMECharacter.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../Combat/CombatControlImmunity.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Weapons/RuneSwordComponent.h"
#include "Camera/CameraComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/OverlapResult.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "NiagaraSystem.h"
#include "Sound/SoundBase.h"
#include "NetCastUtils.h"

namespace
{
void ExecuteOffensiveSmite(APawn* Caster,AActor* Target,const FVector& Origin,UColdSteelStatusModel* Model,const FHolyLightCast& Spell,FHolyLightRewards& Rewards)
{
    if(!IsValid(Caster)||!IsValid(Target)||!Model)return;
    const FVector Center=Target->GetActorLocation();
    bool bPrimaryKilled=false;
    const bool bPrimaryHit=Model->ApplyHolyLightHit(Caster,Target,Origin,Spell,Spell.Damage,Rewards,true,Spell.SmiteToughness,&bPrimaryKilled);
    auto GrantKillReflux=[&]()
    {
        if(Spell.RefluxCooldownRefund>0.f||Spell.RefluxManaRefund>0.f)
        {
            Rewards.RefluxCooldownRefund=FMath::Max(Rewards.RefluxCooldownRefund,Spell.RefluxCooldownRefund);
            Rewards.RefluxManaRefund=FMath::Max(Rewards.RefluxManaRefund,Spell.RefluxManaRefund);
        }
    };
    if(bPrimaryKilled)GrantKillReflux();
    if(UnknownSpell::IsCaster(Caster)||!Caster->HasAuthority()||!Caster->IsPlayerControlled())return;
    if(bPrimaryHit&&!bPrimaryKilled&&IsValid(Target))
    {
        if(auto* Combat=Target->FindComponentByClass<UMonsterCombatComponent>();Combat&&!Combat->IsDead())
        {
            if(auto* S=UCombatStatusFormula::GetOrAdd(Target);S&&!S->IsImmune())
            {
                if(Spell.MagicShredRatio>0.f&&Spell.MagicShredSeconds>0.f)
                    S->AddMagicResistanceShred(Spell.MagicShredRatio,Spell.MagicShredSeconds);
                if(Spell.WeaknessStacks>0)
                    S->AddWeakness(Spell.WeaknessStacks);
            }
            if(Spell.bMartyrAegisCore&&Spell.BlindStunSeconds>0.f&&!CombatControl::IsImmune(Target))
            {
                Combat->ReceiveStun(Caster,Spell.BlindStunSeconds,0.f);
                if(auto* S=UCombatStatusFormula::GetOrAdd(Target))S->AddStun(Spell.BlindStunSeconds);
            }
        }
    }
    const float SplashRadius=Spell.SplashDamageRatio>0.f?Spell.SplashRadiusCM:0.f;
    const float BlindRadius=(Spell.bMartyrAegisCore&&Spell.BlindStunSeconds>0.f)?Spell.BlindRadiusCM:0.f;
    const float MaxRadius=FMath::Max(SplashRadius,BlindRadius);
    UWorld* World=Caster->GetWorld();
    if(MaxRadius<=0.f||!World)return;
    if(SplashRadius>0.f)UWardBreakableGlass::BreakInRadius(World,Center,SplashRadius,Caster);
    FCollisionObjectQueryParams Objects;
    Objects.AddObjectTypesToQuery(ECC_Pawn);
    Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
    FCollisionQueryParams Query(SCENE_QUERY_STAT(HolyLightSplash),false,Caster);
    Query.AddIgnoredActor(Caster);
    if(IsValid(Target))Query.AddIgnoredActor(Target);
    TArray<FOverlapResult> Overlaps;
    World->OverlapMultiByObjectType(Overlaps,Center,FQuat::Identity,Objects,FCollisionShape::MakeSphere(MaxRadius),Query);
    TSet<AActor*> Seen;
    for(const auto& Ov:Overlaps)
    {
        AActor* Enemy=Ov.GetActor();
        if(!IsValid(Enemy)||Enemy==Target||Enemy==Caster||Seen.Contains(Enemy)||HolyLightTargets::IsFriendly(Enemy)||!HolyLightTargets::IsZombie(Enemy))continue;
        Seen.Add(Enemy);
        auto* Combat=Enemy->FindComponentByClass<UMonsterCombatComponent>();
        if(!Combat||Combat->IsDead())continue;
        float Dist=0.f;
        if(!MagicOcclusion::BlastExposure(World,Caster,Enemy,Center,MaxRadius,Query,Dist))continue;
        if(SplashRadius>0.f&&Dist<=SplashRadius)
        {
            const float SplashDmg=FMath::Max(1.f,FMath::FloorToFloat(Spell.Damage*Spell.SplashDamageRatio));
            bool bSplashKill=false;
            if(Model->ApplyHolyLightHit(Caster,Enemy,Center,Spell,SplashDmg,Rewards,false,Spell.SmiteToughness*.5f,&bSplashKill))
            {
                if(bSplashKill)GrantKillReflux();
                else if(IsValid(Enemy)&&!Combat->IsDead())
                {
                    if(auto* S=UCombatStatusFormula::GetOrAdd(Enemy);S&&!S->IsImmune())
                    {
                        if(Spell.MagicShredRatio>0.f&&Spell.MagicShredSeconds>0.f)
                            S->AddMagicResistanceShred(Spell.MagicShredRatio,Spell.MagicShredSeconds);
                        if(Spell.WeaknessStacks>0)
                            S->AddWeakness(Spell.WeaknessStacks);
                    }
                }
            }
        }
        if(BlindRadius>0.f&&Dist<=BlindRadius&&IsValid(Enemy)&&!Combat->IsDead()&&!CombatControl::IsImmune(Enemy))
        {
            Combat->ReceiveStun(Caster,Spell.BlindStunSeconds,0.f);
            if(auto* S=UCombatStatusFormula::GetOrAdd(Enemy))S->AddStun(Spell.BlindStunSeconds);
        }
    }
}
}

void UFPSHolyLightComponent::DetonateAegisNova(APawn* Caster,AActor* ShieldedOwner,float RadiusCM,float BaseDamage,
    float ZombieMul,float StunSeconds,float KnockbackCM,float Toughness,
    float MagicPen,float CritChance,float CritDamage,float MagicDamageBonus)
{
    if(!IsValid(ShieldedOwner)||!ShieldedOwner->HasAuthority()||RadiusCM<=0.f)return;
    UWorld* World=ShieldedOwner->GetWorld();
    if(!World)return;
    const FVector Center=ShieldedOwner->GetActorLocation();
    FHolyLightCast NovaVisual;
    NovaVisual.Duration=.65f;
    NovaVisual.Fade=.55f;
    NovaVisual.BottomWidth=RadiusCM*1.35f;
    NovaVisual.TopWidth=RadiusCM*.65f;
    NovaVisual.Height=1400.f;
    NovaVisual.DissolveRatio=.32f;
    NovaVisual.Damage=BaseDamage;
    NovaVisual.ZombieMultiplier=ZombieMul;
    NovaVisual.MagicPenetration=MagicPen;
    NovaVisual.CriticalChance=CritChance;
    NovaVisual.CriticalDamageBonus=CritDamage;
    NovaVisual.MagicDamageBonus=MagicDamageBonus;
    NovaVisual.bMartyrAegisCore=false; // ZombieMul already includes BlindZombieBonusRatio from AddHolyAegis.

    FActorSpawnParameters P;
    P.Owner=IsValid(Caster)?static_cast<AActor*>(Caster):ShieldedOwner;
    P.Instigator=Caster;
    P.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    if(auto* Effect=World->SpawnActor<AFPSHolyLightEffect>(Center,FRotator::ZeroRotator,P))
        Effect->InitializeLight(ShieldedOwner,LoadObject<UNiagaraSystem>(nullptr,TEXT("/Game/Skills/HolyLight/NS_HolyLightMotes.NS_HolyLightMotes")),NovaVisual);
    if(auto* Sound=LoadObject<USoundBase>(nullptr,TEXT("/Game/Skills/HolyLight/S_HolyLightCast.S_HolyLightCast")))
        ColdSteelSpatialAudio::PlayAtLocation(World, Sound, Center, EColdSteelAudioTier::SkillAndMagic);
    UWardBreakableGlass::BreakInRadius(World,Center,RadiusCM,IsValid(Caster)?static_cast<AActor*>(Caster):ShieldedOwner);

    if(!IsValid(Caster)||!Caster->IsPlayerControlled()||BaseDamage<=0.f)return;
    UColdSteelStatusModel* Model=ColdSteelAuthority::ForPawn(Caster);
    if(!Model&&Caster->IsLocallyControlled())
        if(auto* GI=Caster->GetGameInstance())
            Model=GI->GetSubsystem<UColdSteelStatusModel>();
    if(!Model)return;

    ColdSteelAuthority::FScope Scope(Model);
    StarMarrow::CaptureSpell(Caster,NovaVisual.StarMarrow);
    FHolyLightRewards Rewards;
    APawn* PushOrigin=Cast<APawn>(ShieldedOwner)?Cast<APawn>(ShieldedOwner):Caster;

    FCollisionObjectQueryParams Objects;
    Objects.AddObjectTypesToQuery(ECC_Pawn);
    Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
    FCollisionQueryParams Query(SCENE_QUERY_STAT(HolyAegisNova),false,ShieldedOwner);
    Query.AddIgnoredActor(ShieldedOwner);
    if(Caster!=ShieldedOwner)Query.AddIgnoredActor(Caster);
    TArray<FOverlapResult> Overlaps;
    World->OverlapMultiByObjectType(Overlaps,Center,FQuat::Identity,Objects,FCollisionShape::MakeSphere(RadiusCM),Query);
    TSet<AActor*> Seen;
    for(const auto& Ov:Overlaps)
    {
        AActor* Enemy=Ov.GetActor();
        if(!IsValid(Enemy)||Enemy==ShieldedOwner||Enemy==Caster||Seen.Contains(Enemy)||HolyLightTargets::IsFriendly(Enemy)||!HolyLightTargets::IsZombie(Enemy))continue;
        Seen.Add(Enemy);
        auto* Combat=Enemy->FindComponentByClass<UMonsterCombatComponent>();
        if(!Combat||Combat->IsDead())continue;
        float Dist=0.f;
        if(!MagicOcclusion::BlastExposure(World,Caster,Enemy,Center,RadiusCM,Query,Dist))continue;
        bool bKilled=false;
        Model->ApplyHolyLightHit(Caster,Enemy,Center,NovaVisual,BaseDamage,Rewards,false,Toughness,&bKilled);
        if(!bKilled&&IsValid(Enemy)&&!Combat->IsDead())
        {
            if(StunSeconds>0.f&&!CombatControl::IsImmune(Enemy))
            {
                Combat->ReceiveStun(PushOrigin,StunSeconds,KnockbackCM);
                if(auto* S=UCombatStatusFormula::GetOrAdd(Enemy))S->AddStun(StunSeconds);
            }
            else if(KnockbackCM>0.f)
                Combat->ReceiveMeleeKnockback(PushOrigin,KnockbackCM);
        }
    }
    Model->FinishHolyLightCast(Rewards);
}

UFPSHolyLightComponent::UFPSHolyLightComponent(){PrimaryComponentTick.bCanEverTick=true;}
void UFPSHolyLightComponent::BeginPlay()
{
    Super::BeginPlay();AddTickPrerequisiteActor(GetOwner());
    PlayerSkillAssets::Defer(GetOwner(),TEXT("holyLight"),FSimpleDelegate::CreateWeakLambda(this,[this]()
    {
    CastSounds.Reset();
    MoteSystem=PlayerSkillAssets::Resolve<UNiagaraSystem>(TEXT("/Game/Skills/HolyLight/NS_HolyLightMotes.NS_HolyLightMotes"));
    CastSounds.Add(PlayerSkillAssets::Resolve<USoundBase>(TEXT("/Game/Skills/HolyLight/S_HolyLightCast.S_HolyLightCast")));
    }));
}
UColdSteelStatusModel* UFPSHolyLightComponent::Model() const
{return NetCast::LocalModel(*this);}
UFPSFireballComponent* UFPSHolyLightComponent::Hands() const{return GetOwner()->FindComponentByClass<UFPSFireballComponent>();}
bool UFPSHolyLightComponent::IsTarget(AActor* Target) const
{
    if(UWardBreakableGlass::IntactPane(Target))return true;
    if(!HolyLightTargets::IsAlive(Target))return false;
    if(HolyLightTargets::IsFriendly(Target))return true;
    // 2026-12-13 词条规则：圣光仅可锁定拥有「僵尸」词条的敌对怪物，其余怪物判定为无目标。
    return Target->FindComponentByClass<UMonsterCombatComponent>()&&HolyLightTargets::IsZombie(Target);
}
bool UFPSHolyLightComponent::VisibleFrom(AActor* Origin,AActor* Target,const FVector& Start) const
{
    FCollisionQueryParams Query(SCENE_QUERY_STAT(HolyLightSight),true,Origin);Query.AddIgnoredActor(GetOwner());
    const auto* Pane=UWardBreakableGlass::IntactPane(Target);if(!Pane)Query.AddIgnoredActor(Target);
    FHitResult Hit;return !RangedAttackQuery::LineTraceSingle(GetWorld(), GetOwner(), Hit,Start,UWardBreakableGlass::TargetPoint(Target),ECC_Visibility,Query) || (Pane && Hit.GetComponent()==Pane);
}
AActor* UFPSHolyLightComponent::SelectTarget(const FHolyLightCast& Spell,FString& Failure) const
{
    const auto* Camera=GetOwner()->FindComponentByClass<UCameraComponent>();if(!Camera)return nullptr;
    const FVector Eye=Camera->GetComponentLocation(),Forward=Camera->GetForwardVector();
    FHitResult AimHit;FCollisionQueryParams AimQuery(SCENE_QUERY_STAT(HolyLightGlassAim),false,GetOwner());
    if(GetWorld()->LineTraceSingleByChannel(AimHit,Eye,Eye+Forward*Spell.Range,ECC_Visibility,AimQuery)
        && Cast<UWardBreakableGlass>(AimHit.GetComponent())){Failure.Empty();return AimHit.GetActor();}
    AActor* Best=nullptr;double Score=DBL_MAX;bool NearAim=false,InRange=false;
    for(TActorIterator<AActor> It(GetWorld());It;++It)
    {
        AActor* Target=*It;if(Target==GetOwner()||!IsTarget(Target)||UWardBreakableGlass::IntactPane(Target))continue;
        const FVector Offset=Target->GetActorLocation()-Eye;const double Along=FVector::DotProduct(Offset,Forward);
        if(Along<=0)continue;
        const double Perpendicular=(Offset-Forward*Along).Size();if(Perpendicular>Spell.AimRadius)continue;
        NearAim=true;if(FVector::Dist(GetOwner()->GetActorLocation(),Target->GetActorLocation())>Spell.Range)continue;
        InRange=true;if(!VisibleFrom(GetOwner(),Target,Eye))continue;
        const double CandidateScore=Perpendicular/FMath::Max(1.,Along);
        if(CandidateScore<Score){Score=CandidateScore;Best=Target;}
    }
    Failure=Best?TEXT(""):!NearAim?TEXT("准星附近无目标"):!InRange?TEXT("超出施法距离"):TEXT("目标被遮挡");return Best;
}
void UFPSHolyLightComponent::Feedback(const FString& Text){Message=Text;MessageUntil=GetWorld()->GetTimeSeconds()+2;}
void UFPSHolyLightComponent::RejectHeldHand(){bQueued=false;HandNotice.Show(GetWorld()->GetTimeSeconds());}
bool UFPSHolyLightComponent::IsHandOccupiedNotice() const
{
    const auto* Player=Cast<AFPSGAMECharacter>(GetOwner());
    return Player&&Player->IsSpellHandHeld()&&GetWorld()&&HandNotice.Active(GetWorld()->GetTimeSeconds());
}
float UFPSHolyLightComponent::HandNoticeAlpha() const{return GetWorld()?HandNotice.Alpha(GetWorld()->GetTimeSeconds()):0;}
float UFPSHolyLightComponent::HandNoticeRise() const{return GetWorld()?HandNotice.Rise(GetWorld()->GetTimeSeconds()):0;}
FString UFPSHolyLightComponent::StatusText() const
{
    if(IsHandOccupiedNotice())return TEXT("左手占用");
    if(GetWorld()&&GetWorld()->GetTimeSeconds()<MessageUntil)return Message;
    if(bQueued)return TEXT("等待施法");if(bCommitted)return TEXT("施法");
    if(auto* M=Model();M&&M->HolyLightCooldown()>0)return FString::Printf(TEXT("%.1f"),M->HolyLightCooldown());return TEXT("");
}
float UFPSHolyLightComponent::CooldownFraction() const
{const auto* M=Model();return M?FMath::Clamp(M->HolyLightCooldown()/FMath::Max(.1f,M->HolyLightCooldownDuration()),0.f,1.f):0;}
void UFPSHolyLightComponent::Trigger(bool bSelf)
{
    if(UBoundCongregateCaptureComponent::IsCaptured(GetOwner()))return;
    auto* Player=Cast<AFPSGAMECharacter>(GetOwner());auto* M=Model();
    if(!Player||!M||!Player->IsLocallyControlled())return;
    if(const auto* Health=Player->FindComponentByClass<UFPSCombatHealthComponent>();Health&&Health->IsDead())return;
    if(bCommitted)return;
    if(const auto* H=Hands();H&&H->HasOtherPreparedSpell(this))
    {bQueued=false;Feedback(TEXT("先释放已积蓄魔法"));return;}
    if(Player->IsSpellHandHeld()){RejectHeldHand();return;}
    if(M->HolyLightCooldown()>0){Feedback(TEXT("冷却"));return;}
    if(!MoteSystem||CastSounds.Num()!=1||CastSounds.Contains(nullptr)){Feedback(TEXT("魔法素材准备中"));return;}
    const auto Spell=M->HolyLightStats();FString Failure;
    if(!bSelf&&!SelectTarget(Spell,Failure)){Feedback(Failure);return;}
    if(!M->CanSpendMana(Spell.ManaCost)){Feedback(TEXT("缺蓝"));return;}
    if(auto* Sword=Player->FindComponentByClass<URuneSwordComponent>();Sword&&Sword->IsGuarding())Sword->ReleaseGuard();
    bQueuedSelf=bSelf;bQueued=true;MessageUntil=0;ServiceQueue();
}
void UFPSHolyLightComponent::ServiceQueue()
{
    if(!bQueued)return;
    auto* Player=Cast<AFPSGAMECharacter>(GetOwner());auto* M=Model();auto* H=Hands();if(!Player||!M||!H)return;
    if(H->HasOtherPreparedSpell(this)){bQueued=false;Feedback(TEXT("先释放已积蓄魔法"));return;}
    if(Player->IsSpellHandHeld()){RejectHeldHand();return;}
    const auto* PC=Cast<APlayerController>(Player->GetController());
    if(!PC||PC->IsLookInputIgnored()||PC->IsMoveInputIgnored()){bQueued=false;return;}
    if(H->BlocksNewLeftHandAction()||Player->IsSpellHandBusy())return;
    const auto Spell=M->HolyLightStats();FString Failure;AActor* Target=bQueuedSelf?Player:SelectTarget(Spell,Failure);
    if(!Target){bQueued=false;Feedback(Failure);return;}
    if(M->HolyLightCooldown()>0||!M->CanSpendMana(Spell.ManaCost)){bQueued=false;Feedback(TEXT("未就绪"));return;}
    // Freeze the gesture choice with the actual committed target, including
    // queued Alt self-casts. Other targets keep the shared outward palm push.
    if(!H->TryBeginSpellGesture(this,true,Spell.CastSpeed,FSimpleDelegate::CreateUObject(this,&ThisClass::ReleaseAtContact),Target==Player))return;
    bQueued=false;
    const float BeforeMana=M->Snapshot().Mana;
    if(!M->BeginHolyLightCast(Spell)){H->CancelSpellGesture(this);return;}
    H->RecordGesturePayment(BeforeMana,M->Snapshot().Mana,true);
    CastSnapshot=Spell;LockedTarget=Target;bCommitted=true;MessageUntil=0;
    if(auto* Status=Player->FindComponentByClass<UCombatStatusFormula>())Status->ConsumeChainSpell();
    // 联机客人：凝聚即扣账上报；治疗/伤害由服务端在释放相位结算。
    if(GetWorld()->GetNetMode()==NM_Client){bNetPaid=true;bNetResultPending=true;NetPaidMana=FMath::Max(0.f,BeforeMana-M->Snapshot().Mana);NetCast::Send(Player,TEXT("holyLight"),0,FVector::ZeroVector,FVector::UpVector,Target==Player?1:0);}
}
void UFPSHolyLightComponent::ReleaseAtContact()
{
    if(!bCommitted)return;bCommitted=false;
    auto* Player=Cast<AFPSGAMECharacter>(GetOwner());auto* M=Model();const auto* Camera=GetOwner()->FindComponentByClass<UCameraComponent>();
    AActor* Target=LockedTarget.Get();LockedTarget.Reset();
    if(!Player||!M||!Camera||!IsTarget(Target)||(Target!=Player&&(FVector::Dist(Player->GetActorLocation(),UWardBreakableGlass::TargetPoint(Target))>CastSnapshot.Range||!VisibleFrom(Player,Target,Camera->GetComponentLocation()))))
    {
        if(GetWorld()->GetNetMode()==NM_Client&&bNetPaid)NetCast::Send(GetOwner(),TEXT("holyLight"),2);
        bNetPaid=false;bNetResultPending=false;NetPaidMana=0;
        if(M)M->RefundUnreleasedCast(Hands()?Hands()->TakeGesturePayment():0.f,TEXT("holyLight"));
        Feedback(TEXT("目标已失效或被遮挡"));return;
    }
    // 联机客人：目标引用上行，服务端权威结算治疗/伤害并生成复制光柱；本地收尾预扣账。
    if(GetWorld()->GetNetMode()==NM_Client)
    {
        NetCast::Send(Player,TEXT("holyLight"),1,Target->GetActorLocation(),FVector::UpVector,Target==Player?1:0,Target);
        if(M)M->FinishHolyLightCast(FHolyLightRewards());
        bNetPaid=false;
        for(const auto& Sound:CastSounds)if(Sound)ColdSteelSpatialAudio::PlayAtLocation(this, Sound.Get(), Target->GetActorLocation(), EColdSteelAudioTier::SkillAndMagic);
        if(auto* Status=UCombatStatusFormula::GetOrAdd(Player))
        {if(CastSnapshot.bGrantChain)Status->AddChainSpell();if(CastSnapshot.CastHasteStacks>0)Status->AddHaste(CastSnapshot.CastHasteStacks,CastSnapshot.CastHasteDuration);}
        return;
    }
    for(const auto& Sound:CastSounds)if(Sound)ColdSteelSpatialAudio::PlayAtLocation(this, Sound.Get(), Target->GetActorLocation(), EColdSteelAudioTier::SkillAndMagic);
    FHolyLightRewards Rewards;
    if(HolyLightTargets::IsFriendly(Target))
    {M->ApplyHolyLightHealing(Target,CastSnapshot,Rewards,Player);Feedback(TEXT("圣光治疗"));}
    else
    {
        StarMarrow::CaptureSpell(Player,CastSnapshot.StarMarrow);
        ExecuteOffensiveSmite(Player,Target,Camera->GetComponentLocation(),M,CastSnapshot,Rewards);
    }
    FActorSpawnParameters P;P.Owner=Player;P.Instigator=Player;P.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    if(auto* Effect=GetWorld()->SpawnActor<AFPSHolyLightEffect>(Target->GetActorLocation(),FRotator::ZeroRotator,P))
    {Effect->InitializeLight(Target,MoteSystem,CastSnapshot);Effects.Add(Effect);}
    M->FinishHolyLightCast(Rewards);
    M->NotifyMagicReleased(TEXT("holyLight"));
    if(auto* Status=UCombatStatusFormula::GetOrAdd(Player))
    {if(CastSnapshot.bGrantChain)Status->AddChainSpell();if(CastSnapshot.CastHasteStacks>0)Status->AddHaste(CastSnapshot.CastHasteStacks,CastSnapshot.CastHasteDuration);}
}
void UFPSHolyLightComponent::Cancel()
{
    bQueued=false;bCommitted=false;LockedTarget.Reset();
    if(auto* H=Hands())H->CancelSpellGesture(this);
    for(auto& Arc:Effects)if(Arc.IsValid())Arc->Destroy();Effects.Reset();
    // 联机客人：已扣账未释放的凝聚取消——上报服务端退预留。
    if(GetWorld()&&GetWorld()->GetNetMode()==NM_Client&&bNetPaid)NetCast::Send(GetOwner(),TEXT("holyLight"),2);
    bNetPaid=false;NetPaidMana=0.f;bNetResultPending=false;
}
void UFPSHolyLightComponent::InterruptPending()
{
    if(bCommitted)Feedback(TEXT("施法中断"));
    // 联机客人：中断视同凝聚取消——Phase2 退款。
    if(GetWorld()&&GetWorld()->GetNetMode()==NM_Client&&bCommitted&&bNetPaid)NetCast::Send(GetOwner(),TEXT("holyLight"),2);
    bNetPaid=false;NetPaidMana=0.f;bNetResultPending=false;
    bQueued=bCommitted=false;LockedTarget.Reset();
    // Healing/damage and an already released light keep their own lifetime.
}
// ── 联机服务端入口：验证上报目标→权威治疗/伤害→生成复制光柱 ──
bool UFPSHolyLightComponent::NetRelease(APawn* Caster,const FColdSteelNetCastRequest& Req,UColdSteelStatusModel* Shadow,const FHolyLightCast& Spell)
{
    AActor* Target=(Req.Variant&1)?static_cast<AActor*>(Caster):Req.Target.Get();
    if(!Target||!IsValid(Target))return false;
    const bool bSelf=Target==Caster;
    if(!bSelf)
    {
        if(UnknownSpell::IsCaster(Caster)?!UnknownSpell::IsTarget(Caster,Target):!IsTarget(Target))return false;
        const FVector Eye=Caster->GetPawnViewLocation();
        if(FVector::Dist(Caster->GetActorLocation(),UWardBreakableGlass::TargetPoint(Target))>Spell.Range*1.15f)return false;
        if(!VisibleFrom(Caster,Target,Eye))return false;
    }
    FHolyLightRewards Rewards;
    if(auto* Monster=Cast<AUnknownHumanoid>(Caster); Monster&&bSelf)
    {
        HolyLightTargets::Heal(Monster,Spell.Healing);
        if(Spell.RenewalStacks>0)UFPSHolyRenewalComponent::Apply(Monster,Spell.RenewalStacks,Spell.RenewalSeconds);
        if(Spell.HealHasteStacks>0)UCombatStatusFormula::GetOrAdd(Monster)->AddHaste(Spell.HealHasteStacks,Spell.HealHasteSeconds);
    }
    else if(!UnknownSpell::IsCaster(Caster)&&(HolyLightTargets::IsFriendly(Target)||bSelf))
        Shadow->ApplyHolyLightHealing(Target,Spell,Rewards,Caster);
    else
    {
        auto ReleasedSpell=Spell;
        StarMarrow::CaptureSpell(Caster,ReleasedSpell.StarMarrow);
        ExecuteOffensiveSmite(Caster,Target,Caster->GetPawnViewLocation(),Shadow,ReleasedSpell,Rewards);
    }
    Shadow->FinishHolyLightCast(Rewards);
    FActorSpawnParameters P;P.Owner=Caster;P.Instigator=Caster;P.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    if(auto* Effect=GetWorld()->SpawnActor<AFPSHolyLightEffect>(Target->GetActorLocation(),FRotator::ZeroRotator,P))
    {Effect->InitializeLight(Target,MoteSystem,Spell);Effects.Add(Effect);}
    for(const auto& Sound:CastSounds)if(Sound)ColdSteelSpatialAudio::PlayAtLocation(this, Sound.Get(), Target->GetActorLocation(), EColdSteelAudioTier::SkillAndMagic);
    if(auto* Status=UCombatStatusFormula::GetOrAdd(Caster))
    {if(Spell.bGrantChain)Status->AddChainSpell();if(Spell.CastHasteStacks>0)Status->AddHaste(Spell.CastHasteStacks,Spell.CastHasteDuration);}
    return true;
}
void UFPSHolyLightComponent::NetCastAccepted(uint8 Phase)
{if(Phase==1){NetPaidMana=0.f;bNetResultPending=false;}}
void UFPSHolyLightComponent::NetCastRejected(uint8 /*Phase*/,uint8 /*Code*/)
{
    bNetPaid=false;
    // A release has already cleared bCommitted. Keep its exact local payment
    // until the receipt so server target rejection also refunds the owning UI.
    const bool HadPayment=bNetResultPending;
    if(bCommitted&&Hands())Hands()->TakeGesturePayment();
    bCommitted=false;LockedTarget.Reset();
    if(HadPayment)if(auto* M=Model())M->RefundUnreleasedCast(NetPaidMana,TEXT("holyLight"));
    NetPaidMana=0.f;bNetResultPending=false;
    if(auto* H=Hands())H->CancelSpellGesture(this);
    Feedback(TEXT("施法失败"));
}
void UFPSHolyLightComponent::NetCastCancelled(uint8 /*Phase*/)
{
    bNetPaid=false;NetPaidMana=0.f;bNetResultPending=false;
}
void UFPSHolyLightComponent::TickComponent(float Delta,ELevelTick Type,FActorComponentTickFunction* Tick)
{
    Super::TickComponent(Delta,Type,Tick);
    if(const auto* Health=GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>();Health&&Health->IsDead())
    {if(bCommitted)if(auto* M=Model())M->RefundUnreleasedCast(Hands()?Hands()->TakeGesturePayment():0.f,TEXT("holyLight"));Cancel();return;}
    if(bCommitted&&(!Hands()||!Hands()->IsSpellGesture(this))){bCommitted=false;LockedTarget.Reset();}
    Effects.RemoveAll([](const auto& A){return !A.IsValid();});ServiceQueue();
}
void UFPSHolyLightComponent::EndPlay(EEndPlayReason::Type Reason){Cancel();Super::EndPlay(Reason);}
