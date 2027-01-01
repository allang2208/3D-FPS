#include "RootseerLordDeathFX.h"

#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "PhysicalMaterials/PhysicalMaterial.h"
#include "PhysicsEngine/BodyInstance.h"
#include "PhysicsEngine/BodySetup.h"
#include "PhysicsEngine/ConvexElem.h"

ARootseerDeathDebrisChunk::ARootseerDeathDebrisChunk()
{
	bReplicates = false;
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false;
	PrimaryActorTick.TickGroup = TG_PostPhysics;
	ChunkMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("ChunkMesh"));
	SetRootComponent(ChunkMesh);
	ChunkMesh->SetMobility(EComponentMobility::Movable);
	ChunkMesh->SetCollisionObjectType(ECC_PhysicsBody);
	ChunkMesh->SetCollisionResponseToAllChannels(ECR_Ignore);
	ChunkMesh->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Block);
	ChunkMesh->SetCollisionResponseToChannel(ECC_WorldDynamic, ECR_Block);
	ChunkMesh->SetCollisionEnabled(ECollisionEnabled::PhysicsOnly);
	ChunkMesh->SetGenerateOverlapEvents(false);
	ChunkMesh->SetCanEverAffectNavigation(false);
	ChunkMesh->SetCastShadow(true);
	ChunkMesh->SetVisibleInRayTracing(false);
	ChunkMesh->bAffectDistanceFieldLighting = false;
	ChunkMesh->bReceivesDecals = false;
	ChunkMesh->SetCullDistance(4800.f);
	ChunkMesh->SetVisibility(false);
}

void ARootseerDeathDebrisChunk::LaunchWoodChunk(UStaticMesh* MeshAsset, UMaterialInterface* OverrideMat,
	const FVector& WorldPos, const FRotator& WorldRot, const FVector& Scale3D,
	const FVector& LinearVel, const FVector& AngularVelDeg, float MassKg, float LifeSeconds)
{
	if (!MeshAsset || !GetWorld() || GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		Destroy();
		return;
	}

	Velocity = LinearVel;
	Spin = AngularVelDeg * (UE_DOUBLE_PI / 180.);
	Mass = FMath::Clamp(MassKg, .025f, 15.f);
	WoodSurface = NewObject<UPhysicalMaterial>(this);
	WoodSurface->Friction = .78f;
	WoodSurface->StaticFriction = .92f;
	WoodSurface->Restitution = .09f;
	WoodSurface->bOverrideRestitutionCombineMode = true;
	WoodSurface->RestitutionCombineMode = EFrictionCombineMode::Min;

	SetActorTransform(FTransform(WorldRot,WorldPos,Scale3D),false,nullptr,ETeleportType::TeleportPhysics);
	ChunkMesh->SetStaticMesh(MeshAsset);
	if (OverrideMat) ChunkMesh->SetMaterial(0,OverrideMat);
	ChunkMesh->SetPhysMaterialOverride(WoodSurface);
	ChunkMesh->SetLinearDamping(.26f);
	ChunkMesh->SetAngularDamping(1.65f);
	ChunkMesh->SetEnableGravity(true);
	ChunkMesh->SetUseCCD(true);
	ChunkMesh->SetSimulatePhysics(true);
	bPendingLaunch = !LaunchWhenReady();
	SetActorTickEnabled(true);
	SetLifeSpan(FMath::Clamp(LifeSeconds,6.f,24.f));
}

bool ARootseerDeathDebrisChunk::LaunchWhenReady()
{
	FBodyInstance* BI = ChunkMesh->GetBodyInstance();
	if (!BI || !BI->IsValidBodyInstance() || !BI->IsInstanceSimulatingPhysics()) return false;
	ChunkMesh->SetMassOverrideInKg(NAME_None,Mass,true);
	BI->SetUseCCD(true);
	BI->SetMaxDepenetrationVelocity(190.f);
	BI->SetMaxAngularVelocityInRadians(12.f,false);
	ChunkMesh->WakeAllRigidBodies();
	ChunkMesh->SetPhysicsLinearVelocity(Velocity);
	ChunkMesh->SetPhysicsAngularVelocityInRadians(Spin);
	ChunkMesh->SetVisibility(true);
	return true;
}

bool ARootseerDeathDebrisChunk::FindSupport(const FTransform& From, const FTransform& To,
	FHitResult& Contact, double& Gap) const
{
	const UBodySetup* Setup = ChunkMesh->GetBodySetup();
	if (!Setup || !GetWorld()) return false;

	// Lowest actual wood points across the footprint, including both ends
	// of a branch on a slope or step. A box corner cannot qualify as support.
	struct FFoot { FVector Local; double Height = TNumericLimits<double>::Max(); };
	FFoot Feet[9];
	for (const FKConvexElem& Hull : Setup->AggGeom.ConvexElems)
	{
		const FTransform HullLocal = Hull.GetTransform();
		for (const FVector& Point : Hull.VertexData)
		{
			const FVector Local = HullLocal.TransformPosition(Point);
			const FVector D = To.TransformVector(Local);
			const int32 Sector = D.SizeSquared2D() < 16. ? 8 :
				(D.X < 0. ? 4 : 0) + (D.Y < 0. ? 2 : 0) + (FMath::Abs(D.X) > FMath::Abs(D.Y) ? 1 : 0);
			if (D.Z < Feet[Sector].Height) Feet[Sector] = {Local, D.Z};
		}
	}

	FCollisionQueryParams Params(SCENE_QUERY_STAT(RootseerTimberSupport),true,this);
	FCollisionObjectQueryParams Objects;
	Objects.AddObjectTypesToQuery(ECC_WorldStatic);
	Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
	TArray<FHitResult> Hits;
	Gap = TNumericLimits<double>::Max();
	for (const FFoot& Foot : Feet)
	{
		if (Foot.Height == TNumericLimits<double>::Max()) continue;
		const FVector A = From.TransformPosition(Foot.Local);
		const FVector B = To.TransformPosition(Foot.Local);
		Hits.Reset();
		GetWorld()->LineTraceMultiByObjectType(Hits,A+FVector::UpVector*4.,B-FVector::UpVector*1.2,Objects,Params);
		for (const FHitResult& Hit : Hits)
		{
			const UPrimitiveComponent* C = Hit.GetComponent();
			if (!C || !C->IsPhysicsCollisionEnabled() || Hit.bStartPenetrating || Hit.ImpactNormal.Z < .35 ||
				C->GetCollisionResponseToChannel(ECC_PhysicsBody) != ECR_Block ||
				(C->GetOwner() && C->GetOwner()->IsA<APawn>())) continue;
			const double Distance = FVector::DotProduct(B-Hit.ImpactPoint, Hit.ImpactNormal) / Hit.ImpactNormal.Z;
			if (Distance < Gap && Distance <= 1.2)
			{
				Gap = Distance;
				Contact = Hit;
			}
		}
	}
	return Gap < TNumericLimits<double>::Max();
}

bool ARootseerDeathDebrisChunk::ReadSupportPose(FTransform& Out) const
{
	const UPrimitiveComponent* Floor = Support.Get();
	if (!Floor || !Floor->IsRegistered() || !Floor->IsPhysicsCollisionEnabled() ||
		Floor->GetCollisionResponseToChannel(ECC_PhysicsBody) != ECR_Block) return false;
	if (const auto* Instances = Cast<UInstancedStaticMeshComponent>(Floor); Instances && SupportItem != INDEX_NONE)
		return Instances->GetInstanceTransform(SupportItem,Out,true);
	Out = Floor->GetComponentTransform();
	return true;
}

void ARootseerDeathDebrisChunk::Settle(const FHitResult& Contact, double Gap)
{
	const UPrimitiveComponent* Floor = Contact.GetComponent();
	if (!Floor) return;
	// Close the solver skin on both fixed floors and movable dungeon tiles.
	// Never pull a falling branch down to an estimated floor height.
	const double Correction = FMath::Clamp(.025-Gap,-1.2,1.2);
	if (FMath::Abs(Correction) > .01)
		AddActorWorldOffset(FVector::UpVector*Correction,false,nullptr,ETeleportType::TeleportPhysics);
	if (Floor->Mobility == EComponentMobility::Movable)
	{
		// A whole dungeon floor may be a movable ISM. Cache the exact tile
		// instead of tracing every sleeping shard against every tile.
		Support = Contact.GetComponent();
		SupportItem = Contact.Item;
		if (!ReadSupportPose(SupportPose)) return;
		if (!bFallback) ChunkMesh->PutAllRigidBodiesToSleep();
		bRestingOnMover = true;
		SetActorTickInterval(.25f);
		return;
	}
	ChunkMesh->SetSimulatePhysics(false);
	ChunkMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	SetActorTickEnabled(false);
}

void ARootseerDeathDebrisChunk::BeginFreeFall()
{
	// Exceptional path: deferred body creation failed, or the collision scene
	// put a chunk to sleep on an unsupported/invisible proxy.
	if (!bPendingLaunch)
	{
		Velocity = ChunkMesh->GetPhysicsLinearVelocity();
		Spin = ChunkMesh->GetPhysicsAngularVelocityInRadians();
	}
	bPendingLaunch = false;
	bFallback = true;
	ChunkMesh->SetSimulatePhysics(false);
	ChunkMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	ChunkMesh->SetVisibility(true);
	SetActorTickInterval(0.f);
}

void ARootseerDeathDebrisChunk::StepFreeFall(float DeltaSeconds)
{
	const int32 Steps = FMath::Clamp(FMath::CeilToInt(DeltaSeconds*60.f),1,8);
	const double H = FMath::Min(DeltaSeconds,.15f)/Steps;
	for (int32 Step=0; Step<Steps; ++Step)
	{
		const FTransform Prev = GetActorTransform();
		FTransform Next = Prev;
		const FVector Gravity(0,0,GetWorld()->GetGravityZ());
		Next.AddToTranslation(Velocity*H + Gravity*(.5*H*H));
		Velocity = (Velocity+Gravity*H)*FMath::Exp(-.26*H);
		Next.SetRotation((FQuat::MakeFromRotationVector(Spin*H)*Prev.GetRotation()).GetNormalized());
		Spin *= FMath::Exp(-1.65*H);
		FHitResult Hit;
		double Gap;
		if (Velocity.Z<=0. && FindSupport(Prev,Next,Hit,Gap) && Gap<=.025)
		{
			Next.AddToTranslation(FVector::UpVector*(.025-Gap));
			const FVector N = Hit.ImpactNormal;
			const double Inward = FMath::Min(0.,Velocity|N);
			Velocity = FVector::VectorPlaneProject(Velocity,N)*.58 - N*(Inward*.09);
			Spin *= .42;
			SetActorTransform(Next,false,nullptr,ETeleportType::TeleportPhysics);
			if (Velocity.SizeSquared()<16. && Spin.SizeSquared()<.04)
			{
				Settle(Hit,.025);
				return;
			}
		}
		else SetActorTransform(Next,false,nullptr,ETeleportType::TeleportPhysics);
	}
}

void ARootseerDeathDebrisChunk::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (bRestingOnMover)
	{
		FTransform CurrentSupport;
		if (ReadSupportPose(CurrentSupport) && CurrentSupport.Equals(SupportPose,.01) &&
			(bFallback || !ChunkMesh->IsAnyRigidBodyAwake())) return;
		bRestingOnMover = false;
		Support.Reset();
		StillTime = UnsupportedTime = 0.f;
		SetActorTickInterval(0.f);
		if (!bFallback) ChunkMesh->WakeAllRigidBodies();
		return;
	}
	if (bPendingLaunch)
	{
		if (LaunchWhenReady()) bPendingLaunch = false;
		else if ((StartupTime += DeltaSeconds) >= .20f) BeginFreeFall();
		return;
	}
	if (bFallback)
	{
		StepFreeFall(DeltaSeconds);
		return;
	}
	ProbeTime += DeltaSeconds;
	if (ProbeTime < .12f) return;
	const float Elapsed = FMath::Min(ProbeTime,.16f);
	ProbeTime = 0.f;
	const FBodyInstance* BI = ChunkMesh->GetBodyInstance();
	if (!BI || !BI->IsValidBodyInstance() || !BI->IsInstanceSimulatingPhysics())
	{
		BeginFreeFall();
		return;
	}
	if (BI->GetUnrealWorldVelocity().SizeSquared() > 16. ||
		BI->GetUnrealWorldAngularVelocityInRadians().SizeSquared() > .0144)
	{
		StillTime = UnsupportedTime = 0.f;
		SetActorTickInterval(0.f);
		return;
	}
	FHitResult Contact;
	double Gap;
	const FTransform Current = GetActorTransform();
	if (FindSupport(Current,Current,Contact,Gap))
	{
		UnsupportedTime = 0.f;
		StillTime += Elapsed;
		if (StillTime >= .42f) Settle(Contact,Gap);
	}
	else
	{
		StillTime = 0.f;
		UnsupportedTime += Elapsed;
		SetActorTickInterval(0.f);
		ChunkMesh->WakeAllRigidBodies();
		if (UnsupportedTime >= .45f) BeginFreeFall();
	}
}
