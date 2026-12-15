#pragma once

#if WITH_EDITOR
#include "CoreMinimal.h"
#include "RHICommandList.h"

// Installed only on the game thread by -run=ArtisanStageReview -DeskPerformance.
// Each row lives until all three render intervals have been resolved.
struct FArtisanRefitProbe
{
    inline static FArtisanRefitProbe* Active=nullptr;
    bool FreezeTiles=false;
    int32 Captures=0;
    double WallMs=0,NotifyMs=0,UpdateMs=0,DrawMs=0;
    FRenderQueryRHIRef Stamps[4];
    uint64 Us[4]={};
    bool bResolved=false;

    void Stamp(int32 Index)
    {
        if(!GRHIGlobals.SupportsTimestampRenderQueries)return;
        ENQUEUE_RENDER_COMMAND(RefitTimestamp)([this,Index](FRHICommandListImmediate& Cmd){
            auto& Query=Stamps[Index];
            Query=RHICreateRenderQuery(RQT_AbsoluteTime);
            if(Query)Cmd.EndRenderQuery(Query);
        });
    }
    void Resolve()
    {
        if(Captures!=1)return;
        for(int32 Index=0;Index<4;++Index)
        {
            if(!Stamps[Index]||!RHIGetRenderQueryResult(Stamps[Index],Us[Index],true)||
                (Index>0&&Us[Index]<Us[Index-1]))return;
        }
        bResolved=true;
    }
};
#endif
