# 决策记录（qtcreator-mingw-build）

> 需求盘问留痕：日期、决策、理由、被否决的备选。

## 2026-12-31 · 第一轮（目标与约束）

| # | 决策 | 理由 | 被否决的备选 |
|---|------|------|--------------|
| D1 | Qt Creator 源码取自 `https://github.com/qt-creator/qt-creator`，使用**最新稳定 tag**（不含 rc / beta） | 与本地 `E:\qt\gits\qt\qt-creator` 用法一致，且能跟进最新稳定版 | 官方源码 zip（`qt-creator-opensource-src-<ver>.zip`）；固定某个旧 tag |
| D2 | 预编译 Qt 从 `njuFerret/qt6_mingw_build` 的 `qt-v<ver>` release 下载（资产 `<qt>_llvm-<llvm>_<mingw>.7z`），libclang 从 `njuFerret/actions` 的 `libclang-<llvm>` release 下载（`libclang-<llvm>_<mingw>_static.7z`）；均解压到 `D:\Dev`，得到 `D:\Dev\Qt\<ver>\qt`（含 `3rdParty`，其中含 openssl）与 `D:\Dev\libclang` | 不重复构建 Qt；沿用参考工程已验证的资产路径与 `check-versions` 的 HTTP 200 预检 | 在 CI 里从源码编译 Qt |
| D3 | 构建参数沿用 `E:\bb\qt6_build_qtcreator.bat`：`-G Ninja`、Release、`-DCMAKE_INSTALL_PREFIX=D:\Dev\Qt\<ver>\qtcreator`、Vulkan 四项取 `D:\Dev\Qt\<ver>\3rdParty\vulkan`、`WITH_DOCS=ON`、`BUILD_DEVELOPER_DOCS=OFF`、`BUILD_DOCS_BY_DEFAULT=OFF`、`BUILD_EXECUTABLE_CMDBRIDGE=OFF`；保留 `ts_zh_CN` 目标；**启用** `cmake --install --strip` | 本地 `D:\Dev\Qt\6.8.4\qtcreator` 即安装布局（`bin/lib/share`），不 install 无法得到可独立分发的目录 | 保持 bat 中 `cmake --install` 被注释的状态 |
| D4 | 发布内容：`D:\Dev\Qt\<ver>` **整体**压缩（含 `qt`、`3rdParty`（含 openssl）、`qtcreator`）；资产名 `<qt_ver>_llvm-<llvm_ver>_<MinGW_ver>_openssl-<openssl_ver>.7z`；7z 参数 `-mx=9 -m0=LZMA2 -md=256m -mfb=64 -ms=4g -mmt=<os.cpu_count()>` | 一套产物同时包含 Qt 与 Qt Creator，开箱即用 | 只打包 `qtcreator` 目录；参考工程旧命名 `<ver>_llvm-<llvm>_<mingw>.7z` |
| D5 | 触发：推送 tag `qt-<ver>` 或 `workflow_dispatch`；沿用 `precheck`（目标 release 资产已存在则跳过，`force` 可强制重建） | 与参考工程行为一致，且按 tag 精确对应配置 | 仅在 push `dev` 分支时构建 |
| D6 | 工程位置：`E:\qt\actions\qtcreator-mingw-build`，结构镜像 `qt6_mingw_build` | 用户指定 | 放在当前工作区 |
| D7 | 产物只做存在性/数量校验，**不**在 runner 上运行 `qtcreator.exe` | 无桌面会话，运行 GUI 程序会挂起 | 运行 `qtcreator.exe -version` 冒烟 |

## 2026-12-31 · 第二轮（方案细节）

| # | 决策 | 理由 | 被否决的备选 |
|---|------|------|--------------|
| D8 | Qt Creator 版本在 json 中**写死具体 tag**（`qtcreator_ref`，当前 `v21.0.1`），不在运行时解析 "latest" | 用户选择 B：可复现 | 运行时 `git ls-remote` 取最新稳定 tag |
| D9 | 预置两套配置：`qt-6.8.4`（6.8.4 / llvm 19.1.5 / mingw 13.1.0_fix2 / openssl 3.6.3）与 `qt-6.12.1`（6.12.1 / llvm 22.1.8 / mingw 15.2.0 / openssl 3.6.3），`active: "qt-6.8.4"` | 字段结构一次定型，切版本只改 active 或打 tag | 只预置一套 |
| D10 | **修正 D5**：触发 tag 为 **`qtc-<qtcreator_ver>`**（如 `qtc-20.0.1`），Qt Creator 版本直接由推送的 tag 给出，不取自配置参数；不再用 `qt-<qtver>` 作为触发 tag | 用户更正：tag 对应 Qt Creator 版本 | 以 `qt-<qtver>` 触发；在配置中带 qtcreator 版本 |

## 2026-12-31 · 第三轮（更正后的细节，全部按推荐）

| # | 决策 | 理由 | 被否决的备选 |
|---|------|------|--------------|
| D11 | tag 版本号为唯一来源：`qtc-20.0.1` → checkout `v20.0.1`；json 的 `default_qtcreator_ref`（当前 `v21.0.1`）仅作手动触发默认值 | 打 tag 即构建对应版本，无需先改 json；release body 记录实际 ref 与 commit | 以 json 写死的 ref 为准、tag 不一致报错 |
| D12 | tag 触发时使用 `active` 配置；需要换工具链时改 `active` 或手动触发传 `config` | 与参考工程“一份 active 快照”一致 | tag 扩展为 `qtc-<ver>-qt<qtver>` |
| D13 | release tag = `qtc-<ver>` 本身（手动触发亦同，不存在则创建）；同一 release 下不同工具链由资产名区分；`precheck` 按目标资产名判断是否跳过 | 同一 Qt Creator 版本可对应多套工具链产物 | 每个工具链单独 tag |
| D14 | 手动触发输入：`config`（留空=active）、`qtcreator_ref`（留空=json 默认，支持 `latest` 解析最新稳定 tag、支持 `20.0.1` 自动补 `v` 前缀、支持 commit）、`force` | 保留灵活性且低成本 | 只提供 `force` |
| D15 | 资产名中 MinGW 字符串直接使用配置 `mingw` 字段原文 | 资产名与下载源文件名同源，避免维护两套 MinGW 命名 | 另设 `mingw_name` 输出 `MinGW-w64-...` 格式 |
| D16 | 构建目录 `${{ runner.temp }}\build`；runner 上 `choco install ninja -y`，cmake/python/perl/7z 用 `windows-2022` 自带；PATH 顺序 `MinGW\bin` → `libclang\bin` → `Qt\bin` → 系统 | 不污染 `D:\Dev` 安装前缀；沿用 bat 的工具链顺序（MinGW 必须最先） | 构建目录放 `D:\Dev` |
| D17 | 工程内附中文 `README.md`（配置字段、tag 触发示例、手动触发、本地复现） | 便于后续维护 | 无文档 |
| D18 | **修正 D4/D15**：发布资产名末尾追加 `_qtc_<qtcreator_ver>`，完整规则为 `<qt>_llvm-<llvm>_<mingw>_openssl-<openssl>_qtc_<qtcreator_ver>.7z`（如 `6.8.4_llvm-19.1.5_MinGW-x86_64-13.1.0-release-posix-seh-ucrt-rt_v11-rev1_fix2_openssl-3.6.3_qtc_20.0.1.7z`） | 同一 Qt 工具链可对应多个 Qt Creator 版本，资产名需自描述 Qt Creator 版本；用户指定置于末尾 | 保持旧命名、不含 Qt Creator 版本；`qtc_` 前缀 |

## 2026-12-31 · 首次运行修复

| # | 决策 | 理由 | 被否决的备选 |
|---|------|------|--------------|
| D19 | 预编译 Qt 包不含 `3rdParty\vulkan`，新增独立下载 Vulkan SDK（`${vulkan_link_prefix}/vulkanSDK_${vulkan}.7z`，来自 `njuFerret/test_msys2` 的 `deps_vulkanSDK`）并安装到 `D:\Dev\Qt\<ver>\3rdParty\vulkan`；配置新增必填字段 `vulkan` / `vulkan_link_prefix`，新增通用脚本 `utils/install_archive_dir.py`，`verify_install.py` 增加 vulkan 文件校验 | 首次运行在 `check installed toolsets` 报 `缺少 D:\Dev\Qt\6.8.6\3rdParty\vulkan`；与参考工程 `qt6_mingw_build` 的 vulkan 来源保持一致，且产物仍包含完整 `3rdParty` | 删除 Vulkan 相关 CMake 参数；依赖用户本机目录 |
| D20 | 修复 workflow 未被 GitHub 注册：删除 `build-qtcreator` 中无 `matrix` 的 `strategy: fail-fast: false`（提交 4bd0c85） | GitHub 要求 `strategy` 必须含 `matrix`，否则整个 workflow 被静默拒绝；已用 SchemaStore `github-workflow.json` 校验通过 | 保留 strategy 并补 matrix |
| D21 | **修正 D19**：Vulkan SDK 安装目录改为 `D:\Dev\Qt\<ver>\3rdParty\VulkanSDK`（与 `qt6_build_qtcreator.bat` 的 `VULKAN_DIR=%BUILD_DEPS_DIR%\VulkanSDK` 命名一致）；`VULKAN_DIR` 与 `verify_install.py` 同步；`Lib\vulkan-1.a` 若不存在只告警不失败（Vulkan SDK 压缩包未附带 MinGW 导入库；Qt Creator 的 CMake 未引用 Vulkan，相关 `-D` 参数仅为与 bat 保持一致） | 第二次运行（run #2）仍失败于 `3rdParty\vulkan\Lib\vulkan-1.a` 检查，用户指出目录应为 `3rdParty\VulkanSDK` | 保持 `3rdParty\vulkan` 目录名 |

## 2026-12-31 · 翻译模板发布

| # | 决策 | 理由 | 被否决的备选 |
|---|------|------|--------------|
| D22 | 在 CMake 配置完成后、全量编译前生成 Qt Creator 英文翻译模板 `qtcreator_en_<qtcreator_ver>.ts` 并随 release 发布：先 `cmake --build --target ts_untranslated`（仅处理 `untranslated` 项：生成 `qtcreator_untranslated.ts` 全部源字符串、无译文模板，同时产出 lupdate 响应文件与 wizard/snippet 生成头文件），再 `lupdate -locations relative -no-ui-lines "@<build>/share/qtcreator/translations/lupdate-args.lst" -ts qtcreator_en_<ver>.ts`（全量源字符串、无译文，失败回退复制 `qtcreator_untranslated.ts`）；不刷新其它语言 ts；`precheck` 要求 `.7z` 与 `.ts` 同时存在才跳过；artifact 与 release 同时上传 `.7z` 与 `.ts` | 用户要求：编译环境配置完成后、开始编译前生成翻译文件包并发布到 release；用户明确「不是全部语言，而是所有的需要翻译内容，生成『全部源字符串、无译文』的模板」，即 `ts_untranslated` 目标语义；qt-creator 无 `ts_en` 目标（`languages` 不含 en），`qtcreator_en.ts` 为手工维护的小文件，故用 lupdate 全量提取源字符串 | `ts_all`（会刷新全部语言 ts，超出需求）；直接发布仓库内手工 `qtcreator_en.ts` |


| D23 | 打包根目录修正：`package` 步骤改为 `cd /d "%INSTALL_PREFIX%\Qt"` 后压缩 `%QT_VER%`，压缩包内顶层由 `Qt\<ver>\...` 改为 `<ver>\...`（不含父目录 `Qt`）；release 说明与 README 同步为「解压到 `D:/Dev/Qt`」 | 用户指出应压缩 `D:/Dev/Qt/<ver>` 目录本身及其子目录，不含父目录 `Qt`，解压后直接得到 `D:/Dev/Qt/6.8.6/...` | 保持压缩 `Qt\<ver>`（解压到 `D:/Dev`） |

## 2027-01-02 · 编译前应用 __fix__ 补丁

| # | 决策 | 理由 | 被否决的备选 |
|---|------|------|--------------|
| D24 | 编译前对 qt-creator 源码应用 `__fix__` 中的两个补丁：补丁原样复制到本仓库 `patches/`（保持原文件名、逐字节一致）；新增 `utils/apply_patches.py`，在 `clone qt-creator` 之后、CMake 配置之前作为独立步骤 `apply patches` 运行：先校验检出确实是设定 tag（`git describe --tags --exact-match` == `QTCREATOR_REF`，否则 `::error::` 终止），再按顺序 `git apply --check --ignore-whitespace -p1` → `git apply --ignore-whitespace -p1` → 关键字断言校验。顺序与失败策略：① `fix_snippets_comment_error_encoding.patch` 必须，应用/校验失败 `::error::` 终止构建；② `fix_language_unused.patch` 可选，应用/校验失败 `::warning::` 不终止继续编译。`__fix__` 中 `translations/qtcreator_zh_CN_21.0.1.ts`、`share/`（风格/模板）、删除内置风格文件、`patch.exe`/`msys-2.0.dll` 均不处理；现有翻译模板（`ts_untranslated` → `qtcreator_en_<ver>.ts`）与发布逻辑不变 | 用户要求参考 `__fix__` 在 action 中先修补再编译，两个 patch 必须修补，语言文件与风格模板不用管；Q3 选 A 并要求「须检出到设定版本的 tag 后进行补丁操作、补丁操作需要验证是否正确修补」；Q4 规定先 snippets（失败终止）、后 language（失败继续）；Q1/Q2/Q5/Q6 按推荐 | 用 `__fix__` 的 `patch.exe` + `msys-2.0.dll`（需带入二进制，且 fix.bat 出错不中止）；补丁内联进 workflow；运行时从外部 URL 下载补丁；snippets 失败仅告警；language 失败也终止；不校验 tag、不校验修补结果 |

| D25 | `package` 步骤在 `7z a` 之前删除 `D:/Dev/Qt/<ver>/3rdParty/VulkanSDK`（`if exist ... rmdir /s /q`，删除后复查不存在否则 `::error::` 终止），并 `dir 3rdParty` 记录内容；`verify install`（含 `verify_install.py` 的 VulkanSDK 校验）仍在删除前运行以确认编译环境完整；README 与 release 说明同步为「VulkanSDK 仅编译期依赖，不随包发布」 | 用户指出 `3rdParty\vulkan` 目录已存在，VULKAN_DIR（`3rdParty\VulkanSDK`）被误打包，应在打包前删除 | 打包后用 `7z -xr!` 排除（不删除磁盘目录）；把 VulkanSDK 保留在发布包；同时移除 `verify_install.py` 的 VulkanSDK 校验 |
