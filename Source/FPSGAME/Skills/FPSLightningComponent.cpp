#include "FPSLightningComponent.h"
#include "../Audio/ColdSteelSpatialAudio.h"
#include "../Monsters/UnknownSpellCombat.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../Production/ThunderHammerRunes.h"
#include "PlayerSkillPreparation.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Combat/FPSAttackQuery.h"
#include "../Monsters/BoundCongregateCaptureComponent.h"
#include "../Dungeons/WardBreakableGlass.h"
#include "FPSLightningArc.h"
#include "FPSElectricMagicComponent.h"
#include "MagicOcclusion.h"
#include "FPSFireballComponent.h"
#include "../FPSGAMECharacter.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Weapons/RuneSwordComponent.h"
#include "Camera/CameraComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "NiagaraSystem.h"
#include "Sound/SoundBase.h"
#include "NetCastUtils.h"

UFPSLightningComponent::UFPSLightningComponent(){PrimaryComponentTick.bCanEverTick=true;}
void UFPSLightningComponent::BeginPlay()
{
    Super::BeginPlay();AddTickPrerequisiteActor(GetOwner());
    if(GetNetMode()==NM_DedicatedServer)return;
    PlayerSkillAssets::Defer(GetOwner(),TEXT("lightningStrike"),FSimpleDelegate::CreateWeakLambda(this,[this]()
    {
    CastSounds.Reset();
    ArcSystem=PlayerSkillAssets::Resolve<UNiagaraSystem>(TEXT("/Game/Skills/Lightning/NS_LightningChain.NS_LightningChain"));
    for(int32 I=1;I<=2;++I)CastSounds.Add(PlayerSkillAssets::Resolve<USoundBase>(*FString::Printf(TEXT("/Game/Skills/Lightning/S_LightningCast%d.S_LightningCast%d"),I,I)));
    }));
}
UColdSteelStatusModel* UFPSLightningComponent::Model() const
{return NetCast::LocalModel(*this);}
UFPSFireballComponent* UFPSLightningComponent::Hands() const{return GetOwner()->FindComponentByClass<UFPSFireballComponent>();}
bool UFPSLightningComponent::IsTarget(AActor* Target) const
{
    if(UnknownSpell::IsCaster(GetOwner()))return UnknownSpell::IsTarget(GetOwner(),Target);
    if(UWardBreakableGlass::IntactPane(Target))return true;
    const auto* C=IsValid(Target)?Target->FindComponentByClass<UMonsterCombatComponent>():nullptr;
    return Target!=GetOwner()&&C&&!C->IsDead()&&!RangedAttackQuery::IsFriendlyUnit(GetOwner(),Target);
}
bool UFPSLightningComponent::VisibleFrom(AActor* Origin,AActor* Target,const FVector& Start) const
{
    FCollisionQueryParams Query(SCENE_QUERY_STAT(LightningSight),true,Origin);Query.AddIgnoredActor(GetOwner());
    const auto* Pane=UWardBreakableGlass::IntactPane(Target);
    if(!Pane)return MagicOcclusion::HasExposure(GetWorld(),Target,Start,Query,GetOwner());
    FHitResult Hit;return !MagicOcclusion::TraceBlocker(GetWorld(),Start,UWardBreakableGlass::TargetPoint(Target),Query,Hit,GetOwner()) || Hit.GetComponent()==Pane;
}
AActor* UFPSLightningComponent::SelectTarget(const FLightningCast& Spell,FString& Failure) const
{
    const auto* Camera=GetOwner()->FindComponentByClass<UCameraComponent>();if(!Camera)return nullptr;
    const FVector Eye=Camera->GetComponentLocation(),Forward=Camera->GetForwardVector();
    FHitResult AimHit;FCollisionQueryParams AimQuery(SCENE_QUERY_STAT(LightningGlassAim),false,GetOwner());
    if(MagicOcclusion::TraceBlocker(GetWorld(),Eye,Eye+Forward*Spell.Range,AimQuery,AimHit,GetOwner())
        && Cast<UWardBreakableGlass>(AimHit.GetComponent())){Failure.Empty();return AimHit.GetActor();}
    AActor* Best=nullptr;double Score=DBL_MAX;bool NearAim=false,InRange=false;
    for(TActorIterator<AActor> It(GetWorld());It;++It)
    {
        AActor* Target=*It;if(!IsTarget(Target)||UWardBreakableGlass::IntactPane(Target))continue;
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
void UFPSLightningComponent::Feedback(const FString& Text){Message=Text;MessageUntil=GetWorld()->GetTimeSeconds()+2;}
void UFPSLightningComponent::RejectHeldHand(){bQueued=false;HandNotice.Show(GetWorld()->GetTimeSeconds());}
bool UFPSLightningComponent::IsHandOccupiedNotice() const
{
    const auto* Player=Cast<AFPSGAMECharacter>(GetOwner());
    return Player&&Player->IsSpellHandHeld()&&GetWorld()&&HandNotice.Active(GetWorld()->GetTimeSeconds());
}
float UFPSLightningComponent::HandNoticeAlpha() const{return GetWorld()?HandNotice.Alpha(GetWorld()->GetTimeSeconds()):0;}
float UFPSLightningComponent::HandNoticeRise() const{return GetWorld()?HandNotice.Rise(GetWorld()->GetTimeSeconds()):0;}
FString UFPSLightningComponent::StatusText() const
{
    if(IsHandOccupiedNotice())return TEXT("左手占用");
    if(GetWorld()&&GetWorld()->GetTimeSeconds()<MessageUntil)return Message;
    if(bQueued)return TEXT("等待施法");if(bCommitted)return TEXT("施法");
    if(auto* M=Model();M&&M->LightningCooldown()>0)return FString::Printf(TEXT("%.1f"),M->LightningCooldown());return TEXT("");
}
float UFPSLightningComponent::CooldownFraction() const
{const auto* M=Model();return M?FMath::Clamp(M->LightningCooldown()/FMath::Max(.1f,M->LightningCooldownDuration()),0.f,1.f):0;}
void UFPSLightningComponent::Trigger()
{
    if(UBoundCongregateCaptureComponent::IsCaptured(GetOwner()))return;
    auto* Player=Cast<AFPSGAMECharacter>(GetOwner());auto* M=Model();
    if(!Player||!M||!Player->IsLocallyControlled())return; // M2: 联机放开（伤害权威化在 M3）
    if(const auto* Health=Player->FindComponentByClass<UFPSCombatHealthComponent>();Health&&Health->IsDead())return;
    if(bCommitted)return;
    if(const auto* H=Hands();H&&H->HasOtherPreparedSpell(this))
    {bQueued=false;Feedback(TEXT("先释放已积蓄魔法"));return;}
    if(Player->IsSpellHandHeld()){RejectHeldHand();return;}
    if(M->LightningCooldown()>0){Feedback(TEXT("冷却"));return;}
    if(!ArcSystem||CastSounds.Num()!=2||CastSounds.Contains(nullptr)){Feedback(TEXT("魔法素材准备中"));return;}
    const auto Spell=M->LightningStats();FString Failure;
    if(!SelectTarget(Spell,Failure)){Feedback(Failure);return;}
    if(!M->CanSpendMana(Spell.ManaCost)){Feedback(TEXT("缺蓝"));return;}
    if(auto* Sword=Player->FindComponentByClass<URuneSwordComponent>();Sword&&Sword->IsGuarding())Sword->ReleaseGuard();
    bQueued=true;MessageUntil=0;ServiceQueue();
}
void UFPSLightningComponent::ServiceQueue()
{
    if(!bQueued)return;
    auto* Player=Cast<AFPSGAMECharacter>(GetOwner());auto* M=Model();auto* H=Hands();if(!Player||!M||!H)return;
    if(H->HasOtherPreparedSpell(this)){bQueued=false;Feedback(TEXT("先释放已积蓄魔法"));return;}
    if(Player->IsSpellHandHeld()){RejectHeldHand();return;}
    const auto* PC=Cast<APlayerController>(Player->GetController());
    if(!PC||PC->IsLookInputIgnored()||PC->IsMoveInputIgnored()){bQueued=false;return;}
    if(H->BlocksNewLeftHandAction()||Player->IsSpellHandBusy())return;
    const auto Spell=M->LightningStats();FString Failure;AActor* Target=SelectTarget(Spell,Failure);
    if(!Target){bQueued=false;Feedback(Failure);return;}
    if(M->LightningCooldown()>0||!M->CanSpendMana(Spell.ManaCost)){bQueued=false;Feedback(TEXT("未就绪"));return;}
    if(!H->TryBeginSpellGesture(this,true,Spell.CastSpeed,FSimpleDelegate::CreateUObject(this,&ThisClass::ReleaseAtContact)))return;
    bQueued=false;
    const float BeforeMana=M->Snapshot().Mana;
    if(!M->BeginLightningCast(Spell)){H->CancelSpellGesture(this);return;}
    H->RecordGesturePayment(BeforeMana,M->Snapshot().Mana,true);
    CastSnapshot=Spell;LockedTarget=Target;bCommitted=true;MessageUntil=0;
    if(auto* Status=Player->FindComponentByClass<UCombatStatusFormula>())Status->ConsumeChainSpell();
    // 联机客人：凝聚扣账上报；链式结算由服务端在释放相位权威执行。
    if(GetWorld()->GetNetMode()==NM_Client){bNetPaid=true;bNetResultPending=true;NetPaidMana=FMath::Max(0.f,BeforeMana-M->Snapshot().Mana);NetCast::Send(Player,TEXT("lightning"),0);}
}
void UFPSLightningComponent::SpawnArc(const FVector& Start,const FVector& End,const FLightningCast& Spell,float Width,bool bOverload,bool bContactLight,float Brightness)
{
    FActorSpawnParameters P;P.Owner=GetOwner();P.Instigator=Cast<APawn>(GetOwner());P.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    if(auto* Arc=GetWorld()->SpawnActor<AFPSLightningArc>(Start,FRotator::ZeroRotator,P))
    {
        auto Visual=Spell;if(bOverload){Visual.Duration=.45f;Visual.Fade=.22f;Visual.Segments=8;Visual.Jitter=.11f;}
        Arc->InitializeArc(ArcSystem,Start,End,Visual,Width,bContactLight,Brightness);Arcs.Add(Arc);
    }
}
static void AwardLightningReflux(const FLightningCast& Spell,FLightningRewards& Rewards,int32& RefluxUsed)
{
    if(Spell.RefluxMaxTriggers<=0||RefluxUsed>=Spell.RefluxMaxTriggers)return;
    ++RefluxUsed;
    ++Rewards.RefluxTriggers;
    Rewards.RefluxCooldownRefund+=Spell.RefluxCooldownRefund;
    Rewards.RefluxManaRefund+=Spell.RefluxManaRefund;
}
void UFPSLightningComponent::Overload(AActor* Origin,const FLightningCast& Spell,FLightningRewards& Rewards,UColdSteelStatusModel* M,int32& OverloadCount,int32& RefluxUsed)
{
    constexpr int32 MaxOverloadsPerCast=12;
    auto* Player=Cast<APawn>(GetOwner());if(!Origin||!Player||!M||OverloadCount>=MaxOverloadsPerCast)return;
    ++OverloadCount;
    AwardLightningReflux(Spell,Rewards,RefluxUsed);
    if(auto* C=Origin->FindComponentByClass<UMonsterCombatComponent>())C->ReceiveStun(Player,Spell.OverloadStun,0);
    if(auto* S=UCombatStatusFormula::GetOrAdd(Origin))
    {
        S->AddStun(Spell.OverloadStun); // 过载眩晕 1.2s：旧 applyStun 口径
        if(Spell.OverloadMagicShredRatio>0.f&&Spell.OverloadMagicShredSeconds>0.f)
            S->AddMagicResistanceShred(Spell.OverloadMagicShredRatio,Spell.OverloadMagicShredSeconds);
    }
    const FVector Start=Origin->GetActorLocation();
    if(Spell.OverloadDamage>0)UWardBreakableGlass::BreakInRadius(GetWorld(),Start,Spell.OverloadRange,Player);
    // Source intent is hostile-to-caster. The old target-faction comparison could shock the player.
    for(TActorIterator<AActor> It(GetWorld());It;++It)
    {
        AActor* Target=*It;
        if(Target==Origin||!IsTarget(Target)||UWardBreakableGlass::IntactPane(Target)||FVector::Dist(Start,Target->GetActorLocation())>Spell.OverloadRange||!VisibleFrom(Origin,Target,Start))continue;
        SpawnArc(Start,Target->GetActorLocation(),Spell,.45f,true);
        bool bKilled=false;
        if(M->ApplyLightningHit(Player,Target,Start,Spell,Spell.OverloadDamage,Rewards,false,nullptr,nullptr,0.f,&bKilled))
        {
            if(bKilled)AwardLightningReflux(Spell,Rewards,RefluxUsed);
            // 旧 _triggerElectrifiedOverload：传导电击给每个被链到的敌人 +1 感电层（其自身满层可再过载，级联同旧行为）。
            if(!bKilled)
                if(auto* S=UCombatStatusFormula::GetOrAdd(Target);S&&!S->IsImmune())
                {
                    if(Spell.OverloadMagicShredRatio>0.f&&Spell.OverloadMagicShredSeconds>0.f)
                        S->AddMagicResistanceShred(Spell.OverloadMagicShredRatio,Spell.OverloadMagicShredSeconds);
                    if(S->AddElectrified(ThunderHammerRunes::Stacks(Spell,1),Spell.ElectrifyDuration,Spell.OverloadStacks,Spell.ElectricBonusPerStack,Spell.OverloadRetainedStacks))
                        Overload(Target,Spell,Rewards,M,OverloadCount,RefluxUsed);
                }
        }
    }
}
void UFPSLightningComponent::ReleaseAtContact()
{
    if(!bCommitted)return;bCommitted=false;
    auto* Player=Cast<AFPSGAMECharacter>(GetOwner());auto* M=Model();const auto* Camera=GetOwner()->FindComponentByClass<UCameraComponent>();
    AActor* First=LockedTarget.Get();LockedTarget.Reset();
    if(!Player||!M||!Camera||!IsTarget(First)||FVector::Dist(Player->GetActorLocation(),UWardBreakableGlass::TargetPoint(First))>CastSnapshot.Range||!VisibleFrom(Player,First,Camera->GetComponentLocation()))
    {
        if(GetWorld()->GetNetMode()==NM_Client&&bNetPaid)NetCast::Send(GetOwner(),TEXT("lightning"),2);
        bNetPaid=false;bNetResultPending=false;NetPaidMana=0;
        if(M)M->RefundUnreleasedCast(Hands()?Hands()->TakeGesturePayment():0.f,TEXT("lightning"));
        Feedback(TEXT("目标已失效或被遮挡"));return;
    }
    // 联机客人：首目标上行，服务端权威跑链+结算+生成复制电弧；本地收尾预扣账。
    if(GetWorld()->GetNetMode()==NM_Client)
    {
        NetCast::Send(Player,TEXT("lightning"),1,First->GetActorLocation(),FVector::UpVector,0,First);
        M->FinishLightningCast(FLightningRewards());
        bNetPaid=false;
        for(const auto& Sound:CastSounds)if(Sound)ColdSteelSpatialAudio::PlayAtLocation(this, Sound.Get(), Player->GetActorLocation(), EColdSteelAudioTier::SkillAndMagic);
        if(auto* Status=UCombatStatusFormula::GetOrAdd(Player))
        {if(CastSnapshot.bGrantChain)Status->AddChainSpell();if(CastSnapshot.CastHasteStacks>0)Status->AddHaste(CastSnapshot.CastHasteStacks,CastSnapshot.CastHasteDuration);}
        return;
    }
    for(const auto& Sound:CastSounds)if(Sound)ColdSteelSpatialAudio::PlayAtLocation(this, Sound.Get(), Player->GetActorLocation(), EColdSteelAudioTier::SkillAndMagic);
    FVector Start=Camera->GetComponentLocation()+Camera->GetForwardVector()*45-Camera->GetRightVector()*22-Camera->GetUpVector()*20;
    if(!Hands()||!Hands()->TryStaffCastOrigin(Start))
    {
        TArray<USkeletalMeshComponent*> Meshes;Player->GetComponents(Meshes);
        for(auto* Skel:Meshes)
            if(Skel&&Skel->IsVisible()&&Skel->DoesSocketExist(TEXT("hand_l")))
            {Start=Skel->GetSocketLocation(TEXT("hand_l"));break;}
    }
    FLightningRewards Rewards;
    RunChain(Player,M,First,Start,CastSnapshot,Rewards);
    M->FinishLightningCast(Rewards);
    M->NotifyMagicReleased();
    if(auto* Status=UCombatStatusFormula::GetOrAdd(Player))
    {if(CastSnapshot.bGrantChain)Status->AddChainSpell();if(CastSnapshot.CastHasteStacks>0)Status->AddHaste(CastSnapshot.CastHasteStacks,CastSnapshot.CastHasteDuration);}
}
// 链式结算主体：本地释放与服务端权威释放共用（M 可为影子档案，Start 可来自服务端视角位）。
void UFPSLightningComponent::RunChain(APawn* Player,UColdSteelStatusModel* M,AActor* First,const FVector& Start,const FLightningCast& InSpell,FLightningRewards& Rewards)
{
    FLightningCast Spell=InSpell;
    StarMarrow::CaptureSpell(Player,Spell.StarMarrow);
    const bool bGlassFirst=UWardBreakableGlass::IntactPane(First)!=nullptr;
    const int32 MaxHops=bGlassFirst?1:FMath::Max(1,Spell.Count);
    TSet<AActor*> Visited;
    // One census per discharge. Recheck eligibility and positions after each hit
    // because an overload can kill or displace another member of the chain.
    TArray<TWeakObjectPtr<AActor>,TInlineAllocator<32>> Candidates;
    if(MaxHops>1)
        for(TActorIterator<AActor> It(GetWorld());It;++It)
            if(IsTarget(*It)&&!UWardBreakableGlass::IntactPane(*It))Candidates.Add(*It);
    AActor* Cursor=nullptr;
    FVector From=Start;
    int32 HopsExecuted=0;
    int32 OverloadCount=0;
    int32 RefluxUsed=0;
    for(int32 Hop=0;Hop<MaxHops;++Hop)
    {
        AActor* Target=nullptr;
        if(Hop==0)
        {
            Target=First;
        }
        else
        {
            // A destroyed last victim is still a valid launch point.
            const FVector CursorLoc=From;
            FFPSAttackQuery Sight(SCENE_QUERY_STAT(LightningChainSight),true,Player);
            for(AActor* Previous:Visited)
                if(IsValid(Previous)&&(Previous==Cursor||!IsTarget(Previous)))Sight.AddIgnoredActor(Previous);
            float BestUnvisitedDist=Spell.ChainRange;
            AActor* BestUnvisited=nullptr;
            float BestBounceDist=Spell.ChainRange;
            AActor* BestBounce=nullptr;
            for(const auto& Entry:Candidates)
            {
                AActor* Candidate=Entry.Get();
                if(!Candidate||Candidate==Cursor)continue;
                const bool bRepeat=Visited.Contains(Candidate);
                if(bRepeat&&(!Spell.bVoltaicBounceCore||BestUnvisited))continue;
                const float D=FVector::Dist(CursorLoc,Candidate->GetActorLocation());
                if(D>(bRepeat?BestBounceDist:BestUnvisitedDist)||!IsTarget(Candidate)
                    ||!MagicOcclusion::HasExposure(GetWorld(),Candidate,CursorLoc,Sight,Player))continue;
                if(!bRepeat)
                {
                    if(D<=BestUnvisitedDist){BestUnvisitedDist=D;BestUnvisited=Candidate;}
                }
                else if(Spell.bVoltaicBounceCore&&D<=BestBounceDist)
                {
                    BestBounceDist=D;BestBounce=Candidate;
                }
            }
            Target=BestUnvisited?BestUnvisited:BestBounce;
        }
        if(!IsTarget(Target))break;
        const bool bRepeatBounce=Visited.Contains(Target);
        Visited.Add(Target);
        const FVector End=UWardBreakableGlass::TargetPoint(Target);
        float HopMul=Spell.ChainRampPerHop>0.f
            ?(1.f+FMath::Min(Hop,Spell.ChainRampMaxHops)*Spell.ChainRampPerHop)
            :FMath::Pow(1.f-Spell.ChainDecay,Hop);
        if(bRepeatBounce)HopMul*=Spell.BounceRepeatDamageRatio;
        const float ArcWidth=FMath::Clamp(.75f+.25f*FMath::Min(HopMul,1.6f),.75f,1.15f);
        SpawnArc(From,End,Spell,ArcWidth);
        bool bKilled=false;
        if(M->ApplyLightningHit(Player,Target,From,Spell,FMath::FloorToFloat(Spell.Damage*HopMul),Rewards,true,nullptr,nullptr,Spell.HopToughness,&bKilled))
        {
            if(bKilled)AwardLightningReflux(Spell,Rewards,RefluxUsed);
            if(!bKilled&&IsValid(Target)&&IsTarget(Target))
            {
                auto* Status=UCombatStatusFormula::GetOrAdd(Target);
                if(!Status->IsImmune())
                {
                    // Native stun and bell extension were applied once with damage.
                    if(Status->AddElectrified(ThunderHammerRunes::Stacks(Spell,Spell.ElectrifyStacks),Spell.ElectrifyDuration,Spell.OverloadStacks,Spell.ElectricBonusPerStack,Spell.OverloadRetainedStacks))
                        Overload(Target,Spell,Rewards,M,OverloadCount,RefluxUsed);
                }
                if(auto* Electric=Player->FindComponentByClass<UFPSElectricMagicComponent>())
                    Electric->TryTriggerStormResonance(Target);
            }
        }
        Cursor=Target;
        From=End;
        ++HopsExecuted;
    }
    // The last survivor can become isolated on any hop, not only the first.
    if(Spell.bVoltaicBounceCore&&!bGlassFirst&&HopsExecuted<MaxHops&&IsValid(Cursor)&&IsTarget(Cursor))
    {
        const int32 RemainingHops=FMath::Min(Spell.SkyThunderMaxHops,MaxHops-HopsExecuted);
        if(RemainingHops>0)
        {
            FPendingSkyThunder Pending;
            Pending.Caster=Player;
            Pending.Model=M;
            Pending.Target=Cursor;
            Pending.Spell=Spell;
            Pending.RemainingHops=RemainingHops;
            Pending.RefluxUsed=RefluxUsed;
            Pending.OverloadsUsed=OverloadCount;
            Pending.DelayRemaining=Spell.SkyThunderDelaySeconds;
            PendingSkyThunders.Add(MoveTemp(Pending));
        }
    }
}
void UFPSLightningComponent::TickSkyThunders(float Delta)
{
    if(PendingSkyThunders.IsEmpty())return;
    for(int32 I=PendingSkyThunders.Num()-1;I>=0;--I)
    {
        PendingSkyThunders[I].DelayRemaining-=Delta;
        if(PendingSkyThunders[I].DelayRemaining<=0.f)
        {
            FPendingSkyThunder Ready=MoveTemp(PendingSkyThunders[I]);
            PendingSkyThunders.RemoveAtSwap(I);
            ExecuteSkyThunder(Ready);
        }
    }
}
void UFPSLightningComponent::ExecuteSkyThunder(const FPendingSkyThunder& Pending)
{
    UWorld* World=GetWorld();
    if(!World||!GetOwner()||!GetOwner()->HasAuthority())return;
    APawn* Caster=Pending.Caster.Get();
    UColdSteelStatusModel* M=Pending.Model.Get();
    AActor* Target=Pending.Target.Get();
    if(!IsValid(Caster)||!IsValid(M)||!IsTarget(Target))return;
    if(Caster!=GetOwner()||(!UnknownSpell::IsCaster(Caster)
        &&(ColdSteelAuthority::ForPawn(Caster)!=M||M->RuntimePawn()!=Caster)))return;
    if(const auto* Health=Caster->FindComponentByClass<UFPSCombatHealthComponent>();Health&&Health->IsDead())return;
    ColdSteelAuthority::FScope AuthorityScope(M);
    const FVector TargetLoc=Target->GetActorLocation();
    float SkyZ=TargetLoc.Z+1100.f;
    FHitResult CeilHit;
    FCollisionQueryParams CeilQuery(SCENE_QUERY_STAT(LightningSkyThunder),false,Caster);
    CeilQuery.AddIgnoredActor(Target);
    if(World->LineTraceSingleByChannel(CeilHit,TargetLoc+FVector(0,0,60.f),FVector(TargetLoc.X,TargetLoc.Y,SkyZ),ECC_WorldStatic,CeilQuery))
        SkyZ=FMath::Max(float(TargetLoc.Z)+20.f,float(CeilHit.ImpactPoint.Z)-12.f);
    const FVector SkyStart(TargetLoc.X,TargetLoc.Y,SkyZ);
    FLightningCast SkyVisual=Pending.Spell;
    SkyVisual.Duration=.58f;SkyVisual.Fade=.30f;SkyVisual.Segments=12;SkyVisual.Jitter=.055f;
    SpawnArc(SkyStart,TargetLoc,SkyVisual,1.85f,false,true,85.f);
    SpawnArc(SkyStart+FVector(28.f,-22.f,0.f),TargetLoc+FVector(-14.f,12.f,0.f),SkyVisual,.85f,false,false,65.f);
    for(const auto& Sound:CastSounds)if(Sound)ColdSteelSpatialAudio::PlayAtLocation(this, Sound.Get(), TargetLoc, EColdSteelAudioTier::SkillAndMagic);

    FLightningRewards SkyRewards;
    int32 OverloadCount=Pending.OverloadsUsed;
    int32 RefluxUsed=Pending.RefluxUsed;
    const float SkyDamage=FMath::FloorToFloat(Pending.Spell.Damage*(Pending.RemainingHops*Pending.Spell.SkyThunderPerHopRatio));
    bool bKilled=false;
    const float Toughness=Pending.RemainingHops*Pending.Spell.SkyThunderToughness;
    if(SkyDamage>0.f&&M->ApplyLightningHit(Caster,Target,SkyStart,Pending.Spell,SkyDamage,SkyRewards,true,nullptr,nullptr,Toughness,&bKilled))
    {
        if(bKilled)AwardLightningReflux(Pending.Spell,SkyRewards,RefluxUsed);
        // Keep one aggregated damage/training transaction. Apply stacks one segment
        // at a time so an intermediate overload can reset stacks without losing the rest.
        for(int32 I=0;!bKilled&&I<Pending.RemainingHops&&Pending.Spell.SkyThunderElectrifyStacks>0;++I)
        {
            if(!IsValid(Target)||!IsTarget(Target))break;
            auto* Status=UCombatStatusFormula::GetOrAdd(Target);
            if(!Status||Status->IsImmune())break;
            if(Status->AddElectrified(ThunderHammerRunes::Stacks(Pending.Spell,Pending.Spell.SkyThunderElectrifyStacks),Pending.Spell.ElectrifyDuration,Pending.Spell.OverloadStacks,Pending.Spell.ElectricBonusPerStack,Pending.Spell.OverloadRetainedStacks))
                Overload(Target,Pending.Spell,SkyRewards,M,OverloadCount,RefluxUsed);
        }
        if(!bKilled&&IsValid(Target)&&IsTarget(Target))
            if(auto* Electric=Caster->FindComponentByClass<UFPSElectricMagicComponent>())
                Electric->TryTriggerStormResonance(Target);
    }
    M->FinishLightningCast(SkyRewards);
}
// ── 联机服务端入口：首目标重验→权威跑链→伤害/感电/过载全在服务端 ──
bool UFPSLightningComponent::NetRelease(APawn* Caster,const FColdSteelNetCastRequest& Req,UColdSteelStatusModel* Shadow,const FLightningCast& Spell)
{
    AActor* First=Req.Target.Get();
    if(!IsValid(First)||!IsTarget(First))return false;
    const FVector Eye=Caster->GetPawnViewLocation();
    if(FVector::Dist(Caster->GetActorLocation(),UWardBreakableGlass::TargetPoint(First))>Spell.Range*1.15f)return false;
    if(!VisibleFrom(Caster,First,Eye))return false;
    CastSnapshot=Spell;
    FLightningRewards Rewards;
    RunChain(Caster,Shadow,First,Eye+FVector(0,0,-12),Spell,Rewards);
    Shadow->FinishLightningCast(Rewards);
    for(const auto& Sound:CastSounds)if(Sound)ColdSteelSpatialAudio::PlayAtLocation(this, Sound.Get(), Caster->GetActorLocation(), EColdSteelAudioTier::SkillAndMagic);
    if(auto* Status=UCombatStatusFormula::GetOrAdd(Caster))
    {if(Spell.bGrantChain)Status->AddChainSpell();if(Spell.CastHasteStacks>0)Status->AddHaste(Spell.CastHasteStacks,Spell.CastHasteDuration);}
    return true;
}
void UFPSLightningComponent::TriggerWeaponProcLightning(APawn* Caster,UColdSteelStatusModel* M,AActor* Victim,const FVector& Origin,const FVector& VictimLocation,float DamageScale,bool bTargetAlreadyDead)
{
    UWorld* World=GetWorld();
    if(!World||!Caster||!Caster->HasAuthority()||!M||DamageScale<=0.f)return;
    if(World->GetNetMode()!=NM_DedicatedServer&&!ArcSystem)
        ArcSystem=PlayerSkillAssets::Resolve<UNiagaraSystem>(TEXT("/Game/Skills/Lightning/NS_LightningChain.NS_LightningChain"));
    if(World->GetNetMode()!=NM_DedicatedServer&&(CastSounds.Num()!=2||CastSounds.Contains(nullptr)))
    {
        CastSounds.Reset();
        for(int32 I=1;I<=2;++I)
            CastSounds.Add(PlayerSkillAssets::Resolve<USoundBase>(*FString::Printf(TEXT("/Game/Skills/Lightning/S_LightningCast%d.S_LightningCast%d"),I,I)));
    }
    ColdSteelAuthority::FScope AuthorityScope(M);
    FLightningCast Spell=M->LightningStats();
    Spell.Damage=FMath::FloorToFloat(Spell.Damage*DamageScale);
    Spell.OverloadDamage=FMath::FloorToFloat(Spell.OverloadDamage*DamageScale);
    if(Spell.Damage<=0.f&&Spell.OverloadDamage<=0.f)return;

    auto PlaySoundsAt=[&](const FVector& Loc)
    {
        if(World->GetNetMode()==NM_DedicatedServer)return;
        for(const auto& Sound:CastSounds)if(Sound)ColdSteelSpatialAudio::PlayAtLocation(this, Sound.Get(), Loc, EColdSteelAudioTier::SkillAndMagic);
    };

    FLightningRewards Rewards;
    if(!bTargetAlreadyDead)
    {
        if(!IsValid(Victim)||!IsTarget(Victim))return;
        PlaySoundsAt(VictimLocation);
        RunChain(Caster,M,Victim,Origin,Spell,Rewards);
        M->FinishLightningCast(Rewards);
        return;
    }

    // Kill proc (100% guaranteed): always discharge onto death location, then chain into nearest living enemy in ChainRange.
    SpawnArc(Origin,VictimLocation,Spell,1.05f,false,true,68.f);
    PlaySoundsAt(VictimLocation);
    if(Spell.OverloadDamage>0.f)
        UWardBreakableGlass::BreakInRadius(World,VictimLocation,Spell.OverloadRange,Caster);

    AActor* Nearest=nullptr;
    float BestDist=Spell.ChainRange;
    AActor* TraceOrigin=IsValid(Victim)?Victim:Caster;
    for(TActorIterator<AActor> It(World);It;++It)
    {
        AActor* Candidate=*It;
        if(Candidate==Victim||!IsTarget(Candidate)||UWardBreakableGlass::IntactPane(Candidate))continue;
        const float D=FVector::Dist(VictimLocation,Candidate->GetActorLocation());
        if(D>BestDist||!VisibleFrom(TraceOrigin,Candidate,VictimLocation))continue;
        BestDist=D;
        Nearest=Candidate;
    }
    if(Nearest)
    {
        RunChain(Caster,M,Nearest,VictimLocation,Spell,Rewards);
        M->FinishLightningCast(Rewards);
    }
}
void UFPSLightningComponent::NetCastAccepted(uint8 Phase)
{if(Phase==1){NetPaidMana=0.f;bNetResultPending=false;}}
void UFPSLightningComponent::NetCastRejected(uint8 /*Phase*/,uint8 /*Code*/)
{
    bNetPaid=false;
    // A release has already cleared bCommitted. Keep its exact local payment
    // until the receipt so server target rejection also refunds the owning UI.
    const bool HadPayment=bNetResultPending;
    if(bCommitted&&Hands())Hands()->TakeGesturePayment();
    bCommitted=false;LockedTarget.Reset();
    if(HadPayment)if(auto* M=Model())M->RefundUnreleasedCast(NetPaidMana,TEXT("lightning"));
    NetPaidMana=0.f;bNetResultPending=false;
    if(auto* H=Hands())H->CancelSpellGesture(this);
    Feedback(TEXT("施法失败"));
}
void UFPSLightningComponent::NetCastCancelled(uint8 /*Phase*/)
{
    bNetPaid=false;NetPaidMana=0.f;bNetResultPending=false;
}
void UFPSLightningComponent::Cancel()
{
    // 联机客人：凝聚期取消——上报服务端退预留。
    if(GetWorld()&&GetWorld()->GetNetMode()==NM_Client&&bCommitted&&bNetPaid)NetCast::Send(GetOwner(),TEXT("lightning"),2);
    bNetPaid=false;NetPaidMana=0.f;bNetResultPending=false;
    bQueued=false;bCommitted=false;LockedTarget.Reset();
    if(auto* H=Hands())H->CancelSpellGesture(this);
    PendingSkyThunders.Reset();
    for(auto& Arc:Arcs)if(Arc.IsValid())Arc->Destroy();Arcs.Reset();
}
void UFPSLightningComponent::InterruptPending()
{
    if(bCommitted)Feedback(TEXT("施法中断"));
    if(GetWorld()&&GetWorld()->GetNetMode()==NM_Client&&bCommitted&&bNetPaid)NetCast::Send(GetOwner(),TEXT("lightning"),2);
    bNetPaid=false;NetPaidMana=0.f;bNetResultPending=false;
    bQueued=bCommitted=false;LockedTarget.Reset();
    // Contact already applied its damage; cancelling recovery does not undo it.
}
void UFPSLightningComponent::TickComponent(float Delta,ELevelTick Type,FActorComponentTickFunction* Tick)
{
    Super::TickComponent(Delta,Type,Tick);
    if(const auto* Health=GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>();Health&&Health->IsDead())
    {if(bCommitted)if(auto* M=Model())M->RefundUnreleasedCast(Hands()?Hands()->TakeGesturePayment():0.f,TEXT("lightning"));Cancel();return;}
    if(bCommitted&&(!Hands()||!Hands()->IsSpellGesture(this))){bCommitted=false;LockedTarget.Reset();}
    TickSkyThunders(Delta);
    Arcs.RemoveAll([](const auto& A){return !A.IsValid();});ServiceQueue();
}
void UFPSLightningComponent::EndPlay(EEndPlayReason::Type Reason){Cancel();Super::EndPlay(Reason);}
