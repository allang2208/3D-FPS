#include "MagicCrystalObelisk.h"

#include "MonsterTargeting.h"
#include "../Combat/CombatStatusFormula.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"

namespace ObeliskGate
{
    constexpr TCHAR Mesh[] = TEXT("/Game/Monsters/MineZombies/MagicCrystalObelisk/GateVeilV9/Meshes/SM_MCO_GateVeil.SM_MCO_GateVeil");
    constexpr TCHAR Spall[] = TEXT("/Game/Monsters/MineZombies/MagicCrystalObelisk/GateVeilV9/Meshes/SM_MCO_GateSpall.SM_MCO_GateSpall");
    constexpr TCHAR Surface[] = TEXT("/Game/Monsters/MineZombies/MagicCrystalObelisk/GateVeilV9/Materials/M_MCO_GateVeil.M_MCO_GateVeil");
    constexpr int32 Count = 3;
    constexpr float Sector = 360.f/Count;
    constexpr float Warning = 1.5f;
    constexpr float Active = 32.f;
    constexpr float End = Warning + Active;
    constexpr float Speed = 22.5f;
    constexpr float GroundStart = .40f;
    constexpr float Retraction = .42f;
    constexpr float RetractionEnd = End+Retraction;
    constexpr float HitInterval = .5f;
    constexpr float HalfWidth = 5.f;
    constexpr float Bottom = -90.f;
    constexpr float Top = 360.f;
    constexpr float Mid = (Bottom+Top)*.5f;
    const FName AxisParam(TEXT("GateAxis"));
    const FName PhaseParam(TEXT("GatePhase"));

    const FName StopParam(TEXT("GateStop"));
    constexpr int32 DriftCount = 32;
    constexpr int32 ReboundCount = 18;
    constexpr int32 PerWall = DriftCount+ReboundCount;
    constexpr float Clearance = 24.f;

    // A pawn or its worn gear is never scenery. A separately built defence,
    // including one owned by a player, still intercepts the curtain.
    static bool IsUnit(const AActor* Actor)
    {
        for (const AActor* Parent=Actor; Parent; Parent=Parent->GetAttachParentActor())
        {
            if (Parent->ActorHasTag(TEXT("DefenseStructure"))) return false;
            if (Parent->IsA<APawn>()) return true;
        }
        return false;
    }

    // Sweep the full exposed cross-section, in the actual plane of this blade.
    // The low margin keeps the underground skirt from hitting the floor on spawn.
    static void LimitToCover(const AMagicCrystalObelisk* Source, const FVector& BasePoint,
        const FVector& Axis, ECollisionChannel Channel, bool bComplex, float& Span, float& HitZ)
    {
        if (Span<=0.f) return;
        const FVector Start = BasePoint + FVector(0,0,(Clearance+Top)*.5f);
        const FVector Finish = Start + Axis*Span;
        const FQuat Orientation = Axis.ToOrientationQuat();
        const auto Shape = FCollisionShape::MakeBox(FVector(1.f,HalfWidth+.75f,(Top-Clearance)*.5f));
        FCollisionQueryParams Query(SCENE_QUERY_STAT(ObeliskGateCover),bComplex,Source);
        Query.bFindInitialOverlaps = true;
        for (int32 Pass=0; Pass<24; ++Pass)
        {
            FHitResult Hit;
            if (!Source->GetWorld()->SweepSingleByChannel(Hit,Start,Finish,Orientation,Channel,Shape,Query)) return;
            if (IsUnit(Hit.GetActor()))
            {
                Query.AddIgnoredActor(Hit.GetActor());
                continue;
            }
            // Never skip an entire building/room mesh on the basis of its first triangle.
            Span = Hit.bStartPenetrating ? 0.f : FMath::Max(0.f,Hit.Distance-1.f);
            HitZ = FMath::Clamp(float(Hit.ImpactPoint.Z-BasePoint.Z),Clearance,Top);
            return;
        }
        Span = 0.f;
    }

    // In the rotating wall's coordinates, clip a moving capsule centre to
    // the time interval during which it touches the thin vertical slab.
    static bool Clip(double A, double B, double Low, double High, double& Enter, double& Leave)
    {
        const double Delta = B-A;
        if (FMath::Abs(Delta)<UE_DOUBLE_SMALL_NUMBER) return A>=Low && A<=High;
        const double T1 = (Low-A)/Delta;
        const double T2 = (High-A)/Delta;
        Enter = FMath::Max(Enter,FMath::Min(T1,T2));
        Leave = FMath::Min(Leave,FMath::Max(T1,T2));
        return Enter<=Leave;
    }
}

void AMagicCrystalObelisk::GatherGateAssets(TArray<FSoftObjectPath>& Out)
{
    Out.AddUnique(FSoftObjectPath(ObeliskGate::Mesh));
    Out.AddUnique(FSoftObjectPath(ObeliskGate::Surface));
    Out.AddUnique(FSoftObjectPath(ObeliskGate::Spall));
}

void AMagicCrystalObelisk::BuildGateWalls()
{
    using namespace ObeliskGate;
    if (!GateWalls.IsEmpty() || GetNetMode()==NM_DedicatedServer) return;
    auto* Shape = Cast<UStaticMesh>(FSoftObjectPath(ObeliskGate::Mesh).ResolveObject());
    auto* Sheet = Cast<UMaterialInterface>(FSoftObjectPath(Surface).ResolveObject());
    if (!Shape || !Sheet)
    {
        UE_LOG(LogTemp,Warning,TEXT("MagicCrystalObelisk: rotating gate assets unavailable"));
        return;
    }
    for (int32 I=0; I<Count; ++I)
    {
        auto* Wall = NewObject<UStaticMeshComponent>(this);
        Wall->SetupAttachment(RootComponent);
        Wall->SetMobility(EComponentMobility::Movable);
        Wall->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Wall->SetGenerateOverlapEvents(false);
        Wall->SetCanEverAffectNavigation(false);
        Wall->SetCastShadow(false);
        Wall->SetReceivesDecals(false);
        Wall->SetVisibleInRayTracing(false);
        Wall->bAffectDistanceFieldLighting = false;
        Wall->bAffectDynamicIndirectLighting = false;
        Wall->SetCullDistance(8500.f);
        Wall->SetTranslucentSortPriority(3);
        Wall->SetStaticMesh(Shape);
        Wall->CreateDynamicMaterialInstance(0,Sheet);
        Wall->SetVisibility(false);
        Wall->RegisterComponent();
        GateWalls.Add(Wall);
    }
    auto* Chip = Cast<UStaticMesh>(FSoftObjectPath(Spall).ResolveObject());
    if (Chip)
    {
        GateSpalls = NewObject<UInstancedStaticMeshComponent>(this);
        GateSpalls->SetupAttachment(RootComponent);
        GateSpalls->SetMobility(EComponentMobility::Movable);
        GateSpalls->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        GateSpalls->SetGenerateOverlapEvents(false);
        GateSpalls->SetCanEverAffectNavigation(false);
        GateSpalls->SetCastShadow(false);
        GateSpalls->SetReceivesDecals(false);
        GateSpalls->SetVisibleInRayTracing(false);
        GateSpalls->bAffectDistanceFieldLighting = false;
        GateSpalls->bAffectDynamicIndirectLighting = false;
        GateSpalls->SetCullDistance(8500.f);
        GateSpalls->SetTranslucentSortPriority(4);
        GateSpalls->SetStaticMesh(Chip);
        GateSpalls->SetAbsolute(true,true,true);
        GateSpalls->SetWorldLocation(Base->GetComponentLocation());
        GateSpalls->SetVisibility(false);
        GateSpallTransforms.Init(FTransform(FQuat::Identity,FVector::ZeroVector,FVector::ZeroVector),Count*PerWall);
        GateSpalls->AddInstances(GateSpallTransforms,false,false,false);
        GateSpalls->RegisterComponent();
    }
}

void AMagicCrystalObelisk::StartGate(const APawn* Victim)
{
    GateContacts.Reset();
    // Start the targeted player in the middle of a sector. Positive yaw turns
    // clockwise in the top-down view. Only the server makes this choice.
    const FVector Offset = MonsterTargeting::ContactBody(Victim)->GetActorLocation()-GetActorLocation();
    CastState.GateStartYaw = float(Offset.Rotation().Yaw)+ObeliskGate::Sector*.5f;
    CastState.bClockwise = FMath::RandBool();
}

float AMagicCrystalObelisk::GateAngle(float Age) const
{
    using namespace ObeliskGate;
    const float T = FMath::Clamp(Age,0.f,End);
    // Ease into the sweep during the harmless warning, with no jump at activation.
    const float Travel = T<Warning ? .5f*T*T/Warning : T-.5f*Warning;
    return CastState.GateStartYaw+(CastState.bClockwise ? Speed : -Speed)*Travel;
}

float AMagicCrystalObelisk::GateSpan(const FVector& Axis, float* ContactHeight) const
{
    const FVector Floor = Base->GetComponentLocation();
    float Span = AttackRange;
    float Height = ObeliskGate::Mid;
    // Both the visible geometry and gameplay collision can supply cover, even
    // when a custom collision profile ignores one of these two channels.
    ObeliskGate::LimitToCover(this,Floor,Axis,ECC_Visibility,true,Span,Height);
    ObeliskGate::LimitToCover(this,Floor,Axis,ECC_Pawn,false,Span,Height);
    if (ContactHeight) *ContactHeight = Height;
    return Span;
}

bool AMagicCrystalObelisk::GateSheltered(const FVector& Local) const
{
    const float Distance = float(Local.Size2D());
    if (Distance<=UE_SMALL_NUMBER) return false;
    // The player's capsule can touch a wall whose central ray misses a pillar
    // by a few cm. Check the protected centre separately before applying damage.
    const FVector Direction = Local.GetSafeNormal2D();
    if (Distance>=GateSpan(Direction)) return true;
    const FVector Floor = Base->GetComponentLocation();
    const FVector Torso = Floor+Local;
    return !TraceMagicPath(Floor+FVector(0,0,98),Torso).Equals(Torso,.5);
}

void AMagicCrystalObelisk::UpdateGateSpalls(int32 WallIndex, const FVector& Axis, float Span,
    float HitZ, float Age, float Power)
{
    using namespace ObeliskGate;
    if (!GateSpalls) return;
    const bool bStopped = Span<AttackRange-.5f && HitZ<Top;
    const FVector Across = FVector(-Axis.Y,Axis.X,0)*(CastState.bClockwise ? 1. : -1.);
    // All geometry uses a local origin at the foot of the obelisk. Pin motes
    // to distances instead of scaling the whole cloud on every clipping change.
    for (int32 K=0; K<PerWall; ++K)
    {
        const int32 Id = WallIndex*PerWall+K;
        FTransform& Slot = GateSpallTransforms[Id];
        const bool bImpact = K>=DriftCount;
        if (Span<48.f || (bImpact && !bStopped))
        {
            Slot = FTransform(FQuat::Identity,FVector::ZeroVector,FVector::ZeroVector);
            continue;
        }
        const float A = FMath::Frac((Id+1)*.618034f);
        const float B = FMath::Frac((Id+7)*.414214f);
        const float C = FMath::Frac((Id+3)*.732051f);
        const float T = FMath::Frac(Age*(bImpact ? 2.1f+C*1.6f : .31f+.41f*C)+B);
        const float Spin = A*2.f*UE_PI + Age*(.7f+2.5f*B);
        float X,Z;
        FVector Flight;
        if (bImpact)
        {
            // The shower rebounds into free space. The nearest splinter tip
            // stays inside the sweep, including at a very short blocked span.
            X = Span-13.f-(24.f+66.f*A)*T;
            Z = HitZ+(C-.5f)*62.f+T*(B*142.f+35.f)-96.f*T*T;
            Flight = -Axis + FVector::UpVector*(B*1.43f+.35f-1.92f*T);
        }
        else
        {
            X = 115.f+FMath::Frac(A+Age*.037f)*FMath::Max(0.f,AttackRange-140.f);
            Z = 6.f+T*(295.f+42.f*B)+8.f*FMath::Sin(Spin);
            Flight = FVector::UpVector+Axis*(.32f+.6f*FMath::Cos(Spin));
        }
        const float Edge = FMath::SmoothStep(8.f,38.f,FMath::Min(X,Span-X)) *
            FMath::SmoothStep(0.f,26.f,FMath::Min(Z,Top-Z));
        const float Scale = Power*Edge*FMath::Sin(T*UE_PI);
        if (Scale<=.01f)
        {
            Slot = FTransform(FQuat::Identity,FVector::ZeroVector,FVector::ZeroVector);
            continue;
        }
        const FVector P = Axis*X+Across*(1.7f*FMath::Sin(Spin))+FVector::UpVector*Z;
        const FQuat Twist = Flight.ToOrientationQuat()*FQuat(FVector::ForwardVector,Spin);
        Slot = FTransform(Twist,P,FVector((bImpact ? 17.f : 11.f)*(.36f+.64f*C),
            1.45f+2.5f*A,1.3f+1.2f*B)*Scale);
    }
}

void AMagicCrystalObelisk::PresentGate(float Age)
{
    using namespace ObeliskGate;
    if (Age>=RetractionEnd)
    {
        HideGate();
        return;
    }
    if (!bShowingGate)
    {
        HideCast();
        bShowingGate = true;
    }
    // Light the same sapphire slots as ShockRing before the leading rim breaks ground.
    const float Heat = FMath::SmoothStep(0.f,.67f,Age)*(.94f+.06f*FMath::Cos(19.f*Age)) *
        (1.f-FMath::SmoothStep(Warning,Warning+.62f,Age));
    SetCrystalHeat(Heat);
    const float Rise = FMath::SmoothStep(GroundStart,Warning,Age);
    const float Sink = FMath::SmoothStep(End,RetractionEnd,Age);
    const float Drop = (Top-Bottom)*(1.f-Rise+Sink);
    const float Danger = FMath::SmoothStep(Warning-.07f,Warning+.06f,Age)*(1.f-Sink);
    const float Power = FMath::SmoothStep(GroundStart,GroundStart+.34f,Age)*(1.f-Sink);
    const float Yaw = GateAngle(Age);
    const FVector Floor = Base->GetComponentLocation();
    const FVector Center = Floor+FVector(0,0,Mid-Drop);
    const FLinearColor Phase(Age,Power*(.65f+.35f*Danger),Danger,1.f);
    bool bAnyGate = false;
    EyeGlow->SetIntensity(210.f+Heat*1320.f+Power*(620.f+300.f*Danger));
    if (Age<GroundStart) return;
    if (Age<End) StartAttackAudio(Age-GroundStart);
    else if (bToneActive) StopAttackAudio(true);
    // Translate the complete mesh and the particle field. Preserve the full-sized
    // facets, rim thickness and flow speed while they emerge through the terrain.
    if (GateSpalls) GateSpalls->SetWorldLocation(Floor-FVector(0,0,Drop));
    for (int32 I=0; I<GateWalls.Num(); ++I)
    {
        auto* Wall = GateWalls[I].Get();
        const FRotator Rotation(0,Yaw+I*Sector,0);
        const FVector Axis = Rotation.Vector();
        float HitZ = Mid;
        const float Span = GateSpan(Axis,&HitZ);
        HitZ += Drop; // contact stays at its true height in the descending/ascending field
        const bool bVisible = Span>5.f && Power>0.f;
        bAnyGate |= bVisible;
        UpdateGateSpalls(I,Axis,Span,HitZ,Age,Power*(.32f+.68f*Danger));
        Wall->SetVisibility(bVisible);
        if (!bVisible) continue;
        Wall->SetWorldTransform(FTransform(Rotation,Center+Axis*(Span*.5f),
            FVector(Span*.01f,HalfWidth*.02f,(Top-Bottom)*.01f)));
        if (auto* Material = Cast<UMaterialInstanceDynamic>(Wall->GetMaterial(0)))
        {
            Material->SetVectorParameterValue(AxisParam,FLinearColor(float(Axis.X),float(Axis.Y),Span,1.f));
            Material->SetVectorParameterValue(PhaseParam,Phase);
            Material->SetVectorParameterValue(StopParam,FLinearColor(Span<AttackRange-.5f && HitZ<Top ? 1.f : 0.f,HitZ,
                CastState.bClockwise ? 1.f : -1.f,1.f));
        }
    }
    if (GateSpalls)
    {
        if (bAnyGate) GateSpalls->BatchUpdateInstancesTransforms(0,GateSpallTransforms,false,true,true);
        GateSpalls->SetVisibility(bAnyGate);
    }
}

void AMagicCrystalObelisk::HideGate()
{
    if (!bShowingGate) return;
    bShowingGate = false;
    SetCrystalHeat(0.f);
    StopAttackAudio(!IsDead());
    if (GateSpalls) GateSpalls->SetVisibility(false);
    for (UStaticMeshComponent* Wall : GateWalls)
    {
        Wall->SetVisibility(false);
        Wall->SetRelativeTransform(FTransform::Identity);
    }
    EyeGlow->SetIntensity(210.f);
}

void AMagicCrystalObelisk::AdvanceGate(double Now, float Age)
{
    // Only the authority calls AdvanceCast. Contact is player-specific, including
    // riders, with no overlap events on the visual walls or damage to summons.
    for (auto It=GetWorld()->GetPlayerControllerIterator(); It; ++It)
    {
        APlayerController* PC = It->Get();
        APawn* Player = PC ? PC->GetPawn().Get() : nullptr;
        if (MonsterTargeting::IsLivingOpponent(Player)) SweepGate(Player,Age);
        if (IsDead() || CastState.Spell!=EObeliskSpell::RotatingGate) return;
    }
    // The final descent is harmless and uses part of the old recovery window.
    if (Age>=ObeliskGate::RetractionEnd)
    {
        NextSpell = EObeliskSpell::Lance;
        StopCast(Now,1.8f-ObeliskGate::Retraction);
    }
}

void AMagicCrystalObelisk::SweepGate(APawn* Player, float Age)
{
    using namespace ObeliskGate;
    const APawn* Body = MonsterTargeting::ContactBody(Player);
    const FVector Center = Base->GetComponentLocation();
    const FVector Current = Body->GetActorLocation()-Center;
    FGateContact& Sample = GateContacts.FindOrAdd(TWeakObjectPtr<APawn>(Player));
    const FVector Prev = Sample.Previous;
    const float PriorAge = Sample.LastAge;
    Sample.Previous = Current;
    Sample.LastAge = Age;
    if (Age<Warning) return;

    // Preserve the first sweep across activation. Do not connect unrelated
    // locations across a teleport or a player's first frame in this cast.
    const float Dt = Age-PriorAge;
    const bool bSweep = PriorAge>=0.f && Dt>UE_SMALL_NUMBER &&
        FVector::DistSquared(Prev,Current)<=FMath::Square(FMath::Max(500.f,Dt*3500.f));
    const float From = FMath::Max(Warning,bSweep ? PriorAge : Age);
    const float To = FMath::Min(End-UE_KINDA_SMALL_NUMBER,Age);
    if (To<From || Sample.NextDamage>To) return;

    const double Radius = Body->GetSimpleCollisionRadius();
    const double HalfHeightCM = Body->GetSimpleCollisionHalfHeight();
    const auto Position = [&](float T) -> FVector
    {
        return bSweep ? FMath::Lerp(Prev,Current,double((T-PriorAge)/Dt)) : Current;
    };
    // Limit angular chord error at 30 m to less than 0.3 cm, even on a hitch.
    const int32 Steps = FMath::Max(1,FMath::CeilToInt((To-From)*15.f));
    for (int32 Step=0; Step<Steps; ++Step)
    {
        const float T0 = FMath::Max(Sample.NextDamage,FMath::Lerp(From,To,float(Step)/Steps));
        const float T1 = FMath::Lerp(From,To,float(Step+1)/Steps);
        if (T0>T1) continue;
        const FVector A = Position(T0), B = Position(T1);
        const float StartAngle = GateAngle(T0), EndAngle = GateAngle(T1);
        for (int32 I=0; I<Count; ++I)
        {
            const FVector P = FRotator(0,StartAngle+I*Sector,0).UnrotateVector(A);
            const FVector Q = FRotator(0,EndAngle+I*Sector,0).UnrotateVector(B);
            double Enter = 0., Leave = 1.;
            if (!Clip(P.Y,Q.Y,-HalfWidth-Radius,HalfWidth+Radius,Enter,Leave) ||
                !Clip(P.X,Q.X,0.,AttackRange,Enter,Leave) ||
                !Clip(P.Z,Q.Z,Bottom-HalfHeightCM,Top+HalfHeightCM,Enter,Leave)) continue;
            const float ContactAge = FMath::Lerp(T0,T1,float(Enter));
            const FVector Axis = FRotator(0,GateAngle(ContactAge)+I*Sector,0).Vector();
            const FVector Local = Position(ContactAge);
            const double Along = FVector::DotProduct(Local,Axis);
            if (Along<0. || Along>=GateSpan(Axis) || GateSheltered(Local)) continue;
            // Protect a player who has already cleared the pillar edge by the
            // end of this simulation step. Cover never consumes their hit timer.
            if (!Current.Equals(Local,1.) && GateSheltered(Current)) continue;

            // One clock for all three planes. Reserve it before damage callbacks
            // because reflected damage can destroy or interrupt the obelisk.
            Sample.NextDamage = ContactAge+HitInterval;
            const FVector Push = FVector(-Axis.Y,Axis.X,0)*(CastState.bClockwise ? 1. : -1.);
            const FVector Point = Center+Axis*Along+FVector(0,0,FMath::Clamp(Local.Z,double(Bottom),double(Top)));
            FHitResult Hit(Player,Cast<UPrimitiveComponent>(Player->GetRootComponent()),Point,-Push);
            Hit.TraceStart = Center+FVector(0,0,Mid);
            Hit.TraceEnd = Point;
            Hit.bBlockingHit = true;
            UGameplayStatics::ApplyPointDamage(Player,GateMagicDamage,Push,Hit,GetController(),this,UStatusMagicDamage::StaticClass());
            if (IsDead() || CastState.Spell!=EObeliskSpell::RotatingGate) return;
            break;
        }
    }
}
