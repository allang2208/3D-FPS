#include "MeleeSmallTargetQuery.h"
#include "../Combat/FPSAttackQuery.h"
#include "../Skills/FPSIceWall.h"
#include "../Dungeons/WardBreakableGlass.h"
#include "../Dungeons/HedgeThornBell.h"
#include "../Monsters/FleshHandMonster.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Monsters/WildlifeAnimal.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/OverlapResult.h"
#include "Engine/World.h"
#include "ProfilingDebugging/CpuProfilerTrace.h"

namespace
{
AFleshHandMonster* LivingSmallHand(AActor* Actor)
{
    auto* Hand=Cast<AFleshHandMonster>(Actor);
    return IsValid(Hand)&&Hand->bMinion&&!Hand->Dead()&&Hand->CanBeDamaged()
        &&Hand->Combat&&!Hand->Combat->IsDead()?Hand:nullptr;
}

bool Covered(UWorld* World,const FVector& Start,const FVector& Point,const FCollisionQueryParams& Params)
{
    FHitResult Hit;
    return World->LineTraceSingleByChannel(Hit,Start,Point,ECC_Visibility,Params);
}
}

bool MeleeSmallTargets::ForwardSurface(UPrimitiveComponent* Body,const FVector& Origin,const FVector& Axis,
    float Radius,float HalfHeight,FVector& Point)
{
    const FVector Direction=Axis.GetSafeNormal2D();
    if(!Body||!Body->IsQueryCollisionEnabled()||Direction.IsNearlyZero()||Radius<=0.f||HalfHeight<1.f)return false;
    FHitResult Impact;
    const auto Probe=FCollisionShape::MakeCapsule(FMath::Min(12.f,HalfHeight),HalfHeight);
    if(!Body->SweepComponent(Impact,Origin,Origin+Direction*Radius,FQuat::Identity,Probe)||
        Impact.bStartPenetrating||FMath::Abs(Impact.ImpactPoint.Z-Origin.Z)>HalfHeight+.01f||
        FVector::DistSquared2D(Origin,Impact.ImpactPoint)>FMath::Square(Radius))return false;
    Point=Impact.ImpactPoint;
    return true;
}

TArray<FHitResult> MeleeSmallTargets::QueryLowSector(UWorld* World,ACharacter* Owner,const FTransform& Aim,
    float Reach,const TSet<TWeakObjectPtr<AActor>>& AlreadyHit,bool bCleave,float ArcDegrees,float MaxLowReachCM)
{
    TRACE_CPUPROFILER_EVENT_SCOPE(Melee_LowSmallTargets);
    TArray<FHitResult> Result;
    if(!World||!Owner||Reach<=0.f||Aim.GetUnitAxis(EAxis::X).Z>0.35f)return Result;
    const float Range=FMath::Min(Reach,MaxLowReachCM);
    const float Search=FMath::Max(Range,FMath::Min(Reach,180.f));
    const float OwnerHH=Owner->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
    const float FeetZ=Owner->GetActorLocation().Z-OwnerHH;
    const FVector Origin(Aim.GetLocation().X,Aim.GetLocation().Y,Owner->GetActorLocation().Z);
    const FVector Forward=FRotator(0.f,Aim.Rotator().Yaw,0.f).Vector();
    const float MinDot=FMath::Cos(FMath::DegreesToRadians(FMath::Clamp(ArcDegrees,1.f,LowArcDegrees)*.5f));
    FFPSAttackQuery Query(SCENE_QUERY_STAT(MeleeLowOverlap),false,Owner);
    FCollisionObjectQueryParams Objects;Objects.AddObjectTypesToQuery(ECC_Pawn);
    TArray<FOverlapResult> Overlaps;
    // Cover the same upper edge as a horizontal cleave (raised muzzle),
    // and retain the original 50 cm allowance below the feet for low bodies.
    const float Top=FMath::Max(150.f,2.f*OwnerHH);
    const FVector CenterOfSearch(Origin.X,Origin.Y,FeetZ+(Top-50.f)*.5f);
    World->OverlapMultiByObjectType(Overlaps,CenterOfSearch,FQuat::Identity,Objects,
        FCollisionShape::MakeBox(FVector(Search,Search,(Top+50.f)*.5f)),Query);
    TArray<ACharacter*> Candidates;
    FFPSAttackQuery Cover(SCENE_QUERY_STAT(MeleeLowCover),false,Owner);
    for(const auto& Overlap:Overlaps)
    {
        // Cleaving ignores nearby combat bodies (Pawns and non-Pawn combat targets) once.
        if(bCleave&&Overlap.GetActor()&&(Cast<APawn>(Overlap.GetActor())||Overlap.GetActor()->FindComponentByClass<UMonsterCombatComponent>()))Cover.AddIgnoredActor(Overlap.GetActor());
        auto* Character=Cast<ACharacter>(Overlap.GetActor());
        if(!IsValid(Character)||Character==Owner||AlreadyHit.Contains(Character)||Candidates.Contains(Character)||
            !Character->CanBeDamaged()||Character->IsPlayerControlled()||Character->ActorHasTag(TEXT("Friendly"))||
            Character->IsA<AColdSteelAnimal>())continue;
        auto* Capsule=Character->GetCapsuleComponent();
        const float HH=Capsule->GetScaledCapsuleHalfHeight();
        // Only low profiles and the bear's protruding forebody. Never synthesize
        // a hit from a navigation capsule or a camera-only shield.
        const bool Bear=Character->ActorHasTag(TEXT("GrizzlyBear"));
        if(!Bear&&HH>80.f)continue;
        const auto* Combat=Character->FindComponentByClass<UMonsterCombatComponent>();
        if(!Combat||Combat->IsDead())continue;
        const FVector Center=Capsule->GetComponentLocation();
        const float TargetFeet=Center.Z-HH;
        const FVector Delta=Center-Origin;
        if(FMath::Abs(TargetFeet-FeetZ)>MaxFloorDifferenceCM)continue;
        if(LivingSmallHand(Character)&&Delta.SizeSquared2D()>FMath::Square(Range))continue;
        if(FVector::DotProduct(Delta.GetSafeNormal2D(),Forward)<MinDot)continue;
        Candidates.Add(Character);
    }
    Candidates.Sort([&](const ACharacter& A,const ACharacter& B)
    {
        return FVector::DistSquared2D(A.GetActorLocation(),Origin)<FVector::DistSquared2D(B.GetActorLocation(),Origin);
    });
    // Bounded detailed work even in a crowded spawn: at most two cover rays per
    // candidate. Already-hit bodies leave the candidate list on the next frame.
    const int32 Count=FMath::Min(Candidates.Num(),MaxCoverCandidates);
    for(int32 I=0;I<Count;++I)
    {
        auto* Target=Candidates[I];auto* Capsule=Target->GetCapsuleComponent();
        const bool Hand=LivingSmallHand(Target)!=nullptr;
        const bool Bear=Target->ActorHasTag(TEXT("GrizzlyBear"));
        UPrimitiveComponent* Body=Capsule;
        if(!Hand)
        {
            if(auto* Mesh=Target->GetMesh(); Mesh&&Mesh->IsQueryCollisionEnabled()&&
                Mesh->GetCollisionResponseToChannel(ECC_Visibility)==ECR_Block)Body=Mesh;
            else if(Capsule->GetCollisionResponseToChannel(ECC_Visibility)!=ECR_Block)continue;
        }
        FVector LowStart=Origin;
        if(!Bear)LowStart.Z=Capsule->GetComponentLocation().Z;
        FVector Point;
        const float Limit=Bear?Search:Range;
        // A skeletal mesh may report only its root rigid body for an unnamed
        // distance query. Trace the visible forebody before rejecting the hit.
        if(Bear)
        {
            if(!ForwardSurface(Body,LowStart,Target->GetActorLocation()-LowStart,Limit,OwnerHH,Point))continue;
        }
        else if(const float Nearest=Body->GetClosestPointOnCollision(LowStart,Point);Nearest<0.f || Nearest>Limit)
        {
            FHitResult Surface;
            const FVector Center=Target->GetActorLocation();
            if(!Body->LineTraceComponent(Surface,LowStart,Center,Query))continue;
            Point=Surface.ImpactPoint;
        }
        const FVector ToHit=Point-LowStart;
        if((Bear?ToHit.SizeSquared2D():ToHit.SizeSquared())>FMath::Square(Limit)||
            (!Hand&&FVector::DotProduct(ToHit.GetSafeNormal2D(),Forward)<MinDot))continue;
        FCollisionQueryParams TargetCover=Cover;TargetCover.AddIgnoredActor(Target);
        // Eye visibility alone could look over a low wall. Require a clear path
        // at hand height too; floors and scenery remain real blockers.
        if(Covered(World,Aim.GetLocation(),Point,TargetCover)||Covered(World,LowStart,Point,TargetCover))continue;
        FHitResult Hit(Target,Body,Point,(LowStart-Point).GetSafeNormal());
        Hit.bBlockingHit=true;Hit.ImpactPoint=Hit.Location=Point;
        Hit.TraceStart=LowStart;Hit.TraceEnd=Point;Hit.Distance=FVector::Distance(LowStart,Point);
        Result.Add(Hit);
        if(!bCleave)break;
    }
    return Result;
}

bool MeleeSmallTargets::BladeScenery(UWorld* World,AActor* Owner,const FVector& Start,const FVector& End,FHitResult& Hit)
{
    if(!World||!Owner)return false;
    FFPSAttackQuery Query(SCENE_QUERY_STAT(BladeSceneryFX),false,Owner);
    Query.bReturnPhysicalMaterial=true;Query.bReturnFaceIndex=true;
    if(!World->SweepSingleByChannel(Hit,Start,End,FQuat::Identity,ECC_Visibility,FCollisionShape::MakeSphere(2.5f),Query))return false;
    const auto* Actor=Hit.GetActor();
    return IsValid(Actor)&&!Actor->IsA<APawn>()&&!Actor->FindComponentByClass<UMonsterCombatComponent>()
        &&!Actor->ActorHasTag(TEXT("Friendly"))&&!Actor->IsOwnedBy(Owner)&&!Actor->IsAttachedTo(Owner);
}

bool MeleeSmallTargets::QueryQuickContact(UWorld* World,ACharacter* Owner,const FTransform& Aim,
    const FVector& Start,float Reach,float Radius,FHitResult& OutHit,bool bAllowThornBell)
{
    TRACE_CPUPROFILER_EVENT_SCOPE(Melee_QuickContact);
    if(!World||!Owner||Reach<=0.f)return false;
    const FVector End=Start+Aim.GetUnitAxis(EAxis::X)*Reach;
    FFPSAttackQuery Params(SCENE_QUERY_STAT(QuickMeleeContact),false,Owner);
    Params.bReturnPhysicalMaterial=true;
    const auto Shape=FCollisionShape::MakeSphere(Radius);
    bool bHit=World->SweepSingleByChannel(OutHit,Start,End,FQuat::Identity,ECC_Pawn,Shape,Params);
    while (bHit)
    {
        const auto* Animal = Cast<AColdSteelAnimal>(OutHit.GetActor());
        if (!Animal || OutHit.GetComponent() != Animal->GetCapsuleComponent()) break;
        Params.AddIgnoredComponent(Animal->GetCapsuleComponent());
        bHit = World->SweepSingleByChannel(OutHit,Start,End,FQuat::Identity,ECC_Pawn,Shape,Params);
    }
    // An opening leaf temporarily ignores Pawn for anti-crush. Attacks still
    // strike its intact glass through the same visibility channel as bullets.
    FHitResult GlassHit;
    if(World->SweepSingleByChannel(GlassHit,Start,End,FQuat::Identity,ECC_Visibility,Shape,Params)
        && (!bHit || GlassHit.Time<=OutHit.Time))
    {
        auto* Target=Cast<ACharacter>(GlassHit.GetActor());
        const auto* Combat=Target?Target->FindComponentByClass<UMonsterCombatComponent>():nullptr;
        // The swinging bell ignores Pawns. The existing visibility sweep must actually
        // touch bronze before any other blocker. Do not expand the attack reach.
        const auto* Bell=bAllowThornBell?Cast<AHedgeThornBell>(GlassHit.GetActor()):nullptr;
        if((Bell&&Bell->IsBronzeContact(GlassHit.GetComponent()))||Cast<UWardBreakableGlass>(GlassHit.GetComponent())||
            (Combat&&!Combat->IsDead()&&Target->CanBeDamaged()&&!Target->ActorHasTag(TEXT("Friendly"))&&
            GlassHit.GetComponent()==Target->GetMesh()&&!LivingSmallHand(Target)))
        {OutHit=GlassHit;bHit=true;}
    }
    FCollisionObjectQueryParams Objects;Objects.AddObjectTypesToQuery(ECC_Pawn);
    TArray<FHitResult> SmallHits;
    World->SweepMultiByObjectType(SmallHits,Start,End,FQuat::Identity,Objects,Shape,Params);
    SmallHits.Sort([](const FHitResult& A,const FHitResult& B){return A.Time<B.Time;});
    int32 CoverCandidates=0;
    for(const auto& Hit:SmallHits)
    {
        if(bHit&&Hit.Time>OutHit.Time)break;
        auto* Hand=LivingSmallHand(Hit.GetActor());
        const auto* Animal = Cast<AColdSteelAnimal>(Hit.GetActor());
        const bool bAnimalBody = Animal && !Animal->IsDead() && Hit.GetComponent() == Animal->GetMesh();
        if(!bAnimalBody && (!Hand||Hit.GetComponent()!=Hand->GetCapsuleComponent()))continue;
        if(CoverCandidates++>=MaxCoverCandidates)break;
        FCollisionQueryParams Cover=Params;Cover.AddIgnoredActor(Hit.GetActor());
        if(Covered(World,Start,Hit.ImpactPoint,Cover)||Covered(World,Aim.GetLocation(),Hit.ImpactPoint,Cover))continue;
        OutHit=Hit;bHit=true;break;
    }
    // A valid physical contact wins. The low sector supplies a miss, and still
    // returns at most one hit through the caller's existing damage pipeline.
    if(bHit && Cast<UWardBreakableGlass>(OutHit.GetComponent()))return true;
    if(bHit && bAllowThornBell)
        if(const auto* Bell=Cast<AHedgeThornBell>(OutHit.GetActor());Bell&&Bell->IsBronzeContact(OutHit.GetComponent()))return true;
    if(bHit)
        if(const auto* Combat=OutHit.GetActor()?OutHit.GetActor()->FindComponentByClass<UMonsterCombatComponent>():nullptr;
            Combat&&!Combat->IsDead())return true;
    const TSet<TWeakObjectPtr<AActor>> AlreadyHit;
    const auto LowHits=QueryLowSector(World,Owner,Aim,Reach,AlreadyHit,false);
    if(!LowHits.IsEmpty()){OutHit=LowHits[0];return true;}
    return bHit;
}

TArray<FHitResult> MeleeSmallTargets::QueryQuickAreaContacts(UWorld* World,ACharacter* Owner,
    const FTransform& Aim,const FVector& Start,float Reach,float Radius)
{
    return QueryQuickAreaContacts(World,Owner,Aim,Start,Reach,Radius,LowArcDegrees);
}

TArray<FHitResult> MeleeSmallTargets::QueryQuickAreaContacts(UWorld* World,ACharacter* Owner,
    const FTransform& Aim,const FVector& Start,float Reach,float Radius,float LowTargetArcDegrees,float ReachFromOwner)
{
    TRACE_CPUPROFILER_EVENT_SCOPE(Melee_QuickAreaContact);
    TArray<FHitResult> Result;
    if(!World||!Owner||Reach<=0.f)return Result;
    const FVector End=Start+Aim.GetUnitAxis(EAxis::X)*Reach;
    const auto Shape=FCollisionShape::MakeSphere(Radius);
    FFPSAttackQuery Params(SCENE_QUERY_STAT(QuickMeleeAreaContact),false,Owner);
    FCollisionObjectQueryParams Objects;Objects.AddObjectTypesToQuery(ECC_Pawn);
    TArray<FHitResult> Contacts;
    World->SweepMultiByObjectType(Contacts,Start,End,FQuat::Identity,Objects,Shape,Params);
    Contacts.Sort([](const FHitResult& A,const FHitResult& B){return A.Time<B.Time;});

    // Ignore combat bodies (Pawns and non-Pawn combat targets like steles), not scenery:
    // the original sphere still stops at the first world blocker.
    FCollisionQueryParams Cover=Params;
    for(const auto& Hit:Contacts)
        if(AActor* ContactActor=Hit.GetActor();ContactActor&&(Cast<APawn>(ContactActor)||ContactActor->FindComponentByClass<UMonsterCombatComponent>()))Cover.AddIgnoredActor(ContactActor);
    FHitResult Blocker;
    const bool bBlocked=World->SweepSingleByChannel(Blocker,Start,End,FQuat::Identity,ECC_Pawn,Shape,Cover);
    if(bBlocked && (Cast<UWardBreakableGlass>(Blocker.GetComponent())||Cast<AFPSIceWall>(Blocker.GetActor())))Result.Add(Blocker);
    TSet<TWeakObjectPtr<AActor>> Seen;
    for(const auto& Hit:Contacts)
    {
        if(bBlocked&&Hit.Time>Blocker.Time)break;
        auto* Target=Hit.GetActor();
        if (const auto* Animal = Cast<AColdSteelAnimal>(Target); Animal && Hit.GetComponent() != Animal->GetMesh()) continue;
        auto* Combat=Target?Target->FindComponentByClass<UMonsterCombatComponent>():nullptr;
        if(!Combat||Combat->IsDead()||!Target->CanBeDamaged()||Seen.Contains(Target))continue;
        if(const auto* Hand=LivingSmallHand(Target);Hand&&Hit.GetComponent()!=Hand->GetCapsuleComponent())continue;
        Seen.Add(Target);
        FCollisionQueryParams TargetCover=Cover;TargetCover.AddIgnoredActor(Target);
        if(Covered(World,Start,Hit.ImpactPoint,TargetCover)||Covered(World,Aim.GetLocation(),Hit.ImpactPoint,TargetCover))continue;
        Result.Add(Hit);
    }
    if(Result.IsEmpty())Result=QueryLowSector(World,Owner,Aim,ReachFromOwner>0.f?ReachFromOwner:Reach,
        {},true,LowTargetArcDegrees);
    return Result;
}
