#include "BelltailSerpentLord.h"
#include "BelltailDrum.h"
#include "../Dungeons/HedgeThornBell.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"

namespace BelltailDrum
{
	constexpr TCHAR RingPath[] = TEXT("/Game/Monsters/BelltailSerpent/TailDrum/SM_Belltail_DrumRing.SM_Belltail_DrumRing");
	constexpr TCHAR PlanePath[] = TEXT("/Engine/BasicShapes/Plane.Plane");
	constexpr TCHAR WavePath[] = TEXT("/Game/Monsters/BelltailSerpent/TailDrum/M_Belltail_WaveR3.M_Belltail_WaveR3");
	constexpr TCHAR DialPath[] = TEXT("/Game/Monsters/BelltailSerpent/TailDrum/M_Belltail_BellDialR3.M_Belltail_BellDialR3");
	constexpr TCHAR BronzePath[] = TEXT("/Game/Monsters/BelltailSerpent/TailDrum/M_Belltail_BronzeR3.M_Belltail_BronzeR3");
	constexpr TCHAR SealPath[] = TEXT("/Game/Monsters/BelltailSerpent/TailDrum/M_Belltail_SealR3.M_Belltail_SealR3");
	constexpr TCHAR CapsulePath[] = TEXT("/Game/Monsters/BelltailSerpent/TailDrum/V5/SM_BT5_GoldCapsule.SM_BT5_GoldCapsule");
	constexpr TCHAR ChargePath[] = TEXT("/Game/Monsters/BelltailSerpent/TailDrum/V5/M_BT5_GoldCharge.M_BT5_GoldCharge");
	constexpr int32 MotesPerPulse = 16;
	constexpr int32 PulseCount = 3;
	enum class ELayer : uint8 { Front, Bell, Plant, Dust };

	static void Visible(USceneComponent* C, bool bOn)
	{
		if (C && C->IsVisible()!=bOn) C->SetVisibility(bOn);
	}

	static FLinearColor Packed(const FVector& P,float W=0.f)
	{
		return FLinearColor(float(P.X),float(P.Y),float(P.Z),W);
	}

	static void Parameters(UMaterialInstanceDynamic* Mat,const FLinearColor& Signal,const FLinearColor& Params)
	{
		static const FName Pulse(TEXT("Pulse")), Style(TEXT("Style"));
		Mat->SetVectorParameterValue(Pulse,Signal);
		Mat->SetVectorParameterValue(Style,Params);
	}

	static void DrawRing(UStaticMeshComponent* Ring, UMaterialInstanceDynamic* Material, const FVector& At,
		float Radius, float Height, float Time, float Opacity, int32 Chain, ELayer Layer, int32 Beat,
		const FLinearColor& Bounds,const FQuat& Orientation=FQuat::Identity)
	{
		if (!Ring || !Material || Opacity <= .002f || Radius <= 0.f)
		{
			Visible(Ring,false);
			return;
		}
		static const FName Limits(TEXT("Limits"));
		Parameters(Material,FLinearColor(Time,Opacity,float(Chain),Layer==ELayer::Bell?1.f:0.f),
			FLinearColor(Radius,float(uint8(Layer)),Radius/Range,float(Beat)));
		Material->SetVectorParameterValue(Limits, Bounds);
		Ring->SetWorldTransform(FTransform(Orientation,At,FVector(Radius*.01,Radius*.01,Height)));
		Visible(Ring,true);
	}

	static void Light(UPointLightComponent* C,const FVector& Point,const FLinearColor& Tint,float Power)
	{
		if (!C) return;
		if (Power<.035f) { Visible(C,false); return; }
		C->SetWorldLocation(Point);
		C->SetLightColor(Tint);
		C->SetIntensity(Power);
		Visible(C,true);
	}
}

void ABelltailSerpentLord::GatherDrumPaths(TArray<FSoftObjectPath>& Out)
{
	using namespace BelltailDrum;
	for (const TCHAR* Path : {RingPath,PlanePath,WavePath,DialPath,BronzePath,SealPath,CapsulePath,ChargePath})
		Out.AddUnique(FSoftObjectPath(Path));
}

void ABelltailSerpentLord::PrepareDrum()
{
	using namespace BelltailDrum;
	if (DrumFront || GetNetMode()==NM_DedicatedServer || IsRunningDedicatedServer()) return;
	auto* Surface=Cast<UStaticMesh>(FSoftObjectPath(RingPath).ResolveObject());
	if (!Surface || !Surface->GetMaterial(0)) return;
	auto* Plane=Cast<UStaticMesh>(FSoftObjectPath(PlanePath).ResolveObject());
	auto Material=[](const TCHAR* Path) { return Cast<UMaterialInterface>(FSoftObjectPath(Path).ResolveObject()); };
	auto* WaveMaterial=Material(WavePath);
	auto MakeSurface=[this,Surface](FName Name,UStaticMesh* Geometry,UMaterialInterface* Mat,int32 Priority)
	{
		auto* Ring=NewObject<UStaticMeshComponent>(this,Name,RF_Transient);
		Ring->SetupAttachment(GetRootComponent());
		Ring->SetAbsolute(true,true,true);
		Ring->SetStaticMesh(Geometry);
		if (Mat) Ring->SetMaterial(0,Mat);
		Ring->SetGenerateOverlapEvents(false);
		Ring->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Ring->SetCanEverAffectNavigation(false);
		Ring->SetCastShadow(false);
		if (Geometry==Surface) Ring->SetBoundsScale(1.32f);
		Ring->SetReceivesDecals(false);
		Ring->SetVisibleInRayTracing(false);
		Ring->bAffectDistanceFieldLighting=false;
		Ring->SetVisibility(false);
		Ring->SetTranslucentSortPriority(Priority);
		Ring->SetCullDistance(8450.f);
		Ring->RegisterComponent();
		return Ring;
	};
	DrumFront=MakeSurface(TEXT("DrumFront"),Surface,WaveMaterial,3);
	DrumCue=MakeSurface(TEXT("DrumBellCue"),Surface,WaveMaterial,4);
	DrumPlume=MakeSurface(TEXT("DrumPlume"),Surface,WaveMaterial,2);
	DrumFrontMaterial=DrumFront->CreateDynamicMaterialInstance(0);
	DrumCueMaterial=DrumCue->CreateDynamicMaterialInstance(0);
	PlumeMaterial=DrumPlume->CreateDynamicMaterialInstance(0);
	if (auto* Dial=Material(DialPath); Plane && Dial)
	{
		BellDial=MakeSurface(TEXT("ThornBellDial"),Plane,Dial,6);
		DialMaterial=BellDial->CreateDynamicMaterialInstance(0);
	}
	if (auto* Seal=Material(SealPath); Plane && Seal)
	{
		DrumSeal=MakeSurface(TEXT("DrumSeal"),Plane,Seal,1);
		SealMaterial=DrumSeal->CreateDynamicMaterialInstance(0);
	}
	if (auto* Glaze=Material(BronzePath))
		BronzeMaterial=UMaterialInstanceDynamic::Create(Glaze,this);

	auto* MoteMesh=Cast<UStaticMesh>(FSoftObjectPath(CapsulePath).ResolveObject());
	auto* Charge=Material(ChargePath);
	if (MoteMesh && Charge && GetMesh()->GetSkeletalMeshAsset())
	{
		// Attach halfway along the rigid casting. This follows the final
		// blended pose even on the first beat after a sharp pursuit turn.
		const auto& Ref=GetMesh()->GetSkeletalMeshAsset()->GetRefSkeleton();
		const int32 Tip=Ref.FindBoneIndex(TEXT("tail_hammer_tip"));
		const int32 Base=Ref.FindBoneIndex(TEXT("tail_hammer"));
		if (Base!=INDEX_NONE && Tip!=INDEX_NONE && Ref.GetParentIndex(Tip)==Base)
		{
			HammerMotes=NewObject<UInstancedStaticMeshComponent>(this,TEXT("HammerGoldCharge"),RF_Transient);
			HammerMotes->SetupAttachment(GetMesh(),TEXT("tail_hammer"));
			HammerMotes->SetRelativeLocation(Ref.GetRefBonePose()[Tip].GetLocation()*.5);
			HammerMotes->SetStaticMesh(MoteMesh);
			HammerMotes->SetMaterial(0,Charge);
			HammerMotes->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			HammerMotes->SetGenerateOverlapEvents(false);
			HammerMotes->SetCanEverAffectNavigation(false);
			HammerMotes->SetCastShadow(false);
			HammerMotes->SetReceivesDecals(false);
			HammerMotes->SetVisibleInRayTracing(false);
			HammerMotes->bAffectDistanceFieldLighting=false;
			HammerMotes->SetVisibility(false);
			HammerMotes->SetTranslucentSortPriority(5);
			HammerMotes->SetCullDistances(3700,4900);
			HammerMotes->RegisterComponent();
			HammerMoteMaterial=HammerMotes->CreateDynamicMaterialInstance(0);
			MotePoses.Init(FTransform::Identity,PulseCount*MotesPerPulse);
			HammerMotes->AddInstances(MotePoses,false,false,false);
		}
	}

	auto NewGlow=[this](FName Name,float Radius)
	{
		auto* Glow=NewObject<UPointLightComponent>(this,Name,RF_Transient);
		Glow->SetupAttachment(GetRootComponent());
		Glow->SetAbsolute(true,true,true);
		Glow->SetMobility(EComponentMobility::Movable);
		Glow->SetCastShadows(false);
		Glow->SetCastVolumetricShadow(false);
		Glow->SetVolumetricScatteringIntensity(0.f);
		Glow->SetUseInverseSquaredFalloff(false);
		Glow->SetIntensityUnits(ELightUnits::Unitless);
		Glow->SetLightFalloffExponent(4.5f);
		Glow->SetInverseExposureBlend(.74f);
		Glow->SetAttenuationRadius(Radius);
		Glow->SetSourceRadius(32.f);
		Glow->SetSpecularScale(.24f);
		Glow->MaxDrawDistance=4800.f;
		Glow->MaxDistanceFadeRange=700.f;
		Glow->SetIntensity(0.f);
		Glow->SetVisibility(false);
		Glow->RegisterComponent();
		return Glow;
	};
	BellGlow=NewGlow(TEXT("BellSignalLight"),462.f);
	HammerGlow=NewGlow(TEXT("HammerContactLight"),365.f);
}

void ABelltailSerpentLord::IlluminateBell(AHedgeThornBell* NewBell)
{
	if (LitBell.Get()==NewBell) return;
	// Only the two playable bronze parts receive this overlay, never the stone frame.
	if (auto* Old=LitBell.Get())
		for (auto* BronzePart : {Old->BronzeBody(),Old->BronzeClapper()})
			if (IsValid(BronzePart) && BronzeMaterial && BronzePart->GetOverlayMaterial()==BronzeMaterial.Get())
				BronzePart->SetOverlayMaterial(nullptr);
	LitBell=NewBell;
	if (NewBell && BronzeMaterial)
		for (auto* BronzePart : {NewBell->BronzeBody(),NewBell->BronzeClapper()})
			if (IsValid(BronzePart) && !BronzePart->GetOverlayMaterial()) BronzePart->SetOverlayMaterial(BronzeMaterial);
}

void ABelltailSerpentLord::HideDrum()
{
	if (!bShowingDrum) return;
	bShowingDrum=false;
	IlluminateBell(nullptr);
	for (auto* C : {DrumFront.Get(),DrumCue.Get(),DrumPlume.Get(),DrumSeal.Get(),BellDial.Get()})
		BelltailDrum::Visible(C,false);
	BelltailDrum::Visible(BellGlow,false);
	BelltailDrum::Visible(HammerGlow,false);
	BelltailDrum::Visible(HammerMotes,false);
}

void ABelltailSerpentLord::PresentGoldCharge(float Phase,int32 Beat)
{
	using namespace BelltailDrum;
	if (!HammerMotes || !HammerMoteMaterial) return;
	if (Phase>=0.f || Phase < -First)
	{
		Visible(HammerMotes,false);
		return;
	}
	// Reconstruct three overlapping flights analytically from the replicated
	// attack start. No frame integration, spawned actors or particle RPCs.
	const float Age=Phase+First;
	const float Charge=FMath::SmoothStep(0.f,float(First),Age);
	const float Catch=FMath::SmoothStep(-7.f,-1.f,Phase);
	float Pulse=0.f;
	for (int32 I=0; I<MotePoses.Num(); ++I)
	{
		const int32 Group=I/MotesPerPulse;
		const int32 Index=I%MotesPerPulse;
		const float Jitter=FMath::Frac(.618034f*Index+.37f*Group+.112f*Beat);
		const float Begin=Group*9.f+Jitter*3.f;
		const float End=Group==PulseCount-1 ? 36.f : 17.f+Group*9.f+Jitter*2.f;
		const float U=FMath::Clamp((Age-Begin)/(End-Begin),0.f,1.f);
		const float Collect=U*U*(1.55f-.55f*U);
		const float Glow=FMath::SmoothStep(.05f,.35f,U)*(1.f-FMath::SmoothStep(.84f,1.f,U));
		const float Spark=FMath::SmoothStep(.53f,.87f,U)*(1.f-FMath::SmoothStep(.89f,1.f,U));
		Pulse=FMath::Max(Pulse,Spark);
		// Even spherical coverage, with a decaying twist toward the metal.
		const double Z=1.-2.*(Index+.5)/MotesPerPulse;
		const double Azimuth=Index*2.39996323+Beat*.83+Group*1.74+(1.-Collect)*(Group==1 ? -.85 : .85);
		const double Radial=FMath::Sqrt(1.-Z*Z);
		const FVector Axis(Radial*FMath::Cos(Azimuth),Radial*FMath::Sin(Azimuth),Z);
		const FVector Tangent(-Axis.Y,Axis.X,0.);
		const FVector Direction=(-Axis+Tangent*(Group==1 ? .5 : -.5)*(1.-Collect)).GetSafeNormal();
		const float Distance=FMath::Lerp(124.f+Jitter*48.f,38.f,Collect);
		const float Size=FMath::Max(.002f,Glow*(.76f+.52f*Jitter+.33f*Catch));
		MotePoses[I]=FTransform(FRotationMatrix::MakeFromZ(Direction).ToQuat(),Axis*Distance,
			FVector(Size,Size,Size*(.82f+.88f*Collect)));
	}
	HammerMotes->BatchUpdateInstancesTransforms(0,MotePoses,false,true,true);
	HammerMoteMaterial->SetVectorParameterValue(TEXT("Pulse"),FLinearColor(Charge,Pulse,Catch,
		FMath::SmoothStep(0.f,3.f,Age)));
	Visible(HammerMotes,true);
}

void ABelltailSerpentLord::PresentDrum()
{
	using namespace BelltailDrum;
	const double Now=Motion.Start+double(VisualAge);
	const float BreakAge=float(Now-Drum.BrokenAt);
	const bool bBreak=Drum.BrokenAt>=0. && BreakAge>=0.f && BreakAge<.90f && Drum.CounterMask &&
		Motion.Move==EMove::Stun_WeakpointOpen && FMath::Abs(Motion.Start-Drum.BrokenAt)<.01;
	const double Frame=(Now-Motion.Start)*60.;
	if (IsMonsterDead() || (!bBreak && (Motion.Move!=EMove::TailDrum || Drum.Serial!=Motion.Serial ||
		Frame<0. || Frame>=Duration*60.)))
	{
		HideDrum();
		return;
	}
	bShowingDrum=true;

	// Unlike WindowIndex (server eligibility), this clock displays the complete
	// 90-frame cycle, including the 21-frame lead-in before the bell can score.
	const int32 Beat=bBreak ? int32(FMath::FloorLog2(uint32(Drum.CounterMask))) :
		FMath::Clamp(int32(FMath::FloorToInt(Frame/Interval)),0,Count-1);
	const uint16 Bit=uint16(1u<<Beat);
	const float Phase=bBreak ? 0.f : float(Frame-Contact(Beat));
	const float Time=bBreak ? BreakAge : Phase/60.f;
	const bool bCaught=bBreak || (Drum.CounterMask & Bit)!=0;
	const bool bReleased=!bCaught && (Drum.ReleasedMask & Bit)!=0 && Phase>=HalfWindow;
	const bool bOpen=!bCaught && !bReleased && Phase>=-HalfWindow && Phase<HalfWindow;
	const int32 Chain=bBreak ? 3 : bCaught ? Streak(Drum.CounterMask,Beat) : 0;
	const int32 Gems=bCaught ? Chain : bReleased ? 0 : Streak(Drum.CounterMask,Beat-1);
	const float ResponseAge=bBreak ? BreakAge : bCaught ?
		FMath::Max(0.f,Time-.001f*Drum.LastCounterOffsetMs) : FMath::Max(0.f,Time-HalfWindow/60.f);
	const float SpellTime=bBreak ? float(Contact(Beat))/60.f+BreakAge : float(Frame/60.);
	const float Power=1.f+.18f*Beat/(Count-1);
	const float Fade=bBreak ? 1.f-FMath::SmoothStep(.46f,.90f,BreakAge) :
		1.f-FMath::SmoothStep(float(Duration)-.12f,float(Duration),SpellTime);
	const float Result=bBreak ? 2.f : bCaught ? 1.f : bReleased ? -1.f : 0.f;
	const FLinearColor Pulse(Time,bOpen?1.f:0.f,float(Gems),Result);
	const FLinearColor Style(SpellTime,float(Beat),Fade,ResponseAge);
	const FLinearColor Bounds(float(Drum.RoomMin.X),float(Drum.RoomMin.Y),float(Drum.RoomMax.X),float(Drum.RoomMax.Y));
	const FVector Ground=FVector(Drum.Origin)+FVector(0,0,3);
	const FLinearColor Gold(1.f,.42f,.082f), Jade(.036f,1.f,.79f);
	const float Lead=FMath::SmoothStep(-float(First),-float(HalfWindow),Phase);
	const float Land=Phase<0 ? 0.f : FMath::Exp(-Time*8.f);
	const float Confirm=bCaught ? FMath::Exp(-ResponseAge*5.5f) : 0.f;
	static const FName Lens(TEXT("Lens")), Across(TEXT("Across")), Above(TEXT("Above")), Limits(TEXT("Limits"));

	// Replicated center is available even while the separate bell actor is resolving.
	AHedgeThornBell* Arch=Drum.bHasBell && IsValid(Drum.TargetBell.Get()) ? Drum.TargetBell.Get() : nullptr;
	IlluminateBell(Arch);
	if (Drum.bHasBell)
	{
		auto* Shell=Arch ? Arch->BronzeBody() : nullptr;
		const bool bBound=IsValid(Shell) && Shell->GetStaticMesh();
		const FVector Focus=bBound ? Shell->GetComponentTransform().TransformPosition(FVector(0,0,-154)) :
			FVector(Drum.BellCenter);
		const FQuat Tilt=bBound ? Shell->GetComponentQuat() : FQuat::Identity;
		const float RingAlpha=bCaught ? .76f+.24f*Confirm : bOpen ? 1.f : bReleased ? .17f : .31f+.39f*Lead;
		const float Radius=bCaught ? 138.f+ResponseAge*(89.f+32.f*Chain) :
			bOpen ? 123.f+9.f*Land : 162.f-36.f*Lead;
		const FVector Lip=Focus+Tilt.RotateVector(FVector(0,0,-46.+12.*FMath::Sin(4.18879*SpellTime)));
		DrawRing(DrumCue,DrumCueMaterial,Lip,Radius,.72f+.36f*Confirm,SpellTime,
			RingAlpha*Fade,Chain,ELayer::Bell,Beat,Bounds,Tilt);
		if (BronzeMaterial)
		{
			Parameters(BronzeMaterial,Pulse,Style);
			BronzeMaterial->SetVectorParameterValue(Lens,Packed(Focus));
		}
		auto* Camera=UGameplayStatics::GetPlayerCameraManager(this,0);
		if (DialMaterial && Camera)
		{
			// An upright, depth-tested world dial. Keep the middle clear for actual shots.
			const FVector Look=Focus-Camera->GetCameraLocation();
			const FVector Sight=Look.GetSafeNormal();
			FVector Right=(FVector::UpVector^Sight).GetSafeNormal();
			if (Right.IsNearlyZero()) Right=FVector::RightVector;
			const FVector Up=(Sight^Right).GetSafeNormal();
			const float Size=(FMath::Clamp(164.f+.033f*float(Look.Size()),176.f,248.f)+
				(bOpen?8.f:0.f)+Confirm*(bBreak?47.f:20.f));
			const FVector Center=Focus-Sight*22.;
			Parameters(DialMaterial,Pulse,Style);
			DialMaterial->SetVectorParameterValue(Lens,Packed(Center,1.f/Size));
			DialMaterial->SetVectorParameterValue(Across,Packed(Right));
			DialMaterial->SetVectorParameterValue(Above,Packed(Up));
			BellDial->SetWorldTransform(FTransform(FRotationMatrix::MakeFromXY(Right,Up).ToQuat(),Center,FVector(Size*.02,Size*.02,1.)));
			Visible(BellDial,Fade>.002f && !Up.IsNearlyZero());
		}
		else Visible(BellDial,false);
		const float Intensity=bCaught ? 2.8f+7.f*Confirm : bOpen ? 5.4f+1.7f*Land : bReleased ? .4f : .65f+1.05f*Lead;
		Light(BellGlow,Focus-FVector(0,0,94),bCaught?Jade:Gold,Intensity*Fade);
	}
	else
	{
		Visible(BellDial,false);
		Visible(DrumCue,false);
		Visible(BellGlow,false);
	}

	// Stamp at the traced patch. All ten plants share this physical position.
	if (SealMaterial)
	{
		const float Size=180.f+23.f*Lead+Land*18.f;
		Parameters(SealMaterial,Pulse,Style);
		SealMaterial->SetVectorParameterValue(Lens,Packed(Ground,1.f/Size));
		SealMaterial->SetVectorParameterValue(Limits,Bounds);
		DrumSeal->SetWorldTransform(FTransform(FQuat::Identity,Ground,FVector(Size*.02,Size*.02,1.)));
		Visible(DrumSeal,Time<.69f && Fade>.002f);
	}
	const auto Front=[&](float R,float H,float Alpha,ELayer Layer)
	{
		DrawRing(DrumFront,DrumFrontMaterial,Ground,R,H,Time,Alpha,Chain,Layer,Beat,Bounds);
	};

	// The gold capsules belong only to the moving weapon. The dust plume
	// has its own mesh, material and lifetime, starting at floor contact.
	PresentGoldCharge(Phase,Beat);
	if (Phase<0.f)
	{
		// The skeletal tick runs after this actor. Use this frame's authored
		// centre, not last tick's socket, even on a newly relevant proxy.
		const float Sample=FMath::Clamp(Phase+First,0.f,float(First));
		const int32 I=FMath::Min(FMath::FloorToInt(Sample),First-1);
		auto Center=[Beat](int32 K)
		{
			const auto& P=Descent[Beat][K];
			return FVector(P[0],P[1],P[2]);
		};
		const FVector Local=FMath::Lerp(Center(I),Center(I+1),double(Sample-I));
		const FVector At=GetMesh()->GetComponentTransform().TransformPosition(FVector(-Local.Y,Local.X,Local.Z));
		Visible(DrumPlume,false);
		const float Flare=FMath::SmoothStep(-6.f,-1.f,Phase);
		Light(HammerGlow,At+FVector(0,0,17),Gold,(.68f+2.1f*Lead+2.95f*Flare)*Power*Lead);
	}
	else
	{
		const float Bloom=FMath::SmoothStep(0.f,.52f,Time);
		const float Dust=1.f-FMath::SmoothStep(.05f,.52f,Time);
		DrawRing(DrumPlume,PlumeMaterial,Ground,46.f+Bloom*184.f,(.62f+.84f*Dust)*Power,Time,
			Dust*.94f,Chain,ELayer::Dust,Beat,Bounds);
		Light(HammerGlow,Ground+FVector(0,0,65),bCaught?Jade:FLinearColor(1.f,.245f,.038f),
			(7.5f*Land+1.2f*Dust)*Power);
	}
	if (bCaught)
	{
		const float Ebb=1.f-FMath::SmoothStep(.045f,bBreak?.71f:.48f,FMath::Max(Time,0.f));
		Front((146.f+20.f*Chain)*Ebb,.78f+Chain*.25f,Ebb,ELayer::Plant);
		return;
	}

	if (Phase<0.f)
	{
		const float DrawIn=FMath::SmoothStep(-float(First),0.f,Phase);
		Front(FMath::Lerp(168.f,46.f,DrawIn),.31f+.23f*Lead,.40f+.57f*Lead,ELayer::Plant);
	}
	else if (Phase<HalfWindow)
	{
		const float T=Phase/HalfWindow;
		Front(FMath::Lerp(46.f,SeedRadius,T),1.f+.58f*(1.f-T),1.f,ELayer::Plant);
	}
	else if (!bReleased)
	{
		// No client-side guess about a last-moment counter. Hold the seed briefly.
		Front(SeedRadius,.78f, .67f*(1.f-FMath::SmoothStep(0.f,8.f,Phase-HalfWindow)),ELayer::Plant);
	}
	else if (Phase<HalfWindow+Travel)
	{
		const float Progress=(Phase-HalfWindow)/Travel;
		const float Height=(1.40f-.53f*Progress)*Power;
		Front(WaveRadius(Phase),Height,1.f-.22f*FMath::SmoothStep(.91f,1.f,Progress),ELayer::Front);
	}
	else Visible(DrumFront,false);
}
