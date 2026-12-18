#pragma once

#include "CoreMinimal.h"
#include "ChainWatcherMonster.h"
#include "EyelessWatcherMonster.generated.h"

/**
 * 无眼观者 (AEyelessWatcherMonster — 树篱迷宫 · 无头无眼提灯巨汉变体):
 * - 共享 SK_ChainWatcher_Skeleton (47+1 骨)、PA_ChainWatcher 与全套 60fps 动作资产（零额外动画内存）。
 * - 接入除眼球激光 (EyeballLaser) 外的全部近战/AOE 攻击（甩灯笼横甩 5 秒 40% 减速 + 举手砸地紫色冲击波 2 秒眩晕）、
 *   四层防卡死寻路 AI、6 链提灯物理单摆、Scheme C V2 死亡布娃娃与无布料 CorpseFollow 尸体网格。
 * - 无巨眼头颅：不触发眼球要害弱点，不掉落「恐怖的眼球」，由红光随机事件「游荡的观者」或 F6 刷怪面板生成。
 */
UCLASS(Blueprintable, Placeable)
class FPSGAME_API AEyelessWatcherMonster : public AChainWatcherMonster
{
	GENERATED_BODY()

public:
	AEyelessWatcherMonster(const FObjectInitializer& ObjectInitializer = FObjectInitializer::Get());

	static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals = true);

	virtual bool IsWeakpointHit(const FHitResult& Hit) const override { return false; }
	virtual bool AllowsEyeLaserAttack() const override { return false; }

protected:
	virtual const TCHAR* GetBodyMeshPath() const override;
	virtual const TCHAR* GetCorpseMeshPath() const override;
};
