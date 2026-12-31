"""解压预编译 Qt 压缩包并安装到 <install_prefix>\\Qt\\<ver>。

预编译 Qt 压缩包的顶层结构随打包方式可能不同（如 ``Qt\\6.8.4\\qt``、
``Dev\\Qt\\6.8.4\\qt`` 或直接 ``6.8.4\\qt``），因此先解压到临时目录，
定位 ``.../qt/bin/qmake.exe``，再取 ``qt`` 目录的父目录（即版本目录）整体移动到目标位置。
"""
import argparse
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile


def find_version_dirs(stage):
    """在解压目录中查找包含 qt/bin/qmake.exe 的版本目录（限制搜索深度）。"""
    found = []
    stage = pathlib.Path(stage)
    for root, dirs, _files in os.walk(stage):
        rel = pathlib.Path(root).relative_to(stage)
        depth = len(rel.parts)
        if depth > 6:
            dirs[:] = []
            continue
        if rel.parts and rel.parts[-1].lower() == "bin":
            qt_dir = pathlib.Path(root).parent
            if qt_dir.name.lower() == "qt" and (pathlib.Path(root) / "qmake.exe").is_file():
                ver_dir = qt_dir.parent
                if ver_dir not in found:
                    found.append(ver_dir)
                dirs[:] = []
    return found


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--archive", required=True, help="预编译 Qt 压缩包路径")
    ap.add_argument("--target", required=True, help="目标版本目录，如 D:\\Dev\\Qt\\6.8.4")
    args = ap.parse_args()

    archive = pathlib.Path(args.archive).resolve()
    target = pathlib.Path(args.target)
    if not archive.is_file():
        sys.exit(f"error: 压缩包不存在: {archive}")

    stage = pathlib.Path(tempfile.mkdtemp(prefix="qt_extract_"))
    try:
        print(f"extracting {archive.name} -> {stage}")
        subprocess.run(["7z", "x", str(archive), f"-o{stage}", "-y"], check=True)

        ver_dirs = find_version_dirs(stage)
        if not ver_dirs:
            top = [p.name for p in stage.iterdir()]
            sys.exit(f"error: 未在压缩包中找到 qt/bin/qmake.exe；解压后顶层内容: {top}")
        if len(ver_dirs) > 1:
            print(f"warning: 找到多个版本目录，取第一个: {ver_dirs}", file=sys.stderr)
        ver_dir = ver_dirs[0]

        target.mkdir(parents=True, exist_ok=True)
        for child in sorted(ver_dir.iterdir()):
            dest = target / child.name
            if dest.exists():
                if dest.is_dir():
                    shutil.rmtree(dest)
                else:
                    dest.unlink()
            shutil.move(str(child), str(dest))
            print(f"installed: {child.name} -> {dest}")
        print(f"qt installed: {ver_dir.name} -> {target}")
    finally:
        shutil.rmtree(stage, ignore_errors=True)


if __name__ == "__main__":
    main()
