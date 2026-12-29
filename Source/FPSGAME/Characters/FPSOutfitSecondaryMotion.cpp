#include "FPSOutfitSecondaryMotion.h"
#include "FPSBlueMageCuff.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "GameFramework/Actor.h"
#include "GameFramework/Pawn.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "HAL/IConsoleManager.h"

namespace
{
TAutoConsoleVariable<float> CVarChainmailSway(TEXT("fps.Outfit.ChainmailSway"),1.f,
    TEXT("Shared chainmail/lining cuff inertia strength, 0..1. No cloth simulation."),ECVF_Default);
TAutoConsoleVariable<float> CVarRobeCuffSway(TEXT("fps.Outfit.RobeCuffSway"),1.f,
    TEXT("Shared robe cuff/lining gravity drape & pendulum sway strength, 0..1.5."),ECVF_Default);
TAutoConsoleVariable<int32> CVarBlueCuffJump(TEXT("fps.Outfit.BlueMageCuffJump"),1,
    TEXT("Blue R3 view sleeves only. 1: smooth jump and match velocity history, 0: original R3."),ECVF_Default);
TAutoConsoleVariable<int32> CVarSoftCuffJump(TEXT("fps.Outfit.SoftRobeCuffJump"),1,
    TEXT("Archmage and observatory view sleeves. 1: smooth jump, 0: original tailored response."),ECVF_Default);

const FName OutfitCuffParameters[12]={
    TEXT("CuffLagLeft"),TEXT("CuffLagRight"),TEXT("CuffLagPreviousLeft"),TEXT("CuffLagPreviousRight"),
    TEXT("CuffAnchorLeft"),TEXT("CuffAnchorRight"),TEXT("CuffAnchorPreviousLeft"),TEXT("CuffAnchorPreviousRight"),
    TEXT("CuffAxisLeft"),TEXT("CuffAxisRight"),TEXT("CuffAxisPreviousLeft"),TEXT("CuffAxisPreviousRight")
};

void ConfigureCameraRegion(USkeletalMeshComponent& Garment,
    const TArray<TWeakObjectPtr<UMaterialInstanceDynamic>>& Materials,bool bFirstPerson)
{
    const auto* Mesh=Garment.GetSkeletalMeshAsset();if(!Mesh)return;
    const FReferenceSkeleton& Ref=Mesh->GetRefSkeleton();
    TArray<FTransform> Rest=Ref.GetRefBonePose();
    for(int32 I=0;I<Rest.Num();++I)
        if(const int32 Parent=Ref.GetParentIndex(I);Parent!=INDEX_NONE)Rest[I]=Rest[I]*Rest[Parent];
    for(int32 Side=0;Side<2;++Side)
    {
        const TCHAR* Suffix=Side==0?TEXT("l"):TEXT("r");
        const TCHAR* Label=Side==0?TEXT("Left"):TEXT("Right");
        const TCHAR* Bones[]={TEXT("upperarm"),TEXT("lowerarm"),TEXT("hand")};
        const TCHAR* Points[]={TEXT("Shoulder"),TEXT("Elbow"),TEXT("Wrist")};
        int32 Indices[3];bool bValid=true;
        for(int32 I=0;I<3;++I)
        {
            Indices[I]=Ref.FindBoneIndex(FName(*FString::Printf(TEXT("%s_%s"),Bones[I],Suffix)));
            bValid&=Rest.IsValidIndex(Indices[I]);
        }
        for(int32 I=0;I<3;++I)
        {
            const FVector P=bValid?Rest[Indices[I]].GetLocation():FVector::ZeroVector;
            const FName Name(*FString::Printf(TEXT("OutfitFade%s%s"),Points[I],Label));
            for(const auto& Weak:Materials)if(auto* Material=Weak.Get())
                Material->SetVectorParameterValue(Name,FLinearColor(P.X,P.Y,P.Z,bValid?1.f:0.f));
        }
    }
    for(const auto& Weak:Materials)if(auto* Material=Weak.Get())
        Material->SetScalarParameterValue(TEXT("OutfitCameraFadeEnabled"),bFirstPerson?1.f:0.f);
}

FVector SampleForearmAxis(const USkeletalMeshComponent& Leader,int32 HandBone,int32 ElbowBone,const FTransform& HandTf)
{
    if(ElbowBone!=INDEX_NONE)
    {
        const FVector Diff=HandTf.GetLocation()-Leader.GetBoneTransform(ElbowBone).GetLocation();
        if(Diff.SizeSquared()>1.e-4)return Diff.GetSafeNormal();
    }
    const FVector Fallback=HandTf.GetRotation().GetAxisX();
    return Fallback.SizeSquared()>1.e-4?Fallback.GetSafeNormal():FVector(1.0,0.0,0.0);
}

// Ease only the outward part of this step near the travel limit. Keep the
// tangential velocity and let an inward rebound pass without extra damping.
void EaseCuffApproach(const FVector& Offset,FVector& Velocity,float Dt,double Limit,float Weight)
{
    const FVector Next=Offset+Velocity*Dt;
    const double Start=0.60*Limit;
    if(Next.SizeSquared()<=FMath::Max(Start*Start,Offset.SizeSquared()))return;
    const double Radius=Next.Size();
    const double From=FMath::Max(Start,Offset.Size());
    const double Room=FMath::Max(0.0,Limit-From);
    const double Advance=Radius-From;
    if(Advance<=UE_SMALL_NUMBER)return;
    const double Eased=Advance*Room/FMath::Sqrt(Room*Room+Advance*Advance);
    Velocity-=Next*((Advance-Eased)*Weight/(Radius*Dt));
}
}

void FFPSOutfitSecondaryMotion::Initialize(USkeletalMeshComponent* InSource,USkeletalMeshComponent* InShirt,
    bool bSoftRobe,int32 CuffVersion,const FFPSRobeCuffStyle* Cut)
{
    const bool bTailored=CuffVersion>0;
    if(bTailored&&!Cut)Cut=&FFPSRobeCuffStyle::Blue();
    Source=InSource;Shirt=InShirt;bRobe=bSoftRobe;
    bDrapedSleeve=bSoftRobe&&CuffVersion==3&&Cut;
    bBlueR3=bDrapedSleeve&&Cut->Item==FFPSRobeCuffStyle::Blue().Item;
    Hands[0].PalmBone=CuffVersion>=2?InSource->GetBoneIndex(TEXT("middle_01_l")):INDEX_NONE;
    Hands[1].PalmBone=CuffVersion>=2?InSource->GetBoneIndex(TEXT("middle_01_r")):INDEX_NONE;
    Hands[0].HandBone=InSource->GetBoneIndex(TEXT("hand_l"));
    Hands[0].ElbowBone=InSource->GetBoneIndex(TEXT("lowerarm_l"));
    Hands[1].HandBone=InSource->GetBoneIndex(TEXT("hand_r"));
    Hands[1].ElbowBone=InSource->GetBoneIndex(TEXT("lowerarm_r"));
    // Keep the leader-pose follower asleep. The outfit manager updates the
    // pendulums and, only on tailored view sleeves, the compliant rings.
    InShirt->SetComponentTickEnabled(false);
    Materials.Reset();
    BlueCuff.Reset();
    if(bTailored)BlueCuff=MakeShared<FFPSBlueMageCuff>(CuffVersion,Cut);
    TMap<UMaterialInterface*,UMaterialInstanceDynamic*> Shared;
    for(int32 I=0;I<InShirt->GetNumMaterials();++I)
    {
        auto* Parent=InShirt->GetMaterial(I);
        if(bTailored)
        {
            if(!Parent||!Parent->GetName().StartsWith(Cut->SurfacePrefix))continue;
            if(auto* Existing=Shared.FindRef(Parent)){InShirt->SetMaterial(I,Existing);continue;}
        }
        if(auto* Material=InShirt->CreateAndSetMaterialInstanceDynamic(I))
        {
            Materials.Add(Material);
            if(bTailored)Shared.Add(Parent,Material);
        }
    }
    // Reference-space anatomy is set once, including on single-arm rigs.
    // Camera distance is evaluated by the material each view; no extra Tick,
    // bone edits or dependency on the cuff-sway enable/disable setting.
    ConfigureCameraRegion(*InShirt,Materials,InSource->bOnlyOwnerSee);
    Reset();
}

void FFPSOutfitSecondaryMotion::Push(const FVector (&Values)[12])
{
    if(BlueCuff&&BlueCuff->HasDrape())
    {
        static const FName Names[]={TEXT("CuffWaveLeft"),TEXT("CuffWaveRight"),
            TEXT("CuffWavePreviousLeft"),TEXT("CuffWavePreviousRight")};
        for(int32 I=0;I<4;++I)
        {
            const FLinearColor& Sample=BlueCuff->Wave(I);
            if(bHaveParameters&&LastWave[I].Equals(Sample,.00001f))continue;
            for(auto& Weak:Materials)if(auto* Material=Weak.Get())
                Material->SetVectorParameterValue(Names[I],Sample);
            LastWave[I]=Sample;
        }
    }
    for(int32 I=0;I<12;++I)
    {
        const float Gather=BlueCuff?BlueCuff->Channel(I):0.f;
        if(bHaveParameters&&LastSent[I].Equals(Values[I],.00001)&&FMath::Abs(Gather-LastFold[I])<0.00001f)continue;
        const FVector& V=Values[I];
        for(auto& Weak:Materials)if(auto* Material=Weak.Get())
            Material->SetVectorParameterValue(OutfitCuffParameters[I],FLinearColor(V.X,V.Y,V.Z,Gather));
        LastFold[I]=Gather;
        LastSent[I]=V;
    }
    bHaveParameters=true;
}

void FFPSOutfitSecondaryMotion::Reset()
{
    if(BlueCuff)if(auto* Garment=Shirt.Get())BlueCuff->Reset(*Garment);
    for(auto& Hand:Hands)
    {
        Hand.Offset=Hand.Velocity=Hand.AnchorVelocity=Hand.LastTotal=FVector::ZeroVector;
        Hand.AxialLag=Hand.AxialVelocity=0.f;
        Hand.PreviousAxis=Hand.LastAxis=FVector(1.0,0.0,0.0);
        Hand.bInitialized=false;
    }
    bHasOwnerPos=false;
    Jump={};
    const FVector Zeros[12]={
        FVector::ZeroVector,FVector::ZeroVector,FVector::ZeroVector,FVector::ZeroVector,
        FVector::ZeroVector,FVector::ZeroVector,FVector::ZeroVector,FVector::ZeroVector,
        FVector(1.0,0.0,0.0),FVector(1.0,0.0,0.0),FVector(1.0,0.0,0.0),FVector(1.0,0.0,0.0)
    };
    Push(Zeros);
}

void FFPSOutfitSecondaryMotion::Tick(float Delta)
{
    auto* Leader=Source.Get();auto* Garment=Shirt.Get();if(!Leader||!Garment)return;
    const float Strength=FMath::Clamp(bRobe?CVarRobeCuffSway.GetValueOnGameThread():CVarChainmailSway.GetValueOnGameThread(),0.f,bRobe?1.5f:1.f);
    // A controller can change between two outfit discovery passes.
    const APawn* ViewPawn=bDrapedSleeve?Cast<APawn>(Garment->GetOwner()):nullptr;
    const bool bVisible=(!ViewPawn||ViewPawn->IsLocallyControlled())
        &&Leader->IsVisible()&&!Leader->bHiddenInGame&&!Leader->bOwnerNoSee
        &&Garment->IsVisible()&&!Garment->bHiddenInGame&&Strength>0.f;
    if(!bVisible){if(bActive)Reset();bActive=false;return;}
    if(!bActive||Delta>.15f)Reset();
    bActive=true;
    if(Delta<=UE_SMALL_NUMBER||Delta>.15f)return;

    // Soft-robe physical tuning: natural heavy-cloth pendulum (2.65 Hz, damping 0.56),
    // perpendicular gravity drape (0.50 cm) and angular forearm-whip inertia, strictly
    // constrained in the shader to never push fabric inward into the wrist or glove.
    const float MaxDynamicCm=bRobe?1.15f:.14f;
    const float GravityDrapeCm=bRobe?.50f:.08f;
    const float Omega=2.f*UE_PI*(bRobe?2.65f:6.0f);
    const float OmegaSq=Omega*Omega;
    const float TwoZetaOmega=2.f*(bRobe?.56f:.85f)*Omega;
    const float AccGain=bRobe?-.55f:-.35f;
    const float WhipGain=bRobe?-26.f:-8.f;
    const float DragGain=bRobe?-.24f:-.06f;
    const float MaxForce=bRobe?1200.f:500.f;
    const float MaxAxialBackCm=bRobe?.24f:.04f;
    const float AxialOmega=2.f*UE_PI*4.2f;

    const AActor* PartOwner=Garment->GetOwner();
    const FVector ActorOrigin=PartOwner?PartOwner->GetActorLocation():Garment->GetComponentLocation();
    const FVector OwnerDelta=bHasOwnerPos?(ActorOrigin-PreviousOwnerPos):FVector::ZeroVector;
    const bool bOwnerCut=!bHasOwnerPos||OwnerDelta.SizeSquared()>250.f*250.f;
    FVector PreviousShaderOrigin=ActorOrigin;
    FVector LocomotionDelta=FFPSViewClothJump::NormalShare*OwnerDelta;
    float JumpWeight=0.f;
    if(bDrapedSleeve)
    {
        const bool bStabilize=(bBlueR3?CVarBlueCuffJump:CVarSoftCuffJump).GetValueOnGameThread()!=0;
        const FTransform& GarmentTransform=Garment->GetComponentTransform();
        if(!bOwnerCut&&bStabilize)
        {
            // UE's GetPreviousActorWorldPosition transforms the CURRENT actor
            // point through current world-to-instance and previous instance-to-world.
            // The arms can rotate or bob independently of the character root.
            PreviousShaderOrigin=PreviousGarmentTransform.TransformPosition(
                GarmentTransform.InverseTransformPosition(ActorOrigin));

            // Hold the response briefly as vertical speed falls, including the
            // landing impulse. Keep the original hand, aim and horizontal drive.
            JumpWeight=Jump.Advance(OwnerDelta.Z/Delta,Delta);
            LocomotionDelta.Z=FMath::Lerp(LocomotionDelta.Z,FFPSViewClothJump::JumpShare*Jump.FilteredZ*Delta,double(JumpWeight));
        }
        else Jump={};
        PreviousGarmentTransform=GarmentTransform;
    }
    PreviousOwnerPos=ActorOrigin;
    bHasOwnerPos=true;

    const int32 Steps=FMath::Clamp(FMath::CeilToInt(Delta*120.f),1,12);
    const float Dt=Delta/Steps;
    const FVector GravityDir(0.0,0.0,-1.0);

    FVector OutLag[2]={FVector::ZeroVector,FVector::ZeroVector};
    FVector OutPrevLag[2]={FVector::ZeroVector,FVector::ZeroVector};
    FVector OutAnchor[2]={FVector::ZeroVector,FVector::ZeroVector};
    FVector OutPrevAnchor[2]={FVector::ZeroVector,FVector::ZeroVector};
    FVector OutAxis[2]={FVector(1.0,0.0,0.0),FVector(1.0,0.0,0.0)};
    FVector OutPrevAxis[2]={FVector(1.0,0.0,0.0),FVector(1.0,0.0,0.0)};

    for(int32 Side=0;Side<2;++Side)
    {
        auto& H=Hands[Side];if(H.HandBone==INDEX_NONE)continue;
        const FTransform HandTf=Leader->GetBoneTransform(H.HandBone);
        const FVector HandPos=HandTf.GetLocation();
        const FVector ForearmAxis=SampleForearmAxis(*Leader,H.HandBone,H.ElbowBone,HandTf);
        // Project world gravity strictly orthogonal to the forearm axis.
        const FVector GravPerp=GravityDir-ForearmAxis*FVector::DotProduct(GravityDir,ForearmAxis);
        const FVector GravEquil=GravPerp*GravityDrapeCm;
        const auto DriveCuff=[&](const FVector& Inertial,float Axial,bool bRestart)
        {
            if(!BlueCuff||H.ElbowBone==INDEX_NONE)return;
            const FTransform Elbow=Leader->GetBoneTransform(H.ElbowBone);
            const FVector PalmDir=H.PalmBone==INDEX_NONE?ForearmAxis:
                (Leader->GetBoneTransform(H.PalmBone).GetLocation()-HandPos).GetSafeNormal();
            BlueCuff->Advance(Side,Elbow,ForearmAxis,float((HandPos-Elbow.GetLocation()).Size()),
                GravPerp*165.0+Inertial*0.38,Axial,Delta,Strength,bRestart,PalmDir,HandTf.GetRotation(),JumpWeight);
        };

        const FVector HandDelta=H.bInitialized?(HandPos-H.PreviousHandPos):FVector::ZeroVector;
        const FVector LocalHandDelta=HandDelta-OwnerDelta;
        const bool bTeleport=!H.bInitialized||bOwnerCut||LocalHandDelta.SizeSquared()>55.f*55.f;

        if(bTeleport)
        {
            H.PreviousHandPos=HandPos;
            H.PreviousAxis=ForearmAxis;
            H.AnchorVelocity=FVector::ZeroVector;
            H.Offset=FVector::ZeroVector;
            H.Velocity=FVector::ZeroVector;
            H.AxialLag=0.f;
            H.AxialVelocity=0.f;
            H.bInitialized=true;
            const FVector InitTotal=GravEquil*Strength;
            H.LastTotal=InitTotal;
            H.LastHandPos=HandPos;
            H.LastAxis=ForearmAxis;

            OutLag[Side]=InitTotal;
            OutPrevLag[Side]=InitTotal;
            OutAnchor[Side]=HandPos-ActorOrigin;
            OutPrevAnchor[Side]=HandPos-ActorOrigin;
            OutAxis[Side]=ForearmAxis;
            OutPrevAxis[Side]=ForearmAxis;
            DriveCuff(FVector::ZeroVector,0.f,true);
            continue;
        }

        // Previous WPO and its wrist anchor must use the same reference frame.
        // Legacy versions keep their original current-origin convention.
        OutPrevLag[Side]=H.LastTotal;
        OutPrevAnchor[Side]=H.LastHandPos-PreviousShaderOrigin;
        OutPrevAxis[Side]=H.LastAxis;

        const FVector RawVel=((LocalHandDelta+LocomotionDelta)/Delta).GetClampedToMaxSize(1200.0);
        const FVector FilteredVel=FMath::Lerp(H.AnchorVelocity,RawVel,1.f-FMath::Exp(-28.f*Delta));
        const FVector RawAcc=((FilteredVel-H.AnchorVelocity)/Delta).GetClampedToMaxSize(2400.0);
        const FVector AxisRate=((ForearmAxis-H.PreviousAxis)/Delta).GetClampedToMaxSize(18.0);
        H.PreviousHandPos=HandPos;
        H.PreviousAxis=ForearmAxis;
        H.AnchorVelocity=FilteredVel;

        // Project all cloth swing forces strictly perpendicular to the forearm axis.
        const FVector AccPerp=RawAcc-ForearmAxis*FVector::DotProduct(RawAcc,ForearmAxis);
        const FVector VelPerp=FilteredVel-ForearmAxis*FVector::DotProduct(FilteredVel,ForearmAxis);
        const FVector AxisPerp=AxisRate-ForearmAxis*FVector::DotProduct(AxisRate,ForearmAxis);
        const FVector ForcePerp=(AccGain*AccPerp+WhipGain*AxisPerp+DragGain*VelPerp).GetClampedToMaxSize(MaxForce);

        // Keep existing spring state orthogonal to the rotating forearm axis.
        H.Offset-=ForearmAxis*FVector::DotProduct(H.Offset,ForearmAxis);
        H.Velocity-=ForearmAxis*FVector::DotProduct(H.Velocity,ForearmAxis);

        const float AxialAcc=static_cast<float>(FVector::DotProduct(RawAcc,ForearmAxis));
        const float AxialForce=FMath::Clamp(-0.08f*AxialAcc,-160.f,160.f);
        DriveCuff(ForcePerp,AxialForce,false);

        for(int32 Step=0;Step<Steps;++Step)
        {
            H.Velocity+=(ForcePerp-OmegaSq*H.Offset-TwoZetaOmega*H.Velocity)*Dt;
            if(JumpWeight>0.f)EaseCuffApproach(H.Offset,H.Velocity,Dt,MaxDynamicCm,JumpWeight);
            H.Offset+=H.Velocity*Dt;
            if(H.Offset.SizeSquared()>MaxDynamicCm*MaxDynamicCm)
            {
                H.Offset=H.Offset.GetClampedToMaxSize(MaxDynamicCm);
                const FVector Dir=H.Offset.GetSafeNormal();
                H.Velocity-=Dir*FMath::Max(0.0,FVector::DotProduct(H.Velocity,Dir));
            }
            if(H.Offset.SizeSquared()<1.e-10&&H.Velocity.SizeSquared()<1.e-8&&ForcePerp.SizeSquared()<1.e-8)
                H.Offset=H.Velocity=FVector::ZeroVector;

            // Proximal-only recoil/thrust cuff slide (strictly <= 0 along +ForearmAxis -> never slides over hand).
            H.AxialVelocity+=(AxialForce-AxialOmega*AxialOmega*H.AxialLag-2.f*0.75f*AxialOmega*H.AxialVelocity)*Dt;
            H.AxialLag+=H.AxialVelocity*Dt;
            if(H.AxialLag>0.f){H.AxialLag=0.f;H.AxialVelocity=FMath::Min(H.AxialVelocity,0.f);}
            else if(H.AxialLag<-MaxAxialBackCm){H.AxialLag=-MaxAxialBackCm;H.AxialVelocity=FMath::Max(H.AxialVelocity,0.f);}
        }

        const FVector Total=(GravEquil+H.Offset+ForearmAxis*H.AxialLag)*Strength;
        H.LastTotal=Total;
        H.LastHandPos=HandPos;
        H.LastAxis=ForearmAxis;

        OutLag[Side]=Total;
        OutAnchor[Side]=HandPos-ActorOrigin;
        OutAxis[Side]=ForearmAxis;
    }

    const FVector Packed[12]={
        OutLag[0],OutLag[1],OutPrevLag[0],OutPrevLag[1],
        OutAnchor[0],OutAnchor[1],OutPrevAnchor[0],OutPrevAnchor[1],
        OutAxis[0],OutAxis[1],OutPrevAxis[0],OutPrevAxis[1]
    };
    Push(Packed);
    if(BlueCuff)BlueCuff->Write(*Garment);
}
