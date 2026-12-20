    {
        FFishingCastAuthority Ticket;
        Check(!Ticket.Consume(7,0.),TEXT("no reward without an open cast"));
        Ticket.Begin(1,100.,FVector::ZeroVector,7.5f);
        Check(!Ticket.Strike(1,100.01) && !Ticket.Strike(2,110.) && !Ticket.Consume(2,112.),TEXT("reject early strike and stale cast"));
        Check(Ticket.Strike(1,110.) && !Ticket.Strike(1,111.) && Ticket.Consume(1,113.) && !Ticket.Consume(1,116.),TEXT("one strike and one catch per cast"));
        Ticket.Begin(2,120.,FVector::ZeroVector,30.f);
        Ticket.bOpen=false;
        Check(!Ticket.Strike(2,160.) && !Ticket.Consume(2,168.),TEXT("cancelled cast is terminal"));
        Ticket.Begin(3,200.,FVector::ZeroVector,30.f);
        Check(Ticket.Strike(3,234.) && !Ticket.Consume(3,520.),TEXT("expired cast is terminal"));
    }
    auto Legacy=[&](const TCHAR* Kind,int X,int Y,int C)
    {
        auto It=M->CreateItem(Kind,1);
        TSharedPtr<FJsonObject> Data;
        FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(It.Data),Data);
        if (Data)
        {
            Data->SetNumberField(TEXT("grid_w"),X);Data->SetNumberField(TEXT("grid_h"),Y);
            It.Data.Empty();
            FJsonSerializer::Serialize(Data.ToSharedRef(),TJsonWriterFactory<>::Create(&It.Data));
        }
        It.Width=X;It.Height=Y;It.Place=0;It.Cell=C;It.Container.Reset();It.bRotated=false;
        return It;
    };
    {
        auto P=Blank;
        P.Items.Reset();
        const int32 LastCell=18*ColdSteelInventory::BagRows(P.Items)-1;
        P.Items={Legacy(SilverTrout,1,2,0),Legacy(TEXT("fish_king_trout"),2,3,2),Legacy(CuredTrout,1,1,LastCell),Legacy(LakeTrout,1,3,5)};
        const auto Prev=P.Items;
        bool Changed=false;FString Reason;
        bool OK=ColdSteelInventory::MigrateAuthoredGridFootprints(P,Changed,Reason) && Changed && P.Items.Num()==4;
        for(int32 I=0;I<P.Items.Num() && OK;++I)
        {
            const auto& F=P.Items[I];
            OK &= F.Width==1 && F.Height==3 && F.InstanceId==Prev[I].InstanceId && F.Count==Prev[I].Count;
        }
        Check(OK && P.Items[2].Cell!=LastCell,TEXT("legacy silver, lake, king and dried grid migration at bag boundary ")+Reason);
        if(OK)
        {
            const auto Second=P.Items;
            bool Again=false;
            Check(ColdSteelInventory::MigrateAuthoredGridFootprints(P,Again,Reason) && P.Items[2].Cell==Second[2].Cell && P.Items.Num()==4,TEXT("second load keeps cells and identity"));
        }
    }
    {
        auto Full=Blank;Full.Items.Reset();
        const int Capacity=ColdSteelInventory::BagRows(Full.Items)*18;
        for(int I=0;I<Capacity;++I)
        {
            auto SaltCell=M->CreateItem(DrySalt,1);SaltCell.Place=0;SaltCell.Cell=I;SaltCell.Container.Reset();Full.Items.Add(SaltCell);
        }
        auto Old=Legacy(CuredTrout,1,1,Capacity-1);Old.Count=7;
        if(Capacity>0) Full.Items.Last()=Old;
        bool Changed=false;FString Reason;
        const bool Moved=ColdSteelInventory::MigrateAuthoredGridFootprints(Full,Changed,Reason);
        Check(Moved && Changed && Count(Full,CuredTrout)==7 && Full.Items.Num()==Capacity,TEXT("full bag migrates whole dried stack to warehouse ")+Reason);
        M->AdoptNetMirror(Full);
        M->CurrentPawn=W->SpawnActor<AFPSGAMECharacter>();
        const auto FullStamp=M->Snapshot();
        const TArray<TPair<FString,int64>> Catch={{SilverTrout,1}};
        const bool Dropped=M->CommitDungeonEvent(FullStamp,NAME_None,Catch,FVector(65.,0.,0.),nullptr);
        Check(Dropped && M->ProfileView().Items.ContainsByPredicate([](const FColdSteelItem& I){
            return I.Place==2 && I.Definition==SilverTrout && I.Height==3 && I.Width==1 && I.Count==1;
        }),TEXT("full bag commits an actual local drop ")+M->ResultMessage());
    }
