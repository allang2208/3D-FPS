#pragma once

#if WITH_EDITOR
#include "RHICommandList.h"
#include "RenderingThread.h"

namespace BlueSleeveReview
{
inline void Mark(FRenderQueryRHIRef& Query)
{
    ENQUEUE_RENDER_COMMAND(CuffSceneTime)([&Query](FRHICommandListImmediate& List)
    {
        Query=RHICreateRenderQuery(RQT_AbsoluteTime);
        if(Query)List.EndRenderQuery(Query);
    });
}
}
#endif
