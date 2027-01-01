#include "FPSPlayerBodyComponent.h"
#include "FPSFaceCustomizationApply.h"
#include "../Movement/HorseRiderComponent.h"
#include "FPSBodyOutfitResources.h"
#include "FPSPlayerHeadAnimInstance.h"
#include "FPSBodyHeadGrooms.h"
#include "FPSBodyWeaponMeshComponent.h"
#include "FPSHeadEquipmentMeshComponent.h"
#include "FPSModularOutfitComponent.h"
#include "UObject/UnrealType.h"
#include "../FPSGAMECharacter.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/LODSyncComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/SkinnedAssetCommon.h"
#include "Engine/StreamableManager.h"
#include "EngineUtils.h"
#include "GroomComponent.h"
#include "GroomAsset.h"
#include "GroomBindingAsset.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInterface.h"
#include "NiagaraComponent.h"
#include "Dom/JsonObject.h"

namespace FPSBodyAppearanceCVars
{
static int32 GFirstPersonHideGrooms = 1;
static void OnFirstPersonHideGroomsChanged(IConsoleVariable* /*Variable*/)
{
    if(!GEngine)return;
    for(const FWorldContext& Context:GEngine->GetWorldContexts())
        if(UWorld* World=Context.World())
            for(TActorIterator<AFPSGAMECharacter> It(World);It;++It)
                if(auto* Body=It->FindComponentByClass<UFPSPlayerBodyComponent>())
                    Body->ApplyWorldBodyShadow();
}
static FAutoConsoleVariableRef CVarFirstPersonHideGrooms(
    TEXT("fps.body.FirstPersonHideGrooms"),
    GFirstPersonHideGrooms,
    TEXT("1 = disable local first-person head groom rendering, shadow, ray tracing and Niagara simulation (default).\n")
    TEXT("0 = keep first-person head grooms active for A/B testing."),
    FConsoleVariableDelegate::CreateStatic(&OnFirstPersonHideGroomsChanged),
    ECVF_Default);
}

namespace FPSBodyAppearance
{
TSharedPtr<FJsonObject> Object(const TSharedPtr<FJsonObject>& Parent,const FString& Key)
{const TSharedPtr<FJsonObject>* Value=nullptr;return Parent&&Parent->TryGetObjectField(Key,Value)?*Value:nullptr;}
FString Text(const TSharedPtr<FJsonObject>& Parent,const TCHAR* Key)
{FString Value;if(Parent)Parent->TryGetStringField(Key,Value);return Value;}
void Grooms(const TSharedPtr<FJsonObject>& Settings,TArray<TSharedPtr<FJsonObject>>& Out)
{
    const TArray<TSharedPtr<FJsonValue>>* Values=nullptr;
    if(Settings&&Settings->TryGetArrayField(TEXT("grooms"),Values))
        for(const auto& Value:*Values)if(Value->Type==EJson::Object)Out.Add(Value->AsObject());
}
void AssetPaths(const TSharedPtr<FJsonValue>& Value,TArray<FSoftObjectPath>& Out)
{
    if(!Value)return;
    if(Value->Type==EJson::String)
    {
        const FString Path=Value->AsString();
        if(Path.StartsWith(TEXT("/Game/"))||Path.StartsWith(TEXT("/Engine/")))Out.AddUnique(FSoftObjectPath(Path));
    }
    else if(Value->Type==EJson::Array)for(const auto& Child:Value->AsArray())AssetPaths(Child,Out);
    else if(Value->Type==EJson::Object)for(const auto& Child:Value->AsObject()->Values)
        if(Child.Key!=TEXT("body_variants"))AssetPaths(Child.Value,Out);
}
}

ULODSyncComponent* FPSBodyAppearance::AssembleHeadGrooms(USkeletalMeshComponent& Body,USkeletalMeshComponent& Head,
    const TArray<TSharedPtr<FJsonObject>>& GroomRecipes,int32 ScalpStart,TArray<TObjectPtr<UGroomComponent>>& HeadGrooms)
{
    // The native body graph already animates the entire neck/head chain.
    // The stock face post-process also has a procedural head movement IK:
    // disable that second skeletal driver only, retaining facial RigLogic.
    if(auto* Post=Head.GetPostProcessInstance())
        if(auto* HeadIK=FindFProperty<FBoolProperty>(Post->GetClass(),TEXT("EnableHeadMovementIK")))
            HeadIK->SetPropertyValue_InContainer(Post,false);
    Head.VisibilityBasedAnimTickOption=Body.VisibilityBasedAnimTickOption;
    TMap<FName,FLODMappingData> AuthoredGroomLODMapping;
    int32 GroomIndex=0;
    for(const auto& Recipe:GroomRecipes)
    {
        const bool Scalp=GroomIndex++>=ScalpStart;
        auto* Asset=Cast<UGroomAsset>(FSoftObjectPath(Text(Recipe,TEXT("asset"))).ResolveObject());
        auto* Binding=Cast<UGroomBindingAsset>(FSoftObjectPath(Text(Recipe,TEXT("binding"))).ResolveObject());
        if(!Asset||!Binding){UE_LOG(LogTemp,Error,TEXT("Groom unavailable for %s"),*Head.GetSkeletalMeshAsset()->GetName());continue;}
        auto* Groom=NewObject<UGroomComponent>(Body.GetOwner(),NAME_None,RF_Transient);
        const FString AssetStr=Text(Recipe,TEXT("asset"));
        if(Scalp)Groom->ComponentTags.Add(TEXT("HeadScalpHair"));
        if(AssetStr.Contains(TEXT("Eyelash")))Groom->ComponentTags.Add(TEXT("HeadEyelashes"));
        if(AssetStr.Contains(TEXT("Eyebrow")))Groom->ComponentTags.Add(TEXT("HeadEyebrows"));
        if(AssetStr.Contains(TEXT("Beard")))Groom->ComponentTags.Add(TEXT("HeadBeard"));
        Body.GetOwner()->AddInstanceComponent(Groom);Groom->SetupAttachment(&Head);
        Groom->SetGroomAsset(Asset,Binding,false);
        // MetaHuman assembly authors the local simulation frame separately
        // from the groom asset's per-group solver/constraint settings.
        if(const auto Setup=Object(Recipe,TEXT("simulation_setup")))
        {
            auto& NativeSetup=Groom->SimulationSettings.SimulationSetup;
            FString Bone;if(Setup->TryGetStringField(TEXT("local_bone"),Bone))NativeSetup.LocalBone=Bone;
            Setup->TryGetBoolField(TEXT("local_simulation"),NativeSetup.bLocalSimulation);
            double Linear=NativeSetup.LinearVelocityScale,Angular=NativeSetup.AngularVelocityScale;
            Setup->TryGetNumberField(TEXT("linear_velocity_scale"),Linear);
            Setup->TryGetNumberField(TEXT("angular_velocity_scale"),Angular);
            NativeSetup.LinearVelocityScale=Linear;NativeSetup.AngularVelocityScale=Angular;
        }
        const TArray<TSharedPtr<FJsonValue>>* GroomMaterials=nullptr;
        if(Recipe->TryGetArrayField(TEXT("materials"),GroomMaterials))
            for(int32 Index=0;Index<GroomMaterials->Num();++Index)
                if(auto* Material=Cast<UMaterialInterface>(FSoftObjectPath((*GroomMaterials)[Index]->AsString()).ResolveObject()))
                    Groom->SetMaterial(Index,Material);
        bool Simulate=false;const bool HasSimulationPolicy=Recipe->TryGetBoolField(TEXT("simulate"),Simulate);
        if(Simulate){Groom->AddCollisionComponent(&Body);Groom->ComponentTags.Add(TEXT("BodyHairSimulation"));}
        else if(HasSimulationPolicy)
        {
            Groom->SimulationSettings.bOverrideSettings=true;
            Groom->SimulationSettings.SolverSettings.bEnableSimulation=false;
        }
        Groom->bUseAttachParentBound=true;
        Groom->SetCollisionEnabled(ECollisionEnabled::NoCollision);Groom->SetGenerateOverlapEvents(false);
        Groom->PrecachePSOs();
        Groom->RegisterComponent();Groom->AddTickPrerequisiteComponent(&Head);HeadGrooms.Add(Groom);
        const TArray<TSharedPtr<FJsonValue>>* LODs=nullptr;
        if(Recipe->TryGetArrayField(TEXT("lod_mapping"),LODs))
        {
            FLODMappingData Mapping;for(const auto& LOD:*LODs)Mapping.Mapping.Add(static_cast<int32>(LOD->AsNumber()));
            AuthoredGroomLODMapping.Add(Groom->GetFName(),MoveTemp(Mapping));
        }
    }
    auto* AppearanceLODSync=NewObject<ULODSyncComponent>(Body.GetOwner(),NAME_None,RF_Transient);
    Body.GetOwner()->AddInstanceComponent(AppearanceLODSync);
    const int32 FaceLODs=FMath::Max(1,Head.GetSkeletalMeshAsset()->GetLODNum());
    const int32 BodyLODs=FMath::Max(1,Body.GetSkeletalMeshAsset()->GetLODNum());
    const int32 SyncLODs=FMath::Max(FaceLODs,BodyLODs);
    AppearanceLODSync->NumLODs=SyncLODs;
    AppearanceLODSync->ComponentsToSync.Add(FComponentSync(Body.GetFName(),ESyncOption::Drive));
    AppearanceLODSync->ComponentsToSync.Add(FComponentSync(Head.GetFName(),FaceLODs>1?ESyncOption::Drive:ESyncOption::Passive));
    // Different heads may supply different LOD counts. Match ranges without
    // forcing a nonexistent body or groom LOD when catalog entries change.
    const auto Mapping=[SyncLODs](int32 Count)
    {
        FLODMappingData Result;Count=FMath::Max(1,Count);
        for(int32 I=0;I<SyncLODs;++I)Result.Mapping.Add(FMath::RoundToInt(float(I*(Count-1))/FMath::Max(1,SyncLODs-1)));
        return Result;
    };
    FLODMappingData BodyMapping=Mapping(BodyLODs);
    FLODMappingData HeadMapping=Mapping(FaceLODs);
    // Keep customizable heads (e.g. Kaitlin LOD0 18.6k verts with 40 morphs) on LOD0 at close/medium distances so face morphs stay crisp.
    if(Head.GetSkeletalMeshAsset()->FindMorphTarget(TEXT("MFC_Face_1"))!=nullptr&&HeadMapping.Mapping.Num()>1)
    {
        HeadMapping.Mapping[0]=0;
        HeadMapping.Mapping[1]=0;
    }
    AppearanceLODSync->CustomLODMapping.Add(Body.GetFName(),BodyMapping);
    AppearanceLODSync->CustomLODMapping.Add(Head.GetFName(),HeadMapping);
    for(auto Groom:HeadGrooms)
    {
        AppearanceLODSync->ComponentsToSync.Add(FComponentSync(Groom->GetFName(),ESyncOption::Passive));
        const int32 GroomLODs=Groom->GetNumSyncLODs();
        const auto* Authored=AuthoredGroomLODMapping.Find(Groom->GetFName());
        const bool ValidAuthored=Authored&&Authored->Mapping.Num()==SyncLODs&&
            !Authored->Mapping.ContainsByPredicate([GroomLODs](int32 LOD){return LOD<0||LOD>=GroomLODs;});
        AppearanceLODSync->CustomLODMapping.Add(Groom->GetFName(),ValidAuthored?*Authored:Mapping(GroomLODs));
    }
    AppearanceLODSync->RegisterComponent();
    return AppearanceLODSync;
}

bool UFPSPlayerBodyComponent::IsWorldBodyPresentationHidden() const
{
    // Combat equipment remains visible on the fallback's animated hands.
    return FPSPlayerBodyWorldBodyHidden();
}
void UFPSPlayerBodyComponent::InitializeAppearanceFallback()
{
    if(!bInitialAppearancePending||InitialAppearanceFallback||!InitialAppearanceFallbackAsset)return;
    auto* Body=GetBodyMesh();if(!Body)return;
    InitialAppearanceFallback=NewObject<UFPSBodyWeaponMeshComponent>(GetOwner(),NAME_None,RF_Transient);
    GetOwner()->AddInstanceComponent(InitialAppearanceFallback);
    InitialAppearanceFallback->ComponentTags.Add(TEXT("InitialAppearanceFallback"));
    InitialAppearanceFallback->SetupAttachment(Body);
    InitialAppearanceFallback->SetSkeletalMeshAsset(InitialAppearanceFallbackAsset);
    InitialAppearanceFallback->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    InitialAppearanceFallback->SetGenerateOverlapEvents(false);
    InitialAppearanceFallback->SetOwnerNoSee(true);
    InitialAppearanceFallback->RegisterComponent();
    InitialAppearanceFallback->SetComponentTickEnabled(false);
    UpdateAppearanceFallbackVisibility();
}
void UFPSPlayerBodyComponent::UpdateAppearanceFallbackPose()
{
    if(!InitialAppearanceFallback||!bInitialAppearancePending)return;
    const auto* Body=GetBodyMesh();auto* Source=Body?Body->GetSkeletalMeshAsset():nullptr;
    if(!Source||!InitialAppearanceFallbackAsset)return;
    const auto& TargetRef=InitialAppearanceFallbackAsset->GetRefSkeleton();
    const auto& SourceRef=Source->GetRefSkeleton();
    const auto& Incoming=Body->GetComponentSpaceTransforms();
    if(FallbackPoseSource.Get()!=Source)
    {
        // Manny and the native bodies have different bind axes. LeaderPose/CopyPose
        // by bone name alone twists the fallback; remove the native bind rotation.
        TArray<FTransform> SourceBind=SourceRef.GetRefBonePose(),TargetBind=TargetRef.GetRefBonePose();
        for(int32 I=0;I<SourceBind.Num();++I)
            if(const int32 Parent=SourceRef.GetParentIndex(I);Parent!=INDEX_NONE)SourceBind[I]=SourceBind[I]*SourceBind[Parent];
        for(int32 I=0;I<TargetBind.Num();++I)
            if(const int32 Parent=TargetRef.GetParentIndex(I);Parent!=INDEX_NONE)TargetBind[I]=TargetBind[I]*TargetBind[Parent];
        FallbackBoneMap.SetNum(TargetBind.Num());FallbackBindCorrections.SetNum(TargetBind.Num());FallbackPose.SetNum(TargetBind.Num());
        for(int32 I=0;I<TargetBind.Num();++I)
        {
            const int32 Index=SourceRef.FindBoneIndex(TargetRef.GetBoneName(I));FallbackBoneMap[I]=Index;
            FallbackBindCorrections[I]=Index!=INDEX_NONE?SourceBind[Index].GetRotation().Inverse()*TargetBind[I].GetRotation():FQuat::Identity;
        }
        FallbackPoseSource=Source;
    }
    for(int32 I=0;I<FallbackPose.Num();++I)
    {
        const int32 Index=FallbackBoneMap[I];
        if(Incoming.IsValidIndex(Index))
            FallbackPose[I]=FTransform((Incoming[Index].GetRotation()*FallbackBindCorrections[I]).GetNormalized(),Incoming[Index].GetTranslation(),Incoming[Index].GetScale3D());
        else
        {
            const int32 Parent=TargetRef.GetParentIndex(I);
            FallbackPose[I]=Parent!=INDEX_NONE?TargetRef.GetRefBonePose()[I]*FallbackPose[Parent]:TargetRef.GetRefBonePose()[I];
        }
    }
    InitialAppearanceFallback->PublishMechanicalPose(FallbackPose);
}
void UFPSPlayerBodyComponent::UpdateAppearanceFallbackVisibility()
{
    if(!InitialAppearanceFallback)return;
    const bool Visible=bInitialAppearancePending&&!FPSPlayerBodyWorldBodyHidden();
    if(InitialAppearanceFallback->IsVisible()!=Visible)InitialAppearanceFallback->SetVisibility(Visible);
    if(InitialAppearanceFallback->bHiddenInGame==Visible)InitialAppearanceFallback->SetHiddenInGame(!Visible);
    FPSBodyEquipment::ApplyShadowFlags(InitialAppearanceFallback,Visible&&ShouldWorldBodyCastShadow());
    const auto ShadowType=UsesWarhammerFirstPersonPass()?EFirstPersonPrimitiveType::WorldSpaceRepresentation:EFirstPersonPrimitiveType::None;
    if(InitialAppearanceFallback->FirstPersonPrimitiveType!=ShadowType)InitialAppearanceFallback->SetFirstPersonPrimitiveType(ShadowType);
}
void UFPSPlayerBodyComponent::OnInitialHeadPoseReady()
{
    if(HeadMesh&&InitialHeadPoseHandle.IsValid())HeadMesh->UnregisterOnBoneTransformsFinalizedDelegate(InitialHeadPoseHandle);
    InitialHeadPoseHandle.Reset();bInitialHeadPoseReady=true;
    FinishInitialAppearance();
}
void UFPSPlayerBodyComponent::FinishInitialAppearance()
{
    if(!bInitialAppearancePending||!bInitialHeadPoseReady||AppearanceLoad.IsValid()||bAppearanceLoadFailed
        ||!bInitialOutfitReady||!bHeadEquipmentReady)return;
    auto* Modular=GetOwner()->FindComponentByClass<UFPSModularOutfitComponent>();
    if(Modular&&!Modular->IsWorldPresentationReady())return;
    bInitialAppearancePending=false;
    ApplyWorldBodyVisibility();
    UpdateOwnerVisibility();
    // Follow visibility now, rather than exposing a bare body until its next tick.
    if(Modular)Modular->RefreshWorldVisibility();
    if(InitialAppearanceFallback)
    {InitialAppearanceFallback->DestroyComponent();InitialAppearanceFallback=nullptr;}
    FallbackPoseSource.Reset();FallbackBoneMap.Reset();FallbackBindCorrections.Reset();FallbackPose.Reset();
}

FFPSBodyAppearance UFPSPlayerBodyComponent::ResolveAppearance(FFPSBodyAppearance Value) const
{
    using namespace FPSBodyAppearance;
    Value.Face.Sanitize();
    const auto Selected=ConfigurationForHead(Value.HeadId);
    const auto Heads=Object(Selected,TEXT("heads"));
    if(!Object(Heads,Value.HeadId.ToString()))Value.HeadId=FName(*Text(Selected,TEXT("default_head")));
    const auto Head=Object(Heads,Value.HeadId.ToString());
    const auto Hairs=Object(Head,TEXT("hair_styles"));
    if(!Object(Hairs,Value.HairId.ToString()))Value.HairId=FName(*Text(Head,TEXT("default_hair")));
    return Value;
}
bool UFPSPlayerBodyComponent::SetHeadAndHair(FName HeadId,FName HairId)
{
    if(!Character.IsValid()||!Character->IsLocallyControlled()||!Character->GetGameInstance())return false;
    FFPSBodyAppearance Requested;Requested.HeadId=HeadId;Requested.HairId=HairId;
    if(!(ResolveAppearance(Requested)==Requested))return false;
    auto* Profile=Character->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if(!Profile||!Profile->SetPlayerAppearance(HeadId,HairId))return false;
    RefreshAppearance(Profile);return true;
}
bool UFPSPlayerBodyComponent::SetFaceCustomization(FName HeadId,FName HairId,const FFPSFaceCustomization& Face)
{
    if(!Character.IsValid()||!Character->IsLocallyControlled()||!Character->GetGameInstance())return false;
    FFPSBodyAppearance Requested;Requested.HeadId=HeadId;Requested.HairId=HairId;Requested.Face=Face;
    Requested.Face.Sanitize();
    const FFPSBodyAppearance Resolved=ResolveAppearance(Requested);
    if(Resolved.HeadId!=HeadId)return false;
    auto* Profile=Character->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if(!Profile||!Profile->SetPlayerFaceCustomization(Resolved.HeadId,Resolved.HairId,Resolved.Face))return false;
    RefreshAppearance(Profile);return true;
}
void UFPSPlayerBodyComponent::RefreshAppearance(UColdSteelStatusModel* Profile)
{
    FFPSBodyAppearance Next;
    if(Profile){Next.HeadId=Profile->PlayerHeadId();Next.HairId=Profile->PlayerHairId();Next.Face=Profile->PlayerFaceCustomization();}
    Next=ResolveAppearance(Next);
    if(GetOwner()->HasAuthority()&&!(Next==ReplicatedAppearance))
    {ReplicatedAppearance=Next;GetOwner()->ForceNetUpdate();}
    if(GetNetMode()!=NM_DedicatedServer)ApplyAppearance(Next);
}
void UFPSPlayerBodyComponent::OnRep_Appearance()
{
    // The owning player's accepted local profile already drives its immediate preview.
    if(Character.IsValid()&&!Character->IsLocallyControlled())ApplyAppearance(ReplicatedAppearance);
}
void UFPSPlayerBodyComponent::ApplyAppearance(FFPSBodyAppearance Value)
{
    using namespace FPSBodyAppearance;
    auto* Body=GetBodyMesh();if(!Body||FPSPlayerBodyWorldBodySuppressed())return;
    Value=ResolveAppearance(Value);
    if(Value==AppliedAppearance&&(HeadMesh||AppearanceLoad.IsValid()||bAppearanceLoadFailed))return;
    const auto Selected=ConfigurationForHead(Value.HeadId);
    const bool bChangeBody=Selected!=Configuration;
    // Fast path: when only morph targets or eye/hair/skin colors changed on the same head & grooms, update in-place with zero rebuild.
    if(!bChangeBody&&HeadMesh&&!AppearanceLoad.IsValid()&&!bAppearanceLoadFailed
        &&Value.HeadId==AppliedAppearance.HeadId&&Value.HairId==AppliedAppearance.HairId
        &&Value.Face.EyebrowStyleId==AppliedAppearance.Face.EyebrowStyleId
        &&Value.Face.BeardStyleId==AppliedAppearance.Face.BeardStyleId)
    {
        AppliedAppearance=Value;
        if(FPSFaceCatalog::IsCustomizableHead(Value.HeadId))
        {
            FPSFaceCustomizationApply::ApplyAll(HeadMesh.Get(),Body,HeadGrooms,Value.Face);
            FPSFaceCustomizationApply::ApplyHeadEquipmentMorphTargets(HeadEquipment.Get(),Value.Face);
            if(FirstPersonLowerBody)FPSFaceCustomizationApply::ApplySkinTone(nullptr,FirstPersonLowerBody.Get(),Value.Face);
            if(auto* Modular=GetOwner()->FindComponentByClass<UFPSModularOutfitComponent>())
                Modular->SetFaceSkinTone(Value.Face);
        }
        return;
    }
    const auto Head=Object(Object(Selected,TEXT("heads")),Value.HeadId.ToString());
    AppliedAppearance=Value;bAppearanceLoadFailed=false;
    const uint32 Request=++AppearanceRequest;
    if(AppearanceLoad){AppearanceLoad->CancelHandle();AppearanceLoad.Reset();}
    if(bInitialAppearancePending)
    {
        bInitialHeadPoseReady=false;
        if(HeadMesh&&InitialHeadPoseHandle.IsValid())HeadMesh->UnregisterOnBoneTransformsFinalizedDelegate(InitialHeadPoseHandle);
        InitialHeadPoseHandle.Reset();
    }
    if(!Head)
    {bAppearanceLoadFailed=true;UE_LOG(LogTemp,Error,TEXT("Player head recipe unavailable: %s; complete fallback retained"),*Value.HeadId.ToString());return;}
    const FString MeshPath=Text(Head,TEXT("mesh"));
    const auto MaterialOverrides=Object(Head,TEXT("materials"));
    const bool bIsFemaleHead=FPSFaceCatalog::IsFemaleHead(Value.HeadId);
    TArray<TSharedPtr<FJsonObject>> GroomRecipes;Grooms(Head,GroomRecipes);
    if(const auto Eyebrows=Object(Head,TEXT("eyebrow_styles")))
    {
        const FString BrowKey=FPSFaceCatalog::EyebrowKey(Value.Face.EyebrowStyleId,bIsFemaleHead).ToString();
        auto BrowEntry=Object(Eyebrows,BrowKey);
        if(!BrowEntry)BrowEntry=Object(Eyebrows,TEXT("default"));
        Grooms(BrowEntry,GroomRecipes);
    }
    if(const auto Eyelashes=Object(Head,TEXT("eyelash_styles")))
    {
        const FString LashKey=FPSFaceCatalog::EyelashKey(Value.Face.BeardStyleId).ToString();
        auto LashEntry=Object(Eyelashes,LashKey);
        if(!LashEntry)LashEntry=Object(Eyelashes,TEXT("thick_curl"));
        Grooms(LashEntry,GroomRecipes);
    }
    if(const auto Beards=Object(Head,TEXT("beard_styles")))
    {
        const FString BeardKey=FPSFaceCatalog::BeardKey(Value.Face.BeardStyleId).ToString();
        Grooms(Object(Beards,BeardKey),GroomRecipes);
    }
    const int32 ScalpStart=GroomRecipes.Num();
    Grooms(Object(Object(Head,TEXT("hair_styles")),Value.HairId.ToString()),GroomRecipes);
    TArray<FSoftObjectPath> Paths;Paths.Add(FSoftObjectPath(MeshPath));
    TMap<FName,FSoftObjectPath> Materials;
    if(MaterialOverrides)for(const auto& Pair:MaterialOverrides->Values)
    {FSoftObjectPath Path(Pair.Value->AsString());Paths.AddUnique(Path);Materials.Add(FName(*Pair.Key),Path);}
    for(const auto& Recipe:GroomRecipes)
    {Paths.AddUnique(FSoftObjectPath(Text(Recipe,TEXT("asset"))));Paths.AddUnique(FSoftObjectPath(Text(Recipe,TEXT("binding"))));
        AssetPaths(Recipe->TryGetField(TEXT("materials")),Paths);}
    TArray<FSoftObjectPath> ViewWarmup;
    if(bChangeBody)
    {
        for(const auto& Entry:BodyConfigurations)if(Entry.Value==Selected)
            if(auto* Modular=GetOwner()->FindComponentByClass<UFPSModularOutfitComponent>())
                Modular->CollectBodyAssets(Entry.Key,Text(Selected,TEXT("body_mesh")),Paths,ViewWarmup);
        for(const TCHAR* Key:{TEXT("body_mesh"),TEXT("weapon_pose_reference_mesh")})
            Paths.AddUnique(FSoftObjectPath(Text(Selected,Key)));
        if(const auto Clips=Object(Selected,TEXT("clips")))for(const auto& Clip:Clips->Values)
            if(!Clip.Key.ToView().StartsWith(TEXT("Forge.")))AssetPaths(Clip.Value,Paths);
        const auto Outfits=Object(Selected,TEXT("outfits"));
        const auto Headwear=Object(Selected,TEXT("head_equipment"));
        const bool bOwner=Character->IsLocallyControlled();
        const auto& Worn=bOwner?LocalOutfit:ReplicatedOutfit;
        const auto* Shirt=Worn.FindByPredicate([](const FFPSBodyOutfitSlot& Entry){return Entry.Slot==7;});
        TSet<FSoftObjectPath> SelectedPaths;
        for(const auto& Slot:Worn)
        {
            if(Outfits)FPSBodyOutfitResources::GatherOutfit(Outfits->TryGetField(Slot.Definition.ToString()),Shirt?Shirt->Definition:NAME_None,SelectedPaths);
            if(const auto Hat=Object(Headwear,Slot.Definition.ToString()))
            {
                AssetPaths(Hat->TryGetField(TEXT("static_mesh")),Paths);
                AssetPaths(Hat->TryGetField(TEXT("skeletal_mesh")),Paths);
                if(bOwner)AssetPaths(Hat->TryGetField(TEXT("first_person_overlay")),Paths);
            }
        }
        for(const auto& Path:SelectedPaths)Paths.AddUnique(Path);
    }
    // Capture the required body paths before appending optional view assets.
    // The outfit component owns per-variant fallback, including R3 -> R2.
    auto Install=[this,Value,Request,MeshPath,GroomRecipes,Materials,ScalpStart,Selected,bChangeBody,Paths,
        bWarmView=!ViewWarmup.IsEmpty()]()
    {
        if(Request!=AppearanceRequest||!Character.IsValid())return;
        auto* Parent=GetBodyMesh();
        auto* Mesh=Cast<USkeletalMesh>(FSoftObjectPath(MeshPath).ResolveObject());
        if(!Parent||!Parent->GetSkeletalMeshAsset()||!Mesh)
        {UE_LOG(LogTemp,Error,TEXT("Player head/body unavailable: %s; complete presentation retained"),*MeshPath);AppearanceLoad.Reset();bAppearanceLoadFailed=true;return;}
        for(const auto& Path:Paths)if(Path.IsValid()&&!Path.ResolveObject())
        {UE_LOG(LogTemp,Error,TEXT("Player appearance unavailable: %s; complete presentation retained"),*Path.ToString());AppearanceLoad.Reset();bAppearanceLoadFailed=true;return;}
        if(bChangeBody)
        {
            if(auto* Modular=GetOwner()->FindComponentByClass<UFPSModularOutfitComponent>())Modular->ResetBodyPresentation();
            if(FirstPersonLowerBody){FirstPersonLowerBody->DestroyComponent();FirstPersonLowerBody=nullptr;}
            bLowerBodyRequested=false;
            ClearHeadEquipment();ClearMotion();ClearFloatingBook();
            for(const auto& Original:OriginalMaterials)if(IsValid(Original.Key))
                for(int32 Index=0;Index<Original.Value.Materials.Num();++Index)
                    Original.Key->SetMaterial(Index,Original.Value.Materials[Index]);
            OriginalMaterials.Reset();
            // Cancel the old-rig load before replacing its skeletal leader.
            ClearOutfitPresentation();
            Parent->EmptyOverrideMaterials();
            DeathCameraTracks[0].Reset();DeathCameraTracks[1].Reset();
            Configuration=Selected;
            if(auto* Modular=GetOwner()->FindComponentByClass<UFPSModularOutfitComponent>())Modular->SetBodyType(GetBodyType());
            InitializeDeathPresentation();InitializeBody(false);
            RebuildWeapons(Character->IsLocallyControlled()?LocalWeapons:ReplicatedWeapons);
            ApplyOutfit(Character->IsLocallyControlled()?LocalOutfit:ReplicatedOutfit);
            RefreshEquipment();
        }
        UpdateHeadEquipment(HeadEquipmentDefinition);
        // All requested assets stay held until the replacement components own them.
        if(AppearanceLODSync)AppearanceLODSync->DestroyComponent();
        for(auto Groom:HeadGrooms)if(Groom)Groom->DestroyComponent();HeadGrooms.Reset();
        if(HeadMesh&&InitialHeadPoseHandle.IsValid())HeadMesh->UnregisterOnBoneTransformsFinalizedDelegate(InitialHeadPoseHandle);
        InitialHeadPoseHandle.Reset();
        if(HeadMesh)HeadMesh->DestroyComponent();
        HeadMesh=NewObject<USkeletalMeshComponent>(GetOwner(),NAME_None,RF_Transient);
        GetOwner()->AddInstanceComponent(HeadMesh);HeadMesh->SetupAttachment(Parent);
        HeadMesh->SetSkeletalMeshAsset(Mesh);HeadMesh->SetRelativeTransform(FTransform::Identity);
        HeadMesh->SkinCacheUsage.Init(ESkinCacheUsage::Enabled,FMath::Max(1,Mesh->GetLODNum()));
        for(const auto& Pair:Materials)
            if(auto* Material=Cast<UMaterialInterface>(Pair.Value.ResolveObject()))
                HeadMesh->SetMaterialByName(Pair.Key,Material);
        HeadMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);HeadMesh->SetGenerateOverlapEvents(false);
        HeadMesh->SetAnimationMode(EAnimationMode::AnimationBlueprint);
        HeadMesh->SetAnimInstanceClass(UFPSPlayerHeadAnimInstance::StaticClass());
        HeadMesh->RegisterComponent();HeadMesh->AddTickPrerequisiteComponent(Parent);
        AppearanceLODSync=AssembleHeadGrooms(*Parent,*HeadMesh,GroomRecipes,ScalpStart,HeadGrooms);
        if(FPSFaceCatalog::IsCustomizableHead(Value.HeadId))
        {
            FPSFaceCustomizationApply::ApplyAll(HeadMesh.Get(),Parent,HeadGrooms,Value.Face);
            FPSFaceCustomizationApply::ApplyHeadEquipmentMorphTargets(HeadEquipment.Get(),Value.Face);
            if(FirstPersonLowerBody)FPSFaceCustomizationApply::ApplySkinTone(nullptr,FirstPersonLowerBody.Get(),Value.Face);
            if(auto* Modular=GetOwner()->FindComponentByClass<UFPSModularOutfitComponent>())
                Modular->SetFaceSkinTone(Value.Face);
        }
        UpdateAppearanceVisibility();
        // Re-evaluate current equipment and toggles while the stream still
        // owns the prefetched resources, even if they changed during loading.
        if(bWarmView)
            if(auto* Modular=GetOwner()->FindComponentByClass<UFPSModularOutfitComponent>())
                Modular->RefreshSources(true);
        // Streaming completion alone does not mean CopyPose has evaluated. Reveal
        // the initial assembly from the head's first finalized pose, not a timer.
        // Later changes keep the previous complete appearance during streaming.
        if(bInitialAppearancePending)
            InitialHeadPoseHandle=HeadMesh->RegisterOnBoneTransformsFinalizedDelegate(
                FOnBoneTransformsFinalizedMultiCast::FDelegate::CreateUObject(this,&ThisClass::OnInitialHeadPoseReady));
        AppearanceLoad.Reset();
    };
    for(const FSoftObjectPath& Path:ViewWarmup)Paths.AddUnique(Path);
    AppearanceLoad=UAssetManager::GetStreamableManager().RequestAsyncLoad(MoveTemp(Paths),
        FStreamableDelegate::CreateWeakLambda(this,MoveTemp(Install)));
}
void UFPSPlayerBodyComponent::UpdateAppearanceVisibility()
{
    // Possession can arrive after appearance streaming. Recreate only on that
    // ownership transition so a joining owner also gets the optical layer.
    if(Character.IsValid()&&!HeadEquipmentKey.IsEmpty()&&
       HeadEquipmentKey.EndsWith(TEXT("|owner"))!=Character->IsLocallyControlled())
        UpdateHeadEquipment(HeadEquipmentDefinition);
    const auto* Body=GetBodyMesh();if(!Body)return;
    const bool Visible=Body->IsVisible()&&!Body->bHiddenInGame;
    const bool HideHead=Body->bOwnerNoSee||((IsDeathViewActive()||UHorseRiderComponent::IsRiding(Character.Get()))&&!IsThirdPersonViewEnabled());
    const bool bSuppressLocalFirstPersonGrooms=HideHead&&!bMirrorReflectionActive&&Character.IsValid()&&Character->IsLocallyControlled()&&FPSBodyAppearanceCVars::GFirstPersonHideGrooms!=0;
    const bool bCast=ShouldWorldBodyCastShadow()&&!bInitialAppearancePending;
    // Also apply this on asynchronous headwear completion between camera changes.
    const auto ShadowType=UsesWarhammerFirstPersonPass()?EFirstPersonPrimitiveType::WorldSpaceRepresentation:EFirstPersonPrimitiveType::None;
    TArray<UPrimitiveComponent*> Parts;if(HeadMesh)Parts.Add(HeadMesh);
    if(HeadEquipment)Parts.Add(HeadEquipment);
    for(auto* Part:Parts)
    {
        const bool bHiddenByHelmet=(bHeadEquipmentHidesHead&&Part==HeadMesh)||(bHeadEquipmentCoversHair&&Part->ComponentHasTag(TEXT("HeadScalpHair")));
        const bool PartVisible=Visible&&!bHiddenByHelmet;
        FPSBodyEquipment::ApplyOwnerVisibilityFlags(Part,false,HideHead);
        FPSBodyEquipment::ApplyShadowFlags(Part,PartVisible&&bCast);
        if(Part->bVisibleInRayTracing!=Body->bVisibleInRayTracing)Part->SetVisibleInRayTracing(Body->bVisibleInRayTracing);
        if(Part->FirstPersonPrimitiveType!=ShadowType)Part->SetFirstPersonPrimitiveType(ShadowType);
        if(Part->IsVisible()!=PartVisible)Part->SetVisibility(PartVisible);
        if(Part->bHiddenInGame==PartVisible)Part->SetHiddenInGame(!PartVisible);
        if(auto* Dynamic=Cast<UFPSHeadEquipmentMeshComponent>(Part))
            Dynamic->SetDynamicsVisible(PartVisible&&(!HideHead||!Character.IsValid()||!Character->IsLocallyControlled()||ShouldWorldBodyCastShadow()));
    }
    for(auto Groom:HeadGrooms)
    {
        if(!Groom)continue;
        const bool bCoveredByHelmet=bHeadEquipmentHidesHead||(bHeadEquipmentCoversHair&&(Groom->ComponentHasTag(TEXT("HeadScalpHair"))||Groom->ComponentHasTag(TEXT("HeadBeard"))));
        const bool bGroomVisible=Visible&&!bSuppressLocalFirstPersonGrooms&&!bCoveredByHelmet;
        FPSBodyEquipment::ApplyOwnerVisibilityFlags(Groom,false,HideHead);
        FPSBodyEquipment::ApplyShadowFlags(Groom,bGroomVisible&&bCast);
        if(Groom->bVisibleInRayTracing!=bGroomVisible)
        {
            Groom->bVisibleInRayTracing=bGroomVisible;
            Groom->MarkRenderStateDirty();
        }
        if(Groom->IsVisible()!=bGroomVisible)Groom->SetVisibility(bGroomVisible);
        if(Groom->bHiddenInGame==bGroomVisible)Groom->SetHiddenInGame(!bGroomVisible);
        if(!bGroomVisible)
        {
            for(uint32 Group=0,Count=Groom->GetGroupCount();Group<Count;++Group)
                if(UNiagaraComponent* NC=Groom->GetNiagaraComponent(static_cast<int32>(Group)))
                {
                    if(NC->IsActive())NC->DeactivateImmediate();
                    if(NC->IsComponentTickEnabled())NC->SetComponentTickEnabled(false);
                }
            if(Groom->IsComponentTickEnabled())Groom->SetComponentTickEnabled(false);
        }
        else
        {
            const bool bWasSuppressed=!Groom->IsComponentTickEnabled();
            if(bWasSuppressed)Groom->SetComponentTickEnabled(true);
            if(bWasSuppressed&&Groom->ComponentHasTag(TEXT("BodyHairSimulation")))
            {
                for(uint32 Group=0,Count=Groom->GetGroupCount();Group<Count;++Group)
                    if(UNiagaraComponent* NC=Groom->GetNiagaraComponent(static_cast<int32>(Group)))
                    {
                        NC->SetComponentTickEnabled(true);
                        if(!NC->IsActive())NC->Activate(/*bReset=*/true);
                    }
                Groom->ResetSimulation();
            }
        }
    }
    if(HeadMesh)HeadMesh->VisibilityBasedAnimTickOption=Body->VisibilityBasedAnimTickOption;
    if(auto* SkelHeadEq=Cast<USkeletalMeshComponent>(HeadEquipment))SkelHeadEq->VisibilityBasedAnimTickOption=Body->VisibilityBasedAnimTickOption;
}
