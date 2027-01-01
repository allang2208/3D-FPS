// The shadow profile is isolated. Exercise real proposal and authority gates.
const TCHAR* Guns[]={TEXT("ue_m1911"),TEXT("ue_pit_viper2011"),TEXT("ue_g18"),
    TEXT("ue_desert_eagle"),TEXT("ue_dan_wesson715"),TEXT("ue_rsh12")};
for(int32 N=0;N<UE_ARRAY_COUNT(Guns);++N)for(int32 MainSlot:{6,9})
{
    const int32 LeftSlot=MainSlot+2;
    const FString Key=FString::Printf(TEXT("BOOK-HG%02d/%d/"),N+1,MainSlot);
    auto Book=Model->CreateItem(TEXT("ue_alchemy_spellbook"));
    auto Gun=Model->CreateItem(Guns[N]);
    Book.Place=Gun.Place=1;Book.Cell=MainSlot;Gun.Cell=LeftSlot;Gun.Magazine=2;
    const auto Matches=[](const TArray<FColdSteelItem>& Items,const FColdSteelItem& Want)
    {
        const auto* Found=Items.FindByPredicate([&](const auto& I){return I.InstanceId==Want.InstanceId;});
        return Found&&Found->Place==Want.Place&&Found->Cell==Want.Cell&&Found->Magazine==Want.Magazine&&Found->Data==Want.Data;
    };
    for(bool BookFirst:{false,true})
    {
        const FString Prefix=Key+(BookFirst?TEXT("book-first/"):TEXT("gun-first/"));
        const auto Fixed=BookFirst?Book:Gun;
        auto Incoming=BookFirst?Gun:Book;
        const int32 To=Incoming.Cell;
        Incoming.Place=0;Incoming.Cell=0;
        const auto Rejected=[&](const FColdSteelProposal& P)
        {
            return !P.bValid&&P.Reason.Contains(TEXT("魔法书"))&&P.Items.Num()==2&&Matches(P.Items,Fixed)&&Matches(P.Items,Incoming);
        };
        Check(Rejected(ColdSteelInventory::Move({Fixed,Incoming},Incoming.InstanceId,1,To)),Prefix+TEXT("bag rollback"));
        Shadow->Current=Seed;Shadow->Current.Items={Fixed,Incoming};Shadow->Current.ActiveWeaponSlot=MainSlot;
        Check(Rejected(Shadow->ProposeMove(Incoming.InstanceId,1,To)),Prefix+TEXT("drag"));
        Check(ColdSteelInventory::QuickEquipSlot(*Shadow,Incoming)!=To&&
            ColdSteelInventory::ActiveWeaponTarget(*Shadow,Incoming).Slot!=To,Prefix+TEXT("quick target"));
        FColdSteelInventoryRequest Request;Request.Item=Incoming.InstanceId;Request.Cell=To;
        FString Reason;
        Check(!PS->CommitWeaponLoadout(Request,*Shadow,Reason)&&Reason.Contains(TEXT("魔法书"))&&
            Matches(Shadow->Items(),Fixed)&&Matches(Shadow->Items(),Incoming),Prefix+TEXT("authority rollback"));
        Incoming.Place=4;
        Check(Rejected(ColdSteelWarehouse::Transfer({Fixed,Incoming},Incoming.InstanceId,1,To,ColdSteelWarehouse::CellsPerPage)),Prefix+TEXT("warehouse"));
        Incoming.Place=5;
        Check(Rejected(ColdSteelInventory::ColdSteelCompartment::Transfer({Fixed,Incoming},Incoming.InstanceId,1,To,FIntPoint(12,12),
            ColdSteelWarehouse::CellsPerPage)),Prefix+TEXT("compartment"));
        Incoming.Place=1;Incoming.Cell=To+(MainSlot==6?3:-3);
        Check(Rejected(ColdSteelInventory::Move({Fixed,Incoming},Incoming.InstanceId,1,To)),Prefix+TEXT("other loadout"));
    }
    auto LegalGun=Gun;LegalGun.Cell=MainSlot;
    auto LegalBook=Book;LegalBook.Cell=LeftSlot;
    auto BagBook=LegalBook;BagBook.Place=0;BagBook.Cell=0;
    const auto Reverse=ColdSteelInventory::Move({LegalGun,BagBook},BagBook.InstanceId,1,LeftSlot);
    Check(Reverse.bValid&&Matches(Reverse.Items,LegalBook)&&Matches(Reverse.Items,LegalGun),Key+TEXT("gun plus offhand book"));
    Check(!ColdSteelInventory::Move({LegalGun,LegalBook},LegalGun.InstanceId,1,LeftSlot).bValid&&
          !ColdSteelInventory::Move({LegalGun,LegalBook},LegalBook.InstanceId,1,MainSlot).bValid,Key+TEXT("swap rollback"));
    auto Torch=Model->CreateItem(TEXT("ue_wooden_torch"));Torch.Place=0;Torch.Cell=0;
    Check(ColdSteelInventory::Move({Book,Torch},Torch.InstanceId,1,LeftSlot).bValid,Key+TEXT("torch still allowed"));
    auto Profile=Seed;Profile.ActiveWeaponSlot=MainSlot;Profile.Items={Book,Gun};
    FString Issue;
    Check(!ColdSteelInventory::Validate(Profile,Issue)&&Issue.Contains(TEXT("魔法书")),Key+TEXT("invalid profile rejected ")+Issue);
    bool Changed=false;
    const bool Moved=ColdSteelInventory::MigrateAuthoredGridFootprints(Profile,Changed,Issue);
    const auto* SavedGun=Profile.Items.FindByPredicate([&](const auto& I){return I.InstanceId==Gun.InstanceId;});
    Check(Moved&&Changed&&SavedGun&&SavedGun->Place==0&&SavedGun->Magazine==Gun.Magazine&&
        SavedGun->Data==Gun.Data&&Matches(Profile.Items,Book)&&ColdSteelInventory::Validate(Profile,Issue),Key+TEXT("legacy recovery ")+Issue);
    Profile.Items={LegalGun,LegalBook};
    Check(ColdSteelInventory::Validate(Profile,Issue),Key+TEXT("reverse valid ")+Issue);
}
