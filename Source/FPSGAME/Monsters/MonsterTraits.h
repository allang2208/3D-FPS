#pragma once

#include "CoreMinimal.h"

class AActor;
class AController;

/**
 * 怪物词条标签位掩码（2026-12-13 用户拍板）。
 *
 * 规则口径：
 *  1) Zombie    (僵尸)  ：圣光仅对拥有此词条的敌对怪物生效；非僵尸敌对怪物判定为无目标。
 *  2) Crystal   (魔晶)  ：免疫流血、免疫中毒。
 *  3) Construct (构造)  ：免疫流血、免疫中毒、免疫眩晕。
 *  4) LargeBody (大体积)：韧性条上限翻倍（×2.0）。
 *  5) Humanoid / SpiderLike / Beast / Unknown：生态与形态分类标签，便于后续系统与 UI 复用。
 */
enum class EMonsterTrait : uint32
{
	None       = 0u,
	Zombie     = 1u << 0,
	Crystal    = 1u << 1,
	Construct  = 1u << 2,
	LargeBody  = 1u << 3,
	Humanoid   = 1u << 4,
	SpiderLike = 1u << 5,
	Beast      = 1u << 6,
	Unknown    = 1u << 7,
};
ENUM_CLASS_FLAGS(EMonsterTrait);

namespace MonsterTraits
{
	/** 解析目标怪物当前的词条集合（客户端与服务端完全一致，零网络额外字段）。 */
	FPSGAME_API EMonsterTrait GetTraits(const AActor* Target);

	/** 检查目标是否拥有指定词条（支持多词条位掩码组合判断）。 */
	FPSGAME_API bool HasTrait(const AActor* Target, EMonsterTrait Trait);

	/**
	 * 将当前词条同步写入 Actor->Tags（Trait.Zombie / Trait.Crystal / Trait.Construct /
	 * Trait.LargeBody / Trait.Humanoid / Trait.SpiderLike / Trait.Beast / Trait.Unknown），
	 * 供蓝图、调试日志与 UI 检查；重复调用幂等。
	 */
	FPSGAME_API void ApplyActorTraitTags(AActor* Target);

	/** 中文展示串（例如 "魔晶、构造、大体积"），供日志/调试/UI 使用。 */
	FPSGAME_API FString DescribeTraits(const AActor* Target);

	FORCEINLINE bool IsZombie(const AActor* Target)
	{
		return HasTrait(Target, EMonsterTrait::Zombie);
	}

	FORCEINLINE bool IsCrystal(const AActor* Target)
	{
		return HasTrait(Target, EMonsterTrait::Crystal);
	}

	FORCEINLINE bool IsConstruct(const AActor* Target)
	{
		return HasTrait(Target, EMonsterTrait::Construct);
	}

	FORCEINLINE bool IsLargeBody(const AActor* Target)
	{
		return HasTrait(Target, EMonsterTrait::LargeBody);
	}

	/** 魔晶、构造类怪物免疫流血。 */
	FORCEINLINE bool IsBleedImmune(const AActor* Target)
	{
		const EMonsterTrait Traits = GetTraits(Target);
		return EnumHasAnyFlags(Traits, EMonsterTrait::Crystal | EMonsterTrait::Construct);
	}

	/** 魔晶、构造类怪物免疫中毒。 */
	FORCEINLINE bool IsPoisonImmune(const AActor* Target)
	{
		const EMonsterTrait Traits = GetTraits(Target);
		return EnumHasAnyFlags(Traits, EMonsterTrait::Crystal | EMonsterTrait::Construct);
	}

	/** 构造类怪物免疫眩晕。 */
	FORCEINLINE bool IsStunImmune(const AActor* Target)
	{
		return HasTrait(Target, EMonsterTrait::Construct);
	}

	/** 大体积类怪物韧性上限翻倍（×2.0），其余保持 ×1.0。 */
	FORCEINLINE float ToughnessMultiplier(const AActor* Target)
	{
		return IsLargeBody(Target) ? 2.f : 1.f;
	}

	/**
	 * 权威端每具尸体只结算一次，排除召唤物与友方。
	 * 秘陵祭卫固定掉落一卷密陵守卫重铠套装设计图，魔晶词条独立判定 25% 掉落一块高密度魔晶锭。
	 */
	FPSGAME_API void TryDropDeathLoot(AActor* Victim, AController* Instigator);
}
