// Source/FPSGAME/Monsters/MagicCrystalConstructBoss.cpp
// Host SHA-256 (UTF-8, LF) bf3c3f63fc6c13930829bb9e722fd6fb288056d9968ccdf1d94132979694a8ca

// L4-5
#include "BlueCrystalKnight.h"
#include "ScorchedFireMage.h"

// L2106-2117
	const auto ReportAllyHit = [&]()
	{
		if (Applied <= 0.f || !Causer || !Causer->ActorHasTag(TEXT("PlayerAlly"))) return;
		const uint8 Ally = Causer->IsA<AScorchedFireMage>() ? 1 : Causer->IsA<ABlueCrystalKnight>() ? 2 : 0;
		const bool bAwake = Phase == ECrystalConstructPhase::Phase2Awakened;
		const uint8 Mask = bAwake ? (Ally << 2) : Ally;
		if (!Mask || (ReportedAllyHits & Mask)) return;
		ReportedAllyHits |= Mask;
		UE_LOG(LogTemp, Display, TEXT("[MineCavern] R12 first ally damage: source=%s phase=%d applied=%.1f remaining=%.1f"),
			*Causer->GetName(), bAwake ? 2 : 1, Applied, Health);
	};

// L2123
		ReportAllyHit();

// L2137
	ReportAllyHit();
