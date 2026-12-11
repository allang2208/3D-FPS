#pragma once

#include "CoreMinimal.h"
#include "BlueCrystalResearcher.h"
#include "FreshlyCorruptedResearcher.generated.h"

/**
 * Elite Monster: Freshly Corrupted Researcher (刚被侵蚀的研究员, Lv6 Elite Caster)
 *
 * - Spawned when the Quarry Cavern random event 「迷路的研究员 (lostResearcher)」 fails either
 *   Spirit soothe or Strength strike (also spawnable directly via F6 Developer Panel or console).
 * - Visual identity: preserves the intact Mountain Observatory Female Researcher outfit body
 *   (`M_Obs_AssistantFemale_Outfit`) while her human head violently erupts into `BlueCrystalResearcher`'s
 *   sculpted midnight-sapphire crystal monolith & 4 shatterable crown spires (`CrystalHead_{Core,SpireL,SpireR,CrownB}`).
 * - Combat kit: inherits 100% of `ABlueCrystalResearcher`'s bare-handed crystal symbiont attack & casting kit
 *   (NeedleVolley 3-shot volley, VeinErupt 4-spire cascade, ResonancePulse 360-deg anti-melee burst)
 *   plus retargeted 60fps animations on her exact female skeleton proportions and hybrid soft-body + 4-crystal-head death ragdoll.
 * - Dedicated-server safe: skips all head-eruption VFX/particles/audio/MID work on NM_DedicatedServer.
 */
UCLASS(Blueprintable)
class FPSGAME_API AFreshlyCorruptedResearcher : public ABlueCrystalResearcher
{
	GENERATED_BODY()

public:
	AFreshlyCorruptedResearcher(const FObjectInitializer& ObjectInitializer = FObjectInitializer::Get());

	virtual void BeginPlay() override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals = true);

	/** Authority: triggers the dramatic head-crystal explosion VFX/audio & locks immediate aggro onto TargetPawn. */
	void TriggerHeadEruptionTransform(APawn* TargetPawn);

	/** Editor authoring: builds 25-body Hybrid PhysicsAsset (21 female soft-body humanoid + 20 soft joints + 4 rigid head-crystal hulls). */
	UFUNCTION(BlueprintCallable, Category = "FreshlyCorruptedResearcher|Authoring")
	static bool PrepareFreshResearcherPhysics(USkeletalMesh* InMesh, bool bApply = true);

protected:
	virtual const TCHAR* GetResearcherMeshAssetPath() const override;
	virtual const TCHAR* GetResearcherIdleAnimPath() const override;
	virtual const TCHAR* GetResearcherWalkAnimPath() const override;
	virtual const TCHAR* GetResearcherNeedleAnimPath() const override;
	virtual const TCHAR* GetResearcherVeinAnimPath() const override;
	virtual const TCHAR* GetResearcherPulseAnimPath() const override;
	virtual const TCHAR* GetResearcherHitAnimPath() const override;
	virtual const TCHAR* GetResearcherStaggerAnimPath() const override;
	virtual const TCHAR* GetResearcherDeathAnimPath() const override;
	virtual bool IsBodyRigidCrystalBone(FName BoneName) const override;
	virtual bool HasLeftCrystalHandVFX() const override { return false; }

private:
	UFUNCTION()
	void OnRep_HeadEruptionTriggered();

	UFUNCTION(NetMulticast, Unreliable)
	void MulticastHeadCrystalExplosionFX(FVector_NetQuantize HeadWorldPos);

	void PresentHeadCrystalExplosionLocal(const FVector& HeadWorldPos);

	UPROPERTY(ReplicatedUsing = OnRep_HeadEruptionTriggered)
	bool bHeadEruptionTriggered = false;

	bool bHeadEruptionPresentedLocal = false;
};
