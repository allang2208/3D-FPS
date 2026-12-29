#include "FPSOwnerRobeDrape.h"
#include "FPSOwnerHemJump.h"
#include "FPSOutfitStairVisibility.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "UObject/SoftObjectPath.h"

namespace FPSOwnerSkirt
{
static TAutoConsoleVariable<int32> Enabled(TEXT("fps.Outfit.BlueMageHem"),1,
    TEXT("First person only. 0: original skirt; 1: view-weighted cloth folds."),ECVF_Default);
}

bool FFPSOwnerRobeDrape::Select(FString& Key,bool bOwnerBody,FName ShirtId,const TSet<FString>& Failed)
{
    static const FName Blue(TEXT("ue_blue_mage_robe"));
    if(!bOwnerBody||ShirtId!=Blue||FPSOwnerSkirt::Enabled.GetValueOnGameThread()==0)return false;
    FString Variant=Key+TEXT("|BlueOwnerHem1");
    if(Failed.Contains(Variant))return false;
    Key=MoveTemp(Variant);
    return true;
}

const FSoftObjectPath& FFPSOwnerRobeDrape::MaterialPath()
{
    static const FSoftObjectPath Path(TEXT("/Game/Characters/ModularOutfit20260924/Wardrobe20261226/SoftRobeViewR1/M_SoftRobe_Blue_OwnerSkirt.M_SoftRobe_Blue_OwnerSkirt"));
    return Path;
}

void FFPSOwnerRobeDrape::Attach(FFPSRobeHemEnvelope& Hem)
{
    auto* Part=Hem.Garment.Get();
    const auto* Pawn=Part?Cast<APawn>(Part->GetOwner()):nullptr;
    if(!Hem.bReady||!Pawn||!Pawn->IsLocallyControlled())return;
    auto* Surface=Cast<UMaterialInterface>(MaterialPath().ResolveObject());
    if(!Surface)return;
    // Bind the rendered skirt only. Both body-specific meshes share the
    // original material. Never modify the hidden simulation proxy or legs.
    const int32 Slot=Part->GetMaterialIndex(TEXT("RobeSkirt"));
    if(Slot==INDEX_NONE)return;
    const auto* Original=Part->GetMaterial(Slot);
    if(!Original||!Original->GetName().StartsWith(TEXT("M_BlueMage_Skirt_")))return;
    auto Driver=MakeShared<FFPSOwnerRobeDrape>();
    Driver->Pelvis=Part->GetBoneIndex(TEXT("pelvis"));
    Driver->Left=Part->GetBoneIndex(TEXT("calf_l"));
    Driver->Right=Part->GetBoneIndex(TEXT("calf_r"));
    if(Driver->Pelvis==INDEX_NONE||Driver->Left==INDEX_NONE||Driver->Right==INDEX_NONE)return;
    Driver->Material=Part->CreateDynamicMaterialInstance(Slot,Surface);
    if(Driver->Material.IsValid())Hem.OwnerDetail=MoveTemp(Driver);
}

void FFPSOwnerRobeDrape::Commit(const FLinearColor& Pose,const FLinearColor& Response,
    const FLinearColor& Heading,bool bReset)
{
    auto* MID=Material.Get();
    if(!MID)return;
    static const FName Keys[]={TEXT("OwnerSkirtPose"),TEXT("OwnerSkirtLoad"),TEXT("OwnerSkirtForward"),
        TEXT("OwnerSkirtPreviousPose"),TEXT("OwnerSkirtPreviousLoad"),TEXT("OwnerSkirtPreviousForward")};
    const FLinearColor Values[]={Pose,Response,Heading,bReset?Pose:Last[0],
        bReset?Response:Last[1],bReset?Heading:Last[2]};
    for(int32 I=0;I<6;++I)
    {
        if(!bReset&&Last[I].Equals(Values[I],.0001f))continue;
        MID->SetVectorParameterValue(Keys[I],Values[I]);
        Last[I]=Values[I];
    }
}

void FFPSOwnerRobeDrape::Update(const FFPSRobeHemEnvelope& Hem,float Delta)
{
    auto* Part=Hem.Garment.Get();
    const auto* Pawn=Part?Cast<APawn>(Part->GetOwner()):nullptr;
    const auto* Controller=Pawn?Cast<APlayerController>(Pawn->GetController()):nullptr;
    const auto* Camera=Controller?Controller->PlayerCameraManager.Get():nullptr;
    const bool Visible=Camera&&Pawn->IsLocallyControlled()&&Hem.Strength>0.f&&Material.IsValid();
    auto Sleep=[&]()
    {
        if(bActive)Commit(FLinearColor::Transparent,FLinearColor::Transparent,FLinearColor::Transparent,true);
        Blend=0.f;bActive=false;
    };
    if(!Visible){Sleep();return;}
    if(Delta<=UE_SMALL_NUMBER)return;
    // Increase detail as the lower edge of the view reaches the robe.
    // Nothing here suspends the base cloth or its calf/boot coverage.
    const float FoVBias=FMath::Clamp((Camera->GetFOVAngle()-90.f)*.0025f,-.10f,.09f);
    const float Down=-float(Camera->GetCameraRotation().Vector().Z);
    const float Goal=FMath::SmoothStep(.23f,.73f,Down+FoVBias);
    Blend=FMath::FInterpTo(Blend,Goal,Delta,13.f);
    if(Blend<.001f&&Goal<.001f){Sleep();return;}

    const auto& Bones=Part->GetComponentSpaceTransforms();
    if(!Bones.IsValidIndex(Pelvis)||!Bones.IsValidIndex(Left)||!Bones.IsValidIndex(Right)){Sleep();return;}
    const FVector Heading=Part->GetComponentTransform().TransformVectorNoScale(FVector::RightVector).GetSafeNormal2D();
    if(Heading.IsNearlyZero()){Sleep();return;}
    const FVector Location=Pawn->GetActorLocation(),Velocity=Pawn->GetVelocity();
    const bool bUseJump=FFPSOwnerHemJump::Enabled();
    const bool Reset=!bActive||bUseJump!=bSmooth||Delta>.15f||(Location-PreviousLocation).SizeSquared()>250.f*250.f;
    bSmooth=bUseJump;
    const float Scale=FMath::Clamp(Hem.Scale,.65f,1.35f);
    const FVector Hip=Bones[Pelvis].GetLocation();
    auto Bend=[&](int32 Id)
    {
        const FVector Knee=(Bones[Id].GetLocation()-Hip)/Scale;
        return FMath::Clamp(float((Knee.Y+1.)/34.+FMath::Max(0.,Knee.Z+35.)/55.),0.f,1.f);
    };
    // A quarter turn from the sample's +X axis is the native +Y front.
    // Reuse the two adjacent front panels of the 64-point cloth envelope.
    auto Stretch=[&](int32 A)
    {
        const int32 I=FFPSRobeHemEnvelope::RingPoints+A;
        const FVector BendDelta=Hem.SimulationResidual[I]-Hem.SimulationResidual[I+FFPSRobeHemEnvelope::RingPoints];
        return FMath::Clamp(float(BendDelta.Size())*Part->ClothBlendWeight/(10.f*Scale),0.f,1.f);
    };
    const float Spin=Reset?0.f:FMath::Clamp(float(FVector::CrossProduct(PreviousHeading,Heading).Z)/Delta*.28f,-1.f,1.f);
    const FVector Acceleration=Reset||bSmooth?FVector::ZeroVector:(Velocity-PreviousVelocity)/Delta;
    const float Stop=FMath::Clamp(float(Acceleration.Size2D()*.00042+FMath::Abs(Acceleration.Z)*.00014),0.f,1.f);
    const FVector3f Pose(Bend(Left),Bend(Right),-Spin);
    const FVector3f Impact(Stretch(2),Stretch(6),Stop);
    if(Reset)
    {
        Motion=Pose;Speed=FVector3f::ZeroVector;Load=Impact;
        PriorMotion=Motion;PriorLoad=Load;StepVelocity=Velocity;
        Remaining=0.f;Jump={};Jump.FilteredZ=Velocity.Z;
    }
    else if(bSmooth)
    {
        constexpr float Dt=FFPSViewClothJump::Step;
        Remaining=FMath::Min(Remaining+Delta,12.f*Dt);
        while(Remaining>=Dt)
        {
            Remaining-=Dt;
            const float T=FMath::Clamp(1.f-Remaining/Delta,0.f,1.f);
            const FVector Sample=FMath::Lerp(PreviousVelocity,Velocity,double(T));
            const double LastZ=Jump.FilteredZ;
            const float Weight=Jump.Advance(Sample.Z,Dt);
            const double Transfer=FMath::Lerp(1.0,FFPSViewClothJump::JumpShare/FFPSViewClothJump::NormalShare,double(Weight));
            const double Vertical=FMath::Abs(Jump.FilteredZ-LastZ)*Transfer;
            const double Drive=((Sample-StepVelocity).Size2D()*.00042+Vertical*.00014)/Dt;
            StepVelocity=Sample;

            // Round the upper end of the compression response. Preserve
            // small changes of stride and keep the original material range.
            const double Extra=FMath::Max(0.0,Drive-.65);
            FVector3f Target=FMath::Lerp(PreviousImpact,Impact,T);
            Target.Z=float(FMath::Min(.65,Drive)+.35*Extra/FMath::Sqrt(.35*.35+Extra*Extra));
            PriorMotion=Motion;
            PriorLoad=Load;
            Speed+=Dt*((FMath::Lerp(PreviousPose,Pose,T)-Motion)*228.f-Speed*17.5f);
            Motion+=Speed*Dt;
            Load=FMath::Lerp(Load,Target,1.f-FMath::Exp(-12.f*Dt));
        }
    }
    else
    {
        const int32 Steps=FMath::Clamp(FMath::CeilToInt(Delta*90.f),1,14);
        const float Dt=Delta/Steps;
        for(int32 I=0;I<Steps;++I)
        {
            Speed+=Dt*((Pose-Motion)*228.f-Speed*17.5f);
            Motion+=Speed*Dt;
        }
        Load=FMath::Lerp(Load,Impact,1.f-FMath::Exp(-12.f*Delta));
    }
    // Previous-frame uniforms follow the last displayed pose, not the last
    // physics substep. Keep the actual heading and boot envelope current.
    const float Alpha=Remaining/FFPSViewClothJump::Step;
    const FVector3f Shown=bSmooth?FMath::Lerp(PriorMotion,Motion,Alpha):Motion;
    const FVector3f Response=bSmooth?FMath::Lerp(PriorLoad,Load,Alpha):Load;
    Commit(FLinearColor(FMath::Clamp(Shown.X,0.f,1.f),FMath::Clamp(Shown.Y,0.f,1.f),
        FMath::Clamp(Shown.Z,-1.f,1.f),Blend),
        FLinearColor(Response.X,Response.Y,Response.Z,Hem.StairBlend),FLinearColor(Heading.X,Heading.Y,Scale,0.f),Reset);
    PreviousPose=Pose;PreviousImpact=Impact;
    PreviousHeading=Heading;PreviousVelocity=Velocity;PreviousLocation=Location;bActive=true;
}
