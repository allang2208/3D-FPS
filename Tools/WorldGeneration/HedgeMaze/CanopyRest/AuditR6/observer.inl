    static UActorComponent* Component(AActor* A,const TCHAR* Name)
    {
        if(!A)return nullptr;
        TInlineComponentArray<UActorComponent*> Parts;
        A->GetComponents(Parts);
        for(auto* P:Parts)if(P&&P->GetClass()->GetName()==Name)return P;
        return nullptr;
    }
    static int32 ReadPhase(AActor* A)
    {
        auto* C=Component(A,TEXT("FPSFurnitureRestComponent"));
        if(!C)return -1;
        auto* S=FindFProperty<FStructProperty>(C->GetClass(),TEXT("State"));
        return FindFProperty<FByteProperty>(S->Struct,TEXT("Phase"))->GetPropertyValue_InContainer(S->ContainerPtrToValuePtr<void>(C));
    }
    static float Sanity(AActor* A,float Set=-1.f)
    {
        auto* C=Component(A,TEXT("FPSSurvivalComponent"));
        if(!C)return -1.f;
        auto* S=FindFProperty<FStructProperty>(C->GetClass(),TEXT("State"));
        auto* P=FindFProperty<FFloatProperty>(S->Struct,TEXT("Sanity"));
        auto* V=S->ContainerPtrToValuePtr<void>(C);
        if(Set>=0.f&&A->HasAuthority()){P->SetPropertyValue_InContainer(V,Set);A->ForceNetUpdate();}
        return P->GetPropertyValue_InContainer(V);
    }
    FTransform Bed,Bench;
    double Mark=0,LastT=0;
    float BaseSan=0,LastSample=0;
    int LastHost=-2,LastGuest=-2;
    bool Furniture(AActor* G)
    {
        TInlineComponentArray<UInstancedStaticMeshComponent*> Comps;G->GetComponents(Comps);
        bool A=false,B=false;
        for(auto* M:Comps)
        {
            if(!M->GetStaticMesh())continue;
            if(M->GetStaticMesh()->GetFName()==TEXT("SM_CR3_OakSeat"))A=M->GetInstanceTransform(0,Bench,true);
            if(M->GetStaticMesh()->GetFName()==TEXT("SM_CR2_Rest"))B=M->GetInstanceTransform(0,Bed,true);
        }
        return A&&B;
    }
    FRotator Aim(APawn* P,bool Seat) const
    {
        FVector Dot=Seat?Bench.TransformPositionNoScale(FVector(0,P->HasAuthority()?-53.6:53.6,60.)):Bed.TransformPositionNoScale(FVector(-21,0,95.));
        FVector Eye=P->GetActorLocation()+FVector(0.,0.,74.);
        if(P->IsLocallyControlled()&&(bClient||Seat))
        {
            FRotator View;
            FVector Live;
            CastChecked<APlayerController>(P->GetController())->GetPlayerViewPoint(Live,View);
            if(FVector::Dist(Live,Eye)<95.)Eye=Live;
        }
        return (Dot-Eye).Rotation();
    }
    void Place(APlayerController* PC,bool Seat,bool Opposite=false)
    {
        auto* P=CastChecked<ACharacter>(PC->GetPawn());
        P->SetCanBeDamaged(false);
        const auto& T=Seat?Bench:Bed;
        FVector Feet=T.TransformPositionNoScale(Seat?FVector(166.,PC->IsLocalController()?-53.6:53.6,3.):FVector(-22.8,Opposite?-174.:164.,4.7));
        auto* Move=P->GetCharacterMovement();
        Move->StopMovementImmediately();
        P->SetActorLocationAndRotation(Feet+FVector(0.,0.,P->GetCapsuleComponent()->GetScaledCapsuleHalfHeight()),FRotator(0,T.Rotator().Yaw+(Seat?180.:-90.),0),false,nullptr,ETeleportType::TeleportPhysics);
        Move->SetMovementMode(MOVE_Walking);
        PC->SetControlRotation(Aim(P,Seat));PC->SetViewTarget(P);
        if(!PC->IsLocalController())PC->ClientSetLocation(P->GetActorLocation(),Aim(P,Seat));
        Note(FString::Printf(TEXT("place seat=%d remote=%d %s SAN=%.3f"),Seat,!PC->IsLocalController(),*P->GetActorLocation().ToString(),Sanity(P,32.f)));
    }
    void Press(APlayerController* PC)
    {
        FVector Eye;FRotator View;PC->GetPlayerViewPoint(Eye,View);
        FHitResult First;FCollisionQueryParams Q(SCENE_QUERY_STAT(CourtReach),false,PC->GetPawn());
        PC->GetWorld()->LineTraceSingleByChannel(First,Eye,Eye+View.Vector()*265.,ECC_Visibility,Q);
        Note(FString::Printf(TEXT("cursor=%d pos=%s eye=%s view=%s hit=%s item=%d"),PC->bShowMouseCursor,*PC->GetPawn()->GetActorLocation().ToString(),*Eye.ToString(),*View.ToString(),*GetNameSafe(First.GetComponent()),First.Item));
        auto* VP=PC->GetWorld()->GetGameViewport()->Viewport;
        const FInputDeviceId Id=FInputDeviceId::CreateFromInternalId(0);
        bool Used=PC->InputKey(FInputKeyEventArgs(VP,Id,EKeys::E,IE_Pressed,FPlatformTime::Cycles64()));
        PC->InputKey(FInputKeyEventArgs(VP,Id,EKeys::E,IE_Released,FPlatformTime::Cycles64()));
        Note(FString::Printf(TEXT("E=%d ignored=%d aim=%s"),Used,PC->IsMoveInputIgnored(),*PC->GetControlRotation().ToString()));
    }
    void Track(AActor* P,int& Old,const TCHAR* Label)
    {
        const int S=ReadPhase(P);
        if(Old!=S&&P)
        {
            Old=S;Note(FString::Printf(TEXT("%s phase=%d SAN=%.3f %s"),Label,S,Sanity(P),*P->GetActorLocation().ToString()));
        }
    }
    bool Net(UWorld* W,AActor* G,double Now)
    {
        const double T=W->GetTimeSeconds();
        const bool Listen=W->GetNetMode()==NM_ListenServer;
        if(Phase==0)
        {
            if(bClient&&(W->GetNetMode()!=NM_Client||Seed(G)!=73109))return true;
            if(!bClient&&!Listen&&W->GetNetMode()!=NM_DedicatedServer)return true;
            if(!bClient&&Seed(G)!=73109&&!Roll(G,73109))return End(TEXT("seed"));
            if(GEngine)GEngine->Exec(W,TEXT("Log LogFurnitureRest Verbose"));
            if(!Snapshot(G)||!Furniture(G))return End(TEXT("T8 missing"));
            Phase=1;Mark=T;
            if(!bClient&&!Listen){Phase=5;Signal(TEXT("ready"));}
        }
        APlayerController* Host=nullptr;
        APlayerController* Guest=nullptr;
        for(auto It=W->GetPlayerControllerIterator();It;++It)
        {
            auto* PC=It->Get();
            if(!PC||!Cast<ACharacter>(PC->GetPawn()))continue;
            if(Listen&&PC->IsLocalController())Host=PC;else Guest=PC;
        }
        APawn* Local=Host?Host->GetPawn():nullptr;
        APawn* Remote=Guest?Guest->GetPawn():nullptr;
        if(bClient)
        {
            for(TActorIterator<ACharacter> I(W);I;++I)
                if(*I!=Remote&&ReadPhase(*I)>0){Track(*I,LastHost,TEXT("late observer"));break;}
        }
        else Track(Local,LastHost,TEXT("host"));
        Track(Remote,LastGuest,TEXT("guest"));
        const int H=ReadPhase(Local),R=ReadPhase(Remote);
        if(Has(TEXT("failed")))return End(TEXT("peer failed"));
        if(T-Mark>32.&&(bClient||Phase!=5)){Signal(TEXT("failed"));return End(TEXT("stage timeout"));}
        if(bClient)
        {
            if(!Guest)return true;
            if(Phase==1&&Has(TEXT("occupied"))&&LastHost==3)
            {
                Note(TEXT("late sees sleeper"));Mark=T;Phase=2;
            }
            if(Phase==2)
            {
                Guest->SetControlRotation(Aim(Remote,false));
                if(T-Mark>4.3)
                {
                    auto* C=Component(Remote,TEXT("FPSFurnitureRestComponent"));
                    C->ProcessEvent(C->FindFunctionChecked(TEXT("ServerInteract")),nullptr);
                    Note(TEXT("challenge occupied bed RPC"));Signal(TEXT("claimed"));Phase=3;Mark=T;
                }
            }
            if(Phase<=3&&Has(TEXT("seat"))){Phase=4;Mark=T;}
            if(Phase==4||Phase==8)
            {
                Guest->SetControlRotation(Aim(Remote,Phase==4));
                if(T-Mark>2.8&&!Guest->IsMoveInputIgnored())
                {
                    Press(Guest);Phase++;Mark=T;
                }
            }
            if((Phase==5||Phase==9)&&R==0&&T-Mark>2.&&T-Mark<12.)
            {
                Guest->SetControlRotation(Aim(Remote,Phase==5));
                if((++Frames%30)==0)
                {
                    Press(Guest);

                }
            }
            if(Phase==5&&R==3){Phase=6;Mark=T;BaseSan=Sanity(Remote);}
            if(Phase==6&&Has(TEXT("leave")))
            {
                Note(FString::Printf(TEXT("owner seated SAN %.3f -> %.3f"),BaseSan,Sanity(Remote)));
                Press(Guest);Phase=7;Mark=T;
            }
            if(Phase==7&&R==0&&Has(TEXT("bed"))){Phase=8;Mark=T;}
            if(Phase==9&&R==3){Phase=10;Mark=T;BaseSan=Sanity(Remote);}
            if(Phase==10&&Has(TEXT("change")))
            {
                Note(FString::Printf(TEXT("owner sleeping SAN %.3f -> %.3f"),BaseSan,Sanity(Remote)));
                Phase=11;Mark=T;Signal(TEXT("owner"));
            }
            if(Phase==11&&Seed(G)==73113&&R==0&&T-Mark>2.)
            {
                Note(FString::Printf(TEXT("post ignored=%d %s"),Guest->IsMoveInputIgnored(),*Remote->GetActorLocation().ToString()));
                if(!Snapshot(G)||Guest->IsMoveInputIgnored()||Remote->GetActorLocation().SizeSquared2D()>FMath::Square(1280.)){Signal(TEXT("failed"));return End(TEXT("client post"));}
                Signal(TEXT("done"));return End(TEXT("client"),true);
            }
            return true;
        }
        if(Phase==1&&T-Mark>3.5&&Host&&!Host->IsMoveInputIgnored()){Place(Host,false);Phase=2;Mark=T;}
        if(Phase==2&&Host)
        {
            Host->SetControlRotation(Aim(Local,false));
            if(T-Mark>1.5){Press(Host);Phase=3;Mark=T;}
        }
        if(Phase==3&&H==3){Signal(TEXT("ready"));Phase=5;Mark=T;}
        if(Phase==5&&Guest)
        {
            if(Listen){Place(Guest,false,true);Signal(TEXT("occupied"));Phase=6;}
            else{Place(Guest,true);Signal(TEXT("seat"));Phase=8;}
            Mark=T;
        }
        if(Phase==6&&Has(TEXT("claimed"))){Phase=7;Mark=T;}
        if(Phase==7&&T-Mark>1.2)
        {
            if(R!=0||H!=3){Signal(TEXT("failed"));return End(TEXT("double booking"));}
            Note(TEXT("no double booking"));Place(Guest,true);Signal(TEXT("seat"));Phase=8;Mark=T;
        }
        if((Phase==8||Phase==11)&&R==3)
        {
            Phase++;Mark=T;LastT=T;BaseSan=Sanity(Remote);
        }
        if((Phase==9||Phase==12)&&T-Mark>4.1&&Sanity(Remote)!=BaseSan&&Sanity(Remote)!=LastSample)
        {
            double Gain=(Sanity(Remote)-BaseSan)/(T-LastT);
            Note(FString::Printf(TEXT("rate %.4f over %.3fs"),Gain,T-LastT));
            if(FMath::Abs(Gain-(Phase==9?.5:5.))>(Phase==9?.06:.5)){Signal(TEXT("failed"));return End(TEXT("SAN rate"));}
            if(Phase==9){if(Host)Press(Host);else Signal(TEXT("leave"));}
            else Signal(TEXT("change"));
            Phase++;Mark=T;
        }
        if(Phase==9||Phase==12)LastSample=Sanity(Remote);
        if(Phase==10&&Listen&&H==0&&T-Mark>5.5)
        {
            Place(Host,true);Phase=15;Mark=T;
        }
        if(Phase==15)
        {
            Host->SetControlRotation(Aim(Local,true));
            if(T-Mark>2.5){Press(Host);Phase=16;Mark=T;}
        }
        if(Phase==16&&H==3&&R==3)
        {
            double Gap=FVector::Dist(Local->GetActorLocation(),Remote->GetActorLocation());
            Note(FString::Printf(TEXT("two occupied same bench separation=%.3f"),Gap));
            if(FMath::Abs(Gap-107.16)>2.){Signal(TEXT("failed"));return End(TEXT("double seat"));}
            Press(Host);Signal(TEXT("leave"));Phase=17;Mark=T;
        }
        if(((Phase==10&&!Listen)||Phase==17)&&R==0&&(!Listen||H==0)&&T-Mark>5.)
        {
            Place(Guest,false);Signal(TEXT("bed"));Phase=11;Mark=T;
        }
        if(Phase==13&&Has(TEXT("owner")))
        {
            if(!Roll(G,73113)||!Snapshot(G))return End(TEXT("reroll"));
            Phase=14;Mark=T;
        }
        if(Phase==14&&Has(TEXT("done")))
        {
            if(Remote)Note(FString::Printf(TEXT("post ignored=%d %s"),Guest->IsMoveInputIgnored(),*Remote->GetActorLocation().ToString()));
            return End(TEXT("reseed delivered"),LastGuest==0);
        }
        return true;
    }
    void RenderLods()
    {
        TArray<FString> Table;
        for(TObjectIterator<UStaticMesh> I;I;++I)
        {
            if(!I->GetPathName().StartsWith(TEXT("/Game/Dungeons/HedgeMaze/")))continue;
            const auto* D=I->GetRenderData();
            if(!D)continue;
            for(int Index=0;Index<D->LODResources.Num();++Index)
            {
                const auto& L=D->LODResources[Index];
                Table.Add(FString::Printf(TEXT("%s,%d,%d,%d,%d"),*I->GetName(),Index,L.GetNumTriangles(),L.VertexBuffers.StaticMeshVertexBuffer.GetNumTexCoords(),L.Sections.Num()));
            }
        }
        Table.Sort();Write(TEXT("lods.csv"),FString::Join(Table,TEXT("\n")));
    }
    bool Perf(UWorld* W,AActor* G,double Now)
    {
        const TCHAR* Keys[]={TEXT("Bed"),TEXT("NoCrown"),TEXT("NoKit"),TEXT("Bench"),TEXT("Bench"),TEXT("NoKit"),TEXT("NoCrown"),TEXT("Bed"),TEXT("T7"),TEXT("HM_HubConv"),TEXT("T5"),TEXT("T4"),TEXT("T2"),TEXT("HM_HubConv"),TEXT("T7")};
        auto* PC=W->GetFirstPlayerController();
        if(!PC||!PC->GetPawn())return true;
        if(Phase==0)
        {
            if((Seed(G)!=73109&&!Roll(G,73109))||!Snapshot(G)||!Furniture(G))return End(TEXT("perf setup"));
            PC->GetPawn()->SetCanBeDamaged(false);
            PC->GetPawn()->SetActorHiddenInGame(true);
            if(auto* Hud=PC->GetHUD())Hud->bShowHUD=false;
            PC->ConsoleCommand(TEXT("r.VSync 0"),false);
            PC->ConsoleCommand(TEXT("r.ScreenPercentage 100"),false);
            PC->ConsoleCommand(TEXT("t.MaxFPS 0"),false);
            Cam=W->SpawnActor<ACameraActor>();
            auto* C=Cam->GetCameraComponent();C->SetAspectRatio(16.f/9.f);C->bConstrainAspectRatio=true;
            for(TActorIterator<AActor> I(W);I;++I)
            {
                auto* Time=FindFProperty<FFloatProperty>(I->GetClass(),TEXT("NormalizedDayTime"));
                auto* Rate=FindFProperty<FFloatProperty>(I->GetClass(),TEXT("RealSecondsPerGameDay"));
                auto* Skip=I->FindFunction(TEXT("AdvanceGameTime"));
                if(!Time||!Rate||!Skip)continue;
                float Delta=FMath::Fmod(12.65f+24.f-24.f*Time->GetPropertyValue_InContainer(*I),24.f)+.0001f;
                Rate->SetPropertyValue_InContainer(*I,864000.f);I->ProcessEvent(Skip,&Delta);break;
            }
            Solver(G);Phase=1;
        }
        if(Phase==1)
        {
            const bool Other=Shot>=8;
            if(Other&&Seed(G)!=73112&&(!Roll(G,73112)||!Snapshot(G)))return End(TEXT("prior courts"));
            const FVector* C=Centers.Find(Other?Keys[Shot]:TEXT("T8"));
            if(!C||!Cam.IsValid())return End(TEXT("missing theme"));
            const FString K=Keys[Shot];
            const bool Seat=K==TEXT("Bench");
            const FVector Eye=*C+(Other?FVector(-918.,182.,164.):Seat?FVector(140.,535.,134.):FVector(-1000.,-215.,171.));
            const FVector Target=*C+(Other?FVector(0.,0.,221.):Seat?FVector(365.,768.,44.):FVector(52.,-455.,240.));
            TInlineComponentArray<UStaticMeshComponent*> Parts;G->GetComponents(Parts);
            int Hidden=0;
            for(auto* M:Parts)
            {
                FString Name=GetNameSafe(M->GetStaticMesh());
                if(!Name.StartsWith(TEXT("SM_CR")))continue;
                bool Hide=K==TEXT("NoKit")||(K==TEXT("NoCrown")&&Name==TEXT("SM_CR2_Oak"));
                M->SetVisibility(!Hide);
                if(Hide)++Hidden;
            }
            if((K==TEXT("NoKit")&&Hidden!=4)||(K==TEXT("NoCrown")&&Hidden!=1))return End(TEXT("visibility toggle"));
            PC->GetPawn()->SetActorLocation(Eye-FVector(0.,0.,60.),false,nullptr,ETeleportType::TeleportPhysics);
            Cam->SetActorLocationAndRotation(Eye,(Target-Eye).Rotation());
            Cam->GetCameraComponent()->SetFieldOfView(80.f);
            PC->SetViewTarget(Cam.Get());PC->PlayerCameraManager->SetFOV(80.f);
            PC->PlayerCameraManager->SetGameCameraCutThisFrame();
            Phase=2;Frames=0;Deadline=Now+(Preflight?(Shot==0?11.:3.):(Other?(Shot==8?11.:4.):1.3));return true;
        }
        if(Now<Deadline)return true;
        if(!Cam.IsValid()||PC->GetViewTarget()!=Cam.Get()||Seed(G)!=(Shot>=8?73112:73109))return End(TEXT("changed scene"));
        if(Preflight)
        {
            if(++Shot>=4){Preflight=false;Shot=0;RenderLods();Note(TEXT("views warmed"));}
            Phase=1;return true;
        }
        ++Frames;
        if(Frames>48)
        {
            Stats+=FString::Printf(TEXT("%s,%.4f,%.4f,%.4f,%.4f\n"),Keys[Shot],1000.*(Now-Prev),FPlatformTime::ToMilliseconds(GGameThreadTime),FPlatformTime::ToMilliseconds(GRenderThreadTime),FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles(0)));
        }
        Prev=Now;
        if(Frames>=228)
        {
            Note(FString::Printf(TEXT("sampled %s"),Keys[Shot]));Write(TEXT("frames.csv"),Stats);
            if(Shot==9)RenderLods();
            if(++Shot>=UE_ARRAY_COUNT(Keys))return End(TEXT("performance"),true);
            Phase=1;
        }
        return true;
    }
