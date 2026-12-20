#include "Monsters/ShadowDialStream.h"
#include "Components/DynamicMeshComponent.h"
#include "baseline.inl"
namespace LordFrames
{
struct FSpell
{
    UDynamicMeshComponent *Gold=nullptr,*Ink=nullptr;
    void Setup(AActor* Owner)
    {
        auto Make=[&](const FString& S,int Priority)
        {
            const FString Path=TEXT("/Game/Monsters/MineZombies/ShadowWidow/Dial/")+S+TEXT(".")+S;
            auto* Mat=LoadObject<UMaterialInterface>(nullptr,*Path);check(Mat);
            auto* M=NewObject<UDynamicMeshComponent>(Owner);
            Owner->AddInstanceComponent(M);
            M->SetMobility(EComponentMobility::Movable);
            M->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            M->SetGenerateOverlapEvents(false);
            M->SetCanEverAffectNavigation(false);
            M->SetCastShadow(false);
            M->SetReceivesDecals(false);
            M->SetVisibility(false);
            M->bVisibleInRayTracing=false;
            M->bAffectDistanceFieldLighting=false;
            M->SetTangentsType(EDynamicMeshComponentTangentsMode::NoTangents);
            M->SetTranslucentSortPriority(Priority);
            M->RegisterComponent();
            M->SetMaterial(0,Mat);
            M->SetWorldLocation(Owner->GetActorLocation()+FVector(-240,0,0));
            return M;
        };
        Gold=Make(TEXT("M_SW_Filament02"),4);
        Ink=Make(TEXT("M_SW_Penumbra02"),2);
    }
    void Draw(double Seconds,bool New)
    {
        using namespace ShadowDial;
        Pose P{};P.time=Seconds;P.face={-1,0,0};
        P.eye={-7.5,Gold->GetComponentLocation().Y*.01,1.21};
        P.pivot={2.4,0,1.65};P.jewel={2.13,0,1.42};
        P.tip[0]={1.8,.78,1.72};P.tip[1]={1.78,-.6,1.74};P.tip[2]={1.79,.75,1.73};P.yaw=-2.;
        if(!New)
        {
            LordBench::FDraw Target;
            Painter<LordBench::FDraw> A{Target,P};A.Draw();
            auto Show=[](UDynamicMeshComponent* M,UE::Geometry::FDynamicMesh3&& Part)
            {
                if(!Part.TriangleCount()){M->SetVisibility(false);return;}
                M->SetMesh(MoveTemp(Part));M->SetVisibility(true);
            };
            Show(Ink,MoveTemp(Target.Ink));Show(Gold,MoveTemp(Target.Glow));
        }
        else
        {
            ShadowDialStream::FStream Frame(*Gold->GetMesh(),*Ink->GetMesh());
            Painter<ShadowDialStream::FStream> B{Frame,P};B.Draw();Frame.Finish();
            auto Publish=[](UDynamicMeshComponent* Layer,const ShadowDialStream::FLayer& Part)
            {
                if(!Part.Used){Layer->SetVisibility(false);return;}
                if(Part.Prior==Part.Used&&Layer->IsVisible())Layer->FastNotifyPositionsUpdated(false,true,true);
                else Layer->NotifyMeshUpdated();
                Layer->SetVisibility(true);
            };
            Publish(Ink,Frame.InkLayer);Publish(Gold,Frame.Glow);
        }
    }
};
}
