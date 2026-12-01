#include "FPSImpactFXSubsystem.h"
#include "Shield/ShieldImpactFXSubsystem.h"
#include "Camera/CameraComponent.h"
#include "Engine/World.h"

void UFPSImpactFXSubsystem::SpawnGuardClash(const FVector& Point,const FVector& Normal,bool bParried,UCameraComponent* ViewCamera)
{
    if(!bReady||!IsValid(ViewCamera)||!GetWorld())return;
    const FVector ToHit=Point-ViewCamera->GetComponentLocation();
    const float DistSq=ToHit.SizeSquared();
    if(DistSq>FMath::Square(4500.f))return;
    Camera=ViewCamera;
    const FVector Axis=Normal.GetSafeNormal(SMALL_NUMBER,FVector::UpVector);
    const double Now=GetWorld()->GetTimeSeconds();
    // Reuse TorchSparkSlots (group 9, indices 424..615) which share M_ImpactSparkV1 and support custom velocity/color/streaks.
    constexpr int32 GroupStart=424;
    constexpr int32 GroupCount=TorchSparkSlots;
    const int32 Desired=bParried?26:14;
    int32 Spawned=0;
    for(int32 Attempt=0;Attempt<GroupCount&&Spawned<Desired&&ActiveParticles<MaxActiveParticles;++Attempt)
    {
        const int32 Slot=(TorchSparkCursor+Attempt)%GroupCount;
        FParticle& P=Particles[GroupStart+Slot];
        if(P.Life>0.f)continue;
        TorchSparkCursor=(Slot+1)%GroupCount;
        P=FParticle();
        P.Born=Now;
        const bool bStreak=bParried?(Spawned%2==0):(Spawned%3==0);
        const FVector Dir=FMath::VRandCone(Axis,bParried?1.35f:.95f);
        P.Position=Point+Dir*FMath::FRandRange(1.f,4.5f);
        const float Speed=bParried
            ?(bStreak?FMath::FRandRange(310.f,520.f):FMath::FRandRange(140.f,290.f))
            :(bStreak?FMath::FRandRange(220.f,360.f):FMath::FRandRange(90.f,195.f));
        P.Velocity=Dir*Speed+FVector::UpVector*FMath::FRandRange(18.f,68.f);
        P.EmberDrag=bStreak?2.4f:1.9f;
        P.EmberDrift=FVector::ZeroVector;
        P.Gravity=bStreak?-260.f:-320.f;
        P.Life=bParried?FMath::FRandRange(.16f,.36f):FMath::FRandRange(.14f,.28f);
        const float Width=bParried?FMath::FRandRange(1.2f,2.0f):FMath::FRandRange(.85f,1.35f);
        P.Size=FVector(Width,Width*(bStreak?(bParried?7.5f:5.5f):2.0f),1.f);
        // Blazing gold-white for perfect parry; crisp steel-orange for regular block.
        P.Color=bParried
            ?FLinearColor(1.f,FMath::FRandRange(.84f,.97f),FMath::FRandRange(.32f,.68f),1.f)
            :FLinearColor(1.f,FMath::FRandRange(.52f,.76f),FMath::FRandRange(.14f,.30f),1.f);
        P.Opacity=1.f;
        P.Variation=FMath::FRand();
        P.Rotation=FRotator(P.Variation*180.f,0.f,0.f);
        P.Spin=FRotator(FMath::FRandRange(120.f,320.f),90.f,FMath::FRandRange(-260.f,260.f));
        P.bHasLandingPlane=false;
        ++ActiveParticles;
        ++Spawned;
    }
}

void UFPSImpactFXSubsystem::SpawnShieldRimSparks(const FVector& Point,const FVector& Normal,int32 Count,UCameraComponent* ViewCamera)
{
    if(!bReady||Count<=0||!IsValid(ViewCamera)||!GetWorld())return;
    const FVector ToHit=Point-ViewCamera->GetComponentLocation();
    if(ToHit.SizeSquared()>FMath::Square(2800.f))return;
    Camera=ViewCamera;
    const FVector Axis=Normal.GetSafeNormal(SMALL_NUMBER,FVector::UpVector);
    const double Now=GetWorld()->GetTimeSeconds();
    constexpr int32 GroupStart=424;
    constexpr int32 GroupCount=TorchSparkSlots;
    const int32 Desired=FMath::Clamp(Count,1,8);
    int32 Spawned=0;
    for(int32 Attempt=0;Attempt<GroupCount&&Spawned<Desired&&ActiveParticles<MaxActiveParticles;++Attempt)
    {
        const int32 Slot=(TorchSparkCursor+Attempt)%GroupCount;
        FParticle& P=Particles[GroupStart+Slot];
        if(P.Life>0.f)continue;
        TorchSparkCursor=(Slot+1)%GroupCount;
        P=FParticle();
        P.Born=Now;
        const bool bStreak=(Spawned%2==0);
        const FVector Dir=FMath::VRandCone(Axis,.85f);
        P.Position=Point+Dir*FMath::FRandRange(1.f,4.f);
        const float Speed=bStreak?FMath::FRandRange(220.f,380.f):FMath::FRandRange(100.f,200.f);
        P.Velocity=Dir*Speed+FVector::UpVector*FMath::FRandRange(12.f,48.f);
        P.EmberDrag=bStreak?2.8f:2.3f;
        P.EmberDrift=FVector::ZeroVector;
        P.Gravity=-340.f;
        P.Life=FMath::FRandRange(.10f,.20f);
        const float Width=FMath::FRandRange(.65f,1.10f);
        P.Size=FVector(Width,Width*(bStreak?5.2f:1.8f),1.f);
        // Restrained cold-steel white-amber rim sparks (never bright yellow cartoon welding spray).
        P.Color=FLinearColor(FMath::FRandRange(.92f,1.f),FMath::FRandRange(.76f,.88f),FMath::FRandRange(.52f,.68f),1.f);
        P.Opacity=.88f;
        P.Variation=FMath::FRand();
        P.Rotation=FRotator(P.Variation*180.f,0.f,0.f);
        P.Spin=FRotator(FMath::FRandRange(140.f,280.f),80.f,FMath::FRandRange(-200.f,200.f));
        P.bHasLandingPlane=false;
        ++ActiveParticles;
        ++Spawned;
    }
}

void UFPSImpactFXSubsystem::SpawnShieldBashImpact(const FVector& Point,const FVector& Normal,const FVector& StrikeDir,bool bWorld,UCameraComponent* ViewCamera)
{
    if(!GetWorld())return;
    if(auto* ShieldFX=GetWorld()->GetSubsystem<UShieldImpactFXSubsystem>())
    {
        FHitResult Synthetic;
        Synthetic.bBlockingHit=true;
        Synthetic.Location=Synthetic.ImpactPoint=Point;
        Synthetic.Normal=Synthetic.ImpactNormal=Normal;
        ShieldFX->EmitShieldBashImpact(Synthetic,StrikeDir,bWorld,1.f,ViewCamera);
    }
}

void UFPSImpactFXSubsystem::SpawnShieldSlamFanWave(const FVector& Origin,const FVector& Forward,float RangeCM,float HalfAngleDeg,UCameraComponent* ViewCamera)
{
    if(!GetWorld())return;
    if(auto* ShieldFX=GetWorld()->GetSubsystem<UShieldImpactFXSubsystem>())
    {
        ShieldFX->EmitShieldSlamSweep(Origin,Forward,RangeCM,HalfAngleDeg,ViewCamera,true);
    }
}
