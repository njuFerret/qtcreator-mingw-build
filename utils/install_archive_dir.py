"""解压压缩包并把其中指定根目录安装到目标路径（如 Vulkan SDK -> 3rdParty\\vulkan）。

用法示例：
  python utils/install_archive_dir.py --archive vulkan.7z --marker "Bin/glslc.exe" \
      --target "D:\\Dev\\Qt\\6.8.6\\3rdParty\\vulkan"

处理逻辑：先解压到临时目录，自顶向下查找包含 marker（相对路径，大小写不敏感）
的目录作为根目录，再将该目录移动到目标位置（目标已存在则先删除）。
"""
import argparse
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile


def find_root(stage, marker_parts):
    stage = pathlib.Path(stage)
    for root, dirs, _files in os.walk(stage):
        p = pathlib.Path(root)
        rel = p.relative_to(stage)
        if len(rel.parts) > 5:
            dirs[:] = []
            continue
        cand = p.joinpath(*marker_parts)
        if cand.exists():
            return p
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--archive", required=True)
    ap.add_argument("--marker", required=True, help="根目录内用于定位的标记文件，如 Bin/glslc.exe")
    ap.add_argument("--target", required=True, help="目标目录，如 D:\\Dev\\Qt\\6.8.6\\3rdParty\\vulkan")
    args = ap.parse_args()

    archive = pathlib.Path(args.archive).resolve()
    target = pathlib.Path(args.target)
    if not archive.is_file():
        sys.exit(f"error: 压缩包不存在: {archive}")

    stage = pathlib.Path(tempfile.mkdtemp(prefix="archive_extract_"))
    try:
        print(f"extracting {archive.name} -> {stage}")
        subprocess.run(["7z", "x", str(archive), f"-o{stage}", "-y"], check=True)

        marker_parts = [p for p in args.marker.replace("\\", "/").split("/") if p]
        root = find_root(stage, marker_parts)
        if root is None:
            top = [p.name for p in stage.iterdir()]
            sys.exit(f"error: 未在压缩包中找到包含 {args.marker} 的目录；解压后顶层内容: {top}")

        if target.exists():
            if target.is_dir():
                shutil.rmtree(target)
            else:
                target.unlink()
        target.parent.mkdir(parents=True, exist_ok=True)

        if root == stage:
            target.mkdir(parents=True, exist_ok=True)
            for child in sorted(stage.iterdir()):
                shutil.move(str(child), str(target / child.name))
        else:
            shutil.move(str(root), str(target))
        print(f"installed: {root.name} -> {target}")
    finally:
        shutil.rmtree(stage, ignore_errors=True)


if __name__ == "__main__":
    main()
