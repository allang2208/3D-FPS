#pragma once

#include "CoreMinimal.h"
#include "NiagaraSystem.h"
#include "Particles/ParticleSystem.h"

/** Per-asset nonblocking preparation. Call Reset when advancing to another asset.
 * Owners retain assets and choose deadlines, GPU admission and component lifetimes. */
struct FFPSFXAssetPreparation
{
    void Reset() { bCompileRequested = bForceCompileRequested = bPSOsRequested = false; UnreadyAfterCompilePolls = 0; }

    bool PollScripts(UNiagaraSystem* System)
    {
#if WITH_EDITOR
        if (!bCompileRequested)
        {
            bCompileRequested = true;
            if (!System->IsReadyToRun() && !System->HasOutstandingCompilationRequests(true))
                System->RequestCompile(false);
            return false;
        }
        // Submit deferred requests; never synchronously wait for compilation.
        System->PollForCompilationComplete(true);
        if (System->HasOutstandingCompilationRequests(true)) return false;
        if (!System->IsReadyToRun())
        {
            // Stale up-to-date hashes (e.g. saved with bForce=false) can make RequestCompile(false)
            // return immediately while IsReadyToRun() stays false. Escalate once to bForce=true,
            // then fail-fast instead of burning 10s per asset in background skill preparation.
            if (!bForceCompileRequested)
            {
                bForceCompileRequested = true;
                System->RequestCompile(true);
                return false;
            }
            if (++UnreadyAfterCompilePolls >= 3)
            {
                UE_LOG(LogTemp, Warning, TEXT("FPSFXAssetPreparation: %s still !IsReadyToRun() after forced compile; skipping stall"),
                    *GetPathNameSafe(System));
                return true;
            }
            return false;
        }
#endif
        return System->IsReadyToRun();
    }

    void RequestPSOs(UFXSystemAsset* Asset)
    {
        if (bPSOsRequested) return;
        Asset->PrecacheAssetPSOs();
        bPSOsRequested = true;
    }

    bool PollPSOs(UFXSystemAsset* Asset)
    {
        if (!bPSOsRequested) { RequestPSOs(Asset); return false; }
        const auto& Event = Asset->GetPrecachePSOsEvent();
        return !Event || Event->IsComplete();
    }

    bool Poll(UFXSystemAsset* Asset)
    {
        if (auto* System = Cast<UNiagaraSystem>(Asset); System && !PollScripts(System)) return false;
        return PollPSOs(Asset);
    }

private:
    bool bCompileRequested = false, bForceCompileRequested = false, bPSOsRequested = false;
    int32 UnreadyAfterCompilePolls = 0;
};
