#include "ChoirCourtCommandlet.h"
#include "ChoirScore.h"
#include "ChoirDrift.h"
#include "../Combat/ArcaneGlassShieldComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Animation/AnimSequence.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/DynamicMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DamageEvents.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/TextureCube.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/WorldSettings.h"
#include "Materials/MaterialInterface.h"
#include "Materials/Material.h"
#include "MonsterAIController.h"
#include "MonsterCombatComponent.h"
#include "MonsterCharacterMovementComponent.h"
#include "MonsterSpellAim.h"
#include "MonsterTargeting.h"
#include "../Movement/EntityBodyContact.h"
#include "Misc/ScopeExit.h"
#if WITH_EDITOR
#include "AssetCompilingManager.h"
#include "FXSystem.h"
#include "ImageUtils.h"
#include "SceneInterface.h"
#include "RenderingThread.h"
#include "TextureResource.h"
#include "ChoirCourtStage.inl"
#include "ChoirInspection.inl"
#endif

void UChoirCourtCommandlet::OnContact(AActor*,float Amount,const UDamageType*,AController*,AActor*)
{
    if(Amount>0.f){if(FirstHit<0)FirstHit=Frame;Loss+=Amount;++HitCount;}
}
int32 UChoirCourtCommandlet::Main(const FString& Params)
{
#if WITH_EDITOR
    using namespace Choir;
    FString Mode,Folder,Which;
    FParse::Value(*Params,TEXT("DHPMode="),Mode);FParse::Value(*Params,TEXT("DHPOut="),Folder);FParse::Value(*Params,TEXT("DHPWhich="),Which);
    int32 W=1024,Stride=4;
    FParse::Value(*Params,TEXT("DHPWidth="),W);FParse::Value(*Params,TEXT("DHPStride="),Stride);
    if(Folder.IsEmpty()||Stride<1)return 2;
    if(Mode==TEXT("Assets"))return ChoirInspection::Inventory(Folder);
    const bool GPU=Mode==TEXT("GPU");
    const bool Film=Mode==TEXT("Film"),Render=Film||Mode==TEXT("Proof")||GPU;
    const bool Cuffs=FParse::Param(*Params,TEXT("DHPCuffs"));
    int32 Pass=0,Fail=0;
    auto Test=[&](bool Good,FString Name)
    {
        if(Good)++Pass;else ++Fail;
        UE_LOG(LogTemp,Display,TEXT("DHC_CHECK %s %s"),Good?TEXT("PASS"):TEXT("FAIL"),*Name);
    };
    auto Config=UWorld::InitializationValues().AllowAudioPlayback(false).CreatePhysicsScene(true)
        .RequiresHitProxies(false).CreateNavigation(false).CreateAISystem(true).ShouldSimulatePhysics(false).SetTransactional(false);
    UWorld* World=UWorld::CreateWorld(EWorldType::Game,false,TEXT("ChoirIsolated"),nullptr,true,ERHIFeatureLevel::Num,&Config);
    if(!World)return 3;
    FWorldContext& Context=GEngine->CreateNewWorldContext(EWorldType::Game);
    Context.OwningGameInstance=NewObject<UGameInstance>(GEngine);World->SetGameInstance(Context.OwningGameInstance);
    Context.SetCurrentWorld(World);
    ON_SCOPE_EXIT { World->DestroyWorld(false);GEngine->DestroyWorldContext(World); };
    if(Render&&!World->FXSystem)
    {
        World->FXSystem=FFXSystemInterface::Create(World->GetFeatureLevel(),World->Scene);
        World->Scene->SetFXSystem(World->FXSystem.Get());
    }
    World->GetWorldSettings()->DefaultGameMode=AGameModeBase::StaticClass();
    FURL URL;URL.AddOption(TEXT("game=/Script/Engine.GameModeBase"));
    if(!World->SetGameMode(URL))return 4;
    auto Box=[&](FVector At,FVector Size)
    {
        AActor* Base=World->SpawnActor<AActor>();auto* Shape=NewObject<UBoxComponent>(Base);
        Base->SetRootComponent(Shape);Base->AddInstanceComponent(Shape);Shape->SetMobility(EComponentMobility::Static);
        Shape->SetBoxExtent(Size);Shape->SetCollisionProfileName(TEXT("BlockAll"));Shape->SetWorldLocation(At);Shape->RegisterComponent();
        return Shape;
    };
    Box(FVector(0,0,-55),FVector(7500,7500,55));
    FActorSpawnParameters SP;SP.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    auto* Priest=World->SpawnActor<ADarkHighPriestBoss>(ADarkHighPriestBoss::StaticClass(),FVector(0,0,161.9),FRotator::ZeroRotator,SP);
    auto* Target=World->SpawnActor<ACharacter>(ACharacter::StaticClass(),FVector(750,0,94),FRotator(0,180,0),SP);
    if(!Priest||!Target)return 5;
    for(ACharacter* P:TArray<ACharacter*>{Priest,Target})P->AutoPossessAI=EAutoPossessAI::Disabled;
    Target->GetCapsuleComponent()->SetCapsuleSize(42.f,92.f);Target->Tags.Add(TEXT("PlayerAlly"));Target->SetCanBeDamaged(true);
    Target->OnTakeAnyDamage.AddDynamic(this,&UChoirCourtCommandlet::OnContact);
    Target->GetCharacterMovement()->DisableMovement();
    ChoirReview::FStage Stage;
    if(Render)
    {
        Stage.Build(World,W);
        USkeletalMeshComponent* Model=Target->GetMesh();
        Model->SetCollisionEnabled(ECollisionEnabled::NoCollision);Model->SetRelativeLocationAndRotation(FVector(0,0,-92.f),FRotator(0,-90,0));
        Model->SetSkeletalMeshAsset(LoadObject<USkeletalMesh>(nullptr,TEXT("/Game/Characters/ModularOutfit20260924/PriestessGuardSet20261222/Guard/Mesh/SK_PG_Guard_Halberd.SK_PG_Guard_Halberd")));
        Model->PlayAnimation(LoadObject<UAnimSequence>(nullptr,TEXT("/Game/Characters/ModularOutfit20260924/PriestessGuardSet20261222/Guard/Animations/A_PG_Idle.A_PG_Idle")),true);
    }
    World->InitializeActorsForPlay(URL);
    World->BeginPlay();World->GetWorldSettings()->NotifyBeginPlay();World->GetWorldSettings()->NotifyMatchStarted();
    for(ACharacter* P:TArray<ACharacter*>{Priest,Target})if(!P->HasActorBegunPlay())P->DispatchBeginPlay();
    if(auto* Ctrl=Cast<AMonsterAIController>(Priest->GetController()))Ctrl->SetDecisionEnabled(false);
    Priest->GetMesh()->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    Priest->GetMesh()->bEnableUpdateRateOptimizations=false;
    Priest->GetMesh()->SetForcedLOD(1);
    if(!Priest->VisualMesh||!Priest->EntryClip||Priest->Moves.Num()!=8)return 6;
    auto* Contact=World->GetSubsystem<UEntityContactSubsystem>();
    Test(Contact&&Contact->IsEntityRegistered(Priest),TEXT("contact registration"));
    Test(UEntityContactSubsystem::BuildDefaultProfile(Priest).Nodes.Num()==4,TEXT("four body volumes"));
    Test(Priest->Implements<UMonsterAIContract>()&&Priest->GetCharacterMovement()->IsA<UMonsterCharacterMovementComponent>(),TEXT("pursuit contract and movement component"));
    Test(Priest->VisualMesh->GetMeshClothingAssets().Num()==1,TEXT("train retains Chaos, sleeves use baked folds"));
    Test(Priest->VisualMesh->GetLODNum()==4,TEXT("four LODs"));
    Test(Priest->VisualMesh->GetPathName().Contains(TEXT("/Vestige/Meshes/SK_DHV_Vestige.")),TEXT("C04 continuous cuffs in game"));
    Test(Priest->EntryClip->GetSkeleton()==Priest->VisualMesh->GetSkeleton(),TEXT("unseal skeleton"));
    Test(Priest->DeathClip && Priest->DeathClip->GetName()==TEXT("A_DHF_Death"),TEXT("separate falling reliquary"));
    for(const auto& TakeClip:Priest->Moves)
        Test(TakeClip&&TakeClip->GetSkeleton()==Priest->VisualMesh->GetSkeleton(),TEXT("shared combat skeleton"));
    Test(Priest->Glow&&Priest->Ink&&Priest->Glow->GetMaterial(0)&&Priest->Ink->GetMaterial(0)&&
        Priest->Glow->GetMaterial(0)->GetPathName()==GlowPath&&Priest->Ink->GetMaterial(0)->GetPathName()==InkPath,
        TEXT("Flow materials bound"));
    bool bScreenshotFailure=false;
    auto Step=[&](float Interval)
    {
        ++GFrameCounter;World->Tick(LEVELTICK_All,Interval);
        World->SendAllEndOfFrameUpdates();
    };
    if(Render)
    {
        FAssetCompilingManager::Get().FinishAllCompilation();
        Stage.Angle(0);
        for(int i=0;i<4;++i){Step(1.f/60);Stage.Shot(FString());}
        FAssetCompilingManager::Get().FinishAllCompilation();FlushRenderingCommands();
    }
    // No AI frame can consume the scheduled move before the test driver.
    auto Portrait=[&](const TCHAR* Tag,FVector Cam,FVector At)
    {
        if(!Render)return;
        Stage.Capture->SetWorldLocationAndRotation(Cam,(At-Cam).Rotation());
        Priest->ReviewEye=Cam;
        if(Priest->State==ENurseState::Attack)Priest->DrawRite(Priest->FxTime);
        Stage.Shot(FString());
        if(!Stage.Shot(Folder/(FString(Tag)+TEXT(".png"))))bScreenshotFailure=true;
    };
    // Optional wardrobe inspection. Do not change simulation steps, actor clocks or gameplay state.
    const bool bRecordEntry = Film && FParse::Param(*Params,TEXT("DHPEntry"));
    const bool bInspectGarment = FParse::Param(*Params,TEXT("DHPDress"));
    auto InspectGarment = [&](const FString& Label, int32 Sample)
    {
        if (!bInspectGarment) return;
        const USkeletalMeshComponent* Component = Priest->GetMesh();
        const FString Prefix = TEXT("DHP7_") + Label + TEXT("_");
        float Peak = 0.f;
        int32 Channels = 0;
        for (const auto& Row : Priest->VisualMesh->GetMorphTargetIndexMap())
        {
            if (Row.Key.ToString().Contains(Prefix) && Component->MorphTargetWeights.IsValidIndex(Row.Value))
            {
                Peak = FMath::Max(Peak, FMath::Abs(Component->MorphTargetWeights[Row.Value]));
                ++Channels;
            }
        }
        UE_LOG(LogTemp,Display,TEXT("DHP_CLOTH %s frame=%d channels=%d peak=%.5f"),*Label,Sample,Channels,Peak);
        Test(Peak > 0.01f,Label + TEXT(" corrective cloth on component"));
    };
    for(int i=0;i<200;++i)
    {
        Step(1.f/60);
        if (bRecordEntry && i % Stride == 0 && i < 186)
        {
            const FString Name = FString::Printf(TEXT("Entry_%03d"),i);
            Portrait(*Name,FVector(510,96,228),FVector(0,0,209));
        }
        if (i == 49) InspectGarment(TEXT("Unseal"),i);
        if(i==22)Portrait(TEXT("Unseal"),FVector(454,82,251),FVector(0,0,255));
        if(i==56)Portrait(TEXT("Shatter"),FVector(547,176,233),FVector(0,0,268));
    }
    Portrait(TEXT("Vesper"),FVector(757,161,218),FVector(0,0,197));
    Portrait(TEXT("Masks"),FVector(367,68,295),FVector(0,0,273));
    if(GPU)ChoirInspection::CaptureCost(Stage,TEXT("Body"),{Priest->GetMesh()},Folder);
    Portrait(TEXT("Reverse"),FVector(-501,127,285),FVector(0,0,270));
    Test(!Priest->bShowingEntry,TEXT("reveal relinquished control"));
    if(Mode==TEXT("Network"))
    {
        // Repeat the two orders of parent state/child cue arrival independently
        // of UDP's packet schedule. No authority-only damage may run here.
        Priest->SetRole(ROLE_SimulatedProxy);
        Priest->bEntryConsumed=false;
        Priest->RevealedAt=-1.;
        Priest->TryPresentEntry();
        Test(!Priest->bShowingEntry&&!Priest->bEntryConsumed,TEXT("deferred reveal has no clock"));
        Priest->RevealedAt=Priest->Now()-.63;
        Priest->OnRep_RevealedAt();
        auto* Player=Cast<UFatZombieAnimInstance>(Priest->GetMesh()->GetAnimInstance());
        Test(Priest->bShowingEntry&&Player&&Player->ActiveClip==Priest->EntryClip&&FMath::IsNearlyEqual(Player->ClipTime,.63f,.003f),TEXT("late entry seeks"));
        Priest->FinishEntry();Priest->OnRep_RevealedAt();
        Test(!Priest->bShowingEntry,TEXT("entry not replayed"));
        Priest->State=ENurseState::Attack;
        Priest->Rite=FChoirCast();
        Priest->StartStateAnimation(Priest->AttackClip,false);
        Priest->SetAttackAnimationTime(.05f);
        Test(Player&&Player->ActiveClip!=Priest->Moves[0]&&!Priest->bRiteSoundActive,TEXT("state arrives before cue"));
        Priest->Rite.Move=M::Chorus;Priest->Rite.Serial=101;Priest->Rite.Started=Priest->Now()-.82;
        Priest->OnRep_Rite();
        Test(Player&&Player->ActiveClip==Priest->Moves[3]&&FMath::IsNearlyEqual(Player->ClipTime,.82f,.003f),TEXT("late cast seeks"));
        const auto Voices=Priest->PresentedRiteVoices;
        Priest->Rite.bLocked=true;Priest->OnRep_Rite();Priest->OnRep_Rite();
        Test(Voices==1&&Priest->PresentedRiteVoices==Voices,TEXT("same serial lock never restarts audio"));
        Priest->ProcessAttackContact(0.f,3.1f);
        Test(HitCount==0&&Priest->AbsorbMitigated(75.f,FDamageEvent(),nullptr,nullptr)==0.f,TEXT("proxy does not apply damage"));
        Priest->Rite.Move=M::None;Priest->OnRep_Rite();Priest->SetAttackAnimationTime(.9f);
        Test(!Priest->bRiteSoundActive&&Priest->FxTime<0&&Player&&Player->ActiveClip==Priest->IdleClip,TEXT("clear arrives before recovery"));
        Priest->State=ENurseState::Idle;
        Priest->Rite.Move=M::Chorus;Priest->Rite.Serial++;Priest->Rite.Started=Priest->Now()-.37;
        Priest->OnRep_Rite();
        Test(Priest->PresentedRiteVoices==Voices,TEXT("early cue is quiet until attack state"));
        Priest->State=ENurseState::Attack;Priest->SetAttackAnimationTime(.01f);
        Test(Priest->PresentedRiteVoices==Voices+1&&Player&&Player->ActiveClip==Priest->Moves[3]&&FMath::IsNearlyEqual(Player->ClipTime,.37f,.003f),TEXT("consecutive identical move is a new cast"));
        Priest->Rite.Move=M::Rake;Priest->Rite.Started=Priest->Now()-2.;Priest->Rite.Serial++;
        Priest->OnRep_Rite();
        Test(Priest->FxTime<0&&!Priest->bRiteSoundActive&&Priest->PresentedRiteVoices==Voices+1,TEXT("expired cast cannot replay"));
        Priest->State=ENurseState::Idle;Priest->Rite=FChoirCast();
        Priest->Shield.Maximum=300;Priest->Shield.Remaining=75;Priest->Shield.Until=Priest->Now()+3.;
        for(int32 I=0;I<4;++I)
        {
            auto& Pulse=Priest->Shield.Contacts.AddDefaulted_GetRef();
            Pulse.Id=uint16(65534+I);Pulse.Strength=100;Pulse.At=Priest->Now()-(I==0?.8:.04);
            Pulse.Direction=FVector::ForwardVector;
        }
        Priest->UpdateWardGlass();Priest->UpdateWardGlass();
        Test(Priest->PresentedRipples==3,TEXT("stale contact discarded and serial wrap deduplicated"));
        auto& Last=Priest->Shield.Contacts.AddDefaulted_GetRef();
        Last.Id=2;Last.At=Priest->Now();Last.Direction=FVector::ForwardVector;
        Priest->Shield.Remaining=0;Priest->Shield.bShattered=true;Priest->Shield.Hit=Last.At;
        Priest->UpdateWardGlass();Priest->UpdateWardGlass();
        Test(Priest->PresentedBreaks==1&&Priest->PresentedRipples==3,TEXT("terminal shield contact plays once"));
        Priest->Shield=FChoirWard();Priest->UpdateWardGlass();
        Test(!Priest->bGlassVisible&&Priest->PresentedBreaks==1,TEXT("expiry hides shield without shatter"));
        Priest->State=ENurseState::Dead;Priest->Health=0;Priest->StartDeathPresentation();
        Test(!Priest->bDismountPresented,TEXT("wait for authoritative scripted death"));
        Priest->DismountAt=Priest->Now()-1.28;Priest->OnRep_Dismount();
        auto* Dead=Priest->GetMesh()->GetSingleNodeInstance();
        Test(Dead&&Dead->GetCurrentAsset()==Priest->DeathClip&&FMath::IsNearlyEqual(Dead->GetCurrentTime(),1.28f,.005f),TEXT("late corpse seeks server death clock"));
        Priest->SetRole(ROLE_Authority);
        UE_LOG(LogTemp,Display,TEXT("DHC_RESULT passed=%d failed=%d shotFailure=0"),Pass,Fail);
        return Fail?1:0;
    }
    const bool Profile=Mode==TEXT("Budget");
    Priest->bMeasureFX=Profile;
    if(Profile)
    {
        Priest->ReviewEye=FVector(900,90,210);
        FAssetCompilingManager::Get().FinishAllCompilation();
    }
    const double Ranges[]={198,207,908,550,584,706,735,456};
    const int32 Peaks[]={43,68,76,115,94,111,151,78};
    for(int32 I=0;I<8;++I)
    {
        M Action=M(I);const FNote& Take=Notes[I];
        if(Which!=TEXT("All")&&Which!=Take.Id)continue;
        FString Label=Take.Id;
        if(!Priest->Moves[I]){Test(false,Label+TEXT(" absent"));continue;}
        Test(FMath::Abs(60*Priest->Moves[I]->GetPlayLength()-Take.Frames)<.2,Label+TEXT(" length"));
        Target->SetActorLocation(FVector(Ranges[I],0,94),false,nullptr,ETeleportType::TeleportPhysics);
        Priest->SetActorLocationAndRotation(FVector(0,0,161.9),FRotator::ZeroRotator,false,nullptr,ETeleportType::TeleportPhysics);
        Priest->GetCharacterMovement()->StopMovementImmediately();
        auto FrameCamera=[&]()
        {
            Stage.Angle(I);
            if(Cuffs)
            {
                // Keep hands and full sleeve drops in frame. Separate observer from target.
                const FVector Eye=Action==M::Ward?FVector(1083,434,315):
                    I==1?FVector(284,-572,245):I==0?FVector(369,541,243):FVector(546,392,258);
                const FVector Focus=Action==M::Ward?FVector(0,0,202):FVector(44,0,189);
                Stage.Capture->SetWorldLocationAndRotation(Eye,(Focus-Eye).Rotation());
                Target->GetMesh()->SetVisibility(Action!=M::Ward&&I>1);
            }
            Priest->ReviewEye=Stage.Capture->GetComponentLocation();
        };
        if(Render)FrameCamera();
        for(int j=0;j<142;++j)Step(1.f/60);
        HitCount=0;FirstHit=-1;Loss=0;Frame=0;
        const uint32 VoicesBefore=Priest->PresentedRiteVoices;
        Priest->ReviewMove=Action;
        bool Armed=Priest->Combat->TryAttack(Target);
        UE_LOG(LogTemp,Display,TEXT("DHC_START %s armed=%d state=%d hasTarget=%d dist=%.1f sight=%d"),Take.Id,Armed,int32(Priest->State),MonsterTargeting::IsLivingOpponent(Target),FVector::Dist2D(Priest->GetActorLocation(),Target->GetActorLocation()),Priest->HasMonsterCloseSight(Target));
        Test(Armed&&Priest->Rite.Move==Action,Label+TEXT(" dispatch"));
        if(!Armed)continue;
        Test(!Priest->Combat->TryAttack(Target),Label+TEXT(" mutual exclusion"));
        int32 Drawn=0,PeakParticles=0;
        TArray<double> EffectsCost;
        uint32 Triangles=0;
        bool Stable=true;
        auto Hold=[&](int32 Length)
        {
            for(int J=0;J<Length;++J,++Frame)
            {
                Step(1.f/60);
                if(Film&&((Frame-1)%Stride==0))
                    if(!Stage.Shot(Folder/FString::Printf(TEXT("%s_%03d.png"),Take.Id,Frame)))bScreenshotFailure=true;
            }
        };
        double LockedYaw=0,Drift=0;
        for(Frame=1;Frame<=Take.Frames+3;++Frame)
        {
            if(Profile){Priest->MeasuredFXMs=-1.;Priest->ReviewTriangles=0;}
            Step(1.f/60);
            if(Profile&&Priest->MeasuredFXMs>=0.)
            {
                EffectsCost.Add(Priest->MeasuredFXMs);
                Triangles=FMath::Max(Triangles,Priest->ReviewTriangles);
            }
            if(Frame == (I == 0 ? 52 : 55)) InspectGarment(Label,Frame);
            if(Priest->DriftFX)PeakParticles=FMath::Max(PeakParticles,Priest->DriftFX->Particles.Num());
            if(Frame==Take.Release+1&&Priest->DriftFX)
            {
                const int32 N=Priest->DriftFX->Particles.Num();
                Priest->DrawRite(Priest->FxTime);
                Stable=N==Priest->DriftFX->Particles.Num();
            }
            if(Frame==Take.Release+1 && (I==0||I==1||I==2))
            {
                const FString Suffix=I==0?TEXT("RightHandMiddle3"):TEXT("LeftHandMiddle3");
                const auto& Ref=Priest->VisualMesh->GetRefSkeleton();
                int32 Track=I==0?1:0;double Gap=1.e6;
                for(int32 J=0;J<Ref.GetNum();++J)
                {
                    const FName Bone=Ref.GetBoneName(J);
                    if(!Bone.ToString().EndsWith(Suffix))continue;
                    FVector P=Priest->GetMesh()->GetSocketLocation(Bone);
                    FVector Emitted=Priest->Emitter(Frame/60.f,Track);
                    Gap=(P-Emitted).Size();
                    UE_LOG(LogTemp,Display,TEXT("DHC_PALM %s gap=%.3f bone=%s trail=%s"),Take.Id,Gap,*P.ToString(),*Emitted.ToString());
                }
                Test(Gap<1.,Label+TEXT(" fingertip sync"));
            }
            if(Frame==Take.Lock+2)LockedYaw=Priest->Rite.Yaw;
            if(Frame>Take.Lock+2&&Frame<Take.Frames-2)Drift=FMath::Max(Drift,FMath::Abs(LockedYaw-Priest->Rite.Yaw));
            bool Detail=Frame==Take.Release-11||Frame==Take.Release+7||Frame==Peaks[I];
            if(I==6)Detail|=(Frame==103||Frame==183||Frame==252);
            if(I==4)Detail|=(Frame==117||Frame==137);
            if(Render&&(Detail||(Film&&((Frame-1)%Stride==0))))
            {
                if(Priest->Glow&&Priest->Glow->IsVisible())++Drawn;
                const FString Image=Folder/FString::Printf(TEXT("%s_%03d.png"),Take.Id,Frame);
                if(!Stage.Shot(Image))bScreenshotFailure=true;
                if(GPU&&((I==6&&Frame==126)||(I==3&&Frame==91)))
                    ChoirInspection::CaptureCost(Stage,Take.Id,{Priest->Glow.Get(),Priest->Ink.Get(),Priest->Bounce.Get()},Folder);
                if(I==6&&Frame==183)Portrait(TEXT("EclipseClose"),FVector(797,811,299),FVector(0,0,266));
                if(I==6&&Frame==183){FrameCamera();}
                if(Detail && Frame==Take.Release-11 && I>=3 && I<=6)
                {
                    const FVector EyePos=Target->GetActorLocation()+FVector(0,0,71);
                    const FVector LookAt=FVector(I==4?Ranges[I]-78.:136.,0,I==4?6.:60.);
                    Stage.Capture->FOVAngle=84;
                    Target->GetMesh()->SetVisibility(false);
                    Portrait(*(FString::Printf(TEXT("View_%s"),Take.Id)),EyePos,LookAt);
                    Target->GetMesh()->SetVisibility(true);
                    Stage.Capture->FOVAngle=48;
                    FrameCamera();
                }
            }
        }
        UE_LOG(LogTemp,Display,TEXT("DHC_PASSAGE %s first=%d damage=%.1f contacts=%d liveGlowFrames=%d"),Take.Id,FirstHit,Loss,HitCount,Drawn);
        if(Profile&&!EffectsCost.IsEmpty())
        {
            EffectsCost.Sort();
            UE_LOG(LogTemp,Display,TEXT("DHC_COST move=%s n=%d median=%.5f p95=%.5f peak=%.5f tris=%u particles=%d"),Take.Id,
                EffectsCost.Num(),EffectsCost[EffectsCost.Num()/2],EffectsCost[(EffectsCost.Num()-1)*95/100],EffectsCost.Last(),Triangles,PeakParticles);
        }
        Test(Priest->RiteSounds.IsValidIndex(I)&&Priest->RiteSounds[I]&&Priest->RiteVoice&&
            Priest->RiteVoice->Sound==Priest->RiteSounds[I]&&Priest->PresentedRiteVoices==VoicesBefore+1,
            Label+TEXT(" distinct sound dispatched once"));
        UE_LOG(LogTemp,Display,TEXT("DHC_FLOW %s peak=%d redraw=%d"),Take.Id,PeakParticles,Stable);
        Test(Stable&&PeakParticles<FChoirDrift::Limit&&(Action==M::Ward||PeakParticles>0),Label+TEXT(" particle lifetime and redraw"));
        Test(Drift<.01,Label+TEXT(" lock"));
        Test(FirstHit<0||FirstHit>=Take.Release-1,Label+TEXT(" windup"));
        if(Render)Test(Drawn>0,Label+TEXT(" visible FX"));
        if(Action==M::Ward)
        {
            float A=0,B=0;
            Test(Priest->Combat->GetShield(A,B)&&A>0&&A==B,Label+TEXT(" filled"));
            const float Before=Priest->Health;
            UStaticMeshComponent* Dome=nullptr;
            TInlineComponentArray<UStaticMeshComponent*> Parts(Priest);
            for(auto* Part:Parts)if(Part&&Part->GetName().Contains(TEXT("ArcaneGlassShieldDome")))Dome=Part;
            Test(Priest->WardGlass&&Dome&&Dome->IsVisible()&&Dome->GetCollisionEnabled()==ECollisionEnabled::NoCollision&&
                Dome->GetMaterial(0)&&Dome->GetMaterial(0)->GetMaterial()&&
                Dome->GetMaterial(0)->GetMaterial()->GetName()==TEXT("M_ArcaneGlassShield"),TEXT("approved glass, no collision"));
            auto SurfaceShot=[&](double Offset,float Power)
            {
                FPointDamageEvent Strike;
                Strike.ShotDirection=FVector(-1,0,0);
                const FVector Point=Priest->GetActorLocation()+WardOffset+FVector(42,Offset,29.);
                Strike.HitInfo.bBlockingHit=true;Strike.HitInfo.ImpactPoint=Point;
                Strike.HitInfo.TraceStart=Point+FVector(522,0,0);Strike.HitInfo.TraceEnd=Point;
                return Priest->TakeDamage(Power,Strike,nullptr,Target);
            };
            SurfaceShot(49.,275.f);
            Test(Priest->Shield.Contacts.Num()==1&&FMath::Abs(Priest->Shield.Contacts[0].Direction.Y*WardAxes.Y-49.)<.05,TEXT("positive surface impact"));
            Test(Priest->Shield.Remaining<A&&Priest->Health==Before,Label+TEXT(" intercept"));
            // Use a post-defence amount that actually breaks 22% of max HP, then account for the split.
            Hold(14);
            SurfaceShot(-43.,120.f);
            Hold(14);
            Test(Priest->Shield.Contacts.Num()==2&&FMath::Abs(Priest->Shield.Contacts.Last().Direction.Y*WardAxes.Y+43.)<.05&&
                Priest->SeenGlassSequence==Priest->Shield.Contacts.Last().Id&&!Priest->Shield.bShattered,TEXT("second ripple acknowledged"));
            if(Dome)
            {
                auto* Mat=Cast<UMaterialInstanceDynamic>(Dome->GetMaterial(0));
                Test(Mat&&FMath::Abs(Mat->K2_GetVectorParameterValue(TEXT("Hit0")).G*WardAxes.Y-49.)<.05&&
                    FMath::Abs(Mat->K2_GetVectorParameterValue(TEXT("Hit1")).G*WardAxes.Y+43.)<.05,
                    TEXT("two distinct glass shader hits"));
            }
            const float Residual=Priest->Shield.Remaining;
            const float Accepted=Priest->TakeDamage(2.4f*B,FDamageEvent(),nullptr,Target);
            UE_LOG(LogTemp,Display,TEXT("DHC_WARD cap=%.1f beforeLast=%.1f accepted=%.1f hpLoss=%.1f"),B,Residual,Accepted,Before-Priest->Health);
            Test(FMath::IsNearlyEqual(Accepted,Residual+Before-Priest->Health,.05f),TEXT("ward conservation"));
            Test(Priest->Shield.Remaining<=0&&Priest->Health<Before,Label+TEXT(" spill"));
        }
        else Test(HitCount==(Action==M::Eclipse?2:1),Label+TEXT(" swept hits"));
        Test(Priest->State!=ENurseState::Attack,Label+TEXT(" recover"));
        Hold(Action==M::Ward?76:24);
        if(Action==M::Ward)Test(Priest->Shield.bShattered&&!Priest->bGlassVisible,TEXT("broken glass retires"));
        if(Action!=M::Ward)for(int J=0;J<54;++J)Step(1.f/60);
        Test(!Priest->HasAfterglow()&&!Priest->Ink->IsVisible()&&!Priest->Glow->IsVisible(),Label+TEXT(" cleared after fade"));
    }
    if(Render&&Which==TEXT("All"))
    {
        Target->GetMesh()->SetVisibility(false);
        Priest->TakeDamage(999999,FDamageEvent(),nullptr,Target);
        Test(Priest->IsMonsterDead(),TEXT("dismount on death"));
        const FVector Cam(-125,842,376),At(-73,0,142);
        Stage.Capture->SetWorldLocationAndRotation(Cam,(At-Cam).Rotation());
        Priest->ReviewEye=Cam;
        for(int J=1;J<=149;++J)
        {
            Step(1.f/60);
            if((Film&&(J-1)%Stride==0)||J==66||J==144)
                if(!Stage.Shot(Folder/FString::Printf(TEXT("Death_%03d.png"),J)))bScreenshotFailure=true;
        }
    }
    if(!Render)
    {
        Test(Contact&&Contact->HasActiveCameraShield(Priest),TEXT("camera exclusion"));
        bool bHeadGuard=false;
        TInlineComponentArray<UCapsuleComponent*> Guards(Priest);
        for(const auto* C:Guards)
            if(C&&C->GetAttachParent()==Priest->GetMesh()&&C->GetName().StartsWith(TEXT("HeadCamShield")))
                bHeadGuard=C->GetCollisionResponseToChannel(ECC_Camera)==ECR_Block&&
                    C->GetCollisionResponseToChannel(ECC_Visibility)==ECR_Ignore;
        Test(bHeadGuard,TEXT("head socket camera guard ignores shots"));
        Test(Cast<IMonsterAIContract>(Priest)->UsesMonsterFriendTransparentSight(),TEXT("unified sight"));
        auto* Wall=Box(FVector(375,0,205),FVector(24,240,205));
        Target->SetActorLocation(FVector(710,0,94));
        Test(!Priest->HasMonsterCloseSight(Target),TEXT("reject occluded cast"));
        Target->GetCharacterMovement()->Velocity=FVector(-630,0,0);
        const FVector Clipped=MonsterSpellAim::PredictTargetPosition(Priest,Target,.8f,480,1);
        Test(Clipped.X>399&&Clipped.X<705,TEXT("lead sweep stopped by wall"));
        Wall->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Target->GetCharacterMovement()->Velocity=FVector(40,290,1900);
        FVector Lead=MonsterSpellAim::PredictTargetPosition(Priest,Target,.48f,190,.86f)-Target->GetActorLocation();
        Test(Lead.Y>40&&FMath::Abs(Lead.Z)<1.f&&Lead.Size2D()<=190.f,TEXT("wall bounded XY lead"));
        Target->GetCharacterMovement()->Velocity=FVector::ZeroVector;
        for(int i=0;i<144;++i)Step(1.f/60);
        Priest->ReviewMove=M::Needle;Priest->OnMonsterReachedHome();
        HitCount=0;
        bool Started=Priest->Combat->TryAttack(Target);
        Priest->Combat->SetTarget(nullptr);
        for(int j=0;j<22;++j)Step(1.f/60);
        Test(Priest->State==ENurseState::Attack&&Priest->RiteTarget.Get()==Target,TEXT("cast retains its intended target when perception clears"));
        Priest->InterruptAttack(.24f);
        for(int j=0;j<165;++j)Step(1.f/60);
        Test(Started&&HitCount==0&&Priest->State!=ENurseState::Attack,TEXT("interrupt invalidates needle"));
        Priest->OnMonsterReachedHome();
        Priest->ReviewMove=M::Thorns;
        HitCount=0;
        const bool Aimed=Priest->Combat->TryAttack(Target);
        for(int j=0;j<58;++j)Step(1.f/60);
        const FVector Locked=Priest->Rite.Aim;
        Target->SetActorLocation(FVector(733,578,94),false,nullptr,ETeleportType::TeleportPhysics);
        for(int j=0;j<87;++j)Step(1.f/60);
        Test(Aimed&&Priest->Rite.bLocked&&FVector::Distance(Locked,Priest->Rite.Aim)<1.f&&HitCount==0,TEXT("dodge after pillar lock"));
        Priest->CancelMonsterAttack();
        Test(Priest->Rite.Move==M::None&&!Priest->RiteTarget.IsValid(),TEXT("cancel purges the cue and weak target"));
        for(int j=0;j<78;++j)Step(1.f/60);
        // The normal chooser, no forced move: establish the openers and phase priorities.
        Priest->ReviewMove=M::None;
        Priest->OnMonsterReachedHome();
        Priest->Health=Priest->MaxHealth;
        Target->SetActorLocation(FVector(187,0,94),false,nullptr,ETeleportType::TeleportPhysics);
        for(M Expected:{M::Rake,M::Sunder,M::Chorus})
        {
            bool Picked=Priest->Combat->TryAttack(Target);
            Test(Picked&&Priest->Rite.Move==Expected,FString::Printf(TEXT("natural rotation %s"),Note(Expected).Id));
            for(int j=0;j<Note(Expected).Frames+64;++j)Step(1.f/60);
        }
        Target->SetActorLocation(FVector(805,0,94),false,nullptr,ETeleportType::TeleportPhysics);
        Test(Priest->Pick(Target)==M::Needle,TEXT("ranged opener"));
        Priest->Health=Priest->MaxHealth*.70f;
        Test(Priest->Pick(Target)==M::Ward,TEXT("shield priority"));
        Priest->Health=Priest->MaxHealth*.41f;
        Test(Priest->Pick(Target)==M::Eclipse,TEXT("ultimate priority"));
        Priest->Health=Priest->MaxHealth;
        Priest->ReviewMove=M::Threads;
        bool CastStarted=Priest->Combat->TryAttack(Target);
        HitCount=0;
        for(int k=0;k<26;++k)Step(1.f/60);
        Wall->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
        for(int k=0;k<90;++k)Step(1.f/60);
        Test(CastStarted&&Priest->Rite.Marks.Num()==3&&Priest->BeamEnd(1).X<=375&&HitCount==0,TEXT("cover clips visible lanes and damage"));
        Priest->CancelMonsterAttack();
        Wall->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        for(int k=0;k<15;++k)Step(1.f/60);
        // Exercise the fallback lane outside a baked map. Real movement component, collision and floor.
        auto* Controller=World->SpawnActor<AMonsterAIController>();
        Controller->Possess(Priest);Controller->SetDecisionEnabled(false);
        Priest->OnMonsterReachedHome();Priest->ReviewMove=M::None;
        Priest->SetActorLocationAndRotation(FVector(0,0,162),FRotator::ZeroRotator,false,nullptr,ETeleportType::TeleportPhysics);
        Priest->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
        Priest->GetCharacterMovement()->MaxWalkSpeed=164.f;
        Target->SetActorLocation(FVector(845,45,94));
        auto* Block=Box(FVector(346,-58,140),FVector(62,117,140));
        bool Crossed=false;float Offset=0;
        for(int k=0;k<560;++k)
        {
            Controller->NavigateTo(Target->GetNavAgentLocation(),151,.22f,1.f/60.f,Target);
            Step(1.f/60);
            Offset=FMath::Max(Offset,float(FMath::Abs(Priest->GetActorLocation().Y)));
            if(Priest->GetActorLocation().X>537){Crossed=true;break;}
        }
        UE_LOG(LogTemp,Display,TEXT("DHC_BYPASS final=%s maxY=%.1f"),*Priest->GetActorLocation().ToString(),Offset);
        Test(Crossed&&Offset>115,TEXT("steering around physical barrier"));
        Block->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Test(Priest->Combat->StopRange()>=Contact->ComputeMinCombatStopRange(Priest,0.f),TEXT("contact floor"));
        Priest->TakeDamage(999999,FDamageEvent(),nullptr,Target);
        Test(Priest->IsMonsterDead()&&Contact&&!Contact->IsEntityRegistered(Priest),TEXT("death removes contact"));
    }
    UE_LOG(LogTemp,Display,TEXT("DHC_RESULT passed=%d failed=%d shotFailure=%d"),Pass,Fail,bScreenshotFailure);
    return Fail||bScreenshotFailure?1:0;
#else
    return 1;
#endif
}
