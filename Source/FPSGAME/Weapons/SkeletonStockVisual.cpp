#include "Saiga12KAttachments.h"
#include "M24Attachments.h"
#include "HK416Attachments.h"
#include "QBZ191Obsidian.h"
#include "HK416WeaponAssets.h"
#include "HK416SilentHunter.h"
#include "HK416HeavyHydraulic.h"
#include "AR416Furniture.h"
#include "LegendaryTacticalStock.h"
#include "SniperSkeletonStock.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Super90StockAssets.h"
#include "M870FurnitureAssets.h"
#include "Super90WeaponAssets.h"
#include "LMG201Attachments.h"
#include "../FPSGAMECharacter.h"
#include "A762Attachments.h"
#include "SVDAttachments.h"
#include "PKMAttachments.h"
#include "M249Attachments.h"
#include "M16Attachments.h"
#include "AKMRedRidge.h"
#include "AKMBodyExterior.h"
#include "AKMSovietCalibration.h"
#include "M4EnergyAccelerator.h"
#include "M4FrostArcane.h"
#include "A762EMRail.h"
#include "QBZ191Attachments.h"
#include "SkeletonFamily.h"
#include "ASH12WeaponAssets.h"
#include "ASH12Eclipse.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Rendering/SkeletalMeshRenderData.h"

namespace
{
void FitRedRidgeStock(const USkeletalMeshComponent* Rifle, const FString& Variant, bool bFactoryWood, FTransform& Mount)
{
    // Existing artwork at its native mount, measured at the forward upper
    // surface which emerges from the collar, in WPN_root units (metres).
    FVector2D Upper(.087, .04933); // original wooden throat
    if (!bFactoryWood)
    {
        if (Variant == TEXT("skeleton")) Upper = FVector2D(.089, .04720);
        else if (Variant == TEXT("core_stock")) Upper = FVector2D(.093, .05474);
        else if (Variant == TEXT("qr_performance")) Upper = FVector2D(.087, .05686);
        // Both sources retain the same forward graphite/metal interface.
        else if (Variant == TEXT("tactical_telescopic") || Variant == LegendaryTacticalStock::Part)
            Upper = FVector2D(.090, .04761);
        else return;
    }
    static const FName RoofSocket(TEXT("RR_VisualStockRoof"));
    for (const USceneComponent* Child : Rifle->GetAttachChildren())
    {
        const auto* Exterior = Cast<UStaticMeshComponent>(Child);
        if (!IsValid(Exterior) || !Exterior->DoesSocketExist(RoofSocket)) continue;
        const FVector Roof = Exterior->GetRelativeTransform().TransformPosition(
            Exterior->GetSocketTransform(RoofSocket, RTS_Component).GetLocation());
        // In the UE root frame rearward is -Y. Keep the stock's lateral
        // registration, silhouette, orientation and original physical scale.
        Mount.AddToTranslation(FVector(0, Roof.Y + Upper.X, Roof.Z - Upper.Y));
        return;
    }
}

bool HasRedRidgeStockRoof(const USkeletalMeshComponent* Rifle)
{
    if (!Rifle) return false;
    static const FName RoofSocket(TEXT("RR_VisualStockRoof"));
    for (const USceneComponent* Child : Rifle->GetAttachChildren())
    {
        const auto* Exterior = Cast<UStaticMeshComponent>(Child);
        if (IsValid(Exterior) && Exterior->DoesSocketExist(RoofSocket)) return true;
    }
    return false;
}

bool IsFactoryStock(FString Name)
{
    Name.ReplaceInline(TEXT(" "),TEXT("_"));
    return Name.Contains(TEXT("Classic_Stock"))||Name.Contains(TEXT("FactoryStock"))||Name==TEXT("M_M16_Stock");
}

FTransform ASHCheekRestMount(const USkeletalMesh* Asset)
{
    const auto& Ref=Asset->GetRefSkeleton();
    auto Bone=[&](const TCHAR* Name)
    {
        FTransform T=FTransform::Identity;
        for(int32 Index=Ref.FindBoneIndex(Name);Index!=INDEX_NONE;Index=Ref.GetParentIndex(Index))
            T=T*Ref.GetRefBonePose()[Index];
        return T;
    };
    const FTransform Root=Bone(TEXT("WPN_root")), Rear=Bone(TEXT("WPN_RearSight"));
    const FVector Forward=(Bone(TEXT("WPN_FrontSight")).GetLocation()-Rear.GetLocation()).GetSafeNormal();
    const FQuat Rotation=FRotationMatrix::MakeFromXZ(Forward,Rear.GetRotation().GetAxisZ()).ToQuat();
    // Author pivot in ASH's actual rail frame; Blender lateral Y reflects in FBX.
    // All profiles are fitted in the same rail frame. The selected mesh carries its own saddle.
    const FTransform Mount(Rotation,Rear.GetLocation()+Rotation.RotateVector(FVector(-22.4f,-.02f,-6.5f)));
    return Mount.GetRelativeTransform(Root);
}
}

void AFPSGAMECharacter::SetGunsmithStock(const FString& Variant)
{
    if(M249WeaponAssets::Matches(AKMViewmodel))
    {
        StockAttachment=M249Attachments::Configure(this,AKMViewmodel,StockAttachment,Variant,bInventoryWeaponReady&&M249Attachments::IsStock(Variant));
        bSkeletonStock=StockAttachment!=nullptr;if(StockAttachment)StockMount=StockAttachment->GetRelativeTransform();
        M249Attachments::FactorySection(AKMViewmodel,TEXT("M249_Factory_Stock"),!bSkeletonStock);
        return;
    }
    const FString M24Grip=IsM24Weapon()?SniperSkeletonStock::M24GripVariant(RearGripAttachment):FString();
    const bool M24Advanced=IsM24Weapon()&&PrismHandstop&&PrismHandstop->IsVisible();
    if(SniperSkeletonStock::Supports(ActiveInventoryWeaponDefinition))
    {
        const bool bCommonSVCH=ActiveInventoryWeaponDefinition==TEXT("ue_svch") && Variant==TEXT("skeleton");
        if((bCommonSVCH || SniperSkeletonStock::IsReplacement(ActiveInventoryWeaponDefinition,Variant))&&bInventoryWeaponReady)
        {
            FString DisplayVariant=Variant;
#if WITH_EDITOR
            // Capture the existing SVCh seat, not an SVD socket or an invisible stock.
            if(bCommonSVCH && IsRunningCommandlet() && FParse::Param(FCommandLine::Get(),TEXT("SourceSeat")))
                DisplayVariant=SniperSkeletonStock::Id;
#endif
            StockAttachment=SniperSkeletonStock::Configure(this,AKMViewmodel,StockAttachment,ActiveInventoryWeaponDefinition,M24Advanced,DisplayVariant);
            bSkeletonStock=StockAttachment&&StockAttachment->IsVisible();
            if(StockAttachment)StockMount=StockAttachment->GetRelativeTransform();
            if(IsM24Weapon())
            {
                TMap<TObjectPtr<UAnimSequence>,TObjectPtr<UAnimSequence>> Unused;
                for(const FName Family:{FName(TEXT("skeleton_base")),FName(TEXT("skeleton_mag10"))})
                    if(!WeaponGripProfiles.Contains(Family))InitializeWeaponGripFamily(Family,Unused);
                if(M24Advanced)SetGunsmithHandstop(M24Attachments::AdvancedAction);
                SetGunsmithRearGrip(M24Grip);
            }
            return;
        }
        SniperSkeletonStock::FactorySections(AKMViewmodel,true);
    }
    if(IsM24Weapon())
    {
        StockAttachment=M24Attachments::Configure(this,AKMViewmodel,StockAttachment,Variant,
            bInventoryWeaponReady&&Variant==M24Attachments::CheekRest);
        bSkeletonStock=StockAttachment&&StockAttachment->IsVisible();
        if(StockAttachment)StockMount=StockAttachment->GetRelativeTransform();
        if(M24Advanced)SetGunsmithHandstop(M24Attachments::AdvancedAction);
        SetGunsmithRearGrip(M24Grip);
        return;
    }
    if (IsPistolWeapon()) return;
    if(IsSaiga12KWeapon())
    {
        StockAttachment=Saiga12KAttachments::Configure(this,AKMViewmodel,StockAttachment,Variant,bInventoryWeaponReady&&Saiga12KAttachments::SupportsStock(Variant));
        bSkeletonStock=StockAttachment&&StockAttachment->IsVisible();
        if(StockAttachment)StockMount=StockAttachment->GetRelativeTransform();
        Saiga12KAttachments::FactorySection(AKMViewmodel,TEXT("Saiga12K_Stock"),!bSkeletonStock);
        return;
    }
    if(IsM870Weapon())
    {
        auto* Stock=StockAttachment.Get();auto* Grip=RearGripAttachment.Get();
        M870FurnitureAssets::ConfigureRear(this,AKMViewmodel,Stock,Grip,Variant,bInventoryWeaponReady);
        StockAttachment=Stock;RearGripAttachment=Grip;
        bSkeletonStock=Stock&&Stock->IsVisible();if(Stock)StockMount=Stock->GetRelativeTransform();
        return;
    }
    if(ActiveInventoryWeaponDefinition==Super90WeaponAssets::Definition)
    {
        StockAttachment=Super90StockAssets::Configure(this,AKMViewmodel,StockAttachment,Variant,bInventoryWeaponReady);
        bSkeletonStock=StockAttachment&&StockAttachment->IsVisible();
        if(StockAttachment)StockMount=StockAttachment->GetRelativeTransform();
        return;
    }
    if(Variant==LegendaryTacticalStock::Part&&LegendaryTacticalStock::Supports(ActiveInventoryWeaponDefinition)&&bInventoryWeaponReady)
    {
        auto* Rifle=AKMViewmodel.Get();auto* Asset=Rifle?Rifle->GetSkeletalMeshAsset():nullptr;
        if(!Asset)return;
        bool HasFactorySection=false;
        for(const auto& Material:Asset->GetMaterials())HasFactorySection|=IsFactoryStock(Material.MaterialSlotName.ToString());
        if(!HasFactorySection){UE_LOG(LogTemp,Error,TEXT("TACTICAL_STOCK: factory section missing on %s"),*Asset->GetPathName());return;}
        const FString StockAssetPath=(HK416SilentHunter::InstalledOn(Rifle)||HK416HeavyHydraulic::InstalledOn(Rifle))
            ?FString(HK416SilentHunter::LegendaryStockMeshPath)
            :(AKMSoviet::Matches(Rifle)&&AKMRedRidge::InstalledOn(Rifle)&&AKMRedRidge::PlateFreeStockPath(Variant))
                ?FString(AKMRedRidge::PlateFreeStockPath(Variant)):LegendaryTacticalStock::MeshPath(ActiveInventoryWeaponDefinition);
        auto* FittedStockMesh=LoadObject<UStaticMesh>(nullptr,*StockAssetPath);
        if(!FittedStockMesh){UE_LOG(LogTemp,Error,TEXT("TACTICAL_STOCK: fitted mesh missing for %s"),*ActiveInventoryWeaponDefinition);return;}
        if(!StockAttachment)
        {
            StockAttachment=NewObject<UStaticMeshComponent>(this,TEXT("SkeletonStock"));
            StockAttachment->SetupAttachment(Rifle,TEXT("WPN_root"));
            StockAttachment->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            StockAttachment->SetCastShadow(false);StockAttachment->bReceivesDecals=false;
            StockAttachment->bVisibleInRayTracing=false;StockAttachment->bAffectDistanceFieldLighting=false;StockAttachment->bAffectDynamicIndirectLighting=false;
            StockAttachment->RegisterComponent();
        }
        else StockAttachment->AttachToComponent(Rifle,FAttachmentTransformRules::KeepRelativeTransform,TEXT("WPN_root"));
        if(StockAttachment->GetStaticMesh()!=FittedStockMesh)StockAttachment->EmptyOverrideMaterials();
        StockAttachment->SetStaticMesh(FittedStockMesh);
        StockAttachment->SetFirstPersonPrimitiveType(Rifle->FirstPersonPrimitiveType);
        StockAttachment->SetOnlyOwnerSee(Rifle->bOnlyOwnerSee);
        // All nine native root frames inherit 100x FBX scale. Fitting geometry
        // is already in that bone's local frame, including HK416's conversion.
        StockMount=FTransform(FQuat::Identity,FVector::ZeroVector,FVector(.01f));
        if(AKMRedRidge::InstalledOn(Rifle))
            FitRedRidgeStock(Rifle,Variant,false,StockMount);
        StockAttachment->SetRelativeTransform(StockMount);StockAttachment->SetVisibility(true);bSkeletonStock=true;
        if(const auto* Render=Asset->GetResourceForRendering())
            for(int32 L=0;L<Render->LODRenderData.Num();++L)
                for(int32 S=0;S<Render->LODRenderData[L].RenderSections.Num();++S)
                {
                    const int32 M=Render->LODRenderData[L].RenderSections[S].MaterialIndex;
                    if(Asset->GetMaterials().IsValidIndex(M)&&IsFactoryStock(Asset->GetMaterials()[M].MaterialSlotName.ToString()))Rifle->ShowMaterialSection(M,S,false,L);
                }
        return;
    }
    if (IsHK416Weapon())
    {
        const bool Enabled=bInventoryWeaponReady&&(Variant==HK416WeaponAssets::StockPart||Variant==TEXT("skeleton")||Variant==TEXT("core_stock")||Variant==TEXT("qr_performance")||Variant==TEXT("tactical_telescopic"));
        StockAttachment=HK416Attachments::Configure(this,AKMViewmodel,StockAttachment,Variant,Enabled);
        bSkeletonStock=Enabled&&StockAttachment&&StockAttachment->IsVisible();
        if(StockAttachment)StockMount=StockAttachment->GetRelativeTransform();
        HK416Attachments::FactorySections(AKMViewmodel,TEXT("FactoryStock"),!bSkeletonStock);
        return;
    }
    auto* Rifle=AKMViewmodel.Get();auto* Asset=Rifle?Rifle->GetSkeletalMeshAsset():nullptr;
    if(!Asset)return;
    const bool AKM=AKMSoviet::Matches(Rifle);
    const bool A762=A762WeaponAssets::Matches(Rifle);
    const bool SVD=SVDWeaponAssets::Matches(Rifle);
    const bool LMG201=LMG201WeaponAssets::Matches(Rifle);
    const bool PKM=PKMLowpolyWeaponAssets::Matches(Rifle);
    const bool QR=Variant==TEXT("qr_performance");
    const bool Core=Variant==TEXT("core_stock");
    const bool Falcon=AKM&&AKMBlackFalcon::InstalledOn(Rifle);
    const bool Tactical=Variant==TEXT("tactical_telescopic") || (Falcon&&AKMBlackFalcon::IsFactoryOption(Variant));
    FString ASHPadPath;
    if(bUseASH12)
    {
        const FString Shell=ASH12Eclipse::RoseOn(AKMViewmodel)?ASH12Eclipse::RoseId:
            ASH12Eclipse::InstalledOn(AKMViewmodel)?ASH12Eclipse::Id:TEXT("");
        ASHPadPath=ASH12Eclipse::PadPath(Shell,ASH12Eclipse::IsPad(Variant)?Variant:FString(ASH12Eclipse::MatchingPad(Shell)));
    }
    const bool CheekRest=!ASHPadPath.IsEmpty();
    const bool Stock416=Variant==HK416WeaponAssets::StockPart&&AR416Furniture::Supports(ActiveInventoryWeaponDefinition);
    const bool EnergyStock=Variant==M4EnergyAccelerator::StockId&&bUsingM4Infima;
    const bool Enabled=((bUseQBZ191&&(Variant==QBZ191Argent::Stock||QBZ191Obsidian::IsStock(Variant)))||Stock416||EnergyStock||CheekRest||(!bUseASH12&&(Variant==TEXT("skeleton")||QR||Core||Tactical)&&(bUsingM4Infima||AKM||bUseQBZ191||A762||PKM||SVD||LMG201)))&&bInventoryWeaponReady;
    const bool RedRidge=AKM&&bInventoryWeaponReady&&AKMRedRidge::InstalledOn(Rifle);
    const bool ShiftFactoryWood=RedRidge&&!Enabled&&HasRedRidgeStockRoof(Rifle);
    const bool ReplaceFactory=(Enabled&&!CheekRest)||ShiftFactoryWood;
    bool HasSection=false;
    for(const auto& Material:Asset->GetMaterials())HasSection|=IsFactoryStock(Material.MaterialSlotName.ToString());
    if(ReplaceFactory&&!HasSection){UE_LOG(LogTemp,Error,TEXT("SKELETON_STOCK: factory stock section missing on %s"),*Asset->GetPathName());return;}
    if(Enabled||ShiftFactoryWood)
    {
        const TCHAR* StockPath=AKM?TEXT("/Game/Weapons/ReferenceStock5080/AKM/SM_SkeletonStock.SM_SkeletonStock"):TEXT("/Game/Weapons/ReferenceStock5080/SM_SkeletonStock.SM_SkeletonStock");
        if(QR)
            StockPath=AKM?TEXT("/Game/Weapons/QRPerformanceStock/Meshy20260913/AKM/SM_PerformanceStock.SM_PerformanceStock"):TEXT("/Game/Weapons/QRPerformanceStock/Meshy20260913/M4/SM_PerformanceStock.SM_PerformanceStock");
        else if(Core)
            StockPath=AKM?TEXT("/Game/Weapons/CoreStock20260914/Meshy0914005605/AKM/SM_CoreStock.SM_CoreStock"):TEXT("/Game/Weapons/CoreStock20260914/Meshy0914005605/M4/SM_CoreStock.SM_CoreStock");
        else if(Tactical)
            StockPath=AKM?AKMBlackFalcon::StockPath:TEXT("/Game/Weapons/TacticalTelescopicStock20260914/M4/SM_TacticalTelescopicStock.SM_TacticalTelescopicStock");
        if(RedRidge&&!ShiftFactoryWood)
        {
            if(const TCHAR* PlateFree=AKMRedRidge::PlateFreeStockPath(Variant))StockPath=PlateFree;
        }
        if(ShiftFactoryWood)StockPath=AKMRedRidge::FactoryStockPath;
        FString FramePath;
        if(Variant==TEXT("skeleton")&&!bUseQBZ191)
        {
            FString Skin;
            if(RedRidge)Skin=TEXT("iron_sturgeon_red_ridge");
            else if(Falcon)Skin=TEXT("black_falcon_chassis");
            else if(A762 && A762EMRail::InstalledOn(Rifle))Skin=TEXT("a762_em_rail_system");
            else if(bUsingM4Infima && M4EnergyAccelerator::InstalledOn(Rifle))Skin=TEXT("m4a1_energy_accelerator_system");
            else if(bUsingM4Infima && M4FrostArcane::InstalledOn(Rifle))Skin=TEXT("m4a1_frost_arcane_system");
            FramePath=SkeletonFamily::Path(ActiveInventoryWeaponDefinition,Skin);
        }
        auto* StockMesh=LoadObject<UStaticMesh>(nullptr,!FramePath.IsEmpty()?*FramePath:EnergyStock?M4EnergyAccelerator::StockMeshPath:Stock416?*AR416Furniture::MeshPath(ActiveInventoryWeaponDefinition,Variant):LMG201?*LMG201Attachments::MeshPath(Variant):SVD?*SVDAttachments::MeshPath(Variant):PKM?*PKMAttachments::MeshPath(Variant):A762?*A762Attachments::MeshPath(Variant):bUseM16?*M16Attachments::MeshPath(Variant):CheekRest?*ASHPadPath:(bUseQBZ191?*QBZ191Attachments::MeshPath(Variant):StockPath));
        if(!StockMesh){UE_LOG(LogTemp,Error,TEXT("SKELETON_STOCK: mesh missing"));return;}
        if(!StockAttachment)
        {
        StockAttachment=NewObject<UStaticMeshComponent>(this,TEXT("SkeletonStock"));
        StockAttachment->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        StockAttachment->SetCastShadow(false);StockAttachment->bReceivesDecals=false;
        StockAttachment->bVisibleInRayTracing=false;
        StockAttachment->bAffectDistanceFieldLighting=false;
        StockAttachment->bAffectDynamicIndirectLighting=false;
        StockAttachment->SetCanEverAffectNavigation(false);
        StockAttachment->SetupAttachment(Rifle,TEXT("WPN_root"));StockAttachment->RegisterComponent();
        }
        // Replace the mesh when changing options on an existing workbench/icon rig.
        if(StockAttachment->GetStaticMesh()!=StockMesh)StockAttachment->EmptyOverrideMaterials();
        StockAttachment->SetStaticMesh(StockMesh);
        // Author frame: +X toward buttpad. FBX reflects Blender Y; root inherits 100x scale.
        // Each receiver was measured in root space; the shared stock keeps physical size.
        StockMount=(Stock416||EnergyStock||bUseM16||bUseQBZ191||A762||PKM||SVD||LMG201)?FTransform(FQuat::Identity,FVector::ZeroVector,FVector(.01f)):
            FTransform(FQuat(FVector::UpVector,-PI*.5f),AKM?FVector(.0008f,-.083f,.035f):FVector(0,-.0385f,.0725f),FVector(.01f));
        if(EnergyStock || CheekRest || !FramePath.IsEmpty())
        {
            StockAttachment->AttachToComponent(Rifle,FAttachmentTransformRules::KeepRelativeTransform,TEXT("WPN_root"));
            StockAttachment->SetFirstPersonPrimitiveType(Rifle->FirstPersonPrimitiveType);
            StockAttachment->SetOnlyOwnerSee(Rifle->bOnlyOwnerSee);
            StockAttachment->SetOwnerNoSee(Rifle->bOwnerNoSee);
        }
        if(CheekRest)StockMount=ASHCheekRestMount(Asset);
        if(RedRidge||Falcon)
        {
            StockAttachment->AttachToComponent(Rifle,FAttachmentTransformRules::KeepRelativeTransform,TEXT("WPN_root"));
            StockAttachment->SetFirstPersonPrimitiveType(Rifle->FirstPersonPrimitiveType);
            StockAttachment->SetOnlyOwnerSee(Rifle->bOnlyOwnerSee);
            StockAttachment->SetOwnerNoSee(Rifle->bOwnerNoSee);
            if(ShiftFactoryWood)StockMount=FTransform(FQuat::Identity,FVector::ZeroVector,FVector(.01f));
            if(RedRidge)FitRedRidgeStock(Rifle,Variant,ShiftFactoryWood,StockMount);
        }
        StockAttachment->SetRelativeTransform(StockMount);
    }
    bSkeletonStock=Enabled;if(StockAttachment){StockAttachment->SetVisibility(Enabled||ShiftFactoryWood);if(AKM&&!(Enabled||ShiftFactoryWood))StockAttachment->SetStaticMesh(nullptr);}
    if(const auto* Render=Asset->GetResourceForRendering())
        for(int32 L=0;L<Render->LODRenderData.Num();++L)
            for(int32 S=0;S<Render->LODRenderData[L].RenderSections.Num();++S)
            {
                const int32 M=Render->LODRenderData[L].RenderSections[S].MaterialIndex;
                if(Asset->GetMaterials().IsValidIndex(M)&&IsFactoryStock(Asset->GetMaterials()[M].MaterialSlotName.ToString()))Rifle->ShowMaterialSection(M,S,!ReplaceFactory,L);
            }
}
bool AFPSGAMECharacter::HasSkeletonStock() const {return bSkeletonStock&&StockAttachment&&StockAttachment->IsVisible();}
bool AFPSGAMECharacter::ValidateStockAttachment() const
{
    auto* Rifle=AKMViewmodel.Get();const auto* Asset=Rifle?Rifle->GetSkeletalMeshAsset():nullptr;if(!Asset)return false;
    const bool VisibleStock=HasSkeletonStock()||(StockAttachment&&StockAttachment->IsVisible()
        &&StockAttachment->GetStaticMesh()&&StockAttachment->GetStaticMesh()->GetPathName()==AKMRedRidge::FactoryStockPath);
    if(ASH12Eclipse::Matches(Rifle))
    {
        // A cheek pad adds to the original stock. The old integrated pads must stay hidden.
        for(int32 M=0;M<Asset->GetMaterials().Num();++M)
        {
            const FName Name=Asset->GetMaterials()[M].MaterialSlotName;
            if((Name==TEXT("EX_Pad") || Name==TEXT("RL_CheekPad")) && Rifle->IsMaterialSectionShown(M,0))return false;
            if(Name==TEXT("RL_FactoryStock") && !Rifle->IsMaterialSectionShown(M,0))return false;
        }
        if(!VisibleStock)return !ASH12Eclipse::CustomOn(Rifle) && !bSkeletonStock;
        if(!StockAttachment->GetStaticMesh() || StockAttachment->GetAttachParent()!=Rifle ||
            StockAttachment->GetAttachSocketName()!=TEXT("WPN_root"))return false;
        const FString Body=ASH12Eclipse::RoseOn(Rifle)?ASH12Eclipse::RoseId:ASH12Eclipse::InstalledOn(Rifle)?ASH12Eclipse::Id:TEXT("");
        const FString Path=StockAttachment->GetStaticMesh()->GetPathName();
        if(Path!=ASH12Eclipse::PadPath(Body,ASH12Eclipse::FactoryPad) &&
            Path!=ASH12Eclipse::PadPath(Body,ASH12Eclipse::EclipsePad) &&
            Path!=ASH12Eclipse::PadPath(Body,ASH12Eclipse::RosePad))return false;
        return StockAttachment->GetRelativeTransform().Equals(ASHCheekRestMount(Asset),.0001f);
    }
    bool Found=false;
    for(int32 M=0;M<Asset->GetMaterials().Num();++M)if(IsFactoryStock(Asset->GetMaterials()[M].MaterialSlotName.ToString()))
    {Found=true;if(Rifle->IsMaterialSectionShown(M,0)==VisibleStock)return false;}
    if(!Found)return false;
    if(!VisibleStock)return !bSkeletonStock&&(!StockAttachment||!StockAttachment->IsVisible());
    if(StockAttachment->GetAttachSocketName()!=TEXT("WPN_root"))return false;
    const FTransform Expected=StockMount*Rifle->GetSocketTransform(TEXT("WPN_root"));
    return StockAttachment->GetComponentLocation().Equals(Expected.GetLocation(),.025f)
        &&StockAttachment->GetComponentQuat().AngularDistance(Expected.GetRotation())<.002f
        &&StockAttachment->GetComponentScale().Equals(FVector::OneVector,.005f);
}
