#pragma once

#include "CoreMinimal.h"

/**
 * Asset contract for 「模仿声音的求救者 (mimicCaller)」.
 * Planned packages are authored by the MimicCaller production batch (V1_20261211); every
 * planned sound falls back to an existing in-project sound until the user-picked masters land,
 * so the event is always playable and Dedicated Server never loads any of these.
 */
namespace MimicCallerAssets
{
	// ── Human disguise phase: Observatory Female Researcher NPC + distinct hairstyle (`updo_braids`) ──
	inline constexpr const TCHAR* ResearcherBodyMesh = TEXT("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Assistants/SK_Obs_AssistantFemale_Body.SK_Obs_AssistantFemale_Body");
	inline constexpr const TCHAR* ResearcherHuddleAnim = TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Animations/A_MimicCaller_ResearcherHuddle.A_MimicCaller_ResearcherHuddle");
	inline constexpr const TCHAR* ResearcherSnapAnim = TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Animations/A_MimicCaller_ResearcherSnap.A_MimicCaller_ResearcherSnap");
	inline constexpr const TCHAR* ResearcherIdleFallback = TEXT("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Assistants/Animations/A_Obs_AsstFemale_Idle.A_Obs_AsstFemale_Idle");
	inline constexpr const TCHAR* ResearcherHairKey = TEXT("updo_braids"); // Distinct braided updo from Observatory 2F & lostResearcher (`bob_curly`), zero gravity-defying stick-out when hunched/bowed

	// ── True-form 「拟态魔晶」 visuals (pure SK_MimicSprite, zero purple back attachments) ──
	inline constexpr const TCHAR* BodyMesh = TEXT("/Game/Monsters/MineZombies/MimicSprite/Meshes/SK_MimicSprite.SK_MimicSprite");
	inline constexpr const TCHAR* AwakenAnim = TEXT("/Game/Monsters/MineZombies/MimicSprite/Animations/A_MimicSprite_DisguiseAwaken.A_MimicSprite_DisguiseAwaken");
	inline constexpr const TCHAR* BurnRetreatAnim = TEXT("/Game/Monsters/MineZombies/MimicSprite/Animations/A_MimicSprite_BurnRetreat.A_MimicSprite_BurnRetreat");
	inline constexpr const TCHAR* PounceWindupAnim = TEXT("/Game/Monsters/MineZombies/MimicSprite/Animations/A_MimicSprite_PounceWindup.A_MimicSprite_PounceWindup");
	inline constexpr const TCHAR* StaggerAnimFallback = TEXT("/Game/Monsters/MineZombies/MimicSprite/Animations/A_MimicSprite_Stagger.A_MimicSprite_Stagger");
	inline constexpr const TCHAR* IdleAnimFallback = TEXT("/Game/Monsters/MineZombies/MimicSprite/Animations/A_MimicSprite_Idle.A_MimicSprite_Idle");
	inline constexpr const TCHAR* HitAnimFallback = TEXT("/Game/Monsters/MineZombies/MimicSprite/Animations/A_MimicSprite_Hit.A_MimicSprite_Hit");
	inline constexpr const TCHAR* MutationCrystalFX = TEXT("/Game/Skills/IceSpike/FrostV2/NS_FrostCrystalsV2.NS_FrostCrystalsV2");
	inline constexpr const TCHAR* MutationMistFX = TEXT("/Game/Fluids/FluidPolish20260924/NS_IceImpactMist.NS_IceImpactMist");
	inline constexpr const TCHAR* MutationRiftFX = TEXT("/Game/Weapons/RiftSlash20260930/NS_RiftSlashMotes.NS_RiftSlashMotes");
	inline constexpr const TCHAR* MutationShardMesh = TEXT("/Game/Skills/IceSpike/SM_IceShard.SM_IceShard");
	inline constexpr const TCHAR* MutationShardMaterial = TEXT("/Game/Monsters/MineZombies/MimicSprite/Materials/MI_MimicSprite_Crystal.MI_MimicSprite_Crystal");
	inline constexpr const TCHAR* MutationSnapSfx = TEXT("/Game/Monsters/MantisM27/AudioV1/S_M27_ShadowBreak.S_M27_ShadowBreak");

	// ── Grotto props ──
	inline constexpr const TCHAR* CharredRemainsMesh = TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Meshes/SM_CAV_MimicCaller_CharredRemains.SM_CAV_MimicCaller_CharredRemains");
	inline constexpr const TCHAR* HallucinationEyesMesh = TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Meshes/SM_MimicCaller_HallucinationEyes.SM_MimicCaller_HallucinationEyes");
	inline constexpr const TCHAR* HallucinationEyesMaterial = TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Materials/M_MimicCaller_HallucinationEyes.M_MimicCaller_HallucinationEyes");
	inline constexpr const TCHAR* DebrisChunk01 = TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/TreasureVault/Meshes/SM_CAV_TreasureVault_DebrisChunk_01.SM_CAV_TreasureVault_DebrisChunk_01");
	inline constexpr const TCHAR* DebrisChunk02 = TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/TreasureVault/Meshes/SM_CAV_TreasureVault_DebrisChunk_02.SM_CAV_TreasureVault_DebrisChunk_02");
	inline constexpr const TCHAR* DebrisChunk03 = TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/TreasureVault/Meshes/SM_CAV_TreasureVault_DebrisChunk_03.SM_CAV_TreasureVault_DebrisChunk_03");
	inline constexpr const TCHAR* BurnFireFX = TEXT("/Game/Building/Campfire20261013/TorchFire/NS_CampfireTorchFire.NS_CampfireTorchFire");

	// ── Audio: user-picked 48kHz/24-bit masters + safe fallbacks for slots still pending ──
	inline constexpr const TCHAR* AudioDir = TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Audio");
	inline constexpr const TCHAR* WeakCry[] = {
		TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Audio/S_MimicCaller_WeakCry_01.S_MimicCaller_WeakCry_01"),
		TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Audio/S_MimicCaller_WeakCry_02.S_MimicCaller_WeakCry_02"),
		TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Audio/S_MimicCaller_WeakCry_03.S_MimicCaller_WeakCry_03"),
		TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Audio/S_MimicCaller_WeakCry_04.S_MimicCaller_WeakCry_04"),
		TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Audio/S_MimicCaller_WeakCry_05.S_MimicCaller_WeakCry_05"),
		TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Audio/S_MimicCaller_WeakCry_06.S_MimicCaller_WeakCry_06"),
	};
	inline constexpr const TCHAR* WeakCryFallback = TEXT("/Game/FreeGameSoundsVol1/SFX/Voice_Idle_Groan_Low/Voice_Idle_Groan_Low_01_Cue.Voice_Idle_Groan_Low_01_Cue");
	inline constexpr const TCHAR* PlayerEchoMale[] = {
		TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Audio/S_MimicCaller_PlayerEcho_Male_01.S_MimicCaller_PlayerEcho_Male_01"),
		TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Audio/S_MimicCaller_PlayerEcho_Male_02.S_MimicCaller_PlayerEcho_Male_02"),
	};
	inline constexpr const TCHAR* PlayerEchoFemale[] = {
		TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Audio/S_MimicCaller_PlayerEcho_Female_01.S_MimicCaller_PlayerEcho_Female_01"),
		TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Audio/S_MimicCaller_PlayerEcho_Female_02.S_MimicCaller_PlayerEcho_Female_02"),
	};
	inline constexpr const TCHAR* CrystalFrictionLoop = TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Audio/S_MimicCaller_CrystalFriction_Loop.S_MimicCaller_CrystalFriction_Loop");
	inline constexpr const TCHAR* CrystalFrictionFallback = TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Audio/S_SymbioticHeart_HeartResonance.S_SymbioticHeart_HeartResonance");
	inline constexpr const TCHAR* Shriek = TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Audio/S_MimicCaller_Shriek.S_MimicCaller_Shriek");
	inline constexpr const TCHAR* ShriekFallback = TEXT("/Game/Monsters/MantisM27/AudioV1/S_M27_ShadowBreak.S_M27_ShadowBreak");
	inline constexpr const TCHAR* BurnScream = TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Audio/S_MimicCaller_BurnScream.S_MimicCaller_BurnScream");
	inline constexpr const TCHAR* BurnScreamFallback = TEXT("/Game/Monsters/MineZombies/Audio/S_LanternMiner_BurnLoop.S_LanternMiner_BurnLoop");
	inline constexpr const TCHAR* Heartbeat = TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Audio/S_MimicCaller_Heartbeat_Loop.S_MimicCaller_Heartbeat_Loop");
	inline constexpr const TCHAR* HeartbeatFallback = TEXT("/Game/Monsters/HeQue/PsychicV01/Audio/S_HeQue_PsychicHeartV01.S_HeQue_PsychicHeartV01");
	inline constexpr const TCHAR* Whisper[] = {
		TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Audio/S_MimicCaller_HallucinationWhisper_01.S_MimicCaller_HallucinationWhisper_01"),
		TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Audio/S_MimicCaller_HallucinationWhisper_02.S_MimicCaller_HallucinationWhisper_02"),
	};
	inline constexpr const TCHAR* WhisperFallback = TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Audio/S_CrystalResearcher_ResonancePulse.S_CrystalResearcher_ResonancePulse");
	inline constexpr const TCHAR* Rockfall = TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Audio/S_MimicCaller_Rockfall.S_MimicCaller_Rockfall");
	inline constexpr const TCHAR* RockfallFallback = TEXT("/Game/Audio/FreeFootsteps/S_stone01.S_stone01");
	inline constexpr const TCHAR* FireImpactFallback = TEXT("/Game/Skills/Fireball/ImpactRealistic20260914/S_FireballImpactLayered.S_FireballImpactLayered");
	inline constexpr const TCHAR* ParryClangFallback = TEXT("/Game/Monsters/MantisM27/AudioV1/S_M27_ScytheHitA.S_M27_ScytheHitA");
}
