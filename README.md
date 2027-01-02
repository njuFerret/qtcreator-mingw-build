# qtcreator-mingw-build

用 GitHub Actions 在 `windows-2022` 上以 MinGW 工具链编译 **Qt Creator** 的工程。

与参考工程 `njuFerret/qt6_mingw_build` 同构：JSONC 配置 + 版本预检 + 已有资产跳过 + 产物打包发布。
区别在于本工程**不再从源码编译 Qt**，而是直接消费 `njuFerret/qt6_mingw_build` 发布页的预编译 Qt 与
`njuFerret/actions` 发布页的 libclang / MinGW，只负责编译、安装并打包 Qt Creator。

## 目录结构

```
qtcreator-mingw-build/
├─ qtcreator_configs.json          # 唯一的配置入口（JSONC，支持 // 与 /* */ 注释）
├─ patches/                        # 编译前对 qt-creator 源码应用的补丁（与上游 __fix__ 逐字节一致）
│  ├─ fix_snippets_comment_error_encoding.patch   # 必须：snippets 中文编码 toLatin1 -> toUtf8
│  └─ fix_language_unused.patch                   # 可选：翻译语言列表收窄为仅 zh_CN
├─ utils/
│  ├─ qtcreator_config.py          # 解析配置 + 按触发方式解析版本/URL，输出 key=value
│  ├─ install_qt_archive.py        # 解压预编译 Qt 并安装到 <install_prefix>\Qt\<ver>
│  ├─ install_archive_dir.py       # 通用压缩包安装（按 marker 定位目录，用于 VulkanSDK）
│  ├─ apply_patches.py             # 校验 tag 检出 + 应用补丁 + 断言校验修补结果
│  └─ verify_install.py            # 产物存在性/数量校验（不运行 GUI 程序）
├─ .github/workflows/build.yml     # CI 主流程
└─ docs/decisions.md               # 需求盘问决策记录
```

## 配置说明（`qtcreator_configs.json`）

| 字段 | 说明 |
|------|------|
| `active` | 当前使用的配置键，必须是 `configs` 中的某个键。tag 触发或手动触发未填 `config` 时使用 |
| `default_qtcreator_ref` | 手动触发未填 `qtcreator_ref` 时的默认源码 ref（当前 `v21.0.1`）；tag 触发时忽略 |
| `configs.<key>.qt` | Qt 版本，如 `6.8.4`；决定 `D:\Dev\Qt\6.8.4\{qt,3rdParty,qtcreator}` |
| `configs.<key>.mingw` | MinGW 资产名（同时用于拼接下载 URL 与产物资产名） |
| `configs.<key>.llvm` | libclang 版本（发布页 `libclang-<llvm>`） |
| `configs.<key>.openssl` | OpenSSL 版本（仅用于产物资产名，实际 openssl 已随 Qt 压缩包内的 `3rdParty` 分发） |
| `configs.<key>.vulkan` | Vulkan SDK 版本（如 `1.3.296.0`，安装到 `D:\Dev\Qt\<ver>\3rdParty\VulkanSDK`） |
| `configs.<key>.qt_link_prefix` | 预编译 Qt 发布页下载前缀（默认 `https://github.com/njuFerret/qt6_mingw_build/releases/download`） |
| `configs.<key>.llvm_link_prefix` | libclang 发布页前缀（默认 `https://github.com/njuFerret/actions/releases`） |
| `configs.<key>.mingw_link_prefix` | MinGW 发布页前缀（默认 `https://github.com/njuFerret/actions/releases/download/deps`） |
| `configs.<key>.vulkan_link_prefix` | Vulkan SDK 发布页前缀（默认 `https://github.com/njuFerret/test_msys2/releases/download/deps_vulkanSDK`） |
| `configs.<key>.install_prefix` | 安装根目录（默认 `D:\Dev`，Windows 路径需写成 `D:\\Dev`） |

预置两套配置：

- `qt-6.8.4`：Qt 6.8.4 / libclang 19.1.5 / MinGW 13.1.0_fix2 / OpenSSL 3.6.3（`active`）
- `qt-6.12.1`：Qt 6.12.1 / libclang 22.1.8 / MinGW 15.2.0 / OpenSSL 3.6.3

下载 URL 拼接规则（与参考工程一致）：

- Qt：`${qt_link_prefix}/qt-v${qt}/${qt}_llvm-${llvm}_${mingw}.7z`
- libclang：`${llvm_link_prefix}/download/libclang-${llvm}/libclang-${llvm}_${mingw}_static.7z`
- MinGW：`${mingw_link_prefix}/${mingw}.7z`
- Vulkan SDK：`${vulkan_link_prefix}/vulkanSDK_${vulkan}.7z`（解压后安装到 `D:\Dev\Qt\<ver>\3rdParty\VulkanSDK`；预编译 Qt 包只含 `3rdParty\openssl`，不含 vulkan）

## 触发方式

### 1. 推送 tag（推荐）

tag 名形如 `qtc-<qtcreator_ver>`，Qt Creator 版本**直接由 tag 给出**，使用 `active` 配置：

```bash
git tag qtc-20.0.1
git push origin qtc-20.0.1
```

等价于：checkout `v20.0.1`，用 `active` 配置的 Qt 工具链编译，产物上传到 release `qtc-20.0.1`。
若 release `qtc-20.0.1` 中已存在同名资产，则跳过构建。

### 2. 手动触发（`workflow_dispatch`）

| 输入 | 说明 |
|------|------|
| `config` | 配置键，留空 = `active`，可填 `qt-6.12.1` |
| `qtcreator_ref` | Qt Creator 源码 ref，留空 = `default_qtcreator_ref`；支持 tag / 分支 / commit；`latest` = 运行时解析最新稳定 tag（仅 `vX.Y.Z`，排除 rc/beta）；纯版本号 `20.0.1` 自动补 `v` |
| `force` | 忽略已存在的 release 资产，强制重新构建 |

手动触发同样以 `qtc-<解析出的版本>` 作为 release tag。

## 构建流程（`build.yml`）

1. **versions_config**（ubuntu）：`utils/qtcreator_config.py` 解析配置与触发参数，输出全部构建变量。
2. **check-versions**（ubuntu）：打印配置，并对 MinGW / libclang / Qt 三个下载 URL 做 HTTP 200 预检。
3. **precheck**（ubuntu）：`gh release view qtc-<ver>` 检查目标资产（`.7z` 与 `qtcreator_en_<ver>.ts`）是否都已存在，均存在则跳过后续 job。
4. **build-qtcreator**（windows-2022）：
   - 下载并解压 MinGW → `D:\Dev\MinGW`，libclang → `D:\Dev\libclang`，Qt → `D:\Dev\Qt\<ver>`（含 `3rdParty\openssl`），Vulkan SDK → `D:\Dev\Qt\<ver>\3rdParty\VulkanSDK`（仅编译期依赖，打包前删除，不进入发布包）；
   - `git clone --depth 1 --branch <ref>` 拉取 `qt-creator`（非 tag/分支时回退为 `git fetch origin <ref>`）；
   - **apply patches**（`utils/apply_patches.py`）：先校验检出确实是设定 tag（`git describe --tags --exact-match` 必须等于 `QTCREATOR_REF`，否则终止）；再按顺序应用 `patches/` 下补丁，每个补丁先 `git apply --check --ignore-whitespace -p1` 再 `git apply --ignore-whitespace -p1`，随后用关键字断言校验修补结果：
     1. `fix_snippets_comment_error_encoding.patch`（**必须**）：应用或校验失败 → `::error::` 提示并终止构建；
     2. `fix_language_unused.patch`（**可选**）：应用或校验失败 → `::warning::` 提示，不终止，继续编译；
     补丁见 `patches/` 与下文「源码修补」；`__fix__` 中的 `translations/qtcreator_zh_CN_21.0.1.ts` 与 `share/`（风格/模板）**不处理**；
   - 构建参数沿用 `E:\bb\qt6_build_qtcreator.bat`：`-G Ninja`、Release、`CMAKE_INSTALL_PREFIX=D:\Dev\Qt\<ver>\qtcreator`、Vulkan 四项取 `3rdParty\VulkanSDK`、`WITH_DOCS=ON`、`BUILD_DEVELOPER_DOCS=OFF`、`BUILD_DOCS_BY_DEFAULT=OFF`、`BUILD_EXECUTABLE_CMDBRIDGE=OFF`；
   - **配置完成后、开始编译前**：`cmake --build --target ts_untranslated`（只处理 `untranslated` 这一项，即生成全部源字符串、无译文的模板 `qtcreator_untranslated.ts`，同时产出 lupdate 响应文件与翻译用生成头文件），再用 `lupdate` 以 `-ts qtcreator_en_<ver>.ts` 生成同内容的英文模板（全部源字符串、无译文），产物放在工作区根目录；直接调用失败时回退复制 `qtcreator_untranslated.ts`；不触碰 cs/da/de/fr/hr/ja/pl/ru/sl/sv/uk/zh_CN/zh_TW 等语言文件；
   - `cmake --build --parallel` → `--target ts_zh_CN` → `cmake --install --strip`；
   - 校验安装产物与翻译模板存在性（`verify_install.py` 仍校验 `3rdParty\VulkanSDK` 以确认编译环境完整）；
   - **打包前删除 `D:\Dev\Qt\<ver>\3rdParty\VulkanSDK`**（VulkanSDK 只是编译期依赖，不随包发布；删除失败则报错终止），随后打包并上传 artifact（`.7z` 与 `.ts`）。
5. **release**（ubuntu）：下载 artifact，将 `.7z` 与 `qtcreator_en_<ver>.ts` 一并发布到 release `qtc-<ver>`。

## 源码修补（`patches/`）

补丁取自上游 `__fix__` 目录（逐字节复制），在 clone 到设定 tag 之后、CMake 配置之前应用：

| 补丁 | 作用 | 失败策略 | 校验断言 |
|------|------|----------|----------|
| `fix_snippets_comment_error_encoding.patch` | `src/plugins/texteditor/snippets/snippetscollection.cpp`：snippets 注释中文乱码，`toLatin1()` → `toUtf8()`（2 处） | **必须**：失败 `::error::` 终止构建 | 文件含 `atts.value(kComplement).toString().toUtf8()`、`atts.value(kId).toString().toUtf8()`，且不再含对应的 `toLatin1()` |
| `fix_language_unused.patch` | `share/qtcreator/translations/CMakeLists.txt`：`languages` 由 13 种语言收窄为仅 `zh_CN` | **可选**：失败 `::warning::`，继续编译 | 文件含 `set(languages zh_CN)`，且不再含 `zh_TW` |

- 应用 `fix_language_unused.patch` 后 `QM_LANGUAGES` 变为 `zh_CN en`，全量构建只生成/安装 `qtcreator_zh_CN.qm` 与 `qtcreator_en.qm`；`ts_untranslated` / `ts_zh_CN` 目标不受影响。
- `__fix__` 中其它内容**不处理**：`translations/qtcreator_zh_CN_21.0.1.ts`（复制为 `qtcreator_zh_CN.ts`）、`share/`（`styles/monokai.mod.xml` 与模板文件）、删除内置风格文件、`patch.exe`/`msys-2.0.dll`。
- 补丁应用失败（如未来上游改版导致上下文变化）时不会自动跳过必须补丁：由 `apply_patches.py` 输出 `::error::` 并让 job 失败，需人工更新 `patches/`。

## 产物

- 资产名：`<qt>_llvm-<llvm>_<mingw>_openssl-<openssl>_qtc_<qtcreator_ver>.7z`，例如
  `6.8.4_llvm-19.1.5_MinGW-x86_64-13.1.0-release-posix-seh-ucrt-rt_v11-rev1_fix2_openssl-3.6.3_qtc_20.0.1.7z`
- 翻译模板：`qtcreator_en_<qtcreator_ver>.ts`，例如 `qtcreator_en_21.0.1.ts`（lupdate 生成的英文源字符串模板，随 release 一同发布）
- 压缩内容：`D:\Dev\Qt\<ver>` 整体（`qt`、`3rdParty`（含 openssl；**不含**编译期依赖 `VulkanSDK`）、`qtcreator`），压缩包内顶层为 `<ver>\...`（**不含父目录 `Qt`**）
- 7z 参数：`-t7z -mx=9 -m0=LZMA2 -md=256m -mfb=64 -ms=4g -mmt=<os.cpu_count()>`
- 解压到 `D:\Dev\Qt` 即得到：

```
D:\Dev\Qt\6.8.4\
├─ qt\          # Qt 安装目录（D:\Dev\Qt\<ver>\qt）
├─ 3rdParty\    # openssl 等第三方依赖（VulkanSDK 为编译期依赖，打包前已删除）
└─ qtcreator\   # Qt Creator 安装目录（D:\Dev\Qt\<ver>\qtcreator）
```

## 本地复现

```bat
set INSTALL_PREFIX=D:\Dev
set QT_VER=6.8.4
set QT_ROOT=%INSTALL_PREFIX%\Qt\%QT_VER%
set QTCREATOR_SRC=E:\qt\gits\qt\qt-creator
set BUILD_DIR=%TEMP%\build
set VULKAN_DIR=%QT_ROOT%\3rdParty\VulkanSDK
set PATH=%INSTALL_PREFIX%\MinGW\bin;%INSTALL_PREFIX%\libclang\bin;%QT_ROOT%\qt\bin;%PATH%

python utils\apply_patches.py --src "%QTCREATOR_SRC%" --patches patches --ref v21.0.1

cmake -G Ninja -Wno-dev -Wno-deprecated -DCMAKE_BUILD_TYPE=Release ^
  -DCMAKE_CXX_FLAGS="-Wno-dangling-reference -Wno-unknown-pragmas -Wno-missing-field-initializers -Wno-deprecated-declarations -Wno-deprecated-enum-enum-conversion " ^
  -DCMAKE_INSTALL_PREFIX="%QT_ROOT%/qtcreator" ^
  -DCMAKE_PREFIX_PATH="%QT_ROOT%/qt" ^
  -DVulkan_LIBRARY="%VULKAN_DIR%/Lib/vulkan-1.a" ^
  -DVulkan_INCLUDE_DIR="%VULKAN_DIR%/Include" ^
  -DBUILD_DEVELOPER_DOCS:BOOL=OFF ^
  -DBUILD_DOCS_BY_DEFAULT:BOOL=OFF ^
  -DVulkan_GLSLANG_VALIDATOR_EXECUTABLE="%VULKAN_DIR%/Bin/glslangValidator.exe" ^
  -DVulkan_GLSLC_EXECUTABLE="%VULKAN_DIR%/Bin/glslc.exe" ^
  -DWITH_DOCS:BOOL=ON ^
  -DBUILD_EXECUTABLE_CMDBRIDGE=OFF ^
  -S"%QTCREATOR_SRC%" -B"%BUILD_DIR%"

cmake --build "%BUILD_DIR%" --parallel
cmake --build "%BUILD_DIR%" --target ts_zh_CN
cmake --install "%BUILD_DIR%" --strip

python utils\verify_install.py --qt-dir "%QT_ROOT%\qt" --qtcreator-dir "%QT_ROOT%\qtcreator" --thirdparty-dir "%QT_ROOT%\3rdParty"
```

## 注意事项

- 构建参数中的 `-DCMAKE_PREFIX_PATH` 为相对 bat 的补充项：bat 依赖 `PATH` 中的 `qmake` 让 CMake 发现 Qt，显式传入更稳。
- `cmake --install` 相对 bat 由注释改为启用：本地 `D:\Dev\Qt\6.8.4\qtcreator` 即安装布局（`bin/lib/share`），不 install 无法得到可独立分发的目录。
- Qt Creator 当前源码（v21.x）要求 Qt ≥ 6.8.3，`qt-6.8.4` 与 `qt-6.12.1` 均满足。
- 不在 runner 上运行 `qtcreator.exe`（无桌面会话会挂起），仅做文件存在性与数量校验。
