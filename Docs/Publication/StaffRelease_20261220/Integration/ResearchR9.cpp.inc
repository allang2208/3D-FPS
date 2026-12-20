// ResearchR9. Reference sections of ObservatoryScientistQuestSubsystem.cpp. Merge into the matching subsystem, never compile as a separate translation unit.

// Grounding, spawn, route and research schedules
FVector UObservatoryScientistQuestSubsystem::GroundObservatoryNpcLocation(const FVector& TargetWorld, float CapsuleHalfHeight) const
{
    FVector Loc = TargetWorld;
    if (UWorld* World = GetWorld())
    {
        FHitResult Hit;
        FCollisionQueryParams Query(SCENE_QUERY_STAT(ObservatoryScientistGround), false);
        // Tight vertical trace strictly inside the floor band (never snaps to ceiling or lower floor!)
        if (World->LineTraceSingleByObjectType(Hit,Loc+FVector(0,0,25.),Loc-FVector(0,0,25.),
            FCollisionObjectQueryParams(ECC_WorldStatic),Query) && Hit.ImpactNormal.Z>=.72f)
        {
            Loc.Z = Hit.ImpactPoint.Z + CapsuleHalfHeight;
            return Loc;
        }
    }
    Loc.Z += CapsuleHalfHeight;
    return Loc;
}

FVector UObservatoryScientistQuestSubsystem::GroundScientistLocation(const FVector& TargetWorld) const
{
    return GroundObservatoryNpcLocation(TargetWorld, AMountainObservatoryScientist::CapsuleHalfHeight);
}

void UObservatoryScientistQuestSubsystem::EnsureScientistSpawned(bool bRescued)
{
    UWorld* World = GetWorld();
    if (!World || World->GetNetMode() == NM_Client || !Hills.IsValid()) return;

    if (!ScientistNpc.IsValid())
    {
        const float Hour=Weather.IsValid() ? Weather->NormalizedDayTime*24.f : 12.f;
        const bool bSpawnInStudy2F = bRescued && Hour>=6.f && Hour<18.f;
        const FVector TargetWorld = bSpawnInStudy2F
            ? ScientistRescueQuest::Scientist2FStudyWorld
            : ScientistRescueQuest::Scientist3FSpawnWorld;
        const float TargetYaw = bSpawnInStudy2F
            ? ScientistRescueQuest::Scientist2FStudyYaw
            : ScientistRescueQuest::Scientist3FSpawnYaw;
        const FVector SpawnLoc = GroundScientistLocation(TargetWorld);

        const FTransform Xf(FRotator(0.f, TargetYaw, 0.f), SpawnLoc);
        auto* Sci = World->SpawnActorDeferred<AMountainObservatoryScientist>(
            AMountainObservatoryScientist::StaticClass(), Xf, Hills.Get(), nullptr,
            ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
        if (Sci)
        {
            Sci->SetRescued(bRescued);
            Sci->SetStationedInStudy2F(bSpawnInStudy2F);
            Sci->FinishSpawning(Xf);
            ScientistNpc = Sci;
            LegEnd = RouteNode = Destination = INDEX_NONE; bBetweenNodes = bBypassing = false; BlockedAttempts = 0; RetryAt = NextDoorAttemptAt = 0.; ResearchPeriod=INDEX_NONE;
            if (bSpawnInStudy2F)
            {
                NextResearchAnimSwitchAt = World->GetTimeSeconds() + ResearchAnimRng.FRandRange(2.0f, 5.0f);
            }
            UE_LOG(LogTemp, Display, TEXT("SCIENTIST_RESCUE spawned Observatory Scientist on %s at %s (rescued=%d)"),
                bSpawnInStudy2F ? TEXT("2F Study") : TEXT("3F Dome"),
                *Sci->GetActorLocation().ToCompactString(), bRescued ? 1 : 0);
        }
        return;
    }

    AMountainObservatoryScientist* Sci = ScientistNpc.Get();
    Sci->SetRescued(bRescued);

    if (!bRescued && (Sci->IsStationedInStudy2F() || RouteNode!=INDEX_NONE || Sci->GetResearchAnim()==EScientistResearchAnim::Rest))
    {
        LegEnd = RouteNode = Destination = INDEX_NONE; bBetweenNodes = bBypassing = false; BlockedAttempts = 0; RetryAt = NextDoorAttemptAt = 0.; ResearchPeriod=INDEX_NONE;
        // Village reset: return trapped Scientist to the 3F Glass-Dome Telescope Chamber.
        const FVector DomeLoc = GroundScientistLocation(ScientistRescueQuest::Scientist3FSpawnWorld);
        Sci->SetActorLocationAndRotation(DomeLoc, FRotator(0.f, ScientistRescueQuest::Scientist3FSpawnYaw, 0.f), false, nullptr, ETeleportType::TeleportPhysics);
        Sci->SetStationedInStudy2F(false);
        Sci->SetResearchAnim(EScientistResearchAnim::StandingIdle, true);
        Sci->ForceNetUpdate();
    }
}


// Flight B, outer gallery and southwest arch from build_observatory_arch_r1.py.
static const TArray<FVector>& ObservatoryRoute()
{
    static const TArray<FVector> Path = [] {
        TArray<FVector> P{FVector(-17402,38940,7023), FVector(-17402,38865,7023),
            ScientistRescueQuest::Scientist2FStudyWorld};
        const FVector Study(-17520,38940,7023);
        const FVector Tower = Study + FVector(0,875,0);
        P.Add(Study + FVector(0,200,0));
        P.Add(Tower + FVector(0,-92,0));
        auto Arc = [&P](FVector Origin,double Radius,double Degrees,double Height){
            const double A = FMath::DegreesToRadians(Degrees);
            P.Add(Origin+FVector(Radius*FMath::Cos(A),Radius*FMath::Sin(A),Height));
        };
        Arc(Tower,92,289,0);
        for(int32 I=0; I<26; ++I) Arc(Tower,92,295+(I+.5)*310/26,460.*(I+1)/26);
        Arc(Tower,92,251,460);
        Arc(Tower,92,270,460);
        // The inward leaf occupies the eastern shortcut. Enter from the west
        // through the SW arch, clear the armillary and pass outside the 3F observer.
        for(int32 A=90; A<=207; A+=9) Arc(Study,613,A,460);
        for(const FVector2D Point : {FVector2D(-495,-330), FVector2D(-420,-375),
            FVector2D(-270,-360), FVector2D(-120,-360), FVector2D(30,-315),
            FVector2D(180,-195), FVector2D(255,-135), FVector2D(330,-120),
            FVector2D(405,-45), FVector2D(405,30), FVector2D(360,180),
            FVector2D(285,255), FVector2D(210,300)})
            P.Add(Study+FVector(Point.X,Point.Y,460));
        P.Add(ScientistRescueQuest::Scientist3FSpawnWorld);
        return P;
    }();
    return Path;
}

bool UObservatoryScientistQuestSubsystem::HasVisitor(const UWorld* World)
{
    if(!World || World->GetNetMode()==NM_Client) return false;
    for(auto It=World->GetPlayerControllerIterator(); It; ++It)
    {
        const APlayerController* PC=It->Get();
        if(!IsValid(PC) || PC->IsInState(NAME_Spectating)) continue;
        const APawn* Pawn=PC->GetPawn();
        if(!IsValid(Pawn) || Pawn->IsA<ASpectatorPawn>()) continue;
        const FVector D = Pawn->GetActorLocation()-FVector(-17520,38940,6528);
        if(D.Z<85 || D.Z>1200) continue;
        if(D.SizeSquared2D()>FMath::Square(1040.)) continue;
        const bool Inside=D.SizeSquared2D() < FMath::Square(D.Z>=955 ? 690. : 525.) ||
            (FMath::Abs(D.X)<80 && D.Y>=490 && D.Y<=760) ||
            (D-FVector(0,875,0)).SizeSquared2D()<FMath::Square(164.);
        if(!Inside) continue;
        if(const auto* Health=Pawn->FindComponentByClass<UFPSCombatHealthComponent>(); Health && Health->IsDead()) continue;
        return true;
    }
    return false;
}

void UObservatoryScientistQuestSubsystem::SetResearchActivity(bool Active,double Now)
{
    bResearchAwake = Active;
    // Skip actor resolution, quest polling and visual focus between sleep
    // polls too. Quest notifications can still interrupt this immediately.
    if(!Active) NextTickAt=Now+.75;
    if (bResearchAwake)
    {
        TickScientistResearchAnimation(Now);
        TickAssistantResearchAnimations(Now);
    }
    else
    {
        if (ScientistNpc.IsValid()) ScientistNpc->SetResearchAnim(EScientistResearchAnim::Rest);
        for(auto& A : AssistantNpcs) if(A.IsValid()) A->SetResearchAnim(EScientistResearchAnim::Rest);
    }
}

void UObservatoryScientistQuestSubsystem::MoveResearcher(float Dt)
{
    auto* Sci = ScientistNpc.Get();
    if(!bResearchAwake || !Sci || !Sci->IsRescued() || Destination==INDEX_NONE ||
       !Weather.IsValid() || Sci->HasConversation()) return;
    UWorld* World = GetWorld();
    const double Now=World->GetTimeSeconds();
    if(Now<RetryAt) return;
    const auto& Path=ObservatoryRoute();
    // Finish a committed segment before changing schedules, including an interrupted
    // chair transfer. This keeps the same support point across sleep and time skips.
    if(LegEnd==INDEX_NONE) LegEnd=RouteNode+FMath::Sign(Destination-RouteNode);
    const int32 Next=LegEnd;
    const FVector Here=Sci->GetActorLocation();
    const bool Chair=(Next==0 || RouteNode==0);
    const bool Sitting=Next==0;
    if(Chair) bBypassing=false;
    const FVector Goal=bBypassing ? BypassPoint : Path[Next];
    const double Dist=FVector::Dist2D(Here,Goal);
    if(!bBypassing && Dist<=1. && RouteNode==Destination && Next==RouteNode) { bBetweenNodes=false; LegEnd=INDEX_NONE; return; }
    auto Wait=[&](){
        if(Chair && bBetweenNodes)
            Sci->SetResearchAnim(Sitting ? EScientistResearchAnim::SitDown : EScientistResearchAnim::StandUp);
        else
            Sci->SetResearchAnim(RouteNode==0 ? EScientistResearchAnim::SeatedWork : EScientistResearchAnim::StandingIdle);
        RetryAt=Now+.35;
    };
    // The door stops blocking pawns at the start of a swing. Wait for its
    // physical hinge instead, including reversals caused by a player.
    const bool AtDoor=Here.Z>7450 && FVector::Dist2D(Here,FVector(-17520,39645,0))<165.;
    if(AtDoor)
    {
        AColdSteelDoor* Door=LabDoor3F.Get();
        if(!Door || Door->IsQuestLocked()) { Wait(); return; }
        if(!Door->IsDoorOpen() && Now>=NextDoorAttemptAt)
        {
            const bool Opened=Door->SetDoorOpenAuto(true,1.f,World->IsGameWorld());
            NextDoorAttemptAt=Opened ? Now : Now+1.;
        }
        const auto* Leaf=Door->GetInteractionLeaf();
        const auto* Hinge=Leaf ? Leaf->GetAttachParent() : nullptr;
        if(!Door->IsDoorOpen() || !Hinge ||
           FMath::Abs(FMath::FindDeltaAngleDegrees(Hinge->GetRelativeRotation().Yaw,double(Door->NetworkSwing().To)))>2.)
        {
            Wait();
            return;
        }
    }
    const FVector Dir=(Goal-Here).GetSafeNormal2D();
    const bool InStair=Here.Y>39695;
    // Four R5 steps occupy 166 / 170 sample intervals at 60 Hz.
    // Pace by the chord distance traversed per step. Movement stays authoritative.
    static const double FlightStride=184.*FMath::Sin(FMath::DegreesToRadians(155./26.));
    const bool OnFlight=InStair && FMath::Min(RouteNode,Next)>=5 && FMath::Max(RouteNode,Next)<=32;
    const double FlightSpeed=FlightStride*240./(Next>RouteNode ? 166. : 170.);
    // Six short planted steps around the chair, followed by the weight transfer.
    const double Speed=Chair ? 75./3.36 : OnFlight ? FlightSpeed : InStair ? 56. : 105.;
    const float DesiredYaw=Chair ? 0.f : Dir.Rotation().Yaw;
    const float Facing=FMath::FixedTurn(Sci->GetActorRotation().Yaw,DesiredYaw,270.f*FMath::Min(Dt,.08f));
    if(FMath::Abs(FMath::FindDeltaAngleDegrees(Facing,DesiredYaw))>(Chair ? .5f : 24.f))
    {
        Sci->SetActorRotation(FRotator(0,Facing,0));
        Sci->SetResearchAnim(EScientistResearchAnim::Walk);
        return;
    }
    const double Travel=FMath::Min(Dist,Speed*FMath::Min(Dt,.08f));
    FVector To=Here+Dir*Travel;
    constexpr double H=AMountainObservatoryScientist::CapsuleHalfHeight;
    FCollisionQueryParams Q(SCENE_QUERY_STAT(ObsTravel),false,Sci);
    // Only ignore the actual desk chair during side entry/exit. All other blockers remain active.
    if(Chair && (!DeskChair.IsValid() || !DeskChair->IsRegistered()))
    {
        FHitResult Seat;
        if(!World->LineTraceSingleByChannel(Seat,Path[0]+FVector(0,0,110),Path[0]+FVector(0,0,25),ECC_WorldStatic,Q))
        {
            Wait();
            return;
        }
        const auto* ChairMesh = Cast<UStaticMeshComponent>(Seat.GetComponent());
        if(!ChairMesh || !ChairMesh->GetStaticMesh() || ChairMesh->GetStaticMesh()->GetFName()!=FName(TEXT("SM_MagicShop_GuestChair")))
        {
            Wait();
            return;
        }
        DeskChair=Seat.GetComponent();
    }
    if(Chair) Q.AddIgnoredComponent(DeskChair.Get());
    // Only the load-bearing static floor may support the feet. A ray starting
    // inside furniture or a moving leaf must never increase the root height.
    if(AtDoor && LabDoor3F.IsValid()) Q.AddIgnoredComponent(LabDoor3F->GetInteractionLeaf());
    FHitResult Floor;
    const FVector Start=To-FVector(0,0,H-23);
    const FVector End=To-FVector(0,0,H+23);
    // Bridge only sub-foot seams between authored tread colliders.
    if((!World->LineTraceSingleByChannel(Floor,Start,End,ECC_WorldStatic,Q) &&
        !World->SweepSingleByChannel(Floor,Start,End,FQuat::Identity,ECC_WorldStatic,FCollisionShape::MakeSphere(3.f),Q)) ||
       Floor.bStartPenetrating || Floor.ImpactNormal.Z<.72 || FMath::Abs(Floor.ImpactPoint.Z-Goal.Z)>(InStair ? 26. : 8.))
    {
        if(bBypassing) bBypassing=false;
        Wait();
        return;
    }
    To.Z=Floor.ImpactPoint.Z+H;
    // A 30 cm radius overlaps two 17.7 cm risers on the inner curve.
    // Keep full head clearance and use the smaller step allowance on flat floors.
    const double Allowance = Here.Y>39695 ? 37. : 8.;
    const FVector Lift(0,0,Allowance*.5);
    const auto Shape=FCollisionShape::MakeCapsule(30,H-Allowance*.5);
    auto Clear=[&](FVector A,FVector B) {
        return !World->SweepTestByChannel(A+Lift,B+Lift,FQuat::Identity,ECC_Pawn,Shape,Q);
    };
    // Even though UE ignores pawn collision on an open leaf, do not route
    // through its physical volume. Test the oriented leaf, not its world AABB.
    bool HitsLeaf=false;
    if(AtDoor && LabDoor3F.IsValid())
    {
        const UStaticMeshComponent* Leaf=LabDoor3F->GetInteractionLeaf();
        if(Leaf && Leaf->GetStaticMesh())
        {
            const FTransform& Tr=Leaf->GetComponentTransform();
            const auto Bounds=Leaf->GetStaticMesh()->GetBounds();
            const FVector Local=Tr.InverseTransformPosition(To)-Bounds.Origin;
            const FVector Outside=(Local.GetAbs()-Bounds.BoxExtent).ComponentMax(FVector::ZeroVector)*Tr.GetScale3D().GetAbs();
            HitsLeaf=Outside.SizeSquared2D()<FMath::Square(30.) && Outside.Z<H;
        }
    }
    if(HitsLeaf || !Clear(Here,To))
    {
        Wait();
        ++BlockedAttempts;
        if(bBypassing) { bBypassing=false; return; }
        // No sidestep on the spiral, doorway or chair. Yield towards the last
        // safe node until the other pawn clears the narrow segment.
        if(Chair) return;
        if(BlockedAttempts>=2 && !InStair && Here.Y<39510)
        {
            const FVector Side(-Dir.Y,Dir.X,0);
            for(double Lateral : {86.,-86.,125.,-125.})
            {
                FVector Test=Here+Side*Lateral-Dir*10.;
                FHitResult Ground;
                if(!World->LineTraceSingleByChannel(Ground,Test-FVector(0,0,H-8),Test-FVector(0,0,H+8),ECC_WorldStatic,Q) ||
                   Ground.bStartPenetrating || Ground.ImpactNormal.Z<.85) continue;
                Test.Z=Ground.ImpactPoint.Z+H;
                // Reject dead ends and shortcuts through a wall. Recheck every step.
                if(!Clear(Here,Test) || !Clear(Test,Goal+FVector(0,0,H))) continue;
                BypassPoint=Test-FVector(0,0,H);
                bBypassing=true;
                RetryAt=Now+.05;
                return;
            }
        }
        if(BlockedAttempts>=4 && FVector::Dist2D(Here,Path[RouteNode])>4.)
        {
            BypassPoint=Path[RouteNode];
            bBypassing=true;
            RetryAt=Now+.15;
        }
        return;
    }
    const bool Reached=Travel>=Dist-.01;
    bBetweenNodes=!Reached || bBypassing;
    if(Reached && bBypassing)
    {
        bBypassing=false;
        BlockedAttempts=0;
    }
    else if(Reached) { RouteNode=Next; LegEnd=INDEX_NONE; BlockedAttempts=0; }
    const bool Done=Reached && !bBetweenNodes && Next==Destination;
    if(Reached && bBetweenNodes && FVector::Dist2D(To,Path[RouteNode])<2.)
    {
        RetryAt=Now+1.0;
        Sci->SetActorLocation(To);
        Sci->SetResearchAnim(EScientistResearchAnim::StandingIdle);
        return;
    }
    const float Yaw=Chair ? 0.f : Done ? (Next==2 ? ScientistRescueQuest::Scientist2FStudyYaw : ScientistRescueQuest::Scientist3FSpawnYaw) : Facing;
    Sci->SetActorLocationAndRotation(To,FRotator(0,Yaw,0));
    const auto TravelAnim=Chair ? (Sitting ? EScientistResearchAnim::SitDown : EScientistResearchAnim::StandUp) : EScientistResearchAnim::Walk;
    Sci->SetResearchAnim(Done ? (Next==0 ? EScientistResearchAnim::SeatedWork : EScientistResearchAnim::StandingIdle) : TravelAnim);
    if(Done)
    {
        Sci->SetStationedInStudy2F(Next<=2);
        NextResearchAnimSwitchAt=Now+.6;
        Sci->ForceNetUpdate();
    }
}

void UObservatoryScientistQuestSubsystem::TickScientistResearchAnimation(double Now)
{
    UWorld* World = GetWorld();
    if (!World || World->GetNetMode() == NM_Client) return;
    AMountainObservatoryScientist* Sci = ScientistNpc.Get();
    if (!Sci || !Weather.IsValid()) return;
    if (Sci->HasConversation())
    {
        if (Sci->GetResearchAnim()==EScientistResearchAnim::Rest)
            Sci->ResumeResearchPose();
        return;
    }
    const float Hour = Weather->NormalizedDayTime * 24.f;
    const bool Night = Hour >= 18 || Hour < 6;
    const auto& Path = ObservatoryRoute();
    if (RouteNode == INDEX_NONE)
    {
        double Best = TNumericLimits<double>::Max();
        for(int32 I=0; I<Path.Num(); ++I)
        {
            const double D = FVector::DistSquared(Sci->GetActorLocation()-FVector(0,0,AMountainObservatoryScientist::CapsuleHalfHeight),Path[I]);
            if(D<Best) { Best=D; RouteNode=I; }
        }
    }
    const int32 Period=Night ? 0 : Hour<10 ? 1 : Hour<15 ? 2 : Hour<16 ? 3 : 4;
    if(ResearchPeriod!=Period)
    {
        ResearchPeriod=Period;
        NextResearchAnimSwitchAt=0.;
    }
    const int32 Scheduled = Night ? Path.Num()-1 : (Hour>=10 && Hour<15 ? 0 : 2);
    if(Scheduled!=Destination)
    {
        Destination=Scheduled;
        BlockedAttempts=0;
    }
    if (RouteNode != Destination || LegEnd!=INDEX_NONE)
    {
        if(Sci->GetResearchAnim()==EScientistResearchAnim::Rest)
            Sci->ResumeResearchPose();
        return;
    }
    if (FVector::Dist2D(Sci->GetActorLocation(),Path[Destination]) > 1.) { bBetweenNodes=true; return; }
    if (Destination!=0 && Now < NextResearchAnimSwitchAt && Sci->GetResearchAnim()!=EScientistResearchAnim::Rest) return;
    if(Destination==0)
    {
        Sci->SetResearchAnim(EScientistResearchAnim::SeatedWork);
        return;
    }
    const auto Work = Night ? EScientistResearchAnim::InspectAstrolabe :
        Hour < 10 ? EScientistResearchAnim::StudyNotes : Hour < 16 ? EScientistResearchAnim::WriteCalc : EScientistResearchAnim::PonderChin;
    Sci->SetResearchAnim(Sci->GetResearchAnim()==Work ? EScientistResearchAnim::StandingIdle : Work);
    NextResearchAnimSwitchAt = Now + (Sci->GetResearchAnim()==Work ? 14. : 5.);
}

void UObservatoryScientistQuestSubsystem::EnsureAssistantsSpawned(bool bRescued)
{
    UWorld* World = GetWorld();
    if (!World || World->GetNetMode() == NM_Client || !Hills.IsValid()) return;

    if (!bRescued)
    {
        for (int32 Slot = 0; Slot < 2; ++Slot)
        {
            if (AMountainObservatoryAssistant* Asst = AssistantNpcs[Slot].Get())
            {
                if (!Asst->IsActorBeingDestroyed()) Asst->Destroy();
            }
            AssistantNpcs[Slot].Reset();
        }
        return;
    }

    static const EObservatoryAssistantRole Roles[2] = {
        EObservatoryAssistantRole::Male3F,
        EObservatoryAssistantRole::Female2F,
    };
    static const FVector Targets[2] = {
        ScientistRescueQuest::AssistantMale3FWorld,
        ScientistRescueQuest::AssistantFemale2FWorld,
    };
    static const float Yaws[2] = {
        ScientistRescueQuest::AssistantMale3FYaw,
        ScientistRescueQuest::AssistantFemale2FYaw,
    };

    for (int32 Slot = 0; Slot < 2; ++Slot)
    {
        if (AssistantNpcs[Slot].IsValid()) continue;
        const FVector SpawnLoc = GroundObservatoryNpcLocation(Targets[Slot], AMountainObservatoryAssistant::CapsuleHalfHeight);
        const FTransform Xf(FRotator(0.f, Yaws[Slot], 0.f), SpawnLoc);
        auto* Asst = World->SpawnActorDeferred<AMountainObservatoryAssistant>(
            AMountainObservatoryAssistant::StaticClass(), Xf, Hills.Get(), nullptr,
            ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
        if (Asst)
        {
            Asst->SetAssistantRole(Roles[Slot]);
            Asst->FinishSpawning(Xf);
            AssistantNpcs[Slot] = Asst;
            NextAssistantAnimSwitchAt[Slot] = World->GetTimeSeconds() + ResearchAnimRng.FRandRange(2.5f + Slot * 3.0f, 6.5f + Slot * 3.0f);
            UE_LOG(LogTemp, Display, TEXT("SCIENTIST_RESCUE spawned Observatory Assistant (%s) at %s yaw=%.1f"),
                Slot == 0 ? TEXT("Male3F") : TEXT("Female2F"),
                *Asst->GetActorLocation().ToCompactString(), Yaws[Slot]);
        }
    }
}

void UObservatoryScientistQuestSubsystem::TickAssistantResearchAnimations(double Now)
{
    UWorld* World = GetWorld();
    if (!World || World->GetNetMode() == NM_Client) return;
    const float Hour=Weather.IsValid()? Weather->NormalizedDayTime*24.f : 12.f;
    const bool Night=Hour>=18.f || Hour<6.f;
    const bool ShiftChanged=AssistantShift!=int32(Night);
    AssistantShift=int32(Night);

    for (int32 Slot = 0; Slot < 2; ++Slot)
    {
        AMountainObservatoryAssistant* Asst = AssistantNpcs[Slot].Get();
        if (!IsValid(Asst) || (!ShiftChanged && Now < NextAssistantAnimSwitchAt[Slot] && Asst->GetResearchAnim()!=EScientistResearchAnim::Rest)) continue;

        const EScientistResearchAnim Current = Asst->GetResearchAnim();
        EScientistResearchAnim Next = EScientistResearchAnim::StandingIdle;
        if (ShiftChanged || Current == EScientistResearchAnim::Rest || Current == EScientistResearchAnim::StandingIdle)
        {
            // Dome staff observe at night and record by day. Study staff read before evening review.
            Next = ((Slot==0)==Night) ? EScientistResearchAnim::StudyNotes : EScientistResearchAnim::WriteCalc;
            NextAssistantAnimSwitchAt[Slot] = Now + ResearchAnimRng.FRandRange(10.0f, 16.0f);
        }
        else
        {
            Next = EScientistResearchAnim::StandingIdle;
            NextAssistantAnimSwitchAt[Slot] = Now + ResearchAnimRng.FRandRange(4.5f, 8.5f);
        }
        Asst->SetResearchAnim(Next, false);
    }
}


// Rescued branch of UpdateAuthorityEncounter
    if (bRescuedNow)
    {
        if(bCompoundNavInvoker || AssetPreload.IsValid() || bAssetsReady || Witch2F.IsValid() ||
            OuterMonsters[0].IsValid() || OuterMonsters[1].IsValid() || OuterMonsters[2].IsValid())
            DespawnEncounterMonsters();
        const double Now = World->GetTimeSeconds();
        SetResearchActivity(HasVisitor(World),Now);
        TickDailyPassiveSoulIncome();
        return;
    }

// Tick
void UObservatoryScientistQuestSubsystem::Tick(float DeltaTime)
{
    Super::Tick(DeltaTime);
    UWorld* World = GetWorld();
    if (!World) return;
    const double Now = World->GetTimeSeconds();
    if (Now < NextTickAt)
    {
        if (bResearchAwake && World->GetNetMode()!=NM_Client && Hills.IsValid() && Hills->bReady && (RouteNode!=Destination || LegEnd!=INDEX_NONE || bBetweenNodes))
            MoveResearcher(DeltaTime);
        return;
    }
    bResearchAwake = false;
    NextTickAt = Now + 0.25;

    ResolveWorldActors();
    if (!Hills.IsValid()) return;

    const FScientistRescueQuestState& State = Hills->GetScientistRescueQuestState();
    if (State.IsCompleted() || State.bScientistRescued)
    {
        if (AssetPreload.IsValid() || bAssetsReady)
        {
            if (AssetPreload.IsValid())
            {
                AssetPreload->CancelHandle();
                AssetPreload.Reset();
            }
            bAssetsReady = false;
        }
    }
    else if (World->GetNetMode()!=NM_Client && IsAnyPlayerNearObservatory(State.IsActive()?26000.f:22000.f))
    {
        RequestEncounterAssets();
    }

    if (!bInitializedObservedState)
    {
        NotifyQuestStateChanged(Hills.Get());
    }

    TickLocalProximityFocus();
    if(World->GetNetMode()==NM_Client)
    {
        if(State.IsCompleted() || State.bScientistRescued) NextTickAt=Now+1.;
        return;
    }
    UpdateAuthorityEncounter();
    if(bResearchAwake && (RouteNode!=Destination || LegEnd!=INDEX_NONE || bBetweenNodes)) MoveResearcher(DeltaTime);
}

// Editor-only path query
#if WITH_EDITOR
// Only the headless map audit can run this fixture. No gameplay world or savegame.
struct FObservatoryRouteCheck
{
    static void Run(UWorld* World)
    {
        if(!IsRunningCommandlet() || !World || World->IsGameWorld() ||
            !World->GetMapName().Contains(TEXT("ForestPathVillage"))) return;
        auto* Test = NewObject<UObservatoryScientistQuestSubsystem>(World,NAME_None,RF_Transient);
        FActorSpawnParameters Spawn;
        Spawn.ObjectFlags=RF_Transient;
        Spawn.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
        const auto& Path=ObservatoryRoute();
        const FVector Offset(0,0,AMountainObservatoryScientist::CapsuleHalfHeight);
        auto* Doctor=World->SpawnActor<AMountainObservatoryScientist>(Path[2]+Offset,FRotator::ZeroRotator,Spawn);
        auto* Clock=World->SpawnActor<AFPSWeatherManager>(FVector::ZeroVector,FRotator::ZeroRotator,Spawn);
        if(!Doctor || !Clock)
        {
            UE_LOG(LogTemp,Error,TEXT("OBS_R3 fixture spawn failed"));
            if(Doctor) Doctor->Destroy();
            if(Clock) Clock->Destroy();
            return;
        }
        Test->ScientistNpc=Doctor;
        Test->Weather=Clock;
        Doctor->SetRescued(true);
        Doctor->SetStationedInStudy2F(true);
        // Optional pose capture for the non-interactive motion commandlet only.
        USkeletalMeshComponent* Probe=nullptr;
        if (FParse::Param(FCommandLine::Get(),TEXT("ObsStairPose")))
        {
            Doctor->ApplyAppearance();
            Probe=Doctor->GetBodyMesh();
            Probe->SetUpdateAnimationInEditor(true);
            Probe->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
            Probe->bEnableUpdateRateOptimizations=false;
        }
        // Use the actual placed door, hinge and collision, with no map save.
        AColdSteelDoor* Door=nullptr;
        for(TActorIterator<AColdSteelDoor> It(World);It;++It)
            if(It->ActorHasTag(TagObsLabDoor3F)) { Door=*It; break; }
        if(!Door || !Door->GetActorEnableCollision())
        {
            UE_LOG(LogTemp,Error,TEXT("OBS_R9 missing live 3F door collision"));
            Doctor->Destroy(); Clock->Destroy(); return;
        }
        const bool WasLocked=Door->IsQuestLocked();
        const bool WasOpen=Door->IsDoorOpen();
        Door->PrepareBuildPreview();
        if(Door->ActorHasTag(TEXT("Door.OpenInwardOnly"))) Door->SetInwardOnly();
        Door->SetQuestLocked(false);
        Test->LabDoor3F=Door;
        int32 Failures=0;
        int32 Openings=0;
        int32 ProtectedCloses=0;
        for(int32 Slot=0; Slot<2; ++Slot)
        {
            const FVector Feet=Slot ? ScientistRescueQuest::AssistantFemale2FWorld : ScientistRescueQuest::AssistantMale3FWorld;
            auto* Staff=World->SpawnActor<AMountainObservatoryAssistant>(
                Feet+FVector(0,0,AMountainObservatoryAssistant::CapsuleHalfHeight),FRotator::ZeroRotator,Spawn);
            if(!Staff) { ++Failures; continue; }
            Staff->SetAssistantRole(Slot ? EObservatoryAssistantRole::Female2F : EObservatoryAssistantRole::Male3F);
            Test->AssistantNpcs[Slot]=Staff;
        }
        double SimTime=10.;
        auto Drive=[&](float Hour, int32 Goal, float Dt, int32 PauseAt)
        {
            Door->SetDoorOpenAuto(false,1.f,false);
            Door->Tick(5.f);
            Clock->NormalizedDayTime=Hour/24.f;
            Test->SetResearchActivity(true,SimTime);
            double MaxJump=0.;
            int32 Steps=0;
            int32 Waits=0;
            int32 Transfers=0;
            bool Paused=false;
            bool CheckedClose=false;
            for(;Steps<12000;++Steps)
            {
                if(Test->RouteNode==Goal && Test->LegEnd==INDEX_NONE && !Test->bBetweenNodes) break;
                const FVector Before=Doctor->GetActorLocation();
                if(!Paused && Test->RouteNode==PauseAt && Test->bBetweenNodes)
                {
                    Test->SetResearchActivity(false,SimTime);
                    for(auto& A:Test->AssistantNpcs)
                        if(!A.IsValid() || A->GetResearchAnim()!=EScientistResearchAnim::Rest) ++Failures;
                    Test->MoveResearcher(Dt);
                    if(Doctor->GetResearchAnim()!=EScientistResearchAnim::Rest || !Doctor->GetActorLocation().Equals(Before)) ++Failures;
                    SimTime+=10.;
                    Test->SetResearchActivity(true,SimTime);
                    Paused=true;
                }
                // The editor world clock is stopped. Skip only the wait timer, never the sweep.
                Door->Tick(Dt);
                const bool OpenBefore=Door->IsDoorOpen();
                Test->RetryAt=Test->NextDoorAttemptAt=0.;
                Test->MoveResearcher(Dt);
                if(!OpenBefore && Door->IsDoorOpen()) ++Openings;
                if(!CheckedClose && Door->IsDoorOpen() && Doctor->GetActorLocation().Z>7450 &&
                    FVector::Dist2D(Doctor->GetActorLocation(),Door->GetActorLocation())<35.)
                {
                    Door->CloseDoor();
                    if(!Door->IsDoorOpen()) ++Failures; else ++ProtectedCloses;
                    CheckedClose=true;
                }
                SimTime+=Dt;
                if(Probe && (Hour==19.f || Hour==8.f) && Doctor->GetActorLocation().Y>39630.)
                {
                    // UAnimInstance guards native proxy Update by engine frame, not by
                    // TickAnimation calls. This commandlet loop has no engine pump.
                    ++GFrameCounter;
                    Probe->TickAnimation(Dt,false);
                    Probe->RefreshBoneTransforms();
                    // File logging only, sampled on the actual swept path. Useful for
                    // detecting broken reference poses, ticks, clock and foot phase.
                    const FVector Base=Probe->GetComponentLocation()-FVector(-17520,39815,7023);
                    FString Line=FString::Printf(TEXT("%.0f,%d,%.4f,%.4f,%.4f,%.4f"),
                        Hour,Steps,Base.X,Base.Y,Base.Z,Probe->GetComponentRotation().Yaw);
                    for(const TCHAR* Key : {TEXT("pelvis"),TEXT("head"),TEXT("foot_r"),TEXT("foot_l"),TEXT("hand_r"),TEXT("hand_l")})
                    {
                        const FVector V=Probe->GetSocketTransform(FName(Key),RTS_Component).GetLocation();
                        Line+=FString::Printf(TEXT(",%.4f,%.4f,%.4f"),V.X,V.Y,V.Z);
                    }
                    UE_LOG(LogTemp,Log,TEXT("OBS_R5_SAMPLE %s"),*Line);
                }
                MaxJump=FMath::Max(MaxJump,FVector::Dist2D(Before,Doctor->GetActorLocation()));
                if(Test->RetryAt>0. && ++Waits>180)
                {
                    const auto* Leaf=Door->GetInteractionLeaf();
                    UE_LOG(LogTemp,Display,TEXT("OBS_R9 stuck leg=%d leaf=%s extent=%s"),
                        Test->LegEnd,*Leaf->Bounds.Origin.ToString(),*Leaf->Bounds.BoxExtent.ToString());
                    break;
                }
                if(Doctor->GetResearchAnim()==EScientistResearchAnim::SitDown ||
                    Doctor->GetResearchAnim()==EScientistResearchAnim::StandUp) ++Transfers;
            }
            const bool Ok=Test->RouteNode==Goal && FVector::Dist2D(Doctor->GetActorLocation(),Path[Goal])<1. &&
                MaxJump<=105.*Dt+.02 && (PauseAt<0 || Paused) && (Goal!=0 || Doctor->GetResearchAnim()==EScientistResearchAnim::SeatedWork);
            if(!Ok) ++Failures;
            UE_LOG(LogTemp,Display,TEXT("OBS_R3 hour=%.1f goal=%d node=%d steps=%d waits=%d chairFrames=%d pause=%d jump=%.2f location=%s ok=%d"),
                Hour,Goal,Test->RouteNode,Steps,Waits,Transfers,Paused,MaxJump,*Doctor->GetActorLocation().ToString(),Ok);
        };
        Drive(11,0,1.f/60,1);
        Drive(16,2,1.f/30,0);
        Drive(19,Path.Num()-1,1.f/60,16);
        Drive(8,2,1.f/30,23);
        auto* Blocker=World->SpawnActor<AMountainObservatoryScientist>(FVector(-17520,39015,7112),FRotator::ZeroRotator,Spawn);
        if(Blocker)
        {
            Drive(21,Path.Num()-1,1.f/24,-1);
            Blocker->Destroy();
        }
        else ++Failures;
        if(Openings<3 || ProtectedCloses<3) ++Failures;
        UE_LOG(LogTemp,Display,TEXT("OBS_R9 door openings=%d blockedCloses=%d"),Openings,ProtectedCloses);
        Door->SetDoorOpenAuto(WasOpen,1.f,false);
        Door->Tick(2.f);
        Door->SetQuestLocked(WasLocked);
        for(auto& Staff:Test->AssistantNpcs) if(Staff.IsValid()) Staff->Destroy();
        Doctor->Destroy();
        Clock->Destroy();
        UE_LOG(LogTemp,Display,TEXT("OBS_R3 complete failures=%d"),Failures);
    }
};
static FAutoConsoleCommandWithWorld GObservatoryRouteCheck(
    TEXT("fps.ObservatoryRouteCheck"),TEXT("Transient observatory route checks for editor commandlets."),
    FConsoleCommandWithWorldDelegate::CreateStatic(&FObservatoryRouteCheck::Run));
#endif
