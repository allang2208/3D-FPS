#include "PistolAirCarry.h"

namespace G18Air
{
    struct FKey { float X,Y,Z,RX,RY,RZ; };
    #include "G18AirMotion.inl"

    static void Sample(TConstArrayView<FKey> Keys,float Frame,FVector& Offset,FVector& Angles)
    {
        const float F=FMath::Clamp(Frame,0.f,float(Keys.Num()-1));
        const int32 I=FMath::Min(FMath::FloorToInt(F),Keys.Num()-2);
        const FKey& A=Keys[I];
        const FKey& B=Keys[I+1];
        Offset=FMath::Lerp(FVector(A.X,A.Y,A.Z),FVector(B.X,B.Y,B.Z),F-I);
        Angles=FMath::Lerp(FVector(A.RX,A.RY,A.RZ),FVector(B.RX,B.RY,B.RZ),F-I);
    }
}

void FPistolAirCarry::AdvanceX13(float Delta,bool Falling,bool UpwardLaunch,bool Grounded,float Impact)
{
    using namespace G18Air;
    const auto Enter=[this](EPhase Next)
    {
        EntryDisplacement=Displacement;
        EntryRotation=RotationVector;
        Phase=Next;
        BlendAge=Age=0.f;
    };
    if(Falling)
    {
        if(Phase==EPhase::Rest || Phase==EPhase::Land)
            Enter(UpwardLaunch?EPhase::Launch:EPhase::Falling);
    }
    else if(Phase==EPhase::Launch || Phase==EPhase::Falling)
    {
        LandingGain=Grounded?FMath::Clamp(Impact,0.f,1.25f):0.f;
        Enter(EPhase::Land);
    }
    if(Phase==EPhase::Rest)return;

    Age+=Delta;
    const float LaunchLength=(UE_ARRAY_COUNT(Takeoff)-1)/TakeoffHz;
    if(Phase==EPhase::Launch && Age>=LaunchLength)
    {
        const float Remainder=Age-LaunchLength;
        Enter(EPhase::Falling);
        Age=Remainder;
    }
    BlendAge+=Delta;
    FVector Offset,Angles;
    if(Phase==EPhase::Launch)
        Sample(MakeArrayView(Takeoff),Age*TakeoffHz,Offset,Angles);
    else if(Phase==EPhase::Falling)
    {
        const float Last=float(UE_ARRAY_COUNT(Fall)-1);
        const float Frame=FMath::Fmod(Age*FallHz,Last);
        Age=Frame/FallHz;
        Sample(MakeArrayView(Fall),Frame,Offset,Angles);
    }
    else
    {
        Sample(MakeArrayView(Touchdown),Age*TouchdownHz,Offset,Angles);
        Offset*=LandingGain;
        Angles*=LandingGain;
        if(Age*TouchdownHz>=UE_ARRAY_COUNT(Touchdown)-1)Phase=EPhase::Rest;
    }
    // A short hop can land anywhere in the take. Crossfade from the actual
    // outgoing result, including when another jump interrupts the landing.
    const float U=FMath::SmoothStep(0.f,Phase==EPhase::Land?.105f:.075f,BlendAge);
    Displacement=FMath::Lerp(EntryDisplacement,Offset,U);
    RotationVector=FMath::Lerp(EntryRotation,Angles,U);
}

FTransform FPistolAirCarry::X13Transform(float Weight,bool Mirror,const FVector& MeshScale) const
{
    if(Weight<=UE_SMALL_NUMBER || Phase==EPhase::Rest)return FTransform::Identity;
    FVector Pivot=G18Air::Pivot*FVector(MeshScale.Y,MeshScale.X,MeshScale.Z);
    FVector Move=Displacement*FVector(MeshScale.Y,MeshScale.X,MeshScale.Z)*Weight;
    FVector Axis=RotationVector*Weight;
    if(Mirror)
    {
        Pivot.Y=-Pivot.Y;
        Move.Y=-Move.Y;
        Axis.X=-Axis.X;
        Axis.Z=-Axis.Z;
    }
    const double Radians=Axis.Size();
    const FQuat Q=Radians>UE_SMALL_NUMBER?FQuat(Axis/Radians,Radians):FQuat::Identity;
    return FTransform(Q,Pivot-Q.RotateVector(Pivot)+Move);
}
