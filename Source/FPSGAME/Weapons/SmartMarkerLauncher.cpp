#include "SmartMarkerLauncher.h"
#include "Components/MeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "GunsmithSystem.h"

// The newer gameplay controller owns both definitions when installed.
#if !__has_include("G18HuntComponent.h")
bool SmartMarkerLauncher::Installed(const FColdSteelItem& Item,const UGunsmithSystem* Catalog)
{
    return Catalog && Supports(Item.Definition) && Catalog->Installed(Item).FindRef(Slot)==Id;
}

UStaticMeshComponent* SmartMarkerLauncher::On(const UMeshComponent* Host)
{
    if(!IsValid(Host))return nullptr;
    static const FName LauncherName(TEXT("SM_P18_MarkerLauncher"));
    for(USceneComponent* Child:Host->GetAttachChildren())
    {
        auto* Part=Cast<UStaticMeshComponent>(Child);
        if(IsValid(Part) && Part->GetStaticMesh() && Part->GetStaticMesh()->GetFName()==LauncherName)
            return Part;
    }
    return nullptr;
}
#endif
