"""构建产物存在性校验（不运行 GUI 程序）。

校验内容：
- Qt Creator 安装目录：bin/qtcreator.exe、lib/qtcreator/plugins/*.dll、share 目录；
- Qt 安装目录：bin/qmake.exe；
- 3rdParty：openssl 目录存在（发布包需包含 openssl）。
任一缺失则以非零退出码失败。
"""
import argparse
import pathlib
import sys

# Windows runner 的 Python 默认 stdout 编码为 cp1252，打印中文描述会抛 UnicodeEncodeError；
# 统一改为 UTF-8（errors="replace" 兜底），不依赖外部 PYTHONUTF8/PYTHONIOENCODING。
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")


def dir_stats(path):
    files = 0
    size = 0
    for p in path.rglob("*"):
        if p.is_file():
            files += 1
            try:
                size += p.stat().st_size
            except OSError:
                pass
    return files, size


def human(n):
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.1f} {unit}"
        n /= 1024


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--qt-dir", required=True, help="如 D:\\Dev\\Qt\\6.8.4\\qt")
    ap.add_argument("--qtcreator-dir", required=True, help="如 D:\\Dev\\Qt\\6.8.4\\qtcreator")
    ap.add_argument("--thirdparty-dir", required=True, help="如 D:\\Dev\\Qt\\6.8.4\\3rdParty")
    args = ap.parse_args()

    qt_dir = pathlib.Path(args.qt_dir)
    qtc_dir = pathlib.Path(args.qtcreator_dir)
    tp_dir = pathlib.Path(args.thirdparty_dir)

    errors = []

    def check_file(p, desc):
        if p.is_file():
            print(f"OK   file  {desc}: {p}")
        else:
            errors.append(f"缺少 {desc}: {p}")

    def check_dir(p, desc):
        if p.is_dir():
            print(f"OK   dir   {desc}: {p}")
        else:
            errors.append(f"缺少 {desc}: {p}")

    check_dir(qtc_dir, "Qt Creator 安装目录")
    check_file(qtc_dir / "bin" / "qtcreator.exe", "qtcreator.exe")
    plugins_dir = qtc_dir / "lib" / "qtcreator" / "plugins"
    check_dir(plugins_dir, "Qt Creator 插件目录")
    if plugins_dir.is_dir():
        dlls = sorted(plugins_dir.glob("*.dll"))
        print(f"     plugins dll count: {len(dlls)}")
        if not dlls:
            errors.append(f"插件目录为空: {plugins_dir}")
    check_dir(qtc_dir / "share", "Qt Creator share 目录")
    check_file(qt_dir / "bin" / "qmake.exe", "qmake.exe")
    check_dir(tp_dir / "openssl", "3rdParty/openssl 目录")
    check_dir(tp_dir / "VulkanSDK", "3rdParty/VulkanSDK 目录")
    check_file(tp_dir / "VulkanSDK" / "Bin" / "glslc.exe", "glslc.exe")
    check_file(tp_dir / "VulkanSDK" / "Bin" / "glslangValidator.exe", "glslangValidator.exe")
    vulkan_lib = tp_dir / "VulkanSDK" / "Lib" / "vulkan-1.a"
    if vulkan_lib.is_file():
        print(f"OK   file  vulkan-1.a: {vulkan_lib}")
    else:
        print(f"WARN 未找到 {vulkan_lib}（Vulkan SDK 未附带 MinGW 导入库，跳过）")

    for label, d in (("qtcreator", qtc_dir), ("qt", qt_dir)):
        if d.is_dir():
            files, size = dir_stats(d)
            print(f"     {label}: {files} files, {human(size)}")

    if errors:
        for e in errors:
            print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
    print("verify ok")


if __name__ == "__main__":
    main()
