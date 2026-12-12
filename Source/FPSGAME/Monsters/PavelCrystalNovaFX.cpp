#include "PavelCrystalNovaFX.h"

#include "../Skills/FPSFrostSurfaceMesh.h"
#include "Components/DynamicMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Actor.h"
#include "GameFramework/Character.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"

namespace PavelNovaVisuals
{
	constexpr TCHAR DomePath[] = TEXT("/Game/Monsters/ScorchedFireMage/Nova/SM_Pavel_NovaDome.SM_Pavel_NovaDome");
	constexpr TCHAR VeilPath[] = TEXT("/Game/Monsters/ScorchedFireMage/Nova/M_Pavel_NovaVeil.M_Pavel_NovaVeil");
	constexpr TCHAR SealPath[] = TEXT("/Game/Monsters/ScorchedFireMage/Nova/M_Pavel_NovaSeal.M_Pavel_NovaSeal");
	constexpr TCHAR TilePath[] = TEXT("/Game/Monsters/ScorchedFireMage/Nova/SM_Pavel_NovaScale.SM_Pavel_NovaScale");
	constexpr TCHAR TileMatPath[] = TEXT("/Game/Monsters/ScorchedFireMage/Nova/M_Pavel_NovaShard.M_Pavel_NovaShard");
	constexpr TCHAR WakePath[] = TEXT("/Game/Monsters/ScorchedFireMage/Nova/SM_Pavel_NovaWake.SM_Pavel_NovaWake");
	constexpr TCHAR WavePath[] = TEXT("/Game/Monsters/ScorchedFireMage/Nova/M_Pavel_NovaBreaker.M_Pavel_NovaBreaker");
	constexpr TCHAR ImpactPath[] = TEXT("/Game/Monsters/ScorchedFireMage/Nova/M_Pavel_NovaImpact.M_Pavel_NovaImpact");
	constexpr TCHAR SparkPath[] = TEXT("/Game/Monsters/ScorchedFireMage/Meshes/SM_Pavel_EnergyLine.SM_Pavel_EnergyLine");
	constexpr TCHAR SparkMatPath[] = TEXT("/Game/Monsters/ScorchedFireMage/Materials/M_Pavel_LeftPunchLine.M_Pavel_LeftPunchLine");
	constexpr float RadiusCM = 296.f;
	constexpr float SealRadiusCM = RadiusCM / .754f;
	constexpr int32 PlateCount = 144;
	constexpr int32 DustCount = 256;
	const FVector Base(0, 0, -UPavelCrystalNovaFX::OriginHeightCM);
	const FName ChargeKey(TEXT("Charge"));
	const FName BurstKey(TEXT("Burst"));

	struct FParticle
	{
		FVector Axis;
		float Azimuth;
		float Attitude;
		float Offset;
		float Speed;
		float Travel;
		float Size;
		float Twist;
	};

	// Stable analytic trajectories let late viewers sample a partially formed veil.
	// Each plate has an associated tapered glint. Dust follows independent spirals.
	const TArray<FParticle>& Pattern()
	{
		static const TArray<FParticle> Layout = []
		{
			FRandomStream Stream(74129);
			TArray<FParticle> Result;
			for (int32 I = 0; I < PlateCount + DustCount; ++I)
			{
				FParticle& P = Result.AddDefaulted_GetRef();
				P.Axis = Stream.VRand();
				P.Azimuth = I * 2.39996323f;
				P.Attitude = Stream.FRandRange(.035f, .998f);
				P.Offset = Stream.FRand();
				P.Speed = Stream.FRandRange(2.65f, 4.8f);
				P.Travel = Stream.FRandRange(280.f, 775.f);
				P.Size = Stream.FRandRange(2.5f, 9.2f) * (I % 12 == 0 ? 1.5f : 1.f);
				P.Twist = Stream.FRandRange(.48f, 1.6f) * (I % 3 == 0 ? -1.f : 1.f);
			}
			return Result;
		}();
		return Layout;
	}

	void Configure(UPrimitiveComponent* Part)
	{
		Part->SetMobility(EComponentMobility::Movable);
		Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Part->SetGenerateOverlapEvents(false);
		Part->SetCanEverAffectNavigation(false);
		Part->SetCastShadow(false);
		Part->SetReceivesDecals(false);
		Part->SetVisibleInRayTracing(false);
		Part->bAffectDistanceFieldLighting = false;
		Part->bAffectDynamicIndirectLighting = false;
		Part->SetVisibility(false);
	}
}

void UPavelCrystalNovaFX::GatherAssetPaths(TArray<FSoftObjectPath>& Out)
{
	using namespace PavelNovaVisuals;
	for (const TCHAR* Path : {DomePath, VeilPath, SealPath, TilePath, TileMatPath, WakePath, WavePath, ImpactPath, SparkPath, SparkMatPath})
		Out.AddUnique(FSoftObjectPath(Path));
}

void UPavelCrystalNovaFX::Build(bool bUseStaffTip)
{
	bStaffTip = bUseStaffTip;
	using namespace PavelNovaVisuals;
	// All packages are pinned by the mage's appearance request. No blocking loads.
	auto Surface = [this](const TCHAR* MeshPath, const TCHAR* MatPath, TObjectPtr<UMaterialInstanceDynamic>& MID,
		TArray<FTransform>* Instances = nullptr) -> UStaticMeshComponent*
	{
		auto* Mesh = Cast<UStaticMesh>(FSoftObjectPath(MeshPath).ResolveObject());
		auto* Material = Cast<UMaterialInterface>(FSoftObjectPath(MatPath).ResolveObject());
		if (!Mesh || !Material) return nullptr;
		auto* ISM = Instances ? NewObject<UInstancedStaticMeshComponent>(GetOwner()) : nullptr;
		UStaticMeshComponent* Part = ISM ? static_cast<UStaticMeshComponent*>(ISM) : NewObject<UStaticMeshComponent>(GetOwner());
		Part->SetupAttachment(this);
		Configure(Part);
		Part->SetStaticMesh(Mesh);
		MID = Part->CreateDynamicMaterialInstance(0, Material);
		if (ISM) ISM->AddInstances(*Instances, false, false, false);
		Part->RegisterComponent();
		return Part;
	};
	TileTransforms.Init(FTransform::Identity, PlateCount);
	SparkTransforms.Init(FTransform::Identity, PlateCount + DustCount);
	Tiles = Cast<UInstancedStaticMeshComponent>(Surface(TilePath, TileMatPath, TileMaterial, &TileTransforms));
	Sparks = Cast<UInstancedStaticMeshComponent>(Surface(SparkPath, SparkMatPath, SparkMaterial, &SparkTransforms));
	Dome = Surface(DomePath, VeilPath, VeilMaterial);
	Wave = Surface(WakePath, WavePath, WaveMaterial);
	Echo = Surface(WakePath, WavePath, EchoMaterial);
	if (EchoMaterial) EchoMaterial->SetScalarParameterValue(ChargeKey, 0.f);
	ImpactBase = Cast<UMaterialInterface>(FSoftObjectPath(ImpactPath).ResolveObject());
	SealBase = Cast<UMaterialInterface>(FSoftObjectPath(SealPath).ResolveObject());
	if (Dome) Dome->SetRelativeLocation(Base);
	if (Wave) Wave->SetRelativeLocation(Base + FVector(0,0,4));

	Radiance = NewObject<UPointLightComponent>(GetOwner());
	Radiance->SetupAttachment(this);
	Radiance->SetMobility(EComponentMobility::Movable);
	Radiance->SetCastShadows(false);
	Radiance->SetCastVolumetricShadow(false);
	Radiance->SetVolumetricScatteringIntensity(0.f);
	Radiance->SetIntensityUnits(ELightUnits::Unitless);
	Radiance->bUseInverseSquaredFalloff = false;
	Radiance->SetLightFalloffExponent(7.2f);
	Radiance->SetInverseExposureBlend(.76f);
	Radiance->SetAttenuationRadius(760.f);
	Radiance->MaxDrawDistance = 3950.f;
	Radiance->MaxDistanceFadeRange = 800.f;
	Radiance->SetLightColor(FLinearColor(.035f,.32f,1.f));
	Radiance->SetIntensity(0.f);
	Radiance->SetVisibility(false);
	Radiance->RegisterComponent();
}

void UPavelCrystalNovaFX::SetUpSeal(const FVector& Center)
{
	using namespace PavelNovaVisuals;
	if (Seal) Seal->DestroyComponent();
	Seal = nullptr;
	SealMaterial = nullptr;
	if (!SealBase) return;
	// Drape once per cast; subsequent rotation/ignition is entirely in the shader.
	Seal = FrostSurfaceMesh::BuildConformingDisc(GetOwner(), this, nullptr, Center + Base,
		FVector::ForwardVector, SealRadiusCM, SealRadiusCM, SealBase, SealMaterial, 36, 4, false, 6.f);
	if (Seal)
	{
		Configure(Seal);
		Seal->SetWorldLocation(Center + Base);
		Seal->SetTranslucentSortPriority(-1);
	}
}

void UPavelCrystalNovaFX::PlaceImpact(const FVector& Center)
{
	// This is the planted tip of A_Pavel_NovaSlam_A (frame 300), in the
	// authored rig coordinates. Freeze it before the actor can resume moving.
	const ACharacter* Caster = Cast<ACharacter>(GetOwner());
	ImpactOffset = FVector::ZeroVector;
	if (bStaffTip && Caster && Caster->GetMesh())
		ImpactOffset = Caster->GetMesh()->GetComponentTransform().TransformVector(FVector(-39,54,0));
	if (Impact) Impact->DestroyComponent();
	Impact = nullptr;
	ImpactMaterial = nullptr;
	if (!ImpactBase) return;
	const FVector Plant = Center + PavelNovaVisuals::Base + ImpactOffset;
	Impact = FrostSurfaceMesh::BuildConformingDisc(GetOwner(),this,nullptr,Plant,
		FVector::ForwardVector,510.f,510.f,ImpactBase,ImpactMaterial,32,4,false,8.f);
	if (Impact)
	{
		PavelNovaVisuals::Configure(Impact);
		Impact->SetWorldLocation(Plant);
	}
}

void UPavelCrystalNovaFX::SetMaterials(float Charge, float Burst)
{
	using namespace PavelNovaVisuals;
	for (auto* MID : {VeilMaterial.Get(), SealMaterial.Get(), WaveMaterial.Get(), TileMaterial.Get()})
	{
		if (!MID) continue;
		MID->SetScalarParameterValue(ChargeKey, Charge);
		MID->SetScalarParameterValue(BurstKey, Burst);
	}
	if (SparkMaterial) SparkMaterial->SetScalarParameterValue(TEXT("LineIntensity"),
		Burst < 0.f ? 2.6f + 3.8f * Charge : 9.f - 5.5f * Burst);
}

void UPavelCrystalNovaFX::Illuminate(float Power, const FVector& Offset)
{
	if (!Radiance) return;
	Radiance->SetRelativeLocation(Offset);
	Radiance->SetIntensity(Power);
	Radiance->SetVisibility(Power > .02f);
}

void UPavelCrystalNovaFX::HideEffect()
{
	if (!bActive) return;
	bActive = false;
	if (Tiles) Tiles->SetVisibility(false);
	if (Sparks) Sparks->SetVisibility(false);
	if (Dome) Dome->SetVisibility(false);
	if (Wave) Wave->SetVisibility(false);
	if (Echo) Echo->SetVisibility(false);
	if (Impact) Impact->SetVisibility(false);
	if (Seal) Seal->SetVisibility(false);
	Illuminate(0.f, FVector::ZeroVector);
}

void UPavelCrystalNovaFX::AnimateParticles(float Charge, float Burst, float Radius)
{
	using namespace PavelNovaVisuals;
	const auto& Layout = Pattern();
	const bool bBreak = Burst >= 0.f;
	const float T = FMath::Max(Burst, 0.f);
	const float Fold = FMath::SmoothStep(.02f, .78f, Charge);
	const float Rise = FMath::Sin(HALF_PI * (.03f + .91f * Fold));
	const float Fade = FMath::SmoothStep(.0f,.064f,Charge) * (1.f-FMath::SmoothStep(.86f,1.f,Charge));

	for (int32 I=0; I<Layout.Num(); ++I)
	{
		const FParticle& P = Layout[I];
		const bool bPlate = I < PlateCount;
		const float U = FMath::Frac(P.Offset + Charge * P.Speed);
		const float Drift = 1.f - U*U;
		const float Arc = bBreak ? P.Azimuth : P.Azimuth + P.Twist*Drift + .58f*Charge;
		float S, C;
		FMath::SinCos(&S, &C, Arc);
		const FVector XY(C,S,0), Tangent(-S,C,0);
		const float Height = bBreak ? P.Attitude :
			FMath::Clamp(Rise*(.28f+.71f*P.Attitude)+Drift*(P.Offset-.38f)*.81f,.025f,.997f);
		const FVector Normal = XY * FMath::Sqrt(1.f - Height*Height) + FVector::UpVector*Height;

		FVector Position, Flight;
		float Weight, Spin, Streak;
		if (!bBreak)
		{
			// Sweeping off-axis approaches end at the moving edge of the shell.
			// Disappear on contact, rather than accumulating a tiled sphere.
			const float Residue = Drift * P.Travel * (bPlate ? 1.f : .60f);
			Position = Base + Normal * (Radius+Residue);
			Position.Z += 11.f*FMath::Sin(U*PI) + P.Size;
			Flight = (-Normal - Tangent*P.Twist*.87f).GetSafeNormal();
			Weight = FMath::SmoothStep(.0f,.18f,U) * (1.f-FMath::SmoothStep(.85f,1.f,U))*Fade;
			Spin = P.Offset * 5.f + Drift * P.Speed * 2.8f;
			Streak = bPlate ? (.75f + U*U*P.Size*3.45f) : (I%5 ? P.Size*.45f : P.Size*3.4f);
		}
		else
		{
			const float Speed = (bPlate ? 340.f : 720.f) + P.Travel*1.42f;
			const float Travel = Speed*T*(1.f-.36f*T);
			Position = Base + Normal * (RadiusCM+Travel);
			Position.Z += 18.f + T * (65.f + P.Offset*235.f) - 620.f*T*T;
			Flight = (Normal*Speed + FVector::UpVector*(100.f-1240.f*T)).GetSafeNormal();
			const float Life = .51f + .58f*P.Offset;
			Weight = (1.f-FMath::SmoothStep(.30f*Life,Life,T))*FMath::SmoothStep(-101.f,-60.f,float(Position.Z));
			Spin = T*P.Speed*6.f;
			Streak = P.Size * (1.7f + 4.6f*(1.f-FMath::SmoothStep(.0f,.27f,T)));
			if (I % 4 == 0)
			{
				// A short ballistic spray of chips and hot pinpoints directly
				// from the ferrule, independent of the collapsing outer shell.
				const FVector Launch = XY*(105.f + P.Travel*.69f) +
					FVector::UpVector*(118.f+P.Attitude*520.f);
				Position = Base+ImpactOffset + Launch*T + FVector(0,0,9.f-830.f*T*T);
				Flight = (Launch-FVector::UpVector*(1660.f*T)).GetSafeNormal();
				Weight = .73f * FMath::SmoothStep(-103.f,-88.f,float(Position.Z)) *
					(1.f-FMath::SmoothStep(.20f,.56f,T));
				Streak *= .68f;
			}
			else if (!bPlate && I % 2 == 0)
			{
				// Splinter streaks emerging on the leading wave, staggered along
				// the crest so it never reads as an unbroken opaque cylinder.
				const float Phase = FMath::Frac(T*P.Speed*1.6f+P.Offset);
				Position = Base + XY*Radius*(.80f+.195f*P.Attitude) +
					FVector::UpVector*(16.f+(35.f+P.Size*10.f)*FMath::Sin(PI*Phase));
				Flight = (XY+FVector::UpVector*(.45f-Phase)).GetSafeNormal();
				Weight = FMath::Sin(PI*Phase) * FMath::SmoothStep(.02f,.095f,T) *
					(1.f-FMath::SmoothStep(.35f,.77f,T));
				Streak = 14.f + P.Size*5.f;
			}
		}
		if (bPlate)
		{
			const FQuat Facing = FRotationMatrix::MakeFromZX(Normal,Tangent).ToQuat();
			const float Side = Weight*P.Size*(bBreak ? 1.45f : 1.f);
			TileTransforms[I] = FTransform(Facing*FQuat(P.Axis,Spin),Position,FVector(Side));
		}
		const float Width = Weight * (bPlate ? .56f : .16f + P.Size*.074f) * (bBreak ? 1.5f : 1.f);
		const float Length = Weight * Streak;
		const FVector Tail = Position - Flight*(Length*.39f);
		SparkTransforms[I] = FTransform(Flight.ToOrientationQuat(),Tail,FVector(Length,Width,Width));
	}
	if (Tiles)
	{
		Tiles->BatchUpdateInstancesTransforms(0, TileTransforms, false, true, true);
		Tiles->SetVisibility(true);
	}
	if (Sparks)
	{
		Sparks->BatchUpdateInstancesTransforms(0, SparkTransforms, false, true, true);
		Sparks->SetVisibility(true);
	}
}

bool UPavelCrystalNovaFX::ShowGather(const FVector& Center, float Started, float Progress)
{
	using namespace PavelNovaVisuals;
	const bool bNew = Started != LastGather;
	LastGather = Started;
	bActive = true;
	SetWorldLocation(Center);
	if (bNew)
	{
		SetUpSeal(Center);
		PlaceImpact(Center);
	}
	if (Wave) Wave->SetVisibility(false);
	if (Echo) Echo->SetVisibility(false);
	if (Impact) Impact->SetVisibility(false);
	if (Seal) Seal->SetVisibility(true);
	const float T = FMath::Clamp(Progress, 0.f, 1.f);
	const float Heat = FMath::SmoothStep(.72f,1.f,T);
	const float Radius = RadiusCM - 6.f * FMath::SmoothStep(.93f,.996f,T);
	if (Dome)
	{
		Dome->SetRelativeScale3D(FVector(Radius/100.f));
		Dome->SetVisibility(true);
	}
	SetMaterials(T, -1.f);
	AnimateParticles(T, -1.f, Radius);
	const float Pulse = .5f + .5f*FMath::Cos(60.f*T+8.f*T*T);
	const FVector Crown(30,38,-39.f+212.f*FMath::SmoothStep(.015f,.77f,T));
	const float Slam = FMath::Square(FMath::Clamp((T-.943f)/.057f,0.f,1.f));
	Illuminate(FMath::SmoothStep(0.f,.22f,T)*(4.5f+7.f*T+9.f*Heat*Pulse),
		FMath::Lerp(Crown,ImpactOffset+FVector(0,0,-48.f),Slam));
	return bNew;
}

bool UPavelCrystalNovaFX::ShowBurst(const FVector& Center, float Released, float Age, float RadiusCM)
{
	using namespace PavelNovaVisuals;
	const bool bNew = LastBurst != Released;
	const bool bFromGather = bActive && LastGather > LastBurst;
	LastBurst = Released;
	bActive = true;
	SetWorldLocation(Center);
	const float T = FMath::Clamp(Age / WaveSeconds, 0.f, 1.f);
	if (bNew && !bFromGather) PlaceImpact(Center);
	SetMaterials(1.f, Age);
	if (Dome)
	{
		// Surface fractures flash outward, exposing the caster underneath.
		const float Expansion = FMath::SmoothStep(0.f,.185f,Age);
		Dome->SetRelativeScale3D(FVector(2.9f + 1.78f*Expansion));
		Dome->SetVisibility(Age < .185f);
	}
	if (Seal) Seal->SetVisibility(Age < .66f);
	if (Impact && ImpactMaterial)
	{
		ImpactMaterial->SetScalarParameterValue(PavelNovaVisuals::BurstKey,Age);
		Impact->SetVisibility(Age < .74f);
	}
	// A sharp radial impulse from the planted staff overtakes the foot of
	// the dome, then the distant front expands around the arena centre.
	const float Travel = WaveRadiusAt(Age, RadiusCM);
	const FVector Seat = PavelNovaVisuals::Base + FVector(0,0,4);
	if (Wave)
	{
		Wave->SetRelativeLocation(Seat+ImpactOffset*(1.f-FMath::SmoothStep(.0f,.22f,Age)));
		const float Lift = .25f+FMath::SmoothStep(.0f,.095f,Age)*(1.78f-1.05f*T);
		Wave->SetRelativeScale3D(FVector(Travel/100.f, Travel/100.f, Lift));
		Wave->SetVisibility(true);
	}
	if (Echo && EchoMaterial)
	{
		const float Late = FMath::Max(0.f,Age-.065f);
		const float R = (PavelNovaVisuals::RadiusCM + 1980.f*Late)/100.f;
		Echo->SetRelativeLocationAndRotation(Seat, FRotator(0,19.f+Late*11.f,0));
		Echo->SetRelativeScale3D(FVector(R,R,.58f+.22f*FMath::Sin(Late*18.f)));
		EchoMaterial->SetScalarParameterValue(PavelNovaVisuals::BurstKey,Age);
		Echo->SetVisibility(Age >= .065f);
	}
	AnimateParticles(1.f, Age, Travel);
	Illuminate(48.f*FMath::Exp(-Age*7.4f),ImpactOffset+FVector(0,0,-48.f));
	return bNew;
}
