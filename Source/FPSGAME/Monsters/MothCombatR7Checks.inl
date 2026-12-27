// Included inside RunHeadlessGameplayAudit, never part of a shipping tick.
		{
			using S=ECrimsonAntlerMothState;
			const FVector Start(0,0,MothZ);
			const FVector Fwd=FVector::ForwardVector;
			auto Place=[&](float Distance)
			{
				ResetPlayerVitals();
				Moth->CancelMonsterAttack();
				Moth->SetActorLocationAndRotation(Start,FRotator::ZeroRotator);
				Moth->GetCharacterMovement()->StopMovementImmediately();
				Player->SetActorLocation(FVector(Distance,0,PlayerZ));
				Moth->AntlerRamCooldownLeft=Moth->MeleeSweepCooldownLeft=Moth->DiveCooldownLeft=0;
				Moth->WingGustCooldownLeft=Moth->LullabyCooldownLeft=0;
				Moth->SkillGlobalCooldownLeft=Moth->NormalAttackIntervalLeft=0;
				Moth->SetMonsterTarget(Player);
				Moth->CachedCanAttackTime=-10.;
				Moth->LastStrokeAge=0;
			};
			auto Box=[&](FVector Center,FVector Extent)
			{
				auto* Part=NewObject<UBoxComponent>(Arena);
				Arena->AddInstanceComponent(Part);
				Part->SetBoxExtent(Extent);
				Part->SetCollisionProfileName(TEXT("BlockAll"));
				Part->SetWorldLocation(Center);
				Part->RegisterComponent();
				return Part;
			};
			Check(Moth->AntlerRamTriggerRange==MonsterCombatTuning::AttackDistance(MonsterCombatTuning::UnarmedMeleeRange)
				&& Moth->MeleeSweepTriggerRange==MonsterCombatTuning::AttackDistance(MonsterCombatTuning::ToolMeleeRange)
				&& Moth->DiveHitRange==MonsterCombatTuning::AttackDistance(MonsterCombatTuning::LongMeleeRange),
				TEXT("R7: all three classes consume the project scale once"));
			Place(Moth->AntlerRamTriggerRange+1);
			Check(!Moth->CanAntlerRamTarget(Player),TEXT("R7: outside ram start gate"));
			Place(Moth->MeleeSweepTriggerRange+1);
			Check(!Moth->CanMeleeSweepTarget(Player),TEXT("R7: outside sweep start gate"));
			Place(Moth->DiveMaxRange+1);
			Check(!Moth->CanDiveTarget(Player),TEXT("R7: outside dive start gate"));
			for (const int32 Hz : {15,30,60,120})
			{
				const float Dt=1.f/Hz;
				Place(Moth->AntlerRamTriggerRange);
				const bool RamReady=Moth->CanAntlerRamTarget(Player);
				Moth->TriggerStateForAudit(S::AttackAntlerRam,Player);
				StepWorld(.6f,Dt);
				Check(RamReady && Moth->ActiveSwingHitSet.Contains(Player),*FString::Printf(TEXT("R7: ram boundary %d Hz"),Hz));
				Place(Moth->MeleeSweepTriggerRange);
				const bool SweepReady=Moth->CanMeleeSweepTarget(Player);
				Moth->TriggerStateForAudit(S::AttackMeleeSweep,Player);
				StepWorld(.45f,Dt);
				const bool First=Moth->ActiveSwingHitSet.Contains(Player);
				StepWorld(.4f,Dt);
				Check(SweepReady && First && Moth->bHit2Consumed && Moth->ActiveSwingHitSet.Contains(Player),
					*FString::Printf(TEXT("R7: both wings at sweep boundary %d Hz"),Hz));
				Place(Moth->DiveMaxRange);
				const bool DiveReady=Moth->CanDiveTarget(Player);
				Moth->TriggerStateForAudit(S::AttackDive,Player);
				StepWorld(.8f,Dt);
				Check(DiveReady && Moth->ActiveSwingHitSet.Contains(Player)
					&& FMath::Abs(Moth->GetActorLocation().X-MothStroke::Dive(Moth->DiveLungeSpeed).Length)<1.,
					*FString::Printf(TEXT("R7: full dive stroke and contact at boundary %d Hz"),Hz));
			}
			const auto Curve=MothStroke::Dive(Moth->DiveLungeSpeed);
			const float Horizon=Curve.LeadTime(.36f,Moth->DiveHitStart,Moth->DiveHitEnd,Moth->DiveHitRange,
				FVector(Moth->DiveMaxRange,0,0),FVector(0,190,0));
			const float AtContact=.36f+Horizon;
			Check(AtContact>=Moth->DiveHitStart && AtContact<Moth->DiveHitEnd &&
				FMath::Abs(FVector(Moth->DiveMaxRange,Horizon*190,0).Size()-Curve.At(AtContact)-Moth->DiveHitRange)<.5,
				TEXT("R7: moving intercept solved on the acceleration curve"));
			Place(605);
			Moth->TriggerStateForAudit(S::AttackWingGust,Player);
			StepWorld(.38f,1.f/60);
			const float LockedYaw=float(Moth->GetActorRotation().Yaw);
			Player->SetActorLocation(FVector(430,380,PlayerZ));
			StepWorld(.20f,1.f/60);
			Check(Moth->Front.Kind==1 && FMath::Abs(FMath::FindDeltaAngleDegrees(LockedYaw,Moth->Front.Yaw))<.1f,
				TEXT("R7: late sidestep cannot turn committed wind"));
			Moth->Front.Kind=Moth->Pollen.Kind=0;
			Place(400);
			if (auto* Root=UCombatStatusFormula::GetOrAdd(Moth))
			{
				Root->AddBind(2.f);
				Check(!Moth->CanDiveTarget(Player),TEXT("R7: bound dive denied"));
				Place(200);
				Check(!Moth->CanAntlerRamTarget(Player) && Moth->CanMeleeSweepTarget(Player),
					TEXT("R7: bound gate compares stationary reach per attack"));
				Place(150);
				Check(Moth->CanAntlerRamTarget(Player),TEXT("R7: bound in-place attack retained"));
				Moth->TriggerStateForAudit(S::AttackAntlerRam,Player);
				StepWorld(.58f);
				Check(FVector::Dist2D(Start,Moth->GetActorLocation())<1. && Moth->GetCharacterMovement()->MaxWalkSpeed==0,
					TEXT("R7: no drift during bind"));
				Root->ClearAllDebuffs();
				StepWorld(.07f);
				Check(Moth->GetCharacterMovement()->MaxWalkSpeed>0,TEXT("R7: movement restored after bind"));
			}
			Place(430);
			auto* Corner=Box(FVector(269,0,40),FVector(4,66,40));
			Check(!Moth->CanDiveTarget(Player),TEXT("R7: low obstacle in final 15 cm vetoes pounce"));
			Corner->DestroyComponent();
			auto* Roof=Box(FVector(0,0,235),FVector(70,80,9));
			Check(!Moth->CanDiveTarget(Player),TEXT("R7: low ceiling denies lift"));
			Roof->DestroyComponent();
			Place(430);
			Moth->TriggerStateForAudit(S::AttackDive,Player);
			StepWorld(.33f);
			auto* Barrier=Box(FVector(150,0,105),FVector(12,82,105));
			StepWorld(.13f);
			Check(!Moth->IsAttackingState() && FVector::Dist2D(Start,Moth->GetActorLocation())<1.,
				TEXT("R7: dynamic barrier aborts locked dive before travel"));
			Place(207);
			Check(!Moth->HasMonsterCloseSight(Player) && Moth->GetMonsterStopRange()<Moth->StopRange,
				TEXT("R7: pillar vetoes close stop"));
			Barrier->DestroyComponent();
			Place(550);
			auto* Pillar=Box(FVector(115,0,130),FVector(25,43,130));
			FMonsterSteerMemory Memory;
			const FVector Side=MonsterContextSteering::ComputeGroundSteeringDir(Moth,Fwd,Player,Memory,
				World->GetTimeSeconds(),190.f,true,true);
			Check(!Side.IsNearlyZero() && FMath::Abs(Side.Y)>.10,TEXT("R7: steering finds a side around pillar"));
			Pillar->DestroyComponent();
			auto* DoorL=Box(FVector(120,-106,125),FVector(18,52,125));
			auto* DoorR=Box(FVector(120,106,125),FVector(18,52,125));
			Check(!Moth->HasDiveCorridorClearance(Player,Fwd),TEXT("R7: oversized target gap is never treated as reachable"));
			Place(400);
			Check(Moth->CanDiveTarget(Player),TEXT("R7: 108 cm doorway admits body"));
			DoorL->SetWorldLocation(FVector(120,-84,125));
			DoorR->SetWorldLocation(FVector(120,84,125));
			Check(!Moth->CanDiveTarget(Player),TEXT("R7: 64 cm doorway cannot admit 76 cm body"));
			DoorL->DestroyComponent();
			DoorR->DestroyComponent();
			Place(400);
			auto* Step=Box(FVector(145,0,8),FVector(36,80,8));
			Check(!Moth->CanDiveTarget(Player) && Moth->GetCharacterMovement()->MaxStepHeight>=16.f,
				TEXT("R7: raised stair defers pounce to walking"));
			Step->DestroyComponent();
			Place(400);
			Check(Moth->CanDiveTarget(Player),TEXT("R7: path clears without stale obstruction"));
			Moth->SetActorLocation(FVector(3860,0,MothZ));
			Check(Moth->AvailableStroke(nullptr,Fwd,Curve.Length,false)<150.f,TEXT("R7: no lunge beyond a ledge"));
			// A real second creature occupies the centre lane. Require steering
			// and actual forward progress, not just successful path submission.
			Place(610);
			auto* Other=World->SpawnActor<ACrimsonAntlerMoth>(FVector(82,0,MothZ),FRotator::ZeroRotator,SP);
			if (AI && Other)
			{
				if(auto* PeerAI=Cast<AMonsterAIController>(Other->GetController())) PeerAI->SetDecisionEnabled(false);
				Other->GetCharacterMovement()->DisableMovement();
				FMonsterSteerMemory CrowdMemory;
				const FVector Around=MonsterContextSteering::ComputeGroundSteeringDir(Moth,Fwd,Player,CrowdMemory,
					World->GetTimeSeconds(),180.f,true,true);
				Check(FMath::Abs(Around.Y)>.15,TEXT("R7: same-side crowd creates a passing tangent"));
				double MaxLateral=0, MinClear=10000;
				for(int32 I=0;I<72;++I)
				{
					const bool Moving=AI->NavigateTo(Player->GetNavAgentLocation(),Moth->GetMonsterStopRange(),.22f,1.f/30,Player);
					Moth->SetMonsterLocomotion(Moving,false);
					StepWorld(1.f/30);
					const FVector P=Moth->GetActorLocation();
					MaxLateral=FMath::Max(MaxLateral,FMath::Abs(P.Y));
					MinClear=FMath::Min(MinClear,FVector::Dist2D(P,Other->GetActorLocation()));
					if(P.X>190) break;
				}
				UE_LOG(LogTemp,Display,TEXT("[MOTH-AUDIT] Crowd x=%.2f lateral=%.2f separation=%.2f"),Moth->GetActorLocation().X,MaxLateral,MinClear);
				Check(Moth->GetActorLocation().X>180 && MaxLateral>55 && MinClear>=75,TEXT("R7: pursuit clears a stationary ally without clipping"));
				AI->StopMovement();
				AI->RestoreLedgeOverride();
				Other->Destroy();
			}
			else Check(false,TEXT("R7: spawn crowd fixture"));
			Place(430);
		}
