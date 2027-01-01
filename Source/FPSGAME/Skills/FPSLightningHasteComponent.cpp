#include "FPSLightningHasteComponent.h"
#include "../Audio/ColdSteelSpatialAudio.h"
#include "../Monsters/UnknownSpellCombat.h"
#include "FPSFireballComponent.h"
#include "PlayerSkillPreparation.h"
#include "NetCastUtils.h"
#include "LightningHasteSpeed.h"
#include "LightningDamage.h"
#include "FPSLightningArc.h"
#include "FireMagicArea.h"
#include "ColdSteelSpellFeedback.h"
#include "../Combat/RangedAttackQuery.h"
#include "EnemyAttackDamage.h"
#include "HolyLightTargets.h"
#include "../FPSGAMECharacter.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../UI/StatusEffectsComponent.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Monsters/BoundCongregateCaptureComponent.h"
#include "CorrosivePusDamage.h"
#include "Components/CapsuleComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundBase.h"
#include "Engine/StaticMesh.h"
#include "Engine/SkeletalMesh.h"
#include "NiagaraSystem.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"

UFPSLightningHasteComponent::UFPSLightningHasteComponent()
{PrimaryComponentTick.bCanEverTick=true;PrimaryComponentTick.TickGroup=TG_PostUpdateWork;SetIsReplicatedByDefault(true);}
UColdSteelStatusModel* UFPSLightningHasteComponent::Model() const
{return NetCast::LocalModel(*this);}
UFPSFireballComponent* UFPSLightningHasteComponent::Hands() const{return GetOwner()->FindComponentByClass<UFPSFireballComponent>();}
double UFPSLightningHasteComponent::Clock() const
{return GetWorld()->GetGameState()?GetWorld()->GetGameState()->GetServerWorldTimeSeconds():GetWorld()->GetTimeSeconds();}
const FLightningHasteState& UFPSLightningHasteComponent::View() const{return bAwaiting?Prediction:State;}
float UFPSLightningHasteComponent::Remaining() const
{const auto& S=View();return S.bActive?FMath::Max(0.,S.StartedAt+S.Cast.Duration-Clock()):0.f;}
float UFPSLightningHasteComponent::ActionMultiplier() const
{
    if(Remaining()<=0.f)return 1.f;
    const auto& S=View();
    return 1.f+S.Cast.ActionBonus+float(S.MomentumStacks)*S.Cast.MomentumActionPerStack;
}
float UFPSLightningHasteComponent::MoveMultiplier() const
{
    if(Remaining()<=0.f)return 1.f;
    const auto& S=View();
    return 1.f+S.Cast.MoveBonus+float(S.MomentumStacks)*S.Cast.MomentumMovePerStack;
}
float UFPSLightningHasteComponent::DodgeDistanceBonusCM() const
{return Remaining()>0.f?View().Cast.DodgeDistanceBonusCM:0.f;}
float UFPSLightningHasteComponent::StaminaCostMultiplier() const
{return Remaining()>0.f?FMath::Clamp(View().Cast.StaminaCostMultiplier,.25f,1.f):1.f;}
float UFPSLightningHasteComponent::StaminaRegenMultiplier() const
{return Remaining()>0.f?FMath::Max(1.f,View().Cast.StaminaRegenMultiplier):1.f;}
float UFPSLightningHasteComponent::CritChanceBonus() const
{return Remaining()>0.f?View().Cast.CritChanceBonus:0.f;}
float UFPSLightningHasteComponent::CritDamageBonus() const
{return Remaining()>0.f?View().Cast.CritDamageBonus:0.f;}
float UFPSLightningHasteComponent::DamageTakenMultiplier() const
{return Remaining()>0.f&&View().Cast.DamageReduction>0.f?FMath::Clamp(1.f-View().Cast.DamageReduction,.25f,1.f):1.f;}
void UFPSLightningHasteComponent::Feedback(const TCHAR* Text){Message=Text;MessageUntil=Clock()+2.;}
bool UFPSLightningHasteComponent::IsHandOccupiedNotice() const
{const auto* P=Cast<AFPSGAMECharacter>(GetOwner());return P&&P->IsSpellHandHeld()&&HandNotice.Active(GetWorld()->GetTimeSeconds());}
float UFPSLightningHasteComponent::HandNoticeAlpha() const{return HandNotice.Alpha(GetWorld()->GetTimeSeconds());}
float UFPSLightningHasteComponent::HandNoticeRise() const{return HandNotice.Rise(GetWorld()->GetTimeSeconds());}
FString UFPSLightningHasteComponent::StatusText() const
{
    if(IsHandOccupiedNotice())return TEXT("左手占用");if(Clock()<MessageUntil)return Message;
    if(bQueued)return TEXT("等待动作");if(bCommitted)return TEXT("引雷");
    if(Remaining()>0)return FString::Printf(TEXT("迅捷 %.1fs"),Remaining());
    if(const auto* M=Model();M&&M->LightningHasteCooldown()>0)return FString::Printf(TEXT("%.1f"),M->LightningHasteCooldown());return FString();
}
float UFPSLightningHasteComponent::CooldownFraction() const
{const auto* M=Model();return M?FMath::Clamp(M->LightningHasteCooldown()/FMath::Max(.1f,M->LightningHasteCooldownDuration()),0.f,1.f):0.f;}
void UFPSLightningHasteComponent::BeginPlay()
{
    Super::BeginPlay();AddTickPrerequisiteActor(GetOwner());
    if(auto* Body=GetOwner()->FindComponentByClass<UFPSPlayerBodyComponent>())AddTickPrerequisiteComponent(Body);
    if(GetNetMode()==NM_DedicatedServer)return;
    PlayerSkillAssets::Defer(GetOwner(),TEXT("lightningHaste"),FSimpleDelegate::CreateWeakLambda(this,[this]()
    {
        ArcSystem=PlayerSkillAssets::Resolve<UNiagaraSystem>(LightningHasteAssets::Arc);
        ChainArcSystem=PlayerSkillAssets::Resolve<UNiagaraSystem>(TEXT("/Game/Skills/Lightning/NS_LightningChain.NS_LightningChain"));
        CastSound=PlayerSkillAssets::Resolve<USoundBase>(LightningHasteAssets::CastSound);
        EndSound=PlayerSkillAssets::Resolve<USoundBase>(LightningHasteAssets::EndSound);UpdateVisuals();
    }));
}
void UFPSLightningHasteComponent::Trigger()
{
    auto* P=Cast<AFPSGAMECharacter>(GetOwner());if(!P||!P->IsLocallyControlled()||bCommitted)return;
    if(P->IsSpellHandHeld()){HandNotice.Show(GetWorld()->GetTimeSeconds());bQueued=false;return;}
    if(Remaining()>0){Feedback(TEXT("迅捷生效中"));return;}
    bQueued=true;ServiceQueue();
}
void UFPSLightningHasteComponent::ServiceQueue()
{
    if(!bQueued)return;auto* P=Cast<AFPSGAMECharacter>(GetOwner());auto* M=Model();auto* H=Hands();if(!P||!M||!H)return;
    const auto* PC=Cast<APlayerController>(P->GetController());if(!PC||PC->IsLookInputIgnored()||PC->IsMoveInputIgnored()){bQueued=false;return;}
    if(P->IsSpellHandHeld()){HandNotice.Show(GetWorld()->GetTimeSeconds());bQueued=false;return;}
    if(H->HasOtherPreparedSpell(this)){Feedback(TEXT("先释放已积蓄魔法"));bQueued=false;return;}
    if(H->BlocksNewLeftHandAction()||P->IsSpellHandBusy())return;
    if(UBoundCongregateCaptureComponent::IsCaptured(P)){Feedback(TEXT("受控"));bQueued=false;return;}
    if(const auto* S=P->FindComponentByClass<UCombatStatusFormula>();S&&S->IsImmune()){Feedback(TEXT("状态免疫"));bQueued=false;return;}
    Pending=M->LightningHasteStats();
    if(M->LightningHasteCooldown()>0||!M->CanSpendMana(Pending.ManaCost)){Feedback(M->LightningHasteCooldown()>0?TEXT("冷却"):TEXT("缺蓝"));bQueued=false;return;}
    if(!H->TryBeginSpellGesture(this,false,Pending.CastSpeed,FSimpleDelegate::CreateUObject(this,&ThisClass::Release)))return;
    bQueued=false;const float Before=M->Snapshot().Mana;
    if(!M->BeginLightningHasteCast(Pending)){H->CancelSpellGesture(this);return;}
    H->RecordGesturePayment(Before,M->Snapshot().Mana,true);bCommitted=true;PendingRefund=0;
    if(GetNetMode()==NM_Client){LocalCastId=NetCast::Send(P,TEXT("lightningHaste"),0);if(!LocalCastId){Cancel();Feedback(TEXT("联机施法未就绪"));}}
}
void UFPSLightningHasteComponent::Release()
{
    if(!bCommitted)return;
    if(const auto* S=GetOwner()->FindComponentByClass<UCombatStatusFormula>();S&&S->IsImmune()){Cancel();Feedback(TEXT("状态免疫"));return;}
    if(UBoundCongregateCaptureComponent::IsCaptured(GetOwner())){Cancel();return;}
    bCommitted=false;auto* P=Cast<APawn>(GetOwner());PendingRefund=Hands()?Hands()->TakeGesturePayment():0.f;
    if(GetNetMode()==NM_Client)
    {
        NetCast::Send(P,TEXT("lightningHaste"),1,FVector::ZeroVector,FVector::UpVector,0,nullptr,0,FVector::ForwardVector,LocalCastId);
        Start(Pending,LocalCastId,nullptr);
    }
    else {PendingRefund=0;Start(Pending,0,NetCast::AuthorityModel(P,GetWorld()->GetGameInstance()));}
}
void UFPSLightningHasteComponent::Cancel()
{
    bQueued=false;if(!bCommitted)return;
    if(auto* M=Model())M->RefundUnreleasedCast(Hands()?Hands()->TakeGesturePayment():0.f,TEXT("lightningHaste"));
    if(GetNetMode()==NM_Client&&LocalCastId)NetCast::Send(GetOwner(),TEXT("lightningHaste"),2,FVector::ZeroVector,FVector::UpVector,0,nullptr,0,FVector::ForwardVector,LocalCastId);
    bCommitted=false;if(auto* H=Hands())H->CancelSpellGesture(this);Feedback(TEXT("施法中断"));
}
void UFPSLightningHasteComponent::Start(const FLightningHasteCast& Spell,uint32 CastId,UColdSteelStatusModel* OwnerModel)
{
    UCombatStatusFormula::GetOrAdd(GetOwner());
    RewardCast=Spell;Kills=0;DodgeRefundCount=0;ExtendedSeconds=0.f;LastDodgeArcAt=-10.;LastDodgeRefundAt=-10.;CountedVictims.Reset();
    if(GetOwner()->HasAuthority())
    {
        RewardModel=OwnerModel;State.Cast=Spell;State.CastId=CastId;++State.Serial;State.StartedAt=Clock();State.MomentumStacks=0;State.bActive=true;
        if(OwnerModel)OwnerModel->CommitLightningHasteCast(Spell);GetOwner()->ForceNetUpdate();
    }
    else
    {
        Prediction.Cast=Spell;Prediction.CastId=CastId;Prediction.StartedAt=Clock();Prediction.MomentumStacks=0;Prediction.bActive=true;bAwaiting=true;
        if(auto* M=Model())M->CommitLightningHasteCast(Spell);
    }
    RefreshStatus();UpdateVisuals();
    if(CastSound&&GetNetMode()!=NM_DedicatedServer)ColdSteelSpatialAudio::PlayAtLocation(this, CastSound, GetOwner()->GetActorLocation(), EColdSteelAudioTier::SkillAndMagic, .32f, 1.15f);
}
bool UFPSLightningHasteComponent::NetRelease(APawn* Caster,const FColdSteelNetCastRequest& Req,UColdSteelStatusModel* OwnerModel,const FLightningHasteCast& Spell)
{
    if(Caster!=GetOwner()||!Caster->HasAuthority()||!OwnerModel||!Req.CastId||Req.SkillId!=TEXT("lightningHaste")||Remaining()>0)return false;
    if(const auto* S=Caster->FindComponentByClass<UCombatStatusFormula>();S&&S->IsImmune())return false;
    Start(Spell,Req.CastId,OwnerModel);return true;
}
void UFPSLightningHasteComponent::NetCastResult(uint8 Phase,uint8 Code,uint32 CastId)
{
    if(!CastId||CastId!=LocalCastId)return;
    if(!Code){if(Phase==1){ConfirmedCastId=CastId;PendingRefund=0;}return;}
    if(Phase>1||ConfirmedCastId==CastId||RejectedCastId==CastId)return;RejectedCastId=CastId;
    const float Refund=bCommitted&&Hands()?Hands()->TakeGesturePayment():PendingRefund;PendingRefund=0;
    if(auto* M=Model())M->RefundUnreleasedCast(Refund,TEXT("lightningHaste"));
    if(bCommitted){bCommitted=false;if(auto* H=Hands())H->CancelSpellGesture(this);}bQueued=false;
    if(bAwaiting)End(false);OnRep_State();Feedback(TEXT("施法失败"));
}
void UFPSLightningHasteComponent::OnRep_State()
{
    if(bAwaiting&&State.CastId!=LocalCastId)return;
    if(State.CastId&&State.CastId==LocalCastId){ConfirmedCastId=State.CastId;PendingRefund=0;}
    bAwaiting=false;Prediction.bActive=false;
    if(const auto* H=GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>();H&&H->IsDead()){End(false);return;}
    RefreshStatus();UpdateVisuals();
    const auto* P=Cast<APawn>(GetOwner());
    if(State.bActive&&Remaining()>0&&Clock()-State.StartedAt<.75&&SoundSerial!=State.Serial&&P&&!P->IsLocallyControlled()&&CastSound)
        ColdSteelSpatialAudio::PlayAtLocation(this, CastSound, GetOwner()->GetActorLocation(), EColdSteelAudioTier::SkillAndMagic, .32f, 1.15f);
    SoundSerial=State.Serial;
}
void UFPSLightningHasteComponent::RefreshStatus()
{
    auto* S=UStatusEffectsComponent::GetOrCreate(GetOwner());S->Remove(TEXT("lightningHaste"));
    if(Remaining()>0)S->SetTimed(TEXT("lightningHaste"),Remaining());
    if(auto* P=Cast<AFPSGAMECharacter>(GetOwner());P&&!P->IsActorBeingDestroyed())
    {
        auto* M=P->HasAuthority()?NetCast::AuthorityModel(P,GetWorld()->GetGameInstance()):(P->IsLocallyControlled()?Model():nullptr);
        if(M){P->ApplyColdSteelProfile(M);if(P->IsLocallyControlled())M->OnChanged.Broadcast();}
    }
}

bool UFPSLightningHasteComponent::ApplyElectricArcHit(AActor* Target,const FVector& Origin,float RawDamage,int32 ElectrifyStacks,float StunSeconds)
{
    auto* Caster=Cast<APawn>(GetOwner());
    if(!Caster||!Caster->HasAuthority()||RawDamage<=0.f||!IsValid(Target)||Target==Caster)return false;
    auto* Combat=Target->FindComponentByClass<UMonsterCombatComponent>();
    if(!Combat||Combat->IsDead()||HolyLightTargets::IsFriendly(Target)||RangedAttackQuery::IsFriendlyUnit(Caster,Target))return false;
    TGuardValue<bool> ArcScope(bInArcStrike,true);
    const auto& C=State.Cast;
    bool Critical=false;
    const float CritChance=RewardModel.IsValid()?RewardModel->Derived(TEXT("crit")):C.CritChanceBonus;
    const float CritDmg=RewardModel.IsValid()?RewardModel->CriticalStrikeEffect().CriticalDamageBonus:C.CritDamageBonus;
    const CombatFormulaRuntime::MagicHit Context{CritChance,CritDmg,0.f,C.MagicDamageBonus,&Critical,false};
    TGuardValue<const CombatFormulaRuntime::MagicHit*> MagicScope(CombatFormulaRuntime::ActiveMagicHit,&Context);
    const float Applied=UGameplayStatics::ApplyDamage(Target,RawDamage,Caster->GetController(),Caster,ULightningDamage::StaticClass());
    if(Applied<=0.f)return false;
    ColdSteelSpellFeedback::NotifyHit(Caster,Target,Applied,*Combat,Critical,true,EStaffSpellElement::Electric);
    if(!Combat->IsDead())
    {
        if(auto* Status=UCombatStatusFormula::GetOrAdd(Target))
        {
            const bool bOverloaded=ElectrifyStacks>0&&Status->AddElectrified(ElectrifyStacks,C.ElectrifyDuration,C.OverloadStacks,C.ElectricBonusPerStack);
            if(StunSeconds>0.f)Status->AddStun(StunSeconds);
            if(bOverloaded)
            {
                // Preserve 5-stack Electrified Overload instead of silently consuming stacks.
                constexpr float OverloadStunSec=1.2f;
                constexpr float OverloadRadiusCM=225.f;
                Status->AddStun(OverloadStunSec);
                Combat->ReceiveStun(Caster,OverloadStunSec,0.f);
                const float IntVal=RewardModel.IsValid()?RewardModel->Attribute(TEXT("int")):0.f;
                const float OvlDmg=FMath::FloorToFloat(20.f+C.MagicAttack*1.2f+IntVal*1.2f);
                if(auto* OwnerChar=Cast<ACharacter>(GetOwner());OwnerChar&&OvlDmg>0.f)
                {
                    for(AActor* Splash:FireMagic::GroundTargets(OwnerChar,Target->GetActorLocation(),FVector::UpVector,OverloadRadiusCM))
                    {
                        if(!IsValid(Splash)||Splash==Caster||Splash==Target)continue;
                        auto* SC=Splash->FindComponentByClass<UMonsterCombatComponent>();
                        if(!SC||SC->IsDead()||HolyLightTargets::IsFriendly(Splash)||RangedAttackQuery::IsFriendlyUnit(Caster,Splash))continue;
                        bool SplashCrit=false;
                        const CombatFormulaRuntime::MagicHit OvlCtx{CritChance,CritDmg,0.f,C.MagicDamageBonus,&SplashCrit,false};
                        TGuardValue<const CombatFormulaRuntime::MagicHit*> OvlScope(CombatFormulaRuntime::ActiveMagicHit,&OvlCtx);
                        const float SplashApp=UGameplayStatics::ApplyDamage(Splash,OvlDmg,Caster->GetController(),Caster,ULightningDamage::StaticClass());
                        if(SplashApp>0.f)
                        {
                            ColdSteelSpellFeedback::NotifyHit(Caster,Splash,SplashApp,*SC,SplashCrit,true,EStaffSpellElement::Electric);
                            SpawnBlinkArcVFX(Target->GetActorLocation()+FVector(0,0,35),Splash->GetActorLocation()+FVector(0,0,35),.5f,38.f);
                        }
                    }
                }
            }
        }
    }
    return true;
}
void UFPSLightningHasteComponent::SpawnBlinkArcVFX(const FVector& Start,const FVector& End,float Width,float Brightness)
{
    if(!GetWorld()||!GetOwner()||!GetOwner()->HasAuthority())return;
    FActorSpawnParameters P;P.Owner=GetOwner();P.Instigator=Cast<APawn>(GetOwner());
    P.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    if(auto* Arc=GetWorld()->SpawnActor<AFPSLightningArc>(Start,FRotator::ZeroRotator,P))
    {
        FLightningCast Visual;Visual.Duration=.26f;Visual.Fade=.18f;Visual.Segments=7;Visual.Jitter=.12f;
        Arc->InitializeArc(ChainArcSystem,Start,End,Visual,Width,true,Brightness);
    }
}
void UFPSLightningHasteComponent::OnDodgeStarted(const FVector& Origin,const FVector& Direction,float DistanceCM)
{
    if(!GetOwner()||!GetOwner()->HasAuthority()||Remaining()<=0.f)return;
    const auto& C=State.Cast;
    if(!C.bBlinkArcCore)return;
    const double Now=Clock();
    if(Now-LastDodgeArcAt<C.DodgeArcIcd)return;
    LastDodgeArcAt=Now;
    const FVector Dir2D=Direction.GetSafeNormal2D(SMALL_NUMBER,GetOwner()->GetActorForwardVector().GetSafeNormal2D());
    const FVector Mid=Origin+Dir2D*(DistanceCM*.5f);
    const FVector End=Origin+Dir2D*DistanceCM;
    SpawnBlinkArcVFX(Origin+FVector(0,0,15),End+FVector(0,0,15),.78f,48.f);
    const float ArcDmg=FMath::Max(1.f,FMath::FloorToFloat(C.DodgeArcBaseDamage+C.MagicAttack*C.DodgeArcMagicRatio));
    auto* OwnerChar=Cast<ACharacter>(GetOwner());
    if(!OwnerChar)return;
    const FVector FeetOffset(0,0,-(OwnerChar->GetCapsuleComponent()?OwnerChar->GetCapsuleComponent()->GetScaledCapsuleHalfHeight()-5.f:80.f));
    for(AActor* Target:FireMagic::GroundTargets(OwnerChar,Mid+FeetOffset,FVector::UpVector,C.DodgeArcRadiusCM))
    {
        if(ApplyElectricArcHit(Target,Mid,ArcDmg,C.DodgeArcElectrifyStacks,C.DodgeArcStunSeconds))
            SpawnBlinkArcVFX(Mid+FVector(0,0,15),Target->GetActorLocation()+FVector(0,0,35),.62f,44.f);
    }
    if(CastSound&&GetNetMode()!=NM_DedicatedServer)ColdSteelSpatialAudio::PlayAtLocation(this, CastSound, Origin, EColdSteelAudioTier::SkillAndMagic, .42f, 1.35f);
}
void UFPSLightningHasteComponent::ClientStaminaRefund_Implementation(double Total)
{
    if(auto* M=Model())M->ApplyOathRefundReceipt(Total);
}
void UFPSLightningHasteComponent::ObserveDodgedAttack(AActor* Source)
{
    if(!GetOwner()||!GetOwner()->HasAuthority()||Remaining()<=0.f||!IsValid(Source))return;
    const auto& C=State.Cast;
    if(C.MaxDodgeRefundTriggers<=0||DodgeRefundCount>=C.MaxDodgeRefundTriggers)return;
    const double Now=Clock();
    if(Now-LastDodgeRefundAt<.4)return;
    LastDodgeRefundAt=Now;
    ++DodgeRefundCount;
    if(auto* M=RewardModel.Get())
    {
        ColdSteelAuthority::FScope Scope(M);
        M->ApplyLightningHasteReflux(C.DodgeCooldownRefund,0.f,C.DodgeStaminaRefund);
    }
}
void UFPSLightningHasteComponent::ObserveKill(AActor* Victim)
{
    if(!GetOwner()->HasAuthority()||Remaining()<=0||!IsValid(Victim)||Victim==GetOwner()||
       Victim->ActorHasTag(TEXT("NoSkillTraining"))||Victim->ActorHasTag(TEXT("Summoned"))||
       RangedAttackQuery::IsFriendlyUnit(GetOwner(),Victim)||CountedVictims.Contains(Victim))return;
    CountedVictims.Add(Victim);++Kills;
    const auto& C=State.Cast;
    bool bNetDirty=false;
    if(C.MomentumMaxStacks>0)
    {
        if(int32(State.MomentumStacks)<C.MomentumMaxStacks)
        {
            ++State.MomentumStacks;
            bNetDirty=true;
        }
        if(auto* M=RewardModel.Get())
        {
            ColdSteelAuthority::FScope Scope(M);
            M->ApplyLightningHasteReflux(0.f,C.MomentumKillMana,C.MomentumKillStamina);
        }
    }
    if(C.bBlinkArcCore)
    {
        const float Budget=FMath::Max(0.f,C.KillMaxExtendSeconds-ExtendedSeconds);
        const float Extend=FMath::Min(C.KillExtendSeconds,Budget);
        if(Extend>0.f)
        {
            ExtendedSeconds+=Extend;
            State.Cast.Duration+=Extend;
            bNetDirty=true;
        }
        if(!bInArcStrike)
        {
            if(auto* OwnerChar=Cast<ACharacter>(GetOwner()))
            {
                const FVector KillPos=Victim->GetActorLocation();
                AActor* Closest=nullptr;float BestDistSq=FLT_MAX;
                for(AActor* Candidate:FireMagic::GroundTargets(OwnerChar,KillPos,FVector::UpVector,C.KillArcRangeCM))
                {
                    if(!Candidate||Candidate==Victim)continue;
                    const float D=FVector::DistSquared(KillPos,Candidate->GetActorLocation());
                    if(D<BestDistSq){BestDistSq=D;Closest=Candidate;}
                }
                if(Closest)
                {
                    const float PursuitDmg=FMath::Max(1.f,FMath::FloorToFloat(C.KillArcBaseDamage+C.MagicAttack*C.KillArcMagicRatio));
                    if(ApplyElectricArcHit(Closest,KillPos,PursuitDmg,C.KillArcElectrifyStacks,0.f))
                        SpawnBlinkArcVFX(KillPos+FVector(0,0,40),Closest->GetActorLocation()+FVector(0,0,40),.68f,50.f);
                }
            }
        }
    }
    if(bNetDirty){GetOwner()->ForceNetUpdate();RefreshStatus();}
}
void UFPSLightningHasteComponent::End(bool bTrain)
{
    const bool Had=State.bActive||Prediction.bActive||RewardModel.IsValid();auto* M=RewardModel.Get();
    const int32 XP=RewardCast.CastExperience+Kills*RewardCast.KillExperience+(Kills>10?RewardCast.Kill11Bonus:Kills>5?RewardCast.Kill6Bonus:0);
    RewardModel.Reset();Kills=0;DodgeRefundCount=0;ExtendedSeconds=0.f;LastDodgeArcAt=-10.;LastDodgeRefundAt=-10.;CountedVictims.Reset();bAwaiting=false;Prediction.bActive=false;Prediction.MomentumStacks=0;
    if(State.bActive){State.bActive=false;State.MomentumStacks=0;if(GetOwner()->HasAuthority())GetOwner()->ForceNetUpdate();}
    if(!bTrain)ClearVisuals();
    if(auto* S=GetOwner()->FindComponentByClass<UStatusEffectsComponent>())S->Remove(TEXT("lightningHaste"));
    if(bTrain&&Had&&GetOwner()->HasAuthority()&&M)M->FinishLightningHasteTraining(XP);
    if(Had)RefreshStatus();
}
void UFPSLightningHasteComponent::FinishForRemoval(){Cancel();End(true);ClearVisuals();}
void UFPSLightningHasteComponent::TickComponent(float Delta,ELevelTick Type,FActorComponentTickFunction* Tick)
{
    Super::TickComponent(Delta,Type,Tick);
    if(const auto* H=GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>();H&&H->IsDead())
    {Cancel();if(State.bActive||Prediction.bActive||RewardModel.IsValid())End(true);ClearVisuals();return;}
    if(bCommitted&&(!Hands()||!Hands()->IsSpellGesture(this)))Cancel();ServiceQueue();
    if(const auto* S=GetOwner()->FindComponentByClass<UCombatStatusFormula>();S&&S->IsImmune())
    {Cancel();if(State.bActive||Prediction.bActive||RewardModel.IsValid())End(true);ClearVisuals();return;}
    if(Remaining()<=0&&(State.bActive||Prediction.bActive||RewardModel.IsValid()||bAwaiting))End(true);
    UpdateVisuals(Delta);
}
void UFPSLightningHasteComponent::EndPlay(EEndPlayReason::Type Reason){FinishForRemoval();Super::EndPlay(Reason);}
void UFPSLightningHasteComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{Super::GetLifetimeReplicatedProps(OutLifetimeProps);DOREPLIFETIME(UFPSLightningHasteComponent,State);}

float LightningHaste::ActionSpeed(const AActor* Actor)
{
    const auto* P=Cast<AFPSGAMECharacter>(Actor);
    const auto* C=P?P->GetLightningHaste():(UnknownSpell::IsCaster(Actor)?Actor->FindComponentByClass<UFPSLightningHasteComponent>():nullptr);
    const float Haste=C?C->ActionMultiplier():1.f;
    const auto* S=P?P->FindComponentByClass<UCombatStatusFormula>():nullptr;
    return Haste*(S?S->ShieldThrowSynergyActionSpeed():1.f);
}
float LightningHaste::MoveSpeed(const AActor* Actor)
{
    const auto* P=Cast<AFPSGAMECharacter>(Actor);
    const auto* C=P?P->GetLightningHaste():(UnknownSpell::IsCaster(Actor)?Actor->FindComponentByClass<UFPSLightningHasteComponent>():nullptr);return C?C->MoveMultiplier():1.f;
}
float LightningHaste::DodgeDistanceBonusCM(const AActor* Actor)
{
    const auto* P=Cast<AFPSGAMECharacter>(Actor);
    const auto* C=P?P->GetLightningHaste():nullptr;return C?C->DodgeDistanceBonusCM():0.f;
}
float LightningHaste::StaminaCostMultiplier(const AActor* Actor)
{
    const auto* P=Cast<AFPSGAMECharacter>(Actor);
    const auto* C=P?P->GetLightningHaste():nullptr;return C?C->StaminaCostMultiplier():1.f;
}
float LightningHaste::StaminaRegenMultiplier(const AActor* Actor)
{
    const auto* P=Cast<AFPSGAMECharacter>(Actor);
    const auto* C=P?P->GetLightningHaste():nullptr;return C?C->StaminaRegenMultiplier():1.f;
}
float LightningHaste::CritChanceBonus(const AActor* Actor)
{
    const auto* P=Cast<AFPSGAMECharacter>(Actor);
    const auto* C=P?P->GetLightningHaste():nullptr;return C?C->CritChanceBonus():0.f;
}
float LightningHaste::CritDamageBonus(const AActor* Actor)
{
    const auto* P=Cast<AFPSGAMECharacter>(Actor);
    const auto* C=P?P->GetLightningHaste():nullptr;return C?C->CritDamageBonus():0.f;
}
