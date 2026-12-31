#include "M1911SplitBolt.h"
#include "../Combat/BasicScrollEffects.h"
#include "M1911SplitBoltComponent.h"
#include "M1911DeadeyeBounty.h"
#include "ColdSteelEnchantmentCombat.h"
#include "FPSBallisticsComponent.h"
#include "FPSWeaponFXComponent.h"
#include "GunsmithSystem.h"
#include "WeaponPresentationMaterials.h"
#include "WeaponStatEvaluation.h"
#include "../FPSGAMECharacter.h"
#include "../Characters/FPSModularOutfitComponent.h"
#include "../Combat/FPSAttackQuery.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Monsters/DrownedNunShield.h"
#include "../Monsters/HumanoidHitVolumeData.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Props/FPSPracticeTarget.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "../UI/ColdSteelEnhancementSystem.h"
#include "../UI/ColdSteelInventoryTypes.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Camera/CameraComponent.h"
#include "Components/PrimitiveComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "Materials/MaterialInterface.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "Rendering/SkeletalMeshRenderData.h"

namespace
{
    bool IsPointSaneNearActor(const AActor* Target, const FVector& Point)
    {
        if (!IsValid(Target) || Point.ContainsNaN())
            return false;
        FVector BoundsOrigin = FVector::ZeroVector, BoundsExtent = FVector::ZeroVector;
        Target->GetActorBounds(true, BoundsOrigin, BoundsExtent);
        const float MaxAllowed = FMath::Max(BoundsExtent.Size() * 2.5f, 450.f);
        return FVector::DistSquared(Point, Target->GetActorLocation()) <= FMath::Square(MaxAllowed);
    }

    FVector ChooseArcNormal(UWorld* World, AActor* Shooter, AActor* Target,
        const FVector& Start, const FVector& End, float ArcPeakCM)
    {
        const FVector Chord = End - Start;
        const FVector ChordDir = Chord.GetSafeNormal(SMALL_NUMBER, FVector::ForwardVector);
        FVector SideRight = FVector::CrossProduct(FVector::UpVector, ChordDir).GetSafeNormal();
        if (SideRight.IsNearlyZero())
            SideRight = FVector::RightVector;
        const FVector SideUp = FVector::CrossProduct(ChordDir, SideRight).GetSafeNormal(SMALL_NUMBER, FVector::UpVector);

        // Organic upward-diagonal arc plane (alternates left/right, biased upward to clear shoulders and read clearly in 1P).
        const float SideSign = FMath::RandBool() ? 1.f : -1.f;
        const float ElevRad = FMath::DegreesToRadians(FMath::FRandRange(24.f, 56.f));
        const FVector DirA = (SideRight * (SideSign * FMath::Cos(ElevRad)) + SideUp * FMath::Sin(ElevRad)).GetSafeNormal();
        const FVector DirB = (SideRight * (-SideSign * FMath::Cos(ElevRad)) + SideUp * FMath::Sin(ElevRad)).GetSafeNormal();

        if (!World || ArcPeakCM <= 1.f)
            return DirA;

        FFPSAttackQuery ProbeParams(SCENE_QUERY_STAT(SplitBoltArcProbe), true, Shooter);
        if (IsValid(Target))
            ProbeParams.AddIgnoredActor(Target);

        auto IsArcClear = [&](const FVector& CandidateDir) -> bool
        {
            const FVector Mid = FMath::Lerp(Start, End, 0.44f) + CandidateDir * (ArcPeakCM * 0.62f);
            FHitResult HitA, HitB;
            const bool bBlock1 = RangedAttackQuery::LineTraceSingle(World, Shooter, HitA, Start, Mid, ECC_Visibility, ProbeParams);
            if (bBlock1)
                return false;
            const bool bBlock2 = RangedAttackQuery::LineTraceSingle(World, Shooter, HitB, Mid, End, ECC_Visibility, ProbeParams);
            return !bBlock2;
        };

        if (IsArcClear(DirA))
            return DirA;
        if (IsArcClear(DirB))
            return DirB;
        if (IsArcClear(SideUp))
            return SideUp;
        // All arcs are obstructed by solid cover — keep natural DirA and let the real swept trace stop on the obstacle.
        return DirA;
    }
}

bool M1911SplitBolt::MatchesMesh(const USkeletalMesh* Mesh)
{
    if (!Mesh)
        return false;
    const FString Path = Mesh->GetPathName();
    return Path == FactoryMeshPath || Path == MeshPath
        || Path == LeftMeshPath || Path == DualRightMeshPath || Path == DualLeftMeshPath
        || Path == DualMW19RightMeshPath || Path == DualMW19LeftMeshPath;
}

bool M1911SplitBolt::Matches(const USkeletalMeshComponent* Host)
{
    return Host && MatchesMesh(Host->GetSkeletalMeshAsset());
}

bool M1911SplitBolt::InstalledOn(const USkeletalMeshComponent* Host)
{
    if (!Host || !Host->GetSkeletalMeshAsset())
        return false;
    const FString Path = Host->GetSkeletalMeshAsset()->GetPathName();
    return Path == MeshPath || Path == LeftMeshPath || Path == DualRightMeshPath || Path == DualLeftMeshPath
        || Path == DualMW19RightMeshPath || Path == DualMW19LeftMeshPath;
}

bool M1911SplitBolt::IsInstalledParts(const FString& Definition, const TMap<FString, FString>& Parts)
{
    return Definition == Weapon && Parts.FindRef(Slot) == Id;
}

bool M1911SplitBolt::InstalledOnItem(const FColdSteelItem& Item, const UGunsmithSystem* Gunsmith)
{
    return Item.Definition == Weapon && Gunsmith && Gunsmith->Installed(Item).FindRef(Slot) == Id;
}

const TCHAR* M1911SplitBolt::ResolveBodyMeshPath(const FString& Body)
{
    if (Body == Id)
        return MeshPath;
    if (Body == M1911DeadeyeBounty::Id)
        return M1911DeadeyeBounty::MeshPath;
    return FactoryMeshPath;
}

void M1911SplitBolt::Apply(USkeletalMeshComponent* Host, const FString& Body)
{
    if (!Host)
        return;

    const USkeletalMesh* Current = Host->GetSkeletalMeshAsset();
    if (!Current)
        return;

    // Only swap single-wield rigs here; Left / Dual rigs load their native mesh directly in PistolDualEquipment.
    const FString CurrentPath = Current->GetPathName();
    if (CurrentPath != FactoryMeshPath && CurrentPath != MeshPath && CurrentPath != M1911DeadeyeBounty::MeshPath)
        return;

    const TCHAR* TargetPath = ResolveBodyMeshPath(Body);
    if (CurrentPath == TargetPath)
        return;

    USkeletalMesh* Next = LoadObject<USkeletalMesh>(nullptr, TargetPath);
    if (!Next || Next->GetSkeleton() != Current->GetSkeleton())
        return;

    // Preserve ONLY 1P outfit arm overrides; clear weapon MIDs so zero materials leak across swaps.
    TMap<FName, UMaterialInterface*> PreservedArmOverrides;
    const TArray<FSkeletalMaterial>& CurrentMaterials = Current->GetMaterials();
    for (int32 M = 0; M < CurrentMaterials.Num(); ++M)
    {
        if (WeaponPresentationMaterials::IsArmSection(CurrentMaterials[M])
            && Host->OverrideMaterials.IsValidIndex(M) && Host->OverrideMaterials[M] != nullptr)
        {
            PreservedArmOverrides.Add(CurrentMaterials[M].MaterialSlotName, Host->OverrideMaterials[M]);
        }
    }

    // Preserve hidden factory magazine / grip sections per LOD by MaterialSlotName across swaps.
    TArray<TSet<FName>> HiddenSlotsByLOD;
    if (const FSkeletalMeshRenderData* CurrentRender = Current->GetResourceForRendering())
    {
        HiddenSlotsByLOD.SetNum(CurrentRender->LODRenderData.Num());
        for (int32 L = 0; L < CurrentRender->LODRenderData.Num(); ++L)
        {
            const auto& Sections = CurrentRender->LODRenderData[L].RenderSections;
            for (int32 S = 0; S < Sections.Num(); ++S)
            {
                const int32 MatIdx = Sections[S].MaterialIndex;
                if (CurrentMaterials.IsValidIndex(MatIdx) && !Host->IsMaterialSectionShown(MatIdx, L))
                {
                    if (Host->bOnlyOwnerSee && WeaponPresentationMaterials::IsArmSection(CurrentMaterials[MatIdx]))
                        continue;
                    HiddenSlotsByLOD[L].Add(CurrentMaterials[MatIdx].MaterialSlotName);
                }
            }
        }
    }

    Host->EmptyOverrideMaterials();
    Host->SetSkinnedAssetAndUpdate(Next, false);

    for (int32 L = 0; L < Next->GetLODNum(); ++L)
        Host->ShowAllMaterialSections(L);

    const TArray<FSkeletalMaterial>& NextMaterials = Next->GetMaterials();
    for (int32 M = 0; M < NextMaterials.Num(); ++M)
    {
        if (UMaterialInterface* const* SavedArm = PreservedArmOverrides.Find(NextMaterials[M].MaterialSlotName))
            Host->SetMaterial(M, *SavedArm);
    }

    if (const FSkeletalMeshRenderData* NextRender = Next->GetResourceForRendering())
    {
        for (int32 L = 0; L < NextRender->LODRenderData.Num(); ++L)
        {
            const int32 SrcLOD = FMath::Min(L, HiddenSlotsByLOD.Num() - 1);
            if (SrcLOD < 0)
                continue;
            const auto& Sections = NextRender->LODRenderData[L].RenderSections;
            for (int32 S = 0; S < Sections.Num(); ++S)
            {
                const int32 MatIdx = Sections[S].MaterialIndex;
                if (NextMaterials.IsValidIndex(MatIdx) && HiddenSlotsByLOD[SrcLOD].Contains(NextMaterials[MatIdx].MaterialSlotName))
                    Host->ShowMaterialSection(MatIdx, S, false, L);
            }
        }
    }

    if (Host->bOnlyOwnerSee)
    {
        if (AActor* Owner = Host->GetOwner())
        {
            if (auto* Outfit = Owner->FindComponentByClass<UFPSModularOutfitComponent>())
                Outfit->RefreshSources(true);
        }
    }
}

void M1911SplitBolt::ShowFactoryGrip(USkeletalMeshComponent* Host, bool bVisible)
{
    if (!Host)
        return;
    const auto* Asset = Host->GetSkeletalMeshAsset();
    const auto* Render = Asset ? Asset->GetResourceForRendering() : nullptr;
    if (!Render)
        return;
    const FName TargetSlot(GripSlotName);
    const FName GlassSlot(WitnessGlassSlotName);
    for (int32 L = 0; L < Render->LODRenderData.Num(); ++L)
    {
        const auto& Sections = Render->LODRenderData[L].RenderSections;
        for (int32 S = 0; S < Sections.Num(); ++S)
        {
            const int32 M = Sections[S].MaterialIndex;
            if (Asset->GetMaterials().IsValidIndex(M)
                && (Asset->GetMaterials()[M].MaterialSlotName == TargetSlot
                    || Asset->GetMaterials()[M].MaterialSlotName == GlassSlot))
                Host->ShowMaterialSection(M, S, bVisible, L);
        }
    }
}

bool M1911SplitBolt::IsHomingTargetAlive(AActor* Target, AActor* Shooter)
{
    if (!IsValid(Target) || Target == Shooter || Target->IsActorBeingDestroyed() || !Target->CanBeDamaged())
        return false;
    if (UFPSBallisticsComponent::IsShatterEnemy(Target, Shooter))
        return true;
    return Target->IsA<AFPSPracticeTarget>();
}

FVector M1911SplitBolt::ResolveWeakpointWorldLocation(AActor* Target, const FVector& FromLocation)
{
    if (!IsValid(Target))
        return FVector::ZeroVector;

    // 1. Practice target bullseye (exact geometric bullseye center).
    if (const auto* Practice = Cast<AFPSPracticeTarget>(Target))
        return Practice->GetBullseyeWorldLocation();

    // 2. Boss/Lord dedicated weakpoint collider spheres/capsules (SymbioticHeart, GantryWinch, CrystalConstruct, PriestessGuard).
    {
        TInlineComponentArray<UPrimitiveComponent*> Primitives(Target);
        for (const UPrimitiveComponent* Prim : Primitives)
        {
            if (!IsValid(Prim) || !Prim->IsCollisionEnabled())
                continue;
            const FName Name = Prim->GetFName();
            if (Name == TEXT("CoreWeakpointSphere") || Name == TEXT("HeartWeakpointSphere") || Name == TEXT("HelmetQuery"))
            {
                const FVector Loc = Prim->GetComponentLocation();
                if (IsPointSaneNearActor(Target, Loc))
                    return Loc;
            }
        }
    }

    // 3. Skeletal mesh weakpoint resolution (fitted UHumanoidHitVolumeData skull centroid -> boss bones -> head bone).
    const USkeletalMeshComponent* Mesh = nullptr;
    if (const auto* AsChar = Cast<ACharacter>(Target))
        Mesh = AsChar->GetMesh();
    if (!Mesh)
        Mesh = Target->FindComponentByClass<USkeletalMeshComponent>();

    if (IsValid(Mesh) && Mesh->GetSkeletalMeshAsset() && Mesh->GetNumComponentSpaceTransforms() > 0)
    {
        // 3a. Fitted humanoid anatomical head hull center (avoids hats/collars/helmets that aren't critical).
        if (UPhysicsAsset* Phys = Mesh->GetPhysicsAsset())
        {
            if (const auto* HitData = Cast<UHumanoidHitVolumeData>(Phys->GetAssetUserDataOfClass(UHumanoidHitVolumeData::StaticClass())))
            {
                if (!HitData->HeadBone.IsNone() && !HitData->HeadHulls.IsEmpty()
                    && Mesh->GetBoneIndex(HitData->HeadBone) != INDEX_NONE)
                {
                    const FTransform HeadXf = Mesh->GetSocketTransform(HitData->HeadBone);
                    const FVector Center = HeadXf.TransformPosition(HitData->HeadHulls[0].Bounds.GetCenter());
                    if (IsPointSaneNearActor(Target, Center))
                        return Center;
                }
            }
        }

        // 3b. Custom boss/elite weakpoint bones (checked before generic head so core-weakpoint bosses aim at their true core).
        static const FName BossWeakpointBones[] = {
            TEXT("heart_core"),
            TEXT("winch_core"),
            TEXT("chasm_core"),
            TEXT("eyeball_core"),
            TEXT("eye_ball"),
            TEXT("eye_socket"),
            TEXT("eye_crown"),
            TEXT("throat_core"),
            TEXT("HQ_CoreSwing"),
            TEXT("Stem_Upper"),
            TEXT("Stem_Lower"),
            TEXT("maw"),
            TEXT("chest_medallion_01"),
            TEXT("chest_medallion_02"),
        };
        for (const FName Bone : BossWeakpointBones)
        {
            if (Mesh->GetBoneIndex(Bone) != INDEX_NONE)
            {
                const FVector Loc = Mesh->GetSocketLocation(Bone);
                if (IsPointSaneNearActor(Target, Loc))
                    return Loc;
            }
        }

        // 3c. Standard head / cranium bones with skull-center adjustment.
        static const FName HeadBones[] = {
            TEXT("head"),
            TEXT("Head"),
            TEXT("cranium"),
            TEXT("head_01"),
            TEXT("Head_01"),
            TEXT("Bip01-Head"),
            TEXT("mixamorig:Head"),
            TEXT("Neck_Head"),
        };
        static const FName HeadTipBones[] = {
            TEXT("head_end"),
            TEXT("Head_End"),
            TEXT("HeadTop_End"),
            TEXT("headfront"),
        };
        auto RefineHeadLocation = [&](const FName HeadBone) -> FVector
        {
            const FVector BaseLoc = Mesh->GetSocketLocation(HeadBone);
            for (const FName Tip : HeadTipBones)
            {
                if (Mesh->GetBoneIndex(Tip) != INDEX_NONE)
                {
                    const FVector TipLoc = Mesh->GetSocketLocation(Tip);
                    if (FVector::DistSquared(BaseLoc, TipLoc) > 4.f && FVector::DistSquared(BaseLoc, TipLoc) < 3600.f)
                        return FMath::Lerp(BaseLoc, TipLoc, 0.42f);
                }
            }
            return BaseLoc + FVector(0.f, 0.f, 7.f);
        };

        for (const FName Bone : HeadBones)
        {
            if (Mesh->GetBoneIndex(Bone) != INDEX_NONE)
            {
                const FVector Loc = RefineHeadLocation(Bone);
                if (IsPointSaneNearActor(Target, Loc))
                    return Loc;
            }
        }

        // 3d. Fallback scan for any bone containing "head" or "cranium".
        const int32 NumBones = Mesh->GetNumBones();
        for (int32 B = 0; B < NumBones; ++B)
        {
            const FName BoneName = Mesh->GetBoneName(B);
            const FString Str = BoneName.ToString();
            if (Str.Contains(TEXT("head"), ESearchCase::IgnoreCase) || Str.Contains(TEXT("cranium"), ESearchCase::IgnoreCase))
            {
                const FVector Loc = RefineHeadLocation(BoneName);
                if (IsPointSaneNearActor(Target, Loc))
                    return Loc;
            }
        }
    }

    // 4. Obelisk floating crystal or generic upper-bounds fallback.
    {
        TInlineComponentArray<USceneComponent*> Scenes(Target);
        for (const USceneComponent* Scene : Scenes)
        {
            if (IsValid(Scene) && Scene->GetFName() == TEXT("Crystal"))
            {
                const FVector Loc = Scene->GetComponentLocation();
                if (IsPointSaneNearActor(Target, Loc))
                    return Loc;
            }
        }
    }

    FVector BoundsOrigin = FVector::ZeroVector, BoundsExtent = FVector::ZeroVector;
    Target->GetActorBounds(true, BoundsOrigin, BoundsExtent);
    return BoundsOrigin + FVector(0.f, 0.f, BoundsExtent.Z * 0.55f);
}

AActor* M1911SplitBolt::AcquireNearestWeakpointTarget(UWorld* World, AActor* Shooter,
    const FVector& Eye, const FVector& AimDir, float MaxRangeCM,
    const FHitResult* AimHit, FVector& OutWeakpoint, float MinCosAngle)
{
    OutWeakpoint = FVector::ZeroVector;
    if (!World || !IsValid(Shooter))
        return nullptr;

    const FVector SafeAim = AimDir.GetSafeNormal();
    if (SafeAim.IsNearlyZero())
        return nullptr;

    const float MaxDistSq = FMath::Square(FMath::Max(MaxRangeCM, 200.f));
    const bool bHasAimHit = AimHit && AimHit->bBlockingHit;
    const AActor* DirectAimActor = bHasAimHit ? AimHit->GetActor() : nullptr;
    const FVector AimImpactPoint = bHasAimHit ? FVector(AimHit->ImpactPoint) : (Eye + SafeAim * FMath::Min(MaxRangeCM, 3500.f));

    AActor* BestActor = nullptr;
    FVector BestWeakpoint = FVector::ZeroVector;
    float BestScore = TNumericLimits<float>::Max();

    auto ConsiderActor = [&](AActor* Candidate)
    {
        if (!IsHomingTargetAlive(Candidate, Shooter))
            return;

        const FVector Weakpoint = ResolveWeakpointWorldLocation(Candidate, Eye);
        const FVector ToW = Weakpoint - Eye;
        const float DistSq = ToW.SizeSquared();
        if (DistSq < 400.f || DistSq > MaxDistSq)
            return;

        const float Dist = FMath::Sqrt(DistSq);
        const FVector DirToW = ToW / Dist;
        const float CosAngle = FVector::DotProduct(DirToW, SafeAim);
        if (CosAngle < MinCosAngle)
            return;

        const float RayProj = FMath::Max(0.f, FVector::DotProduct(ToW, SafeAim));
        const FVector ClosestOnRay = Eye + SafeAim * RayProj;
        const float PerpDist = FVector::Dist(Weakpoint, ClosestOnRay);
        const float AngleRad = FMath::Acos(FMath::Clamp(CosAngle, -1.f, 1.f));

        float Score = 0.f;
        if (DirectAimActor && Candidate == DirectAimActor)
        {
            Score = PerpDist * 0.25f;
        }
        else if (bHasAimHit)
        {
            const float DistToAimPt = FVector::Dist(Weakpoint, AimImpactPoint);
            Score = PerpDist + 0.35f * DistToAimPt + AngleRad * 450.f;
        }
        else
        {
            Score = AngleRad * 1800.f + PerpDist * 0.65f + 0.08f * Dist;
        }

        // Soft tie-breaker for targets with unobstructed LOS (never excludes targets behind cover).
        if (Score < BestScore * 1.25f)
        {
            FFPSAttackQuery LosParams(SCENE_QUERY_STAT(SplitBoltLOS), true, Shooter);
            LosParams.AddIgnoredActor(Candidate);
            FHitResult LosHit;
            if (!RangedAttackQuery::LineTraceSingle(World, Shooter, LosHit, Eye, Weakpoint, ECC_Visibility, LosParams))
                Score *= 0.88f;
        }

        if (Score < BestScore)
        {
            BestScore = Score;
            BestActor = Candidate;
            BestWeakpoint = Weakpoint;
        }
    };

    for (TActorIterator<APawn> It(World); It; ++It)
        ConsiderActor(*It);
    for (TActorIterator<AFPSPracticeTarget> It(World); It; ++It)
        ConsiderActor(*It);

    if (BestActor)
        OutWeakpoint = BestWeakpoint;
    return BestActor;
}

bool M1911SplitBolt::TryTriggerHomingRoundOnShot(AFPSGAMECharacter* Shooter, UFPSBallisticsComponent* TargetBallistics,
    const FColdSteelItem* ShotItem, const FVector& MuzzleOrigin, const FVector& EyeOrigin,
    const FVector& AimDirection, float ShotDamage, float RangeCM, float EffectiveRangeCM,
    UFPSWeaponFXComponent* FX, USoundBase* HeadshotSound, bool bConverged,
    uint32 FireSequence, int32 FiredRounds, int32 BonusPiercing,
    const FColdSteelSkillShot& BaseShot, const FColdSteelShotEffects& BaseEffects,
    bool bForceTrigger, const FVector* FallbackAimPoint)
{
    if (!IsValid(Shooter) || !Shooter->HasAuthority() || !TargetBallistics || !ShotItem || !Shooter->GetWorld())
        return false;

    UWorld* World = Shooter->GetWorld();
    const UGameInstance* GI = Shooter->GetGameInstance();
    const UGunsmithSystem* Gunsmith = GI ? GI->GetSubsystem<UGunsmithSystem>() : nullptr;
    if (!InstalledOnItem(*ShotItem, Gunsmith))
        return false;

    const FVector SafeAimDir = AimDirection.GetSafeNormal();
    if (SafeAimDir.IsNearlyZero() || ShotDamage <= UE_KINDA_SMALL_NUMBER)
        return false;

    if (!bForceTrigger && FMath::FRand() >= HomingProcChance)
        return false;

    const float SearchRangeCM = FMath::Max(RangeCM, HomingMinRangeCM);

    // Ensure muzzle launch point is unobstructed from eye so the homing round never spawns behind a wall.
    FFPSAttackQuery QueryParams(SCENE_QUERY_STAT(SplitBoltLaunch), true, Shooter);
    FHitResult MuzzleCheck;
    FVector LaunchStart = MuzzleOrigin;
    if (DNWard::Trace(World, Shooter, MuzzleCheck, EyeOrigin, MuzzleOrigin, ECC_Visibility, QueryParams))
        LaunchStart = EyeOrigin + SafeAimDir * 14.f;

    // Compute crosshair aim contact to rank monsters closest to where the player is aiming.
    FHitResult AimHit;
    const bool bAimHit = RangedAttackQuery::LineTraceSingle(
        World, Shooter, AimHit, EyeOrigin, EyeOrigin + SafeAimDir * SearchRangeCM, ECC_Visibility, QueryParams);
    const FVector AimFallbackPoint = bAimHit
        ? FVector(AimHit.ImpactPoint)
        : ((FallbackAimPoint && !FallbackAimPoint->IsNearlyZero())
            ? *FallbackAimPoint
            : (EyeOrigin + SafeAimDir * FMath::Min(SearchRangeCM, 4500.f)));

    FVector TargetWeakpoint = FVector::ZeroVector;
    AActor* LockedTarget = AcquireNearestWeakpointTarget(
        World, Shooter, EyeOrigin, SafeAimDir, SearchRangeCM, bAimHit ? &AimHit : nullptr, TargetWeakpoint);

    const FVector FinalDest = LockedTarget ? TargetWeakpoint : AimFallbackPoint;
    const FVector Chord = FinalDest - LaunchStart;
    const float ChordDistCM = FMath::Max(Chord.Size(), 60.f);
    const FVector ChordDir = Chord.GetSafeNormal(SMALL_NUMBER, SafeAimDir);

    const float ArcPeakCM = LockedTarget
        ? FMath::Clamp(ChordDistCM * 0.22f, 22.f, 250.f)
        : FMath::Clamp(ChordDistCM * 0.08f, 10.f, 75.f);
    const FVector ArcNormal = ChooseArcNormal(World, Shooter, LockedTarget, LaunchStart, FinalDest, ArcPeakCM);

    // Launch tangent aligned along the initial quadratic Bezier tangent (clamped within 34 deg of ChordDir).
    const FVector ControlPt = FMath::Lerp(LaunchStart, FinalDest, 0.44f) + ArcNormal * ArcPeakCM;
    FVector LaunchDir = (ControlPt - LaunchStart).GetSafeNormal(SMALL_NUMBER, ChordDir);
    const float MaxLaunchAngleRad = FMath::DegreesToRadians(34.f);
    const float CosLaunch = FMath::Clamp(FVector::DotProduct(ChordDir, LaunchDir), -1.f, 1.f);
    if (FMath::Acos(CosLaunch) > MaxLaunchAngleRad)
    {
        const FVector Ortho = (LaunchDir - ChordDir * CosLaunch).GetSafeNormal();
        if (!Ortho.IsNearlyZero())
            LaunchDir = (ChordDir * FMath::Cos(MaxLaunchAngleRad) + Ortho * FMath::Sin(MaxLaunchAngleRad)).GetSafeNormal();
    }

    // Inherit EVERY attack effect as a genuine normal fired shot (bRicochet stays false!),
    // while flagging bSplitBoltHomingRound=true to strictly prevent recursive self-proccing on hit.
    FColdSteelSkillShot HomingShot = BaseShot;
    HomingShot.bRicochet = false;
    HomingShot.bSplitBoltHomingRound = true;
    HomingShot.bWeakpointCritOnly = true;
    HomingShot.CriticalRoll = FMath::FRand();

    UM1911SplitBoltComponent* Relay = Shooter->FindComponentByClass<UM1911SplitBoltComponent>();
    const int32 TrailId = Relay ? Relay->AllocateTrailId() : FMath::RandHelper(INT32_MAX - 1) + 1;

    FSplitBoltHomingState HomingState;
    HomingState.bEnabled = true;
    HomingState.TrailId = TrailId;
    HomingState.TrailSource = Relay;
    HomingState.Target = LockedTarget;
    HomingState.LaunchMuzzle = LaunchStart;
    HomingState.LastWeakpoint = FinalDest;
    HomingState.ArcNormal = ArcNormal;
    HomingState.ArcPeakCM = ArcPeakCM;
    HomingState.EstChordDistCM = ChordDistCM;
    HomingState.MinDistToTargetCM = ChordDistCM;
    HomingState.RecordedPath.Reserve(32);
    HomingState.RecordedPath.Add(LaunchStart);

    // Give generous arc-length travel budget so curving never expires short of a valid target.
    const float FlightRangeCM = FMath::Max(SearchRangeCM * 1.45f, ChordDistCM * 1.70f + 900.f);
    const float FlightSpeedCM = HomingFlightSpeedCM;

    if (Relay)
        Relay->NotifyLaunchAuthority(TrailId, LaunchStart, LaunchDir);

    TargetBallistics->Launch(
        LaunchStart,
        LaunchDir,
        FlightSpeedCM,
        FlightRangeCM,
        ShotDamage,
        FX,
        HeadshotSound,
        EffectiveRangeCM,
        ShotItem,
        bConverged,
        false,
        FireSequence,
        FMath::Max(1, FiredRounds),
        BonusPiercing,
        1.f,
        false, // Standard orange tracer suppressed; Split-Bolt blue curved ribbon renders this round.
        &HomingShot,
        &BaseEffects,
        nullptr,
        &HomingState);

    return true;
}

bool M1911SplitBolt::TryTriggerHomingRoundOnHit(AFPSGAMECharacter* Shooter, UColdSteelStatusModel* Model,
    const FHitResult& Hit, const FColdSteelSkillShot& TriggerShot)
{
    if (!IsValid(Shooter) || !Shooter->HasAuthority() || !Model || !Shooter->GetWorld())
        return false;
    if (TriggerShot.bSplitBoltHomingRound || TriggerShot.bRicochet || TriggerShot.bMelee
        || TriggerShot.bMeleeStrike || TriggerShot.AttackMeta != 0)
        return false;
    if (TriggerShot.ItemDefinition != Weapon || TriggerShot.ItemInstance.IsEmpty())
        return false;

    const UGameInstance* GI = Shooter->GetGameInstance();
    const UGunsmithSystem* Gunsmith = GI ? GI->GetSubsystem<UGunsmithSystem>() : nullptr;
    const FColdSteelItem* ShotItem = Model->FindItem(TriggerShot.ItemInstance);
    if (!ShotItem || !InstalledOnItem(*ShotItem, Gunsmith))
        return false;

    // One proc roll per fired round: piercing through multiple monsters rolls only once on the first valid hit.
    if (UM1911SplitBoltComponent* Relay = Shooter->FindComponentByClass<UM1911SplitBoltComponent>())
    {
        if (!Relay->TryClaimOnHitRollAuthority(TriggerShot.ItemInstance, TriggerShot.FireSequence))
            return false;
    }

    if (FMath::FRand() >= HomingProcChance)
        return false;

    const auto Parts = Gunsmith->Installed(*ShotItem);
    const FColdSteelItem* Offhand = Model->Equipped(Model->ActiveOffhandSlot());
    const bool bLeftHand = Offhand && Offhand->InstanceId == ShotItem->InstanceId;
    const bool bIndependent = bLeftHand || (Offhand && ColdSteelInventory::IsDualPistol(*Offhand));
    FGunsmithStats Stats = bIndependent
        ? Gunsmith->Calculate(ShotItem->Definition, Parts, true)
        : Gunsmith->CalculateItem(*ShotItem, Parts);
    if (bIndependent) Stats.Range *= ColdSteelBasicScrolls::RangeMultiplier(*ShotItem);

    const auto* Enhancement = GI ? GI->GetSubsystem<UColdSteelEnhancementSystem>() : nullptr;
    const auto ConvergenceParams = ColdSteelCombat::Convergence(Enhancement, ShotItem);
    const int32 ClampedRounds = FMath::Max(1, TriggerShot.FiredRounds);
    const double ConvergenceScale = (ConvergenceParams.Enabled && ClampedRounds > 1)
        ? ColdSteelCombat::ConvergenceShotScale(ConvergenceParams, ClampedRounds)
        : 1.0;

    const FWeaponDamageParts BaseParts = ColdSteelWeaponStats::DamageParts(*ShotItem, Model, Stats);
    const double AmmoMul = Model->AmmoDamageMultiplier(*ShotItem);
    const float ShotDamage = static_cast<float>(BaseParts.Total() * AmmoMul * ConvergenceScale);
    if (ShotDamage <= UE_KINDA_SMALL_NUMBER)
        return false;

    FVector Eye = FVector::ZeroVector;
    FVector AimDir = FVector::ZeroVector;
    FVector Muzzle = FVector::ZeroVector;
    UFPSBallisticsComponent* TargetBallistics = nullptr;
    UFPSWeaponFXComponent* FX = nullptr;
    USoundBase* HeadshotSound = nullptr;

    if (Shooter->IsLocallyControlled())
    {
        Eye = Shooter->FirstPersonCamera
            ? Shooter->FirstPersonCamera->GetComponentLocation()
            : Shooter->GetPawnViewLocation();
        AimDir = Shooter->FirstPersonCamera
            ? Shooter->FirstPersonCamera->GetForwardVector()
            : Shooter->GetBaseAimRotation().Vector().GetSafeNormal();
        FX = TriggerShot.BulletFX.IsValid()
            ? TriggerShot.BulletFX.Get()
            : Shooter->FindComponentByClass<UFPSWeaponFXComponent>();
        TargetBallistics = TriggerShot.BulletSource.IsValid()
            ? TriggerShot.BulletSource.Get()
            : Shooter->FindComponentByClass<UFPSBallisticsComponent>();
        Muzzle = Eye + AimDir * 40.f;
        if (FX)
        {
            const FTransform MuzzleXf = FX->ShotTransform();
            if (!MuzzleXf.GetLocation().IsNearlyZero())
                Muzzle = MuzzleXf.GetLocation() + MuzzleXf.GetRotation().GetAxisX() * 2.f;
        }
        // Reuse the cue bound by Launch on the firing hand's component.
        HeadshotSound = TargetBallistics ? TargetBallistics->GetBoundHeadshotSound() : nullptr;
    }
    else
    {
        Eye = Shooter->GetPawnViewLocation();
        const FRotator AimRot = Shooter->GetBaseAimRotation();
        AimDir = AimRot.Vector().GetSafeNormal();
        const FRotationMatrix AimBasis(AimRot);
        const FVector Right = AimBasis.GetUnitAxis(EAxis::Y);
        const FVector Up = AimBasis.GetUnitAxis(EAxis::Z);
        const float HandSign = bLeftHand ? -1.f : 1.f;
        Muzzle = Eye + AimDir * 40.f + Right * (11.f * HandSign) - Up * 6.f;
        TargetBallistics = Shooter->FindComponentByClass<UFPSBallisticsComponent>();
        FX = Shooter->FindComponentByClass<UFPSWeaponFXComponent>();
        HeadshotSound = nullptr;
    }

    if (!TargetBallistics || AimDir.IsNearlyZero())
        return false;

    FColdSteelSkillShot BaseShot = TriggerShot;
    BaseShot.FiredRounds = ClampedRounds;
    BaseShot.DamagePanel = BaseParts.Scaled(AmmoMul * ConvergenceScale);
    BaseShot.bSplitBoltHomingRound = true;
    BaseShot.bRicochet = false;

    const FColdSteelShotEffects BaseEffects = ColdSteelCombat::Snapshot(Shooter, ShotItem);
    const float EffectiveRangeCM = ColdSteelWeaponStats::Flight(Stats, Model->AmmoRangeMultiplier(*ShotItem), 100000.f).EffectiveRangeCM;
    const float RangeCM = FMath::Max(Shooter->TraceDistance, FMath::Max(EffectiveRangeCM * 2.5f, HomingMinRangeCM));
    const FVector HitFallback = !Hit.ImpactPoint.IsNearlyZero() ? FVector(Hit.ImpactPoint) : FVector::ZeroVector;

    return TryTriggerHomingRoundOnShot(
        Shooter,
        TargetBallistics,
        ShotItem,
        Muzzle,
        Eye,
        AimDir,
        ShotDamage,
        RangeCM,
        EffectiveRangeCM,
        FX,
        HeadshotSound,
        ConvergenceParams.Enabled && ClampedRounds > 1,
        TriggerShot.FireSequence,
        ClampedRounds,
        0,
        BaseShot,
        BaseEffects,
        true,
        HitFallback.IsNearlyZero() ? nullptr : &HitFallback);
}
