#include "PlayerKnockdown1PAuditCommandlet.h"
#include "PlayerKnockdownComponent.h"
#include "PlayerKnockdownMotion.h"
#include "../FPSGAMECharacter.h"
#include "../Weapons/Staff/StaffWeaponComponent.h"
#include "../Weapons/Staff/StaffArmsMeshComponent.h"
#include "../Weapons/Staff/StaffGripPose.h"
#include "../Weapons/Spellbook/SpellbookComponent.h"
#include "../Weapons/Spellbook/SpellbookBookOrientation.h"
#include "../Weapons/Unarmed/FPSUnarmedIdleComponent.h"
#include "../Weapons/Kukri/OffhandKukriComponent.h"
#include "../Weapons/Kukri/OffhandKukriAuthoredPose.h"
#include "../Weapons/Kukri/KukriArmsMeshComponent.h"
#include "../Weapons/Shield/OffhandShieldComponent.h"
#include "../Weapons/Shield/OffhandShieldAssets.h"
#include "../Weapons/RuneSwordComponent.h"
#include "../Skills/FPSCastingMeshComponent.h"
#include "Animation/AnimSequence.h"
#include "AssetCompilingManager.h"
#include "Camera/CameraComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HAL/FileManager.h"
#include "ImageUtils.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "RenderingThread.h"
#include "Serialization/JsonSerializer.h"

namespace
{
void HideNonHandSections(USkeletalMeshComponent* Comp, USkeletalMesh* Skin)
{
    if (!Comp || !Skin) return;
    if (const auto* Render = Skin->GetResourceForRendering())
    {
        for (int32 L = 0; L < Render->LODRenderData.Num(); ++L)
        {
            for (int32 S = 0; S < Render->LODRenderData[L].RenderSections.Num(); ++S)
            {
                const int32 M = Render->LODRenderData[L].RenderSections[S].MaterialIndex;
                const FString N = Skin->GetMaterials()[M].MaterialSlotName.ToString().ToLower();
                const bool bHand = !N.Contains(TEXT("handguard")) && (N.Contains(TEXT("skin")) || N.Contains(TEXT("manny"))
                    || N.Contains(TEXT("bare")) || N.Contains(TEXT("glove")) || N.Contains(TEXT("sleeve"))
                    || N == TEXT("hand") || N == TEXT("hands") || N.EndsWith(TEXT("_hands")));
                Comp->ShowMaterialSection(M, S, bHand, L);
            }
        }
    }
}

FVector BoneInCamera(const USkeletalMeshComponent* Mesh, const UCameraComponent* Cam, FName Bone)
{
    return Cam->GetComponentTransform().InverseTransformPosition(Mesh->GetSocketLocation(Bone));
}

struct FCaptureRig
{
    AActor* Stage = nullptr;
    USceneCaptureComponent2D* Capture = nullptr;
    UTextureRenderTarget2D* RT = nullptr;
    TArray<UPrimitiveComponent*> Background;
    int32 Width = 480;
    int32 Height = 270;

    void Init(UWorld* World, const UCameraComponent* Camera)
    {
        Stage = World->SpawnActor<AActor>();
        Capture = NewObject<USceneCaptureComponent2D>(Stage);
        Capture->bCaptureEveryFrame = false;
        Capture->bCaptureOnMovement = false;
        Capture->PrimitiveRenderMode = ESceneCapturePrimitiveRenderMode::PRM_UseShowOnlyList;
        Capture->CaptureSource = SCS_FinalColorLDR;
        Capture->ShowFlags.SetMotionBlur(false);
        Capture->ShowFlags.SetAntiAliasing(false);
        Capture->ShowFlags.SetEyeAdaptation(false);
        Capture->ShowFlags.SetFog(false);
        Capture->FOVAngle = 90.f;
        const FTransform Eye = Camera->GetComponentTransform();
        Capture->SetWorldTransform(Eye);

        RT = NewObject<UTextureRenderTarget2D>(Stage);
        RT->RenderTargetFormat = RTF_RGBA8;
        RT->InitAutoFormat(Width, Height);
        RT->UpdateResourceImmediate(true);
        Capture->TextureTarget = RT;
        Capture->RegisterComponent();

        auto* KeyLight = NewObject<UDirectionalLightComponent>(Stage);
        KeyLight->SetIntensity(4.5f);
        KeyLight->SetWorldRotation(Eye.GetRotation() * FRotator(-32.f, 28.f, 0.f).Quaternion());
        KeyLight->RegisterComponent();

        auto* FillLight = NewObject<UDirectionalLightComponent>(Stage);
        FillLight->SetIntensity(1.8f);
        FillLight->SetCastShadows(false);
        FillLight->SetWorldRotation(Eye.GetRotation() * FRotator(12.f, -145.f, 0.f).Quaternion());
        FillLight->RegisterComponent();

        auto* Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
        auto* BaseMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
        if (Cube && BaseMat)
        {
            UMaterialInstanceDynamic* Dark = UMaterialInstanceDynamic::Create(BaseMat, Stage);
            UMaterialInstanceDynamic* Mid = UMaterialInstanceDynamic::Create(BaseMat, Stage);
            Dark->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.08f, 0.11f, 0.15f));
            Mid->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.16f, 0.21f, 0.27f));
            for (int32 Y = -6; Y <= 6; ++Y)
            {
                for (int32 Z = -4; Z <= 4; ++Z)
                {
                    auto* Tile = NewObject<UStaticMeshComponent>(Stage);
                    Tile->SetStaticMesh(Cube);
                    Tile->SetMaterial(0, ((Y + Z + 32) % 2 == 0) ? Dark : Mid);
                    Tile->SetCollisionEnabled(ECollisionEnabled::NoCollision);
                    Tile->SetCastShadow(false);
                    Tile->SetWorldTransform(FTransform(Eye.GetRotation(),
                        Eye.TransformPosition(FVector(360.f, Y * 60.f, Z * 60.f)), FVector(0.03f, 0.58f, 0.58f)));
                    Tile->RegisterComponent();
                    Background.Add(Tile);
                }
            }
        }
    }

    bool Shot(UWorld* World, const UCameraComponent* Camera, const TArray<UPrimitiveComponent*>& Prims, const FString& FilePath)
    {
        if (!Capture || !RT) return false;
        Capture->SetWorldTransform(Camera->GetComponentTransform());
        Capture->ClearShowOnlyComponents();
        for (UPrimitiveComponent* Bg : Background) Capture->ShowOnlyComponent(Bg);
        TArray<UPrimitiveComponent*> RestoreOwnerOnly;
        for (UPrimitiveComponent* P : Prims)
        {
            if (!P || !P->IsVisible() || P->bHiddenInGame) continue;
            Capture->ShowOnlyComponent(P);
            if (P->bOnlyOwnerSee)
            {
                RestoreOwnerOnly.Add(P);
                P->SetOnlyOwnerSee(false);
            }
        }
        World->SendAllEndOfFrameUpdates();
        FlushRenderingCommands();
        for (int32 I = 0; I < 2; ++I)
        {
            Capture->CaptureScene();
            FlushRenderingCommands();
        }
        TArray<FColor> Pixels;
        const bool bRead = RT->GameThread_GetRenderTargetResource()->ReadPixels(Pixels);
        for (UPrimitiveComponent* P : RestoreOwnerOnly) P->SetOnlyOwnerSee(true);
        if (!bRead || Pixels.Num() != Width * Height) return false;
        TArray64<uint8> PNG;
        FImageUtils::PNGCompressImageArray(Width, Height, Pixels, PNG);
        return FFileHelper::SaveArrayToFile(PNG, *FilePath);
    }

    void Destroy()
    {
        if (Stage)
        {
            Stage->Destroy();
            Stage = nullptr;
        }
    }
};
}

int32 UPlayerKnockdown1PAuditCommandlet::Main(const FString& Params)
{
    FString OutDir = TEXT("F:/FPSGAMEData/ArtReviews/PlayerKnockdown1P20261209");
    FParse::Value(*Params, TEXT("OutDir="), OutDir);
    const FString FramesDir = OutDir / TEXT("frames");
    IFileManager::Get().MakeDirectory(*FramesDir, true);
    const bool bCapture = !FParse::Param(*Params, TEXT("NoCapture"));

    auto* V7ArmsMesh = LoadObject<USkeletalMesh>(nullptr, StaffGripPose::ArmsMeshPath);
    auto* StaffMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Weapons/ApprenticeStaff20260927/Meshes/SM_Staff_Base.SM_Staff_Base"));
    auto* BookMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Weapons/SpellbookEvildeer20261009/Meshes/SM_Spellbook_Alchemy_Closed.SM_Spellbook_Alchemy_Closed"));
    auto* KukriMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Weapons/Kukri20261020/SM_Kukri.SM_Kukri"));
    auto* ShieldArmsMesh = LoadObject<USkeletalMesh>(nullptr, OffhandShieldAssets::ArmsMesh);
    auto* ShieldMeshAsset = LoadObject<UStaticMesh>(nullptr, OffhandShieldAssets::BucklerMesh);
    auto* ShieldIdleClip = LoadObject<UAnimSequence>(nullptr, OffhandShieldAssets::IdleClip);
    if (!V7ArmsMesh || !StaffMesh || !BookMesh || !KukriMesh || !ShieldArmsMesh || !ShieldMeshAsset || !ShieldIdleClip)
    {
        UE_LOG(LogTemp, Error, TEXT("KNOCKDOWN1P_AUDIT missing required mesh/anim assets"));
        return 2;
    }
    FAssetCompilingManager::Get().FinishAllCompilation();

    const auto Settings = UWorld::InitializationValues()
        .AllowAudioPlayback(false)
        .CreatePhysicsScene(false)
        .RequiresHitProxies(false)
        .CreateNavigation(false)
        .CreateAISystem(false)
        .ShouldSimulatePhysics(false)
        .SetTransactional(false);
    auto* World = UWorld::CreateWorld(EWorldType::Game, false, TEXT("Knockdown1PAudit"), nullptr, true, ERHIFeatureLevel::Num, &Settings);
    if (!World) return 1;
    // Bare uninitialized GameInstance: zero player save access or subsystem side effects.
    World->SetGameInstance(NewObject<UGameInstance>());

    auto* Player = World->SpawnActor<AFPSGAMECharacter>();
    auto* PC = World->SpawnActor<APlayerController>();
    PC->Possess(Player);
    PC->bShowMouseCursor = false;
    UCameraComponent* Camera = Player->FirstPersonCamera.Get();
    auto* Knockdown = UPlayerKnockdownComponent::GetOrCreate(Player);
    if (!Camera || !Knockdown)
    {
        UE_LOG(LogTemp, Error, TEXT("KNOCKDOWN1P_AUDIT missing camera or knockdown component"));
        World->DestroyWorld(false);
        return 3;
    }

    // Set up lightweight visual capture rig (only if D3D12 capture is requested).
    FCaptureRig Rig;
    if (bCapture) Rig.Init(World, Camera);

    TArray<TSharedPtr<FJsonValue>> Rows;
    int32 Passed = 0, Failed = 0;
    auto Check = [&](const FString& Name, bool bPass, double Actual, double Limit, const FString& Note = FString())
    {
        auto Obj = MakeShared<FJsonObject>();
        Obj->SetStringField(TEXT("case"), Name);
        Obj->SetBoolField(TEXT("pass"), bPass);
        Obj->SetNumberField(TEXT("actual"), Actual);
        Obj->SetNumberField(TEXT("limit"), Limit);
        if (!Note.IsEmpty()) Obj->SetStringField(TEXT("note"), Note);
        Rows.Add(MakeShared<FJsonValueObject>(Obj));
        bPass ? ++Passed : ++Failed;
        UE_LOG(LogTemp, Display, TEXT("KNOCKDOWN1P_AUDIT %s %s actual=%.4f limit=%.4f %s"),
            bPass ? TEXT("PASS") : TEXT("FAIL"), *Name, Actual, Limit, *Note);
    };

    // Helper: drive knockdown drop state to an exact clip age T without moving the camera (keeps 1P framing deterministic).
    auto SetKnockdownTime = [&](float T)
    {
        Knockdown->bActive = true;
        Knockdown->bBuckOffAirborne = false;
        Knockdown->LocalStartedAt = World->GetTimeSeconds() - double(T);
        if (!Knockdown->ViewmodelDropRoot) Knockdown->BeginViewmodelDrop();
        else Knockdown->SyncViewmodelDrop();
        Knockdown->ViewmodelDropRoot->SetRelativeTransform(PlayerKnockdownMotion::ViewmodelDrop(T));
    };
    auto EndKnockdownState = [&]()
    {
        Knockdown->bActive = false;
        Knockdown->EndViewmodelDrop();
    };

    // =========================================================================
    // 1. ViewmodelDrop(T) Continuity & Stump-Safety Envelope (261 samples @ 100 Hz)
    // =========================================================================
    {
        double MaxX = -1e9, MaxZ = -1e9, MaxPitch = -1e9, MaxStepPos = 0.0, MaxStepRot = 0.0;
        FTransform Prev = PlayerKnockdownMotion::ViewmodelDrop(0.f);
        for (int32 I = 0; I <= 260; ++I)
        {
            const float T = 0.01f * I;
            const FTransform Cur = PlayerKnockdownMotion::ViewmodelDrop(T);
            const FVector P = Cur.GetLocation();
            const FRotator R = Cur.Rotator();
            MaxX = FMath::Max(MaxX, double(P.X));
            MaxZ = FMath::Max(MaxZ, double(P.Z));
            MaxPitch = FMath::Max(MaxPitch, double(R.Pitch));
            if (I > 0)
            {
                MaxStepPos = FMath::Max(MaxStepPos, FVector::Dist(Prev.GetLocation(), P));
                MaxStepRot = FMath::Max(MaxStepRot, FMath::RadiansToDegrees(Prev.GetRotation().AngularDistance(Cur.GetRotation())));
            }
            Prev = Cur;
        }
        const FTransform StartT = PlayerKnockdownMotion::ViewmodelDrop(0.f);
        const FTransform EndT = PlayerKnockdownMotion::ViewmodelDrop(PlayerKnockdownMotion::Duration);
        const double EndErr = FVector::Dist(FVector::ZeroVector, StartT.GetLocation())
            + FVector::Dist(FVector::ZeroVector, EndT.GetLocation())
            + FMath::RadiansToDegrees(StartT.GetRotation().AngularDistance(FQuat::Identity))
            + FMath::RadiansToDegrees(EndT.GetRotation().AngularDistance(FQuat::Identity));
        Check(TEXT("curve_stump_safe_X"), MaxX <= 0.01, MaxX, 0.01, TEXT("X<=0 keeps shoulder stumps behind camera"));
        Check(TEXT("curve_stump_safe_Z"), MaxZ <= 0.01, MaxZ, 0.01, TEXT("Z<=0 keeps shoulder stumps below eye"));
        Check(TEXT("curve_stump_safe_Pitch"), MaxPitch <= 0.01, MaxPitch, 0.01, TEXT("Pitch<=0 avoids upward stump tilt"));
        Check(TEXT("curve_continuity_pos"), MaxStepPos < 2.2, MaxStepPos, 2.2, TEXT("cm per 10ms step"));
        Check(TEXT("curve_continuity_rot"), MaxStepRot < 2.5, MaxStepRot, 2.5, TEXT("deg per 10ms step"));
        Check(TEXT("curve_exact_endpoints"), EndErr < 1e-3, EndErr, 1e-3, TEXT("exact Identity at T=0 and T=2.60"));
    }

    const float SampleTimes[] = { 0.00f, 0.10f, 0.30f, 0.62f, 0.72f, 1.05f, 1.40f, 1.75f, 2.20f, 2.60f };
    const float CaptureTimes[] = { 0.00f, 0.10f, 0.30f, 0.62f, 1.40f, 2.20f };
    const TCHAR* CaptureTags[] = { TEXT("t000_idle"), TEXT("t010_recoil"), TEXT("t030_brace"), TEXT("t062_impact"), TEXT("t140_situp"), TEXT("t220_recover") };

    // =========================================================================
    // 2. Staff (User-reported bug: floating hands while staff disappeared)
    // =========================================================================
    auto* StaffComp = Player->FindComponentByClass<UStaffWeaponComponent>();
    auto* StaffMeshComp = NewObject<UStaticMeshComponent>(Player, TEXT("AuditStaffMesh"));
    Player->AddInstanceComponent(StaffMeshComp);
    StaffMeshComp->SetupAttachment(Camera);
    StaffMeshComp->SetOnlyOwnerSee(true);
    StaffMeshComp->SetStaticMesh(StaffMesh);
    StaffMeshComp->RegisterComponent();
    auto* StaffArmsComp = NewObject<UStaffArmsMeshComponent>(Player, TEXT("AuditStaffArms"));
    Player->AddInstanceComponent(StaffArmsComp);
    StaffArmsComp->SetupAttachment(Camera);
    StaffArmsComp->SetOnlyOwnerSee(true);
    StaffArmsComp->SetSkeletalMesh(V7ArmsMesh);
    HideNonHandSections(StaffArmsComp, V7ArmsMesh);
    StaffArmsComp->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    StaffArmsComp->RegisterComponent();
    StaffArmsComp->SetComponentTickEnabled(false);

    StaffComp->Camera = Camera;
    StaffComp->Staff = StaffMeshComp;
    StaffComp->Arms = StaffArmsComp;
    StaffComp->Instance = TEXT("audit_staff_01");
    StaffComp->TorchHand = INDEX_NONE;
    StaffComp->EquipAge = 1.f;
    StaffMeshComp->SetRelativeTransform(StaffComp->GripInCamera());
    StaffArmsComp->TickAnimation(0.f, false);
    StaffArmsComp->RefreshBoneTransforms();

    const FVector StaffIdleHandR = BoneInCamera(StaffArmsComp, Camera, TEXT("hand_r"));
    const FVector StaffIdleHandL = BoneInCamera(StaffArmsComp, Camera, TEXT("hand_l"));
    const FVector StaffIdleHold = Camera->GetComponentTransform().InverseTransformPosition(
        StaffMeshComp->GetComponentTransform().TransformPosition(StaffGripPose::HoldPoint()));
    const double StaffIdleGap = FVector::Dist(StaffIdleHandR, StaffIdleHold);

    {
        double MaxHandDropErr = 0.0, MaxLeftDropErr = 0.0, MaxHoldGapDelta = 0.0;
        Knockdown->BeginViewmodelDrop();
        Check(TEXT("staff_reparented"),
            StaffMeshComp->GetAttachParent() == Knockdown->ViewmodelDropRoot && StaffArmsComp->GetAttachParent() == Knockdown->ViewmodelDropRoot,
            1.0, 1.0, TEXT("Both Staff and StaffArms under ViewmodelDropRoot"));
        for (float T : SampleTimes)
        {
            SetKnockdownTime(T);
            StaffMeshComp->SetRelativeTransform(StaffComp->GripInCamera());
            StaffArmsComp->TickAnimation(0.f, false);
            StaffArmsComp->RefreshBoneTransforms();

            const FTransform Drop = PlayerKnockdownMotion::ViewmodelDrop(T);
            const FVector ExpectedR = Drop.TransformPosition(StaffIdleHandR);
            const FVector ExpectedL = Drop.TransformPosition(StaffIdleHandL);
            const FVector ActualR = BoneInCamera(StaffArmsComp, Camera, TEXT("hand_r"));
            const FVector ActualL = BoneInCamera(StaffArmsComp, Camera, TEXT("hand_l"));
            const FVector ActualHold = Camera->GetComponentTransform().InverseTransformPosition(
                StaffMeshComp->GetComponentTransform().TransformPosition(StaffGripPose::HoldPoint()));
            MaxHandDropErr = FMath::Max(MaxHandDropErr, FVector::Dist(ActualR, ExpectedR));
            MaxLeftDropErr = FMath::Max(MaxLeftDropErr, FVector::Dist(ActualL, ExpectedL));
            MaxHoldGapDelta = FMath::Max(MaxHoldGapDelta, FMath::Abs(FVector::Dist(ActualR, ActualHold) - StaffIdleGap));
        }
        Check(TEXT("staff_right_hand_tracks_drop"), MaxHandDropErr < 0.05, MaxHandDropErr, 0.05, TEXT("Zero floating right hand (cm)"));
        Check(TEXT("staff_left_hand_tracks_drop"), MaxLeftDropErr < 0.05, MaxLeftDropErr, 0.05, TEXT("Zero floating left hand (cm)"));
        Check(TEXT("staff_hand_shaft_lock"), MaxHoldGapDelta < 0.05, MaxHoldGapDelta, 0.05, TEXT("Staff shaft & hand stay locked (cm)"));

        if (bCapture)
        {
            for (int32 C = 0; C < UE_ARRAY_COUNT(CaptureTimes); ++C)
            {
                SetKnockdownTime(CaptureTimes[C]);
                StaffMeshComp->SetRelativeTransform(StaffComp->GripInCamera());
                StaffArmsComp->TickAnimation(0.f, false);
                StaffArmsComp->RefreshBoneTransforms();
                Rig.Shot(World, Camera, { StaffMeshComp, StaffArmsComp }, FramesDir / FString::Printf(TEXT("staff_%s.png"), CaptureTags[C]));
            }
        }
        EndKnockdownState();
    }

    // =========================================================================
    // 3. Staff + Offhand Spellbook (+ Focus interrupt verification)
    // =========================================================================
    auto* BookComp = Player->FindComponentByClass<USpellbookComponent>();
    auto* BookArmsComp = NewObject<USpellbookArmsMeshComponent>(Player, TEXT("AuditSpellbookArms"));
    Player->AddInstanceComponent(BookArmsComp);
    BookArmsComp->SetupAttachment(Camera);
    BookArmsComp->SetOnlyOwnerSee(true);
    BookArmsComp->SetSkeletalMesh(V7ArmsMesh);
    HideNonHandSections(BookArmsComp, V7ArmsMesh);
    BookArmsComp->HideBoneByName(TEXT("clavicle_r"), EPhysBodyOp::PBO_None);
    BookArmsComp->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    BookArmsComp->RegisterComponent();
    BookArmsComp->SetComponentTickEnabled(false);

    auto* BookMeshComp = NewObject<UStaticMeshComponent>(Player, TEXT("AuditSpellbookMesh"));
    Player->AddInstanceComponent(BookMeshComp);
    BookMeshComp->SetupAttachment(Camera);
    BookMeshComp->SetOnlyOwnerSee(true);
    BookMeshComp->SetStaticMesh(BookMesh);
    BookMeshComp->RegisterComponent();

    BookComp->Camera = Camera;
    BookComp->Arms = BookArmsComp;
    BookComp->Book = BookMeshComp;
    BookComp->bEquipped = true;
    BookComp->bMainHand = false;
    BookComp->bFocusPair = true;
    BookComp->bEquipmentResolved = true;
    BookComp->FocusAge = 1.2f;
    BookComp->bFocusDetached = true;

    // Verify ResetActionsForPriority cancels active Spellbook Focus!
    Player->InterruptActionsForPriority(false);
    Check(TEXT("spellbook_focus_cancelled_on_interrupt"), !BookComp->IsFocusActive() && !BookComp->bFocusDetached,
        BookComp->IsFocusActive() ? 1.0 : 0.0, 0.0, TEXT("Floating Focus book cancels cleanly"));

    BookArmsComp->TickAnimation(0.f, false);
    BookArmsComp->RefreshBoneTransforms();
    BookComp->PlaceClosedBook();
    const FVector BookIdleHandL = BoneInCamera(BookArmsComp, Camera, TEXT("hand_l"));
    const FVector BookIdleLoc = Camera->GetComponentTransform().InverseTransformPosition(BookMeshComp->GetComponentLocation());

    {
        double MaxArmErr = 0.0, MaxBookErr = 0.0;
        Knockdown->BeginViewmodelDrop();
        for (float T : SampleTimes)
        {
            SetKnockdownTime(T);
            StaffMeshComp->SetRelativeTransform(StaffComp->GripInCamera());
            StaffArmsComp->TickAnimation(0.f, false);
            StaffArmsComp->RefreshBoneTransforms();
            BookArmsComp->TickAnimation(0.f, false);
            BookArmsComp->RefreshBoneTransforms();
            BookComp->PlaceClosedBook();

            const FTransform Drop = PlayerKnockdownMotion::ViewmodelDrop(T);
            MaxArmErr = FMath::Max(MaxArmErr, FVector::Dist(BoneInCamera(BookArmsComp, Camera, TEXT("hand_l")), Drop.TransformPosition(BookIdleHandL)));
            const FVector ActualBook = Camera->GetComponentTransform().InverseTransformPosition(BookMeshComp->GetComponentLocation());
            MaxBookErr = FMath::Max(MaxBookErr, FVector::Dist(ActualBook, Drop.TransformPosition(BookIdleLoc)));
        }
        Check(TEXT("spellbook_arm_tracks_drop"), MaxArmErr < 0.05, MaxArmErr, 0.05, TEXT("Zero floating spellbook arm (cm)"));
        Check(TEXT("spellbook_mesh_tracks_drop"), MaxBookErr < 0.05, MaxBookErr, 0.05, TEXT("Closed book locked to dropped hand (cm)"));

        if (bCapture)
        {
            for (int32 C = 0; C < UE_ARRAY_COUNT(CaptureTimes); ++C)
            {
                SetKnockdownTime(CaptureTimes[C]);
                StaffMeshComp->SetRelativeTransform(StaffComp->GripInCamera());
                StaffArmsComp->TickAnimation(0.f, false);
                StaffArmsComp->RefreshBoneTransforms();
                BookArmsComp->TickAnimation(0.f, false);
                BookArmsComp->RefreshBoneTransforms();
                BookComp->PlaceClosedBook();
                Rig.Shot(World, Camera, { StaffMeshComp, StaffArmsComp, BookArmsComp, BookMeshComp },
                    FramesDir / FString::Printf(TEXT("staff_book_%s.png"), CaptureTags[C]));
            }
        }
        EndKnockdownState();
    }

    // Hide Staff & Spellbook before Unarmed test.
    StaffComp->Instance.Reset();
    StaffMeshComp->SetVisibility(false);
    StaffArmsComp->SetVisibility(false);
    BookComp->bEquipped = false;
    BookArmsComp->SetVisibility(false);
    BookMeshComp->SetVisibility(false);

    // =========================================================================
    // 4. Unarmed Fists (Previously snapped to T-pose when reparented!)
    // =========================================================================
    auto* UnarmedComp = Player->FindComponentByClass<UFPSUnarmedIdleComponent>();
    auto* UnarmedArms = NewObject<UFPSUnarmedArmsMeshComponent>(Player, TEXT("AuditUnarmedArms"));
    Player->AddInstanceComponent(UnarmedArms);
    UnarmedArms->SetupAttachment(Camera);
    UnarmedArms->SetOnlyOwnerSee(true);
    UnarmedArms->SetSkeletalMesh(V7ArmsMesh);
    HideNonHandSections(UnarmedArms, V7ArmsMesh);
    UnarmedArms->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    UnarmedArms->RegisterComponent();
    UnarmedArms->SetComponentTickEnabled(false);

    UnarmedComp->Camera = Camera;
    UnarmedComp->Arms = UnarmedArms;
    UnarmedComp->bHandsEmpty = true;
    UnarmedComp->bEquipmentResolved = true;
    UnarmedArms->SetMotionSample(0.f, 1.f, 0.f, 0.f, 0.f);
    UnarmedArms->TickAnimation(0.f, false);
    UnarmedArms->RefreshBoneTransforms();
    const FVector UnarmedIdleR = BoneInCamera(UnarmedArms, Camera, TEXT("hand_r"));
    const FVector UnarmedIdleL = BoneInCamera(UnarmedArms, Camera, TEXT("hand_l"));

    {
        double MaxErrR = 0.0, MaxErrL = 0.0;
        Knockdown->BeginViewmodelDrop();
        for (float T : SampleTimes)
        {
            SetKnockdownTime(T);
            UnarmedArms->TickAnimation(0.f, false);
            UnarmedArms->RefreshBoneTransforms();
            const FTransform Drop = PlayerKnockdownMotion::ViewmodelDrop(T);
            MaxErrR = FMath::Max(MaxErrR, FVector::Dist(BoneInCamera(UnarmedArms, Camera, TEXT("hand_r")), Drop.TransformPosition(UnarmedIdleR)));
            MaxErrL = FMath::Max(MaxErrL, FVector::Dist(BoneInCamera(UnarmedArms, Camera, TEXT("hand_l")), Drop.TransformPosition(UnarmedIdleL)));
        }
        Check(TEXT("unarmed_right_no_tpose"), MaxErrR < 0.05, MaxErrR, 0.05, TEXT("Unarmed right fist follows drop, no T-pose (cm)"));
        Check(TEXT("unarmed_left_no_tpose"), MaxErrL < 0.05, MaxErrL, 0.05, TEXT("Unarmed left fist follows drop, no T-pose (cm)"));

        if (bCapture)
        {
            for (int32 C = 0; C < UE_ARRAY_COUNT(CaptureTimes); ++C)
            {
                SetKnockdownTime(CaptureTimes[C]);
                UnarmedArms->TickAnimation(0.f, false);
                UnarmedArms->RefreshBoneTransforms();
                Rig.Shot(World, Camera, { UnarmedArms }, FramesDir / FString::Printf(TEXT("unarmed_%s.png"), CaptureTags[C]));
            }
        }
        EndKnockdownState();
    }
    UnarmedComp->bHandsEmpty = false;
    UnarmedArms->SetVisibility(false);

    // =========================================================================
    // 5. Pistol + Offhand Kukri (Previously left hand floated & right pistol arm stretched ~50 cm!)
    // =========================================================================
    auto* GunMesh = Player->AKMViewmodel.Get();
    GunMesh->SetSkeletalMesh(V7ArmsMesh);
    GunMesh->SetOnlyOwnerSee(true);
    GunMesh->SetVisibility(true);
    GunMesh->SetRelativeLocation(FVector(0.f, 0.f, -12.f));
    GunMesh->SetRelativeRotation(FRotator(0.f, -90.f, 0.f));
    GunMesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    GunMesh->TickAnimation(0.f, false);
    GunMesh->RefreshBoneTransforms();

    auto* KukriComp = Player->FindComponentByClass<UOffhandKukriComponent>();
    auto* KukriArms = NewObject<UOffhandKukriArmsMeshComponent>(Player, TEXT("AuditKukriArms"));
    Player->AddInstanceComponent(KukriArms);
    KukriArms->SetupAttachment(Camera);
    KukriArms->SetOnlyOwnerSee(true);
    KukriArms->SetSkeletalMesh(V7ArmsMesh);
    HideNonHandSections(KukriArms, V7ArmsMesh);
    KukriArms->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    KukriArms->RegisterComponent();
    KukriArms->SetComponentTickEnabled(false);

    auto* KukriBlade = NewObject<UStaticMeshComponent>(Player, TEXT("AuditKukriBlade"));
    Player->AddInstanceComponent(KukriBlade);
    KukriBlade->SetupAttachment(Camera);
    KukriBlade->SetOnlyOwnerSee(true);
    KukriBlade->SetStaticMesh(KukriMesh);
    KukriBlade->RegisterComponent();

    KukriComp->Camera = Camera;
    KukriComp->Arms = KukriArms;
    KukriComp->Blade = KukriBlade;
    KukriComp->bEquipped = true;
    KukriComp->bPair = true;
    KukriComp->RightWeight = 1.f;
    KukriComp->AimWeight = 0.f;

    const FVector GunHandIdleInFrame = Camera->GetComponentTransform().InverseTransformPosition(
        GunMesh->GetBoneTransform(GunMesh->GetBoneIndex(TEXT("hand_r"))).GetLocation());
    KukriArms->RightHandInCamera = GunHandIdleInFrame;
    KukriArms->TickAnimation(0.f, false);
    KukriArms->RefreshBoneTransforms();
    {
        FTransform HF = KukriArms->GetSocketTransform(TEXT("hand_l"));
        HF.SetScale3D(FVector::OneVector);
        KukriBlade->SetWorldTransform(OffhandKukriPose::KukriInHand * HF);
    }
    const FVector KukriIdleHandL = BoneInCamera(KukriArms, Camera, TEXT("hand_l"));
    const FVector KukriIdleBlade = Camera->GetComponentTransform().InverseTransformPosition(KukriBlade->GetComponentLocation());

    // Measure native right arm segment sum before knockdown
    TArray<FTransform> GunPoseIdle = GunMesh->GetComponentSpaceTransforms();
    KukriComp->ApplyPistolRightArm(*GunMesh, GunPoseIdle);
    const int32 UIdx = GunMesh->GetBoneIndex(TEXT("upperarm_r"));
    const int32 LIdx = GunMesh->GetBoneIndex(TEXT("lowerarm_r"));
    const int32 HIdx = GunMesh->GetBoneIndex(TEXT("hand_r"));
    const double IdleRightLen = FVector::Dist(GunPoseIdle[UIdx].GetLocation(), GunPoseIdle[LIdx].GetLocation())
        + FVector::Dist(GunPoseIdle[LIdx].GetLocation(), GunPoseIdle[HIdx].GetLocation());
    const FVector IdleRightUpperLocal = GunPoseIdle[UIdx].GetLocation();

    {
        double MaxLeftErr = 0.0, MaxBladeErr = 0.0, MaxRightStretch = 0.0, MaxRightUpperDrift = 0.0;
        Knockdown->BeginViewmodelDrop();
        for (float T : SampleTimes)
        {
            SetKnockdownTime(T);
            const USceneComponent* Frame = UPlayerKnockdownComponent::ViewmodelFrame(Player, Camera, GunMesh);
            KukriArms->RightHandInCamera = Frame->GetComponentTransform().InverseTransformPosition(
                GunMesh->GetBoneTransform(HIdx).GetLocation());
            KukriArms->TickAnimation(0.f, false);
            KukriArms->RefreshBoneTransforms();
            FTransform HF = KukriArms->GetSocketTransform(TEXT("hand_l"));
            HF.SetScale3D(FVector::OneVector);
            KukriBlade->SetWorldTransform(OffhandKukriPose::KukriInHand * HF);

            TArray<FTransform> GunPoseDrop = GunMesh->GetComponentSpaceTransforms();
            KukriComp->ApplyPistolRightArm(*GunMesh, GunPoseDrop);
            const double DropRightLen = FVector::Dist(GunPoseDrop[UIdx].GetLocation(), GunPoseDrop[LIdx].GetLocation())
                + FVector::Dist(GunPoseDrop[LIdx].GetLocation(), GunPoseDrop[HIdx].GetLocation());
            MaxRightStretch = FMath::Max(MaxRightStretch, FMath::Abs(DropRightLen - IdleRightLen));
            MaxRightUpperDrift = FMath::Max(MaxRightUpperDrift, FVector::Dist(GunPoseDrop[UIdx].GetLocation(), IdleRightUpperLocal));

            const FTransform Drop = PlayerKnockdownMotion::ViewmodelDrop(T);
            MaxLeftErr = FMath::Max(MaxLeftErr, FVector::Dist(BoneInCamera(KukriArms, Camera, TEXT("hand_l")), Drop.TransformPosition(KukriIdleHandL)));
            const FVector ActualBlade = Camera->GetComponentTransform().InverseTransformPosition(KukriBlade->GetComponentLocation());
            MaxBladeErr = FMath::Max(MaxBladeErr, FVector::Dist(ActualBlade, Drop.TransformPosition(KukriIdleBlade)));
        }
        Check(TEXT("pistol_kukri_left_tracks_drop"), MaxLeftErr < 0.05, MaxLeftErr, 0.05, TEXT("Offhand kukri arm follows drop (cm)"));
        Check(TEXT("pistol_kukri_blade_locked"), MaxBladeErr < 0.05, MaxBladeErr, 0.05, TEXT("Kukri blade locked to dropped hand (cm)"));
        Check(TEXT("pistol_kukri_right_no_stretch"), MaxRightStretch < 0.05, MaxRightStretch, 0.05, TEXT("Right pistol arm zero stretch (cm)"));
        Check(TEXT("pistol_kukri_right_local_invariant"), MaxRightUpperDrift < 0.05, MaxRightUpperDrift, 0.05, TEXT("Right shoulder stays in drop space (cm)"));

        if (bCapture)
        {
            for (int32 C = 0; C < UE_ARRAY_COUNT(CaptureTimes); ++C)
            {
                SetKnockdownTime(CaptureTimes[C]);
                const USceneComponent* Frame = UPlayerKnockdownComponent::ViewmodelFrame(Player, Camera, GunMesh);
                KukriArms->RightHandInCamera = Frame->GetComponentTransform().InverseTransformPosition(
                    GunMesh->GetBoneTransform(HIdx).GetLocation());
                KukriArms->TickAnimation(0.f, false);
                KukriArms->RefreshBoneTransforms();
                FTransform HF = KukriArms->GetSocketTransform(TEXT("hand_l"));
                HF.SetScale3D(FVector::OneVector);
                KukriBlade->SetWorldTransform(OffhandKukriPose::KukriInHand * HF);
                Rig.Shot(World, Camera, { GunMesh, KukriArms, KukriBlade },
                    FramesDir / FString::Printf(TEXT("pistol_kukri_%s.png"), CaptureTags[C]));
            }
        }
        EndKnockdownState();
    }
    KukriComp->bEquipped = false;
    KukriComp->bPair = false;
    KukriArms->SetVisibility(false);
    KukriBlade->SetVisibility(false);

    // =========================================================================
    // 6. Pistol + Offhand Shield (Previously brace IK & right arm fought ViewmodelDropRoot!)
    // =========================================================================
    auto* ShieldComp = Player->FindComponentByClass<UOffhandShieldComponent>();
    auto* ShieldArms = NewObject<UKukriArmsMeshComponent>(Player, TEXT("AuditShieldArms"));
    Player->AddInstanceComponent(ShieldArms);
    ShieldArms->SetupAttachment(Camera);
    ShieldArms->SetRelativeRotation(FRotator(0.f, 90.f, 0.f));
    ShieldArms->bLeftHandOnly = true;
    ShieldArms->SetOnlyOwnerSee(true);
    ShieldArms->SetSkeletalMesh(ShieldArmsMesh);
    ShieldArms->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    ShieldArms->RegisterComponent();
    ShieldArms->PlayAnimation(ShieldIdleClip, true);
    ShieldArms->SetPlayRate(0.f);
    ShieldArms->SetPosition(0.f, false);
    ShieldArms->TickAnimation(0.f, false);
    ShieldArms->RefreshBoneTransforms();

    ShieldComp->Camera = Camera;
    ShieldComp->Arms = ShieldArms;
    ShieldComp->bEquipped = true;
    ShieldComp->PistolRightWeight = 1.f;
    ShieldComp->LeftBraceIK.bActive = true;
    ShieldComp->LeftBraceIK.bIdleRelaxMode = true;
    ShieldComp->LeftBraceIK.Weight = 1.f;
    ShieldComp->LeftBraceIK.IdleWristDeltaCam = FVector(0.f, -2.f, -2.f);

    TArray<int32> ShieldLeftChain;
    {
        const auto& SRef = ShieldArmsMesh->GetRefSkeleton();
        const int32 Clav = SRef.FindBoneIndex(TEXT("clavicle_l"));
        for (int32 I = 0; I < SRef.GetNum(); ++I)
            if (Clav >= 0 && (I == Clav || SRef.BoneIsChildOf(I, Clav))) ShieldLeftChain.Add(I);
    }
    TArray<FTransform> ShieldPoseIdle = ShieldArms->GetComponentSpaceTransforms();
    ShieldComp->ApplyPistolLeftArm(*ShieldArms, ShieldLeftChain, ShieldPoseIdle);
    const int32 SLH = ShieldArms->GetBoneIndex(TEXT("hand_l"));
    const FVector ShieldHandIdleLocal = ShieldPoseIdle[SLH].GetLocation();

    TArray<FTransform> ShieldGunIdle = GunMesh->GetComponentSpaceTransforms();
    ShieldComp->ApplyPistolRightArm(*GunMesh, ShieldGunIdle);
    const FVector ShieldGunUpperIdle = ShieldGunIdle[UIdx].GetLocation();

    {
        double MaxShieldLeftLocalDrift = 0.0, MaxShieldRightLocalDrift = 0.0;
        Knockdown->BeginViewmodelDrop();
        for (float T : SampleTimes)
        {
            SetKnockdownTime(T);
            TArray<FTransform> ShieldPoseDrop = ShieldArms->GetComponentSpaceTransforms();
            ShieldComp->ApplyPistolLeftArm(*ShieldArms, ShieldLeftChain, ShieldPoseDrop);
            MaxShieldLeftLocalDrift = FMath::Max(MaxShieldLeftLocalDrift, FVector::Dist(ShieldPoseDrop[SLH].GetLocation(), ShieldHandIdleLocal));

            TArray<FTransform> ShieldGunDrop = GunMesh->GetComponentSpaceTransforms();
            ShieldComp->ApplyPistolRightArm(*GunMesh, ShieldGunDrop);
            MaxShieldRightLocalDrift = FMath::Max(MaxShieldRightLocalDrift, FVector::Dist(ShieldGunDrop[UIdx].GetLocation(), ShieldGunUpperIdle));
        }
        Check(TEXT("pistol_shield_left_ik_invariant"), MaxShieldLeftLocalDrift < 0.05, MaxShieldLeftLocalDrift, 0.05, TEXT("Shield left IK invariant in drop space (cm)"));
        Check(TEXT("pistol_shield_right_ik_invariant"), MaxShieldRightLocalDrift < 0.05, MaxShieldRightLocalDrift, 0.05, TEXT("Shield right pistol IK invariant in drop space (cm)"));
        EndKnockdownState();
    }
    ShieldComp->bEquipped = false;
    ShieldComp->PistolRightWeight = 0.f;
    ShieldArms->SetVisibility(false);

    // =========================================================================
    // 7. Mirrored Single Pistol (ApplyLeftHandPresentation must NOT escape ViewmodelDropRoot!)
    // =========================================================================
    {
        Knockdown->BeginViewmodelDrop();
        SetKnockdownTime(0.62f);
        Player->bViewmodelMirrored = true;
        Player->ApplyLeftHandPresentation(false);
        const bool bStayMirrored = GunMesh->IsAttachedTo(Knockdown->ViewmodelDropRoot);
        Player->bViewmodelMirrored = false;
        Player->ApplyLeftHandPresentation(false);
        const bool bStayUnmirrored = GunMesh->IsAttachedTo(Knockdown->ViewmodelDropRoot);
        Check(TEXT("mirrored_pistol_stays_in_drop"), bStayMirrored && bStayUnmirrored,
            (bStayMirrored && bStayUnmirrored) ? 1.0 : 0.0, 1.0, TEXT("ApplyLeftHandPresentation respects ViewmodelDropRoot"));
        EndKnockdownState();
        Check(TEXT("pistol_restored_to_camera"), GunMesh->GetAttachParent() == Camera,
            GunMesh->GetAttachParent() == Camera ? 1.0 : 0.0, 1.0, TEXT("AKMViewmodel cleanly restored to FirstPersonCamera"));
    }

    // =========================================================================
    // 8. Late-Spawned Viewmodel Sync & Greatsword Keep Preservation
    // =========================================================================
    {
        Knockdown->BeginViewmodelDrop();
        SetKnockdownTime(0.30f);
        auto* LateMesh = NewObject<UStaticMeshComponent>(Player, TEXT("AuditLateTorch"));
        Player->AddInstanceComponent(LateMesh);
        LateMesh->SetupAttachment(Camera);
        LateMesh->SetOnlyOwnerSee(true);
        LateMesh->RegisterComponent();
        Knockdown->SyncViewmodelDrop();
        const bool bCaughtLate = LateMesh->GetAttachParent() == Knockdown->ViewmodelDropRoot;
        EndKnockdownState();
        const bool bRestoredLate = LateMesh->GetAttachParent() == Camera;
        Check(TEXT("late_viewmodel_caught_and_restored"), bCaughtLate && bRestoredLate,
            (bCaughtLate && bRestoredLate) ? 1.0 : 0.0, 1.0, TEXT("SyncViewmodelDrop catches late camera children"));
        LateMesh->DestroyComponent();

        // Greatsword Keep test: with bKnockdownPose=true -> stays on Camera; with bKnockdownPose=false -> drops under ViewmodelDropRoot!
        auto* Sword = Player->FindComponentByClass<URuneSwordComponent>();
        auto* SwordRoot = NewObject<USceneComponent>(Player, TEXT("AuditSwordJumpRoot"));
        Player->AddInstanceComponent(SwordRoot);
        SwordRoot->SetupAttachment(Camera);
        SwordRoot->RegisterComponent();
        auto* SwordArms = NewObject<USkeletalMeshComponent>(Player, TEXT("AuditSwordArms"));
        Player->AddInstanceComponent(SwordArms);
        SwordArms->SetupAttachment(SwordRoot);
        SwordArms->SetOnlyOwnerSee(true);
        SwordArms->RegisterComponent();

        Sword->InstanceId = TEXT("audit_greatsword");
        Sword->JumpPresentationRoot = SwordRoot;
        Sword->Viewmodel = SwordArms;
        Sword->bKnockdownPose = true;
        Knockdown->BeginViewmodelDrop();
        const bool bKeptWithClip = SwordRoot->GetAttachParent() == Camera;
        EndKnockdownState();

        Sword->bKnockdownPose = false;
        Knockdown->BeginViewmodelDrop();
        const bool bDroppedFallback = SwordRoot->GetAttachParent() == Knockdown->ViewmodelDropRoot;
        EndKnockdownState();

        Check(TEXT("greatsword_keep_and_fallback"), bKeptWithClip && bDroppedFallback,
            (bKeptWithClip && bDroppedFallback) ? 1.0 : 0.0, 1.0, TEXT("Authored greatsword kept; fallback drops cleanly"));
        Sword->InstanceId.Reset();
        Sword->Viewmodel = nullptr;
        Sword->JumpPresentationRoot = nullptr;
        SwordArms->DestroyComponent();
        SwordRoot->DestroyComponent();
    }

    auto Report = MakeShared<FJsonObject>();
    Report->SetNumberField(TEXT("passed"), Passed);
    Report->SetNumberField(TEXT("failed"), Failed);
    Report->SetBoolField(TEXT("captured_d3d12_frames"), bCapture);
    Report->SetBoolField(TEXT("player_save_loaded_or_written"), false);
    Report->SetArrayField(TEXT("checks"), Rows);
    FString JsonOut;
    FJsonSerializer::Serialize(Report, TJsonWriterFactory<>::Create(&JsonOut));
    FFileHelper::SaveStringToFile(JsonOut, *(OutDir / TEXT("knockdown_1p_audit.json")), FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);

    UE_LOG(LogTemp, Display, TEXT("KNOCKDOWN1P_AUDIT_DONE passed=%d failed=%d out=%s"), Passed, Failed, *OutDir);
    if (bCapture) Rig.Destroy();
    World->DestroyWorld(false);
    return Failed == 0 ? 0 : 1;
}
