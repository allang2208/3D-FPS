#pragma once
#include "ShadowSundialGeometry.h"
#include "DynamicMesh/DynamicMesh3.h"
#include "DynamicMesh/DynamicMeshAttributeSet.h"

// An isolated quad has two triangles, four vertices, and no edges shared with
// another quad. Preserve that topology when it already exists. Never assume
// geometry indices and overlay element indices coincide after a tail shrink.
namespace ShadowDialStream
{
using namespace ShadowDial;
using namespace UE::Geometry;
struct FLayer
{
    FDynamicMesh3& M;
    int32 Prior;
    int32 Used=0;
    explicit FLayer(FDynamicMesh3& Mesh):M(Mesh),Prior(Mesh.TriangleCount())
    {
        if(!M.HasAttributes())M.EnableAttributes();
        if(!M.Attributes()->HasPrimaryColors())M.Attributes()->EnablePrimaryColors();
    }
    void Write(V A,V B,V D,V E,C CA,C CB,C CD,C CE,int Tile)
    {
        auto* Colors=M.Attributes()->PrimaryColors();
        auto* UV=M.Attributes()->PrimaryUV();
        const FVector2f Lo(Atlas(Tile%4,false),Atlas(Tile/4,false));
        const FVector2f Hi(Atlas(Tile%4,true),Atlas(Tile/4,true));
        const V Points[4]={A,B,D,E};
        const C Tints[4]={CA,CB,CD,CE};
        const FVector2f Tex[4]={Lo,{Hi.X,Lo.Y},Hi,{Lo.X,Hi.Y}};
        auto Pos=[&](int I){const V& Q=Points[I];return FVector3d(100.*Q.x,-100.*Q.y,100.*Q.z);};
        auto Pigment=[&](int I){const C& K=Tints[I];return FVector4f(float(K.r),float(K.g),float(K.b),float(K.a));};
        if(Used<Prior)
        {
            // Every triangle pair is emitted in ABC, ACD order by both sinks.
            const auto V0=M.GetTriangle(Used),V1=M.GetTriangle(Used+1);
            const auto C0=Colors->GetTriangle(Used),C1=Colors->GetTriangle(Used+1);
            const auto U0=UV->GetTriangle(Used),U1=UV->GetTriangle(Used+1);
            for(int I=0;I<4;++I)
            {
                M.SetVertex(I<3?V0[I]:V1.C,Pos(I));
                Colors->SetElement(I<3?C0[I]:C1.C,Pigment(I));
                UV->SetElement(I<3?U0[I]:U1.C,Tex[I]);
            }
        }
        else
        {
            auto* Normals=M.Attributes()->PrimaryNormals();
            int32 Vi[4],Ci[4],Ni[4],Ui[4];
            for(int I=0;I<4;++I)
            {
                Vi[I]=M.AppendVertex(Pos(I));
                Ci[I]=Colors->AppendElement(Pigment(I));
                Ni[I]=Normals->AppendElement(FVector3f(0,0,1));
                Ui[I]=UV->AppendElement(Tex[I]);
            }
            for(int J=1;J<=2;++J)
            {
                const auto Tri=[J](const int32* X){return FIndex3i(X[0],X[J],X[J+1]);};
                const int32 Id=M.AppendTriangle(Tri(Vi));
                if(Id>=0)
                {
                    Colors->SetTriangle(Id,Tri(Ci));Normals->SetTriangle(Id,Tri(Ni));UV->SetTriangle(Id,Tri(Ui));
                }
            }
        }
        Used+=2;
    }
    void Finish()
    {
        // Remove in reverse order. Re-appending will consume low IDs first.
        for(int32 I=Prior-1;I>=Used;--I)M.RemoveTriangle(I,true,false);
    }
};
struct FStream
{
    FLayer Glow,InkLayer;
    FStream(FDynamicMesh3& Gold,FDynamicMesh3& Shadow):Glow(Gold),InkLayer(Shadow){}
    void Quad(bool bInk,V A,V B,V D,V E,C CA,C CB,C CD,C CE,int Tile)
    {
        (bInk?InkLayer:Glow).Write(A,B,D,E,CA,CB,CD,CE,Tile);
    }
    void Finish(){Glow.Finish();InkLayer.Finish();}
};
}
