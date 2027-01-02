"""Blender batch bootstrap for the seven legacy pickup shapes."""
from pathlib import Path
import sys,os,bpy,runpy
root=Path.cwd().resolve()
app=Path(bpy.app.binary_path).resolve().parent
target=root/'Project/Tools/Wildlife/build_trophy_meshes.py'
def guard(event,args):
    if event in ('socket.connect','os.system','subprocess.Popen'):raise PermissionError(event)
    if event=='open'and isinstance(args[0],(str,bytes)):
        p=Path(os.fsdecode(args[0])).resolve()
        if not p.is_relative_to(app)and not p.is_relative_to(root):raise PermissionError(p)
sys.dont_write_bytecode=True
sys.addaudithook(guard)
runpy.run_path(str(target),run_name='__main__')
