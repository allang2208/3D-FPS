#include "MirrorPhantomBoss.h"
#include "UnknownHumanoidAnimInstance.h"

#include "../Characters/FPSBodyHeadGrooms.h"
#include "../Characters/FPSBodyKukriDualGripData.h"
#include "../Characters/FPSBodyKukriGripData.h"
#include "../Characters/FPSBodyStaffGrip.h"
#include "../Characters/FPSFaceCustomizationApply.h"
#include "../Characters/FPSModularOutfitComponent.h"
#include "../Characters/FPSPlayerBodyGrip.h"
#include "../Characters/FPSPlayerHeadAnimInstance.h"
#include "../UI/ColdSteelPickup.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../Weapons/Bow/BowAssembly.h"
#include "../Weapons/Bow/BowFlexMeshComponent.h"
#include "../Weapons/FPSWeaponFXComponent.h"
#include "../Weapons/GunsmithSystem.h"
#include "../Weapons/ModularSwordVisual.h"
#include "../Weapons/Spellbook/SpellbookBookOrientation.h"
#include "../Weapons/Staff/StaffAssembly.h"
#include "../Weapons/Staff/StaffGripPose.h"
#include "Animation/AnimSequence.h"
#include "Animation/Skeleton.h"
#include "Components/CapsuleComponent.h"
#include "Components/MeshComponent.h"
#include "Components/PoseableMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/GameInstance.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
#include "GroomComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "NiagaraSystem.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "Serialization/JsonSerializer.h"

namespace MirrorPhantomVis
{
constexpr TCHAR ShadowBodyMatPath[] =
	TEXT("/Game/Dungeons/UniversalEvents/EerieMirror/Materials/M_MirrorPhantom_Shadow.M_MirrorPhantom_Shadow");
constexpr TCHAR ShadowHairMatPath[] =
	TEXT("/Game/Dungeons/UniversalEvents/EerieMirror/Materials/M_MirrorPhantom_ShadowHair.M_MirrorPhantom_ShadowHair");
constexpr TCHAR FlashPath[] =
	TEXT("/Game/Weapons/GunplayFX/NS_FPS_MuzzleFlashV10.NS_FPS_MuzzleFlashV10");

using FObj = TSharedPtr<FJsonObject>;

const FObj& PlayerRecipe()
{
	static const FObj Recipe = []
	{
		FString Text;
		FObj Root;
		if (FFileHelper::LoadFileToString(Text, *(FPaths::ProjectContentDir() / TEXT("ColdSteelData/player_body.json"))))
		{
			FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Root);
		}
		return Root;
	}();
	return Recipe;
}

FObj Obj(const FObj& Parent, const FString& Key)
{
	const FObj* Val = nullptr;
	return (Parent && Parent->TryGetObjectField(Key, Val)) ? *Val : nullptr;
}

FString Str(const FObj& Parent, const FString& Key)
{
	FString Out;
	if (Parent) Parent->TryGetStringField(Key, Out);
	return Out;
}

FVector Vec(const FObj& Parent, const TCHAR* Key, FVector Fallback)
{
	const TArray<TSharedPtr<FJsonValue>>* Values = nullptr;
	if (Parent && Parent->TryGetArrayField(Key, Values) && Values->Num() == 3)
	{
		return FVector((*Values)[0]->AsNumber(), (*Values)[1]->AsNumber(), (*Values)[2]->AsNumber());
	}
	return Fallback;
}

template <class T>
T* ResolveAsset(const FString& Path)
{
	return Path.IsEmpty() ? nullptr : Cast<T>(FSoftObjectPath(Path).ResolveObject());
}

void AddPath(TArray<FSoftObjectPath>& Out, const FString& Path)
{
	if (!Path.IsEmpty())
	{
		Out.AddUnique(FSoftObjectPath(Path));
	}
}

void GatherGroomsFromObj(const FObj& Parent, TArray<FObj>& OutGrooms, TArray<FSoftObjectPath>& OutPaths)
{
	const TArray<TSharedPtr<FJsonValue>>* Rows = nullptr;
	if (!Parent || !Parent->TryGetArrayField(TEXT("grooms"), Rows))
	{
		return;
	}
	for (const auto& Val : *Rows)
	{
		const FObj G = Val->AsObject();
		if (!G) continue;
		OutGrooms.Add(G);
		AddPath(OutPaths, Str(G, TEXT("asset")));
		AddPath(OutPaths, Str(G, TEXT("binding")));
	}
}

FTransform SampleChain(const UAnimSequence& Idle, FName Bone)
{
	const auto& Ref = Idle.GetSkeleton()->GetReferenceSkeleton();
	FTransform Result = FTransform::Identity;
	for (int32 Idx = Ref.FindBoneIndex(Bone); Idx != INDEX_NONE; Idx = Ref.GetParentIndex(Idx))
	{
		FTransform Local;
		Idle.GetBoneTransform(Local, FSkeletonPoseBoneIndex(Idx), FAnimExtractContext(0., false), false);
		Result = Result * Local;
	}
	return Result;
}

FColdSteelItem MakeSlotItem(UColdSteelStatusModel& Catalog, const FString& Def, const FString& DataJson)
{
	FColdSteelItem It;
	It.Definition = Def;
	It.Data = !DataJson.IsEmpty() ? DataJson : Catalog.ItemDefinitions().FindRef(Def);
	return It;
}

void GatherSlotClipMap(
	const FObj& Bank,
	const FMirrorPhantomWeaponSlot& Slot,
	const FColdSteelItem& Item,
	const FString& BookMesh,
	TMap<FName, FString>& OutClips,
	TArray<FSoftObjectPath>& OutPaths)
{
	const bool bHammer = ColdSteelInventory::IsTwoHandedBlunt(Item);
	const bool bBlade = ColdSteelInventory::IsOneHandedBlade(Item);
	const FString Family = (Slot.Role == EUnknownRole::Gun)
		? (ColdSteelInventory::Text(Item, TEXT("weaponType")) == TEXT("pistol") ? TEXT("Pistol") : TEXT("Rifle"))
		: (bHammer ? TEXT("Warhammer") : TEXT("Unarmed"));

	auto Clip = [&](FName Key, const FString& Id)
	{
		const FString Path = Str(Bank, Id);
		if (!Path.IsEmpty())
		{
			OutClips.Add(Key, Path);
			AddPath(OutPaths, Path);
		}
	};

	Clip(TEXT("Idle"), (Slot.Role == EUnknownRole::Melee && !bHammer)
		? (bBlade ? TEXT("Kukri.FullBody.Idle") : TEXT("Melee.FullBody.Idle"))
		: Family + TEXT(".Idle"));
	Clip(TEXT("Walk"), Family + TEXT(".Walk.Fwd"));
	Clip(TEXT("Run"), Family + TEXT(".Jog.Fwd"));
	for (const TCHAR* Dir : { TEXT("Fwd"), TEXT("Fwd_Right"), TEXT("Right"), TEXT("Bwd_Right"),
		TEXT("Bwd"), TEXT("Bwd_Left"), TEXT("Left"), TEXT("Fwd_Left") })
	{
		Clip(FName(*(FString(TEXT("Walk.")) + Dir)), Family + TEXT(".Walk.") + Dir);
		Clip(FName(*(FString(TEXT("Run.")) + Dir)), Family + TEXT(".Jog.") + Dir);
	}
	if (Slot.Role == EUnknownRole::Melee)
	{
		Clip(TEXT("Swing"), bHammer ? TEXT("Warhammer.FullBody.Slash1")
			: (bBlade ? TEXT("Kukri.FullBody.Slash1") : TEXT("Melee.FullBody.Slash1")));
		if (bBlade && OutClips.Contains(TEXT("Swing"))) OutClips.Add(TEXT("BladeSwing"), OutClips.FindRef(TEXT("Swing")));
		if (bHammer && OutClips.Contains(TEXT("Swing"))) OutClips.Add(TEXT("HammerSwing"), OutClips.FindRef(TEXT("Swing")));
	}
	if (Slot.Role == EUnknownRole::Gun)
	{
		Clip(TEXT("Reload"), Family + TEXT(".Reload"));
		AddPath(OutPaths, FlashPath);
		Clip(TEXT("CrouchIdle"), TEXT("Crouch.Idle"));
		for (const TCHAR* Dir : { TEXT("Fwd"), TEXT("Fwd_Right"), TEXT("Right"), TEXT("Bwd_Right"),
			TEXT("Bwd"), TEXT("Bwd_Left"), TEXT("Left"), TEXT("Fwd_Left") })
		{
			Clip(FName(*(FString(TEXT("Crouch.")) + Dir)), FString(TEXT("Crouch.Walk.")) + Dir);
		}
	}
	if (Slot.Role == EUnknownRole::Bow)
	{
		Clip(TEXT("Idle"), TEXT("Bow.Sparrow.Carry"));
		Clip(TEXT("BowDraw"), TEXT("Bow.Sparrow.Draw"));
		Clip(TEXT("BowHold"), TEXT("Bow.Sparrow.Hold"));
		Clip(TEXT("BowRelease"), TEXT("Bow.Sparrow.Release"));
		Clip(TEXT("DualIdle"), TEXT("Kukri.FullBody.Dual.Idle"));
		Clip(TEXT("DualSwing"), TEXT("Kukri.FullBody.Dual.Slash1"));
	}
	if (Slot.Role == EUnknownRole::Magic)
	{
		Clip(TEXT("StaffCarry"), TEXT("Staff.NativeArm.Carry"));
		if (!BookMesh.IsEmpty()) Clip(TEXT("BookCarry"), TEXT("Staff.BookCarry"));
		Clip(TEXT("Gather"), TEXT("Staff.FullBody.CastGather"));
		Clip(TEXT("Release"), TEXT("Staff.FullBody.CastRelease"));
	}
	else if (Slot.bHasOffhandSpellbook)
	{
		if (!BookMesh.IsEmpty()) Clip(TEXT("BookCarry"), TEXT("Staff.BookCarry"));
		Clip(TEXT("Gather"), TEXT("Staff.FullBody.CastGather"));
		Clip(TEXT("Release"), TEXT("Staff.FullBody.CastRelease"));
	}
	Clip(TEXT("Stagger"), TEXT("Melee.FullBody.GuardHit"));
	Clip(TEXT("Dead"), TEXT("Dead"));
}

bool FitHeldMelee(
	UStaticMeshComponent& Held,
	const FString& HeldRigPath,
	const FString& HeldIdlePath,
	const FColdSteelItem& Item,
	const USkeletalMesh& Body,
	FTransform* SupportGrip = nullptr,
	TArray<TPair<int32, FQuat>>* Fingers = nullptr)
{
	auto* Rig = ResolveAsset<USkeletalMesh>(HeldRigPath);
	if (!Rig) return false;
	const FName Palm(TEXT("hand_r")), WeaponBone(TEXT("WPN_root"));
	FFPSBodyGripRig Retarget;
	Retarget.Initialize(Rig->GetRefSkeleton(), Body.GetRefSkeleton(), Palm, Palm);
	if (!Retarget.IsValid()) return false;

	FTransform WeaponFrame = FTransform::Identity, HandFrame = FTransform::Identity;
	FTransform Mount = ColdSteelModularSword::BoneMount(Item);
	if (ColdSteelInventory::UsesKukriMoveset(Item))
	{
		for (const auto& Bone : FPSBodyKukriGripData::Bones)
		{
			if (Bone.Name == Palm) HandFrame = Bone.Transform;
			else if (Bone.Name == WeaponBone) WeaponFrame = Bone.Transform;
		}
		Mount = FTransform(FQuat::Identity, FVector::ZeroVector, FVector(.01));
	}
	else if (auto* Idle = ResolveAsset<UAnimSequence>(HeldIdlePath); Idle && Idle->GetSkeleton()
		&& Idle->GetSkeleton()->GetReferenceSkeleton().FindBoneIndex(WeaponBone) != INDEX_NONE)
	{
		HandFrame = SampleChain(*Idle, Palm);
		WeaponFrame = SampleChain(*Idle, WeaponBone);
		if (!ColdSteelModularSword::Supports(Item)) WeaponFrame.SetScale3D(FVector::OneVector);
	}
	else return false;

	HandFrame.SetScale3D(FVector::OneVector);
	if (SupportGrip)
	{
		auto* Idle = ResolveAsset<UAnimSequence>(HeldIdlePath);
		FFPSBodyGripRig Support;
		Support.Initialize(Rig->GetRefSkeleton(), Body.GetRefSkeleton(), TEXT("hand_l"), TEXT("hand_l"));
		if (!Idle || !Support.IsValid()) return false;
		FTransform Left = SampleChain(*Idle, TEXT("hand_l"));
		Left.SetScale3D(FVector::OneVector);
		*SupportGrip = Support.Mount.Inverse() * Left.GetRelativeTransform(HandFrame) * Retarget.Mount;
		SupportGrip->SetScale3D(FVector::OneVector);
	}
	if (Fingers)
	{
		TArray<FTransform> SourcePose = Retarget.SourceBind;
		if (ColdSteelInventory::UsesKukriMoveset(Item))
		{
			for (const auto& Bone : FPSBodyKukriGripData::Bones)
				if (const int32 I = Rig->GetRefSkeleton().FindBoneIndex(Bone.Name); I != INDEX_NONE) SourcePose[I] = Bone.Transform;
		}
		else if (auto* Idle = ResolveAsset<UAnimSequence>(HeldIdlePath))
		{
			for (int32 I = 0; I < SourcePose.Num(); ++I)
				SourcePose[I] = SampleChain(*Idle, Rig->GetRefSkeleton().GetBoneName(I));
		}
		auto Store = [&](const FFPSBodyGripRig& Grip)
		{
			TArray<FTransform> Fitted;
			Grip.Transfer(SourcePose, Fitted);
			for (int32 I : Grip.Descendants) Fingers->Emplace(I, Fitted[I].GetRotation());
		};
		Store(Retarget);
		if (SupportGrip)
		{
			FFPSBodyGripRig Support;
			Support.Initialize(Rig->GetRefSkeleton(), Body.GetRefSkeleton(), TEXT("hand_l"), TEXT("hand_l"));
			Store(Support);
		}
	}
	Held.SetRelativeTransform((Mount * WeaponFrame).GetRelativeTransform(HandFrame) * Retarget.Mount);
	return true;
}
} // namespace MirrorPhantomVis

void AMirrorPhantomBoss::OnRep_MirrorConfig()
{
	RefreshCustomPresentation();
}

void AMirrorPhantomBoss::OnRep_ActiveMirrorSlot()
{
	if (!MirrorConfig.bConfigured)
	{
		return;
	}
	MirrorConfig.ActiveSlot = FMath::Clamp(ReplicatedActiveSlot, 0, FMath::Max(0, MirrorConfig.SlotCount - 1));
	const FMirrorPhantomWeaponSlot& S = MirrorConfig.GetSlot(MirrorConfig.ActiveSlot);
	Loadout.Role = S.Role;
	Loadout.Weapon = S.WeaponDef;
	Loadout.Offhand = S.OffhandDef;
	if (bPreloadComplete && bBaseAppearanceBuilt)
	{
		RebuildActiveWeaponPresentation();
	}
}

void AMirrorPhantomBoss::RefreshCustomPresentation()
{
	if (!MirrorConfig.bConfigured || !GetGameInstance() || (!HasActorBegunPlay() && !IsActorBeginningPlay()))
	{
		return;
	}
	if (!bPreloadComplete)
	{
		if (!PhantomPreloadHandle)
		{
			StartPhantomAssetPreload();
		}
		return;
	}
	if (!bBaseAppearanceBuilt)
	{
		BuildBasePhantomAppearance();
	}
	RebuildActiveWeaponPresentation();
}

void AMirrorPhantomBoss::EnsureShadowMaterialsLoaded()
{
	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		return;
	}
	if (!ShadowBodyBaseMat)
	{
		ShadowBodyBaseMat = Cast<UMaterialInterface>(StaticLoadObject(UMaterialInterface::StaticClass(), nullptr, MirrorPhantomVis::ShadowBodyMatPath));
	}
	if (!ShadowHairBaseMat)
	{
		ShadowHairBaseMat = Cast<UMaterialInterface>(StaticLoadObject(UMaterialInterface::StaticClass(), nullptr, MirrorPhantomVis::ShadowHairMatPath));
	}
	if (ShadowBodyBaseMat && !ShadowBodyMID)
	{
		ShadowBodyMID = UMaterialInstanceDynamic::Create(ShadowBodyBaseMat, this);
		ShadowBodyMID->SetScalarParameterValue(TEXT("DissolveAlpha"), 1.0f);
		ShadowBodyMID->SetScalarParameterValue(TEXT("HitFlash"), 0.0f);
	}
	if (ShadowHairBaseMat && !ShadowHairMID)
	{
		ShadowHairMID = UMaterialInstanceDynamic::Create(ShadowHairBaseMat, this);
		ShadowHairMID->SetScalarParameterValue(TEXT("DissolveAlpha"), 1.0f);
		ShadowHairMID->SetScalarParameterValue(TEXT("HitFlash"), 0.0f);
	}
}

void AMirrorPhantomBoss::StartPhantomAssetPreload()
{
	using namespace MirrorPhantomVis;
	auto* Catalog = GetGameInstance() ? GetGameInstance()->GetSubsystem<UColdSteelStatusModel>() : nullptr;
	auto* Guns = GetGameInstance() ? GetGameInstance()->GetSubsystem<UGunsmithSystem>() : nullptr;
	if (!Catalog)
	{
		return;
	}

	const bool bDedicated = (GetNetMode() == NM_DedicatedServer) || IsRunningDedicatedServer();
	const FObj& Root = PlayerRecipe();
	const FObj Variant = Obj(Obj(Root, TEXT("body_variants")), MirrorConfig.Body.ToString());
	const FObj Selected = Variant ? Variant : Root;
	const FObj Bank = Obj(Selected, TEXT("clips"));

	TArray<FSoftObjectPath> Paths;
	AddPath(Paths, Str(Selected, TEXT("body_mesh")));

	if (!bDedicated)
	{
		AddPath(Paths, ShadowBodyMatPath);
		AddPath(Paths, ShadowHairMatPath);

		const FObj HeadsObj = Obj(Selected, TEXT("heads"));
		FObj Head = Obj(HeadsObj, MirrorConfig.HeadId.ToString());
		if (!Head) Head = Obj(HeadsObj, MirrorConfig.Body.ToString());
		AddPath(Paths, Str(Head, TEXT("mesh")));

		FObj Headwear;
		for (const FFPSBodyOutfitSlot& OS : MirrorConfig.Outfit)
		{
			if (OS.Slot == 1)
			{
				Headwear = Obj(Obj(Selected, TEXT("head_equipment")), OS.Definition.ToString());
				break;
			}
		}
		AddPath(Paths, Str(Headwear, TEXT("static_mesh")));
		AddPath(Paths, Str(Headwear, TEXT("skeletal_mesh")));

		bool bCoversHair = false, bHidesHead = false;
		if (Headwear)
		{
			Headwear->TryGetBoolField(TEXT("covers_scalp_hair"), bCoversHair);
			Headwear->TryGetBoolField(TEXT("hide_head_mesh"), bHidesHead);
		}
		if (!bHidesHead)
		{
			TArray<FObj> DummyGrooms;
			GatherGroomsFromObj(Head, DummyGrooms, Paths);
			if (!bCoversHair)
			{
				const FObj Styles = Obj(Head, TEXT("hair_styles"));
				FObj StyleObj = !MirrorConfig.HairId.IsNone() ? Obj(Styles, MirrorConfig.HairId.ToString()) : nullptr;
				if (!StyleObj) StyleObj = Obj(Styles, Str(Head, TEXT("default_hair")));
				GatherGroomsFromObj(StyleObj, DummyGrooms, Paths);
			}
		}
	}

	// Preload BOTH Slot 0 & Slot 1 weapons, sub-parts, and animation clips in ONE single async request!
	for (int32 s = 0; s < MirrorConfig.SlotCount; ++s)
	{
		const FMirrorPhantomWeaponSlot& S = MirrorConfig.GetSlot(s);
		if (!S.bValid) continue;
		FColdSteelItem Item = MakeSlotItem(*Catalog, S.WeaponDef, S.WeaponData);
		FColdSteelItem Off = MakeSlotItem(*Catalog, S.OffhandDef, S.OffhandData);
		if (S.Role == EUnknownRole::Bow && Guns)
		{
			Item = Guns->ResolveBowVisual(Item);
		}

		FString BookMesh;
		if ((S.Role == EUnknownRole::Magic || S.bHasOffhandSpellbook) && !S.OffhandDef.IsEmpty())
		{
			BookMesh = ColdSteelInventory::Text(Off, TEXT("world_mesh"));
			if (!bDedicated)
			{
				AddPath(Paths, BookMesh);
				AddPath(Paths, TEXT("/Game/Characters/ModularOutfit20260924/BarePalmV7/M4/SK_M4_BareArmsV7.SK_M4_BareArmsV7"));
			}
		}

		TMap<FName, FString> DummyClips;
		GatherSlotClipMap(Bank, S, Item, BookMesh, DummyClips, Paths);

		if (S.Role == EUnknownRole::Bow)
		{
			AddPath(Paths, ColdSteelInventory::Text(Item, TEXT("bow_part_arrow_mesh")));
		}

		if (!bDedicated)
		{
			AddPath(Paths, ColdSteelInventory::Text(Item, TEXT("world_mesh")));
			if (S.Role == EUnknownRole::Bow)
			{
				ColdSteelBowAssembly::GatherResources(Item, Paths);
				AddPath(Paths, ColdSteelInventory::Text(Item, TEXT("bow_release_sound")));
				AddPath(Paths, TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
				if (MirrorConfig.SlotCount == 1 && !Loadout.BackupBlade.IsEmpty())
				{
					FColdSteelItem B = MakeSlotItem(*Catalog, Loadout.BackupBlade, FString());
					AddPath(Paths, ColdSteelInventory::Text(B, TEXT("viewmodel_mesh")));
					AddPath(Paths, ColdSteelInventory::Text(B, TEXT("world_mesh")));
				}
			}
			else if (S.Role == EUnknownRole::Melee)
			{
				AddPath(Paths, ColdSteelInventory::Text(Item, TEXT("viewmodel_mesh")));
				if (ColdSteelInventory::IsTwoHandedSword(Item))
				{
					const FString Folder = ColdSteelModularSword::AnimationFolder(Item);
					if (!Folder.IsEmpty()) AddPath(Paths, Folder + TEXT("/A_RuneSword_Idle.A_RuneSword_Idle"));
				}
				else if (ColdSteelInventory::IsTwoHandedBlunt(Item))
				{
					const FString Prefix = ColdSteelInventory::Text(Item, TEXT("tool_animation_prefix"));
					if (!Prefix.IsEmpty())
					{
						const FString Pkg = Prefix + TEXT("Idle");
						AddPath(Paths, Pkg + TEXT(".") + FPaths::GetCleanFilename(Pkg));
					}
				}
				if (ColdSteelModularSword::Supports(Item))
				{
					ColdSteelModularSword::GatherVisualResources(Item, Paths);
				}
			}
			else if (S.Role == EUnknownRole::Magic)
			{
				ColdSteelStaffAssembly::Gather(Item, Paths);
				AddPath(Paths, TEXT("/Game/Characters/ModularOutfit20260924/BarePalmV7/M4/SK_M4_BareArmsV7.SK_M4_BareArmsV7"));
				AddPath(Paths, BookMesh);
			}
		}
	}

	if (Paths.IsEmpty())
	{
		return;
	}

	PhantomPreloadHandle = UAssetManager::GetStreamableManager().RequestAsyncLoad(
		Paths,
		FStreamableDelegate::CreateWeakLambda(this, [this]()
		{
			bPreloadComplete = true;
			BuildBasePhantomAppearance();
			RebuildActiveWeaponPresentation();
		}));
}

void AMirrorPhantomBoss::BuildBasePhantomAppearance()
{
	using namespace MirrorPhantomVis;
	if (bBaseAppearanceBuilt)
	{
		return;
	}

	const bool bDedicated = (GetNetMode() == NM_DedicatedServer) || IsRunningDedicatedServer();
	const FObj& Root = PlayerRecipe();
	const FObj Variant = Obj(Obj(Root, TEXT("body_variants")), MirrorConfig.Body.ToString());
	const FObj Selected = Variant ? Variant : Root;

	USkeletalMeshComponent* Body = GetMesh();
	USkeletalMesh* BodyAsset = ResolveAsset<USkeletalMesh>(Str(Selected, TEXT("body_mesh")));
	if (!Body || !BodyAsset)
	{
		return;
	}

	Body->SetSkeletalMeshAsset(BodyAsset);
	if (const UPhysicsAsset* Physics = Body->GetPhysicsAsset();
		Physics && Physics->FindBodyIndex(TEXT("head")) != INDEX_NONE && Physics->SkeletalBodySetups.Num() > 1 && !Dead())
	{
		GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);
		if (HasAuthority())
		{
			Body->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
		}
	}

	bBaseAppearanceBuilt = true;
	bVisualReady = true;
	Body->SetAnimInstanceClass(UUnknownHumanoidAnimInstance::StaticClass());

	if (bDedicated)
	{
		return;
	}

	EnsureShadowMaterialsLoaded();

	// Apply player's exact 5-piece outfit via UFPSModularOutfitComponent (async pieces are shaded on completion)
	if (Clothing)
	{
		Clothing->SetExternalWorldBody(Body);
		Clothing->SetBodyType(MirrorConfig.Body);
		Clothing->SetWorldOutfit(MirrorConfig.Outfit);
		bOutfitShadowPending = true;
	}

	// Copy exact Head mesh + 40 MFC_* face morphs + Groom hair + Headwear!
	const FObj HeadsObj = Obj(Selected, TEXT("heads"));
	FObj Head = Obj(HeadsObj, MirrorConfig.HeadId.ToString());
	if (!Head) Head = Obj(HeadsObj, MirrorConfig.Body.ToString());

	FObj Headwear;
	for (const FFPSBodyOutfitSlot& OS : MirrorConfig.Outfit)
	{
		if (OS.Slot == 1)
		{
			Headwear = Obj(Obj(Selected, TEXT("head_equipment")), OS.Definition.ToString());
			break;
		}
	}

	bool bHideHead = false, bCoversHair = false;
	if (Headwear)
	{
		Headwear->TryGetBoolField(TEXT("hide_head_mesh"), bHideHead);
		Headwear->TryGetBoolField(TEXT("covers_scalp_hair"), bCoversHair);
	}

	if (!bHideHead)
	{
		if (USkeletalMesh* HeadAsset = ResolveAsset<USkeletalMesh>(Str(Head, TEXT("mesh"))))
		{
			PhantomHeadMesh = NewObject<USkeletalMeshComponent>(this, TEXT("MirrorPhantomHead"), RF_Transient);
			AddInstanceComponent(PhantomHeadMesh);
			PhantomHeadMesh->SetupAttachment(Body);
			PhantomHeadMesh->SetSkeletalMeshAsset(HeadAsset);
			PhantomHeadMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			PhantomHeadMesh->SetGenerateOverlapEvents(false);
			PhantomHeadMesh->SetAnimInstanceClass(UFPSPlayerHeadAnimInstance::StaticClass());
			PhantomHeadMesh->RegisterComponent();
			PhantomHeadMesh->AddTickPrerequisiteComponent(Body);
			FPSFaceCustomizationApply::ApplyMorphTargets(PhantomHeadMesh, MirrorConfig.Face);

			TArray<FObj> Grooms;
			TArray<FSoftObjectPath> Unused;
			GatherGroomsFromObj(Head, Grooms, Unused);
			const int32 ScalpStart = Grooms.Num();
			if (!bCoversHair)
			{
				const FObj Styles = Obj(Head, TEXT("hair_styles"));
				FObj StyleObj = !MirrorConfig.HairId.IsNone() ? Obj(Styles, MirrorConfig.HairId.ToString()) : nullptr;
				if (!StyleObj) StyleObj = Obj(Styles, Str(Head, TEXT("default_hair")));
				GatherGroomsFromObj(StyleObj, Grooms, Unused);
			}
			PhantomGrooms.Reset();
			FPSBodyAppearance::AssembleHeadGrooms(*Body, *PhantomHeadMesh, Grooms, ScalpStart, PhantomGrooms);
		}
	}

	if (Headwear)
	{
		UMeshComponent* Hat = nullptr;
		if (UStaticMesh* StaticHat = ResolveAsset<UStaticMesh>(Str(Headwear, TEXT("static_mesh"))))
		{
			auto* Part = NewObject<UStaticMeshComponent>(this, TEXT("MirrorPhantomHatStatic"), RF_Transient);
			Part->SetStaticMesh(StaticHat);
			Hat = Part;
		}
		else if (USkeletalMesh* SkelHat = ResolveAsset<USkeletalMesh>(Str(Headwear, TEXT("skeletal_mesh"))))
		{
			auto* Part = NewObject<USkeletalMeshComponent>(this, TEXT("MirrorPhantomHatSkel"), RF_Transient);
			Part->SetSkeletalMeshAsset(SkelHat);
			Hat = Part;
		}
		if (Hat)
		{
			const FObj Fit = Obj(Obj(Headwear, TEXT("fits")), MirrorConfig.Body.ToString());
			const FVector Rot = Vec(Fit, TEXT("rotation"), FVector::ZeroVector);
			AddInstanceComponent(Hat);
			Hat->SetupAttachment(Body, FName(*Str(Headwear, TEXT("attach_bone"))));
			Hat->SetRelativeTransform(FTransform(
				FRotator(Rot.X, Rot.Y, Rot.Z),
				Vec(Fit, TEXT("location"), FVector::ZeroVector),
				Vec(Fit, TEXT("scale"), FVector::OneVector)));
			Hat->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Hat->SetGenerateOverlapEvents(false);
			Hat->SetVisibleInRayTracing(false);
			Hat->bAffectDistanceFieldLighting = false;
			Hat->RegisterComponent();
			FPSFaceCustomizationApply::ApplyHeadEquipmentMorphTargets(Hat, MirrorConfig.Face);
			PhantomHeadwearMesh = Hat;
		}
	}

	ApplyShadowMaterialsToAllMeshes();
}

void AMirrorPhantomBoss::DestroyActiveWeaponVisuals()
{
	if (BowPoseFinalized.IsValid() && GetMesh())
	{
		GetMesh()->UnregisterOnBoneTransformsFinalizedDelegate(BowPoseFinalized);
		BowPoseFinalized.Reset();
	}
	if (HeldWeapon)
	{
		TArray<USceneComponent*> Kids;
		HeldWeapon->GetChildrenComponents(true, Kids);
		for (USceneComponent* Kid : Kids)
		{
			if (IsValid(Kid)) Kid->DestroyComponent();
		}
		HeldWeapon->SetStaticMesh(nullptr);
		HeldWeapon->SetVisibility(false, true);
	}
	auto KillComp = [](auto& Ptr)
	{
		if (IsValid(Ptr))
		{
			Ptr->DestroyComponent();
		}
		Ptr = nullptr;
	};
	KillComp(HeldGun);
	KillComp(PhantomSpellbookMesh);
	KillComp(BowFlex);
	KillComp(BowStrings[0]);
	KillComp(BowStrings[1]);
	KillComp(NockedArrow);
	KillComp(BackupRight);
	KillComp(BackupLeft);
	ImplementFingers.Reset();
	bHasGunSupport = false;
	bHasMeleeSupport = false;
	GunAimFrame = FFPSBodyGunAimFrame{};
}

void AMirrorPhantomBoss::RebuildActiveWeaponPresentation()
{
	using namespace MirrorPhantomVis;
	if (!bPreloadComplete || !bBaseAppearanceBuilt || !GetGameInstance())
	{
		return;
	}
	const int32 SlotIdx = FMath::Clamp(MirrorConfig.ActiveSlot, 0, FMath::Max(0, MirrorConfig.SlotCount - 1));
	if (BuiltWeaponSlotIndex == SlotIdx)
	{
		return;
	}
	BuiltWeaponSlotIndex = SlotIdx;

	auto* Catalog = GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
	auto* Guns = GetGameInstance()->GetSubsystem<UGunsmithSystem>();
	if (!Catalog) return;

	const FMirrorPhantomWeaponSlot& S = MirrorConfig.GetSlot(SlotIdx);
	FColdSteelItem Item = MakeSlotItem(*Catalog, S.WeaponDef, S.WeaponData);
	FColdSteelItem Off = MakeSlotItem(*Catalog, S.OffhandDef, S.OffhandData);
	if (S.Role == EUnknownRole::Bow && Guns)
	{
		Item = Guns->ResolveBowVisual(Item);
		BowReleaseSound = FSoftObjectPath(ColdSteelInventory::Text(Item, TEXT("bow_release_sound")));
	}

	const FObj& Root = PlayerRecipe();
	const FObj Variant = Obj(Obj(Root, TEXT("body_variants")), MirrorConfig.Body.ToString());
	const FObj Selected = Variant ? Variant : Root;
	const FObj Bank = Obj(Selected, TEXT("clips"));

	FString BookMeshPath = ((S.Role == EUnknownRole::Magic || S.bHasOffhandSpellbook) && !S.OffhandDef.IsEmpty())
		? ColdSteelInventory::Text(Off, TEXT("world_mesh")) : FString();

	// Swap animation clip bank to match active weapon archetype cleanly!
	TMap<FName, FString> ClipPaths;
	TArray<FSoftObjectPath> Unused;
	GatherSlotClipMap(Bank, S, Item, BookMeshPath, ClipPaths, Unused);
	Clips.Reset();
	for (const auto& Pair : ClipPaths)
	{
		if (UAnimSequence* Seq = ResolveAsset<UAnimSequence>(Pair.Value))
		{
			Clips.Add(Pair.Key, Seq);
		}
	}
	HammerBaseContact = ColdSteelInventory::IsTwoHandedBlunt(Item)
		? ColdSteelInventory::Number(Item, TEXT("contact_seconds"), .6) : 0.f;
	++ClipsRevision;

	const bool bDedicated = (GetNetMode() == NM_DedicatedServer) || IsRunningDedicatedServer();
	if (bDedicated)
	{
		return;
	}

	DestroyActiveWeaponVisuals();
	PrepareWeaponAudio(Item);

	USkeletalMeshComponent* Body = GetMesh();
	USkeletalMesh* BodyMesh = Body ? Body->GetSkeletalMeshAsset() : nullptr;
	if (!Body || !BodyMesh) return;

	const FName RightHand(TEXT("hand_r"));

	if (S.Role == EUnknownRole::Gun)
	{
		GetOrCreateGunTracers()->bWorldPistol = (ColdSteelInventory::Text(Item, TEXT("weaponType")) == TEXT("pistol"));
		MuzzleFlash = ResolveAsset<UNiagaraSystem>(FlashPath);
		HeldGun = NewObject<UPoseableMeshComponent>(this, TEXT("MirrorPhantomGun"), RF_Transient);
		AddInstanceComponent(HeldGun);
		HeldGun->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		HeldGun->SetGenerateOverlapEvents(false);
		HeldGun->SetCanEverAffectNavigation(false);
		HeldGun->SetVisibleInRayTracing(false);
		HeldGun->bAffectDistanceFieldLighting = false;
		HeldGun->bUseAttachParentBound = true;
		HeldGun->SetupAttachment(Body, RightHand);
		HeldGun->RegisterComponent();
		if (AColdSteelPickup::AssembleWorldGun(Item, *GetGameInstance(), *HeldGun, nullptr, &GunMuzzleInMesh, &GunVisualMuzzleInMesh))
		{
			if (const USkeletalMesh* Source = Cast<USkeletalMesh>(HeldGun->GetSkinnedAsset()))
			{
				FFPSBodyGripRig Grip;
				Grip.Initialize(Source->GetRefSkeleton(), BodyMesh->GetRefSkeleton(), RightHand, RightHand);
				FTransform Palm = HeldGun->GetSocketTransform(RightHand, RTS_Component);
				Palm.SetScale3D(FVector::OneVector);
				GunMount = Palm.Inverse() * Grip.Mount;
				HeldGun->SetRelativeTransform(GunMount);
				GunAimFrame = FPSBodyGunAim::FromMuzzle(GunMuzzleInMesh, GunMount);

				FFPSBodyGripRig Support;
				Support.Initialize(Source->GetRefSkeleton(), BodyMesh->GetRefSkeleton(), TEXT("hand_l"), TEXT("hand_l"));
				bHasGunSupport = Grip.IsValid() && Support.IsValid();
				if (bHasGunSupport)
				{
					FTransform Left = HeldGun->GetSocketTransform(TEXT("hand_l"), RTS_Component);
					Left.SetScale3D(FVector::OneVector);
					GunSupportGrip = Support.Mount.Inverse() * Left.GetRelativeTransform(Palm) * Grip.Mount;
					TArray<FTransform> SourcePose, TargetPose;
					for (int32 I = 0; I < Source->GetRefSkeleton().GetNum(); ++I)
						SourcePose.Add(HeldGun->GetSocketTransform(Source->GetRefSkeleton().GetBoneName(I), RTS_Component));
					for (const auto* Rig : { &Grip, &Support })
					{
						Rig->Transfer(SourcePose, TargetPose);
						for (int32 I : Rig->Descendants) ImplementFingers.Emplace(I, TargetPose[I].GetRotation());
					}
				}
			}
		}
		else
		{
			HeldGun->DestroyComponent();
			HeldGun = nullptr;
		}
	}
	else if (S.Role == EUnknownRole::Bow)
	{
		HeldWeapon->SetVisibility(true, true);
		HeldWeapon->AttachToComponent(Body, FAttachmentTransformRules::SnapToTargetNotIncludingScale, TEXT("hand_l"));
		ColdSteelBowAssembly::Apply(HeldWeapon, Item);
		const auto RiserParts = HeldWeapon->GetAttachChildren();
		for (USceneComponent* Part : RiserParts)
		{
			if (auto* Skin = Cast<UPoseableMeshComponent>(Part))
			{
				auto* AssetMesh = Cast<USkeletalMesh>(Skin->GetSkinnedAsset());
				if (AssetMesh != ResolveAsset<USkeletalMesh>(ColdSteelInventory::Text(Item, TEXT("bow_part_riser_mesh")))) continue;
				BowFlex = NewObject<UBowFlexMeshComponent>(this, TEXT("MirrorBowFlex"), RF_Transient);
				AddInstanceComponent(BowFlex);
				BowFlex->SetupAttachment(HeldWeapon);
				BowFlex->SetRelativeTransform(Skin->GetRelativeTransform());
				BowFlex->SetFlexMesh(AssetMesh);
				BowFlex->SetCollisionEnabled(ECollisionEnabled::NoCollision);
				BowFlex->SetCanEverAffectNavigation(false);
				BowFlex->RegisterComponent();
				Skin->DestroyComponent();
				break;
			}
		}
		BowScale = ColdSteelInventory::Number(Item, TEXT("bow_part_riser_scale"), 1.f);
		BowFlexDistribution = ColdSteelInventory::Number(Item, TEXT("bow_flex_distribution"), 1.15f);
		auto ReadVec = [&](const TCHAR* Key, FVector Default)
		{
			TArray<FString> Parts;
			ColdSteelInventory::Text(Item, Key).ParseIntoArray(Parts, TEXT(","));
			return Parts.Num() == 3 ? FVector(FCString::Atod(*Parts[0]), FCString::Atod(*Parts[1]), FCString::Atod(*Parts[2])) : Default;
		};
		BowTips[0] = ReadVec(TEXT("nock_upper_cm"), FVector(-21.46, -.935, 64.11));
		BowTips[1] = ReadVec(TEXT("nock_lower_cm"), FVector(-21.46, -.935, -64.04));
		BowBrace = ReadVec(TEXT("brace_nock_cm"), FVector(-21.46, -.935, 1.5));
		BowStringRadius = ColdSteelInventory::Number(Item, TEXT("bow_part_string_radius_cm"), .09);
		for (USceneComponent* Child : HeldWeapon->GetAttachChildren())
		{
			if (auto* Static = Cast<UStaticMeshComponent>(Child))
				if (Static->ComponentHasTag(TEXT("BowAssemblyPart")) && Static->GetStaticMesh() == ResolveAsset<UStaticMesh>(TEXT("/Engine/BasicShapes/Cylinder.Cylinder")))
					Static->DestroyComponent();
		}
		for (int32 I = 0; I < 2; ++I)
		{
			BowStrings[I] = NewObject<UStaticMeshComponent>(this, NAME_None, RF_Transient);
			AddInstanceComponent(BowStrings[I]);
			BowStrings[I]->SetStaticMesh(ResolveAsset<UStaticMesh>(TEXT("/Engine/BasicShapes/Cylinder.Cylinder")));
			BowStrings[I]->SetupAttachment(HeldWeapon);
			BowStrings[I]->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			BowStrings[I]->SetCanEverAffectNavigation(false);
			BowStrings[I]->RegisterComponent();
		}
		NockedArrow = NewObject<UStaticMeshComponent>(this, NAME_None, RF_Transient);
		AddInstanceComponent(NockedArrow);
		NockedArrow->SetStaticMesh(ResolveAsset<UStaticMesh>(ColdSteelInventory::Text(Item, TEXT("bow_part_arrow_mesh"))));
		NockedArrow->SetupAttachment(HeldWeapon);
		NockedArrow->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		NockedArrow->SetCanEverAffectNavigation(false);
		NockedArrow->RegisterComponent();
		if (UStaticMesh* Arrow = NockedArrow->GetStaticMesh())
		{
			const auto Bounds = Arrow->GetBounds();
			const bool AlongX = Bounds.BoxExtent.X > Bounds.BoxExtent.Z;
			const float Length = ColdSteelInventory::Number(Item, TEXT("arrow_length_cm"), 76.f);
			const float Scale = Length / FMath::Max(.01f, 2.f * float(AlongX ? Bounds.BoxExtent.X : Bounds.BoxExtent.Z));
			const FVector Axis = AlongX ? FVector::XAxisVector : FVector::ZAxisVector;
			const FVector Stretch = AlongX ? FVector(Scale, 1, 1) : FVector(1, 1, Scale);
			const FQuat Frame = FQuat::FindBetweenNormals(Axis, FVector::XAxisVector);
			ArrowFromNock = FTransform(Frame, FVector(Length * .5f, 0, 0) - Frame.RotateVector(Axis * FVector::DotProduct(Bounds.Origin, Axis) * Stretch), Stretch);
		}
		BowPoseFinalized = Body->RegisterOnBoneTransformsFinalizedDelegate(
			FOnBoneTransformsFinalizedMultiCast::FDelegate::CreateUObject(this, &AMirrorPhantomBoss::UpdateBowPresentation));
		UpdateBowPresentation();
	}
	else if (S.Role == EUnknownRole::Magic)
	{
		HeldWeapon->SetVisibility(true, true);
		HeldWeapon->AttachToComponent(Body, FAttachmentTransformRules::SnapToTargetNotIncludingScale, RightHand);
		ColdSteelStaffAssembly::Apply(HeldWeapon, Item);
		const auto& Ref = BodyMesh->GetRefSkeleton();
		FTransform HandBind = FTransform::Identity;
		for (int32 Bone = Ref.FindBoneIndex(RightHand); Bone != INDEX_NONE; Bone = Ref.GetParentIndex(Bone))
			HandBind = HandBind * Ref.GetRefBonePose()[Bone];
		const FQuat Rot = HandBind.GetRotation().Inverse() * FRotator(0, 90, 0).Quaternion();
		HeldWeapon->SetRelativeTransform(FTransform(Rot, -Rot.RotateVector(StaffGripPose::HoldPoint())));

		if (auto* Rig = ResolveAsset<USkeletalMesh>(TEXT("/Game/Characters/ModularOutfit20260924/BarePalmV7/M4/SK_M4_BareArmsV7.SK_M4_BareArmsV7")))
		{
			const auto& Source = Rig->GetRefSkeleton();
			auto ToCS = [&Source](TArray<FTransform> Pose)
			{
				for (int32 I = 1; I < Pose.Num(); ++I)
					if (const int32 P = Source.GetParentIndex(I); P != INDEX_NONE) Pose[I] *= Pose[P];
				return Pose;
			};
			TArray<FTransform> TargetPose;
			FFPSBodyGripRig RightGrip;
			RightGrip.Initialize(Source, Ref, RightHand, RightHand);
			if (RightGrip.IsValid())
			{
				const auto& Hold = StaffGripPose::Get(Rig, RightGrip.SourceBind, 0);
				const auto Pose = ToCS(Hold.Local[0]);
				FPSBodyStaffGrip::AdaptMount(RightGrip, 0);
				if (!FPSBodyStaffGrip::Transfer(RightGrip, Source, Pose, TargetPose, 0)) RightGrip.Transfer(Pose, TargetPose);
				for (int32 I : RightGrip.Descendants) ImplementFingers.Emplace(I, TargetPose[I].GetRotation());
				HeldWeapon->SetRelativeTransform(FTransform(-StaffGripPose::HoldPoint()) * Hold.HandInGrip.Inverse() * RightGrip.Mount);
			}
			if (UStaticMesh* BookMesh = ResolveAsset<UStaticMesh>(BookMeshPath))
			{
				FFPSBodyGripRig LeftGrip;
				LeftGrip.Initialize(Source, Ref, TEXT("hand_l"), TEXT("hand_l"));
				if (LeftGrip.IsValid())
				{
					auto BookPose = Source.GetRefBonePose();
					for (const auto& Finger : SpellbookAuthoredGrip::Fingers)
						if (int32 I = Source.FindBoneIndex(Finger.Name); I != INDEX_NONE) BookPose[I].SetRotation(Finger.Rotation.GetNormalized());
					LeftGrip.Transfer(ToCS(MoveTemp(BookPose)), TargetPose);
					for (int32 I : LeftGrip.Descendants) ImplementFingers.Emplace(I, TargetPose[I].GetRotation());

					PhantomSpellbookMesh = NewObject<UStaticMeshComponent>(this, TEXT("MirrorPhantomSpellbook"), RF_Transient);
					AddInstanceComponent(PhantomSpellbookMesh);
					PhantomSpellbookMesh->SetStaticMesh(BookMesh);
					PhantomSpellbookMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
					PhantomSpellbookMesh->SetGenerateOverlapEvents(false);
					PhantomSpellbookMesh->SetCanEverAffectNavigation(false);
					PhantomSpellbookMesh->SetVisibleInRayTracing(false);
					PhantomSpellbookMesh->bAffectDistanceFieldLighting = false;
					PhantomSpellbookMesh->SetupAttachment(Body, TEXT("hand_l"));
					PhantomSpellbookMesh->SetRelativeTransform(SpellbookBookOrientation::InHand() * LeftGrip.Mount);
					PhantomSpellbookMesh->RegisterComponent();
				}
			}
		}
	}
	else // Melee
	{
		HeldWeapon->SetVisibility(true, true);
		HeldWeapon->AttachToComponent(Body, FAttachmentTransformRules::SnapToTargetNotIncludingScale, RightHand);
		const FString WorldMeshPath = ColdSteelInventory::Text(Item, TEXT("world_mesh"));
		if (UStaticMesh* Static = ResolveAsset<UStaticMesh>(WorldMeshPath))
		{
			HeldWeapon->SetStaticMesh(Static);
			if (ColdSteelModularSword::Supports(Item)) ColdSteelModularSword::Apply(HeldWeapon, Item);
			const FString HeldRigPath = ColdSteelInventory::Text(Item, TEXT("viewmodel_mesh"));
			FString HeldIdlePath;
			if (ColdSteelInventory::IsTwoHandedSword(Item))
			{
				const FString Folder = ColdSteelModularSword::AnimationFolder(Item);
				if (!Folder.IsEmpty()) HeldIdlePath = Folder + TEXT("/A_RuneSword_Idle.A_RuneSword_Idle");
			}
			else if (ColdSteelInventory::IsTwoHandedBlunt(Item))
			{
				const FString Prefix = ColdSteelInventory::Text(Item, TEXT("tool_animation_prefix"));
				if (!Prefix.IsEmpty())
				{
					const FString Pkg = Prefix + TEXT("Idle");
					HeldIdlePath = Pkg + TEXT(".") + FPaths::GetCleanFilename(Pkg);
				}
			}
			bool bFitted = false;
			if (ColdSteelInventory::IsTwoHandedSword(Item))
			{
				bHasMeleeSupport = FitHeldMelee(*HeldWeapon, HeldRigPath, HeldIdlePath, Item, *BodyMesh, &MeleeSupportGrip, &ImplementFingers);
				bFitted = bHasMeleeSupport;
			}
			else
			{
				bFitted = FitHeldMelee(*HeldWeapon, HeldRigPath, HeldIdlePath, Item, *BodyMesh, nullptr,
					ColdSteelInventory::UsesKukriMoveset(Item) ? &ImplementFingers : nullptr);
			}
			if (!bFitted)
			{
				const auto& Ref = BodyMesh->GetRefSkeleton();
				FTransform HandBind = FTransform::Identity;
				for (int32 Bone = Ref.FindBoneIndex(RightHand); Bone != INDEX_NONE; Bone = Ref.GetParentIndex(Bone))
					HandBind = HandBind * Ref.GetRefBonePose()[Bone];
				const FQuat Rot = HandBind.GetRotation().Inverse() * FRotator(0, 90, 0).Quaternion();
				HeldWeapon->SetRelativeTransform(FTransform(Rot));
				for (FName Socket : { FName(TEXT("Grip_R")), FName(TEXT("Grip")), FName(TEXT("Hand_R")) })
				{
					if (Static->FindSocket(Socket))
					{
						HeldWeapon->SetRelativeTransform(HeldWeapon->GetSocketTransform(Socket, RTS_Component).Inverse());
						break;
					}
				}
			}
		}
	}

	// Attach offhand shadow spellbook to left hand for hybrid spellsword/pistol+spellbook builds too!
	if (S.Role != EUnknownRole::Magic && S.bHasOffhandSpellbook && !BookMeshPath.IsEmpty() && !PhantomSpellbookMesh)
	{
		if (UStaticMesh* BookMesh = ResolveAsset<UStaticMesh>(BookMeshPath))
		{
			PhantomSpellbookMesh = NewObject<UStaticMeshComponent>(this, TEXT("MirrorPhantomHybridSpellbook"), RF_Transient);
			AddInstanceComponent(PhantomSpellbookMesh);
			PhantomSpellbookMesh->SetStaticMesh(BookMesh);
			PhantomSpellbookMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			PhantomSpellbookMesh->SetGenerateOverlapEvents(false);
			PhantomSpellbookMesh->SetCanEverAffectNavigation(false);
			PhantomSpellbookMesh->SetVisibleInRayTracing(false);
			PhantomSpellbookMesh->bAffectDistanceFieldLighting = false;
			PhantomSpellbookMesh->SetupAttachment(Body, TEXT("hand_l"));
			PhantomSpellbookMesh->SetRelativeTransform(SpellbookBookOrientation::InHand());
			PhantomSpellbookMesh->RegisterComponent();
		}
	}

	ApplyShadowMaterialsToAllMeshes();
}

void AMirrorPhantomBoss::ApplyShadowMaterialsToAllMeshes()
{
	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		return;
	}
	EnsureShadowMaterialsLoaded();
	if (!ShadowBodyMID)
	{
		return;
	}

	ForEachComponent<UMeshComponent>(false, [&](UMeshComponent* MeshComp)
	{
		if (!IsValid(MeshComp))
		{
			return;
		}
		const bool bIsGroom = MeshComp->IsA<UGroomComponent>();
		UMaterialInterface* TargetMat = (bIsGroom && ShadowHairMID) ? static_cast<UMaterialInterface*>(ShadowHairMID) : static_cast<UMaterialInterface*>(ShadowBodyMID);
		const int32 NumMats = FMath::Max(1, MeshComp->GetNumMaterials());
		for (int32 m = 0; m < NumMats; ++m)
		{
			if (MeshComp->GetMaterial(m) != TargetMat)
			{
				MeshComp->SetMaterial(m, TargetMat);
			}
		}
		// Keep shadow phantom weapons/outfits lightweight in ray-tracing & mesh distance fields
		if (MeshComp != GetMesh())
		{
			MeshComp->SetVisibleInRayTracing(false);
			MeshComp->bAffectDistanceFieldLighting = false;
			MeshComp->bReceivesDecals = false;
		}
	});
	LastObservedComponentCount = GetComponents().Num();
}

void AMirrorPhantomBoss::UpdateShadowVisualParameters(float DeltaSeconds)
{
	if (!ShadowBodyMID)
	{
		return;
	}

	// Re-apply shadow material automatically once async UFPSModularOutfitComponent follower parts finish streaming!
	if (bOutfitShadowPending && Clothing && Clothing->IsWorldPresentationReady())
	{
		bOutfitShadowPending = false;
		ApplyShadowMaterialsToAllMeshes();
	}
	else if (bBaseAppearanceBuilt && GetComponents().Num() != LastObservedComponentCount)
	{
		// O(1) steady-state check catches any late-streamed outfit or modular weapon sub-parts with zero per-frame scan
		ApplyShadowMaterialsToAllMeshes();
	}

	// Spawn materialization (0.85s: 1.0 -> 0.0) and death dark-mist dispersal (1.4s: 0.0 -> 1.0)
	float DesiredDissolve = 0.0f;
	if (Dead())
	{
		if (DeathDissolveElapsed < 0.f) DeathDissolveElapsed = 0.f;
		DeathDissolveElapsed += DeltaSeconds;
		DesiredDissolve = FMath::Clamp(DeathDissolveElapsed / 1.40f, 0.f, 1.f);
	}
	else if (MaterializeElapsed < 0.85f)
	{
		MaterializeElapsed = FMath::Min(0.85f, MaterializeElapsed + DeltaSeconds);
		DesiredDissolve = 1.0f - FMath::SmoothStep(0.f, 0.85f, MaterializeElapsed);
	}

	if (HitFlashAlpha > 0.f)
	{
		HitFlashAlpha = FMath::Max(0.f, HitFlashAlpha - DeltaSeconds * 4.5f);
	}

	ShadowBodyMID->SetScalarParameterValue(TEXT("DissolveAlpha"), DesiredDissolve);
	ShadowBodyMID->SetScalarParameterValue(TEXT("HitFlash"), HitFlashAlpha);
	if (ShadowHairMID)
	{
		ShadowHairMID->SetScalarParameterValue(TEXT("DissolveAlpha"), DesiredDissolve);
		ShadowHairMID->SetScalarParameterValue(TEXT("HitFlash"), HitFlashAlpha);
	}
}
