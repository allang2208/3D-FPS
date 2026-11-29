#include "ForestVillageRegion.h"
#include "ForestVillageMap.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/AudioComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInterface.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "TimerManager.h"

#if WITH_EDITOR
#include "AssetRegistry/AssetRegistryModule.h"
#include "MeshDescription.h"
#include "Misc/FileHelper.h"
#include "Misc/PackageName.h"
#include "PhysicsEngine/BodySetup.h"
#include "StaticMeshAttributes.h"
#include "StaticMeshCompiler.h"
#include "UObject/SavePackage.h"
#endif

namespace
{
constexpr uint8 FlagLake = 1;
constexpr uint8 FlagRiver = 2;
constexpr uint8 FlagDeepBarrier = 4;
constexpr uint8 FlagWet = 8;

struct FRiverLakeFileHeader
{
    char Magic[4];
    uint32 Version;
    int32 OriginXM;
    int32 OriginYM;
    uint32 Width;
    uint32 Height;
    float LakeWaterZCm;
    uint32 NumRiverAudio;
    uint32 NumLakeAudio;
    float RiverLabelXCm;
    float RiverLabelYCm;
    float LakeLabelXCm;
    float LakeLabelYCm;
};
static_assert(sizeof(FRiverLakeFileHeader) == 52);

struct FRiverLakeDiskCell
{
    int16 WaterZCm;
    int16 DepthCm;
    int8 FlowX;
    int8 FlowY;
    uint8 SpeedCmS;
    uint8 Flags;
};
static_assert(sizeof(FRiverLakeDiskCell) == 8);
}

void AForestVillageRegion::SetRiverSurface(UMaterialInterface* Material)
{
#if WITH_EDITOR
    Modify();
    RiverSurface = Material;
    MarkPackageDirty();
#endif
}

bool AForestVillageRegion::SampleRiverLake(double X, double Y, FForestRiverLakeSample& Out) const
{
    Out = FForestRiverLakeSample();
    if (HasRiverLake())
    {
        const double GX = X * 0.01 - double(RiverLakeOriginM.X);
        const double GY = Y * 0.01 - double(RiverLakeOriginM.Y);
        if (GX >= 0. && GY >= 0. && GX <= double(RiverLakeSize.X - 1) && GY <= double(RiverLakeSize.Y - 1))
        {
            const int32 W = RiverLakeSize.X;
            const int32 I0 = FMath::Clamp(FMath::FloorToInt(GX), 0, W - 2);
            const int32 J0 = FMath::Clamp(FMath::FloorToInt(GY), 0, RiverLakeSize.Y - 2);
            const double U = GX - double(I0);
            const double V = GY - double(J0);

            const int32 Id00 = J0 * W + I0;
            const int32 Id10 = Id00 + 1;
            const int32 Id01 = Id00 + W;
            const int32 Id11 = Id01 + 1;

            const auto Bilerp = [U, V](double A, double B, double C, double D)
            {
                return (A * (1. - U) + B * U) * (1. - V) + (C * (1. - U) + D * U) * V;
            };

            const double Depth = Bilerp(RiverLakeDepthCm[Id00], RiverLakeDepthCm[Id10], RiverLakeDepthCm[Id01], RiverLakeDepthCm[Id11]);
            const double WaterZ = Bilerp(RiverLakeWaterZGrid[Id00], RiverLakeWaterZGrid[Id10], RiverLakeWaterZGrid[Id01], RiverLakeWaterZGrid[Id11]);
            const int32 Nearest = FMath::Clamp(FMath::RoundToInt(GY), 0, RiverLakeSize.Y - 1) * W
                + FMath::Clamp(FMath::RoundToInt(GX), 0, W - 1);
            const uint8 Fl = RiverLakeFlags[Nearest];

            Out.WaterZCm = WaterZ;
            Out.DepthCm = Depth;
            Out.bWet = (Depth > 1.0) && ((Fl & FlagWet) != 0 || Depth > 4.0);
            Out.bIsLake = (Fl & FlagLake) != 0;
            Out.bDeepBarrier = (Fl & FlagDeepBarrier) != 0;
            const double FX = Bilerp(RiverLakeFlowX[Id00], RiverLakeFlowX[Id10], RiverLakeFlowX[Id01], RiverLakeFlowX[Id11]);
            const double FY = Bilerp(RiverLakeFlowY[Id00], RiverLakeFlowY[Id10], RiverLakeFlowY[Id01], RiverLakeFlowY[Id11]);
            Out.FlowDir = FVector2D(FX, FY).GetSafeNormal();
            Out.SpeedCmS = float(Bilerp(RiverLakeSpeedCmS[Id00], RiverLakeSpeedCmS[Id10], RiverLakeSpeedCmS[Id01], RiverLakeSpeedCmS[Id11]));
            if (Out.bWet) return true;
        }
    }
    return SamplePlainsPond(X, Y, Out);
}

bool AForestVillageRegion::IsRiverLakeWet(double X, double Y) const
{
    FForestRiverLakeSample S;
    return SampleRiverLake(X, Y, S);
}

bool AForestVillageRegion::IntersectRiverLakeSegment(const FVector& Start, const FVector& End, FVector& OutPos, FVector& OutNormal) const
{
    if (!HasRiverLake() && !HasPlainsPonds()) return false;
    // Quick 2D AABB reject against combined river-lake + plains ponds domain
    double MinX = HasRiverLake() ? double(RiverLakeOriginM.X) * 100. : double(PlainsOriginM.X) * 100.;
    double MaxX = HasRiverLake() ? double(RiverLakeOriginM.X + RiverLakeSize.X - 1) * 100. : double(PlainsOriginM.X + PlainsSizeM.X) * 100.;
    double MinY = HasRiverLake() ? double(RiverLakeOriginM.Y) * 100. : double(PlainsOriginM.Y) * 100.;
    double MaxY = HasRiverLake() ? double(RiverLakeOriginM.Y + RiverLakeSize.Y - 1) * 100. : double(PlainsOriginM.Y + PlainsSizeM.Y) * 100.;
    if (HasPlainsPonds())
    {
        MinX = FMath::Min(MinX, double(PlainsOriginM.X) * 100.);
        MaxX = FMath::Max(MaxX, double(PlainsOriginM.X + PlainsSizeM.X) * 100.);
        MinY = FMath::Min(MinY, double(PlainsOriginM.Y) * 100.);
        MaxY = FMath::Max(MaxY, double(PlainsOriginM.Y + PlainsSizeM.Y) * 100.);
    }
    if ((Start.X < MinX && End.X < MinX) || (Start.X > MaxX && End.X > MaxX) ||
        (Start.Y < MinY && End.Y < MinY) || (Start.Y > MaxY && End.Y > MaxY))
    {
        return false;
    }
    const double SegLen = FVector::Distance(Start, End);
    if (SegLen < KINDA_SMALL_NUMBER) return false;

    // Fast vertical shortcut (most common case: SampleWater foot query!)
    if (FVector2D::DistSquared(FVector2D(Start), FVector2D(End)) < 4.0)
    {
        FForestRiverLakeSample S;
        if (!SampleRiverLake(Start.X, Start.Y, S)) return false;
        const double ZLo = FMath::Min(Start.Z, End.Z), ZHi = FMath::Max(Start.Z, End.Z);
        if (S.WaterZCm < ZLo || S.WaterZCm > ZHi) return false;
        OutPos = FVector(Start.X, Start.Y, S.WaterZCm);
        OutNormal = FVector::UpVector;
        return true;
    }

    // Parametric march at ~75cm steps with binary refinement for bullets / fireballs / thrown objects
    const int32 Steps = FMath::Clamp(FMath::CeilToInt(SegLen / 75.0), 4, 256);
    double PrevT = 0.;
    FVector PrevP = Start;
    FForestRiverLakeSample PrevS;
    const bool bStartWet = SampleRiverLake(PrevP.X, PrevP.Y, PrevS);
    double PrevAbove = bStartWet ? (PrevP.Z - PrevS.WaterZCm) : 1e6;

    for (int32 K = 1; K <= Steps; ++K)
    {
        const double T = double(K) / double(Steps);
        const FVector P = FMath::Lerp(Start, End, T);
        FForestRiverLakeSample S;
        const bool bWet = SampleRiverLake(P.X, P.Y, S);
        const double Above = bWet ? (P.Z - S.WaterZCm) : 1e6;
        if (bWet && Above <= 0. && PrevAbove > 0.)
        {
            double Lo = PrevT, Hi = T;
            for (int32 Iter = 0; Iter < 6; ++Iter)
            {
                const double Mid = 0.5 * (Lo + Hi);
                const FVector M = FMath::Lerp(Start, End, Mid);
                FForestRiverLakeSample MS;
                if (SampleRiverLake(M.X, M.Y, MS) && M.Z <= MS.WaterZCm) Hi = Mid;
                else Lo = Mid;
            }
            const FVector Hit = FMath::Lerp(Start, End, Hi);
            FForestRiverLakeSample HS;
            if (SampleRiverLake(Hit.X, Hit.Y, HS) && GroundHeight(Hit.X, Hit.Y) < HS.WaterZCm - 1.0)
            {
                OutPos = FVector(Hit.X, Hit.Y, HS.WaterZCm);
                OutNormal = FVector::UpVector;
                return true;
            }
        }
        PrevT = T;
        PrevP = P;
        PrevAbove = Above;
    }
    return false;
}

void AForestVillageRegion::ApplyRiverLakeWaterMaterial(UMaterialInterface* Material)
{
    if (!Material) return;
    if (auto* WaterComp = FindObject<UStaticMeshComponent>(this, TEXT("ForestRiverLakeWater")))
    {
        WaterComp->SetMaterial(0, Material);
    }
    if (auto* PondComp = FindObject<UStaticMeshComponent>(this, TEXT("PlainsPondsWater")))
    {
        PondComp->SetMaterial(0, Material);
    }
}

void AForestVillageRegion::StartRiverLakeAudio()
{
    if (GetNetMode() == NM_DedicatedServer || (!HasRiverLake() && !HasPlainsPonds())) return;
    if (RiverAudioPoints.IsEmpty() && LakeAudioPoints.IsEmpty() && PlainsPondAudioPoints.IsEmpty()) return;

    auto SpawnLoop = [this](const TCHAR* CompName, const TCHAR* SoundPath) -> UAudioComponent*
    {
        USoundBase* Sound = LoadObject<USoundBase>(nullptr, SoundPath);
        if (!Sound) return nullptr;
        auto* Comp = NewObject<UAudioComponent>(this, CompName, RF_Transient);
        Comp->bAutoActivate = false;
        Comp->bAllowSpatialization = true;
        Comp->bOverrideAttenuation = true;
        Comp->AttenuationOverrides.bAttenuate = true;
        Comp->AttenuationOverrides.bSpatialize = true;
        Comp->AttenuationOverrides.AttenuationShape = EAttenuationShape::Sphere;
        Comp->AttenuationOverrides.AttenuationShapeExtents = FVector(600.f, 0.f, 0.f);
        Comp->AttenuationOverrides.FalloffDistance = 4200.f;
        Comp->SetSound(Sound);
        Comp->SetVolumeMultiplier(0.01f);
        Comp->SetupAttachment(GetRootComponent());
        Comp->RegisterComponent();
        return Comp;
    };

    if (!RiverAudioPoints.IsEmpty())
        RiverAudioComp = SpawnLoop(TEXT("ForestRiverAmbientAudio"), TEXT("/Game/SoulCity/Sound/Wav/AmbientLooping/River02.River02"));
    if (!LakeAudioPoints.IsEmpty() || !PlainsPondAudioPoints.IsEmpty())
    {
        LakeAudioComp = SpawnLoop(TEXT("ForestLakeAmbientAudio"), TEXT("/Game/SoulCity/Sound/Wav/AmbientLooping/OceanWaves01.OceanWaves01"));
        if (LakeAudioComp)
        {
            LakeAudioComp->AttenuationOverrides.FalloffDistance = 5400.f;
            LakeAudioComp->SetPitchMultiplier(0.86f); // Gentle calm lake/pond lapping tone
        }
    }

    if (RiverAudioComp || LakeAudioComp)
        GetWorldTimerManager().SetTimer(RiverLakeAudioTimer, this, &AForestVillageRegion::UpdateRiverLakeAudio, 0.25f, true, 0.2f);
}

void AForestVillageRegion::UpdateRiverLakeAudio()
{
    UWorld* World = GetWorld();
    if (!World) return;
    FVector Eye = FVector::ZeroVector;
    bool bFoundEye = false;
    for (auto It = World->GetPlayerControllerIterator(); It; ++It)
    {
        if (auto* PC = It->Get(); PC && PC->IsLocalController() && PC->PlayerCameraManager)
        {
            Eye = PC->PlayerCameraManager->GetCameraLocation();
            bFoundEye = true;
            break;
        }
    }
    if (!bFoundEye) return;

    auto UpdateSource = [&Eye](UAudioComponent* Comp, const TArray<FVector3f>& Points, float MaxRangeCm, float BaseVol)
    {
        if (!Comp || Points.IsEmpty()) return;
        double BestSq = DBL_MAX;
        FVector BestPt = FVector::ZeroVector;
        for (const FVector3f& P : Points)
        {
            const FVector W(P.X, P.Y, P.Z);
            const double D2 = FVector::DistSquared(Eye, W);
            if (D2 < BestSq) { BestSq = D2; BestPt = W; }
        }
        const float Dist = float(FMath::Sqrt(BestSq));
        if (Dist < MaxRangeCm)
        {
            Comp->SetWorldLocation(BestPt);
            const float T = 1.f - FMath::SmoothStep(350.f, MaxRangeCm, Dist);
            Comp->SetVolumeMultiplier(FMath::Clamp(BaseVol * T, 0.01f, 0.65f));
            if (!Comp->IsPlaying()) Comp->Play();
        }
        else if (Comp->IsPlaying())
        {
            Comp->Stop();
        }
    };

    UpdateSource(RiverAudioComp, RiverAudioPoints, 4400.f, 0.40f);
    if (PlainsPondAudioPoints.IsEmpty())
    {
        UpdateSource(LakeAudioComp, LakeAudioPoints, 5600.f, 0.34f);
    }
    else if (LakeAudioComp)
    {
        double BestSq = DBL_MAX;
        FVector BestPt = FVector::ZeroVector;
        bool bIsPond = false;
        for (const FVector3f& P : LakeAudioPoints)
        {
            const FVector W(P.X, P.Y, P.Z);
            const double D2 = FVector::DistSquared(Eye, W);
            if (D2 < BestSq) { BestSq = D2; BestPt = W; bIsPond = false; }
        }
        for (const FVector3f& P : PlainsPondAudioPoints)
        {
            const FVector W(P.X, P.Y, P.Z);
            const double D2 = FVector::DistSquared(Eye, W);
            if (D2 < BestSq) { BestSq = D2; BestPt = W; bIsPond = true; }
        }
        const float MaxRange = bIsPond ? 4200.f : 5600.f;
        const float BaseVol  = bIsPond ? 0.24f  : 0.34f;
        const float Dist = float(FMath::Sqrt(BestSq));
        if (Dist < MaxRange)
        {
            LakeAudioComp->SetWorldLocation(BestPt);
            const float T = 1.f - FMath::SmoothStep(350.f, MaxRange, Dist);
            LakeAudioComp->SetVolumeMultiplier(FMath::Clamp(BaseVol * T, 0.01f, 0.65f));
            if (!LakeAudioComp->IsPlaying()) LakeAudioComp->Play();
        }
        else if (LakeAudioComp->IsPlaying())
        {
            LakeAudioComp->Stop();
        }
    }
}

void AForestVillageRegion::StopRiverLakeAudio()
{
    if (UWorld* World = GetWorld())
        World->GetTimerManager().ClearTimer(RiverLakeAudioTimer);
    if (RiverAudioComp) { RiverAudioComp->Stop(); RiverAudioComp->DestroyComponent(); RiverAudioComp = nullptr; }
    if (LakeAudioComp) { LakeAudioComp->Stop(); LakeAudioComp->DestroyComponent(); LakeAudioComp = nullptr; }
}

bool AForestVillageRegion::InstallRiverLake(const FString& Directory, UMaterialInterface* WaterMaterial)
{
#if WITH_EDITOR
    TArray<uint8> Bytes;
    const FString FilePath = Directory / TEXT("river-lake.bin");
    if (!FFileHelper::LoadFileToArray(Bytes, *FilePath) || Bytes.Num() < int32(sizeof(FRiverLakeFileHeader)))
    {
        UE_LOG(LogTemp, Error, TEXT("InstallRiverLake: failed reading %s"), *FilePath);
        return false;
    }

    FRiverLakeFileHeader Hdr;
    FMemory::Memcpy(&Hdr, Bytes.GetData(), sizeof(Hdr));
    if (FMemory::Memcmp(Hdr.Magic, "FRL1", 4) != 0 || Hdr.Version != 1 || Hdr.Width < 2 || Hdr.Height < 2)
    {
        UE_LOG(LogTemp, Error, TEXT("InstallRiverLake: bad header in %s"), *FilePath);
        return false;
    }

    const int64 CellCount = int64(Hdr.Width) * int64(Hdr.Height);
    const int64 ExpectedSize = int64(sizeof(Hdr)) + CellCount * int64(sizeof(FRiverLakeDiskCell))
        + int64(Hdr.NumRiverAudio + Hdr.NumLakeAudio) * int64(sizeof(FVector3f));
    if (Bytes.Num() != ExpectedSize)
    {
        UE_LOG(LogTemp, Error, TEXT("InstallRiverLake: size mismatch %d != %lld"), Bytes.Num(), ExpectedSize);
        return false;
    }

    Modify();
    RiverLakeOriginM = FIntPoint(Hdr.OriginXM, Hdr.OriginYM);
    RiverLakeSize = FIntPoint(int32(Hdr.Width), int32(Hdr.Height));
    RiverLakeWaterZCm = Hdr.LakeWaterZCm;
    RiverLabelXYCm = FVector2D(Hdr.RiverLabelXCm, Hdr.RiverLabelYCm);
    LakeLabelXYCm = FVector2D(Hdr.LakeLabelXCm, Hdr.LakeLabelYCm);

    RiverLakeWaterZGrid.SetNumUninitialized(int32(CellCount));
    RiverLakeDepthCm.SetNumUninitialized(int32(CellCount));
    RiverLakeFlowX.SetNumUninitialized(int32(CellCount));
    RiverLakeFlowY.SetNumUninitialized(int32(CellCount));
    RiverLakeSpeedCmS.SetNumUninitialized(int32(CellCount));
    RiverLakeFlags.SetNumUninitialized(int32(CellCount));

    const uint8* Ptr = Bytes.GetData() + sizeof(Hdr);
    for (int32 K = 0; K < int32(CellCount); ++K)
    {
        FRiverLakeDiskCell C;
        FMemory::Memcpy(&C, Ptr + K * sizeof(C), sizeof(C));
        RiverLakeWaterZGrid[K] = C.WaterZCm;
        RiverLakeDepthCm[K] = C.DepthCm;
        RiverLakeFlowX[K] = C.FlowX;
        RiverLakeFlowY[K] = C.FlowY;
        RiverLakeSpeedCmS[K] = C.SpeedCmS;
        RiverLakeFlags[K] = C.Flags;
    }
    Ptr += CellCount * sizeof(FRiverLakeDiskCell);

    RiverAudioPoints.SetNumUninitialized(int32(Hdr.NumRiverAudio));
    if (Hdr.NumRiverAudio > 0)
    {
        FMemory::Memcpy(RiverAudioPoints.GetData(), Ptr, Hdr.NumRiverAudio * sizeof(FVector3f));
        Ptr += Hdr.NumRiverAudio * sizeof(FVector3f);
    }
    LakeAudioPoints.SetNumUninitialized(int32(Hdr.NumLakeAudio));
    if (Hdr.NumLakeAudio > 0)
    {
        FMemory::Memcpy(LakeAudioPoints.GetData(), Ptr, Hdr.NumLakeAudio * sizeof(FVector3f));
    }

    // -------------------------------------------------------------------------
    // 1) Bake Water Surface StaticMesh (SM_ForestRiverLakeWater) matching M_RiverPilot vertex-color contract!
    // -------------------------------------------------------------------------
    const int32 W = RiverLakeSize.X, H = RiverLakeSize.Y;
    auto SaveBuiltMesh = [](const FString& PackagePath, const FString& AssetName, FMeshDescription&& Desc,
        UMaterialInterface* Mat, bool bComplexCollision) -> UStaticMesh*
    {
        UPackage* Pkg = CreatePackage(*PackagePath);
        Pkg->FullyLoad();
        auto* Mesh = FindObject<UStaticMesh>(Pkg, *AssetName);
        if (!Mesh) Mesh = NewObject<UStaticMesh>(Pkg, *AssetName, RF_Public | RF_Standalone);
        Mesh->Modify();
        Mesh->GetStaticMaterials().Reset();
        if (Mat) Mesh->GetStaticMaterials().Emplace(Mat, TEXT("Main"));
        if (!Mesh->GetNumSourceModels()) Mesh->AddSourceModel();
        FStaticMeshSourceModel& Src = Mesh->GetSourceModel(0);
        Src.BuildSettings.bGenerateLightmapUVs = false;
        Src.BuildSettings.bRecomputeNormals = false;
        Src.BuildSettings.bRecomputeTangents = true;
        Src.BuildSettings.bUseFullPrecisionUVs = true;
        Mesh->CreateMeshDescription(0, MoveTemp(Desc));
        Mesh->CommitMeshDescription(0);
        Mesh->CreateBodySetup();
        if (bComplexCollision)
            Mesh->GetBodySetup()->CollisionTraceFlag = CTF_UseComplexAsSimple;
        Mesh->Build(false);
        FStaticMeshCompilingManager::Get().FinishCompilation({Mesh});
        FAssetRegistryModule::AssetCreated(Mesh);
        Pkg->MarkPackageDirty();
        FSavePackageArgs SaveArgs;
        SaveArgs.TopLevelFlags = RF_Public | RF_Standalone;
        const FString Filename = FPackageName::LongPackageNameToFilename(PackagePath, FPackageName::GetAssetPackageExtension());
        if (!UPackage::SavePackage(Pkg, Mesh, *Filename, SaveArgs)) return nullptr;
        return Mesh;
    };

    // Water Surface Mesh: include every 1m cell that has at least one wet corner (or neighbor within 1 cell)
    // so water edge tucks cleanly underneath the sloping bank with zero shoreline pinhole cracks!
    TArray<uint8> WetDilated;
    WetDilated.Init(0, W * H);
    for (int32 J = 0; J < H; ++J)
        for (int32 I = 0; I < W; ++I)
            if ((RiverLakeFlags[J * W + I] & FlagWet) != 0)
                for (int32 DJ = -1; DJ <= 1; ++DJ)
                    for (int32 DI = -1; DI <= 1; ++DI)
                    {
                        const int32 NJ = J + DJ, NI = I + DI;
                        if (NI >= 0 && NI < W && NJ >= 0 && NJ < H)
                            WetDilated[NJ * W + NI] = 1;
                    }

    FMeshDescription WaterDesc;
    FStaticMeshAttributes WAttr(WaterDesc);
    WAttr.Register();
    auto WPos = WAttr.GetVertexPositions();
    auto WNorm = WAttr.GetVertexInstanceNormals();
    auto WUV = WAttr.GetVertexInstanceUVs();
    WUV.SetNumChannels(1);
    auto WCol = WAttr.GetVertexInstanceColors();
    const FPolygonGroupID WGroup = WaterDesc.CreatePolygonGroup();
    WAttr.GetPolygonGroupMaterialSlotNames()[WGroup] = TEXT("Main");

    TMap<int32, FVertexInstanceID> WaterVerts;
    auto GetWaterVert = [&](int32 I, int32 J)
    {
        const int32 Id = J * W + I;
        if (const auto* Old = WaterVerts.Find(Id)) return *Old;
        const FVertexID V = WaterDesc.CreateVertex();
        const float WXCm = float((RiverLakeOriginM.X + I) * 100);
        const float WYCm = float((RiverLakeOriginM.Y + J) * 100);
        const float WZCm = float(RiverLakeWaterZGrid[Id]);
        WPos[V] = FVector3f(WXCm, WYCm, WZCm);
        const FVertexInstanceID VI = WaterDesc.CreateVertexInstance(V);
        WNorm[VI] = FVector3f::UpVector;
        WUV.Set(VI, 0, FVector2f(float(RiverLakeOriginM.X + I) * 0.25f, float(RiverLakeOriginM.Y + J) * 0.25f));
        // Exact M_RiverPilot vertex-color contract (R=FlowX*0.5+0.5, G=FlowY*0.5+0.5, B=Speed/160, A=Depth/100)
        const float R = FMath::Clamp(float(RiverLakeFlowX[Id]) / 127.f * 0.5f + 0.5f, 0.f, 1.f);
        const float G = FMath::Clamp(float(RiverLakeFlowY[Id]) / 127.f * 0.5f + 0.5f, 0.f, 1.f);
        const float B = FMath::Clamp(float(RiverLakeSpeedCmS[Id]) / 160.f, 0.f, 1.f);
        const float A = FMath::Clamp(float(FMath::Max<int32>(0, RiverLakeDepthCm[Id])) / 100.f, 0.f, 1.f);
        WCol[VI] = FVector4f(R, G, B, A);
        WaterVerts.Add(Id, VI);
        return VI;
    };

    int32 WaterTris = 0;
    for (int32 J = 0; J < H - 1; ++J)
        for (int32 I = 0; I < W - 1; ++I)
        {
            if (!WetDilated[J * W + I] && !WetDilated[J * W + I + 1] &&
                !WetDilated[(J + 1) * W + I] && !WetDilated[(J + 1) * W + I + 1]) continue;
            const auto A = GetWaterVert(I, J);
            const auto B = GetWaterVert(I + 1, J);
            const auto C = GetWaterVert(I, J + 1);
            const auto D = GetWaterVert(I + 1, J + 1);
            const FVertexInstanceID T0[] = {A, D, B};
            const FVertexInstanceID T1[] = {A, C, D};
            WaterDesc.CreateTriangle(WGroup, MakeArrayView(T0));
            WaterDesc.CreateTriangle(WGroup, MakeArrayView(T1));
            WaterTris += 2;
        }

    UMaterialInterface* ResolvedWaterMat = WaterMaterial
        ? WaterMaterial
        : LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Fluids/RiverPilot20260923/M_RiverPilot.M_RiverPilot"));
    UStaticMesh* WaterMesh = SaveBuiltMesh(
        TEXT("/Game/ForestPathStudy/VillageRegion/RiverLake/SM_ForestRiverLakeWater"),
        TEXT("SM_ForestRiverLakeWater"),
        MoveTemp(WaterDesc), ResolvedWaterMat, false);
    if (!WaterMesh) return false;

    auto* WaterComp = FindObject<UStaticMeshComponent>(this, TEXT("ForestRiverLakeWater"));
    if (!WaterComp)
    {
        WaterComp = NewObject<UStaticMeshComponent>(this, TEXT("ForestRiverLakeWater"), RF_Transactional);
        AddInstanceComponent(WaterComp);
        WaterComp->SetupAttachment(GetRootComponent());
        WaterComp->SetMobility(EComponentMobility::Static);
        WaterComp->RegisterComponent();
    }
    WaterComp->SetRelativeLocation(FVector::ZeroVector);
    WaterComp->SetStaticMesh(WaterMesh);
    if (ResolvedWaterMat) WaterComp->SetMaterial(0, ResolvedWaterMat);
    WaterComp->SetCollisionProfileName(TEXT("NoCollision"));
    WaterComp->SetGenerateOverlapEvents(false);
    WaterComp->SetCanEverAffectNavigation(false);
    WaterComp->SetCastShadow(false);
    WaterComp->bVisibleInRayTracing = false;
    WaterComp->ComponentTags.AddUnique(TEXT("ForestRiverLakeWater"));

    // -------------------------------------------------------------------------
    // 2) Bake Transparent Pawn-Only Deep-Lake Collision Barrier (SM_ForestLakeDeepBarrier)
    //    Extrudes a smooth vertical collision ribbon along the ~1.25m deep-basin boundary!
    // -------------------------------------------------------------------------
    FMeshDescription BarDesc;
    FStaticMeshAttributes BAttr(BarDesc);
    BAttr.Register();
    auto BPos = BAttr.GetVertexPositions();
    auto BNorm = BAttr.GetVertexInstanceNormals();
    auto BUV = BAttr.GetVertexInstanceUVs();
    BUV.SetNumChannels(1);
    const FPolygonGroupID BGroup = BarDesc.CreatePolygonGroup();
    BAttr.GetPolygonGroupMaterialSlotNames()[BGroup] = TEXT("Main");

    const float ZBot = RiverLakeWaterZCm - 360.f;
    const float ZTop = RiverLakeWaterZCm + 320.f;
    int32 BarrierQuads = 0;

    auto AddBarrierQuad = [&](float X0, float Y0, float X1, float Y1, const FVector3f& Nrm)
    {
        const FVertexID V0 = BarDesc.CreateVertex();
        const FVertexID V1 = BarDesc.CreateVertex();
        const FVertexID V2 = BarDesc.CreateVertex();
        const FVertexID V3 = BarDesc.CreateVertex();
        BPos[V0] = FVector3f(X0, Y0, ZBot);
        BPos[V1] = FVector3f(X1, Y1, ZBot);
        BPos[V2] = FVector3f(X1, Y1, ZTop);
        BPos[V3] = FVector3f(X0, Y0, ZTop);

        auto MakeVI = [&](FVertexID V, const FVector3f& N)
        {
            const FVertexInstanceID VI = BarDesc.CreateVertexInstance(V);
            BNorm[VI] = N;
            BUV.Set(VI, 0, FVector2f::ZeroVector);
            return VI;
        };
        // Double-sided quad so Pawn collision blocks reliably from every approach angle
        const FVertexInstanceID A0 = MakeVI(V0, Nrm), A1 = MakeVI(V1, Nrm), A2 = MakeVI(V2, Nrm), A3 = MakeVI(V3, Nrm);
        const FVertexInstanceID F0[] = {A0, A1, A2};
        const FVertexInstanceID F1[] = {A0, A2, A3};
        BarDesc.CreateTriangle(BGroup, MakeArrayView(F0));
        BarDesc.CreateTriangle(BGroup, MakeArrayView(F1));

        const FVertexInstanceID B0 = MakeVI(V0, -Nrm), B1 = MakeVI(V1, -Nrm), B2 = MakeVI(V2, -Nrm), B3 = MakeVI(V3, -Nrm);
        const FVertexInstanceID R0[] = {B0, B2, B1};
        const FVertexInstanceID R1[] = {B0, B3, B2};
        BarDesc.CreateTriangle(BGroup, MakeArrayView(R0));
        BarDesc.CreateTriangle(BGroup, MakeArrayView(R1));
        ++BarrierQuads;
    };

    auto IsDeep = [&](int32 I, int32 J) -> bool
    {
        if (I < 0 || I >= W || J < 0 || J >= H) return false;
        return (RiverLakeFlags[J * W + I] & FlagDeepBarrier) != 0;
    };

    for (int32 J = 0; J < H; ++J)
    {
        for (int32 I = 0; I < W; ++I)
        {
            if (!IsDeep(I, J)) continue;
            const float XLo = float((RiverLakeOriginM.X + I) * 100 - 50);
            const float XHi = XLo + 100.f;
            const float YLo = float((RiverLakeOriginM.Y + J) * 100 - 50);
            const float YHi = YLo + 100.f;
            if (!IsDeep(I - 1, J)) AddBarrierQuad(XLo, YLo, XLo, YHi, FVector3f(-1, 0, 0));
            if (!IsDeep(I + 1, J)) AddBarrierQuad(XHi, YHi, XHi, YLo, FVector3f(1, 0, 0));
            if (!IsDeep(I, J - 1)) AddBarrierQuad(XHi, YLo, XLo, YLo, FVector3f(0, -1, 0));
            if (!IsDeep(I, J + 1)) AddBarrierQuad(XLo, YHi, XHi, YHi, FVector3f(0, 1, 0));
        }
    }

    UMaterialInterface* BarrierMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
    UStaticMesh* BarrierMesh = SaveBuiltMesh(
        TEXT("/Game/ForestPathStudy/VillageRegion/RiverLake/SM_ForestLakeDeepBarrier"),
        TEXT("SM_ForestLakeDeepBarrier"),
        MoveTemp(BarDesc), BarrierMat, true);
    if (!BarrierMesh) return false;

    auto* BarrierComp = FindObject<UStaticMeshComponent>(this, TEXT("ForestLakeDeepBarrier"));
    if (!BarrierComp)
    {
        BarrierComp = NewObject<UStaticMeshComponent>(this, TEXT("ForestLakeDeepBarrier"), RF_Transactional);
        AddInstanceComponent(BarrierComp);
        BarrierComp->SetupAttachment(GetRootComponent());
        BarrierComp->SetMobility(EComponentMobility::Static);
        BarrierComp->RegisterComponent();
    }
    BarrierComp->SetRelativeLocation(FVector::ZeroVector);
    BarrierComp->SetStaticMesh(BarrierMesh);
    BarrierComp->SetVisibility(false);
    BarrierComp->SetHiddenInGame(true);
    BarrierComp->SetCastShadow(false);
    BarrierComp->bVisibleInRayTracing = false;
    BarrierComp->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
    BarrierComp->SetCollisionObjectType(ECC_WorldStatic);
    BarrierComp->SetCollisionResponseToAllChannels(ECR_Ignore);
    BarrierComp->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
    BarrierComp->SetGenerateOverlapEvents(false);
    BarrierComp->SetCanEverAffectNavigation(true);
    BarrierComp->ComponentTags.AddUnique(TEXT("ForestLakeDeepBarrier"));

    MarkPackageDirty();
    UE_LOG(LogTemp, Display, TEXT("INSTALL_RIVER_LAKE OK: grid=%dx%d waterTris=%d barrierQuads=%d riverAudio=%d lakeAudio=%d"),
        W, H, WaterTris, BarrierQuads, RiverAudioPoints.Num(), LakeAudioPoints.Num());
    return true;
#else
    return false;
#endif
}
