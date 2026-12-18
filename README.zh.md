# DeepSeek Harness Linux 移植工具链

[English](README.md) · [验证记录](docs/VALIDATION.md) · [升级流程](docs/UPGRADE-FLOW.md) · [变更记录](docs/CHANGELOG.md)

> **非官方社区移植。** DeepSeek 不提供或支持此 Linux 版本。本仓库基于官方 macOS 桌面载荷进行 Linux 适配，与 DeepSeek 无隶属关系。产品代码、名称和商标仍归各自权利人所有。

## 项目状态

| 项目 | 当前记录 |
|---|---|
| 最近完成本地验证的上游应用 | `0.3.0-rc.3` |
| 最近一次完整 Linux 验证 | 2026 年 12 月 16 日（Asia/Shanghai） |
| 最近检查官方 DMG | 2026 年 12 月 18 日；远端为 `0.3.0-rc.4`，本地安装仍为 `0.3.0-rc.3` |
| 移植 fork 维护分支 | `main` |
| 源载荷 | 官方 macOS arm64 DMG |
| 载荷运行时 | Electron `44.11.5`、Node.js `24.22.3`、Python `3.12.14`、pnpm `11.28.5` |
| 已验证目标 | Linux x86_64；包含隔离启动检查、安装及 `current` 切换 |
| 自动升级架构 | 仅 x86_64 |
| 当前版本发行包 | 验证记录中**没有**生成 `0.3.0-rc.3` 的 AppImage/deb/rpm/Arch 包 |
| aarch64 | 构建/打包脚本具备对应架构路径，但**尚未验证**当前应用版本的 aarch64 运行 |

最近一次完整 Linux 验证使用 `0.3.0-rc.3` DMG，通过 94 项 Python 回归测试和 34,636 项 Linux 资源清单检查；构建树和安装树的隔离启动检查均返回 HTTP 200。2026 年 12 月 18 日运行 `./upgrade-dsh.sh --check` 的结果是上游 `0.3.0-rc.4`、本地 `0.3.0-rc.3`，工具链与 `origin/main` 一致；这次只检查版本，没有构建或安装 rc.4。这些检查不等于已验证桌面 GUI、真实账号、模型请求、用户插件或长时间稳定性。请查看[完整且带日期的验证记录](docs/VALIDATION.md)；旧的产物列表可能只适用于历史版本。

## 本仓库做什么

上游桌面应用面向 macOS 和 Windows 发布。本 Linux 移植流水线从官方 macOS arm64 DMG 出发，准备 Linux 应用树，主要工作包括：

- 将平台原生模块和运行时替换为 Linux 构建；
- 适配 Linux 平台检查、窗口标题栏、托盘行为、启动路径与版本标识；
- 通过 Sharp 独立 worker 隔离图片处理，并为 netlink 收包失败增加有界退避守卫；
- 以经过检查的补丁处理不同上游版本，随后裁剪并核验构建树；
- 可选地将准备好的应用树打包为 AppImage、bundled deb、rpm 和 Arch 包。

升级入口还提供仅构建模式、运行时/输入兼容性检查、脱敏隔离启动冒烟、资源清单复核，以及保留旧安装目录并原子切换 `current` 符号链接的能力。它针对**已有兼容 DSH Linux runtime 的 x86_64 Linux 安装**，不是从零开始的安装器。

## 升级已有 x86_64 安装

### 前置条件

- 可用的 Linux x86_64 DSH 安装，路径为 `~/Applications/DSH Desktop/current`，其中包含 `resources/runtime/primary-runtime`。
- Bash、Python 3.12 或更新版本、Node.js、Git、`curl`、`7z`、`unzip`，以及脚本使用的 Linux 常用构建/运行工具。
- `dl/` 下已准备与目标版本匹配的 Linux runtime 归档和原生模块缓存（见[升级流程与输入核验](docs/UPGRADE-FLOW.md)及 `scripts/runtime-inputs.py`）。升级脚本会核验输入并在不匹配时停止；它不会初始化全新安装。
- 下载滚动 DMG 或缺失输入时需要网络连接。

### 准备并执行

先从可信来源取得仓库，并在执行前审阅脚本。下面的 clone 命令只获取源码；它本身不代表源码已验证或可安全运行：

```bash
git clone https://github.com/byqianye/dsh-desktop-linux-port.git
cd dsh-desktop-linux-port
git switch main
```

下面的流水线命令**不是只读操作**。即使使用 `--build-only`，也会执行仓库脚本、读取 DMG、写入构建/缓存数据，并可能下载缺失的 runtime 输入。准备构建时请显式提供本地 DMG 路径，并使用已审阅的隔离副本：

```bash
DMG=/absolute/path/to/dsh-latest-macos-arm64.dmg
./upgrade-dsh.sh --rebuild --build-only --dmg "$DMG"
```

此模式会在启动应用、安装结果或切换 `current` 之前结束，但它**不是沙箱**。完整升级是另外的操作，会安装构建结果并原子切换 `current`；只有确实打算修改该安装时才运行。`--check` 会访问上游版本接口，也可能 fetch 配置的 Git remote；省略 `--dmg <path>` 时，脚本可自行下载官方滚动 DMG。已安装应用版本不变、但需重建载荷或移植工具链时使用 `--rebuild`。

完整升级成功后会保留旧版本目录，并打印回滚目标。`--keep` 会安装已验证的构建树但不切换 `current`。

**工作目录行为：** 检查 DMG 时，脚本可能重建 `work/dmg/`；重建版本时会重建 `out-<version>/`。请勿在这些生成目录中保存个人文件。对需要保留的安装执行前，请先阅读[升级、故障处理与回滚说明](docs/UPGRADE-FLOW.md)。

常见退出码：`0` 完成，`1` 失败，`2` 无需更新。补丁锚点、输入、runtime 清单或启动冒烟任一项失败都应停止；应适配并重测补丁，不要绕过门禁。

## 重建与打包

`upgrade-dsh.sh` 是已验证的 x86_64 升级路径。更底层的构建可用 `scripts/assemble-tree.sh`，从已准备的载荷和缓存组装 `out-x64/` 或 `out-arm64/`。`build-packages.sh <x64|arm64>` 可将准备好的树打包为支持的发行格式；脚本能打包并不代表相应架构或版本的包已实际运行验证。

```bash
# 先运行测试和语法检查
python3 -m unittest discover -s tests -p 'test_*.py' -v
bash -n upgrade-dsh.sh build-packages.sh scripts/apply-patches.sh \
  scripts/apply-desktop-repairs.sh trim-app-tree.sh

# 可选：从已准备好的应用树生成发行包（需安装打包工具）
./build-packages.sh x64
```

当前 `0.3.0-rc.3` 验证并未生成发行包。`docs/ARTIFACTS.md` 和 `docs/README-安装说明.md` 中的包清单属于历史资料，**不可当作当前 `0.3.0-rc.3` 的下载或安装说明**。尝试从零重建或构建多架构版本前，请先阅读[重建输入与步骤](docs/AGENT_PROMPT_REBUILD.md)，并以当前脚本为准复核文档。

## 仓库结构

| 路径 | 用途 |
|---|---|
| `upgrade-dsh.sh` | 面向已有安装的 x86_64 升级、仅构建、冒烟、安装及 `current` 切换 |
| `scripts/` | 载荷检查、runtime 输入核验、应用树组装、启动冒烟、资源清单及 netlink 守卫安装 |
| `patches/` | Linux、窗口、托盘、生命周期、诊断、版本标识及上游版本兼容补丁 |
| `diagnostics-src/` | 随适配应用提供的有界、脱敏诊断 helper |
| `image-worker-src/`、`install-image-worker.sh` | Sharp 隔离 worker 及验证工具 |
| `netlink-guard/` | Chromium 重复 netlink 收包失败的原生退避守卫 |
| `build-packages.sh` | 从准备好的构建树创建 AppImage、bundled deb、rpm 和 Arch 包 |
| `tests/` | Python 回归测试、image-worker 与 netlink 专项检查 |
| `docs/VALIDATION.md` | 带日期的验证证据与明确未验证范围 |
| `docs/UPGRADE-FLOW.md` | 升级、输入复用、失败处理及回滚流程 |
| `docs/AGENT_PROMPT_REBUILD.md` | 详细重建输入和步骤；执行前需按当前脚本复核 |
| `docs/CHANGELOG.md` | 移植与维护历史 |

## 安全与范围说明

- 上游 bundle 结构和补丁锚点会变化。锚点缺失或含糊时，补丁会失败关闭。
- 冒烟测试使用隔离的 HOME/DSH_HOME/user-data 路径，不会验证用户真实账号、配置、插件或模型流量。
- 升级只有通过验证后才会改动用户安装；旧版本目录会保留，`current` 通过原子方式切换。自动检查不能替代备份或桌面 GUI 人工验收。
- 不要随仓库发布官方 DMG、私有 runtime 缓存、用户数据或凭据。本项目不包含上游专有载荷或当前版本发行二进制。
- 本仓库未声明独立许可证。重新分发前请分别核对上游及第三方依赖的许可；本移植不授予专有应用资产的使用权。

## 贡献

改动应聚焦于移植本身，记录依赖上游结构的假设，为补丁和构建行为新增或更新回归测试，并准确记录实际验证范围。不得仅凭构建成功就声称包、架构、GUI 流程或发行版本已通过验证。
