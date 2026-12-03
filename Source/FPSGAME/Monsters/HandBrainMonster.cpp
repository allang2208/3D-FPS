#include "HandBrainMonster.h"
#include "MonsterTargeting.h"
#include "MonsterDamageBalance.h"
#include "../Combat/RangedAttackQuery.h"
#include "GameFramework/GameStateBase.h"
#include "../Multiplayer/FPSStatusReplicationComponent.h"
#include "Net/UnrealNetwork.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "../Skills/CorrosivePusDamage.h"
#include "../Skills/FireballDamage.h"
#include "../Skills/IceWallCombat.h"
#include "MonsterCharacterMovementComponent.h"
#include "MonsterIdleBreathingMeshComponent.h"
#include "MonsterCombatComponent.h"
#include "MonsterCombatTuning.h"
#include "MonsterCorpseRagdollComponent.h"
#include "MonsterAIController.h"
#include "HandBrainFearComponent.h"
#include "FPSCombatHealthComponent.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "Animation/AnimSequence.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/AudioComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Engine/DamageEvents.h"
#include "Engine/GameInstance.h"
#include "Engine/Engine.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"
#include "UObject/ConstructorHelpers.h"
#include "UObject/Package.h"
#include "Misc/PackageName.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/SkeletalBodySetup.h"
#include "PhysicsEngine/PhysicsConstraintTemplate.h"
#include "PhysicsEngine/BodyInstance.h"
#if WITH_EDITOR
#include "Rendering/SkeletalMeshModel.h"
#include "Rendering/SkeletalMeshLODModel.h"
#endif

AHandBrainMonster::AHandBrainMonster(const FObjectInitializer& ObjectInitializer)
 : Super(ObjectInitializer.SetDefaultSubobjectClass<UMonsterCharacterMovementComponent>(ACharacter::CharacterMovementComponentName)
    .SetDefaultSubobjectClass<UMonsterIdleBreathingMeshComponent>(ACharacter::MeshComponentName))
{
 Combat=CreateDefaultSubobject<UMonsterCombatComponent>(TEXT("CombatExecution"));CreateDefaultSubobject<UFPSStatusReplicationComponent>(TEXT("NetworkCombatStatus"));
 CorpseRagdoll=CreateDefaultSubobject<UMonsterCorpseRagdollComponent>(TEXT("CorpseRagdoll"));
 CorpseRagdoll->Rig=EMonsterCorpseRig::HandBrain;
 Combat->StaggerDuration=.6f;
 AIControllerClass=AMonsterAIController::StaticClass();AutoPossessAI=EAutoPossessAI::PlacedInWorldOrSpawned;
 GetCharacterMovement()->bOrientRotationToMovement=true;GetCharacterMovement()->RotationRate=FRotator(0,180,0);
 PrimaryActorTick.bCanEverTick=true;GetCapsuleComponent()->InitCapsuleSize(62,102);
 GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Visibility,ECR_Ignore);
 GetMesh()->SetRelativeLocation(FVector(0,0,-102));GetMesh()->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
 GetMesh()->SetCollisionResponseToAllChannels(ECR_Ignore);GetMesh()->SetCollisionResponseToChannel(ECC_Visibility,ECR_Block);
 GetMesh()->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
 GetMesh()->bEnableUpdateRateOptimizations=true;
 GetCharacterMovement()->bRunPhysicsWithNoController=true;GetCharacterMovement()->MaxStepHeight=40;
 GetCharacterMovement()->bCanWalkOffLedges=false;bUseControllerRotationYaw=false;
 Tags.Add(TEXT("Enemy"));Tags.Add(TEXT("HandBrain"));
 SlamRing=CreateDefaultSubobject<UStaticMeshComponent>(TEXT("SlamWarning"));HowlRing=CreateDefaultSubobject<UStaticMeshComponent>(TEXT("HowlWave"));
 static ConstructorHelpers::FObjectFinder<UStaticMesh> Plane(TEXT("/Engine/BasicShapes/Plane.Plane"));
 for(auto* Ring:{SlamRing.Get(),HowlRing.Get()}){Ring->SetupAttachment(GetRootComponent());Ring->SetAbsolute(true,true,true);Ring->SetCollisionEnabled(ECollisionEnabled::NoCollision);Ring->SetCastShadow(false);Ring->SetVisibility(false);if(Plane.Succeeded())Ring->SetStaticMesh(Plane.Object);}
 Voice=CreateDefaultSubobject<UAudioComponent>(TEXT("HowlVoice"));Voice->SetupAttachment(GetMesh());Voice->bAutoActivate=false;
 Voice->bOverrideAttenuation=true;Voice->AttenuationOverrides.bAttenuate=true;Voice->AttenuationOverrides.bSpatialize=true;Voice->AttenuationOverrides.FalloffDistance=1800;
 // 咆哮时张开的口部：可动骨骼为 jaw（口腔内壁/老牙是材质槽不是骨骼）。
 WeakpointBones={TEXT("jaw"),TEXT("mouth"),TEXT("oral"),TEXT("teeth")};
}
void AHandBrainMonster::OnConstruction(const FTransform& T){Super::OnConstruction(T);if(VisualMesh)GetMesh()->SetSkeletalMeshAsset(VisualMesh);}
void AHandBrainMonster::BeginPlay()
{
 Super::BeginPlay();if(HasAuthority()){MaxHealth*=static_cast<float>(MonsterCoreStats::HealthMultiplier());Health=MaxHealth;}else{GetMesh()->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;}Home=GetActorLocation();if(VisualMesh)GetMesh()->SetSkeletalMeshAsset(VisualMesh);
 GetCharacterMovement()->MaxWalkSpeed=WalkSpeed*FMath::Max(.05f,MoveSpeedMultiplier);
 if(!VisualMesh||!IdleClip||!MoveClip||!SlamClip||!HowlClip||!DeathClip||!GetMesh()->GetPhysicsAsset()){UE_LOG(LogTemp,Error,TEXT("HANDBRAIN_ASSET_MISSING %s"),*GetName());SetActorTickEnabled(false);return;}
 if(GroundRingMaterial){SlamMaterial=UMaterialInstanceDynamic::Create(GroundRingMaterial,this);HowlMaterial=UMaterialInstanceDynamic::Create(GroundRingMaterial,this);SlamRing->SetMaterial(0,SlamMaterial);HowlRing->SetMaterial(0,HowlMaterial);}
 SetState(HasAuthority()?EHandBrainState::Idle:State);UE_LOG(LogTemp,Display,TEXT("HANDBRAIN_READY hp=%.0f home=%s physics=%s"),Health,*Home.ToString(),*GetMesh()->GetPhysicsAsset()->GetName());
}
void AHandBrainMonster::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);DOREPLIFETIME(AHandBrainMonster,NetworkStateStarted);
    DOREPLIFETIME(AHandBrainMonster,Health);DOREPLIFETIME(AHandBrainMonster,MaxHealth);
    DOREPLIFETIME(AHandBrainMonster, State);DOREPLIFETIME(AHandBrainMonster,SlamCenter);
}
void AHandBrainMonster::OnRep_State()
{
    // 远端副本：SetState 本身是表现内聚的（动画/语音/移动标志），直接重放。
    if(!HasAuthority())SetState(State);
}
void AHandBrainMonster::SetState(EHandBrainState New)
{
 if(HasAuthority())NetworkStateStarted=GetWorld()->GetTimeSeconds();
 State=New;StateSeconds=0;if(!HasAuthority()&&New==EHandBrainState::Slam)bSlamConsumed=false;
 if(!HasAuthority()&&New==EHandBrainState::Howl){Voice->SetSound(HowlSound);Voice->Play();}SlamRing->SetVisibility(false);HowlRing->SetVisibility(false);
 if(New!=EHandBrainState::Howl)Voice->Stop();
 if((New==EHandBrainState::Dying||New==EHandBrainState::Ragdoll)&&CorpseRagdoll->TryStartSoftDeath(GetMesh()))return;
 UAnimSequence* Clip=New==EHandBrainState::Slam?SlamClip:New==EHandBrainState::Howl?HowlClip:New==EHandBrainState::Dying?DeathClip:(New==EHandBrainState::Chase||New==EHandBrainState::Returning)?MoveClip:IdleClip;
 const bool Loop=New==EHandBrainState::Idle||New==EHandBrainState::Chase||New==EHandBrainState::Returning||New==EHandBrainState::Stagger;
 if(Clip&&New!=EHandBrainState::Ragdoll&&New!=EHandBrainState::Stagger){GetMesh()->PlayAnimation(Clip,Loop);GetMesh()->SetPlayRate(Loop?1.f:0.f);}
 if(New!=EHandBrainState::Chase&&New!=EHandBrainState::Returning)GetCharacterMovement()->StopMovementImmediately();
 UE_LOG(LogTemp,Display,TEXT("HANDBRAIN_STATE %s %d"),*GetName(),int32(State));
}
FVector AHandBrainMonster::GroundPoint(FVector P) const
{
 FHitResult Hit;FCollisionQueryParams Q(SCENE_QUERY_STAT(HandBrainGround),false,this);
 if(GetWorld()->LineTraceSingleByChannel(Hit,P+FVector(0,0,160),P-FVector(0,0,500),ECC_WorldStatic,Q))return Hit.ImpactPoint+FVector(0,0,3);
 return P-FVector(0,0,99);
}
bool AHandBrainMonster::CanSee(const AActor* A,FVector From) const
{
 if(!IsValid(A))return false;FHitResult H;FCollisionQueryParams Q(SCENE_QUERY_STAT(HandBrainSight),false,this);Q.AddIgnoredActor(A);
 return !RangedAttackQuery::LineTraceSingle(GetWorld(), this, H,From,A->GetActorLocation(),ECC_Visibility,Q);
}
bool AHandBrainMonster::CanSlamTarget(const APawn* P) const
{
 if(IsValid(P)&&SlamLeft<=0&&IceWallCombat::BlockingWall(this,P,SlamTriggerRange))return true;
 if(!IsValid(P)||SlamLeft>0||FVector::Dist2D(P->GetActorLocation(),GetActorLocation())>SlamTriggerRange)return false;
 const FVector Direction=(P->GetActorLocation()-GetActorLocation()).GetSafeNormal2D();
 const FVector Center=GroundPoint(GetActorLocation()+Direction*SlamReach);
 // Match DealSlam's height/occlusion gate before spending an attack on a
 // player standing above or below the floor the impact will actually hit.
 return FMath::Abs(P->GetActorLocation().Z-Center.Z)<=170&&CanSee(P,Center+FVector(0,0,60));
}
bool AHandBrainMonster::CanHowlTarget(const APawn* P) const
{
 return IsValid(P)&&HowlLeft<=0&&FVector::Dist2D(P->GetActorLocation(),GetActorLocation())<=HowlRadius
  &&FMath::Abs(P->GetActorLocation().Z-GetActorLocation().Z)<=170&&CanSee(P,GetActorLocation()+FVector(0,0,30));
}
bool AHandBrainMonster::IsWeakpointHit(const FHitResult& Hit) const
{
 // 弱点只在释放吼叫（Howl，3 秒吟唱）时存在：张开的是口部；其余时间全身无要害，
 // 头部命中不再必暴，只保留各武器/近战共用的随机暴击概率判定。
 if(State!=EHandBrainState::Howl||Dead())return false;
 const FString Bone=Hit.BoneName.ToString();
 for(const auto& Token:WeakpointBones)if(!Token.IsEmpty()&&Bone.Contains(Token,ESearchCase::IgnoreCase))return true;
 return false;
}
void AHandBrainMonster::ShowRing(UStaticMeshComponent* Ring,FVector P,float Radius,FLinearColor Color,float Opacity)
{
 Ring->SetWorldLocation(P);Ring->SetWorldRotation(FRotator::ZeroRotator);Ring->SetWorldScale3D(FVector(Radius*.02f,Radius*.02f,1));Ring->SetVisibility(true);
 if(auto* M=Cast<UMaterialInstanceDynamic>(Ring->GetMaterial(0))){M->SetVectorParameterValue(TEXT("Tint"),Color);M->SetScalarParameterValue(TEXT("Opacity"),Opacity);}
}
bool AHandBrainMonster::StartAttack(bool bHowl)
{
 if(!HasAuthority()||Dead()||State==EHandBrainState::Slam||State==EHandBrainState::Howl||State==EHandBrainState::Stagger)return false;
 if((bHowl?HowlLeft:SlamLeft)>0)return false;
 if(!Target.IsValid())Target=UGameplayStatics::GetPlayerPawn(this,0);
 if(Target.IsValid())SetActorRotation(FRotator(0,(Target->GetActorLocation()-GetActorLocation()).Rotation().Yaw,0));
 if(bHowl){HowlLeft=HowlCooldown;NextHowlTick=.5f;SetState(EHandBrainState::Howl);Voice->SetSound(HowlSound);Voice->Play();DealHowl();}
 else{SlamLeft=SlamCooldown;bSlamConsumed=false;SlamCenter=GroundPoint(GetActorLocation()+GetActorForwardVector()*SlamReach);SetState(EHandBrainState::Slam);}
 return true;
}
void AHandBrainMonster::DealSlam()
{
 if(bSlamConsumed||Dead())return;bSlamConsumed=true;
 if(SlamSound)UGameplayStatics::PlaySoundAtLocation(this,SlamSound,SlamCenter,.9f);
 if(IceWallCombat::ApplyMelee(this,Target.Get(),SlamTriggerRange,PhysicalAttack*2))return;
 TArray<APawn*> Victims;
 MonsterTargeting::GatherAreaOpponents(GetWorld(),SlamCenter,SlamRadius+170.f,Victims);
 for(APawn* P:Victims)
 {
  auto* H=P->FindComponentByClass<UFPSCombatHealthComponent>();if(H&&H->IsDead())continue;
  FVector Delta=P->GetActorLocation()-SlamCenter;
  if(Delta.Size2D()>SlamRadius||FMath::Abs(Delta.Z)>170||!CanSee(P,SlamCenter+FVector(0,0,60)))continue;
  UGameplayStatics::ApplyDamage(P,MonsterDamageBalance::Limit(PhysicalAttack*2,90.f),GetController(),this,UEnemyMeleeDamage::StaticClass());++SlamHits;
  if(State!=EHandBrainState::Slam)return;
 }
 UE_LOG(LogTemp,Display,TEXT("HANDBRAIN_SLAM time=%.3f hits=%d center=%s"),StateSeconds,SlamHits,*SlamCenter.ToString());
}
void AHandBrainMonster::DealHowl()
{
 if(Dead())return;
 TArray<APawn*> Victims;
 MonsterTargeting::GatherAreaOpponents(GetWorld(),GetActorLocation(),HowlRadius+170.f,Victims);
 for(APawn* P:Victims)
 {
  auto* H=P->FindComponentByClass<UFPSCombatHealthComponent>();if(H&&H->IsDead())continue;
  FVector Delta=P->GetActorLocation()-GetActorLocation();
  if(Delta.Size2D()>HowlRadius||FMath::Abs(Delta.Z)>170||!CanSee(P,GetActorLocation()+FVector(0,0,30)))continue;
  const float Applied=UGameplayStatics::ApplyDamage(P,MagicAttack*.5f,GetController(),this,UHandBrainMagicDamage::StaticClass());++HowlHits;
  if(Applied>0.f&&P->IsPlayerControlled()&&(!H||!H->IsDead())){auto* Fear=P->FindComponentByClass<UHandBrainFearComponent>();if(!Fear){Fear=NewObject<UHandBrainFearComponent>(P);P->AddInstanceComponent(Fear);Fear->RegisterComponent();}Fear->Apply(this);}
 }
 UE_LOG(LogTemp,Display,TEXT("HANDBRAIN_HOWL time=%.3f hits=%d"),StateSeconds,HowlHits);
}
void AHandBrainMonster::Tick(float Dt)
{
 Super::Tick(Dt);if(!HasAuthority())
 {
  const auto* GS=GetWorld()->GetGameState();const double Now=GS?GS->GetServerWorldTimeSeconds():GetWorld()->GetTimeSeconds(); StateSeconds=FMath::Max(0.,Now-NetworkStateStarted);
  if(State==EHandBrainState::Slam)
  {
   if(SlamClip)GetMesh()->SetPosition(FMath::Min(StateSeconds,2.f),false);
   ShowRing(SlamRing,SlamCenter,SlamRadius,StateSeconds<1?FLinearColor(1,.12f,.015f):FLinearColor(1,.75f,.2f),StateSeconds<1?.8f:FMath::Max(0.f,1-(StateSeconds-1)*3));
   if(!bSlamConsumed&&StateSeconds>=1.f){bSlamConsumed=true;if(SlamSound)UGameplayStatics::PlaySoundAtLocation(this,SlamSound,SlamCenter,.9f);}
  }
  else if(State==EHandBrainState::Howl)
  {
   if(HowlClip)GetMesh()->SetPosition(FMath::Min(StateSeconds,3.f),false);
   const float Pulse=FMath::Fmod(StateSeconds,.5f)/.5f;ShowRing(HowlRing,GroundPoint(GetActorLocation()),HowlRadius*FMath::Max(.02f,Pulse),FLinearColor(.65f,.05f,1),1-Pulse);
  }
  return;
 }StateSeconds+=Dt;SlamLeft=FMath::Max(0.f,SlamLeft-Dt);HowlLeft=FMath::Max(0.f,HowlLeft-Dt);
 if(State==EHandBrainState::Ragdoll)return;
 if(State==EHandBrainState::Dying)
 {
  const float Handoff=DeathClip?DeathClip->GetPlayLength()*MonsterCombatTuning::DeathAnimationFraction:RagdollStartSeconds;
  const float End=DeathClip?DeathClip->GetPlayLength():Handoff;
  if(DeathClip)GetMesh()->SetPosition(FMath::Min(StateSeconds,CorpseRagdoll->WasAttempted()?End:Handoff),false);
  CorpseRagdoll->RecordDeathPose(GetMesh(),Dt);
  if(!CorpseRagdoll->WasAttempted()&&StateSeconds>=Handoff)EnterRagdoll();
  if(State==EHandBrainState::Dying&&CorpseRagdoll->WasAttempted()&&StateSeconds>=End)
  {
   if(DeathClip)GetMesh()->SetPosition(End,false);
   CorpseRagdoll->FreezeAnimatedPose(GetMesh());State=EHandBrainState::Ragdoll;
  }
  return;
 }
 if(State==EHandBrainState::Slam)
 {
  GetMesh()->SetPosition(FMath::Min(StateSeconds,2.f),false);
  if(StateSeconds>=1.f)DealSlam();
  // Parry interrupts inside ApplyDamage; do not restore the slam warning,
  // hit further targets or finish the old attack after that interruption.
  if(State!=EHandBrainState::Slam)return;
  ShowRing(SlamRing,SlamCenter,SlamRadius,StateSeconds<1?FLinearColor(1,.12f,.015f):FLinearColor(1,.75f,.2f),StateSeconds<1?.8f:FMath::Max(0.f,1-(StateSeconds-1)*3));
  if(StateSeconds>=2){State=EHandBrainState::Recovery;StateSeconds=0;SlamRing->SetVisibility(false);}return;
 }
 if(State==EHandBrainState::Howl)
 {
  GetMesh()->SetPosition(FMath::Min(StateSeconds,3.f),false);
  while(NextHowlTick<3.f&&StateSeconds>=NextHowlTick){DealHowl();NextHowlTick+=.5f;}
  const float Pulse=FMath::Fmod(StateSeconds,.5f)/.5f;ShowRing(HowlRing,GroundPoint(GetActorLocation()),HowlRadius*FMath::Max(.02f,Pulse),FLinearColor(.65f,.05f,1),1-Pulse);
  if(StateSeconds>=3){State=EHandBrainState::Recovery;StateSeconds=0;HowlRing->SetVisibility(false);Voice->Stop();}return;
 }
 if(State==EHandBrainState::Stagger){if(StateSeconds>=StaggerSeconds)Combat->FinishReaction();return;}
 if(State==EHandBrainState::Chase||State==EHandBrainState::Returning){const float Ratio=FMath::Clamp(GetVelocity().Size2D()/WalkSpeed,.2f,1.5f);GetMesh()->SetPlayRate(Ratio);StepClock+=Dt*Ratio;if(StepClock>=.5f&&GetVelocity().Size2D()>10){StepClock=0;if(MoveSound)UGameplayStatics::PlaySoundAtLocation(this,MoveSound,GetActorLocation(),.35f);}}

}
void AHandBrainMonster::InterruptAttack(float Seconds){if(!HasAuthority()||Dead())return;bSlamConsumed=true;StaggerSeconds=FMath::Max(.1f,Seconds);SetState(EHandBrainState::Stagger);Combat->BeginReaction(StaggerSeconds);}
float AHandBrainMonster::TakeDamage(float Damage,const FDamageEvent& Event,AController* DamageInstigator,AActor* Causer)
{
 if(!HasAuthority()||Dead()||Damage<=0)return 0;
 const float Applied=UDevelopmentTuningSubsystem::ShouldOneHitKill(this,DamageInstigator,Causer)?Health:FMath::Min(Health,CombatFormulaRuntime::MitigateMonster(this,Damage,Event.DamageTypeClass?Event.DamageTypeClass->GetDefaultObject<UDamageType>():nullptr,Causer));if(Applied<=0)return 0;Health-=Applied;Super::TakeDamage(Applied,Event,DamageInstigator,Causer);
 if(Causer)LastImpulse=(GetActorLocation()-Causer->GetActorLocation()).GetSafeNormal2D()*60;
 if(Health<=0)
 {
  CorpseRagdoll->PrepareDeath(GetMesh());SetState(EHandBrainState::Dying);if(auto* AI=Cast<AMonsterAIController>(GetController()))AI->UpdateKnowledge();Target.Reset();bSlamConsumed=true;GetCharacterMovement()->DisableMovement();GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);if(!CorpseRagdoll->HasSoftDeath())GetMesh()->SetCollisionEnabled(ECollisionEnabled::QueryOnly);SetLifeSpan(CorpseSeconds);
  ColdSteelSkills::NotifyKillByOwner(GetGameInstance(),DamageInstigator,this);
  ColdSteelSkills::AwardKillByOwner(GetGameInstance(),DamageInstigator,this,ExperienceReward);
  UE_LOG(LogTemp,Display,TEXT("HANDBRAIN_KILLED %s"),*GetName());
 }
 else Combat->ReceiveHit(Applied,DamageInstigator?DamageInstigator->GetPawn().Get():Cast<APawn>(Causer),
  MonsterToughness::FormOf(Event.DamageTypeClass));
 return Applied;
}
void AHandBrainMonster::EnterRagdoll()
{
 if(State!=EHandBrainState::Dying)return;
 // Transfer the hit as one coherent body velocity, rather than kicking the head
 // against the heavy connected torso and its constrained neck.
 if(CorpseRagdoll->Start(GetMesh(),LastImpulse))SetState(EHandBrainState::Ragdoll);
}
UPhysicsAsset* AHandBrainMonster::CreatePhysicsAsset(USkeletalMesh* InMesh)
{
#if WITH_EDITOR
 if(!InMesh)return nullptr;const FString Path=FPackageName::GetLongPackagePath(InMesh->GetOutermost()->GetName())/TEXT("PA_HandBrain");
 auto* Package=CreatePackage(*Path);auto* Asset=FindObject<UPhysicsAsset>(Package,TEXT("PA_HandBrain"));
 if(!Asset)Asset=NewObject<UPhysicsAsset>(Package,TEXT("PA_HandBrain"),RF_Public|RF_Standalone|RF_Transactional);
 return BuildPhysicsAsset(InMesh,Asset)?Asset:nullptr;
#else
 return nullptr;
#endif
}
bool AHandBrainMonster::BuildPhysicsAsset(USkeletalMesh* Mesh,UPhysicsAsset* Asset)
{
#if WITH_EDITOR
 if(!Mesh||!Asset)return false;Asset->Modify();Asset->SkeletalBodySetups.Empty();Asset->ConstraintSetup.Empty();Asset->CollisionDisableTable.Empty();
 const auto& Ref=Mesh->GetRefSkeleton();TArray<FTransform> CS=Ref.GetRefBonePose();for(int32 I=0;I<CS.Num();++I)if(Ref.GetParentIndex(I)>=0)CS[I]=CS[I]*CS[Ref.GetParentIndex(I)];
 const FName Names[]={TEXT("root"),TEXT("base"),TEXT("neck"),TEXT("cranium")};const float Z[]={0,27,85,152};const float Radius[]={2,32,42,46};const float Length[]={0,20,25,32};
 TArray<TArray<FVector>> HullPoints;HullPoints.SetNum(4);
 // The visible body includes broad palms outside the old axial capsules.
 // Alternate attack/fan meshes shrink in Death, so they must not enlarge the
 // persistent body hulls to their full attack-pose extent.
 if(auto* Model=Mesh->GetImportedModel())if(Model->LODModels.Num())
 for(const auto& Section:Model->LODModels[0].Sections)for(const auto& Vertex:Section.SoftVertices)
 {
  int32 Influence=0;for(int32 J=1;J<MAX_TOTAL_INFLUENCES;++J)if(Vertex.InfluenceWeights[J]>Vertex.InfluenceWeights[Influence])Influence=J;
  int32 Bone=Section.BoneMap[Vertex.InfluenceBones[Influence]],Region=INDEX_NONE;bool Alternate=false;
  while(Bone>=0&&Region==INDEX_NONE)
  {
   const FName Name=Ref.GetBoneName(Bone);if(Name==TEXT("arm_mount")||Name==TEXT("fan_mount")){Alternate=true;break;}
   for(int32 J=1;J<4;++J)if(Name==Names[J]){Region=J;break;}
   if(Region==INDEX_NONE)Bone=Ref.GetParentIndex(Bone);
  }
  if(!Alternate&&Region!=INDEX_NONE)HullPoints[Region].Add(CS[Bone].InverseTransformPosition(FVector(Vertex.Position)));
 }
 for(int32 I=0;I<4;++I)
 {
  int32 B=Ref.FindBoneIndex(Names[I]);if(B==INDEX_NONE)return false;auto* Setup=NewObject<USkeletalBodySetup>(Asset,NAME_None,RF_Transactional);Setup->BoneName=Names[I];Setup->PhysicsType=PhysType_Default;Setup->CollisionTraceFlag=CTF_UseSimpleAsComplex;
  // Dimensions are specified in component-space centimetres; Chaos applies the
  // imported bone scale to the local shape, just as it does to its centre.
  const float BoneScale=CS[B].GetScale3D().GetAbsMax();
  if(BoneScale<=UE_SMALL_NUMBER)return false;
  if(I>0&&HullPoints[I].Num()>8)
  {
   FKConvexElem Hull;Hull.VertexData=HullPoints[I];Hull.UpdateElemBox();
   // Two centimetres cover the small crown relaxation and blended joint skin.
   const FVector Center=Hull.ElemBox.GetCenter();for(auto& V:Hull.VertexData)V+=(V-Center).GetSafeNormal()*(2.f/BoneScale);
   Hull.UpdateElemBox();Setup->AggGeom.ConvexElems.Add(Hull);
  }
  else{FKSphylElem Capsule;Capsule.Center=CS[B].InverseTransformPosition(FVector(0,0,Z[I]));Capsule.Rotation=CS[B].GetRotation().Inverse().Rotator();Capsule.Radius=Radius[I]/BoneScale;Capsule.Length=Length[I]/BoneScale;Setup->AggGeom.SphylElems.Add(Capsule);}
  Setup->DefaultInstance.SetCollisionProfileName(TEXT("Ragdoll"));Setup->DefaultInstance.LinearDamping=1.2f;Setup->DefaultInstance.AngularDamping=4.f;Setup->DefaultInstance.SetMassOverride(I==0?.1f:I==3?90:45);
  // Keep the three heavy, constrained bodies stable through the death handoff.
  Setup->DefaultInstance.bUseCCD=true;
  Setup->DefaultInstance.PositionSolverIterationCount=16;
  Setup->DefaultInstance.VelocitySolverIterationCount=8;
  Setup->InvalidatePhysicsData();Setup->CreatePhysicsMeshes();Asset->SkeletalBodySetups.Add(Setup);
  if(I>0)
  {
   auto* C=NewObject<UPhysicsConstraintTemplate>(Asset,NAME_None,RF_Transactional);auto& D=C->DefaultInstance;D.JointName=Names[I];D.ConstraintBone1=Names[I];D.ConstraintBone2=Names[I-1];
   FTransform Anchor(FQuat::Identity,CS[B].GetLocation());D.SetRefFrame(EConstraintFrame::Frame1,Anchor.GetRelativeTransform(CS[B]));D.SetRefFrame(EConstraintFrame::Frame2,Anchor.GetRelativeTransform(CS[Ref.FindBoneIndex(Names[I-1])]));
   D.SetLinearXLimit(LCM_Locked,0);D.SetLinearYLimit(LCM_Locked,0);D.SetLinearZLimit(LCM_Locked,0);D.SetAngularSwing1Limit(ACM_Limited,12);D.SetAngularSwing2Limit(ACM_Limited,12);D.SetAngularTwistLimit(ACM_Limited,8);D.SetDisableCollision(true);Asset->ConstraintSetup.Add(C);
  }
 }
 for(int32 I=0;I<4;++I)for(int32 J=I+1;J<4;++J)Asset->DisableCollision(I,J);
 Asset->UpdateBodySetupIndexMap();Asset->UpdateBoundsBodiesArray();Asset->MarkPackageDirty();Mesh->SetPhysicsAsset(Asset);Mesh->MarkPackageDirty();return true;
#else
 return false;
#endif
}
bool AHandBrainMonster::FindVillageSpawn(UObject* Context,FVector Origin,FRotator Facing,FVector& Location)
{
 UWorld* W=GEngine->GetWorldFromContextObject(Context,EGetWorldErrorMode::ReturnNull);if(!W)return false;FCollisionQueryParams Q(SCENE_QUERY_STAT(HandBrainPlace),false);
 for(float Dist:{1700.f,1400.f,1100.f,900.f})for(float Angle:{0.f,30.f,-30.f,60.f,-60.f,90.f,-90.f,180.f})
 {
  FVector Near=Origin+FRotator(0,Facing.Yaw+Angle,0).Vector()*Dist;FHitResult H;
  if(!W->LineTraceSingleByChannel(H,Near+FVector(0,0,400),Near-FVector(0,0,700),ECC_WorldStatic,Q)||H.ImpactNormal.Z<.9f)continue;
  FVector P=H.ImpactPoint+FVector(0,0,104);if(FMath::Abs(P.Z-Origin.Z)>180)continue;
  if(W->OverlapBlockingTestByChannel(P,FQuat::Identity,ECC_Pawn,FCollisionShape::MakeCapsule(70,103),Q))continue;
  if(W->LineTraceSingleByChannel(H,Origin+FVector(0,0,45),P+FVector(0,0,45),ECC_Visibility,Q))continue;
  Location=P;return true;
 }return false;
}
