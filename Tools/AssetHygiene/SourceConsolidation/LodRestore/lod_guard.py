"""Apply only pinned static-mesh recipes in a disposable, queued authoring host."""
from hashlib import sha256
from pathlib import Path
import json, os, sys, stat

PROJECT=Path(__file__).resolve().parents[4]
SETTINGS=Path(__file__).with_name("profiles.json")
ART=Path(os.environ.get("FPS_ART_ROOT","F:/FPSGAMEData/ArtProduction")).resolve()


def profile():
    return json.loads(SETTINGS.read_bytes())


def checked_levels(editor, obj, row, apply):
    screens=row["screens"]
    count=editor.get_lod_count(obj)
    sizes=[int(obj.get_num_triangles(i)) for i in range(count)]
    if count!=len(screens) or sizes[:len(row["levels"])]!=row["levels"] or min(sizes)<1:
        raise RuntimeError("Unexpected level count or geometry: "+str((row["package"],sizes)))
    if apply and editor.set_lod_screen_sizes(obj,list(screens)) is False:
        raise RuntimeError("Screen-size assignment failed: "+row["package"])
    actual=list(editor.get_lod_screen_sizes(obj))
    if len(actual)!=count or any(not abs(float(a)-b)<1e-5 for a,b in zip(actual,screens)):
        raise RuntimeError("Screen-size readback differs: "+str((row["package"],actual)))
    return {"triangles":sizes,"screen_sizes":actual}


class Batch:
    def __init__(self,u,entry,role):
        sys.path.insert(0,str(PROJECT/"Tools/Build"))
        from ue_python_queue import require_ue_ticket
        require_ue_ticket(entry,writes=True)
        self.ticket=require_ue_ticket
        self.entry=entry
        self.u=u
        self.role=role
        self.policy=profile()
        self.rows={k:v for k,v in self.policy["parts"].items() if v["role"]==role}
        if len(self.rows)!={"potion":3,"lamp":4,"tailoring":1}[role]:
            raise RuntimeError("Incomplete production recipe")
        self.lib=u.EditorAssetLibrary
        paths=u.Paths
        root=Path(paths.convert_relative_path_to_full(paths.project_dir())).resolve()
        self.content=Path(paths.convert_relative_path_to_full(paths.project_content_dir())).resolve()
        if (root==PROJECT or self.content!=root/"Content" or self.content==(PROJECT/"Content").resolve()
                or "-run=pythonscript" not in u.SystemLibrary.get_command_line().lower()):
            raise RuntimeError("Only a queued, isolated host with its own physical Content is allowed")
        if not (root.is_relative_to(PROJECT/"Work") or root.is_relative_to(ART.parent/"Work")):
            raise RuntimeError("Create a dedicated host under Work first")
        auth=root/"LodRestore.json"
        if not auth.is_file() or json.loads(auth.read_bytes())!={"branch":role,"project":str(PROJECT)}:
            raise RuntimeError("Isolated host not prepared for "+role)
        self.base=root/"Saved"/"LodRestore"/os.environ["FPSGAME_QUEUE_BATCH"]
        if self.base.resolve()!=self.base or os.path.lexists(self.base):
            raise RuntimeError("Redirected or reused ticket folder")
        self.editor=u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
        if not self.editor or not all(hasattr(self.editor,k) for k in
                ("get_lod_count","set_lod_screen_sizes","get_lod_screen_sizes")):
            raise RuntimeError("Static mesh LOD controls unavailable")
        self.packages={v["package"] for v in self.rows.values()}
        self.pending={}
        self.nodes={}
        self.source = ART/self.policy["alchemySource" if role=="potion" else "lampSource"] if role!="tailoring" else None
        self.verify_inputs()
        self.before=self.state()
        if self.dirty():
            raise RuntimeError("Unsaved target in isolated host")
        for key,row in self.rows.items():
            pkg=row["package"]
            path=self.loc(pkg)
            if self.lib.does_asset_exist(pkg)!=(self.before[pkg] is not None):
                raise RuntimeError("Asset registry disagrees with disk: "+pkg)
            if role=="tailoring":
                obj=self.lib.load_asset(pkg)
                if not isinstance(obj,u.StaticMesh) or obj.get_path_name()!=pkg+"."+key:
                    raise RuntimeError("Expected a staged R2 tailoring workbench")
                self.nodes[key]=obj
            elif path.exists():
                raise FileExistsError("Use a fresh host without old mesh targets: "+pkg)
        self.base.mkdir(parents=True)
        for key,digest in self.before.items():
            if digest is not None:
                raw=self.loc(key).read_bytes()
                backup=self.base/(key.rsplit("/",1)[1]+".before.uasset")
                with backup.open("xb")as f:
                    f.write(raw)
                if sha256(backup.read_bytes()).hexdigest()!=digest:
                    raise RuntimeError("Before-image mismatch")
        self.write("before.json",self.before)
        if self.before!=self.state() or self.dirty():
            raise RuntimeError("Target changed during preparation")

    def verify_inputs(self):
        if profile()!=self.policy:
            raise RuntimeError("Recipe changed")
        if not self.source:
            return
        for name in self.rows:
            files=[name+"_LOD"+str(level)+".fbx" for level in range(3)] if self.role=="potion" else [name+".fbx"]
            for member in files:
                p=self.source/member
                if p.resolve()!=p or sha256(p.read_bytes()).hexdigest()!=self.policy["inputs"][member]:
                    raise RuntimeError("Not an approved FBX: "+member)

    def write(self,name,record):
        with (self.base/name).open("x",encoding="utf8")as f:
            json.dump(record,f,ensure_ascii=False,indent=2)

    def loc(self,pkg):
        if not pkg.startswith("/Game/") or ".." in pkg:
            raise ValueError(pkg)
        path=self.content/(pkg[6:]+".uasset")
        if path.resolve()!=path or any(os.path.lexists(path.with_suffix(s)) for s in (".uexp",".ubulk",".uptnl",".m.ubulk")):
            raise RuntimeError("Non-standalone package "+pkg)
        return path

    def state(self):
        state={}
        for key in sorted(self.packages):
            p=self.loc(key)
            if not os.path.lexists(p):
                state[key]=None
                continue
            info=p.stat()
            if info.st_nlink!=1 or info.st_file_attributes & stat.FILE_ATTRIBUTE_READONLY:
                raise RuntimeError("Shared or protected target "+str(p))
            state[key]=sha256(p.read_bytes()).hexdigest()
        return state

    def dirty(self):
        return self.packages.intersection(x.get_name() for x in self.u.EditorLoadingAndSavingUtils.get_dirty_content_packages())

    def stage(self,obj):
        pkg=obj.get_path_name().split(".")[0]
        if pkg in self.pending or pkg not in self.packages:
            raise RuntimeError("Unexpected or duplicate package "+pkg)
        self.pending[pkg]=obj

    def commit(self):
        self.ticket(self.entry,writes=True)
        self.verify_inputs()
        if set(self.pending)!=self.packages or self.before!=self.state():
            raise RuntimeError("Partial group or concurrent edit")
        metrics={}
        for key,row in self.rows.items():
            metrics[key]=checked_levels(self.editor,self.pending[row["package"]],row,False)
        if not self.lib.save_loaded_assets(list(self.pending.values()),False):
            raise RuntimeError("Isolated save incomplete. Inspect this ticket without replay.")
        after=self.state()
        if not all(after.values()) or self.dirty():
            raise RuntimeError("Incomplete save. Keep this candidate separate.")
        self.write("saved.json",dict(branch=self.role,outputs=after,metrics=metrics,livePublished=False))
        self.u.log("LOD_CANDIDATE "+str(self.base))
