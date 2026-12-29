#include "RuneSwordHitQuery.h"
#include "MeleeSmallTargetQuery.h"
#include "../Combat/FPSAttackQuery.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Skills/MagicOcclusion.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/Character.h"
#include "Components/CapsuleComponent.h"
#include "Engine/OverlapResult.h"
#include "ProfilingDebugging/CpuProfilerTrace.h"
#include "../Monsters/MonsterCombatComponent.h"

namespace
{
bool IsCleavableBody(const AActor* Actor)
{
    return Actor && (Actor->IsA<APawn>() || Actor->FindComponentByClass<UMonsterCombatComponent>() != nullptr);
}

bool InNormalSlashRange(const FVector& Delta,const FVector& Forward,float Reach)
{
    return Delta.SizeSquared()<=FMath::Square(Reach)&&FVector::DotProduct(Delta,Forward)>=0.;
}

bool RuneSwordWorldOccludes(UWorld* World,AActor* Owner,AActor* Target,const FVector& Eye,const FVector& Point,bool bCleavePawns,
    const FCollisionQueryParams* SectorCover=nullptr,bool bAreaDamage=false,bool bIgnoreFriendlyUnits=false)
{
    const FFPSAttackQuery Initial(SCENE_QUERY_STAT(RuneSwordCover),false,Owner);
    const FCollisionQueryParams& FirstQuery=SectorCover?*SectorCover:Initial;
    const auto Trace=[&](FHitResult& Hit,const FCollisionQueryParams& Params)
    {
        return bAreaDamage?MagicOcclusion::TraceBlocker(World,Eye,Point,Params,Hit,bIgnoreFriendlyUnits?Owner:nullptr):
            RangedAttackQuery::LineTraceSingle(World,bIgnoreFriendlyUnits?Owner:nullptr,Hit,Eye,Point,ECC_Visibility,Params);
    };
    FHitResult Cover;
    if(!Trace(Cover,FirstQuery))return false;
    if(Cover.GetActor()==Target)return false;
    if(!bCleavePawns||!IsCleavableBody(Cover.GetActor()))return true;
    // Only an extra combat body outside the broad-phase set needs a private retry list.
    // The common sector path reuses one immutable ignore list for every target.
    FCollisionQueryParams Q=FirstQuery;
    do
    {
        AActor* Blocker=Cover.GetActor();
        if(Blocker==Target)return false;
        // A cleave can reach another body; walls and other solid cover still stop it.
        if(!bCleavePawns || !IsCleavableBody(Blocker))return true;
        Q.AddIgnoredActor(Blocker);
    }while(Trace(Cover,Q));
    return false;
}

bool RuneSwordAreaOccludes(UWorld* World,AActor* Owner,AActor* Target,const FVector& Origin,
    const FVector& Point,bool bCleavePawns,const FCollisionQueryParams* Cover=nullptr,bool bIgnoreFriendlyUnits=false)
{
    if(!RuneSwordWorldOccludes(World,Owner,Target,Origin,Point,bCleavePawns,Cover,true,bIgnoreFriendlyUnits))return false;
    MagicOcclusion::FBodySamples Samples;MagicOcclusion::BodySamples(Target,Origin,Samples);
    for(const FVector& Sample:Samples)
        if(!RuneSwordWorldOccludes(World,Owner,Target,Origin,Sample,bCleavePawns,Cover,true,bIgnoreFriendlyUnits))return false;
    return true;
}
}

TArray<FHitResult> RuneSwordCombat::QuerySector(UWorld* World,AActor* Owner,const FVector& Origin,const FVector& Forward,
    float Radius,float ArcDegrees,const TSet<TWeakObjectPtr<AActor>>& AlreadyHit)
{
    TRACE_CPUPROFILER_EVENT_SCOPE(DashAttack_SectorQuery);
    TArray<FHitResult> Result;
    const auto* Character=Cast<ACharacter>(Owner);
    const float HalfHeight=Character?Character->GetCapsuleComponent()->GetScaledCapsuleHalfHeight():90.f;
    FFPSAttackQuery Q(SCENE_QUERY_STAT(DashAttackSector),false,Owner);
    TArray<FOverlapResult> Overlaps;
    World->OverlapMultiByObjectType(Overlaps,Origin,FQuat::Identity,FCollisionObjectQueryParams::AllDynamicObjects,
        FCollisionShape::MakeBox(FVector(Radius,Radius,HalfHeight)),Q);
    // 扇区横扫本就允许穿过敌人。一次收集可穿透的Pawn，避免每个目标的
    // 遮挡射线都从第一只怪物起逐只重试（密集目标时接近N平方条射线）。
    TSet<AActor*> PawnSet;
    for(const auto& Overlap:Overlaps)
        if(AActor* Body=Overlap.GetActor();IsCleavableBody(Body))PawnSet.Add(Body);
    const TArray<AActor*> SectorPawns=PawnSet.Array();
    FFPSAttackQuery SectorCover(SCENE_QUERY_STAT(DashAttackCover),false,Owner);
    SectorCover.AddIgnoredActors(SectorPawns);
    TSet<TWeakObjectPtr<AActor>> Found;
    for(const auto& Overlap:Overlaps)
    {
        auto* Target=Overlap.GetActor();auto* Shape=Overlap.GetComponent();
        if(!IsValid(Target)||!Shape||Target==Owner||!Target->CanBeDamaged()||AlreadyHit.Contains(Target)||Found.Contains(Target))continue;
        if(Shape->ComponentHasTag(TEXT("MonsterCameraGuard")))continue;
        // 尸体不会进入下劈结算，不再为其做骨骼碰撞最近点与遮挡查询。
        if(const auto* Combat=Target->FindComponentByClass<UMonsterCombatComponent>();Combat&&Combat->IsDead())continue;
        const auto Bounds=Shape->Bounds;
        const FVector Delta=Bounds.Origin-Origin;
        const float R=FMath::Max(Bounds.BoxExtent.X,Bounds.BoxExtent.Y),Distance=Delta.Size2D();
        if(Distance>Radius+R||FMath::Abs(Delta.Z)>HalfHeight+Bounds.BoxExtent.Z)continue;
        // 包围圈整体落在出手平面后方即排除——贴身目标（Distance<=R）不走角度测试，
        // 没有这条会在正后方贴身处产生背向命中。
        if(FVector::DotProduct(Delta,Forward)<-R)continue;
        const float Angle=FMath::Acos(FMath::Clamp(float(FVector::DotProduct(Delta.GetSafeNormal2D(),Forward)),-1.f,1.f));
        const float FootprintAngle=FMath::Asin(FMath::Clamp(R/FMath::Max(Distance,1.f),0.f,1.f));
        if(Distance>R&&Angle>FMath::DegreesToRadians(ArcDegrees*.5f)+FootprintAngle)continue;
        FVector Point;
        if(Shape->GetClosestPointOnCollision(Origin,Point)<0.f || FVector::DistSquared2D(Origin,Point)>FMath::Square(Radius)||
            FMath::Abs(Point.Z-Origin.Z)>HalfHeight)
        {
            if(Target->FindComponentByClass<UMonsterCombatComponent>())
            {
                if(!MeleeSmallTargets::ForwardSurface(Shape,Origin,Target->GetActorLocation()-Origin,Radius,HalfHeight,Point))continue;
                if(FVector::DotProduct((Point-Origin).GetSafeNormal2D(),Forward)<FMath::Cos(FMath::DegreesToRadians(ArcDegrees*.5f)))continue;
            }
            else Point=Bounds.GetBox().GetClosestPointTo(Origin);
        }
        if(FVector::DistSquared2D(Origin,Point)>FMath::Square(Radius))continue;
        if(RuneSwordAreaOccludes(World,Owner,Target,Origin,Point,true,&SectorCover))continue;
        FHitResult Hit(Target,Shape,Point,(Origin-Point).GetSafeNormal());
        Hit.ImpactPoint=Hit.Location=Point;Hit.TraceStart=Origin;Hit.TraceEnd=Point;
        Found.Add(Target);Result.Add(Hit);
    }
    return Result;
}

TArray<FHitResult> RuneSwordCombat::QueryRectangle(UWorld* World,AActor* Owner,const FVector& Origin,const FVector& Forward,
    float Length,float HalfWidth,const TSet<TWeakObjectPtr<AActor>>& AlreadyHit)
{
    TRACE_CPUPROFILER_EVENT_SCOPE(Yanling_RectangleQuery);
    TArray<FHitResult> Result;
    const auto* Character=Cast<ACharacter>(Owner);
    const float HalfHeight=Character?Character->GetCapsuleComponent()->GetScaledCapsuleHalfHeight():90.f;
    const FVector Direction=Forward.GetSafeNormal2D(UE_SMALL_NUMBER,Owner->GetActorForwardVector().GetSafeNormal2D());
    const FQuat Orientation=FRotationMatrix::MakeFromX(Direction).ToQuat();
    const FVector Center=Origin+Direction*(Length*.5f);
    FFPSAttackQuery Q(SCENE_QUERY_STAT(YanlingRectangle),false,Owner);
    TArray<FOverlapResult> Overlaps;
    World->OverlapMultiByObjectType(Overlaps,Center,Orientation,FCollisionObjectQueryParams::AllObjects,
        FCollisionShape::MakeBox(FVector(Length*.5f,HalfWidth,HalfHeight)),Q);
    // Bodies can be cleaved together; solid cover still owns the line of sight.
    TSet<AActor*> Pawns;
    for(const auto& Overlap:Overlaps)
        if(AActor* Body=Overlap.GetActor();IsCleavableBody(Body))Pawns.Add(Body);
    FFPSAttackQuery Cover(SCENE_QUERY_STAT(YanlingRectangleCover),false,Owner);
    Cover.AddIgnoredActors(Pawns.Array());
    TSet<TWeakObjectPtr<AActor>> Found;
    for(const auto& Overlap:Overlaps)
    {
        auto* Target=Overlap.GetActor();auto* Shape=Overlap.GetComponent();
        if(!IsValid(Target)||!Shape||Target==Owner||!Target->CanBeDamaged()||AlreadyHit.Contains(Target)||Found.Contains(Target))continue;
        if(Shape->ComponentHasTag(TEXT("MonsterCameraGuard")))continue;
        if(const auto* Combat=Target->FindComponentByClass<UMonsterCombatComponent>();Combat&&Combat->IsDead())continue;
        FVector Point;
        if(Shape->GetClosestPointOnCollision(Origin,Point)<0.f)Point=Shape->Bounds.GetBox().GetClosestPointTo(Origin);
        if(RuneSwordAreaOccludes(World,Owner,Target,Origin,Point,true,&Cover))continue;
        FHitResult Hit(Target,Shape,Point,(Origin-Point).GetSafeNormal());
        Hit.ImpactPoint=Hit.Location=Point;Hit.TraceStart=Origin;Hit.TraceEnd=Point;
        Found.Add(Target);Result.Add(Hit);
    }
    return Result;
}

TArray<FHitResult> RuneSwordCombat::QueryFrontSlash(UWorld* World,AActor* Owner,const FTransform& Aim,
    float Reach,const TSet<TWeakObjectPtr<AActor>>& AlreadyHit)
{
    TArray<FHitResult> Result;
    if(!World||!Owner||Reach<=0.f)return Result;
    const FVector Origin=Aim.GetLocation(),Forward=Aim.GetUnitAxis(EAxis::X);
    FFPSAttackQuery Query(SCENE_QUERY_STAT(SwordFrontSlash),false,Owner);
    TArray<FOverlapResult> Overlaps;
    World->OverlapMultiByChannel(Overlaps,Origin,FQuat::Identity,ECC_Visibility,FCollisionShape::MakeSphere(Reach),Query);
    TSet<TWeakObjectPtr<AActor>> Found;
    for(const FOverlapResult& Overlap:Overlaps)
    {
        AActor* Target=Overlap.GetActor();
        UPrimitiveComponent* Shape=Overlap.GetComponent();
        if(!IsValid(Target)||!Shape||Target==Owner||!Target->CanBeDamaged()||AlreadyHit.Contains(Target)||Found.Contains(Target))continue;
        const auto ClosestPoint=[&](const FVector& Probe)
        {
            FVector Point;
            if(Shape->GetClosestPointOnCollision(Probe,Point)<0.f)Point=Shape->Bounds.GetBox().GetClosestPointTo(Probe);
            return Point;
        };
        FVector Point=ClosestPoint(Origin);
        // A body can straddle the side plane with its nearest point just behind it.
        if(FVector::DotProduct(Point-Origin,Forward)<0.)Point=ClosestPoint(Origin+Forward*Reach);
        if(!InNormalSlashRange(Point-Origin,Forward,Reach)||RuneSwordWorldOccludes(World,Owner,Target,Origin,Point,true,nullptr,false,true))continue;
        FHitResult Hit(Target,Shape,Point,(Origin-Point).GetSafeNormal());
        Hit.ImpactPoint=Hit.Location=Point;Hit.TraceStart=Origin;Hit.TraceEnd=Point;
        Found.Add(Target);Result.Add(Hit);
    }
    return Result;
}

TArray<FHitResult> RuneSwordCombat::Query(UWorld* World,AActor* Owner,const FRuneSwordBladeSample& From,
    const FRuneSwordBladeSample& To,float Reach,const TSet<TWeakObjectPtr<AActor>>& AlreadyHit,
    const FRuneSwordTraceSettings& Settings)
{
    TArray<FHitResult> Result;
    TSet<TWeakObjectPtr<AActor>> Found;
    FFPSAttackQuery Initial(SCENE_QUERY_STAT(RuneSwordBlade),false,Owner);
    Initial.bTraceComplex=Settings.bAreaDamage;
    if(Settings.bCleavePawns)
        for(const auto& Weak:AlreadyHit)if(auto* Actor=Weak.Get();IsCleavableBody(Actor))Initial.AddIgnoredActor(Actor);
    // Overlapping lanes cover the complete blade, including short tip/root contacts.
    const int32 Lanes=FMath::Max(1,FMath::CeilToInt(FMath::Max((From.Tip-From.Base).Length(),(To.Tip-To.Base).Length())/Settings.Radius));
    for(int32 I=0;I<=Lanes;++I)
    {
        const float U=float(I)/Lanes;
        const FVector Start=FMath::Lerp(From.Base,From.Tip,U),End=FMath::Lerp(To.Base,To.Tip,U);
        FCollisionQueryParams Q=Initial;
        for(;;)
        {
            TArray<FHitResult> Hits;
            RangedAttackQuery::SweepMulti(World,Settings.bIgnoreFriendlyUnits?Owner:nullptr,Hits,Start,End,FQuat::Identity,ECC_Visibility,FCollisionShape::MakeSphere(Settings.Radius),Q);
            bool ContinuePastBlocker=false;
            for(const auto& Hit:Hits)
            {
                AActor* Target=Hit.GetActor();
                if(!IsValid(Target) || Target==Owner)continue;
                if(Settings.bAreaDamage&&MagicOcclusion::IsOpenBarrier(Hit.GetComponent()))
                {
                    Q.AddIgnoredComponent(Hit.GetComponent());
                    ContinuePastBlocker|=Hit.bBlockingHit;
                    continue;
                }
                if(Settings.bCleavePawns && IsCleavableBody(Target))
                {
                    Q.AddIgnoredActor(Target);
                    ContinuePastBlocker|=Hit.bBlockingHit;
                }
                if(AlreadyHit.Contains(Target) || Found.Contains(Target) || !Target->CanBeDamaged())continue;
                const FVector Relative=Hit.ImpactPoint-To.Origin;
                if(!InNormalSlashRange(Relative,To.Forward,Reach))continue;
                if(Settings.ForwardCorridorRadius>0.f &&
                    FVector::VectorPlaneProject(Relative,To.Forward).SizeSquared()>FMath::Square(Settings.ForwardCorridorRadius))continue;
                if(Settings.bAreaDamage?
                    RuneSwordAreaOccludes(World,Owner,Target,To.Origin,Hit.ImpactPoint,Settings.bCleavePawns,nullptr,Settings.bIgnoreFriendlyUnits):
                    RuneSwordWorldOccludes(World,Owner,Target,To.Origin,Hit.ImpactPoint,Settings.bCleavePawns,nullptr,false,Settings.bIgnoreFriendlyUnits))continue;
                Found.Add(Target);Result.Add(Hit);
            }
            // Cleaves pass bodies; AOE also passes open rails, while solid cover stops both.
            if(!ContinuePastBlocker)break;
        }
    }
    if(!Settings.bCleavePawns && Result.Num()>1)
    {
        Result.Sort([&](const FHitResult& A,const FHitResult& B)
        {
            return FVector::DotProduct(A.ImpactPoint-To.Origin,To.Forward)<
                FVector::DotProduct(B.ImpactPoint-To.Origin,To.Forward);
        });
        Result.SetNum(1);
    }
    return Result;
}
