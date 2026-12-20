#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ObservatoryScientistAnimInstance.h"
#include "MountainObservatoryAssistant.generated.h"

class UStaticMeshComponent;
class UCapsuleComponent;
class UGroomComponent;
class USkeletalMeshComponent;
struct FStreamableHandle;

UENUM()
enum class EObservatoryAssistantRole : uint8
{
    Male3F = 0,   // 天文观象师（男 B + 深靛学者外袍，常驻三楼玻璃穹顶望远镜厅东侧）
    Female2F = 1, // 观星见习生（女 C + 午夜靛星纹修身裙装，常驻二楼天文书房西北书架区）
};

/**
 * Replicated Mountain-Top Observatory Research Assistant NPC driven by the real modular face
 * customization pipeline (SKM_Jason_head_Customizable / SKM_Kaitlin_head_Customizable +
 * UFPSPlayerHeadAnimInstance CopyPoseFromMesh + FPSFaceCustomizationApply::ApplyAll + zero-plugin-dep
 * HairStrands Grooms with simulation disabled).
 *
 * - Spawns permanently once the Chief Scientist has been rescued.
 * - Cycles calm 60fps standing research loops via UObservatoryScientistAnimInstance.
 * - Dedicated-server safe: skips skeletal mesh, head, groom & MID loading on NM_DedicatedServer.
 * - Zero ray-tracing cost (bVisibleInRayTracing = false), URO + OnlyTickPoseWhenRendered.
 */
UCLASS()
class FPSGAME_API AMountainObservatoryAssistant : public AActor
{
    GENERATED_BODY()

public:
    AMountainObservatoryAssistant();

    static constexpr float CapsuleHalfHeight = 86.f;
    static constexpr float CapsuleRadius = 28.f;

    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

    void SetAssistantRole(EObservatoryAssistantRole InRole);
    EObservatoryAssistantRole GetAssistantRole() const
    {
        return ReplicatedRole == static_cast<uint8>(EObservatoryAssistantRole::Female2F)
            ? EObservatoryAssistantRole::Female2F
            : EObservatoryAssistantRole::Male3F;
    }

    void SetResearchAnim(EScientistResearchAnim InAnim, bool bForceNextSeq = false);
    EScientistResearchAnim GetResearchAnim() const { return Playback.State(); }

    USkeletalMeshComponent* GetBodyMesh() const { return BodyMesh; }
    USkeletalMeshComponent* GetHeadMesh() const { return HeadMesh; }
#if WITH_EDITOR
    bool IsTrackingBook() const { return BookPoseHandle.IsValid(); }
#endif

private:
    UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> FieldBook;
    FDelegateHandle BookPoseHandle;
    bool bBookInRange = false;
    void UpdateBookBinding();
    void UpdateBookPose();
    UPROPERTY(VisibleAnywhere) TObjectPtr<UCapsuleComponent> Capsule;
    UPROPERTY(VisibleAnywhere) TObjectPtr<USkeletalMeshComponent> BodyMesh;
    UPROPERTY(VisibleAnywhere) TObjectPtr<USkeletalMeshComponent> HeadMesh;
    UPROPERTY(Transient) TArray<TObjectPtr<UGroomComponent>> HeadGrooms;

    UPROPERTY(ReplicatedUsing=OnRep_AssistantRole) uint8 ReplicatedRole = 0;
    UPROPERTY(ReplicatedUsing=OnRep_ResearchAnim) FObservatoryPlayback Playback;
    FTimerHandle SleepPoseTimer;
    void CommitSleepPose();

    UFUNCTION() void OnRep_AssistantRole();
    UFUNCTION() void OnRep_ResearchAnim();

    TWeakObjectPtr<UObservatoryScientistAnimInstance> AssistantAnim;
    TSharedPtr<FStreamableHandle> VisualLoadHandle;
    FTimerHandle HeadDetailTimer;
    bool bAppearanceApplied = false;
    uint8 AppliedRole = 0xFF;
    uint8 PreloadedRole = 0xFF;
    double LastVisualNeededAt = -1.0;

    void ClearHeadGrooms();
    void EnsureVisualPreload();
    void ApplyAppearance();
    void ReleaseAppearance();
    void UpdateHeadDetail();
    void PushAnimState(bool bSnapImmediate);
};
