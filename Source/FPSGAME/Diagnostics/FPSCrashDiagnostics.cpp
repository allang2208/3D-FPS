#include "FPSCrashDiagnostics.h"

#include <atomic>

#include "Containers/StringConv.h"
#include "CoreGlobals.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "GenericPlatform/GenericPlatformCrashContext.h"
#include "GenericPlatform/GenericPlatformFile.h"
#include "HAL/CriticalSection.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformFileManager.h"
#include "HAL/PlatformMisc.h"
#include "HAL/PlatformProcess.h"
#include "HAL/PlatformStackWalk.h"
#include "HAL/PlatformTime.h"
#include "Misc/CommandLine.h"
#include "Misc/CoreDelegates.h"
#include "Misc/DateTime.h"
#include "Misc/Paths.h"
#include "Misc/ScopeLock.h"
#include "UObject/Package.h"
#include "../Tasks/TaskTrackingSubsystem.h"
#include "../UI/ColdSteelStatusModel.h"

#if PLATFORM_WINDOWS
#include "Windows/AllowWindowsPlatformTypes.h"
#include <Windows.h>
#include "Windows/HideWindowsPlatformTypes.h"
#endif

DEFINE_LOG_CATEGORY_STATIC(LogFPSCrashDiag, Log, All);

namespace
{
    // Lock-free double-buffered POD snapshot so the crash callback never walks UObjects
    // or allocates on the heap while writing CrashSummary.
    struct FCrashContextSnapshot
    {
        TCHAR QAIdentity[160] = {};
        TCHAR QALabel[32] = {};
        TCHAR BuildConfig[32] = {};
        TCHAR MapName[256] = {};
        TCHAR NetMode[32] = {};
        TCHAR PlayerPos[128] = {};
        TCHAR ActiveWeapon[128] = {};
        TCHAR TrackedTask[128] = {};
        TCHAR LastEnsure[256] = {};
        TCHAR SymbolDir[512] = {};
        uint64 FrameNumber = 0;
        double UptimeSeconds = 0.0;
    };

    FCrashContextSnapshot GSnapshots[2];
    std::atomic<int32> GActiveSnapshot{0};
    std::atomic<bool> GSummaryWritten{false};

    FDelegateHandle GSystemErrorHandle;
    FDelegateHandle GShutdownErrorHandle;
    FDelegateHandle GSystemEnsureHandle;
    IConsoleCommand* GDumpCrashContextCmd = nullptr;
    FCriticalSection GEnsureMutex;

    double GStartPlatformSeconds = 0.0;
    double GLastRefreshPlatformSeconds = -10.0;
    bool GStarted = false;

    FString GStaticQAIdentity;
    FString GStaticQALabel;
    FString GStaticBuildConfig;
    FString GStaticSymbolDir;
    FString GLastMapName;
    FString GLastNetMode;
    FString GLastPlayerPos;
    FString GLastActiveWeapon;
    FString GLastTrackedTask;
    FString GLastEnsureText;

    void CopyToFixed(TCHAR* Dst, int32 MaxChars, const FString& Src)
    {
        if (MaxChars <= 0)
        {
            return;
        }
        FCString::Strncpy(Dst, *Src, MaxChars);
        Dst[MaxChars - 1] = TEXT('\0');
    }

    const TCHAR* BuildConfigName()
    {
#if UE_BUILD_DEBUG
        return TEXT("Debug");
#elif UE_BUILD_DEVELOPMENT
        return TEXT("Development");
#elif UE_BUILD_TEST
        return TEXT("Test");
#elif UE_BUILD_SHIPPING
        return TEXT("Shipping");
#else
        return TEXT("Unknown");
#endif
    }

    const TCHAR* NetModeName(ENetMode Mode)
    {
        switch (Mode)
        {
        case NM_Standalone: return TEXT("Standalone");
        case NM_DedicatedServer: return TEXT("DedicatedServer");
        case NM_ListenServer: return TEXT("ListenServer");
        case NM_Client: return TEXT("Client");
        default: return TEXT("Unknown");
        }
    }

    void SetGameDataIfChanged(const TCHAR* Key, FString& Cached, const FString& NextValue)
    {
        if (Cached != NextValue)
        {
            Cached = NextValue;
            FGenericCrashContext::SetGameData(Key, NextValue);
        }
    }

    void DetectQAIdentityAndSymbolPath()
    {
        GStaticBuildConfig = BuildConfigName();
        GStaticQAIdentity = GIsEditor ? TEXT("Editor") : TEXT("StandaloneDev");
        GStaticQALabel = GIsEditor ? TEXT("Editor") : TEXT("Dev");
        GStaticSymbolDir.Reset();

        IPlatformFile& Disk = IPlatformFile::GetPlatformPhysical();
        const FString BinDir = FPaths::ConvertRelativePathToFull(FPlatformProcess::BaseDir());
        const FString MarkerPath = BinDir / TEXT("FPSGAME.qa");
        if (TUniquePtr<IFileHandle> Marker{Disk.OpenRead(*MarkerPath, false)})
        {
            const int64 Size = Marker->Size();
            if (Size > 0 && Size < 128)
            {
                ANSICHAR Buf[128] = {};
                if (Marker->Read(reinterpret_cast<uint8*>(Buf), Size))
                {
                    FString Raw = FString(ANSI_TO_TCHAR(Buf)).TrimStartAndEnd();
                    TArray<FString> Parts;
                    Raw.ParseIntoArray(Parts, TEXT("."), false);
                    if (Parts.Num() == 5 && Parts[0] == TEXT("FPSQA1"))
                    {
                        GStaticQAIdentity = Raw;
                        const int32 Number = FCString::Atoi(*Parts[1]);
                        if (Number > 0)
                        {
                            GStaticQALabel = FString::Printf(TEXT("QA_%06d"), Number);
                        }
                    }
                }
            }
        }

#if PLATFORM_WINDOWS
        // Only wire local developer PDB folders on packaged/standalone Win64 builds.
        // Never touches the system environment and silently skips on friend PCs where no symbol store exists.
        if (!GIsEditor && !IsRunningCommandlet())
        {
            TArray<FString> CandidateDirs;
            // Packaged layout: <QARoot>/Current/Windows/FPSGAME/Binaries/Win64 -> <QARoot>/Symbols/<Label>
            const FString QARootGuess = FPaths::ConvertRelativePathToFull(FPaths::Combine(BinDir, TEXT("../../../../..")));
            if (GStaticQALabel.StartsWith(TEXT("QA_")))
            {
                CandidateDirs.Add(FPaths::Combine(QARootGuess, TEXT("Symbols"), GStaticQALabel));
            }
            CandidateDirs.Add(FPaths::Combine(QARootGuess, TEXT("Symbols/Current")));

            TArray<FString> ValidDirs;
            for (const FString& Dir : CandidateDirs)
            {
                const FString PdbFile = FPaths::Combine(Dir, TEXT("FPSGAME.pdb"));
                if (Disk.FileExists(*PdbFile))
                {
                    FString NativeDir = Dir;
                    FPaths::MakePlatformFilename(NativeDir);
                    ValidDirs.AddUnique(NativeDir);
                }
            }

            if (ValidDirs.Num() > 0)
            {
                GStaticSymbolDir = FString::Join(ValidDirs, TEXT(";"));
                WCHAR ExistingEnv[4096] = {};
                const DWORD ExistingLen = ::GetEnvironmentVariableW(L"_NT_SYMBOL_PATH", ExistingEnv, UE_ARRAY_COUNT(ExistingEnv));
                FString CombinedPath = GStaticSymbolDir;
                if (ExistingLen > 0 && ExistingLen < UE_ARRAY_COUNT(ExistingEnv))
                {
                    const FString ExistingStr(ExistingEnv);
                    if (!ExistingStr.Contains(ValidDirs[0]))
                    {
                        CombinedPath = GStaticSymbolDir + TEXT(";") + ExistingStr;
                    }
                    else
                    {
                        CombinedPath = ExistingStr;
                    }
                }
                ::SetEnvironmentVariableW(L"_NT_SYMBOL_PATH", *CombinedPath);
                UE_LOG(LogFPSCrashDiag, Display, TEXT("Configured process symbol search path for %s: %s"),
                    *GStaticQALabel, *GStaticSymbolDir);
            }
        }
#endif

        FGenericCrashContext::SetGameData(TEXT("FPSGAME.QAIdentity"), GStaticQAIdentity);
        FGenericCrashContext::SetGameData(TEXT("FPSGAME.QALabel"), GStaticQALabel);
        FGenericCrashContext::SetGameData(TEXT("FPSGAME.BuildConfig"), GStaticBuildConfig);
        if (!GStaticSymbolDir.IsEmpty())
        {
            FGenericCrashContext::SetGameData(TEXT("FPSGAME.LocalSymbolDir"), GStaticSymbolDir);
        }
    }

    UWorld* FindPrimaryGameWorld()
    {
        if (!GEngine)
        {
            return nullptr;
        }
        UWorld* Fallback = nullptr;
        for (const FWorldContext& Context : GEngine->GetWorldContexts())
        {
            UWorld* World = Context.World();
            if (!World)
            {
                continue;
            }
            if (Context.WorldType == EWorldType::Game || Context.WorldType == EWorldType::PIE)
            {
                return World;
            }
            if (!Fallback && World->IsGameWorld())
            {
                Fallback = World;
            }
        }
        return Fallback;
    }

    void PublishSnapshot(const FString& MapName, const FString& NetMode, const FString& PlayerPos,
        const FString& ActiveWeapon, const FString& TrackedTask, const FString& EnsureText, double NowSeconds)
    {
        const int32 NextIndex = 1 - GActiveSnapshot.load(std::memory_order_relaxed);
        FCrashContextSnapshot& Dst = GSnapshots[NextIndex];
        CopyToFixed(Dst.QAIdentity, UE_ARRAY_COUNT(Dst.QAIdentity), GStaticQAIdentity);
        CopyToFixed(Dst.QALabel, UE_ARRAY_COUNT(Dst.QALabel), GStaticQALabel);
        CopyToFixed(Dst.BuildConfig, UE_ARRAY_COUNT(Dst.BuildConfig), GStaticBuildConfig);
        CopyToFixed(Dst.MapName, UE_ARRAY_COUNT(Dst.MapName), MapName);
        CopyToFixed(Dst.NetMode, UE_ARRAY_COUNT(Dst.NetMode), NetMode);
        CopyToFixed(Dst.PlayerPos, UE_ARRAY_COUNT(Dst.PlayerPos), PlayerPos);
        CopyToFixed(Dst.ActiveWeapon, UE_ARRAY_COUNT(Dst.ActiveWeapon), ActiveWeapon);
        CopyToFixed(Dst.TrackedTask, UE_ARRAY_COUNT(Dst.TrackedTask), TrackedTask);
        CopyToFixed(Dst.LastEnsure, UE_ARRAY_COUNT(Dst.LastEnsure), EnsureText);
        CopyToFixed(Dst.SymbolDir, UE_ARRAY_COUNT(Dst.SymbolDir), GStaticSymbolDir);
        Dst.FrameNumber = GFrameCounter;
        Dst.UptimeSeconds = FMath::Max(0.0, NowSeconds - GStartPlatformSeconds);
        GActiveSnapshot.store(NextIndex, std::memory_order_release);
    }

    void SampleGameplayContext(bool bForce)
    {
        const double Now = FPlatformTime::Seconds();
        if (!bForce && (Now - GLastRefreshPlatformSeconds) < 0.5)
        {
            return;
        }
        GLastRefreshPlatformSeconds = Now;

        FString MapName = TEXT("None");
        FString NetMode = IsRunningDedicatedServer() ? TEXT("DedicatedServer") : TEXT("None");
        FString PlayerPos = TEXT("N/A");
        FString ActiveWeapon = TEXT("None");
        FString TrackedTask = TEXT("None");

        if (UWorld* World = FindPrimaryGameWorld())
        {
            MapName = World->GetMapName();
            if (const UPackage* Pkg = World->GetOutermost())
            {
                const FString PkgName = Pkg->GetName();
                if (!PkgName.IsEmpty())
                {
                    MapName = PkgName;
                }
            }
            const ENetMode Mode = World->GetNetMode();
            NetMode = NetModeName(Mode);

            if (Mode != NM_DedicatedServer)
            {
                if (APlayerController* PC = World->GetFirstPlayerController())
                {
                    if (APawn* Pawn = PC->GetPawn())
                    {
                        const FVector Loc = Pawn->GetActorLocation();
                        const FRotator Rot = Pawn->GetActorRotation();
                        PlayerPos = FString::Printf(TEXT("X=%.0f Y=%.0f Z=%.0f Yaw=%.0f"), Loc.X, Loc.Y, Loc.Z, Rot.Yaw);
                    }
                }
                if (UGameInstance* GI = World->GetGameInstance())
                {
                    if (const UColdSteelStatusModel* Model = GI->GetSubsystem<UColdSteelStatusModel>())
                    {
                        if (const FColdSteelItem* Item = Model->Equipped(-1))
                        {
                            ActiveWeapon = FString::Printf(TEXT("%s (slot=%d)"),
                                *Item->Definition, Model->ProfileView().ActiveWeaponSlot);
                        }
                    }
                }
                if (UTaskTrackingSubsystem* Tasks = World->GetSubsystem<UTaskTrackingSubsystem>())
                {
                    const FName Selected = Tasks->SelectedTask();
                    if (!Selected.IsNone())
                    {
                        TrackedTask = Selected.ToString();
                    }
                }
            }
        }

        SetGameDataIfChanged(TEXT("FPSGAME.Map"), GLastMapName, MapName);
        SetGameDataIfChanged(TEXT("FPSGAME.NetMode"), GLastNetMode, NetMode);
        SetGameDataIfChanged(TEXT("FPSGAME.PlayerPos"), GLastPlayerPos, PlayerPos);
        SetGameDataIfChanged(TEXT("FPSGAME.ActiveWeapon"), GLastActiveWeapon, ActiveWeapon);
        SetGameDataIfChanged(TEXT("FPSGAME.TrackedTask"), GLastTrackedTask, TrackedTask);
        FGenericCrashContext::SetGameData(TEXT("FPSGAME.Frame"), LexToString(GFrameCounter));

        FString EnsureCopy;
        {
            FScopeLock Lock(&GEnsureMutex);
            EnsureCopy = GLastEnsureText;
        }
        PublishSnapshot(MapName, NetMode, PlayerPos, ActiveWeapon, TrackedTask, EnsureCopy, Now);
    }

    void WriteUtf8TextDirect(IPlatformFile& Disk, const FString& FilePath, const FString& Content)
    {
        const FString Dir = FPaths::GetPath(FilePath);
        if (!Dir.IsEmpty())
        {
            Disk.CreateDirectoryTree(*Dir);
        }
        if (TUniquePtr<IFileHandle> Handle{Disk.OpenWrite(*FilePath, false, false)})
        {
            FTCHARToUTF8 Utf8(*Content);
            static const uint8 Bom[3] = { 0xEF, 0xBB, 0xBF };
            Handle->Write(Bom, sizeof(Bom));
            if (Utf8.Length() > 0)
            {
                Handle->Write(reinterpret_cast<const uint8*>(Utf8.Get()), Utf8.Length());
            }
            Handle->Flush(true);
        }
    }

    void WriteCrashSummaryOnce(const TCHAR* TriggerName)
    {
        if (GSummaryWritten.exchange(true, std::memory_order_acq_rel))
        {
            return;
        }

        const FCrashContextSnapshot& Snap = GSnapshots[GActiveSnapshot.load(std::memory_order_acquire)];
        const FDateTime NowLocal = FDateTime::Now();
        const FDateTime NowUtc = FDateTime::UtcNow();

        static ANSICHAR StackBuf[32768];
        StackBuf[0] = '\0';
        FPlatformStackWalk::StackWalkAndDump(StackBuf, UE_ARRAY_COUNT(StackBuf), 1);

        FString Report;
        Report.Reserve(16384);
        Report += TEXT("============================================================\n");
        Report += TEXT("FPSGAME Crash Diagnostic Summary\n");
        Report += TEXT("============================================================\n");
        Report += FString::Printf(TEXT("LocalTime     : %s\n"), *NowLocal.ToString(TEXT("%Y-%m-%d %H:%M:%S")));
        Report += FString::Printf(TEXT("UtcTime       : %s\n"), *NowUtc.ToIso8601());
        Report += FString::Printf(TEXT("Trigger       : %s\n"), TriggerName ? TriggerName : TEXT("Unknown"));
        Report += FString::Printf(TEXT("QALabel       : %s\n"), Snap.QALabel);
        Report += FString::Printf(TEXT("QAIdentity    : %s\n"), Snap.QAIdentity);
        Report += FString::Printf(TEXT("BuildConfig   : %s\n"), Snap.BuildConfig);
        Report += FString::Printf(TEXT("CommandLine   : %s\n"), FCommandLine::Get());
        Report += FString::Printf(TEXT("UptimeSec     : %.1f (Frame %llu)\n"), Snap.UptimeSeconds, Snap.FrameNumber);
        Report += TEXT("\n--- Gameplay Context Snapshot ---\n");
        Report += FString::Printf(TEXT("Map           : %s\n"), Snap.MapName);
        Report += FString::Printf(TEXT("NetMode       : %s\n"), Snap.NetMode);
        Report += FString::Printf(TEXT("PlayerPos     : %s\n"), Snap.PlayerPos);
        Report += FString::Printf(TEXT("ActiveWeapon  : %s\n"), Snap.ActiveWeapon);
        Report += FString::Printf(TEXT("TrackedTask   : %s\n"), Snap.TrackedTask);
        if (Snap.LastEnsure[0] != TEXT('\0'))
        {
            Report += FString::Printf(TEXT("LastEnsure    : %s\n"), Snap.LastEnsure);
        }
        if (Snap.SymbolDir[0] != TEXT('\0'))
        {
            Report += FString::Printf(TEXT("LocalSymbols  : %s\n"), Snap.SymbolDir);
        }

        Report += TEXT("\n--- Error / Exception ---\n");
        if (GErrorExceptionDescription[0] != TEXT('\0'))
        {
            Report += FString::Printf(TEXT("%s\n"), GErrorExceptionDescription);
        }
        if (GErrorHist[0] != TEXT('\0'))
        {
            Report += FString::Printf(TEXT("%s\n"), GErrorHist);
        }

        Report += TEXT("\n--- Captured CallStack ---\n");
        Report += ANSI_TO_TCHAR(StackBuf);
        Report += TEXT("\n\n--- Next Step ---\n");
        Report += FString::Printf(TEXT("LogDir        : %s\n"), *FPaths::ConvertRelativePathToFull(FPaths::ProjectLogDir()));
        Report += FString::Printf(TEXT("CrashesDir    : %s\n"), *FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir() / TEXT("Crashes")));
        Report += TEXT("OfflineTool   : powershell -File Tools/Build/QA/Inspect-QACrash.ps1\n");

        IPlatformFile& Disk = IPlatformFile::GetPlatformPhysical();
        const FString LogDir = FPaths::ConvertRelativePathToFull(FPaths::ProjectLogDir());
        const FString CrashDir = FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir() / TEXT("Crashes"));
        const FString Stamp = NowLocal.ToString(TEXT("%Y%m%d-%H%M%S"));

        WriteUtf8TextDirect(Disk, LogDir / TEXT("LastCrashSummary.txt"), Report);
        WriteUtf8TextDirect(Disk, CrashDir / FString::Printf(TEXT("CrashSummary_%s.txt"), *Stamp), Report);
    }

    void OnSystemError()
    {
        WriteCrashSummaryOnce(TEXT("OnHandleSystemError"));
    }

    void OnShutdownAfterError()
    {
        WriteCrashSummaryOnce(TEXT("OnShutdownAfterError"));
    }

    void OnSystemEnsure()
    {
        // May run on any thread; read only the lock-free published snapshot.
        const FCrashContextSnapshot& Snap = GSnapshots[GActiveSnapshot.load(std::memory_order_acquire)];
        const FString Stamp = FDateTime::Now().ToString(TEXT("%H:%M:%S"));
        const FString Info = FString::Printf(TEXT("%s @ %s (Frame %llu)"), *Stamp, Snap.MapName, static_cast<unsigned long long>(GFrameCounter));
        {
            FScopeLock Lock(&GEnsureMutex);
            GLastEnsureText = Info;
        }
        FGenericCrashContext::SetGameData(TEXT("FPSGAME.LastEnsure"), Info);
    }
}

void FFPSCrashDiagnostics::Startup()
{
    if (GStarted)
    {
        return;
    }
    GStarted = true;
    GSummaryWritten.store(false, std::memory_order_release);
    GStartPlatformSeconds = FPlatformTime::Seconds();
    GLastRefreshPlatformSeconds = -10.0;

    DetectQAIdentityAndSymbolPath();
    SampleGameplayContext(true);

    GSystemErrorHandle = FCoreDelegates::OnHandleSystemError.AddStatic(&OnSystemError);
    GShutdownErrorHandle = FCoreDelegates::OnShutdownAfterError.AddStatic(&OnShutdownAfterError);
    GSystemEnsureHandle = FCoreDelegates::OnHandleSystemEnsure.AddStatic(&OnSystemEnsure);

    GDumpCrashContextCmd = IConsoleManager::Get().RegisterConsoleCommand(
        TEXT("fps.diag.DumpCrashContext"),
        TEXT("Log the current FPSGAME crash context snapshot without crashing."),
        FConsoleCommandDelegate::CreateLambda([]()
        {
            SampleGameplayContext(true);
            const FCrashContextSnapshot& Snap = GSnapshots[GActiveSnapshot.load(std::memory_order_acquire)];
            UE_LOG(LogFPSCrashDiag, Display,
                TEXT("CrashContext QA=%s (%s) Config=%s Map=%s Net=%s Pos=(%s) Weapon=%s Task=%s Symbols=%s"),
                Snap.QALabel, Snap.QAIdentity, Snap.BuildConfig, Snap.MapName, Snap.NetMode,
                Snap.PlayerPos, Snap.ActiveWeapon, Snap.TrackedTask,
                Snap.SymbolDir[0] ? Snap.SymbolDir : TEXT("<none>"));
        }),
        ECVF_Default);
}

void FFPSCrashDiagnostics::Tick()
{
    if (!GStarted)
    {
        return;
    }
    SampleGameplayContext(false);
}

void FFPSCrashDiagnostics::Shutdown()
{
    if (!GStarted)
    {
        return;
    }
    GStarted = false;
    if (GDumpCrashContextCmd)
    {
        IConsoleManager::Get().UnregisterConsoleObject(GDumpCrashContextCmd);
        GDumpCrashContextCmd = nullptr;
    }
    if (GSystemErrorHandle.IsValid())
    {
        FCoreDelegates::OnHandleSystemError.Remove(GSystemErrorHandle);
        GSystemErrorHandle.Reset();
    }
    if (GShutdownErrorHandle.IsValid())
    {
        FCoreDelegates::OnShutdownAfterError.Remove(GShutdownErrorHandle);
        GShutdownErrorHandle.Reset();
    }
    if (GSystemEnsureHandle.IsValid())
    {
        FCoreDelegates::OnHandleSystemEnsure.Remove(GSystemEnsureHandle);
        GSystemEnsureHandle.Reset();
    }
}
