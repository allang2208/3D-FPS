#include "FPSPlayerBodyComponent.h"
#include "FPSFaceCustomizationApply.h"
#include "FPSPlayerHeadAnimInstance.h"
#include "FPSHeadEquipmentMeshComponent.h"
#include "../UI/FPSHelmetVisorWidget.h"
#include "../FPSGAMECharacter.h"
#include "../FPSGAMEPlayerController.h"
#include "GameFramework/HUD.h"
#include "GameFramework/PlayerController.h"
#include "Engine/Texture2D.h"
#include "Materials/MaterialInterface.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Dom/JsonObject.h"

namespace FPSHeadEquipment
{
TSharedPtr<FJsonObject> Object(const TSharedPtr<FJsonObject>& Root,const FString& Key)
{const TSharedPtr<FJsonObject>* Value=nullptr;return Root&&Root->TryGetObjectField(Key,Value)?*Value:nullptr;}
FString Text(const TSharedPtr<FJsonObject>& Root,const TCHAR* Key)
{FString Value;if(Root)Root->TryGetStringField(Key,Value);return Value;}
float Number(const TSharedPtr<FJsonObject>& Root,const TCHAR* Key,float Default)
{double Value=Default;if(Root)Root->TryGetNumberField(Key,Value);return float(Value);}
FVector Vector(const TSharedPtr<FJsonObject>& Root,const TCHAR* Key,const FVector& Default)
{
    const TArray<TSharedPtr<FJsonValue>>* Values=nullptr;
    return Root&&Root->TryGetArrayField(Key,Values)&&Values->Num()==3
        ?FVector((*Values)[0]->AsNumber(),(*Values)[1]->AsNumber(),(*Values)[2]->AsNumber()):Default;
}
}
void UFPSPlayerBodyComponent::ClearHeadEquipment()
{
    bHeadEquipmentReady=true;
    ++HeadEquipmentRequest;
    if(HeadEquipmentLoad){HeadEquipmentLoad->CancelHandle();HeadEquipmentLoad.Reset();}
    if(HeadEquipment){HeadEquipment->DestroyComponent();HeadEquipment=nullptr;}
    if(HelmetVisor){HelmetVisor->RemoveFromParent();HelmetVisor=nullptr;}
    HeadEquipmentKey.Reset();bHeadEquipmentCoversHair=false;bHeadEquipmentHidesHead=false;
}
bool UFPSPlayerBodyComponent::ShouldShowHelmetVisor() const
{
    if(!HelmetVisor||!Character.IsValid()||!Character->IsLocallyControlled()||
       IsThirdPersonViewEnabled()||IsDeathViewActive()||Character->IsHidden()||IsWorkstationIdle())
        return false;
    const auto* PC=Cast<AFPSGAMEPlayerController>(Character->GetController());
    if(!PC||PC->GetViewTarget()!=Character.Get()||PC->IsFaceCustomizerOpen())
        return false;
    if(PC->MyHUD&&!PC->MyHUD->bShowHUD)
        return false;
    return true;
}
void UFPSPlayerBodyComponent::UpdateHeadEquipment(FName Definition)
{
    using namespace FPSHeadEquipment;
    HeadEquipmentDefinition=Definition;
    auto* Body=GetBodyMesh();if(!Body||GetNetMode()==NM_DedicatedServer)return;
    // AppliedAppearance may already name the target of an asynchronous body swap.
    // Fit headwear to the still-displayed rig until the new body is committed.
    const auto Heads=Object(Configuration,TEXT("heads"));
    const FName Head=Object(Heads,AppliedAppearance.HeadId.ToString())?AppliedAppearance.HeadId:FName(*Text(Configuration,TEXT("default_head")));
    const auto Recipe=Object(Object(Configuration,TEXT("head_equipment")),Definition.ToString());
    const auto Fit=Object(Object(Recipe,TEXT("fits")),Head.ToString());
    if(!Recipe||!Fit)
    {ClearHeadEquipment();bHeadEquipmentReady=!Recipe;UpdateAppearanceVisibility();return;}
    const bool bLocalOwner=Character.IsValid()&&Character->IsLocallyControlled();
    const FString Key=Definition.ToString()+TEXT("|")+Head.ToString()+(bLocalOwner?TEXT("|owner"):TEXT("|world"));
    if(Key==HeadEquipmentKey)return;
    bHeadEquipmentReady=false;
    HeadEquipmentKey=Key;const uint32 Request=++HeadEquipmentRequest;
    if(HeadEquipmentLoad){HeadEquipmentLoad->CancelHandle();HeadEquipmentLoad.Reset();}
    const FString SkeletalPath=Text(Recipe,TEXT("skeletal_mesh")),StaticPath=Text(Recipe,TEXT("static_mesh"));
    const FString Path=SkeletalPath.IsEmpty()?StaticPath:SkeletalPath;
    if(Path.IsEmpty())return;
    const FString VisorPath=Character.IsValid()&&Character->IsLocallyControlled()
        ?Text(Recipe,TEXT("first_person_overlay")):FString();
    TArray<FSoftObjectPath> Assets{FSoftObjectPath(Path)};
    if(!VisorPath.IsEmpty())Assets.Add(FSoftObjectPath(VisorPath));
    HeadEquipmentLoad=UAssetManager::GetStreamableManager().RequestAsyncLoad(Assets,
        FStreamableDelegate::CreateWeakLambda(this,[this,Request,Recipe,Fit,Path,SkeletalPath,VisorPath]()
    {
        if(Request!=HeadEquipmentRequest)return;
        auto* Parent=GetBodyMesh();if(!Parent)return;
        bool bFollowBodyPose=false;
        Recipe->TryGetBoolField(TEXT("follow_body_pose"),bFollowBodyPose);
        UMeshComponent* Part=nullptr;
        if(!SkeletalPath.IsEmpty()&&bFollowBodyPose)
        {
            if(auto* Mesh=Cast<USkeletalMesh>(FSoftObjectPath(Path).ResolveObject()))
            {
                auto* Skel=NewObject<USkeletalMeshComponent>(GetOwner(),NAME_None,RF_Transient);
                Skel->SkinCacheUsage.Init(ESkinCacheUsage::Enabled,FMath::Max(1,Mesh->GetLODNum()));
                Skel->SetSkeletalMeshAsset(Mesh);
                Skel->SetAnimationMode(EAnimationMode::AnimationBlueprint);
                Skel->SetAnimInstanceClass(UFPSPlayerHeadAnimInstance::StaticClass());
                Part=Skel;
            }
        }
        else if(!SkeletalPath.IsEmpty())
        {
            if(auto* Mesh=Cast<USkeletalMesh>(FSoftObjectPath(Path).ResolveObject()))
            {auto* Dynamic=NewObject<UFPSHeadEquipmentMeshComponent>(GetOwner(),NAME_None,RF_Transient);Dynamic->SetSkinnedAssetAndUpdate(Mesh);Part=Dynamic;}
        }
        else if(auto* Mesh=Cast<UStaticMesh>(FSoftObjectPath(Path).ResolveObject()))
        {auto* Static=NewObject<UStaticMeshComponent>(GetOwner(),NAME_None,RF_Transient);Static->SetStaticMesh(Mesh);Part=Static;}
        if(!Part){UE_LOG(LogTemp,Warning,TEXT("Head equipment unavailable: %s"),*Path);HeadEquipmentLoad.Reset();return;}
        const FString Bone=Text(Recipe,TEXT("attach_bone"));
        GetOwner()->AddInstanceComponent(Part);Part->ComponentTags.Add(TEXT("HeadEquipment"));
        if(bFollowBodyPose&&!SkeletalPath.IsEmpty())
        {
            Part->SetupAttachment(Parent);
            Part->SetRelativeTransform(FTransform::Identity);
        }
        else
        {
            Part->SetupAttachment(Parent,Bone.IsEmpty()?FName(TEXT("head")):FName(*Bone));
            const FVector Location=Vector(Fit,TEXT("location"),FVector::ZeroVector);
            const FVector Rotation=Vector(Fit,TEXT("rotation"),FVector::ZeroVector);
            const FVector Scale=Vector(Fit,TEXT("scale"),FVector::OneVector);
            Part->SetRelativeTransform(FTransform(FRotator(Rotation.X,Rotation.Y,Rotation.Z),Location,Scale));
        }
        Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);Part->SetGenerateOverlapEvents(false);Part->SetVisibility(false);
        Part->SetReceivesDecals(false);Part->bAffectDistanceFieldLighting=false;Part->bAffectDynamicIndirectLighting=false;
        Part->SetVisibleInRayTracing(Parent->bVisibleInRayTracing);
        Part->RegisterComponent();Part->AddTickPrerequisiteComponent(Parent);
        FPSFaceCustomizationApply::ApplyHeadEquipmentMorphTargets(Part,AppliedAppearance.Face);
        if(auto* Dynamic=Cast<UFPSHeadEquipmentMeshComponent>(Part))
        {
            TArray<FName> Bones;const TArray<TSharedPtr<FJsonValue>>* Names=nullptr;
            if(Recipe->TryGetArrayField(TEXT("tip_bones"),Names))for(const auto& Name:*Names)Bones.Add(FName(*Name->AsString()));
            Dynamic->ConfigureTip(Bones,Number(Recipe,TEXT("tip_limit_degrees"),10.f),Number(Recipe,TEXT("tip_frequency_hz"),2.5f),Number(Recipe,TEXT("tip_damping"),.6f));
        }
        if(HeadEquipment)HeadEquipment->DestroyComponent();HeadEquipment=Part;
        if(HelmetVisor){HelmetVisor->RemoveFromParent();HelmetVisor=nullptr;}
        bHeadEquipmentCoversHair=false;Recipe->TryGetBoolField(TEXT("covers_scalp_hair"),bHeadEquipmentCoversHair);
        bHeadEquipmentHidesHead=false;Recipe->TryGetBoolField(TEXT("hide_head_mesh"),bHeadEquipmentHidesHead);
        if(!VisorPath.IsEmpty()&&Character.IsValid()&&Character->IsLocallyControlled())
        {
            auto* PC=Cast<APlayerController>(Character->GetController());
            auto* Surface=FSoftObjectPath(VisorPath).ResolveObject();
            if(PC&&Surface&&(Surface->IsA<UTexture2D>()||Surface->IsA<UMaterialInterface>()))
            {
                HelmetVisor=CreateWidget<UFPSHelmetVisorWidget>(PC);
                if(HelmetVisor){HelmetVisor->Configure(this,Surface);HelmetVisor->AddToPlayerScreen(15);}
            }
        }
        HeadEquipmentLoad.Reset();bHeadEquipmentReady=true;UpdateAppearanceVisibility();
    }));
}
