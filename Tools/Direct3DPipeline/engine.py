"""Offline GPU operations. VecShape and the Direct3D cascade run sequentially."""
import gc
import io
from pathlib import Path

import torch
import trimesh
from PIL import Image, ImageOps
from torchvision import transforms
from transformers import AutoModelForImageSegmentation
from bootstrap import model_dir
from protocol import VIEWS
from direct3d import Direct3DV3Pipeline
from direct3d.utils.inputs import generate_coarse_mesh
from direct3d.utils.mesh import load_coarse
from vecshape import VecShapePipeline

Image.MAX_IMAGE_PIXELS = 28_000_000


def multiview_pipeline():
    # Isolate the fork from the original direct3d used for VecShape and single-view jobs.
    from direct3d_mv import Direct3DV3Pipeline as MultiView

    class RecordedMultiView(MultiView):
        def _view_conditioning(self,names,contexts,vertices,faces,coords,stage,scale,sharpness):
            views,weights=super()._view_conditioning(names,contexts,vertices,faces,coords,stage,scale,sharpness)
            self.shares[str(stage)]=dict(zip(names,weights.mean(0).tolist()))
            return views,weights
    return RecordedMultiView


class Engine:
    def __init__(self):
        dev=torch.cuda.get_device_properties(0)
        self.gpu={"name":dev.name,"vram_gb":round(dev.total_memory/2**30,1)}
        self.default_size=1024 if self.gpu["vram_gb"]>=36 else 512
        self.direct=None
        self.loaded=0
        self.multiview=False
        self.mask=None
        self.vec=None
        self.device=torch.device("cuda",0)

    def release(self):
        self.vec=self.mask=self.direct=None
        self.loaded=0
        gc.collect()
        torch.cuda.empty_cache()

    def prepare(self,resolution,multiview=False):
        if self.direct is not None and self.loaded>=resolution and self.multiview==multiview:
            return
        self.direct=None
        self.loaded=0
        gc.collect()
        torch.cuda.empty_cache()
        # The pinned constructor accepts a subset of stages. Avoid allocating
        # unused 1536 weights on Colab's smaller accelerators.
        pipeline=multiview_pipeline() if multiview else Direct3DV3Pipeline
        self.direct=pipeline(model_dir("direct"),image_encoder=str(model_dir("dino3")),
            torch_dtype=torch.bfloat16,revision=None,local_files_only=True,
            stages=tuple(v for v in (512,1024,1536) if v<=resolution))
        self.direct.to(self.device)
        self.multiview=multiview
        self.loaded=resolution

    def foreground(self,path,mode):
        with Image.open(path) as src:
            if src.width*src.height>Image.MAX_IMAGE_PIXELS or src.format not in ("JPEG","WEBP","PNG"):
                raise ValueError("请使用不超过 2800 万像素的 PNG、JPEG 或 WebP。")
            img=ImageOps.exif_transpose(src).convert("RGBA")
        img.thumbnail((4096,4096),Image.Resampling.LANCZOS)
        low,high=img.getchannel("A").getextrema()
        if not high:
            raise ValueError("图片完全透明。")
        if mode=="alpha" and low==255:
            raise ValueError("alpha 模式需要透明背景图。")
        if mode!="auto" or low<255:
            return img
        if self.mask is None:
            self.mask=AutoModelForImageSegmentation.from_pretrained(
                str(model_dir("mask")),local_files_only=True,trust_remote_code=True).eval()
        rgb=img.convert("RGB")
        prep=transforms.Compose([transforms.Resize((1024,1024)), transforms.ToTensor(),
                                 transforms.Normalize((.485,.456,.406),(.229,.224,.225))])
        x=prep(rgb).unsqueeze(0).to(self.device)
        self.mask.to(self.device)
        try:
            with torch.inference_mode(),torch.autocast("cuda",dtype=torch.float16):
                alpha=self.mask(x)[-1].sigmoid()[0,0].cpu()
        finally:
            self.mask.cpu()
        rgb.putalpha(transforms.ToPILImage()(alpha).resize(rgb.size))
        return rgb

    def build(self,job,paths,out,stage):
        res=job["resolution"] or self.default_size
        if res==1536 and self.gpu["vram_gb"]<36:
            raise ValueError("此工坊在 1536 档要求至少 36 GiB 显存，请用 512 / 1024 或切换 A100 / H100。")
        tokens=min(job["max_tokens"],100000) if self.gpu["vram_gb"]<30 else job["max_tokens"]
        torch.cuda.reset_peak_memory_stats()
        stage("foreground")
        image=self.foreground(paths["image"],job["background"])
        image.save(out/"cutout.png")
        views={}
        for name in VIEWS:
            if name in paths:
                stage("foreground_"+name)
                views[name]=self.foreground(paths[name],job["background"])
        for name,ref in {"front":image,**views}.items():
            if not ref.getchannel("A").getbbox():
                raise ValueError(f"{name} 未提取到前景，请使用透明背景图。")
        if "mesh" in paths:
            stage("load_coarse")
            ext=job["mesh"]["ext"][1:]
            # Parse geometry only from the submitted bytes. Never resolve external materials.
            rough=trimesh.load(io.BytesIO(paths["mesh"].read_bytes()),file_type=ext,
                               force="mesh",process=False,allow_remote=False,skip_materials=True)
            rough=load_coarse(rough)
            rough=trimesh.Trimesh(vertices=rough.vertices,faces=rough.faces,process=False)
        else:
            stage("vecshape")
            if self.vec is None:
                self.vec=VecShapePipeline.from_pretrained(model_dir("vec"),local_files_only=True).to(self.device)
                self.vec.vision["model"]=str(model_dir("dino2"))
                self.vec.vision.pop("revision",None)
            rough=generate_coarse_mesh(self.vec,image,job["seed"])
        rough.export(str(out/"coarse.glb"))
        if self.gpu["vram_gb"]<30:
            self.vec=self.mask=None
            gc.collect()
        torch.cuda.empty_cache()
        stage("load_direct3d")
        self.prepare(res,multiview=bool(views))
        options={}
        if views:
            self.direct.shares={}
            options["views"]=views
        def progress(size,done,total):
            if done==0 or done==total or done%5==0:
                stage(f"direct3d_{size}_{done}_of_{total}")
        shape=self.direct(image,rough,background_removed=True,resolution=res,seed=job["seed"],
                          num_inference_steps=job["steps"],max_tokens=tokens,
                          target_faces=job["target_faces"],on_sampling_step=progress,**options)
        stage("export_glb")
        load_coarse(shape).export(str(out/"shape.glb"))
        return {"resolution":res,"max_tokens":tokens,"vertices":len(shape.vertices),
                "triangles":len(shape.faces),"peak_vram_gib":round(torch.cuda.max_memory_allocated()/2**30,2),
                "coarse_source":"provided" if "mesh" in paths else "VecShape",
                "views":["front",*views],"patch_weights":self.direct.shares if views else {},
                "texture":False,"qwen":False}
