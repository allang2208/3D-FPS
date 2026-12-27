#include "PriestessGuardAuditCommandlet.h"
#include "PriestessGuardLord.h"
#include "PriestessGuardTuning.h"
#include "PriestessGuardAnimInstance.h"
#include "MonsterAIController.h"
#include "MonsterCharacterMovementComponent.h"
#include "MonsterCombatComponent.h"
#include "MonsterTargeting.h"
#include "../Movement/EntityBodyContact.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "Animation/AnimSequence.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DamageEvents.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/WorldSettings.h"
#include "Misc/ScopeExit.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "Serialization/BitReader.h"
#include "Serialization/BitWriter.h"
#include "StaticMeshResources.h"

void UPriestessGuardAuditCommandlet::Received(AActor* Victim,float Damage,const UDamageType*,AController*,AActor*)
{
    if (Damage > 0.f) ++Hits.FindOrAdd(Victim);
}

int32 UPriestessGuardAuditCommandlet::Main(const FString& Params)
{
    if (FParse::Param(*Params,TEXT("Backpedal"))) return Backpedal(Params);
    using M = EPriestessMotion;
    int32 Passed = 0, Failed = 0;
    auto Check = [&](bool OK, const FString& Label)
    {
        if (OK) ++Passed; else ++Failed;
        UE_LOG(LogTemp, Display, TEXT("PG_CHECK %s %s"), OK ? TEXT("PASS") : TEXT("FAIL"), *Label);
    };
    const auto Settings = UWorld::InitializationValues().AllowAudioPlayback(false).CreatePhysicsScene(true)
        .RequiresHitProxies(false).CreateNavigation(false).CreateAISystem(true).ShouldSimulatePhysics(false).SetTransactional(false);
    UWorld* World = UWorld::CreateWorld(EWorldType::Game,false,TEXT("PG_Transient"),nullptr,true,ERHIFeatureLevel::Num,&Settings);
    if (!World) return 2;
    FWorldContext& Context = GEngine->CreateNewWorldContext(EWorldType::Game);
    Context.OwningGameInstance = NewObject<UGameInstance>(GEngine);
    World->SetGameInstance(Context.OwningGameInstance);
    Context.SetCurrentWorld(World);
    ON_SCOPE_EXIT { World->DestroyWorld(false); GEngine->DestroyWorldContext(World); };
    World->GetWorldSettings()->DefaultGameMode = AGameModeBase::StaticClass();
    FURL URL;
    URL.AddOption(TEXT("game=/Script/Engine.GameModeBase"));
    if (!World->SetGameMode(URL)) return 2;
    auto Box = [&](FVector Location,FVector Extent)
    {
        AActor* Base = World->SpawnActor<AActor>();
        auto* Shape = NewObject<UBoxComponent>(Base);
        Base->SetRootComponent(Shape);
        Base->AddInstanceComponent(Shape);
        Shape->SetMobility(EComponentMobility::Static);
        Shape->SetBoxExtent(Extent);
        Shape->SetCollisionProfileName(TEXT("BlockAll"));
        Shape->SetWorldLocation(Location);
        Shape->RegisterComponent();
        return Shape;
    };
    Box(FVector(0,0,-50), FVector(5000,5000,50));
    FActorSpawnParameters SP;
    SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    auto Spawn = [&](UClass* Class, double X,double Y)
    {
        auto* C = World->SpawnActor<ACharacter>(Class,FVector(X,Y,94.2),FRotator::ZeroRotator,SP);
        C->AutoPossessAI = EAutoPossessAI::Disabled;
        return C;
    };
    auto* Guard = CastChecked<APriestessGuardLord>(Spawn(APriestessGuardLord::StaticClass(),0,0));
    auto* Proxy = CastChecked<APriestessGuardLord>(Spawn(APriestessGuardLord::StaticClass(),0,3000));
    auto* Target = Spawn(ACharacter::StaticClass(),165,0);
    auto* Ally = Spawn(ACharacter::StaticClass(),1200,0);
    auto* AI = World->SpawnActor<AMonsterAIController>();
    for (auto* C : {Target,Ally})
    {
        C->Tags.Add(TEXT("PlayerAlly"));
        C->GetCapsuleComponent()->SetCapsuleSize(42.f,92.f);
        C->OnTakeAnyDamage.AddDynamic(this,&UPriestessGuardAuditCommandlet::Received);
        C->SetCanBeDamaged(true);
    }
    World->InitializeActorsForPlay(URL);
    Proxy->SwapRoles();
    for (ACharacter* C : TArray<ACharacter*>{Guard,Proxy,Target,Ally})
        if (!C->HasActorBegunPlay()) C->DispatchBeginPlay();
    AI->SetPawn(Guard);
    Guard->SetController(AI);
    auto* Move = Guard->GetCharacterMovement();
    if (FParse::Param(*Params,TEXT("GuardReach")))
    {
        // Use a player-sized stationary hull at each entry boundary, not the
        // extra contact grace. Other skills must not hide a bad distance.
        Target->Tags.AddUnique(TEXT("KnockbackImmune"));
        Check(FMath::IsNearlyEqual(Guard->Combat->StopRange(),PriestessGuardTuning::Stop),
              FString::Printf(TEXT("stop cm=%.2f"),Guard->Combat->StopRange()));
        for (const M Skill : {M::Thrust,M::Sweep,M::Chop})
        {
            const float Limit=Skill==M::Sweep ? PriestessGuardTuning::SweepReach : PriestessGuardTuning::MeleeReach;
            for (const float Distance : {Limit,PriestessGuardTuning::Stop,175.f})
            {
                Guard->Enter(M::Idle);
                Guard->SetActorLocationAndRotation(FVector(0,0,94.2),FRotator::ZeroRotator);
                Move->SetMovementMode(MOVE_Walking);
                Move->FindFloor(Guard->GetActorLocation(),Move->CurrentFloor,false);
                const double Locked=Guard->Clock()+20.;
                Guard->AttackReady=0.;
                Guard->SpinReady=Guard->ChargeReady=Locked;
                Guard->ThrustReady=Skill==M::Thrust?0.:Locked;
                Guard->ChopReady=Skill==M::Chop?0.:Locked;
                Guard->SweepReady=Skill==M::Sweep?0.:Locked;
                Target->SetActorLocation(FVector(Limit+1.f,0,94.2));
                const bool Outside=!Guard->CanMonsterAttack(Target);
                Target->SetActorLocation(FVector(Distance,0,94.2));
                Hits.Reset();
                const bool Started=Guard->Combat->TryAttack(Target) && Guard->Action.Motion==Skill;
                for (int32 Frame=1; Started && Frame<=40 && Guard->Action.Motion==Skill; ++Frame)
                    Guard->AdvanceStrike(float(Frame));
                const double Step=Guard->GetActorLocation().X;
                Check(Outside && Started && Hits.FindRef(Target)==1 && !Hits.FindRef(Ally) &&
                      (Distance>175.f ? Step>0. : FMath::Abs(Step)<.1),
                      FString::Printf(TEXT("%s start=%.1f step=%.1f outside_rejected=%d hits=%d"),
                        *UEnum::GetValueAsString(Skill),Distance,Step,Outside,Hits.FindRef(Target)));
            }
        }
        Proxy->SwapRoles();
        UE_LOG(LogTemp,Display,TEXT("PG_REACH_RESULT passed=%d failed=%d"),Passed,Failed);
        return Failed ? 1 : 0;
    }
    auto* Contacts = World->GetSubsystem<UEntityContactSubsystem>();
    auto* SK = Guard->GetMesh()->GetSkeletalMeshAsset();
    UStaticMesh* FX = Guard->Wake->GetStaticMesh();
    if (!SK || !FX || !Contacts || !Guard->Wind) return 3;
    FMonsterCoreStats Stats;
    Check(MonsterCoreStats::Get(Guard,Stats) && Stats.Rank==EMonsterRank::Lord && Stats.ToughnessClass==EMonsterToughnessClass::Heavy
        && Guard->Combat->UsesToughnessBar(), TEXT("Lord heavy and toughness"));
    Check(Move->IsA<UMonsterCharacterMovementComponent>() && Guard->AIControllerClass==AMonsterAIController::StaticClass()
        && Move->GetNavAgentPropertiesRef().AgentRadius==34.f && Move->GetNavAgentPropertiesRef().AgentHeight==184.f,
        TEXT("unified movement and nav agent"));
    Check(Contacts->IsEntityRegistered(Guard) && Contacts->IsEntityRegistered(Proxy)
        && Guard->GetCapsuleComponent()->GetCollisionResponseToChannel(ECC_Pawn)==ECR_Block
        && Guard->GetCapsuleComponent()->CanCharacterStepUpOn==ECB_No, TEXT("contact on authority and simulated peer"));
    Check(Guard->GetIsReplicated() && Guard->IsReplicatingMovement() && Guard->Combat->GetIsReplicated()
        && !Proxy->HasAuthority(),TEXT("replication contract"));
    Check(Guard->GetMesh()->GetAnimInstance() && Guard->GetMesh()->GetAnimInstance()->IsA<UPriestessGuardAnimInstance>()
        && Guard->GetMesh()->bEnableUpdateRateOptimizations, TEXT("animation binding and URO"));
    Check(SK->GetRefSkeleton().GetNum()==342 && !SK->GetMeshClothingAssets().IsEmpty(),TEXT("Jason bones and robe cloth"));
    const auto* Data = SK->GetResourceForRendering();
    if (!Data) return 4;
    Check(Data->LODRenderData.Num()==3 && !SK->GetNaniteSettings().bEnabled, TEXT("skeletal LOD count and Nanite"));
    float PrevScreen=100.f;
    int32 PrevTris=MAX_int32;
    for (int32 L=0; L<Data->LODRenderData.Num(); ++L)
    {
        const auto& Lod=Data->LODRenderData[L];
        int32 Tris=0, Sections=0, Cloth=0;
        bool Pole=false, ProxyDrawn=false;
        for (const auto& Part : Lod.RenderSections)
        {
            if (Part.bDisabled || Part.NumTriangles==0) continue;
            Tris+=Part.NumTriangles;
            ++Sections;
            if (Part.HasClothingData()) ++Cloth;
            const FName Slot=SK->GetMaterials()[Part.MaterialIndex].MaterialSlotName;
            Pole |= Slot==TEXT("PG_Halberd");
            ProxyDrawn |= Slot==TEXT("RobeSimulationProxy");
        }
        const float Screen=SK->GetLODInfo(L)->ScreenSize.Default;
        Check(Tris>0 && Tris<PrevTris && Screen>0 && Screen<PrevScreen && Pole && !ProxyDrawn,
            FString::Printf(TEXT("LOD%d triangles=%d sections=%d screen=%.4f cloth=%d pole=%d visibleProxy=%d"),
                L,Tris,Sections,Screen,Cloth,int32(Pole),int32(ProxyDrawn)));
        PrevScreen=Screen;
        PrevTris=Tris;
    }
    const auto* FXData=FX->GetRenderData();
    if (!FXData || FXData->LODResources.IsEmpty()) return 4;
    Check(!FX->GetNaniteSettings().bEnabled && FXData->LODResources[0].Sections.Num()==1 &&
        Guard->Wake->GetCollisionEnabled()==ECollisionEnabled::NoCollision && !Guard->Wake->CastShadow,
        FString::Printf(TEXT("additive wake: %d triangles, collision and shadows off"),FXData->LODResources[0].GetNumTriangles()));
    bool ClipsOK=true;
    for (int32 I=0; I<int32(M::Dead); ++I)
    {
        auto* Seq=Guard->Clip(M(I));
        ClipsOK &= Seq && Seq->GetSkeleton()==SK->GetSkeleton() && Seq->GetPlayLength()>0.f
            && Seq->bEnableRootMotion==(M(I)==M::Whirlwind || M(I)==M::ChargeThrust);
    }
    for (int32 I=int32(M::Dead); I<int32(M::Dead)+2; ++I)
    {
        auto* Seq=Guard->Clips.IsValidIndex(I)?Guard->Clips[I].Get():nullptr;
        ClipsOK &= Seq && Seq!=Guard->Clip(M::Knockdown) && Seq->GetSkeleton()==SK->GetSkeleton()
            && FMath::IsNearlyEqual(Seq->GetPlayLength(),2.4f,.001f) && !Seq->bEnableRootMotion;
    }
    Check(ClipsOK && Guard->DropMesh, TEXT("20 combat clips, two independent death entries and dropped halberd"));
    auto Reset = [&](float X)
    {
        Guard->SetActorLocationAndRotation(FVector(0,0,94.2),FRotator::ZeroRotator);
        Guard->Enter(M::Idle);
        Guard->LastRegular=M::Idle;
        Guard->ThrustReady=Guard->SweepReady=Guard->ChopReady=0.;
        Guard->SpinReady=Guard->ChargeReady=Guard->AttackReady=Guard->ControlUntil=Guard->StepReady=0.;
        Move->Velocity=FVector::ZeroVector;
        Guard->SetMonsterTarget(Target);
        Move->SetMovementMode(MOVE_Walking);
        Move->FindFloor(Guard->GetActorLocation(),Move->CurrentFloor,false);
        Target->SetActorLocation(FVector(X,0,94.2));
        Ally->SetActorLocation(FVector(1200,0,94.2));
        Hits.Reset();
    };

    auto Transfer = [&](float Age)
    {
        FPriestessAction Tx=Guard->Action;
        Tx.Started=Guard->Clock()-Age;
        FBitWriter Writer(512,true);
        bool OK=true;
        Tx.NetSerialize(Writer,nullptr,OK);
        if (!OK || Writer.IsError()) return false;
        FBitReader Reader(Writer.GetData(),Writer.GetNumBits());
        Proxy->Action.NetSerialize(Reader,nullptr,OK);
        Proxy->OnRep_Action();
        return OK && Reader.AtEnd() && Proxy->Action.Serial==Tx.Serial && Proxy->Action.Motion==Tx.Motion && Proxy->Action.Gait==Tx.Gait && Proxy->Action.StepCm==Tx.StepCm &&
            FMath::Abs(Proxy->ActionTime()-Age)<.001f && Proxy->Action.WakeOrigin.Equals(Tx.WakeOrigin,.1)
            && Proxy->Action.BlockedFrame==Tx.BlockedFrame && Proxy->Action.bReactionBridge==Tx.bReactionBridge;
    };
    struct FCase { M Strike; float Distance; const TCHAR* Name; };
    const FCase Cases[]={{M::Thrust,290,TEXT("Thrust")},{M::Sweep,275,TEXT("Sweep")},{M::Chop,290,TEXT("Chop")},
        {M::ChargeThrust,775,TEXT("Charge")},{M::Whirlwind,310,TEXT("Spin")}};
    // Evaluate the actual proxy, including the hand bones and consumed root, for every gait.
    auto* Mesh=Guard->GetMesh();
    Mesh->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    Mesh->bEnableUpdateRateOptimizations=false;
    const auto Evaluate=[&](int32 Count)
    {
        for (int32 I=0; I<Count; ++I)
        {
            Guard->UpdatePlayback(1.f/60.f);
            Guard->UpdateShotVolumes();
            Mesh->TickAnimation(1.f/60.f,false);
            Mesh->RefreshBoneTransforms();
        }
        const auto& Pose=Mesh->GetComponentSpaceTransforms();
        if (Pose.Num()!=SK->GetRefSkeleton().GetNum() || Pose[0].GetLocation().Size2D()>1.) return false;
        for (const FTransform& X : Pose) if (X.ContainsNaN() || !X.GetRotation().IsNormalized()) return false;
        return true;
    };
    const auto SetTravel=[&](float Speed)
    {
        Target->SetActorLocation(FVector(Speed>250.f ? 950.f : 285.f,0,94.2));
        Guard->SetMonsterLocomotion(Speed>0.f,false);
        Move->Velocity=FVector(Speed,0,0);
        const M Expected=Speed>250.f ? M::Run : Speed>0.f ? M::Walk : M::Idle;
        return Evaluate(48) && Guard->Playback().Active==Expected;
    };
    for (const FCase& Test : Cases)
    {
        for (const float Speed : {0.f,PriestessGuardTuning::WalkSpeed,PriestessGuardTuning::RunSpeed})
        {
            Reset(Test.Distance);
            bool OK=SetTravel(Speed);
            Guard->Enter(Test.Strike);
            Guard->Action.Started=Guard->Clock()-.48;
            OK &= Evaluate(10);
            const FVector Hand=Mesh->GetSocketLocation(TEXT("hand_r"));
            Guard->Enter(M::Idle);
            OK &= SetTravel(Speed);
            Check(OK && !Hand.Equals(Mesh->GetSocketLocation(TEXT("hand_r")),1.f),
                FString::Printf(TEXT("pose %s from/to %.0f cm/s"),Test.Name,Speed));
        }
        Reset(Test.Distance);
        Target->GetCharacterMovement()->Velocity=FVector(0,220,0);
        Check(Guard->Lead(Target,Test.Strike,0.f).Y>1.f, FString::Printf(TEXT("predict %s lateral target"),Test.Name));
        Target->GetCharacterMovement()->Velocity=FVector::ZeroVector;
    }
    if (FParse::Param(*Params,TEXT("PoseFit")))
    {
        // Compare the running proxy to the helmet location computed from the R9 mesh bind basis.
        const int32 Head=SK->GetRefSkeleton().FindBoneIndex(TEXT("head"));
        const FTransform Ref=SK->GetRefSkeleton().GetBoneAbsoluteTransform(Head);
        const FVector Center=Ref.InverseTransformPosition(FVector(0,3.32,163.30));
        for (const FCase& Test : Cases)
        {
            Reset(Test.Distance);
            const bool StartedRunning=SetTravel(PriestessGuardTuning::RunSpeed);
            Guard->Enter(Test.Strike);
            double MaxMiss=0.,MaxBlendMiss=0.;
            bool OK=StartedRunning;
            const int32 Frames=FMath::RoundToInt(Guard->Clip(Test.Strike)->GetPlayLength()*60.f);
            for (int32 Frame=0; Frame<=Frames; ++Frame)
            {
                Guard->Action.Started=Guard->Clock()-Frame/60.;
                OK &= Evaluate(1);
                const FVector Visual=Mesh->GetSocketTransform(TEXT("head")).TransformPosition(Center);
                const double Miss=FVector::Distance(Visual,Guard->HelmetQuery->GetComponentLocation());
                if (Guard->Playback().Alpha>=1.f) MaxMiss=FMath::Max(MaxMiss,Miss);
                else MaxBlendMiss=FMath::Max(MaxBlendMiss,Miss);
            }
            Check(OK && MaxMiss<.4 && MaxBlendMiss<2.,FString::Printf(TEXT("%s helmet fit cm=%.3f blend=%.3f"),Test.Name,MaxMiss,MaxBlendMiss));
        }
        Reset(205);
        Move->Velocity=FVector::ZeroVector;
        Evaluate(32);
        // Pair the visible reference-bone sample with the actual visibility surfaces.
        auto Probe=[&](const FVector& At,bool ExpectedHead)
        {
            FHitResult Contact;
            const FVector Side(0,220,0);
            if (!World->LineTraceSingleByChannel(Contact,At+Side,At-Side,ECC_Visibility) ||
                Contact.GetActor()!=Guard || ColdSteelSkills::IsCriticalHit(Contact)!=ExpectedHead) return false;
            Contact.Component=nullptr;
            Contact.BoneName=ExpectedHead ? NAME_None : FName(TEXT("head"));
            return Guard->ResolveGunHit(Contact,0.) && ColdSteelSkills::IsCriticalHit(Contact)==ExpectedHead;
        };
        Check(Probe(Mesh->GetSocketTransform(TEXT("head")).TransformPosition(Center),true),TEXT("idle helmet geometry"));
        Check(Probe(Guard->CuirassQuery->GetComponentLocation(),false),TEXT("chest geometry excludes head"));
        Guard->Enter(M::ChargeThrust);
        Guard->Action.Started=Guard->Clock()-43./60.;
        Evaluate(12);
        Check(Probe(Mesh->GetSocketTransform(TEXT("head")).TransformPosition(Center),true),TEXT("forward lean helmet geometry"));
        UE_LOG(LogTemp,Display,TEXT("PG_POSE_RESULT passed=%d failed=%d"),Passed,Failed);
        Proxy->SwapRoles();
        return Failed ? 1 : 0;
    }
    Mesh->bEnableUpdateRateOptimizations=true;
    Mesh->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
    for (const FCase& Test : Cases)
    {
        for (const int32 Step : {1,6})
        {
            Reset(Test.Distance);
            // These cases measure a particular weapon track, not the random draw.
            const double Locked=Guard->Clock()+10.;
            if (Test.Strike!=M::Thrust) Guard->ThrustReady=Locked;
            if (Test.Strike!=M::Chop) Guard->ChopReady=Locked;
            if (Test.Strike!=M::Sweep) Guard->SweepReady=Locked;
            const bool Started=Guard->Combat->TryAttack(Target) && Guard->Action.Motion==Test.Strike;
            const int32 Want=Test.Strike==M::Whirlwind ? 2 : 1;
            Check(Started && Transfer(.15f),FString::Printf(TEXT("%s start and serialize %dHz"),Test.Name,60/Step));
            if (!Started) continue;
            const float StepCm=Guard->Action.StepCm;
            if (Test.Strike==M::Whirlwind) Target->SetActorLocation(FVector(214,0,94.2));
            for (int32 F=Step; F<=150 && Guard->Action.Motion==Test.Strike; F+=Step)
                Guard->AdvanceStrike(float(F));
            const float X=Guard->GetActorLocation().X;
            const bool Travel=Test.Strike==M::ChargeThrust ? X>566.f && X<577.f :
                Test.Strike==M::Whirlwind ? X>46.f && X<=55.f : StepCm>0.f && FMath::Abs(X-StepCm)<1.f;
            Check(Hits.FindRef(Target)==Want && !Hits.FindRef(Ally) && Travel && Guard->Action.Motion==M::Idle,
                FString::Printf(TEXT("%s %dHz hits=%d travel=%.2f"), Test.Name,60/Step, Hits.FindRef(Target),X));
        }
    }
    Reset(310);
    Guard->TryStartMonsterAttack(Target);
    Target->SetActorLocation(FVector(214,0,94.2));
    Guard->AdvanceStrike(64);
    Check(Transfer(64.f/60.f) && Proxy->Wake->IsVisible() && Proxy->Action.BlockedFrame>0.f,
        TEXT("join during blocked spin"));
    const int32 Before=Hits.FindRef(Target);
    Guard->InterruptMonsterAttack(1.2f);
    Check(Transfer(.4f) && !Proxy->Wake->IsVisible() && Proxy->Action.BlockedFrame<0.f && Proxy->Action.Motion==M::Stun
          && Hits.FindRef(Target)==Before && Guard->SpinReady-Guard->Clock()==20.,TEXT("interrupt hides FX and retains spin cooldown"));
    Guard->Enter(M::Idle);
    Target->SetActorLocation(FVector(775,0,94.2));
    Check(Guard->TryStartMonsterAttack(Target) && Guard->Action.Motion==M::ChargeThrust && Guard->ChargeReady-Guard->Clock()==10.,
        TEXT("independent charge cooldown"));
    Guard->CancelMonsterAttack();
    Check(!Guard->CanMonsterAttack(Target),TEXT("cannot recast cancelled charge"));
    Guard->Enter(M::Hit);
    Guard->Enter(M::Stun);
    Check(Transfer(.6f) && Proxy->Action.bReactionBridge, TEXT("late stun retains the hit transition phase"));
    Guard->Enter(M::Knockdown);
    Check(Transfer(.15f) && Proxy->Action.bReactionBridge,TEXT("stun-to-down does not depend on previous client pose"));
    Reset(158);
    Ally->SetActorLocation(FVector(0,138,94.2));
    Check(Guard->TryStartMonsterAttack(Target) && Guard->Action.Motion==M::Whirlwind,TEXT("multiple close opponents"));
    Guard->AdvanceStrike(96);
    Check(Hits.FindRef(Ally)>0 && Hits.FindRef(Ally)<=2 && Hits.FindRef(Target)==2,
        FString::Printf(TEXT("per-victim masks front=%d side=%d"),Hits.FindRef(Target),Hits.FindRef(Ally)));
    Reset(205);
    Guard->ChopReady=Guard->Clock()+10.;
    Guard->TryStartMonsterAttack(Target);
    Guard->AdvanceStrike(17.f);
    auto* Wall=Box(FVector(95,0,104),FVector(8,300,106));
    Guard->AdvanceStrike(34.f);
    Check(!Hits.Num() && !Guard->HasMonsterCloseSight(Target),TEXT("wall added after release stops damage"));
    Wall->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Reset(196);
    FDamageEvent Damage;
    const float HP=Proxy->Health;
    Check(!Proxy->TryStartMonsterAttack(Target) && !Proxy->TryStartMonsterKnockdown(Target,FVector::ZeroVector,1.f)
        && !Proxy->TakeDamage(100.f,Damage,nullptr,Target) && Proxy->Health==HP,TEXT("proxy authority rejection"));
    Guard->Enter(M::Whirlwind);
    ++Guard->Action.Serial;
    Check(Transfer(.8f) && Proxy->Wake->IsVisible(),TEXT("missed action and re-entered spin"));
    Guard->Enter(M::Dead);
    Check(Transfer(4.f) && !Proxy->Wake->IsVisible() && !Contacts->IsEntityRegistered(Proxy)
        && Proxy->GetCapsuleComponent()->GetCollisionEnabled()==ECollisionEnabled::NoCollision,TEXT("late corpse without stale wake or contact"));
    Proxy->SwapRoles();
    if (FParse::Param(*Params,TEXT("Vault")))
    {
        UE_LOG(LogTemp, Error, TEXT("Vault requires the leaf vault integration described in Docs/Publication/PriestessGuardLord20261223"));
        return 5;
    }
    UE_LOG(LogTemp,Display,TEXT("PG_RESULT passed=%d failed=%d"),Passed,Failed);
    return Failed ? 1 : 0;
}
