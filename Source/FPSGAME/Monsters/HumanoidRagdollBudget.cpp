#include "HumanoidRagdollBudget.h"
#include "BlueCrystalResearcher.h"
#include "BlueCrystalKnight.h"
#include "GantryWinchJuggernautBoss.h"
#include "ChainWatcherMonster.h"
#include "ForestWolfMonster.h"
#include "LoadbearerLord.h"
#include "HumanoidKnockdownComponent.h"
#include "LanternHuskMonster.h"
#include "MonsterCorpseMeshComponent.h"
#include "MonsterCorpseRagdollComponent.h"
#include "HundredEyedSlagMonster.h"
#include "M14SoftBodyDeath.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"

static TAutoConsoleVariable<int32> CVarHumanoidRagdolls(TEXT("fps.MonsterRagdoll.MaxActive"),8,TEXT("Maximum simultaneously simulated humanoid/corpse budget clients."));
static TAutoConsoleVariable<int32> CVarHumanoidBodies(TEXT("fps.MonsterRagdoll.MaxBodies"),128,TEXT("Maximum active rigid bodies in the shared humanoid/corpse budget."));
static TAutoConsoleVariable<int32> CVarHumanoidCorpses(TEXT("fps.MonsterRagdoll.MaxCorpses"),4,TEXT("Admission cap for new corpse simulations. Already airborne living ragdolls retain their slot if killed."));

bool UHumanoidRagdollBudget::Acquire(UObject* Candidate, int32 BodyCount, bool bCorpse)
{
    if (!Candidate || (!Cast<UHumanoidKnockdownComponent>(Candidate) &&
        !Cast<UMonsterCorpseRagdollComponent>(Candidate) && !Cast<AHundredEyedSlagMonster>(Candidate) &&
        !Cast<UM14SoftBodyDeathComponent>(Candidate) && !Cast<ABlueCrystalResearcher>(Candidate) && !Cast<ABlueCrystalKnight>(Candidate) &&
        !Cast<AGantryWinchJuggernautBoss>(Candidate) && !Cast<ALanternHuskMonster>(Candidate) && !Cast<AChainWatcherMonster>(Candidate) &&
        !Cast<ALoadbearerLord>(Candidate) && !Cast<AForestWolfMonster>(Candidate))) return false;
    Active.RemoveAll([](const auto& Entry){ return !Entry.IsValid(); });
    if (Active.Contains(Candidate)) return true;
    auto Fits = [&]()
    {
        int32 Bodies=BodyCount, Corpses=bCorpse?1:0;
        for (const auto& Entry:Active)
        {
            if (const auto* Humanoid=Cast<UHumanoidKnockdownComponent>(Entry.Get()))
            { Bodies+=Humanoid->SimulatedBodyCount(); Corpses+=Humanoid->IsCorpse()?1:0; }
            else if (const auto* Corpse=Cast<UMonsterCorpseRagdollComponent>(Entry.Get()))
            { Bodies+=Corpse->SimulatedBodyCount(); ++Corpses; }
            else if (const auto* Slag=Cast<AHundredEyedSlagMonster>(Entry.Get()))
            { Bodies+=Slag->SimulatedBodyCount(); ++Corpses; }
            else if (const auto* Soft=Cast<UM14SoftBodyDeathComponent>(Entry.Get()))
            { Bodies+=Soft->SimulatedBodyCount(); ++Corpses; }
            else if (const auto* Researcher=Cast<ABlueCrystalResearcher>(Entry.Get()))
            { Bodies+=Researcher->SimulatedBodyCount(); ++Corpses; }
            else if (const auto* Knight=Cast<ABlueCrystalKnight>(Entry.Get()))
            { Bodies+=Knight->SimulatedBodyCount(); ++Corpses; }
            else if (const auto* Juggernaut=Cast<AGantryWinchJuggernautBoss>(Entry.Get()))
            { Bodies+=Juggernaut->SimulatedBodyCount(); ++Corpses; }
            else if (const auto* Husk=Cast<ALanternHuskMonster>(Entry.Get()))
            { Bodies+=Husk->SimulatedBodyCount(); ++Corpses; }
            else if (const auto* Watcher=Cast<AChainWatcherMonster>(Entry.Get()))
            { Bodies+=Watcher->SimulatedBodyCount(); ++Corpses; }
            else if (const auto* Bearer=Cast<ALoadbearerLord>(Entry.Get()))
            { Bodies+=Bearer->SimulatedBodyCount(); ++Corpses; }
            else if (const auto* Wolf=Cast<AForestWolfMonster>(Entry.Get()))
            { Bodies+=Wolf->SimulatedBodyCount(); ++Corpses; }
        }
        return Active.Num()<FMath::Max(0,CVarHumanoidRagdolls.GetValueOnGameThread()) &&
            Bodies<=FMath::Max(0,CVarHumanoidBodies.GetValueOnGameThread()) &&
            (!bCorpse || Corpses<=FMath::Max(0,CVarHumanoidCorpses.GetValueOnGameThread()));
    };
    if (!Fits() && !bCorpse)
    {
        // A live control may retire a grounded corpse, never another airborne/live body.
        const auto Retire=Active;
        for (const auto& Entry:Retire)
        {
            if (auto* Humanoid=Cast<UHumanoidKnockdownComponent>(Entry.Get()))
            { if (Humanoid->CanReleaseCorpseBudget()) Humanoid->FreezeForBudget(); }
            else if (auto* Corpse=Cast<UMonsterCorpseRagdollComponent>(Entry.Get()))
            { if (Corpse->CanReleaseCorpseBudget()) Corpse->FreezeForBudget(); }
            else if (auto* Slag=Cast<AHundredEyedSlagMonster>(Entry.Get()))
            { if (Slag->CanReleaseCorpseBudget()) Slag->FreezeForBudget(); }
            else if (auto* Soft=Cast<UM14SoftBodyDeathComponent>(Entry.Get()))
            { if (Soft->CanReleaseCorpseBudget()) Soft->FreezeForBudget(); }
            else if (auto* Researcher=Cast<ABlueCrystalResearcher>(Entry.Get()))
            { if (Researcher->CanReleaseCorpseBudget()) Researcher->FreezeForBudget(); }
            else if (auto* Knight=Cast<ABlueCrystalKnight>(Entry.Get()))
            { if (Knight->CanReleaseCorpseBudget()) Knight->FreezeForBudget(); }
            else if (auto* Juggernaut=Cast<AGantryWinchJuggernautBoss>(Entry.Get()))
            { if (Juggernaut->CanReleaseCorpseBudget()) Juggernaut->FreezeForBudget(); }
            else if (auto* Husk=Cast<ALanternHuskMonster>(Entry.Get()))
            { if (Husk->CanReleaseCorpseBudget()) Husk->FreezeForBudget(); }
            else if (auto* Watcher=Cast<AChainWatcherMonster>(Entry.Get()))
            { if (Watcher->CanReleaseCorpseBudget()) Watcher->FreezeForBudget(); }
            else if (auto* Bearer=Cast<ALoadbearerLord>(Entry.Get()))
            { if (Bearer->CanReleaseCorpseBudget()) Bearer->FreezeForBudget(); }
            else if (auto* Wolf=Cast<AForestWolfMonster>(Entry.Get()))
            { if (Wolf->CanReleaseCorpseBudget()) Wolf->FreezeForBudget(); }
            if (Fits()) break;
        }
    }
    if (!Fits()) return false;
    Active.Add(Candidate);
    return true;
}

void UHumanoidRagdollBudget::Release(UObject* Candidate)
{
    Active.RemoveAll([Candidate](const auto& Entry){return !Entry.IsValid() || Entry.Get()==Candidate;});
}

void UHumanoidRagdollBudget::RegisterFrozenMesh(USkinnedMeshComponent* Mesh)
{
    if (!Mesh || GetWorld()->GetNetMode() == NM_DedicatedServer) return;
    Mesh->SetForcedLOD(0);
    if (Mesh->GetNumLODs() <= 1 && !Cast<UMonsterCorpseMeshComponent>(Mesh)) return;
    FrozenSince.FindOrAdd(Mesh,GetWorld()->GetTimeSeconds());
    FrozenMeshes.AddUnique(Mesh);
    if (!GetWorld()->GetTimerManager().IsTimerActive(FrozenLODTimer))
        GetWorld()->GetTimerManager().SetTimer(FrozenLODTimer, this,
            &UHumanoidRagdollBudget::UpdateFrozenLODs, .5f, true);
}

void UHumanoidRagdollBudget::UpdateFrozenLODs()
{
    FrozenMeshes.RemoveAll([this](const auto& Entry)
    {
        const auto* Mesh = Entry.Get();
        const bool Remove=!Mesh || Mesh->IsComponentTickEnabled() || Mesh->IsSimulatingPhysics();
        if(Remove)
        {
            FrozenSince.Remove(Entry);
            if(auto* Body=Cast<UMonsterCorpseMeshComponent>(Entry.Get()))Body->RestoreFrozenSkeletalMesh();
        }
        return Remove;
    });
    // Bound work after large simultaneous kills; offscreen bodies keep the full snapshot.
    TArray<FVector,TInlineAllocator<4>> Views;
    for (auto It=GetWorld()->GetPlayerControllerIterator();It;++It)
        if(const auto* PC=It->Get();PC && PC->IsLocalController())
        {FVector Loc;FRotator Rot;PC->GetPlayerViewPoint(Loc,Rot);Views.Add(Loc);}
    bool AttemptedThisUpdate=false;
    const double Now=GetWorld()->GetTimeSeconds();
    const int32 Work=FMath::Min(16,FrozenMeshes.Num());
    for (int32 I=0;I<Work;++I)
    {
        FrozenCursor%=FrozenMeshes.Num();
        auto* Mesh = FrozenMeshes[FrozenCursor++].Get();
        if(auto* Body=Cast<UMonsterCorpseMeshComponent>(Mesh);Body && !Views.IsEmpty())
        {
            double DistSq=DBL_MAX;
            for(const auto& View:Views)DistSq=FMath::Min(DistSq,Mesh->Bounds.GetBox().ComputeSquaredDistanceToPoint(View));
            if(Body->HasFrozenStaticMesh())
            {
                if(DistSq>FMath::Square(1800.))continue;
                Body->RestoreFrozenSkeletalMesh();
                FrozenSince.FindOrAdd(Mesh)=Now;
            }
            else if(!AttemptedThisUpdate && DistSq>FMath::Square(2200.) && Now-FrozenSince.FindRef(Mesh)>=3.)
            {
                AttemptedThisUpdate=true;
                FrozenSince.FindOrAdd(Mesh)=Now;
                if(Body->TryBuildFrozenStaticMesh())continue;
            }
        }
        if(!Mesh->WasRecentlyRendered(.6f))continue;
        if (!Mesh->UpdateLODStatus()) continue;
        // Poseable soft corpses already hold every render-bone transform and
        // must not restart animation or the solver when the distance changes.
        if (auto* SkeletalMesh = Cast<USkeletalMeshComponent>(Mesh))
        {
            SkeletalMesh->bEnableUpdateRateOptimizations = false;
            SkeletalMesh->TickAnimation(0.f, false);
        }
        Mesh->RefreshBoneTransforms();
        if (auto* Body = Cast<UMonsterCorpseMeshComponent>(Mesh))
            Body->BeginFrozenShadowCaching();
    }
    if (FrozenMeshes.IsEmpty()) GetWorld()->GetTimerManager().ClearTimer(FrozenLODTimer);
}

void UHumanoidRagdollBudget::Deinitialize()
{
    GetWorld()->GetTimerManager().ClearTimer(FrozenLODTimer);
    FrozenMeshes.Reset(); Active.Reset();
    Super::Deinitialize();
}
