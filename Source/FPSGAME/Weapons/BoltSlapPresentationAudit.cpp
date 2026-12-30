#include "WeaponEquipCameraAuditCommandlet.h"
#include "../FPSGAMECharacter.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "../Characters/FPSModularOutfitComponent.h"
#include "../Characters/FPSArmJointCorrectiveComponent.h"
#include "FPSGunplayAnimInstance.h"
#include "M4HK416BoltSlapPresentation.h"
#include "Animation/AnimSequence.h"
#include "Camera/CameraComponent.h"
#include "Camera/CameraTypes.h"
#include "Components/BoxComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/LocalPlayer.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Camera/PlayerCameraManager.h"
#include "HAL/FileManager.h"
#include "HAL/IConsoleManager.h"
#include "ImageUtils.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "RenderingThread.h"
#include "Serialization/JsonSerializer.h"
#if WITH_EDITOR
#include "AssetCompilingManager.h"
#endif

namespace
{
struct FBoltSlapCaseSpec
{
    const TCHAR* Name;
    const TCHAR* Definition;
    const TCHAR* Body;
    const TCHAR* Underbarrel;
    const TCHAR* Magazine;
    const TCHAR* Optic;
    bool bCaptureFrames;
};

void WriteRenderTargetPNG(UTextureRenderTarget2D* Target, const FString& Path)
{
    if (!Target) return;
    FTextureRenderTargetResource* Res = Target->GameThread_GetRenderTargetResource();
    if (!Res) return;
    TArray<FColor> Pixels;
    FReadSurfaceDataFlags Flags(RCM_UNorm, CubeFace_MAX);
    Flags.SetLinearToGamma(false);
    if (!Res->ReadPixels(Pixels, Flags)) return;
    for (FColor& C : Pixels) C.A = 255;
    TArray64<uint8> PNG;
    FImageUtils::PNGCompressImageArray(Target->SizeX, Target->SizeY, TArrayView64<const FColor>(Pixels), PNG);
    FFileHelper::SaveArrayToFile(PNG, *Path);
}

void SpawnReferenceRange(UWorld* World)
{
    auto* CubeMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
    auto* BaseMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
    if (!World || !CubeMesh) return;

    auto* Stage = World->SpawnActor<AActor>();
    auto* Root = NewObject<USceneComponent>(Stage, TEXT("StageRoot"));
    Stage->SetRootComponent(Root);
    Root->RegisterComponent();

    auto* Sun = NewObject<UDirectionalLightComponent>(Stage, TEXT("Sun"));
    Sun->SetupAttachment(Root);
    Sun->SetRelativeRotation(FRotator(-38.f, -35.f, 0.f));
    Sun->SetIntensity(6.5f);
    Sun->SetCastShadows(false);
    Sun->RegisterComponent();

    auto* Sky = NewObject<USkyLightComponent>(Stage, TEXT("Sky"));
    Sky->SetupAttachment(Root);
    Sky->SetIntensity(2.2f);
    Sky->bRealTimeCapture = false;
    Sky->SetCastShadows(false);
    Sky->RegisterComponent();

    auto AddBox = [&](const TCHAR* Label, const FVector& Loc, const FVector& Scale, const FLinearColor& Color)
    {
        auto* Comp = NewObject<UStaticMeshComponent>(Stage, Label);
        Comp->SetupAttachment(Root);
        Comp->SetStaticMesh(CubeMesh);
        Comp->SetRelativeLocation(Loc);
        Comp->SetRelativeScale3D(Scale);
        Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        if (BaseMat)
        {
            auto* MID = UMaterialInstanceDynamic::Create(BaseMat, Stage);
            MID->SetVectorParameterValue(TEXT("Color"), Color);
            Comp->SetMaterial(0, MID);
        }
        Comp->RegisterComponent();
    };

    // High-contrast grid backdrop + vertical reference posts so even 0.3 deg screen shake is unmistakable
    AddBox(TEXT("Floor"), FVector(400.f, 0.f, -20.f), FVector(12.f, 12.f, 0.2f), FLinearColor(0.24f, 0.26f, 0.30f));
    AddBox(TEXT("BackWall"), FVector(760.f, 0.f, 220.f), FVector(0.2f, 12.f, 6.f), FLinearColor(0.18f, 0.22f, 0.28f));
    for (int32 I = -3; I <= 3; ++I)
    {
        const FLinearColor PostCol = (I == 0) ? FLinearColor(0.90f, 0.22f, 0.16f) : FLinearColor(0.82f, 0.84f, 0.88f);
        AddBox(*FString::Printf(TEXT("Post_%d"), I + 3), FVector(520.f, I * 85.f, 150.f), FVector(0.08f, 0.08f, 3.2f), PostCol);
    }
    for (int32 J = 0; J <= 3; ++J)
    {
        AddBox(*FString::Printf(TEXT("Bar_%d"), J), FVector(525.f, 0.f, 40.f + J * 70.f), FVector(0.06f, 6.2f, 0.06f), FLinearColor(0.95f, 0.72f, 0.15f));
    }
}
} // namespace

int32 UWeaponEquipCameraAuditCommandlet::RunBoltSlapReview(const FString& Params)
{
    FString OutDir = TEXT("F:/FPSGAMEData/ArtReviews/M4HK416ReloadFix_20261214/BoltSlapQA");
    FParse::Value(*Params, TEXT("Out="), OutDir);
    IFileManager::Get().MakeDirectory(*OutDir, true);

    const bool bRealSaveForensic = FParse::Param(*Params, TEXT("RealSaveForensic"));
    const FString RunGuid = FGuid::NewGuid().ToString(EGuidFormats::Digits);
    const FString ProfileSuffix = (bRealSaveForensic ? TEXT("RealSaveForensic_") : TEXT("BoltSlapQA_")) + RunGuid;
    const FString SaveDir = FPaths::ProjectSavedDir() / TEXT("SaveGames");
    TArray<FString> CleanupSaveFiles;
    if (bRealSaveForensic)
    {
        for (const TCHAR* Suffix : {TEXT("_A.sav"), TEXT("_A.sha1"), TEXT("_B.sav"), TEXT("_B.sha1")})
        {
            const FString Src = SaveDir / (TEXT("ColdSteelPlayer_PIE_0") + FString(Suffix));
            const FString Dst = SaveDir / (TEXT("ColdSteel_") + ProfileSuffix + FString(Suffix));
            if (IFileManager::Get().FileExists(*Src))
            {
                IFileManager::Get().Copy(*Dst, *Src, true, true);
                CleanupSaveFiles.Add(Dst);
            }
        }
    }

    const FString Original = FCommandLine::Get();
    FCommandLine::Set(*(TEXT("WeaponEquipCameraAudit -ColdSteelProfile=") + ProfileSuffix));
    if (auto* V = IConsoleManager::Get().FindConsoleVariable(TEXT("fps.body.AsyncPreload")))
        V->Set(0, ECVF_SetByCode);

    auto* GI = NewObject<UGameInstance>(GEngine);
    GI->AddToRoot();
    GI->InitializeStandalone(TEXT("BoltSlapQAWorld"));
    auto* World = GI->GetWorld();
    auto* Model = GI->GetSubsystem<UColdSteelStatusModel>();
    if (!World || !Model || !Model->IsAudit())
        return 3;

    const bool bRender = FApp::CanEverRender() && !FParse::Param(*Params, TEXT("NoRender"));
    if (bRender)
        SpawnReferenceRange(World);

    auto* Pawn = World->SpawnActor<AFPSGAMECharacter>(FVector(0.f, 0.f, 96.f), FRotator::ZeroRotator);
    auto* PC = World->SpawnActor<APlayerController>();
    PC->SetAsLocalPlayerController();
    PC->Possess(Pawn);
    auto* Local = NewObject<ULocalPlayer>(GEngine);
    GI->AddLocalPlayer(Local, FPlatformUserId::CreateFromInternalId(0));
    PC->SetPlayer(Local);
    if (!PC->PlayerCameraManager)
    {
        PC->PlayerCameraManager = World->SpawnActor<APlayerCameraManager>();
        PC->PlayerCameraManager->InitializeFor(PC);
    }
    PC->SetViewTarget(Pawn);
    PC->SetControlRotation(FRotator::ZeroRotator);
    Pawn->DispatchBeginPlay();
    Model->AttachPawn(Pawn);
    Pawn->FirstPersonCamera->Activate(true);
    Pawn->SetActorTickEnabled(true);
    Pawn->GetCharacterMovement()->SetComponentTickEnabled(false);
    Pawn->GetCharacterMovement()->SetMovementMode(MOVE_None);
    Pawn->bWasGrounded = false;

    AActor* CaptureActor = nullptr;
    USceneCaptureComponent2D* Capture = nullptr;
    UTextureRenderTarget2D* RT = nullptr;
    if (bRender)
    {
        RT = NewObject<UTextureRenderTarget2D>(World);
        RT->RenderTargetFormat = RTF_RGBA8_SRGB;
        RT->InitAutoFormat(640, 360);
        RT->UpdateResourceImmediate(true);
        CaptureActor = World->SpawnActor<AActor>();
        Capture = NewObject<USceneCaptureComponent2D>(CaptureActor, TEXT("Capture1P"));
        CaptureActor->SetRootComponent(Capture);
        Capture->TextureTarget = RT;
        Capture->CaptureSource = ESceneCaptureSource::SCS_FinalToneCurveHDR;
        Capture->bCaptureEveryFrame = false;
        Capture->bCaptureOnMovement = false;
        Capture->ShowFlags.SetMotionBlur(false);
        Capture->ShowFlags.SetTemporalAA(false);
        Capture->RegisterComponent();
    }

    auto* Body = Pawn->FindComponentByClass<UFPSPlayerBodyComponent>();
    const auto StepReal = [&](float Dt)
    {
        ++GFrameCounter;
        World->Tick(LEVELTICK_TimeOnly, Dt);
        // Run the ACTUAL production AFPSGAMECharacter::Tick + PlayerCameraManager::UpdateCamera!
        Pawn->Tick(Dt);
        if (Pawn->AKMViewmodel)
        {
            Pawn->AKMViewmodel->TickAnimation(Dt, false);
            Pawn->AKMViewmodel->RefreshBoneTransforms();
            Pawn->AKMViewmodel->UpdateChildTransforms();
        }
        if (auto* C = Pawn->FindComponentByClass<UFPSArmJointCorrectiveComponent>())
            C->TickComponent(Dt, LEVELTICK_All, nullptr);
        if (Body)
            Body->TickComponent(Dt, LEVELTICK_All, nullptr);
        if (PC->PlayerCameraManager)
            PC->PlayerCameraManager->UpdateCamera(Dt);
    };

#include "MW19InspectGripAudit.inl"
    if (FParse::Param(*Params, TEXT("M16IdleAudit")))
    {
        if (RT)
        {
            RT->InitAutoFormat(1280, 720);
            RT->UpdateResourceImmediate(true);
        }
        auto* Outfit = Pawn->FindComponentByClass<UFPSModularOutfitComponent>();
        auto StepAll = [&](int32 Count)
        {
            for (int32 I = 0; I < Count; ++I)
            {
                StepReal(1.f / 60.f);
                if (Outfit)
                    Outfit->TickComponent(1.f / 60.f, LEVELTICK_All, nullptr);
            }
        };
        auto MakeEq = [&](const TCHAR* Def, int32 Cell)
        {
            auto It = Model->CreateItem(Def);
            It.Place = 1;
            It.Cell = Cell;
            return It;
        };
        TArray<TSharedPtr<FJsonValue>> AuditRows;
        struct FM16AuditCase { const TCHAR* Name; bool bDawn; bool bFullOutfit; bool bHideBody; };
        const FM16AuditCase AuditCases[] = {
            {TEXT("01_dawn_full_loadout"), true, true, false},
            {TEXT("02_dawn_bare_arms"), true, false, false},
            {TEXT("03_factory_full_loadout"), false, true, false},
            {TEXT("04_dawn_only_vm"), true, true, true},
        };
        for (const auto& AC : AuditCases)
        {
            auto Seed = Model->Snapshot();
            Seed.Items.Reset();
            Seed.ActiveWeaponSlot = 6;
            Seed.ActiveProductionTool.Reset();
            auto W = Model->CreateItem(TEXT("ue_m16a2"));
            W.Place = 1; W.Cell = 6; W.Magazine = 60;
            TSharedPtr<FJsonObject> Data;
            FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(W.Data), Data);
            if (!Data) Data = MakeShared<FJsonObject>();
            auto Parts = MakeShared<FJsonObject>();
            if (AC.bDawn) Parts->SetStringField(TEXT("body"), TEXT("m16a2_dawn_verdict_system"));
            Parts->SetStringField(TEXT("muzzle"), TEXT("titanium_brake"));
            Parts->SetStringField(TEXT("magazine"), TEXT("large_drum"));
            Parts->SetStringField(TEXT("stock"), TEXT("legendary_adjustable_tactical_stock"));
            Parts->SetStringField(TEXT("reargrip"), TEXT("stable_antislip_reargrip"));
            Parts->SetStringField(TEXT("optic"), TEXT("panoramic_red_dot"));
            Parts->SetStringField(TEXT("underbarrel"), TEXT("tactical_vertical_foregrip"));
            Parts->SetStringField(TEXT("tactical"), TEXT("blessed_laser"));
            Data->SetObjectField(TEXT("gunsmith_parts"), Parts);
            W.Data.Reset();
            FJsonSerializer::Serialize(Data.ToSharedRef(), TJsonWriterFactory<>::Create(&W.Data));
            Seed.Items.Add(W);
            if (AC.bFullOutfit)
            {
                Seed.Items.Add(MakeEq(TEXT("ue_heavy_tactical_helmet"), 1));
                Seed.Items.Add(MakeEq(TEXT("ue_heavy_tactical_gloves"), 3));
                Seed.Items.Add(MakeEq(TEXT("ue_wooden_buckler"), 5));
                Seed.Items.Add(MakeEq(TEXT("ue_heavy_tactical_vest"), 7));
                Seed.Items.Add(MakeEq(TEXT("ue_special_duty_backpack"), 9));
                Seed.Items.Add(MakeEq(TEXT("ue_tactical_magazine_belt"), 10));
                Seed.Items.Add(MakeEq(TEXT("ue_heavy_tactical_boots"), 13));
                Seed.Items.Add(MakeEq(TEXT("ue_heavy_tactical_pants"), 15));
            }
            Model->CommitState(Seed);
            FlushAsyncLoading();
#if WITH_EDITOR
            FAssetCompilingManager::Get().FinishAllCompilation();
#endif
            StepAll(90);
            FlushAsyncLoading();
            StepAll(30);

            const FMinimalViewInfo View = PC->PlayerCameraManager
                ? PC->PlayerCameraManager->GetCameraCacheView()
                : FMinimalViewInfo();
            const FTransform CamT(View.Rotation, View.Location);

            TArray<UPrimitiveComponent*> AllPrims;
            Pawn->GetComponents<UPrimitiveComponent>(AllPrims);
            TArray<AActor*> AttachedActors;
            Pawn->GetAttachedActors(AttachedActors, true, true);
            for (AActor* AA : AttachedActors)
                if (IsValid(AA)) AA->GetComponents<UPrimitiveComponent>(AllPrims, true);

            TArray<UPrimitiveComponent*> RestoredOwnerOnly;
            TArray<TSharedPtr<FJsonValue>> PrimRows;
            if (Capture) Capture->HiddenComponents.Reset();
            for (UPrimitiveComponent* Prim : AllPrims)
            {
                if (!IsValid(Prim)) continue;
                const bool bIsBodyTree = Body && Body->GetBodyMesh() && (Prim == Body->GetBodyMesh() || Prim->IsAttachedTo(Body->GetBodyMesh()));
                if (Prim->bOwnerNoSee || (AC.bHideBody && bIsBodyTree))
                {
                    if (Capture) Capture->HideComponent(Prim);
                    continue;
                }
                if (!Prim->IsVisible() || Prim->bHiddenInGame) continue;
                if (Prim->bOnlyOwnerSee)
                {
                    Prim->SetOnlyOwnerSee(false);
                    RestoredOwnerOnly.Add(Prim);
                }
                FString AssetName;
                if (const auto* SM = Cast<UStaticMeshComponent>(Prim)) AssetName = GetNameSafe(SM->GetStaticMesh());
                else if (const auto* SK = Cast<USkeletalMeshComponent>(Prim)) AssetName = GetNameSafe(SK->GetSkeletalMeshAsset());
                const FBoxSphereBounds B = Prim->Bounds;
                const FBox WorldBox = B.GetBox();
                FVector CMin(FLT_MAX), CMax(-FLT_MAX);
                for (int32 C = 0; C < 8; ++C)
                {
                    const FVector Corner(
                        (C & 1) ? WorldBox.Max.X : WorldBox.Min.X,
                        (C & 2) ? WorldBox.Max.Y : WorldBox.Min.Y,
                        (C & 4) ? WorldBox.Max.Z : WorldBox.Min.Z);
                    const FVector LocalPt = CamT.InverseTransformPosition(Corner);
                    CMin = CMin.ComponentMin(LocalPt);
                    CMax = CMax.ComponentMax(LocalPt);
                }
                auto PR = MakeShared<FJsonObject>();
                PR->SetStringField(TEXT("comp"), Prim->GetName());
                PR->SetStringField(TEXT("asset"), AssetName);
                PR->SetStringField(TEXT("parent"), GetNameSafe(Prim->GetAttachParent()));
                PR->SetStringField(TEXT("socket"), Prim->GetAttachSocketName().ToString());
                PR->SetBoolField(TEXT("only_owner_see"), RestoredOwnerOnly.Contains(Prim));
                PR->SetBoolField(TEXT("owner_no_see"), Prim->bOwnerNoSee);
                PR->SetStringField(TEXT("cam_min"), FString::Printf(TEXT("%.1f,%.1f,%.1f"), CMin.X, CMin.Y, CMin.Z));
                PR->SetStringField(TEXT("cam_max"), FString::Printf(TEXT("%.1f,%.1f,%.1f"), CMax.X, CMax.Y, CMax.Z));
                PrimRows.Add(MakeShared<FJsonValueObject>(PR));
            }
            if (bRender && Capture)
            {
                Capture->SetWorldLocationAndRotation(View.Location, View.Rotation);
                Capture->FOVAngle = View.FOV;
                Capture->CaptureScene();
                FlushRenderingCommands();
                WriteRenderTargetPNG(RT, OutDir / FString::Printf(TEXT("%s.png"), AC.Name));
            }
            for (UPrimitiveComponent* Prim : RestoredOwnerOnly)
                Prim->SetOnlyOwnerSee(true);

            auto CR = MakeShared<FJsonObject>();
            CR->SetStringField(TEXT("case"), AC.Name);
            CR->SetStringField(TEXT("cam_loc"), View.Location.ToCompactString());
            CR->SetNumberField(TEXT("cam_fov"), View.FOV);
            CR->SetArrayField(TEXT("visible_prims"), PrimRows);
            AuditRows.Add(MakeShared<FJsonValueObject>(CR));
            UE_LOG(LogTemp, Warning, TEXT("M16_IDLE_AUDIT case=%s visible_prims=%d"), AC.Name, PrimRows.Num());
        }
        auto Report = MakeShared<FJsonObject>();
        Report->SetArrayField(TEXT("cases"), AuditRows);
        FString Json;
        FJsonSerializer::Serialize(Report, TJsonWriterFactory<>::Create(&Json));
        FFileHelper::SaveStringToFile(Json, *(OutDir / TEXT("m16_idle_audit.json")));

        if (Pawn->HasActorBegunPlay()) Pawn->EndPlay(EEndPlayReason::Quit);
        GI->Shutdown();
        GEngine->DestroyWorldContext(World);
        World->DestroyWorld(false);
        GI->RemoveFromRoot();
        FCommandLine::Set(*Original);
        return 0;
    }

    if (bRealSaveForensic)
    {
        // Real-world reproduction using an isolated copy of the user's actual 251-item PIE save:
        // tests BOTH ue_hk416 (Cell 6, Heavy Hydraulic + Angled) and ue_m4a1 (bag, Energy Accelerator + Vertical),
        // with BOTH real wall-clock hitch-fed 30 fps PIE stepping AND fixed 60 fps baseline!
        auto RunForensicCase = [&](const TCHAR* CaseLabel, const TCHAR* WeaponDef, bool bSimulateRealHitchAt30Fps, float InjectF116HitchSec = 0.f)
        {
            Pawn->AimReleased();
            Pawn->FireReleased();
            auto State = Model->Snapshot();
            State.ActiveWeaponSlot = 6;
            State.ActiveProductionTool.Reset();

            // Locate the real weapon in the user's 251-item save and place it in Slot 1 (Cell 6) with Magazine = 0
            int32 TargetIdx = State.Items.IndexOfByPredicate([&](const FColdSteelItem& It) { return It.Definition == WeaponDef && It.Place == 1 && It.Cell == 6; });
            if (TargetIdx == INDEX_NONE)
                TargetIdx = State.Items.IndexOfByPredicate([&](const FColdSteelItem& It) { return It.Definition == WeaponDef; });
            if (TargetIdx == INDEX_NONE)
            {
                UE_LOG(LogTemp, Error, TEXT("REALSAVE_FORENSIC missing %s in copied save (items=%d)"), WeaponDef, State.Items.Num());
                return;
            }
            if (State.Items[TargetIdx].Place != 1 || State.Items[TargetIdx].Cell != 6)
            {
                // Safely remove existing Slot 1 weapon and move TargetIdx into Slot 1 (Cell 6)
                FColdSteelItem MovedGun = State.Items[TargetIdx];
                State.Items.RemoveAt(TargetIdx);
                const int32 PrevIdx2 = State.Items.IndexOfByPredicate([](const FColdSteelItem& It) { return It.Place == 1 && It.Cell == 6; });
                if (PrevIdx2 != INDEX_NONE)
                {
                    FColdSteelItem OldGun = State.Items[PrevIdx2];
                    State.Items.RemoveAt(PrevIdx2);
                    OldGun.Place = 0; OldGun.Cell = -1; OldGun.Container.Reset(); OldGun.BackpackCell = -1;
                    ColdSteelInventory::Insert(State.Items, OldGun);
                }
                MovedGun.Place = 1; MovedGun.Cell = 6; MovedGun.Container.Reset(); MovedGun.BackpackCell = -1;
                MovedGun.Magazine = 0; MovedGun.VirtualMagazineAmmo = 0;
                State.Items.Add(MovedGun);
            }
            else
            {
                State.Items[TargetIdx].Magazine = 0;
                State.Items[TargetIdx].VirtualMagazineAmmo = 0;
            }
            State.AmmoPouch.FindOrAdd(TEXT("ammo_556")) = FMath::Max<int64>(300, State.AmmoPouch.FindRef(TEXT("ammo_556")));
            const double TSeed0 = FPlatformTime::Seconds();
            const bool bSeedOk = Model->CommitState(State);
            const double SeedMs = (FPlatformTime::Seconds() - TSeed0) * 1000.0;
            UE_LOG(LogTemp, Display, TEXT("REALSAVE_FORENSIC_SEED case=%s seed_ok=%d seed_ms=%.1f msg=%s"),
                CaseLabel, bSeedOk ? 1 : 0, SeedMs, *Model->ResultMessage());
#if WITH_EDITOR
            FAssetCompilingManager::Get().FinishAllCompilation();
#endif
            for (int32 Warm = 0; Warm < 60; ++Warm)
                StepReal(1.f / 60.f);

            FMinimalViewInfo IdleView;
            Pawn->CalcCamera(1.f / 60.f, IdleView);
            const FRotator BaseCamRot = IdleView.Rotation;
            const float BaseCamFOV = IdleView.FOV;

            Pawn->ReloadPressed();
            const bool bStarted = Pawn->IsReloading() && Pawn->bPendingEmptyReload;
            const FString ClipName = GetNameSafe(Pawn->ActiveActionAnimation);
            const float ClipLen = Pawn->ActiveActionAnimation ? Pawn->ActiveActionAnimation->GetPlayLength() : 0.f;
            const float StateDur = Pawn->WeaponStateDuration;
            const float SourceEnd = Pawn->ReloadSourceTime(StateDur);

            UE_LOG(LogTemp, Display,
                TEXT("REALSAVE_FORENSIC_START case=%s items=%d seed_ok=%d seed_ms=%.1f started=%d clip=%s len=%.3f state_dur=%.3f play_rate=%.2f post_f116_real_ms=%.1f"),
                CaseLabel, Model->Snapshot().Items.Num(), bSeedOk ? 1 : 0, SeedMs, bStarted ? 1 : 0,
                *ClipName, ClipLen, StateDur, ClipLen / FMath::Max(0.01f, StateDur),
                (SourceEnd - 116.f / 60.f) / FMath::Max(0.01f, SourceEnd) * StateDur * 1000.f);

            double MaxTickMs = 0., F54TickMs = 0., F116TickMs = 0.;
            double MaxSlapPitch = 0., MaxSlapRoll = 0., MaxSlapYaw = 0., MaxSlapFOV = 0.;
            int32 SlapFramesRendered = 0;
            bool bPrevNeedsCycle = false;
            bool bPrevCommitted = false;
            float LastSrcBeforeFinish = 0.f;
            float NextDt = bSimulateRealHitchAt30Fps ? (1.f / 30.f) : (1.f / 60.f);
            FString TraceCsv = TEXT("frame,dt,wall_ms,elapsed,src_t,reloading,empty,committed,needs_cycle,action_alpha,framing_alpha,cam_dpitch,cam_dyaw,cam_droll,cam_dfov\n");

            for (int32 Frame = 0; Frame < 260; ++Frame)
            {
                const float UseDt = NextDt;
                const bool WasCommitted = Pawn->bReloadAmmoCommitted;
                const bool WasNeedsCycle = Pawn->NeedsReloadCycle();

                const double T0 = FPlatformTime::Seconds();
                StepReal(UseDt);
                const double WallMs = (FPlatformTime::Seconds() - T0) * 1000.0;

                const bool NowCommitted = Pawn->bReloadAmmoCommitted;
                const bool NowNeedsCycle = Pawn->NeedsReloadCycle();
                if (!WasCommitted && NowCommitted) F54TickMs = WallMs;
                if (WasNeedsCycle && !NowNeedsCycle) F116TickMs = WallMs;
                MaxTickMs = FMath::Max(MaxTickMs, WallMs);

                const FMinimalViewInfo View = PC->PlayerCameraManager
                    ? PC->PlayerCameraManager->GetCameraCacheView()
                    : FMinimalViewInfo();
                const FRotator CamDelta = (View.Rotation - BaseCamRot).GetNormalized();
                const float FOVDelta = View.FOV - BaseCamFOV;
                const float SrcT = Pawn->IsReloading() ? Pawn->ReloadSourceTime(Pawn->WeaponStateElapsed) : SourceEnd;
                const float ActAlpha = Pawn->GunplayAnimation ? Pawn->GunplayAnimation->ActionAlpha : 0.f;
                if (Pawn->IsReloading())
                    LastSrcBeforeFinish = SrcT;

                if (Pawn->IsReloading() && SrcT >= 1.933f && SrcT <= 2.55f)
                {
                    ++SlapFramesRendered;
                    MaxSlapPitch = FMath::Max(MaxSlapPitch, FMath::Abs(double(CamDelta.Pitch)));
                    MaxSlapYaw = FMath::Max(MaxSlapYaw, FMath::Abs(double(CamDelta.Yaw)));
                    MaxSlapRoll = FMath::Max(MaxSlapRoll, FMath::Abs(double(CamDelta.Roll)));
                    MaxSlapFOV = FMath::Max(MaxSlapFOV, FMath::Abs(double(FOVDelta)));
                }

                TraceCsv += FString::Printf(
                    TEXT("%d,%.4f,%.2f,%.4f,%.4f,%d,%d,%d,%d,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f\n"),
                    Frame, UseDt, WallMs, Pawn->WeaponStateElapsed, SrcT,
                    Pawn->IsReloading() ? 1 : 0, Pawn->bPendingEmptyReload ? 1 : 0,
                    NowCommitted ? 1 : 0, NowNeedsCycle ? 1 : 0,
                    ActAlpha, Pawn->M4ActionFramingAlpha,
                    CamDelta.Pitch, CamDelta.Yaw, CamDelta.Roll, FOVDelta);

                if (!Pawn->IsReloading() && Frame > 5)
                {
                    UE_LOG(LogTemp, Display,
                        TEXT("REALSAVE_FORENSIC_END case=%s finish_frame=%d last_src=%.3f f54_ms=%.1f f116_ms=%.1f max_ms=%.1f slap_frames=%d peak_cam=(P=%.2f Y=%.2f R=%.2f FOV=%.2f)"),
                        CaseLabel, Frame, LastSrcBeforeFinish, F54TickMs, F116TickMs, MaxTickMs,
                        SlapFramesRendered, MaxSlapPitch, MaxSlapYaw, MaxSlapRoll, MaxSlapFOV);
                    break;
                }

                // In live UE PIE, a GameThread stall on frame N feeds directly into frame N+1's DeltaSeconds (clamped by MaxDeltaTime=0.4s)!
                if (bSimulateRealHitchAt30Fps)
                {
                    float StallSec = static_cast<float>(WallMs / 1000.0);
                    if (InjectF116HitchSec > 0.f && WasNeedsCycle && !NowNeedsCycle)
                        StallSec = FMath::Max(StallSec, InjectF116HitchSec);
                    NextDt = FMath::Clamp(FMath::Max(1.f / 30.f, StallSec), 1.f / 60.f, 0.40f);
                }
                else
                    NextDt = 1.f / 60.f;
                bPrevCommitted = NowCommitted;
                bPrevNeedsCycle = NowNeedsCycle;
            }
            FFileHelper::SaveStringToFile(TraceCsv, *(OutDir / FString::Printf(TEXT("forensic_%s.csv"), CaseLabel)));
        };

        RunForensicCase(TEXT("hk416_realsave_30fps_realhitch"), TEXT("ue_hk416"), true);
        RunForensicCase(TEXT("m4a1_realsave_30fps_realhitch"),  TEXT("ue_m4a1"),  true);
        RunForensicCase(TEXT("hk416_realsave_30fps_gc350ms"),   TEXT("ue_hk416"), true, 0.35f);
        RunForensicCase(TEXT("hk416_realsave_60fps_fixed"),     TEXT("ue_hk416"), false);

        if (Pawn->HasActorBegunPlay()) Pawn->EndPlay(EEndPlayReason::Quit);
        GI->Shutdown();
        GEngine->DestroyWorldContext(World);
        World->DestroyWorld(false);
        GI->RemoveFromRoot();
        FCommandLine::Set(*Original);
        for (const FString& F : CleanupSaveFiles)
            IFileManager::Get().Delete(*F, false, true, true);
        return 0;
    }

    const FBoltSlapCaseSpec Cases[] = {
        {TEXT("hk416_heavyhydraulic_angled"), TEXT("ue_hk416"), TEXT("hk416_heavy_hydraulic_system"), TEXT("angled_foregrip"), TEXT(""), TEXT("kv_scope_4x"), true},
        {TEXT("hk416_silenthunter_angled"),   TEXT("ue_hk416"), TEXT("hk416_silent_hunter_system"),   TEXT("angled_foregrip"), TEXT(""), TEXT("kv_scope_4x"), false},
        {TEXT("m4a1_energyaccel_vertical"),   TEXT("ue_m4a1"),  TEXT("m4a1_energy_accelerator_system"), TEXT("tactical_vertical_foregrip"), TEXT("m4a1_energy_accel_ext_magazine"), TEXT("holographic"), true},
        {TEXT("m4a1_factory"),                TEXT("ue_m4a1"),  TEXT(""),                              TEXT(""),                TEXT(""), TEXT(""),            false},
        {TEXT("m4a1_drum"),                   TEXT("ue_m4a1"),  TEXT(""),                              TEXT(""),                TEXT("large_drum"), TEXT(""),  false},
    };

    TArray<TSharedPtr<FJsonValue>> CaseRows;
    for (const FBoltSlapCaseSpec& Spec : Cases)
    {
        Pawn->AimReleased();
        Pawn->FireReleased();
        auto Seed = Model->Snapshot();
        Seed.Items.Reset();
        Seed.ActiveWeaponSlot = 6;
        Seed.ActiveProductionTool.Reset();
        auto W = Model->CreateItem(Spec.Definition);
        W.Place = 1;
        W.Cell = 6;
        W.Magazine = 0; // Empty mag -> empty reload
        TSharedPtr<FJsonObject> Data;
        FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(W.Data), Data);
        if (!Data) Data = MakeShared<FJsonObject>();
        auto Parts = MakeShared<FJsonObject>();
        if (Spec.Body[0])        Parts->SetStringField(TEXT("body"), Spec.Body);
        if (Spec.Underbarrel[0]) Parts->SetStringField(TEXT("underbarrel"), Spec.Underbarrel);
        if (Spec.Magazine[0])    Parts->SetStringField(TEXT("magazine"), Spec.Magazine);
        if (Spec.Optic[0])       Parts->SetStringField(TEXT("optic"), Spec.Optic);
        Data->SetObjectField(TEXT("gunsmith_parts"), Parts);
        W.Data.Reset();
        FJsonSerializer::Serialize(Data.ToSharedRef(), TJsonWriterFactory<>::Create(&W.Data));
        Seed.Items.Add(W);
        auto Ammo = Model->CreateItem(TEXT("ammo_556"), 300);
        Ammo.Place = 0;
        Ammo.Cell = 0;
        Seed.Items.Add(Ammo);
        Model->CommitState(Seed);
#if WITH_EDITOR
        FAssetCompilingManager::Get().FinishAllCompilation();
#endif
        for (int32 Warm = 0; Warm < 90; ++Warm)
            StepReal(1.f / 60.f);

        // Baseline idle CalcCamera
        FMinimalViewInfo IdleView;
        Pawn->CalcCamera(1.f / 60.f, IdleView);
        const FVector BaseCamLoc = IdleView.Location;
        const FRotator BaseCamRot = IdleView.Rotation;
        const float BaseCamFOV = IdleView.FOV;

        Pawn->ReloadPressed();
        const bool bStarted = Pawn->IsReloading() && Pawn->bPendingEmptyReload;
        const FString ClipName = GetNameSafe(Pawn->ActiveActionAnimation);
        const float ClipLen = Pawn->ActiveActionAnimation ? Pawn->ActiveActionAnimation->GetPlayLength() : 0.f;
        const float StateDur = Pawn->WeaponStateDuration;
        const float SourceEnd = Pawn->ReloadSourceTime(StateDur);
        const bool bSup = M4HK416BoltSlapPresentation::SupportsWeapon(Pawn->ActiveInventoryWeaponDefinition);

        FString Csv = TEXT("frame,elapsed,src_time,src_end,reloading,empty,slap_eval,")
                      TEXT("cam_dpitch,cam_dyaw,cam_droll,cam_dx,cam_dy,cam_dz,cam_dfov,")
                      TEXT("add_pitch,add_yaw,add_roll,")
                      TEXT("vm_x,vm_y,vm_z,vm_pitch,vm_yaw,vm_roll,")
                      TEXT("wpn_cam_x,wpn_cam_y,wpn_cam_z,wpn_cam_pitch,wpn_cam_yaw,wpn_cam_roll\n");

        double MaxCamPitch = 0., MaxCamYaw = 0., MaxCamRoll = 0., MaxCamDisp = 0., MaxCamFOV = 0.;
        double MinCamPitch = 0., PosCamPitch = 0., MinCamRoll = 0., PosCamRoll = 0.;
        int32 CamRollReversals = 0, CamPitchReversals = 0;
        double PrevCamRoll = 0., PrevCamPitch = 0.;
        bool bPrevCamValid = false;
        double MaxAddRot = 0.;
        double MaxVMDisp = 0., MaxVMRoll = 0., MaxVMPitch = 0.;
        double MaxWpnDeltaAngle = 0.;
        bool bSlapTriggered = false;
        FVector PreSlapVMLoc = FVector::ZeroVector;
        FRotator PreSlapVMRot = FRotator::ZeroRotator;
        FQuat PreSlapWpnQ = FQuat::Identity;
        bool bHasPreSlap = false;

        const FString FrameDir = OutDir / FString::Printf(TEXT("frames_%s"), Spec.Name);
        if (bRender && Spec.bCaptureFrames)
            IFileManager::Get().MakeDirectory(*FrameDir, true);

        int32 CapIdx = 0;
        const float Dt = 1.f / 60.f;
        for (int32 Frame = 0; Frame < 300; ++Frame)
        {
            StepReal(Dt);
            const FMinimalViewInfo View = PC->PlayerCameraManager
                ? PC->PlayerCameraManager->GetCameraCacheView()
                : FMinimalViewInfo();

            const float SrcT = Pawn->IsReloading() ? Pawn->ReloadSourceTime(Pawn->WeaponStateElapsed) : SourceEnd;
            const float SrcE = Pawn->IsReloading() ? Pawn->ReloadSourceTime(Pawn->WeaponStateDuration) : SourceEnd;

            FVector TestLoc; FRotator TestRot; float TestFOV = 0.f;
            const bool bEval = Pawn->IsReloading() && Pawn->ActiveActionAnimation
                && M4HK416BoltSlapPresentation::EvaluateCamera(SrcT, SrcE, Pawn->bDrumInstalled, Pawn->CameraADSFactor, TestLoc, TestRot, TestFOV, Pawn->WeaponStateDuration, Pawn->bPendingEmptyReload);
            bSlapTriggered |= (bEval && SrcT >= 1.933f && SrcT <= 2.55f);

            const FRotator CamDelta = (View.Rotation - BaseCamRot).GetNormalized();
            const FVector CamDisp = View.Location - BaseCamLoc;
            const float FOVDelta = View.FOV - BaseCamFOV;

            FTransform AddT; float AddFov = 0.f;
            Pawn->FirstPersonCamera->GetAdditiveOffset(AddT, AddFov);
            const FRotator AddR = AddT.GetRotation().Rotator();

            const FVector VMLoc = Pawn->AKMViewmodel->GetRelativeLocation();
            const FRotator VMRot = Pawn->AKMViewmodel->GetRelativeRotation();
            const FTransform WpnInCam = Pawn->AKMViewmodel->GetSocketTransform(TEXT("WPN_root"))
                .GetRelativeTransform(Pawn->FirstPersonCamera->GetComponentTransform());
            const FVector WpnLoc = WpnInCam.GetLocation();
            const FRotator WpnRot = WpnInCam.GetRotation().Rotator();

            if (SrcT >= 1.90f && SrcT <= 1.933f && !bHasPreSlap)
            {
                PreSlapVMLoc = VMLoc;
                PreSlapVMRot = VMRot;
                PreSlapWpnQ = WpnInCam.GetRotation();
                bHasPreSlap = true;
            }
            if (SrcT >= 1.933f && SrcT <= 2.55f)
            {
                MaxCamPitch = FMath::Max(MaxCamPitch, FMath::Abs(CamDelta.Pitch));
                MaxCamYaw = FMath::Max(MaxCamYaw, FMath::Abs(CamDelta.Yaw));
                MaxCamRoll = FMath::Max(MaxCamRoll, FMath::Abs(CamDelta.Roll));
                MinCamPitch = FMath::Min(MinCamPitch, double(CamDelta.Pitch));
                PosCamPitch = FMath::Max(PosCamPitch, double(CamDelta.Pitch));
                MinCamRoll = FMath::Min(MinCamRoll, double(CamDelta.Roll));
                PosCamRoll = FMath::Max(PosCamRoll, double(CamDelta.Roll));
                if (bPrevCamValid)
                {
                    if (PrevCamRoll * CamDelta.Roll < -0.02) ++CamRollReversals;
                    if (PrevCamPitch * CamDelta.Pitch < -0.02) ++CamPitchReversals;
                }
                if (FMath::Abs(CamDelta.Roll) > 0.15) PrevCamRoll = CamDelta.Roll;
                if (FMath::Abs(CamDelta.Pitch) > 0.15) PrevCamPitch = CamDelta.Pitch;
                bPrevCamValid = true;
                MaxCamDisp = FMath::Max(MaxCamDisp, CamDisp.Size());
                MaxCamFOV = FMath::Max(MaxCamFOV, double(FMath::Abs(FOVDelta)));
                MaxAddRot = FMath::Max(MaxAddRot, FMath::RadiansToDegrees(AddT.GetRotation().AngularDistance(FQuat::Identity)));
                if (bHasPreSlap)
                {
                    MaxVMDisp = FMath::Max(MaxVMDisp, FVector::Dist(VMLoc, PreSlapVMLoc));
                    const FRotator VMD = (VMRot - PreSlapVMRot).GetNormalized();
                    MaxVMPitch = FMath::Max(MaxVMPitch, FMath::Abs(VMD.Pitch));
                    MaxVMRoll = FMath::Max(MaxVMRoll, FMath::Abs(VMD.Roll));
                    MaxWpnDeltaAngle = FMath::Max(MaxWpnDeltaAngle, FMath::RadiansToDegrees(WpnInCam.GetRotation().AngularDistance(PreSlapWpnQ)));
                }
            }

            if (SrcT >= 0.0f && SrcT <= 2.70f)
            {
                Csv += FString::Printf(
                    TEXT("%d,%.4f,%.4f,%.4f,%d,%d,%d,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f\n"),
                    Frame, Pawn->WeaponStateElapsed, SrcT, SrcE, Pawn->IsReloading() ? 1 : 0, Pawn->bPendingEmptyReload ? 1 : 0, bEval ? 1 : 0,
                    CamDelta.Pitch, CamDelta.Yaw, CamDelta.Roll, CamDisp.X, CamDisp.Y, CamDisp.Z, FOVDelta,
                    AddR.Pitch, AddR.Yaw, AddR.Roll,
                    VMLoc.X, VMLoc.Y, VMLoc.Z, VMRot.Pitch, VMRot.Yaw, VMRot.Roll,
                    WpnLoc.X, WpnLoc.Y, WpnLoc.Z, WpnRot.Pitch, WpnRot.Yaw, WpnRot.Roll);
            }

            if (bRender && Spec.bCaptureFrames && Capture && SrcT >= 1.85f && SrcT <= 2.70f && CapIdx < 56)
            {
                // Temporarily reveal 1P viewmodel & its children to SceneCapture2D (and hide 3P body mesh)
                TArray<UPrimitiveComponent*> RestoredOwnerOnly;
                TArray<USceneComponent*> VMTree;
                if (Pawn->AKMViewmodel)
                {
                    Pawn->AKMViewmodel->GetChildrenComponents(true, VMTree);
                    VMTree.Add(Pawn->AKMViewmodel);
                }
                for (USceneComponent* SC : VMTree)
                {
                    if (auto* Prim = Cast<UPrimitiveComponent>(SC))
                    {
                        if (Prim->bOnlyOwnerSee)
                        {
                            Prim->SetOnlyOwnerSee(false);
                            RestoredOwnerOnly.Add(Prim);
                        }
                    }
                }
                if (Body && Body->GetBodyMesh())
                    Body->GetBodyMesh()->SetVisibility(false, true);

                Capture->SetWorldLocationAndRotation(View.Location, View.Rotation);
                Capture->FOVAngle = View.FOV;
                Capture->CaptureScene();
                FlushRenderingCommands();
                WriteRenderTargetPNG(RT, FrameDir / FString::Printf(TEXT("f%03d_t%.3f.png"), CapIdx, SrcT));

                for (UPrimitiveComponent* Prim : RestoredOwnerOnly)
                    Prim->SetOnlyOwnerSee(true);
                if (Body && Body->GetBodyMesh())
                    Body->GetBodyMesh()->SetVisibility(true, true);
                ++CapIdx;
            }
            if (!Pawn->IsReloading() && Frame > 10)
                break;
        }

        FFileHelper::SaveStringToFile(Csv, *(OutDir / FString::Printf(TEXT("telemetry_%s.csv"), Spec.Name)));
        auto Row = MakeShared<FJsonObject>();
        Row->SetStringField(TEXT("case"), Spec.Name);
        Row->SetBoolField(TEXT("started"), bStarted);
        Row->SetBoolField(TEXT("supports_weapon"), bSup);
        Row->SetBoolField(TEXT("slap_triggered"), bSlapTriggered);
        Row->SetStringField(TEXT("clip"), ClipName);
        Row->SetNumberField(TEXT("clip_len"), ClipLen);
        Row->SetNumberField(TEXT("state_dur"), StateDur);
        Row->SetNumberField(TEXT("source_end"), SourceEnd);
        Row->SetNumberField(TEXT("camera_motion_scale"), Pawn->CameraMotionScale);
        Row->SetNumberField(TEXT("max_cam_pitch_deg"), MaxCamPitch);
        Row->SetNumberField(TEXT("min_cam_pitch_deg"), MinCamPitch);
        Row->SetNumberField(TEXT("pos_cam_pitch_deg"), PosCamPitch);
        Row->SetNumberField(TEXT("max_cam_yaw_deg"), MaxCamYaw);
        Row->SetNumberField(TEXT("max_cam_roll_deg"), MaxCamRoll);
        Row->SetNumberField(TEXT("min_cam_roll_deg"), MinCamRoll);
        Row->SetNumberField(TEXT("pos_cam_roll_deg"), PosCamRoll);
        Row->SetNumberField(TEXT("cam_roll_reversals"), CamRollReversals);
        Row->SetNumberField(TEXT("cam_pitch_reversals"), CamPitchReversals);
        Row->SetNumberField(TEXT("max_cam_disp_cm"), MaxCamDisp);
        Row->SetNumberField(TEXT("max_cam_fov_deg"), MaxCamFOV);
        Row->SetNumberField(TEXT("max_additive_rot_deg"), MaxAddRot);
        Row->SetNumberField(TEXT("max_vm_disp_cm"), MaxVMDisp);
        Row->SetNumberField(TEXT("max_vm_pitch_deg"), MaxVMPitch);
        Row->SetNumberField(TEXT("max_vm_roll_deg"), MaxVMRoll);
        Row->SetNumberField(TEXT("max_wpn_cam_angle_deg"), MaxWpnDeltaAngle);
        CaseRows.Add(MakeShared<FJsonValueObject>(Row));

        UE_LOG(LogTemp, Display,
            TEXT("BOLTSLAP_QA case=%s started=%d sup=%d trig=%d clip=%s len=%.3f dur=%.3f end=%.3f cam_rot=(P=%.2f Y=%.2f R=%.2f) cam_disp=%.2f fov=%.2f add=%.2f vm_disp=%.2f vm_rot=(P=%.2f R=%.2f)"),
            Spec.Name, bStarted ? 1 : 0, bSup ? 1 : 0, bSlapTriggered ? 1 : 0, *ClipName, ClipLen, StateDur, SourceEnd,
            MaxCamPitch, MaxCamYaw, MaxCamRoll, MaxCamDisp, MaxCamFOV, MaxAddRot, MaxVMDisp, MaxVMPitch, MaxVMRoll);
    }

    auto Report = MakeShared<FJsonObject>();
    Report->SetArrayField(TEXT("cases"), CaseRows);
    FString Json;
    FJsonSerializer::Serialize(Report, TJsonWriterFactory<>::Create(&Json));
    FFileHelper::SaveStringToFile(Json, *(OutDir / TEXT("summary.json")));

    if (Pawn->HasActorBegunPlay())
        Pawn->EndPlay(EEndPlayReason::Quit);
    GI->Shutdown();
    GEngine->DestroyWorldContext(World);
    World->DestroyWorld(false);
    GI->RemoveFromRoot();
    FCommandLine::Set(*Original);
    return 0;
}
