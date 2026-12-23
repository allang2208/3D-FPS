#include "LoadbearerStoneBody.h"
#include "LoadbearerLord.h"
#include "Components/SphereComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "PhysicsEngine/BodyInstance.h"
#include "PhysicsEngine/PhysicsConstraintComponent.h"
#include "PhysicalMaterials/PhysicalMaterial.h"

namespace LoadbearerBody
{
    // The eight forged links have seven 19.4 cm pitches and two end pins.
    constexpr float Size=LoadbearerSize::Scale;
    constexpr float ChainLength=(17.05f+7.f*19.4f+15.7f)*Size;
    constexpr float Kilograms=89.f;
    constexpr float Branch=96.f*Size;
}

FVector ULoadbearerStoneBody::Bridle(const FTransform& Load,const FVector& End)
{
    // The intersection of the two equal-length branches is a circle.
    const FVector Mid=Load.TransformPosition(FVector(0.,0.,14.));
    const FVector Axis=Load.GetUnitAxis(EAxis::X);
    const FVector Direction=FVector::VectorPlaneProject(End-Mid,Axis).GetSafeNormal(UE_SMALL_NUMBER,-Load.GetUnitAxis(EAxis::Z));
    return Mid+Direction*FMath::Sqrt(FMath::Square(double(LoadbearerBody::Branch))-FMath::Square(69.*LoadbearerBody::Size));
}

namespace LoadbearerWind
{
    // Predict where the broad end will pass the target. Integrate a short
    // free arc, including rotation of the taper about the true mass centre.
    // This is only a forecast. No transform is ever written to the weapon.
    FVector Forecast(const FTransform& Pose,const FVector& Center,const FVector& Speed,
                     const FVector& Spin,const FVector& Goal,double Seconds,double Gravity)
    {
        const FVector Collar=Pose.TransformPosition(FVector(0.,0.,14.))-Center;
        const FVector Tip=Pose.TransformPosition(FVector(-14.33,-11.30,204.62))-Center;
        const double Turn=(1.-FMath::Exp(-3.6*Seconds))/3.6;
        const FQuat Rotation=FQuat::MakeFromRotationVector(Spin*Turn);
        const FVector Future=Center+Speed*((1.-FMath::Exp(-.14*Seconds))/.14)+
            FVector::UpVector*(.5*Gravity*Seconds*Seconds);
        const FVector A=Future+Rotation.RotateVector(Collar),B=Future+Rotation.RotateVector(Tip);
        // Favour the heavy striking half, rather than scoring a grazing tip.
        const FVector Sweep=FMath::ClosestPointOnSegment(Goal,A,FMath::Lerp(A,B,.70));
        return FMath::Lerp(Future,Sweep,.48);
    }
}

// The pull comes through the yoke. After the right hand catches the taper,
// a damped force and torque model its support. Keep contact, weight and
// inertia in Chaos, including the handoff back to a loose chain.
void ULoadbearerStoneBody::RaiseStone(ALoadbearerLord& Lord,const FVector& Grip,double Frame)
{
    constexpr double End=LoadbearerBeat::End;
    constexpr double Unit=LoadbearerBody::Size;
    if(Frame<5. || Frame>=End+25. || Nodes.Num()!=3)return;
    auto* Mesh=Lord.Stone.Get();
    if(!Mesh || !Mesh->IsSimulatingPhysics())return;
    const FVector Forward=Lord.GetActorForwardVector(),Right=Lord.GetActorRightVector();
    const FVector Up=FVector::UpVector;
    const FVector Foot=Lord.ResonanceFoot;
    const double Dt=FMath::Clamp(double(GetWorld()->GetDeltaSeconds()),.001,.075);
    auto Ramp=[Frame](double A,double B){return FMath::SmoothStep(A,B,Frame);};
    if(Frame<71.)
    {
        auto* Split=Nodes[2].Get();
        const double Gather=Ramp(6.,26.)*(1.-Ramp(44.,71.));
        const FVector Site=FMath::Lerp(Grip+Right*(35.*Unit),Foot+(Right*20.+Up*52.)*Unit,Ramp(24.,55.));
        const FVector Tension=(Site-Split->GetComponentLocation())*28.-Split->GetPhysicsLinearVelocity()*6.8;
        Split->AddForce(Tension.GetClampedToMaxSize(2550.)*(LoadbearerBody::Kilograms*Gather));
    }
    if(Frame<35.)return;
    using namespace LoadbearerBeat;
    const double Support=Ramp(36.,Catch)*(1.-Ramp(End,End+19.));
    const FVector Width=Forward*.8660254038+Right*.5;
    const FVector Face=FVector::CrossProduct(Up,Width);
    const FQuat Vertical=FRotationMatrix::MakeFromZX(Up,Width).ToQuat();
    const auto Ramp5=[Frame](double From,double To,double& Speed)
    {
        const double U=FMath::Clamp((Frame-From)/(To-From),0.,1.);
        Speed=30.*U*U*(1.-U)*(1.-U)*60./(To-From);
        return U*U*U*(10.+U*(-15.+6.*U));
    };
    // The lower edge first rolls over the ground. The load comes off the
    // floor only after the fingers have closed. Follow the arm, then drive
    // downward with a non-zero terminal velocity and let the floor stop it.
    double TiltRate,RiseRate,DrawRate,ReturnRate;
    const double Upright=Ramp5(Catch,94.,TiltRate);
    const FQuat Goal=FQuat(-Width,.89*(1.-Upright))*Vertical;
    const FVector AngularFeed=Width*(.89*TiltRate);
    const double Rise=Ramp5(LiftOff,Apex,RiseRate);
    const double Draw=Ramp5(71.,102.,DrawRate),Return=Ramp5(105.,Plant,ReturnRate);
    const double Tuck=Draw*(1.-Return);
    const double SlamTime=(Plant-Drive)/60.;
    const double Down=FMath::Clamp((Frame-Drive)/double(Plant-Drive),0.,1.);
    const bool bDriving=Frame>=Drive && Frame<Plant;
    const double Height=Unit*LiftHeight*Rise*(1.-Down*Down);
    const double VerticalSpeed=Unit*LiftHeight*(RiseRate*(1.-Down*Down)-
        (bDriving ? 2.*Down/SlamTime : 0.));
    const FVector Inward=(-Forward*25.-Right*10.)*Unit;
    const FVector Fulcrum=Foot+Face*(40.*Unit)+Up*(1.1+Height)+Inward*Tuck;
    const FVector Pivot=Fulcrum-Goal.RotateVector(FVector(0.,40.,0.)*Unit);
    const FTransform Actual=Mesh->GetComponentTransform();
    const FVector Center=Mesh->GetCenterOfMass();
    const FVector Target=Pivot+Goal.RotateVector(Actual.InverseTransformPosition(Center)*Unit);
    // Bind the solver to the real moving palm and the taper, not the chain
    // pivot. Cap the correction so a pose hitch cannot fling the rigid body.
    const FVector Pad=Pivot+Goal.RotateVector(FVector(-5.,24.,126.)*Unit);
    const double GripWeight=Ramp(57.,Catch)*(1.-Ramp(Plant,Plant+12.));
    const FVector HandOffset=(Lord.LiftPalm-Pad).GetClampedToMaxSize(13.)*GripWeight;
    const double Omega=11.+Upright*12.+GripWeight*5.;
    const double Den=FMath::Square(1.+Omega*Dt);
    const double K=Omega*Omega/Den;
    const double D=Omega*(2.+Omega*Dt)/Den;
    const FVector Feed=FVector::CrossProduct(AngularFeed,Target-Fulcrum)+Up*VerticalSpeed+
        Inward*(DrawRate*(1.-Return)-Draw*ReturnRate);
    const double Accel=bDriving ? -2.*Unit*LiftHeight/(SlamTime*SlamTime) : 0.;
    const FVector Linear=(Target+HandOffset-Center)*K+(Feed-Mesh->GetPhysicsLinearVelocity())*D;
    const FVector Load=Linear+Up*(Accel-GetWorld()->GetGravityZ()*(1.-.12*Upright));
    Mesh->AddForce(Load.GetClampedToMaxSize(bDriving ? 7700.*Unit : 5900.*Unit)*Support,NAME_None,true);
    FQuat Error=Goal*Actual.GetRotation().Inverse();
    Error.EnforceShortestArcWith(FQuat::Identity);
    const FVector Torque=Error.ToRotationVector()*K+(AngularFeed-Mesh->GetPhysicsAngularVelocityInRadians())*D;
    // A brief yield on the palm beat. On release deliberately start the
    // fall away from the feet, then let the weight and links take over.
    const double Beat=FMath::Fmod(Frame-LoadbearerBeat::First+1.,double(LoadbearerBeat::Period));
    const double Slap=(Frame>=LoadbearerBeat::First-1 && Frame<End-1) ?
        FMath::SmoothStep(0.,2.,Beat)*(1.-FMath::SmoothStep(2.,7.,Beat)) : 0.;
    const double Topple=Ramp(End,End+8.)*(1.-Ramp(End+12.,End+25.));
    Mesh->AddTorqueInRadians(Torque.GetClampedToMaxSize(94.)*Support+
        Width*(Slap*12.)+Right*(Topple*32.),NAME_None,true);
}

void ULoadbearerStoneBody::Exert(ALoadbearerLord& Lord,const FVector& Grip,double Frame)
{
    using namespace LoadbearerBody;
    if(Lord.Motion.Pose==ELoadbearerPose::Resonance)
    {
        RaiseStone(Lord,Grip,Frame);
        return;
    }
    if(!Lord.Motion.IsStoneStrike() || Nodes.Num()!=3)return;
    const bool bReturn=Lord.Motion.Pose==ELoadbearerPose::StoneReturn;
    const bool bSweep=Lord.Motion.IsChainSweep();
    // Follow the re-timed primary stroke without slowing the physics clock
    // during hit-stop. The return has an independent impulse envelope.
    if(bReturn)Frame*=Lord.Motion.Rate;
    if(bSweep && !bReturn)Frame+=16.*FMath::SmoothStep(18.,58.,Frame);
    if(DriveSerial!=Lord.Motion.Serial)
    {
        DriveSerial=Lord.Motion.Serial;
        bCoasting=false;
        SmoothedForce=FVector::ZeroVector;
        LastDriveTime=-1.;
    }
    if(Frame<3. || (!bSweep && (bCoasting || Frame>=70.)))return;
    const double Now=GetWorld()->GetTimeSeconds();
    const double Step=LastDriveTime<0. ? 1./60. : FMath::Clamp(Now-LastDriveTime,0.,.05);
    if(Step<.0001)return;
    LastDriveTime=Now;
    auto* Mesh=Lord.Stone.Get();
    if(bSweep && Frame>=(bReturn ? 26. : 72.) && Frame<(bReturn ? 98. : 155.))
    {
        // The shoulder checks the chain after the crossing. Dissipate
        // lateral energy only. Gravity, ground impulses and rotation stay
        // live, with no return waypoint or velocity reset on the stone.
        const double Alpha=bReturn ? FMath::SmoothStep(26.,33.,Frame)*(1.-FMath::SmoothStep(84.,98.,Frame)) :
            FMath::SmoothStep(72.,80.,Frame)*(1.-FMath::SmoothStep(140.,155.,Frame));
        auto Resist=[&](UPrimitiveComponent* Body,double Mass,double Damping)
        {
            const FVector Speed=Body->GetPhysicsLinearVelocity();
            const FVector Plane(Speed.X,Speed.Y,0.);
            const double Drag=Alpha*Damping*FMath::SmoothStep(40.,880.,Plane.Size());
            Body->AddForce(-Plane*(Mass*FMath::Min(Drag,.70/Step)));
        };
        Resist(Mesh,Kilograms,bReturn ? 11. : 9.8);
        Resist(Nodes[2],15.,8.5);
        return;
    }
    if(bCoasting || Frame>=(bReturn ? 32. : (bSweep ? 72. : 70.)))return;
    const FVector Up=FVector::UpVector;
    const bool bLocked=Lord.Motion.StoneRange>0.f;
    const bool bShort=bLocked && Lord.Motion.IsShortStone();
    const FVector Forward=bLocked ? (Lord.StoneStrikePoint-Lord.StoneStepStart).GetSafeNormal2D()
                                  : Lord.GetActorForwardVector();
    const FVector Right=FVector::CrossProduct(Up,Forward);
    const FTransform Pose=Mesh->GetComponentTransform();
    const FVector Center=Mesh->GetCenterOfMass();
    const FVector Spin=Mesh->GetPhysicsAngularVelocityInRadians();
    const FVector Yoke=Nodes[2]->GetComponentLocation();
    const FVector SplitSpeed=Nodes[2]->GetPhysicsLinearVelocity();
    const FVector Velocity=FMath::Lerp(Mesh->GetPhysicsLinearVelocity(),SplitSpeed,.145);
    const FVector Cord=Grip-Yoke;
    const double Span=Cord.Size();
    const double EyeA=FVector::Distance(Pose.TransformPosition(FVector(-69.,0.,14.)),Yoke);
    const double EyeB=FVector::Distance(Pose.TransformPosition(FVector(69.,0.,14.)),Yoke);
    const double Load=FMath::SmoothStep(.74,1.,Span/ChainLength);
    const double BridleLoad=FMath::SmoothStep(.70,.99,FMath::Max(EyeA,EyeB)/Branch);
    const double Vx=(Forward|Velocity)/Size,Vy=(Right|Velocity)/Size;
    const double Side=((Center-Lord.GetActorLocation())|Right)/Size;
    auto Ramp=[Frame](double A,double B){return FMath::SmoothStep(A,B,Frame);};
    if(bReturn)
    {
        // Take up the outside strands from the actual end of the first arc.
        // Accelerate left-to-right through the same locked plane. Once
        // released, neither the victim nor the arm can steer the free slab.
        const double Horizon=FMath::Max(.12,(30.-Frame)/(60.*Lord.Motion.Rate));
        const FVector Goal=Lord.StoneStrikePoint+Up*(28.*Size);
        const FVector Predicted=LoadbearerWind::Forecast(Pose,Center,Velocity,Spin,Goal,Horizon,GetWorld()->GetGravityZ());
        const FVector Error=(Goal-Predicted)/Size;
        const double Gain=FMath::Min(56.,4.5/(Horizon*Horizon));
        const double Pull=Ramp(2.,12.),Cross=Ramp(9.,21.);
        const double Gather=FMath::Clamp((535.-Vx)*6.,-2600.,3200.);
        const double ForwardForce=FMath::Lerp(Gather,FMath::Clamp(((Error|Forward)+4.)*Gain,-3100.,3300.),Cross);
        const double Across=FMath::Lerp(FMath::Clamp((840.-Vy)*5.8,-2000.,3900.),
            FMath::Clamp(((Error|Right)+44.)*Gain,-1700.,4100.),Cross);
        const double Raise=FMath::Clamp(1150.+(Goal.Z-Center.Z)*21./Size-Velocity.Z*5./Size,-1900.,3600.);
        const double Engage=(.60+.40*Load)*(.78+.22*BridleLoad);
        const FVector Force=Up*(Raise*Ramp(2.,8.))+Forward*(Pull*ForwardForce)+Right*(Pull*Across);
        const FVector GatherCord=Cord.GetSafeNormal()*(1.-Load)*480.;
        const FVector Request=(Force*Engage+GatherCord).GetClampedToMaxSize(4800.)*(1.-Ramp(22.,26.));
        SmoothedForce=FMath::Lerp(SmoothedForce,Request,1.-FMath::Exp(-Step*65.));
        Nodes[2]->AddForce(SmoothedForce*(Kilograms*Size));
        return;
    }
    if(bSweep)
    {
        // First pull the bridle outside the right knee. Feed energy into the
        // lateral arc through the split ring; the stone has no position drive.
        const double Wind=Ramp(4.,15.)*(1.-Ramp(33.,51.));
        const double Drive=Ramp(33.,51.);
        const double Lateral=FMath::Clamp((312.-Side)*3.7,-420.,590.);
        const double Push=FMath::Clamp((500.-Vx)*5.4,-3200.,1850.);
        const double PullOut=FMath::Clamp((Lateral-Vy)*6.,-2450.,2450.);
        const double Level=(Center.Z-Lord.GetActorLocation().Z)/Size;
        const double Rise=FMath::Clamp(1060.+(45.-Level)*17.-Velocity.Z*5.8/Size,-1850.,3300.);
        FVector Effort=Wind*(Forward*Push+Right*PullOut)+Up*Rise*Ramp(12.,27.);
        if(bLocked && Drive>0.)
        {
            const double Horizon=FMath::Max(.13,(75.-Frame)/73.);
            const FVector Goal=Lord.StoneStrikePoint+Up*(24.*Size);
            const FVector Expected=LoadbearerWind::Forecast(Pose,Center,Velocity,Spin,Goal,Horizon,GetWorld()->GetGravityZ());
            const FVector Error=(Goal-Expected)/Size;
            const double Gain=FMath::Min(49.,4.3/(Horizon*Horizon));
            const double Finish=Ramp(42.,60.);
            const double Reach=FMath::Lerp((800.-Vx)*5.,((Error|Forward)-10.)*Gain,Finish);
            const double Across=FMath::Lerp((-1100.-Vy)*5.4,((Error|Right)-36.)*Gain,Finish);
            Effort+=Drive*(Forward*FMath::Clamp(Reach,-2650.,2700.)+Right*FMath::Clamp(Across,-3800.,1750.));
            if(Frame>64. && Vy<-870. && FMath::Abs(Error|Forward)<46. && Load>.4)
            {
                bCoasting=true;
                return;
            }
        }
        const double Engage=(.68+.32*Load)*(.76+.24*BridleLoad);
        const FVector Gather=Cord.GetSafeNormal()*(1.-Load)*Wind*650.;
        const FVector Request=(Engage*Effort+Gather).GetClampedToMaxSize(4200.)*(1.-Ramp(66.,72.));
        SmoothedForce=FMath::Lerp(SmoothedForce,Request,1.-FMath::Exp(-Step*56.));
        Nodes[2]->AddForce(SmoothedForce*(Kilograms*Size));
        return;
    }
    // Raise the slack from its actual resting side. A taut chain damps
    // the run-up instead of applying the same kick to every incoming load.
    const double Gather=Ramp(3.,12.)*(1.-Ramp(28.,43.));
    const double Lift=Ramp(15.,29.)*(1.-Ramp(bShort ? 39. : 43.,bShort ? 50. : 54.));
    const double Sweep=bShort ? Ramp(22.,34.) : Ramp(32.,49.);
    const double DesiredSide=FMath::Clamp((270.-Side)*3.,-320.,470.);
    const double Check=FMath::Clamp((365.-Vx)*4.8,-3000.,650.);
    const double Out=FMath::Clamp((DesiredSide-Vy)*5.,-2200.,2000.)*(bShort ? 1.-Ramp(22.,32.) : 1.);
    const double Rise=FMath::Clamp(((bShort ? 665. : 890.)-Velocity.Z/Size)*5.+980.,0.,3500.);
    FVector Effort=Gather*(Forward*Check+Right*Out)+Up*(Lift*Rise);
    // An incoming slab that is already travelling outboard can outrun
    // the short wind-up. Brake its predicted side excursion before the
    // diagonal, instead of trying to reverse the throw near impact.
    if(bShort)
    {
        const double RunOut=FMath::Max(0.,Side+.34*Vy-277.);
        const double Catch=Ramp(22.,28.)*(1.-Ramp(41.,55.));
        Effort-=Right*(Catch*FMath::Min(2550.,RunOut*16.));
    }
    if(bLocked && Sweep>0.)
    {
        const FVector Target=Lord.StoneStrikePoint+Up*(99.*Size);
        const double Horizon=FMath::Max(.15,((bShort ? 75. : 80.)-Frame)/60.);
        const FVector Expected=LoadbearerWind::Forecast(Pose,Center,Velocity,Spin,Target,Horizon,GetWorld()->GetGravityZ());
        const FVector Error=(Target-Expected)/Size;
        const double Gain=FMath::Min(47.,(bShort ? 4.8 : 3.5)/(Horizon*Horizon));
        const double Punch=FMath::Clamp(((bShort ? 465. : 940.)-Vx)*5.8,-2500.,2700.);
        const double Cross=FMath::Clamp(((bShort ? -860. : -440.)-Vy)*5.4,-3200.,2300.);
        const double Close=bShort ? Ramp(30.,44.) : Ramp(38.,51.);
        const double Through=FMath::Clamp(((Error|Forward)-8.)*Gain,-3000.,3000.);
        const double Steer=FMath::Clamp(((Error|Right)+(bShort ? -45. : 47.))*Gain,-3550.,3300.);
        const double Down=FMath::Clamp(Error.Z*Gain,-3550.,850.)*Ramp(46.,57.);
        Effort+=Sweep*(Forward*FMath::Lerp(Punch,Through,Close)+Right*FMath::Lerp(Cross,Steer,Close)+Up*Down);
        // Commit on a converging trajectory; at the end of the stroke
        // always coast. There is no live target or motor in free flight.
        if(Frame>(bShort ? 62. : 65.) && Vx>220. && Velocity.Z<0. && Error.Size()<57. && Load>.38)
        {
            bCoasting=true;
            return;
        }
    }
    // The low swing gathers more slack as the wrist cuts inside.
    // The bridle can be taut even before the main strand reaches full length.
    const double Engage=bShort ? (.64+.36*Load)*(.80+.20*BridleLoad) :
        (.30+.70*Load)*(.48+.52*BridleLoad);
    const FVector TakeUp=Cord.GetSafeNormal()*(1.-Load)*Gather*480.;
    const FVector Request=(Engage*Effort+TakeUp).GetClampedToMaxSize(4250.)*(1.-Ramp(66.,70.));
    SmoothedForce=FMath::Lerp(SmoothedForce,Request,1.-FMath::Exp(-Step*62.));
    Nodes[2]->AddForce(SmoothedForce*(Kilograms*Size));
}

ULoadbearerStoneBody::ULoadbearerStoneBody()
{
    PrimaryComponentTick.bCanEverTick=true;
    PrimaryComponentTick.bStartWithTickEnabled=false;
    PrimaryComponentTick.bAllowTickOnDedicatedServer=true;
    PrimaryComponentTick.TickGroup=TG_PostPhysics;
    PrimaryComponentTick.EndTickGroup=TG_PostPhysics;
}

void ULoadbearerStoneBody::FollowGrip(const FTransform& MountPose,const FVector& Grip)
{
    auto* Lord=CastChecked<ALoadbearerLord>(GetOwner());
    if(!Lord->HasAuthority() || bDetached || Lord->IsMonsterDead())return;
    if(!Lord->Motion.bUnbound)
    {
        Mounted=MountPose;
        MountTime=GetWorld()->GetTimeSeconds();
        return;
    }
    if(!bFree)
    {
        Release(*Lord,MountPose,Grip,GetWorld()->GetTimeSeconds());
        return;
    }
    // Kinematic targets are interpolated by the physics scene. The only
    // component being repositioned is the handle, never the loose stone.
    if(Handle && !Grip.Equals(Handle->GetComponentLocation(),.025))
        Handle->SetWorldLocation(Grip,false,nullptr,ETeleportType::None);
    Exert(*Lord,Grip,(Lord->Clock()-Lord->Motion.Started)*60.);
}

void ULoadbearerStoneBody::Release(ALoadbearerLord& Lord,const FTransform& MountPose,const FVector& Grip,double Now)
{
    using namespace LoadbearerBody;
    auto* Mesh=Lord.Stone.Get();
    if(!Mesh || !Lord.HasAuthority() || bFree)return;
    const double Dt=Now-MountTime;
    const bool bInherit=MountTime>=0. && Dt>.0001 && Dt<.135;
    const FQuat Delta=(MountPose.GetRotation()*Mounted.GetRotation().Inverse()).GetNormalized();
    const FVector Omega=bInherit ? (Delta.ToRotationVector()/Dt).GetClampedToMaxSize(12.) : FVector::ZeroVector;
    Mesh->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
    Mesh->SetWorldTransform(MountPose,false,nullptr,ETeleportType::TeleportPhysics);
    Mesh->SetCollisionObjectType(ECC_PhysicsBody);
    Mesh->SetCollisionResponseToAllChannels(ECR_Ignore);
    Mesh->SetCollisionResponseToChannel(ECC_WorldStatic,ECR_Block);
    Mesh->SetCollisionResponseToChannel(ECC_WorldDynamic,ECR_Block);
    // Physical terrain response is independent of pawn hit detection.
    // Never turn the weapon into an extra pawn movement blocker.
    auto* Surface=NewObject<UPhysicalMaterial>(Mesh);
    Surface->Friction=.56f;
    Surface->StaticFriction=.70f;
    Surface->Restitution=.055f;
    Surface->bOverrideRestitutionCombineMode=true;
    Surface->RestitutionCombineMode=EFrictionCombineMode::Min;
    Mesh->SetPhysMaterialOverride(Surface);
    Mesh->SetCollisionEnabled(ECollisionEnabled::PhysicsOnly);
    Mesh->SetMassOverrideInKg(NAME_None,Kilograms,true);
    Mesh->SetEnableGravity(true);
    Mesh->SetLinearDamping(.14f);
    Mesh->SetAngularDamping(3.6f);
    Mesh->SetUseCCD(true);
    Mesh->SetNotifyRigidBodyCollision(true);
    Mesh->SetSimulatePhysics(true);
    if(!Mesh->IsSimulatingPhysics())
    {
        UE_LOG(LogTemp,Error,TEXT("Loadbearer: cannot simulate OathStone, missing physics body"));
        bDetached=true;
        return;
    }
    if(auto* Body=Mesh->GetBodyInstance())
    {
        Body->SetPositionSolverIterationCount(32);
        Body->SetVelocitySolverIterationCount(8);
        Body->SetMaxDepenetrationVelocity(290.f);
    }
    Mesh->SetPhysicsMaxAngularVelocityInRadians(12.f);
    // Inherit the motion of the centre of mass, not of the mesh pivot.
    const FVector LocalCOM=MountPose.InverseTransformPosition(Mesh->GetCenterOfMass());
    const FVector Speed=bInherit ?
        ((MountPose.TransformPosition(LocalCOM)-Mounted.TransformPosition(LocalCOM))/Dt).GetClampedToMaxSize(1400.) :
        Lord.GetVelocity();
    Mesh->SetPhysicsLinearVelocity(Speed);
    Mesh->SetPhysicsAngularVelocityInRadians(Omega);
    Mesh->OnComponentHit.AddDynamic(this,&ULoadbearerStoneBody::Contact);

    Handle=NewObject<USphereComponent>(&Lord);
    Lord.AddInstanceComponent(Handle);
    Handle->InitSphereRadius(2.f);
    Handle->SetMobility(EComponentMobility::Movable);
    Handle->SetGenerateOverlapEvents(false);
    Handle->SetCanEverAffectNavigation(false);
    Handle->SetCollisionEnabled(ECollisionEnabled::PhysicsOnly);
    Handle->SetCollisionResponseToAllChannels(ECR_Ignore);
    Handle->SetHiddenInGame(true);
    Handle->SetWorldLocation(Grip);
    Handle->RegisterComponent();

    // Three inertial sections. Only the first link touches a kinematic
    // body. Both branches pull on their own socket of the same rigid slab.
    const FVector Split=Bridle(MountPose,Grip);
    const double Span=FVector::Distance(Grip,Split);
    const double Sag=FMath::Min(43.,.31*FMath::Sqrt(FMath::Max(0.,FMath::Square(double(ChainLength))-Span*Span)));
    auto Join=[&](UPrimitiveComponent* A,UPrimitiveComponent* B,const FVector& AtB,float Limit)
    {
        auto* Joint=NewObject<UPhysicsConstraintComponent>(&Lord);
        Lord.AddInstanceComponent(Joint);
        Cables.Add(Joint);
        Joint->SetWorldLocation(A->GetComponentLocation());
        Joint->RegisterComponent();
        Joint->SetDisableCollision(true);
        Joint->SetProjectionEnabled(false);
        Joint->SetLinearXLimit(LCM_Limited,Limit);
        Joint->SetLinearYLimit(LCM_Limited,Limit);
        Joint->SetLinearZLimit(LCM_Limited,Limit);
        Joint->SetAngularSwing1Limit(ACM_Free,0.f);
        Joint->SetAngularSwing2Limit(ACM_Free,0.f);
        Joint->SetAngularTwistLimit(ACM_Free,0.f);
        Joint->SetConstrainedComponents(A,NAME_None,B,NAME_None);
        Joint->SetConstraintReferencePosition(EConstraintFrame::Frame1,FVector::ZeroVector);
        Joint->SetConstraintReferencePosition(EConstraintFrame::Frame2,AtB);
    };
    UPrimitiveComponent* Previous=Handle;
    constexpr float Sections[]={60.f*Size,59.f*Size,ChainLength-119.f*Size};
    constexpr float Mass[]={7.f,7.f,15.f};
    double Length=0.;
    for(int32 I=0;I<3;++I)
    {
        Length+=Sections[I];
        const double T=Length/ChainLength;
        Chain[I]=FMath::Lerp(Grip,Split,T)-FVector::UpVector*(Sag*FMath::Sin(UE_PI*T));
        auto* Node=NewObject<USphereComponent>(&Lord);
        Nodes.Add(Node);
        Lord.AddInstanceComponent(Node);
        Node->InitSphereRadius((I==2 ? 10.f : 7.f)*Size);
        Node->SetMobility(EComponentMobility::Movable);
        Node->SetGenerateOverlapEvents(false);
        Node->SetCanEverAffectNavigation(false);
        Node->SetCollisionObjectType(ECC_PhysicsBody);
        Node->SetCollisionEnabled(ECollisionEnabled::PhysicsOnly);
        Node->SetCollisionResponseToAllChannels(ECR_Ignore);
        Node->SetCollisionResponseToChannel(ECC_WorldStatic,ECR_Block);
        Node->SetCollisionResponseToChannel(ECC_WorldDynamic,ECR_Block);
        Node->SetHiddenInGame(true);
        Node->SetWorldLocation(Chain[I]);
        Node->RegisterComponent();
        Node->SetMassOverrideInKg(NAME_None,Mass[I],true);
        Node->SetUseCCD(true);
        Node->SetLinearDamping(1.75f);
        Node->SetAngularDamping(4.3f);
        Node->SetSimulatePhysics(true);
        if(auto* Body=Node->GetBodyInstance())
        {
            Body->SetPositionSolverIterationCount(32);
            Body->SetVelocitySolverIterationCount(8);
            Body->SetMaxDepenetrationVelocity(180.f);
        }
        Node->SetPhysicsLinearVelocity(FMath::Lerp(Lord.GetVelocity(),Speed,T));
        Join(Previous,Node,FVector::ZeroVector,Sections[I]);
        Previous=Node;
    }
    // A unilateral reach cap prevents cumulative error in a high-speed
    // pull. It has no effect on compression or intermediate mass motion.
    Join(Handle,Previous,FVector::ZeroVector,ChainLength+1.f);
    for(double Side : {-69.,69.})Join(Previous,Mesh,FVector(Side,0.,14.)*Size,Branch);

    bFree=true;
    LastPose=Mesh->GetComponentTransform();
    LastSerial=Lord.Motion.Serial;
    LastFrame=Lord.Motion.ClipSeconds(Lord.Clock()-Lord.Motion.Started)*60.;
    Publish(Lord,LastPose,Lord.Clock(),true);
    SetComponentTickEnabled(true);
}

void ULoadbearerStoneBody::LetGo()
{
    // A kill releases tension; the body retains all of its momentum.
    bDetached=true;
    PendingSpeed=0.;
    CueStamp=-1.;
    for(UPhysicsConstraintComponent* Joint : Cables)if(IsValid(Joint))
    {
        Joint->BreakConstraint();
        Joint->DestroyComponent();
    }
    Cables.Reset();
    for(USphereComponent* Node : Nodes)if(IsValid(Node))Node->DestroyComponent();
    Nodes.Reset();
    if(Handle)
    {
        Handle->DestroyComponent();
        Handle=nullptr;
    }
}

void ULoadbearerStoneBody::EndPlay(const EEndPlayReason::Type Reason)
{
    if(const auto* Lord=Cast<ALoadbearerLord>(GetOwner());Lord && IsValid(Lord->Stone))
        Lord->Stone->OnComponentHit.RemoveDynamic(this,&ULoadbearerStoneBody::Contact);
    LetGo();
    Super::EndPlay(Reason);
}

void ULoadbearerStoneBody::Contact(UPrimitiveComponent* HitComponent,AActor* OtherActor,UPrimitiveComponent* OtherComp,
                                 FVector NormalImpulse,const FHitResult& Hit)
{
    if(!bFree || bDetached || !GetOwner()->HasAuthority() || OtherActor==GetOwner() ||
       Hit.ImpactNormal.Z<.60 || Hit.bStartPenetrating || Hit.ImpactPoint.ContainsNaN())return;
    const double Speed=NormalImpulse.Size()/LoadbearerBody::Kilograms;
    const FVector Slide=FVector::VectorPlaneProject(HitComponent->GetPhysicsLinearVelocityAtPoint(Hit.ImpactPoint),Hit.ImpactNormal);
    const double Now=GetWorld()->GetTimeSeconds();
    // Gameplay latches the strongest floor hit of the first landing
    // step, before cosmetic scrape/particle throttles. Never use aim point.
    auto* Lord=CastChecked<ALoadbearerLord>(GetOwner());
    if(Lord->Motion.Pose==ELoadbearerPose::Resonance)
    {
        // Ignore the setup scrape, incidental links and later palm tremors.
        // Coalesce the first floor manifold into one durable presentation event.
        const double Frame=(Lord->Clock()-Lord->Motion.Started)*60.;
        if(Lord->PlantImpact.Stamp<Lord->Motion.Started && !Cast<APawn>(OtherActor) &&
           Frame>=LoadbearerBeat::Plant-7 && Frame<=LoadbearerBeat::Plant+18 &&
           Speed>24. && (SlamSerial!=Lord->Motion.Serial || Speed>SlamImpulse))
        {
            SlamSerial=Lord->Motion.Serial;
            SlamImpulse=Speed;
            SlamPoint=Hit.ImpactPoint;
        }
        return;
    }
    if(Lord->Motion.Pose==ELoadbearerPose::StoneCast && !Lord->bStoneSlamResolved &&
       Lord->Motion.StoneRange>0.f && Speed>=64. && !Cast<APawn>(OtherActor))
    {
        const double Frame=(Lord->Clock()-Lord->Motion.Started)*60.;
        if(Frame>=60. && Frame<=108. && (SlamSerial!=Lord->Motion.Serial || Speed>SlamImpulse))
        {
            SlamSerial=Lord->Motion.Serial;
            SlamImpulse=Speed;
            SlamPoint=Hit.ImpactPoint;
        }
    }
    const bool bTrail=Speed<112.;
    if(bTrail && (Slide.SizeSquared()<FMath::Square(145.) || Now<NextScrape))return;
    if(!bTrail && Now<NextStrike)return;
    // Multiple convex contacts in one physics step become one cue.
    if(PendingSpeed>0. && (bTrail || (!bPendingTrail && Speed<=PendingSpeed)))return;
    PendingSpeed=FMath::Max(1.,Speed);
    bPendingTrail=bTrail;
    ContactPoint=Hit.ImpactPoint;
    ContactDir=Slide.GetSafeNormal2D(UE_SMALL_NUMBER,GetOwner()->GetActorForwardVector());
}

void ULoadbearerStoneBody::Publish(ALoadbearerLord& Lord,const FTransform& Current,double Now,bool bForce)
{
    if(GetNetMode()==NM_Standalone)return;
    auto& Packet=Lord.LoosePose;
    const double Interval=Lord.Motion.IsAttack() || Lord.Motion.Pose==ELoadbearerPose::Cast ? 1./30. : 1./18.;
    const FVector Pivot=Current.GetLocation();
    if(!bForce)
    {
        if(Now-Packet.Stamp<Interval-.001)return;
        if(Current.GetLocation().Equals(Packet.Position,.22) &&
           Current.GetRotation().AngularDistance(Packet.Rotation.Quaternion())<.003 &&
           (Chain[0]-Pivot).Equals(Packet.ChainA,1.) && (Chain[1]-Pivot).Equals(Packet.ChainB,1.) &&
           (Chain[2]-Pivot).Equals(Packet.Yoke,1.))return;
    }
    Packet.Position=Current.GetLocation();
    Packet.Rotation=Current.Rotator();
    Packet.ChainA=Chain[0]-Pivot;
    Packet.ChainB=Chain[1]-Pivot;
    Packet.Yoke=Chain[2]-Pivot;
    Packet.Stamp=Now;
    Lord.ForceNetUpdate();
}

void ULoadbearerStoneBody::Receive()
{
    auto* Lord=CastChecked<ALoadbearerLord>(GetOwner());
    if(Lord->HasAuthority() || !Lord->Motion.bUnbound || Lord->LoosePose.Stamp<0. || !Lord->Stone)return;
    const auto& State=Lord->LoosePose;
    if(State.Stamp<=LastStamp)return;
    const double Now=GetWorld()->GetTimeSeconds();
    auto* Mesh=Lord->Stone.Get();
    if(!bFree)
    {
        Mesh->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
        Mesh->SetVisibility(true);
    }
    else Interpolate(*Lord,Now);
    FromStamp=bFree ? FMath::Min(State.Stamp,PresentationTime(Lord->Clock())) : State.Stamp;
    From=Mesh->GetComponentTransform();
    To=FTransform(State.Rotation,FVector(State.Position),FVector(LoadbearerBody::Size));
    for(int32 I=0;I<3;++I)ChainFrom[I]=Chain[I];
    ChainTo[0]=To.GetLocation()+State.ChainA;
    ChainTo[1]=To.GetLocation()+State.ChainB;
    ChainTo[2]=To.GetLocation()+State.Yoke;
    BlendStart=Now;
    BlendPeriod=!bFree || FVector::DistSquared(From.GetLocation(),To.GetLocation())>FMath::Square(800.)
        ? 0. : FMath::Clamp(State.Stamp-LastStamp,.012,.075);
    LastStamp=State.Stamp;
    bFree=true;
    if(BlendPeriod==0.)Interpolate(*Lord,Now);
    SetComponentTickEnabled(true);
}

// The arm and the remote stone should show the same instant. Bound how
// much delay a late packet can add. Advance normally between sleep updates.
double ULoadbearerStoneBody::PresentationTime(double ServerNow) const
{
    if(LastStamp<0. || !bFree || bDetached)return ServerNow;
    const double Elapsed=GetWorld()->GetTimeSeconds()-BlendStart;
    const double Time=Elapsed>=BlendPeriod ? LastStamp+(Elapsed-BlendPeriod)
        : FMath::Lerp(FromStamp,LastStamp,Elapsed/FMath::Max(.001,BlendPeriod));
    return FMath::Clamp(Time,ServerNow-.125,ServerNow);
}

void ULoadbearerStoneBody::QueueContact(const FVector& Point,const FVector& Direction,bool bTrail,double Stamp)
{
    if(bDetached || Stamp<=CueStamp || (CueStamp>=0. && !bCueTrail && bTrail))return;
    CuePoint=Point;
    CueDirection=Direction;
    bCueTrail=bTrail;
    CueStamp=Stamp;
}

void ULoadbearerStoneBody::Interpolate(ALoadbearerLord& Lord,double Now)
{
    const double T=BlendPeriod>0. ? FMath::Clamp((Now-BlendStart)/BlendPeriod,0.,1.) : 1.;
    for(int32 I=0;I<3;++I)Chain[I]=FMath::Lerp(ChainFrom[I],ChainTo[I],T);
    Lord.Stone->SetWorldLocationAndRotation(FMath::Lerp(From.GetLocation(),To.GetLocation(),T),
        FQuat::Slerp(From.GetRotation(),To.GetRotation(),T));
    if(T>=1. && bDetached)SetComponentTickEnabled(false);
}

void ULoadbearerStoneBody::TickComponent(float Dt,ELevelTick TickType,FActorComponentTickFunction* Tick)
{
    Super::TickComponent(Dt,TickType,Tick);
    auto* Lord=CastChecked<ALoadbearerLord>(GetOwner());
    if(!bFree || !IsValid(Lord->Stone) || Lord->IsActorBeingDestroyed())return;
    const double Now=GetWorld()->GetTimeSeconds();
    if(Lord->HasAuthority())
    {
        for(int32 I=0;I<Nodes.Num();++I)Chain[I]=Nodes[I]->GetComponentLocation();
        const FTransform Current=Lord->Stone->GetComponentTransform();
        const double ServerNow=Lord->Clock();
        const double Age=ServerNow-Lord->Motion.Started;
        const double Frame=(Lord->Motion.IsStoneStrike() ? Age : Lord->Motion.ClipSeconds(Age))*60.;
        const uint16 Serial=Lord->Motion.Serial;
        if(!bDetached && Serial==LastSerial && !Lord->IsMonsterDead())
            Lord->SweepStone(LastPose,Current,Dt,Serial,LastFrame,Frame);
        if(!IsValid(Lord) || Lord->IsActorBeingDestroyed())return;
        if(SlamImpulse>0.)
        {
            SlamImpulse=0.;
            if(!bDetached && Serial==SlamSerial && Serial==LastSerial && Serial==Lord->Motion.Serial)
            {
                if(Lord->Motion.Pose==ELoadbearerPose::Resonance)
                {
                    Lord->PlantImpact.Stamp=ServerNow;
                    Lord->PlantImpact.Origin=SlamPoint;
                    Publish(*Lord,Current,ServerNow,true);
                    Lord->ForceNetUpdate();
                }
                else Lord->LandStoneSlam(SlamPoint,Serial,Frame);
            }
            if(!IsValid(Lord) || Lord->IsActorBeingDestroyed())return;
        }
        LastPose=Current;
        LastFrame=Frame;
        LastSerial=Serial;
        const bool bCue=!bDetached && PendingSpeed>0.;
        const bool bDone=bDetached && !Lord->Stone->IsAnyRigidBodyAwake();
        Publish(*Lord,Current,ServerNow,bCue || bDone);
        if(bCue)
        {
            if(!bPendingTrail) NextStrike=Now+.19;
            NextScrape=Now+.105;
            PendingSpeed=0.;
            Lord->MulticastStoneContact(ContactPoint,ContactDir,bPendingTrail,ServerNow);
        }
        if(bDone)SetComponentTickEnabled(false);
    }
    else
    {
        Interpolate(*Lord,Now);
        if(CueStamp>=0. && !bDetached)
        {
            const double VisualNow=PresentationTime(Lord->Clock());
            if(VisualNow+.001>=CueStamp)
            {
                const float Late=float(FMath::Max(0.,VisualNow-CueStamp));
                if(Late<(bCueTrail?.12f:.26f))
                    Lord->EmitAxeContact(CuePoint,CueDirection,bCueTrail,0,Late,false,true);
                CueStamp=-1.;
            }
        }
    }
    if(!bDetached)Lord->SyncResonator();
    if(!bDetached && Lord->HasLocalPresentation() && Lord->GetMesh()->WasRecentlyRendered(.35f))
        Lord->PoseFetterLinks(Dt);
}
