#include "FPSModularOutfitComponent.h"
#include "../Monsters/PavelOutfit.h"
#include "FPSBodyOutfitResources.h"
#include "FPSFaceCustomizationApply.h"
#include "FPSPlayerBodyComponent.h"
#include "FPSPlayerBodyMeshComponent.h"
#include "FPSOutfitSecondaryMotion.h"
#include "FPSBlueMageCuff.h"
#include "FPSOwnerRobeDrape.h"
#include "FPSQuiverMotion.h"
#include "Engine/StaticMesh.h"
#include "FPSOutfitRobeCloth.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/GameInstance.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/SkinnedAssetCommon.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInterface.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace FPSModularOutfit
{
// Only explicitly authored first-person profiles participate in bare-arm rollout.
TAutoConsoleVariable<int32> CVarBareArmsCandidate(
    TEXT("fps.Outfit.BareArmsCandidate"),0,
    TEXT("1: registered realistic bare arms with modular shirt/gloves unequipped. 0: original source arms."),ECVF_Default);
FString PresentationKey(USkeletalMeshComponent* Source,FName Shirt,FName Gloves,bool bCandidate,FName Pants=NAME_None,FName Shoes=NAME_None,FName Belt=NAME_None)
{
    return Source->GetSkeletalMeshAsset()->GetPathName()+TEXT("|")+Shirt.ToString()+TEXT("|")+Gloves.ToString()
        +(bCandidate?TEXT("|BareArms"):TEXT("|Default"))+TEXT("|")+Pants.ToString()+TEXT("|")+Shoes.ToString()+TEXT("|")+Belt.ToString()
        +(Source->ComponentHasTag(TEXT("SharedOwnerBody"))?TEXT("|SharedOwnerBody"):TEXT(""));
}
TSharedPtr<FJsonObject> Object(const TSharedPtr<FJsonObject>& Parent,const FString& Key)
{
    const TSharedPtr<FJsonObject>* Value=nullptr;
    return Parent&&Parent->TryGetObjectField(Key,Value)?*Value:nullptr;
}
FString String(const TSharedPtr<FJsonObject>& Parent,const TCHAR* Key)
{FString Value;if(Parent)Parent->TryGetStringField(Key,Value);return Value;}
bool Flag(const TSharedPtr<FJsonObject>& Parent,const TCHAR* Key)
{bool Value=false;if(Parent)Parent->TryGetBoolField(Key,Value);return Value;}
// The destination body has no failed presentation keys yet. Use the same
// selection for its warmup and for a fresh request on the live body.
static int32 RequestedRobeCuff(const FFPSRobeCuffStyle* Cut,const TSharedPtr<FJsonObject>& Shirt)
{
    if(!Cut||!Shirt||Shirt->HasField(TEXT("first_person_materials"))
        ||String(Shirt,TEXT("first_person_mode"))==TEXT("body_only")
        ||String(Shirt,TEXT("secondary_motion"))!=TEXT("robe_shared_sway_v1"))return 0;
    return Cut->RequestedVersion();
}

// Resolve the mesh and its three replacement layers together. R1 uses the
// original sleeve, while R2/R3 and the other two robes use a tailored mesh.
static bool ResolveRobeSleeve(const FFPSRobeCuffStyle* Cut,int32 Version,
    FString& MeshPath,TArray<FString>& Materials)
{
    if(!Cut||!Version||MeshPath.IsEmpty())return false;
    if(Version>=2)
    {
        FString Tailored=FFPSBlueMageCuff::TailoredPath(MeshPath,Cut);
        if(Tailored==MeshPath)return false;
        MeshPath=MoveTemp(Tailored);
    }
    FFPSBlueMageCuff::AddMaterials(Materials,Version,Cut);
    return true;
}

// Keep the same key while retaining a pending async handle and committing it.
static int32 SelectRobeCuff(FString& Key,bool bHasLegs,FName ShirtId,
    const TSharedPtr<FJsonObject>& Config,const TSet<FString>& Failed)
{
    if(bHasLegs)return 0;
    const auto* Cut=FFPSRobeCuffStyle::Find(ShirtId);
    if(!Cut)return 0;
    const int32 Version=RequestedRobeCuff(Cut,Object(Object(Config,TEXT("items")),ShirtId.ToString()));
    if(!Version)return 0;
    if(ShirtId!=FFPSRobeCuffStyle::Blue().Item)
    {
        FString Variant=Key+TEXT("|SoftRobeViewR1");
        if(Failed.Contains(Variant))return 0;
        Key=MoveTemp(Variant);
        return Version;
    }
    // R3 reuses the tailored R2 mesh. Missing R3 materials can still
    // keep the repaired wrist by loading R2 through the same async path.
    for(int32 V=Version;V>=(Version>=2?2:1);--V)
    {
        FString Variant=Key+FString::Printf(TEXT("|BlueCuffR%d"),V);
        if(Failed.Contains(Variant))continue;
        Key=MoveTemp(Variant);
        return V;
    }
    return 0;
}
TArray<int32> Numbers(const TSharedPtr<FJsonObject>& Parent,const TCHAR* Key)
{
    TArray<int32> Result;const TArray<TSharedPtr<FJsonValue>>* Values=nullptr;
    if(Parent&&Parent->TryGetArrayField(Key,Values))for(const auto& V:*Values)Result.Add(static_cast<int32>(V->AsNumber()));
    return Result;
}
void Section(USkeletalMeshComponent* Mesh,int32 Material,int32 LOD,bool bShow)
{
    const auto* Data=Mesh&&Mesh->GetSkeletalMeshAsset()?Mesh->GetSkeletalMeshAsset()->GetResourceForRendering():nullptr;
    if(!Data||!Data->LODRenderData.IsValidIndex(LOD))return;
    const auto& Sections=Data->LODRenderData[LOD].RenderSections;
    for(int32 S=0;S<Sections.Num();++S)if(Sections[S].MaterialIndex==Material)
        Mesh->ShowMaterialSection(Material,S,bShow,LOD);
}
// Called after the underlying outfit establishes its own visibility, so releasing
// this overlay later restores only sections that outfit actually exposed.
void CaptureSourceCoverage(FFPSOutfitPresentation& P,USkeletalMeshComponent* Source)
{
    P.PreviouslyVisible.Reset();
    const auto* Asset=Source->GetSkeletalMeshAsset();
    const auto* Data=Asset?Asset->GetResourceForRendering():nullptr;
    if(!Data)return;
    P.PreviouslyVisible.SetNum(Data->LODRenderData.Num());
    for(int32 L=0;L<P.PreviouslyVisible.Num();++L)
        for(int32 M:P.HiddenMaterials)
            if(Source->IsMaterialSectionShown(M,L))
            {
                P.PreviouslyVisible[L].Add(M);
                Section(Source,M,L,false);
            }
    if(auto* Body=Cast<UFPSPlayerBodyMeshComponent>(Source))Body->UpdateModularRenderOwnership();
}
}

UFPSModularOutfitComponent::UFPSModularOutfitComponent()
{
    PrimaryComponentTick.bCanEverTick=true;
    PrimaryComponentTick.TickGroup=TG_PostUpdateWork;
}
void UFPSModularOutfitComponent::BeginPlay()
{
    Super::BeginPlay();
    if(GetNetMode()==NM_DedicatedServer||!GetWorld()->IsGameWorld())
    {SetComponentTickEnabled(false);return;}
    static TWeakPtr<FJsonObject> SharedConfiguration;
    Configuration=SharedConfiguration.Pin();
    if(!Configuration)
    {
        FString Json;
        if(FFileHelper::LoadFileToString(Json,*(FPaths::ProjectContentDir()/TEXT("ColdSteelData/modular_outfits.json"))))
            FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Json),Configuration);
        SharedConfiguration=Configuration;
    }
    if(!Configuration){SetComponentTickEnabled(false);return;}
    BaseConfiguration=Configuration;
    BodyConfigurations.Add(TEXT("jason"),BaseConfiguration);
    if(const auto Variants=FPSModularOutfit::Object(BaseConfiguration,TEXT("body_variants")))
        for(const auto& Entry:Variants->Values)
        {
            const TSharedPtr<FJsonObject>* Value=nullptr;
            if(Entry.Value->TryGetObject(Value))BodyConfigurations.Add(FName(*Entry.Key),*Value);
        }
    AddTickPrerequisiteActor(GetOwner());
    if(auto* Body=GetOwner()->FindComponentByClass<UFPSPlayerBodyComponent>())
    {AddTickPrerequisiteComponent(Body);SetBodyType(Body->GetBodyType());}
    RefreshInventory();
}
void UFPSModularOutfitComponent::RefreshInventory()
{
    const auto* Pawn=Cast<APawn>(GetOwner());
    if(ExternalWorldBody||!Pawn||!Pawn->IsLocallyControlled()||!GetWorld()->GetGameInstance())return;
    auto* Model=GetWorld()->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();if(!Model)return;
    if(!InventoryChanged.IsValid())
        InventoryChanged=Model->OnChanged.AddUObject(this,&UFPSModularOutfitComponent::RefreshInventory);
    TMap<int32,FName> Next;
    for(const auto& Item:Model->Items())if(Item.Place==1&&(Item.Cell==3||Item.Cell==7||Item.Cell==10||Item.Cell==13||Item.Cell==15))Next.Add(Item.Cell,FName(*Item.Definition));
    if(Next.OrderIndependentCompareEqual(Equipped))return;
    Equipped=MoveTemp(Next);FailedLoads.Reset();bWorldPresentationReady=false;bDirty=true;DiscoverCountdown=0.f;
}
void UFPSModularOutfitComponent::RefreshSources(bool bDiscoverNow)
{
    FailedLoads.Reset();bDirty=true;DiscoverCountdown=0.f;
    if(bDiscoverNow&&Configuration&&!bEnding){bDirty=false;DiscoverCountdown=.1f;DiscoverSources();}
}
void UFPSModularOutfitComponent::SetFaceSkinTone(const FFPSFaceCustomization& InFace)
{
    FFPSFaceCustomization Next=InFace;
    Next.Sanitize();
    AppliedFaceSkinTone=Next;
    for(const FFPSOutfitPresentation& Presentation:Presentations)
    {
        for(const TObjectPtr<USkeletalMeshComponent>& Part:Presentation.Parts)
        {
            if(IsValid(Part))
            {
                FPSFaceCustomizationApply::ApplySkinTone(nullptr,Part.Get(),AppliedFaceSkinTone);
            }
        }
    }
}
bool UFPSModularOutfitComponent::IsSteelGauntletEquipped() const
{
    static const FName SteelGauntlets(TEXT("ue_steel_gauntlets"));
    return Equipped.FindRef(3)==SteelGauntlets;
}
bool UFPSModularOutfitComponent::IsChainmailEquipped() const
{
    static const FName Chainmail(TEXT("ue_chainmail_shirt"));
    return Equipped.FindRef(7)==Chainmail;
}
void UFPSModularOutfitComponent::SetWorldOutfit(const TArray<FFPSBodyOutfitSlot>& Outfit)
{
    const auto* Pawn=Cast<APawn>(GetOwner());
    if(!ExternalWorldBody&&Pawn&&Pawn->IsLocallyControlled()){RefreshInventory();return;}
    TMap<int32,FName> Next;
    for(const auto& Item:Outfit)if(Item.Slot==3||Item.Slot==7||Item.Slot==10||Item.Slot==13||Item.Slot==15)Next.Add(Item.Slot,Item.Definition);
    if(!Next.OrderIndependentCompareEqual(Equipped)){Equipped=MoveTemp(Next);bWorldPresentationReady=false;bDirty=true;DiscoverCountdown=0.f;}
}
void UFPSModularOutfitComponent::ReleasePresentation(FFPSOutfitPresentation& P)
{
    if (auto* Body = Cast<UFPSPlayerBodyMeshComponent>(P.Source.Get())) Body->RestoreSourceRendering();
    if(P.RobeHem)if(auto* Robe=P.RobeHem->Garment.Get())
    {
        PrimaryComponentTick.RemovePrerequisite(Robe,Robe->PrimaryComponentTick);
        PrimaryComponentTick.RemovePrerequisite(Robe,Robe->ClothTickFunction);
        PrimaryComponentTick.RemovePrerequisite(Robe,Robe->ClothEndTickFunction);
    }
    if(P.SecondaryMotion)
    {
        if(auto* Source=P.Source.Get())RemoveTickPrerequisiteComponent(Source);
        P.SecondaryMotion.Reset();
    }
    if(auto* Source=P.Source.Get();Source&&Source->GetSkeletalMeshAsset()==P.SourceAsset)
        for(int32 L=0;L<P.PreviouslyVisible.Num();++L)
            for(const int32 Material:P.PreviouslyVisible[L])FPSModularOutfit::Section(Source,Material,L,true);
    P.QuiverMotion.Reset();
    for(auto Part:P.Parts)if(IsValid(Part))Part->DestroyComponent();
    P.StairSections.Reset();
    P.RobeHem.Reset();
    P.Parts.Reset();P.Key.Reset();P.SourceAsset=nullptr;
}
void UFPSModularOutfitComponent::EndPlay(const EEndPlayReason::Type Reason)
{
    bEnding=true;
    if(GetWorld()&&GetWorld()->GetGameInstance())if(auto* Model=GetWorld()->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>())
        Model->OnChanged.Remove(InventoryChanged);
    for(auto& Load:PendingLoads)if(Load.Value)Load.Value->CancelHandle();
    PendingLoads.Reset();
    for(auto& P:Presentations)ReleasePresentation(P);
    Presentations.Reset();Super::EndPlay(Reason);
}
void UFPSModularOutfitComponent::FollowVisibility(FFPSOutfitPresentation& P)
{
    auto* Source=P.Source.Get();if(!Source)return;
    const bool bVisible=Source->IsVisible()&&!Source->bHiddenInGame&&Source->GetSkeletalMeshAsset()==P.SourceAsset;
    const int32 SourceForcedLOD=P.bWorld?Source->GetForcedLOD():0;
    const bool bSourceRT=P.bWorld&&Source->bVisibleInRayTracing;
    for(auto Part:P.Parts)if(Part)
    {
        if(Part->IsVisible()!=bVisible)Part->SetVisibility(bVisible,false);
        if(Part->bHiddenInGame==bVisible)Part->SetHiddenInGame(!bVisible,false);
        if(Part->bOwnerNoSee!=Source->bOwnerNoSee)Part->SetOwnerNoSee(Source->bOwnerNoSee);
        if(Part->bOnlyOwnerSee!=Source->bOnlyOwnerSee)Part->SetOnlyOwnerSee(Source->bOnlyOwnerSee);
        const bool bCast=bVisible&&Source->CastShadow;
        const bool bCastHidden=bCast&&Source->bCastHiddenShadow;
        if(Part->CastShadow!=bCast)Part->SetCastShadow(bCast);
        if(Part->bCastHiddenShadow!=bCastHidden)Part->SetCastHiddenShadow(bCastHidden);
        if(Part->FirstPersonPrimitiveType!=Source->FirstPersonPrimitiveType)Part->SetFirstPersonPrimitiveType(Source->FirstPersonPrimitiveType);
        // Mirror BodyMesh's HWRT visibility (off in 1P when 3P body is hidden) so high-poly 3P outfit parts
        // never rebuild dynamic HWRT BLAS every frame while invisible in 1P; stays off on 1P viewmodels/lower-body.
        // The belt alone can exceed 290k triangles. Keep its normal shadow but skip the animated BLAS.
        const bool IsBelt=P.Parts.IsValidIndex(P.BeltPartIndex)&&P.Parts[P.BeltPartIndex]==Part;
        const bool PartRT=bSourceRT&&!IsBelt;
        if(Part->bVisibleInRayTracing!=PartRT)Part->SetVisibleInRayTracing(PartRT);
        // Follow BodyMesh's 1P hidden-shadow LOD2 override so invisible 1P shadow casters drop from LOD0 to LOD2.
        if(P.bWorld&&!(Part->ComponentHasTag(TEXT("OutfitRobeDrape"))&&!Part->IsClothingSimulationSuspended()))
        {
            const int32 DesiredLOD=SourceForcedLOD>0?FMath::Min(SourceForcedLOD,FMath::Max(1,Part->GetNumLODs())):0;
            if(Part->GetForcedLOD()!=DesiredLOD)Part->SetForcedLOD(DesiredLOD);
        }
    }
}
void UFPSModularOutfitComponent::RefreshWorldVisibility()
{
    for(auto& P:Presentations)if(P.bWorld)FollowVisibility(P);
}
void UFPSModularOutfitComponent::ReapplyWorldSourceCoverage(USkeletalMeshComponent* Source)
{
    for(auto& P:Presentations)
        if(P.bWorld&&P.Source.Get()==Source&&P.SourceAsset==Source->GetSkeletalMeshAsset())
        {
            FPSModularOutfit::CaptureSourceCoverage(P,Source);
            return;
        }
}
void UFPSModularOutfitComponent::RefreshVisibilityForSource(const USkeletalMeshComponent* Source)
{
    if(!Source)return;
    for(auto& P:Presentations)if(P.Source.Get()==Source)FollowVisibility(P);
}
void UFPSModularOutfitComponent::TickComponent(float Delta,ELevelTick Type,FActorComponentTickFunction* Tick)
{
    Super::TickComponent(Delta,Type,Tick);
    DiscoverCountdown-=Delta;
    if(bDirty||DiscoverCountdown<=0.f)
    {
        bDirty=false;DiscoverCountdown=.1f;DiscoverSources();
        // The parent bound is character-sized. Limit only the small waist accessory on distant bodies.
        const auto* World=GetWorld();
        if(World&&!World->ViewLocationsRenderedLastFrame.IsEmpty())
        for(auto& P:Presentations)
        {
            if(!P.bWorld||!P.Parts.IsValidIndex(P.BeltPartIndex))continue;
            auto* BeltPart=P.Parts[P.BeltPartIndex].Get();
            if(!IsValid(BeltPart))continue;
            double D2=TNumericLimits<double>::Max();
            for(const auto& Eye:World->ViewLocationsRenderedLastFrame)
                D2=FMath::Min(D2,FVector::DistSquared(Eye,BeltPart->GetComponentLocation()));
            const double Far=P.BeltDistanceLOD==2?1250.:1450.;
            const double Mid=P.BeltDistanceLOD>0?520.:620.;
            const int32 Floor=FMath::Min(FMath::Max(0,BeltPart->GetNumLODs()-1),D2>Far*Far?2:D2>Mid*Mid?1:0);
            if(Floor!=P.BeltDistanceLOD){BeltPart->OverrideMinLOD(Floor);P.BeltDistanceLOD=Floor;}
        }
    }
    UpdateRobeStairVisibility();
    // Visibility changes (scope, casting, dual hand and third-person camera) are
    // followed every frame, without rebuilding meshes or parsing inventory JSON.
    for(auto& P:Presentations)
    {
        FollowVisibility(P);
        if(P.QuiverMotion)P.QuiverMotion->Tick(Delta);
        // UpdatePresentation initializes cloth only on the shirt following the base skin.
        if(P.Parts.IsValidIndex(1))FPSOutfitRobeCloth::Update(P.Parts[1],Delta);
        if(P.RobeHem)
        {
            P.RobeHem->Update(bHideRobeCalves,Delta);
            if(P.RobeHem->OwnerDetail)P.RobeHem->OwnerDetail->Update(*P.RobeHem,Delta);
        }
        for(auto& Sections:P.StairSections)
        {
            Sections.Apply(bHideRobeCalves);
            if(P.RobeHem)Sections.Conform(*P.RobeHem);
        }
        if(P.SecondaryMotion)P.SecondaryMotion->Tick(Delta);
    }
}
void UFPSModularOutfitComponent::ResetBodyPresentation()
{
    bWorldPresentationReady=false;
    for(auto& Load:PendingLoads)if(Load.Value)Load.Value->CancelHandle();
    PendingLoads.Reset();FailedLoads.Reset();
    for(auto& Presentation:Presentations)ReleasePresentation(Presentation);
    Presentations.Reset();bDirty=true;DiscoverCountdown=0.f;
}

void UFPSModularOutfitComponent::SetBodyType(FName BodyId)
{
    const auto* Next=BodyConfigurations.Find(BodyId);
    if(!Next||Configuration==*Next)return;
    ResetBodyPresentation();Configuration=*Next;
}

void UFPSModularOutfitComponent::CollectBodyAssets(FName BodyId,const FString& BodyMesh,TArray<FSoftObjectPath>& Out,
    TArray<FSoftObjectPath>& ViewWarmup) const
{
    using namespace FPSModularOutfit;
    const auto* Target=BodyConfigurations.Find(BodyId);if(!Target)return;
    const auto Profiles=Object(*Target,TEXT("profiles"));if(!Profiles)return;
    const auto Items=Object(*Target,TEXT("items"));
    const auto Shirt=Object(Items,Equipped.FindRef(7).ToString());
    const auto Pants=Object(Items,Equipped.FindRef(15).ToString());
    const auto Shoes=Object(Items,Equipped.FindRef(13).ToString());
    const auto Gloves=Object(Items,Equipped.FindRef(3).ToString());
    TSet<FString> Rigs,SelectedPants,SelectedInnerSources;
    const auto* Pawn=Cast<APawn>(GetOwner());
    const bool bIncludeOwnerRigs=!ExternalWorldBody&&Pawn&&Pawn->IsLocallyControlled();
    const auto ShirtRigs=Object(Shirt,TEXT("rig_meshes"));
    const FString BodyRig=String(Object(Profiles,BodyMesh),TEXT("rig_profile"));
    const bool bRestoreArms=String(Gloves,TEXT("first_person_mode"))==TEXT("source_arms");
    const auto* Cut=bIncludeOwnerRigs&&!bRestoreArms?FFPSRobeCuffStyle::Find(Equipped.FindRef(7)):nullptr;
    const int32 Version=RequestedRobeCuff(Cut,Shirt);
    TSet<FString> ViewRigs;
    if(bIncludeOwnerRigs&&!BodyRig.IsEmpty()&&!String(Object(Shirt,TEXT("owner_body_meshes")),*BodyRig).IsEmpty())
    {
        // SetBodyType clears failures. Never use a previous body's failed
        // owner key to suppress the new body's optional skirt material.
        FString OwnerKey=BodyMesh;
        if(FFPSOwnerRobeDrape::Select(OwnerKey,true,Equipped.FindRef(7),{}))
            ViewWarmup.AddUnique(FFPSOwnerRobeDrape::MaterialPath());
    }
    bool bHasExactShirtFit=false;
    TFunction<void(const TSharedPtr<FJsonValue>&)> Collect;
    Collect=[&](const TSharedPtr<FJsonValue>& Value)
    {
        if(!Value)return;
        if(Value->Type==EJson::String)
        {const FString Path=Value->AsString();if(Path.StartsWith(TEXT("/Game/")))Out.AddUnique(FSoftObjectPath(Path));}
        else if(Value->Type==EJson::Array)for(const auto& Child:Value->AsArray())Collect(Child);
        else if(Value->Type==EJson::Object)for(const auto& Child:Value->AsObject()->Values)
        {
            if(!bIncludeOwnerRigs&&(Child.Key==TEXT("owner_body_meshes")||Child.Key==TEXT("first_person_materials")))continue;
            // Rig maps carry dozens of native viewmodels. Stream only the rigs
            // owned by this pawn plus its new body, not every weapon in the game.
            if(Child.Key==TEXT("rig_meshes")||Child.Key==TEXT("owner_body_meshes")||Child.Key==TEXT("skin_meshes")||Child.Key==TEXT("base_material_overrides"))
            {
                const auto Map=Child.Value->AsObject();
                if(Map)for(const FString& Rig:Rigs)
                {
                    // Only the equipped shirt's top-level weapon map is a
                    // sleeve. Body, pants fits, gloves and underlayers stay native.
                    if(Map==ShirtRigs&&ViewRigs.Contains(Rig))
                    {
                        if(bRestoreArms||String(Shirt,TEXT("first_person_mode"))==TEXT("body_only"))continue;
                        if(Version)
                        {
                            const FString Original=String(Map,*Rig);
                            FString Sleeve=Original;
                            TArray<FString> Layers;
                            if(ResolveRobeSleeve(Cut,Version,Sleeve,Layers))
                            {
                                for(const auto& Layer:Layers)ViewWarmup.AddUnique(FSoftObjectPath(Layer));
                                if(Sleeve!=Original)
                                {
                                    ViewWarmup.AddUnique(FSoftObjectPath(Sleeve));
                                    continue;
                                }
                            }
                        }
                    }
                    Collect(Map->TryGetField(Rig));
                }
            }
            else if(Child.Key==TEXT("shoe_fit_meshes"))
            {
                const auto Fit=Object(Child.Value->AsObject(),Equipped.FindRef(13).ToString());
                if(Fit)for(const FString& Rig:Rigs)Collect(Fit->TryGetField(Rig));
            }
            else if(Child.Key==TEXT("pants_mesh_fit_meshes"))
            {
                const auto Map=Child.Value->AsObject();
                if(Map)for(const FString& Path:SelectedPants)Collect(Map->TryGetField(Path));
            }
            else if(Child.Key==TEXT("shirt_fit_meshes"))
            {
                const FString ShirtId=Equipped.FindRef(7).ToString();
                if(!ShirtId.IsEmpty())Collect(Child.Value->AsObject()->TryGetField(ShirtId));
            }
            else if(Child.Key==TEXT("pants_fit_meshes"))
            {
                if(!bHasExactShirtFit&&!SelectedPants.IsEmpty())
                    Collect(Child.Value->AsObject()->TryGetField(Equipped.FindRef(15).ToString()));
            }
            else if(Child.Key==TEXT("pants_fit_default"))
            {if(!bHasExactShirtFit&&!SelectedPants.IsEmpty())Collect(Child.Value);}
            else if(Child.Key==TEXT("bare_wrist_materials"))
            {
                const auto Map=Child.Value->AsObject();
                if(Map&&Equipped.FindRef(3).IsNone())
                    for(const FString& Path:SelectedInnerSources)Collect(Map->TryGetField(Path));
            }
            else if(Child.Key==TEXT("underlayer_meshes"))
            {
                const auto Map=Child.Value->AsObject();
                if(Map)for(const FString& Path:SelectedInnerSources)Collect(Map->TryGetField(Path));
            }
            else Collect(Child.Value);
        }
    };
    TSet<FString> SourcePaths;SourcePaths.Add(BodyMesh);
    if(bIncludeOwnerRigs)
    {
        TInlineComponentArray<USkeletalMeshComponent*> Sources(GetOwner());
        for(auto* Source:Sources)if(IsValid(Source)&&Source->bOnlyOwnerSee&&Source->GetSkeletalMeshAsset()&&
            !Source->ComponentHasTag(TEXT("InitialAppearanceFallback"))&&!Source->ComponentHasTag(TEXT("SharedOwnerBody"))&&
            !Source->ComponentHasTag(TEXT("ModularOutfit"))&&((Source->IsVisible()&&!Source->bHiddenInGame)||
            Source->ComponentHasTag(TEXT("PreloadModularOutfit"))))
            SourcePaths.Add(Source->GetSkeletalMeshAsset()->GetPathName());
    }
    for(const FString& Path:SourcePaths)if(const auto Profile=Object(Profiles,Path))
    {
        const FString Rig=String(Profile,TEXT("rig_profile"));
        Rigs.Add(Rig);
        if(Path!=BodyMesh&&Rig!=BodyRig)ViewRigs.Add(Rig);
        const FString Base=String(Profile,TEXT("native_bare_skin")).IsEmpty()?String(Profile,TEXT("base")):String(Profile,TEXT("native_bare_skin"));
        if(!Base.IsEmpty()){Out.AddUnique(FSoftObjectPath(Base));SelectedInnerSources.Add(Base);}
        if(bRestoreArms)Collect(Profile->TryGetField(TEXT("original_gloved_arms")));
        if(CVarBareArmsCandidate.GetValueOnGameThread()==1)Collect(Profile->TryGetField(TEXT("bare_arms_candidate")));
    }
    const auto ShoeFit=Object(Object(Pants,TEXT("shoe_fit_meshes")),Equipped.FindRef(13).ToString());
    for(const FString& Rig:Rigs)
    {
        FString Trouser=String(ShoeFit,*Rig);
        if(Trouser.IsEmpty())Trouser=String(Object(Pants,TEXT("rig_meshes")),*Rig);
        if(!Trouser.IsEmpty())
        {
            SelectedPants.Add(Trouser);SelectedInnerSources.Add(Trouser);
            bHasExactShirtFit|=Object(Object(Shirt,TEXT("pants_mesh_fit_meshes")),Trouser).IsValid();
        }
        for(const FString& Part:{String(Object(Shoes,TEXT("rig_meshes")),*Rig),String(Object(Gloves,TEXT("skin_meshes")),*Rig)})
            if(!Part.IsEmpty())SelectedInnerSources.Add(Part);
    }
    if(Items)for(const auto& Entry:Equipped)
        Collect(Items->TryGetField(Entry.Value.ToString()));
}

void UFPSModularOutfitComponent::DiscoverSources()
{
    using namespace FPSModularOutfit;
    if(!Configuration||bEnding)return;
    bWorldPresentationReady=false;
    if(!InventoryChanged.IsValid())RefreshInventory();
    const auto Recipes=Object(Configuration,TEXT("items"));
    const auto GloveRecipe=Object(Recipes,Equipped.FindRef(3).ToString());
    const bool bRestoreSourceArms=String(GloveRecipe,TEXT("first_person_mode"))==TEXT("source_arms");
    const bool bWearingModularOutfit=Object(Recipes,Equipped.FindRef(7).ToString()).IsValid()
        ||(GloveRecipe.IsValid()&&!bRestoreSourceArms);
    const bool bWearingLowerBody=Object(Recipes,Equipped.FindRef(15).ToString()).IsValid()
        ||Object(Recipes,Equipped.FindRef(13).ToString()).IsValid()
        ||Object(Recipes,Equipped.FindRef(10).ToString()).IsValid();
    bool bNativeBareHandsDefault=false;
    Configuration->TryGetBoolField(TEXT("native_bare_hands_default"),bNativeBareHandsDefault);
    const auto* Pawn=Cast<APawn>(GetOwner());
    const bool bTryCandidate=!bRestoreSourceArms&&!bWearingModularOutfit&&Pawn&&Pawn->IsLocallyControlled()
        &&CVarBareArmsCandidate.GetValueOnGameThread()==1;
    auto* BodyComponent=GetOwner()->FindComponentByClass<UFPSPlayerBodyComponent>();
    auto* Body=BodyComponent?BodyComponent->GetBodyMesh():ExternalWorldBody.Get();
    auto* LowerBody=BodyComponent?BodyComponent->GetFirstPersonLowerBodyMesh():nullptr;
    if(!LowerBody&&!bWearingModularOutfit&&!bWearingLowerBody&&!bNativeBareHandsDefault&&!bTryCandidate&&!bRestoreSourceArms)
    {
        // Returning the candidate switch to zero restores original sections.
        for(auto& Load:PendingLoads)if(Load.Value)Load.Value->CancelHandle();
        PendingLoads.Reset();
        for(auto& P:Presentations)ReleasePresentation(P);
        Presentations.Reset();bWorldPresentationReady=true;
        return;
    }
    const auto Profiles=Object(Configuration,TEXT("profiles"));if(!Profiles)return;
    TArray<USkeletalMeshComponent*,TInlineAllocator<8>> Sources;
    if(!ExternalWorldBody&&Pawn&&Pawn->IsLocallyControlled())GetOwner()->GetComponents(Sources);
    else if(Body)Sources.Add(Body);
    // A weapon can supply a baked arm surface while the active body explicitly
    // selects its own skin. Keep the original glove and dressed paths independent.
    const auto UsesBakedArms=[&](const TSharedPtr<FJsonObject>& Profile)
    {
        if(!Flag(Profile,TEXT("native_bare_arms")))return false;
        if(!bNativeBareHandsDefault||bRestoreSourceArms||bWearingModularOutfit)return true;
        const FString Skin=String(Profile,TEXT("native_bare_skin"));
        return Skin.IsEmpty()||Skin!=String(Profile,TEXT("base"));
    };
    const auto WantsCandidate=[&](USkeletalMeshComponent* Source,const TSharedPtr<FJsonObject>& Profile)
    {
        return bTryCandidate&&Source!=Body&&Source!=LowerBody&&Source->bOnlyOwnerSee
            &&!UsesBakedArms(Profile)
            &&!String(Profile,TEXT("bare_arms_candidate")).IsEmpty();
    };
    if(!PendingLoads.IsEmpty())
    {
        TSet<FString> CurrentKeys;
        for(auto* Source:Sources)if(Source&&Source->GetSkeletalMeshAsset()&&!Source->ComponentHasTag(TEXT("ModularOutfit"))&&!Source->ComponentHasTag(TEXT("InitialAppearanceFallback"))
            &&(Source==Body||(Source->IsVisible()&&!Source->bHiddenInGame)
                ||(Source->bOnlyOwnerSee&&Source->ComponentHasTag(TEXT("PreloadModularOutfit")))))
        {
            const auto Profile=Object(Profiles,Source->GetSkeletalMeshAsset()->GetPathName());
            if(Source!=Body&&Source!=LowerBody)
            {
                const bool bBaked=UsesBakedArms(Profile);
                if((bRestoreSourceArms&&!bBaked)||(bBaked&&!bRestoreSourceArms&&!bWearingModularOutfit))continue;
            }
            const bool bHasLegs=Source==Body||Source==LowerBody;
            FString PendingKey=PresentationKey(Source,Equipped.FindRef(7),Source==LowerBody?NAME_None:Equipped.FindRef(3),WantsCandidate(Source,Profile),
                bHasLegs?Equipped.FindRef(15):NAME_None,bHasLegs?Equipped.FindRef(13):NAME_None,bHasLegs?Equipped.FindRef(10):NAME_None);
            SelectRobeCuff(PendingKey,bHasLegs,Equipped.FindRef(7),Configuration,FailedLoads);
            FFPSOwnerRobeDrape::Select(PendingKey,Source==LowerBody,Equipped.FindRef(7),FailedLoads);
            CurrentKeys.Add(MoveTemp(PendingKey));
        }
        for(auto It=PendingLoads.CreateIterator();It;++It)
            if(!CurrentKeys.Contains(It.Key())||FailedLoads.Contains(It.Key()))
            {if(It.Value()&&!It.Value()->HasLoadCompleted())It.Value()->CancelHandle();It.RemoveCurrent();}
    }
    TSet<USkeletalMeshComponent*> ActiveSources;
    for(auto* Source:Sources)
    {
        if(!IsValid(Source)||!Source->GetSkeletalMeshAsset()||Source->ComponentHasTag(TEXT("ModularOutfit"))||Source->ComponentHasTag(TEXT("InitialAppearanceFallback")))continue;
        const bool bWorld=Source==Body;
        // No participating profile/garment is a complete bare-body presentation.
        // UpdatePresentation below turns this false until its current key commits.
        if(bWorld)bWorldPresentationReady=true;
        const bool bLowerBody=Source==LowerBody;
        const bool bHasLegs=bWorld||bLowerBody;
        if(bWorld&&!ExternalWorldBody&&FPSPlayerBodyWorldBodySuppressed())continue;
        if(!bWorld&&(ExternalWorldBody||!Pawn||!Pawn->IsLocallyControlled()))continue;
        auto Profile=Object(Profiles,Source->GetSkeletalMeshAsset()->GetPathName());
        if(!Profile)continue;
        const bool bBakedBare=!bHasLegs&&UsesBakedArms(Profile);
        if(!bHasLegs&&bRestoreSourceArms&&!bBakedBare)continue;
        // Baked viewmodels already contain the bare surface on their native rig.
        // No follower, async load or first-frame appearance swap is needed.
        if(bBakedBare&&!bWearingModularOutfit&&!bRestoreSourceArms)continue;
        const bool bOriginalGloves=bBakedBare&&bRestoreSourceArms;
        const bool bCandidate=WantsCandidate(Source,Profile);
        if(!bLowerBody&&!bWearingModularOutfit&&!(bWorld&&bWearingLowerBody)&&!bNativeBareHandsDefault&&!bCandidate&&!bOriginalGloves)continue;
        // A future profile without a native default keeps its accepted source.
        // Never revive the old FBX-rebound base merely because the global default
        // is enabled for other weapons.
        if(!bWearingModularOutfit&&!(bHasLegs&&bWearingLowerBody)&&!bCandidate&&String(Profile,TEXT("native_bare_skin")).IsEmpty())continue;
        // World weapon copies have the same mesh paths as viewmodels, but have
        // no camera-space ownership. Never grow a second pair of arms on them.
        if(!bWorld&&!Source->bOnlyOwnerSee)continue;
        // Traversal needs its outfit before the hands enter view. Retain this
        // presentation between actions; FollowVisibility still gates rendering.
        if(!bWorld&&(!Source->IsVisible()||Source->bHiddenInGame)
            &&!Source->ComponentHasTag(TEXT("PreloadModularOutfit")))continue;
        if(bOriginalGloves)
        {
            const FString Original=String(Profile,TEXT("original_gloved_arms"));
            if(Original.IsEmpty())continue;
            Profile=MakeShared<FJsonObject>(*Profile);
            Profile->SetStringField(TEXT("native_bare_skin"),Original);
            Profile->SetBoolField(TEXT("restore_original_gloves"),true);
        }
        else if(bCandidate)
        {
            Profile=MakeShared<FJsonObject>(*Profile);
            Profile->SetStringField(TEXT("native_bare_skin"),String(Profile,TEXT("bare_arms_candidate")));
            Profile->SetBoolField(TEXT("candidate_active"),true);
        }
        ActiveSources.Add(Source);
        UpdatePresentation(Source,Profile,bWorld,bLowerBody);
    }
    // A new equipment key can still be loading. Keep the last complete outfit
    // until UpdatePresentation commits its replacement; removing it by key here
    // exposes the source body (or empties the owner-only body) between loads.
    // Sources which no longer participate still restore their original sections.
    for(int32 I=Presentations.Num()-1;I>=0;--I)
    {
        auto& P=Presentations[I];auto* Source=P.Source.Get();
        if(!Source||Source->GetSkeletalMeshAsset()!=P.SourceAsset||!ActiveSources.Contains(Source))
        {ReleasePresentation(P);Presentations.RemoveAt(I);}
    }
}
void UFPSModularOutfitComponent::UpdatePresentation(USkeletalMeshComponent* Source,const TSharedPtr<FJsonObject>& Profile,bool bWorld,bool bLowerBody)
{
    using namespace FPSModularOutfit;
    if(bWorld)bWorldPresentationReady=false;
    const bool bHasLegs=bWorld||bLowerBody;
    const auto Recipes=Object(Configuration,TEXT("items"));
    auto Shirt=Flag(Profile,TEXT("restore_original_gloves"))?nullptr:Object(Recipes,Equipped.FindRef(7).ToString());
    // Sleeveless outer armor belongs to the body. It must not request an
    // absent viewmodel shirt and cancel the independently equipped gloves.
    if(!bHasLegs&&String(Shirt,TEXT("first_person_mode"))==TEXT("body_only"))Shirt=nullptr;
    const FString OwnerShirt=String(Object(Shirt,TEXT("owner_body_meshes")),*String(Profile,TEXT("rig_profile")));
    const auto BaseMaterials=Object(Object(Shirt,TEXT("base_material_overrides")),String(Profile,TEXT("rig_profile")));
    // Only display an authored torso section set. A missing owner variant must
    // not introduce duplicate arms. Material-only shirts use the native body.
    if(bLowerBody&&OwnerShirt.IsEmpty()&&(!BaseMaterials||BaseMaterials->Values.IsEmpty()))Shirt=nullptr;
    const auto GloveRecipe=Object(Recipes,Equipped.FindRef(3).ToString());
    const TSharedPtr<FJsonObject> Gloves=bLowerBody||String(GloveRecipe,TEXT("first_person_mode"))==TEXT("source_arms")
        ?nullptr:GloveRecipe;
    const auto Pants=bHasLegs?Object(Recipes,Equipped.FindRef(15).ToString()):nullptr;
    const auto Shoes=bHasLegs?Object(Recipes,Equipped.FindRef(13).ToString()):nullptr;
    const auto Belt=bHasLegs?Object(Recipes,Equipped.FindRef(10).ToString()):nullptr;
    bool bCandidate=false;Profile->TryGetBoolField(TEXT("candidate_active"),bCandidate);
    FString Key=PresentationKey(Source,Equipped.FindRef(7),bLowerBody?NAME_None:Equipped.FindRef(3),bCandidate,
        bHasLegs?Equipped.FindRef(15):NAME_None,bHasLegs?Equipped.FindRef(13):NAME_None,bHasLegs?Equipped.FindRef(10):NAME_None);
    int32 CuffVersion=SelectRobeCuff(Key,bHasLegs,Equipped.FindRef(7),Configuration,FailedLoads);
    if(!Shirt.IsValid())CuffVersion=0;
    const bool bOwnerSkirt=FFPSOwnerRobeDrape::Select(Key,bLowerBody,Equipped.FindRef(7),FailedLoads)
        &&Shirt.IsValid()&&!OwnerShirt.IsEmpty();
    auto* Existing=Presentations.FindByPredicate([Source](const auto& P){return P.Source==Source;});
    if(Existing&&Existing->Key==Key)
    {
        if(bWorld)bWorldPresentationReady=true;
        // Other equipment refreshes can restore source sections; conceal only
        // the arm/body sections owned by this presentation, never weapon parts.
        for(int32 L=0;L<Existing->PreviouslyVisible.Num();++L)for(int32 M:Existing->HiddenMaterials)
            if(Source->IsMaterialSectionShown(M,L))Section(Source,M,L,false);
        if (auto* Body = Cast<UFPSPlayerBodyMeshComponent>(Source)) Body->UpdateModularRenderOwnership();
        return;
    }
    TMap<int32,FString> BaseMaterialPaths;
    if(BaseMaterials)for(const auto& Entry:BaseMaterials->Values)
    {
        FString Path;
        if(FString(*Entry.Key).IsNumeric()&&Entry.Value->TryGetString(Path)&&!Path.IsEmpty())
            BaseMaterialPaths.Add(FCString::Atoi(*Entry.Key),MoveTemp(Path));
    }
    const FString NativeBase=String(Profile,TEXT("native_bare_skin"));
    // Open gloves can keep the exposed fingers while omitting skin hidden
    // beneath the leather. The shared naked-hand mesh remains untouched.
    const FString GloveSkin=String(Object(Gloves,TEXT("skin_meshes")),*String(Profile,TEXT("rig_profile")));
    // Long garments supply clipped inner layers in the same native binding.
    // An explicit empty replacement omits a fully covered clothing part only;
    // equipment state, the complete pose source and shoe selection stay intact.
    const auto Underlayers=bHasLegs?Object(Shirt,TEXT("underlayer_meshes")):nullptr;
    const auto UnderlayerMesh=[&Underlayers](const FString& Path)
    {return Underlayers&&Underlayers->HasField(Path)?String(Underlayers,*Path):Path;};
    TArray<FString> MeshPaths{UnderlayerMesh(!GloveSkin.IsEmpty()?GloveSkin:NativeBase.IsEmpty()?String(Profile,TEXT("base")):NativeBase)};
    TArray<FString> MaterialPaths{TEXT("")};
    const auto PartMesh=[&Profile](const TSharedPtr<FJsonObject>& Recipe,const TCHAR* Part)
    {
        // New shapes register their own bound mesh for every supported rig.
        const auto RigMeshes=Object(Recipe,TEXT("rig_meshes"));
        const FString Override=String(RigMeshes,*String(Profile,TEXT("rig_profile")));
        return RigMeshes?Override:String(Profile,Part);
    };
    const FString OutfitRig=String(Profile,TEXT("rig_profile"));
    const auto ShoeFit=Object(Object(Pants,TEXT("shoe_fit_meshes")),Equipped.FindRef(13).ToString());
    const FString FittedPants=String(ShoeFit,*OutfitRig);
    const FString SelectedPants=Pants?(FittedPants.IsEmpty()?PartMesh(Pants,TEXT("pants")):FittedPants):FString();
    const FFPSRobeCuffStyle* Cut=CuffVersion?FFPSRobeCuffStyle::Find(Equipped.FindRef(7)):nullptr;
    TArray<FString> ShirtViewMaterials;
    const bool bUseShirtMesh=Shirt&&(!bLowerBody||!OwnerShirt.IsEmpty());
    const int32 ShirtIndex=bUseShirtMesh?MeshPaths.Num():INDEX_NONE;
    if(bUseShirtMesh)
    {
        // Fit the actual boot-selected waist first. New pants without an
        // authored pair still use the shirt's tucked default; removing pants
        // restores its normal silhouette through the existing presentation key.
        const auto ReadFit=[&](const TSharedPtr<FJsonObject>& Fit)
        {return String(Object(Fit,bLowerBody?TEXT("owner_body_meshes"):TEXT("rig_meshes")),*OutfitRig);};
        FString FittedShirt;
        if(bHasLegs&&Pants&&!SelectedPants.IsEmpty())
        {
            FittedShirt=ReadFit(Object(Object(Shirt,TEXT("pants_mesh_fit_meshes")),SelectedPants));
            if(FittedShirt.IsEmpty())FittedShirt=ReadFit(Object(Object(Shirt,TEXT("pants_fit_meshes")),Equipped.FindRef(15).ToString()));
            if(FittedShirt.IsEmpty())FittedShirt=ReadFit(Object(Shirt,TEXT("pants_fit_default")));
        }
        if (bWorld && ExternalWorldBody == Source && OutfitRig == TEXT("Jason")
            && Equipped.FindRef(7) == TEXT("ue_observatory_scholar_robe")
            && GetOwner()->ActorHasTag(TEXT("ScorchedFireMage")))
            FittedShirt = PavelOutfit::Robe;
        MeshPaths.Add(!FittedShirt.IsEmpty()?FittedShirt:bLowerBody?OwnerShirt:PartMesh(Shirt,TEXT("shirt")));
        if(CuffVersion&&!ResolveRobeSleeve(Cut,CuffVersion,MeshPaths.Last(),ShirtViewMaterials))CuffVersion=0;
        MaterialPaths.Add(String(Shirt,TEXT("material")));
    }
    // Optional per-slot view materials leave the saved meshes and world-body
    // materials intact. Load them in the same async batch as the outfit.
    const TArray<TSharedPtr<FJsonValue>>* ViewMaterials=nullptr;
    if(!bHasLegs&&Shirt&&Shirt->TryGetArrayField(TEXT("first_person_materials"),ViewMaterials))
        for(const auto& Value:*ViewMaterials)ShirtViewMaterials.Add(Value->AsString());
    bool bGloveInBase=false;if(Gloves)Gloves->TryGetBoolField(TEXT("glove_in_base"),bGloveInBase);
    if(Flag(Profile,TEXT("separate_gloves")))bGloveInBase=false;
    if(Gloves&&!bGloveInBase){MeshPaths.Add(PartMesh(Gloves,TEXT("gloves")));MaterialPaths.Add(String(Gloves,TEXT("material")));}
    // Keep native wrist morphs and LODs on the very same mesh as the bare hand.
    // A skin without a wrist section draws only the distal part of its forearm.
    const auto WristMaterials=Object(Shirt,TEXT("bare_wrist_materials"));
    const bool bBareWrists=WristMaterials.IsValid()&&!bLowerBody&&Equipped.FindRef(3).IsNone();
    int32 WristSlot=INDEX_NONE;
    if(const auto Wrist=bBareWrists?Object(WristMaterials,MeshPaths[0]):nullptr)
    {
        const FString Material=String(Wrist,TEXT("material"));
        if(!Material.IsEmpty()&&Wrist->TryGetNumberField(TEXT("slot"),WristSlot)&&WristSlot>=0)
            BaseMaterialPaths.Add(WristSlot,Material);
    }
    if(Pants)
    {
        // Boot-specific cuffs share the normal inventory item and follow the
        // same async outfit load; switching shoes restores the default trousers.
        FString PantsPath=UnderlayerMesh(SelectedPants);
        if(!(Underlayers&&Underlayers->HasField(SelectedPants)))
        {
            // A long robe can cover future trousers before their exact inner
            // layer is authored. This keeps complete native legs and follows
            // the selected boot cuff, without showing a wide outer trouser.
            const auto DefaultInner=Object(Shirt,TEXT("pants_underlayer_default"));
            const FString BootInner=String(Object(Object(DefaultInner,TEXT("shoe_fit_meshes")),Equipped.FindRef(13).ToString()),*OutfitRig);
            const FString Inner=BootInner.IsEmpty()?String(Object(DefaultInner,TEXT("rig_meshes")),*OutfitRig):BootInner;
            if(!Inner.IsEmpty())PantsPath=Inner;
        }
        if(PantsPath.IsEmpty()&&!(Underlayers&&Underlayers->HasField(SelectedPants)))return;
        if(!PantsPath.IsEmpty()){MeshPaths.Add(PantsPath);MaterialPaths.Add(String(Pants,TEXT("material")));}
    }
    if(Shoes)
    {
        const FString SelectedShoes=PartMesh(Shoes,TEXT("shoes"));
        const FString ShoesPath=UnderlayerMesh(SelectedShoes);
        if(ShoesPath.IsEmpty()&&!(Underlayers&&Underlayers->HasField(SelectedShoes)))return;
        if(!ShoesPath.IsEmpty()){MeshPaths.Add(ShoesPath);MaterialPaths.Add(String(Shoes,TEXT("material")));}
    }
    const int32 BeltIndex=Belt?MeshPaths.Num():INDEX_NONE;
    TSharedPtr<FJsonObject> BeltFit;
    if(Belt&&bHasLegs)
    {
        const FString ShirtId=Equipped.FindRef(7).ToString();
        if(!ShirtId.IsEmpty())BeltFit=Object(Object(Belt,TEXT("shirt_fit_meshes")),ShirtId);
        if(!BeltFit)
        {
            const FString PantsId=Equipped.FindRef(15).ToString();
            if(!PantsId.IsEmpty())BeltFit=Object(Object(Belt,TEXT("pants_fit_meshes")),PantsId);
        }
    }
    const auto FitQuiver=Object(BeltFit,TEXT("quiver_motion"));
    const auto QuiverSettings=FitQuiver?FitQuiver:Object(Belt,TEXT("quiver_motion"));
    const FString QuiverArrowPath=String(QuiverSettings,TEXT("arrow_mesh"));
    if(Belt)
    {
        // Waist accessories follow the native world/owner body pose and share
        // the existing equipment transaction; weapon viewmodels never own them.
        const auto ReadBeltFit=[&](const TSharedPtr<FJsonObject>& Fit)
        {
            const FString OwnerFit=bLowerBody?String(Object(Fit,TEXT("owner_body_meshes")),*OutfitRig):FString();
            return !OwnerFit.IsEmpty()?OwnerFit:String(Object(Fit,TEXT("rig_meshes")),*OutfitRig);
        };
        const FString FittedBelt=BeltFit?ReadBeltFit(BeltFit):FString();
        const FString OwnerBelt=String(Object(Belt,TEXT("owner_body_meshes")),*OutfitRig);
        MeshPaths.Add(!FittedBelt.IsEmpty()?FittedBelt:(bLowerBody&&!OwnerBelt.IsEmpty()?OwnerBelt:PartMesh(Belt,TEXT("belt"))));
        MaterialPaths.Add(String(Belt,TEXT("material")));
    }
    TArray<FSoftObjectPath> Paths;
    bool bLoaded=true;
    if(!QuiverArrowPath.IsEmpty())
    {Paths.AddUnique(FSoftObjectPath(QuiverArrowPath));bLoaded&=Cast<UStaticMesh>(FSoftObjectPath(QuiverArrowPath).ResolveObject())!=nullptr;}
    for(const FString& Path:MeshPaths)
    {if(Path.IsEmpty())return;Paths.AddUnique(FSoftObjectPath(Path));bLoaded&=Cast<USkeletalMesh>(FSoftObjectPath(Path).ResolveObject())!=nullptr;}
    for(const FString& Path:MaterialPaths)if(!Path.IsEmpty())
    {Paths.AddUnique(FSoftObjectPath(Path));bLoaded&=Cast<UMaterialInterface>(FSoftObjectPath(Path).ResolveObject())!=nullptr;}
    for(const FString& Path:ShirtViewMaterials)
    {Paths.AddUnique(FSoftObjectPath(Path));bLoaded&=Cast<UMaterialInterface>(FSoftObjectPath(Path).ResolveObject())!=nullptr;}
    if(bOwnerSkirt)
    {
        const FSoftObjectPath& Surface=FFPSOwnerRobeDrape::MaterialPath();
        Paths.AddUnique(Surface);
        bLoaded&=Cast<UMaterialInterface>(Surface.ResolveObject())!=nullptr;
    }
    for(const auto& Entry:BaseMaterialPaths)
    {Paths.AddUnique(FSoftObjectPath(Entry.Value));bLoaded&=Cast<UMaterialInterface>(FSoftObjectPath(Entry.Value).ResolveObject())!=nullptr;}
    if(!bLoaded)
    {
        if(PendingLoads.Contains(Key)||FailedLoads.Contains(Key))return;
        // Only outstanding loads retain handles; committed components hold assets.
        // Rapid outfit switching has a bounded number of in-flight requests.
        if(PendingLoads.Num()>=8)return;
        TWeakObjectPtr<UFPSModularOutfitComponent> WeakThis(this);
        auto Handle=UAssetManager::GetStreamableManager().RequestAsyncLoad(Paths,
            FStreamableDelegate::CreateLambda([WeakThis,Key,Paths]()
            {
                if(auto* Self=WeakThis.Get();Self&&!Self->bEnding)
                {
                    bool bOK=true;for(const auto& Path:Paths)bOK&=Path.ResolveObject()!=nullptr;
                    if(!bOK){Self->FailedLoads.Add(Key);UE_LOG(LogTemp,Warning,TEXT("Modular outfit asset unavailable: %s"),*Key);}
                    Self->bDirty=true;
                    // Keep the completed handle until DiscoverSources has bound
                    // the current request. Stale requests are released below.
                }
            }));
        PendingLoads.Add(Key,MoveTemp(Handle));return;
    }
#if WITH_EDITOR
    // Retain the committed outfit until every replacement mesh has finished compiling.
    if(FPSBodyOutfitResources::HasCompilingMesh(Paths))return;
#endif
    TArray<TObjectPtr<USkeletalMeshComponent>> NewParts;
    for(int32 I=0;I<MeshPaths.Num();++I)
    {
        auto* Part=NewObject<USkeletalMeshComponent>(GetOwner(),NAME_None,RF_Transient);
        GetOwner()->AddInstanceComponent(Part);Part->ComponentTags.Add(TEXT("ModularOutfit"));
        Part->SetSkeletalMeshAsset(Cast<USkeletalMesh>(FSoftObjectPath(MeshPaths[I]).ResolveObject()));
        Part->SetupAttachment(Source);Part->SetRelativeTransform(FTransform::Identity);
        Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);Part->SetGenerateOverlapEvents(false);
        Part->SetReceivesDecals(false);
        Part->bAffectDynamicIndirectLighting=false;Part->bAffectDistanceFieldLighting=false;
        Part->SetVisibleInRayTracing(I!=BeltIndex&&bWorld&&!bLowerBody&&Source->bVisibleInRayTracing);
        Part->SetOnlyOwnerSee(Source->bOnlyOwnerSee);Part->SetOwnerNoSee(Source->bOwnerNoSee);
        Part->SetCastShadow(Source->CastShadow);Part->bCastHiddenShadow=Source->bCastHiddenShadow;
        Part->SetFirstPersonPrimitiveType(Source->FirstPersonPrimitiveType);
        Part->SetVisibility(false);
        // Owner skin/clothes consume the world body's buffer directly; the
        // display anchor never adds a second pose or a second IK correction.
        Part->SetLeaderPoseComponent(bLowerBody&&Source->LeaderPoseComponent.IsValid()?Source->LeaderPoseComponent.Get():Source);
        if(bLowerBody)
        {
            Part->SetHiddenInSceneCapture(true);
            Part->SetVisibleInRayTracing(false);
            Part->bAffectDynamicIndirectLighting=false;
        }
        Part->bUseAttachParentBound=true;Part->RegisterComponent();
        Part->SetComponentTickEnabled(false);
        if(I==1&&bUseShirtMesh&&bHasLegs&&String(Shirt,TEXT("cloth_simulation"))==TEXT("blue_mage_robe_v1"))
            FPSOutfitRobeCloth::Initialize(Part,bLowerBody&&Source->LeaderPoseComponent.IsValid()
                ?Cast<USkeletalMeshComponent>(Source->LeaderPoseComponent.Get()):Source);
        if(!MaterialPaths[I].IsEmpty())
            for(int32 M=0;M<Part->GetNumMaterials();++M)Part->SetMaterial(M,Cast<UMaterialInterface>(FSoftObjectPath(MaterialPaths[I]).ResolveObject()));
        if(I==0)for(const auto& Entry:BaseMaterialPaths)
            if(Entry.Key>=0&&Entry.Key<Part->GetNumMaterials())
                Part->SetMaterial(Entry.Key,Cast<UMaterialInterface>(FSoftObjectPath(Entry.Value).ResolveObject()));
        if(I==1&&bUseShirtMesh)
        {
            if(CuffVersion)
            {
                if(!FFPSBlueMageCuff::Bind(*Part,ShirtViewMaterials,Cut))CuffVersion=0;
            }
            else for(int32 M=0;M<FMath::Min(Part->GetNumMaterials(),ShirtViewMaterials.Num());++M)
                Part->SetMaterial(M,Cast<UMaterialInterface>(FSoftObjectPath(ShirtViewMaterials[M]).ResolveObject()));
            if(bLowerBody)
            {
                const auto HiddenByRig=Object(Shirt,TEXT("owner_body_hidden_materials"));
                const auto Hidden=Numbers(HiddenByRig,*String(Profile,TEXT("rig_profile")));
                const auto* Data=Part->GetSkeletalMeshAsset()->GetResourceForRendering();
                if(Data)for(int32 L=0;L<Data->LODRenderData.Num();++L)for(int32 M:Hidden)Section(Part,M,L,false);
            }
        }
        if(AppliedFaceSkinTone.SkinToneLightness!=0||AppliedFaceSkinTone.SkinToneWarmth!=0)
            FPSFaceCustomizationApply::ApplySkinTone(nullptr,Part,AppliedFaceSkinTone);
        NewParts.Add(Part);
    }
    // Cover the body only once the entire mesh/material recipe is resident.
    auto* Base=NewParts[0].Get();const auto* BaseData=Base->GetSkeletalMeshAsset()->GetResourceForRendering();
    TArray<int32> Covered=Numbers(Profile,TEXT("base_hide_materials"));
    if(bLowerBody)Covered.Append(Numbers(Profile,TEXT("owner_body_hidden_materials")));
    // Continuous robe inner legs extend through the thigh. The robe's broad
    // torso/hip coverage still hides original sections, but must not delete
    // their separately partitioned leg surfaces when the hem rises.
    TArray<int32> RobeInnerCovered=Covered;
    if(Shirt)
    {
        // Short sleeves retain the native arms. Body coverage is independent
        // because its torso section does not exist on first-person profiles.
        const TCHAR* CoverageKey=bHasLegs&&Shirt->HasField(TEXT("world_covers"))?TEXT("world_covers"):TEXT("covers");
        const auto RigCoverage=bHasLegs?Object(Shirt,TEXT("rig_world_covers")):nullptr;
        const FString Rig=String(Profile,TEXT("rig_profile"));
        if(RigCoverage&&RigCoverage->HasField(Rig))Covered.Append(Numbers(RigCoverage,*Rig));
        else Covered.Append(Shirt->HasField(CoverageKey)?Numbers(Shirt,CoverageKey):Numbers(Profile,TEXT("shirt_covers")));
        if(bBareWrists)
        {
            const int32 NativeWrist=WristSlot!=INDEX_NONE?WristSlot:Base->GetMaterialIndex(TEXT("WristUnderlapSkin"));
            if(NativeWrist!=INDEX_NONE)Covered.Remove(NativeWrist);
        }
    }
    // Open-finger gloves keep the exposed skin sections in the assembled base.
    // Missing per-item coverage preserves the existing full-glove recipe.
    if(Gloves)
    {
        const auto GloveCoverage=Gloves->HasField(TEXT("covers"))?Numbers(Gloves,TEXT("covers")):Numbers(Profile,TEXT("glove_covers"));
        Covered.Append(GloveCoverage);RobeInnerCovered.Append(GloveCoverage);
    }
    for(const auto& Lower:{Pants,Shoes})if(Lower)
    {
        const auto RigCoverage=Object(Lower,TEXT("rig_world_covers"));
        const FString Rig=String(Profile,TEXT("rig_profile"));
        const auto LowerCoverage=RigCoverage&&RigCoverage->HasField(Rig)?Numbers(RigCoverage,*Rig):Numbers(Lower,TEXT("world_covers"));
        Covered.Append(LowerCoverage);RobeInnerCovered.Append(LowerCoverage);
    }
    if(BaseData)for(int32 L=0;L<BaseData->LODRenderData.Num();++L)for(const int32 M:Covered)Section(Base,M,L,false);
    if(Existing)ReleasePresentation(*Existing);
    else Existing=&Presentations.AddDefaulted_GetRef();
    Existing->Source=Source;Existing->SourceAsset=Source->GetSkeletalMeshAsset();Existing->Key=Key;Existing->bWorld=bWorld;
    Existing->Parts=MoveTemp(NewParts);Existing->HiddenMaterials=Numbers(Profile,TEXT("hide_source_materials"));
    Existing->BeltPartIndex=BeltIndex;
    Existing->BeltDistanceLOD=0;
    if(QuiverSettings&&Existing->Parts.IsValidIndex(BeltIndex))
    {
        Existing->QuiverMotion=MakeShared<FFPSQuiverMotion>();
        auto* Leader=bLowerBody&&Source->LeaderPoseComponent.IsValid()?Cast<USkeletalMeshComponent>(Source->LeaderPoseComponent.Get()):Source;
        Existing->QuiverMotion->Initialize(Leader,Existing->Parts[BeltIndex],QuiverSettings,
            Cast<UStaticMesh>(FSoftObjectPath(QuiverArrowPath).ResolveObject()),bLowerBody);
    }
    if(bHasLegs&&WantsRobeStairSupport())
    {
        const TArray<int32> None;
        for(auto Part:Existing->Parts)if(Part&&Part->ComponentHasTag(TEXT("OutfitRobeDrape")))
        {
            Existing->RobeHem=MakeShared<FFPSRobeHemEnvelope>();
            Existing->RobeHem->Initialize(Part);
            if(bOwnerSkirt)FFPSOwnerRobeDrape::Attach(*Existing->RobeHem);
            // The default cloth completion/writeback runs in LastDemotable,
            // after our PostUpdateWork tick. Reading earlier sees an empty or
            // previous-frame cache, especially visible during planted turns.
            // Tick prerequisites defer only this actor's presentation until
            // its pose and cloth cache are the same ones sent for rendering.
            // ClothTick covers the in-tick wait mode; ClothEndTick covers the
            // normal asynchronous mode. Inactive tick functions are skipped.
            PrimaryComponentTick.AddPrerequisite(Part,Part->PrimaryComponentTick);
            PrimaryComponentTick.AddPrerequisite(Part,Part->ClothTickFunction);
            PrimaryComponentTick.AddPrerequisite(Part,Part->ClothEndTickFunction);
            break;
        }
        for(int32 I=0;I<Existing->Parts.Num();++I)
        {
            FFPSRobeStairSections Sections;
            Sections.Initialize(Existing->Parts[I],I==0?RobeInnerCovered:None);
            if(!Sections.Sections.IsEmpty())
            {Sections.Apply(bHideRobeCalves);Existing->StairSections.Add(MoveTemp(Sections));}
        }
    }
    const FString SecondaryStyle=String(Shirt,TEXT("secondary_motion"));
    const bool bRobeCuffs=SecondaryStyle==TEXT("robe_shared_sway_v1");
    if(!bHasLegs&&Shirt&&(bRobeCuffs||SecondaryStyle==TEXT("chainmail_shared_sway_v1"))&&Existing->Parts.IsValidIndex(ShirtIndex))
    {
        Existing->SecondaryMotion=MakeShared<FFPSOutfitSecondaryMotion>();
        Existing->SecondaryMotion->Initialize(Source,Existing->Parts[ShirtIndex],bRobeCuffs,CuffVersion,Cut);
        AddTickPrerequisiteComponent(Source);
    }
    CaptureSourceCoverage(*Existing,Source);
    FollowVisibility(*Existing);
    if(bWorld)bWorldPresentationReady=true;
    // Completed stale loads cannot apply an old recipe: source identity and the
    // current equipment are re-read by DiscoverSources, never captured on commit.
    for(auto It=PendingLoads.CreateIterator();It;++It)
        if(!It.Value()||It.Value()->HasLoadCompleted())It.RemoveCurrent();
}

bool UFPSModularOutfitComponent::ConfigureDistanceLODs(USkeletalMesh* Mesh)
{
#if WITH_EDITOR
    if(!Mesh||!Mesh->GetPathName().StartsWith(TEXT("/Game/Characters/ModularOutfit20260924/")))return false;
    const FSkeletalMeshLODInfo* Base=Mesh->GetLODInfo(0);
    if(!Base||Base->bHasBeenSimplified)return false;
    const FSkeletalMeshBuildSettings Build=Base->BuildSettings;
    // Keep enough geometry around the shared bare-finger/leather boundary.
    // Aggressive 20% reduction folds the narrow opening lip into the skin.
    const bool bFingerlessAssembly=Mesh->GetMaterials().ContainsByPredicate([](const FSkeletalMaterial& Material)
    {
        return Material.MaterialSlotName==TEXT("FingerlessGloveLeather");
    });
    Mesh->Modify();
    while(Mesh->GetLODNum()<3)Mesh->AddLODInfo();
    for(int32 L=1;L<3;++L)
    {
        auto& Info=*Mesh->GetLODInfo(L);Info.BuildSettings=Build;
        Info.ScreenSize.Default=L==1?.18f:.075f;Info.LODHysteresis=.015f;
        auto& R=Info.ReductionSettings;R.BaseLOD=0;R.TerminationCriterion=SMTC_NumOfTriangles;
        R.NumOfTrianglesPercentage=L==1?.5f:(bFingerlessAssembly?.35f:.2f);R.MaxBonesPerVertex=8;
        R.bRecalcNormals=false;R.bEnforceBoneBoundaries=true;R.bLockEdges=true;R.bLockColorBounaries=true;
        Info.bHasBeenSimplified=true;
    }
    Mesh->MarkPackageDirty();return true;
#else
    return false;
#endif
}
