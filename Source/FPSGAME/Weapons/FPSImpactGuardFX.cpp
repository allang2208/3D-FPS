#include "FPSImpactFXSubsystem.h"
#include "Shield/ShieldImpactFXSubsystem.h"
#include "Camera/CameraComponent.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"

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

void UFPSImpactFXSubsystem::SpawnShieldVortexBurst(const FVector& ImpactOrigin,const FVector& GroundPoint,
    const FVector& GroundNormal,float RadiusCM,bool bBankEmpowered,UCameraComponent* ViewCamera)
{
    if(!bReady||!GetWorld())return;
    UCameraComponent* UseCam=ViewCamera;
    if(!IsValid(UseCam))
    {
        if(const APlayerController* PC=GetWorld()->GetFirstPlayerController())
            if(const APawn* P=PC->GetPawn())
                UseCam=P->FindComponentByClass<UCameraComponent>();
    }
    if(!IsValid(UseCam))return;

    const FVector CamLoc=UseCam->GetComponentLocation();
    if(FVector::DistSquared(ImpactOrigin,CamLoc)>FMath::Square(4800.f))return;
    Camera=UseCam;

    const double Now=GetWorld()->GetTimeSeconds();
    const float SafeR=FMath::Clamp(RadiusCM,240.f,560.f);
    const FVector Norm=GroundNormal.GetSafeNormal(SMALL_NUMBER,FVector::UpVector);
    const FVector Heading=FVector::VectorPlaneProject((ImpactOrigin-CamLoc).GetSafeNormal2D(SMALL_NUMBER,FVector::ForwardVector),Norm)
        .GetSafeNormal(SMALL_NUMBER,FVector::ForwardVector);

    auto AllocWaveSlot=[&](int32 Start,int32 Count) -> int32
    {
        int32 Oldest=Start;
        double OldestBorn=DBL_MAX;
        for(int32 S=Start;S<Start+Count;++S)
        {
            if(Particles[S].Life<=0.f)return S;
            if(Particles[S].Born<OldestBorn){OldestBorn=Particles[S].Born;Oldest=S;}
        }
        --ActiveParticles;
        return Oldest;
    };

    // 1. Triple HDR glowing 360-deg shockwave rings (Group 5 = M_Mutant3LandingWave, Variation = -1.1f => full 360 deg).
    constexpr int32 WaveStart=SparkSlots+DustSlots+ChipSlots+BloodMistSlots+BloodDropSlots;
    if(ParticleMaterials.IsValidIndex(5)&&ParticleMaterials[5])
    {
        // Ring A: Primary crisp full-radius ground shockwave ring.
        {
            const int32 Slot=AllocWaveSlot(WaveStart,GroundWaveSlots);
            FParticle& P=Particles[Slot];P=FParticle();
            P.Born=Now;
            P.Life=bBankEmpowered?0.46f:0.40f;
            P.Position=GroundPoint+Norm*9.f;
            P.Rotation=FRotationMatrix::MakeFromZX(Norm,Heading).Rotator();
            P.Size=FVector(SafeR*2.15f,SafeR*2.15f,100.f);
            P.Color=bBankEmpowered?FLinearColor(4.5f,2.65f,0.72f):FLinearColor(2.9f,2.35f,1.38f);
            P.Opacity=1.0f;
            P.Variation=-1.1f;
            ++ActiveParticles;
        }
        // Ring B: Mid-air chest-height kinetic blast disk tilted slightly toward viewer so it reads sharply from eye level.
        {
            const FVector ToEye=(CamLoc-ImpactOrigin).GetSafeNormal(SMALL_NUMBER,FVector::ForwardVector);
            const FVector AirAxis=(FVector::UpVector*0.92f+ToEye*0.38f).GetSafeNormal();
            const FVector AirHead=FVector::VectorPlaneProject(Heading,AirAxis).GetSafeNormal(SMALL_NUMBER,FVector::ForwardVector);
            const int32 Slot=AllocWaveSlot(WaveStart,GroundWaveSlots);
            FParticle& P=Particles[Slot];P=FParticle();
            P.Born=Now;
            P.Life=bBankEmpowered?0.36f:0.30f;
            P.Position=ImpactOrigin;
            P.Rotation=FRotationMatrix::MakeFromZX(AirAxis,AirHead).Rotator();
            P.Size=FVector(SafeR*1.90f,SafeR*1.90f,100.f);
            P.Color=bBankEmpowered?FLinearColor(5.2f,3.30f,1.30f):FLinearColor(3.6f,3.25f,2.45f);
            P.Opacity=1.0f;
            P.Variation=-1.1f;
            ++ActiveParticles;
        }
        // Ring C: Trailing secondary echo shockwave ring for heavy double-pulse reverberation.
        {
            const int32 Slot=AllocWaveSlot(WaveStart,GroundWaveSlots);
            FParticle& P=Particles[Slot];P=FParticle();
            P.Born=Now;
            P.Life=bBankEmpowered?0.62f:0.54f;
            P.Position=GroundPoint+Norm*14.f;
            P.Rotation=FRotationMatrix::MakeFromZX(Norm,Heading).Rotator();
            P.Size=FVector(SafeR*1.68f,SafeR*1.68f,100.f);
            P.Color=bBankEmpowered?FLinearColor(3.1f,1.70f,0.42f):FLinearColor(1.95f,1.50f,0.82f);
            P.Opacity=0.88f;
            P.Variation=-1.1f;
            ++ActiveParticles;
        }
    }

    // 2. Full-radius 360-deg optical air-refraction pressure ring (Group 6 = M_BellowPressureWave).
    constexpr int32 PressureStart=WaveStart+GroundWaveSlots;
    if(ParticleMaterials.IsValidIndex(6)&&ParticleMaterials[6])
    {
        const int32 Slot=AllocWaveSlot(PressureStart,PressureWaveSlots);
        FParticle& P=Particles[Slot];P=FParticle();
        P.Born=Now;
        P.Life=bBankEmpowered?0.42f:0.35f;
        P.Position=ImpactOrigin;
        P.Rotation=FRotationMatrix::MakeFromZX(FVector::UpVector,Heading).Rotator();
        P.Size=FVector(SafeR*2.25f,SafeR*2.25f,100.f);
        P.Color=FLinearColor(1.f,0.95f,0.86f);
        P.Opacity=1.0f;
        P.Variation=-1.1f;
        ++ActiveParticles;
    }

    // 3. Explosive 360-deg radial metallic-kinetic spark streaks spraying out from detonation core (Group 9 = TorchSparkSlots).
    constexpr int32 SparkStart=424;
    const int32 DesiredSparks=bBankEmpowered?42:28;
    int32 Spawned=0;
    for(int32 Attempt=0;Attempt<TorchSparkSlots&&Spawned<DesiredSparks&&ActiveParticles<MaxActiveParticles;++Attempt)
    {
        const int32 Slot=(TorchSparkCursor+Attempt)%TorchSparkSlots;
        FParticle& P=Particles[SparkStart+Slot];
        if(P.Life>0.f)continue;
        TorchSparkCursor=(Slot+1)%TorchSparkSlots;
        P=FParticle();
        P.Born=Now;
        const bool bLongStreak=(Spawned%3!=0);
        const float Angle=(2.f*PI*float(Spawned))/float(DesiredSparks)+FMath::FRandRange(-0.16f,0.16f);
        const float Elev=bLongStreak?FMath::FRandRange(-0.08f,0.34f):FMath::FRandRange(0.15f,0.68f);
        const FVector Dir=FVector(FMath::Cos(Angle),FMath::Sin(Angle),Elev).GetSafeNormal();
        P.Position=ImpactOrigin+Dir*FMath::FRandRange(8.f,26.f);
        const float Speed=bLongStreak
            ?(bBankEmpowered?FMath::FRandRange(640.f,1060.f):FMath::FRandRange(520.f,880.f))
            :(bBankEmpowered?FMath::FRandRange(300.f,600.f):FMath::FRandRange(220.f,480.f));
        P.Velocity=Dir*Speed+FVector::UpVector*FMath::FRandRange(24.f,95.f);
        P.EmberDrag=bLongStreak?2.4f:1.8f;
        P.EmberDrift=FVector::ZeroVector;
        P.Gravity=bLongStreak?-260.f:-360.f;
        P.Life=bLongStreak?FMath::FRandRange(0.22f,0.38f):FMath::FRandRange(0.28f,0.48f);
        const float Width=bBankEmpowered?FMath::FRandRange(1.4f,2.4f):FMath::FRandRange(1.2f,2.0f);
        P.Size=FVector(Width,Width*(bLongStreak?(bBankEmpowered?10.5f:8.5f):2.6f),1.f);
        P.Color=bBankEmpowered
            ?FLinearColor(FMath::FRandRange(3.0f,4.2f),FMath::FRandRange(1.65f,2.35f),FMath::FRandRange(0.38f,0.75f),1.f)
            :FLinearColor(FMath::FRandRange(2.2f,3.2f),FMath::FRandRange(1.85f,2.55f),FMath::FRandRange(0.95f,1.45f),1.f);
        P.Opacity=1.f;
        P.Variation=FMath::FRand();
        P.Rotation=FRotator(P.Variation*180.f,0.f,0.f);
        P.Spin=FRotator(FMath::FRandRange(140.f,320.f),80.f,FMath::FRandRange(-260.f,260.f));
        P.bHasLandingPlane=false;
        ++ActiveParticles;
        ++Spawned;
    }
}
