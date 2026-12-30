// Included in MonsterSpacingAuditCommandlet.cpp. No maps, saves or real players.
namespace MonsterStrideReview
{
using MonsterMeleeSpacing::EStep;
struct FRoute
{
    EStep Style;
    float Time;
    bool bNativeClock=false;
};
static bool Route(FName Id,FRoute& Out)
{
    // Melee forms only. Exercise the actual loaded capsule, movement class
    // and contact envelope. Non-humanoid samples use one representative beat.
    static const TMap<FName,FRoute> Cases={
        {TEXT("NurseZombie"),{EStep::Claw,1.4f,true}},
        {TEXT("FatZombie"),{EStep::Claw,.65f,true}},
        {TEXT("Mutant3"),{EStep::Claw,.42f}},
        {TEXT("MinerZombie"),{EStep::Weapon,.56f,true}},
        {TEXT("HammerMinerZombie"),{EStep::Assist,.56f}},
        {TEXT("LanternMinerZombie"),{EStep::Weapon,.56f}},
        {TEXT("DemolisherMinerZombie"),{EStep::Weapon,.56f}},
        {TEXT("ForemanZombie"),{EStep::Weapon,.45f}},
        {TEXT("CrystalCorruptedMiner"),{EStep::Weapon,.56f}},
        {TEXT("SupportBeamBrute"),{EStep::Heavy,.72f}},
        {TEXT("BlueCrystalKnight"),{EStep::Assist,.44f}},
        {TEXT("SymbioticHeart"),{EStep::Heavy,.57f}},
        {TEXT("AbyssalChoirMatriarch"),{EStep::Heavy,.65f}},
        {TEXT("GantryWinchJuggernaut"),{EStep::Heavy,.65f}},
        {TEXT("MimicSprite"),{EStep::Weapon,.50f}},
        {TEXT("ChestSerpent"),{EStep::Assist,.44f}},
        {TEXT("LanternHusk"),{EStep::Weapon,.48f}},
        {TEXT("CandleHusk"),{EStep::Assist,.45f}},
        {TEXT("BriarHood"),{EStep::Claw,.4f}},
        {TEXT("SteleCantor"),{EStep::Heavy,.62f}},
        {TEXT("BelltailSerpent"),{EStep::Bite,32.f/60.f}},
        {TEXT("ChainWatcher"),{EStep::Weapon,.68f}},
        {TEXT("EyelessWatcher"),{EStep::Weapon,.68f}},
        {TEXT("PriestessGuard"),{EStep::Assist,.5f}},
        {TEXT("AshenHornbearer"),{EStep::Heavy,.6f}},
        {TEXT("Loadbearer"),{EStep::Heavy,.74f}},
        {TEXT("HandBrain"),{EStep::Claw,.50f}},
        {TEXT("Wolf"),{EStep::Bite,.35f}},
        {TEXT("ZombieDog"),{EStep::Bite,.35f}},
        {TEXT("ForestWolf"),{EStep::Assist,.22f}},
        {TEXT("InfectedDog"),{EStep::Assist,.30f}},
        {TEXT("NightWardenRig"),{EStep::Claw,.96f}},
        {TEXT("LurkerM08"),{EStep::Assist,.35f}},
        {TEXT("MantisM27"),{EStep::Claw,.48f}},
        {TEXT("HundredEyedSlag"),{EStep::Assist,.54f}},
        {TEXT("SpiralPillarM14"),{EStep::Bite,.86f}},
        {TEXT("VortexCofferM25"),{EStep::Bite,.60f}},
        {TEXT("BlindSupplicantM07"),{EStep::Claw,.60f}},
        {TEXT("BoundCongregate"),{EStep::Claw,.56f}},
        {TEXT("M10Mawcrawler"),{EStep::Assist,.70f}},
        {TEXT("RootCrownRig"),{EStep::Heavy,1.1f}},
        {TEXT("IncineratorBossM66Rig"),{EStep::Heavy,1.f}},
        {TEXT("HeQue"),{EStep::Heavy,1.575f}}};
    if(const auto* Match=Cases.Find(Id)){Out=*Match;return true;}
    const FString Key=Id.ToString();
    if(Key.StartsWith(TEXT("UnknownMelee"))){Out={EStep::Mobile,.45f};return true;}
    if(Key.StartsWith(TEXT("Faceless")) || Key.StartsWith(TEXT("LivingStaff")) ||
        Key.StartsWith(TEXT("Cargo")) || Key==TEXT("EcologyGardener"))
    {Out={EStep::Claw,.59f,true};return true;}
    return false;
}

static int32 Run(UWorld* World,UEntityContactSubsystem& Contacts,ACharacter* Player,ACharacter* Bystander,
    ACharacter* Sample,const TArray<FDevelopmentMonsterEntry>& Entries)
{
    int32 Failed=0,Count=0,Controls=0;
    FActorSpawnParameters Spawn;
    Spawn.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    auto Put=[](ACharacter* C,double X,double Y)
    {
        const double HH=C->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
        C->SetActorLocationAndRotation(FVector(X,Y,HH+2.15),FRotator::ZeroRotator,false,nullptr,ETeleportType::TeleportPhysics);
        auto* Move=C->GetCharacterMovement();
        Move->StopMovementImmediately();
        Move->SetMovementMode(MOVE_Walking);
        Move->FindFloor(C->GetActorLocation(),Move->CurrentFloor,false);
    };
    Put(Sample,-1800,1600);
    Put(Bystander,3000,0);
    for(const auto& Entry:Entries)
    {
        FRoute Test{};
        if(!Route(Entry.Id,Test))
        {
            UE_LOG(LogTemp,Display,TEXT("STRIDE_HELD %s"),*Entry.Id.ToString());
            continue;
        }
        auto* Type=Entry.CharacterClass.LoadSynchronous();
        if(!Type){++Failed;continue;}
        // The wildlife BP deliberately destroys itself off-map. Use the
        // native wolf with its catalogue values, as in the contact review.
        const bool Wolf=Entry.Id==TEXT("Wolf");
        auto* Unit=World->SpawnActor<ACharacter>(Wolf?AWolfMonster::StaticClass():Type,FVector(0,0,450),FRotator::ZeroRotator,Spawn);
        if(Wolf && Unit)
        {
            auto* Dog=CastChecked<AWolfMonster>(Unit);
            const auto* Defaults=Type->GetDefaultObject<AWolfMonster>();
            Dog->AnimationSet=Defaults->AnimationSet;
            Dog->BiteTriggerRange=Defaults->BiteTriggerRange;
            Dog->ContactRadius=Defaults->ContactRadius;
            Dog->GetCapsuleComponent()->SetCapsuleSize(Defaults->GetCapsuleComponent()->GetUnscaledCapsuleRadius(),
                Defaults->GetCapsuleComponent()->GetUnscaledCapsuleHalfHeight());
        }
        auto* Combat=Unit?Unit->FindComponentByClass<UMonsterCombatComponent>():nullptr;
        if(!Unit || !Combat){++Failed;UE_LOG(LogTemp,Display,TEXT("STRIDE_FAIL spawn=%s"),*Entry.Id.ToString());continue;}
        auto Profile=Contacts.BuildDefaultProfile(Unit);
        Contacts.RegisterEntity(Unit,Profile);
        const float Radius=Unit->GetCapsuleComponent()->GetScaledCapsuleRadius();
        const float Front=Contacts.GetEnvelopeExtentAlongDir(Unit,FVector::ForwardVector);
        const float Start=FMath::Max(Profile.BroadphaseRadiusCm,Radius)+142.f;
        auto* N=Cast<ANurseZombie>(Unit);
        if(Test.bNativeClock && N)Test.Time=N->ContactTime;
        auto* Skin=Unit->GetMesh()->GetSkeletalMeshAsset();
        static const TMap<FName,FString> LateSkins={
            {TEXT("PriestessGuard"),TEXT("/Game/Characters/ModularOutfit20260924/PriestessGuardSet20261222/Guard/Mesh/SK_PG_Guard_Halberd.SK_PG_Guard_Halberd")},
            {TEXT("SteleCantor"),TEXT("/Game/Monsters/SteleCantor/SK_SteleCantor.SK_SteleCantor")},
            {TEXT("Loadbearer"),TEXT("/Game/Monsters/Loadbearer/SK_Loadbearer.SK_Loadbearer")},
            {TEXT("BriarHood"),TEXT("/Game/Monsters/BriarHood/SK_BriarHood.SK_BriarHood")},
            {TEXT("SymbioticHeart"),TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Meshes/SK_SymbioticHeart.SK_SymbioticHeart")},
            {TEXT("ChainWatcher"),TEXT("/Game/Monsters/ChainWatcher/SK_ChainWatcher.SK_ChainWatcher")},
            {TEXT("EyelessWatcher"),TEXT("/Game/Monsters/ChainWatcher/Eyeless/SK_EyelessWatcher.SK_EyelessWatcher")},
            {TEXT("AshenHornbearer"),TEXT("/Game/Monsters/AshenHornbearer/SK_AshenHornbearer.SK_AshenHornbearer")},
            {TEXT("BlueCrystalKnight"),TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/Meshes/SK_BlueCrystalKnight.SK_BlueCrystalKnight")},
            {TEXT("GantryWinchJuggernaut"),TEXT("/Game/Monsters/MineZombies/GantryWinchJuggernaut/Meshes/SK_GantryWinchJuggernaut.SK_GantryWinchJuggernaut")},
            {TEXT("AbyssalChoirMatriarch"),TEXT("/Game/Monsters/MineZombies/AbyssalChoirMatriarch/Meshes/SK_Choir_V2.SK_Choir_V2")},
            {TEXT("LanternHusk"),TEXT("/Game/Monsters/LanternHusk/SK_LanternHusk.SK_LanternHusk")},
            {TEXT("CandleHusk"),TEXT("/Game/Monsters/CandleHusk/SK_CandleHusk.SK_CandleHusk")}};
        if(const auto* Path=LateSkins.Find(Entry.Id))Skin=LoadObject<USkeletalMesh>(nullptr,**Path);
        if(const auto* Dog=Cast<AWolfMonster>(Unit);Dog && Dog->AnimationSet && Dog->AnimationSet->ReferenceMesh)
            Skin=Dog->AnimationSet->ReferenceMesh;
        // This transient world deliberately never begins map play. Give
        // attachments their production parent before moving the fixture.
        if(Skin && !Unit->GetMesh()->GetSkeletalMeshAsset())
            Unit->GetMesh()->SetSkeletalMeshAsset(Skin);
        const int32 Supports=MonsterMeleeSpacing::SupportCount(*Unit,Skin);
        UE_LOG(LogTemp,Display,TEXT("STRIDE_RIG %s supports=%d skin=%s"),*Entry.Id.ToString(),Supports,*GetNameSafe(Skin));
        if(!Supports && Skin)
        {
            const auto& Ref=Skin->GetRefSkeleton();
            FString Chain;
            for(int32 K=0;K<FMath::Min(Ref.GetNum(),190);++K)
                Chain+=FString::Printf(TEXT(" %s:%d"),*Ref.GetBoneName(K).ToString(),Ref.GetParentIndex(K));
            UE_LOG(LogTemp,Display,TEXT("STRIDE_BONES %s%s"),*Entry.Id.ToString(),*Chain);
        }
        UE_LOG(LogTemp,Display,TEXT("STRIDE_UNIT %s class=%s mesh=%s profile=%.2f start=%.2f time=%.3f"),
            *Entry.Id.ToString(),*GetNameSafe(Type),*GetNameSafe(Skin),Front,Start,Test.Time);
        const bool NonLegged=Entry.Id==TEXT("BelltailSerpent") || Entry.Id==TEXT("ChestSerpent") ||
            Entry.Id==TEXT("HandBrain") || Test.Style==EStep::Mobile;
        bool Pass=NonLegged || Supports>=2;
        double MaxAdvance=0.,MinAdvance=MAX_dbl;
        for(int32 Hz:{15,60,120})
        {
            Put(Unit,0,0);
            Combat->StrideSampleAt=-1.;
            const float Dt=1.f/Hz;
            const int32 Ticks=FMath::CeilToInt((Test.Time+.08f)*Hz);
            for(int32 I=0;I<Ticks;++I)
            {
                const float Time=I*Dt;
                Put(Player,Start+337.5f*Time,0);
                Player->GetCharacterMovement()->Velocity=FVector(337.5,0,0);
                MonsterMeleeSpacing::Beat(Unit,Player,Time,Time+Dt,Test.Time,Test.Style,0.f,Start-22.f);
            }
            const double Distance=Unit->GetActorLocation().X;
            MaxAdvance=FMath::Max(MaxAdvance,Distance);MinAdvance=FMath::Min(MinAdvance,Distance);
            Pass&=Distance>1. && Distance<337.5*Test.Time+36.;
        }
        Put(Unit,0,0);Put(Player,Start,0);
        Combat->StrideSampleAt=-1.;
        for(int32 I=0;I<100;++I)MonsterMeleeSpacing::Beat(Unit,Player,I/60.f,(I+1)/60.f,Test.Time,Test.Style,0.f,Start-22.f);
        const double Still=Unit->GetActorLocation().X;
        Pass&=Still>=-.01 && Still<=22.1;
        Put(Unit,0,0);Put(Player,0,Start);
        Combat->StrideSampleAt=-1.;
        MonsterMeleeSpacing::Beat(Unit,Player,.08f,.18f,Test.Time,Test.Style,0.f,Start-22.f);
        Pass&=Unit->GetActorLocation().Size2D()<.1;
        // Run the actual entry gate, attack state clock and hit callback
        // of the base staff profiles, in addition to the shared step above.
        if(Test.bNativeClock && N)
        {
            Put(Unit,-1950,1350);
            for(int32 Hz:{15,60,120})
            {
                auto* Actor=World->SpawnActor<ANurseZombie>(Type,FVector(0,0,220),FRotator::ZeroRotator,Spawn);
                if(!Actor){Pass=false;continue;}
                Contacts.RegisterEntity(Actor,Contacts.BuildDefaultProfile(Actor));
                Put(Actor,0,0);
                const float StartRange=MonsterCombatTuning::AttackDistance(Actor->AttackRange)-16.f;
                Put(Player,StartRange,0);
                const int32 Initial=Actor->SuccessfulHits;
                const bool Started=Actor->FindComponentByClass<UMonsterCombatComponent>()->TryAttack(Player);
                float First=-1.f;
                for(int32 K=0;Started && K<Hz*3 && Actor->State==ENurseState::Attack;++K)
                {
                    Put(Player,StartRange+(K+1)*337.5f/Hz,0);
                    Player->GetCharacterMovement()->Velocity=FVector(337.5,0,0);
                    Actor->Tick(1.f/Hz);
                    if(First<0.f && Actor->SuccessfulHits>Initial)
                        First=float(FVector::Dist2D(Actor->GetActorLocation(),Player->GetActorLocation()));
                }
                UE_LOG(LogTemp,Display,TEXT("STRIDE_CONTACT %s started=%d hit=%d dist=%.1f initial=%.1f offset=%.1f hz=%d"),
                    *Entry.Id.ToString(),int32(Started),Actor->SuccessfulHits-Initial,
                    First,StartRange,Actor->GetActorLocation().X,Hz);
                Pass&=Started && Actor->SuccessfulHits==Initial+1;
                Contacts.UnregisterEntity(Actor);
                Actor->Destroy();
            }
        }
        UE_LOG(LogTemp,Display,TEXT("STRIDE_ROW %s %s min=%.1f max=%.1f still=%.1f grounded=%d dead=%d controlled=%d"),
            *Entry.Id.ToString(),Pass?TEXT("PASS"):TEXT("FAIL"),MinAdvance,MaxAdvance,Still,
            int32(Unit->GetCharacterMovement()->IsMovingOnGround()),int32(Combat->IsDead()),int32(Combat->IsControlled()));
        if(!Pass)++Failed;
        ++Count;
        Contacts.UnregisterEntity(Unit);
        Unit->Destroy();
    }
    auto Check=[&](bool Ok,const TCHAR* Text)
    {
        ++Controls;
        if(!Ok)++Failed;
        UE_LOG(LogTemp,Display,TEXT("STRIDE_EDGE %s %s"),Ok?TEXT("PASS"):TEXT("FAIL"),Text);
    };
    auto* Combat=Sample->FindComponentByClass<UMonsterCombatComponent>();
    Put(Sample,0,0);Put(Player,210,0);Put(Bystander,3000,0);
    auto Drive=[&](float From,float To,ACharacter* P){MonsterMeleeSpacing::Beat(Sample,P,From,To,.65f,EStep::Claw,0.f,180.f);};
    Combat->StrideSampleAt=-1.;
    Drive(0,.01f,Player);
    Put(Bystander,500,0);
    const double X=Sample->GetActorLocation().X;
    Drive(.01f,.11f,Bystander);
    Check(FMath::Abs(Sample->GetActorLocation().X-X)<.1,TEXT("no retarget"));
    Put(Player,450,0);Drive(.65f,.8f,Player);
    Check(FMath::Abs(Sample->GetActorLocation().X-X)<.1,TEXT("no post-contact drive"));
    Put(Sample,0,0);Put(Bystander,185,0);Put(Player,280,0);
    Combat->StrideSampleAt=-1.;
    for(int I=0;I<38;++I){Put(Player,280+5*I,0);Drive(I/60.f,(I+1)/60.f,Player);}
    Check(Sample->GetActorLocation().X<85.,TEXT("other player blocks"));
    Put(Sample,0,0);Put(Bystander,3000,0);Put(Player,300,0);
    Player->GetCharacterMovement()->Velocity=FVector(337.5,0,0);
    const float Gate=MonsterMeleeSpacing::AreaEntry(Sample,Player,405,.42f,190);
    Player->GetCharacterMovement()->Velocity=FVector(0,337.5,0);
    Check(Gate>=190 && Gate<315 && MonsterMeleeSpacing::AreaEntry(Sample,Player,405,.42f,190)==405,
        TEXT("area changes entry only for retreat"));
    Combat->StrideSampleAt=-1.;
    MonsterMeleeSpacing::Beat(Sample,Player,0,.1f,.32f,EStep::Claw,0,280);
    Put(Player,390,0);
    MonsterMeleeSpacing::Beat(Sample,Player,.1f,.25f,.32f,EStep::Claw,0,280);
    const double Initial=Sample->GetActorLocation().X;
    MonsterMeleeSpacing::Beat(Sample,Player,.33f,.41f,.65f,EStep::Claw,.43f,360);
    const bool Rest=Initial==Sample->GetActorLocation().X;
    // The second window starts in reach. Move the player back during
    // that window so the test requires a new step, not a free lunge.
    MonsterMeleeSpacing::Beat(Sample,Player,.43f,.44f,.65f,EStep::Claw,.43f,360);
    Put(Player,440,0);
    MonsterMeleeSpacing::Beat(Sample,Player,.44f,.53f,.65f,EStep::Claw,.43f,360);
    Check(Rest && Sample->GetActorLocation().X>Initial,TEXT("separate combo beats"));
    Put(Sample,0,0);Put(Player,275,0);
    Combat->StrideSampleAt=-1.;
    Combat->bStunned=true;
    Drive(.02f,.12f,Player);
    Combat->bStunned=false;
    Check(Sample->GetActorLocation().X<.1,TEXT("stun suppresses step"));
    Player->SetActorLocation(FVector(280,0,480));
    Drive(.13f,.23f,Player);
    Check(Sample->GetActorLocation().X<.1,TEXT("no advance to different floor"));
    Put(Player,280,0);Put(Bystander,285,350);
    Combat->StrideSampleAt=-1.;
    for(int I=0;I<38;++I)
    {
        Put(Player,280+5*I,0);
        Put(Bystander,255,FMath::Max(0,210-I*30));
        Drive(I/60.f,(I+1)/60.f,Player);
    }
    Check(Sample->GetActorLocation().X>5. && Sample->GetActorLocation().X<158.,TEXT("crossing teammate arrests advance"));
    auto* Wall=World->SpawnActor<AActor>();
    auto* Block=NewObject<UBoxComponent>(Wall);
    Wall->SetRootComponent(Block);Block->SetBoxExtent(FVector(12,260,170));
    Block->SetCollisionProfileName(TEXT("BlockAll"));Block->SetWorldLocation(FVector(137,0,170));Block->RegisterComponent();
    Put(Sample,0,0);Put(Player,268,0);
    Combat->StrideSampleAt=-1.;
    for(int I=0;I<38;++I){Put(Player,268+5*I,0);Drive(I/60.f,(I+1)/60.f,Player);}
    Check(Sample->GetActorLocation().X<.1,TEXT("wall blocks from first step"));
    UE_LOG(LogTemp,Display,TEXT("STRIDE_COMPLETE entries=%d edges=%d failed=%d"),Count,Controls,Failed);
    return !Failed && Count>0?0:6;
}
}
