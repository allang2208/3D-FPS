#include "GrizzlyReactionSet.h"

namespace GrizzlyReaction
{
    static const FName Fall(TEXT("Knockdown"));
    static const FName Down(TEXT("KnockdownIdle"));
    static const FName Rise(TEXT("GetUp"));
    static const FName Stun(TEXT("StunEnter"));
    static const FName Sway(TEXT("StunLoop"));
    static const FName Clear(TEXT("StunExit"));
    static const FName Death(TEXT("Death"));
    static const FName DieDown(TEXT("DeathDowned"));
    static const FName DieFalling(TEXT("FatalFall"));
    static const FName HitDown(TEXT("HitDowned"));
    static const FName Light(TEXT("HitLight"));
    static const FName Medium(TEXT("HitMedium"));
    static const FName Heavy(TEXT("HitHeavy"));
}

FName UGrizzlyReactionSet::RecoveryFor(FName From) const
{
    using namespace GrizzlyReaction;
    if (From == Fall || From == Down || From == HitDown) return Rise;
    if (From == Stun || From == Sway) return Clear;
    return NAME_None;
}

bool UGrizzlyReactionSet::IsRecovering(FName From) const
{
    return From == GrizzlyReaction::Rise || From == GrizzlyReaction::Clear;
}

void UGrizzlyReactionSet::MatchPose(FName From, float Seconds, FName& To, float& StartSeconds, float& MinBlend) const
{
    using namespace GrizzlyReaction;
    const bool bDown = From == Down || From == HitDown;
    const bool bHit = To == Light || To == Medium || To == Heavy;
    if (To == Death)
    {
        if (From == Fall)
        {
            // FatalFall shares the exact opening frames with Knockdown.
            To = DieFalling;
            StartSeconds = Seconds;
        }
        else if (bDown || (From == Rise && Seconds < .38f))
        {
            To = DieDown;
            MinBlend = .15f;
        }
        else if (From == Rise && Seconds < 1.76f)
        {
            // Map the push-up back to the descending shoulder/hip phase.
            To = DieFalling;
            StartSeconds = Seconds < .97f
                ? FMath::Lerp(1.48f, .92f, (Seconds - .38f) / .59f)
                : FMath::Lerp(.92f, .38f, (Seconds - .97f) / .79f);
            MinBlend = .18f;
        }
        else if (From == Sway || From == Stun)
        {
            StartSeconds = 1.65f;
            MinBlend = .22f;
        }
        else if (!From.IsNone())
        {
            MinBlend = .17f;
        }
    }
    else if (bDown && (bHit || To == Stun || To == Fall))
    {
        To = HitDown;
    }
    else if (From == Sway && To == Fall)
    {
        StartSeconds = .36f;
        MinBlend = .17f;
    }
    else if (From == Sway && bHit)
    {
        MinBlend = .14f;
    }
    else if (From == Stun && To == Clear)
    {
        MinBlend = .20f;
    }
    else if (From == HitDown && To == Rise)
    {
        MinBlend = .18f;
    }
}
