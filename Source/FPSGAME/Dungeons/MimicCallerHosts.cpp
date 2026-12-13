#include "MimicCallerHosts.h"

#include "MimicCallerAssets.h"
#include "../Characters/FPSFaceCustomizationTypes.h"
#include "Dom/JsonObject.h"
#include "Misc/FileHelper.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace MimicCallerHosts
{
namespace
{
FVector ReadVec(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field, const FVector& Default = FVector::ZeroVector)
{
	const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
	if (!Obj.IsValid() || !Obj->TryGetArrayField(Field, Arr) || !Arr || Arr->Num() < 3)
	{
		return Default;
	}
	return FVector((*Arr)[0]->AsNumber(), (*Arr)[1]->AsNumber(), (*Arr)[2]->AsNumber());
}

FVector ReadVecValue(const TSharedPtr<FJsonValue>& Value)
{
	const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
	if (!Value.IsValid() || !Value->TryGetArray(Arr) || !Arr || Arr->Num() < 3)
	{
		return FVector::ZeroVector;
	}
	return FVector((*Arr)[0]->AsNumber(), (*Arr)[1]->AsNumber(), (*Arr)[2]->AsNumber());
}

void ReadVecList(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field, TArray<FVector>& Out)
{
	const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
	if (!Obj.IsValid() || !Obj->TryGetArrayField(Field, Arr) || !Arr)
	{
		return;
	}
	for (const TSharedPtr<FJsonValue>& V : *Arr)
	{
		Out.Add(ReadVecValue(V));
	}
}

FString NormalizeObjectPath(const FString& In)
{
	// Accept both "/Game/A/B" and "/Game/A/B.B" package forms.
	if (In.IsEmpty() || In.Contains(TEXT(".")))
	{
		return In;
	}
	return In + TEXT(".") + FPaths::GetBaseFilename(In);
}

TArray<FMimicCallerHostSpec> LoadHosts()
{
	TArray<FMimicCallerHostSpec> Result;
	const FString JsonPath = FPaths::Combine(FPaths::ProjectContentDir(), TEXT("ColdSteelData/mimic_caller_hosts.json"));
	FString Text;
	if (!FFileHelper::LoadFileToString(Text, *JsonPath))
	{
		UE_LOG(LogTemp, Display, TEXT("[MimicCaller] Host table not found (%s) -> mimicCaller grotto disabled until authored."), *JsonPath);
		return Result;
	}
	TSharedPtr<FJsonObject> Root;
	const TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(Text);
	if (!FJsonSerializer::Deserialize(Reader, Root) || !Root.IsValid())
	{
		UE_LOG(LogTemp, Warning, TEXT("[MimicCaller] Host table parse failed: %s"), *JsonPath);
		return Result;
	}
	const TArray<TSharedPtr<FJsonValue>>* Hosts = nullptr;
	if (!Root->TryGetArrayField(TEXT("hosts"), Hosts) || !Hosts)
	{
		return Result;
	}
	for (const TSharedPtr<FJsonValue>& HostValue : *Hosts)
	{
		const TSharedPtr<FJsonObject> H = HostValue.IsValid() ? HostValue->AsObject() : nullptr;
		if (!H.IsValid())
		{
			continue;
		}
		FMimicCallerHostSpec S;
		S.Room = H->GetStringField(TEXT("room"));
		const FString SideStr = H->GetStringField(TEXT("side"));
		S.Side = SideStr.IsEmpty() ? TEXT('L') : FChar::ToUpper(SideStr[0]);
		S.ShellPath = NormalizeObjectPath(H->GetStringField(TEXT("shell")));
		S.TerrainPath = NormalizeObjectPath(H->GetStringField(TEXT("terrain")));
		FString Dressing;
		if (H->TryGetStringField(TEXT("dressing"), Dressing))
		{
			S.DressingPath = NormalizeObjectPath(Dressing);
		}
		S.SideNormalLocal = ReadVec(H, TEXT("side_normal_local"), FVector(0.0, S.Side == TEXT('R') ? 1.0 : -1.0, 0.0)).GetSafeNormal2D();
		S.MouthLocal = ReadVec(H, TEXT("mouth_local"));
		S.YawDeg = H->GetNumberField(TEXT("yaw_deg"));
		S.ObbMinLocal = ReadVec(H, TEXT("obb_min"));
		S.ObbMaxLocal = ReadVec(H, TEXT("obb_max"));
		S.LairLocal = ReadVec(H, TEXT("lair_local"));
		S.LairYawDeg = H->HasField(TEXT("lair_yaw_deg")) ? H->GetNumberField(TEXT("lair_yaw_deg")) : S.YawDeg;
		S.BoulderLocal = ReadVec(H, TEXT("boulder_local"), S.LairLocal);
		S.ApproachLocal = ReadVec(H, TEXT("approach_local"), S.LairLocal);
		S.ChamberCenterLocal = ReadVec(H, TEXT("chamber_center_local"), S.LairLocal);
		S.RemainsLocal = ReadVec(H, TEXT("remains_local"), S.LairLocal);
		ReadVecList(H, TEXT("neck_path_local"), S.NeckPathLocal);
		ReadVecList(H, TEXT("debris_drop_local"), S.DebrisDropLocal);
		if (H->HasField(TEXT("hism_clear_radius_cm")))
		{
			S.HismClearRadiusCm = FMath::Max(120.0, H->GetNumberField(TEXT("hism_clear_radius_cm")));
		}
		const TArray<TSharedPtr<FJsonValue>>* Props = nullptr;
		if (H->TryGetArrayField(TEXT("prop_anchors"), Props) && Props)
		{
			for (const TSharedPtr<FJsonValue>& PV : *Props)
			{
				const TSharedPtr<FJsonObject> P = PV.IsValid() ? PV->AsObject() : nullptr;
				if (!P.IsValid())
				{
					continue;
				}
				FMimicCallerHostSpec::FPropAnchor A;
				A.MeshPath = NormalizeObjectPath(P->GetStringField(TEXT("mesh")));
				A.Loc = ReadVec(P, TEXT("loc"));
				const FVector R = ReadVec(P, TEXT("rot"));
				A.Rot = FRotator(R.X, R.Y, R.Z);
				A.Scale = P->HasField(TEXT("scale")) ? static_cast<float>(P->GetNumberField(TEXT("scale"))) : 1.f;
				A.bSolid = P->HasField(TEXT("solid")) ? P->GetBoolField(TEXT("solid")) : false;
				if (!A.MeshPath.IsEmpty())
				{
					S.PropAnchors.Add(MoveTemp(A));
				}
			}
		}
		const FBox LocalBox(S.ObbMinLocal, S.ObbMaxLocal);
		if (S.Room.IsEmpty() || S.ShellPath.IsEmpty() || S.TerrainPath.IsEmpty() || !LocalBox.IsValid || LocalBox.GetVolume() < 1.0)
		{
			UE_LOG(LogTemp, Warning, TEXT("[MimicCaller] Skipping invalid host entry room=%s side=%c"), *S.Room, S.Side);
			continue;
		}
		Result.Add(MoveTemp(S));
	}
	UE_LOG(LogTemp, Display, TEXT("[MimicCaller] Loaded %d grotto host variants from %s"), Result.Num(), *JsonPath);
	return Result;
}
}

const TArray<FMimicCallerHostSpec>& GetAll()
{
	static const TArray<FMimicCallerHostSpec> Hosts = LoadHosts();
	return Hosts;
}

void FindForRoom(const FString& RoomCode, TArray<int32>& OutIndices)
{
	const TArray<FMimicCallerHostSpec>& Hosts = GetAll();
	for (int32 i = 0; i < Hosts.Num(); ++i)
	{
		if (Hosts[i].Room.Equals(RoomCode, ESearchCase::IgnoreCase))
		{
			OutIndices.Add(i);
		}
	}
}

const FMimicCallerHostSpec* GetByIndex(int32 Index)
{
	const TArray<FMimicCallerHostSpec>& Hosts = GetAll();
	return Hosts.IsValidIndex(Index) ? &Hosts[Index] : nullptr;
}

void GatherEncounterAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
	if (!bIncludeVisuals)
	{
		return;
	}
	// Planned (not yet imported) user-picked masters are skipped so the preloader never requests missing packages.
	auto Add = [&Out](const TCHAR* Path)
	{
		const FSoftObjectPath P(Path);
		if (P.IsValid() && FPackageName::DoesPackageExist(P.GetLongPackageName()))
		{
			Out.AddUnique(P);
		}
	};
	using namespace MimicCallerAssets;
	// Human disguise rig (Observatory Female Researcher + modular head + distinct `updo_braids` Groom)
	Add(ResearcherBodyMesh); Add(ResearcherHuddleAnim); Add(ResearcherSnapAnim); Add(ResearcherIdleFallback);
	Add(FPSFaceCatalog::CustomizableHeadMeshPathFor(true));
	Add(FPSFaceCatalog::FemaleEyeLMaterialPath);
	Add(FPSFaceCatalog::FemaleEyeRMaterialPath);
	Add(FPSFaceCatalog::HairMaterialPathFor(true));
	const auto& LashOpt = FPSFaceCatalog::FemaleEyelashStyles[1];
	Add(LashOpt.GroomAssetPath); Add(LashOpt.BindingAssetPath);
	const auto& BrowOpt = FPSFaceCatalog::FemaleEyebrowStyles[1];
	Add(BrowOpt.GroomAssetPath); Add(BrowOpt.BindingAssetPath);
	const int32 HairIdx = FPSFaceCatalog::FindHairIndex(FName(ResearcherHairKey), true);
	const auto& HairOpt = FPSFaceCatalog::FemaleHairStyles[HairIdx];
	Add(HairOpt.GroomAssetPath); Add(HairOpt.BindingAssetPath);

	// Mutation burst & pure SK_MimicSprite true form (zero back crystal/limb attachments)
	Add(BodyMesh); Add(AwakenAnim); Add(BurnRetreatAnim); Add(PounceWindupAnim);
	Add(MutationMistFX); Add(MutationRiftFX); Add(MutationShardMesh); Add(MutationShardMaterial); Add(MutationSnapSfx);
	Add(CharredRemainsMesh); Add(HallucinationEyesMesh); Add(HallucinationEyesMaterial);
	Add(DebrisChunk01); Add(DebrisChunk02); Add(DebrisChunk03); Add(BurnFireFX);
	for (const TCHAR* P : WeakCry) { Add(P); }
	for (const TCHAR* P : PlayerEchoMale) { Add(P); }
	for (const TCHAR* P : PlayerEchoFemale) { Add(P); }
	for (const TCHAR* P : Whisper) { Add(P); }
	Add(CrystalFrictionLoop); Add(Shriek); Add(BurnScream); Add(Heartbeat); Add(Rockfall);
	Add(WeakCryFallback); Add(CrystalFrictionFallback); Add(ShriekFallback); Add(BurnScreamFallback);
	Add(HeartbeatFallback); Add(WhisperFallback); Add(RockfallFallback); Add(FireImpactFallback); Add(ParryClangFallback);
	// Note: active grotto Shell/Terrain/Dressing/PropAnchors are already preloaded per-zone by
	// AMineCavernDungeonGenerator for the single spawned variant only (~107 MB saved vs preloading all 7 variants).
}
}
