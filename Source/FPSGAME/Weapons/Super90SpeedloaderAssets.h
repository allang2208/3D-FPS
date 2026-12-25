#pragma once
#include "CoreMinimal.h"
#include "Super90ReleaseTiming.h"
#include "Super90LoaderPushTiming.h"
#include "Super90MW22Assets.h"
#include "M870WeaponAssets.h"

// Both M870 MW19 and Super90 MW22 R6 speedloaders preserve their native 60 Hz authored animations on disk,
// apply Super90LoaderPushTiming's C1 non-linear pacing (deliberate slow port align -> accelerating shell push,
// exact total duration preserved), and share the 4K PBR physical dropped empty tube (SM_M870_Speedloader_Dropped).
namespace M870LoaderTiming
{
inline constexpr float CycleStart=M870MW19Assets::LoaderTurnoverCue;
inline constexpr float PullCue=M870MW19Assets::LoaderEmptyPullCue;
inline constexpr float ReleaseCue=M870MW19Assets::LoaderEmptyPushCue;
inline constexpr float Eject=M870MW19Assets::LoaderEmptyEject;
inline constexpr float Closed=M870MW19Assets::LoaderEmptyClosed;
inline constexpr float End=M870MW19Assets::LoaderEmptyReference;
inline constexpr const TCHAR* Guide=M870MW19Assets::SpeedloaderGuidePath;
inline constexpr const TCHAR* Props=M870MW19Assets::SpeedloaderPropsPath;
inline constexpr const TCHAR* DropMesh=M870MW19Assets::SpeedloaderDropMeshPath;
}

namespace Super90SpeedloaderAssets
{
inline constexpr const TCHAR* Id=TEXT("super90_tube_loader");
inline constexpr const TCHAR* Guide=Super90MW22Assets::SpeedloaderGuidePath;
inline constexpr const TCHAR* Props=Super90MW22Assets::SpeedloaderPropsPath;
inline constexpr const TCHAR* DropMesh=Super90MW22Assets::SpeedloaderDropMeshPath;
inline constexpr int32 Capacity=7;
inline constexpr float Contacts[]={
    Super90MW22Assets::LoaderContacts[0], Super90MW22Assets::LoaderContacts[1],
    Super90MW22Assets::LoaderContacts[2], Super90MW22Assets::LoaderContacts[3],
    Super90MW22Assets::LoaderContacts[4], Super90MW22Assets::LoaderContacts[5],
    Super90MW22Assets::LoaderContacts[6]
};
inline constexpr float Insert=Contacts[0];
inline constexpr float Dock=Super90MW22Assets::LoaderDock;
inline constexpr float NormalReference=Super90MW22Assets::LoaderNormalReference;
inline constexpr float EmptyReference=Super90MW22Assets::LoaderEmptyReference;
inline constexpr float NormalPacedReference=NormalReference;
inline constexpr float EmptyPacedReference=EmptyReference;
inline constexpr float PropsVisibleBegin=Super90MW22Assets::LoaderPropsVisibleBegin;
inline float FirstContact(int32 Count,bool M870=false)
{
    return M870?M870MW19Assets::LoaderFirstContact(Count):Super90MW22Assets::LoaderFirstContact(Count);
}
inline float LastContact(int32 Count,bool M870=false)
{
    return M870?M870MW19Assets::LoaderLastContact:Super90MW22Assets::LoaderLastContact;
}
inline float FeedContact(float StartContact,int32 Index,bool M870=false)
{
    const float* List=M870?M870MW19Assets::LoaderContacts:Super90MW22Assets::LoaderContacts;
    int32 First=0;
    while(First<Capacity-1&&List[First]<StartContact-.0001f)++First;
    return List[FMath::Clamp(First+Index,0,Capacity-1)];
}
inline float PropsVisibleBeginFor(bool M870){return M870?M870MW19Assets::LoaderPropsVisibleBegin:Super90MW22Assets::LoaderPropsVisibleBegin;}
inline float PropsVisibleEnd(int32 Count,bool M870=false){return M870?M870MW19Assets::LoaderPropsVisibleEnd:Super90MW22Assets::LoaderPropsVisibleEnd;}
inline float DropReleaseFor(bool M870){return M870?M870MW19Assets::LoaderDropRelease:Super90MW22Assets::LoaderDropRelease;}
inline float Release(int32 Count,bool M870=false)
{
    return M870?M870MW19Assets::LoaderRelease(Count):Super90MW22Assets::LoaderRelease(Count);
}
inline const TCHAR* GuideFor(bool M870){return M870?M870LoaderTiming::Guide:Guide;}
inline const TCHAR* PropsFor(bool M870){return M870?M870LoaderTiming::Props:Props;}
inline const TCHAR* DropMeshFor(bool M870){return M870?M870LoaderTiming::DropMesh:DropMesh;}
inline float PaceToSourceTime(float PaceSeconds)
{
    return Super90LoaderPushTiming::PaceToSourceTime(PaceSeconds);
}
inline float SourceToPaceTime(float SourceSeconds)
{
    return Super90LoaderPushTiming::SourceToPaceTime(SourceSeconds);
}
inline float NormalPacedReferenceFor(bool M870)
{
    return M870?M870MW19Assets::LoaderNormalReference:Super90MW22Assets::LoaderNormalReference;
}
inline float EmptyPacedReferenceFor(bool M870)
{
    return M870?M870MW19Assets::LoaderEmptyReference:Super90MW22Assets::LoaderEmptyReference;
}
inline FString Animation(int32 Count,bool Empty,bool M870=false)
{
    if(M870)
    {
        if(Count==0)return M870MW19Assets::AnimationPath(TEXT("pump_cycle"));
        return M870MW19Assets::AnimationPath(Empty?TEXT("loader_empty"):TEXT("loader_normal"));
    }
    if(Count==0)return Super90MW22Assets::AnimationPath(TEXT("bolt_cycle"));
    return Super90MW22Assets::AnimationPath(Empty?TEXT("loader_empty"):TEXT("loader_normal"));
}
}
