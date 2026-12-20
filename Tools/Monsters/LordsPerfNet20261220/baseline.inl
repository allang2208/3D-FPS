namespace LordBench { using namespace ShadowDial;
struct FDraw
{
    UE::Geometry::FDynamicMesh3 Glow, Ink, Fire;
    FDraw()
    {
        for(auto* M : {&Glow,&Ink})
        {
            M->EnableAttributes();
            M->Attributes()->EnablePrimaryColors();
        }
    }
    void Quad(bool bInk,V A,V B,V D,V E,C CA,C CB,C CD,C CE,int ProfileId)
    {
        using namespace UE::Geometry;
        const bool IsFire=ProfileId>=16;
        if(IsFire&&!Fire.HasAttributes())
        {
            Fire.EnableAttributes();
            Fire.Attributes()->EnablePrimaryColors();
        }
        auto& M=IsFire?Fire:(bInk?Ink:Glow);
        auto* Colors=M.Attributes()->PrimaryColors();
        auto* Normals=M.Attributes()->PrimaryNormals();
        auto* UV=M.Attributes()->PrimaryUV();
        const int32 Base=M.MaxVertexID();
        const auto Vert=[&](V Q,C Color,bool bRight,bool bEnd)
        {
            M.AppendVertex(FVector3d(100.*Q.x,-100.*Q.y,100.*Q.z));
            Colors->AppendElement(FVector4f(float(Color.r),float(Color.g),float(Color.b),float(Color.a)));
            Normals->AppendElement(FVector3f(0,0,1));
            if(IsFire)
            {
                const int32 Frame=ProfileId-16;
                const float X=(float(Frame%8)+(bRight?.989f:.011f))*.125f;
                const float Y=(float(Frame/8)+(bEnd?.989f:.011f))*.125f;
                UV->AppendElement(FVector2f(X,Y));
            }
            else UV->AppendElement(FVector2f(Atlas(ProfileId%4,bRight),Atlas(ProfileId/4,bEnd)));
        };
        Vert(A,CA,false,false);Vert(B,CB,true,false);
        Vert(D,CD,true,true);Vert(E,CE,false,true);
        for(auto Tri : {FIndex3i(Base,Base+1,Base+2),FIndex3i(Base,Base+2,Base+3)})
        {
            const int32 Index=M.AppendTriangle(Tri);
            if(Index>=0){Colors->SetTriangle(Index,Tri);Normals->SetTriangle(Index,Tri);UV->SetTriangle(Index,Tri);}
        }
    }
};

}
