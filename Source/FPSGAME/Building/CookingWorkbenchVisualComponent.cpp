#include "CookingWorkbenchVisualComponent.h"
#include "../Audio/ColdSteelSpatialAudio.h"
#include "GameFramework/Actor.h"
#include "Engine/HitResult.h"
#include "Engine/NetSerialization.h"
#include "CookingSystem.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Sound/SoundBase.h"

namespace
{
const TCHAR* CleanStageMeshPath = TEXT("/Game/Building/CookingWorkbench20261207/Meshes/SM_CookingWorkbench_V2_CleanStage.SM_CookingWorkbench_V2_CleanStage");
const TCHAR* WokMeshPath        = TEXT("/Game/Building/CookingWorkbench20261207/Props/SM_CookingWok.SM_CookingWok");
const TCHAR* SpatulaMeshPath    = TEXT("/Game/Building/CookingWorkbench20261207/Props/SM_CookingSpatula.SM_CookingSpatula");
const TCHAR* StewPotMeshPath    = TEXT("/Game/Building/CookingWorkbench20261207/Props/SM_CookingClayPot.SM_CookingClayPot");
const TCHAR* StewLidMeshPath    = TEXT("/Game/Building/CookingWorkbench20261207/Props/SM_CookingClayPotLid.SM_CookingClayPotLid");
const TCHAR* BrothMeshPath      = TEXT("/Game/Building/CookingWorkbench20261207/Props/SM_CookingBrothSurface.SM_CookingBrothSurface");
const TCHAR* HourglassFramePath = TEXT("/Game/Building/CookingWorkbench20261207/Props/SM_CookingHourglassFrame.SM_CookingHourglassFrame");
const TCHAR* HourglassUpperPath = TEXT("/Game/Building/CookingWorkbench20261207/Props/SM_CookingHourglassSandUpper.SM_CookingHourglassSandUpper");
const TCHAR* HourglassLowerPath = TEXT("/Game/Building/CookingWorkbench20261207/Props/SM_CookingHourglassSandLower.SM_CookingHourglassSandLower");
const TCHAR* HourglassStreamPath= TEXT("/Game/Building/CookingWorkbench20261207/Props/SM_CookingHourglassStream.SM_CookingHourglassStream");
const TCHAR* PlateMeshPath      = TEXT("/Game/Building/CookingWorkbench20261207/Props/SM_CookingPlate.SM_CookingPlate");
const TCHAR* HeatDialMeshPath   = TEXT("/Game/Building/CookingWorkbench20261207/Props/SM_CookingHeatDialBase.SM_CookingHeatDialBase");
const TCHAR* HeatLeverMeshPath  = TEXT("/Game/Building/CookingWorkbench20261207/Props/SM_CookingHeatLever.SM_CookingHeatLever");
const TCHAR* KnifeMeshPath      = TEXT("/Game/Building/CookingWorkbench20261207/Props/SM_CookingKnife.SM_CookingKnife");
const TCHAR* ManualMeshPath     = TEXT("/Game/Building/CookingManual20261208/Meshes/SM_CookingManual_Closed.SM_CookingManual_Closed");
const TCHAR* HoverOpaquePath    = TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial");
constexpr int32 ChoppedPiecesPerSlot = 4;
const TCHAR* MeatPiecePath      = TEXT("/Game/Building/CookingWorkbench20261207/Props/SM_CookingPiece_Meat.SM_CookingPiece_Meat");
const TCHAR* EggPiecePath       = TEXT("/Game/Building/CookingWorkbench20261207/Props/SM_CookingPiece_Egg.SM_CookingPiece_Egg");
const TCHAR* TomatoPiecePath    = TEXT("/Game/Building/CookingWorkbench20261207/Props/SM_CookingPiece_Tomato.SM_CookingPiece_Tomato");
const TCHAR* VeggiePiecePath    = TEXT("/Game/Building/CookingWorkbench20261207/Props/SM_CookingPiece_Veggie.SM_CookingPiece_Veggie");
const TCHAR* DumplingPiecePath  = TEXT("/Game/Building/CookingWorkbench20261207/Props/SM_CookingPiece_Dumpling.SM_CookingPiece_Dumpling");
const TCHAR* BurnerGlowMatPath  = TEXT("/Game/Building/CookingWorkbench20261207/Materials/M_CookingBurnerGlow.M_CookingBurnerGlow");
const TCHAR* OilMatPath         = TEXT("/Game/Building/CookingWorkbench20261207/Materials/MI_Cook_OilLiquid.MI_Cook_OilLiquid");
const TCHAR* SteamMatPath       = TEXT("/Game/Props/ForgeInteraction20260927/M_ForgeFume.M_ForgeFume");
const TCHAR* PlaneMeshPath      = TEXT("/Engine/BasicShapes/Plane.Plane");

bool RayBox(const FVector& Origin, const FVector& Direction, const FBox& Box, double& Enter)
{
    Enter = 0.0;
    double Exit = 1200.0;
    for (int32 Axis = 0; Axis < 3; ++Axis)
    {
        if (FMath::Abs(Direction[Axis]) < 1.e-8)
        {
            if (Origin[Axis] < Box.Min[Axis] || Origin[Axis] > Box.Max[Axis]) return false;
            continue;
        }
        double A = (Box.Min[Axis] - Origin[Axis]) / Direction[Axis];
        double B = (Box.Max[Axis] - Origin[Axis]) / Direction[Axis];
        if (A > B) Swap(A, B);
        Enter = FMath::Max(Enter, A);
        Exit = FMath::Min(Exit, B);
        if (Exit < Enter) return false;
    }
    return Exit >= 0.0 && Enter < 1200.0;
}

float Smooth01(float X)
{
    return FMath::SmoothStep(0.f, 1.f, FMath::Clamp(X, 0.f, 1.f));
}
} // namespace

UCookingWorkbenchVisualComponent::UCookingWorkbenchVisualComponent()
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.bStartWithTickEnabled = false;
}

UStaticMeshComponent* UCookingWorkbenchVisualComponent::SpawnPropComp(const TCHAR* Name, UStaticMesh* Mesh,
    const FVector& RelLoc, const FRotator& RelRot, const FVector& RelScale, bool bInteractive)
{
    if (!OriginalMesh.IsValid() || !GetOwner()) return nullptr;
    auto* C = NewObject<UStaticMeshComponent>(GetOwner(), MakeUniqueObjectName(GetOwner(), UStaticMeshComponent::StaticClass(), FName(Name)));
    C->SetStaticMesh(Mesh);
    C->SetMobility(EComponentMobility::Movable);
    // Interactive tabletop props enable QueryOnly with ECR_Ignore on every channel:
    // ZERO physical/pawn/NPC interference while enabling exact complex-triangle LineTraceComponent picking!
    if (bInteractive)
    {
        C->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
        C->SetCollisionResponseToAllChannels(ECR_Ignore);
    }
    else
    {
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    }
    C->SetGenerateOverlapEvents(false);
    C->SetCanEverAffectNavigation(false);
    C->SetCastShadow(true);
    C->SetVisibleInRayTracing(false);
    C->bAffectDistanceFieldLighting = false;
    C->bReceivesDecals = false;
    C->SetupAttachment(OriginalMesh.Get());
    C->SetRelativeLocationAndRotation(RelLoc, RelRot);
    C->SetRelativeScale3D(RelScale);
    C->RegisterComponent();
    return C;
}

bool UCookingWorkbenchVisualComponent::BeginTabletop(UStaticMeshComponent* InStationMesh, UColdSteelCookingSystem* InCooking)
{
    if (!InStationMesh || !InCooking || GetNetMode() == NM_DedicatedServer) return false;
    EndTabletop();

    OriginalMesh = InStationMesh;
    Cooking = InCooking;
    bActive = true;
    VisualTime = 0.f;
    StirAnimTimer = 0.f;
    LidOpenBlend = 0.f;
    bWasSimmerTimerActive = false;
    HourglassFlipTimer = 0.f;
    SmoothedLeverYaw = 0.f;
    bKnifePoseInit = false;
    ConfiguredRecipeId = NAME_None;
    LastSyncedMeatCount = 0;
    LastSyncedEggCount = 0;
    LastSyncedTomatoCount = 0;
    LastSyncedVeggieCount = 0;
    LastSyncedDumplingCount = 0;

    // Swap out the static dressed workbench mesh for CleanStage (leaves front burner & oak prep deck open -> 0 clipping!)
    if (auto* StageMesh = Cast<UStaticMesh>(FSoftObjectPath(CleanStageMeshPath).TryLoad()))
    {
        StageBody = SpawnPropComp(TEXT("CookingStageBody"), StageMesh, FVector::ZeroVector);
        if (StageBody)
        {
            OriginalMesh->SetVisibility(false, false);
        }
    }

    // Dynamic glowing burner disc nested cleanly inside the open front cast-iron burner ring
    if (auto* DiscMesh = Cast<UStaticMesh>(FSoftObjectPath(BrothMeshPath).TryLoad()))
    {
        BurnerGlow = SpawnPropComp(TEXT("CookingBurnerGlow"), DiscMesh,
            CookingTabletop::BurnerCenter + FVector(0., 0., -0.25), FRotator::ZeroRotator, FVector(0.88, 0.88, 0.45));
        if (BurnerGlow)
        {
            BurnerGlow->SetCastShadow(false);
            if (auto* GlowMat = Cast<UMaterialInterface>(FSoftObjectPath(BurnerGlowMatPath).TryLoad()))
            {
                BurnerMid = UMaterialInstanceDynamic::Create(GlowMat, this);
                BurnerMid->SetScalarParameterValue(TEXT("HeatLevel"), 0.0f);
                BurnerGlow->SetMaterial(0, BurnerMid);
            }
        }
    }

    // Stationary 180-deg semicircular damper dial base + flat-plane left-to-right rotating lever (0 deg Left -> -180 deg Right!)
    if (auto* DialMesh = Cast<UStaticMesh>(FSoftObjectPath(HeatDialMeshPath).TryLoad()))
    {
        HeatDialBase = SpawnPropComp(TEXT("CookingHeatDialBase"), DialMesh, CookingTabletop::HeatLeverPos, FRotator::ZeroRotator, FVector::OneVector, true);
    }
    if (auto* LeverMesh = Cast<UStaticMesh>(FSoftObjectPath(HeatLeverMeshPath).TryLoad()))
    {
        HeatLever = SpawnPropComp(TEXT("CookingHeatLever"), LeverMesh, CookingTabletop::HeatLeverPos, FRotator::ZeroRotator, FVector::OneVector, true);
    }
    // Interactive forged Chinese chef's cleaver resting cleanly flat along rear of oak carving board!
    if (auto* KnifeMesh = Cast<UStaticMesh>(FSoftObjectPath(KnifeMeshPath).TryLoad()))
    {
        KnifeComp = SpawnPropComp(TEXT("CookingKnife"), KnifeMesh, CookingTabletop::ChefKnifeRest, FRotator(0.f, 5.f, 90.f), FVector::OneVector, true);
    }
    HoverOpaqueMat = Cast<UMaterialInterface>(FSoftObjectPath(HoverOpaquePath).TryLoad());

    // StirFry Cookware: Forged-iron wok (outward oak handle front-left) + curved Chinese spatula resting INSIDE wok (front-right)!
    if (auto* WokMesh = Cast<UStaticMesh>(FSoftObjectPath(WokMeshPath).TryLoad()))
    {
        WokComp = SpawnPropComp(TEXT("CookingWok"), WokMesh, CookingTabletop::BurnerCenter, FRotator(0.f, CookingTabletop::WokRestYawDeg, 0.f), FVector::OneVector, true);
    }
    if (auto* SpatMesh = Cast<UStaticMesh>(FSoftObjectPath(SpatulaMeshPath).TryLoad()))
    {
        SpatulaComp = SpawnPropComp(TEXT("CookingSpatula"), SpatMesh,
            CookingTabletop::BurnerCenter + CookingTabletop::SpatulaInWokRestOffset,
            FRotator(0.f, CookingTabletop::SpatulaRestYawDeg, 0.f), FVector::OneVector, true);
    }
    if (auto* DiscMesh = Cast<UStaticMesh>(FSoftObjectPath(BrothMeshPath).TryLoad()))
    {
        OilFilmComp = SpawnPropComp(TEXT("CookingOilFilm"), DiscMesh,
            CookingTabletop::BurnerCenter + FVector(0., 0., 1.15), FRotator::ZeroRotator, FVector(0.62, 0.62, 0.30));
        if (OilFilmComp)
        {
            OilFilmComp->SetCastShadow(false);
            OilFilmComp->SetVisibility(false);
            if (auto* OilMat = Cast<UMaterialInterface>(FSoftObjectPath(OilMatPath).TryLoad()))
            {
                OilFilmComp->SetMaterial(0, OilMat);
            }
        }
    }

    // SimmerStew Cookware: Traditional glazed Chinese clay casserole pot + vented domed clay lid + simmering broth surface
    if (auto* PotMesh = Cast<UStaticMesh>(FSoftObjectPath(StewPotMeshPath).TryLoad()))
    {
        StewPotComp = SpawnPropComp(TEXT("CookingStewPot"), PotMesh, CookingTabletop::BurnerCenter, FRotator::ZeroRotator, FVector::OneVector, true);
    }
    if (auto* LidMesh = Cast<UStaticMesh>(FSoftObjectPath(StewLidMeshPath).TryLoad()))
    {
        StewLidComp = SpawnPropComp(TEXT("CookingStewLid"), LidMesh, CookingTabletop::BurnerCenter + FVector(0., 0., 13.6), FRotator::ZeroRotator, FVector::OneVector, true);
    }
    if (auto* BrothMesh = Cast<UStaticMesh>(FSoftObjectPath(BrothMeshPath).TryLoad()))
    {
        BrothComp = SpawnPropComp(TEXT("CookingBroth"), BrothMesh, CookingTabletop::BurnerCenter + FVector(0., 0., 4.8), FRotator::ZeroRotator, FVector(0.90, 0.90, 1.0));
        if (BrothComp)
        {
            BrothComp->SetCastShadow(false);
            BrothMid = BrothComp->CreateAndSetMaterialInstanceDynamic(0);
        }
    }
    // Medieval Brass & Blown-Glass Cooking Hourglass (center-waist pivot Z=0 -> rests at HourglassPos + Z=9.0 cm)
    const FVector WaistPos = CookingTabletop::HourglassPos + FVector(0.0, 0.0, CookingTabletop::HourglassHalfHeightCm);
    if (auto* HgFrame = Cast<UStaticMesh>(FSoftObjectPath(HourglassFramePath).TryLoad()))
    {
        HourglassFrameComp = SpawnPropComp(TEXT("CookingHourglassFrame"), HgFrame, WaistPos, FRotator::ZeroRotator, FVector::OneVector, true);
    }
    if (auto* HgUpper = Cast<UStaticMesh>(FSoftObjectPath(HourglassUpperPath).TryLoad()))
    {
        HourglassSandUpperComp = SpawnPropComp(TEXT("CookingHourglassSandUpper"), HgUpper, WaistPos, FRotator::ZeroRotator, FVector::OneVector, false);
        if (HourglassSandUpperComp) { HourglassSandUpperComp->SetCastShadow(false); HourglassSandUpperComp->SetVisibility(false); }
    }
    if (auto* HgLower = Cast<UStaticMesh>(FSoftObjectPath(HourglassLowerPath).TryLoad()))
    {
        HourglassSandLowerComp = SpawnPropComp(TEXT("CookingHourglassSandLower"), HgLower, WaistPos + FVector(0.0, 0.0, -7.25), FRotator::ZeroRotator, FVector::OneVector, false);
        if (HourglassSandLowerComp) HourglassSandLowerComp->SetCastShadow(false);
    }
    if (auto* HgStream = Cast<UStaticMesh>(FSoftObjectPath(HourglassStreamPath).TryLoad()))
    {
        HourglassStreamComp = SpawnPropComp(TEXT("CookingHourglassStream"), HgStream, WaistPos, FRotator::ZeroRotator, FVector::OneVector, false);
        if (HourglassStreamComp) { HourglassStreamComp->SetCastShadow(false); HourglassStreamComp->SetVisibility(false); }
    }

    // Serving plate + finished plated hero dish
    if (auto* PlateMesh = Cast<UStaticMesh>(FSoftObjectPath(PlateMeshPath).TryLoad()))
    {
        PlateComp = SpawnPropComp(TEXT("CookingPlate"), PlateMesh, CookingTabletop::PlatePos, FRotator::ZeroRotator, FVector::OneVector, true);
    }
    FinishedDishComp = SpawnPropComp(TEXT("CookingFinishedDish"), nullptr, CookingTabletop::PlatePos, FRotator::ZeroRotator, FVector::OneVector, true);
    if (FinishedDishComp) FinishedDishComp->SetVisibility(false);

    // Physical 3D leather-bound Cooking Manual resting on the open front-right oak deck (clickable to open 3D reader!)
    if (auto* ManualMesh = Cast<UStaticMesh>(FSoftObjectPath(ManualMeshPath).TryLoad()))
    {
        ManualComp = SpawnPropComp(TEXT("CookingManualClosed"), ManualMesh,
            CookingTabletop::ManualPos, CookingTabletop::ManualRot, CookingTabletop::ManualScale, true);
    }

    // Load live tossed food piece meshes + pre-spawn 4 chopped board preview pieces per ingredient slot!
    MeatPieceMesh = Cast<UStaticMesh>(FSoftObjectPath(MeatPiecePath).TryLoad());
    EggPieceMesh = Cast<UStaticMesh>(FSoftObjectPath(EggPiecePath).TryLoad());
    TomatoPieceMesh = Cast<UStaticMesh>(FSoftObjectPath(TomatoPiecePath).TryLoad());
    VeggiePieceMesh = Cast<UStaticMesh>(FSoftObjectPath(VeggiePiecePath).TryLoad());
    DumplingPieceMesh = Cast<UStaticMesh>(FSoftObjectPath(DumplingPiecePath).TryLoad());

    // Pre-spawn 4 interactive tabletop ingredient/seasoning prop slots
    IngredientComps.SetNum(CookingTabletop::MaxTabletopIngredients);
    IngredientRestTransforms.SetNum(CookingTabletop::MaxTabletopIngredients);
    IngredientSlotTopPoints.Init(FVector::ZeroVector, CookingTabletop::MaxTabletopIngredients);
    IngredientIsLiquidOrSpice.Init(false, CookingTabletop::MaxTabletopIngredients);
    IngredientIsDirectDeck.Init(false, CookingTabletop::MaxTabletopIngredients);
    ChoppedBoardComps.SetNum(CookingTabletop::MaxTabletopIngredients * ChoppedPiecesPerSlot);
    for (int32 I = 0; I < CookingTabletop::MaxTabletopIngredients; ++I)
    {
        const FVector InitPos = (I < 2) ? CookingTabletop::SolidBoardSlots[I] : CookingTabletop::SeasoningDeckSlots[I - 2];
        IngredientComps[I] = SpawnPropComp(*FString::Printf(TEXT("CookingIngredient_%d"), I), nullptr, InitPos, FRotator::ZeroRotator, FVector::OneVector, true);
        if (IngredientComps[I]) IngredientComps[I]->SetVisibility(false);
        IngredientRestTransforms[I] = FTransform(FQuat::Identity, InitPos);
        IngredientSlotTopPoints[I] = InitPos;
        for (int32 P = 0; P < ChoppedPiecesPerSlot; ++P)
        {
            auto* Piece = SpawnPropComp(*FString::Printf(TEXT("CookingChopped_%d_%d"), I, P), MeatPieceMesh, InitPos, FRotator::ZeroRotator, FVector::OneVector, true);
            if (Piece)
            {
                Piece->SetVisibility(false);
                Piece->SetCastShadow(true);
            }
            ChoppedBoardComps[I * ChoppedPiecesPerSlot + P] = Piece;
        }
    }

    FoodPieces.SetNum(CookingTabletop::MaxWokFoodPieces);
    FoodPieceComps.SetNum(CookingTabletop::MaxWokFoodPieces);
    FoodPieceMids.SetNum(CookingTabletop::MaxWokFoodPieces);
    for (int32 I = 0; I < CookingTabletop::MaxWokFoodPieces; ++I)
    {
        FTossedFoodPiece& P = FoodPieces[I];
        UStaticMeshComponent* PieceComp = SpawnPropComp(*FString::Printf(TEXT("CookingFoodPiece_%d"), I), MeatPieceMesh, CookingTabletop::BurnerCenter);
        FoodPieceComps[I] = PieceComp;
        FoodPieceMids[I] = nullptr;
        P.Comp = PieceComp;
        if (PieceComp)
        {
            PieceComp->SetVisibility(false);
            PieceComp->SetCastShadow(false);
        }
        const float Angle = I * 2.39996f; // Golden angle distribution inside wok bowl
        const float Radius = 1.6f + 8.8f * FMath::Sqrt(float(I + 1) / float(CookingTabletop::MaxWokFoodPieces));
        P.RestLocal = FVector(FMath::Cos(Angle) * Radius, FMath::Sin(Angle) * Radius, 1.4f + (Radius * Radius) * 0.022f);
        P.RestRot = FRotator(FMath::Fmod(I * 29.f, 24.f) - 12.f, FMath::Fmod(I * 67.f, 360.f), FMath::Fmod(I * 19.f, 20.f) - 10.f);
        P.BobPhase = I * 0.85f;
    }

    // Rising steam / wok-hei sizzle puffs (reusing lightweight Forge/Alchemy fume shader)
    if (auto* SteamMat = Cast<UMaterialInterface>(FSoftObjectPath(SteamMatPath).TryLoad()))
    {
        if (auto* PlaneMesh = Cast<UStaticMesh>(FSoftObjectPath(PlaneMeshPath).TryLoad()))
        {
            SteamISM = NewObject<UInstancedStaticMeshComponent>(GetOwner());
            SteamISM->SetStaticMesh(PlaneMesh);
            SteamISM->SetMobility(EComponentMobility::Movable);
            SteamISM->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            SteamISM->SetCastShadow(false);
            SteamISM->SetCanEverAffectNavigation(false);
            SteamISM->SetVisibleInRayTracing(false);
            SteamISM->bAffectDistanceFieldLighting = false;
            SteamISM->bReceivesDecals = false;
            SteamISM->NumCustomDataFloats = 3;
            SteamISM->SetupAttachment(OriginalMesh.Get());
            SteamISM->RegisterComponent();
            SteamMid = UMaterialInstanceDynamic::Create(SteamMat, this);
            SteamMid->SetScalarParameterValue(TEXT("Steam"), 1.f);
            SteamISM->SetMaterial(0, SteamMid);
            SteamAges.SetNum(10);
            for (int32 I = 0; I < 10; ++I)
            {
                SteamAges[I] = float(I) / 10.f;
                SteamISM->AddInstance(FTransform(FQuat::Identity, FVector::ZeroVector, FVector::ZeroVector));
            }
        }
    }

    // Load tactile audio cues from existing approved Alchemy audio pack (0 new audio asset bloat!)
    auto LoadCue = [this](FName Key, const TCHAR* Suffix)
    {
        const FString Path = FString::Printf(TEXT("/Game/Building/PotionWorkbench20261015/RuntimeV2/Audio/SW_Alchemy%s.SW_Alchemy%s"), Suffix, Suffix);
        if (auto* S = Cast<USoundBase>(FSoftObjectPath(Path).TryLoad()))
        {
            Cues.Add(Key, S);
        }
    };
    LoadCue(TEXT("Pour"), TEXT("Pour"));
    LoadCue(TEXT("Toss"), TEXT("Boil"));
    LoadCue(TEXT("Heat"), TEXT("Click"));
    LoadCue(TEXT("Plate"), TEXT("Bottle"));

    RefreshRecipeProps();
    SetComponentTickEnabled(true);
    return true;
}

void UCookingWorkbenchVisualComponent::EndTabletop()
{
    SetComponentTickEnabled(false);
    bActive = false;
    CurrentHover = {};
    bHoverActionable = false;
    DestroyAllProps();
    if (OriginalMesh.IsValid())
    {
        OriginalMesh->SetVisibility(true, false);
    }
    OriginalMesh.Reset();
    Cooking.Reset();
}

void UCookingWorkbenchVisualComponent::DestroyAllProps()
{
    auto Drop = [](auto& Ptr)
    {
        if (Ptr)
        {
            Ptr->DestroyComponent();
            Ptr = nullptr;
        }
    };
    Drop(StageBody);
    Drop(BurnerGlow);
    Drop(HeatDialBase);
    Drop(HeatLever);
    Drop(KnifeComp);
    Drop(WokComp);
    Drop(SpatulaComp);
    Drop(OilFilmComp);
    Drop(StewPotComp);
    Drop(StewLidComp);
    Drop(BrothComp);
    Drop(HourglassFrameComp);
    Drop(HourglassSandUpperComp);
    Drop(HourglassSandLowerComp);
    Drop(HourglassStreamComp);
    Drop(PlateComp);
    Drop(FinishedDishComp);
    Drop(ManualComp);
    Drop(SteamISM);
    for (auto& C : IngredientComps) Drop(C);
    IngredientComps.Reset();
    for (auto& C : ChoppedBoardComps) Drop(C);
    ChoppedBoardComps.Reset();
    for (auto& C : HoverProxies) Drop(C);
    HoverProxies.Reset();
    HoverSources.Reset();
    HoverOpaqueMat = nullptr;
    for (auto& C : FoodPieceComps) Drop(C);
    FoodPieceComps.Reset();
    FoodPieceMids.Reset();
    FoodPieces.Reset();
    BurnerMid = nullptr;
    BrothMid = nullptr;
    SteamMid = nullptr;
    Cues.Reset();
}

void UCookingWorkbenchVisualComponent::PlayCue(FName CueName)
{
    if (!OriginalMesh.IsValid() || !GetWorld()) return;
    if (const auto* Found = Cues.Find(CueName); Found && *Found)
    {
        const FVector Loc = OriginalMesh->GetComponentTransform().TransformPosition(CookingTabletop::BurnerCenter);
        ColdSteelSpatialAudio::PlayAtLocation(GetWorld(), *Found, Loc, EColdSteelAudioTier::IntimateFoley, 0.72f, FMath::FRandRange(0.94f, 1.08f));
    }
}

void UCookingWorkbenchVisualComponent::RefreshRecipeProps()
{
    if (!bActive || !Cooking.IsValid() || !GetWorld()) return;
    const FCookingRecipe* R = Cooking->CurrentRecipe();
    if (!R) return;

    const bool bStirFry = (R->Method == ECookingMethod::StirFry);
    const bool bIsSteaming = !bStirFry && (R->Output == TEXT("dish_crystal_dumplings") || R->MethodLabel.Contains(TEXT("蒸")));
    if (WokComp)
    {
        WokComp->SetVisibility(bStirFry);
        if (Cooking->CurrentPhase() == ECookingPhase::Preview || Cooking->CurrentPhase() == ECookingPhase::Idle)
        {
            WokComp->SetRelativeLocationAndRotation(CookingTabletop::BurnerCenter, FRotator(0.f, CookingTabletop::WokRestYawDeg, 0.f));
            if (SpatulaComp && bStirFry)
            {
                SpatulaComp->SetRelativeLocationAndRotation(
                    CookingTabletop::BurnerCenter + CookingTabletop::SpatulaInWokRestOffset,
                    FRotator(0.f, CookingTabletop::SpatulaRestYawDeg, 0.f));
            }
        }
    }
    if (SpatulaComp) SpatulaComp->SetVisibility(bStirFry);
    if (StewPotComp)
    {
        StewPotComp->SetVisibility(!bStirFry);
        if (Cooking->CurrentPhase() == ECookingPhase::Preview || Cooking->CurrentPhase() == ECookingPhase::Idle)
        {
            StewPotComp->SetRelativeLocationAndRotation(CookingTabletop::BurnerCenter, FRotator::ZeroRotator);
        }
    }
    if (StewLidComp) StewLidComp->SetVisibility(!bStirFry);
    if (BrothComp) BrothComp->SetVisibility(!bStirFry && !bIsSteaming);
    if (HourglassFrameComp) HourglassFrameComp->SetVisibility(!bStirFry);
    if (Cooking->CurrentPhase() == ECookingPhase::Preview || Cooking->CurrentPhase() == ECookingPhase::Idle)
    {
        bWasSimmerTimerActive = false;
        HourglassFlipTimer = 0.f;
        const FVector WaistPos = CookingTabletop::HourglassPos + FVector(0.0, 0.0, CookingTabletop::HourglassHalfHeightCm);
        if (HourglassFrameComp) HourglassFrameComp->SetRelativeLocationAndRotation(WaistPos, FRotator::ZeroRotator);
        if (HourglassSandUpperComp) HourglassSandUpperComp->SetVisibility(false);
        if (HourglassSandLowerComp)
        {
            HourglassSandLowerComp->SetVisibility(!bStirFry);
            HourglassSandLowerComp->SetRelativeLocationAndRotation(WaistPos + FVector(0.0, 0.0, -7.25), FRotator::ZeroRotator);
            HourglassSandLowerComp->SetRelativeScale3D(FVector::OneVector);
        }
        if (HourglassStreamComp) HourglassStreamComp->SetVisibility(false);
    }
    else if (bStirFry)
    {
        if (HourglassSandUpperComp) HourglassSandUpperComp->SetVisibility(false);
        if (HourglassSandLowerComp) HourglassSandLowerComp->SetVisibility(false);
        if (HourglassStreamComp) HourglassStreamComp->SetVisibility(false);
    }
    if (OilFilmComp) OilFilmComp->SetVisibility(bStirFry && Cooking->HasOilInPan());
    if (BurnerMid && (Cooking->CurrentPhase() == ECookingPhase::Preview || Cooking->CurrentPhase() == ECookingPhase::Idle))
    {
        BurnerMid->SetScalarParameterValue(TEXT("HeatLevel"), 0.0f);
    }

    if (ConfiguredRecipeId != R->Id)
    {
        ConfiguredRecipeId = R->Id;
        LastSyncedMeatCount = 0;
        LastSyncedEggCount = 0;
        LastSyncedTomatoCount = 0;
        LastSyncedVeggieCount = 0;
        LastSyncedDumplingCount = 0;
        for (auto& P : FoodPieces)
        {
            P.bActive = false;
            P.AirTime = 0.f;
            P.AirDuration = 0.f;
            if (P.Comp.IsValid()) P.Comp->SetVisibility(false);
        }

        const auto* Model = GetWorld()->GetGameInstance()
            ? GetWorld()->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>() : nullptr;

        // Bind real 3D world_mesh for each recipe input:
        // Choppable produce fills the oak carving board; direct-add non-choppable ingredients (e.g. fresh eggs)
        // sit cleanly on DirectDeckSlots; seasonings stand behind the foreground plate!
        int32 SolidSlotIdx = 0;
        int32 DirectSlotIdx = 0;
        int32 SpiceSlotIdx = 0;
        for (int32 I = 0; I < IngredientComps.Num(); ++I)
        {
            auto* C = IngredientComps[I].Get();
            if (!C) continue;
            if (!R->Inputs.IsValidIndex(I) || !Model)
            {
                C->SetVisibility(false);
                for (int32 P = 0; P < ChoppedPiecesPerSlot; ++P)
                    if (auto* Ch = ChoppedBoardComps[I * ChoppedPiecesPerSlot + P].Get()) Ch->SetVisibility(false);
                continue;
            }
            const FString& Def = R->Inputs[I].Item;
            const FString VisualDef = Cooking->ResolveVisualItemForInput(Model, R->Inputs[I]);
            const FColdSteelItem Sample = Model->CreateItem(VisualDef, 1);
            const FString MeshPathStr = ColdSteelInventory::Text(Sample, TEXT("world_mesh"));
            UStaticMesh* Mesh = !MeshPathStr.IsEmpty() ? Cast<UStaticMesh>(FSoftObjectPath(MeshPathStr).TryLoad()) : nullptr;
            C->SetStaticMesh(Mesh);
            if (!Mesh)
            {
                C->SetVisibility(false);
                continue;
            }
            const FBox Box = Mesh->GetBoundingBox();
            const FVector Size = Box.GetSize();
            const bool bSeasoning = Def.StartsWith(TEXT("seasoning_"));
            const bool bDirectDeck = !bSeasoning && !Cooking->IsInputChoppable(I);
            IngredientIsLiquidOrSpice[I] = bSeasoning;
            IngredientIsDirectDeck[I] = bDirectDeck;
            const FVector SlotPoint = bSeasoning
                ? CookingTabletop::SeasoningDeckSlots[FMath::Clamp(SpiceSlotIdx++, 0, 2)]
                : (bDirectDeck
                    ? CookingTabletop::DirectDeckSlots[FMath::Clamp(DirectSlotIdx++, 0, 1)]
                    : CookingTabletop::SolidBoardSlots[FMath::Clamp(SolidSlotIdx++, 0, 2)]);
            IngredientSlotTopPoints[I] = SlotPoint;

            // Keep seasoning cruets/jars (~17-22 cm), direct-add props (eggs ~15.8 cm, flour sack ~18 cm), and raw produce (~14-18 cm)
            const double TargetMax = bSeasoning ? 20.5 : (bDirectDeck ? 17.5 : 16.5);
            const double MaxDim = FMath::Max(1.0, FMath::Max3(Size.X, Size.Y, Size.Z));
            const double Scale = bSeasoning
                ? FMath::Clamp(TargetMax / MaxDim, 0.74, 1.08)
                : (bDirectDeck ? FMath::Clamp(TargetMax / MaxDim, 0.48, 1.15) : FMath::Clamp(TargetMax / MaxDim, 0.55, 1.35));
            const FRotator RestYaw(0.f,
                bSeasoning ? ((SpiceSlotIdx == 1) ? -18.f : 14.f)
                : (bDirectDeck ? -10.f : ((SolidSlotIdx == 1) ? 10.f : -12.f)), 0.f);
            const FVector LocalCenterBottom(Box.GetCenter().X * Scale, Box.GetCenter().Y * Scale, Box.Min.Z * Scale);
            const FVector RotatedOffset = RestYaw.RotateVector(LocalCenterBottom);
            IngredientRestTransforms[I] = FTransform(RestYaw, SlotPoint - RotatedOffset, FVector(Scale));
            C->SetRelativeTransform(IngredientRestTransforms[I]);
            C->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
            C->SetCollisionResponseToAllChannels(ECR_Ignore);
            C->SetVisibility(true);

            // Configure chopped-pile preview meshes ONLY for choppable raw produce slots (hidden for seasonings & direct-add eggs!)
            UStaticMesh* ChopMesh = (VisualDef.Contains(TEXT("meat")) || VisualDef.Contains(TEXT("steak"))) ? MeatPieceMesh.Get()
                : VisualDef.Contains(TEXT("tomato")) ? TomatoPieceMesh.Get() : VeggiePieceMesh.Get();
            const bool bUseChopPreview = !bSeasoning && !bDirectDeck && ChopMesh != nullptr;
            for (int32 P = 0; P < ChoppedPiecesPerSlot; ++P)
            {
                if (auto* Ch = ChoppedBoardComps[I * ChoppedPiecesPerSlot + P].Get())
                {
                    Ch->SetStaticMesh(bUseChopPreview ? ChopMesh : nullptr);
                    Ch->SetVisibility(false);
                    if (bUseChopPreview)
                    {
                        if (auto* Mid = Ch->CreateAndSetMaterialInstanceDynamic(0))
                        {
                            Mid->SetScalarParameterValue(TEXT("CookFactor"), 0.0f);
                        }
                    }
                }
            }
        }

        // Load finished plated hero dish mesh (SM_Dish_TomatoStirFryPork or SM_TavernStewBowl)
        if (FinishedDishComp && Model)
        {
            const FColdSteelItem OutSample = Model->CreateItem(R->Output, 1);
            const FString OutMeshPath = ColdSteelInventory::Text(OutSample, TEXT("world_mesh"));
            UStaticMesh* OutMesh = !OutMeshPath.IsEmpty() ? Cast<UStaticMesh>(FSoftObjectPath(OutMeshPath).TryLoad()) : nullptr;
            FinishedDishComp->SetStaticMesh(OutMesh);
            if (OutMesh)
            {
                const FBox Box = OutMesh->GetBoundingBox();
                const FVector BottomOffset(Box.GetCenter().X, Box.GetCenter().Y, Box.Min.Z);
                FinishedDishComp->SetRelativeLocation(CookingTabletop::PlatePos - BottomOffset);
            }
            FinishedDishComp->SetVisibility(false);
        }
    }
    SyncWokPiecesWithRecipe();
}

void UCookingWorkbenchVisualComponent::SyncWokPiecesWithRecipe()
{
    if (!Cooking.IsValid()) return;
    const FCookingRecipe* R = Cooking->CurrentRecipe();
    if (!R) return;

    int32 WantMeat = 0, WantEgg = 0, WantTomato = 0, WantVeggie = 0, WantDumpling = 0;
    const bool bIsDumplingRecipe = (R->Output == TEXT("dish_crystal_dumplings"));
    for (int32 I = 0; I < R->Inputs.Num(); ++I)
    {
        const int32 Added = Cooking->AddedIngredientCount(I);
        if (Added <= 0) continue;
        const FString& Def = R->Inputs[I].Item;
        if (bIsDumplingRecipe && (Def == TEXT("flour") || Def.Contains(TEXT("meat"))))
        {
            // Adding flour / minced pork forms plump crescent dumplings steaming inside the clay pot!
            WantDumpling = FMath::Min(8, WantDumpling + (Def == TEXT("flour") ? 4 : 4));
        }
        else if (Def.Contains(TEXT("meat")) || Def.Contains(TEXT("steak")))
            WantMeat += Added * 2; // Each raw_meat_chunk becomes 2 juicy sliced pieces in the wok!
        else if (Def.Contains(TEXT("egg")))
            WantEgg += Added * 2; // Each farm egg fluffs into 2 golden scrambled-egg curds in the wok!
        else if (Def.Contains(TEXT("tomato")))
            WantTomato += Added * 3; // Each tomato becomes 3 plump wedges in the wok!
        else if (!Def.StartsWith(TEXT("seasoning_")))
            WantVeggie += Added * 3;
    }

    const int32 TotalWant = FMath::Min(CookingTabletop::MaxWokFoodPieces, WantMeat + WantEgg + WantTomato + WantVeggie + WantDumpling);
    if (WantMeat == LastSyncedMeatCount && WantEgg == LastSyncedEggCount
        && WantTomato == LastSyncedTomatoCount && WantVeggie == LastSyncedVeggieCount
        && WantDumpling == LastSyncedDumplingCount)
    {
        return;
    }
    LastSyncedMeatCount = WantMeat;
    LastSyncedEggCount = WantEgg;
    LastSyncedTomatoCount = WantTomato;
    LastSyncedVeggieCount = WantVeggie;
    LastSyncedDumplingCount = WantDumpling;

    int32 MeatLeft = WantMeat, EggLeft = WantEgg, TomLeft = WantTomato, VegLeft = WantVeggie, DumpLeft = WantDumpling;
    for (int32 I = 0; I < FoodPieces.Num(); ++I)
    {
        FTossedFoodPiece& P = FoodPieces[I];
        if (!P.Comp.IsValid()) continue;
        if (I >= TotalWant)
        {
            P.bActive = false;
            P.Comp->SetVisibility(false);
            continue;
        }
        if (DumpLeft > 0)
        {
            --DumpLeft;
            P.bIsEgg = false;
            P.bIsTomato = false;
            P.bIsVeggie = false;
            P.bIsDumpling = true;
            P.Comp->SetStaticMesh(DumplingPieceMesh ? DumplingPieceMesh.Get() : MeatPieceMesh.Get());
            P.Comp->SetRelativeScale3D(FVector(0.92f));
        }
        else
        {
            P.bIsDumpling = false;
            // Interleave primary protein (meat/egg) & tomato/veggie evenly around the wok bowl
            const bool bPickMeat = (MeatLeft > 0) && ((I % 2 == 0) || (EggLeft <= 0 && TomLeft <= 0 && VegLeft <= 0));
            const bool bPickEgg = !bPickMeat && (EggLeft > 0) && ((I % 2 == 0) || (TomLeft <= 0 && VegLeft <= 0));
            const bool bPickTom = !bPickMeat && !bPickEgg && (TomLeft > 0);
            if (bPickMeat)
            {
                --MeatLeft;
                P.bIsEgg = false;
                P.bIsTomato = false;
                P.bIsVeggie = false;
                P.Comp->SetStaticMesh(MeatPieceMesh);
                P.Comp->SetRelativeScale3D(FVector(1.05f));
            }
            else if (bPickEgg)
            {
                --EggLeft;
                P.bIsEgg = true;
                P.bIsTomato = false;
                P.bIsVeggie = false;
                P.Comp->SetStaticMesh(EggPieceMesh ? EggPieceMesh.Get() : MeatPieceMesh.Get());
                P.Comp->SetRelativeScale3D(FVector(1.08f));
            }
            else if (bPickTom)
            {
                --TomLeft;
                P.bIsEgg = false;
                P.bIsTomato = true;
                P.bIsVeggie = false;
                P.Comp->SetStaticMesh(TomatoPieceMesh);
                P.Comp->SetRelativeScale3D(FVector(1.15f));
            }
            else
            {
                --VegLeft;
                P.bIsEgg = false;
                P.bIsTomato = false;
                P.bIsVeggie = true;
                P.Comp->SetStaticMesh(VeggiePieceMesh);
                P.Comp->SetRelativeScale3D(FVector(1.05f));
            }
        }
        UMaterialInstanceDynamic* DynMid = P.Comp->CreateAndSetMaterialInstanceDynamic(0);
        if (FoodPieceMids.IsValidIndex(I)) FoodPieceMids[I] = DynMid;
        P.Mid = DynMid;
        if (DynMid) DynMid->SetScalarParameterValue(TEXT("CookFactor"), 0.0f);
        P.bActive = true;
        P.Comp->SetVisibility(true);
    }
}

void UCookingWorkbenchVisualComponent::TriggerPhysicalToss()
{
    PlayCue(TEXT("Toss"));
    for (int32 I = 0; I < FoodPieces.Num(); ++I)
    {
        FTossedFoodPiece& P = FoodPieces[I];
        if (!P.bActive) continue;
        P.AirStart = P.RestLocal;
        P.AirTime = 0.001f;
        P.AirDuration = FMath::FRandRange(0.42f, 0.56f);
        // Parabolic chef wok-toss launch: leaps 15-24 cm upward & swirls forward-back cleanly inside the 14 cm wok bowl!
        const float SwirlX = -P.RestLocal.Y * 0.65f + FMath::FRandRange(-8.f, 8.f);
        const float SwirlY = FMath::FRandRange(-10.f, 14.f);
        const float LaunchZ = FMath::FRandRange(118.f, 158.f);
        P.AirVel = FVector(SwirlX, SwirlY, LaunchZ);
        P.SpinRate = FRotator(
            FMath::FRandRange(440.f, 780.f) * (FMath::RandBool() ? 1.f : -1.f),
            FMath::FRandRange(220.f, 480.f),
            FMath::FRandRange(380.f, 680.f) * (FMath::RandBool() ? 1.f : -1.f));
    }
}

void UCookingWorkbenchVisualComponent::TriggerStewStir()
{
    PlayCue(TEXT("Pour"));
    StirAnimTimer = 0.85f;
}

void UCookingWorkbenchVisualComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
    Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
    if (!bActive || !Cooking.IsValid() || !OriginalMesh.IsValid()) return;

    VisualTime += DeltaTime;
    const FCookingRecipe* R = Cooking->CurrentRecipe();
    if (!R) return;
    if (ConfiguredRecipeId != R->Id) RefreshRecipeProps();
    else if (Cooking->HasTransferReachedPourApex()) SyncWokPiecesWithRecipe();

    const bool bStirFry = (R->Method == ECookingMethod::StirFry);
    const float Heat01 = float(FMath::Clamp(Cooking->CurrentHeatLevel(), 0, 3)) / 3.f;
    const float Cook01 = FMath::Clamp(Cooking->CurrentCookProgress(), 0.f, 1.f);
    const float TossFrac = FMath::Clamp(Cooking->CurrentTossImpulse(), 0.f, 1.f); // 1.0 -> 0.0 over 0.48s!
    const bool bPlatingOrDone = (Cooking->CurrentPhase() == ECookingPhase::PlatingAnim || Cooking->CurrentPhase() == ECookingPhase::Complete);

    // 1. Dynamic stove burner glow & physical rotating damper lever
    if (BurnerMid)
    {
        BurnerMid->SetScalarParameterValue(TEXT("HeatLevel"), Heat01);
    }
    if (HeatLever)
    {
        // Pure flat-plane horizontal 180-deg left-to-right rotation:
        // 0 (Off)=0° Left -> 1 (Low)=-60° Front-Left -> 2 (Med)=-120° Front-Right -> 3 (High)=-180° Far Right!
        const float TargetYaw = -180.f * Heat01;
        SmoothedLeverYaw = FMath::FInterpTo(SmoothedLeverYaw, TargetYaw, DeltaTime, 14.f);
        HeatLever->SetRelativeRotation(FRotator(0.f, SmoothedLeverYaw, 0.f));
    }

    // 2. Wok Shake & Toss Physics (StirFry Mode!)
    FVector WokOffset = FVector::ZeroVector;
    FRotator WokRot(0.f, CookingTabletop::WokRestYawDeg, 0.f);
    if (bStirFry && WokComp)
    {
        if (TossFrac > 0.f)
        {
            const float U = 1.f - TossFrac; // 0 -> 1 across toss!
            if (U < 0.28f)
            {
                // Phase A: Forward dip & rapid lateral shake
                const float S = Smooth01(U / 0.28f);
                WokOffset = FVector(FMath::Sin(U * 52.f) * 1.4f, 7.5f * S, -1.0f * S);
                WokRot = FRotator(-9.5f * S, CookingTabletop::WokRestYawDeg, FMath::Sin(U * 48.f) * 3.5f);
            }
            else if (U < 0.58f)
            {
                // Phase B: Crisp upward chef wrist whip (throws meat & tomato cleanly airborne!)
                const float S = Smooth01((U - 0.28f) / 0.30f);
                WokOffset = FVector(FMath::Sin(U * 45.f) * 1.1f, FMath::Lerp(7.5f, -4.5f, S), FMath::Lerp(-1.0f, 9.2f, S));
                WokRot = FRotator(FMath::Lerp(-9.5f, 23.0f, S), CookingTabletop::WokRestYawDeg, FMath::Sin(U * 38.f) * 4.8f);
            }
            else
            {
                // Phase C: Catch & damped metallic settle back onto burner ring
                const float S = Smooth01((U - 0.58f) / 0.42f);
                const float Damp = (1.f - S) * FMath::Sin(S * PI * 3.f) * 0.8f;
                WokOffset = FVector(0.f, FMath::Lerp(-4.5f, 0.f, S), FMath::Lerp(9.2f, 0.f, S) + Damp);
                WokRot = FRotator(FMath::Lerp(23.0f, 0.f, S) + Damp * 2.f, CookingTabletop::WokRestYawDeg, 0.f);
            }
        }
        else if (Heat01 > 0.4f && Cooking->HasAnyFoodInPan() && !bPlatingOrDone)
        {
            // Subtle lively sizzling micro-vibration when hot with food inside
            const float Sizzle = (Cooking->CurrentScorchRatio() > 0.35f) ? 0.55f : 0.18f;
            WokOffset.X = FMath::Sin(VisualTime * 34.f) * Sizzle;
            WokOffset.Y = FMath::Cos(VisualTime * 29.f) * Sizzle;
        }

        // Tip wok gracefully toward relocated foreground serving plate (-6, -25) over 1.25s!
        if (Cooking->CurrentPhase() == ECookingPhase::PlatingAnim)
        {
            const float P = Smooth01(1.f - Cooking->CurrentPlatingRemaining() / 1.25f);
            const float Arc = FMath::Sin(P * PI);
            WokOffset += FVector(-50.f * Arc, -6.f * Arc, 22.f * Arc);
            WokRot += FRotator(0.f, -18.f * Arc, -54.f * Arc);
        }

        WokComp->SetRelativeLocationAndRotation(CookingTabletop::BurnerCenter + WokOffset, WokRot);

        if (OilFilmComp)
        {
            const bool bShowOil = Cooking->HasOilInPan() && Cooking->HasTransferReachedPourApex() && !bPlatingOrDone;
            OilFilmComp->SetVisibility(bShowOil);
            if (bShowOil)
            {
                OilFilmComp->SetRelativeLocationAndRotation(
                    CookingTabletop::BurnerCenter + WokOffset + FVector(0.f, 0.f, 1.25f),
                    FRotator(WokRot.Pitch * 0.6f, VisualTime * 12.f, WokRot.Roll * 0.6f));
            }
        }
    }

    // 3. SimmerStew Mode: Glazed Clay Casserole Pot + Vented Lid Open/Close/Rattle + Simmering Broth + Plating Pour!
    if (!bStirFry && StewPotComp)
    {
        if (StirAnimTimer > 0.f) StirAnimTimer = FMath::Max(0.f, StirAnimTimer - DeltaTime);
        const bool bShouldOpenLid = (Cooking->CurrentTransferIndex() != INDEX_NONE) || (StirAnimTimer > 0.f) || bPlatingOrDone
            || !Cooking->AreAllIngredientsAdded()
            || (Cooking->CurrentHeatLevel() == 0 && !Cooking->IsSimmerTimerActive());
        LidOpenBlend = FMath::FInterpTo(LidOpenBlend, bShouldOpenLid ? 1.f : 0.f, DeltaTime, 7.f);

        FVector PotOffset = FVector::ZeroVector;
        FRotator PotRot = FRotator::ZeroRotator;
        if (Cooking->CurrentPhase() == ECookingPhase::PlatingAnim)
        {
            // Gracefully lift and pour the steaming clay casserole pot into the foreground stoneware soup bowl!
            const float P = Smooth01(1.f - Cooking->CurrentPlatingRemaining() / 1.25f);
            const float Arc = FMath::Sin(P * PI);
            PotOffset = FVector(-46.f * Arc, -6.f * Arc, 20.f * Arc);
            PotRot = FRotator(0.f, -12.f * Arc, -44.f * Arc);
        }
        StewPotComp->SetRelativeLocationAndRotation(CookingTabletop::BurnerCenter + PotOffset, PotRot);

        if (StewLidComp)
        {
            const bool bOverTemp = Cooking->CurrentPanTempC() > (R->TargetTempMax + 4.f);
            const float RattleAmp = (1.f - LidOpenBlend) * (bOverTemp ? 0.85f : (Cooking->IsSimmerTimerActive() ? 0.30f : Heat01 * 0.22f));
            const float SimmerRattle = RattleAmp * FMath::Sin(VisualTime * (bOverTemp ? 42.f : 26.f));
            // Seated flush inside SM_CookingClayPot rim at exact Blender assembly Z = 13.6 cm!
            const FVector LidClosed = CookingTabletop::BurnerCenter + FVector(0.f, 0.f, 13.6f + FMath::Abs(SimmerRattle));
            const FVector LidAside = CookingTabletop::BurnerCenter + FVector(27.f, 22.f, 0.2f);
            const FVector LidPos = FMath::Lerp(LidClosed, LidAside, Smooth01(LidOpenBlend)) + FVector(0.f, 0.f, FMath::Sin(LidOpenBlend * PI) * 14.f);
            StewLidComp->SetRelativeLocationAndRotation(LidPos, FRotator(SimmerRattle * 3.5f, LidOpenBlend * 22.f, 0.f));
        }
        if (BrothComp)
        {
            const bool bIsSteaming = (R->Output == TEXT("dish_crystal_dumplings") || R->MethodLabel.Contains(TEXT("蒸")));
            const bool bShowBroth = !bPlatingOrDone && !bIsSteaming;
            BrothComp->SetVisibility(bShowBroth);
            if (bShowBroth)
            {
                const float FillRatio = Cooking->AddedIngredientFraction();
                const float BrothZ = FMath::Lerp(4.8f, 10.2f, FillRatio) + FMath::Sin(VisualTime * (4.f + Heat01 * 10.f)) * (0.14f + Heat01 * 0.22f);
                BrothComp->SetRelativeLocationAndRotation(
                    CookingTabletop::BurnerCenter + FVector(0.f, 0.f, BrothZ),
                    FRotator(0.f, VisualTime * (7.f + Heat01 * 24.f + (StirAnimTimer > 0.f ? 95.f : 0.f)), 0.f));
                if (BrothMid) BrothMid->SetScalarParameterValue(TEXT("CookFactor"), Cook01);
            }
        }

        // 3B. Medieval Brass & Blown-Glass Hourglass: 180-deg flip on steam-up + live sand draining -> empty at Golden Window!
        if (HourglassFrameComp)
        {
            const bool bTimerOn = Cooking->IsSimmerTimerActive();
            if (bTimerOn && !bWasSimmerTimerActive)
            {
                bWasSimmerTimerActive = true;
                HourglassFlipTimer = 0.72f;
                PlayCue(TEXT("Heat"));
            }
            else if (!bTimerOn)
            {
                bWasSimmerTimerActive = false;
                HourglassFlipTimer = 0.f;
            }
            if (HourglassFlipTimer > 0.f)
            {
                HourglassFlipTimer = FMath::Max(0.f, HourglassFlipTimer - DeltaTime);
            }

            const FVector WaistRest = CookingTabletop::HourglassPos + FVector(0.0, 0.0, CookingTabletop::HourglassHalfHeightCm);
            if (HourglassFlipTimer > 0.f)
            {
                const float U = Smooth01(1.f - HourglassFlipTimer / 0.72f);
                const float LiftZ = FMath::Sin(U * PI) * 5.8f;
                const float FlipRoll = U * 180.f;
                const FVector CurWaist = WaistRest + FVector(0.f, 0.f, LiftZ);
                const FRotator FlipRot(0.f, 0.f, FlipRoll);
                HourglassFrameComp->SetRelativeLocationAndRotation(CurWaist, FlipRot);

                if (U < 0.50f)
                {
                    // First half of 180-deg flip: bottom sand cone rides upward with the flipping glass ampoule
                    if (HourglassSandLowerComp)
                    {
                        HourglassSandLowerComp->SetVisibility(true);
                        const FVector RotFloor = FlipRot.RotateVector(FVector(0.f, 0.f, -7.25f));
                        HourglassSandLowerComp->SetRelativeLocationAndRotation(CurWaist + RotFloor, FlipRot);
                        HourglassSandLowerComp->SetRelativeScale3D(FVector::OneVector);
                    }
                    if (HourglassSandUpperComp) HourglassSandUpperComp->SetVisibility(false);
                }
                else
                {
                    // Second half of 180-deg flip: full sand mass settles smoothly into upper bulb (-90 -> 0 deg upright)!
                    const FRotator UpperRot(0.f, 0.f, FlipRoll - 180.f);
                    if (HourglassSandUpperComp)
                    {
                        HourglassSandUpperComp->SetVisibility(true);
                        HourglassSandUpperComp->SetRelativeLocationAndRotation(CurWaist, UpperRot);
                        HourglassSandUpperComp->SetRelativeScale3D(FVector::OneVector);
                    }
                    if (HourglassSandLowerComp) HourglassSandLowerComp->SetVisibility(false);
                }
                if (HourglassStreamComp) HourglassStreamComp->SetVisibility(false);
            }
            else if (!bTimerOn)
            {
                // Waiting to steam up: hourglass stands ready with full golden sand resting at the bottom
                HourglassFrameComp->SetRelativeLocationAndRotation(WaistRest, FRotator::ZeroRotator);
                if (HourglassSandUpperComp) HourglassSandUpperComp->SetVisibility(false);
                if (HourglassSandLowerComp)
                {
                    HourglassSandLowerComp->SetVisibility(true);
                    HourglassSandLowerComp->SetRelativeLocationAndRotation(WaistRest + FVector(0.f, 0.f, -7.25f), FRotator::ZeroRotator);
                    HourglassSandLowerComp->SetRelativeScale3D(FVector::OneVector);
                }
                if (HourglassStreamComp) HourglassStreamComp->SetVisibility(false);
            }
            else
            {
                // Active draining phase: upper bulb empties right as SimmerElapsedSeconds hits IdealTimeMin (Golden Window)!
                const float DrainFrac = FMath::Clamp(Cooking->CurrentSimmerElapsedSeconds() / FMath::Max(1.f, R->IdealTimeMin), 0.f, 1.f);
                const float Rem = 1.f - DrainFrac;
                const int32 TS = Cooking->CurrentSimmerTimingState();
                // Subtle overdue warning tremor past IdealTimeMax; celebratory micro-ring when just entering Golden Window
                float TremorRoll = 0.f;
                if (TS == 4)
                {
                    TremorRoll = FMath::Sin(VisualTime * 38.f) * 1.4f;
                }
                else if (TS == 3 && (Cooking->CurrentSimmerElapsedSeconds() - R->IdealTimeMin) < 0.75f)
                {
                    const float Decay = 1.f - (Cooking->CurrentSimmerElapsedSeconds() - R->IdealTimeMin) / 0.75f;
                    TremorRoll = FMath::Sin(VisualTime * 30.f) * 0.9f * Decay;
                }
                HourglassFrameComp->SetRelativeLocationAndRotation(WaistRest, FRotator(0.f, 0.f, TremorRoll));

                if (HourglassSandUpperComp)
                {
                    const bool bShowUp = (Rem > 0.015f);
                    HourglassSandUpperComp->SetVisibility(bShowUp);
                    if (bShowUp)
                    {
                        const float Sxy = 0.14f + 0.86f * FMath::Pow(Rem, 0.55f);
                        const float Sz  = 0.05f + 0.95f * Rem;
                        HourglassSandUpperComp->SetRelativeLocationAndRotation(WaistRest, FRotator(0.f, 0.f, TremorRoll));
                        HourglassSandUpperComp->SetRelativeScale3D(FVector(Sxy, Sxy, Sz));
                    }
                }
                if (HourglassSandLowerComp)
                {
                    const bool bShowLo = (DrainFrac > 0.015f);
                    HourglassSandLowerComp->SetVisibility(bShowLo);
                    if (bShowLo)
                    {
                        const float Sxy = 0.18f + 0.82f * FMath::Pow(DrainFrac, 0.50f);
                        const float Sz  = 0.06f + 0.94f * DrainFrac;
                        HourglassSandLowerComp->SetRelativeLocationAndRotation(WaistRest + FVector(0.f, 0.f, -7.25f), FRotator(0.f, 0.f, TremorRoll));
                        HourglassSandLowerComp->SetRelativeScale3D(FVector(Sxy, Sxy, Sz));
                    }
                }
                if (HourglassStreamComp)
                {
                    const bool bFlow = (DrainFrac < 0.995f);
                    HourglassStreamComp->SetVisibility(bFlow);
                    if (bFlow)
                    {
                        const float Shimmer = 0.88f + 0.18f * FMath::Sin(VisualTime * 40.f);
                        HourglassStreamComp->SetRelativeLocationAndRotation(WaistRest, FRotator(0.f, VisualTime * 220.f, 0.f));
                        HourglassStreamComp->SetRelativeScale3D(FVector(Shimmer, Shimmer, 1.f));
                    }
                }
            }
        }
    }

    // 4. Spatula / Stirrer animation (rests naturally INSIDE the wok bowl and scoops smoothly on toss!)
    if (SpatulaComp)
    {
        if (bStirFry)
        {
            const FVector InWokRest = CookingTabletop::BurnerCenter + WokOffset + CookingTabletop::SpatulaInWokRestOffset;
            if (Cooking->CurrentPhase() == ECookingPhase::PlatingAnim)
            {
                const float P = Smooth01(1.f - Cooking->CurrentPlatingRemaining() / 1.25f);
                const float Arc = FMath::Sin(P * PI);
                SpatulaComp->SetRelativeLocationAndRotation(
                    InWokRest + FVector(-8.f * Arc, -6.f * Arc, 11.f * Arc),
                    FRotator(-12.f * Arc, CookingTabletop::SpatulaRestYawDeg - 16.f * Arc, -18.f * Arc));
            }
            else if (TossFrac > 0.f)
            {
                const float U = 1.f - TossFrac;
                const float Env = FMath::Sin(U * PI);
                const float Scoop = FMath::Sin(U * PI * 2.f);
                SpatulaComp->SetRelativeLocationAndRotation(
                    InWokRest + FVector(Scoop * 4.8f, 3.6f * Env, 3.8f * Env),
                    FRotator(-10.f * Env + Scoop * 6.f, CookingTabletop::SpatulaRestYawDeg + Scoop * 18.f, Scoop * 10.f));
            }
            else
            {
                SpatulaComp->SetRelativeLocationAndRotation(
                    InWokRest,
                    FRotator(WokRot.Pitch * 0.45f, CookingTabletop::SpatulaRestYawDeg, WokRot.Roll * 0.45f));
            }
        }
        else
        {
            if (StirAnimTimer > 0.f)
            {
                const float Ang = VisualTime * 9.5f;
                SpatulaComp->SetRelativeLocationAndRotation(
                    CookingTabletop::BurnerCenter + FVector(FMath::Cos(Ang) * 5.2f, FMath::Sin(Ang) * 5.2f, 10.5f),
                    FRotator(-34.f, FMath::RadiansToDegrees(Ang), 0.f));
            }
            else if (LidOpenBlend > 0.55f)
            {
                // When stewpot lid is open, rest spatula naturally perched inside the open copper pot rim!
                SpatulaComp->SetRelativeLocationAndRotation(
                    CookingTabletop::BurnerCenter + FVector(-1.5f, 1.5f, 9.2f),
                    FRotator(-16.f, CookingTabletop::SpatulaRestYawDeg, 0.f));
            }
            else
            {
                // When lid is closed, rest spatula neatly beside the stewpot clear of the lid
                SpatulaComp->SetRelativeLocationAndRotation(
                    CookingTabletop::BurnerCenter + FVector(-22.f, -8.f, 0.4f),
                    FRotator(0.f, -15.f, 0.f));
            }
        }
    }

    // 5. Individual 3D Food Pieces inside Wok (real parabolic flips!) or StewPot (simmering bob!)
    const bool bHidePiecesForPlating = (Cooking->CurrentPhase() == ECookingPhase::Complete);
    for (FTossedFoodPiece& P : FoodPieces)
    {
        if (!P.bActive || !P.Comp.IsValid()) continue;
        P.Comp->SetVisibility(!bHidePiecesForPlating);
        if (bHidePiecesForPlating) continue;

        if (P.Mid.IsValid())
        {
            // Dynamic caramelization raw (0.0) -> seared golden-brown (1.0)!
            P.Mid->SetScalarParameterValue(TEXT("CookFactor"), Cook01);
        }

        if (bStirFry)
        {
            if (P.AirTime > 0.f && P.AirDuration > 0.f)
            {
                P.AirTime += DeltaTime;
                const float T = P.AirTime;
                if (T >= P.AirDuration)
                {
                    P.AirTime = 0.f;
                    // Land at slightly shuffled rest spot inside wok bowl!
                    const float Ang = FMath::Atan2(P.RestLocal.Y, P.RestLocal.X) + 0.72f;
                    const float Rad = FMath::Clamp(P.RestLocal.Size2D(), 2.0f, 10.5f);
                    P.RestLocal = FVector(FMath::Cos(Ang) * Rad, FMath::Sin(Ang) * Rad, 1.4f + (Rad * Rad) * 0.022f);
                    P.RestRot = FRotator(FMath::FRandRange(-18.f, 18.f), FMath::FRandRange(0.f, 360.f), FMath::FRandRange(-18.f, 18.f));
                    P.Comp->SetRelativeLocationAndRotation(CookingTabletop::BurnerCenter + WokOffset + P.RestLocal, P.RestRot);
                }
                else
                {
                    // Exact parabolic flight: p(t) = start + v*t - 0.5*g*t^2 where g = 2*Vz/AirDuration so it lands right back in bowl!
                    const float G = (2.f * P.AirVel.Z) / P.AirDuration;
                    const float U = T / P.AirDuration;
                    const float PullBack = FMath::Sin(U * PI); // Keeps horizontal swirl cleanly over wok mouth
                    const FVector LocalPos(
                        P.AirStart.X + P.AirVel.X * T * (1.f - 0.45f * U),
                        P.AirStart.Y + P.AirVel.Y * PullBack * 0.35f,
                        P.AirStart.Z + P.AirVel.Z * T - 0.5f * G * T * T);
                    const FRotator LocalRot = P.RestRot + P.SpinRate * T;
                    P.Comp->SetRelativeLocationAndRotation(CookingTabletop::BurnerCenter + WokOffset + LocalPos, LocalRot);
                }
            }
            else
            {
                const float SizzleJitter = Heat01 * FMath::Sin(VisualTime * 22.f + P.BobPhase) * 0.25f;
                const FVector BaseP = CookingTabletop::BurnerCenter + WokOffset + P.RestLocal + FVector(0.f, 0.f, FMath::Abs(SizzleJitter));
                P.Comp->SetRelativeLocationAndRotation(BaseP, P.RestRot + FRotator(WokRot.Pitch * 0.5f, 0.f, WokRot.Roll * 0.5f));
            }
        }
        else if (P.bIsDumpling)
        {
            // Steaming crystal dumplings sit upright & snug inside clay pot with gentle steam-puff shudder (0 upside-down tumble!)
            const float SteamZ = 8.4f + FMath::Sin(VisualTime * (4.5f + Heat01 * 7.f) + P.BobPhase) * (0.06f + Heat01 * 0.14f);
            const float BaseAng = FMath::Atan2(P.RestLocal.Y, P.RestLocal.X);
            const float Rad = FMath::Clamp(P.RestLocal.Size2D() * 0.72f, 2.2f, 6.4f);
            P.Comp->SetRelativeLocationAndRotation(
                CookingTabletop::BurnerCenter + FVector(FMath::Cos(BaseAng) * Rad, FMath::Sin(BaseAng) * Rad, SteamZ),
                FRotator(0.f, FMath::RadiansToDegrees(BaseAng) + 90.f, 0.f));
        }
        else
        {
            // SimmerStew: gently bobbing & swirling inside SM_CookingClayPot inner belly (R<=7.6cm, Z=5.0..9.8cm)
            const float FillRatio = Cooking->AddedIngredientFraction();
            const float BrothZ = FMath::Lerp(5.0f, 9.8f, FillRatio);
            const float SwirlAng = FMath::Atan2(P.RestLocal.Y, P.RestLocal.X) + VisualTime * (0.24f + Heat01 * 0.45f + (StirAnimTimer > 0.f ? 2.4f : 0.f));
            const float Rad = FMath::Min(7.6f, P.RestLocal.Size2D() * 0.84f);
            const float Bob = FMath::Sin(VisualTime * (3.0f + Heat01 * 4.f) + P.BobPhase) * (0.35f + Heat01 * 0.45f);
            P.Comp->SetRelativeLocationAndRotation(
                CookingTabletop::BurnerCenter + FVector(FMath::Cos(SwirlAng) * Rad, FMath::Sin(SwirlAng) * Rad, BrothZ + Bob),
                P.RestRot + FRotator(Bob * 10.f, FMath::RadiansToDegrees(SwirlAng), 0.f));
        }
    }

    // 6. Chef's Cleaver Pose & Responsive 1-Click-1-Chop Strike Animation!
    const int32 ActiveChop = Cooking->ActiveChopInputIndex();
    const float ChopU = Cooking->CurrentChopProgress();
    const bool bCuttingMode = Cooking->IsInCuttingBoardMode();
    if (KnifeComp)
    {
        const FVector RestPos = CookingTabletop::ChefKnifeRest;
        const FQuat RestRot = FRotator(0.f, 5.f, 90.f).Quaternion();
        if (!bKnifePoseInit)
        {
            SmoothedKnifePos = RestPos;
            SmoothedKnifeRot = RestRot;
            bKnifePoseInit = true;
        }

        if (ActiveChop != INDEX_NONE && IngredientSlotTopPoints.IsValidIndex(ActiveChop) && ChopU > 0.f && ChopU < 1.f)
        {
            // Single crisp weighted chef chop at slice position StepX corresponding to the current cut number!
            const FVector TargetBase = IngredientSlotTopPoints[ActiveChop];
            const int32 Req = FMath::Max(1, Cooking->InputTargetCuts(ActiveChop));
            const int32 Stroke = FMath::Clamp(Cooking->CurrentChopStrokeIndex(), 1, Req);
            const float SliceFrac = (Req > 1) ? (float(Stroke - 1) / float(Req - 1)) : 0.5f;
            const float StepX = FMath::Lerp(-4.0f, 4.0f, SliceFrac);

            // Fast authoritative downward strike (0 -> 0.42), crisp lift recovery (0.42 -> 1.0)
            float BladeZ = 0.15f;
            float RockPitch = 0.f;
            if (ChopU < 0.42f)
            {
                const float D = ChopU / 0.42f;
                const float EaseDown = D * D;
                BladeZ = FMath::Lerp(10.8f, 0.15f, EaseDown);
                RockPitch = FMath::Lerp(18.f, -5.f, EaseDown);
            }
            else
            {
                const float U = Smooth01((ChopU - 0.42f) / 0.58f);
                BladeZ = FMath::Lerp(0.15f, 10.8f, U);
                RockPitch = FMath::Lerp(-5.f, 14.f, U);
            }
            SmoothedKnifePos = TargetBase + FVector(StepX, 0.f, BladeZ);
            SmoothedKnifeRot = FRotator(RockPitch, 84.f, 0.f).Quaternion();
            KnifeComp->SetRelativeLocationAndRotation(SmoothedKnifePos, SmoothedKnifeRot);
        }
        else if (bCuttingMode)
        {
            // In vertical overhead cutting-board mode, poise the upright cleaver just above & slightly rear
            // of the currently hovered choppable ingredient (never occluding the click silhouette!)
            FVector PoisePos = CookingTabletop::CuttingBoardKnifeHoverPos;
            if (CurrentHover.Object == ECookingTableObject::Ingredient
                && IngredientSlotTopPoints.IsValidIndex(CurrentHover.IngredientIndex)
                && Cooking->IsInputChoppable(CurrentHover.IngredientIndex))
            {
                const int32 Idx = CurrentHover.IngredientIndex;
                const int32 Req = FMath::Max(1, Cooking->InputTargetCuts(Idx));
                const int32 NextStroke = FMath::Clamp(Cooking->InputCutCount(Idx) + 1, 1, Req);
                const float SliceFrac = (Req > 1) ? (float(NextStroke - 1) / float(Req - 1)) : 0.5f;
                const float NextX = FMath::Lerp(-4.0f, 4.0f, SliceFrac);
                PoisePos = IngredientSlotTopPoints[Idx] + FVector(NextX, 4.2f, 11.2f);
            }
            PoisePos.Z += FMath::Sin(VisualTime * 3.2f) * 0.45f;
            const FQuat PoiseRot = FRotator(14.f, 84.f, 0.f).Quaternion();
            SmoothedKnifePos = FMath::VInterpTo(SmoothedKnifePos, PoisePos, DeltaTime, 14.f);
            SmoothedKnifeRot = FMath::QInterpTo(SmoothedKnifeRot, PoiseRot, DeltaTime, 14.f);
            KnifeComp->SetRelativeLocationAndRotation(SmoothedKnifePos, SmoothedKnifeRot);
        }
        else
        {
            SmoothedKnifePos = FMath::VInterpTo(SmoothedKnifePos, RestPos, DeltaTime, 12.f);
            SmoothedKnifeRot = FMath::QInterpTo(SmoothedKnifeRot, RestRot, DeltaTime, 12.f);
            KnifeComp->SetRelativeLocationAndRotation(SmoothedKnifePos, SmoothedKnifeRot);
        }
    }

    // 7. Smooth, Weightful Carry-and-Pour Transfer Animation + Chopped Board Pile Swap!
    const int32 ActiveTransfer = Cooking->CurrentTransferIndex();
    const float TransferFrac = Cooking->CurrentTransferProgress(); // 0 -> 1 over 1.55s (seasonings) / 1.35s (chopped solids)
    static const FVector ChopOffsets[ChoppedPiecesPerSlot] = {
        FVector(-3.8, -1.6, 0.25), FVector(-1.1, 1.8, 0.35), FVector(1.9, -1.4, 0.30), FVector(4.0, 1.5, 0.40)
    };
    static const float ChopYaws[ChoppedPiecesPerSlot] = {18.f, -24.f, 42.f, -12.f};

    for (int32 I = 0; I < IngredientComps.Num(); ++I)
    {
        auto* C = IngredientComps[I].Get();
        if (!C || !R->Inputs.IsValidIndex(I)) continue;
        const int32 Remaining = FMath::Max(0, int32(R->Inputs[I].Count) - Cooking->AddedIngredientCount(I));
        const bool bSeasoning = IngredientIsLiquidOrSpice[I];
        const bool bDirectDeck = IngredientIsDirectDeck.IsValidIndex(I) && IngredientIsDirectDeck[I];
        const bool bChoppedSwapped = !bSeasoning && !bDirectDeck && Cooking->HasChopVisualSwapped(I);
        const bool bShowWhole = !bChoppedSwapped && ((Remaining > 0) || (I == ActiveTransfer) || bSeasoning);
        const bool bShowChopped = bChoppedSwapped && ((Remaining > 0) || (I == ActiveTransfer && TransferFrac < 0.72f));

        C->SetVisibility(bShowWhole);

        const FTransform& RestTf = IngredientRestTransforms[I];
        const FVector SlotTop = IngredientSlotTopPoints.IsValidIndex(I) ? IngredientSlotTopPoints[I] : RestTf.GetLocation();
        const FVector PourTarget = CookingTabletop::BurnerCenter + FVector(-11.f, -3.f, bStirFry ? 25.f : 29.f);

        if (bShowWhole)
        {
            if (I == ActiveTransfer && TransferFrac > 0.f && TransferFrac < 1.f)
            {
                const FString& Def = R->Inputs[I].Item;
                const bool bLiquidBottle = (Def == TEXT("seasoning_oil") || Def == TEXT("seasoning_vinegar"));
                const FRotator PourRot = bLiquidBottle ? FRotator(0.f, -14.f, 78.f)
                    : (bDirectDeck ? FRotator(0.f, -12.f, 62.f) : FRotator(0.f, -16.f, 68.f));
                FVector AnimScale = RestTf.GetScale3D();
                if (TransferFrac < 0.30f)
                {
                    // Measured smooth parabolic pick-up & carry to wok mouth
                    const float S = Smooth01(TransferFrac / 0.30f);
                    FVector Pos = FMath::Lerp(RestTf.GetLocation(), PourTarget, S);
                    Pos.Z += FMath::Sin(S * PI) * 16.f;
                    C->SetRelativeLocationAndRotation(Pos, FQuat::Slerp(RestTf.GetRotation(), PourRot.Quaternion(), Smooth01(S)));
                    C->SetRelativeScale3D(AnimScale);
                }
                else if (TransferFrac < 0.72f)
                {
                    // Deliberate pour hold (liquid cruet / egg bowl crack-pour) OR 3 crisp shakes (salt/sugar jar)
                    const float U = (TransferFrac - 0.30f) / 0.42f;
                    if (bLiquidBottle || bDirectDeck)
                    {
                        const float Dip = FMath::Sin(U * PI) * (bDirectDeck ? 3.0f : 2.2f);
                        const float TiltExtra = FMath::Sin(U * PI) * (bDirectDeck ? 14.f : 10.f);
                        C->SetRelativeLocationAndRotation(
                            PourTarget + FVector(0.f, 0.f, -Dip),
                            (PourRot + FRotator(0.f, 0.f, TiltExtra)).Quaternion());
                    }
                    else
                    {
                        const float Shake = FMath::Sin(U * PI * 6.f) * FMath::Sin(U * PI) * 2.1f;
                        C->SetRelativeLocationAndRotation(
                            PourTarget + FVector(0.f, 0.f, Shake),
                            (PourRot + FRotator(0.f, 0.f, Shake * 4.5f)).Quaternion());
                    }
                    C->SetRelativeScale3D(AnimScale);
                }
                else
                {
                    // Gentle un-tilt & settle back onto oak counter (direct-add empty bowl tapers out cleanly once poured!)
                    const float S = Smooth01((TransferFrac - 0.72f) / 0.28f);
                    FVector Pos = FMath::Lerp(PourTarget, RestTf.GetLocation(), S);
                    Pos.Z += FMath::Sin(S * PI) * 12.f;
                    C->SetRelativeLocationAndRotation(Pos, FQuat::Slerp(PourRot.Quaternion(), RestTf.GetRotation(), S));
                    C->SetRelativeScale3D((bDirectDeck && Remaining == 0) ? AnimScale * (1.f - S) : AnimScale);
                }
            }
            else
            {
                // Subtle rhythmic impact squash + progressive slight widening per knife cut!
                FVector Pos = RestTf.GetLocation();
                FVector Scl = RestTf.GetScale3D();
                const int32 Cuts = Cooking->InputCutCount(I);
                if (!bSeasoning && !bDirectDeck && Cuts > 0)
                {
                    Scl.X *= (1.f + 0.045f * float(FMath::Min(Cuts, 4)));
                }
                if (I == ActiveChop && ChopU > 0.28f && ChopU < 0.68f)
                {
                    const float Impact = FMath::Sin(((ChopU - 0.28f) / 0.40f) * PI);
                    Pos.Z -= Impact * 0.35f;
                    Scl.Z *= (1.f - Impact * 0.08f);
                }
                C->SetRelativeLocationAndRotation(Pos, RestTf.GetRotation());
                C->SetRelativeScale3D(Scl);
            }
        }

        // Chopped 4-piece pile on carving board -> lifts smoothly & cascades into wok over 1.35s!
        for (int32 P = 0; P < ChoppedPiecesPerSlot; ++P)
        {
            auto* Ch = ChoppedBoardComps[I * ChoppedPiecesPerSlot + P].Get();
            if (!Ch) continue;
            Ch->SetVisibility(bShowChopped && Ch->GetStaticMesh() != nullptr);
            if (!Ch->IsVisible()) continue;

            const FVector PieceRest = SlotTop + ChopOffsets[P];
            const FRotator PieceRestRot(0.f, ChopYaws[P], 0.f);
            if (I == ActiveTransfer && TransferFrac > 0.f && TransferFrac < 0.72f)
            {
                const float Stagger = float(P) * 0.045f;
                const float U = FMath::Clamp((TransferFrac - Stagger) / 0.60f, 0.f, 1.f);
                if (U < 0.62f)
                {
                    const float S = Smooth01(U / 0.62f);
                    FVector Pos = FMath::Lerp(PieceRest, PourTarget + ChopOffsets[P] * 0.45f, S);
                    Pos.Z += FMath::Sin(S * PI) * 16.f;
                    Ch->SetRelativeLocationAndRotation(Pos, FRotator(S * 28.f, ChopYaws[P] + S * 35.f, S * 48.f));
                }
                else
                {
                    // Cascade down into the hot wok bowl!
                    const float D = Smooth01((U - 0.62f) / 0.38f);
                    const FVector DropEnd = CookingTabletop::BurnerCenter + FVector(ChopOffsets[P].X * 0.7f, ChopOffsets[P].Y * 0.7f, 2.2f);
                    FVector Pos = FMath::Lerp(PourTarget + ChopOffsets[P] * 0.45f, DropEnd, D * D);
                    Ch->SetRelativeLocationAndRotation(Pos, FRotator(28.f + D * 90.f, ChopYaws[P] + 35.f + D * 70.f, 48.f + D * 80.f));
                }
            }
            else
            {
                Ch->SetRelativeLocationAndRotation(PieceRest, PieceRestRot);
            }
        }
    }

    // 8. Serving Plate -> Finished Plated Hero Dish swap (stays empty if cooking failed!)
    const bool bShowFinishedDish = (Cooking->CurrentPhase() == ECookingPhase::Complete && !Cooking->LastRunFailed()) ||
        (Cooking->CurrentPhase() == ECookingPhase::PlatingAnim && Cooking->CurrentPlatingRemaining() < 0.45f);
    if (PlateComp) PlateComp->SetVisibility(!bShowFinishedDish);
    if (FinishedDishComp) FinishedDishComp->SetVisibility(bShowFinishedDish && FinishedDishComp->GetStaticMesh() != nullptr);

    // 9. Rising Steam & Wok-Hei Sizzle Puffs + Real-time Emerald-Green Hover Silhouette Proxies!
    UpdateSteamPuffs(DeltaTime, Heat01, TossFrac);
    UpdateHoverProxies();
}

void UCookingWorkbenchVisualComponent::UpdateSteamPuffs(float DeltaTime, float Heat01, float TossBoost)
{
    if (!SteamISM || SteamAges.IsEmpty()) return;
    const FCookingRecipe* R = Cooking.IsValid() ? Cooking->CurrentRecipe() : nullptr;
    const bool bClayPotClosedVent = R && (R->Method == ECookingMethod::SimmerStew) && (LidOpenBlend < 0.35f);
    const bool bVentOpenBurst = R && (R->Method == ECookingMethod::SimmerStew) && (StirAnimTimer > 0.f);
    const float TempBoost = (R && R->Method == ECookingMethod::SimmerStew && Cooking->CurrentPanTempC() > R->TargetTempMax + 4.f) ? 0.55f : 0.f;
    const float Rate = (Cooking.IsValid() && Cooking->HasAnyFoodInPan() && (Heat01 > 0.1f || Cooking->IsSimmerTimerActive() || bVentOpenBurst))
        ? (0.38f + Heat01 * 0.55f + TossBoost * 0.9f + TempBoost + (bVentOpenBurst ? 0.65f : 0.f))
        : 0.f;
    // Closed clay pot emits a focused rising steam plume straight from the lid's physical steam vent eyelet (+4.6, -2.4, 18.8)!
    const FVector Origin = bClayPotClosedVent
        ? (CookingTabletop::BurnerCenter + FVector(4.6f, -2.4f, 18.8f))
        : (CookingTabletop::BurnerCenter + FVector(0.f, 0.f, 11.5f));

    for (int32 I = 0; I < SteamAges.Num(); ++I)
    {
        if (Rate <= 0.01f)
        {
            SteamISM->UpdateInstanceTransform(I, FTransform(FQuat::Identity, Origin, FVector::ZeroVector), false, false, true);
            continue;
        }
        SteamAges[I] = FMath::Fmod(SteamAges[I] + DeltaTime * Rate, 1.f);
        const float A = SteamAges[I];
        const float Angle = I * 1.9f + VisualTime * 0.7f;
        const float Drift = bClayPotClosedVent ? (0.6f + A * 3.8f) : (3.5f + A * 9.5f);
        const float RiseZ = bClayPotClosedVent ? (A * (26.f + TempBoost * 20.f)) : (A * (28.f + TossBoost * 16.f));
        const FVector Pos = Origin + FVector(FMath::Cos(Angle) * Drift, FMath::Sin(Angle) * Drift, RiseZ);
        const float Scale = FMath::Sin(A * PI) * (bClayPotClosedVent
            ? (0.09f + Heat01 * 0.10f + TempBoost * 0.10f)
            : (0.14f + Heat01 * 0.16f + TossBoost * 0.12f + (bVentOpenBurst ? 0.10f : 0.f)));
        SteamISM->UpdateInstanceTransform(I, FTransform(FRotator(90.f, Angle * 40.f, 0.f), Pos, FVector(Scale)), false, false, true);
        SteamISM->SetCustomDataValue(I, 0, A, false);
        SteamISM->SetCustomDataValue(I, 1, Heat01, false);
        SteamISM->SetCustomDataValue(I, 2, TossBoost + TempBoost, false);
    }
    SteamISM->MarkRenderStateDirty();
}

FCookingTableHit UCookingWorkbenchVisualComponent::TraceTabletop(const FVector& RayOrigin, const FVector& RayDirection) const
{
    FCookingTableHit Hit;
    if (!bActive || !OriginalMesh.IsValid() || !Cooking.IsValid()) return Hit;
    const FVector Dir = RayDirection.GetSafeNormal();
    if (Dir.IsNearlyZero()) return Hit;
    const FVector RayEnd = RayOrigin + Dir * 1200.0;
    const bool bCuttingOnly = Cooking->IsInCuttingBoardMode();

    // Pass 1: EXACT Complex-Triangle Mesh Hit (sub-millimeter silhouette accuracy, zero AABB overlap!)
    FCollisionQueryParams ComplexParams(SCENE_QUERY_STAT(CookingTabletopExactTrace), true);
    double NearestExact = 1200.0;
    auto TestExact = [&](ECookingTableObject Obj, const UStaticMeshComponent* C, int32 Idx = INDEX_NONE)
    {
        if (!C || !C->IsVisible() || !C->GetStaticMesh()) return;
        FHitResult Res;
        if (const_cast<UStaticMeshComponent*>(C)->LineTraceComponent(Res, RayOrigin, RayEnd, ComplexParams))
        {
            const double Dist = Res.Distance;
            if (Dist >= 0.0 && Dist < NearestExact)
            {
                NearestExact = Dist;
                Hit.Object = Obj;
                Hit.IngredientIndex = Idx;
                Hit.WorldPoint = Res.ImpactPoint;
            }
        }
    };

    if (bCuttingOnly)
    {
        // In vertical overhead cutting-board mode, restrict raycast strictly to choppable board ingredients!
        for (int32 I = 0; I < IngredientComps.Num(); ++I)
        {
            if (!Cooking->IsInputChoppable(I)) continue;
            TestExact(ECookingTableObject::Ingredient, IngredientComps[I], I);
            for (int32 P = 0; P < ChoppedPiecesPerSlot; ++P)
            {
                TestExact(ECookingTableObject::Ingredient, ChoppedBoardComps[I * ChoppedPiecesPerSlot + P], I);
            }
        }
    }
    else
    {
        TestExact(ECookingTableObject::Knife, KnifeComp);
        for (int32 I = 0; I < IngredientComps.Num(); ++I)
        {
            TestExact(ECookingTableObject::Ingredient, IngredientComps[I], I);
            for (int32 P = 0; P < ChoppedPiecesPerSlot; ++P)
            {
                TestExact(ECookingTableObject::Ingredient, ChoppedBoardComps[I * ChoppedPiecesPerSlot + P], I);
            }
        }
        TestExact(ECookingTableObject::Vessel, WokComp);
        TestExact(ECookingTableObject::Vessel, SpatulaComp);
        TestExact(ECookingTableObject::Vessel, StewPotComp);
        TestExact(ECookingTableObject::Vessel, StewLidComp);
        TestExact(ECookingTableObject::HeatLever, HeatLever);
        TestExact(ECookingTableObject::HeatLever, HeatDialBase);
        TestExact(ECookingTableObject::Plate, PlateComp);
        TestExact(ECookingTableObject::Plate, FinishedDishComp);
        TestExact(ECookingTableObject::Manual, ManualComp);
        TestExact(ECookingTableObject::Hourglass, HourglassFrameComp);
    }

    if (Hit.IsValid()) return Hit;

    // Pass 2: Tight zero-bloat OBB fallback ONLY when exact triangle hit found nothing
    // (covers any asset lacking Chaos trimesh or micro-gaps between 4 chopped pieces / thin lever handle).
    double NearestBox = 1200.0;
    auto TestTightBox = [&](ECookingTableObject Obj, const UStaticMeshComponent* C, int32 Idx = INDEX_NONE, float Pad = 0.0f)
    {
        if (!C || !C->IsVisible() || !C->GetStaticMesh()) return;
        const FTransform Tf = C->GetComponentTransform();
        const FVector LocalO = Tf.InverseTransformPosition(RayOrigin);
        const FVector LocalD = Tf.InverseTransformVector(Dir);
        const FBox BaseBox = C->GetStaticMesh()->GetBoundingBox();
        const FBox Box = (Pad > 0.f) ? BaseBox.ExpandBy(Pad) : BaseBox;
        double T = 0.0;
        if (RayBox(LocalO, LocalD, Box, T) && T < NearestBox)
        {
            NearestBox = T;
            Hit.Object = Obj;
            Hit.IngredientIndex = Idx;
            Hit.WorldPoint = RayOrigin + Dir * T;
        }
    };

    if (bCuttingOnly)
    {
        for (int32 I = 0; I < IngredientComps.Num(); ++I)
        {
            if (!Cooking->IsInputChoppable(I)) continue;
            TestTightBox(ECookingTableObject::Ingredient, IngredientComps[I], I, 0.3f);
            for (int32 P = 0; P < ChoppedPiecesPerSlot; ++P)
            {
                TestTightBox(ECookingTableObject::Ingredient, ChoppedBoardComps[I * ChoppedPiecesPerSlot + P], I, 0.8f);
            }
        }
    }
    else
    {
        TestTightBox(ECookingTableObject::Knife, KnifeComp, INDEX_NONE, 0.6f);
        for (int32 I = 0; I < IngredientComps.Num(); ++I)
        {
            TestTightBox(ECookingTableObject::Ingredient, IngredientComps[I], I, 0.2f);
            for (int32 P = 0; P < ChoppedPiecesPerSlot; ++P)
            {
                TestTightBox(ECookingTableObject::Ingredient, ChoppedBoardComps[I * ChoppedPiecesPerSlot + P], I, 0.7f);
            }
        }
        TestTightBox(ECookingTableObject::HeatLever, HeatLever, INDEX_NONE, 0.8f);
        TestTightBox(ECookingTableObject::HeatLever, HeatDialBase, INDEX_NONE, 0.3f);
        TestTightBox(ECookingTableObject::Plate, PlateComp, INDEX_NONE, 0.2f);
        TestTightBox(ECookingTableObject::Plate, FinishedDishComp, INDEX_NONE, 0.2f);
        TestTightBox(ECookingTableObject::Manual, ManualComp, INDEX_NONE, 0.4f);
        TestTightBox(ECookingTableObject::Hourglass, HourglassFrameComp, INDEX_NONE, 0.4f);
        // Never inflate Wok/StewPot AABBs — exact triangle trace handles their curves cleanly!
    }
    return Hit;
}

void UCookingWorkbenchVisualComponent::SetHoverTarget(const FCookingTableHit& Hit, bool bActionable)
{
    if (CurrentHover == Hit && bHoverActionable == bActionable) return;
    CurrentHover = Hit;
    bHoverActionable = bActionable;
    UpdateHoverHighlight();
}

void UCookingWorkbenchVisualComponent::UpdateHoverHighlight()
{
    // Exact Alchemy HoverProxies architecture (AlchemyTransferVisual.cpp:197-235):
    // Mirrors every hovered interactive mesh (including translucent blown-glass oil cruet!) into dedicated
    // CustomDepthStencil=229 proxies so M_CookingHoverOutline draws a razor-sharp emerald-green silhouette!
    HoverSources.Reset();
    auto Add = [this](UStaticMeshComponent* C)
    {
        // Include mesh candidates regardless of momentary visibility so live swaps
        // (whole slab -> 4 chopped pieces, empty plate -> finished dish) highlight seamlessly!
        if (C && C->GetStaticMesh()) HoverSources.Add(C);
    };

    if (CurrentHover.IsValid())
    {
        switch (CurrentHover.Object)
        {
        case ECookingTableObject::Knife:
            Add(KnifeComp);
            break;
        case ECookingTableObject::Ingredient:
            if (IngredientComps.IsValidIndex(CurrentHover.IngredientIndex))
            {
                Add(IngredientComps[CurrentHover.IngredientIndex]);
                for (int32 P = 0; P < ChoppedPiecesPerSlot; ++P)
                {
                    Add(ChoppedBoardComps[CurrentHover.IngredientIndex * ChoppedPiecesPerSlot + P]);
                }
            }
            break;
        case ECookingTableObject::Vessel:
            Add(WokComp);
            Add(SpatulaComp);
            Add(StewPotComp);
            Add(StewLidComp);
            break;
        case ECookingTableObject::HeatLever:
            Add(HeatLever);
            Add(HeatDialBase);
            break;
        case ECookingTableObject::Plate:
            Add(PlateComp);
            Add(FinishedDishComp);
            break;
        case ECookingTableObject::Manual:
            Add(ManualComp);
            break;
        case ECookingTableObject::Hourglass:
            Add(HourglassFrameComp);
            break;
        default:
            break;
        }
    }
    UpdateHoverProxies();
}

void UCookingWorkbenchVisualComponent::UpdateHoverProxies()
{
    if (!OriginalMesh.IsValid() || !GetOwner()) return;
    const int32 Count = FMath::Min(HoverSources.Num(), 16);
    while (HoverProxies.Num() < Count)
    {
        auto* C = NewObject<UStaticMeshComponent>(GetOwner());
        C->SetupAttachment(OriginalMesh.Get());
        C->SetMobility(EComponentMobility::Movable);
        C->SetRenderInMainPass(false);
        C->SetRenderInDepthPass(false);
        C->SetCastShadow(false);
        C->SetVisibleInRayTracing(false);
        C->bAffectDistanceFieldLighting = false;
        C->bReceivesDecals = false;
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        C->SetGenerateOverlapEvents(false);
        C->SetCanEverAffectNavigation(false);
        C->SetCustomDepthStencilValue(CookingTabletop::HoverStencil);
        C->RegisterComponent();
        HoverProxies.Add(C);
    }

    for (int32 I = 0; I < HoverProxies.Num(); ++I)
    {
        auto* Proxy = HoverProxies[I].Get();
        auto* Source = (I < Count) ? HoverSources[I].Get() : nullptr;
        const bool bShow = Proxy && Source && Source->IsVisible() && Source->GetStaticMesh();
        if (!Proxy) continue;
        Proxy->SetRenderCustomDepth(bShow);
        Proxy->SetVisibility(bShow);
        if (!bShow) continue;

        if (Proxy->GetStaticMesh() != Source->GetStaticMesh())
        {
            Proxy->SetStaticMesh(Source->GetStaticMesh());
            if (HoverOpaqueMat)
            {
                for (int32 M = 0; M < Proxy->GetNumMaterials(); ++M)
                    Proxy->SetMaterial(M, HoverOpaqueMat);
            }
        }
        Proxy->SetWorldTransform(Source->GetComponentTransform());
    }
}

void UCookingWorkbenchVisualComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    EndTabletop();
    Super::EndPlay(EndPlayReason);
}
