"""在 clone 出的 qt-creator 源码上应用 __fix__ 修补补丁（编译前）。

流程：
1. 校验源码检出确实是配置的 tag（`git describe --tags --exact-match` == --ref），不是则终止；
2. 按顺序应用补丁，应用后用关键字断言校验修补结果：
   - fix_snippets_comment_error_encoding.patch（required）：应用或校验失败 -> ::error:: 并终止；
   - fix_language_unused.patch（optional）：应用或校验失败 -> ::warning:: 并继续编译；
3. 打印 `git diff --stat` 便于追溯。

补丁文件与上游 __fix__ 目录保持逐字节一致（见 patches/）。
"""
import argparse
import pathlib
import subprocess
import sys

# Windows runner 的 Python 默认 stdout 编码为 cp1252，打印中文描述会抛 UnicodeEncodeError；
# 统一改为 UTF-8（errors="replace" 兜底），不依赖外部 PYTHONUTF8/PYTHONIOENCODING。
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

SNIPPETS_FILE = "src/plugins/texteditor/snippets/snippetscollection.cpp"
TRANSLATIONS_CMAKE = "share/qtcreator/translations/CMakeLists.txt"

# (相对源码路径, 关键字, 补丁后应存在(True)/应消失(False))
PATCHES = [
    {
        "name": "fix_snippets_comment_error_encoding.patch",
        "policy": "required",
        "checks": [
            (SNIPPETS_FILE, "atts.value(kComplement).toString().toUtf8()", True),
            (SNIPPETS_FILE, "atts.value(kId).toString().toUtf8()", True),
            (SNIPPETS_FILE, "atts.value(kComplement).toString().toLatin1()", False),
            (SNIPPETS_FILE, "atts.value(kId).toString().toLatin1()", False),
        ],
    },
    {
        "name": "fix_language_unused.patch",
        "policy": "optional",
        "checks": [
            (TRANSLATIONS_CMAKE, "set(languages zh_CN)", True),
            (TRANSLATIONS_CMAKE, "zh_TW", False),
        ],
    },
]


def git(src, *args):
    return subprocess.run(
        ["git", "-C", str(src), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def check_tag(src, ref):
    head = git(src, "log", "-1", "--oneline").stdout.strip()
    res = git(src, "describe", "--tags", "--exact-match")
    tag = res.stdout.strip()
    if res.returncode != 0 or tag != ref:
        print(
            f"::error::源码检出不是设定 tag {ref}（实际 tag: {tag or '无'}，HEAD: {head}），"
            "不应用补丁，终止构建"
        )
        return False
    print(f"OK   检出 tag: {tag} ({head})")
    return True


def verify_checks(src, checks):
    problems = []
    for rel, needle, expected_present in checks:
        path = src / rel
        if not path.is_file():
            problems.append(f"文件不存在: {rel}")
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        if (needle in text) != expected_present:
            state = "缺少" if expected_present else "仍存在"
            problems.append(f"{rel} {state}: {needle}")
    return problems


def apply_one(src, patch_path, patch):
    name = patch["name"]
    print(f"--------------------------- patch: {name} ({patch['policy']}) --------------------------------")
    if not patch_path.is_file():
        return [f"补丁文件不存在: {patch_path}"]
    for label, args in (
        ("检查", ["apply", "--check", "--ignore-whitespace", "-p1", str(patch_path)]),
        ("应用", ["apply", "--ignore-whitespace", "-p1", str(patch_path)]),
    ):
        res = git(src, *args)
        if res.returncode != 0:
            detail = (res.stderr or res.stdout).strip().replace("\r", "").replace("\n", " | ")
            return [f"git apply {label}失败: {detail}"]
    problems = verify_checks(src, patch["checks"])
    if problems:
        return problems
    print(f"OK   已应用并校验通过: {name}")
    return []


def main():
    ap = argparse.ArgumentParser(description="在 qt-creator 源码上应用修补补丁")
    ap.add_argument("--src", required=True, help="qt-creator 源码目录")
    ap.add_argument("--patches", required=True, help="补丁目录（仓库内 patches/）")
    ap.add_argument("--ref", required=True, help="期望检出的 tag，如 v21.0.1")
    args = ap.parse_args()

    src = pathlib.Path(args.src).resolve()
    patches_dir = pathlib.Path(args.patches).resolve()
    if not src.is_dir():
        print(f"::error::源码目录不存在: {src}")
        sys.exit(1)

    if not check_tag(src, args.ref):
        sys.exit(1)

    for patch in PATCHES:
        problems = apply_one(src, patches_dir / patch["name"], patch)
        if not problems:
            continue
        reason = "; ".join(problems)
        if patch["policy"] == "required":
            print(f"::error::必须补丁 {patch['name']} 应用/校验失败: {reason}，终止构建")
            sys.exit(1)
        print(f"::warning::补丁 {patch['name']} 应用/校验失败: {reason}（按配置不终止，继续编译）")

    print("--------------------------- patched files --------------------------------")
    res = git(src, "diff", "--stat")
    print(res.stdout.strip() or "(无改动)")
    print("apply patches done")


if __name__ == "__main__":
    main()
