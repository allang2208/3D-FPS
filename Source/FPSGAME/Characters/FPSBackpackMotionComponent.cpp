#include "FPSBackpackMotionComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Dom/JsonObject.h"
#include "HAL/IConsoleManager.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "RHI.h"
#include <cmath>

namespace FPSBackpackMotion
{
TAutoConsoleVariable<float> Strength(TEXT("fps.Backpack.Sway"),1.f,
    TEXT("Backpack cosmetic inertia strength, 0..1. Does not affect inventory or collision."),ECVF_Default);
FVector Vector(const TSharedPtr<FJsonObject>& Json,const TCHAR* Key,const FVector& Fallback)
{
    const TArray<TSharedPtr<FJsonValue>>* Values=nullptr;
    if(!Json->TryGetArrayField(Key,Values)||Values->Num()!=3)return Fallback;
    return FVector((*Values)[0]->AsNumber(),(*Values)[1]->AsNumber(),(*Values)[2]->AsNumber());
}
float Number(const TSharedPtr<FJsonObject>& Json,const TCHAR* Key,float Fallback)
{
    double Value=Fallback;Json->TryGetNumberField(Key,Value);return float(Value);
}
void Spring(FVector& X,FVector& V,const FVector& Target,float W,float D,float Step)
{
    V+=(W*W*(Target-X)-2.f*D*W*V)*Step;X+=V*Step;
}
void Limit(FVector& X,FVector& V,const FVector& Limits)
{
    for(int32 I=0;I<3;++I)
        if(FMath::Abs(X[I])>Limits[I])
        {X[I]=FMath::Clamp(X[I],-Limits[I],Limits[I]);if(X[I]*V[I]>0)V[I]=0;}
}
}

UFPSBackpackMotionComponent::UFPSBackpackMotionComponent()
{
    PrimaryComponentTick.bCanEverTick=true;
    PrimaryComponentTick.bStartWithTickEnabled=false;
    PrimaryComponentTick.TickGroup=TG_PostUpdateWork;
}

void UFPSBackpackMotionComponent::Clear()
{
    if(auto* Source=Body.Get())RemoveTickPrerequisiteComponent(Source);
    if(auto* Target=Pack.Get())
    {const float Zero[30]={};Target->SetCustomPrimitiveDataFloatArray(0,MakeArrayView(Zero));}
    if(auto* Rigid=RigidBody.Get())Rigid->SetRelativeTransform(RigidReference*InverseBind);
    Body.Reset();Pack.Reset();RigidBody.Reset();Spine=INDEX_NONE;bSent=false;bRigidSent=false;Hanging=FFPSHangingPack();
    SetComponentTickEnabled(false);ResetMotion();
}

void UFPSBackpackMotionComponent::Configure(USkeletalMeshComponent* InBody,USkeletalMeshComponent* InPack,const TSharedPtr<FJsonObject>& Settings,FName Shirt)
{
    Clear();if(!InBody||!InPack||!Settings||GetNetMode()==NM_DedicatedServer)return;
    const TSharedPtr<FJsonObject>* Json=nullptr;
    if(!Settings->TryGetObjectField(TEXT("backpack_motion"),Json))return;
    const auto* Mesh=InBody->GetSkeletalMeshAsset();if(!Mesh)return;
    const FReferenceSkeleton& Ref=Mesh->GetRefSkeleton();Spine=Ref.FindBoneIndex(TEXT("spine_03"));if(Spine==INDEX_NONE)return;
    FTransform Bind=Ref.GetRefBonePose()[Spine];
    for(int32 Parent=Ref.GetParentIndex(Spine);Parent!=INDEX_NONE;Parent=Ref.GetParentIndex(Parent))Bind=Bind*Ref.GetRefBonePose()[Parent];
    InverseBind=Bind.Inverse();Body=InBody;Pack=InPack;
    using namespace FPSBackpackMotion;
    Pivot=Vector(*Json,TEXT("pivot"),Pivot);BoundsMin=Vector(*Json,TEXT("bounds_min"),BoundsMin);BoundsMax=Vector(*Json,TEXT("bounds_max"),BoundsMax);
    Frequency=FMath::Clamp(Number(*Json,TEXT("frequency_hz"),2.8f),1.6f,6.f);
    Damping=FMath::Clamp(Number(*Json,TEXT("damping"),.5f),.32f,1.2f);
    MaxAngle=FMath::Clamp(Number(*Json,TEXT("max_angle_degrees"),4.6f),0.f,9.f);
    MaxBounce=FMath::Clamp(Number(*Json,TEXT("max_bounce_cm"),1.35f),0.f,3.2f);
    ResponseScale=FMath::Clamp(Number(*Json,TEXT("response_scale"),2.4f),.25f,8.f);
    MaxDisplacement=FMath::Clamp(Number(*Json,TEXT("max_displacement_cm"),3.6f),0.f,5.6f);
    GravitySag=FMath::Clamp(Number(*Json,TEXT("gravity_sag_cm"),.55f),0.f,1.6f);
    MaxSeparation=FMath::Clamp(Number(*Json,TEXT("max_separation_cm"),.75f),.1f,2.f);
    PadCompression=FMath::Clamp(Number(*Json,TEXT("pad_compression_cm"),.28f),0.f,.55f);
    const TSharedPtr<FJsonObject>* Support=nullptr;const TSharedPtr<FJsonObject>* Supports=nullptr;
    if(!Shirt.IsNone()&&(*Json)->TryGetObjectField(TEXT("support_by_shirt"),Supports))
        (*Supports)->TryGetObjectField(Shirt.ToString(),Support);
    if(!Support)(*Json)->TryGetObjectField(TEXT("support"),Support);
    if(Support)
    {
        Pivot=Vector(*Support,TEXT("pivot"),Pivot);
        BoundsMin=Vector(*Support,TEXT("bounds_min"),BoundsMin);BoundsMax=Vector(*Support,TEXT("bounds_max"),BoundsMax);
    }
    ConfigureHanging(Settings,Shirt);
    AddTickPrerequisiteActor(GetOwner());AddTickPrerequisiteComponent(InBody);
    SetComponentTickEnabled(true);
}

void UFPSBackpackMotionComponent::ResetMotion()
{
    Angles=AngularVelocity=Offset=OffsetVelocity=LastVelocity=SmoothedCarrierVelocity=FVector::ZeroVector;
    AnchorVelocity=FrameAngularVelocity=LastMotionTrans=FVector::ZeroVector;
    LastMotionRot=FQuat::Identity;SettledTicks=0;bInitialized=false;bRigidSent=false;bSleeping=false;
    FMemory::Memzero(PreviousField);
    Hanging.Initialized=false;Hanging.SettledTicks=0;
}

void UFPSBackpackMotionComponent::AttachRigidBody(UStaticMeshComponent* InRigid,const FTransform& ReferencePose)
{
    if(!Body.IsValid()||Spine==INDEX_NONE||!InRigid)return;
    RigidBody=InRigid;RigidReference=ReferencePose;bRigidSent=false;
    InRigid->SetRelativeTransform(RigidReference*InverseBind);
}

void UFPSBackpackMotionComponent::Push(const FTransform& Frame,const FQuat& Rotation,const FVector& Translation,bool bResetPrevious)
{
    auto* Target=Pack.Get();if(!Target)return;
    // High-detail packs can share one Nanite body while only their fitted
    // strap is skinned. Both receive the same pivot/rotation/translation.
    if(auto* Rigid=RigidBody.Get())
    {
        if(bResetPrevious||!bRigidSent||!Rotation.Equals(LastMotionRot,.0001f)||!Translation.Equals(LastMotionTrans,.0005f))
        {
            const FTransform Motion(Rotation,Pivot-Rotation.RotateVector(Pivot)+Translation);
            Rigid->SetRelativeTransform(RigidReference*Motion*InverseBind);
            LastMotionRot=Rotation;LastMotionTrans=Translation;bRigidSent=true;
        }
    }
    else {LastMotionRot=Rotation;LastMotionTrans=Translation;}
    const FQuat Q=Frame.GetRotation()*Rotation*Frame.GetRotation().Inverse();
    const FVector X=Q.RotateVector(FVector::ForwardVector)-FVector::ForwardVector;
    const FVector Y=Q.RotateVector(FVector::RightVector)-FVector::RightVector;
    const FVector Z=Q.RotateVector(FVector::UpVector)-FVector::UpVector;
    const FVector P=Frame.TransformPosition(Pivot),T=Frame.TransformVectorNoScale(Translation);
    // Store R-I so zero custom primitive data is an exact stationary mesh.
    const FVector Values[]={P,FVector(X.X,Y.X,Z.X),FVector(X.Y,Y.Y,Z.Y),FVector(X.Z,Y.Z,Z.Z),T};
    float Data[30];for(int32 I=0;I<5;++I)for(int32 J=0;J<3;++J)Data[I*3+J]=float(Values[I][J]);
    // When R-I is effectively zero (pure gravity sag / stationary idle), world-space Pivot P
    // is multiplied by zero in the shader; keep LastSent[0..2] so idle breathing triggers 0 dirty uploads.
    const bool bZeroRot=X.SizeSquared()<1e-9&&Y.SizeSquared()<1e-9&&Z.SizeSquared()<1e-9;
    if(bSent&&!bResetPrevious&&bZeroRot)for(int32 K=0;K<3;++K)Data[K]=LastSent[K];
    FMemory::Memcpy(Data+15,bResetPrevious?Data:PreviousField,sizeof(PreviousField));
    bool bChanged=!bSent;
    for(int32 I=0;I<30&&!bChanged;++I)bChanged=!FMath::IsNearlyEqual(Data[I],LastSent[I],.0004f);
    if(bChanged){Target->SetCustomPrimitiveDataFloatArray(0,MakeArrayView(Data));FMemory::Memcpy(LastSent,Data,sizeof(Data));bSent=true;}
    FMemory::Memcpy(PreviousField,Data,sizeof(PreviousField));
}

void UFPSBackpackMotionComponent::TickComponent(float Delta,ELevelTick Type,FActorComponentTickFunction* Tick)
{
    Super::TickComponent(Delta,Type,Tick);
    auto* Leader=Body.Get();auto* Target=Pack.Get();auto* Character=Cast<ACharacter>(GetOwner());
    if(!Leader||!Target||!Character){Clear();return;}
    const FTransform Frame=InverseBind*Leader->GetBoneTransform(Spine);
    // Resolve true carrier velocity: when mounted on a horse/vehicle, Pawn->GetVelocity() is zero
    // while the mount carries the skeleton; on remote simulated proxies, filter discrete net-packet steps.
    FVector RawVelocity=Character->GetVelocity();
    if(const AActor* Mount=Character->GetAttachParentActor())
    {
        const FVector MountVel=Mount->GetVelocity();
        if(MountVel.SizeSquared()>RawVelocity.SizeSquared())RawVelocity=MountVel;
    }
    const bool bRemoteProxy=GetNetMode()!=NM_Standalone&&!Character->IsLocallyControlled();
    const FVector Position=Leader->GetComponentLocation();
    const FVector Velocity=(!bInitialized||!bRemoteProxy||Delta>.35f)
        ?RawVelocity
        :FMath::Lerp(SmoothedCarrierVelocity,RawVelocity,1.f-FMath::Exp(-22.f*Delta));
    SmoothedCarrierVelocity=Velocity;
    const FVector Anchor=Frame.TransformPosition(Pivot);
    const float Gain=FMath::Clamp(FPSBackpackMotion::Strength.GetValueOnGameThread(),0.f,1.f);
    if(Delta<=UE_SMALL_NUMBER)return;
    // A 100 ms cutoff erased every spring step below 10 FPS and on ordinary
    // hitches. Keep integrating low-rate frames; reset only a true long gap.
    const float MaxTravel=FMath::Max(150.f,float(Velocity.Size())*Delta*1.5f);
    if(!bInitialized||Delta>.35f||FVector::DistSquared(Position,LastPosition)>MaxTravel*MaxTravel
       ||!Target->IsVisible()||Target->bHiddenInGame||Gain<=0||Leader->IsSimulatingPhysics())
    {
        ResetMotion();SmoothedCarrierVelocity=RawVelocity;
        LastPosition=Position;LastVelocity=RawVelocity;LastAnchor=Anchor;LastFrame=Frame.GetRotation();bInitialized=true;
        Push(Frame,FQuat::Identity,FVector::ZeroVector,true);
        if(Hanging.Enabled&&RigidBody.IsValid())UpdateHanging(Frame,RawVelocity,0.f,Gain,true,false);
        return;
    }
    // Performance & 1P sleep gate:
    // 1) Local 1st-person owner has bOwnerNoSee=true (invisible to self): run half-rate while moving,
    //    and sleep completely once stationary & settled under gravity (~0.6 s) while keeping split seams locked.
    // 2) Remote multiplayer proxies that are occluded/off-screen or >38 m away sleep once settled;
    //    proxies at 18..38 m run half-rate substeps.
    const bool bLocalHiddenOwner=Character->IsLocallyControlled()&&Target->bOwnerNoSee;
    bool bLowDetail=bLocalHiddenOwner;
    bool bRemoteSleep=false;
    if(bRemoteProxy&&!GUsingNullRHI)
    {
        static const bool bWireAudit=FParse::Param(FCommandLine::Get(),TEXT("BackpackWireAudit"));
        // A listen server can have remote controllers in its controller list.
        // Use the closest rendered view, and keep full updates before the first view.
        const UWorld* W=GetWorld();
        if(!bWireAudit&&W&&!W->ViewLocationsRenderedLastFrame.IsEmpty())
        {
            double DistSq=TNumericLimits<double>::Max();
            for(const FVector& Eye:W->ViewLocationsRenderedLastFrame)
                DistSq=FMath::Min(DistSq,FVector::DistSquared(Eye,Position));
            if(!Leader->WasRecentlyRendered(.35f)||DistSq>FMath::Square(3800.))bRemoteSleep=true;
            else if(DistSq>FMath::Square(1800.))bLowDetail=true;
        }
    }
    const double TurnCos=FMath::Abs(LastFrame|Frame.GetRotation());
    const double MaxIdleAnchorStep=FMath::Max(.25,18.*Delta);
    const bool bCarrierStationary=RawVelocity.SizeSquared()<9.&&TurnCos>=.999995
        &&FVector::DistSquared(Anchor,LastAnchor)<=MaxIdleAnchorStep*MaxIdleAnchorStep;
    if(!bCarrierStationary){SettledTicks=0;Hanging.SettledTicks=0;}
    const int32 ActiveSettled=Hanging.Enabled?Hanging.SettledTicks:SettledTicks;
    if((bRemoteSleep&&ActiveSettled>=36)||(bLocalHiddenOwner&&bCarrierStationary&&ActiveSettled>=36))
    {
        AnchorVelocity=FrameAngularVelocity=FVector::ZeroVector;
        LastPosition=Position;LastVelocity=Velocity;LastAnchor=Anchor;LastFrame=Frame.GetRotation();
        if(Hanging.Enabled)
        {
            Hanging.Position=Frame.TransformPosition(Pivot+LastMotionTrans);
            Hanging.Rotation=(Frame.GetRotation()*LastMotionRot).GetNormalized();
            Hanging.Velocity=Hanging.FilteredCarrierVelocity=Velocity;
            Hanging.AngularVelocity=FVector::ZeroVector;
            Hanging.PreviousCarrier=Frame;
        }
        if(!bRemoteSleep&&RigidBody.IsValid())Push(Frame,LastMotionRot,LastMotionTrans);
        bSleeping=true;
        return;
    }
    const bool bWokeFromSleep=bSleeping;bSleeping=false;
    if(Hanging.Enabled&&RigidBody.IsValid())
    {
        LastPosition=Position;LastVelocity=Velocity;LastAnchor=Anchor;LastFrame=Frame.GetRotation();
        UpdateHanging(Frame,Velocity,Delta,Gain,false,bLowDetail,bWokeFromSleep);return;
    }
    // Sample both capsule acceleration (starts, stops, jumps, landings) and the
    // evaluated spine_03 gait cadence (footsteps, crouch dips, melee torso whip).
    const FVector CapsuleAccelWorld=((Velocity-LastVelocity)/Delta).GetClampedToMaxSize(4200.f);
    const FVector RelativeVelocity=((Anchor-LastAnchor)/Delta-(LastVelocity+Velocity)*.5).GetClampedToMaxSize(360.f);
    const FVector Filtered=FMath::Lerp(AnchorVelocity,RelativeVelocity,1.f-FMath::Exp(-28.f*Delta));
    const FVector GaitAccelWorld=((Filtered-AnchorVelocity)/Delta).GetClampedToMaxSize(3200.f);
    const FVector CapsuleAccel=Frame.InverseTransformVectorNoScale(CapsuleAccelWorld);
    const FVector GaitAccel=Frame.InverseTransformVectorNoScale(GaitAccelWorld);
    FVector Axis;double Angle;
    (LastFrame.Inverse()*Frame.GetRotation()).ToAxisAndAngle(Axis,Angle);
    Angle=FMath::UnwindRadians(Angle);
    const FVector RawAngVel=(Axis*FMath::RadiansToDegrees(Angle)/Delta).GetClampedToMaxSize(480.f);
    const FVector NextAngVel=FMath::Lerp(FrameAngularVelocity,RawAngVel,1.f-FMath::Exp(-22.f*Delta));
    const FVector AngAccel=((NextAngVel-FrameAngularVelocity)/Delta).GetClampedToMaxSize(3600.f);
    FrameAngularVelocity=NextAngVel;
    AnchorVelocity=Filtered;LastPosition=Position;LastVelocity=Velocity;LastAnchor=Anchor;LastFrame=Frame.GetRotation();
    const float AngleResponse=Gain*(MaxAngle/4.2f)*(ResponseScale/2.2f);
    const float BounceResponse=Gain*(FMath::Max(MaxBounce,.25f)/1.25f)*(ResponseScale/2.2f);
    // Express world gravity in the evaluated torso frame. Upright reference pose
    // keeps Gravity.Y == 0 so static contact calibration is exact; forward lean in
    // sprint, crouch or melee lets the overhanging load hang naturally on its straps.
    const FVector Gravity=Frame.InverseTransformVectorNoScale(FVector(0,0,GetWorld()->GetGravityZ()))*(GravitySag/980.f);
    const FVector GravityTarget=FVector(Gravity.X,0.,Gravity.Z)*Gain;
    const float LeanPitch=FMath::Clamp(float(Gravity.Y)*1.6f,-2.2f,.35f)*Gain;
    const double PitchDrive=-(CapsuleAccel.Y*.0024+GaitAccel.Y*.0034)-(CapsuleAccel.Z*.0017+GaitAccel.Z*.0027)
        -FrameAngularVelocity.X*.036-AngAccel.X*.0011;
    const double RollDrive=(CapsuleAccel.X*.0026+GaitAccel.X*.0038)
        -FrameAngularVelocity.Y*.034+FrameAngularVelocity.Z*.018-AngAccel.Y*.0010;
    const double YawDrive=(CapsuleAccel.X*.0010+GaitAccel.X*.0015)
        -FrameAngularVelocity.Z*.042-AngAccel.Z*.0013;
    const FVector AngleTarget(PitchDrive*AngleResponse+LeanPitch,RollDrive*AngleResponse,YawDrive*AngleResponse);
    const FVector OffsetTarget=FVector(
        -(CapsuleAccel.X*.00075+GaitAccel.X*.00115)*BounceResponse,
        0.,
        -(CapsuleAccel.Z*.00165+GaitAccel.Z*.00265)*BounceResponse)+GravityTarget;
    const int32 Steps=FMath::Clamp(FMath::CeilToInt(Delta*(bLowDetail?60.f:120.f)),1,bLowDetail?16:42);const float Step=Delta/Steps,W=2.f*UE_PI*Frequency;
    const float MaxLateral=FMath::Clamp(MaxBounce*.55f,.22f,.9f);
    for(int32 I=0;I<Steps;++I)
    {
        FPSBackpackMotion::Spring(Angles,AngularVelocity,AngleTarget,W,Damping,Step);
        FPSBackpackMotion::Spring(Offset,OffsetVelocity,OffsetTarget,W*1.08f,FMath::Max(Damping*.92f,.34f),Step);
        FPSBackpackMotion::Limit(Angles,AngularVelocity,FVector(MaxAngle,MaxAngle*.85f,MaxAngle*.72f)*Gain);
        const FVector ElasticLimit=FVector(MaxLateral,0.f,MaxBounce)*Gain;
        for(int32 AxisIndex=0;AxisIndex<3;++AxisIndex)
        {
            const double Low=FMath::Min(0.,GravityTarget[AxisIndex])-ElasticLimit[AxisIndex];
            const double High=FMath::Max(0.,GravityTarget[AxisIndex])+ElasticLimit[AxisIndex];
            if(Offset[AxisIndex]<Low||Offset[AxisIndex]>High)
            {Offset[AxisIndex]=FMath::Clamp(Offset[AxisIndex],Low,High);if(OffsetVelocity[AxisIndex]*(Offset[AxisIndex]-GravityTarget[AxisIndex])>0.)OffsetVelocity[AxisIndex]*=-.2f;}
        }
    }
    FQuat Rotation=FQuat(FVector::UpVector,FMath::DegreesToRadians(Angles.Z))
        *FQuat(FVector::RightVector,FMath::DegreesToRadians(Angles.Y))*FQuat(FVector::ForwardVector,FMath::DegreesToRadians(Angles.X));
    // Padded back panels compress slightly under dynamic nod/roll before pushing
    // the rigid shell outward, avoiding artificial mid-air pop while preventing deep clip.
    float RawAdvance=0.f;
    for(int32 I=0;I<8;++I)
    {
        const FVector P((I&1)?BoundsMax.X:BoundsMin.X,(I&2)?BoundsMax.Y:BoundsMin.Y,(I&4)?BoundsMax.Z:BoundsMin.Z);
        RawAdvance=FMath::Max(RawAdvance,float((Rotation.RotateVector(P-Pivot)-(P-Pivot)).Y));
    }
    float ForwardAdvance=FMath::Max(0.f,RawAdvance-PadCompression*Gain);
    if(ForwardAdvance>MaxSeparation)
    {
        const float TargetRaw=MaxSeparation+PadCompression*Gain;
        Rotation=FQuat::Slerp(FQuat::Identity,Rotation,FMath::Clamp(TargetRaw/FMath::Max(RawAdvance,UE_SMALL_NUMBER),0.f,1.f)).GetNormalized();
        RawAdvance=0.f;
        for(int32 I=0;I<8;++I)
        {
            const FVector P((I&1)?BoundsMax.X:BoundsMin.X,(I&2)?BoundsMax.Y:BoundsMin.Y,(I&4)?BoundsMax.Z:BoundsMin.Z);
            RawAdvance=FMath::Max(RawAdvance,float((Rotation.RotateVector(P-Pivot)-(P-Pivot)).Y));
        }
        ForwardAdvance=FMath::Max(0.f,RawAdvance-PadCompression*Gain);
    }
    FVector Translation=Offset;Translation.Y=-ForwardAdvance;
    float PeakTravel=0.f;
    for(int32 I=0;MaxDisplacement>0.f&&I<8;++I)
    {
        const FVector P((I&1)?BoundsMax.X:BoundsMin.X,(I&2)?BoundsMax.Y:BoundsMin.Y,(I&4)?BoundsMax.Z:BoundsMin.Z);
        PeakTravel=FMath::Max(PeakTravel,float((Rotation.RotateVector(P-Pivot)-(P-Pivot)+Translation).Size()));
    }
    const float SoftStart=MaxDisplacement*.7f;
    if(MaxDisplacement>0.f&&PeakTravel>SoftStart)
    {
        const float LimitedTravel=SoftStart+(MaxDisplacement-SoftStart)*std::tanh((PeakTravel-SoftStart)/(MaxDisplacement-SoftStart));
        const float Ratio=LimitedTravel/PeakTravel;
        Rotation=FQuat::Slerp(FQuat::Identity,Rotation,Ratio).GetNormalized();Translation*=Ratio;
        RawAdvance=0.f;
        for(int32 I=0;I<8;++I)
        {
            const FVector P((I&1)?BoundsMax.X:BoundsMin.X,(I&2)?BoundsMax.Y:BoundsMin.Y,(I&4)?BoundsMax.Z:BoundsMin.Z);
            RawAdvance=FMath::Max(RawAdvance,float((Rotation.RotateVector(P-Pivot)-(P-Pivot)).Y));
        }
        ForwardAdvance=FMath::Max(0.f,RawAdvance-PadCompression*Gain);
        Translation.Y=-ForwardAdvance;
    }
    if(bCarrierStationary&&AngularVelocity.SizeSquared()<1.5&&OffsetVelocity.SizeSquared()<.25
        &&(Angles-AngleTarget).SizeSquared()<.25&&(Offset-OffsetTarget).SizeSquared()<.06)
        SettledTicks=FMath::Min(SettledTicks+1,1000);
    else SettledTicks=0;
    Push(Frame,Rotation,Translation,bWokeFromSleep);
}
