#if WITH_EDITOR
// Explicitly invoked transient-world regression; never loads or writes player saves.
#include "Components/BoxComponent.h"
#include "HAL/IConsoleManager.h"
#include "Misc/FileHelper.h"
#include "Serialization/JsonSerializer.h"
#include "Animation/AnimSequence.h"
#include "TacticalDeviceComponent.h"
#include "PKMAttachments.h"
#include "LMG201MW19Assets.h"
#include "PKMMW19Assets.h"
#include "M249MW19Assets.h"
#include "M24MW19Assets.h"
#include "SVDMW19Assets.h"
#include "SVCHMW19Assets.h"
#include "Saiga12KAttachments.h"
#include "Rendering/SkeletalMeshRenderData.h"

struct FM24BipodValidation
{
    static void Run(const TArray<FString>& Args)
    {
        if(Args.IsEmpty())return;
        const auto Settings=UWorld::InitializationValues().AllowAudioPlayback(false).CreatePhysicsScene(true)
            .RequiresHitProxies(false).CreateNavigation(false).CreateAISystem(false).ShouldSimulatePhysics(false).SetTransactional(false);
        auto* World=UWorld::CreateWorld(EWorldType::Game,false,TEXT("M24BipodValidation"),nullptr,true,ERHIFeatureLevel::Num,&Settings);
        auto* C=World->SpawnActor<AFPSGAMECharacter>();auto* PC=World->SpawnActor<APlayerController>();
        PC->SetAsLocalPlayerController();PC->Possess(C);PC->bShowMouseCursor=false;PC->SetControlRotation(FRotator::ZeroRotator);
        C->ActiveInventoryWeaponDefinition=M24WeaponAssets::Definition;C->ActiveInventoryWeapon=TEXT("isolated_m24");
        C->bInventoryWeaponReady=true;C->bUseM4Infima=false;C->WeaponState=EAKMWeaponState::Idle;
        C->bIsAiming=C->bAimHeld=true;C->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
        C->GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        const FVector Eye=C->GetMeleeAimTransform().GetLocation();C->FirstPersonCamera->SetWorldLocationAndRotation(Eye,FRotator::ZeroRotator);
        C->AKMViewmodel->SetSkeletalMesh(LoadObject<USkeletalMesh>(nullptr,TEXT("/Game/Weapons/M24/MotionMagazine20261027/SK_M24_MotionV9")));
        PKMLowpolyWeaponAssets::ConfigureBipod(C,C->AKMViewmodel,true);
        auto* P=Cast<UPKMBipodComponent>(PKMLowpolyWeaponAssets::FindBipod(C));auto* D=C->BipodDeployment.Get();D->Character=C;
        const FQuat Q=FRotator(0,90,0).Quaternion();const FVector Hinge=Eye+FVector(60,0,-20);
        P->SetWorldTransform(FTransform(Q,Hinge-Q.RotateVector(UnifiedBipod201Assets::HingeCm)));
        auto* GI=NewObject<UGameInstance>();C->NetShadowProfile=NewObject<UColdSteelStatusModel>(GI);
        FColdSteelProfile Shadow;FColdSteelItem Item;Item.InstanceId=C->ActiveInventoryWeapon;Item.Definition=M24WeaponAssets::Definition;Item.Place=1;Item.Cell=6;
        Shadow.Items.Add(Item);C->NetShadowProfile->AdoptNetMirror(Shadow);
        auto Report=MakeShared<FJsonObject>();TArray<TSharedPtr<FJsonValue>> Cases;int32 Failed=0;
        const auto Check=[&](const TCHAR* Name,bool Pass)
        {auto Row=MakeShared<FJsonObject>();Row->SetStringField(TEXT("name"),Name);Row->SetBoolField(TEXT("pass"),Pass);Cases.Add(MakeShared<FJsonValueObject>(Row));if(!Pass)++Failed;};
        const auto Box=[&](const FVector& Center,const FVector& Extent,const FRotator& Rotation=FRotator::ZeroRotator)
        {
            auto* A=World->SpawnActor<AActor>();auto* B=NewObject<UBoxComponent>(A);A->SetRootComponent(B);A->AddInstanceComponent(B);
            B->SetBoxExtent(Extent);B->SetCollisionEnabled(ECollisionEnabled::QueryOnly);B->SetCollisionResponseToAllChannels(ECR_Block);
            B->SetWorldLocationAndRotation(Center,Rotation);B->RegisterComponent();return B;
        };
        const FVector A=P->GetRestFootWorld(0),B=P->GetRestFootWorld(1);const double Top=(A.Z+B.Z)*.5;
        // The occlusion case below covers the whole tabletop. A ledge on the
        // player's own side of the screen would now be valid nearby support.
        auto* Table=Box(FVector(100,0,Top-5),FVector(60,80,5));
        UWeaponBipodDeploymentComponent::FSupport Support;
        Check(TEXT("valid broad static surface"),D->FindSupport(*P,Support));
        const FTransform LevelRig=P->GetComponentTransform();
        for(const float Pitch:{-70.f,70.f})
        {
            const FRotator Aim(Pitch,0,0);const FQuat View=Aim.Quaternion();const FQuat Pose=View*Q;
            PC->SetControlRotation(Aim);C->FirstPersonCamera->SetWorldRotation(Aim);
            P->SetWorldTransform(FTransform(Pose,Eye+View.RotateVector(Hinge-Eye)-Pose.RotateVector(UnifiedBipod201Assets::HingeCm)));
            Check(TEXT("entry pitch does not move the support search"),D->FindSupport(*P,Support)
                &&FMath::IsNearlyEqual(Support.Feet[0].Z,Top+.12,.01));
            FWeaponBipodNetState Pitched;Pitched.Anchor=Support.Anchor;Pitched.FeetA=Support.Feet[0];Pitched.FeetB=Support.Feet[1];
            Check(TEXT("authority accepts high and low entry pitch"),D->ResolveServerSupport(Pitched,Support));
        }
        PC->SetControlRotation(FRotator::ZeroRotator);C->FirstPersonCamera->SetWorldRotation(FRotator::ZeroRotator);P->SetWorldTransform(LevelRig);
        D->FindSupport(*P,Support);
        D->Support=Support;Check(TEXT("retained support"),D->SupportStillValid(true));
        Table->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Check(TEXT("removed support is rejected"),!D->SupportStillValid(true)&&!D->FindSupport(*P,Support));
        // The village wall sill sits 33 cm above the walk and is 46 cm deep.
        // Place it beside the pawn where the forward-only search cannot find it.
        const double WalkZ=C->GetCapsuleComponent()->GetComponentLocation().Z-C->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
        auto* Sill=Box(FVector(0,-70,WalkZ+12),FVector(35,23,21));
        for(const FRotator& Aim:{FRotator(0,-90,0),FRotator(70,0,0),FRotator(-70,90,0)})
        {
            const FQuat View=Aim.Quaternion();
            PC->SetControlRotation(Aim);C->FirstPersonCamera->SetWorldRotation(Aim);
            P->SetWorldTransform(FTransform(View*Q,Eye+View.RotateVector(Hinge-Eye)-(View*Q).RotateVector(UnifiedBipod201Assets::HingeCm)));
            const bool Found=D->FindSupport(*P,Support);
            Check(TEXT("village sill is available from the front, side and rear"),Found&&D->HasSupportHint(*P)
                &&FMath::IsNearlyEqual(Support.Feet[0].Z,WalkZ+33.12,.02));
            FWeaponBipodNetState SillMount;SillMount.FeetA=Support.Feet[0];SillMount.FeetB=Support.Feet[1];
            SillMount.Anchor=Support.Anchor;SillMount.Aim.Yaw=Support.MountYaw;
            Check(TEXT("authority accepts the same sill independently of incoming view"),Found&&D->ResolveServerSupport(SillMount,Support));
        }
        Sill->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        PC->SetControlRotation(FRotator::ZeroRotator);C->FirstPersonCamera->SetWorldRotation(FRotator::ZeroRotator);
        P->SetWorldTransform(LevelRig);
        Table->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
        auto* Block=Box(Hinge+FVector(50,0,3.1),FVector(3,50,30));
        Check(TEXT("long barrel obstruction"),!D->ClearPlacement(Eye,FVector::ZeroVector,Hinge,FVector::ForwardVector));
        Check(TEXT("barrel clearance does not veto shared support acquisition"),D->FindSupport(*P,Support));
        Check(TEXT("hint uses the same support acquisition"),D->HasSupportHint(*P));
        FWeaponBipodNetState Obstructed;Obstructed.Anchor=Support.Anchor;Obstructed.FeetA=Support.Feet[0];Obstructed.FeetB=Support.Feet[1];
        Check(TEXT("authority also accepts support with blocked barrel correction"),D->ResolveServerSupport(Obstructed,Support));
        Block->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        auto* Screen=Box((Eye+(A+B)*.5)*.5,FVector(2,100,200));
        Check(TEXT("occluded contacts cannot mount"),!D->FindSupport(*P,Support)&&!D->HasSupportHint(*P));
        Check(TEXT("authority rejects occluded contacts"),!D->ResolveServerSupport(Obstructed,Support));
        Screen->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        // The support table is ahead of the player. Test camera travel with a
        // blocker on the actual correction path, then verify the clear control.
        const FVector Correction(0,0,-20);
        auto* CameraBlock=Box(Eye+Correction*.5,FVector(8,8,2));
        Check(TEXT("camera correction obstruction"),!D->ClearPlacement(Eye,Correction,Hinge,FVector::ForwardVector,false));
        CameraBlock->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Check(TEXT("unobstructed camera correction"),D->ClearPlacement(Eye,Correction,Hinge,FVector::ForwardVector,false));
        Table->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        auto* Sole=Box(A-FVector(0,0,1),FVector(1.5,1.5,1));
        Check(TEXT("single foot cannot mount"),!D->FindSupport(*P,Support));Sole->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        auto* Slope=Box(FVector(65,0,Top-5),FVector(120,90,5),FRotator(35,0,0));
        Check(TEXT("steep support rejected"),!D->FindSupport(*P,Support));Slope->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        auto* High=Box(FVector(70,0,Top+90),FVector(100,80,5));
        Check(TEXT("out of height reach"),!D->FindSupport(*P,Support));High->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Check(TEXT("native contacts reachable"),P->CanReachContacts(A,B,FVector::ZeroVector));
        const FVector ReferenceLeg(0,0,-24);
        Check(TEXT("M24 accepts seven percent leg extension"),M24Bipod::CanReachLeg(ReferenceLeg,ReferenceLeg*1.07));
        Check(TEXT("M24 rejects excessive leg extension"),!M24Bipod::CanReachLeg(ReferenceLeg,ReferenceLeg*1.12));
        Check(TEXT("M24 accepts thirty degree leg adjustment"),M24Bipod::CanReachLeg(ReferenceLeg,FQuat(FVector::RightVector,FMath::DegreesToRadians(30.)).RotateVector(ReferenceLeg)));
        Check(TEXT("M24 rejects fifty degree leg adjustment"),!M24Bipod::CanReachLeg(ReferenceLeg,FQuat(FVector::RightVector,FMath::DegreesToRadians(50.)).RotateVector(ReferenceLeg)));
        Check(TEXT("unequal foot heights rejected"),!P->CanReachContacts(A+FVector(0,0,10),B-FVector(0,0,10),FVector::ZeroVector));
        Check(TEXT("sideways foot span rejected"),!P->CanReachContacts(A+FVector(20,0,0),B-FVector(20,0,0),FVector::ZeroVector));
        P->SetLegsFrozen(true);P->SetDeploymentContacts(A,B,.1f);P->SetDeploymentContacts(A,B,0.f);
        Check(TEXT("unified legs-down rest pose resets cleanly"),FMath::IsNearlyZero(P->Angles[0])&&FMath::IsNearlyZero(P->Angles[1]));
        P->SetLegsFrozen(false);
        Table->SetCollisionEnabled(ECollisionEnabled::QueryOnly);D->FindSupport(*P,Support);D->Support=Support;
        FWeaponBipodNetState Proposed;Proposed.Anchor=Support.Anchor;Proposed.FeetA=Support.Feet[0];Proposed.FeetB=Support.Feet[1];
        Check(TEXT("authority accepts physical contacts"),D->ResolveServerSupport(Proposed,Support));
        Proposed.Anchor+=FVector(0,0,100);Check(TEXT("authority rejects unreachable anchor"),!D->ResolveServerSupport(Proposed,Support));
        D->FindSupport(*P,Support);D->Support=Support;Table->AddWorldOffset(FVector(2,0,0));
        Check(TEXT("moving support releases"),!D->SupportStillValid(false));Table->AddWorldOffset(FVector(-2,0,0));
        D->bRequested=true;D->Blend=1.f;D->NetDeployment.bActive=false;D->NetDeployment.Sequence=D->LocalSequence;D->NetDeployment.StartedAt=-3.;
        Check(TEXT("unconfirmed support has no handling bonus"),FMath::IsNearlyEqual(D->RecoilMultiplier(),1.f)&&D->BlocksFire());
        D->NetDeployment.bActive=true;D->NetDeployment.WeaponInstance=C->ActiveInventoryWeapon;
        D->ConfirmedDeployment=D->NetDeployment;D->Blend=.5f;
        Check(TEXT("deploying rifle still blocks fire until seated"),D->BlocksFire());
        D->Blend=1.f;
        Check(TEXT("confirmed seated rifle receives mounted bonus"),FMath::IsNearlyEqual(D->RecoilMultiplier(),.34f,1.e-5f)&&!D->BlocksFire());
        Check(TEXT("deployed M24 enables bipod bolt stabilization"),FMath::IsNearlyEqual(D->BoltStabilizeWeight(),1.f,1.e-5f));
        D->Bipod=P;D->PawnAnchor=C->GetActorLocation();D->InitialAim=FRotator::ZeroRotator;D->EntryAimPitch=0.f;
        const FTransform RestFrame=P->GetComponentTransform();
        for(const FRotator& Requested:{FRotator(70,120,0),FRotator(-70,-120,0),FRotator(12,30,0),FRotator(-12,-30,0)})
        {
            D->RestoreCameraOffset();C->FirstPersonCamera->SetWorldLocation(Eye);P->SetWorldTransform(RestFrame);
            PC->SetControlRotation(Requested);D->Advance(0.f);
            const FRotator Limited=PC->GetControlRotation();
            Check(TEXT("camera stays inside shared yaw and pitch limits"),
                FMath::Abs(FRotator::NormalizeAxis(Limited.Yaw))<=D->YawLimitDegrees+.001f
                &&FMath::Abs(FRotator::NormalizeAxis(Limited.Pitch))<=D->PitchLimitDegrees+.001f);
            const FQuat View=Limited.Quaternion();const FQuat Pose=View*Q;
            C->FirstPersonCamera->SetWorldRotation(Limited);
            P->SetWorldTransform(FTransform(Pose,Eye+View.RotateVector(Hinge-Eye)-Pose.RotateVector(UnifiedBipod201Assets::HingeCm)));
            D->ApplyPresentation();D->ApplyPresentation(true);
            Check(TEXT("aim limits preserve deployed state and handling bonus"),D->IsDeployed()&&!D->BlocksFire()
                &&FMath::IsNearlyEqual(D->RecoilMultiplier(),.34f,1.e-5f));
            Check(TEXT("deployed legs use frozen QJB-201 rest pose without contact IK"),FMath::IsNearlyZero(P->ContactWeight)
                &&FMath::IsNearlyZero(P->Angles[0])&&FMath::IsNearlyZero(P->Angles[1]));
        }
        D->RestoreCameraOffset();PC->SetControlRotation(FRotator::ZeroRotator);
        C->FirstPersonCamera->SetWorldLocationAndRotation(Eye,FRotator::ZeroRotator);P->SetWorldTransform(RestFrame);
        auto* ReturnCameraBlock=Box(Eye,FVector(6));D->ApplyPresentation();D->ApplyPresentation(true);
        Check(TEXT("blocked camera correction preserves mount and bonus"),D->IsDeployed()
            &&FMath::IsNearlyEqual(D->RecoilMultiplier(),.34f,1.e-5f)&&D->AppliedCameraOffset.IsNearlyZero());
        ReturnCameraBlock->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Report->SetNumberField(TEXT("mounted_recoil"),D->RecoilMultiplier());Report->SetNumberField(TEXT("mounted_weight"),D->HandlingBlend());
        Report->SetNumberField(TEXT("world_time"),World->GetTimeSeconds());Report->SetBoolField(TEXT("is_local"),C->IsLocallyControlled());
        D->bRequested=false;D->NetDeployment.bActive=false;
        // Live UE5 evaluation of FM24BipodBoltStabilizeNode on SK_M24_MotionV9 + A_M24_fire.
        {
            auto* IdleSeq=LoadObject<UAnimSequence>(nullptr,*M24WeaponAssets::AnimationPath(TEXT("idle")));
            auto* FireSeq=LoadObject<UAnimSequence>(nullptr,*M24WeaponAssets::AnimationPath(TEXT("fire")));
            auto* SupportGrip=LoadObject<UWeaponGripProfile>(nullptr,M24WeaponAssets::SupportGripProfile);
            C->AKMViewmodel->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
            C->AKMViewmodel->SetAnimInstanceClass(UFPSGunplayAnimInstance::StaticClass());
            if(!C->AKMViewmodel->IsRegistered())C->AKMViewmodel->RegisterComponent();
            C->AKMViewmodel->InitAnim(true);
            auto* LiveAnim=Cast<UFPSGunplayAnimInstance>(C->AKMViewmodel->GetAnimInstance());
            Check(TEXT("live M24 gunplay anim instance initialized"),IdleSeq&&FireSeq&&LiveAnim);
            if(IdleSeq&&FireSeq&&LiveAnim)
            {
                const auto Sample=[&](float ActionAlpha,float ActionTime,float StabAlpha)
                {
                    LiveAnim->IdleClip=IdleSeq;LiveAnim->AimClip=IdleSeq;LiveAnim->ActionClip=FireSeq;
                    LiveAnim->GripProfile=SupportGrip;LiveAnim->ActionGripProfile=nullptr;
                    LiveAnim->BaseTime=0.f;LiveAnim->AimAlpha=1.f;
                    LiveAnim->ActionAlpha=ActionAlpha;LiveAnim->ActionTime=ActionTime;
                    LiveAnim->M24BipodBoltStabilizeAlpha=StabAlpha;LiveAnim->M24BipodBoltTime=ActionTime;
                    LiveAnim->BipodStabilizeMode=StabAlpha>0.f?static_cast<uint8>(EBipodStabilizeMode::M24Bolt):0;
                    LiveAnim->BipodHingeForwardCM=45.f;
                    C->AKMViewmodel->TickAnimation(1.f/60.f,false);
                    C->AKMViewmodel->RefreshBoneTransforms();
                };
                const auto BoneCS=[&](const TCHAR* Name){return C->AKMViewmodel->GetSocketTransform(Name,RTS_Component);};
                Sample(0.f,0.f,0.f);
                const FTransform RefGun=BoneCS(TEXT("WPN_root"));
                const double ArmScale=(BoneCS(TEXT("lowerarm_r")).GetTranslation()-BoneCS(TEXT("upperarm_r")).GetTranslation()).Size()>5.0?1.0:100.0;
                double MaxFreeCm=0.,MaxFreeDeg=0.,MaxStabCm=0.,MaxStabDeg=0.;
                double MaxBoltErrMm=0.,MaxHandRErrMm=0.,MaxHandLErrMm=0.,MaxArmLenErrMm=0.;
                for(const int32 Frame:{15,20,25,30,35,40,45,50})
                {
                    const float T=Frame/30.f;
                    Sample(1.f,T,0.f);
                    const FTransform FreeGun=BoneCS(TEXT("WPN_root"));
                    const FTransform FreeBolt=BoneCS(TEXT("WPN_BoltHandle"));
                    const FTransform FreeHandR=BoneCS(TEXT("hand_r"));
                    const FTransform FreeHandL=BoneCS(TEXT("hand_l"));
                    const double SrcUpperLen=(BoneCS(TEXT("lowerarm_r")).GetTranslation()-BoneCS(TEXT("upperarm_r")).GetTranslation()).Size();
                    const double SrcLowerLen=(FreeHandR.GetTranslation()-BoneCS(TEXT("lowerarm_r")).GetTranslation()).Size();
                    MaxFreeCm=FMath::Max(MaxFreeCm,(FreeGun.GetTranslation()-RefGun.GetTranslation()).Size()*ArmScale);
                    MaxFreeDeg=FMath::Max(MaxFreeDeg,FMath::RadiansToDegrees(FreeGun.GetRotation().AngularDistance(RefGun.GetRotation())));

                    Sample(1.f,T,1.f);
                    const FTransform StabGun=BoneCS(TEXT("WPN_root"));
                    const FTransform StabBolt=BoneCS(TEXT("WPN_BoltHandle"));
                    const FTransform StabHandR=BoneCS(TEXT("hand_r"));
                    const FTransform StabHandL=BoneCS(TEXT("hand_l"));
                    const double StabUpperLen=(BoneCS(TEXT("lowerarm_r")).GetTranslation()-BoneCS(TEXT("upperarm_r")).GetTranslation()).Size();
                    const double StabLowerLen=(StabHandR.GetTranslation()-BoneCS(TEXT("lowerarm_r")).GetTranslation()).Size();
                    MaxStabCm=FMath::Max(MaxStabCm,(StabGun.GetTranslation()-RefGun.GetTranslation()).Size()*ArmScale);
                    MaxStabDeg=FMath::Max(MaxStabDeg,FMath::RadiansToDegrees(StabGun.GetRotation().AngularDistance(RefGun.GetRotation())));
                    const FTransform FreeBoltRel=FreeBolt.GetRelativeTransform(FreeGun);
                    const FTransform StabBoltRel=StabBolt.GetRelativeTransform(StabGun);
                    MaxBoltErrMm=FMath::Max(MaxBoltErrMm,(StabBoltRel.GetTranslation()-FreeBoltRel.GetTranslation()).Size()*ArmScale*10.);
                    const FTransform FreeHRRel=FreeHandR.GetRelativeTransform(FreeBolt);
                    const FTransform StabHRRel=StabHandR.GetRelativeTransform(StabBolt);
                    MaxHandRErrMm=FMath::Max(MaxHandRErrMm,(StabHRRel.GetTranslation()-FreeHRRel.GetTranslation()).Size()*ArmScale*10.);
                    const FTransform FreeHLRel=FreeHandL.GetRelativeTransform(FreeGun);
                    const FTransform StabHLRel=StabHandL.GetRelativeTransform(StabGun);
                    MaxHandLErrMm=FMath::Max(MaxHandLErrMm,(StabHLRel.GetTranslation()-FreeHLRel.GetTranslation()).Size()*ArmScale*10.);
                    MaxArmLenErrMm=FMath::Max(MaxArmLenErrMm,FMath::Max(FMath::Abs(StabUpperLen-SrcUpperLen),FMath::Abs(StabLowerLen-SrcLowerLen))*ArmScale*10.);
                }
                auto LiveJson=MakeShared<FJsonObject>();
                LiveJson->SetNumberField(TEXT("arm_scale"),ArmScale);
                LiveJson->SetNumberField(TEXT("free_max_gun_cm"),MaxFreeCm);
                LiveJson->SetNumberField(TEXT("free_max_gun_deg"),MaxFreeDeg);
                LiveJson->SetNumberField(TEXT("stab_max_gun_cm"),MaxStabCm);
                LiveJson->SetNumberField(TEXT("stab_max_gun_deg"),MaxStabDeg);
                LiveJson->SetNumberField(TEXT("max_bolt_rel_err_mm"),MaxBoltErrMm);
                LiveJson->SetNumberField(TEXT("max_hand_r_bolt_err_mm"),MaxHandRErrMm);
                LiveJson->SetNumberField(TEXT("max_hand_l_gun_err_mm"),MaxHandLErrMm);
                LiveJson->SetNumberField(TEXT("max_arm_len_err_mm"),MaxArmLenErrMm);
                Report->SetObjectField(TEXT("bolt_stabilize_live"),LiveJson);
                Check(TEXT("freehand M24 bolt cycle moves rifle strongly"),MaxFreeCm>4.&&MaxFreeDeg>8.);
                Check(TEXT("stabilized M24 bolt cycle keeps rifle and optic steady with subtle tremor"),MaxStabCm>0.02&&MaxStabCm<0.55&&MaxStabDeg>0.05&&MaxStabDeg<1.0);
                Check(TEXT("stabilized M24 preserves bolt animation in gun space"),MaxBoltErrMm<0.05);
                Check(TEXT("stabilized M24 preserves right-hand bolt contact"),MaxHandRErrMm<0.10);
                Check(TEXT("stabilized M24 preserves left-hand forend contact"),MaxHandLErrMm<0.10);
                Check(TEXT("stabilized M24 preserves exact arm bone lengths"),MaxArmLenErrMm<0.10);
            }
            // Mounted reload state machine checks (stay deployed while holding aim; dismount on aim release).
            {
                D->bRequested=true;D->Blend=1.f;D->Bipod=P;D->Support=Support;D->PawnAnchor=C->GetActorLocation();
                D->NetDeployment.bActive=true;D->NetDeployment.Sequence=D->LocalSequence;D->NetDeployment.WeaponInstance=C->ActiveInventoryWeapon;D->NetDeployment.StartedAt=-3.;
                D->ConfirmedDeployment=D->NetDeployment;
                C->bAimHeld=true;C->bIsAiming=false;C->WeaponState=EAKMWeaponState::ReloadingEmpty;C->WeaponStateDuration=3.f;C->WeaponStateElapsed=1.f;C->ReloadResumeElapsed=0.f;
                Check(TEXT("deployed bipod does not defer or cancel reload"),!D->DeferReload()&&D->bRequested&&D->IsDeployed());
                Check(TEXT("deployed bipod keeps mount during reload while aim held"),D->KeepsMountDuringReload()&&D->Eligible(true)&&D->MountedReloadWeight()>.999f&&D->MountedReloadFramingWeight()>.999f);
                D->Advance(1.f/60.f);D->ApplyPresentation();D->ApplyPresentation(true);
                Check(TEXT("Advance and ApplyPresentation preserve deployed mount through reload"),D->bRequested&&D->IsDeployed()&&D->BlocksMovement());
                // Unified QJB-201 quick-deploy does not block reload with hand unfolding.
                C->WeaponState=EAKMWeaponState::Idle;C->bIsAiming=true;D->Blend=.5f;
                Check(TEXT("unified legs-down bipod does not defer reload"),!D->DeferReload());
                // Releasing aim mid-mounted-reload dismounts cleanly.
                D->Blend=1.f;C->WeaponState=EAKMWeaponState::Reloading;C->bIsAiming=false;C->bAimHeld=false;
                Check(TEXT("releasing aim during reload ends mounted hold"),!D->KeepsMountDuringReload());
                D->Advance(1.f/60.f);
                Check(TEXT("Advance releases mount once aim is released mid-reload"),!D->bRequested);
                C->WeaponState=EAKMWeaponState::Idle;C->bIsAiming=C->bAimHeld=true;D->Blend=0.f;D->bRequested=false;D->NetDeployment.bActive=false;D->RestoreCameraOffset();
            }
            // Live UE5 AnimNode evaluation across ALL 4 bipod weapons x ALL 14 tactical/empty reload clips.
            {
                struct FReloadAuditCase
                {
                    const TCHAR* Name;
                    const TCHAR* MeshPath;
                    const TCHAR* IdlePath;
                    const TCHAR* ClipPath;
                    EBipodStabilizeMode Mode;
                    float HingeFwdCM;
                    double MaxAllowedStabDeg;
                };
                const FReloadAuditCase ReloadCases[]={
                    {TEXT("M24_reload"),M24WeaponAssets::MeshPath,TEXT("/Game/Weapons/M24/Hold20261027/Animations/A_M24_idle"),TEXT("/Game/Weapons/M24/MotionMagazine20261027/Animations/A_M24_reload"),EBipodStabilizeMode::M24Reload,45.f,4.5},
                    {TEXT("M24_reload_empty"),M24WeaponAssets::MeshPath,TEXT("/Game/Weapons/M24/Hold20261027/Animations/A_M24_idle"),TEXT("/Game/Weapons/M24/MotionMagazine20261027/Animations/A_M24_reload_empty"),EBipodStabilizeMode::M24ReloadEmpty,45.f,4.5},
                    {TEXT("PKM_reload"),PKMLowpolyWeaponAssets::MeshPath,TEXT("/Game/Weapons/PKMLowpoly20260922/Animations/A_PKM_idle"),TEXT("/Game/Weapons/PKMLowpoly20260922/Animations/A_PKM_reload"),EBipodStabilizeMode::PKMReload,55.f,5.0},
                    {TEXT("PKM_reload_empty"),PKMLowpolyWeaponAssets::MeshPath,TEXT("/Game/Weapons/PKMLowpoly20260922/Animations/A_PKM_idle"),TEXT("/Game/Weapons/PKMLowpoly20260922/Animations/A_PKM_reload_empty"),EBipodStabilizeMode::PKMReloadEmpty,55.f,5.0},
                    {TEXT("M249_box_reload"),M249WeaponAssets::MeshPath,TEXT("/Game/Weapons/M249/Animations/A_M249_idle"),TEXT("/Game/Weapons/M249/Animations/A_M249_reload"),EBipodStabilizeMode::M249BoxReload,42.1f,5.0},
                    {TEXT("M249_box_reload_empty"),M249WeaponAssets::MeshPath,TEXT("/Game/Weapons/M249/Animations/A_M249_idle"),TEXT("/Game/Weapons/M249/Animations/A_M249_reload_empty"),EBipodStabilizeMode::M249BoxReloadEmpty,42.1f,5.0},
                    {TEXT("M249_side_reload"),M249WeaponAssets::MeshPath,TEXT("/Game/Weapons/M249/Animations/A_M249_idle"),TEXT("/Game/Weapons/M249/SideMagazine20261108/Animations/A_M249_side_reload"),EBipodStabilizeMode::M249SideReload,42.1f,3.0},
                    {TEXT("M249_side_reload_empty"),M249WeaponAssets::MeshPath,TEXT("/Game/Weapons/M249/Animations/A_M249_idle"),TEXT("/Game/Weapons/M249/SideMagazine20261108/Animations/A_M249_side_reload_empty"),EBipodStabilizeMode::M249SideReloadEmpty,42.1f,3.0},
                    {TEXT("LMG201_mag_reload"),LMG201WeaponAssets::MeshPath,TEXT("/Game/Weapons/LMG201/BeltFeed08/Animations/A_LMG201_idle"),TEXT("/Game/Weapons/LMG201/Magazine24/Animations/base/A_LMG201_base_reload"),EBipodStabilizeMode::LMG201MagReload,46.5f,9.5},
                    {TEXT("LMG201_mag_reload_empty"),LMG201WeaponAssets::MeshPath,TEXT("/Game/Weapons/LMG201/BeltFeed08/Animations/A_LMG201_idle"),TEXT("/Game/Weapons/LMG201/Magazine24/Animations/base/A_LMG201_base_reload_empty"),EBipodStabilizeMode::LMG201MagReloadEmpty,46.5f,9.5},
                    {TEXT("LMG201_drum_reload"),LMG201WeaponAssets::MeshPath,TEXT("/Game/Weapons/LMG201/BeltFeed08/Animations/A_LMG201_idle"),TEXT("/Game/Weapons/LMG201/Drum46/Animations/base/A_LMG201_base_drum_reload"),EBipodStabilizeMode::LMG201MagReload,46.5f,9.5},
                    {TEXT("LMG201_drum_reload_empty"),LMG201WeaponAssets::MeshPath,TEXT("/Game/Weapons/LMG201/BeltFeed08/Animations/A_LMG201_idle"),TEXT("/Game/Weapons/LMG201/Drum46/Animations/base/A_LMG201_base_drum_reload_empty"),EBipodStabilizeMode::LMG201MagReloadEmpty,46.5f,9.5},
                    {TEXT("LMG201_cloth_reload"),LMG201WeaponAssets::MeshPath,TEXT("/Game/Weapons/LMG201/BeltFeed08/Animations/A_LMG201_idle"),TEXT("/Game/Weapons/LMG201/ClothReload44/Animations/base/A_LMG201_base_reload"),EBipodStabilizeMode::LMG201ClothReload,46.5f,3.0},
                    {TEXT("LMG201_cloth_reload_empty"),LMG201WeaponAssets::MeshPath,TEXT("/Game/Weapons/LMG201/BeltFeed08/Animations/A_LMG201_idle"),TEXT("/Game/Weapons/LMG201/ClothReload44/Animations/base/A_LMG201_base_reload_empty"),EBipodStabilizeMode::LMG201ClothReloadEmpty,46.5f,3.0},
                };
                auto ReloadLiveMap=MakeShared<FJsonObject>();
                USkeletalMesh* LoadedMesh=nullptr;
                auto* TestComp=NewObject<USkeletalMeshComponent>(C);
                C->AddInstanceComponent(TestComp);
                TestComp->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
                TestComp->SetAnimInstanceClass(UFPSGunplayAnimInstance::StaticClass());
                TestComp->RegisterComponent();
                for(const auto& Case:ReloadCases)
                {
                    auto* Mesh=LoadObject<USkeletalMesh>(nullptr,Case.MeshPath);
                    auto* Idle=LoadObject<UAnimSequence>(nullptr,Case.IdlePath);
                    auto* Clip=LoadObject<UAnimSequence>(nullptr,Case.ClipPath);
                    if(!Mesh||!Idle||!Clip){Check(*FString::Printf(TEXT("mounted reload assets loaded: %s"),Case.Name),false);continue;}
                    if(LoadedMesh!=Mesh){TestComp->SetSkeletalMesh(Mesh);TestComp->InitAnim(true);LoadedMesh=Mesh;}
                    auto* TestAnim=Cast<UFPSGunplayAnimInstance>(TestComp->GetAnimInstance());
                    if(!TestAnim){Check(*FString::Printf(TEXT("mounted reload anim ready: %s"),Case.Name),false);continue;}
                    const auto Eval=[&](float ActionAlpha,float T,float StabAlpha)
                    {
                        TestAnim->IdleClip=Idle;TestAnim->AimClip=Idle;TestAnim->ActionClip=Clip;
                        TestAnim->GripProfile=nullptr;TestAnim->ActionGripProfile=nullptr;
                        TestAnim->BaseTime=0.f;TestAnim->AimAlpha=0.f;
                        TestAnim->ActionAlpha=ActionAlpha;TestAnim->ActionTime=T;
                        TestAnim->M24BipodBoltStabilizeAlpha=StabAlpha;TestAnim->M24BipodBoltTime=T;
                        TestAnim->BipodStabilizeMode=StabAlpha>0.f?static_cast<uint8>(Case.Mode):0;
                        TestAnim->BipodHingeForwardCM=Case.HingeFwdCM;
                        TestComp->TickAnimation(1.f/60.f,false);
                        TestComp->RefreshBoneTransforms();
                    };
                    const auto BoneT=[&](const TCHAR* Name){return TestComp->GetSocketTransform(Name,RTS_Component);};
                    Eval(0.f,0.f,0.f);
                    const FTransform RefGun=BoneT(TEXT("WPN_root"));
                    const double UpperL=(BoneT(TEXT("lowerarm_l")).GetTranslation()-BoneT(TEXT("upperarm_l")).GetTranslation()).Size();
                    const double LowerL=(BoneT(TEXT("hand_l")).GetTranslation()-BoneT(TEXT("lowerarm_l")).GetTranslation()).Size();
                    const double UpperR=(BoneT(TEXT("lowerarm_r")).GetTranslation()-BoneT(TEXT("upperarm_r")).GetTranslation()).Size();
                    const double LowerR=(BoneT(TEXT("hand_r")).GetTranslation()-BoneT(TEXT("lowerarm_r")).GetTranslation()).Size();
                    const double ScaleCM=UpperR>5.0?1.0:100.0;
                    const FVector Fwd=(BoneT(TEXT("WPN_FrontSight")).GetTranslation()-BoneT(TEXT("WPN_RearSight")).GetTranslation()).GetSafeNormal();
                    const FVector HingeLocal=RefGun.GetRotation().UnrotateVector(Fwd*(Case.HingeFwdCM/ScaleCM));
                    const FVector RefHinge=RefGun.GetTranslation()+RefGun.GetRotation().RotateVector(HingeLocal);
                    const float Len=Clip->GetPlayLength();
                    const int32 Steps=24;
                    double FreeHingeCm=0.,StabHingeCm=0.,FreeDeg=0.,StabDeg=0.;
                    double HandLErrMm=0.,HandRErrMm=0.,ArmLenErrMm=0.,MaxReachL=0.,MaxReachR=0.,BoundaryErrMm=0.;
                    for(int32 I=0;I<=Steps;++I)
                    {
                        const float T=Len*I/Steps;
                        Eval(1.f,T,0.f);
                        const FTransform FreeGun=BoneT(TEXT("WPN_root"));
                        const FTransform FreeHL=BoneT(TEXT("hand_l"));
                        const FTransform FreeHR=BoneT(TEXT("hand_r"));
                        const FVector FreeHinge=FreeGun.GetTranslation()+FreeGun.GetRotation().RotateVector(HingeLocal);
                        FreeHingeCm=FMath::Max(FreeHingeCm,(FreeHinge-RefHinge).Size()*ScaleCM);
                        FreeDeg=FMath::Max(FreeDeg,FMath::RadiansToDegrees(FreeGun.GetRotation().AngularDistance(RefGun.GetRotation())));

                        Eval(1.f,T,1.f);
                        const FTransform StabGun=BoneT(TEXT("WPN_root"));
                        const FTransform StabHL=BoneT(TEXT("hand_l"));
                        const FTransform StabHR=BoneT(TEXT("hand_r"));
                        const FVector StabHinge=StabGun.GetTranslation()+StabGun.GetRotation().RotateVector(HingeLocal);
                        StabHingeCm=FMath::Max(StabHingeCm,(StabHinge-RefHinge).Size()*ScaleCM);
                        StabDeg=FMath::Max(StabDeg,FMath::RadiansToDegrees(StabGun.GetRotation().AngularDistance(RefGun.GetRotation())));
                        HandLErrMm=FMath::Max(HandLErrMm,(StabHL.GetRelativeTransform(StabGun).GetTranslation()-FreeHL.GetRelativeTransform(FreeGun).GetTranslation()).Size()*ScaleCM*10.);
                        HandRErrMm=FMath::Max(HandRErrMm,(StabHR.GetRelativeTransform(StabGun).GetTranslation()-FreeHR.GetRelativeTransform(FreeGun).GetTranslation()).Size()*ScaleCM*10.);
                        const double SLU=(BoneT(TEXT("lowerarm_l")).GetTranslation()-BoneT(TEXT("upperarm_l")).GetTranslation()).Size();
                        const double SLL=(StabHL.GetTranslation()-BoneT(TEXT("lowerarm_l")).GetTranslation()).Size();
                        const double SRU=(BoneT(TEXT("lowerarm_r")).GetTranslation()-BoneT(TEXT("upperarm_r")).GetTranslation()).Size();
                        const double SRL=(StabHR.GetTranslation()-BoneT(TEXT("lowerarm_r")).GetTranslation()).Size();
                        ArmLenErrMm=FMath::Max(ArmLenErrMm,FMath::Max(FMath::Max(FMath::Abs(SLU-UpperL),FMath::Abs(SLL-LowerL)),FMath::Max(FMath::Abs(SRU-UpperR),FMath::Abs(SRL-LowerR)))*ScaleCM*10.);
                        MaxReachL=FMath::Max(MaxReachL,(StabHL.GetTranslation()-BoneT(TEXT("upperarm_l")).GetTranslation()).Size()/(UpperL+LowerL));
                        MaxReachR=FMath::Max(MaxReachR,(StabHR.GetTranslation()-BoneT(TEXT("upperarm_r")).GetTranslation()).Size()/(UpperR+LowerR));
                        if(I==0||I==Steps)BoundaryErrMm=FMath::Max(BoundaryErrMm,(StabGun.GetTranslation()-RefGun.GetTranslation()).Size()*ScaleCM*10.);
                    }
                    auto Row=MakeShared<FJsonObject>();
                    Row->SetNumberField(TEXT("free_hinge_cm"),FreeHingeCm);
                    Row->SetNumberField(TEXT("stab_hinge_cm"),StabHingeCm);
                    Row->SetNumberField(TEXT("free_deg"),FreeDeg);
                    Row->SetNumberField(TEXT("stab_deg"),StabDeg);
                    Row->SetNumberField(TEXT("hand_l_err_mm"),HandLErrMm);
                    Row->SetNumberField(TEXT("hand_r_err_mm"),HandRErrMm);
                    Row->SetNumberField(TEXT("arm_len_err_mm"),ArmLenErrMm);
                    Row->SetNumberField(TEXT("max_reach_l"),MaxReachL);
                    Row->SetNumberField(TEXT("max_reach_r"),MaxReachR);
                    Row->SetNumberField(TEXT("boundary_err_mm"),BoundaryErrMm);
                    ReloadLiveMap->SetObjectField(Case.Name,Row);
                    Check(*FString::Printf(TEXT("mounted reload live pass: %s"),Case.Name),
                        StabHingeCm<2.5&&StabDeg<=Case.MaxAllowedStabDeg&&HandLErrMm<0.10&&HandRErrMm<0.10&&ArmLenErrMm<0.10&&MaxReachL<=0.996&&MaxReachR<=0.996&&BoundaryErrMm<0.05);
                }
                Report->SetObjectField(TEXT("mounted_reload_live"),ReloadLiveMap);
                TestComp->DestroyComponent();
            }
        }
        // Keep reload's inventory entry guard closed: this tests the actual queue
        // and transition without changing ammunition or starting profile writes.
        C->MagazineAmmo=C->MagazineCapacity=5;C->ReserveAmmo=0;
        for(const float Dt:{1.f/15,1.f/30,1.f/60,1.f/144,.4f})
        {
            D->Blend=.8f;D->Bipod=P;D->bRequested=false;D->PendingReloadWeapon=C->ActiveInventoryWeapon;
            float Elapsed=0;bool Premature=false;
            while(D->Blend>UE_SMALL_NUMBER&&Elapsed<4.f){D->Advance(Dt);Elapsed+=Dt;if(D->Blend>UE_SMALL_NUMBER&&D->PendingReloadWeapon.IsEmpty())Premature=true;}
            Check(*FString::Printf(TEXT("reload queue completes once, dt %.5f"),Dt),!Premature&&D->Blend==0&&D->PendingReloadWeapon.IsEmpty());
        }
        D->Blend=.5f;D->Bipod=P;D->bRequested=false;D->PendingReloadWeapon=C->ActiveInventoryWeapon;
        C->FireAnimation=NewObject<UAnimSequence>(C);C->ActiveActionAnimation=C->FireAnimation;C->LastShotWorldTime=World->GetTimeSeconds();C->ActionDuration=1.f;
        D->Advance(.4f);Check(TEXT("bolt holds folding and pending reload"),FMath::IsNearlyEqual(D->Blend,.5f)&&!D->PendingReloadWeapon.IsEmpty());
        C->ActiveActionAnimation=nullptr;D->Release(true);Check(TEXT("weapon change clears pending actions"),D->PendingReloadWeapon.IsEmpty()&&!D->bPendingReaim);
        D->Blend=.2f;D->Bipod=P;D->bRequested=false;C->bIsAiming=C->bAimHeld=true;D->bPendingReaim=false;
        D->Advance(1.f);Check(TEXT("support loss does not re-acquire while aim held"),!D->bRequested&&!D->bPendingReaim);
        // Exercise the real owner receipt/RepNotify paths without a socket or
        // player saves. Explicitly model independent RPC/property arrival order.
        FWeaponBipodNetState Accepted;Accepted.Sequence=10;Accepted.bActive=true;
        Accepted.WeaponInstance=C->ActiveInventoryWeapon;Accepted.StartedAt=-3.;
        Accepted.Anchor=Support.Anchor;Accepted.FeetA=Support.Feet[0];Accepted.FeetB=Support.Feet[1];
        D->LocalSequence=10;D->bRequested=true;D->Blend=1.f;D->Bipod=P;
        D->ClientDeploymentResult_Implementation(Accepted);
        Check(TEXT("owner RPC confirms exact weapon generation"),D->IsDeployed());
        D->NetDeployment=Accepted;D->NetDeployment.Sequence=9;D->NetDeployment.bActive=false;D->OnRep_Deployment();
        Check(TEXT("older replicated property preserves newer RPC bonus"),D->IsDeployed()&&D->ConfirmedDeployment.Sequence==10);
        auto Old=Accepted;Old.Sequence=9;Old.bActive=false;D->ClientDeploymentResult_Implementation(Old);
        Check(TEXT("older RPC cannot cancel a newer generation"),D->IsDeployed());
        D->NetDeployment=Accepted;D->NetDeployment.bActive=false;D->OnRep_Deployment();
        Check(TEXT("matching authority release clears mount and bonus"),!D->bRequested&&FMath::IsNearlyEqual(D->RecoilMultiplier(),1.f));
        D->ClientDeploymentResult_Implementation(Accepted);
        Check(TEXT("late acceptance cannot revive released generation"),!D->bRequested);
        D->LocalSequence=11;D->bRequested=true;D->Blend=1.f;D->ConfirmedDeployment=FWeaponBipodNetState();
        D->ClientDeploymentResult_Implementation(Accepted);
        Check(TEXT("previous acceptance cannot confirm a pending new mount"),D->BlocksFire()&&D->HandlingBlend()==0.f);
        Accepted.Sequence=11;Accepted.WeaponInstance=TEXT("previous_m24_instance");
        D->ClientDeploymentResult_Implementation(Accepted);
        Check(TEXT("receipt for a different M24 instance releases prediction"),!D->bRequested);
        D->NetDeployment=FWeaponBipodNetState();D->NetDeployment.Sequence=20;
        D->ServerDeploy_Implementation(21,TEXT("previous_m24_instance"),Support.Feet[0],Support.Feet[1],Support.Anchor,FRotator::ZeroRotator);
        Check(TEXT("authority rejects delayed request for previous M24 instance"),!D->NetDeployment.bActive&&D->NetDeployment.Sequence==21);
        D->ServerRelease_Implementation(20);Check(TEXT("stale cancellation does not rewind authority generation"),D->NetDeployment.Sequence==21);
        D->NetDeployment.Sequence=65535;D->ServerRelease_Implementation(0);
        Check(TEXT("authority cancellation handles sequence wrap"),D->NetDeployment.Sequence==0&&!D->NetDeployment.bActive);
        for(const FString& Definition:{FString(M24WeaponAssets::Definition),FString(PKMLowpolyWeaponAssets::Definition),FString(LMG201WeaponAssets::Definition),FString(M249WeaponAssets::Definition),FString(SVDWeaponAssets::Definition),FString(SVCHWeaponAssets::Definition)})
        {
            const FString Installed=Definition==M24WeaponAssets::Definition?UnifiedBipod201Assets::M24Id
                :Definition==PKMLowpolyWeaponAssets::Definition?UnifiedBipod201Assets::PKMId
                :Definition==M249WeaponAssets::Definition?UnifiedBipod201Assets::M249Id
                :Definition==LMG201WeaponAssets::Definition?UnifiedBipod201Assets::LMG201Id
                :Definition==SVDWeaponAssets::Definition?UnifiedBipod201Assets::SVDId:UnifiedBipod201Assets::SVCHId;
            Check(*FString::Printf(TEXT("authority recognizes installed bipod: %s"),*Definition),BipodPartInstalled(Definition,Installed));
            Check(*FString::Printf(TEXT("factory default has NO bipod: %s"),*Definition),!BipodPartInstalled(Definition,FString())&&!BipodPartInstalled(Definition,TEXT("false")));
            Check(*FString::Printf(TEXT("authority rejects removed bipod: %s"),*Definition),!BipodPartInstalled(Definition,TEXT("lmg201_no_bipod"))&&!BipodPartInstalled(Definition,TEXT("m249_no_bipod"))&&!BipodPartInstalled(Definition,TEXT("none")));
        }

        // --- Regression Suite: 2026-11-28 Four Playtest Fixes ---
        // 1. Bipod mounted reload ADS continuity (no re-ADS ramp on FinishWeaponAction).
        {
            D->Release(true);
            C->ActiveInventoryWeaponDefinition=M24WeaponAssets::Definition;
            C->ActiveInventoryWeapon=TEXT("isolated_m24");
            C->AKMViewmodel->SetSkeletalMesh(LoadObject<USkeletalMesh>(nullptr,M24WeaponAssets::MeshPath));
            PKMLowpolyWeaponAssets::ConfigureBipod(C,C->AKMViewmodel,true);
            auto* M24Pod=Cast<UPKMBipodComponent>(PKMLowpolyWeaponAssets::FindBipod(C));
            D->bRequested=true;D->Blend=1.f;D->Bipod=M24Pod;D->Support=Support;D->PawnAnchor=C->GetActorLocation();
            D->NetDeployment.bActive=true;D->NetDeployment.Sequence=D->LocalSequence;D->NetDeployment.WeaponInstance=C->ActiveInventoryWeapon;D->NetDeployment.StartedAt=-3.;
            D->ConfirmedDeployment=D->NetDeployment;
            C->bInventoryWeaponReady=true;C->bAimHeld=true;C->bIsAiming=false;
            C->ADSProgress=C->ADSStartProgress=1.f;C->ADSStartedAt=World->GetTimeSeconds();
            C->WeaponState=EAKMWeaponState::ReloadingEmpty;C->WeaponStateDuration=3.f;C->WeaponStateElapsed=1.f;C->ReloadResumeElapsed=0.f;
            C->UpdateCamera(1.f/60.f);
            const float MidCamADS=C->CameraADSFactor,MidWpnADS=C->WeaponADSFactor;
            Check(TEXT("bug1: mounted reload keeps weapon ADS anchor at 1.0 mid-reload"),MidWpnADS>.999f&&MidCamADS>.50f&&MidCamADS<.60f);
            C->WeaponStateElapsed=2.999f;
            C->UpdateCamera(1.f/60.f);
            const float TailCamADS=C->CameraADSFactor,TailWpnADS=C->WeaponADSFactor;
            Check(TEXT("bug1: mounted reload camera zoom returns to 1.0 over OutWindow before finish"),TailCamADS>.999f&&TailWpnADS>.999f&&C->ADSProgress>.999f);
            C->FinishWeaponAction();
            Check(TEXT("bug1: FinishWeaponAction continues deployed ADS with zero re-ADS ramp"),
                C->WeaponState==EAKMWeaponState::Idle&&C->bIsAiming&&C->ADSProgress>.999f
                &&C->CameraADSFactor>.999f&&C->WeaponADSFactor>.999f&&D->IsDeployed());
            // Releasing RMB at finish exits ADS and dismounts cleanly.
            C->WeaponState=EAKMWeaponState::Reloading;C->bIsAiming=false;C->bAimHeld=false;
            C->FinishWeaponAction();
            Check(TEXT("bug1: FinishWeaponAction with RMB released exits ADS and releases bipod"),!C->bIsAiming&&!D->bRequested);
            auto Bug1Json=MakeShared<FJsonObject>();
            Bug1Json->SetNumberField(TEXT("mid_cam_ads"),MidCamADS);
            Bug1Json->SetNumberField(TEXT("mid_wpn_ads"),MidWpnADS);
            Bug1Json->SetNumberField(TEXT("tail_cam_ads"),TailCamADS);
            Bug1Json->SetNumberField(TEXT("tail_wpn_ads"),TailWpnADS);
            Report->SetObjectField(TEXT("bug1_mounted_reload_ads"),Bug1Json);
            D->Release(true);
        }

        // 2. LMG201 & M249 multi-ammo tap-R (bReloadInputHeld without AmmoWheel) preserves bipod.
        {
            const TCHAR* MultiAmmoDefs[]={LMG201WeaponAssets::Definition,M249WeaponAssets::Definition};
            const TCHAR* MultiAmmoMeshes[]={LMG201WeaponAssets::MeshPath,M249WeaponAssets::MeshPath};
            bool AllPreserved=true;
            for(int32 MIdx=0;MIdx<2;++MIdx)
            {
                D->Release(true);
                C->ActiveInventoryWeaponDefinition=MultiAmmoDefs[MIdx];
                C->ActiveInventoryWeapon=FString::Printf(TEXT("isolated_multi_%d"),MIdx);
                C->AKMViewmodel->SetSkeletalMesh(LoadObject<USkeletalMesh>(nullptr,MultiAmmoMeshes[MIdx]));
                PKMLowpolyWeaponAssets::ConfigureBipod(C,C->AKMViewmodel,true);
                auto* Pod=Cast<UPKMBipodComponent>(PKMLowpolyWeaponAssets::FindBipod(C));
                D->bRequested=true;D->Blend=1.f;D->Bipod=Pod;D->Support=Support;D->PawnAnchor=C->GetActorLocation();
                D->NetDeployment.bActive=true;D->NetDeployment.Sequence=D->LocalSequence;D->NetDeployment.WeaponInstance=C->ActiveInventoryWeapon;D->NetDeployment.StartedAt=-3.;
                D->ConfirmedDeployment=D->NetDeployment;
                C->WeaponState=EAKMWeaponState::Idle;C->bAimHeld=true;C->bIsAiming=true;
                C->bReloadInputHeld=true;
                const bool TapEligible=D->Eligible(false)&&D->Eligible(true)&&C->IsChoosingAmmo()&&!C->IsAmmoWheelOpen();
                D->Advance(1.f/60.f);
                const bool StayedDeployed=D->bRequested&&D->IsDeployed();
                C->bReloadInputHeld=false;
                AllPreserved&=TapEligible&&StayedDeployed;
                Check(*FString::Printf(TEXT("bug2: tap-R preserves deployed bipod on %s"),MultiAmmoDefs[MIdx]),TapEligible&&StayedDeployed);
            }
            Report->SetBoolField(TEXT("bug2_multi_ammo_tap_r_preserved"),AllPreserved);
            D->Release(true);
        }

        // 3. LMG201 cloth-box: preloaded sound cache, guarded ShowMaterialSection, 1P ray-tracing off.
        {
            C->ActiveInventoryWeaponDefinition=LMG201WeaponAssets::Definition;
            C->AKMViewmodel->SetSkeletalMesh(LoadObject<USkeletalMesh>(nullptr,LMG201WeaponAssets::MeshPath));
            const bool ViewmodelRTOff=!C->AKMViewmodel->bVisibleInRayTracing
                &&!C->AKMViewmodel->bAffectDynamicIndirectLighting
                &&!C->AKMViewmodel->bAffectDistanceFieldLighting;
            Check(TEXT("bug3: 1P AKMViewmodel disables ray tracing / GI / DF"),ViewmodelRTOff);
            C->PreloadedMechanicalSounds.Reset();
            int32 CachedCount=0;
            for(const TCHAR* Contact:{TEXT("CoverOpen"),TEXT("BoxOut"),TEXT("BoxInsert"),TEXT("BeltSeat"),TEXT("CoverClose"),TEXT("BeltLift")})
            {
                const FString Path=PKMLowpolyWeaponAssets::ReloadSoundPath(Contact);
                if(C->GetCachedMechanicalSound(Path))++CachedCount;
            }
            Check(TEXT("bug3: LMG201 cloth-box & bipod audio contacts cached strongly"),CachedCount==6&&C->PreloadedMechanicalSounds.Num()==6);
            int32 VisState=INDEX_NONE;
            LMG201WeaponAssets::SetMagazineSections(C->AKMViewmodel,VisState,true,false,false,0.f,100,false);
            bool ClothSectionsCorrect=true;int32 HighClothCount=0;
            if(const auto* Asset=C->AKMViewmodel->GetSkeletalMeshAsset())
                if(const auto* Render=Asset->GetResourceForRendering())
                    for(int32 S=0;S<Render->LODRenderData[0].RenderSections.Num();++S)
                    {
                        const int32 M=Render->LODRenderData[0].RenderSections[S].MaterialIndex;
                        const FString SlotName=Asset->GetMaterials()[M].MaterialSlotName.ToString();
                        const bool Shown=C->AKMViewmodel->IsMaterialSectionShown(M,0);
                        if(SlotName.StartsWith(TEXT("M_LMG201_Feed__"))||SlotName.StartsWith(TEXT("M_LMG201_Magazine")))ClothSectionsCorrect&=!Shown;
                        else if(SlotName.StartsWith(TEXT("M_LMG201_Cloth33__NewBox"))||SlotName.StartsWith(TEXT("M_LMG201_Cloth33__NewBelt"))){ClothSectionsCorrect&=!Shown;if(M>=32)++HighClothCount;}
                        else if(SlotName.StartsWith(TEXT("M_LMG201_Cloth33__OldBox"))||SlotName.StartsWith(TEXT("M_LMG201_Cloth33__OldBelt"))){ClothSectionsCorrect&=Shown;if(M>=32)++HighClothCount;}
                    }
            Check(TEXT("bug3: LMG201 cloth-box idle hides Feed/Magazine/NewBox/NewBelt and keeps OldBox/OldBelt"),ClothSectionsCorrect&&HighClothCount>0);
            auto Bug3Json=MakeShared<FJsonObject>();
            Bug3Json->SetBoolField(TEXT("viewmodel_rt_off"),ViewmodelRTOff);
            Bug3Json->SetNumberField(TEXT("cached_cloth_contacts"),CachedCount);
            Bug3Json->SetNumberField(TEXT("high_index_cloth_sections"),HighClothCount);
            Report->SetObjectField(TEXT("bug3_lmg201_cloth_perf"),Bug3Json);
        }

        // 4. PKM ADS laser alignment across Hip->ADS raise and near-emitter cover parallax guard.
        {
            C->ActiveInventoryWeaponDefinition=PKMLowpolyWeaponAssets::Definition;
            C->ActiveInventoryWeapon=TEXT("isolated_pkm");
            C->bInventoryWeaponReady=true;C->bUsingM4Infima=true;C->WeaponState=EAKMWeaponState::Idle;
            C->AKMViewmodel->SetSkeletalMesh(LoadObject<USkeletalMesh>(nullptr,PKMLowpolyWeaponAssets::MeshPath));
            auto* PKMIdle=LoadObject<UAnimSequence>(nullptr,*PKMLowpolyWeaponAssets::AnimationPath(TEXT("idle")));
            auto* PKMAim=LoadObject<UAnimSequence>(nullptr,*PKMLowpolyWeaponAssets::AnimationPath(TEXT("aim")));
            C->IdleAnimation=PKMIdle;C->AimAnimation=PKMAim;
            C->HipViewmodelLocation=FVector(9.f,9.f,-11.f);C->ADSRearEyeDistance=20.f;
            C->AKMViewmodel->SetAnimInstanceClass(UFPSGunplayAnimInstance::StaticClass());
            C->AKMViewmodel->InitAnim(true);
            C->GunplayAnimation=Cast<UFPSGunplayAnimInstance>(C->AKMViewmodel->GetAnimInstance());
            if(C->GunplayAnimation){C->GunplayAnimation->IdleClip=PKMIdle;C->GunplayAnimation->AimClip=PKMAim;C->GunplayAnimation->ActionClip=nullptr;C->GunplayAnimation->ActionAlpha=0.f;}
            PKMAttachments::ConfigureRail(C,C->AKMViewmodel,true);
            C->SetGunsmithOpticVariant(TEXT("panoramic_red_dot"));
            C->SetGunsmithTactical(TEXT("laser"),TEXT("blessed_laser"));
            C->bSightCalibrated=false;C->UpdateADSPose();
            PC->SetControlRotation(FRotator::ZeroRotator);
            C->FirstPersonCamera->SetWorldLocationAndRotation(Eye,FRotator::ZeroRotator);
            const FVector CamFwd=C->FirstPersonCamera->GetForwardVector();
            const FQuat BaseRot=C->GetViewmodelBaseRotation().Quaternion();
            double OldWhipDeg=0.,MaxNewRaiseDeg=0.;
            for(const float Factor:{0.f,.02f,.25f,.50f,.85f,.92f,.95f,.98f,1.f})
            {
                C->bIsAiming=true;C->WeaponADSFactor=Factor;C->CameraADSFactor=Factor;
                if(C->GunplayAnimation)C->GunplayAnimation->AimAlpha=Factor;
                C->AKMViewmodel->SetRelativeLocation(FMath::Lerp(C->HipViewmodelLocation,C->CalibratedADSLocation,Factor));
                C->AKMViewmodel->SetRelativeRotation(FQuat::Slerp(BaseRot,C->CalibratedADSRotation,Factor));
                C->AKMViewmodel->TickAnimation(1.f/60.f,false);
                C->AKMViewmodel->RefreshBoneTransforms();
                C->AKMViewmodel->UpdateChildTransforms();
                const FVector NewDir=C->ComputeLaserAimDirection();
                const double NewDeg=FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct(CamFwd,NewDir),-1.,1.)));
                MaxNewRaiseDeg=FMath::Max(MaxNewRaiseDeg,NewDeg);
                if(FMath::IsNearlyEqual(Factor,.02f))
                {
                    const FVector OldDir=C->ComputeWeaponAimDirection();
                    OldWhipDeg=FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct(CamFwd,OldDir),-1.,1.)));
                }
            }
            // Verify iron sights, holographic and LPVO scope on PKM also stay aligned through ADS raise.
            double MaxOtherOpticDeg=0.;
            for(const TCHAR* Opt:{TEXT(""),TEXT("holographic"),TEXT("lpvo_1_6x")})
            {
                C->SetGunsmithOpticVariant(Opt);
                C->bSightCalibrated=false;C->UpdateADSPose();
                for(const float Factor:{0.f,.02f,.50f,.95f,1.f})
                {
                    C->bIsAiming=true;C->WeaponADSFactor=Factor;C->CameraADSFactor=Factor;
                    C->AKMViewmodel->SetRelativeLocation(FMath::Lerp(C->HipViewmodelLocation,C->CalibratedADSLocation,Factor));
                    C->AKMViewmodel->SetRelativeRotation(FQuat::Slerp(BaseRot,C->CalibratedADSRotation,Factor));
                    C->AKMViewmodel->TickAnimation(1.f/60.f,false);
                    C->AKMViewmodel->RefreshBoneTransforms();
                    C->AKMViewmodel->UpdateChildTransforms();
                    const FVector NewDir=C->ComputeLaserAimDirection();
                    MaxOtherOpticDeg=FMath::Max(MaxOtherOpticDeg,FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct(CamFwd,NewDir),-1.,1.))));
                }
            }
            C->SetGunsmithOpticVariant(TEXT("panoramic_red_dot"));
            C->bSightCalibrated=false;C->UpdateADSPose();
            Check(TEXT("bug4: PKM ADS entry no longer whips 28 deg off-center"),OldWhipDeg>15.&&MaxNewRaiseDeg<1.0&&MaxOtherOpticDeg<1.0);
            // Full ADS live TickComponent checks: 5 m convergence (primary + secondary) & near-emitter cover guard.
            double FarErrCm=999.,SecFarErrCm=999.,NearBendDeg=999.;
            if(C->TacticalDevice)
            {
                C->WeaponADSFactor=C->CameraADSFactor=1.f;C->bIsAiming=true;C->NearWallAlpha=0.f;C->SprintPoseFactor=0.f;
                C->AKMViewmodel->SetRelativeLocation(C->CalibratedADSLocation);
                C->AKMViewmodel->SetRelativeRotation(C->CalibratedADSRotation);
                C->AKMViewmodel->TickAnimation(1.f/60.f,false);
                C->AKMViewmodel->RefreshBoneTransforms();
                C->AKMViewmodel->UpdateChildTransforms();
                // 5 m target wall: primary and secondary lasers converge precisely onto sightline.
                auto* FarWall=Box(Eye+CamFwd*505.f,FVector(5.f,200.f,200.f));
                for(int32 T=0;T<12;++T)
                {
                    C->TacticalDevice->TickComponent(1.f/60.f,LEVELTICK_All,nullptr);
                    if(C->SecondaryTacticalDevice)C->SecondaryTacticalDevice->TickComponent(1.f/60.f,LEVELTICK_All,nullptr);
                }
                FFPSBodyLaserSample FarSample,SecSample;
                if(C->TacticalDevice->ReadLaserSample(FarSample))
                    FarErrCm=FMath::PointDistToLine(FarSample.End,CamFwd,Eye);
                if(C->SecondaryTacticalDevice&&C->SecondaryTacticalDevice->ReadLaserSample(SecSample))
                    SecFarErrCm=FMath::PointDistToLine(SecSample.End,CamFwd,Eye);
                FarWall->SetCollisionEnabled(ECollisionEnabled::NoCollision);
                // Near-emitter cover lip at +62 cm (just ~3 cm past PKM's +58.8 cm emitter): must not bend across optic.
                auto* NearLip=Box(Eye+CamFwd*67.f,FVector(5.f,200.f,200.f));
                C->TacticalDevice->TickComponent(1.f/60.f,LEVELTICK_All,nullptr);
                FFPSBodyLaserSample NearSample;
                if(C->TacticalDevice->ReadLaserSample(NearSample))
                {
                    FVector EmitterPos=Eye+FVector(58.75,-4.72,-11.09);
                    TArray<USceneComponent*> Kids;C->AKMViewmodel->GetChildrenComponents(true,Kids);
                    for(auto* Kid:Kids)if(auto* SM=Cast<UStaticMeshComponent>(Kid);SM&&SM->IsVisible()&&SM->DoesSocketExist(TEXT("Emitter")))
                    {EmitterPos=SM->GetSocketLocation(TEXT("Emitter"));break;}
                    const FVector RayDir=(NearSample.End-EmitterPos).GetSafeNormal();
                    NearBendDeg=FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct(CamFwd,RayDir),-1.,1.)));
                }
                NearLip->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            }
            Check(TEXT("bug4: PKM full-ADS 5m primary & secondary lasers converge onto reticle (< 1 cm)"),FarErrCm<1.0&&SecFarErrCm<1.0);
            Check(TEXT("bug4: PKM full-ADS near-cover laser stays parallel to barrel (< 3 deg)"),NearBendDeg<3.0);
            auto Bug4Json=MakeShared<FJsonObject>();
            Bug4Json->SetNumberField(TEXT("old_ads_entry_whip_deg"),OldWhipDeg);
            Bug4Json->SetNumberField(TEXT("max_new_ads_raise_deg"),MaxNewRaiseDeg);
            Bug4Json->SetNumberField(TEXT("max_other_optics_raise_deg"),MaxOtherOpticDeg);
            Bug4Json->SetNumberField(TEXT("far_5m_reticle_err_cm"),FarErrCm);
            Bug4Json->SetNumberField(TEXT("secondary_5m_reticle_err_cm"),SecFarErrCm);
            Bug4Json->SetNumberField(TEXT("near_cover_bend_deg"),NearBendDeg);
            Report->SetObjectField(TEXT("bug4_pkm_ads_laser"),Bug4Json);
            C->SetGunsmithTactical(FString(),FString());
            C->SetGunsmithOpticVariant(FString());
        }
        // Unified QJB-201 Standard Bipod Deployment Animation (all 6 weapons), Dual-DOF Damping/Jitter Physics & S12K 5-Muzzle Check.
        {
            struct FBipodAnimSpec { const TCHAR* Name; FString InPath; FString OutPath; };
            const FBipodAnimSpec Specs[] = {
                { TEXT("LMG201"), LMG201MW19Assets::AnimationPath(TEXT("bipod_in")), LMG201MW19Assets::AnimationPath(TEXT("bipod_out")) },
                { TEXT("PKM"),    PKMMW19Assets::AnimationPath(TEXT("bipod_in")),    PKMMW19Assets::AnimationPath(TEXT("bipod_out"))    },
                { TEXT("M249"),   M249MW19Assets::AnimationPath(TEXT("bipod_in")),   M249MW19Assets::AnimationPath(TEXT("bipod_out"))   },
                { TEXT("M24"),    M24MW19Assets::AnimationPath(TEXT("bipod_in")),    M24MW19Assets::AnimationPath(TEXT("bipod_out"))    },
                { TEXT("SVD"),    SVDMW19Assets::AnimationPath(TEXT("bipod_in")),    SVDMW19Assets::AnimationPath(TEXT("bipod_out"))    },
                { TEXT("SVCh"),   SVCHMW19Assets::AnimationPath(TEXT("bipod_in")),   SVCHMW19Assets::AnimationPath(TEXT("bipod_out"))   },
            };
            bool bAll6Loaded = true;
            for (const auto& S : Specs)
            {
                auto* InSeq  = LoadObject<UAnimSequence>(nullptr, *S.InPath);
                auto* OutSeq = LoadObject<UAnimSequence>(nullptr, *S.OutPath);
                const bool bOk = InSeq && OutSeq && InSeq->GetPlayLength() > 0.5f && OutSeq->GetPlayLength() > 0.4f;
                if (!bOk) bAll6Loaded = false;
                Check(*FString::Printf(TEXT("bipod201_anim: %s loads bipod_in & bipod_out"), S.Name), bOk);
            }
            // Verify ApplyHandPose preserves foregrip lock (bGripAction == bGripIdle) and smooth C2 ActionAlpha.
            C->BipodInAnimation  = LoadObject<UAnimSequence>(nullptr, *LMG201MW19Assets::AnimationPath(TEXT("bipod_in")));
            C->BipodOutAnimation = LoadObject<UAnimSequence>(nullptr, *LMG201MW19Assets::AnimationPath(TEXT("bipod_out")));
            C->AKMViewmodel->SetSkeletalMesh(LoadObject<USkeletalMesh>(nullptr, LMG201WeaponAssets::MeshPath));
            C->AKMViewmodel->InitAnim(true);
            C->WeaponState = EAKMWeaponState::Idle;
            D->bRequested = true; D->Blend = 0.50f;
            bool bHandPoseOk = false;
            if (auto* Anim = Cast<UFPSGunplayAnimInstance>(C->AKMViewmodel->GetAnimInstance()))
            {
                Anim->bGripIdle = true; Anim->bGripAction = false; Anim->ActionAlpha = 0.f; Anim->ActionClip = nullptr;
                D->ApplyHandPose(*Anim);
                bHandPoseOk = D->HasHandDeployment() && Anim->ActionClip == C->BipodInAnimation && Anim->ActionAlpha > 0.9f && Anim->bGripAction;
            }
            Check(TEXT("bipod201_anim: ApplyHandPose plays bipod_in with C2 alpha and foregrip lock"), bHandPoseOk && bAll6Loaded);
            D->bRequested = false; D->Blend = 0.f;

            // Verify Dual-DOF damping & physical jitter on UPKMBipodComponent across open legs-down carry, deploy, gunfire, landing & release.
            PKMLowpolyWeaponAssets::ConfigureBipod(C, C->AKMViewmodel, true, false);
            auto* BP = Cast<UPKMBipodComponent>(PKMLowpolyWeaponAssets::FindBipod(C));
            bool bOpenInitOk = false, bDeploySeatOk = false, bShotJitterOk = false, bLandClampOk = false, bReleaseOpenOk = false;
            if (BP)
            {
                BP->SetVisibility(true, true);
                C->AKMViewmodel->SetVisibility(true, true);
                bOpenInitOk = FMath::Abs(BP->GetLegPitchDegrees(0)) < 0.5f
                           && FMath::Abs(BP->GetLegSplayDegrees(0)) < 0.5f;
                // Step deploy 0 -> 1 over 0.48s + 0.30s settle (at 60 Hz)
                const float Dt = 1.f / 60.f;
                float MinPitchDuringDeploy = 999.f;
                for (int32 F = 0; F < 48; ++F)
                {
                    const float Ph = FMath::Clamp((F + 1) * Dt / UnifiedBipod201Assets::DeployDurationSeconds, 0.f, 1.f);
                    BP->SetDeploymentState(Ph, true, Ph >= 0.82f);
                    if (F == 23) BP->AddImpactImpulse(1.15f, false);
                    World->TimeSeconds += Dt;
                    BP->TickComponent(Dt, LEVELTICK_All, nullptr);
                    MinPitchDuringDeploy = FMath::Min(MinPitchDuringDeploy, BP->GetLegPitchDegrees(0));
                }
                bDeploySeatOk = FMath::IsFinite(BP->GetLegPitchDegrees(0))
                             && FMath::Abs(BP->GetLegPitchDegrees(0)) < 1.0f
                             && FMath::Abs(BP->GetLegSplayDegrees(0)) < 0.8f
                             && MinPitchDuringDeploy < -0.25f; // authentic under-damped cover-seat bounce!
                // Firing impulse when planted: excites asymmetric Leg A/B pitch & splay micro-shudder, then damps out.
                BP->AddShotImpulse(1.35f);
                float MaxShotPitch = 0.f, MaxShotSplay = 0.f, MaxAsym = 0.f;
                for (int32 F = 0; F < 30; ++F)
                {
                    World->TimeSeconds += Dt;
                    BP->TickComponent(Dt, LEVELTICK_All, nullptr);
                    MaxShotPitch = FMath::Max(MaxShotPitch, FMath::Abs(BP->GetLegPitchDegrees(0)));
                    MaxShotSplay = FMath::Max(MaxShotSplay, FMath::Abs(BP->GetLegSplayDegrees(0)));
                    MaxAsym = FMath::Max(MaxAsym, FMath::Abs(BP->GetLegPitchDegrees(0) - BP->GetLegPitchDegrees(1)));
                }
                const float PostShotDecay = FMath::Abs(BP->GetLegPitchDegrees(0));
                bShotJitterOk = MaxShotPitch > 0.4f && MaxShotPitch < 4.0f
                             && MaxShotSplay > 0.15f && MaxAsym > 0.03f
                             && PostShotDecay < MaxShotPitch * 0.35f;
                // Release 1 -> 0 over 0.32s + 0.35s settle back into open legs-down rest
                for (int32 F = 0; F < 42; ++F)
                {
                    const float Ph = FMath::Clamp(1.f - (F + 1) * Dt / UnifiedBipod201Assets::ReleaseDurationSeconds, 0.f, 1.f);
                    BP->SetDeploymentState(Ph, false, false);
                    if (F == 15) BP->AddImpactImpulse(0.85f, false);
                    World->TimeSeconds += Dt;
                    BP->TickComponent(Dt, LEVELTICK_All, nullptr);
                }
                bReleaseOpenOk = FMath::Abs(BP->GetLegPitchDegrees(0)) < 1.5f
                              && FMath::Abs(BP->GetLegSplayDegrees(0)) < 1.0f;
                // Carried jump-landing impulse: lively hanging swing strictly clamped within +/-7.5 deg mechanical stop.
                BP->AddImpactImpulse(1.4f, true);
                float MaxCarriedExcursion = 0.f;
                for (int32 F = 0; F < 24; ++F)
                {
                    World->TimeSeconds += Dt;
                    BP->TickComponent(Dt, LEVELTICK_All, nullptr);
                    MaxCarriedExcursion = FMath::Max(MaxCarriedExcursion, FMath::Abs(BP->GetLegPitchDegrees(0)));
                }
                bLandClampOk = MaxCarriedExcursion > 1.0f && MaxCarriedExcursion <= 7.55f;
            }
            Check(TEXT("bipod201_physics: carried initializes in original open legs-down posture (0 deg / 0 deg)"), bOpenInitOk);
            Check(TEXT("bipod201_physics: deploy seat injects damped cover-contact bounce & converges to legs-down"), bDeploySeatOk);
            Check(TEXT("bipod201_physics: firing injects asymmetric dual-DOF micro-shudder that decays cleanly"), bShotJitterOk);
            Check(TEXT("bipod201_physics: release settles cleanly back to open legs-down posture"), bReleaseOpenOk);
            Check(TEXT("bipod201_physics: carried landing swing stays within safe hanging stop band (+/-7.5 deg)"), bLandClampOk);

            // Verify S12K muzzle support strictly restricted to the 4 shotgun-exclusive muzzles only.
            const bool bS12KStrict = Saiga12KAttachments::SupportsMuzzle(TEXT("shotgun_choke"))
                && Saiga12KAttachments::SupportsMuzzle(TEXT("shotgun_birdcage_flash_hider"))
                && Saiga12KAttachments::SupportsMuzzle(TEXT("shotgun_suppressor"))
                && Saiga12KAttachments::SupportsMuzzle(TEXT("shotgun_duckbill"))
                && !Saiga12KAttachments::SupportsMuzzle(TEXT("brake"))
                && !Saiga12KAttachments::SupportsMuzzle(TEXT("titanium_brake"))
                && !Saiga12KAttachments::SupportsMuzzle(TEXT("true"))
                && !Saiga12KAttachments::SupportsMuzzle(TEXT("tactical_suppressor"))
                && !Saiga12KAttachments::SupportsMuzzle(TEXT("vex_30m_heavy"));
            Check(TEXT("s12k_muzzles: strictly 4 shotgun muzzles only, all general muzzles rejected"), bS12KStrict);
        }
        Report->SetNumberField(TEXT("failures"),Failed);Report->SetArrayField(TEXT("cases"),Cases);
        FString Text;FJsonSerializer::Serialize(Report,TJsonWriterFactory<>::Create(&Text));FFileHelper::SaveStringToFile(Text,*Args[0]);
        D->Release(true);World->DestroyWorld(false);UE_LOG(LogTemp,Display,TEXT("M24_BIPOD_NATIVE_REVIEW: %d failures"),Failed);
    }
};
static FAutoConsoleCommand M24BipodValidationCommand(TEXT("fps.m24.ReviewBipod"),TEXT("Opt-in M24 bipod check: output JSON"),FConsoleCommandWithArgsDelegate::CreateStatic(&FM24BipodValidation::Run));
#endif
