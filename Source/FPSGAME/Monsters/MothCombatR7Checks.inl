// Included inside RunHeadlessGameplayAudit, never part of a shipping tick.
// Calibrated to R8 3x giant moth scale (62x148 capsule, 450/480/780 melee/dive gates, ActionPlayRate=0.82).
		{
			using S=ECrimsonAntlerMothState;
			const FVector Start(0,0,MothZ);
			const FVector Fwd=FVector::ForwardVector;
			const float RateInv = 1.f / FMath::Max(0.25f, Moth->ActionPlayRate);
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
			Check(Moth->AntlerRamTriggerRange==MothStroke::Short
				&& Moth->MeleeSweepTriggerRange==MothStroke::Sweep
				&& Moth->DiveHitRange==MothStroke::Long,
				TEXT("R8: all three melee classes consume MothStroke 3x reach bases"));
			Place(Moth->AntlerRamTriggerRange+1);
			Check(!Moth->CanAntlerRamTarget(Player),TEXT("R8: outside ram start gate"));
			Place(Moth->MeleeSweepTriggerRange+1);
			Check(!Moth->CanMeleeSweepTarget(Player),TEXT("R8: outside sweep start gate"));
			Place(Moth->DiveMaxRange+1);
			Check(!Moth->CanDiveTarget(Player),TEXT("R8: outside dive start gate"));
			for (const int32 Hz : {15,30,60,120})
			{
				const float Dt=1.f/Hz;
				Place(Moth->AntlerRamTriggerRange);
				const bool RamReady=Moth->CanAntlerRamTarget(Player);
				Moth->TriggerStateForAudit(S::AttackAntlerRam,Player);
				StepWorld(.6f * RateInv,Dt);
				Check(RamReady && Moth->ActiveSwingHitSet.Contains(Player),*FString::Printf(TEXT("R8: ram boundary %d Hz"),Hz));
				Place(Moth->MeleeSweepTriggerRange);
				const bool SweepReady=Moth->CanMeleeSweepTarget(Player);
				Moth->TriggerStateForAudit(S::AttackMeleeSweep,Player);
				StepWorld(.45f * RateInv,Dt);
				const bool First=Moth->ActiveSwingHitSet.Contains(Player);
				StepWorld(.4f * RateInv,Dt);
				Check(SweepReady && First && Moth->bHit2Consumed && Moth->ActiveSwingHitSet.Contains(Player),
					*FString::Printf(TEXT("R8: both wings at sweep boundary %d Hz"),Hz));
				Place(Moth->DiveMaxRange);
				const bool DiveReady=Moth->CanDiveTarget(Player);
				Moth->TriggerStateForAudit(S::AttackDive,Player);
				StepWorld(.8f * RateInv,Dt);
				Check(DiveReady && Moth->ActiveSwingHitSet.Contains(Player)
					&& FMath::Abs(Moth->GetActorLocation().X-MothStroke::Dive(Moth->DiveLungeSpeed).Length)<2.,
					*FString::Printf(TEXT("R8: full dive stroke and contact at boundary %d Hz"),Hz));
			}
			const auto Curve=MothStroke::Dive(Moth->DiveLungeSpeed);
			const float Horizon=Curve.LeadTime(.36f,Moth->DiveHitStart,Moth->DiveHitEnd,Moth->DiveHitRange,
				FVector(Moth->DiveMaxRange,0,0),FVector(0,190,0));
			const float AtContact=.36f+Horizon;
			Check(AtContact>=Moth->DiveHitStart && AtContact<Moth->DiveHitEnd &&
				FMath::Abs(FVector(Moth->DiveMaxRange,Horizon*190,0).Size()-Curve.At(AtContact)-Moth->DiveHitRange)<.5,
				TEXT("R8: moving intercept solved on the acceleration curve"));
			Place(920);
			Moth->TriggerStateForAudit(S::AttackWingGust,Player);
			StepWorld(.38f * RateInv,1.f/60);
			const float LockedYaw=float(Moth->GetActorRotation().Yaw);
			Player->SetActorLocation(FVector(620,560,PlayerZ));
			StepWorld(.22f * RateInv,1.f/60);
			Check(Moth->Front.Kind==1 && FMath::Abs(FMath::FindDeltaAngleDegrees(LockedYaw,Moth->Front.Yaw))<.1f,
				TEXT("R8: late sidestep cannot turn committed wind"));
			Moth->Front.Kind=Moth->Pollen.Kind=0;
			Place(720);
			if (auto* Root=UCombatStatusFormula::GetOrAdd(Moth))
			{
				Root->AddBind(2.f);
				Check(!Moth->CanDiveTarget(Player),TEXT("R8: bound dive denied"));
				Place(400);
				Check(!Moth->CanAntlerRamTarget(Player) && Moth->CanMeleeSweepTarget(Player),
					TEXT("R8: bound gate compares stationary reach per attack"));
				Place(320);
				Check(Moth->CanAntlerRamTarget(Player),TEXT("R8: bound in-place attack retained"));
				Moth->TriggerStateForAudit(S::AttackAntlerRam,Player);
				StepWorld(.58f * RateInv);
				Check(FVector::Dist2D(Start,Moth->GetActorLocation())<1. && Moth->GetCharacterMovement()->MaxWalkSpeed==0,
					TEXT("R8: no drift during bind"));
				Root->ClearAllDebuffs();
				StepWorld(.07f);
				Check(Moth->GetCharacterMovement()->MaxWalkSpeed>0,TEXT("R8: movement restored after bind"));
			}
			Place(780);
			auto* Corner=Box(FVector(460,0,40),FVector(4,90,40));
			Check(!Moth->CanDiveTarget(Player),TEXT("R8: low obstacle in final dive corridor vetoes pounce"));
			Corner->DestroyComponent();
			auto* Roof=Box(FVector(0,0,420),FVector(100,110,9));
			Check(!Moth->CanDiveTarget(Player),TEXT("R8: low ceiling denies 3x dive lift"));
			Roof->DestroyComponent();
			Place(780);
			Moth->TriggerStateForAudit(S::AttackDive,Player);
			StepWorld(.33f * RateInv);
			auto* Barrier=Box(FVector(240,0,160),FVector(12,110,160));
			StepWorld(.13f * RateInv);
			Check(!Moth->IsAttackingState() && FVector::Dist2D(Start,Moth->GetActorLocation())<1.,
				TEXT("R8: dynamic barrier aborts locked dive before travel"));
			Place(410);
			Check(!Moth->HasMonsterCloseSight(Player) && Moth->GetMonsterStopRange()<Moth->StopRange,
				TEXT("R8: pillar vetoes close stop"));
			Barrier->DestroyComponent();
			Place(920);
			auto* Pillar=Box(FVector(210,0,180),FVector(35,62,180));
			FMonsterSteerMemory Memory;
			const FVector Side=MonsterContextSteering::ComputeGroundSteeringDir(Moth,Fwd,Player,Memory,
				World->GetTimeSeconds(),260.f,true,true);
			Check(!Side.IsNearlyZero() && FMath::Abs(Side.Y)>.10,TEXT("R8: steering finds a side around pillar"));
			Pillar->DestroyComponent();
			auto* DoorL=Box(FVector(200,-136,180),FVector(20,52,180));
			auto* DoorR=Box(FVector(200,136,180),FVector(20,52,180));
			Check(!Moth->HasDiveCorridorClearance(Player,Fwd),TEXT("R8: oversized target gap is never treated as reachable"));
			Place(720);
			Check(Moth->CanDiveTarget(Player),TEXT("R8: 168 cm doorway admits 124 cm body"));
			DoorL->SetWorldLocation(FVector(200,-102,180));
			DoorR->SetWorldLocation(FVector(200,102,180));
			Check(!Moth->CanDiveTarget(Player),TEXT("R8: 100 cm doorway cannot admit 124 cm body"));
			DoorL->DestroyComponent();
			DoorR->DestroyComponent();
			Place(720);
			auto* Step=Box(FVector(230,0,8),FVector(48,110,8));
			Check(!Moth->CanDiveTarget(Player) && Moth->GetCharacterMovement()->MaxStepHeight>=16.f,
				TEXT("R8: raised stair defers pounce to walking"));
			Step->DestroyComponent();
			Place(720);
			Check(Moth->CanDiveTarget(Player),TEXT("R8: path clears without stale obstruction"));
			Moth->SetActorLocation(FVector(3800,0,MothZ));
			Check(Moth->AvailableStroke(nullptr,Fwd,Curve.Length,false)<220.f,TEXT("R8: no lunge beyond a ledge"));
			// A real second creature occupies the centre lane. Require steering
			// and actual forward progress, not just successful path submission.
			Place(980);
			auto* Other=World->SpawnActor<ACrimsonAntlerMoth>(FVector(155,0,MothZ),FRotator::ZeroRotator,SP);
			if (AI && Other)
			{
				if(auto* PeerAI=Cast<AMonsterAIController>(Other->GetController())) PeerAI->SetDecisionEnabled(false);
				Other->GetCharacterMovement()->DisableMovement();
				FMonsterSteerMemory CrowdMemory;
				const FVector Around=MonsterContextSteering::ComputeGroundSteeringDir(Moth,Fwd,Player,CrowdMemory,
					World->GetTimeSeconds(),260.f,true,true);
				Check(FMath::Abs(Around.Y)>.15,TEXT("R8: same-side crowd creates a passing tangent"));
				double MaxLateral=0, MinClear=10000;
				for(int32 I=0;I<84;++I)
				{
					const bool Moving=AI->NavigateTo(Player->GetNavAgentLocation(),Moth->GetMonsterStopRange(),.22f,1.f/30,Player);
					Moth->SetMonsterLocomotion(Moving,false);
					StepWorld(1.f/30);
					const FVector P=Moth->GetActorLocation();
					MaxLateral=FMath::Max(MaxLateral,FMath::Abs(P.Y));
					MinClear=FMath::Min(MinClear,FVector::Dist2D(P,Other->GetActorLocation()));
					if(P.X>300) break;
				}
				UE_LOG(LogTemp,Display,TEXT("[MOTH-AUDIT] Crowd x=%.2f lateral=%.2f separation=%.2f"),Moth->GetActorLocation().X,MaxLateral,MinClear);
				Check(Moth->GetActorLocation().X>280 && MaxLateral>85 && MinClear>=120,TEXT("R8: pursuit clears a stationary ally without clipping"));
				AI->StopMovement();
				AI->RestoreLedgeOverride();
				Other->Destroy();
			}
			else Check(false,TEXT("R8: spawn crowd fixture"));
			Place(780);
		}
