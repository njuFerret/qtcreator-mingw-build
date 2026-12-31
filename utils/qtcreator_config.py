"""解析 qtcreator_configs.json（JSONC）并按触发方式解析构建参数。

触发约定：
- push tag ``qtc-<qtcreator_ver>``：Qt Creator 版本直接由 tag 给出，checkout ``v<qtcreator_ver>``，
  配置取 ``active``；
- ``workflow_dispatch``：配置取输入 ``config``（留空 = ``active``），源码 ref 取输入
  ``qtcreator_ref``（留空 = ``default_qtcreator_ref``；``latest`` = 运行时解析最新稳定 tag；
  纯版本号 ``20.0.1`` 自动补 ``v`` 前缀）。

输出（stdout，每行 ``key=value``，供 workflow 写入 ``$GITHUB_OUTPUT``）：
  config-key / qt / mingw / llvm / openssl / vulkan / qtcreator-ref / qtcreator-version
  release-tag / asset-name / ts-asset-name / install-prefix / qt-install-dir / qtcreator-install-dir
  qt-url / libclang-url / mingw-url / vulkan-url
"""
import argparse
import json
import pathlib
import re
import subprocess
import sys

repo_dir = pathlib.Path(__file__).resolve().parent.parent
config_file = repo_dir / "qtcreator_configs.json"

QTC_GIT_URL = "https://github.com/qt-creator/qt-creator.git"

# 每个配置必须包含的全部字段
REQUIRED_FIELDS = (
    "qt",
    "mingw",
    "llvm",
    "openssl",
    "vulkan",
    "qt_link_prefix",
    "llvm_link_prefix",
    "mingw_link_prefix",
    "vulkan_link_prefix",
    "install_prefix",
)


def strip_json_comments(text):
    """剥离 JSONC 中的 // 与 /* */ 注释，保留字符串字面量内的内容。"""
    out = []
    i, n = 0, len(text)
    in_string = False
    while i < n:
        c = text[i]
        if in_string:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if c == '"':
                in_string = False
            i += 1
            continue
        if c == '"':
            in_string = True
            out.append(c)
            i += 1
            continue
        if c == "/" and i + 1 < n and text[i + 1] == "/":
            i += 2
            while i < n and text[i] not in "\r\n":
                i += 1
            continue
        if c == "/" and i + 1 < n and text[i + 1] == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                if text[i] == "\n":
                    out.append("\n")
                i += 1
            if i + 1 >= n:
                sys.exit("error: qtcreator_configs.json 存在未闭合的 /* 块注释")
            i += 2
            continue
        out.append(c)
        i += 1
    return "".join(out)


def load_config():
    if not config_file.exists():
        sys.exit(f"error: 缺少配置文件 {config_file.name}")
    raw_text = config_file.read_text(encoding="utf-8")
    try:
        data = json.loads(strip_json_comments(raw_text))
    except json.JSONDecodeError as e:
        sys.exit(f"error: {config_file.name} 不是合法的 JSON/JSONC: {e}")

    if not isinstance(data, dict):
        sys.exit(f"error: {config_file.name} 顶层必须为对象（包含 active 与 configs）")
    configs = data.get("configs")
    if not isinstance(configs, dict) or not configs:
        sys.exit(f"error: {config_file.name} 缺少非空的 configs 对象")
    active = data.get("active")
    if not active:
        sys.exit(f"error: {config_file.name} 未设置 active（当前使用的配置名）")
    if active not in configs:
        available = ", ".join(configs.keys())
        sys.exit(f"error: {config_file.name} 中 active='{active}' 不存在；可用配置: {available}")

    default_ref = str(data.get("default_qtcreator_ref", "") or "").strip()
    return active, default_ref, configs


def validate_profile(key, configs):
    profile = configs[key]
    if not isinstance(profile, dict):
        sys.exit(f"error: {config_file.name} 中配置 '{key}' 必须为对象")
    missing = [f for f in REQUIRED_FIELDS if not str(profile.get(f, "")).strip()]
    if missing:
        sys.exit(f"error: {config_file.name} 中配置 '{key}' 缺少字段: {', '.join(missing)}")
    result = {f: str(profile[f]).strip() for f in REQUIRED_FIELDS}
    if not re.fullmatch(r"\d+(\.\d+)+", result["qt"]):
        sys.exit(f"error: 配置 '{key}' 的 qt 版本格式无法识别: {result['qt']!r}（应类似 6.8.4）")
    return result


def resolve_latest_stable_tag():
    """通过 git ls-remote 解析 qt-creator 最新稳定 tag（仅 vX.Y.Z，排除 rc/beta/alpha）。"""
    try:
        out = subprocess.run(
            ["git", "ls-remote", "--tags", "--refs", QTC_GIT_URL],
            capture_output=True, text=True, check=True,
        ).stdout
    except (subprocess.CalledProcessError, FileNotFoundError) as e:
        sys.exit(f"error: 无法查询 {QTC_GIT_URL} 的 tags: {e}")
    tags = [line.split("refs/tags/")[1].strip() for line in out.splitlines() if "refs/tags/" in line]
    stable = [t for t in tags if re.fullmatch(r"v\d+(\.\d+)+", t)]
    if not stable:
        sys.exit("error: 未找到任何稳定 tag（vX.Y.Z）")
    return max(stable, key=lambda t: tuple(int(x) for x in t[1:].split(".")))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--event", required=True, help="github.event_name: push | workflow_dispatch")
    ap.add_argument("--ref-name", default="", help="github.ref_name")
    ap.add_argument("--input-config", default="", help="workflow_dispatch 输入 config")
    ap.add_argument("--input-ref", default="", help="workflow_dispatch 输入 qtcreator_ref")
    args = ap.parse_args()

    active, default_ref, configs = load_config()
    event = args.event.strip()

    if event == "push":
        m = re.fullmatch(r"qtc-(.+)", args.ref_name.strip())
        if not m:
            sys.exit(
                f"error: 推送 tag 必须形如 qtc-<qtcreator_ver>（例如 qtc-20.0.1），当前为 "
                f"{args.ref_name!r}"
            )
        version = m.group(1)
        if not re.fullmatch(r"\d+(\.\d+)+", version):
            sys.exit(f"error: tag 中的 Qt Creator 版本无法识别: {version!r}")
        qtcreator_ref = f"v{version}"
        config_key = active
    else:
        config_key = args.input_config.strip() or active
        if config_key not in configs:
            available = ", ".join(configs.keys())
            sys.exit(f"error: 输入的 config='{config_key}' 不存在；可用配置: {available}")
        qtcreator_ref = args.input_ref.strip() or default_ref
        if not qtcreator_ref:
            sys.exit("error: 未指定 qtcreator_ref，且配置文件中没有 default_qtcreator_ref")
        if qtcreator_ref == "latest":
            qtcreator_ref = resolve_latest_stable_tag()
        elif re.fullmatch(r"\d+(\.\d+)+", qtcreator_ref):
            qtcreator_ref = f"v{qtcreator_ref}"
        m = re.fullmatch(r"v(\d+(?:\.\d+)+)", qtcreator_ref)
        version = m.group(1) if m else qtcreator_ref

    if config_key not in configs:
        available = ", ".join(configs.keys())
        sys.exit(f"error: 配置 '{config_key}' 不存在；可用配置: {available}")
    p = validate_profile(config_key, configs)

    qt, mingw, llvm, openssl = p["qt"], p["mingw"], p["llvm"], p["openssl"]
    vulkan = p["vulkan"]
    prefix = p["install_prefix"].rstrip("\\/")
    qt_root = f"{prefix}\\Qt\\{qt}"

    outputs = {
        "config-key": config_key,
        "qt": qt,
        "mingw": mingw,
        "llvm": llvm,
        "openssl": openssl,
        "vulkan": vulkan,
        "qtcreator-ref": qtcreator_ref,
        "qtcreator-version": version,
        "release-tag": f"qtc-{version}",
        "asset-name": f"{qt}_llvm-{llvm}_{mingw}_openssl-{openssl}_qtc_{version}.7z",
        "ts-asset-name": f"qtcreator_en_{version}.ts",
        "install-prefix": prefix,
        "qt-install-dir": f"{qt_root}\\qt",
        "qtcreator-install-dir": f"{qt_root}\\qtcreator",
        "qt-url": f"{p['qt_link_prefix']}/qt-v{qt}/{qt}_llvm-{llvm}_{mingw}.7z",
        "libclang-url": f"{p['llvm_link_prefix']}/download/libclang-{llvm}/libclang-{llvm}_{mingw}_static.7z",
        "mingw-url": f"{p['mingw_link_prefix']}/{mingw}.7z",
        "vulkan-url": f"{p['vulkan_link_prefix']}/vulkanSDK_{vulkan}.7z",
    }

    print(f"active={active}", file=sys.stderr)
    for k, v in outputs.items():
        print(f"{k}={v}")
        print(f"  {k} = {v}", file=sys.stderr)


if __name__ == "__main__":
    main()
