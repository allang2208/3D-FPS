#include "BelltailSerpentLord.h"
#include "../Dungeons/HedgeThornBell.h"

// The T4 bell is a player counter target, never a movement objective for the serpent.
void ABelltailSerpentLord::BindBell(AHedgeThornBell* ArenaBell, const FBox& Bounds)
{
	if (!HasAuthority() || !IsValid(ArenaBell) || !Bounds.IsInsideOrOn(ArenaBell->GetActorLocation())) return;
	Bell = ArenaBell;
	Arena = Bounds;
	Tags.AddUnique(TEXT("HedgeMaze.ThornBellLord"));
}
