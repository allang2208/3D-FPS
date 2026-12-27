#include "HandBrainSealAuditCommandlet.h"
#include "../Monsters/HandBrainMonster.h"
#include "../Monsters/HandBrainEffects.h"
#include "../Monsters/HandBrainFearComponent.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Monsters/MonsterTargeting.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Movement/FPSCharacterMovementComponent.h"
#include "../FPSGAMECharacter.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/WorldSettings.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Animation/AnimSequence.h"
#include "Camera/CameraComponent.h"
#include "GameFramework/PlayerController.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/DynamicMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "StaticMeshResources.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Monsters/HandBrainContact.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "Materials/MaterialInterface.h"

int32 UHandBrainSealAuditCommandlet::Main(const FString& Params)
{
    int32 Count=0,Failures=0;
    auto Check=[&](bool Ok,const TCHAR* Key)
    {
        ++Count;
        if(!Ok)++Failures;
        UE_LOG(LogTemp,Display,TEXT("HB5_AUDIT %s %s"),Ok?TEXT("PASS"):TEXT("FAIL"),Key);
    };
    TStrongObjectPtr<UGameInstance> GI(NewObject<UGameInstance>(GEngine));
    GI->InitializeStandalone(TEXT("HandBrainSealAudit"));
    UWorld* W=GI->GetWorld();
    if(!W){GI->Shutdown();return 2;}
    FURL URL;
    W->SetGameMode(URL);W->InitializeActorsForPlay(URL);
    W->GetWorldSettings()->NotifyBeginPlay();W->BeginPlay();
    auto Box=[&](FVector At,FVector Ext)
    {
        auto* O=W->SpawnActor<AActor>();
        auto* C=NewObject<UBoxComponent>(O);
        O->SetRootComponent(C);O->AddInstanceComponent(C);
        C->SetBoxExtent(Ext);C->SetCollisionProfileName(TEXT("BlockAll"));
        C->SetCollisionObjectType(ECC_WorldStatic);C->RegisterComponent();O->SetActorLocation(At);
        return O;
    };
    auto* Ground=Box(FVector(0,0,-20),FVector(2200,2200,20));
    FActorSpawnParameters Spawn;
    Spawn.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    auto* Class=LoadClass<AHandBrainMonster>(nullptr,TEXT("/Game/Monsters/HandBrain/BP_HandBrain.BP_HandBrain_C"));
    auto* H=Class?W->SpawnActor<AHandBrainMonster>(Class,FVector(0,0,102),FRotator::ZeroRotator,Spawn):nullptr;
    auto* P=W->SpawnActor<AFPSGAMECharacter>(FVector(620,0,96),FRotator(0,180,0),Spawn);
    auto* Life=P?P->FindComponentByClass<UFPSCombatHealthComponent>():nullptr;
    auto* Move=P?Cast<UFPSCharacterMovementComponent>(P->GetCharacterMovement()):nullptr;
    Check(H&&P&&Life&&Move,TEXT("Transient real player and production blueprint"));
    if(H&&P&&Life&&Move)
    {
        auto* FX=H->SpectralAssets.Get();
        Check(FX&&FX->Hand&&FX->Curl&&FX->Fingers&&FX->Apparition&&FX->Dust&&FX->Chip&&FX->Pulse&&FX->Wind,TEXT("Cook references"));
        Check(FX&&FX->ViewGrip&&FX->ViewGrip!=FX->Curl&&FX->Hand&&FX->ViewGrip->GetSkeleton()==FX->Hand->GetSkeleton()&&
            FX->Fingers&&FX->Fingers->GetPathName().Contains(TEXT("/GripR9/"))&&
            FMath::IsNearlyEqual(FX->ViewGrip->GetPlayLength(),1.f,.001f),TEXT("R9 saved view clip, separate world clip and shader"));
        if(FX)
        {
            auto ReportMesh=[&](USkeletalMesh* Mesh,const TCHAR* Label)
            {
                const FSkeletalMeshRenderData* Data=Mesh?Mesh->GetResourceForRendering():nullptr;
                Check(Data&&Data->LODRenderData.Num()>=3,Label);
                if(!Data)return;
                UPhysicsAsset* PA=Mesh->GetPhysicsAsset();
                int32 Previous=MAX_int32;
                bool ValidLevels=true;
                for(int32 I=0;I<Data->LODRenderData.Num();++I)
                {
                    const auto& LOD=Data->LODRenderData[I];
                    const int32 Faces=LOD.GetTotalFaces();
                    UE_LOG(LogTemp,Display,TEXT("HBC_LOD role=%s index=%d verts=%d tris=%d sections=%d uv=%d bones=%d bodies=%d joints=%d"),
                        Label,I,int32(LOD.GetNumVertices()),Faces,LOD.RenderSections.Num(),int32(LOD.StaticVertexBuffers.StaticMeshVertexBuffer.GetNumTexCoords()),
                        Mesh->GetRefSkeleton().GetNum(),PA?PA->SkeletalBodySetups.Num():0,PA?PA->ConstraintSetup.Num():0);
                    ValidLevels&=Faces>0&&Faces<Previous&&LOD.GetNumVertices()>0&&LOD.StaticVertexBuffers.StaticMeshVertexBuffer.GetNumTexCoords()>0;
                    for(const auto& Section:LOD.RenderSections)ValidLevels&=Mesh->GetMaterials().IsValidIndex(Section.MaterialIndex);
                    Previous=Faces;
                }
                Check(ValidLevels,TEXT("Reduced render buffers and valid UVs and slots"));
            };
            ReportMesh(H->VisualMesh,TEXT("body"));
            ReportMesh(H->GraspCrownMesh,TEXT("crown"));
            ReportMesh(FX->Hand,TEXT("ghost"));
            ReportMesh(LoadObject<USkeletalMesh>(nullptr,TEXT("/Game/Monsters/SoftCorpseV1/HandBrain/SK_HandBrain_SoftCorpse.SK_HandBrain_SoftCorpse")),TEXT("corpse"));
            for(auto* M:{FX->Plane.Get(),FX->Pebble.Get()})
                if(M&&M->GetRenderData())
                    for(const auto& LOD:M->GetRenderData()->LODResources)
                        UE_LOG(LogTemp,Display,TEXT("HBC_STATIC mesh=%s verts=%d tris=%d"),*M->GetName(),int32(LOD.GetNumVertices()),int32(LOD.GetNumTriangles()));
            bool Valid=true;
            for(int32 I=0;I<=512;++I)
            {
                FHandBrainEyeFrame A,B;
                Valid&=FX->SampleGrip(I/240.f,A)&&FX->SampleGrip(I/240.f,B,true)
                    &&A.Left.Offset.Y<0.&&A.Right.Offset.Y>0.&&B.Left.Offset.Y<0.&&B.Right.Offset.Y>0.
                    &&!A.Left.Offset.ContainsNaN()&&!A.Right.Offset.ContainsNaN()
                    &&!A.Left.Angles.ContainsNaN()&&!A.Right.Angles.ContainsNaN()
                    &&A.VerticalFov>40.f&&A.VerticalFov<90.f&&B.Kick==0.f&&B.Pull.IsNearlyZero()
                    &&(I>=240||(A.Pull.IsNearlyZero(.001)&&A.Kick<.001f));
            }
            Check(Valid,TEXT("R9 513 subframes per path; no early pull or miss kick"));
        }
        Check(!UHandBrainEyeView::Eligible(P),TEXT("Unpossessed pawn excluded from local presentation"));
        P->Tags.AddUnique(TEXT("PlayerAlly"));
        // This pawn has no player controller in the transient world. Enable
        // walking explicitly so root motion and jumping can be exercised.
        UE_LOG(LogTemp,Display,TEXT("HB5_AUDIT initial movement mode=%d"),int32(Move->MovementMode));
        Move->bRunPhysicsWithNoController=true;
        Move->SetMovementMode(MOVE_Walking);
        Life->MaxHealth=Life->Health=2000.f;
        auto* Status=UCombatStatusFormula::GetOrAdd(P);
        auto Place=[&](double X,double Y){P->SetActorLocation(FVector(X,Y,96.),false,nullptr,ETeleportType::TeleportPhysics);};
        auto Begin=[&]()
        {
            Status->CleanseDebuffs(999);Move->StopMovementImmediately();Place(620,0);
            H->SetState(EHandBrainState::Idle);H->SetActorRotation(FRotator::ZeroRotator);
            H->HowlLeft=20;H->GraspLeftSeconds=0;H->SweepLeftSeconds=0;
            H->CastTarget=P;H->Target=P;H->SetState(EHandBrainState::Grasp);
        };
        auto At=[&](float S){H->StateSeconds=S;H->TickSpecialAttack();};
        auto Advance=[&](float Dt){Status->TickComponent(Dt,LEVELTICK_All,nullptr);};
        {
            H->SetState(EHandBrainState::Howl);
            H->StateSeconds=1.f;
            const auto Aperture=HandBrainContact::Mouth[10];
            const FTransform Frame=H->GetMesh()->GetComponentTransform();
            const FVector Lip=Frame.TransformPosition(FVector(Aperture.X,0,Aperture.Y));
            const FVector Front=Frame.TransformVectorNoScale(FVector::ForwardVector);
            FHitResult Hit(H,H->GetMesh(),Lip,Front);
            Hit.TraceStart=Lip+Front*400.;
            Check(ColdSteelSkills::IsCriticalHit(Hit),TEXT("Howl open mouth through critical hit router"));
            Hit.TraceStart=Lip-Front*400.;
            Check(!ColdSteelSkills::IsCriticalHit(Hit),TEXT("No rear mouth crit"));
            Hit.TraceStart=Lip+Front*400.;
            Hit.ImpactPoint=Frame.TransformPosition(FVector(Aperture.X,26,Aperture.Y));
            Check(!ColdSteelSkills::IsCriticalHit(Hit),TEXT("No lateral mouth crit"));
            Hit.ImpactPoint=Lip;
            H->StateSeconds=.1f;
            Check(!ColdSteelSkills::IsCriticalHit(Hit),TEXT("Closed lips are protected"));
            H->SetState(EHandBrainState::Idle);
            Check(!ColdSteelSkills::IsCriticalHit(Hit),TEXT("Only active howl exposes the mouth"));
            Place(160,0);H->SlamLeft=0.f;
            Check(H->Combat->TryAttack(P)&&H->State==EHandBrainState::Slam,TEXT("AI selects slam"));
            UE_LOG(LogTemp,Display,TEXT("HBC_SLAM impact=%s"),*H->SlamCenter.ToString());
            Check(!H->SlamRing->IsVisible()&&!H->SealSurface(),TEXT("Slam has no ground warning"));
            Check(H->SlamCenter.Equals(FVector(160,0,3),1.),TEXT("Slam lands on ground under target"));
            const float BeforeSlam=Life->Health;
            H->DealSlam();const float AfterSlam=Life->Health;H->DealSlam();
            Check(BeforeSlam>AfterSlam&&Life->Health==AfterSlam,TEXT("Slam deals one hit"));
            Move->RemoveRootMotionSource(FName(TEXT("GroundedRecoilPush")));
            Move->RemoveRootMotionSource(FName(TEXT("HeQueImpactPush")));
            H->SetState(EHandBrainState::Idle);H->HowlLeft=0.f;
            Place(620,0);
            Check(H->ChooseAttack(P)==EHandBrainState::Howl,TEXT("Howl priority in range"));
            H->HowlLeft=30.f;
            Check(H->ChooseAttack(P)==EHandBrainState::Grasp,TEXT("R9 selected while howl cools"));
            Place(1410,0);
            Check(H->ChooseAttack(P)==EHandBrainState::Idle,TEXT("Outside grip range"));
        }
        auto Draw=[&](float Seconds,APawn* Viewer)
        {
            At(Seconds);
            auto* Effects=H->SpectralFX.Get();
            if(!Effects)return;
            FHandBrainEyeFrame Frame;
            if(FX)FX->SampleGrip(Seconds,Frame);
            Effects->DrawAttack(P->GetActorLocation()+FVector(-56,0,74),FRotator(0,180,0),
                Frame.VerticalFov,16.f/9.f,Viewer);
        };
        auto HasHands=[&]()
        {
            const auto* Effects=H->SpectralFX.Get();
            return Effects&&Effects->Ghosts.Num()==4&&Effects->Ghosts[2]&&Effects->Ghosts[3]
                &&Effects->Ghosts[2]->IsVisible()&&Effects->Ghosts[3]->IsVisible();
        };
        Begin();
        Check(MonsterTargeting::IsLivingOpponent(P)&&H->PalmPoint(P,H->AttackCast.First,H->AttackCast.FirstUp),TEXT("Valid target floor"));
        At(.49f);
        Check(!H->AttackCast.Marks&&!H->FirstPalm,TEXT("No mark during wind-up"));
        Draw(.50f,P);
        Check(H->AttackCast.Marks==1&&H->SealSurface()&&H->GraspCrown&&H->GraspCrown->IsVisible()
            &&H->PalmMaterial&&H->PalmMaterial->GetName()==TEXT("M_HB10_BloodSigil"),
            TEXT("Conforming blood seal with crown already open"));
        auto Depth=[&]()
        {
            return HasHands()?P->GetActorLocation().X-56.-H->SpectralFX->Ghosts[2]->GetSocketLocation(TEXT("palm")).X:0.;
        };
        Draw(.60f,P); // R10 remaps the R9 entry so palms start outside the view.
        const double StartDepth=Depth();
        At(.65f);Draw(.8f,P);
        const double ApproachDepth=Depth();
        UE_LOG(LogTemp,Display,TEXT("HB9_DEPTH left palm %.3f -> %.3f"),StartDepth,ApproachDepth);
        Check(HasHands()&&FMath::Abs(StartDepth-90.97)<1.5&&FMath::Abs(ApproachDepth-39.72)<1.5,
            TEXT("R9 two visible palms follow selected R9 approach"));
        if(HasHands())
        {
            const auto& Ghosts=H->SpectralFX->Ghosts;
            const auto L=Ghosts[2]->GetSocketLocation(TEXT("palm"));
            const auto R=Ghosts[3]->GetSocketLocation(TEXT("palm"));
            UE_LOG(LogTemp,Display,TEXT("HB9_DEPTH palm L=%s R=%s"),*L.ToString(),*R.ToString());
            Check(L.Y>12.&&R.Y< -12.&&Ghosts[2]->GetComponentTransform().GetScale3D().X<0.
                &&Ghosts[3]->GetComponentTransform().GetScale3D().X>0.,
                TEXT("Left and right palms straddle the actual view"));
        }
        Check(H->AttackCast.Marks==1,TEXT("Stationary single mark"));
        float Old=Life->Health;
        At(.99f);
        Check(Life->Health==Old&&!Status->BlocksMovement(),TEXT("No damage before close"));
        At(1.f);
        const float Accepted=Old-Life->Health;
        UE_LOG(LogTemp,Display,TEXT("HB5_AUDIT base=%.3f accepted=%.3f"),H->MagicAttack*1.2f,Accepted);
        Check(Accepted>0&&H->AttackCast.CaughtFirst.Contains(P)&&CombatFormulaRuntime::IsMagic(GetDefault<UHandBrainSealDamage>()),TEXT("Magic and owner capture"));
        Check(UHandBrainGripLease::Restrains(P)&&!Move->HasImpactPush(),TEXT("Seal holds without generic knockback"));
        Draw(1.05f,P);
        auto* Layer=P->FindComponentByClass<UHandBrainEyeView>();
        Check(HasHands()&&Layer&&Layer->Ready&&Layer->Confirmed,TEXT("Confirmed camera grip"));
        if(Layer)
        {
            auto* Cam=NewObject<UCameraComponent>(P);
            Cam->RegisterComponent();
            Cam->SetWorldLocationAndRotation(FVector(564,0,170),FRotator(0,180,0));
            const FTransform Base=Cam->GetRelativeTransform();
            FMinimalViewInfo View;
            View.FOV=107.f;
            Layer->ApplyMount(*Cam,.45f,0.f);
            View.Location=Cam->GetComponentLocation();View.Rotation=Cam->GetComponentRotation();
            Layer->Overlay(View);
            Check(View.FOV<100.f&&View.PostProcessSettings.VignetteIntensity>.7f&&View.Location.X>574.
                &&!Cam->GetRelativeTransform().Equals(Base),TEXT("Hit pull, lens and vignette"));
            Layer->Restore();
            Check(Cam->GetRelativeTransform().Equals(Base,.001),TEXT("No accumulated camera transform"));
            Layer->ApplyMount(*Cam,.45f,1.f);
            FMinimalViewInfo Zoom;
            Zoom.FOV=36.f;Layer->Overlay(Zoom);
            Check(Cam->GetRelativeTransform().Equals(Base,.001)&&FMath::IsNearlyEqual(Zoom.FOV,36.f,.001f),TEXT("ADS lens preserved"));
            Layer->Restore();
            Cam->DestroyComponent();
        }
        Check(Status->BlocksMovement()&&!Status->IsStunned()&&!Status->IsFrozen()&&!Status->IsPetrified()&&
            !Move->StartDodge(FVector::ForwardVector,100.f,.25f)&&!Move->DoJump(false,.016f),TEXT("Move-only bind blocks dodge and jump"));
        Advance(.78f);Check(Status->BlocksMovement(),TEXT("Bind retained at 780 ms"));
        Advance(.03f);Check(!Status->BlocksMovement(),TEXT("Release by 810 ms"));
        Draw(1.81f,P);Draw(2.05f,P);
        Check(!HasHands()&&Layer&&!Layer->Ready,TEXT("Release hides both hands and drops camera layer"));
        Check(!UHandBrainGripLease::Restrains(P),TEXT("Movement gate released with bind"));
        Begin();At(.50f);Place(620,132);At(.65f);
        Check(H->AttackCast.Marks==1&&FMath::Abs(H->AttackCast.First.Y)<1.,TEXT("Footprint cannot follow strafe"));
        Old=Life->Health;At(1.f);At(1.45f);
        Check(Old-Life->Health==Accepted&&H->AttackCast.Consumed.Num()==1,TEXT("Single sigil single hit"));
        Draw(1.47f,P);
        Status->CleanseDebuffs(999);Check(!Status->BlocksMovement(),TEXT("Cleanse"));
        Draw(1.51f,P);
        Check(!HasHands()&&Layer&&!Layer->Ready,TEXT("Cleanse ends the visual hold"));
        Begin();At(.5f);At(.65f);Place(620,151);Old=Life->Health;At(1.f);
        Check(Old==Life->Health&&!Status->BlocksMovement(),TEXT("151 cm escapes"));
        Draw(1.12f,P);
        Check(!HasHands()&&Layer&&!Layer->Confirmed,TEXT("Miss has no view lock"));
        Begin();At(.5f);At(.65f);Place(620,149);Old=Life->Health;At(1.f);
        Check(Old>Life->Health&&Status->BlocksMovement(),TEXT("149 cm caught"));
        Draw(1.07f,P);
        H->SetState(EHandBrainState::Stagger);Advance(.016f);
        Check(!HasHands()&&Layer&&!Layer->Ready,TEXT("Interrupt clears both view meshes"));
        Check(!Status->BlocksMovement(),TEXT("Caster interruption releases bind"));
        Begin();At(.5f);At(.65f);
        auto* Wall=Box(FVector(300,0,125),FVector(20,180,125));
        Old=Life->Health;At(1.f);
        Check(Old==Life->Health&&!Status->BlocksMovement(),TEXT("Cover blocks grasp"));
        Wall->Destroy();
        Begin();Move->Velocity=FVector(0,550,0);At(.50f);
        const FVector Predicted=H->AttackCast.First;
        Check(Predicted.Y>0.&&Predicted.Y<=HandBrainSeal::MaxLead+.1,TEXT("Bounded lead puts feet inside seal"));
        Move->StopMovementImmediately();Place(620,-275);At(.65f);Old=Life->Health;At(1.f);At(1.45f);
        Check(Old==Life->Health&&!H->AttackCast.Connected&&H->AttackCast.First.Equals(Predicted),
            TEXT("No retarget or second chance after leaving circle"));
        Begin();At(.67f);Old=Life->Health;At(H->StateSeconds+.49f);
        Check(Old==Life->Health&&!Status->BlocksMovement(),TEXT("Late reveal still allows full half second"));
        At(1.f);Draw(1.05f,P);
        Check(Old>Life->Health&&HasHands()&&Layer&&Layer->Confirmed,TEXT("R9 impact follows actual reveal"));
        Draw(1.51f,nullptr);
        Check(!HasHands()&&Layer&&!Layer->Ready,TEXT("Observer sees no first-person hands"));
        Status->AddBind(1.6f);
        H->SetState(EHandBrainState::Dying);
        Advance(.03f);
        Check(Status->BlocksMovement(),TEXT("Unrelated bind survives release"));
        Status->CleanseDebuffs(999);
        H->SetActorTickEnabled(false);
        auto* H2=W->SpawnActor<AHandBrainMonster>(Class,FVector(0,800,102),FRotator::ZeroRotator,Spawn);
        if(H2)
        {
            for(int32 Sign:{1,-1})
            {
                Place(0,800+Sign*162);
                Move->SetMovementMode(MOVE_Walking);
                H2->SetState(Sign>0?EHandBrainState::SweepRight:EHandBrainState::SweepLeft);
                Old=Life->Health;
                H2->StateSeconds=.49f;H2->TickSpecialAttack();
                Check(Old==Life->Health&&!H2->SlamRing->IsVisible()&&!H2->SealSurface(),TEXT("Sweep has no ground warning"));
                H2->StateSeconds=.71f;H2->TickSpecialAttack();
                Check(Life->Health<Old&&H2->SpecialVictims.Num()==1,TEXT("Continuous sweep catches large time step"));
                Check(Move->HasImpactPush(),TEXT("Sweep applies displacement"));
                const FVector Start=P->GetActorLocation();
                for(int32 Tick=0;Tick<16;++Tick)Move->PerformMovement(1.f/60.f);
                const FVector Travel=P->GetActorLocation()-Start;
                UE_LOG(LogTemp,Display,TEXT("HB5_AUDIT sweep=%d travel=%s dist=%.2f mode=%d hp=%.2f"),
                    Sign,*Travel.ToString(),Travel.Size2D(),int32(Move->MovementMode),Life->Health);
                Check(Travel.X< -30.&&Travel.Y*Sign>0.,TEXT("Sweep moves pawn along arc and outwards"));
                Old=Life->Health;H2->StateSeconds=.84f;H2->TickSpecialAttack();
                Check(Old==Life->Health,TEXT("Plant does not damage"));
                Move->RemoveRootMotionSource(FName(TEXT("GroundedRecoilPush")));
            }
            Place(620,800);
            // Real possession, local camera update and the post-camera tick.
            // No level travel, gameplay save, or second process is needed.
            auto* PC=W->SpawnActor<APlayerController>();
            if(PC)
            {
                PC->SetAsLocalPlayerController();
                PC->Possess(P);
                PC->SetControlRotation(FRotator(0,180,0));
                PC->SetViewTarget(P);
                Check(UHandBrainEyeView::Eligible(P),TEXT("Local first-person pawn accepted"));
                P->RefreshQuickCombatCamera();
                FMinimalViewInfo Normal;
                P->CalcCamera(.016f,Normal);
                const FRotator Input=PC->GetControlRotation();
                H2->SetState(EHandBrainState::Idle);
                H2->CastTarget=P;H2->Target=P;H2->SetState(EHandBrainState::Grasp);
                auto Step=[&](float T)
                {
                    H2->StateSeconds=T;
                    H2->TickSpecialAttack();
                    if(H2->SpectralFX)H2->SpectralFX->TickComponent(1.f/60.f,LEVELTICK_All,nullptr);
                };
                Step(.20f);Step(.50f);Step(.8f);
                Check(Layer&&Layer->Ready&&!Layer->Confirmed,TEXT("Live viewer gets warning without a hit"));
                Step(1.f);Step(1.05f);
                P->RefreshQuickCombatCamera();
                FMinimalViewInfo Pulled;
                P->CalcCamera(.016f,Pulled);
                UE_LOG(LogTemp,Display,TEXT("HB9_VIEW base=%.3f pulled=%.3f depth=%.3f"),Normal.FOV,Pulled.FOV,
                    (Pulled.Location-Normal.Location).Size());
                Check(Layer&&Layer->Confirmed&&Pulled.FOV<Normal.FOV-2.f&&
                    Pulled.PostProcessSettings.VignetteIntensity>.65f,TEXT("Character camera and render view receive the grip"));
                Check(PC->GetControlRotation().Equals(Input,.001f),TEXT("Control rotation untouched"));
                PC->SetViewTarget(H2);Step(1.06f);
                Check(!UHandBrainEyeView::Eligible(P)&&Layer&&!Layer->Ready,TEXT("Switching view target clears the local layer"));
                PC->SetViewTarget(P);Step(1.07f);
                Status->CleanseDebuffs(999);Step(1.08f);Step(1.09f);
                P->RefreshQuickCombatCamera();
                FMinimalViewInfo Cleared;
                P->CalcCamera(.016f,Cleared);
                Check(Layer&&!Layer->Ready&&!Layer->Mounted.IsValid()&&
                    FMath::Abs(Cleared.FOV-Normal.FOV)<.01f,TEXT("Early cleanse restores lens without reattachment"));
                H2->SetState(EHandBrainState::Idle);
                PC->UnPossess();PC->Destroy();
            }
            else Check(false,TEXT("Controller spawn"));
            auto* Fear=NewObject<UHandBrainFearComponent>(P);P->AddInstanceComponent(Fear);Fear->RegisterComponent();
            Fear->Apply(H2);FVector Point,Up;
            Check(!H2->PalmPoint(P,Point,Up),TEXT("Fear protection"));
            Fear->Cleanse();
            Check(!H2->PalmPoint(P,Point,Up),TEXT("Post-fear grace"));
            H2->Destroy();
        }
        else Check(false,TEXT("Sweep caster"));
    }
    if(P)P->Destroy();if(H)H->Destroy();Ground->Destroy();
    W->EndPlay(EEndPlayReason::Quit);GI->Shutdown();GEngine->DestroyWorldContext(W);W->DestroyWorld(false);GI.Reset();
    UE_LOG(LogTemp,Display,TEXT("HB5_AUDIT checks=%d failures=%d"),Count,Failures);
    return Failures?1:0;
}
