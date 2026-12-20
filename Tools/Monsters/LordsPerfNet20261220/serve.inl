// Injected inside the private fixture's GameMode::Tick; all game actions below
// go through normal replication, actor damage and interaction dispatch.
if(LordWire::Enabled())
{
    Super::Tick(Delta);
    using namespace LordWire;
    UWorld* W=GetWorld();
    static TArray<TWeakObjectPtr<AFPSGAMEPlayerController>> Players;
    static TWeakObjectPtr<AChestSerpentElite> Snake;
    static TArray<TWeakObjectPtr<AShadowWidowLord>> Lords;
    static bool Setup=false,Spawned=false,Launched=false,Logged=false;
    if(!Setup)
    {
        Players.Reset();
        for(auto It=W->GetPlayerControllerIterator();It;++It)
            if(auto* PC=Cast<AFPSGAMEPlayerController>(It->Get());PC&&!PC->IsLocalController()&&PC->GetPawn()&&PC->GetPlayerState<AColdSteelPlayerState>())Players.Add(PC);
        if(Players.Num()!=2)return;
        auto* Model=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
        if(!Model)return;
        AActor* Floor=W->SpawnActor<AActor>();
        auto* Box=NewObject<UBoxComponent>(Floor);
        Floor->SetRootComponent(Box);Box->InitBoxExtent(FVector(4000,4000,10));
        Box->SetCollisionObjectType(ECC_WorldStatic);Box->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);Box->SetCollisionResponseToAllChannels(ECR_Block);
        Box->RegisterComponent();Floor->SetActorLocation(FVector(0,0,-10));
        auto* Local=W->GetFirstPlayerController();
        if(Local&&Local->IsLocalController()&&Local->GetPawn())
        {
            Local->GetPawn()->SetActorLocation(FVector(-2600,0,110));Local->GetPawn()->SetActorEnableCollision(false);
        }
        for(int I=0;I<2;++I)
        {
            auto* PC=Players[I].Get();auto* Player=CastChecked<AFPSGAMECharacter>(PC->GetPawn());auto* PS=PC->GetPlayerState<AColdSteelPlayerState>();
            auto S=Model->Snapshot();S.Items.Reset();S.ActiveWeaponSlot=6;S.DungeonRun={};S.ActiveProductionTool.Reset();
            S.NetworkProfileId=FGuid::NewGuid();
            auto Gun=Model->CreateItem(TEXT("ue_qbz191"));Gun.Place=1;Gun.Cell=6;Gun.InstanceId=TEXT("LordsQbz");Gun.Magazine=25;Gun.LoadedAmmoType=TEXT("ammo_58");S.Items.Add(Gun);
            PS->ShadowModel=Model->CreateShadowModel(S);PS->ShadowModel->CurrentPawn=Player;Player->NetShadowProfile=PS->ShadowModel;Player->ApplyColdSteelProfile(PS->ShadowModel);
            Player->GetCharacterMovement()->DisableMovement();Player->GetCharacterMovement()->SetComponentTickEnabled(false);
            Player->SetActorLocationAndRotation(FVector(-155.,I?56.:-56.,100.),FRotator::ZeroRotator,false,nullptr,ETeleportType::TeleportPhysics);
            Player->SetActorTickEnabled(false);Player->ForceNetUpdate();Aim(PC,BoxAt);
            Log(FString::Printf(TEXT("PLAYER %s id=%d weapon=%s"),*PC->GetName(),PS->GetPlayerId(),*Player->GetActiveWeaponInstance()));
        }
        FActorSpawnParameters Options;Options.bDeferConstruction=true;
        Options.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
        Options.CustomPreSpawnInitialization=[](AActor* A){CastChecked<ACharacter>(A)->AutoPossessAI=EAutoPossessAI::Disabled;};
        const FTransform Location(FRotator(0.,180.,0.),FVector(0.,0.,105.));
        auto* C=W->SpawnActor<AChestSerpentElite>(AChestSerpentElite::StaticClass(),Location,Options);
        if(!C||!C->PrepareClosedSpawn()){Log(TEXT("FAIL closed initialisation"));FPlatformMisc::RequestExit(false);return;}
        C->FinishSpawning(Location);C->bAlwaysRelevant=true;StopAI(C);Snake=C;
        for(int I=0;I<3;++I)
        {
            const FTransform X(FRotator(0.,180.,0.),I==0?FVector(825,-230,114):I==1?FVector(355,425,114):FVector(1170,958,114));
            auto* B=W->SpawnActor<AShadowWidowLord>(AShadowWidowLord::StaticClass(),X,Options);
            if(!B||!B->PreparePresentation()){Log(TEXT("FAIL widow initialisation"));FPlatformMisc::RequestExit(false);return;}
            B->FinishSpawning(X);B->bAlwaysRelevant=true;StopAI(B);Lords.Add(B);
        }
        Setup=true;Lag(W);
    }
    if(!Zero)
    {
        if(Snake.IsValid())StopAI(Snake.Get());
        for(auto& Ref:Players)if(Ref.IsValid())Aim(Ref.Get(),BoxAt);
        if(!IFileManager::Get().FileExists(*(Path()/TEXT("shot.ready")))||
           !IFileManager::Get().FileExists(*(Path()/TEXT("ally.ready"))))return;
        Zero=Clock()+3.;
        FFileHelper::SaveStringToFile(FString::Printf(TEXT("%.6f"),Zero),*(Path()/TEXT("clock")),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
        Log(TEXT("HOST_CLOCK"));
    }
    const double T=Clock()-Zero;
    if(!Players[0].IsValid()||!Players[1].IsValid()){if(T<13.0)Log(TEXT("FAIL disconnected early"));FPlatformMisc::RequestExit(false);return;}
    Watch(W,true);
    if(Snake.IsValid())StopAI(Snake.Get());
    if(T<4.5)
    {
        for(auto& Ref:Players)Aim(Ref.Get(),BoxAt);
    }
    if(!Spawned&&T>=5.)
    {
        Spawned=true;
        if(Snake.IsValid()){Snake->SetActorLocation(FVector(-1330,-900,110));Snake->ForceNetUpdate();}
        for(int I=0;I<2;++I)
        {
            auto* PC=Players[I].Get();APawn* Player=PC->GetPawn();
            Player->SetActorLocation(FVector(0.,I?230.:-230.,100.),false,nullptr,ETeleportType::TeleportPhysics);Player->ForceNetUpdate();
        }
    }
    if(T>=5.&&Lords[0].IsValid())
    {
        auto* A=Lords[0].Get();
        for(auto& Ref:Players)Aim(Ref.Get(),A->GetMesh()->GetSocketLocation(TEXT("SW_Plumb"))+A->GetActorForwardVector()*6.8-FVector::UpVector*3.5);
    }
    if(!Launched&&T>=8.)
    {
        Launched=true;
        for(int I=0;I<3;++I)
        {
            auto* B=Lords[I].Get();APawn* Target=Players[I?1:0]->GetPawn();
            bool OK=B->Combat->TryAttack(Target);
            Log(FString::Printf(TEXT("REQUEST index=%d accepted=%d"),I,OK));
        }
    }
    if(T>=13.&&!Logged)
    {
        Logged=true;
        for(auto& Ref:Players)
        {
            auto* PS=Ref->GetPlayerState<AColdSteelPlayerState>();
            Log(FString::Printf(TEXT("FINAL_PLAYER id=%d ping=%.1f remaining=%d"),PS->GetPlayerId(),PS->GetPingInMilliseconds(),PS->ShadowModel->Equipped()?PS->ShadowModel->Equipped()->Magazine:-1));
        }
        Log(TEXT("HOST_DONE"));
    }
    if(T>17.)FPlatformMisc::RequestExit(false);
    return;
}
