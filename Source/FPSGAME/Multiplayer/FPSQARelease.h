#pragma once

#include "GenericPlatform/GenericPlatformFile.h"
#include "HAL/PlatformMisc.h"
#include "HAL/PlatformProcess.h"
#include "Misc/Crc.h"
#include "Misc/MessageDialog.h"
#include "Misc/NetworkVersion.h"
#include "Misc/Paths.h"

// Only included in the packaged QA Game target. Use physical sibling files, never
// a pak lookup, a profile or a command line supplied by the joining client.
namespace FPSQARelease
{
    inline void RejectIdentity()
    {
        // An incomplete copy is an installation problem, not a crash or a new character.
        FMessageDialog::Open(EAppMsgType::Ok, FText::FromString(
            TEXT("QA 版本文件缺失或损坏。请运行 Update.cmd 核对版本，保留原存档并联系房主。")));
        FPlatformMisc::RequestExit(true, TEXT("FPSQARelease::InvalidIdentity"));
    }

    inline bool IsPositiveNumber(const FString& Value, int32 Limit)
    {
        if (Value.IsEmpty() || Value.Len() > 10 || Value[0] == '0') return false;
        int64 Number = 0;
        for (TCHAR C : Value)
        {
            if (C < '0' || C > '9') return false;
            Number = Number * 10 + (C - '0');
        }
        return Number > 0 && Number <= Limit;
    }

    inline void Register()
    {
        IPlatformFile& Disk = IPlatformFile::GetPlatformPhysical();
        const FString Bin = FPlatformProcess::BaseDir();
        // Share reads between players, but not the updater's exclusive writer.
        static TUniquePtr<IFileHandle> Lease(Disk.OpenRead(*(Bin / TEXT("QA.session")), false));
        uint8 Ready = 0;
        if (!Lease || Lease->Size() != 1 || !Lease->Read(&Ready, 1) || Ready != '1')
        {
            FMessageDialog::Open(EAppMsgType::Ok, FText::FromString(
                TEXT("QA 更新正在进行或上次未完成。请退出游戏并重新运行更新。")));
            FPlatformMisc::RequestExit(true, TEXT("FPSQARelease::UpdatePending"));
            return;
        }

        TUniquePtr<IFileHandle> Marker(Disk.OpenRead(*(Bin / TEXT("FPSGAME.qa")), false));
        ANSICHAR Bytes[128] = {};
        const int64 Length = Marker ? Marker->Size() : 0;
        if (Length <= 0 || Length >= 128 || !Marker->Read(reinterpret_cast<uint8*>(Bytes), Length))
        {
            RejectIdentity();
            return;
        }

        const FString Identity(ANSI_TO_TCHAR(Bytes));
        TArray<FString> Parts;
        FGuid Release;
        Identity.ParseIntoArray(Parts, TEXT("."), false);
        if (Identity.Len() != Length || Parts.Num() != 5 || Parts[0] != TEXT("FPSQA1")
            || !IsPositiveNumber(Parts[1], 999999) || !IsPositiveNumber(Parts[2], MAX_int32)
            || !IsPositiveNumber(Parts[3], MAX_int32)
            || !FGuid::ParseExact(Parts[4], EGuidFormats::Digits, Release) || !Release.IsValid())
        {
            RejectIdentity();
            return;
        }

        // Add to the existing handshake (including HillsContent), don't replace it.
        // Even two rebuilds with the same display number get different release IDs.
        const int32 Revision = static_cast<int32>(FCrc::StrCrc32(*Identity) & 0x7fffffffU);
        FNetworkVersion::RegisterNetworkCustomVersion(
            FGuid(0xAD08D568, 0x19184B86, 0xAFBD032D, 0x0626589C),
            Revision, Revision, TEXT("FPSQARelease"));
        UE_LOG(LogTemp, Display, TEXT("FPSGAME QA release %s"), *Identity);
    }
}
