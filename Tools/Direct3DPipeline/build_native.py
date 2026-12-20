"""Build the pinned Direct3D CUDA sources inside the worker's Python, one module at a time."""
import os
import shutil
import subprocess
import sys
import sysconfig
from pathlib import Path

from bootstrap import CODE, CUDA, HOME, native_paths


def configure_compiler():
    # The Colab image and the private CUDA toolkit can have different defaults.
    for version in ("12", "13", "11", "14"):
        cc, cxx = shutil.which("gcc-"+version), shutil.which("g++-"+version)
        if cc and cxx:
            os.environ.update(CC=cc, CXX=cxx)
            break
    else:
        if not (shutil.which("gcc") and shutil.which("g++")):
            raise RuntimeError("缺少 gcc / g++。请在 Colab 安装 build-essential 后重试。")
        os.environ.update(CC=shutil.which("gcc"), CXX=shutil.which("g++"))
    os.environ.update(MAX_JOBS="1", CMAKE_BUILD_PARALLEL_LEVEL="1", CUDA_HOME=str(CUDA))
    for var in ("CUDA_PATH", "CUDA_INC_PATH", "CUDNN_HOME", "NVCC_PREPEND_FLAGS", "NVCC_APPEND_FLAGS"):
        os.environ.pop(var, None)
    print("Python",sys.version.split()[0],"host compiler",os.environ["CXX"],
          "GPU arch",os.environ["TORCH_CUDA_ARCH_LIST"],flush=True)
    subprocess.run([str(CUDA/"bin/nvcc"),"--version"],check=True)


def build():
    configure_compiler()
    import torch
    from torch.utils.cpp_extension import load

    print("PyTorch",torch.__version__,"CUDA",torch.version.cuda,flush=True)
    if torch.version.cuda!="12.8":
        raise RuntimeError("当前隔离环境的 PyTorch 与 CUDA 12.8 不匹配。")
    # torch's pip distribution installs the math libraries as separate wheels.
    # CUDA_HOME only contains nvcc, runtime and CCCL. Pass the wheel headers
    # directly to both g++ and nvcc instead of relying on Colab's system toolkit.
    site=Path(torch.__file__).resolve().parents[1]
    roots=[site/"nvidia", Path(sysconfig.get_path("purelib"))/"nvidia"]
    includes=[CUDA/"include", Path(sysconfig.get_path("include"))]
    for root in roots:
        includes.extend(sorted(root.glob("*/include")))
    includes=list(dict.fromkeys(str(p) for p in includes if p.is_dir()))
    needed=("Python.h","cuda_runtime.h","cusparse.h","cublas_v2.h","cublasLt.h","cusolverDn.h")
    missing=[name for name in needed if not any((Path(p)/name).is_file() for p in includes)]
    if missing:
        raise RuntimeError("缺少编译头文件："+", ".join(missing)+"。请确认 GPU 运行时和 CUDA 依赖安装完整。")
    print("已定位 CUDA、cuBLAS、cuSPARSE、cuSOLVER 和 Python 头文件。",flush=True)
    source=HOME/("Direct3D-V3-"+CODE["Direct3D-V3"])/"third_party"
    targets=[
        ("cudavoxelize","voxelization","voxel_cuda.cpp","voxel_kernel.cu","voxelize"),
        ("fillhole_cpp","fill_holes","fillhole.cpp","fillhole_kernel.cu","fill_hole_cuda1"),
    ]
    for dest,(name,folder,cpp,cu,entry) in zip(native_paths(os.environ["TORCH_CUDA_ARCH_LIST"]),targets):
        src=source/folder/"src"
        dest.mkdir(parents=True,exist_ok=True)
        print(f"正在编译 {folder} → {name}（单进程，首次可能需要数分钟）",flush=True)
        module=load(name=name,sources=[str(src/cpp),str(src/cu)],build_directory=str(dest),
                    extra_include_paths=[str(src),*includes],with_cuda=True,
                    extra_cflags=["-std=c++17","-O2","-g0"],
                    extra_cuda_cflags=["-std=c++17","-O2","--threads=1","-Xcompiler=-g0"],
                    verbose=True)
        if not callable(getattr(module,entry,None)):
            raise ImportError(f"{name}.{entry} 加载失败")
        print(name,"已编译并载入",flush=True)


if __name__=="__main__":
    build()
