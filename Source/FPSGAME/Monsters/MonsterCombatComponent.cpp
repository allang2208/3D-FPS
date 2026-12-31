#include "MonsterCombatComponent.h"
#include "../Skills/IlluminationMarkComponent.h"
#include "DarkHighPriestBoss.h"
#include "LoadbearerLord.h"
#include "../Movement/EntityBodyContact.h"
#include "DrownedNunLord.h"
#include "MonsterAIContract.h"
#include "MonsterTargeting.h"
#include "../WorldGeneration/VillageDefenseCombat.h"
#include "../WorldGeneration/VillageThreatOutlines.h"
#include "../WorldGeneration/VillageDefenseSection.h"
#include "../WorldGeneration/ChapelShrine.h"
#include "MonsterPresentationBudget.h"
#include "UnknownHumanoid.h"
#include "../Weapons/AncientSealSeat.h"
#include "MonsterNetworkHitHistory.h"
#include "NightWardenMonster.h"
#include "HeQueMonster.h"
#include "RootCrownRigPreview.h"
#include "M66IncineratorMonster.h"
#include "../Weapons/ThermalTargetSubsystem.h"
#include "Engine/World.h"
#include "BoundCongregate.h"
#include "VortexCofferM25.h"
#include "M25MagicComponent.h"
#include "M10Mawcrawler.h"
#include "SpiralPillarM14.h"
#include "HangingBellM09.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../UI/ColdSteelEnhancementSystem.h"
#include "Engine/GameInstance.h"
#include "MonsterCombatTuning.h"
#include "../Skills/IceWallCombat.h"
#include "MonsterCoreStats.h"
#include "MonsterAIController.h"
#include "NurseZombie.h"
#include "BlindSupplicantMonster.h"
#include "MantisM27Monster.h"
#include "HumanoidKnockdownComponent.h"
#include "Mutant3.h"
#include "HandBrainMonster.h"
#include "TimerManager.h"
#include "UObject/StrongObjectPtr.h"
#include "FleshHandMonster.h"
#include "FleshHandKnockdownComponent.h"
#include "PoisonMaggotMonster.h"
#include "HundredEyedSlagMonster.h"
#include "WolfMonster.h"
#include "ForestWolfMonster.h"
#include "WildlifeAnimal.h"
#include "WitchMonster.h"
#include "HammerMinerZombie.h"
#include "LanternMinerZombie.h"
#include "DemolisherMinerZombie.h"
#include "ForemanZombie.h"
#include "SupportBeamBrute.h"
#include "BlueCrystalOreSpider.h"
#include "ChestSerpentElite.h"
#include "ShadowWidowLord.h"
#include "BlueCrystalResearcher.h"
#include "BlueCrystalKnight.h"
#include "CrystalCorruptedMiner.h"
#include "MagicCrystalObelisk.h"
#include "ScorchedFireMage.h"
#include "AbyssalChoirMatriarch.h"
#include "SymbioticHeartBoss.h"
#include "BlueCrystalSeveredHand.h"
#include "Animation/AnimSequence.h"
#include "Animation/Skeleton.h"
#include "Components/SkeletalMeshComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Net/UnrealNetwork.h"
#if WITH_EDITOR
#include "Animation/AnimData/IAnimationDataModel.h"
#include "Animation/AnimData/IAnimationDataController.h"
#endif
UMonsterCombatComponent::UMonsterCombatComponent(){PrimaryComponentTick.bCanEverTick=true;SetIsReplicatedByDefault(true);}
void UMonsterCombatComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(UMonsterCombatComponent,HitReactions);
 DOREPLIFETIME(UMonsterCombatComponent,MeleeStrideUntil);
    DOREPLIFETIME(UMonsterCombatComponent,ReactionDuration);
    DOREPLIFETIME(UMonsterCombatComponent,bStunned);
    DOREPLIFETIME(UMonsterCombatComponent,NetStunSeconds);
    DOREPLIFETIME(UMonsterCombatComponent,ToughnessState);
    DOREPLIFETIME(UMonsterCombatComponent,NetStunEndsAt);
}

void UMonsterCombatComponent::OnRep_HitReactions()
{
 if(auto* Budget=GetWorld()->GetSubsystem<UMonsterPresentationBudget>())Budget->Promote(this);
    // 远端副本镜像：只播表现（各怪类的 StartHitPresentation/SetHitPresentationTime
    // 都是纯动画/姿态写入，客户端安全；AI 移动与击退位移仍归服务端权威）。
    if(!GetOwner()||GetOwner()->HasAuthority()||IsDead())return;
    if(GetOwner()->IsA<AUnknownHumanoid>() || GetOwner()->IsA<AAbyssalChoirMatriarch>())return;
    if(const auto* Contract=Cast<IMonsterAIContract>(GetOwner());Contract&&Contract->OwnsMonsterReactionPresentation())return;
    ReactionTime=0.f;bNetReacting=ReactionDuration>0.f;
    // Explicit stun uses a replicated server deadline; a new hit cannot restart it.
    bStunned=StunSecondsRemaining()>0.f;
    const bool bContinueSway=BeginHumanoidStun(ReactionDuration);
    if(auto* C=Cast<ACharacter>(GetOwner()))
    {
        if(C->IsA<ARootCrownRigPreview>()||C->IsA<AM66IncineratorMonster>()||C->IsA<AHeQueMonster>()) {} // Its native player owns the cancellation fade.
        else if(auto* BC=Cast<ABoundCongregate>(C))BC->StartHitPresentation();
        else if(auto* M25=Cast<AVortexCofferM25>(C))M25->StartHitPresentation();
 else if(auto* M14=Cast<ASpiralPillarM14>(C))M14->StartHitPresentation();
 else if(auto* M09=Cast<AHangingBellM09>(C))M09->StartHitPresentation();
 else if(auto* M10=Cast<AM10Mawcrawler>(C))M10->StartHitPresentation();
        else if(auto* S=Cast<AHundredEyedSlagMonster>(C))S->StartHitPresentation();
        else if(auto* F=Cast<AFleshHandMonster>(C))F->StartHitPresentation();
        else if(auto* W=Cast<AWolfMonster>(C))W->StartHitPresentation();
        else if(auto* N=Cast<ANurseZombie>(C)){if(!bContinueSway)N->StartHitPresentation(HitClip,ReactionDuration);}
        else if(HitClip){C->GetMesh()->PlayAnimation(HitClip,false);C->GetMesh()->SetPlayRate(0);C->GetMesh()->SetPosition(0,false);}
        else C->GetMesh()->SetPlayRate(0);
    }
}
void UMonsterCombatComponent::BeginPlay()
{
    Super::BeginPlay();
    if(auto* Village=GetWorld()->GetSubsystem<UVillageThreatOutlines>())Village->RegisterMonster(this);
    if(auto* Thermal=GetWorld()->GetSubsystem<UThermalTargetSubsystem>())Thermal->RegisterMonster(this);
    // 韧性走类别×阶级基准表（MonsterCoreStats，2026-09-29）：晚于地牢导演写入实例
    // Rank（SpawnDeferred 阶段先写 Rank 再 FinishSpawning→BeginPlay），覆盖构造器默认。
    if(GetOwner()->HasAuthority())
    {
        MonsterCoreStats::ApplyToughnessProfile(GetOwner());
        PublishToughnessState();
    }
    LoadHumanoidStun();
    InitializeNetworkHitHistory();
    if(auto* Budget=GetWorld()->GetSubsystem<UMonsterPresentationBudget>())Budget->Register(this);
    if(auto* OwnerChar=Cast<ACharacter>(GetOwner()))
    {
        UEntityContactSubsystem::ApplyLayer1CapsuleDiscipline(OwnerChar);
        if(auto* ContactSub=GetWorld()?GetWorld()->GetSubsystem<UEntityContactSubsystem>():nullptr)
            ContactSub->RegisterEntity(OwnerChar,UEntityContactSubsystem::BuildDefaultProfile(OwnerChar));
    }
}
void UMonsterCombatComponent::InitializeNetworkHitHistory()
{
    auto* Character=Cast<ACharacter>(GetOwner());
    if(!Character||!Character->HasAuthority()||!FMonsterNetworkHitHistory::Supports(Character))return;
    if(!NetworkHitHistory)NetworkHitHistory=MakeShared<FMonsterNetworkHitHistory>(Character);
    if(!NetworkHitPoseHandle.IsValid())NetworkHitPoseHandle=Character->GetMesh()->RegisterOnBoneTransformsFinalizedDelegate(
        FOnBoneTransformsFinalizedMultiCast::FDelegate::CreateUObject(this,&ThisClass::CaptureNetworkHitPose));
    CaptureNetworkHitPose();
}
void UMonsterCombatComponent::CaptureNetworkHitPose(){if(NetworkHitHistory)NetworkHitHistory->Capture();}
void UMonsterCombatComponent::EndPlay(const EEndPlayReason::Type Reason)
{
    // Deferred teardown can detach the actor from its world before the component ends play.
    auto* OwnerChar=Cast<ACharacter>(GetOwner());
    if(UWorld* World=GetWorld(); IsValid(World))
    {
        // A channel close can unload the BP before a nearby HandBrain
        // re-enters relevance. Retain only its class for one short window,
        // never the old pawn, collision, pose, target or camera component.
        if(OwnerChar&&OwnerChar->IsA<AHandBrainMonster>()&&!World->bIsTearingDown
            &&World->GetNetMode()==NM_Client&&Reason==EEndPlayReason::Destroyed)
        {
            FTimerHandle Grace;
            World->GetTimerManager().SetTimer(Grace,
                FTimerDelegate::CreateLambda([Pin=TStrongObjectPtr<UClass>(OwnerChar->GetClass())]() mutable {Pin.Reset();}),
                5.f,false);
        }
        if(OwnerChar)
            if(auto* Contacts=World->GetSubsystem<UEntityContactSubsystem>())Contacts->UnregisterEntity(OwnerChar);
        if(auto* Village=World->GetSubsystem<UVillageThreatOutlines>())Village->UnregisterMonster(this);
        if(auto* Budget=World->GetSubsystem<UMonsterPresentationBudget>())Budget->Unregister(this);
    }
    if(NetworkHitPoseHandle.IsValid() && OwnerChar && IsValid(OwnerChar->GetMesh()))
        OwnerChar->GetMesh()->UnregisterOnBoneTransformsFinalizedDelegate(NetworkHitPoseHandle);
    NetworkHitPoseHandle.Reset();NetworkHitHistory.Reset();Super::EndPlay(Reason);
}
bool UMonsterCombatComponent::ResolveNetworkHit(FHitResult& Hit,double At) const
{
    return !NetworkHitHistory||NetworkHitHistory->Resolve(Hit,At);
}
bool UMonsterCombatComponent::GetVitals(float& Health,float& MaxHealth,FText& Name) const
{
 if(const auto* Unknown=Cast<AUnknownHumanoid>(GetOwner())){Health=Unknown->Health;MaxHealth=Unknown->MaxHealth;Name=Unknown->GetDisplayNameText();return true;}

 if(const auto* Animal=Cast<AColdSteelAnimal>(GetOwner())){Health=Animal->Health;MaxHealth=Animal->MaxHealth;Name=Animal->GetDisplayName();return true;}
 if(const auto* HeQue=Cast<AHeQueMonster>(GetOwner())){Health=HeQue->Health;MaxHealth=HeQue->MaxHealth;Name=FText::FromString(TEXT("合阙 M-36"));return true;}
 if(const auto* BCK=Cast<ABlueCrystalKnight>(GetOwner())){Health=BCK->Health;MaxHealth=BCK->MaxHealth;Name=FText::FromString(TEXT("侵蚀骑士·Анна"));return true;}
 if(const auto* ObeliskBoss=Cast<AMagicCrystalObelisk>(GetOwner())){Health=ObeliskBoss->Health;MaxHealth=ObeliskBoss->MaxHealth;Name=FText::FromString(TEXT("魔晶方尖碑"));return true;}
 if(const auto* SHB=Cast<ASymbioticHeartBoss>(GetOwner())){Health=SHB->Health;MaxHealth=SHB->MaxHealth;Name=FText::FromString(TEXT("共生心脏"));return true;}
 if(const auto* Bat=Cast<AAbyssalChoirMatriarch>(GetOwner())){Health=Bat->Health;MaxHealth=Bat->MaxHealth;Name=FText::FromString(TEXT("深渊鸣母"));return true;}
 if(const auto* BSH=Cast<ABlueCrystalSeveredHand>(GetOwner())){Health=BSH->Health;MaxHealth=BSH->MaxHealth;Name=FText::FromString(TEXT("被侵蚀的左手"));return true;}
 if(const auto* M66=Cast<AM66IncineratorMonster>(GetOwner())){Health=M66->Health;MaxHealth=M66->MaxHealth;Name=FText::FromString(TEXT("焚骸 M-35"));return true;}
 if(const auto* Crown=Cast<ARootCrownRigPreview>(GetOwner())){Health=Crown->Health;MaxHealth=Crown->MaxHealth;Name=FText::FromString(TEXT("根冠 M-34"));return true;}
 if(const auto* BC=Cast<ABoundCongregate>(GetOwner())){Health=BC->Health;MaxHealth=BC->MaxHealth;Name=FText::FromString(TEXT("缚群 M-32"));return true;}
 if(const auto* M25=Cast<AVortexCofferM25>(GetOwner())){Health=M25->Health;MaxHealth=M25->MaxHealth;Name=FText::FromString(TEXT("涡电匣 M-30"));return true;}
 if(const auto* M14=Cast<ASpiralPillarM14>(GetOwner())){Health=M14->Health;MaxHealth=M14->MaxHealth;Name=FText::FromString(TEXT("螺柱 M-14"));return true;}
 if(const auto* M09=Cast<AHangingBellM09>(GetOwner())){Health=M09->Health;MaxHealth=M09->MaxHealth;Name=FText::FromString(TEXT("悬钟 M-13"));return true;}
 if(const auto* M10=Cast<AM10Mawcrawler>(GetOwner())){Health=M10->Health;MaxHealth=M10->MaxHealth;Name=FText::FromString(TEXT("沉匣 M-33"));return true;}
 if(const auto* S=Cast<AHundredEyedSlagMonster>(GetOwner())){Health=S->Health;MaxHealth=S->MaxHealth;Name=FText::FromString(TEXT("百目炉渣 M-12"));return true;}
 if(const auto* F=Cast<AFleshHandMonster>(GetOwner())){Health=F->Health;MaxHealth=F->MaxHealth;Name=FText::FromString(F->bMinion?TEXT("小皮肤手"):TEXT("异变巨手"));return true;}
 if(const auto* W=Cast<AWolfMonster>(GetOwner()))
 {Health=W->Health;MaxHealth=W->MaxHealth;Name=W->MonsterDisplayName;return true;}
 if(const auto* M07=Cast<ABlindSupplicantMonster>(GetOwner()))
 {Health=M07->Health;MaxHealth=M07->MaxHealth;Name=M07->MonsterDisplayName;return true;}
 if(const auto* M27=Cast<AMantisM27Monster>(GetOwner()))
 {Health=M27->Health;MaxHealth=M27->MaxHealth;Name=M27->MonsterDisplayName;return true;}
 if(const auto* N=Cast<ANurseZombie>(GetOwner()))
 {
  Health=N->Health;MaxHealth=N->MaxHealth;
  if(N->ActorHasTag(TEXT("LivingStaffMale")))Name=FText::FromString(TEXT("男性员工 M-01"));
  else if(N->ActorHasTag(TEXT("LivingStaffFemaleA")))Name=FText::FromString(TEXT("女性员工A M-01"));
  else if(N->ActorHasTag(TEXT("LivingStaffFemaleB")))Name=FText::FromString(TEXT("女性员工B M-01"));
  else if(N->ActorHasTag(TEXT("FacelessSecurity")))Name=FText::FromString(TEXT("安保员 M-01"));
  else if(N->ActorHasTag(TEXT("CargoPorter")))Name=FText::FromString(TEXT("搬运工 M-01"));
  else if(N->ActorHasTag(TEXT("CargoTechnician")))Name=FText::FromString(TEXT("技术员 M-01"));
  else if(N->ActorHasTag(TEXT("FacelessReceptionist")))Name=FText::FromString(TEXT("接待员 M-01"));
  else if(N->ActorHasTag(TEXT("EcologyGardener")))Name=FText::FromString(TEXT("园艺师 M-01"));
  else if(N->ActorHasTag(TEXT("FacelessResearcher")))Name=FText::FromString(TEXT("研究员 M-01"));
  else if(N->ActorHasTag(TEXT("CrystalCorruptedMiner")))Name=FText::FromString(TEXT("晶体侵蚀的矿工"));
  else if(N->ActorHasTag(TEXT("ForemanZombie")))Name=FText::FromString(TEXT("僵尸工头"));
  else if(N->ActorHasTag(TEXT("SupportBeamBrute")))Name=FText::FromString(TEXT("矿井搬运工"));
  else if(N->ActorHasTag(TEXT("BlueCrystalOreSpider")))Name=FText::FromString(TEXT("蓝晶矿石蜘蛛"));
  else if(N->ActorHasTag(TEXT("ChestSerpent")))Name=FText::FromString(TEXT("宝箱蛇"));
  else if(N->ActorHasTag(TEXT("ShadowWidow")))Name=FText::FromString(TEXT("碑影圣母"));
  else if(N->ActorHasTag(TEXT("DarkHighPriest")))Name=FText::FromString(TEXT("黑暗大祭司"));
  else if(N->ActorHasTag(TEXT("FreshlyCorruptedResearcher")))Name=FText::FromString(TEXT("刚被侵蚀的研究员"));
  else if(N->ActorHasTag(TEXT("BlueCrystalResearcher")))Name=FText::FromString(TEXT("蓝晶受控研究员"));
  else if(N->ActorHasTag(TEXT("DemolisherMinerZombie")))Name=FText::FromString(TEXT("爆破专家"));
  else if(N->ActorHasTag(TEXT("LanternMinerZombie")))Name=FText::FromString(TEXT("提灯矿工"));
  else if(N->ActorHasTag(TEXT("HammerMinerZombie")))Name=FText::FromString(TEXT("矿工（短锤）"));
  else if(N->ActorHasTag(TEXT("MinerZombie")))Name=FText::FromString(TEXT("矿工（十字镐）"));
  else Name=FText::FromString(N->ActorHasTag(TEXT("Witch"))?TEXT("巫婆"):N->ActorHasTag(TEXT("Mutant3"))?TEXT("突变体-3"):N->ActorHasTag(TEXT("FatZombie"))?TEXT("感染者"):TEXT("护士僵尸"));
  return true;
 }
 if(const auto* H=Cast<AHandBrainMonster>(GetOwner()))
 {Health=H->Health;MaxHealth=H->MaxHealth;Name=FText::FromString(TEXT("手脑"));return true;}
 if(const auto* M=Cast<APoisonMaggotMonster>(GetOwner()))
 {Health=M->Health;MaxHealth=M->MaxHealth;Name=FText::FromString(TEXT("毒蛆"));return true;}
 if(const auto* Contract=Cast<IMonsterAIContract>(GetOwner()))
 {return Contract->GetMonsterVitals(Health,MaxHealth,Name);}
 return false;
}
bool UMonsterCombatComponent::GetShield(float& OutShield,float& OutMaxShield) const
{
 OutShield=0.f;OutMaxShield=0.f;
 if(const auto* Priest=Cast<ADarkHighPriestBoss>(GetOwner()))return Priest->WardVitals(OutShield,OutMaxShield);
 if(const auto* Nun=Cast<ADrownedNunLord>(GetOwner()))return Nun->GetWardVitals(OutShield,OutMaxShield);
 if(const auto* BCK=Cast<ABlueCrystalKnight>(GetOwner()))
 {
  OutShield=FMath::Max(0.f,BCK->CurrentShield);
  OutMaxShield=FMath::Max(0.f,BCK->MaxShield);
  return OutMaxShield>0.f;
 }
 if(const auto* SFM=Cast<AScorchedFireMage>(GetOwner()))
 {
  OutShield=FMath::Max(0.f,SFM->CurrentShield);
  OutMaxShield=FMath::Max(0.f,SFM->MaxShield);
  return OutMaxShield>0.f;
 }
 return false;
}
bool UMonsterCombatComponent::IsDead() const
{
 if(const auto* Unknown=Cast<AUnknownHumanoid>(GetOwner()))return Unknown->Dead();

 if(const auto* Animal=Cast<AColdSteelAnimal>(GetOwner()))return Animal->IsDead();
 if(const auto* Warden=Cast<ANightWardenMonster>(GetOwner()))return Warden->IsActorBeingDestroyed();
 if(const auto* HeQue=Cast<AHeQueMonster>(GetOwner()))return HeQue->Dead();
 if(const auto* BCK=Cast<ABlueCrystalKnight>(GetOwner()))return BCK->IsDead();
 if(const auto* ObeliskBoss=Cast<AMagicCrystalObelisk>(GetOwner()))return ObeliskBoss->IsDead();
 if(const auto* SHB=Cast<ASymbioticHeartBoss>(GetOwner()))return SHB->IsDead();
 if(const auto* Bat=Cast<AAbyssalChoirMatriarch>(GetOwner()))return Bat->IsDead();
 if(const auto* BSH=Cast<ABlueCrystalSeveredHand>(GetOwner()))return BSH->IsDead();
 if(const auto* M66=Cast<AM66IncineratorMonster>(GetOwner()))return M66->Dead();
 if(const auto* Crown=Cast<ARootCrownRigPreview>(GetOwner()))return Crown->Dead();
 if(const auto* BC=Cast<ABoundCongregate>(GetOwner()))return BC->Dead();
 if(const auto* M25=Cast<AVortexCofferM25>(GetOwner()))return M25->Dead();
 if(const auto* M14=Cast<ASpiralPillarM14>(GetOwner()))return M14->Dead();
 if(const auto* M09=Cast<AHangingBellM09>(GetOwner()))return M09->Dead();
 if(const auto* M10=Cast<AM10Mawcrawler>(GetOwner()))return M10->Dead();
 if(const auto* S=Cast<AHundredEyedSlagMonster>(GetOwner()))return S->Dead();
 if(auto* F=Cast<AFleshHandMonster>(GetOwner()))return F->Dead();
 if(auto* W=Cast<AWolfMonster>(GetOwner()))return W->Dead();
 if(auto* N=Cast<ANurseZombie>(GetOwner()))return N->State==ENurseState::Dead;
 if(auto* H=Cast<AHandBrainMonster>(GetOwner()))return H->Dead();
 if(auto* M=Cast<APoisonMaggotMonster>(GetOwner()))return M->Dead();
 if(const auto* Contract=Cast<IMonsterAIContract>(GetOwner()))return Contract->IsMonsterDead();
 return true;
}
bool UMonsterCombatComponent::IsControlled() const
{
 if(const auto* Unknown=Cast<AUnknownHumanoid>(GetOwner()))return Unknown->Controlled();

 if(const auto* Warden=Cast<ANightWardenMonster>(GetOwner()))return Warden->IsControlled();
 if(const auto* HeQue=Cast<AHeQueMonster>(GetOwner()))return HeQue->Controlled();
 if(const auto* BCK=Cast<ABlueCrystalKnight>(GetOwner()))return BCK->State==EBlueCrystalKnightState::HitReaction;
 if(const auto* ObeliskBoss=Cast<AMagicCrystalObelisk>(GetOwner()))return ObeliskBoss->IsControlled();
 if(const auto* SHB=Cast<ASymbioticHeartBoss>(GetOwner()))return SHB->IsControlled();
 if(const auto* Bat=Cast<AAbyssalChoirMatriarch>(GetOwner()))return Bat->IsControlled();
 if(const auto* BSH=Cast<ABlueCrystalSeveredHand>(GetOwner()))return BSH->State==ESeveredHandState::Staggered||BSH->State==ESeveredHandState::HitReaction;
 if(const auto* M66=Cast<AM66IncineratorMonster>(GetOwner()))return M66->Controlled();
 if(const auto* Crown=Cast<ARootCrownRigPreview>(GetOwner()))return Crown->Controlled();
 if(const auto* BC=Cast<ABoundCongregate>(GetOwner()))return BC->Controlled();
 if(const auto* M25=Cast<AVortexCofferM25>(GetOwner()))return M25->Controlled();
 if(const auto* M14=Cast<ASpiralPillarM14>(GetOwner()))return M14->State==EM14State::Stagger;
 if(const auto* M09=Cast<AHangingBellM09>(GetOwner()))return M09->State==EM09State::Stagger;
 if(const auto* M10=Cast<AM10Mawcrawler>(GetOwner()))return M10->State==EM10State::Stagger;
 if(const auto* S=Cast<AHundredEyedSlagMonster>(GetOwner()))return S->Controlled();
 if(auto* F=Cast<AFleshHandMonster>(GetOwner()))return F->State==EFleshHandState::Stagger||IsKnockedDown();
 if(auto* W=Cast<AWolfMonster>(GetOwner()))return W->State==EWolfState::Stagger;
 if(auto* N=Cast<ANurseZombie>(GetOwner()))return N->State==ENurseState::Stagger || (N->Knockdown && N->Knockdown->IsControlling());
 if(auto* H=Cast<AHandBrainMonster>(GetOwner()))return H->State==EHandBrainState::Stagger;
 if(auto* M=Cast<APoisonMaggotMonster>(GetOwner()))return M->State==EPoisonMaggotState::Stagger;
 if(const auto* Contract=Cast<IMonsterAIContract>(GetOwner()))return Contract->IsMonsterControlled();
 return false;
}
bool UMonsterCombatComponent::IsKnockedDown() const
{
 if(const auto* HeQue=Cast<AHeQueMonster>(GetOwner()))return HeQue->IsKnockedDown();
 if(const auto* M66=Cast<AM66IncineratorMonster>(GetOwner()))return M66->IsKnockedDown();
 if(const auto* Crown=Cast<ARootCrownRigPreview>(GetOwner()))return Crown->IsKnockedDown();
 if(const auto* F=Cast<AFleshHandMonster>(GetOwner()))return F->Knockdown&&F->Knockdown->IsControlling();
 if(const auto* N=Cast<ANurseZombie>(GetOwner()))return N->Knockdown&&N->Knockdown->IsControlling();
 if(const auto* Contract=Cast<IMonsterAIContract>(GetOwner()))return Contract->IsMonsterKnockedDown();
 return false;
}
bool UMonsterCombatComponent::IsBusy() const
{
 if(const auto* Serpent=Cast<AChestSerpentElite>(GetOwner());Serpent&&Serpent->IsDisguised())return true;
 if(const auto* Unknown=Cast<AUnknownHumanoid>(GetOwner()))return Unknown->Busy()||Unknown->Controlled();

 if(IsDead()||IsControlled())return true;
 if(const auto* Warden=Cast<ANightWardenMonster>(GetOwner()))return Warden->IsAttacking();
 if(const auto* HeQue=Cast<AHeQueMonster>(GetOwner()))return HeQue->Busy();
 if(const auto* BCK=Cast<ABlueCrystalKnight>(GetOwner()))return BCK->IsBusy();
 if(const auto* ObeliskBoss=Cast<AMagicCrystalObelisk>(GetOwner()))return ObeliskBoss->IsCasting();
 if(const auto* SHB=Cast<ASymbioticHeartBoss>(GetOwner()))return SHB->IsBusy();
 if(const auto* Bat=Cast<AAbyssalChoirMatriarch>(GetOwner()))return Bat->IsBusy();
 if(const auto* BSH=Cast<ABlueCrystalSeveredHand>(GetOwner()))return BSH->State==ESeveredHandState::Punch||BSH->State==ESeveredHandState::Staggered||BSH->State==ESeveredHandState::HitReaction||BSH->State==ESeveredHandState::AirToss;
 if(const auto* M66=Cast<AM66IncineratorMonster>(GetOwner()))return M66->Busy();
 if(const auto* Crown=Cast<ARootCrownRigPreview>(GetOwner()))return Crown->Busy();
 if(const auto* BC=Cast<ABoundCongregate>(GetOwner()))return BC->Busy();
 if(const auto* M25=Cast<AVortexCofferM25>(GetOwner()))return M25->AttackBusy();
 if(const auto* M14=Cast<ASpiralPillarM14>(GetOwner()))return M14->Busy();
 if(const auto* M09=Cast<AHangingBellM09>(GetOwner()))return M09->Busy();
 if(const auto* M10=Cast<AM10Mawcrawler>(GetOwner()))return M10->Busy();
 if(const auto* S=Cast<AHundredEyedSlagMonster>(GetOwner()))return S->Busy();
 if(auto* F=Cast<AFleshHandMonster>(GetOwner()))return F->Busy();
 if(auto* W=Cast<AWolfMonster>(GetOwner()))return W->Busy();
 if(const auto* SB=Cast<ASupportBeamBrute>(GetOwner()))if(SB->IsBeamBreaking()||SB->IsCharging())return true;
 if(const auto* MZ=Cast<AMinerZombie>(GetOwner()))if(MZ->IsEmerging())return true;
 if(auto* N=Cast<ANurseZombie>(GetOwner()))return N->State==ENurseState::Attack;
 if(auto* H=Cast<AHandBrainMonster>(GetOwner()))return H->State==EHandBrainState::Slam||H->State==EHandBrainState::Howl||H->IsSpecialAttack();
 if(auto* M=Cast<APoisonMaggotMonster>(GetOwner()))return M->State==EPoisonMaggotState::Spitting;
 if(const auto* Contract=Cast<IMonsterAIContract>(GetOwner()))return Contract->IsMonsterBusy();
 return false;
}
void UMonsterCombatComponent::SetTarget(APawn* P)
{
 if(auto* HeQue=Cast<AHeQueMonster>(GetOwner()))HeQue->SetCombatTarget(P);
 if(auto* BCK=Cast<ABlueCrystalKnight>(GetOwner()))BCK->SetCombatTarget(P);
 if(auto* SHB=Cast<ASymbioticHeartBoss>(GetOwner()))SHB->SetCombatTarget(P);
 if(auto* Bat=Cast<AAbyssalChoirMatriarch>(GetOwner()))Bat->SetCombatTarget(P);
 if(auto* M66=Cast<AM66IncineratorMonster>(GetOwner()))M66->SetCombatTarget(P);
 if(auto* Crown=Cast<ARootCrownRigPreview>(GetOwner()))Crown->SetTarget(P);
 if(auto* BC=Cast<ABoundCongregate>(GetOwner()))BC->SetTarget(P);
 if(auto* M25=Cast<AVortexCofferM25>(GetOwner()))M25->SetCombatTarget(P);
 if(auto* M14=Cast<ASpiralPillarM14>(GetOwner()))M14->SetTarget(P);
 if(auto* M09=Cast<AHangingBellM09>(GetOwner()))M09->SetTarget(P);
 if(auto* M10=Cast<AM10Mawcrawler>(GetOwner()))M10->SetTarget(P);
 if(auto* S=Cast<AHundredEyedSlagMonster>(GetOwner()))S->SetTarget(P);
 if(auto* F=Cast<AFleshHandMonster>(GetOwner()))F->SetTarget(P);
 if(auto* W=Cast<AWolfMonster>(GetOwner()))W->SetTarget(P);
 if(auto* N=Cast<ANurseZombie>(GetOwner()))N->Target=P;
 if(auto* H=Cast<AHandBrainMonster>(GetOwner()))H->Target=P;
 if(auto* M=Cast<APoisonMaggotMonster>(GetOwner()))M->SetTarget(P);
 if(auto* Contract=Cast<IMonsterAIContract>(GetOwner()))Contract->SetMonsterTarget(P);
}
bool UMonsterCombatComponent::CanAttack(APawn* P) const
{
 if(MonsterTargeting::IsDownedArtisan(P))return false;
 if(Cast<ANurseZombie>(GetOwner()))if(auto* Wall=VillageDefenseCombat::Blocking(Cast<APawn>(GetOwner()),P))P=Wall;
 if(const auto* Unknown=Cast<AUnknownHumanoid>(GetOwner()))return Unknown->CanAttack(P);

 if(!IsValid(P)||IsBusy())return false;
 if(const auto* Warden=Cast<ANightWardenMonster>(GetOwner()))return Warden->CanAttack(P);
 if(const auto* HeQue=Cast<AHeQueMonster>(GetOwner()))return HeQue->CanAttack(P);
 if(const auto* BCK=Cast<ABlueCrystalKnight>(GetOwner()))return BCK->CanAttackTarget(P);
 if(const auto* ObeliskBoss=Cast<AMagicCrystalObelisk>(GetOwner()))return ObeliskBoss->CanAttackTarget(P);
 if(const auto* SHB=Cast<ASymbioticHeartBoss>(GetOwner()))return SHB->CanAttackTarget(P);
 if(const auto* Bat=Cast<AAbyssalChoirMatriarch>(GetOwner()))return Bat->CanAttackTarget(P);
 if(const auto* M66=Cast<AM66IncineratorMonster>(GetOwner()))return M66->CanAttack(P);
 if(const auto* Crown=Cast<ARootCrownRigPreview>(GetOwner()))return Crown->CanAttack(P);
 if(const auto* BC=Cast<ABoundCongregate>(GetOwner()))return BC->CanAttack(P);
 if(const auto* M27=Cast<AMantisM27Monster>(GetOwner()))return M27->CanStartMantisAttack(P);
 if(const auto* M25=Cast<AVortexCofferM25>(GetOwner()))return M25->CanAttackTarget(P);
 if(const auto* M14=Cast<ASpiralPillarM14>(GetOwner()))return M14->CanAttack(P);
 if(const auto* M09=Cast<AHangingBellM09>(GetOwner()))return M09->CanAttack(P);
 if(const auto* M10=Cast<AM10Mawcrawler>(GetOwner()))return M10->CanAttack(P);
 if(const auto* S=Cast<AHundredEyedSlagMonster>(GetOwner()))return S->CanAttack(P);
 if(auto* F=Cast<AFleshHandMonster>(GetOwner()))return F->CanAttack(P);
 if(auto* Witch=Cast<AWitchMonster>(GetOwner()))return Witch->CanCast(P);
 if(auto* Mutant=Cast<AMutant3>(GetOwner()))return Mutant->CanStartFeralAttack(P);
 if(auto* W=Cast<AWolfMonster>(GetOwner()))return W->CanAttack(P);
 if(auto* M=Cast<APoisonMaggotMonster>(GetOwner()))return M->CanSpit(P);
 if(const auto* M07=Cast<ABlindSupplicantMonster>(GetOwner()))return M07->CanAttackTarget(P);
 if(const auto* Miner=Cast<AMinerZombie>(GetOwner()))return Miner->CanMinerAttackTarget(P);
 const FVector Aim=VillageDefenseCombat::Aim(P,GetOwner()->GetActorLocation());
 const float D=FVector::Dist2D(Aim,GetOwner()->GetActorLocation());
 if(auto* Priest=Cast<ADarkHighPriestBoss>(GetOwner()))return Priest->CanSingAt(P);
 if(auto* Widow=Cast<AShadowWidowLord>(GetOwner()))
  return Widow->Cooldown<=0&&Widow->CanCastAt(P);
 if(auto* N=Cast<ANurseZombie>(GetOwner()))return N->Cooldown<=0&&
  (IceWallCombat::BlockingWall(N,P,MonsterCombatTuning::AttackDistance(N->AttackRange)-15)||
   (D<=MonsterCombatTuning::AttackDistance(N->AttackRange)-15&&N->CanSee(P)&&FMath::Abs(Aim.Z-N->GetActorLocation().Z)<90));
 if(auto* H=Cast<AHandBrainMonster>(GetOwner()))return H->ChooseAttack(P)!=EHandBrainState::Idle;
 if(const auto* Contract=Cast<IMonsterAIContract>(GetOwner()))return Contract->CanMonsterAttack(P);
 return false;
}
bool UMonsterCombatComponent::TryAttack(APawn* P)
{
 if(MonsterTargeting::IsDownedArtisan(P))return false;
 if(Cast<ANurseZombie>(GetOwner()))if(auto* Wall=VillageDefenseCombat::Blocking(Cast<APawn>(GetOwner()),P))P=Wall;
 if(auto* Budget=GetWorld()->GetSubsystem<UMonsterPresentationBudget>())Budget->Promote(this);
 if(auto* Unknown=Cast<AUnknownHumanoid>(GetOwner()))return Unknown->StartAttack(P);

 if(!GetOwner()->HasAuthority()||!CanAttack(P))return false;SetTarget(P);
 if(auto* Warden=Cast<ANightWardenMonster>(GetOwner()))return Warden->StartAttack(P);
 if(auto* HeQue=Cast<AHeQueMonster>(GetOwner()))return HeQue->StartAttack(P);
 if(auto* BCK=Cast<ABlueCrystalKnight>(GetOwner()))return BCK->TryStartAttack(P);
 if(auto* ObeliskBoss=Cast<AMagicCrystalObelisk>(GetOwner()))return ObeliskBoss->TryStartAttack(P);
 if(auto* SHB=Cast<ASymbioticHeartBoss>(GetOwner()))return SHB->TryStartAttack(P);
 if(auto* Bat=Cast<AAbyssalChoirMatriarch>(GetOwner()))return Bat->TryStartAttack(P);
 if(auto* M66=Cast<AM66IncineratorMonster>(GetOwner()))return M66->StartAttack(P);
 if(auto* Crown=Cast<ARootCrownRigPreview>(GetOwner()))return Crown->StartAttack(P);
 if(auto* BC=Cast<ABoundCongregate>(GetOwner()))return BC->StartAttack(P);
 if(auto* M27=Cast<AMantisM27Monster>(GetOwner());M27&&M27->WantsPounce(P))return M27->StartPounce(P);
 if(auto* M25=Cast<AVortexCofferM25>(GetOwner()))return M25->StartAttack(P);
 if(auto* M14=Cast<ASpiralPillarM14>(GetOwner()))return M14->StartAttack(P);
 if(auto* M09=Cast<AHangingBellM09>(GetOwner()))return M09->StartAttack(P);
 if(auto* M10=Cast<AM10Mawcrawler>(GetOwner()))return M10->StartAttack(P);
 if(auto* S=Cast<AHundredEyedSlagMonster>(GetOwner()))return S->StartAttack(P);
 if(auto* F=Cast<AFleshHandMonster>(GetOwner()))return F->StartAttack(P);
 if(auto* Mutant=Cast<AMutant3>(GetOwner()))return Mutant->StartFeralAttack(P);
 if(auto* W=Cast<AWolfMonster>(GetOwner()))return W->StartAttack(P);
 if(auto* M=Cast<APoisonMaggotMonster>(GetOwner()))return M->StartSpit(P);
 if(auto* N=Cast<ANurseZombie>(GetOwner()))
 {
  if(auto* M07=Cast<ABlindSupplicantMonster>(N))if(!M07->PrepareAttack(P))return false;
  if(auto* CCM=Cast<ACrystalCorruptedMiner>(N))if(!CCM->PrepareAttack(P))return false;
  if(auto* FM=Cast<AForemanZombie>(N))if(!FM->PrepareAttack(P))return false;
  if(auto* SB=Cast<ASupportBeamBrute>(N))
  {
   if(SB->ShouldStartCharge(P))return SB->StartCharge(P);
   if(!SB->PrepareAttack(P))return false;
  }
  if(auto* OS=Cast<ABlueCrystalOreSpider>(N))if(!OS->PrepareAttack(P))return false;
  if(auto* CS=Cast<AChestSerpentElite>(N))if(!CS->PrepareAttack(P))return false;
  if(auto* Priest=Cast<ADarkHighPriestBoss>(N))if(!Priest->PrepareRite(P))return false;
  if(auto* Widow=Cast<AShadowWidowLord>(N))
  {
   APawn* Chosen=Widow->PrepareSpell(P);
   if(!Chosen)return false;
   if(Chosen!=P){P=Chosen;SetTarget(P);}
  }
  if(auto* CR=Cast<ABlueCrystalResearcher>(N))if(!CR->PrepareAttack(P))return false;
  if(auto* DM=Cast<ADemolisherMinerZombie>(N))if(!DM->PrepareAttack(P))return false;
  if(auto* LM=Cast<ALanternMinerZombie>(N))if(!LM->PrepareAttack(P))return false;
  if(auto* HM=Cast<AHammerMinerZombie>(N))if(!HM->PrepareAttack(P))return false;
  // The witch aligns before planting; rotating her actor here moves both support feet instantly.
  if(!Cast<ADarkHighPriestBoss>(N)&&!Cast<AWitchMonster>(N)&&!Cast<ABlueCrystalResearcher>(N))N->SetActorRotation(FRotator(0,(VillageDefenseCombat::Aim(P,N->GetActorLocation())-N->GetActorLocation()).Rotation().Yaw,0));
  N->SetState(ENurseState::Attack);
  if(Cast<ABlindSupplicantMonster>(N))if(auto* AI=Cast<AMonsterAIController>(N->GetController()))AI->UpdateKnowledge();
  return true;
 }
 if(auto* H=Cast<AHandBrainMonster>(GetOwner()))return H->StartChosenAttack(P);
 if(auto* Contract=Cast<IMonsterAIContract>(GetOwner()))return Contract->TryStartMonsterAttack(P);
 return false;
}
void UMonsterCombatComponent::SetLocomotion(bool Moving,bool Returning)
{
 if(auto* Unknown=Cast<AUnknownHumanoid>(GetOwner())){Unknown->SetTravelIntent(Moving,Returning);return;}
 if(auto* HeQue=Cast<AHeQueMonster>(GetOwner())){HeQue->SetLocomotion(Moving,Returning);return;}
 if(auto* BCK=Cast<ABlueCrystalKnight>(GetOwner())){BCK->SetLocomotion(Moving,Returning);return;}
 if(auto* SHB=Cast<ASymbioticHeartBoss>(GetOwner())){SHB->SetLocomotion(Moving,Returning);return;}
 if(auto* Bat=Cast<AAbyssalChoirMatriarch>(GetOwner())){Bat->SetLocomotion(Moving,Returning);return;}
 if(auto* M66=Cast<AM66IncineratorMonster>(GetOwner())){M66->SetLocomotion(Moving,Returning);return;}
 if(auto* BC=Cast<ABoundCongregate>(GetOwner())){BC->SetLocomotion(Moving,Returning);return;}
 if(IsBusy())return;
 if(const auto* M27=Cast<AMantisM27Monster>(GetOwner());M27&&!Moving&&M27->IsMeleeRecoveryPose())return;
 if(auto* M14=Cast<ASpiralPillarM14>(GetOwner())){M14->SetLocomotion(Moving,Returning);return;}
 if(auto* M09=Cast<AHangingBellM09>(GetOwner())){M09->SetLocomotion(Moving,Returning);return;}
 if(auto* M10=Cast<AM10Mawcrawler>(GetOwner())){M10->SetLocomotion(Moving,Returning);return;}
 if(auto* S=Cast<AHundredEyedSlagMonster>(GetOwner())){S->SetLocomotion(Moving,Returning);return;}
 if(auto* F=Cast<AFleshHandMonster>(GetOwner())){F->SetLocomotion(Moving,Returning);return;}
 if(auto* W=Cast<AWolfMonster>(GetOwner())){W->SetLocomotion(Moving,Returning);return;}
 if(auto* M=Cast<APoisonMaggotMonster>(GetOwner())){auto S=Moving?(Returning?EPoisonMaggotState::Returning:EPoisonMaggotState::Chase):EPoisonMaggotState::Idle;if(M->State!=S)M->SetState(S);}
 if(auto* N=Cast<ANurseZombie>(GetOwner())){auto S=Moving?ENurseState::Chase:ENurseState::Idle;if(N->State!=S)N->SetState(S);}
 if(auto* H=Cast<AHandBrainMonster>(GetOwner())){auto S=Moving?(Returning?EHandBrainState::Returning:EHandBrainState::Chase):EHandBrainState::Idle;if(H->State!=S)H->SetState(S);}
 if(auto* Contract=Cast<IMonsterAIContract>(GetOwner())){Contract->SetMonsterLocomotion(Moving,Returning);return;}
}
float UMonsterCombatComponent::AggroRange() const{
 if(const auto* Bat=Cast<AAbyssalChoirMatriarch>(GetOwner()))return Bat->AggroRange;
 if(const auto* Unknown=Cast<AUnknownHumanoid>(GetOwner()))return Unknown->IsRanged()?3500.f:2000.f;
if(const auto* HeQue=Cast<AHeQueMonster>(GetOwner()))return HeQue->AggroRadius;if(const auto* BCK=Cast<ABlueCrystalKnight>(GetOwner()))return BCK->AggroRange;if(const auto* SHB=Cast<ASymbioticHeartBoss>(GetOwner()))return SHB->AggroRange;if(const auto* M66=Cast<AM66IncineratorMonster>(GetOwner()))return M66->AggroRadius;if(const auto* Crown=Cast<ARootCrownRigPreview>(GetOwner()))return Crown->AggroRadius;if(const auto* BC=Cast<ABoundCongregate>(GetOwner()))return BC->AggroRadius;if(const auto* M25=Cast<AVortexCofferM25>(GetOwner()))return M25->AggroRadius;if(auto* M14=Cast<ASpiralPillarM14>(GetOwner()))return M14->AggroRadius;
 if(const auto* Warden=Cast<ANightWardenMonster>(GetOwner()))return Warden->AggroRadius;
 if(auto* M09=Cast<AHangingBellM09>(GetOwner()))return M09->AggroRadius;
 if(auto* M10=Cast<AM10Mawcrawler>(GetOwner()))return M10->AggroRadius;if(auto* S=Cast<AHundredEyedSlagMonster>(GetOwner()))return S->AggroRadius;if(auto* F=Cast<AFleshHandMonster>(GetOwner()))return F->AggroRadius;if(auto* W=Cast<AWolfMonster>(GetOwner()))return W->AggroRadius;if(auto* M=Cast<APoisonMaggotMonster>(GetOwner()))return M->AggroRadius;if(auto* N=Cast<ANurseZombie>(GetOwner()))return N->AggroRadius;if(auto* H=Cast<AHandBrainMonster>(GetOwner()))return H->AggroRadius;if(const auto* Contract=Cast<IMonsterAIContract>(GetOwner()))return Contract->GetMonsterAggroRange();return 0;}
float UMonsterCombatComponent::LeashRange() const{
 if(const auto* Bat=Cast<AAbyssalChoirMatriarch>(GetOwner()))return Bat->LeashRange;
 if(GetOwner()->IsA<AUnknownHumanoid>())return 4500.f;
if(const auto* HeQue=Cast<AHeQueMonster>(GetOwner()))return HeQue->LeashRadius;if(const auto* BCK=Cast<ABlueCrystalKnight>(GetOwner()))return BCK->LeashRange;if(const auto* SHB=Cast<ASymbioticHeartBoss>(GetOwner()))return SHB->LeashRange;if(const auto* Widow=Cast<AShadowWidowLord>(GetOwner()))return Widow->IsPlayerAlly()?5800.f:3600.f;if(const auto* M66=Cast<AM66IncineratorMonster>(GetOwner()))return M66->LeashRadius;if(const auto* Crown=Cast<ARootCrownRigPreview>(GetOwner()))return Crown->LeashRadius;if(const auto* BC=Cast<ABoundCongregate>(GetOwner()))return BC->LeashRadius;if(const auto* M25=Cast<AVortexCofferM25>(GetOwner()))return M25->LeashRadius;if(auto* M14=Cast<ASpiralPillarM14>(GetOwner()))return M14->LeashRadius;
 if(auto* M09=Cast<AHangingBellM09>(GetOwner()))return M09->LeashRadius;
 if(auto* M10=Cast<AM10Mawcrawler>(GetOwner()))return M10->LeashRadius;if(auto* S=Cast<AHundredEyedSlagMonster>(GetOwner()))return S->LeashRadius;if(auto* F=Cast<AFleshHandMonster>(GetOwner()))return F->LeashRadius;if(auto* W=Cast<AWolfMonster>(GetOwner()))return W->LeashRadius;if(auto* M=Cast<APoisonMaggotMonster>(GetOwner()))return M->LeashRadius;if(const auto* Miner=Cast<AMinerZombie>(GetOwner()))return Miner->LeashRadius;if(auto* H=Cast<AHandBrainMonster>(GetOwner()))return H->LeashRadius;if(const auto* Contract=Cast<IMonsterAIContract>(GetOwner()))return Contract->GetMonsterLeashRange();return 2400;}
float UMonsterCombatComponent::StopRange() const{
 auto ComputeRawStop = [&]() -> float {
  if(const auto* Bat=Cast<AAbyssalChoirMatriarch>(GetOwner()))return Bat->CombatStoppingRange();
  if(const auto* Unknown=Cast<AUnknownHumanoid>(GetOwner()))return Unknown->StopRange();
  if(const auto* HeQue=Cast<AHeQueMonster>(GetOwner()))return HeQue->StoppingDistance;
  if(const auto* BCK=Cast<ABlueCrystalKnight>(GetOwner()))return BCK->StopRange;
  if(const auto* SHB=Cast<ASymbioticHeartBoss>(GetOwner()))return SHB->StopRange;
  if(const auto* M66=Cast<AM66IncineratorMonster>(GetOwner()))return M66->StoppingDistance;
  if(const auto* Crown=Cast<ARootCrownRigPreview>(GetOwner()))return Crown->CombatStoppingRange();
  if(const auto* BC=Cast<ABoundCongregate>(GetOwner()))return BC->BiteTriggerRange-15.f;
  if(const auto* M25=Cast<AVortexCofferM25>(GetOwner()))return M25->StoppingDistance;
  if(auto* M14=Cast<ASpiralPillarM14>(GetOwner()))return M14->AttackStopRange();
  if(const auto* Warden=Cast<ANightWardenMonster>(GetOwner()))return Warden->StoppingDistance;
  if(auto* M09=Cast<AHangingBellM09>(GetOwner()))return 180.f;
  if(const auto* Priest=Cast<ADarkHighPriestBoss>(GetOwner()))return Priest->GetMonsterStopRange();
  if(auto* M10=Cast<AM10Mawcrawler>(GetOwner()))return M10->BiteTriggerRange-15.f;
  if(auto* S=Cast<AHundredEyedSlagMonster>(GetOwner()))return FMath::Clamp(S->MeleeRange-35.f,130.f,175.f);
  if(auto* F=Cast<AFleshHandMonster>(GetOwner()))return F->bMinion?78.f:FMath::Max(148.f,F->HammerRange*.8f);
  if(auto* Witch=Cast<AWitchMonster>(GetOwner()))return FMath::Max(110.f,Witch->SpellRange*.75f);
  if(const auto* FW=Cast<AForestWolfMonster>(GetOwner()))return FW->CombatStoppingRange();
  if(auto* W=Cast<AWolfMonster>(GetOwner()))return FMath::Max(135.f,W->BiteTriggerRange-30.f);
  if(auto* M=Cast<APoisonMaggotMonster>(GetOwner()))return FMath::Max(110.f,MonsterCombatTuning::AttackDistance(M->AttackRange)*.72f);
  if(const auto* M07=Cast<ABlindSupplicantMonster>(GetOwner()))return M07->CombatStoppingRange();
  if(const auto* Miner=Cast<AMinerZombie>(GetOwner()))return Miner->MinerCombatStoppingRange();
  // Keep an 8 cm entry window inside the shared humanoid attack trigger (-15).
  if(auto* N=Cast<ANurseZombie>(GetOwner()))return FMath::Max(115.f,MonsterCombatTuning::AttackDistance(N->AttackRange)-23.f);
  if(auto* H=Cast<AHandBrainMonster>(GetOwner()))return FMath::Max(125.f,H->SlamTriggerRange*.65f);
  if(const auto* Contract=Cast<IMonsterAIContract>(GetOwner()))return Contract->GetMonsterStopRange();
  return 110.f;
 };
 float RawStop = ComputeRawStop();
 // Universal Phase 2 body-envelope stop floor: never walk a monster's AI stop goal inside its own front envelope + player capsule!
 if(const auto* OwnerChar=Cast<ACharacter>(GetOwner()))
  if(const auto* ContactSub=GetWorld()?GetWorld()->GetSubsystem<UEntityContactSubsystem>():nullptr)
   if(ContactSub->IsEntityRegistered(OwnerChar))
    RawStop=FMath::Max(RawStop,ContactSub->ComputeMinCombatStopRange(OwnerChar,4.f));
 return RawStop;
}
FVector UMonsterCombatComponent::Home() const{
 if(const auto* Bat=Cast<AAbyssalChoirMatriarch>(GetOwner()))return Bat->HomeLocation;
 if(const auto* Unknown=Cast<AUnknownHumanoid>(GetOwner()))return Unknown->Home;
if(const auto* HeQue=Cast<AHeQueMonster>(GetOwner()))return HeQue->Home;if(const auto* BCK=Cast<ABlueCrystalKnight>(GetOwner()))return BCK->HomeLocation;if(const auto* SHB=Cast<ASymbioticHeartBoss>(GetOwner()))return SHB->HomeLocation;if(const auto* M66=Cast<AM66IncineratorMonster>(GetOwner()))return M66->Home;if(const auto* Crown=Cast<ARootCrownRigPreview>(GetOwner()))return Crown->Home;if(const auto* BC=Cast<ABoundCongregate>(GetOwner()))return BC->Home;if(const auto* M25=Cast<AVortexCofferM25>(GetOwner()))return M25->Home;if(auto* M14=Cast<ASpiralPillarM14>(GetOwner()))return M14->Home;
 if(const auto* Warden=Cast<ANightWardenMonster>(GetOwner()))return Warden->Home;
 if(auto* M09=Cast<AHangingBellM09>(GetOwner()))return M09->Home;
 if(auto* M10=Cast<AM10Mawcrawler>(GetOwner()))return M10->Home;if(auto* S=Cast<AHundredEyedSlagMonster>(GetOwner()))return S->Home;if(auto* F=Cast<AFleshHandMonster>(GetOwner()))return F->Home;if(auto* W=Cast<AWolfMonster>(GetOwner()))return W->Home;if(auto* M=Cast<APoisonMaggotMonster>(GetOwner()))return M->Home;if(auto* N=Cast<ANurseZombie>(GetOwner()))return N->SpawnPosition;if(auto* H=Cast<AHandBrainMonster>(GetOwner()))return H->Home;if(const auto* Contract=Cast<IMonsterAIContract>(GetOwner())){const FVector CH=Contract->GetMonsterHome();if(!CH.IsNearlyZero())return CH;}return GetOwner()->GetActorLocation();}
void UMonsterCombatComponent::ReachedHome(){
if(const auto* Mage=Cast<AScorchedFireMage>(GetOwner());Mage&&Mage->IsNovaProtected())return;
if(auto* Bat=Cast<AAbyssalChoirMatriarch>(GetOwner()))Bat->ReachedHome();
if(auto* Unknown=Cast<AUnknownHumanoid>(GetOwner());Unknown&&!Unknown->Dead())Unknown->Health=Unknown->MaxHealth;
if(auto* HeQue=Cast<AHeQueMonster>(GetOwner());HeQue&&!HeQue->Dead()){HeQue->Health=HeQue->MaxHealth;HeQue->ForceNetUpdate();}
if(auto* BCK=Cast<ABlueCrystalKnight>(GetOwner());BCK&&!BCK->IsDead()){BCK->Health=BCK->MaxHealth;BCK->CurrentShield=BCK->MaxShield;BCK->ReachedHome();BCK->ForceNetUpdate();}
if(auto* SFM=Cast<AScorchedFireMage>(GetOwner());SFM&&!SFM->Dead()){SFM->Health=SFM->MaxHealth;SFM->CurrentShield=SFM->MaxShield;SFM->ResetNovaEncounter();SFM->ForceNetUpdate();}
if(auto* SHB=Cast<ASymbioticHeartBoss>(GetOwner());SHB&&!SHB->IsDead()){SHB->Health=SHB->MaxHealth;SHB->ReachedHome();SHB->ForceNetUpdate();}
if(auto* Snake=Cast<AChestSerpentElite>(GetOwner());Snake&&Snake->State!=ENurseState::Dead){Snake->Health=Snake->MaxHealth;Snake->ForceNetUpdate();}
if(auto* M66=Cast<AM66IncineratorMonster>(GetOwner());M66&&!M66->Dead()){M66->Health=M66->MaxHealth;M66->ForceNetUpdate();}
if(auto* M25=Cast<AVortexCofferM25>(GetOwner());M25&&!M25->Dead())M25->Health=M25->MaxHealth;
if(auto* Crown=Cast<ARootCrownRigPreview>(GetOwner());Crown&&!Crown->Dead()){Crown->Health=Crown->MaxHealth;Crown->ForceNetUpdate();}
if(auto* BC=Cast<ABoundCongregate>(GetOwner());BC&&!BC->Dead())BC->Health=BC->MaxHealth;
if(auto* M14=Cast<ASpiralPillarM14>(GetOwner()))M14->Health=M14->MaxHealth;
 if(auto* M09=Cast<AHangingBellM09>(GetOwner()))M09->Health=M09->MaxHealth;
 if(auto* M10=Cast<AM10Mawcrawler>(GetOwner()))M10->Health=M10->MaxHealth;if(auto* S=Cast<AHundredEyedSlagMonster>(GetOwner()))S->Health=S->MaxHealth;if(auto* F=Cast<AFleshHandMonster>(GetOwner()))F->Health=F->MaxHealth;if(auto* W=Cast<AWolfMonster>(GetOwner()))W->ReachedHome();if(auto* M=Cast<APoisonMaggotMonster>(GetOwner()))M->Health=M->MaxHealth;if(auto* H=Cast<AHandBrainMonster>(GetOwner()))H->Health=H->MaxHealth;if(auto* Contract=Cast<IMonsterAIContract>(GetOwner()))Contract->OnMonsterReachedHome();ResetToughnessOnReturnHome();SetLocomotion(false);}
float UMonsterCombatComponent::ToughnessResistance(EMonsterAttackForm Form) const
{
 if(const auto* Status=GetOwner()->FindComponentByClass<UCombatStatusFormula>();Status&&Status->TigerRoarRemaining()>0.f)return 0.f;
 switch(Form)
 {
 case EMonsterAttackForm::Blade:return BladeResistance;
 case EMonsterAttackForm::Blunt:return BluntResistance;
 default:return ImpactResistance;
 }
}
float UMonsterCombatComponent::ToughnessDamageFor(float Damage,EMonsterAttackForm Form) const
{
 const auto* Status=GetOwner()->FindComponentByClass<UCombatStatusFormula>();
 const bool Roaring=Status&&Status->TigerRoarRemaining()>0.f;
 const float SealMultiplier=Status&&Status->BreakingSealRemaining()>0.f?1.f+AncientSealSeat::ToughnessBonus:1.f;
 const float Bonus=IncomingToughnessBonusBaseDamage*(1.f-(Roaring?0.f:FMath::Clamp(ToughnessResistance(Form),0.f,.9f)))*(Roaring?Status->TigerRoarToughnessMultiplier():1.f);
 if(IncomingToughnessBaseDamage>=0.f)
 {
  // Already expressed in poise units: never apply HP damage, crit or form power again.
  const float Resistance=Roaring?0.f:FMath::Clamp(ToughnessResistance(Form),0.f,.9f);
  return (IncomingToughnessBaseDamage*(1.f-Resistance)*(Roaring?Status->TigerRoarToughnessMultiplier():1.f)+Bonus)*SealMultiplier;
 }
 if(Roaring)return (MonsterToughness::ToughnessDamage(Damage,Form,0.f)*Status->TigerRoarToughnessMultiplier()+Bonus)*SealMultiplier;
 return (MonsterToughness::ToughnessDamage(Damage,Form,ToughnessResistance(Form))+Bonus)*SealMultiplier;
}
float UMonsterCombatComponent::ApplyHitWithReactionScale(float Multiplier,TFunctionRef<float()> ApplyDamage)
{
 TGuardValue<float> Scope(IncomingHitReactionMultiplier,Multiplier);
 return ApplyDamage();
}
float UMonsterCombatComponent::ApplyHitWithToughnessScale(float Multiplier,TFunctionRef<float()> ApplyDamage,float FixedBaseDamage,float BonusBaseDamage)
{
 TGuardValue<float> Scope(IncomingToughnessDamageMultiplier,FMath::Max(0.f,Multiplier));
 TGuardValue<float> BaseScope(IncomingToughnessBaseDamage,FixedBaseDamage);
 TGuardValue<float> BonusScope(IncomingToughnessBonusBaseDamage,FMath::Max(0.f,BonusBaseDamage));
 return ApplyDamage();
}
void UMonsterCombatComponent::ReceiveHit(float Damage,APawn* Attacker,EMonsterAttackForm Form)
{
 if(!GetOwner()->HasAuthority()||IsDead())return;
 if(Damage>0.f)UIlluminationMarkComponent::SustainCalibration(GetOwner());
 // Reaction immunity protects the current action, not awareness of an accepted hit.
 if(Damage>0.f&&IsValid(Attacker))
 {
  Threat.Record(GetOwner(),Attacker,Damage);
  if(auto* Pawn=Cast<APawn>(GetOwner()))if(auto* AI=Cast<AMonsterAIController>(Pawn->GetController()))AI->RememberDamage(Attacker);
 }
 if(bReactionLocked)return;
 if(auto* Budget=GetWorld()->GetSubsystem<UMonsterPresentationBudget>())Budget->Promote(this);
 // DoT and legacy firearm hits may close this gate. Direct firearm hits against
 // ranked poise bars are admitted by the damage caller.
 if(IncomingHitReactionMultiplier<=0.f)return;
 // Queue unified light fallback knockback (resolved next tick ONLY if this attack did not already apply knockback/knockdown/parry/pull!).
 if(Damage>0.f && IsValid(Attacker) && Attacker!=GetOwner() && !IsKnockedDown() && !PendingUnifiedKnockback.bPending)
 {
  FVector Away=(GetOwner()->GetActorLocation()-Attacker->GetActorLocation()).GetSafeNormal2D();
  if(Away.IsNearlyZero())Away=-GetOwner()->GetActorForwardVector().GetSafeNormal2D();
  if(!Away.IsNearlyZero())
  {
   PendingUnifiedKnockback.bPending=true;
   PendingUnifiedKnockback.Attacker=Attacker;
   PendingUnifiedKnockback.Direction=Away;
   PendingUnifiedKnockback.Form=Form;
   PendingUnifiedKnockback.PreExplicitSerial=ExplicitKnockbackSerial;
  }
 }
 float MagicToughnessScale=1.f;
 if(CombatFormulaRuntime::ActiveMagicHit&&Attacker&&Attacker->IsPlayerControlled())
  if(const auto* M=ColdSteelAuthority::ForPawn(Attacker))
   if(const auto* I=M->Equipped();I&&ColdSteelInventory::Text(*I,TEXT("weaponType"))==TEXT("staff"))
    if(auto* GI=Attacker->GetGameInstance())
     if(auto* E=GI->GetSubsystem<UColdSteelEnhancementSystem>())
      MagicToughnessScale+=float(FMath::Max(0.,E->CraftEffect(*I,TEXT("magicToughnessPercent"))));
 TGuardValue<float> MagicToughnessScope(IncomingToughnessDamageMultiplier,IncomingToughnessDamageMultiplier*MagicToughnessScale);
 if(UsesToughnessBar()){ReceiveToughnessBarHit(Damage,Form);return;}
 if(IsKnockedDown())return;
 // 韧性结算：伤害先按命中形式与对应抗性折算成韧性伤害，攒满阈值才破韧。
 // 未破韧的命中只累积韧性，不打断动作、不进入硬直、不播放受击表现。
 // 耐心与装备的受击倍率（hit_reaction_mult）只作用于硬直时长，不改削韧速度。
 const float ToughnessDamage=ToughnessDamageFor(Damage,Form)*IncomingToughnessDamageMultiplier;
 LastToughnessDamage=ToughnessDamage;LastAttackForm=Form;
 Toughness+=ToughnessDamage;SinceHit=0;
 const bool bBreak=ToughnessThreshold<=0.f||Toughness>=ToughnessThreshold;
 const auto* Status=GetOwner()->FindComponentByClass<UCombatStatusFormula>();
 const float Remaining=FMath::Max(IsControlled()?FMath::Max(0.f,ReactionDuration-ReactionTime):0.f,Status?Status->FrozenRemaining():0.f);
 if(bBreak){Toughness=0;SinceHit=0;++Breaks;if(ToughnessThreshold>0.f)LastBreakEventAt=ToughnessClock();}
 PublishToughnessState();
 // 破韧只造成硬直；已有技能眩晕保留自己的到期时间，不被破韧延长。
 bStunned=StunSecondsRemaining()>0.f;
 if(!bBreak&&!bAllowSubthresholdStagger)
 {
  UE_LOG(LogTemp,Verbose,TEXT("MONSTER_TOUGHNESS target=%s form=%s damage=%.2f toughness_damage=%.2f toughness=%.2f/%.2f absorbed"),
   *GetOwner()->GetName(),MonsterToughness::FormName(Form),Damage,ToughnessDamage,Toughness,ToughnessThreshold);
  return;
 }
 // 破韧按破韧时长失能；可选的次阈值硬直沿用原短硬直时长。
 if(!bStunned)bParryReaction=false;
 const float Duration=(bBreak?ToughnessBreakSeconds:StaggerDuration)*IncomingHitReactionMultiplier;
 InterruptOwnerAttack(FMath::Max(Remaining,Duration),bBreak);
 UE_LOG(LogTemp,Log,TEXT("MONSTER_TOUGHNESS_BREAK target=%s form=%s damage=%.2f toughness_damage=%.2f duration=%.2f breaks=%d"),
  *GetOwner()->GetName(),MonsterToughness::FormName(Form),Damage,ToughnessDamage,Duration,Breaks);
}
void UMonsterCombatComponent::ApplyToughnessReaction(float Seconds)
{
 if(bReactionLocked)return;
 if(Seconds<=0.f||IsKnockedDown())return;
 const auto* Status=GetOwner()->FindComponentByClass<UCombatStatusFormula>();
 if(Status&&(Status->IsFrozen()||Status->IsPetrified()||Status->IsStunned()))return;
 const float Remaining=FMath::Max(StunSecondsRemaining(),IsControlled()?FMath::Max(0.f,ReactionDuration-ReactionTime):0.f);
 if(Remaining>=Seconds)return;
 if(StunSecondsRemaining()<=0.f)bParryReaction=false;
 // Only the additional poise reaction is bounded by the broken window.
 TGuardValue<bool> Scope(bApplyingToughnessReaction,true);
 ToughnessReactionUntil=ToughnessClock()+Seconds;
 InterruptOwnerAttack(Seconds,true);
 // Some species impose an animation minimum; the gameplay deadline still wins.
 ReactionDuration=Seconds;
}

void UMonsterCombatComponent::BeginReaction(float Duration)
{
 if(bReactionLocked)return;
 if(const auto* Bearer=Cast<ALoadbearerLord>(GetOwner());Bearer && Bearer->ResistsStagger())return;
 if(!bApplyingToughnessReaction)ToughnessReactionUntil=0.;
 ++HitReactions;ReactionTime=0;ReactionDuration=Duration;
 bStunned=StunSecondsRemaining()>0.f;
 const bool bContinueSway=BeginHumanoidStun(Duration);
 if(auto* C=Cast<ACharacter>(GetOwner()))
 {
  if(auto* AI=Cast<AMonsterAIController>(C->GetController())){AI->StopMovement();AI->UpdateKnowledge();}
  if(C->IsA<AUnknownHumanoid>() || C->IsA<AAbyssalChoirMatriarch>())return; // Uses its replicated stagger action.
  if(const auto* Contract=Cast<IMonsterAIContract>(C);Contract&&Contract->OwnsMonsterReactionPresentation())return;
  if(auto* Warden=Cast<ANightWardenMonster>(C))Warden->StopForControl(Duration);
  else if(C->IsA<ARootCrownRigPreview>()||C->IsA<AM66IncineratorMonster>()||C->IsA<AHeQueMonster>()||C->IsA<ASymbioticHeartBoss>()||C->IsA<AMagicCrystalObelisk>()) {} // Replicated slash state fades through the native player.
  else if(auto* BC=Cast<ABoundCongregate>(C))BC->StartHitPresentation();
  else if(auto* M25=Cast<AVortexCofferM25>(C))M25->StartHitPresentation();
 else if(auto* M14=Cast<ASpiralPillarM14>(C))M14->StartHitPresentation();
 else if(auto* M09=Cast<AHangingBellM09>(C))M09->StartHitPresentation();
 else if(auto* M10=Cast<AM10Mawcrawler>(C))M10->StartHitPresentation();
        else if(auto* S=Cast<AHundredEyedSlagMonster>(C))S->StartHitPresentation();
  else if(auto* F=Cast<AFleshHandMonster>(C))F->StartHitPresentation();
  else if(auto* W=Cast<AWolfMonster>(C))W->StartHitPresentation();
  else if(auto* N=Cast<ANurseZombie>(C)){if(!bContinueSway)N->StartHitPresentation(HitClip,Duration);}
  else if(HitClip){C->GetMesh()->PlayAnimation(HitClip,false);C->GetMesh()->SetPlayRate(0);C->GetMesh()->SetPosition(0,false);}
  else {C->GetMesh()->SetPlayRate(0);UE_LOG(LogTemp,Warning,TEXT("MONSTER_HIT_CLIP_MISSING %s"),*GetOwner()->GetName());}
  if(bParryReaction)
  {
   // Resolve the recoil inside the parried damage call, even if the mesh has
   // already ticked. This samples a pose without advancing any combat clock.
   UpdateReactionPresentation();
   C->GetMesh()->TickAnimation(0.f,false);
   C->GetMesh()->RefreshBoneTransforms();
  }
 }
 // Reaction refresh happens once per accepted bullet; keep it out of the
 // default log stream (log LogTemp Verbose) so firing does not spam the output.
 UE_LOG(LogTemp,Verbose,TEXT("MONSTER_REACTION %s duration=%.3f stun=%d"),*GetOwner()->GetName(),Duration,bStunned);
}
void UMonsterCombatComponent::FinishReaction()
{
 if(IsKnockedDown()||StunSecondsRemaining()>0.f)return;
 const auto* Status=GetOwner()->FindComponentByClass<UCombatStatusFormula>();
 if(Status&&(Status->IsFrozen()||Status->IsPetrified()||Status->IsStunned()))return;
 ToughnessReactionUntil=0.;
 bNetReacting=false;
 ClearHumanoidStun();
 ExplicitStunUntil=0.0;bStunned=false;bParryReaction=false;
 if(GetOwner()->HasAuthority()){NetStunEndsAt=0.;NetStunSeconds=0.f;}
 if(auto* HeQue=Cast<AHeQueMonster>(GetOwner()))HeQue->FinishHitReaction();
 if(auto* M66=Cast<AM66IncineratorMonster>(GetOwner()))M66->FinishHitReaction();
 if(auto* Crown=Cast<ARootCrownRigPreview>(GetOwner()))Crown->FinishHitReaction();
 if(auto* BC=Cast<ABoundCongregate>(GetOwner()))BC->FinishHitReaction();
 if(auto* M25=Cast<AVortexCofferM25>(GetOwner()))M25->FinishHitReaction();
 if(auto* M14=Cast<ASpiralPillarM14>(GetOwner()))M14->FinishHitReaction();
 if(auto* M09=Cast<AHangingBellM09>(GetOwner()))M09->FinishHitReaction();
 if(auto* M10=Cast<AM10Mawcrawler>(GetOwner()))M10->FinishHitReaction();
 if(auto* S=Cast<AHundredEyedSlagMonster>(GetOwner()))S->FinishHitReaction();
 if(auto* F=Cast<AFleshHandMonster>(GetOwner()))F->FinishHitReaction();
 if(auto* W=Cast<AWolfMonster>(GetOwner()))W->FinishHitReaction();
 if(auto* M=Cast<APoisonMaggotMonster>(GetOwner()))if(M->State==EPoisonMaggotState::Stagger)M->SetState(EPoisonMaggotState::Recovery);
 // Restore a live idle/locomotion player after either reaction; leaving the
 // sampled hit player at its last frame would keep the body frozen in recovery.
 if(auto* N=Cast<ANurseZombie>(GetOwner());N && N->State==ENurseState::Stagger)N->SetState(ENurseState::Recovery);
 if(auto* H=Cast<AHandBrainMonster>(GetOwner())){if(H->State==EHandBrainState::Stagger){H->State=EHandBrainState::Recovery;H->StateSeconds=0;}}
 if(GetOwner()&&GetOwner()->HasAuthority())if(auto* Contract=Cast<IMonsterAIContract>(GetOwner()))Contract->FinishMonsterHitReaction();
 if(auto* P=Cast<APawn>(GetOwner()))if(auto* AI=Cast<AMonsterAIController>(P->GetController()))AI->UpdateKnowledge();
}
void UMonsterCombatComponent::SetReactionLock(bool bLocked)
{
 bReactionLocked=bLocked;
 if(!bLocked)return;
 ForceClearAllReactions();
 ReactionTime=ReactionDuration=0.f;
 ParryPushDistance=MeleePushDistance=FormationPullDistance=SuspendedLaunchRemaining=0.f;
 ShieldChargeWallAttacker.Reset();
 ShieldChargeWallBonusDamage=ShieldChargeWallBonusStun=0.f;
 ShieldChargeWallExpiresAt=0.;
 if(FalconLeanAge>=0.f)TickFalconLean(1.f);
 if(KnockbackLeanAge>=0.f)TickKnockbackLean(1.f);
}

void UMonsterCombatComponent::CacheStatusComponent(UCombatStatusFormula* Status) const
{
 CachedStatus=Status;
 bStatusCacheInitialized=true;
}

const UCombatStatusFormula* UMonsterCombatComponent::ResolveStatusComponent() const
{
 if(const UCombatStatusFormula* S=CachedStatus.Get())return S;
 if(bStatusCacheInitialized)return nullptr;
 bStatusCacheInitialized=true;
 if(const AActor* Owner=GetOwner())
 {
  CachedStatus=Owner->FindComponentByClass<UCombatStatusFormula>();
  return CachedStatus.Get();
 }
 return nullptr;
}
void UMonsterCombatComponent::ForceClearAllReactions()
{
 ToughnessReactionUntil=0.;
 bNetReacting=false;
 ClearHumanoidStun();
 ExplicitStunUntil=0.0;bStunned=false;bParryReaction=false;
 if(GetOwner()&&GetOwner()->HasAuthority()){NetStunEndsAt=0.;NetStunSeconds=0.f;}
}
void UMonsterCombatComponent::TickComponent(float Dt,ELevelTick Type,FActorComponentTickFunction* Tick)
{
 Super::TickComponent(Dt,Type,Tick);
 if(FalconLeanAge>=0.f)TickFalconLean(Dt);
 if(KnockbackLeanAge>=0.f)TickKnockbackLean(Dt);
 if(auto* OwnerChar=Cast<ACharacter>(GetOwner()))
 {
  if(auto* ContactSub=GetWorld()?GetWorld()->GetSubsystem<UEntityContactSubsystem>():nullptr)
  {
   if(IsDead())ContactSub->UnregisterEntity(OwnerChar);
   else ContactSub->TickMonsterContact(OwnerChar,Dt);
  }
 }
 if(!GetOwner()->HasAuthority())
 {
  bStunned=StunSecondsRemaining()>0.f;
  // 远端副本镜像：按复制的 HitReactions 计数驱动本地表现时钟；
  // 怪类 State 字段不复制，这里用 bNetReacting 替代 IsControlled() 作为驱动条件。
  if(bNetReacting&&!IsDead()&&!IsKnockedDown())
  {
   ReactionTime+=Dt;
   if(bPlayingSway){SwayTime+=Dt;SwayBlendTime+=Dt;}
   UpdateReactionPresentation();
   if(ReactionTime>=ReactionDuration)FinishReaction();
  }
  return;
 }
 if(IsDead())return;
 FlushPendingUnifiedKnockback();
 TickForcedLaunch(Dt);
 bStunned=StunSecondsRemaining()>0.f;
 if(!bStunned)bParryReaction=false;
 AdvanceToughnessBar();
 TickFormationPull(Dt);
 if(IsKnockedDown())return;
 TickParryPush(Dt);
 TickMeleePush(Dt);
 // 韧性在持续挨打时保持，脱离接触超过恢复时间后清空。
 if(!UsesToughnessBar())
 {
  SinceHit+=Dt;if(SinceHit>ToughnessRecoverySeconds)Toughness=0;
  PublishToughnessState();
 }
 if(IsControlled())
 {
  ReactionTime+=Dt;
  if(bPlayingSway){SwayTime+=Dt;SwayBlendTime+=Dt;}
  UpdateReactionPresentation();
 }
}
void UMonsterCombatComponent::UpdateReactionPresentation()
{
 if(GetOwner()->IsA<AAbyssalChoirMatriarch>())return;
 if(const auto* Contract=Cast<IMonsterAIContract>(GetOwner());Contract&&Contract->OwnsMonsterReactionPresentation())return;
 if(GetOwner()->IsA<ARootCrownRigPreview>()||GetOwner()->IsA<AM66IncineratorMonster>()||GetOwner()->IsA<AHeQueMonster>()||GetOwner()->IsA<ASymbioticHeartBoss>()||GetOwner()->IsA<AMagicCrystalObelisk>())return; // The native graph follows its replicated reaction clock.
 if(UpdateHumanoidStun(ReactionTime,ReactionDuration-ReactionTime))return;
 // Parry starts at the existing recoil's impact pose, not its neutral lead-in.
 // Only presentation is offset; the full control duration remains unchanged.
 const float Elapsed=ReactionTime+(bParryReaction?.1f:0.f);
 const float Remaining=ReactionDuration-ReactionTime;
 if(auto* BC=Cast<ABoundCongregate>(GetOwner()))BC->SetHitPresentationTime(Elapsed,Remaining);
 else if(auto* M25=Cast<AVortexCofferM25>(GetOwner()))M25->SetHitPresentationTime(Elapsed,Remaining);
 else if(auto* M14=Cast<ASpiralPillarM14>(GetOwner()))M14->SetHitPresentationTime(Elapsed,Remaining);
 else if(auto* M09=Cast<AHangingBellM09>(GetOwner()))M09->SetHitPresentationTime(Elapsed,Remaining);
 else if(auto* M10=Cast<AM10Mawcrawler>(GetOwner()))M10->SetHitPresentationTime(Elapsed,Remaining);
 else if(auto* S=Cast<AHundredEyedSlagMonster>(GetOwner()))S->SetHitPresentationTime(Elapsed,Remaining);
 else if(auto* F=Cast<AFleshHandMonster>(GetOwner()))F->SetHitPresentationTime(Elapsed,Remaining);
 else if(auto* W=Cast<AWolfMonster>(GetOwner()))W->SetHitPresentationTime(Elapsed,Remaining);
 else if(auto* N=Cast<ANurseZombie>(GetOwner()))N->SetHitPresentationTime(HitClip,Elapsed,Remaining);
 else if(HitClip)if(auto* C=Cast<ACharacter>(GetOwner()))
 {
  const float T=Elapsed<.15f?Elapsed:(Remaining>.4f?.15f:HitClip->GetPlayLength()-FMath::Max(0.f,Remaining));
  C->GetMesh()->SetPosition(FMath::Clamp(T,0.f,HitClip->GetPlayLength()),false);
 }
}
bool UMonsterCombatComponent::AuthorHitClip(UAnimSequence* Clip,bool bHandBrain)
{
#if WITH_EDITOR
 if(!Clip||!Clip->GetPathName().StartsWith(TEXT("/Game/Monsters/AI/")))return false;
 auto* Model=Clip->GetDataModel();TArray<FName> Names;Model->GetBoneTrackNames(Names);TMap<FName,FTransform> Rest;
 for(auto Name:Names){TArray<FTransform> Keys;Model->GetBoneTrackTransforms(Name,Keys);if(Keys.Num())Rest.Add(Name,Keys[0]);}
 const auto& Skeleton=Clip->GetSkeleton()->GetReferenceSkeleton();TArray<FQuat> ComponentRotations;
 for(int32 I=0;I<Skeleton.GetNum();++I){const FTransform* Local=Rest.Find(Skeleton.GetBoneName(I));FQuat Q=Local?Local->GetRotation():Skeleton.GetRefBonePose()[I].GetRotation();const int32 Parent=Skeleton.GetParentIndex(I);ComponentRotations.Add(Parent>=0?ComponentRotations[Parent]*Q:Q);}
 auto& Ctrl=Clip->GetController();Ctrl.OpenBracket(FText::FromString(TEXT("Author directional hit recoil")),false);Ctrl.SetFrameRate(FFrameRate(30,1),false);Ctrl.SetNumberOfFrames(FFrameNumber(18),false);
 bool Changed=false;
 for(auto& Pair:Rest)
 {
  TArray<FVector> P,S;TArray<FQuat> R;
  for(int32 I=0;I<=18;++I)
  {
   float T=I/30.f;float Strength=T<.10f?T/.10f:FMath::Pow(FMath::Clamp((.6f-T)/.5f,0.f,1.f),1.5f);
   FTransform Key=Pair.Value;
   bool Joint=bHandBrain?(Pair.Key==TEXT("cranium")||Pair.Key==TEXT("neck")):(Pair.Key==TEXT("spine_01")||Pair.Key==TEXT("spine_03"));
   if(Joint){const int32 Index=Skeleton.FindBoneIndex(Pair.Key);const FVector MeshAxis=bHandBrain?FVector::RightVector:FVector::ForwardVector;const FVector LocalAxis=ComponentRotations[Index].Inverse().RotateVector(MeshAxis);Key.SetRotation(Key.GetRotation()*FQuat(LocalAxis,FMath::DegreesToRadians((bHandBrain?-7.f:12.f)*Strength)));Changed=true;}
   P.Add(Key.GetTranslation());R.Add(Key.GetRotation());S.Add(Key.GetScale3D());
  }
  Ctrl.SetBoneTrackKeys(Pair.Key,P,R,S,false);
 }
 Ctrl.CloseBracket(false);Clip->bEnableRootMotion=false;return Changed;
#else
 return false;
#endif
}
