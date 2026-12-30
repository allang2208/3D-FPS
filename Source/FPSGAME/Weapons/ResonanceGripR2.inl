// Shared post-blend correction on the first-person leader. No game clocks are advanced here.
#include "ResonanceGripR2.h"
#include "../FPSGAMECharacter.h"
#include "Animation/AnimSequence.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"

namespace ResonanceGrip
{
struct FKey { FVector3f P; FQuat4f Q; FQuat4f Fingers[19]; };
struct FStation
{
    const TCHAR* Definition;
    const TCHAR* Body;
    const TCHAR* Host;
    const TCHAR* Package;
    const TCHAR* Model;
    const TCHAR* Bone;
    int32 Group;
    const FKey* Route;
    FVector3f Origin;
    FQuat4f Axes;
    FVector3f NativeIdle, NativeAim;
};
#include "ResonanceData.inl"
static const FName Bones[] = {
    TEXT("clavicle_l"),TEXT("upperarm_l"),TEXT("upperarm_twist_01_l"),TEXT("upperarm_twist_02_l"),
    TEXT("lowerarm_l"),TEXT("lowerarm_twist_02_l"),TEXT("lowerarm_twist_01_l"),TEXT("lowerarm_aux_l"),TEXT("hand_l"),
    TEXT("index_metacarpal_l"),TEXT("index_01_l"),TEXT("index_02_l"),TEXT("index_03_l"),
    TEXT("middle_metacarpal_l"),TEXT("middle_01_l"),TEXT("middle_02_l"),TEXT("middle_03_l"),
    TEXT("ring_metacarpal_l"),TEXT("ring_01_l"),TEXT("ring_02_l"),TEXT("ring_03_l"),
    TEXT("pinky_metacarpal_l"),TEXT("pinky_01_l"),TEXT("pinky_02_l"),TEXT("pinky_03_l"),
    TEXT("thumb_01_l"),TEXT("thumb_02_l"),TEXT("thumb_03_l")
};
static int32 Lookup(const FString& Definition,const FString& Body)
{
    int32 Fallback=INDEX_NONE;
    for(int32 J=0;J<UE_ARRAY_COUNT(Stations);++J)
    {
        const FStation& S=Stations[J];
        if(Definition!=S.Definition)continue;
        if(!S.Body[0])Fallback=J;
        if(Body==S.Body)return J;
    }
    return Fallback;
}
FString MeshPath(const FString& Definition,const FString& Body)
{
    const int32 Id=Lookup(Definition,Body);
    return Id==INDEX_NONE?FString():FString(Stations[Id].Package);
}
void Seat(UStaticMeshComponent* Grip,const FString& Definition,const USkeletalMeshComponent* Host)
{
    if(!Host||!Host->GetSkeletalMeshAsset()||!Grip||!Grip->IsVisible()||!Grip->GetStaticMesh())return;
    // All configurations keep the native mount transform. ASH uses three different crowns.
    const int32 Id=Lookup(Definition,FString());
    if(Id<0)return;
    const FStation* S=&Stations[Id];
    if(Definition==TEXT("ue_ash12") || Definition==TEXT("ue_m16a2"))
        for(const FStation& Choice:Stations)
            if(Definition==Choice.Definition && Host->GetSkeletalMeshAsset()->GetFName()==FName(Choice.Host))
                {S=&Choice;break;}
    if(Grip->GetStaticMesh()->GetFName()==FName(S->Model))return;
    if(UStaticMesh* Model=LoadObject<UStaticMesh>(nullptr,S->Package))
    {
        Grip->EmptyOverrideMaterials();
        Grip->SetStaticMesh(Model);
    }
}

// Source-time windows are specific to the weapon and active clip. A clip can have multiple departures.
struct FWindow { FName Asset; int32 Route; float Begin,Outside,Return,End; };
#include "ResonanceWindows.inl"
static double WindowAmount(int32 Route,const UAnimSequence* Clip,double Time)
{
    if(!Clip)return -1.;
    auto EvalName = [&](const FName LookupName) -> double
    {
        double Result=-1.;
        for(int32 I=WindowOffsets[Route];I<WindowOffsets[Route+1];++I)
        {
            const FWindow& W=Windows[I];
            if(W.Asset!=LookupName)continue;
            if(W.Begin==0.f && W.Outside==0.f)return 0.;
            const double Out=W.Begin<0.f?1.:FMath::SmoothStep(double(W.Begin),double(W.Outside),Time);
            const double Back=W.End<0.f?0.:FMath::SmoothStep(double(W.Return),double(W.End),Time);
            Result=FMath::Max(Result,Out*(1.-Back));
        }
        return Result;
    };
    const FName Name=Clip->GetFName();
    double Result=EvalName(Name);
    if(Result<0.)
    {
        const FString Str=Name.ToString();
        if(Str.EndsWith(TEXT("_ext"))) Result=EvalName(FName(*Str.LeftChop(4)));
    }
    return Result;
}
// HRX inspect timing in 60 Hz source frames. Match both the host and
// the take so replacements and other actions keep their own release logic.
enum class EInspectExit : uint8 { QBZ, M4, M16 };
struct FInspectPath
{
    FName Clip;
    const TCHAR* Weapon;
    EInspectExit Exit;
    double Off,Back,Contact;
    FVector ReturnArc;
};
static const FInspectPath* InspectPath(const FString& Weapon,FName Clip)
{
    static const FInspectPath Paths[]={
        {TEXT("A_QBZ191_MW19_inspect"),TEXT("ue_qbz191"),EInspectExit::QBZ,17.,253.,264.,{4.,0.,-1.6}},
        {TEXT("A_M4A1_MW19_inspect"),TEXT("ue_m4a1"),EInspectExit::M4,20.,252.,266.,{4.,0.,-1.6}},
        {TEXT("A_HK416_MW19_inspect"),TEXT("ue_hk416"),EInspectExit::M4,20.,252.,266.,{4.,0.,-1.6}},
        {TEXT("A_M16_OT_angled_inspect"),TEXT("ue_m16a2"),EInspectExit::M16,20.,245.5,264.,{1.,0.,-.6}},
        {TEXT("A_M16_DV_angled_inspect"),TEXT("ue_m16a2"),EInspectExit::M16,20.,245.5,264.,{1.,0.,-.6}},
        {TEXT("A_M16_AO_angled_inspect"),TEXT("ue_m16a2"),EInspectExit::M16,20.,245.5,264.,{1.,0.,-.6}}
    };
    for(const auto& Path:Paths)
        if(Path.Clip==Clip && Weapon==Path.Weapon)return &Path;
    return nullptr;
}
// In component space the receiver rises during release. Take one continuous
// descending arc from the mounted hand to the native wrist below the frame.
// Both ends crossfade into the live pose, retaining the individual seat fit.
static void InspectExit(FVector& Pos,FQuat& Rot,const FVector& Center,const FQuat& Axes,double Frame,bool bM16)
{
    const double U=FMath::Clamp((Frame-4.)/16.,0.,1.);
    const double V=1.-U;
    const FVector P0=bM16?FVector(-2.6,-52.6,-20.):FVector(-2.5,-51.,-18.);
    const FVector P1(-7.,-57.,-19.);
    const FVector P2(-20.,-41.,bM16?-30.5:-28.5);
    const FVector P3=bM16?FVector(-29.35,-32.8,-41.8):FVector(-29.35,-31.3,-38.8);
    const FVector Guide=P0*(V*V*V)+P1*(3.*V*V*U)+P2*(3.*V*U*U)+P3*(U*U*U);
    const double Blend=FMath::SmoothStep(3.75,8.,Frame)*(1.-FMath::SmoothStep(16.,20.,Frame));
    Pos=FMath::Lerp(Pos,Axes.UnrotateVector(Guide-Center),Blend);
    // The angled M16 take reverses its wrist roll in f12-16. Turn once
    // toward the shared f18 orientation instead of following that reversal.
    const FQuat Held(.909,-.19,.13,.348);
    const FQuat Lowered(.8373,-.5001,.2199,.0233);
    const FQuat Turn=FQuat::Slerp(Held.GetNormalized(),Lowered.GetNormalized(),FMath::SmoothStep(4.,18.,Frame));
    Rot=FQuat::Slerp(Rot,Axes.Inverse()*Turn,Blend).GetNormalized();
}
// On the AK rig the hand comes up from below, already on the grip side.
// Follow the authored palm until it clears the box / bolt, meet the open
// fingers at route key 3, then close them. Times are 60 Hz source frames.
struct FAKReturn { FName Clip; double Start, Contact, Closed; };
static const FAKReturn* AKReturn(const UAnimSequence* Clip, double Frame)
{
    static const FAKReturn Returns[] = {
        {TEXT("A_AKM_MW19_reload"),106.,120.,130.},
        {TEXT("A_AKM_MW19_reload_empty"),141.,154.,164.},
        {TEXT("A_AKM_MW19_reload_drum"),122.,141.,151.},
        {TEXT("A_AKM_MW19_reload_empty_drum"),115.,132.,142.},
        {TEXT("A_A762_MW19_reload"),106.,120.,130.},
        {TEXT("A_A762_MW19_reload_empty"),141.,154.,164.},
        {TEXT("A_A762_MW19_reload_drum"),122.,141.,151.},
        {TEXT("A_A762_MW19_reload_empty_drum"),115.,132.,142.},
    };
    for(const auto& Window:Returns)
        if(Clip->GetFName()==Window.Clip && Frame>=Window.Start)return &Window;
    return nullptr;
}
static FVector Bound(const FVector& D,const FVector& Axis,double Minimum)
{
    const double Cos=D|Axis;
    if(Cos>=Minimum)return D;
    const double C=FMath::Clamp(Minimum,-.99999,.99999);
    const FVector Tangent=(D-Cos*Axis).GetSafeNormal(UE_SMALL_NUMBER,FVector(0.,-1.,0.));
    return Axis*C+Tangent*FMath::Sqrt(1.-C*C);
}
static FQuat Rotation(const FQuat4f& Quat){return FQuat(Quat).GetNormalized();}
}
void FResonanceSupport::Reset()
{
    Station=INDEX_NONE;
    bReady=false;
    LastTime=-1.;
    Release=0.;
    bHaveFree=false;
    Mounted.Reset();
}
bool FResonanceSupport::Cache(USkeletalMeshComponent& Mesh,int32 Index)
{
    using namespace ResonanceGrip;
    Reset();
    if(Index<0)return false;
    Station=Index;
    const FStation& S=Stations[Index];
    for(USceneComponent* Child:Mesh.GetAttachChildren())
        if(auto* Grip=Cast<UStaticMeshComponent>(Child); Grip && Grip->IsVisible() && Grip->GetStaticMesh() &&
           Grip->GetStaticMesh()->GetFName()==FName(S.Model))
            {Mounted=Grip;break;}
    if(!Mounted.IsValid())return false;
    static_assert(UE_ARRAY_COUNT(Bones)==Count+19);
    const FReferenceSkeleton& Ref=Mesh.GetSkeletalMeshAsset()->GetRefSkeleton();
    FrameBone=Ref.FindBoneIndex(FName(S.Bone));
    if(FrameBone<0)return false;
    for(int32 K=0;K<Count;K++)
    {
        Arm[K]=Ref.FindBoneIndex(Bones[K]);
        if(Arm[K]<0)
        {
            if(K==UpperA||K==UpperB||K==Aux||K==RollA||K==RollB)continue;
            return false;
        }
        Bind[K]=FTransform::Identity;
        for(int32 P=Arm[K];P>=0;P=Ref.GetParentIndex(P))Bind[K]*=Ref.GetRefBonePose()[P];
    }
    for(int32 J=0;J<19;J++)
    {
        Fingers[J]=Ref.FindBoneIndex(Bones[Count+J]);
        if(Fingers[J]<0)return false;
        Parents[J]=Ref.GetParentIndex(Fingers[J]);
        if(Parents[J]!=Arm[Hand] && (!J||Parents[J]!=Fingers[J-1]))return false;
    }
    RestUpper=Bind[Elbow].GetLocation()-Bind[Upper].GetLocation();
    RestFore=Bind[Hand].GetLocation()-Bind[Elbow].GetLocation();
    A=RestUpper.Size();B=RestFore.Size();
    if(A<1.||B<1.)return false;
    RestUpper/=A;RestFore/=B;
    BindPlane=(RestUpper^RestFore).GetSafeNormal();
    if(BindPlane.IsNearlyZero())return false;
    PalmNeutral=Bind[Hand].GetRotation().UnrotateVector(RestFore);
    bReady=true;return true;
}

void FResonanceSupport::Support(TArray<FTransform>& Pose,const FTransform& ToView,const FVector& Mid,
    double Tangent,bool bMail,double Weight) const
{
    using namespace ResonanceGrip;
    const auto& Palm=Pose[Arm[Hand]];
    const FVector H=Palm.GetLocation();
    const FVector Neutral=Palm.GetRotation().RotateVector(PalmNeutral);
    const FVector OldFore=(H-Pose[Arm[Elbow]].GetLocation()).GetSafeNormal(UE_SMALL_NUMBER,Neutral);
    const FVector Axis=(Mid-H).GetSafeNormal(UE_SMALL_NUMBER,Neutral);
    const FVector Guide=(.46*Axis+.54*OldFore).GetSafeNormal(UE_SMALL_NUMBER,Neutral);
    const FQuat Aim=FQuat::FindBetweenNormals(Neutral,Guide);
    const double Ratio=FMath::Min(.56,FMath::DegreesToRadians(7.5)/FMath::Max(double(UE_SMALL_NUMBER),Aim.GetAngle()));
    // A held wrist stays nearly neutral. During a handoff match the authored elbow
    // progressively, keeping both arm segments at their original lengths.
    const FVector Reach=FQuat::Slerp(FQuat::Identity,Aim,Ratio).RotateVector(Neutral);
    FVector F=FQuat::Slerp(FQuat::Identity,FQuat::FindBetweenNormals(OldFore,Reach),Weight).RotateVector(OldFore);
    const FVector OldUpper=Pose[Arm[Upper]].GetLocation();
    const FVector OldDir=(Pose[Arm[Elbow]].GetLocation()-OldUpper).GetSafeNormal(UE_SMALL_NUMBER,RestUpper);
    const FVector E=H-B*F;
    const FVector Toward=(E-OldUpper).GetSafeNormal(UE_SMALL_NUMBER,OldDir);
    FVector U=FMath::Lerp(OldDir,Toward,.60*Weight).GetSafeNormal(UE_SMALL_NUMBER,OldDir);
    // Clear the near frame with the shoulder first, without moving the fingers.
    const FVector Rim=ToView.GetRotation().UnrotateVector(FVector(FMath::Clamp(Tangent,.78,1.28),0.,1.).GetSafeNormal());
    const double Scale=FMath::Max(.001,ToView.GetScale3D().GetAbsMax());
    const double Edge=(ToView.TransformPosition(E)|ToView.GetRotation().RotateVector(Rim))/Scale;
    const double Min=(Edge+(bMail?14.:12.))/A;
    const FVector Cleared=Bound(U,Rim,Min);
    U=FMath::Lerp(U,Cleared,Weight).GetSafeNormal(UE_SMALL_NUMBER,U);
    const double Flex=U|F;
    if(Flex>.935 || Flex<-.78)
    {
        const FVector Side=(U-F*Flex).GetSafeNormal(UE_SMALL_NUMBER,ToView.GetRotation().UnrotateVector(FVector::DownVector));
        const double C=FMath::Lerp(Flex,FMath::Clamp(Flex,-.78,.935),Weight);
        U=(F*C+FMath::Sqrt(FMath::Max(0.,1.-C*C))*Side).GetSafeNormal(UE_SMALL_NUMBER,U);
    }
    const FVector S=E-A*U;
    const FQuat Deform=(Palm.GetRotation()*Bind[Hand].GetRotation().Inverse()).GetNormalized();
    const FQuat Aligned=(FQuat::FindBetweenNormals(Neutral,F)*Deform).GetNormalized();
    const FVector Normal=Aligned.RotateVector(BindPlane);
    const FVector Plane=(U^F).GetSafeNormal(UE_SMALL_NUMBER,Normal);
    const double Turn=FMath::Atan2(F| (Plane^Normal),Plane|Normal);
    const FQuat Swing=FQuat::FindBetweenNormals(RestUpper,RestFore);
    const FQuat Lower=(FQuat(F,-Turn)*Aligned).GetNormalized();
    const FQuat UpperTurn=(FQuat(U,Turn*.32)*FQuat::FindBetweenNormals(F,U)*Lower*Swing).GetNormalized();
    auto Set=[&](int32 K,int32 Pivot,const FVector& Where,const FQuat& Q)
    {
        if(Arm[K]<0)return;
        auto& P=Pose[Arm[K]];
        const FQuat R=FQuat::Slerp(P.GetRotation(),(Q*Bind[K].GetRotation()).GetNormalized(),Weight).GetNormalized();
        if(K==Pivot)P.SetLocation(Where);
        else P.SetLocation(FMath::Lerp(P.GetLocation(),Where+Q.RotateVector(Bind[K].GetLocation()-Bind[Pivot].GetLocation()),Weight));
        P.SetRotation(R);
    };
    for(int32 J:{Collar,Upper,UpperA,UpperB})Set(J,Upper,S,UpperTurn);
    for(int32 J:{Elbow,RollA,RollB,Aux})
    {
        const double W=J==RollA?.65:J==RollB?.98:.32;
        Set(J,Elbow,E,(FQuat(F,W*Turn)*Lower).GetNormalized());
    }
}
bool FResonanceSupport::Apply(USkeletalMeshComponent& Mesh,TArray<FTransform>& Pose,
    const FTransform& View,const UFPSGunplayAnimInstance& Anim,double VerticalTangent,bool bMail)
{
    using namespace ResonanceGrip;
    auto* Owner=Cast<AFPSGAMECharacter>(Mesh.GetOwner());
    if(!Owner||!Mesh.GetWorld()||!Owner->HasAngledForegrip()||Owner->AKMViewmodel.Get()!=&Mesh||Owner->IsDualWieldingPistols())
    {
        Reset();return false;
    }
    const FString* Body=Owner->AppliedWeaponVisualParts.Find(TEXT("body"));
    const int32 Id=Lookup(Owner->ActiveInventoryWeaponDefinition,Body?*Body:FString());
    if(Id<0){Reset();return false;}
    const FStation& SeatData=Stations[Id];
    if(Station!=Id||!bReady||!Mounted.IsValid()||!Mounted->IsVisible()||!Mounted->GetStaticMesh()||
        Mounted->GetStaticMesh()->GetFName()!=FName(SeatData.Model))
        if(!Cache(Mesh,Id))return false;
    const auto& Ref=Mesh.GetSkeletalMeshAsset()->GetRefSkeleton();
    if(Pose.Num()!=Ref.GetNum()||!Pose.IsValidIndex(FrameBone))return false;
    const FTransform& Root=Pose[FrameBone];
    FTransform& Palm=Pose[Arm[Hand]];
    if(Palm.GetScale3D().GetAbsMin()<UE_SMALL_NUMBER||Root.GetScale3D().GetAbsMin()<UE_SMALL_NUMBER)return false;
    const FQuat Axes=(Root.GetRotation()*Rotation(SeatData.Axes)).GetNormalized();
    const FVector Center=Root.TransformPositionNoScale(FVector(SeatData.Origin));
    const FVector Native=Root.InverseTransformPositionNoScale(Palm.GetLocation());
    const FVector Source=Axes.UnrotateVector(Palm.GetLocation()-Center);
    const FQuat SourceR=(Axes.Inverse()*Palm.GetRotation()).GetNormalized();
    const double Deviation=FMath::Min(FVector::Distance(Native,FVector(SeatData.NativeIdle)),
                                      FVector::Distance(Native,FVector(SeatData.NativeAim)));
    const double Distance=FVector::Distance(Source,FVector(SeatData.Route[0].P));
    const double Away=FMath::SmoothStep(2.2,14.,Deviation);
    const int32 Family=RouteId[Id];
    const auto State=Owner->GetWeaponState();
    const bool Inspect=State==EAKMWeaponState::Inspecting;
    const bool Reload=Owner->IsReloading();
    const bool Other=State==EAKMWeaponState::Equipping||State==EAKMWeaponState::QuickCombat;
    // Revolver tactical sprint is authored on a separate clock, including its exit.
    const bool bPistolSprint=Owner->IsRSH12Weapon() && Anim.PistolTactical.Weight>UE_SMALL_NUMBER;
    double Target=0.;
    if(Anim.SprintAlpha>UE_SMALL_NUMBER)
    {
        const double A1=WindowAmount(Family,Anim.SprintClip.Get(),Anim.SprintTime);
        const double A2=WindowAmount(Family,Anim.SprintLoopClip.Get(),Anim.SprintLoopTime);
        double Alpha=Anim.SprintLoopClip?Anim.SprintLoopAlpha:0.;
        double Sprint=FMath::Lerp(A1<0.?Away:A1,A2<0.?Away:A2,Alpha);
        if(Deviation>10.)Sprint=FMath::Max(Sprint,Away);
        Sprint=FMath::Min(Sprint,.285+.715*FMath::SmoothStep(1.5,7.,Deviation));
        Target=FMath::Clamp(Sprint*FMath::SmoothStep(.0,.72,double(Anim.SprintAlpha)),0.,1.);
    }
    if(bPistolSprint)
        Target=FMath::Max(Target,Away*FMath::SmoothStep(.0,.72,double(Anim.PistolTactical.Weight)));
    if(Anim.ActionClip&&Anim.ActionAlpha>UE_SMALL_NUMBER)
    {
        const double Intent=WindowAmount(Family,Anim.ActionClip.Get(),Anim.ActionTime);
        if(Inspect||Reload||Other||Intent>=0.)
        {
            double Travel=Intent<0.?Away:Intent;
            if(Deviation>10.)Travel=FMath::Max(Travel,Away);
            // Right-hand loading or a retained supporting grasp must not
            // disappear just because another weapon has a release interval.
            Travel=FMath::Min(Travel,.285+.715*FMath::SmoothStep(1.5,7.,Deviation));
            Target=FMath::Lerp(Target,Travel,FMath::SmoothStep(.0,.65,double(Anim.ActionAlpha)));
        }
    }
    else if(Inspect||Reload||Other)Target=FMath::Max(Target,Away);
    if(!bPistolSprint && !Anim.ActionClip && Anim.SprintAlpha<=UE_SMALL_NUMBER && !Inspect && !Reload && !Other)
        Target=0.;
    // Motion intent comes from the existing anim clocks. Cache just the progress,
    // so cancelling a sprint reverses the same route instead of snapping to idle.
    const double Time=Mesh.GetWorld()->GetTimeSeconds();
    const double DT=Time-LastTime;
    if(LastTime<0.||DT>.35||DT<0.)Release=Target;
    else Release+=FMath::Clamp(Target-Release,-9.5*DT,12.5*DT);
    LastTime=Time;
    const double Frame=60.*Anim.ActionTime;
    const FAKReturn* Return=Anim.ActionClip && Anim.ActionAlpha>UE_SMALL_NUMBER && Reload
        && (Owner->ActiveInventoryWeaponDefinition==TEXT("ue_akm") || Owner->ActiveInventoryWeaponDefinition==TEXT("ue_a762"))
        ? AKReturn(Anim.ActionClip.Get(),Frame) : nullptr;
    // R5 ends at f215, before the former R8 return window even starts.
    // Keep the hand free from drum seating through impact and converge on
    // the installed grip directly. A seek uses the current pose, never the
    // previous action's cached palm. Preserve the normal release at entry.
    const auto* Drum=Reload && Frame>=94. && Anim.ActionAlpha>UE_SMALL_NUMBER
        ? MW19DrumArm::Find(Anim.ActionClip.Get()) : nullptr;
    if(Drum)
    {
        static const FAKReturn DrumReturn{NAME_None,148.,166.,175.};
        static const FAKReturn M16Return{NAME_None,150.,167.,176.};
        Return=Drum->Count>16 ? &M16Return : &DrumReturn;
    }
    // Avoid reversing the long lateral release path or freezing the last
    // far-away wrist when the distance gate trips on consecutive frames.
    const auto* Path=Inspect && Anim.ActionClip && Anim.ActionAlpha>UE_SMALL_NUMBER
        ? InspectPath(Owner->ActiveInventoryWeaponDefinition,Anim.ActionClip->GetFName()) : nullptr;
    double Free,Phase;
    if(Path)
    {
        // Open on the installed seat. The handguard take may already start
        // 11 cm away. Never let proximity recapture the mid-clip wrist.
        const double LiftOff=FMath::SmoothStep(3.75,Path->Off,Frame);
        const double Land=FMath::SmoothStep(Path->Back,Path->Contact,Frame);
        Free=LiftOff*(1.-Land);
        Phase=.268*FMath::SmoothStep(1.,7.5,Frame)*(1.-FMath::SmoothStep(262.,271.,Frame));
    }
    else
    {
        Free=Return ? 1.-FMath::SmoothStep(Return->Start,Return->Contact,Frame)
                    : FMath::SmoothStep(.67,1.,Release);
        Phase=Return ? .268*(1.-FMath::SmoothStep(Return->Contact-2.,Return->Closed,Frame))
                     : FMath::Clamp(Release,0.,1.);
    }
    const bool Guided=Return!=nullptr || Path!=nullptr;
    if(Guided)Release=FMath::Lerp(Phase,1.,Free);
    const bool IsFree=Guided ? Free>0. : (Deviation>6. && Distance>8. && Target>.45);
    if(IsFree || (Free>0. && !bHaveFree))
    {
        LastFreeLocation=Source;LastFreeOrientation=SourceR;
        for(int32 J=0;J<19;J++)LastFreeDigits[J]=(Pose[Parents[J]].GetRotation().Inverse()*Pose[Fingers[J]].GetRotation()).GetNormalized();
        bHaveFree=IsFree;
    }
    if(Phase<.02)bHaveFree=false;
    if(Free>=1.-UE_SMALL_NUMBER && IsFree)return false;

    static constexpr double Times[]={0.,.092,.182,.268,.351,.449,.558,.670};
    int32 K=0;
    while(K<6&&Phase>Times[K+1])++K;
    const double T=FMath::Clamp((Phase-Times[K])/(Times[K+1]-Times[K]),0.,1.);
    const ResonanceGrip::FKey& Start=SeatData.Route[K];
    const ResonanceGrip::FKey& End=SeatData.Route[K+1];
    FVector Pos=FMath::Lerp(FVector(Start.P),FVector(End.P),T);
    FQuat Rot=FQuat::Slerp(Rotation(Start.Q),Rotation(End.Q),T).GetNormalized();
    if(Free>0.)
    {
        // The knuckles clear the side first. Bend the joining segment around
        // the bottom rear corner before handing over to the magazine or inspect pose.
        const double Arc=4.*Free*(1.-Free);
        Pos=FMath::Lerp(Pos,LastFreeLocation,Free);
        Rot=FQuat::Slerp(Rot,LastFreeOrientation,Free).GetNormalized();
        if(Path)
        {
            if(Frame>=Path->Off)
            {
                Pos+=Path->ReturnArc*Arc;
                if(Path->Exit==EInspectExit::M4)
                {
                    // Round off the f258 corner under the grip. Fade back
                    // before contact so the last approach follows this receiver.
                    const double Land=FMath::SmoothStep(Path->Back,264.,Frame);
                    const FVector Bridge=FMath::Lerp(FVector(5.,-36.7,-16.4),FVector(-2.,-54.,-26.4),Land)
                        +FVector(.3,-2.,-5.8)*(4.*Land*(1.-Land));
                    const double Weight=FMath::SmoothStep(Path->Back,255.,Frame)*(1.-FMath::SmoothStep(260.,265.,Frame));
                    Pos=FMath::Lerp(Pos,Axes.UnrotateVector(Bridge-Center),Weight);
                }
            }
            else if(Path->Exit==EInspectExit::QBZ)
                Pos+=Axes.UnrotateVector(FVector(-6.,0.,-8.8))*Arc;
            else InspectExit(Pos,Rot,Center,Axes,Frame,Path->Exit==EInspectExit::M16);
        }
        else if(Return)Pos+=FVector(3.6,0.,-1.2)*Arc;
        else if(LastFreeLocation.X<15. && LastFreeLocation.Y<11.)Pos+=FVector(5.,-5.,-3.)*Arc;
    }
    Palm.SetLocation(Center+Axes.RotateVector(Pos));
    Palm.SetRotation((Axes*Rot).GetNormalized());
    for(int32 J=0;J<19;++J)
    {
        FQuat Q=FQuat::Slerp(Rotation(Start.Fingers[J]),Rotation(End.Fingers[J]),T).GetNormalized();
        if(Free>0.)Q=FQuat::Slerp(Q,LastFreeDigits[J],Free).GetNormalized();
        FTransform Local=Ref.GetRefBonePose()[Fingers[J]];
        Local.SetRotation(Q);
        Pose[Fingers[J]]=Local*Pose[Parents[J]];
    }
    // Keep the M16 forearm aligned to the guided wrist through the
    // take's early roll, then ease the elbow back onto the native pose.
    const double ArmFree=Path && Path->Exit==EInspectExit::M16 && Frame<Path->Off
        ? FMath::SmoothStep(11.,Path->Off,Frame) : Free;
    Support(Pose,View,Pose[Fingers[5]].GetLocation(),VerticalTangent,bMail,1.-ArmFree);
    return true;
}
