#include "GunplayRecoilMotion.h"
#include "Saiga12KWeaponAssets.h"
#include "Animation/AnimSequence.h"
#include "WeaponHandling.h"
#include "FPSVisualRecoil.h"
#include "RifleAxialRecoil.h"
#include "M24Recoil.h"

namespace GunplayRecoil
{
struct FKey
{
    float X,Y,Z, RX,RY,RZ;
    FVector Shift() const {return FVector(X,Y,Z);}
    FVector Turn() const {return FVector(RX,RY,RZ);}
};
struct FTrack
{
    const TCHAR* Path;
    const FKey* Samples;
    int32 Count,Peak;
    float Hz,Recoil,Shake,StabilityMultiplier;
    const TCHAR* Definition = nullptr;
};
#include "PistolRecoilCalibration.inl"
#include "X13Recoil.inl"
#include "DualAkimboMW19Recoil.inl"
#include "DualRevolversMW19Recoil.inl"
#include "RevolverSingleRecoil.inl"

enum class EFill : uint8 { Native, Reference, Feed, Marksman, Bolt, Tube, Pump };
struct FLongProfile
{
    const TCHAR* Definition;
    const FTrack *Hip,*ADS,*Last;
    EFill Mode;
    float Window;
};
#include "LongGunCalibration.inl"

static const FTrack* FindTrack(const UAnimSequence* Clip,const FString& Definition)
{
    if(!Clip)return nullptr;
    const FString Path=Clip->GetPathName();
    if(!Definition.IsEmpty())
    {
        for(const auto& Track:RevolverSingleTracks)
            if(Track.Definition && Definition.Equals(Track.Definition,ESearchCase::IgnoreCase)
                && Path.Equals(Track.Path,ESearchCase::IgnoreCase))
                return &Track;
    }
    for(const auto& Track:RevolverSingleTracks)
        if(!Track.Definition && Path.Equals(Track.Path,ESearchCase::IgnoreCase))
            return &Track;
    for(const auto& Track:RevolverSingleTracks)
        if(Path.Equals(Track.Path,ESearchCase::IgnoreCase))
            return &Track;
    for(const auto& Track:MW19AkimboTracks)
        if(Path.Equals(Track.Path,ESearchCase::IgnoreCase))return &Track;
    for(const auto& Track:MW19RevolverTracks)
        if(Path.Equals(Track.Path,ESearchCase::IgnoreCase))return &Track;
    for(const auto& Track:X13Tracks)
        if(Path.Equals(Track.Path,ESearchCase::IgnoreCase))return &Track;
    for(const auto& Track:Tracks)
        if(Path.Equals(Track.Path,ESearchCase::IgnoreCase))return &Track;
    return nullptr;
}

static FQuat Rotation(const FVector& Vector)
{
    const double Angle=Vector.Size();
    return Angle>UE_SMALL_NUMBER?FQuat(Vector/Angle,Angle):FQuat::Identity;
}

struct FPulse
{
    FVector Shift,Turn;
};
static FPulse Read(const FTrack& Track,float Frame)
{
    const int32 Last=Track.Count-1;
    Frame=FMath::Clamp(Frame,0.f,float(Last));
    const int32 I=FMath::Min(FMath::FloorToInt(Frame),Last-1);
    const auto& A=Track.Samples[I];
    const auto& B=Track.Samples[I+1];
    return {FMath::Lerp(A.Shift(),B.Shift(),Frame-I),FMath::Lerp(A.Turn(),B.Turn(),Frame-I)};
}

static float ReturnProgress(float U,float Ratio)
{
    return (U/FMath::Lerp(Ratio,1.f,U)-U)*FMath::SmoothStep(0.f,.12f,U);
}

static FPulse Desired(const FImpulse& Shot,float Frame)
{
    const auto& T=*Shot.Track;
    const float Last=float(T.Count-1);
    // Only remap the return. The first impulse, contact and section endpoints
    // stay on the source clock. The slide and trigger never see this clock.
    const float U=FMath::Clamp((Frame-T.Peak)/(Last-T.Peak),0.f,1.f);
    const float At=Frame+(Last-T.Peak)*ReturnProgress(U,Shot.Recovery);
    const auto Pose=Read(T,At);
    // Some last shots end on the first frame of an empty reload. Hand that
    // exact pose back at the join, including a partially raised Eagle.
    const float Gain=FMath::Lerp(Shot.Gain,1.f,FMath::SmoothStep(.78f,1.f,U));
    return {Pose.Shift*Gain,Pose.Turn*Gain};
}

void FPlayer::Reset()
{
    InAction={};
    AfterBlend={};
    Current={};
    Previous={};
    Sequence.Reset();
    PriorAge=0.f;
}

bool FPlayer::Matches(const UAnimSequence* Clip) const
{
    return Current.Track&&Clip&&Sequence.Get()==Clip;
}

bool FPlayer::Begin(UAnimSequence* Clip,const FWeaponHandling& Handling,float Modifier,float PlayRate,double Now,
    const FString& Definition)
{
    const auto* Track=FindTrack(Clip,Definition);
    if(!Track||Clip->GetPlayLength()<=UE_SMALL_NUMBER)
    {
        Reset();
        return false;
    }
    Start(Track,Clip,Handling,Modifier,PlayRate,Now,nullptr);
    return true;
}

void FPlayer::Start(const FTrack* Track,UAnimSequence* Clip,const FWeaponHandling& Handling,
    float Modifier,float PlayRate,double Now,const FLongProfile* LongGun)
{
    // Event time, not last tick's sampled age. Only the former return may
    // survive a new shot. Never accumulate a chain of old recoil impulses.
    PriorAge=FMath::Max(0.f,float(Now-Started));
    if(!LongGun)PriorAge*=Current.Rate;
    Previous=Current.Track&&Sequence.IsValid()&&Current.LongGun==LongGun&&PriorAge<Current.Length?Current:FImpulse{};
    Current={};
    InAction={};
    AfterBlend={};
    Started=Now;
    Sequence=Clip;
    const auto Reference=FWeaponHandling::FromIndices(Track->Recoil,Track->Shake,Track->StabilityMultiplier);
    Current.Track=Track;
    Current.LongGun=LongGun;
    Current.Length=Clip->GetPlayLength();
    Current.Rate=FMath::Max(.001f,PlayRate);
    Current.Gain=FMath::Sqrt(FMath::Max(0.f,Handling.RecoilScale*Modifier)/FMath::Max(.001f,Reference.RecoilScale));
    Current.Recovery=Handling.RecoveryTimeScale/Reference.RecoveryTimeScale;
}

FDelta FPlayer::Sample(UAnimSequence* Clip,float ClipTime,float Alpha)
{
    if(!Matches(Clip))
    {
        Reset();
        return {};
    }
    const float Frame=FMath::Clamp(ClipTime/Current.Length,0.f,1.f)*(Current.Track->Count-1);
    const auto Native=Read(*Current.Track,Frame);
    const auto Target=Desired(Current,Frame);
    const float Weight=FMath::Clamp(Alpha,0.f,1.f);
    // The graph is already playing Native. Substitute only the difference
    // around the live gun pivot. An unmodified donor adds exactly zero.
    FVector Shift=(Target.Shift-Native.Shift)*Weight;
    FQuat Turn=FQuat::Slerp(FQuat::Identity,Rotation(Target.Turn)*Rotation(Native.Turn).Inverse(),Weight);
    if(Previous.Track)
    {
        const float Age=PriorAge+ClipTime*Previous.Rate/Current.Rate;
        if(Age<Previous.Length&&Frame<Current.Track->Peak)
        {
            const float OutFrame=Age/Previous.Length*(Previous.Track->Count-1);
            const auto Tail=Desired(Previous,OutFrame);
            const float Fade=(1.f-FMath::SmoothStep(0.f,float(Current.Track->Peak),Frame))*
                FMath::SmoothStep(0.f,.035f,Previous.Length-Age);
            Shift+=Tail.Shift*Fade;
            Turn=Rotation(Tail.Turn*Fade)*Turn;
        }
        else Previous={};
    }
    FDelta Delta;
    Delta.Shift=Shift;
    Delta.Turn=Turn.GetNormalized();
    Delta.Active=!Shift.IsNearlyZero(1.e-5)||!Delta.Turn.Equals(FQuat::Identity,1.e-6);
    return Delta;
}

// Match the actual weapon first. The Saiga shares the AKM clip and the SVCh
// shares the SVD clip. Their per-item handling is independent of clip paths.
static bool UsesReference(EFill Mode)
{
    return Mode==EFill::Reference||Mode==EFill::Marksman||Mode==EFill::Feed;
}

bool FPlayer::BeginLong(const FString& Definition,UAnimSequence* Clip,const FWeaponHandling& Handling,
    float Modifier,float PlayRate,double Now,float FillScale)
{
    if(Clip&&Clip->GetPlayLength()>UE_SMALL_NUMBER)
    {
        for(const auto& P:LongProfiles)
        {
            if(Definition!=P.Definition)continue;
            FString Path=Clip->GetPathName();
            // All six fitted poses share the exact R1 receiver movement. Resolve only
            // their two fire tracks against the original per-weapon calibration.
            if (Definition==Saiga12KWeaponAssets::Definition && Path.StartsWith(Saiga12KWeaponAssets::MotionRoot))
            {
                if (Path.EndsWith(TEXT("_fire_ads"))) Path=P.ADS->Path;
                else if (Path.EndsWith(TEXT("_fire"))) Path=P.Hip->Path;
            }
            if (Definition==TEXT("ue_m24") && Path.StartsWith(TEXT("/Game/Weapons/M24_MW19_20261223/")))
            {
                if (Path.EndsWith(TEXT("_fire_ads_light"))) Path=P.ADS->Path;
                else if (Path.EndsWith(TEXT("_fire_light"))) Path=P.Hip->Path;
            }
            for(const FTrack* T:{P.Hip,P.ADS,P.Last})
            {
                if(!T||!Path.Equals(T->Path,ESearchCase::IgnoreCase))continue;
                Start(T,Clip,Handling,Modifier,PlayRate,Now,&P);
                Current.FillScale=FillScale;
                // The 100 ms feed clock must never truncate or accelerate the
                // shoulder recovery. Pump and bolt motion keep their own rate.
                Current.Length=UsesReference(P.Mode)?P.Window:P.Window/Current.Rate;
                return true;
            }
            break;
        }
    }
    Reset();
    return false;
}

void FPlayer::SetOptics(float Weight,float Zoom,float Convergence)
{
    OpticWeight=Weight;
    ZoomT=Zoom;
    OpticConvergence=Convergence;
}

static FPulse BlendPulse(const FPulse& A,const FPulse& B,float W)
{
    return {FMath::Lerp(A.Shift,B.Shift,W),FMath::Lerp(A.Turn,B.Turn,W)};
}

static FDelta Difference(const FPulse& A,const FPulse& B)
{
    FDelta Result;
    Result.Shift=A.Shift-B.Shift;
    Result.Turn=(Rotation(A.Turn)*Rotation(B.Turn).Inverse()).GetNormalized();
    Result.Active=!Result.Shift.IsNearlyZero(1.e-5)||!Result.Turn.Equals(FQuat::Identity,1.e-6);
    return Result;
}

static FPulse AtTime(const FTrack& T,float Seconds)
{
    return Read(T,Seconds*T.Hz);
}

static FPulse NativeAt(const FImpulse& Shot,float Time,float Aim)
{
    const auto& P=*Shot.LongGun;
    if(Shot.Track==P.Last||P.Hip==P.ADS)return AtTime(*Shot.Track,Time);
    // The same weight and source time are used by the two fire evaluators.
    return BlendPulse(AtTime(*P.Hip,Time),AtTime(*P.ADS,Time),Aim);
}

static FPulse CalibratedAt(const FImpulse& Shot,const FTrack& T,float Time)
{
    auto Input=Shot;
    Input.Track=&T;
    return Desired(Input,FMath::Min(float(T.Count-1),Time*T.Hz));
}

static FPulse AuthoredAt(const FImpulse& Shot,float Time,float Aim)
{
    const auto& P=*Shot.LongGun;
    const auto& Hip=Shot.Track==P.Last?*P.Last:*P.Hip;
    auto Low=CalibratedAt(Shot,Hip,Time);
    auto High=CalibratedAt(Shot,*P.ADS,Time);
    if(P.Mode==EFill::Bolt)
    {
        // M24 has axial recoil in the source. Use the original short pitch
        // profile only for the deflection missing from that source. Never
        // amplify the hand-operated bolt or feed the old axial pulse again.
        const auto M=M24Recoil::VisualProfile();
        const float U=FMath::Clamp((Time-.033f)/(P.Window-.033f),0.f,1.f);
        const float Sample=Time+(P.Window-.033f)*ReturnProgress(U,Shot.Recovery);
        const float Wave=M24Recoil::Pulse(Sample)*Shot.Gain*Shot.FillScale;
        Low.Turn.X=FMath::Min(Low.Turn.X,-M.ClipRotation.X*Wave);
        High.Turn=FVector(-M.ClipADSRotation.X*Wave,0.,0.);
        High.Shift.X=High.Shift.Z=0.;
    }
    if(P.Mode==EFill::Pump||P.Mode==EFill::Tube)
    {
        // Shared one-take shotgun rigs. Keep the axial stroke through ADS,
        // with sight-line convergence instead of the hip roll/lateral sweep.
        High=Low;
        High.Shift.X=High.Shift.Z=0.;
        High.Turn=FVector::ZeroVector;
    }
    return BlendPulse(Low,High,Aim);
}

static FPulse ReferenceAt(const FImpulse& Shot,float Age,float Aim)
{
    const auto& P=*Shot.LongGun;
    const bool Marksman=P.Mode==EFill::Marksman;
    const auto Profile=Marksman?RifleAxialRecoil::EProfile::SVD:RifleAxialRecoil::EProfile::Reference;
    constexpr float Peak=.033f;
    const float U=FMath::Clamp((Age-Peak)/(P.Window-Peak),0.f,1.f);
    const float Time=Age+(P.Window-Peak)*ReturnProgress(U,Shot.Recovery);
    const float Weight=Shot.Gain*Shot.FillScale*(1.f-FMath::SmoothStep(.75f,1.f,U));
    // Compensation(...,Reference) returns the full reference. Measured
    // native travel is removed separately, exactly once, in the action node.
    const auto Axial=RifleAxialRecoil::Compensation(Time,Profile,false);
    const float HipWave=FPSVisualRecoil::ClipWave(Time)*Weight*(1.f-Aim);
    const FVector Rot=FPSVisualRecoil::ReferenceClipRotation();
    // UE component space: +Y is rearward and -X is muzzle rise.
    return {FVector(FPSVisualRecoil::ReferenceClipPosition().X*100.*HipWave,
        FMath::Lerp(Axial.X,Axial.Y,Aim)*100.*Weight,0.),
        FVector(-Rot.X,-Rot.Z,-Rot.Y)*HipWave};
}

static FPulse ReturnAt(const FImpulse& Shot,float Age,float Aim)
{
    if(UsesReference(Shot.LongGun->Mode))return ReferenceAt(Shot,Age,Aim);
    return AuthoredAt(Shot,Age*Shot.Rate,Aim);
}

void FPlayer::UpdateLong(const FString& Definition,UAnimSequence* Action,float ClipTime,float Alpha,
    float Aim,double Now,float Dt,float& SettledAxialCM)
{
    InAction={};
    AfterBlend={};
    if(!IsLong())return;
    const auto& P=*Current.LongGun;
    const float Age=float(FMath::Max(0.,Now-Started));
    const bool Active=Matches(Action);
    if(Definition!=P.Definition||Age>=Current.Length||!Sequence.IsValid()||
       (!Active&&!UsesReference(P.Mode))||(!Active&&Action&&Alpha>=1.f))
    {
        // The final part of this pulse already hands the optic back to
        // the native pose. Do not replay its filtered remainder at idle.
        SettledAxialCM=0.f;
        Reset();
        return;
    }
    Aim=FMath::Clamp(Aim,0.f,1.f);
    const FPulse Zero{FVector::ZeroVector,FVector::ZeroVector};
    const float W=Active?1.f:1.f-FMath::Clamp(Alpha,0.f,1.f);
    const auto Native=Active?NativeAt(Current,ClipTime,Aim):Zero;
    const bool Reference=UsesReference(P.Mode);
    auto Target=Reference?ReferenceAt(Current,Age,Aim):AuthoredAt(Current,ClipTime,Aim);
    const float Phase=Age/Current.Length;
    const float Exit=1.f-FMath::SmoothStep(.74f,1.f,Phase);
    FPulse Tail=Zero;
    float CarryShare=0.f;
    if(Previous.Track)
    {
        const float At=PriorAge+Age;
        const float Join=Reference?.033f:float(Current.Track->Peak)/Current.Track->Hz/Current.Rate;
        if(At<Previous.Length&&Age<Join)
        {
            const float Fade=(1.f-FMath::SmoothStep(0.f,Join,Age))*
                FMath::SmoothStep(0.f,.035f,Previous.Length-At);
            CarryShare=Fade;
            Tail=BlendPulse(Zero,ReturnAt(Previous,At,Aim),CarryShare);
        }
        else Previous={};
    }
    // Share the live scope damper, including its state through a burst.
    const float CombinedY=float(Target.Shift.Y+Tail.Shift.Y);
    const float Scoped=FPSVisualRecoil::StabilizeScope(FMath::Clamp(CombinedY,-1.f,5.5f),
        OpticWeight,ZoomT,Dt,SettledAxialCM);
    const float Magnification=FMath::Lerp(1.f,OpticConvergence,Aim);
    Tail.Turn*=Magnification;
    Target.Turn*=Magnification;
    Target.Shift.X*=Magnification;
    Target.Shift.Z*=Magnification;
    Tail.Shift.X*=Magnification;
    Tail.Shift.Z*=Magnification;
    if(OpticWeight>UE_SMALL_NUMBER)
    {
        // A newly triggered action may have zero blend on the first frame.
        // Scale the carry itself as well, avoiding an unfiltered first frame.
        const float DifferenceCM=(Scoped-CombinedY)*Aim*Exit;
        Tail.Shift.Y+=DifferenceCM*CarryShare;
        Target.Shift.Y+=DifferenceCM*(1.f-CarryShare);
    }
    if(Reference)
    {
        // Only subtract the pose while it is actually being evaluated.
        // Play the resulting recoil independently across short feed clips.
        if(Active&&P.Mode==EFill::Feed)
            InAction=Difference(BlendPulse(Native,Zero,Current.FillScale),Native);
        Target.Shift+=Tail.Shift;
        Target.Turn+=Tail.Turn;
        AfterBlend=Difference(BlendPulse(Zero,Target,W),Zero);
    }
    else
    {
        // Restore the exact hand pose before the bolt / pump takes over.
        // M24's mounted stabilizer runs after this correction.
        InAction=Difference(BlendPulse(Native,Target,Exit),Native);
        AfterBlend=Difference(Tail,Zero);
    }
}
}
