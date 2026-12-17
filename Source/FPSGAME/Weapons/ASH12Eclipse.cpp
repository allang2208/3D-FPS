#include "ASH12Eclipse.h"
#include "TacticalDeviceVariants.h"
#include "WeaponPresentationMaterials.h"
#include "../Characters/FPSModularOutfitComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Animation/MorphTarget.h"
#include "Engine/SkeletalMesh.h"
#include "Rendering/SkeletalMeshRenderData.h"

namespace ASH12Eclipse
{
bool InstalledOn(const USkinnedMeshComponent* Host)
{
    return Host && Host->GetSkinnedAsset() && Host->GetSkinnedAsset()->GetPathName()==MeshPath;
}
FString PadPath(const FString& Body,const FString& Key)
{
    if(!IsPad(Key))return FString();
    if(!IsLegend(Body) && Key==FactoryPad)return ASH12WeaponAssets::CheekRestMeshPath;
    const TCHAR* Shell=Body==Id?TEXT("EX"):Body==RoseId?TEXT("RL"):TEXT("OT");
    const TCHAR* Surface=Key==EclipsePad?TEXT("EX"):Key==RosePad?TEXT("RL"):TEXT("OT");
    const FString Piece=FString::Printf(TEXT("SM_ASH_Pad_%s_%s"),Surface,Shell);
    return FString(TEXT("/Game/Weapons/ASH12/Signature_20261217/"))+Piece+TEXT(".")+Piece;
}
bool RoseOn(const USkinnedMeshComponent* Host)
{
    return Host && Host->GetSkinnedAsset() && Host->GetSkinnedAsset()->GetPathName()==RosePath;
}
bool CustomOn(const USkinnedMeshComponent* Host)
{
    if(!Host || !Host->GetSkinnedAsset())return false;
    const FString Path=Host->GetSkinnedAsset()->GetPathName();
    return Path==MeshPath || Path==RosePath;
}
bool Matches(const USkeletalMeshComponent* Host)
{
    const auto* Mesh=Host?Host->GetSkeletalMeshAsset():nullptr;
    if(!Mesh)return false;
    const FString Path=Mesh->GetPathName();
    return Path==MeshPath || Path==FactoryMeshPath || Path==RosePath;
}
bool IsSelected(const FString& Definition,const TMap<FString,FString>& Parts)
{
    return Definition==Weapon && Parts.FindRef(Slot)==Id;
}

static bool Equipped(const FString& Key)
{
    return !Key.IsEmpty() && Key!=TEXT("false") && Key!=TEXT("none");
}

// Called on recipe changes. Do not touch the skeletal component's animation instance or its pose clock.
static bool SwitchMesh(USkeletalMeshComponent* Host,const TCHAR* Wanted)
{
    USkeletalMesh* Current=Host->GetSkeletalMeshAsset();
    // Resolve the body independently from the Eclipse-only gameplay component.
    if(Current->GetPathName()==Wanted)return true;
    USkeletalMesh* Next=LoadObject<USkeletalMesh>(nullptr,Wanted);
    if(!Next || Next->GetSkeleton()!=Current->GetSkeleton())return false;
    TMap<FName,UMaterialInterface*> Arms;
    TSet<FName> HiddenArms;
    for(int32 I=0;I<Current->GetMaterials().Num();++I)
    {
        const auto& Material=Current->GetMaterials()[I];
        if(!WeaponPresentationMaterials::IsArmSection(Material))continue;
        if(Host->OverrideMaterials.IsValidIndex(I) && Host->OverrideMaterials[I])
            Arms.Add(Material.MaterialSlotName,Host->OverrideMaterials[I]);
        if(!Host->IsMaterialSectionShown(I,0))HiddenArms.Add(Material.MaterialSlotName);
    }
    for(const UMorphTarget* Shape:Current->GetMorphTargets())
        if(Shape && (Shape->GetName().StartsWith(TEXT("EX_")) || Shape->GetName().StartsWith(TEXT("RL_"))))
            Host->SetMorphTarget(Shape->GetFName(),0.f);
    Host->EmptyOverrideMaterials();
    Host->SetSkinnedAssetAndUpdate(Next,false);
    for(int32 I=0;I<Next->GetMaterials().Num();++I)
        if(auto* Override=Arms.Find(Next->GetMaterials()[I].MaterialSlotName))Host->SetMaterial(I,*Override);
    if(const auto* Render=Next->GetResourceForRendering())
        for(int32 L=0;L<Render->LODRenderData.Num();++L)
        {
            Host->ShowAllMaterialSections(L);
            const auto& Sections=Render->LODRenderData[L].RenderSections;
            for(int32 S=0;S<Sections.Num();++S)
            {
                const int32 M=Sections[S].MaterialIndex;
                if(Next->GetMaterials().IsValidIndex(M) && HiddenArms.Contains(Next->GetMaterials()[M].MaterialSlotName))
                    Host->ShowMaterialSection(M,S,false,L);
            }
        }
    if(Host->bOnlyOwnerSee && Host->GetOwner())
        if(auto* Outfit=Host->GetOwner()->FindComponentByClass<UFPSModularOutfitComponent>())Outfit->RefreshSources(true);
    return true;
}

void Apply(USkeletalMeshComponent* Host,const TMap<FString,FString>& Parts)
{
    if(!Matches(Host))return;
    const FString Body=Parts.FindRef(Slot);
    const bool Rose=Body==RoseId;
    if(!SwitchMesh(Host,Rose?RosePath:Body==Id?MeshPath:FactoryMeshPath) || (!Rose && Body!=Id))return;
    auto* Mesh=Host->GetSkeletalMeshAsset();
    const FString Grip=Parts.FindRef(TEXT("underbarrel"));
    const FString Sight=Parts.FindRef(TEXT("optic"));
    const FString Left=Parts.FindRef(TEXT("tactical"));
    const FString Right=Parts.FindRef(TEXT("tactical_secondary"));
    const bool Cell=Parts.FindRef(TEXT("magazine"))==LongMagazine;
    const bool Spur=Equipped(Grip);
    const bool Nose=!Rose && Equipped(Parts.FindRef(TEXT("muzzle")));
    TSet<FName> Shapes;
    // Named R3 shape keys belong to the art only. Mirror only the secondary side strip.
    if(Rose)
    {
        if(Spur)Shapes.Add(Grip==TEXT("angled_foregrip")?TEXT("RL_angled"):
            Grip==TEXT("canted_foregrip")?TEXT("RL_canted"):Grip==TEXT("prism_handstop")?TEXT("RL_prism"):TEXT("RL_vertical"));
        if(Equipped(Sight))Shapes.Add(FName(*(TEXT("RL_")+(Sight==TEXT("kv_scope_4x")?FString(TEXT("prism_scope_2x")):Sight))));
        if(Equipped(Left))Shapes.Add(TacticalDeviceVariants::IsLaser(Left)?TEXT("RL_laser"):TEXT("RL_flashlight"));
        if(Equipped(Right))Shapes.Add(TacticalDeviceVariants::IsLaser(Right)?TEXT("RL_Right_laser"):TEXT("RL_Right_flashlight"));
        if(Parts.FindRef(TEXT("magazine"))==TEXT("ext_mag"))Shapes.Add(TEXT("RL_extended"));
    }
    else
    {
    // Both Solar variants share the original collar and upper socket footprint.
    if(Spur)
    {
        Shapes.Add(TEXT("EX_Spur"));
        Shapes.Add(Grip==TEXT("angled_foregrip")?TEXT("EX_angled"):
            Grip==TEXT("canted_foregrip")?TEXT("EX_canted"):
            Grip==TEXT("prism_handstop")?TEXT("EX_prism"):TEXT("EX_vertical"));
    }
    if(Equipped(Sight))
    {
        Shapes.Add(TEXT("EX_Optic"));
        if(Sight==TEXT("kv_scope_4x"))Shapes.Add(TEXT("EX_prism_scope_2x"));
        else Shapes.Add(FName(*(TEXT("EX_")+Sight)));
    }
    if(Equipped(Left))
    {
        Shapes.Add(TEXT("EX_Side"));
        Shapes.Add(TacticalDeviceVariants::IsLaser(Left)?TEXT("EX_laser"):TEXT("EX_flashlight"));
    }
    if(Equipped(Right))
    {
        Shapes.Add(TEXT("EX_Opposite"));
        Shapes.Add(TacticalDeviceVariants::IsLaser(Right)?TEXT("EX_Right_laser"):TEXT("EX_Right_flashlight"));
    }
    }
    for(const UMorphTarget* Shape:Mesh->GetMorphTargets())
        if(Shape && Shape->GetName().StartsWith(Rose?TEXT("RL_"):TEXT("EX_")))
            Host->SetMorphTarget(Shape->GetFName(),Shapes.Contains(Shape->GetFName())?1.f:0.f);
    if(const auto* Render=Mesh->GetResourceForRendering())
        for(int32 L=0;L<Render->LODRenderData.Num();++L)
        {
            const auto& Sections=Render->LODRenderData[L].RenderSections;
            for(int32 S=0;S<Sections.Num();++S)
            {
                const int32 M=Sections[S].MaterialIndex;
                if(!Mesh->GetMaterials().IsValidIndex(M))continue;
                FName Name=Mesh->GetMaterials()[M].MaterialSlotName;
                bool Show=true;
                // Each cheek option is a separate fitted component. Keep the stock itself visible.
                if(Name==TEXT("RL_CheekPad") || Name==TEXT("EX_Pad"))Show=false;
                else if(Name==TEXT("RL_FactoryStock") || Name==TEXT("RL_StockInk"))Show=true;
                else if(Name==TEXT("RL_SideL"))Show=Equipped(Left);
                else if(Name==TEXT("RL_SideR"))Show=Equipped(Right);
                else if(Name==TEXT("RL_NoseInk"))Show=!Nose;

                else if(Name==TEXT("EX_Spur"))Show=!Spur;
                else if(Name==TEXT("EX_SideL"))Show=Equipped(Left);
                else if(Name==TEXT("EX_SideR"))Show=Equipped(Right);
                else if(Name==TEXT("M_ASH12_Magazine"))Show=Rose?!IsRoseMagazine(Parts.FindRef(TEXT("magazine"))):!Cell;
                else if(Name==TEXT("M_ASH12_Magazine_Base"))Show=true;
                else if(Name==TEXT("M_ASH12_Flash_Hider"))Show=!Nose;
                else continue;
                if(Host->IsMaterialSectionShown(M,L)!=Show)Host->ShowMaterialSection(M,S,Show,L);
            }
        }
}

void CopyFit(const USkeletalMeshComponent* Source,USkinnedMeshComponent* Target)
{
    if(!Target || !CustomOn(Source) || Source->GetSkinnedAsset()!=Target->GetSkinnedAsset())return;
    // A dropped-item poseable mesh never evaluates animation curves. Publish the same
    // active curve map once for it and for the tick-disabled third-person representation.
    auto* Skel=Cast<USkeletalMeshComponent>(Target);
    const auto& Morphs=Source->GetSkeletalMeshAsset()->GetMorphTargets();
    Target->ActiveMorphTargets.Reset();
    Target->MorphTargetWeights.SetNumZeroed(Morphs.Num());
    for(int32 I=0;I<Morphs.Num();++I)
    {
        if(!Morphs[I])continue;
        const FName Name=Morphs[I]->GetFName();
        const float Weight=Source->GetMorphTarget(Name);
        if(Skel)Skel->SetMorphTarget(Name,Weight);
        Target->MorphTargetWeights[I]=Weight;
        if(Weight>0)Target->ActiveMorphTargets.Add(Morphs[I],I);
    }
    Target->MarkRenderDynamicDataDirty();
}
}
