# DeepSeek Harness Linux 移植与升级工具链

这是社区维护的 Linux 移植工具链，不是 DeepSeek 官方 Linux 发行版。它从官方 macOS arm64 DMG 提取应用载荷，替换 Linux 原生模块与运行时，重放 Linux 补丁，并支持把构建好的 x86_64 应用树安装到用户目录。

本仓库 fork 自 [macOS-Terminal/deepseek-harness-desktop-linux](https://github.com/macOS-Terminal/deepseek-harness-desktop-linux)，由 [@byqianye](https://github.com/byqianye) 维护。产品版本号跟随上游，不因移植修改。

## 当前验证状态

本轮 **0.3.0-rc.3** 状态（截至 2026-12-16）：由官方滚动 DMG（`deepseek-harness-0.3.0-rc.3-mac-arm64.dmg`，287,408,636 字节，SHA-256 `f857a6553134b2a7936044b5283e80099a8640bc3c201f061efaa09c5353eda5`）重建并安装到 Linux x86_64；34,636 项资源清单生成、安装后复核均通过，回归 **94 项通过**，图片链路和隔离启动冒烟通过（HTTP 200，50,365 字节）。`~/Applications/DSH Desktop/current` 已原子切换到 `0.3.0-rc.3-official`，原 `0.3.0-rc.1-official` 安装目录保留作回滚。**本轮没有进行桌面 GUI、真实账号、模型请求或用户插件人工验收**；下次启动才会使用新目录。下方 2026-12-08 表格是 **0.2.2-rc.5 的历史验证快照**。

历史验证快照：**2026-12-08，Asia/Shanghai**；当时产品版本为 **0.2.2-rc.5**。

| 项目 | 结果 |
|---|---|
| Linux 应用树 | x86_64 构建完成；Electron 44.7.0、Node 24.21.0、Python 3.12.14 |
| 回归测试 | `python3 -m unittest discover -s tests -p 'test_*.py'`，66 项通过 |
| Linux 资源清单 | 32,283 项生成并复核；应用内 ELF 为 x86-64 |
| 图片处理 | JPEG、PNG、WebP、GIF、大图、坏数据和 24 源并发检查通过 |
| 桌面启动 | Wayland 主窗口及标准、PTC、极简、创造四种模式菜单显示正常 |
| 隔离 HTTP 冒烟 | 带 cookie 完成 token 跳转后返回 HTTP 200，页面 41,916 字节 |
| 安装切换 | 新版本目录通过清单复核后原子切换 `current`；旧版本目录保留 |
| rc.5 发行包 | 本快照未构建或验证 AppImage、deb、rpm、pacman 包 |
| 其他未验证项 | arm64、真实账号/模型请求、第三方插件联调、托盘菜单人工操作、长时间稳定性 |

上述测试不代表真实账号、模型、插件或所有桌面环境均已验证。复现步骤、输入摘要和证据边界见 [验证记录](docs/VALIDATION.md)。

## 项目包含什么

- `upgrade-dsh.sh`：获取官方滚动 DMG、组装应用树、应用补丁、执行隔离冒烟，并可安装到 `~/Applications/DSH Desktop/`。
- `patches/`、`diagnostics-src/`：Linux 平台适配、窗口与托盘生命周期、脱敏诊断等补丁。补丁锚点与预期命中数会校验；上游结构变化时构建会停止。
- `swap-native-linux.sh`、`install-image-worker.sh`：替换平台原生包，并把 Sharp/libvips 放进独立 Node worker，避免 Electron 主进程加载 libvips。
- `scripts/runtime-manifest.py`：生成并检查 Linux 资源树清单，核对路径、链接和原生二进制架构。
- `docs/` 与 `tests/`：升级说明、验证记录、重建指南、历史变更和自动化回归。

## 升级现有用户安装

以下自动安装流程面向已有 `~/Applications/DSH Desktop/current` 的 x86_64 主机。首次运行需要已安装版本中的 `resources/runtime/primary-runtime`，以及仓库缓存的 Electron 和 Linux 原生包；没有这些输入时，脚本会报错退出。

在仓库根目录运行：

```bash
./upgrade-dsh.sh --check
./upgrade-dsh.sh
```

默认流程从官方滚动地址获取 macOS arm64 DMG，版本未变化时跳过普通升级；随后解包 `app.asar`、替换原生模块、复用现有 runtime、重放补丁和本地覆盖、运行图片与隔离启动检查，最后复制到版本目录并切换 `current`。下载地址和细节见 [升级流程](docs/UPGRADE-FLOW.md)。

常用选项：

| 命令 | 行为 |
|---|---|
| `./upgrade-dsh.sh --check` | 检查应用版本与工具链上游状态，不构建、不安装。没有可用 DMG 缓存时，检查过程可能先下载 DMG。退出码 `2` 表示无需升级。 |
| `./upgrade-dsh.sh --dmg /path/to/file.dmg` | 使用指定 DMG。 |
| `./upgrade-dsh.sh --rebuild` | 即使产品版本相同也重新构建，适用于补丁或输入载荷变化。 |
| `./upgrade-dsh.sh --keep` | 完成构建和安装目录复制，但不切换 `current`。 |
| `./upgrade-dsh.sh --rebuild --build-only` | 重建并校验应用树；不启动应用、不复制安装、不切换指针，也不刷新桌面项。输出在 `out-<版本>/`。 |

成功退出码为 `0`，失败为 `1`；`--check` 或普通升级发现无需变更时为 `2`。进入 DMG 解包阶段时，脚本会删除并重建 `work/dmg/`；进入应用树构建阶段（新版本升级或显式 `--rebuild`，可与 `--keep` / `--build-only` 组合）还会删除并重建 `out-<版本>/`。`--check` 若需要解包 DMG 确认版本，也会重建 `work/dmg/`，但不会重建输出树。不要在这两个工作目录保存需要保留的自有文件。

### 运行前提

升级脚本当前针对 **Linux x86_64**。运行前确认：

1. `~/Applications/DSH Desktop/current/resources/runtime/primary-runtime` 存在；当前 Linux runtime 的 Python 与 pnpm 版本须和目标 DMG 声明一致。升级会从 DMG 复制匹配的 pypdf，并用 Linux Node archive 更新 Node。
2. 与目标 DMG 元数据相匹配的 `dl/electron-<版本>-linux-x64.zip`、`dl/node-v<版本>-linux-x64.tar.xz` 和 `dl/linux-x64/` 原生包缓存已准备好。
3. 脚本会逐项校验 Electron 与 Node 版本、原生包名称/版本范围和 `node-pty` Linux 预构建文件；缓存不匹配会停止，而不是只按文件数量放行。
4. `bash`、Python **3.12 或更新版本**、`7z`、`unzip`、`curl`、`git`、`node` 和系统基础命令可用。首次下载 DMG 需要网络连接。

`upgrade-dsh.sh` 不负责从空机器引导 `primary-runtime`。rc.5 的自动流程以已有安装为 runtime 来源；本快照没有验证从零安装或任何 rc.5 发行包。重建指南记录完整输入和手工构建步骤，但其历史版本号或产物清单不应视为 rc.5 发布证明。

## 安装、切换与回滚

普通升级先完成隔离冒烟，再将树复制到 `~/Applications/DSH Desktop/<版本>-official/`。同版本目标已存在时，新副本会写入 `*.rebuild-*` 目录。安装副本通过资源清单检查后，脚本以临时符号链接加 `mv -Tf` 原子替换 `current`。旧版本目录不会自动删除。

升级改变 `current` 只影响之后启动的进程；已运行的 DSH 和 Host 进程仍使用原来的安装目录。正常退出旧进程，再从桌面入口或 `~/Applications/DSH Desktop/current/deepseek-harness` 启动，才会加载新版本。

回滚时使用升级脚本打印的旧链接目标；或先用 `readlink` 查明保留目录名，再执行：

```bash
APPS="$HOME/Applications/DSH Desktop"
OLD_LINK='把这里替换为升级前 current 指向的目录名'
cd "$APPS"
ln -s "$OLD_LINK" "current.rollback.$$" && mv -Tf "current.rollback.$$" current
```

随后正常退出仍运行的实例，并从 `current` 重新启动。不要删除旧版本目录；回滚只切换指针，不会回退 DSH 用户数据或 profile。

## 验证与手工复验

在仓库根目录可运行：

```bash
python3 -m unittest discover -s tests -p 'test_*.py'
bash -n upgrade-dsh.sh build-packages.sh scripts/apply-patches.sh scripts/apply-desktop-repairs.sh
./upgrade-dsh.sh --rebuild --build-only
TARGET=out-0.3.0-rc.3
python3 scripts/runtime-manifest.py "$TARGET/resources" --arch x64 --check
python3 scripts/smoke-tree.py "$TARGET" --work work
```

`--build-only` 不会启动或安装。清单复核和隔离冒烟应针对同一构建产物执行。

`smoke-tree.py` 用隔离的 HOME、DSH_HOME 和 userData 检查本地 HTTP 页面就绪；它不验证真实账号、模型请求或用户插件。桌面人工复验建议：退出旧实例并从新 `current` 启动，检查工作区和历史会话；新建会话发送文字与图片；在有运行任务时点击托盘“重启”并取消，确认任务继续；再正常退出并确认 Host 子进程结束。

## 已知边界

- 官方滚动载荷是 macOS arm64 DMG；本仓库提供社区 Linux 移植，不代表官方 Linux 支持或官方更新源。
- 当前自动安装脚本只支持 x86_64。虽然仓库含有打包与多架构脚本，rc.5 的 arm64 与发行包尚无本轮验证证据。
- 现有 `docs/ARTIFACTS.md` 和 `docs/README-安装说明.md` 记录的是旧 rc.3 包清单；不要用它们判断 rc.5 产物是否存在或可用。
- 上游重构可能改变补丁锚点。出现未命中或清单错误时应停止，先适配补丁并重新运行测试，不要跳过门禁。
- 本仓库不携带官方 DMG、Linux 原生包或完整发行产物；缓存与输出目录由操作者准备和管理。
- 产品、上游代码和第三方依赖保留各自来源与许可声明；本项目不代表 DeepSeek。

## 文档导航

- [升级流程与上游同步规则](docs/UPGRADE-FLOW.md)
- [0.3.0-rc.3 验证记录与历史边界](docs/VALIDATION.md)
- [从零准备构建输入与重建](docs/AGENT_PROMPT_REBUILD.md)
- [历史变更记录](docs/CHANGELOG.md)
- `docs/ARTIFACTS.md`：旧 rc.3 包清单，仅供历史参考。

本仓库未添加或替代上游及依赖项目的许可证声明。分发前应分别核对各组成部分的许可与来源。
