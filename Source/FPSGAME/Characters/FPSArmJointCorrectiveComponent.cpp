#include "FPSArmJointCorrectiveComponent.h"
#include "FPSBodyWeaponMeshComponent.h"
#include "FPSModularOutfitComponent.h"
#include "FPSPlayerBodyComponent.h"
#include "../Weapons/Throwables/FPSThrowableComponent.h"
#include "Animation/MorphTarget.h"
#include "FPSHandFoldCorrection.h"
#include "../Skills/FPSFireballComponent.h"
#include "Materials/MaterialInterface.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "GameFramework/Actor.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"

namespace
{
TAutoConsoleVariable<int32> CVarArmCorrectives(TEXT("fps.Arms.JointCorrectives"),1,
    TEXT("1 = drive the JC_ elbow/wrist corrective morphs on first-person arms, 0 = plain linear skinning."));

// Key poses of correctives.py: elbow angles (deg between upper arm and forearm) and wrist swing keys.
constexpr float ElbowKeys[3]={75.f,110.f,135.f};
constexpr float ElbowExtensionKey=20.f;     // the extended elbow of the held rifle poses
constexpr float FlexKey=40.f,RadialKey=20.f,UlnarKey=35.f;
// Grip examples: radial basis width on the MCP angles past bind (grip_correctives.py SIGMA).
constexpr float GripSigma=12.f;
// Pose examples: widths of elbow, wrist flexion, deviation, hand roll and the four MCP angles (pose_examples.py).
constexpr float PoseSigma[8]={12.f,12.f,10.f,20.f,15.f,15.f,15.f,15.f};
// Radial-basis weights below this are dropped (removed from the active morphs; < 0.03 mm at the 2.5 cm reach).
constexpr float MinExampleWeight=1e-3f;
// exp(-14/2) is already below MinExampleWeight. Every remaining term is nonnegative.
constexpr float InactiveDistanceSquared=14.f;
const TCHAR* Fingers[4]={TEXT("index"),TEXT("middle"),TEXT("ring"),TEXT("pinky")};

float ParseSigned(const FString& S)
{
    return S.StartsWith(TEXT("m"))?-FCString::Atof(*S.Mid(1)):FCString::Atof(*S);
}

float Angle(const FVector& A,const FVector& B)
{
    return FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(A.GetSafeNormal()|B.GetSafeNormal(),-1.f,1.f)));
}

float Tent(float X,float A,float B,float C)
{
    return X<=B?FMath::Clamp((X-A)/(B-A),0.f,1.f):FMath::Clamp((C-X)/(C-B),0.f,1.f);
}

void SetMorphCached(USkeletalMeshComponent* Mesh,TMap<FName,float>& Curves,FName Name,float& Cached,float Value)
{
    if(!FMath::IsNearlyEqual(Cached,Value,1e-4f))
    {
        Cached=Value;
        if(Value>0.f)Curves.Add(Name,Value);
        else Curves.Remove(Name);
        Mesh->SetMorphTarget(Name,Value,true);
    }
}
}

UFPSArmJointCorrectiveComponent::UFPSArmJointCorrectiveComponent()
{
    PrimaryComponentTick.bCanEverTick=true;
    // Consume the final blended pose, including manual, IK, off-hand and ability overlays.
    PrimaryComponentTick.TickGroup=TG_PostUpdateWork;
}

bool UFPSArmJointCorrectiveComponent::Build(USkeletalMeshComponent* Mesh,const TArray<const USkeletalMesh*>& Carriers,FRig& Out)
{
    const USkeletalMesh* Asset=Mesh?Mesh->GetSkeletalMeshAsset():nullptr;
    if(!Asset||Carriers.IsEmpty())return false;
    const FReferenceSkeleton& Ref=Asset->GetRefSkeleton();
    TArray<FTransform> Space=Ref.GetRefBonePose();
    for(int32 I=0;I<Space.Num();++I)if(const int32 P=Ref.GetParentIndex(I);P!=INDEX_NONE)Space[I]=Space[I]*Space[P];
    Out.Mesh=Mesh;Out.Asset=Asset;
    Out.Carriers.Reset(Carriers.Num());
    for(const USkeletalMesh* Carrier:Carriers)Out.Carriers.Add(Carrier);
    for(int32 S=0;S<2;++S)
    {
        const TCHAR* Suffix=S==0?TEXT("_l"):TEXT("_r");const TCHAR* Up=S==0?TEXT("_L"):TEXT("_R");
        const auto Find=[&](const TCHAR* Name){return Ref.FindBoneIndex(FName(FString(Name)+Suffix));};
        FSide& D=Out.Sides[S];
        D.Upper=Find(TEXT("upperarm"));D.Lower=Find(TEXT("lowerarm"));D.Hand=Find(TEXT("hand"));
        D.Twist=Find(TEXT("lowerarm_twist_01"));D.Middle=Find(TEXT("middle_01"));
        const int32 Index=Find(TEXT("index_metacarpal")),Pinky=Find(TEXT("pinky_metacarpal"));
        D.bValid=D.Upper!=INDEX_NONE&&D.Lower!=INDEX_NONE&&D.Hand!=INDEX_NONE&&D.Twist!=INDEX_NONE&&D.Middle!=INDEX_NONE
            &&Index!=INDEX_NONE&&Pinky!=INDEX_NONE;
        if(!D.bValid)continue;
        // Same wrist basis as the authoring script, stored in the reference lowerarm_twist_01 frame.
        const FVector F0=(Space[D.Middle].GetLocation()-Space[D.Hand].GetLocation()).GetSafeNormal();
        FVector R0=Space[Index].GetLocation()-Space[Pinky].GetLocation();R0=(R0-(R0|F0)*F0).GetSafeNormal();
        const FQuat Twist=Space[D.Twist].GetRotation();
        D.F0=Twist.UnrotateVector(F0);D.R0=Twist.UnrotateVector(R0);D.Z0=Twist.UnrotateVector(F0^R0);
        const FVector U=(Space[D.Lower].GetLocation()-Space[D.Upper].GetLocation()).GetSafeNormal();
        const FVector Fw=(Space[D.Hand].GetLocation()-Space[D.Lower].GetLocation()).GetSafeNormal();
        D.RestElbow=FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(U|Fw,-1.f,1.f)));
        for(int32 K=0;K<3;++K)D.Elbow[K]=FName(FString::Printf(TEXT("JC_ElbowFlex%d%s"),FMath::RoundToInt(ElbowKeys[K]),Up));
        D.ElbowExtension=FName(FString::Printf(TEXT("JC_ElbowFlex%d%s"),FMath::RoundToInt(ElbowExtensionKey),Up));
        const TCHAR* Wrist[]={TEXT("JC_WristFlexA"),TEXT("JC_WristFlexB"),TEXT("JC_WristRadial"),TEXT("JC_WristUlnar")};
        for(int32 K=0;K<4;++K)D.Wrist[K]=FName(FString(Wrist[K])+Up);
        for(int32 K=0;K<4;++K)
        {
            D.Meta[K]=Find(*FString::Printf(TEXT("%s_metacarpal"),Fingers[K]));
            D.Prox[K]=Find(*FString::Printf(TEXT("%s_01"),Fingers[K]));D.Mid[K]=Find(*FString::Printf(TEXT("%s_02"),Fingers[K]));
            if(D.Meta[K]==INDEX_NONE||D.Prox[K]==INDEX_NONE||D.Mid[K]==INDEX_NONE)continue;
            D.RestMCP[K]=Angle(Space[D.Prox[K]].GetLocation()-Space[D.Meta[K]].GetLocation(),Space[D.Mid[K]].GetLocation()-Space[D.Prox[K]].GetLocation());
        }
        const FQuat LowerRef=Space[D.Lower].GetRotation();
        D.RelHand=LowerRef.Inverse()*Space[D.Hand].GetRotation();
        D.AxisL=LowerRef.UnrotateVector((Space[D.Hand].GetLocation()-Space[D.Lower].GetLocation()).GetSafeNormal());
        const FString GripPrefix=FString::Printf(TEXT("JC_Grip%s_"),Up),PosePrefix=FString::Printf(TEXT("JC_Pose%s_"),Up);
        for(const USkeletalMesh* Carrier:Carriers)for(const UMorphTarget* Morph:Carrier->GetMorphTargets())
        {
            const FString Name=Morph?Morph->GetName():FString();
            TArray<FString> Parts;Name.ParseIntoArray(Parts,TEXT("_"));
            if(Name.StartsWith(GripPrefix)&&Parts.Num()==7&&!D.Grips.ContainsByPredicate([&Name](const FSide::FGrip& G){return G.Name==FName(*Name);}))
            {
                FSide::FGrip& Grip=D.Grips.AddDefaulted_GetRef();Grip.Name=FName(*Name);
                for(int32 K=0;K<4;++K)Grip.Extra[K]=FCString::Atof(*Parts[3+K]);
            }
            else if(Name.StartsWith(PosePrefix)&&Parts.Num()==11&&!D.Poses.ContainsByPredicate([&Name](const FSide::FPoseEx& P){return P.Name==FName(*Name);}))
            {
                FSide::FPoseEx& Ex=D.Poses.AddDefaulted_GetRef();Ex.Name=FName(*Name);
                for(int32 K=0;K<8;++K)Ex.Sig[K]=ParseSigned(Parts[3+K]);
            }
        }
    }
    return Out.Sides[0].bValid||Out.Sides[1].bValid;
}

void UFPSArmJointCorrectiveComponent::Rescan()
{
    TMap<USkeletalMeshComponent*,TArray<const USkeletalMesh*>> Sources;
    TMap<USkeletalMeshComponent*,TArray<USkeletalMeshComponent*>> Holders;
    Observed.Reset();ObservedCount=GetOwner()->GetComponents().Num();
    TInlineComponentArray<USkeletalMeshComponent*> Meshes(GetOwner());
    for(USkeletalMeshComponent* Mesh:Meshes)
    {
        if(!IsValid(Mesh))continue;
        const auto* Asset=Mesh->GetSkeletalMeshAsset();
        Observed.Add({Mesh,Asset,Mesh->LeaderPoseComponent.Get()});
        // Glove-only followers can have wrist and pose curves without elbow geometry.
        if(!Asset||Asset->GetMorphTargets().IsEmpty())continue;
        if(!Asset->FindMorphTarget(TEXT("JC_ElbowFlex75_L"))&&!Asset->FindMorphTarget(TEXT("JC_ElbowFlex75_R"))&&
           !Asset->FindMorphTarget(TEXT("JC_WristFlexA_L"))&&!Asset->FindMorphTarget(TEXT("JC_WristFlexA_R")))continue;
        auto* Source=Cast<USkeletalMeshComponent>(Mesh->LeaderPoseComponent.Get());
        if(!Source)Source=Mesh;
        // World weapons can reuse a viewmodel with its arm sections suppressed.
        // Their own mechanical pose and finger transfer belong to the body rig.
        if(Mesh->IsA<UFPSBodyWeaponMeshComponent>()||Source->IsA<UFPSBodyWeaponMeshComponent>())continue;
        Sources.FindOrAdd(Source).AddUnique(Asset);
        Holders.FindOrAdd(Source).Add(Mesh);
    }
    TArray<FRig> Next;Next.Reserve(Sources.Num());
    for(const auto& Pair:Sources)
    {
        const auto& Parts=Holders.FindChecked(Pair.Key);
        FRig* Existing=Rigs.FindByPredicate([&](const FRig& Rig){return Rig.Mesh.Get()==Pair.Key&&Rig.Asset.Get()==Pair.Key->GetSkeletalMeshAsset();});
        bool Same=Existing&&Existing->Carriers.Num()==Pair.Value.Num()&&Existing->VisibleSurfaces.Num()==Parts.Num();
        if(Same)for(int32 I=0;I<Pair.Value.Num();++I)Same&=Existing->Carriers[I].Get()==Pair.Value[I];
        if(Same)for(int32 I=0;I<Parts.Num();++I)
            Same&=Existing->VisibleSurfaces[I].Component.Get()==Parts[I]&&Existing->VisibleSurfaces[I].Asset.Get()==Parts[I]->GetSkeletalMeshAsset();
        if(Same){Next.Add(MoveTemp(*Existing));Existing->Mesh.Reset();continue;}
        FRig New;
        if(!Build(Pair.Key,Pair.Value,New))continue;
        for(auto* Part:Parts)
        {
            FSurface& Surface=New.VisibleSurfaces.AddDefaulted_GetRef();
            Surface.Component=Part;Surface.Asset=Part->GetSkeletalMeshAsset();
            Surface.bUsesArmBank=Surface.Asset->FindMorphTarget(TEXT("JC_ElbowFlex75_L"))||
                                 Surface.Asset->FindMorphTarget(TEXT("JC_ElbowFlex75_R"));
            const auto& Shapes=Part->GetSkeletalMeshAsset()->GetMorphTargets();
            for(int32 I=0;I<Shapes.Num();++I)
                if(Shapes[I]&&Shapes[I]->GetName().StartsWith(TEXT("JC_")))Surface.JointMorphs.Add(I);
            if(Existing)for(auto& Previous:Existing->VisibleSurfaces)
                if(Previous.Correction&&Previous.Correction->IsFor(Part))Surface.Correction=MoveTemp(Previous.Correction);
        }
        Next.Add(MoveTemp(New));
    }
    for(auto& Old:Rigs)if(Old.Mesh.IsValid())Reset(Old);
    Rigs=MoveTemp(Next);
}

void UFPSArmJointCorrectiveComponent::Drive(USkeletalMeshComponent* Mesh,FSide& D,TMap<FName,float>& Curves)
{
    const TArray<FTransform>& Pose=Mesh->GetComponentSpaceTransforms();
    if(!D.bValid||!Pose.IsValidIndex(D.Middle)||!Pose.IsValidIndex(D.Twist)||
       !Pose.IsValidIndex(D.Hand)||!Pose.IsValidIndex(D.Lower)||!Pose.IsValidIndex(D.Upper))return;
    const FVector U=(Pose[D.Lower].GetLocation()-Pose[D.Upper].GetLocation()).GetSafeNormal();
    const FVector F=(Pose[D.Hand].GetLocation()-Pose[D.Lower].GetLocation()).GetSafeNormal();
    const float Elbow=FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(U|F,-1.f,1.f)));
    SetMorphCached(Mesh,Curves,D.Elbow[0],D.LastElbow[0],Tent(Elbow,D.RestElbow,ElbowKeys[0],ElbowKeys[1]));
    SetMorphCached(Mesh,Curves,D.Elbow[1],D.LastElbow[1],Tent(Elbow,ElbowKeys[0],ElbowKeys[1],ElbowKeys[2]));
    SetMorphCached(Mesh,Curves,D.Elbow[2],D.LastElbow[2],FMath::Clamp((Elbow-ElbowKeys[1])/(ElbowKeys[2]-ElbowKeys[1]),0.f,1.f));
    if(D.RestElbow>ElbowExtensionKey+1.f)
        SetMorphCached(Mesh,Curves,D.ElbowExtension,D.LastElbowExtension,FMath::Clamp((D.RestElbow-Elbow)/(D.RestElbow-ElbowExtensionKey),0.f,1.f));
    const FVector H=Pose[D.Twist].GetRotation().UnrotateVector(Pose[D.Middle].GetLocation()-Pose[D.Hand].GetLocation()).GetSafeNormal();
    const float Along=H|D.F0;
    const float Flex=FMath::RadiansToDegrees(FMath::Atan2(-(H|D.Z0),Along));
    const float Dev=FMath::RadiansToDegrees(FMath::Atan2(H|D.R0,Along));
    // Unphysical swings (some sprint poses) fade the wrist keys out rather than apply a mismatched correction.
    const float Sane=1.f-FMath::SmoothStep(95.f,135.f,FMath::Max(FMath::Abs(Flex),FMath::Abs(Dev)));
    SetMorphCached(Mesh,Curves,D.Wrist[0],D.LastWrist[0],FMath::Clamp(Flex/FlexKey,0.f,1.f)*Sane);
    SetMorphCached(Mesh,Curves,D.Wrist[1],D.LastWrist[1],FMath::Clamp(-Flex/FlexKey,0.f,1.f)*Sane);
    SetMorphCached(Mesh,Curves,D.Wrist[2],D.LastWrist[2],FMath::Clamp(Dev/RadialKey,0.f,1.f)*Sane);
    SetMorphCached(Mesh,Curves,D.Wrist[3],D.LastWrist[3],FMath::Clamp(-Dev/UlnarKey,0.f,1.f)*Sane);
    if(D.Grips.IsEmpty()&&D.Poses.IsEmpty())return;
    float Extra[4];
    for(int32 K=0;K<4;++K)
    {
        if(!Pose.IsValidIndex(D.Meta[K])||!Pose.IsValidIndex(D.Prox[K])||!Pose.IsValidIndex(D.Mid[K]))return;
        Extra[K]=FMath::Max(0.f,Angle(Pose[D.Prox[K]].GetLocation()-Pose[D.Meta[K]].GetLocation(),Pose[D.Mid[K]].GetLocation()-Pose[D.Prox[K]].GetLocation())-D.RestMCP[K]);
    }
    FQuat Rel=Pose[D.Lower].GetRotation().Inverse()*Pose[D.Hand].GetRotation()*D.RelHand.Inverse();
    if(Rel.W<0.f)Rel=FQuat(-Rel.X,-Rel.Y,-Rel.Z,-Rel.W);
    const float Roll=(float)FMath::RadiansToDegrees(2.0*FMath::Atan2(FVector(Rel.X,Rel.Y,Rel.Z)|D.AxisL,(double)Rel.W));
    const float Sig[8]={Elbow,Flex,Dev,Roll,Extra[0],Extra[1],Extra[2],Extra[3]};
    if(D.bHasLastSig)
    {
        bool bPoseChanged=false;
        for(int32 K=0;K<8;++K)
        {
            const float Delta=K==3?FMath::Abs(FMath::UnwindDegrees(Sig[K]-D.LastSig[K])):FMath::Abs(Sig[K]-D.LastSig[K]);
            if(Delta>=0.05f){bPoseChanged=true;break;}
        }
        if(!bPoseChanged)return;
    }
    for(int32 K=0;K<8;++K)D.LastSig[K]=Sig[K];
    D.bHasLastSig=true;
    for(FSide::FGrip& Grip:D.Grips)
    {
        float Distance=0.f;
        for(int32 K=0;K<4;++K)Distance+=FMath::Square((Extra[K]-Grip.Extra[K])/GripSigma);
        const float Weight=Distance>=InactiveDistanceSquared?0.f:FMath::Exp(-.5f*Distance);
        SetMorphCached(Mesh,Curves,Grip.Name,Grip.LastWeight,Weight<MinExampleWeight?0.f:Weight);
    }
    if(D.Poses.IsEmpty())return;
    for(FSide::FPoseEx& Ex:D.Poses)
    {
        float Distance=0.f;
        for(int32 K=0;K<8;++K)
        {
            float Delta=Sig[K]-Ex.Sig[K];
            if(K==3)Delta=FMath::UnwindDegrees(Delta);
            Distance+=FMath::Square(Delta/PoseSigma[K]);
            if(Distance>=InactiveDistanceSquared)break;
        }
        const float Weight=Distance>=InactiveDistanceSquared?0.f:FMath::Exp(-.5f*Distance);
        SetMorphCached(Mesh,Curves,Ex.Name,Ex.LastWeight,Weight<MinExampleWeight?0.f:Weight);
    }
}

void UFPSArmJointCorrectiveComponent::BeginPlay()
{
    Super::BeginPlay();
    if(GetNetMode()==NM_DedicatedServer){SetComponentTickEnabled(false);return;}
    AActor* Owner=GetOwner();
    if(!Owner)return;
    // Body consumes the bow, fishing, consumable, dual-pistol and melee
    // poses. Outfit may then replace a follower or change its visibility.
    // All three ticks share PostUpdateWork. Creation order is insufficient.
    AddTickPrerequisiteActor(Owner);
    if(auto* Body=Owner->FindComponentByClass<UFPSPlayerBodyComponent>())AddTickPrerequisiteComponent(Body);
    if(auto* Outfit=Owner->FindComponentByClass<UFPSModularOutfitComponent>())AddTickPrerequisiteComponent(Outfit);
    if(auto* Throwable=Owner->FindComponentByClass<UFPSThrowableComponent>())AddTickPrerequisiteComponent(Throwable);
}

bool UFPSArmJointCorrectiveComponent::IsShownLocally() const
{
    const AActor* Owner=GetOwner();
    if(const APawn* Pawn=Cast<APawn>(Owner);Pawn&&Pawn->IsLocallyControlled())return true;
    if(const UWorld* World=GetWorld())
        for(FConstPlayerControllerIterator It=World->GetPlayerControllerIterator();It;++It)
            if(const APlayerController* PC=It->Get();PC&&PC->IsLocalController()&&PC->GetViewTarget()==Owner)return true;
    return false;
}

void UFPSArmJointCorrectiveComponent::Publish(FRig& Rig,USkeletalMeshComponent& Source,bool bEnabled)
{
    // SetMorphTarget alone updates the override map for the next evaluation.
    // Manual samplers can stop on the very last pose. Commit just JC channels now;
    // keep independent firearm contacts, receiver morphs and other curves intact.
    for(auto& Surface:Rig.VisibleSurfaces)
    {
        auto* C=Surface.Component.Get();
        if(!C||!C->IsRegistered()||!C->GetSkeletalMeshAsset()||C->GetSkeletalMeshAsset()!=Surface.Asset.Get())continue;
        const auto& Shapes=C->GetSkeletalMeshAsset()->GetMorphTargets();
        bool bDirty=false;
        if(C->MorphTargetWeights.Num()<Shapes.Num())C->MorphTargetWeights.SetNumZeroed(Shapes.Num());
        for(int32 I:Surface.JointMorphs)
        {
            if(!Shapes.IsValidIndex(I)||!Shapes[I])continue;
            const auto* Target=Shapes[I].Get();
            const float Value=bEnabled?Rig.Curves.FindRef(Target->GetFName()):0.f;
            float& Old=C->MorphTargetWeights[I];
            if(Value>0.f)
            {
                if(!FMath::IsNearlyEqual(Old,Value,1.e-5f)||!C->ActiveMorphTargets.Contains(Target))
                {C->ActiveMorphTargets.Add(Target,I);Old=Value;bDirty=true;}
            }
            else if(Old!=0.f||C->ActiveMorphTargets.Contains(Target))
            {C->ActiveMorphTargets.Remove(Target);Old=0.f;bDirty=true;}
        }
        if(bDirty)C->MarkRenderDynamicDataDirty();
        if(!bEnabled)
        {
            if(Surface.Correction)Surface.Correction->Clear();
            continue;
        }
        if(!Surface.bUsesArmBank)continue;
        if(!Surface.Correction&&C->IsVisible()&&!C->bHiddenInGame&&C->GetPredictedLODLevel()==0)
            Surface.Correction=FFPSHandFoldCorrection::Request(C);
        if(Surface.Correction)Surface.Correction->Apply(&Source,Rig.Curves);
    }
}

void UFPSArmJointCorrectiveComponent::Reset(FRig& Rig)
{
    auto* Source=Rig.Mesh.Get();
    if(!Source)return;
    for(const auto& It:Rig.Curves)Source->SetMorphTarget(It.Key,0.f,true);
    Rig.Curves.Reset();
    if(Source->GetSkeletalMeshAsset()==Rig.Asset.Get())Publish(Rig,*Source,false);
}

void UFPSArmJointCorrectiveComponent::UpdateCurrent(float Delta)
{
    if(!GetOwner()||GetNetMode()==NM_DedicatedServer)return;
    const bool bEnabled=CVarArmCorrectives.GetValueOnGameThread()!=0;
    if(!bEnabled)
    {
        if(bWasEnabled){for(auto& R:Rigs)Reset(R);Rigs.Reset();Observed.Reset();ObservedCount=-1;}
        bWasEnabled=false;return;
    }
    bWasEnabled=true;
    bool bDirty=ObservedCount!=GetOwner()->GetComponents().Num();
    if(!bDirty)for(const auto& O:Observed)
    {
        const auto* C=O.Component.Get();
        if(!C||O.Asset.IsStale()||O.Leader.IsStale()||C->GetSkeletalMeshAsset()!=O.Asset.Get()||C->LeaderPoseComponent.Get()!=O.Leader.Get()){bDirty=true;break;}
    }
    if(bDirty||(RescanTimer-=Delta)<=0.f){RescanTimer=.25f;Rescan();}
    for(auto& Rig:Rigs)
    {
        auto* Mesh=Rig.Mesh.Get();
        if(!Mesh||!Mesh->IsRegistered()||Mesh->GetSkeletalMeshAsset()!=Rig.Asset.Get())continue;
        bool bVisible=false;
        for(const auto& Surface:Rig.VisibleSurfaces)
        {
            const auto* C=Surface.Component.Get();
            if(C&&C->IsVisible()&&!C->bHiddenInGame){bVisible=true;break;}
        }
        if(!bVisible)
        {
            // A weapon can stay registered through the entire next action.
            // Drop its offsets immediately even when no surface will Publish.
            for(auto& Surface:Rig.VisibleSurfaces)
                if(Surface.Correction)Surface.Correction->Clear();
            continue;
        }
        for(FSide& D:Rig.Sides)Drive(Mesh,D,Rig.Curves);
        Publish(Rig,*Mesh,true);
    }
}

void UFPSArmJointCorrectiveComponent::RefreshStation(){UpdateCurrent(0.f);}
void UFPSArmJointCorrectiveComponent::EndPlay(const EEndPlayReason::Type Reason)
{
    for(auto& Rig:Rigs)Reset(Rig);
    Rigs.Reset();Observed.Reset();ObservedCount=-1;
    Super::EndPlay(Reason);
}
void UFPSArmJointCorrectiveComponent::TickComponent(float DeltaTime,ELevelTick Type,FActorComponentTickFunction* Fn)
{
    Super::TickComponent(DeltaTime,Type,Fn);
#if WITH_EDITOR
    static const bool bMeasure=FParse::Param(FCommandLine::Get(),TEXT("ArmOfficialAudit"))&&FParse::Param(FCommandLine::Get(),TEXT("ArmSurfaceStats"));
    const double Begin=bMeasure?FPlatformTime::Seconds():0.;
    LastAuditTickMicros=0.;
#endif
    if(!IsShownLocally())
    {
        for(auto& Rig:Rigs)Reset(Rig);
        Rigs.Reset();Observed.Reset();ObservedCount=-1;RescanTimer=0.f;return;
    }
    if(auto* Spell=GetOwner()->FindComponentByClass<UFPSFireballComponent>())
        Spell->EnsureCastHandForFinalPose();
    UpdateCurrent(DeltaTime);
#if WITH_EDITOR
    if(bMeasure)LastAuditTickMicros=(FPlatformTime::Seconds()-Begin)*1.e6;
#endif
}
#if WITH_EDITOR
void UFPSArmJointCorrectiveComponent::AuditApply(){UpdateCurrent(0.f);}
int32 UFPSArmJointCorrectiveComponent::AuditExternalWeights() const
{
    int32 Total=0;
    for(const auto& R:Rigs)for(const auto& S:R.VisibleSurfaces)if(S.Correction)Total+=S.Correction->ActiveCount();
    return Total;
}
#endif
