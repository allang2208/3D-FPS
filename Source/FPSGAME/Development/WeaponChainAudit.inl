// Opt-in, editor-only regression coverage. No maps, profiles or asset saves.
#if WITH_EDITOR
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "../Weapons/QBZ191HeatComponent.h"
#include "../Weapons/QBZ191VentComponent.h"
#include "../Combat/WeaponDamageTypes.h"
#include "Misc/FileHelper.h"

namespace WeaponChainAudit
{
static int32 Run()
{
    FString Result;
    int32 Failed=0;
    auto Check=[&](bool Ok,const FString& Label)
    {
        Result+=(Ok?TEXT("PASS  "):TEXT("FAIL  "))+Label+TEXT("\n");
        if(!Ok)++Failed;
    };

    auto Compare=[&](const TCHAR* Original,const TCHAR* Fitted)
    {
        const auto* Base=LoadObject<USkeletalMesh>(nullptr,Original);
        const auto* Mesh=LoadObject<USkeletalMesh>(nullptr,Fitted);
        Check(Base && Mesh,Fitted);
        if(!Base || !Mesh)return;
        const auto& A=Base->GetRefSkeleton();
        const auto& B=Mesh->GetRefSkeleton();
        int32 Changed=0;
        for(int32 I=0;I<A.GetRawBoneNum();++I)
        {
            if(I>=B.GetRawBoneNum() || A.GetBoneName(I)!=B.GetBoneName(I) ||
               A.GetParentIndex(I)!=B.GetParentIndex(I) ||
               !A.GetRawRefBonePose()[I].Equals(B.GetRawRefBonePose()[I],.0001))++Changed;
        }
        Check(Changed==0 && A.GetRawBoneNum()==B.GetRawBoneNum(),FString::Printf(
            TEXT("bones factory=%d fitted=%d changed=%d"),A.GetRawBoneNum(),B.GetRawBoneNum(),Changed));
        FString Levels;
        float Last=FLT_MAX;
        bool Valid=Mesh->GetLODNum()>=3;
        for(int32 I=0;I<Mesh->GetLODNum();++I)
        {
            const auto* Info=Mesh->GetLODInfo(I);
            const float Size=Info?Info->ScreenSize.Default:-1.f;
            Levels+=FString::Printf(TEXT(" %.5f"),Size);
            Valid&=Size>0.f && Size<Last;
            Last=Size;
        }
        Check(Valid,TEXT("LOD screen thresholds")+Levels);
    };
    Compare(HK416HeavyHydraulic::FactoryMeshPath,HK416HeavyHydraulic::MeshPath);
    Compare(HK416HeavyHydraulic::FactoryMeshPath,HK416SilentHunter::MeshPath);
    Compare(QBZ191Obsidian::Factory,QBZ191Obsidian::Mesh);
    Compare(QBZ191Obsidian::Factory,QBZ191Argent::Mesh);
    Check(!HK416HeavyHydraulic::HasFullPressure(5)&&HK416HeavyHydraulic::HasFullPressure(6),TEXT("pressure gate"));
    Check(QBZ191Obsidian::ResolveStock(QBZ191Obsidian::LegacyStock)==QBZ191Obsidian::Stock,TEXT("legacy stock alias"));

    // Only this transient preview world's clock advances. No gameplay starts.
    UWorld* W=UWorld::CreateWorld(EWorldType::EditorPreview,false);
    auto* Owner=W?W->SpawnActor<AActor>():nullptr;
    Check(Owner && Owner->HasAuthority(),TEXT("transient authority fixture"));
    if(Owner)
    {
        auto* Vent=NewObject<UQBZ191VentComponent>(Owner);
        auto* Heat=NewObject<UQBZ191HeatComponent>(Owner);
        const FString A=TEXT("fixture_a"), B=TEXT("fixture_b");
        W->TimeSeconds=10.;
        Vent->Equip(A);
        for(int32 K=0;K<5;++K)Vent->ConfirmedKill(A);
        W->TimeSeconds=36.;
        Vent->ConfirmedKill(A);
        W->TimeSeconds=65.9;
        Check(Vent->StacksFor(A)==5 && Vent->StacksFor(B)==0,TEXT("cap refresh and isolation"));
        W->TimeSeconds=66.;
        Check(Vent->StacksFor(A)==4,TEXT("one drop at 30 seconds"));
        Vent->Equip(B);
        Vent->ConfirmedKill(A);
        Check(Vent->StacksFor(B)==0,TEXT("delayed kill does not credit replacement"));
        Vent->Equip(A);
        Check(Vent->StacksFor(A)==5,TEXT("holstered kill credited to source"));
        W->TimeSeconds=216.;
        Check(Vent->StacksFor(A)==0,TEXT("all five stacks decay on shared clock"));
        Heat->Equip(A);
        for(uint32 I=1;I<=20;++I)
        {
            bool bOverload=false;
            const uint8 Points=Heat->Commit(A,I,&bOverload);
            Check(Points==I*5 && bOverload==(I==20) && UQBZ191HeatComponent::ExtraTargets(Points)==0,
                  FString::Printf(TEXT("thermal sequence %u"),I));
        }
        Check(FMath::IsNearlyEqual(Heat->IntervalScale(A), UQBZ191HeatComponent::FastestIntervalScaleValue, 1e-4), TEXT("full heat +50% RoF"));
        Heat->Equip(B);
        Check(Heat->Commit(A,21)==0 && Heat->Commit(B,22)==5,TEXT("no cross-weapon heat"));
        // 5s holstered: 4s CoolAfter + 1s * 10/s cooling = 100 - 10 = 90 (>=85 hysteresis -> still overloaded!); next shot +5 = 95
        W->TimeSeconds=221.;
        Heat->Equip(A);
        bool bStillOverloaded=false;
        Check(Heat->Commit(A,23,&bStillOverloaded)==95 && bStillOverloaded, TEXT("holstered clock cooling & hysteresis hold"));
        // 6s idle from 95: 4s CoolAfter + 2s * 10/s = 75 (<85 -> overload exited cleanly!)
        W->TimeSeconds=227.;
        Check(!Heat->IsOverloadActive(), TEXT("overload hysteresis exit below 85"));
        FWeaponDamageParts Damage{100,20,40,10};
        UQBZ191VentComponent::ApplyPhysical(Damage,5);
        Check(Damage.BasePhysical==125 && Damage.AddedPhysical==50 && Damage.BaseMagic==20 && Damage.AddedMagic==10,
              TEXT("overload applies once to physical channels"));
    }
    if(W)W->DestroyWorld(false);
    const FString Out=FPaths::ProjectDir()/TEXT("Work/WeaponChainCloseout_20261218");
    IFileManager::Get().MakeDirectory(*Out,true);
    if(!FFileHelper::SaveStringToFile(Result,*(Out/TEXT("contract.txt")),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM))return 2;
    UE_LOG(LogTemp,Display,TEXT("WeaponChainAudit failures=%d"),Failed);
    return Failed?1:0;
}
}
#endif
