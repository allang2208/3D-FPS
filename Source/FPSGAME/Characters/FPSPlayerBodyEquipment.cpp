#include "../Weapons/QBZ191HeatComponent.h"
#include "../Weapons/AKMRedRidge.h"
#include "../Weapons/AKMFireLanceRotorComponent.h"
#include "../Weapons/LMG201WeaponAssets.h"
#include "../Weapons/G18WeaponAssets.h"
#include "../Weapons/DesertEagleAssets.h"
#include "../Weapons/HK416WeaponAssets.h"
#include "../Weapons/FPSMeleeLightningComponent.h"
#include "../Weapons/A762AmethystComponent.h"
#include "../Weapons/ASH12EclipseComponent.h"
#include "../Weapons/ASH12Eclipse.h"
#include "../Weapons/AKMGunShieldComponent.h"
#include "../Weapons/AKMBodyExterior.h"
#include "../Weapons/AKMSovietCalibration.h"
#include "FPSPlayerBodyComponent.h"
#include "FPSFaceCustomizationApply.h"
#include "../Weapons/Kukri/KukriRhythm.h"
#include "../Weapons/Kukri/AstralEclipseRune.h"
#include "FPSBodyOutfitResources.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "FPSBackpackMotionComponent.h"
#include "FPSModularOutfitComponent.h"
#include "FPSPlayerBodyAnimInstance.h"
#include "FPSPlayerBodyPoses.h"
#include "FPSBodyWeaponMeshComponent.h"
#include "FPSBodyRuneVisual.h"
#include "FPSBodyKukriDualGripData.h"
#include "../Weapons/Shield/OffhandShieldAssets.h"
#include "../Weapons/Shield/ModularShieldVisual.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../Weapons/FPSGunplayAnimInstance.h"
#include "../Weapons/WeaponGripProfile.h"
#include "../Weapons/Super90WeaponAssets.h"
#include "../Weapons/SVCHWeaponAssets.h"
#include "../Weapons/SVCHMagazineAssets.h"
#include "../Weapons/SVDWeaponAssets.h"
#include "../Weapons/M24Attachments.h"
#include "../Weapons/SniperSkeletonStock.h"
#include "../Weapons/TubeShotgunAssets.h"
#include "../Weapons/WeaponPresentationMaterials.h"
#include "../Weapons/TacticalDeviceComponent.h"
#include "../Weapons/TacticalDeviceVariants.h"
#include "../Weapons/FPSWeaponFXComponent.h"
#include "../Weapons/Bow/BowWeaponComponent.h"
#include "../FPSGAMECharacter.h"
#include "../Weapons/RuneSwordComponent.h"
#include "../Weapons/RuneSwordMeshComponent.h"
#include "../Weapons/Staff/StaffWeaponComponent.h"
#include "../Weapons/Staff/StaffAssembly.h"
#include "../Weapons/Staff/StaffVisualFX.h"
#include "../Weapons/SwordTasselMeshComponent.h"
#include "../Weapons/Staff/StaffGripPose.h"
#include "../Weapons/Unarmed/FPSUnarmedHandPose.h"
#include "../Weapons/Spellbook/SpellbookComponent.h"
#include "../Weapons/Spellbook/SpellbookAuthoredGrip.h"
#include "FPSBodyStaffGrip.h"
#include "../Weapons/PistolDualWieldComponent.h"
#include "../Production/ProductionToolComponent.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../UI/FPSPerformanceMetrics.h"
#include "Animation/AnimSequence.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "Dom/JsonObject.h"
#include "Serialization/JsonSerializer.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Misc/Crc.h"
#if WITH_EDITOR
#include "TimerManager.h"
#endif

namespace FPSBodyEquipment
{
/** Applies owner-visibility flags only where they differ from the current value.
 *
 *  SetOnlyOwnerSee/SetOwnerNoSee/SetCastShadow each mark the primitive's render
 *  state dirty, which on a skeletal body or a viewmodel part costs a render-state
 *  recreate plus shadow-scene re-registration. The body component re-asserts the
 *  same flags on every camera update, so re-applying them unconditionally turned a
 *  one-off setup into continuous render-thread churn.
 */
void ApplyOwnerVisibilityFlags(UPrimitiveComponent* Mesh,bool bOnlyOwnerSee,bool bOwnerNoSee)
{
    if(!Mesh)return;
    // No short-circuit: each flag is independent and each change must be seen.
    const bool bOnlyChanged=Mesh->bOnlyOwnerSee!=bOnlyOwnerSee;
    const bool bOwnerChanged=Mesh->bOwnerNoSee!=bOwnerNoSee;
    if(bOnlyChanged)Mesh->SetOnlyOwnerSee(bOnlyOwnerSee);
    if(bOwnerChanged)Mesh->SetOwnerNoSee(bOwnerNoSee);
    if((bOnlyChanged||bOwnerChanged)&&Mesh->ComponentHasTag(AstralEclipseRune::HolderTag))
        AstralEclipseRune::MatchVisibility(Mesh);
    // Count changed fields in this instrumented path, not calls or render-state recreates.
    if(bOnlyChanged||bOwnerChanged)
        UFPSPerformanceMetricsSubsystem::CountVisibilityFlagChange(Mesh,
            static_cast<int32>(bOnlyChanged)+static_cast<int32>(bOwnerChanged));
}
void ApplyShadowFlags(UPrimitiveComponent* Mesh,bool bCastShadow)
{
    if(!Mesh)return;
    const bool bCastChanged=Mesh->CastShadow!=bCastShadow;
    const bool bHiddenChanged=Mesh->bCastHiddenShadow!=bCastShadow;
    if(bCastChanged)Mesh->SetCastShadow(bCastShadow);
    if(bHiddenChanged)Mesh->SetCastHiddenShadow(bCastShadow);
    if(bCastChanged||bHiddenChanged)
        UFPSPerformanceMetricsSubsystem::CountVisibilityFlagChange(Mesh,
            static_cast<int32>(bCastChanged)+static_cast<int32>(bHiddenChanged));
}
static UMaterialInterface* PersistentMaterial(UMaterialInterface* Material)
{
    while(auto* Dynamic=Cast<UMaterialInstanceDynamic>(Material))Material=Dynamic->Parent;
    return Material;
}
static void WorldVisibility(UPrimitiveComponent* Mesh)
{
    Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);Mesh->SetGenerateOverlapEvents(false);
    const auto* Body=Mesh->GetOwner()->FindComponentByClass<UFPSPlayerBodyComponent>();
    ApplyOwnerVisibilityFlags(Mesh,/*bOnlyOwnerSee=*/false,/*bOwnerNoSee=*/!Body||!Body->IsThirdPersonViewEnabled());
    // Final shadow/visibility policy is applied after the equipment's hand is registered.
}
static FVector JsonVector(const TSharedPtr<FJsonObject>& Obj,const TCHAR* Key,FVector Default)
{
    const TArray<TSharedPtr<FJsonValue>>* Values=nullptr;
    if(!Obj||!Obj->TryGetArrayField(Key,Values)||Values->Num()<3)return Default;
    return FVector((*Values)[0]->AsNumber(),(*Values)[1]->AsNumber(),(*Values)[2]->AsNumber());
}
static TSharedPtr<FJsonObject> OutfitDefinitions()
{
    // Static equipment bindings are content data; reload only once per process.
    static TSharedPtr<FJsonObject> Definitions;
    static bool bLoaded=false;
    if(bLoaded)return Definitions;
    bLoaded=true;
    FString Json;
    if(!FFileHelper::LoadFileToString(Json,*(FPaths::ProjectContentDir()/TEXT("ColdSteelData/player_body.json"))))return Definitions;
    TSharedPtr<FJsonObject> Root;
    if(!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Json),Root)||!Root)return Definitions;
    const TSharedPtr<FJsonObject>* Outfits=nullptr;
    if(Root->TryGetObjectField(TEXT("outfits"),Outfits))Definitions=*Outfits;
    return Definitions;
}
FSoftObjectPath StaticOutfitMesh(const FString& Definition)
{
    const auto Definitions=OutfitDefinitions();
    if(!Definitions.IsValid())return FSoftObjectPath();
    const TSharedPtr<FJsonObject>* Settings=nullptr;
    if(!Definitions->TryGetObjectField(Definition,Settings))return FSoftObjectPath();
    FString Path;
    // A normalized inventory display must not rotate the wearable/pickup source.
    if(!(*Settings)->TryGetStringField(TEXT("inventory_static_mesh"),Path)||Path.IsEmpty())
        if(!(*Settings)->TryGetStringField(TEXT("world_static_mesh"),Path))return FSoftObjectPath();
    return FSoftObjectPath(Path);
}
}

FFPSBodyWeapon UFPSPlayerBodyComponent::CaptureWeapon(USkeletalMeshComponent* Source,UAnimSequence* Idle,FName Grip) const
{
    FFPSBodyWeapon Result;if(!Source||!Source->GetSkeletalMeshAsset())return Result;
    auto* Asset=Source->GetSkeletalMeshAsset();Result.Mesh=Asset;Result.HoldClip=Idle;Result.GripBone=Grip;
    Result.Source=Source;
    const auto& Ref=Asset->GetRefSkeleton();
    for(int32 B=0;B<Ref.GetNum()&&Result.MotionBones.Num()<512;++B)
    {
        const FString N=Ref.GetBoneName(B).ToString().ToLower();bool Arm=false;
        for(const TCHAR* Prefix:{TEXT("clavicle"),TEXT("upperarm"),TEXT("lowerarm"),TEXT("hand_"),TEXT("thumb"),TEXT("index"),TEXT("middle"),TEXT("ring"),TEXT("pinky"),TEXT("ik_hand")})Arm|=N.StartsWith(Prefix);
        if(!Arm)Result.MotionBones.Add(B);
    }
    if(const auto* Gun=Cast<UFPSGunplayAnimInstance>(Source->GetAnimInstance()))
    {
        Result.PoseFamily=TEXT("Gun");
        Result.HoldClip=Gun->bGripIdle&&Gun->GripIdleFamily?Gun->GripIdleFamily.Get():(Gun->IdleClip?Gun->IdleClip.Get():Idle);
    }
    const bool bSuper90=Asset->GetPathName()==Super90WeaponAssets::MeshPath;
    const auto* Whirlwind=Character.IsValid()?Character->FindComponentByClass<URuneSwordComponent>():nullptr;
    if(Whirlwind&&!Whirlwind->IsWhirlwindActive())Whirlwind=nullptr;
    const auto EquippedMaterial=[Whirlwind](UMeshComponent* Mesh,int32 Slot)
    {
        return FPSBodyEquipment::PersistentMaterial(Whirlwind?Whirlwind->EquipmentSurface(Mesh,Slot,false):Mesh->GetMaterial(Slot));
    };
    TArray<USceneComponent*> Children;Source->GetChildrenComponents(true,Children);
    if(DesertEagleAssets::Matches(Source)||G18WeaponAssets::Matches(Source))
    {
        // The FPS reload carries a second copy of the extended magazine on
        // DE_MagazineB / X13_MagazineB, parked off camera between handoffs. The world rig
        // animates one magazine on WPN_SOCKET_Magazine. Filter before both
        // replacement detection and part indexing so clients agree on slots.
        // The left-hand copy preserves the socket but not the component tag.
        Children.RemoveAll([Source](const USceneComponent* Child)
        {
            for(auto* Part=Child;Part&&Part!=Source;Part=Part->GetAttachParent())
                if(Part->GetAttachSocketName()==TEXT("DE_MagazineB")||Part->GetAttachSocketName()==TEXT("X13_MagazineB")||Part->ComponentHasTag(TEXT("X13Reserve")))
                    return true;
            return false;
        });
    }
    bool bHasModularToolChildren=false;
    bool bHasG18CustomMagChild=false;
    bool bHasHK416CustomMagChild=false;
    for(const USceneComponent* Child:Children)
    {
        if(!Child)continue;
        if(Child->ComponentHasTag(TEXT("WarhammerModule")))bHasModularToolChildren=true;
        if(const auto* SmChild=Cast<UStaticMeshComponent>(Child); SmChild&&SmChild->IsVisible()&&SmChild->GetStaticMesh())
        {
            const FName MeshName=SmChild->GetStaticMesh()->GetFName();
            if(MeshName==TEXT("SM_G18_Drum50") || MeshName==TEXT("SM_G18_ext_mag"))
                bHasG18CustomMagChild=true;
            if(MeshName==TEXT("SM_HK416_ext_mag") || MeshName==TEXT("SM_HK416_large_drum"))
                bHasHK416CustomMagChild=true;
        }
    }
    for(int32 I=0;I<Asset->GetMaterials().Num();++I)
    {
        Result.Materials.Add(EquippedMaterial(Source,I));
        const auto& NativeMaterial=Asset->GetMaterials()[I];
        const FName Slot=NativeMaterial.MaterialSlotName;
        const bool bDSPrimary=GetNetMode()==NM_DedicatedServer&&Character.IsValid()&&Source==Character->AKMViewmodel;
        const bool bDSCustomStock=bDSPrimary&&Character->HasSkeletonStock();
        const bool bDSCustomRearGrip=bDSPrimary&&Character->RearGripAttachment&&Character->RearGripAttachment->IsVisible()&&Character->RearGripAttachment->GetStaticMesh()!=nullptr;
        const bool bDSCustomMuzzle=bDSPrimary&&!Character->MuzzleVariant.IsEmpty()&&Character->MuzzleAttachment&&Character->MuzzleAttachment->IsVisible()&&Character->MuzzleAttachment->GetStaticMesh()!=nullptr;
        const bool bDSCustomOptic=bDSPrimary&&Character->HasHolographicOptic();
        const bool bDSLMG201ReplacedMag=bDSPrimary&&(Character->HasLMG201ClothBox()||(!Character->MagazineAttachmentId.IsEmpty()&&Character->MagazineAttachmentId!=TEXT("false")));
        const bool bDSM24DirectStock=bDSPrimary&&Character->IsM24Weapon()&&SniperSkeletonStock::UsesM24DirectStock(Character->StockAttachment);
        const bool bDSM24Advanced=bDSPrimary&&Character->IsM24Weapon()&&Character->PrismHandstop&&Character->PrismHandstop->IsVisible();
        const bool bDSM24ExtendedMag=bDSPrimary&&Character->IsM24Weapon()&&Character->MagazineAttachmentId==M24Attachments::ExtendedMagazine;
        const bool bDSSVCHCustomMag=bDSPrimary&&SVCHWeaponAssets::Matches(Source)&&SVCHMagazineAssets::IsFitted(Character->LargeDrum);
        const bool bDSSVDExtMag=bDSPrimary&&SVDWeaponAssets::Matches(Source)&&Character->MagazineAttachmentId==TEXT("ext_mag")&&Character->LargeDrum&&Character->LargeDrum->GetStaticMesh()!=nullptr;
        if((Slot==TEXT("M_AKM_FactoryStock") || Slot==TEXT("M_AKM_FactoryRearGrip"))
            && ((!Source->IsMaterialSectionShown(I,0) && AKMSoviet::Matches(Source))
            || (bDSPrimary && AKMSoviet::Matches(Source)
                && ((Slot==TEXT("M_AKM_FactoryStock") && bDSCustomStock)
                    || (Slot==TEXT("M_AKM_FactoryRearGrip") && bDSCustomRearGrip)))))
            Result.HiddenMaterials.AddUnique(I);
        if(LMG201WeaponAssets::Matches(Source))
        {
            const FString SlotStr=Slot.ToString();
            if(SlotStr.StartsWith(TEXT("M_LMG201_Feed__")))
                Result.HiddenMaterials.AddUnique(I);
            else if(SlotStr.StartsWith(TEXT("M_LMG201_Magazine"))&&(bDSLMG201ReplacedMag||!Source->IsMaterialSectionShown(I,0)))
                Result.HiddenMaterials.AddUnique(I);
            else if(SlotStr.StartsWith(TEXT("M_LMG201_Cloth33__"))&&Character.IsValid()&&Source==Character->AKMViewmodel&&!Character->HasLMG201ClothBox())
                Result.HiddenMaterials.AddUnique(I);
            else if(SlotStr.StartsWith(TEXT("M_LMG201_FactoryMuzzle"))&&(bDSCustomMuzzle||!Source->IsMaterialSectionShown(I,0)))
                Result.HiddenMaterials.AddUnique(I);
            else if(SlotStr.Contains(TEXT("FactoryStock"))&&(bDSCustomStock||!Source->IsMaterialSectionShown(I,0)))
                Result.HiddenMaterials.AddUnique(I);
            else if(SlotStr.Contains(TEXT("FactoryRearGrip"))&&(bDSCustomRearGrip||!Source->IsMaterialSectionShown(I,0)))
                Result.HiddenMaterials.AddUnique(I);
        }
        if((ASH12Eclipse::CustomOn(Source)) && !Source->IsMaterialSectionShown(I,0))
            Result.HiddenMaterials.AddUnique(I);
        if((M16DawnVerdict::InstalledOn(Source)||M16AstralOrrery::InstalledOn(Source))
            && Slot!=TEXT("M_M16Astral_StarCore")
            && (!Source->IsMaterialSectionShown(I,0)
                || (bDSPrimary && bDSCustomOptic && M16DawnVerdict::InstalledOn(Source) && Slot==TEXT("MI_LegIron_M16Dawn"))))
            Result.HiddenMaterials.AddUnique(I);
        // Reload cartridge visibility is carried by the motion section mask.
        // Only arms and intentionally replaced factory parts stay hidden.
        // Use the authored material as well as the display slot: slot labels can
        // change during mesh edits, and equipped clothing can override Source's
        // material. The native skin section remains absent from the world copy.
        if(WeaponPresentationMaterials::IsArmSection(NativeMaterial) || Slot==TEXT("M_G18_ReserveMagazine"))
            Result.HiddenMaterials.Add(I);
        if(Slot==TEXT("M_G18_Magazine")
            && (bHasG18CustomMagChild
                || (bDSPrimary && Character->IsG18Weapon() && !Character->MagazineAttachmentId.IsEmpty() && Character->MagazineAttachmentId!=TEXT("false"))
                || !Source->IsMaterialSectionShown(I,0)))
            Result.HiddenMaterials.AddUnique(I);
        if(HK416WeaponAssets::Matches(Source) && Slot.ToString().Contains(TEXT("Magazine"))
            && (bHasHK416CustomMagChild
                || (bDSPrimary && Character->IsHK416Weapon() && !Character->MagazineAttachmentId.IsEmpty() && Character->MagazineAttachmentId!=TEXT("false"))
                || !Source->IsMaterialSectionShown(I,0)))
            Result.HiddenMaterials.AddUnique(I);
        if((Slot==TEXT("M870_FactoryFurniture")||Slot==TEXT("M870_FactoryTubeCap"))
            &&!Source->IsMaterialSectionShown(I,0))Result.HiddenMaterials.AddUnique(I);
        if(SniperSkeletonStock::IsFactorySlot(Slot)
            &&(!Source->IsMaterialSectionShown(I,0)
                ||(bDSPrimary
                    &&(((Slot==TEXT("M24_FactoryStock")||Slot==TEXT("M24_FactoryChassis"))&&bDSM24DirectStock)
                        ||(Slot==TEXT("M24_FactoryRearSeat")&&(bDSM24DirectStock||bDSM24Advanced))
                        ||((Slot==TEXT("SVD_FactoryStock")||Slot==TEXT("KVInhibitor_stock"))&&bDSCustomStock)))))
            Result.HiddenMaterials.AddUnique(I);
        if(Asset->GetPathName().StartsWith(TEXT("/Game/Weapons/M24/"))
            &&((Slot==TEXT("M24_FactoryFront")&&(bDSM24Advanced||!Source->IsMaterialSectionShown(I,0)))
                ||(Slot==TEXT("M24_Magazine5")&&(bDSM24ExtendedMag||!Source->IsMaterialSectionShown(I,0)))))
            Result.HiddenMaterials.AddUnique(I);
        if((Slot==TEXT("Saiga12K_Stock")||Slot==TEXT("Saiga12K_StockPad")||Slot==TEXT("Saiga12K_RearGrip")||Slot==TEXT("Saiga12K_Magazine"))
            &&((bDSPrimary&&Character->IsSaiga12KWeapon()
                &&(((Slot==TEXT("Saiga12K_Stock")||Slot==TEXT("Saiga12K_StockPad"))&&bDSCustomStock)
                    ||(Slot==TEXT("Saiga12K_RearGrip")&&bDSCustomRearGrip)
                    ||(Slot==TEXT("Saiga12K_Magazine")&&!Character->MagazineAttachmentId.IsEmpty()&&Character->LargeDrum&&Character->LargeDrum->GetStaticMesh()!=nullptr)))
                ||!Source->IsMaterialSectionShown(I,0)))
            Result.HiddenMaterials.AddUnique(I);
        if(SVCHWeaponAssets::Matches(Source)
            &&(((Slot==TEXT("KVInhibitor_mag")||Slot==TEXT("bullet_338lp"))&&(bDSSVCHCustomMag||!Source->IsMaterialSectionShown(I,0)))
                ||(Slot==TEXT("SVCH_New_FactorySights")&&((bDSPrimary&&bDSCustomOptic)||!Source->IsMaterialSectionShown(I,0)))
                ||(Slot==TEXT("SVCH_FactoryMuzzle")&&(bDSCustomMuzzle||!Source->IsMaterialSectionShown(I,0)))))
            Result.HiddenMaterials.AddUnique(I);
        if(SVDWeaponAssets::Matches(Source)
            &&((Slot.ToString().Contains(TEXT("FactoryMuzzle"))&&(bDSCustomMuzzle||!Source->IsMaterialSectionShown(I,0)))
                ||((Slot.ToString().Contains(TEXT("Magazine"))||Slot==TEXT("SVD_InterfaceSteel"))&&(bDSSVDExtMag||!Source->IsMaterialSectionShown(I,0)))
                ||(Slot.ToString().Contains(TEXT("Scope"))&&(bDSCustomOptic||!Source->IsMaterialSectionShown(I,0)))))
            Result.HiddenMaterials.AddUnique(I);
        if(bSuper90&&(Slot.ToString().StartsWith(TEXT("S90_FactoryStock_"))
            ||Slot.ToString().StartsWith(TEXT("S90_FactoryTubeCap_")))&&!Source->IsMaterialSectionShown(I,0))
            Result.HiddenMaterials.AddUnique(I);
        if(Slot==TEXT("M_SteelWarhammerSurface")&&(bHasModularToolChildren||!Source->IsMaterialSectionShown(I,0)))
            Result.HiddenMaterials.AddUnique(I);
        if((Slot==TEXT("Metal")||Slot==TEXT("Wood"))&&(Asset->GetPathName().Contains(TEXT("SK_RusticPickaxe"))||Asset->GetPathName().Contains(TEXT("SK_Harvest_Axe")))&&(bHasModularToolChildren||!Source->IsMaterialSectionShown(I,0)))
            Result.HiddenMaterials.AddUnique(I);
        {
            const FString SlotStr=Slot.ToString();
            if(((SlotStr.Contains(TEXT("Classic_Stock"))||(SlotStr.Contains(TEXT("FactoryStock"))&&Slot!=TEXT("M24_FactoryStock"))||Slot==TEXT("M_M16_Stock"))
                    && ((bDSPrimary && bDSCustomStock) || !Source->IsMaterialSectionShown(I,0)))
                ||((SlotStr.Contains(TEXT("Grip_Default"))||SlotStr.Contains(TEXT("FactoryRearGrip"))||Slot==TEXT("M_M16_PistolGrip"))
                    && ((bDSPrimary && bDSCustomRearGrip) || !Source->IsMaterialSectionShown(I,0)))
                ||((SlotStr.Contains(TEXT("Flash_Hider"))||SlotStr.Contains(TEXT("FactoryMuzzle"))||Slot==TEXT("M_M16_Flash_Hider"))
                    && ((bDSPrimary && bDSCustomMuzzle) || !Source->IsMaterialSectionShown(I,0))))
                Result.HiddenMaterials.AddUnique(I);
        }
    }
    const bool bPrimarySource=Character.IsValid()&&Source==Character->AKMViewmodel;
    const bool bFittedRail=bPrimarySource&&(Character->ActiveInventoryWeaponDefinition==TEXT("ue_m4a1")
        ||Character->IsHK416Weapon()||Character->ActiveInventoryWeaponDefinition==TEXT("ue_qbz191")
        ||Character->ActiveInventoryWeaponDefinition==TEXT("ue_a762")||Character->ActiveInventoryWeaponDefinition==TEXT("ue_ash12")
        ||Character->ActiveInventoryWeaponDefinition==TEXT("ue_m16a2")||Character->ActiveInventoryWeaponDefinition==TEXT("ue_lmg201")
        ||Character->ActiveInventoryWeaponDefinition==TEXT("ue_akm"));
    if(bFittedRail || (bPrimarySource&&(SVDWeaponAssets::Matches(Source)||SVCHWeaponAssets::Matches(Source)||AKMSoviet::Matches(Source))))
    {
        // The server may receive only the final loadout. Build the same part list
        // regardless of attachment creation order or discarded grip components.
        TMap<const USceneComponent*,FString> SortKeys;
        SortKeys.Reserve(Children.Num());
        for(auto* Child:Children)
        {
            auto* Part=Cast<UStaticMeshComponent>(Child);
            if(!Part||!Part->GetStaticMesh())continue;
            FString Slot;
            if(bFittedRail)
            {
                if(Part==Character->AngledForegrip.Get()||Part==Character->VerticalForegrip.Get()
                    ||Part==Character->CantedForegrip.Get()||Part==Character->PrismHandstop.Get())Slot=TEXT("underbarrel");
                if(Character->TacticalDevice&&Part==Character->TacticalDevice->GetBodyMesh())Slot=TacticalDeviceVariants::PrimarySlot;
                if(Character->SecondaryTacticalDevice&&Part==Character->SecondaryTacticalDevice->GetBodyMesh())Slot=TacticalDeviceVariants::SecondarySlot;
            }
            if(Slot==TEXT("underbarrel")&&!Part->GetVisibleFlag())continue;
            FString SortKey=Part->GetStaticMesh()->GetPathName()+TEXT("|")+Part->GetAttachSocketName().ToString()+TEXT("|");
            // Both sides can use the same FL-01 mesh. Their logical slot stays
            // fixed while the posed relative transform can move during play.
            if(TacticalDeviceVariants::IsSlot(Slot))SortKey+=Slot;
            else SortKey+=Part->GetRelativeTransform().ToString();
            SortKeys.Add(Child,MoveTemp(SortKey));
        }
        Children.RemoveAll([&](const USceneComponent* Child)
        {
            return Child&&Child->IsA<UStaticMeshComponent>()&&!SortKeys.Contains(Child);
        });
        Children.StableSort([&](const USceneComponent& A,const USceneComponent& B)
        {
            const FString* KA=SortKeys.Find(&A);
            const FString* KB=SortKeys.Find(&B);
            return KA&&KB?*KA<*KB:!KA&&KB;
        });
    }
    for(auto* Child:Children)if(auto* Prop=Cast<USkeletalMeshComponent>(Child);
        Prop&&Prop->ComponentHasTag(TEXT("WeaponReloadProp")))
    {
        Result.ReloadPropMesh=Prop->GetSkeletalMeshAsset();Result.ReloadPropSource=Prop;
        for(int32 M=0;M<Prop->GetNumMaterials();++M)
            Result.ReloadPropMaterials.Add(FPSBodyEquipment::PersistentMaterial(Prop->GetMaterial(M)));
        break;
    }
    TInlineComponentArray<UTacticalDeviceComponent*> TacticalDevices(Source->GetOwner());
    const auto* RuneProfile=ColdSteelAuthority::ForPawn(Character.Get());
    const auto* RuneTool=RuneProfile?RuneProfile->ActiveProductionTool():nullptr;
    const auto* RuneItem=RuneTool?RuneTool:RuneProfile?RuneProfile->Equipped():nullptr;
    for(auto* Child:Children)if(auto* Part=Cast<UStaticMeshComponent>(Child);Part&&Part->GetStaticMesh()&&Result.Parts.Num()<64)
    {
        bool bTransientFX=false;
        for(const USceneComponent* Walk=Part;Walk&&Walk!=Source;Walk=Walk->GetAttachParent())
            if(Walk->ComponentHasTag(TEXT("WeaponTransientFX"))||Walk->ComponentHasTag(AKMRedRidge::RotorTag)){bTransientFX=true;break;}
        if(bTransientFX)continue;
        FFPSBodyAttachment Entry;Entry.Mesh=Part->GetStaticMesh();
        // A hidden first-person carrier still owns installed warhammer modules.
        // World fallback poses must not capture that temporary hidden state.
        Entry.bVisible=Part->ComponentHasTag(TEXT("WarhammerModule"))||(Part->IsVisible()&&!Part->bHiddenInGame);
        Entry.RelativeTransform=Part->GetRelativeTransform();
        USceneComponent* Branch=Part;
        while(Branch->GetAttachParent()&&Branch->GetAttachParent()!=Source)
        {Branch=Branch->GetAttachParent();Entry.RelativeTransform=Entry.RelativeTransform*Branch->GetRelativeTransform();}
        Entry.Socket=Branch->GetAttachSocketName();
        for(int32 I=0;I<Part->GetNumMaterials();++I)Entry.Materials.Add(EquippedMaterial(Part,I));
        FPSBodyRuneVisual::Capture(Part,RuneItem,Entry,Whirlwind);
        if(Character.IsValid()&&Source==Character->AKMViewmodel&&Part==Character->MuzzleAttachment
            &&!Character->MuzzleVariant.IsEmpty())
        {
            Result.MuzzlePart=Result.Parts.Num();Result.MuzzleTip=Character->MuzzleLocalTip;
            Result.MuzzleAxis=Character->MuzzleLocalAxis;
        }
        TWeakObjectPtr<UTacticalDeviceComponent> TacticalSource;
        for(auto* Device:TacticalDevices)
            if(Device->DescribePart(Part,Entry.TacticalKind,Entry.bAuthoredEmitterAxis))
            {TacticalSource=Device;break;}
        Result.SourceTacticalDevices.Add(TacticalSource);
        Result.Parts.Add(MoveTemp(Entry));
        Result.SourceParts.Add(Part);
    }
    return Result;
}
void UFPSPlayerBodyComponent::CaptureEquipment()
{
    UFPSPerformanceMetricsSubsystem::CountEquipmentCapture(this);
    FFPSPerformanceScope PerformanceScope(this,TEXT("PlayerBody.EquipmentCapture"));
    const auto* Pawn=Character.Get();TArray<FFPSBodyWeapon> Weapons;
    const auto* WeatherProfile=ColdSteelAuthority::ForPawn(Pawn);
    const auto* WeatherTool=WeatherProfile?WeatherProfile->ActiveProductionTool():nullptr;
    const auto* WeatherHeld=WeatherProfile?WeatherProfile->Equipped():nullptr;
    const auto* WeatherMain=WeatherTool?WeatherTool:WeatherHeld;
    const auto* WeatherOff=WeatherHeld&&!WeatherTool?WeatherProfile->Equipped(WeatherHeld->Cell==6?8:11):nullptr;
    if(Pawn->IsDualWieldingPistols())
    {
        for(int32 I=0;I<2;++I)
        {
            const auto& Hand=Pawn->DualPistols->Hand(I);
            // Both imported pistol rigs use the right-hand grip; the world instance attaches to the chosen body hand.
            Weapons.Add(CaptureWeapon(Hand.Mesh,Hand.Clips.FindRef(TEXT("idle")),TEXT("hand_r")));
            Weapons.Last().AttachHand=I;
            Weapons.Last().GripProfile=Hand.PoseProfiles.FindRef(TEXT("base"));
        }
    }
    else if(Pawn->HasInventoryWeapon())
    {
        Weapons.Add(CaptureWeapon(Pawn->AKMViewmodel,Pawn->IdleAnimation,TEXT("hand_r")));
        Weapons.Last().GripProfile=Pawn->WeaponGripProfileFor(Pawn->ResolveRifleGripProfile());
    }
    else if(const auto* Sword=Pawn->FindComponentByClass<URuneSwordComponent>();Sword&&Sword->IsEquipped())
    {
        Weapons.Add(CaptureWeapon(Sword->Viewmodel,Sword->Animations.FindRef(TEXT("Idle")),TEXT("hand_r")));
        Weapons.Last().PoseFamily=TEXT("Sword");
        if(const auto* Arms=Cast<URuneSwordMeshComponent>(Sword->Viewmodel))Weapons.Last().GripProfile=Arms->GetGripProfile();
    }
    else if(const auto* Bow=Pawn->FindComponentByClass<UBowWeaponComponent>();Bow&&Bow->IsEquipped())
    {
        FFPSBodyWeapon Entry;CaptureBow(*Bow,Entry);Weapons.Add(MoveTemp(Entry));
    }
    else if(const auto* Staff=Pawn->FindComponentByClass<UStaffWeaponComponent>();Staff&&Staff->IsEquipped()&&Staff->AssemblyRoot()&&Staff->AssemblyRoot()->GetStaticMesh())
    {
        FFPSBodyWeapon Entry;const auto* Root=Staff->AssemblyRoot();Entry.StaticMesh=Root->GetStaticMesh();
        FQuat HandBasis=FQuat::Identity;
        if(const auto* Body=GetBodyMesh();Body&&Body->GetSkeletalMeshAsset())
        {const auto& Ref=Body->GetSkeletalMeshAsset()->GetRefSkeleton();FTransform Hand=FTransform::Identity;
            for(int32 B=Ref.FindBoneIndex(TEXT("hand_r"));B!=INDEX_NONE;B=Ref.GetParentIndex(B))Hand=Hand*Ref.GetRefBonePose()[B];HandBasis=Hand.GetRotation();}
        const FQuat StaffRotation=HandBasis.Inverse()*FRotator(0,90,0).Quaternion();
        Entry.StaticGrip=FTransform(StaffRotation,-StaffRotation.RotateVector(StaffGripPose::HoldPoint()));
        Entry.PoseFamily=TEXT("Staff");Entry.StaffVariant=Staff->GripVariant();
        Entry.StaticSource=Staff->AssemblyRoot();Entry.Source=Staff->ArmsMesh();
        if(Staff->CrystalLight)Entry.StaffLightLocation=Staff->CrystalLight->GetRelativeLocation();
        if(const auto* Arms=Staff->ArmsMesh())Entry.Mesh=Arms->GetSkeletalMeshAsset();
        for(auto* C:ColdSteelStaffAssembly::Components(Staff->AssemblyRoot()))
        {
            if(C==Root){for(auto* M:C->GetMaterials())Entry.Materials.Add(FPSBodyEquipment::PersistentMaterial(M));continue;}
            FFPSBodyAttachment Part;Part.Mesh=C->GetStaticMesh();Part.RelativeTransform=C->GetRelativeTransform();
            Part.bVisible=C->IsVisible()&&!C->bHiddenInGame;
            for(auto* M:C->GetMaterials())Part.Materials.Add(FPSBodyEquipment::PersistentMaterial(M));Entry.Parts.Add(MoveTemp(Part));
            Entry.SourceParts.Add(C);
        }
        Weapons.Add(MoveTemp(Entry));
        if(Pawn->HasOffhandPistol())
        {
            const auto& Hand=Pawn->DualPistols->Hand(1);
            Weapons.Add(CaptureWeapon(Hand.Mesh,Hand.Clips.FindRef(TEXT("idle")),TEXT("hand_r")));
            Weapons.Last().AttachHand=1;Weapons.Last().GripProfile=Hand.PoseProfiles.FindRef(TEXT("base"));
        }
    }
    else if(const auto* Tool=Pawn->FindComponentByClass<UProductionToolComponent>();Tool&&Tool->IsEquipped()&&!Tool->IsFishingRodEquipped())
    {
        if(Tool->bUsesArms)
        {Weapons.Add(CaptureWeapon(Tool->Viewmodel,Tool->Motions.FindRef(TEXT("Idle")),TEXT("hand_r")));Weapons.Last().PoseFamily=TEXT("Tool");}
        else if(Tool->ToolMesh&&Tool->ToolMesh->GetStaticMesh())
        {
            FFPSBodyWeapon Entry;Entry.StaticMesh=Tool->ToolMesh->GetStaticMesh();
            // Preserve the tool's authored mount and scale. Convert its camera
            // basis into Manny's +Y facing basis, relative to the hand bind frame.
            FQuat HandBasis=FQuat::Identity;
            if(const auto* Body=GetBodyMesh();Body&&Body->GetSkeletalMeshAsset())
            {
                const auto& Ref=Body->GetSkeletalMeshAsset()->GetRefSkeleton();
                FTransform Hand=FTransform::Identity;
                for(int32 Bone=Ref.FindBoneIndex(TEXT("hand_r"));Bone!=INDEX_NONE;Bone=Ref.GetParentIndex(Bone))
                    Hand=Hand*Ref.GetRefBonePose()[Bone];
                HandBasis=Hand.GetRotation();
            }
            Entry.StaticGrip=FTransform(HandBasis.Inverse()*FRotator(0,90,0).Quaternion()*Tool->ToolMesh->GetRelativeRotation().Quaternion(),
                FVector::ZeroVector,Tool->ToolMesh->GetRelativeScale3D());
            Entry.PoseFamily=TEXT("Shovel");
            // Reuse the accepted two-handed harvesting grip, then fit it to
            // this mesh's measured shaft instead of gripping the mesh origin.
            Entry.Mesh=FSoftObjectPath(TEXT("/Game/Items/ProductionTools/GripMotion20260913/SK_Harvest_Axe.SK_Harvest_Axe"));
            Entry.HoldClip=FSoftObjectPath(TEXT("/Game/Items/ProductionTools/GripMotion20260913/A_Harvest_Axe_Idle.A_Harvest_Axe_Idle"));
            for(int32 I=0;I<Tool->ToolMesh->GetNumMaterials();++I)
                Entry.Materials.Add(FPSBodyEquipment::PersistentMaterial(Tool->ToolMesh->GetMaterial(I)));
            Weapons.Add(MoveTemp(Entry));
        }
    }
    const auto* Spellbook=Pawn->FindComponentByClass<USpellbookComponent>();
    const auto* RemoteProfile=Pawn->GetNetShadowProfile();
    if(RemoteProfile&&RemoteProfile->ActiveSpellbook()&&!RemoteProfile->ActiveProductionTool())
    {
        // A remote/dedicated pawn does not load or equip the owner-only hand rig.
        // Publish the same asset identity/schema from authoritative equipment.
        FFPSBodyWeapon Entry;
        Entry.StaticMesh=TSoftObjectPtr<UStaticMesh>(FSoftObjectPath(TEXT("/Game/Weapons/SpellbookEvildeer20261009/Binding20261212/SM_Alchemy_Edged.SM_Alchemy_Edged")));
        Entry.Mesh=TSoftObjectPtr<USkeletalMesh>(FSoftObjectPath(TEXT("/Game/Characters/ModularOutfit20260924/BarePalmV7/M4/SK_M4_BareArmsV7.SK_M4_BareArmsV7")));
        Entry.GripBone=TEXT("hand_l");Entry.AttachHand=1;Entry.PoseFamily=TEXT("Spellbook");Entry.StaticGrip=SpellbookAuthoredGrip::BookInHand;
        Weapons.Add(MoveTemp(Entry));
    }
    else if(Spellbook&&Spellbook->IsEquipped())
    {
        const auto* Book=Spellbook->BookMesh();auto* Arms=Spellbook->ArmsMesh();
        if(Book&&Book->GetStaticMesh()&&Arms&&Arms->GetSkeletalMeshAsset())
        {
            FFPSBodyWeapon Entry;Entry.StaticMesh=Book->GetStaticMesh();Entry.Mesh=Arms->GetSkeletalMeshAsset();
            Entry.StaticSource=Spellbook->BookMesh();Entry.Source=Arms;Entry.GripBone=TEXT("hand_l");
            Entry.AttachHand=1;Entry.PoseFamily=TEXT("Spellbook");Entry.StaticGrip=SpellbookAuthoredGrip::BookInHand;
            for(int32 M=0;M<Book->GetNumMaterials();++M)Entry.Materials.Add(FPSBodyEquipment::PersistentMaterial(Book->GetMaterial(M)));
            Weapons.Add(MoveTemp(Entry));
        }
    }
    if(WeatherProfile)
    {
        if(const auto* ShieldItem=WeatherProfile->ActiveShield())
        {
            FString ShieldMeshStr=ColdSteelInventory::Text(*ShieldItem,TEXT("world_mesh"));
            if(ShieldMeshStr.IsEmpty())ShieldMeshStr=OffhandShieldAssets::BucklerMesh;
            FFPSBodyWeapon Entry;
            Entry.StaticMesh=TSoftObjectPtr<UStaticMesh>(FSoftObjectPath(ShieldMeshStr));
            if(ColdSteelModularShield::Supports(*ShieldItem))
            {
                const auto Modules=ColdSteelModularShield::DescribeGeometry(*ShieldItem,nullptr,false);
                bool bHasRoot=false;
                for(const auto& Mod:Modules)
                {
                    if(Mod.bRoot)
                    {
                        bHasRoot=true;
                        Entry.StaticMesh=TSoftObjectPtr<UStaticMesh>(FSoftObjectPath(Mod.Mesh));
                        Entry.Materials.Reset();
                        for(const FString& Mat:Mod.Materials)
                            Entry.Materials.Add(Mat.IsEmpty()?TSoftObjectPtr<UMaterialInterface>():TSoftObjectPtr<UMaterialInterface>(FSoftObjectPath(Mat)));
                    }
                    else
                    {
                        FFPSBodyAttachment Part;
                        Part.Mesh=TSoftObjectPtr<UStaticMesh>(FSoftObjectPath(Mod.Mesh));
                        Part.Slot=FName(*Mod.Slot);
                        Part.RelativeTransform=Mod.RelativeTransform;
                        Part.bVisible=true;
                        for(const FString& Mat:Mod.Materials)
                            Part.Materials.Add(Mat.IsEmpty()?TSoftObjectPtr<UMaterialInterface>():TSoftObjectPtr<UMaterialInterface>(FSoftObjectPath(Mat)));
                        Entry.Parts.Add(MoveTemp(Part));
                    }
                }
                if(!bHasRoot)Entry.Parts.Reset();
            }
            Entry.Mesh=TSoftObjectPtr<USkeletalMesh>(FSoftObjectPath(OffhandShieldAssets::ArmsMesh));
            Entry.GripBone=TEXT("hand_l");
            Entry.AttachHand=1;
            Entry.PoseFamily=TEXT("OffhandShield");
            Entry.StaticGrip=OffhandShieldAssets::ShieldInHandL();
            Entry.ItemInstance=ShieldItem->InstanceId;
            Weapons.Add(MoveTemp(Entry));
        }
    }
    for(auto& W:Weapons)
    {
        DescribeGun(W);
        // A bow is the primary item even though its world mesh belongs to the left hand.
        const auto* WeatherItem=W.AttachHand==1&&W.PoseFamily!=TEXT("Bow")?WeatherOff:WeatherMain;
        W.ItemInstance=!W.GunInstance.IsEmpty()?W.GunInstance:WeatherItem?WeatherItem->InstanceId:FString();
        if(W.AttachHand==0&&W.ItemInstance.IsEmpty()&&Pawn->HasInventoryWeapon())
            W.ItemInstance=Pawn->bUseM4Infima?TEXT("PreviewM4"):TEXT("PreviewAKM");
        FString Schema=W.Mesh.ToSoftObjectPath().ToString()+W.StaticMesh.ToSoftObjectPath().ToString()+W.GripBone.ToString();
        for(int32 B:W.MotionBones)Schema+=FString::Printf(TEXT("|%d"),B);
        for(const auto& P:W.Parts)Schema+=TEXT("|")+P.Mesh.ToSoftObjectPath().ToString()+P.Socket.ToString()+P.TacticalKind.ToString();
        if(!W.ReloadPropMesh.IsNull())Schema+=TEXT("|")+W.ReloadPropMesh.ToSoftObjectPath().ToString();
        W.MotionSchema=FCrc::StrCrc32(*Schema);
    }
    FString Key=DisplayState.Weapon.ToString();
    for(const auto& W:Weapons)
    {
        Key+=TEXT("|")+W.Mesh.ToSoftObjectPath().ToString()+TEXT("|")+W.HoldClip.ToSoftObjectPath().ToString();
        Key+=TEXT("|")+W.StaticMesh.ToSoftObjectPath().ToString()+TEXT("|")+W.StaticGrip.ToString();
        Key+=TEXT("|")+W.GripProfile.ToSoftObjectPath().ToString()+FString::Printf(TEXT("|%s:%d:%d"),*W.PoseFamily.ToString(),W.AttachHand,W.StaffVariant);
        Key+=TEXT("|")+W.ReloadPropMesh.ToSoftObjectPath().ToString();
        Key+=TEXT("|")+W.GunInstance+W.GunDefinition.ToString();
        Key+=TEXT("|")+W.ItemInstance;
        Key+=W.GunFireSound.ToSoftObjectPath().ToString()+W.GunSuppressedSound.ToSoftObjectPath().ToString();
        Key+=W.bGunSuppressed?TEXT("|suppressed"):TEXT("|open");
        for(const auto& Sound:W.GunSounds)Key+=TEXT("|")+Sound.ToSoftObjectPath().ToString();
        for(const auto& Material:W.ReloadPropMaterials)Key+=TEXT("|")+Material.ToSoftObjectPath().ToString();
        if(W.MuzzlePart!=INDEX_NONE)Key+=FString::Printf(TEXT("|exit:%d|%s|%s"),W.MuzzlePart,*W.MuzzleTip.ToString(),*W.MuzzleAxis.ToString());
        // Discard cached fitted mounts/palm poses when this source-sharing
        // implementation replaces the old third-person-only grip table.
        if(W.PoseFamily==TEXT("Staff"))Key+=TEXT("|StaffFromFirstPerson20261009|UnarmedFreeHand20261009|StaffSurfaceFit20261009");
        for(const auto& Clip:W.MotionClips)Key+=TEXT("|")+Clip.Role.ToString()+Clip.Sequence.ToSoftObjectPath().ToString();
        if(W.PoseFamily==TEXT("Bow"))Key+=TEXT("|")+W.Bow.UpperTip.ToString()+W.Bow.LowerTip.ToString()+W.Bow.Brace.ToString()+W.Bow.ArrowRest.ToString()
            +FString::Printf(TEXT("|%.6f:%.6f:%.6f:%.6f"),W.Bow.StringRadius,W.Bow.ArrowRadius,W.Bow.ArrowLength,W.Bow.FlexDistribution);
        for(const int32 Hidden:W.HiddenMaterials)Key+=FString::Printf(TEXT("#%d"),Hidden);
        for(const auto& Material:W.Materials)Key+=TEXT("|")+Material.ToSoftObjectPath().ToString();
        for(const auto& Part:W.Parts)
        {
            Key+=TEXT("|")+Part.Mesh.ToSoftObjectPath().ToString();
            Key+=TEXT("|")+Part.TacticalKind.ToString()+(Part.bAuthoredEmitterAxis?TEXT("|axis-authored"):TEXT("|axis-sight"));
            if(Part.Mesh.ToSoftObjectPath().GetAssetName().Contains(TEXT("Stock")))Key+=Part.bVisible?TEXT("|stock-on"):TEXT("|stock-off");
            if(!W.Source.IsValid()||W.PoseFamily==TEXT("Bow"))Key+=TEXT("|")+Part.RelativeTransform.ToString();
            Key+=TEXT("|")+Part.SkeletalMesh.ToSoftObjectPath().ToString()+Part.Slot.ToString()+TEXT("|")+Part.Socket.ToString();
            for(const auto& Material:Part.Materials)Key+=TEXT("|")+Material.ToSoftObjectPath().ToString();
            Key+=FPSBodyRuneVisual::Key(Part);
        }
    }
    if(EquipmentKey!=Key)
    {
        EquipmentKey=Key;LocalWeapons=Weapons;
        if(GetOwner()->HasAuthority())
        {
            ReplicatedWeapons=Weapons;
            // Publish the new part manifest even for a stationary flashlight-only switch.
            if(GetNetMode()!=NM_Standalone)GetOwner()->ForceNetUpdate();
        }
        if(GetNetMode()!=NM_DedicatedServer)RebuildWeapons(Weapons);
        bOutfitDirty=true;
    }
    else LocalWeapons=Weapons; // refresh weak source instances without rebuilding render assets
    // 联机：远端 pawn 的装备来源是影子档案（GetNetShadowProfile），不是主机单例。
    UColdSteelStatusModel* OutfitProfile=Pawn->GetNetShadowProfile();
    if(!OutfitProfile&&Pawn->IsLocallyControlled()&&Pawn->GetGameInstance())OutfitProfile=Pawn->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    // Possession and the server's guest profile can arrive after BeginPlay.
    // Only the pawn whose inventory changed should recapture its equipment.
    if(OutfitProfile!=EquipmentProfile.Get())
    {
        if(auto* Previous=EquipmentProfile.Get())Previous->OnChanged.Remove(ProfileChanged);
        EquipmentProfile=OutfitProfile;
        ProfileChanged.Reset();
        if(OutfitProfile)ProfileChanged=OutfitProfile->OnChanged.AddUObject(this,&ThisClass::NotifyEquipmentProfileChanged);
    }
    if(OutfitProfile)RefreshAppearance(OutfitProfile);
    if(OutfitProfile)
    {
        TArray<FFPSBodyOutfitSlot> Next;
        for(const auto& Item:OutfitProfile->Items())if(Item.Place==1&&Item.Cell!=6&&Item.Cell!=8&&Item.Cell!=9&&Item.Cell!=11)
        {FFPSBodyOutfitSlot Entry;Entry.Slot=Item.Cell;Entry.Definition=FName(*Item.Definition);Next.Add(Entry);}
        Next.Sort([](const auto& A,const auto& B){return A.Slot<B.Slot;});
        bool Changed=Next.Num()!=LocalOutfit.Num();
        if(!Changed)for(int32 I=0;I<Next.Num();++I)
            if(Next[I].Slot!=LocalOutfit[I].Slot||Next[I].Definition!=LocalOutfit[I].Definition){Changed=true;break;}
        if(Changed||bOutfitDirty)
        {
            LocalOutfit=MoveTemp(Next);
            if(GetOwner()->HasAuthority()){ReplicatedOutfit=LocalOutfit;GetOwner()->ForceNetUpdate();}
            if(GetNetMode()!=NM_DedicatedServer)ApplyOutfit(LocalOutfit);
        }
        bOutfitDirty=false;
    }
}
void UFPSPlayerBodyComponent::RebuildWeapons(const TArray<FFPSBodyWeapon>& Weapons)
{
    auto* Body=GetBodyMesh();if(!Body)return;
    if(FPSPlayerBodyWorldBodySuppressed())return;
    UFPSPerformanceMetricsSubsystem::CountEquipmentRebuild(this);
    const bool NeedsKukriRift=GetNetMode()!=NM_DedicatedServer&&Character.IsValid()&&!Character->IsLocallyControlled()&&
        Weapons.ContainsByPredicate([](const FFPSBodyWeapon& W)
        {return W.PoseFamily==TEXT("Kukri")||W.PoseFamily==TEXT("KukriDual")||W.PoseFamily==TEXT("OffhandKukri");});
    // Equipment is built synchronously below. Resolve its shared trail in the
    // same preparation step, not after the first remote swing has already begun.
    // Holding it here also prevents a traversal/history reset from unloading it.
    if(NeedsKukriRift)
    {
        if(!WorldKukriRiftMaterial)
            WorldKukriRiftMaterial=LoadObject<UMaterialInterface>(nullptr,KukriRhythm::RiftMaterial);
    }
    else WorldKukriRiftMaterial=nullptr;
    for(auto Device:WorldTacticalDevices)if(Device)Device->DestroyComponent();WorldTacticalDevices.Reset();
    ClearGunPresentation();
    for(auto Part:WorldParts)if(Part){AstralEclipseRune::ClearBladeMotes(Part);ColdSteelStaffVisualFX::Clear(Part);Part->DestroyComponent();}WorldParts.Reset();
    for(auto Prop:WorldReloadProps)if(Prop)Prop->DestroyComponent();WorldReloadProps.Reset();
    for(auto Weapon:WorldWeapons)if(Weapon)Weapon->DestroyComponent();WorldWeapons.Reset();
    WorldEquipmentHands.Reset();
    MotionBindings.Reset();MotionMaps.Reset();MotionEquipmentIndices.Reset();
    // New equipment must not interpolate from the preceding gun's support hand.
    SmoothedContacts=FFPSBodyMotionSample();bMotionSampleValid=false;
    if(WorldStaffLight){WorldStaffLight->DestroyComponent();WorldStaffLight=nullptr;}WorldStaffMaterials.Reset();LastWorldLight=-1.f;
    ClearBow();
    if(BodyAnimation){BodyAnimation->bHasLeftGrip=false;BodyAnimation->RifleHold=FFPSBodyRifleHold();BodyAnimation->EquipmentGripHands=0;BodyAnimation->HeldWeaponHands=0;BodyAnimation->SpellbookEquipmentIndex=INDEX_NONE;BodyAnimation->EquipmentFingers.Reset();BodyAnimation->bBowPose=false;}
    for(int32 Index=0;Index<Weapons.Num();++Index)
    {
        const auto& Definition=Weapons[Index];
        auto& Motion=MotionBindings.AddDefaulted_GetRef();Motion.Definition=Definition;
        const int32 Side=FMath::Min<int32>(Definition.AttachHand,1);
        const FName BodyHand=Side==1?TEXT("hand_l"):TEXT("hand_r");
        if(auto* Static=Definition.StaticMesh.LoadSynchronous())
        {
            auto* Part=NewObject<UStaticMeshComponent>(GetOwner(),NAME_None,RF_Transient);
            GetOwner()->AddInstanceComponent(Part);Part->SetStaticMesh(Static);
            Part->SetupAttachment(Body,BodyHand);Part->SetRelativeTransform(Definition.StaticGrip);
            if(Definition.PoseFamily==TEXT("Spellbook"))if(auto* Native=Definition.Mesh.LoadSynchronous();Native&&BodyAnimation)
            {
                const auto& Ref=Native->GetRefSkeleton();auto Pose=Ref.GetRefBonePose();
                for(const auto& Finger:SpellbookAuthoredGrip::Fingers)
                    if(const int32 I=Ref.FindBoneIndex(Finger.Name);I>=0)Pose[I].SetRotation(Finger.Rotation.GetNormalized());
                for(int32 I=0;I<Pose.Num();++I)if(Ref.GetParentIndex(I)>=0)Pose[I]=Pose[I]*Pose[Ref.GetParentIndex(I)];
                FFPSBodyGripRig Grip;Grip.Initialize(Ref,Body->GetSkeletalMeshAsset()->GetRefSkeleton(),TEXT("hand_l"),BodyHand);
                if(Grip.IsValid())
                {
                    Grip.Transfer(Pose,BodyAnimation->EquipmentFingers);BodyAnimation->EquipmentGripHands|=1<<Side;
                    Part->SetRelativeTransform(SpellbookAuthoredGrip::BookInHand*Grip.Mount);
                    BodyAnimation->SpellbookEquipmentIndex=Index;
                }
            }
            if(Definition.PoseFamily==TEXT("OffhandShield"))
            {
                Part->ComponentTags.AddUnique(TEXT("OffhandShield"));
                Part->bReceivesDecals=false;
                Part->bAffectDynamicIndirectLighting=false;
                Part->bAffectDistanceFieldLighting=false;
                Part->LDMaxDrawDistance=5000.f;
                if(BodyAnimation)BodyAnimation->bShieldEquipment=true;
                if(auto* Native=Definition.Mesh.LoadSynchronous();Native&&Body->GetSkeletalMeshAsset())
                {
                    const auto& SrcRef=Native->GetRefSkeleton();
                    const auto& BodyRef=Body->GetSkeletalMeshAsset()->GetRefSkeleton();
                    auto SrcPose=SrcRef.GetRefBonePose();
                    for(int32 I=0;I<SrcPose.Num();++I)
                        if(SrcRef.GetParentIndex(I)>=0)SrcPose[I]=SrcPose[I]*SrcPose[SrcRef.GetParentIndex(I)];
                    for(const auto& Bone:FPSBodyKukriDualGripData::Bones)
                        if(const int32 I=SrcRef.FindBoneIndex(Bone.Name);I!=INDEX_NONE)SrcPose[I]=Bone.Transform;
                    FFPSBodyGripRig Grip;
                    Grip.Initialize(SrcRef,BodyRef,TEXT("hand_l"),BodyHand);
                    if(Grip.IsValid())
                    {
                        if(BodyAnimation)
                        {
                            Grip.Transfer(SrcPose,BodyAnimation->EquipmentFingers);
                            BodyAnimation->EquipmentGripHands|=2;
                        }
                        const int32 ElbowIdx=BodyRef.FindBoneIndex(TEXT("lowerarm_l"));
                        const int32 WristIdx=BodyRef.FindBoneIndex(TEXT("hand_l"));
                        const int32 Idx1=BodyRef.FindBoneIndex(TEXT("index_01_l"));
                        const int32 Mid1=BodyRef.FindBoneIndex(TEXT("middle_01_l"));
                        const int32 Mid3=BodyRef.FindBoneIndex(TEXT("middle_03_l"));
                        const int32 Pnk1=BodyRef.FindBoneIndex(TEXT("pinky_01_l"));
                        if(ElbowIdx!=INDEX_NONE&&WristIdx!=INDEX_NONE&&Idx1!=INDEX_NONE&&Mid1!=INDEX_NONE&&Mid3!=INDEX_NONE&&Pnk1!=INDEX_NONE)
                        {
                            TArray<FTransform> BodyPose=(BodyAnimation&&BodyAnimation->EquipmentFingers.Num()==BodyRef.GetNum())
                                ?BodyAnimation->EquipmentFingers:BodyRef.GetRefBonePose();
                            for(int32 I=0;I<BodyPose.Num();++I)
                                if(BodyRef.GetParentIndex(I)>=0)BodyPose[I]=BodyPose[I]*BodyPose[BodyRef.GetParentIndex(I)];
                            const FVector PElbow=BodyPose[ElbowIdx].GetLocation();
                            const FVector PWrist=BodyPose[WristIdx].GetLocation();
                            const FVector YSh=(PWrist-PElbow).GetSafeNormal();
                            const FVector ZRaw=BodyPose[Idx1].GetLocation()-BodyPose[Pnk1].GetLocation();
                            const FVector ZSh=(ZRaw-YSh*FVector::DotProduct(ZRaw,YSh)).GetSafeNormal();
                            const FVector XSh=FVector::CrossProduct(YSh,ZSh).GetSafeNormal();
                            if(!YSh.IsNearlyZero()&&!ZSh.IsNearlyZero()&&!XSh.IsNearlyZero())
                            {
                                const FQuat QSh=FMatrix(XSh,YSh,ZSh,FVector::ZeroVector).ToQuat().GetNormalized();
                                const FVector Grip0=0.5*(BodyPose[Mid1].GetLocation()+BodyPose[Mid3].GetLocation());
                                const FVector WIn0=QSh.UnrotateVector(PWrist-Grip0);
                                const FVector Shift(WIn0.X-(-1.0),0.0,WIn0.Z-(-3.0));
                                const FTransform ShieldInComp(QSh,Grip0+QSh.RotateVector(Shift),FVector::OneVector);
                                FTransform WristRigid=BodyPose[WristIdx];WristRigid.SetScale3D(FVector::OneVector);
                                FTransform Rel=ShieldInComp.GetRelativeTransform(WristRigid);Rel.SetScale3D(FVector::OneVector);
                                Part->SetRelativeTransform(Rel);
                                if(BodyAnimation){BodyAnimation->ShieldMountInHandL=Rel;BodyAnimation->bHasShieldMount=true;}
                            }
                            else
                            {
                                const FTransform Rel=Definition.StaticGrip*Grip.Mount;
                                Part->SetRelativeTransform(Rel);
                                if(BodyAnimation){BodyAnimation->ShieldMountInHandL=Rel;BodyAnimation->bHasShieldMount=true;}
                            }
                        }
                        else
                        {
                            const FTransform Rel=Definition.StaticGrip*Grip.Mount;
                            Part->SetRelativeTransform(Rel);
                            if(BodyAnimation){BodyAnimation->ShieldMountInHandL=Rel;BodyAnimation->bHasShieldMount=true;}
                        }
                    }
                }
            }
            WorldEquipmentHands.Add(Part,static_cast<uint8>(Side));
            if(BodyAnimation)BodyAnimation->HeldWeaponHands|=static_cast<uint8>(1u<<Side);
            if(Definition.PoseFamily==TEXT("Staff"))if(auto* Native=Definition.Mesh.LoadSynchronous();Native&&BodyAnimation)
            {
                const auto& Ref=Native->GetRefSkeleton();auto Bind=Ref.GetRefBonePose();
                for(int32 I=0;I<Bind.Num();++I)if(Ref.GetParentIndex(I)>=0)Bind[I]=Bind[I]*Bind[Ref.GetParentIndex(I)];
                const auto& Hold=StaffGripPose::Get(Native,Bind,Definition.StaffVariant);
                auto Pose=Hold.Local[0];
                for(int32 I=0;I<Pose.Num();++I)if(Ref.GetParentIndex(I)>=0)Pose[I]=Pose[I]*Pose[Ref.GetParentIndex(I)];
                FFPSBodyGripRig Grip;Grip.Initialize(Ref,Body->GetSkeletalMeshAsset()->GetRefSkeleton(),TEXT("hand_r"),BodyHand);
                if(Grip.IsValid())
                {
                    FPSBodyStaffGrip::AdaptMount(Grip,Definition.StaffVariant);
                    if(!FPSBodyStaffGrip::Transfer(Grip,Ref,Pose,BodyAnimation->EquipmentFingers,Definition.StaffVariant))
                        Grip.Transfer(Pose,BodyAnimation->EquipmentFingers);
                    BodyAnimation->EquipmentGripHands|=1<<Side;
                    Part->SetRelativeTransform(FTransform(-StaffGripPose::HoldPoint())*Hold.HandInGrip.Inverse()*Grip.Mount);
                    BodyAnimation->StaffHandRotation=(Grip.Mount.Inverse()*Pose[Grip.SourceHand]*FTransform(FRotator(0,90,0))).GetRotation();
                }
                const bool HasOffhand=Weapons.ContainsByPredicate([](const FFPSBodyWeapon& Weapon){return Weapon.AttachHand==1;});
                if(!HasOffhand&&FPSUnarmedHandPose::Build(Ref,TEXT("hand_l"),Pose))
                {
                    FFPSBodyGripRig FreeHand;
                    FreeHand.Initialize(Ref,Body->GetSkeletalMeshAsset()->GetRefSkeleton(),TEXT("hand_l"),TEXT("hand_l"));
                    // Reuse the complete FPS fist, including its thumb and palm
                    // fan. Only finger descendants are applied: the native
                    // unarmed walk/run still owns shoulder, elbow and wrist.
                    if(FPSBodyStaffGrip::Transfer(FreeHand,Ref,Pose,BodyAnimation->EquipmentFingers))
                        BodyAnimation->EquipmentGripHands|=2;
                }
            }
            FPSBodyEquipment::WorldVisibility(Part);
            for(int32 I=0;I<Definition.Materials.Num();++I)if(auto* Material=Definition.Materials[I].LoadSynchronous())Part->SetMaterial(I,Material);
            Part->RegisterComponent();WorldParts.Add(Part);
            Motion.Static=Part;
            MotionEquipmentIndices.Add(Part,Index);
            for(const auto& Attachment:Definition.Parts)if(auto* ChildMesh=Attachment.Mesh.LoadSynchronous())
            {
                const auto TailSpec=Definition.PoseFamily==TEXT("Staff")?ColdSteelStaffAssembly::TailDynamics(ChildMesh):nullptr;
                UStaticMeshComponent* Child=TailSpec?NewObject<USwordTasselMeshComponent>(GetOwner(),NAME_None,RF_Transient):NewObject<UStaticMeshComponent>(GetOwner(),NAME_None,RF_Transient);
                GetOwner()->AddInstanceComponent(Child);
                Child->SetStaticMesh(ChildMesh);Child->SetupAttachment(Part);Child->SetRelativeTransform(Attachment.RelativeTransform);
                if(!Attachment.Slot.IsNone())Child->ComponentTags.AddUnique(FName(*(TEXT("SwordSlot=")+Attachment.Slot.ToString())));
                WorldEquipmentHands.Add(Child,static_cast<uint8>(Side));FPSBodyEquipment::WorldVisibility(Child);
                if(Attachment.Slot==TEXT("blade_2"))
                {
                    Child->SetCastShadow(false);Child->bCastContactShadow=false;Child->SetReceivesDecals(false);
                    Child->bAffectDynamicIndirectLighting=false;Child->bAffectDistanceFieldLighting=false;
                    Child->bVisibleInRayTracing=false;Child->LDMaxDrawDistance=2800.f;
                }
                if(Definition.PoseFamily==TEXT("OffhandShield"))
                {
                    Child->ComponentTags.AddUnique(TEXT("OffhandShield"));
                    Child->bReceivesDecals=false;
                    Child->bAffectDynamicIndirectLighting=false;
                    Child->bAffectDistanceFieldLighting=false;
                    Child->LDMaxDrawDistance=5000.f;
                }
                for(int32 I=0;I<Attachment.Materials.Num();++I)if(auto* M=Attachment.Materials[I].LoadSynchronous())Child->SetMaterial(I,M);
                Child->RegisterComponent();WorldParts.Add(Child);
                if(auto* Tail=Cast<USwordTasselMeshComponent>(Child))
                {
                    Tail->Configure(TailSpec);
                    Tail->AddTickPrerequisiteComponent(this);
                    Tail->AddTickPrerequisiteComponent(Body);
                }
                Motion.Parts.Add(Child);
                MotionEquipmentIndices.Add(Child,Index);
            }
            AstralEclipseRune::RefreshBladeMotes(Part);
            if(Definition.PoseFamily==TEXT("Staff"))
            {
                Part->LDMaxDrawDistance=5000.f;
                TArray<UStaticMeshComponent*> Pieces={Part};for(const auto& Weak:Motion.Parts)if(Weak.IsValid())Pieces.Add(Weak.Get());
                ColdSteelStaffVisualFX::ApplyWorld(Part,Pieces);
                for(auto* Piece:Pieces)for(int32 M=0;M<Piece->GetNumMaterials();++M)
                {
                    auto* Material=Piece->GetMaterial(M);float Value=0.f;
                    if(Material&&Material->GetScalarParameterValue(FMaterialParameterInfo(TEXT("StaffLightAmount")),Value))
                        if(auto* Dynamic=Piece->CreateDynamicMaterialInstance(M))WorldStaffMaterials.Add(Dynamic);
                }
                if(!WorldStaffMaterials.IsEmpty())
                {
                    WorldStaffLight=NewObject<UPointLightComponent>(GetOwner(),NAME_None,RF_Transient);GetOwner()->AddInstanceComponent(WorldStaffLight);
                    WorldStaffLight->SetupAttachment(Part);WorldStaffLight->SetRelativeLocation(Definition.StaffLightLocation);
                    WorldStaffLight->SetIntensityUnits(ELightUnits::Lumens);WorldStaffLight->SetInverseExposureBlend(1.f);
                    WorldStaffLight->SetAttenuationRadius(800.f);WorldStaffLight->SetSourceRadius(3.f);WorldStaffLight->SetSoftSourceRadius(5.f);
                    WorldStaffLight->SetLightColor(FLinearColor(1.f,.94f,.82f));WorldStaffLight->SetCastShadows(Character.IsValid() && Character->IsLocallyControlled());
                    WorldStaffLight->SetIntensity(0.f);WorldStaffLight->SetVisibility(false);WorldStaffLight->RegisterComponent();
                }
            }
            continue;
        }
        auto* Asset=Definition.Mesh.LoadSynchronous();if(!Asset)continue;
        auto* Weapon=NewObject<UFPSBodyWeaponMeshComponent>(GetOwner(),NAME_None,RF_Transient);
        Weapon->GripProfile=Definition.GripProfile.LoadSynchronous();
        GetOwner()->AddInstanceComponent(Weapon);Weapon->SetSkeletalMeshAsset(Asset);
        Weapon->SetupAttachment(Body,BodyHand);
        WorldEquipmentHands.Add(Weapon,static_cast<uint8>(Side));
        if(BodyAnimation)BodyAnimation->HeldWeaponHands|=static_cast<uint8>(1u<<Side);
        FPSBodyEquipment::WorldVisibility(Weapon);Weapon->RegisterComponent();
        Weapon->SetAnimationMode(EAnimationMode::AnimationSingleNode);
        if(auto* Hold=Definition.HoldClip.LoadSynchronous())
        {Weapon->PlayAnimation(Hold,false);Weapon->SetPosition(0.f,false);Weapon->SetPlayRate(0.f);Weapon->TickAnimation(0.f,false);}
        Weapon->RefreshBoneTransforms();
        FTransform Grip=Weapon->GetSocketTransform(Definition.GripBone,RTS_Component);
        // Imported viewmodel hand bones can carry scale 100. Their component-space
        // locations are already centimetres; invert only the rigid grip transform.
        Grip.SetScale3D(FVector::OneVector);
        Weapon->SetRelativeTransform(Grip.Inverse()*HandRigOffsets[Index==1?1:0]);
        FFPSBodyGripRig FingerRigs[2];
        if(BodyAnimation&&(Definition.PoseFamily==TEXT("Gun")||Definition.PoseFamily==TEXT("Tool")||Definition.PoseFamily==TEXT("Sword")))
        {
            FingerRigs[Side].Initialize(Asset->GetRefSkeleton(),Body->GetSkeletalMeshAsset()->GetRefSkeleton(),Definition.GripBone,BodyHand);
            FingerRigs[Side].Transfer(Weapon->GetComponentSpaceTransforms(),BodyAnimation->EquipmentFingers);
            if(FingerRigs[Side].IsValid())
            {BodyAnimation->EquipmentGripHands|=1<<Side;Weapon->SetRelativeTransform(Grip.Inverse()*FingerRigs[Side].Mount);}
        }
        for(int32 I=0;I<Definition.Materials.Num();++I)if(auto* Material=Definition.Materials[I].LoadSynchronous())Weapon->SetMaterial(I,Material);
        if(const auto* Render=Asset->GetResourceForRendering())for(int32 L=0;L<Render->LODRenderData.Num();++L)
            for(int32 S=0;S<Render->LODRenderData[L].RenderSections.Num();++S)
            {
                const int32 Material=Render->LODRenderData[L].RenderSections[S].MaterialIndex;
                const bool ParkedShell=TubeShotgunAssets::MatchesMesh(Asset->GetPathName())
                    &&Super90WeaponAssets::IsLooseShellMaterial(Asset->GetMaterials()[Material].MaterialSlotName);
                Weapon->ShowMaterialSection(Material,S,!Definition.HiddenMaterials.Contains(Material)&&!ParkedShell,L);
            }
        ASH12Eclipse::CopyFit(Definition.Source.Get(),Weapon);
        Weapon->SetComponentTickEnabled(false);WorldWeapons.Add(Weapon);
        Motion.Mesh=Weapon;Motion.FrozenPose=Weapon->GetComponentSpaceTransforms();
        if(auto* PropAsset=Definition.ReloadPropMesh.LoadSynchronous())
        {
            auto* Prop=NewObject<USkeletalMeshComponent>(GetOwner(),NAME_None,RF_Transient);
            GetOwner()->AddInstanceComponent(Prop);Prop->SetSkeletalMeshAsset(PropAsset);
            Prop->SetupAttachment(Weapon);FPSBodyEquipment::WorldVisibility(Prop);
            for(int32 M=0;M<Definition.ReloadPropMaterials.Num();++M)
                if(auto* Material=Definition.ReloadPropMaterials[M].LoadSynchronous())Prop->SetMaterial(M,Material);
            Prop->bUseAttachParentBound=true;Prop->SetLeaderPoseComponent(Weapon);
            Prop->RegisterComponent();Prop->SetVisibility(false);
            WorldReloadProps.Add(Prop);WorldEquipmentHands.Add(Prop,static_cast<uint8>(Side));Motion.ReloadProp=Prop;
        }
        Motion.NativeWeaponRoot=Asset->GetRefSkeleton().FindBoneIndex(TEXT("WPN_root"));
        if(Definition.PoseFamily!=TEXT("Bow"))MotionEquipmentIndices.Add(Weapon,Index);
        if(Definition.PoseFamily==TEXT("Bow")){BuildBow(Definition,Weapon);continue;}
        if(Index==0&&Weapons.Num()==1&&BodyAnimation&&Weapon->DoesSocketExist(TEXT("hand_l")))
        {
            FTransform LeftGrip=Weapon->GetSocketTransform(TEXT("hand_l"),RTS_Component);
            LeftGrip.SetScale3D(FVector::OneVector);
            BodyAnimation->LeftGripFromRight=HandRigOffsets[1].Inverse()*LeftGrip.GetRelativeTransform(Grip)*HandRigOffsets[0];
            BodyAnimation->bHasLeftGrip=true;
            if(Definition.PoseFamily==TEXT("Gun")||Definition.PoseFamily==TEXT("Tool")||Definition.PoseFamily==TEXT("Sword"))
            {
                FingerRigs[1].Initialize(Asset->GetRefSkeleton(),Body->GetSkeletalMeshAsset()->GetRefSkeleton(),TEXT("hand_l"),TEXT("hand_l"));
                FingerRigs[1].Transfer(Weapon->GetComponentSpaceTransforms(),BodyAnimation->EquipmentFingers);
                if(FingerRigs[1].IsValid())
                {
                    BodyAnimation->EquipmentGripHands|=2;
                    BodyAnimation->LeftGripFromRight=FingerRigs[1].Mount.Inverse()*LeftGrip.GetRelativeTransform(Grip)*FingerRigs[0].Mount;
                }
            }
        }
        for(int32 PartIndex=0;PartIndex<Definition.Parts.Num();++PartIndex)
        {
            const auto& DefinitionPart=Definition.Parts[PartIndex];
            auto* AssetPart=DefinitionPart.Mesh.LoadSynchronous();if(!AssetPart)continue;
            auto* Part=NewObject<UStaticMeshComponent>(GetOwner(),NAME_None,RF_Transient);
            GetOwner()->AddInstanceComponent(Part);Part->SetStaticMesh(AssetPart);
            Part->SetupAttachment(Weapon);
            Part->SetRelativeTransform(DefinitionPart.Socket.IsNone()?DefinitionPart.RelativeTransform
                :DefinitionPart.RelativeTransform*Weapon->GetSocketTransform(DefinitionPart.Socket,RTS_Component));
            WorldEquipmentHands.Add(Part,static_cast<uint8>(Side));
            FPSBodyEquipment::WorldVisibility(Part);
            Part->SetReceivesDecals(false);
            Part->bAffectDynamicIndirectLighting=false;
            Part->bAffectDistanceFieldLighting=false;
            const bool bHidePartFromLocalOwner=Character.IsValid()&&Character->IsLocallyControlled()&&!IsThirdPersonViewEnabled()&&!IsDeathViewActive();
            Part->bVisibleInRayTracing=!bHidePartFromLocalOwner;
            Part->ComponentTags.AddUnique(TEXT("WorldSubAttachment"));
            if(AssetPart->GetPathName()==AKMBlackFalcon::MeshPath)
                Part->ComponentTags.AddUnique(TEXT("AKM.BlackFalcon"));
            for(int32 I=0;I<DefinitionPart.Materials.Num();++I)if(auto* Material=DefinitionPart.Materials[I].LoadSynchronous())Part->SetMaterial(I,Material);
            FPSBodyRuneVisual::Apply(Part,DefinitionPart);
            Part->RegisterComponent();WorldParts.Add(Part);
            Motion.Parts.Add(Part);
            MotionEquipmentIndices.Add(Part,Index);
            if(!Character->IsLocallyControlled()&&(TacticalDeviceVariants::IsLaser(DefinitionPart.TacticalKind.ToString())
                ||DefinitionPart.TacticalKind==TEXT("flashlight")))
            {
                auto* Device=NewObject<UTacticalDeviceComponent>(GetOwner(),NAME_None,RF_Transient);
                GetOwner()->AddInstanceComponent(Device);Device->RegisterComponent();
                Device->ConfigureWorld(DefinitionPart.TacticalKind.ToString(),Weapon,Part,
                    DefinitionPart.bAuthoredEmitterAxis,Index,PartIndex,Definition.MotionSchema);
                WorldTacticalDevices.Add(Device);
            }
        }
        BuildGunPresentation(Definition,Weapon);
        if(Index==0&&Weapons.Num()==1&&BodyAnimation)BodyAnimation->RifleHold=BuildFPSBodyRifleHold(*Weapon,Definition);
    }
    for(auto& Binding:MotionBindings)
    {
        if(Binding.Mesh.IsValid())Binding.Mount=Binding.Mesh->GetRelativeTransform();
        else if(Binding.Static.IsValid())Binding.Mount=Binding.Static->GetRelativeTransform();
        for(const auto& Part:Binding.Parts)Binding.FrozenParts.Add(Part.IsValid()?Part->GetRelativeTransform():FTransform::Identity);
        if(GetNetMode()!=NM_DedicatedServer&&Binding.Definition.PoseFamily==TEXT("Gun")&&!Binding.Definition.bGunPistol)
            Binding.RifleMagazineFit.Prepare(Binding.Mesh.Get(),Binding.Parts,Binding.FrozenPose,Binding.FrozenParts,
                Binding.Definition.HiddenMaterials,Binding.IncomingFeedHighMaterials,Binding.Definition.bGunPistol);
    }
    if(BodyAnimation)BaseSupportGrip=BodyAnimation->LeftGripFromRight;
    UpdateWorldWeaponPresentation();
}

bool UFPSPlayerBodyComponent::IsWorldWeaponStowed(UPrimitiveComponent* Mesh) const
{
    if(IsWorkstationIdle())return true;
    const float Now=ServerClock();
    if(IsDeathViewActive())return true;
    if(FPSBodyPoses::Traversing(DisplayState.Motion)||Now<WorldWeaponsHiddenUntil)return true;
    const auto* Hand=WorldEquipmentHands.Find(Mesh);
    if(Hand&&(DisplayState.ConsumeHands&(1<<*Hand))&&DisplayState.bConsumeWeaponsHidden)return true;
    const bool BusyLeft=DisplayState.Action==EFPSBodyAction::DoorPush
        ||(DisplayState.Action==EFPSBodyAction::Cast&&DisplayState.Contacts.Channel!=TEXT("StaffCast"));
    const bool OffhandShield=Mesh&&Mesh->ComponentHasTag(TEXT("OffhandShield"));
    if(OffhandShield&&((DisplayState.ShieldPose==10&&DisplayState.ShieldPoseProgress>=.445f)
        ||(DisplayState.ShieldPose==11&&DisplayState.ShieldPoseProgress<.235f)))return true;
    return Hand&&*Hand==1&&(((DisplayState.bDual||DisplayState.bOffhandPistol||OffhandShield)&&BusyLeft)||Now<OffhandWeaponHiddenUntil);
}

void UFPSPlayerBodyComponent::UpdateWorldWeaponPresentation()
{
    const bool BodyVisible=!FPSPlayerBodyWorldBodyHidden();
    const bool BodyShadow=ShouldWorldBodyCastShadow();
    const auto* BodyMesh=GetBodyMesh();
    const bool bOwnerHidden=BodyMesh&&BodyMesh->bOwnerNoSee;
    const bool SkipFirstPersonSubAttachmentShadow=BodyShadow&&FPSBodyEquipment::FirstPersonShadowOptEnabled()
        &&Character.IsValid()&&Character->IsLocallyControlled()&&bOwnerHidden&&!IsThirdPersonViewEnabled()&&!IsDeathViewActive();
    const auto Apply=[&](UPrimitiveComponent* Mesh,bool bAllowShadow)
    {
        if(!Mesh)return;
        if(const auto* Index=MotionEquipmentIndices.Find(Mesh);Index&&HasMatchingMotionRig(*Index))return;
        const bool Stowed=IsWorldWeaponStowed(Mesh);
        const bool Visible=BodyVisible&&!Stowed;
        if(Mesh->IsVisible()!=Visible)Mesh->SetVisibility(Visible);
        if(Mesh->bHiddenInGame==Visible)Mesh->SetHiddenInGame(!Visible);
        if(Mesh->ComponentHasTag(ColdSteelStaffVisualFX::HolderTag))ColdSteelStaffVisualFX::MatchVisibility(Mesh);
        if(Mesh->ComponentHasTag(AstralEclipseRune::HolderTag))AstralEclipseRune::MatchVisibility(Mesh);
        // A stowed weapon must not leave a floating weapon-shaped shadow.
        FPSBodyEquipment::ApplyShadowFlags(Mesh,BodyShadow&&bAllowShadow&&!Stowed);
    };
    for(const auto& Weapon:WorldWeapons)Apply(Weapon.Get(),true);
    for(const auto& Part:WorldParts)
    {
        const bool bSubAttachment=Part&&Part->ComponentHasTag(TEXT("WorldSubAttachment"));
        const bool bBladeRuneRelief=Part&&Part->ComponentHasTag(TEXT("SwordSlot=blade_2"));
        Apply(Part.Get(),!bBladeRuneRelief&&!(SkipFirstPersonSubAttachmentShadow&&bSubAttachment));
    }
    if(auto* ML=GetOwner()?GetOwner()->FindComponentByClass<UFPSMeleeLightningComponent>():nullptr)
        ML->NotifyWorldWeaponChanged();
    if(auto* Am=GetOwner()?GetOwner()->FindComponentByClass<UA762AmethystComponent>():nullptr)
        Am->NotifyWorldWeaponChanged();
    if(auto* Solar=GetOwner()?GetOwner()->FindComponentByClass<UASH12EclipseComponent>():nullptr)
        Solar->RefreshLight();
    if(auto* Heat=GetOwner()?GetOwner()->FindComponentByClass<UQBZ191HeatComponent>():nullptr)
        Heat->RefreshArt();
    if(auto* FLRotor=GetOwner()?GetOwner()->FindComponentByClass<UAKMFireLanceRotorComponent>():nullptr)
        FLRotor->NotifyWorldWeaponChanged();
    if(auto* GS=GetOwner()?GetOwner()->FindComponentByClass<UAKMGunShieldComponent>():nullptr)
        GS->NotifyWorldWeaponChanged();
}

void UFPSPlayerBodyComponent::ClearOutfitPresentation()
{
    bInitialOutfitReady=false;
    ++OutfitLoadGeneration;OutfitLoadKey.Reset();
    if(OutfitLoad)OutfitLoad->CancelHandle();OutfitLoad.Reset();
    if(auto* Motion=GetOwner()->FindComponentByClass<UFPSBackpackMotionComponent>())Motion->Clear();
    for(auto Part:OutfitMeshes)if(Part)Part->DestroyComponent();OutfitMeshes.Reset();
    for(auto Part:OutfitStaticMeshes)if(Part)Part->DestroyComponent();OutfitStaticMeshes.Reset();
}

void UFPSPlayerBodyComponent::ApplyOutfit(const TArray<FFPSBodyOutfitSlot>& Outfit)
{
    bInitialOutfitReady=false;
    if(FPSPlayerBodyWorldBodySuppressed())
    {
        if(auto* Modular=GetOwner()->FindComponentByClass<UFPSModularOutfitComponent>())Modular->SetWorldOutfit(Outfit);
        return;
    }
    auto* Body=GetBodyMesh();if(!Body||!Configuration.IsValid())return;
    // Identical item IDs resolve to different native meshes after a body swap.
    FString RequestKey=GetBodyType().ToString()+TEXT("|")+Configuration->GetStringField(TEXT("body_mesh"))+TEXT("|");
    TSet<FSoftObjectPath> RecipePaths;
    const TSharedPtr<FJsonObject>* Recipes=nullptr;
    Configuration->TryGetObjectField(TEXT("outfits"),Recipes);
    const auto* RequestedShirtSlot=Outfit.FindByPredicate([](const FFPSBodyOutfitSlot& Item){return Item.Slot==7;});
    const FName RequestedShirt=RequestedShirtSlot?RequestedShirtSlot->Definition:NAME_None;
    for(const auto& Entry:Outfit)
    {
        RequestKey+=FString::Printf(TEXT("%d:%s;"),Entry.Slot,*Entry.Definition.ToString());
        if(Recipes)if(const auto Recipe=(*Recipes)->TryGetField(Entry.Definition.ToString()))
            FPSBodyOutfitResources::GatherOutfit(Recipe,RequestedShirt,RecipePaths);
    }
    if(OutfitLoadKey!=RequestKey)
    {
        ++OutfitLoadGeneration;OutfitLoadKey=RequestKey;
        if(OutfitLoad)OutfitLoad->CancelHandle();
        OutfitLoad.Reset();
    }
    bool Missing=false;
    for(const auto& Path:RecipePaths)if(!Path.ResolveObject()){Missing=true;break;}
    if(Missing)
    {
        if(OutfitLoad&&!OutfitLoad->HasLoadCompleted())return;
        const uint64 Generation=++OutfitLoadGeneration;
        const auto Paths=RecipePaths.Array();
        OutfitLoad=UAssetManager::GetStreamableManager().RequestAsyncLoad(Paths,
            FStreamableDelegate::CreateWeakLambda(this,[this,Generation,Outfit,Paths]()
            {
                if(Generation!=OutfitLoadGeneration||!GetOwner()||GetOwner()->IsActorBeingDestroyed())return;
                for(const auto& Path:Paths)if(!Path.ResolveObject())
                {
                    UE_LOG(LogTemp,Warning,TEXT("PlayerBody: outfit resource unavailable %s; previous assembly retained"),*Path.ToString());
                    OutfitLoad.Reset();return;
                }
                ApplyOutfit(Outfit);
            }));
        return; // Keep the complete previous assembly while the new recipe loads.
    }
#if WITH_EDITOR
    if(FPSBodyOutfitResources::HasCompilingMesh(RecipePaths))
    {
        const uint64 Retry=++OutfitLoadGeneration;
        FTimerHandle Timer;
        GetWorld()->GetTimerManager().SetTimer(Timer,FTimerDelegate::CreateWeakLambda(this,[this,Retry,Outfit]()
        {
            if(Retry==OutfitLoadGeneration&&GetOwner()&&!GetOwner()->IsActorBeingDestroyed())ApplyOutfit(Outfit);
        }),.1f,false);
        return;
    }
#endif
    ++OutfitLoadGeneration; // Invalidate stale stream completions and superseded compile retries.
    const auto LoadedOutfitAssets=MoveTemp(OutfitLoad);
    auto* Modular=GetOwner()->FindComponentByClass<UFPSModularOutfitComponent>();
    if(Modular)Modular->SetWorldOutfit(Outfit);
    const auto* HeadSlot=Outfit.FindByPredicate([](const FFPSBodyOutfitSlot& Entry){return Entry.Slot==1;});
    UpdateHeadEquipment(HeadSlot?HeadSlot->Definition:NAME_None);
    UFPSPerformanceMetricsSubsystem::CountOutfitRebuild(this);
    auto* BackpackMotion=GetOwner()->FindComponentByClass<UFPSBackpackMotionComponent>();
    if(BackpackMotion)BackpackMotion->Clear();
    for(auto Part:OutfitMeshes)if(Part)Part->DestroyComponent();OutfitMeshes.Reset();
    for(auto Part:OutfitStaticMeshes)if(Part)Part->DestroyComponent();OutfitStaticMeshes.Reset();
    for(auto It=OriginalMaterials.CreateIterator();It;++It)
    {
        auto* Mesh=It.Key().Get();if(!IsValid(Mesh)){It.RemoveCurrent();continue;}
        if(auto* Skeletal=Cast<USkeletalMeshComponent>(Mesh);Skeletal&&Skeletal->GetSkeletalMeshAsset()!=It.Value().MeshAsset)
        {It.RemoveCurrent();continue;}
        for(int32 I=0;I<It.Value().Materials.Num();++I)Mesh->SetMaterial(I,It.Value().Materials[I]);
    }
    // Body sections are controlled by the outfit; restore them before applying a new combination.
    if (auto* Driver = Cast<UFPSPlayerBodyMeshComponent>(Body)) Driver->RestoreSourceRendering();
    const auto* Render=Body->GetSkeletalMeshAsset()?Body->GetSkeletalMeshAsset()->GetResourceForRendering():nullptr;
    if(Render)for(int32 L=0;L<Render->LODRenderData.Num();++L)for(int32 S=0;S<Render->LODRenderData[L].RenderSections.Num();++S)
        Body->ShowMaterialSection(Render->LODRenderData[L].RenderSections[S].MaterialIndex,S,true,L);
    const auto Remember=[&](UMeshComponent* Mesh)
    {
        if(OriginalMaterials.Contains(Mesh))return;
        FFPSBodyOriginalMaterials Backup;
        if(auto* Skeletal=Cast<USkeletalMeshComponent>(Mesh))Backup.MeshAsset=Skeletal->GetSkeletalMeshAsset();
        for(int32 I=0;I<Mesh->GetNumMaterials();++I)Backup.Materials.Add(Mesh->GetMaterial(I));
        OriginalMaterials.Add(Mesh,MoveTemp(Backup));
    };
    for(const auto& Entry:Outfit)
    {
        const TSharedPtr<FJsonObject>* Settings=nullptr;
        if(!Recipes||!(*Recipes)->TryGetObjectField(Entry.Definition.ToString(),Settings))continue;
        const FName FittedShirt=FPSBodyOutfitResources::FittedShirt(*Settings,RequestedShirt);
        FString Path=FPSBodyOutfitResources::StringForShirt(*Settings,TEXT("world_mesh"),FittedShirt);
        bool bHasSkeletalOutfit=false;
        // 背包类装备按上衣选贴合变体：肩带与不同厚度/材质的衣服有不同的
        // 静态间隙，合并成一个资产只能在某一件衣服上合身。没有对应条目时
        // 回退到 world_mesh，旧内容不受影响。
        if(!Path.IsEmpty())if(auto* Asset=LoadObject<USkeletalMesh>(nullptr,*Path))
        {
            auto* Part=NewObject<USkeletalMeshComponent>(GetOwner(),NAME_None,RF_Transient);
            GetOwner()->AddInstanceComponent(Part);Part->SetSkeletalMeshAsset(Asset);Part->SetupAttachment(Body);
            Part->SetReceivesDecals(false);
            Part->bAffectDynamicIndirectLighting=false;Part->bAffectDistanceFieldLighting=false;
            FPSBodyEquipment::WorldVisibility(Part);Part->RegisterComponent();Part->SetLeaderPoseComponent(Body);
            Part->SetComponentTickEnabled(false);
            OutfitMeshes.Add(Part);
            bHasSkeletalOutfit=true;
            if((*Settings)->HasTypedField<EJson::Object>(TEXT("backpack_motion"))&&GetNetMode()!=NM_DedicatedServer)
            {
                if(!BackpackMotion)
                {
                    BackpackMotion=NewObject<UFPSBackpackMotionComponent>(GetOwner());
                    GetOwner()->AddInstanceComponent(BackpackMotion);BackpackMotion->RegisterComponent();
                }
                BackpackMotion->Configure(Body,Part,*Settings,FittedShirt);
                const TSharedPtr<FJsonObject>* RigidSettings=nullptr;
                if((*Settings)->TryGetObjectField(TEXT("rigid_pack"),RigidSettings))
                {
                    const FString RigidPath=FPSBodyOutfitResources::StringForShirt(*RigidSettings,TEXT("mesh"),FittedShirt);
                    if(!RigidPath.IsEmpty())
                        if(auto* RigidAsset=LoadObject<UStaticMesh>(nullptr,*RigidPath))
                        {
                            FVector Location=FPSBodyEquipment::JsonVector(*RigidSettings,TEXT("location"),FVector::ZeroVector);
                            const TSharedPtr<FJsonObject>* ByShirt=nullptr;
                            if(!FittedShirt.IsNone()&&(*RigidSettings)->TryGetObjectField(TEXT("location_by_shirt"),ByShirt))
                                Location=FPSBodyEquipment::JsonVector(*ByShirt,*FittedShirt.ToString(),Location);
                            FQuat Rotation=FQuat::Identity;
                            const TArray<TSharedPtr<FJsonValue>>* Q=nullptr;
                            if((*RigidSettings)->TryGetArrayField(TEXT("rotation_quat"),Q)&&Q->Num()==4)
                                Rotation=FQuat((*Q)[0]->AsNumber(),(*Q)[1]->AsNumber(),(*Q)[2]->AsNumber(),(*Q)[3]->AsNumber()).GetNormalized();
                            auto* Rigid=NewObject<UStaticMeshComponent>(GetOwner(),NAME_None,RF_Transient);
                            GetOwner()->AddInstanceComponent(Rigid);Rigid->SetStaticMesh(RigidAsset);
                            Rigid->SetupAttachment(Body,TEXT("spine_03"));
                            Rigid->SetReceivesDecals(false);
                            Rigid->bAffectDynamicIndirectLighting=false;Rigid->bAffectDistanceFieldLighting=false;
                            FPSBodyEquipment::WorldVisibility(Rigid);Rigid->RegisterComponent();
                            Rigid->SetComponentTickEnabled(false);
                            OutfitStaticMeshes.Add(Rigid);
                            BackpackMotion->AttachRigidBody(Rigid,FTransform(Rotation,Location));
                        }
                }
            }
        }
        FString StaticPath;
        // 刚性装备件（背包等）：静态网格直接挂骨骼，变换由 JSON 给出骨骼相对偏移。
        // A fitted skeletal backpack owns the world presentation. Keep the
        // static source for its inventory icon, without drawing a second pack.
        if(!bHasSkeletalOutfit&&(*Settings)->TryGetStringField(TEXT("world_static_mesh"),StaticPath))if(auto* Asset=LoadObject<UStaticMesh>(nullptr,*StaticPath))
        {
            auto* Part=NewObject<UStaticMeshComponent>(GetOwner(),NAME_None,RF_Transient);
            GetOwner()->AddInstanceComponent(Part);Part->SetStaticMesh(Asset);
            FString Bone=TEXT("spine_03");(*Settings)->TryGetStringField(TEXT("attach_bone"),Bone);
            Part->SetupAttachment(Body,FName(*Bone));
            const FVector L=FPSBodyEquipment::JsonVector(*Settings,TEXT("attach_location"),FVector::ZeroVector);
            const FVector R=FPSBodyEquipment::JsonVector(*Settings,TEXT("attach_rotation"),FVector::ZeroVector);
            const FVector S=FPSBodyEquipment::JsonVector(*Settings,TEXT("attach_scale"),FVector::OneVector);
            Part->SetRelativeTransform(FTransform(FRotator(R.X,R.Y,R.Z).Quaternion(),L,S));
            Part->SetReceivesDecals(false);
            Part->bAffectDynamicIndirectLighting=false;Part->bAffectDistanceFieldLighting=false;
            FPSBodyEquipment::WorldVisibility(Part);Part->RegisterComponent();
            Part->SetComponentTickEnabled(false);
            OutfitStaticMeshes.Add(Part);
        }
        const TArray<TSharedPtr<FJsonValue>>* Hidden=nullptr;
        if(Render&&(*Settings)->TryGetArrayField(TEXT("hide_body_materials"),Hidden))
            for(const auto& Value:*Hidden)for(int32 L=0;L<Render->LODRenderData.Num();++L)for(int32 S=0;S<Render->LODRenderData[L].RenderSections.Num();++S)
                if(Render->LODRenderData[L].RenderSections[S].MaterialIndex==static_cast<int32>(Value->AsNumber()))Body->ShowMaterialSection(static_cast<int32>(Value->AsNumber()),S,false,L);
        const TSharedPtr<FJsonObject>* Overrides=nullptr;
        if((*Settings)->TryGetObjectField(TEXT("body_materials"),Overrides))
        {
            Remember(Body);
            for(const auto& Pair:(*Overrides)->Values)if(auto* Material=LoadObject<UMaterialInterface>(nullptr,*Pair.Value->AsString()))Body->SetMaterial(FCString::Atoi(*Pair.Key),Material);
        }
        if((*Settings)->TryGetObjectField(TEXT("first_person_materials"),Overrides)&&Character.IsValid()&&Character->IsLocallyControlled())
        {
            TArray<USkeletalMeshComponent*> Meshes;GetOwner()->GetComponents(Meshes);
            for(auto* Mesh:Meshes)
            {
                if(Mesh==Body||WorldWeapons.Contains(Mesh)||WorldReloadProps.Contains(Mesh)||OutfitMeshes.Contains(Mesh)||!Mesh->GetSkeletalMeshAsset())continue;
                for(const auto& Pair:(*Overrides)->Values)
                {
                    const int32 Slot=Mesh->GetMaterialIndex(FName(*Pair.Key));
                    if(Slot!=INDEX_NONE)if(auto* Material=LoadObject<UMaterialInterface>(nullptr,*Pair.Value->AsString())){Remember(Mesh);Mesh->SetMaterial(Slot,Material);}
                }
            }
        }
    }
    // The committed modular outfit can still be the previous one during streaming.
    if(Modular)Modular->ReapplyWorldSourceCoverage(Body);
    bInitialOutfitReady=true;
    ApplyWorldBodyVisibility();
    if(FPSFaceCatalog::IsCustomizableHead(AppliedAppearance.HeadId))
    {
        FPSFaceCustomizationApply::ApplySkinTone(HeadMesh.Get(),Body,AppliedAppearance.Face);
        if(FirstPersonLowerBody)FPSFaceCustomizationApply::ApplySkinTone(nullptr,FirstPersonLowerBody.Get(),AppliedAppearance.Face);
        if(Modular)Modular->SetFaceSkinTone(AppliedAppearance.Face);
    }
}
