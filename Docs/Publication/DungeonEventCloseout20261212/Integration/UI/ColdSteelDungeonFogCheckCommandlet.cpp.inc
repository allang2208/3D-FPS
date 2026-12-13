// Source/FPSGAME/UI/ColdSteelDungeonFogCheckCommandlet.cpp | UTF-8 LF SHA-256: 31718132e514c7fa9dabd1008bc5b3fc9502763779a8ff87e90b50d8769d0a65

// L17-L21
int32 UColdSteelDungeonFogCheckCommandlet::Main(const FString& Params)
{
#if WITH_EDITOR
    if (FParse::Param(*Params,TEXT("EventSettlement"))) return CheckEventSettlement();
    if (FParse::Param(*Params,TEXT("NetworkLifecycle"))) return CheckNetworkLifecycle();
