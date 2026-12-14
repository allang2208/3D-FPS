#include "M4FrostArcane.h"
#include "M4EnergyAccelerator.h"
#include "M4FrostIceShardProjectile.h"
#include "GunsmithSystem.h"
#include "WeaponPresentationMaterials.h"
#include "../Characters/FPSModularOutfitComponent.h"
#include "../FPSGAMECharacter.h"
#include "../Combat/FPSAttackQuery.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "../UI/ColdSteelInventoryTypes.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "Materials/MaterialInterface.h"
#include "Rendering/SkeletalMeshRenderData.h"

bool M4FrostArcane::MatchesMesh(const USkeletalMesh* Mesh)
{
    if (!Mesh)
        return false;
    const FString Path = Mesh->GetPathName();
    return Path == FactoryMeshPath || Path == MeshPath || Path == M4EnergyAccelerator::MeshPath;
}

bool M4FrostArcane::Matches(const USkeletalMeshComponent* Host)
{
    return Host && MatchesMesh(Host->GetSkeletalMeshAsset());
}

bool M4FrostArcane::InstalledOn(const USkeletalMeshComponent* Host)
{
    return Host && Host->GetSkeletalMeshAsset() && Host->GetSkeletalMeshAsset()->GetPathName() == MeshPath;
}

bool M4FrostArcane::InstalledOnItem(const FColdSteelItem& Item, const UGunsmithSystem* Gunsmith)
{
    return Item.Definition == Weapon && Gunsmith && Gunsmith->Installed(Item).FindRef(Slot) == Id;
}

const TCHAR* M4FrostArcane::ResolveBodyMeshPath(const FString& Body)
{
    if (Body == Id)
        return MeshPath;
    if (Body == M4EnergyAccelerator::Id)
        return M4EnergyAccelerator::MeshPath;
    return FactoryMeshPath;
}

void M4FrostArcane::Apply(USkeletalMeshComponent* Host, const FString& Body)
{
    if (!Host || !Matches(Host))
        return;

    const USkeletalMesh* Current = Host->GetSkeletalMeshAsset();
    if (!Current)
        return;

    const TCHAR* TargetPath = ResolveBodyMeshPath(Body);
    if (Current->GetPathName() == TargetPath)
        return;

    USkeletalMesh* Next = LoadObject<USkeletalMesh>(nullptr, TargetPath);
    if (!Next || Next->GetSkeleton() != Current->GetSkeleton())
        return;

    // Preserve ONLY 1P outfit arm overrides (slots 6/7); clear all weapon MIDs so Frost Arcane
    // dynamic instances never bleed onto Factory M4 across 1P, Gunsmith, 3P, pickups, or icons.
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

    // Preserve hidden material sections per LOD by MaterialSlotName (robust across 8-slot <-> 10-slot swaps).
    // On 1P owner viewmodels, never carry over arm-section hides: UFPSModularOutfitComponent owns arm coverage
    // and would otherwise record an empty PreviouslyVisible set or leave bare hands permanently hidden on unequip.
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
        if (AActor* Owner = Host->GetOwner())
            if (auto* Outfit = Owner->FindComponentByClass<UFPSModularOutfitComponent>())
                Outfit->RefreshSources(true);
}

bool M4FrostArcane::TryTriggerIceShardOnShot(AFPSGAMECharacter* Shooter, const FColdSteelItem* ShotItem,
    const FVector& MuzzleOrigin, const FVector& ShotDirection,
    const FColdSteelSkillShot& BaseShot, const UColdSteelStatusModel* ExplicitProfile, bool bForceTrigger)
{
    if (!Shooter || !Shooter->HasAuthority() || !ShotItem || !Shooter->GetWorld())
        return false;

    const UGameInstance* GI = Shooter->GetGameInstance();
    const UGunsmithSystem* Gunsmith = GI ? GI->GetSubsystem<UGunsmithSystem>() : nullptr;
    if (!InstalledOnItem(*ShotItem, Gunsmith))
        return false;

    const FVector SafeDir = ShotDirection.GetSafeNormal();
    if (SafeDir.IsNearlyZero())
        return false;

    if (!bForceTrigger && FMath::FRand() >= IceShardProcChance)
        return false;

    const UColdSteelStatusModel* Profile = ExplicitProfile
        ? ExplicitProfile
        : (GI ? GI->GetSubsystem<UColdSteelStatusModel>() : nullptr);
    const double AmmoMul = Profile ? Profile->AmmoDamageMultiplier(*ShotItem) : 1.;

    // 300% of M4A1 physical damage only (base + added physical, scaled by active ammo multiplier;
    // excludes magic affixes and Convergence magazine-dump multiplier).
    FWeaponDamageParts PhysicalPanel;
    PhysicalPanel.BasePhysical = FMath::Max(0., BaseShot.DamagePanel.BasePhysical) * IceShardPhysicalDamageMultiplier * AmmoMul;
    PhysicalPanel.AddedPhysical = FMath::Max(0., BaseShot.DamagePanel.AddedPhysical) * IceShardPhysicalDamageMultiplier * AmmoMul;
    const float ShardDamage = static_cast<float>(PhysicalPanel.Total());
    if (ShardDamage <= UE_KINDA_SMALL_NUMBER)
        return false;

    FColdSteelSkillShot ShardShot = BaseShot;
    ShardShot.DamagePanel = PhysicalPanel;
    ShardShot.CriticalRoll = FMath::FRand();

    FActorSpawnParameters SpawnParams;
    SpawnParams.Owner = Shooter;
    SpawnParams.Instigator = Shooter;
    SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

    AM4FrostIceShardProjectile* Shard = Shooter->GetWorld()->SpawnActor<AM4FrostIceShardProjectile>(
        AM4FrostIceShardProjectile::StaticClass(), MuzzleOrigin, SafeDir.Rotation(), SpawnParams);
    if (!Shard)
        return false;

    Shard->Launch(MuzzleOrigin, SafeDir, IceShardSpeedCM, IceShardRangeCM, ShardDamage, ShardShot);
    return true;
}

bool M4FrostArcane::TryTriggerIceShardFromServerLaunch(AFPSGAMECharacter* Shooter,
    UColdSteelStatusModel* ShadowProfile, const FColdSteelItem& ShotItem)
{
    if (!Shooter || !Shooter->HasAuthority() || !Shooter->GetWorld())
        return false;

    const UGameInstance* GI = Shooter->GetGameInstance();
    const UGunsmithSystem* Gunsmith = GI ? GI->GetSubsystem<UGunsmithSystem>() : nullptr;
    if (!InstalledOnItem(ShotItem, Gunsmith))
        return false;

    if (FMath::FRand() >= IceShardProcChance)
        return false;

    const FVector Eye = Shooter->GetPawnViewLocation();
    const FRotator AimRot = Shooter->GetBaseAimRotation();
    const FVector AimDir = AimRot.Vector().GetSafeNormal();
    if (AimDir.IsNearlyZero())
        return false;

    const FRotationMatrix AimBasis(AimRot);
    const FVector Right = AimBasis.GetUnitAxis(EAxis::Y);
    const FVector Up = AimBasis.GetUnitAxis(EAxis::Z);
    const float TraceDist = FMath::Max(Shooter->TraceDistance, IceShardRangeCM);

    FFPSAttackQuery Params(SCENE_QUERY_STAT(M4FrostServerIceShard), true, Shooter);
    FHitResult AimHit;
    const bool bAimHit = RangedAttackQuery::LineTraceSingle(
        Shooter->GetWorld(), Shooter, AimHit, Eye, Eye + AimDir * TraceDist, ECC_Visibility, Params);
    const FVector AimTarget = bAimHit ? AimHit.ImpactPoint : (Eye + AimDir * TraceDist);

    // Derive server-authoritative barrel muzzle approximation without trusting client coordinates
    // and ensure Eye -> Muzzle is unobstructed so the shard never spawns behind a wall.
    FVector SpawnOrigin = Eye + AimDir * 44.f + Right * 9.f - Up * 7.f;
    FHitResult BlockHit;
    if (RangedAttackQuery::LineTraceSingle(Shooter->GetWorld(), Shooter, BlockHit, Eye, SpawnOrigin, ECC_Visibility, Params))
        SpawnOrigin = Eye + AimDir * 12.f;

    FVector FlightDir = (AimTarget - SpawnOrigin).GetSafeNormal();
    if (FlightDir.IsNearlyZero() || FVector::DotProduct(FlightDir, AimDir) < 0.25f)
        FlightDir = AimDir;

    const FColdSteelSkillShot BaseShot = ColdSteelSkills::Snapshot(Shooter, &ShotItem, true);
    return TryTriggerIceShardOnShot(Shooter, &ShotItem, SpawnOrigin, FlightDir, BaseShot, ShadowProfile, true);
}
