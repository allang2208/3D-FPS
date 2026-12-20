#include "Monsters/ShadowDialStream.h"
#include "baseline.inl"
namespace DialCompare
{
using namespace UE::Geometry;
using namespace ShadowDial;
static bool Same(const FDynamicMesh3& A,const FDynamicMesh3& B)
{
    if(A.TriangleCount()!=B.TriangleCount()||A.VertexCount()!=B.VertexCount())return false;
    const auto* L=A.Attributes();const auto* R=B.Attributes();
    for(int T=0;T<A.TriangleCount();++T)
    {
        if(!B.IsTriangle(T))return false;
        const auto X=A.GetTriangle(T),Y=B.GetTriangle(T);
        for(int K=0;K<3;++K)
        {
            if(A.GetVertex(X[K])!=B.GetVertex(Y[K]))return false;
            auto Eq=[&](auto* E,auto* F){return E->GetElement(E->GetTriangle(T)[K])==F->GetElement(F->GetTriangle(T)[K]);};
            if(!Eq(L->PrimaryColors(),R->PrimaryColors())||!Eq(L->PrimaryUV(),R->PrimaryUV())||!Eq(L->PrimaryNormals(),R->PrimaryNormals()))return false;
        }
    }
    return true;
}
static int Run(FString& Out,const FString& Report)
{
    FString Csv=TEXT("distance,pass,frame,triangles,before_ms,after_ms\n");
    for(int Distance:{6,27})
    {
        TArray<double> Old,New;
        FDynamicMesh3 Gold,Ink;
        int Peak=0,StaticFrames=0;
        int64 Faces=0;
        for(int Pass=0;Pass<=7;++Pass)for(int I=0;I<180;++I)
        {
            Pose P{};P.time=I/60.;P.face={-1,0,0};P.eye={-double(Distance),-3,1.65};
            P.pivot={2.4,-.6,1.65};P.jewel={2.4,-.6,1.42};
            P.tip[0]={1.8,.18,1.72};P.tip[1]={1.78,-1.2,1.74};P.tip[2]={1.79,.15,1.73};P.yaw=-2.;
            auto Stream=[&]()
            {
                ShadowDialStream::FStream Target(Gold,Ink);
                Painter<ShadowDialStream::FStream> PainterB{Target,P};PainterB.Draw();Target.Finish();
                if(Pass==0&&Target.Glow.Prior==Target.Glow.Used&&Target.InkLayer.Prior==Target.InkLayer.Used)++StaticFrames;
            };
            auto Base=[&]()
            {
                LordBench::FDraw Target;
                Painter<LordBench::FDraw> PainterA{Target,P};PainterA.Draw();
                if(Pass==0)
                {
                    if(!Same(Target.Glow,Gold)||!Same(Target.Ink,Ink)||Target.Fire.TriangleCount()!=0)return false;
                    Faces+=Gold.TriangleCount()+Ink.TriangleCount();
                }
                return true;
            };
            if(!Pass)
            {
                Stream();
                if(!Base()){Out+=FString::Printf(TEXT("Mismatch at d=%d i=%d\n"),Distance,I);return 7;}
                continue;
            }
            double A=0,B=0;
            for(int J=0;J<2;++J)
            {
                const auto Begin=FPlatformTime::Seconds();
                if((Pass+J+I)%2){Stream();B=(FPlatformTime::Seconds()-Begin)*1000.;}
                else{Base();A=(FPlatformTime::Seconds()-Begin)*1000.;}
            }
            Old.Add(A);New.Add(B);
            const int N=Gold.TriangleCount()+Ink.TriangleCount();Peak=FMath::Max(Peak,N);
            Csv+=FString::Printf(TEXT("%d,%d,%d,%d,%.7f,%.7f\n"),Distance,Pass,I,N,A,B);
        }
        Old.Sort();New.Sort();
        Out+=FString::Printf(TEXT("distance=%d n=%d peak=%d stable=%d exact_faces=%lld before=%.5f p95=%.5f after=%.5f p95=%.5f\n"),Distance,Old.Num(),Peak,StaticFrames,Faces,Old[Old.Num()/2],Old[int(.95*Old.Num())],New[New.Num()/2],New[int(.95*New.Num())]);
    }
    return FFileHelper::SaveStringToFile(Csv,*(Report+TEXT(".csv")),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM)?0:9;
}
}
