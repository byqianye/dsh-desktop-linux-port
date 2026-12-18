# Changelog

本项目是 **DeepSeek Harness 桌面端（Electron）的 Linux 移植/重打包**。
格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)。

---

## [Unreleased] — 2026-12-18 — rc.4 升级与入口审计

- 跟进官方 Desktop `0.3.0-rc.4` 载荷，保留产品原版本号；输入和本机验证范围见 [验证记录](VALIDATION.md)，不表示生成了新的多格式发行包。
- 修复远端 `--check` 在无缓存时下载 DMG、同长度缓存掩盖新版本，以及 HEAD 失败回退旧缓存误报最新的问题；远端检查只读 metadata，兼容 HTTP/2 CRLF 状态行，失败退出 1；显式本地 DMG 检查明确不证明远端最新。
- 实际升级只有归档版号和长度均与远端一致时才复用 DMG；保留带明确离线提示的缓存构建路径。
- 自动升级入口补装 netlink 守卫，并在标准可执行路径加载。使用用户 runtime 下的无空格别名解决 `DSH Desktop` 路径被 glibc 拆分的问题，保留 Electron Node-mode 和子进程继承；新增真实 loader 回归。
- rc.4 修复后构建并安装：115 项 Python 测试通过，34,637 项资源清单生成/复核通过，构建树和安装树隔离 HTTP smoke 均为 200，旧 rc.3 保留回滚。本轮未生成多格式发行包；override 检查中的 O1/O2 缺失和 O6 漂移在升级前已存在。
- 同步中英文 README、升级/重建/守卫文档，移除重建指南中已过时的固定 Electron/Node/原生包输入；增加与独立 Deep PTC Stack 仓库的链接更新、目标宿主验证与回滚边界。

## [Unreleased] — 2026-12-16 — 分支合并与文档更新

- 将 fork `main`、`codex/linux-port-0.3.0-rc.1`、`codex/linux-port-0.3.0-rc.3` 及本地 rc.5 修复层的已提交内容整合到 `main`；保留既有完整历史记录。
- 全面重写中英文 README，区分已验证能力、历史产物资料和当前未验证范围。
- 合并后的回归套件 94 项通过，netlink 退避专项验证通过。此前 `0.3.0-rc.3` 本地验证事实见 [验证记录](VALIDATION.md)；本条为未发布的仓库维护记录，不表示新版本发行。

## [Unreleased] — 2026-12-08 — 同版本重建与隔离升级

- 增加 `--rebuild` 和 `--build-only`，检查模式与构建参数冲突时先于写盘退出。
- 修复发布树不存在的 ASAR 提取入口，改用 `scripts/extract-asar.py` 并传入归档文件。
- 冒烟使用独立 HOME、DSH_HOME、XDG 目录与 userData；要求 cookie 跳转后 HTTP 200，按进程组清理。移除依赖本机私有脚本且错误使用 ERE 前瞻的 roster 判定。
- 同版安装保留原目录，复制清单复核后原子切换指针。新增入口、隔离 HTTP 和复制切换回归。
- 66 项回归、真实 x86_64 构建、Wayland 界面和模式菜单已验证；详见 [验证记录](VALIDATION.md)。

## [Unreleased] — 2026-12-02 — DSH Desktop 0.2.2-rc.5 Linux 修复

### 修复

- 托盘重启流程支持取消；无托盘关闭复用统一清理生命周期。
- 诊断使用固定事件码，限制单事件与滚动日志体积，并清理敏感字段。
- 更新和打包前执行补丁锚点与 Linux 资源清单校验；生成过程可重复运行。
- 修复和回归已同步到 `portable-tauri-app-install` 的 `port-macos-to-linux` 模块。

### 验证

- 工作树回归 51 项通过；skill 资产回归 25 项通过。
- rc.5 资源重放包含 32,351 个清单条目，可重复生成。
- 真实 GUI 操作和完整发行包构建未验证。

---

## [3.7.1-本地分支] — 2026-11-18 — 随上游重建 `0.2.2-rc.3`

官方 dmg 换版：`deepseek-harness-0.2.2-rc.3-mac-arm64.dmg`，276,328,312 字节。
本机从 `0.2.2-rc.2` 重打包升级到 `0.2.2-rc.3`。

### 结果

| 项 | 值 |
|---|---|
| 安装位置 | `~/Applications/DSH Desktop/0.2.2-rc.3-official`（1.2 G），`current` 已切过去 |
| 回滚点 | `0.2.2-rc.2-official` 原样保留；`app-rollback.sh switch 0.2.2-rc.2-official` |
| runtime.json | `desktopVersion=0.2.2-rc.3` / `platform=linux` / `arch=x64` |
| 桌面项 | `Comment` 已刷成 0.2.2-rc.3 |
| 原生包 | rc.3 的 darwin 版本与 `dl/linux-x64` 逐个一致，直接复用 |

### 合并上游 4 个提交（13 本地提交之上）

上游带来 3.7.1 的 rc.3 适配（patch-titlebar 整块匹配、patch-mac-chrome 动态插入
`screen`、swap-native 的 pipefail 修正）与 3.6.0 的 image-worker 修复。
14 处冲突按「本地增强优先、上游修正吸收」合并：README/CHANGELOG/ARTIFACTS 保留本地
版本并追加上游条目；patch-titlebar 用上游的整块匹配 + 本地幂等守卫；install-image-worker
保留本地 `.sharp-native-backup` 回读，并入上游的 `NATIVE_SHARP` 复用。

### 本次踩到并修掉的三处

1. **`python3` 是包装脚本时 `sys.executable` 为空**：patch-mac-chrome / upgrade-mac-chrome
   用 `subprocess.call([sys.executable, ...])` 拉起下一个补丁，报
   `PermissionError: [Errno 13] Permission denied: ''`。改为 `python_executable()`：
   优先 `sys.executable`，否则 `shutil.which("python3")`，再退到字面量。
2. **合并把 `verify-image-worker.cjs` 的 `concurrent` 声明重复了**：上游新增「24 个不同源」
   回归时又写了一个 `const concurrent`，与本地既有的并发 metadata 用例撞名，5c 步骤
   直接 `SyntaxError`。重命名后者为 `concurrentSources`。
3. **冒烟测试需要图形会话环境**：无 `WAYLAND_DISPLAY` 时 Electron 报
   `Missing X server or $DISPLAY` 并退出。升级命令需在 niri 会话环境里跑
   （`XDG_RUNTIME_DIR=/run/user/1000`、`WAYLAND_DISPLAY=wayland-1`）。

### 验证（实跑，不是推断）

- 第 5c 步图片链路回归全绿：四格式解码、24 个不同源并发 24/24、坏数据抛错不崩、
  全程本进程无 libvips、`facade 已包含句柄租约修复 (dsh-image-worker/2)`；
- 第 7 步冒烟：服务起在独立 userData 上，登录页 303 → 跟随重定向后 200（46755 字节）；
- 官方四预设 `standard / ptc / minimal / cordis` 与 `deep-ptc-stack` 全部 `broken=(无)`；
- 升级后 `bash ~/.dsh/verify-overrides.sh` → O6 一度 DRIFT（OpenViking 写入锁等待补丁
  随应用树替换丢失），`replay-overrides.sh` 重放后全部与登记一致。

### 回滚

```bash
cd "$HOME/Applications/DSH Desktop"
ln -s 0.2.2-rc.2-official current.new && mv -Tf current.new current
```

---

## [3.7.1] — 2026-11-14 — 跟进上游 `0.2.2-rc.3`

上游桌面端升级到 `0.2.2-rc.3`，本版重跑整条构建链并对齐 `main` 基线。

### 修复

- `scripts/assemble-tree.sh`：自动探测 `others/dmg` 下最新的上游目录，不再写死版本号；
  上游已移除 `runtime/office-skills`，改为存在才复制；装配时补 `resources/tray.png`。
- `patches/patch-titlebar.py`：rc.3 把窗口选项移入 `createWindow()` 并在 win32 分支新增字段，
  改用整块匹配再追加 Linux 分支，不再依赖块内字段顺序。
- `patches/patch-mac-chrome.py`：按 rc.3 的 `import` 列表动态插入 `screen`，并保留语句分号。
- `swap-native-linux.sh`：`file | grep` 无匹配时不再因 `pipefail` 静默中止；
  清理上游自带的 win32/darwin prebuilds。
- 恢复 `scripts/` 下 5 个脚本的可执行位，避免 `Permission denied`。

### 产物

x86_64 与 aarch64 各 4 种格式，共 8 个应用包，另附 2 个 `electron45` 运行时包。
详见 `docs/ARTIFACTS.md`。

---

## [3.6.0] — 2026-11-13 — 修复 Sharp 隔离未进入安装包

### 修复

- 成品包中 `resources/image-worker/` 缺失、`sharp` 仍是原生包，图片处理失去进程隔离保护。
- `build-packages.sh` 现在每次打包都强制安装 Sharp 隔离并清理原生备份。
- `install-image-worker.sh` 改为幂等，可从备份或 worker 私有闭包恢复原生 sharp。
- 验证脚本改为检查 facade 标记，不再因原生包与 facade 入口路径相同而误判通过。
- 新增 `tests/test-image-worker.sh`，覆盖大图、动画 GIF、并发与异常图片。

### 验证

JPEG / PNG / WebP / GIF、6000×4000 大图、两帧 GIF、4 路并发、坏数据与截断 JPEG 全部通过，
Electron 主进程始终未加载 libvips。

---

---

## [3.5.1-本地分支] — 2026-11-13 — 随上游重建 `0.2.2-rc.2`

官方 11-12 08:56 换了 dmg：`content-disposition` 写 `deepseek-harness-0.2.2-rc.2-mac-arm64.dmg`，
276,152,858 字节。本机从 `0.2.2-rc.1` 重打包升级到 `0.2.2-rc.2`。

### 结果

| 项 | 值 |
|---|---|
| 安装位置 | `~/Applications/DSH Desktop/0.2.2-rc.2-official`（1.2 G），`current` 已切过去 |
| 回滚点 | `0.2.2-rc.1-official` 原样保留；命令见下 |
| runtime.json | `desktopVersion=0.2.2-rc.2` / `platform=linux` / `arch=x64` |
| 桌面项 | `Comment` 已刷成 0.2.2-rc.2，启动器注释同步 |
| 原生包 | rc.2 的 darwin 版本与 `dl/linux-x64` 逐个一致，直接复用（sharp 0.35.5 / libvips 1.3.4 / sherpa 1.13.8 / ripgrep 1.18.0 / ARB 0.1.9 / nas 0.1.2 / libreoffice-kit 0.1.5 / node-pty 1.2.0-beta.15 / koffi 3.1.1） |

### 本次踩到并修掉的四处（见上一提交）

1. `--check` 漏报新版本 → 改用 `content-disposition` 的 filename 取远端版号；
2. 原生模块版本核对 `seek of closed file` → 显式 open/close；
3. 架构核验被 Mach-O 预编译产物打死（`set -e` + grep 无匹配）→ 只断言 ELF；
4. `patch-titlebar` 两处锚点漂移 → 缩到语义最短片段 + 欢迎窗口补幂等守卫；
   `patch-mac-chrome` 的 `screen` 导入改成按名插入。

### 验证（实跑，不是推断）

- 第 5c 步图片链路回归全绿：四格式解码、24 个不同源并发 24/24、坏数据抛错不崩、
  全程本进程无 libvips、`facade 已包含句柄租约修复 (dsh-image-worker/2)`；
- 第 7 步冒烟：服务起在独立 userData 上，登录页 303 → 跟随重定向后 200（48726 字节）；
- 官方四预设 `standard / ptc / minimal / cordis` 与 `deep-ptc-stack` 全部 `broken=(无)`；
- 升级后 `bash ~/.dsh/verify-overrides.sh` → **全部与登记一致**（O1/O2、O3、O4、O5、O6、O7、file://）；
- rc.2 里被压缩成 19 行 / 509204 字节的 `dsh-client-ui-chat` bundle，
  O3 脚手架过滤补丁的 6 个 rc.1 锚点全部失效 → 按 rc.2 真实字节重做，
  装后 `node --check` 通过、反打 `--dry-run --reverse` 通过、7 条行为断言全过
  （封闭 envelope 剥除、只有 analysis 时整块不渲染、`<details><summary>` 保留、
  围栏内标签保留、行内提及保留）。

### 回滚

```bash
cd "$HOME/Applications/DSH Desktop"
ln -s 0.2.2-rc.1-official current.new && mv -Tf current.new current
```

回滚后要把 `~/.dsh/verify-overrides.sh` 的 `O3_PATCHED` 与
`~/.dsh/profiles/desktop/OVERRIDE-MANIFEST.md` 的 O3 hash 改回 rc.1 的值
（源 `2fbf09bf…` / 改后 `257f5393…`），否则自检会误报 DRIFT。

### 已知未处理

- 非官方预设 `redteam` 报 `tool-subagent-list-agents ... never started`：
  `@deepseek-ai/dsh-tool-subagent-control` 0.2.2-rc.1 起删了 `./list-agents` 子路径导出，
  该预设仍单列那条 import。官方四预设不受影响，按需删掉 preset 里那一行即可。

---

## [未发布] — 同步上游 `5bcb14f4`（3.5.0 netlink 守卫 + --check 版本探测加固）

上游 11-13 推了 `5bcb14f4`「fix(netlink): 收包失败增加指数退避，避免 syslog 洪泛」，
连带 11-07 那两个 `electron45` / Arch 依赖修正一起同步进来。

### 吸收 — 上游新增

| 文件 | 作用 |
|---|---|
| `netlink-guard/netlink_guard.c` | 只拦 `AF_NETLINK` fd，收包失败按 1/2/4…60s 指数退避，成功即重置 |
| `scripts/install-netlink-guard.sh` | 构建并安装守卫 `.so` |
| `docs/NETLINK-GUARD.md` | 根因（Chromium `AddressTrackerLinux::ReadMessages()` 无退避重试）、`DSH_NETLINK_GUARD=0` 诊断开关 |
| `tests/test-netlink-guard.sh` / `tests/netlink-guard-test.c` | seccomp 造 `EACCES`，验证 1/2/4/8/8ms 退避与普通 socket 不拦 |
| `build-packages.sh` / `verify-launch-x64.sh` | Electron 39–45 放行、libuuid/conflicts 修正、守卫接入启动入口 |

### 修正 — 本地 `--check` 版本探测漏报

同步前实测：官方 dmg **已经是 `0.2.2-rc.2`**（`last-modified` 11-12 08:56，
`content-disposition` 写 `deepseek-harness-0.2.2-rc.2-mac-arm64.dmg`，276152858 字节），
而 `upgrade-dsh.sh --check` 报「取不到远端大小（离线或被墙？），改用本地 dmg 比对版本」
→ 「已是最新 0.2.2-rc.1」。原因是判定只比 `content-length`，拿不到就退回解本地旧 dmg
读版本号，于是永远只能报「旧 dmg 的版本 = 已装版本」。

改为：`content-disposition` 里的 `filename=deepseek-harness-<ver>-mac-arm64.dmg`
直接给出远端版号，先取它比对；取不到才退回本地 dmg，且提示改为「无法确认远端版号」。

### 版本号撞车

上游 `3.5.0` 与本分支既有的三条 `[未发布]` 条目内容无交集，按「上游保持原编号、
本地条目留在未发布段」排序：本地未发布在上，上游 `3.5.0` 紧随其后。

### 验证

- `git merge origin/main` 三处冲突（README.md / README.zh.md / docs/CHANGELOG.md）全部人工合并，
  两侧新增内容均保留，无 `<<<<<<<` 残留；
- `python3 -m unittest discover -s tests -p 'test_*.py'` 全绿（含上游新增
  `test-netlink-launchers.py`）；
- `bash -n` 全部 `.sh`、`python3 -m py_compile` 全部 `.py` 通过。

---


## [未发布] — 同步上游 `9aef95a9`（3.4.0 核心代码）

上游 11-07 19:39 推了 `9aef95a9`「合并 3.4.0 核心代码，修复已知问题并清理碎片化文件」。
**这不是应用升版**（官方 dmg 未变，仍是 0.2.2-rc.1，`last-modified` 还停在 11-05），
动的是工具链结构：把原本散在顶层脚本里的装配步骤拆成 `scripts/` 下可单独调用的零件。

### 吸收 — 上游新增

| 文件 | 作用 |
|---|---|
| `scripts/dmg-extract.py` / `scripts/extract-asar.py` | dmg 解包、asar 展开各自独立 |
| `scripts/assemble-tree.sh` | 铺 Electron 骨架 → 放 `app-new` → 装配 runtime（node/pnpm/python）→ 交叉装 Python 站点包 → 换 Linux 原生模块 |
| `scripts/apply-patches.sh` | 固定顺序打四个补丁（main → titlebar → mac-chrome → fingerprint），顺序写进了注释与断言 |
| `scripts/swap-electron.sh` | 只换 Electron 骨架，保留 `resources/app`、`runtime`、托盘图 |
| `scripts/build-electron-pkg.sh` | 把官方 Electron 预编译包打成 Arch 包 `electron45`（含 4755 的 chrome-sandbox） |
| `scripts/check-fingerprint.py` / `scripts/verify-launch.py` | 指纹与启动验证独立成脚本 |
| `docs/COMPAT-TOOLCHAIN.md` | Electron 39–45 逐版本启动矩阵 + Node/pnpm/npm/Python 实测 + Arch 打包踩坑 |

### 保留 — 本地路径仍是唯一入口

- `upgrade-dsh.sh` 一条命令升级（8 步，含回滚点、O3/O4 重放、四预设回归）：新脚本是「零件」，
  不替代升级入口，两者并存；
- `image-worker-src/` 句柄租约（`dsh-image-worker/2`、`SOURCE_GONE` 重传）：上游这份仍是插入序缓存；
- `install-image-worker.sh` 幂等（`.sharp-native-backup` 回读）+ 装完 PNG 自检；
- 顶层 `build-packages.sh` / `build-linux-ready-archive.sh` 等上游这轮没动，继续用。

### 版本号撞车

上游 11-07 也发了 **3.3.0 / 3.4.0**，与本分支同号条目内容完全不同（本地 3.3.0 是 11-06 的
0.2.2-rc.1 重建、3.4.0 是同步 `bfb6fc84`）。上游条目保持原编号，本分支既有两条加
`-本地分支` 后缀，免得对账时看串。

### 验证

- `python3 -m unittest discover -s tests -p 'test_*.py'`：**27 项 OK**（多了上游的
  fullscreen-reveal / kde-material / linux-identity / welcome 用例）；
- `bash -n` 全部 `.sh` 通过；`python3 -m py_compile scripts/*.py patches/*.py` 通过；
- `./upgrade-dsh.sh --check`：应用侧「已是最新 0.2.2-rc.1」，工具链侧与 `origin/main` 一致。

### 已知未做

- 新 `scripts/*` 本轮未实跑（没有升版需求，不重建 1.3G 应用树），只做了语法与导入检查；
- `scripts/assemble-tree.sh`、`scripts/build-electron-pkg.sh`、`scripts/verify-launch.py`
  的暂存目录仍写死 `/tmp`。本机 `/tmp` 是 tmpfs，真跑大件前要先改成仓库同盘目录
  （同 `build-linux-ready-archive.sh` 的既有修法）。

---

## [未发布] — 桌面项/启动器的版本号跟随 current

`~/.local/share/applications/dsh-desktop.desktop` 的 `Comment` 写着
「官方 DeepSeek Harness 0.2.1-rc.5 的 Linux 重打包版」，但 `current` 早就指向
0.2.2-rc.1。这一行是描述、不是指针：`Exec` 走启动器、启动器走 `current/`，升级后
启动路径自动正确，唯独这句描述留在旧版本 —— 于是应用在任务栏、KDE 跳转列表里
一直自称 0.2.1-rc.5，看上去像升级没成功。

仓库里此前没有任何脚本生成这个文件（它是 11-04 手工写的），所以每次升级都不会更新。

### 变更

- 新增 `refresh-desktop-entry.sh`：把桌面项 `Comment` 与启动器注释里的版本号
  刷成 `current` 的 `package.json`（或显式传入的版本）。只改那两行的版本号，
  `Exec` / `Icon` / `Categories` 等属于用户环境的键一个字节都不动。
  目标文件缺失时非零退出 —— 那是"没做成"，不是"无需做"。
  版本号先过字符集校验（`[0-9A-Za-z.-]`）再进 sed，避免替换侧被注入。
- `upgrade-dsh.sh` 新增 8b 步调用它，升级完自动刷新并跑 `update-desktop-database`。
- 新增 `tests/test_refresh_desktop_entry.py`（7 例）：`--check` 只报不写、
  版本取自 current、其余键不变（逐行比对只有 1 行变化）、幂等、
  显式版本优先、缺目标非零退出、恶意版本被拒。

### 实测

- 本机已刷新：`Comment=官方 DeepSeek Harness 0.2.2-rc.1 的 Linux 重打包版`，
  启动器注释 `# 0.2.2-rc.1-official 起使用官方 deepseek-harness 可执行文件`；
  `--check` 从 DRIFT(1) 转为一致(0)，重跑输出「已是 0.2.2-rc.1」。

---

## [未发布] — 托盘「重启」项进入构建期补丁

此前会话内重启靠插件 `@czy1326/dsh-restart-button`：头部按钮 + 一份惰性的
`scripts/patch-asar.cjs`（按字节长度原地改写 `app.asar` 的 `lib/main.js`）来加托盘项。
那条路只认 0.2.1-rc.2/rc.3 的 `main.js` 指纹，对本机 0.2.2-rc.1 直接报
`this build is not supported`，所以托盘里从来没有重启项。

### 变更

- `patches/patch-main.py` 新增第 9 项：托盘菜单在「打开」与「退出」之间插入
  「重启 DeepSeek Harness」（文案取 `messages.restartApplication` + `messages.aboutProduct`，
  随界面语言走），点击走 `app.relaunch()` + 已有的 `quitWithoutConfirmation()` ——
  与上游崩溃恢复用的是同一条退出路径，`finishQuit` 的 drain 照常执行，在途写入不会被截断。
  `DesktopTray` 构造参数同步多一个 `restart` 回调；`quitting` 已为真时再点不重复拉进程。
- 新增 `--tray-restart-only`：只打这一项，给已装好的树补托盘项时用。整套重跑会把其余 8 项
  的锚点（已被自己改写）报成"未应用"，那是假警报。
- `upgrade-dsh.sh` 的 5b 核验加入 `dsh-tray-restart` 标记：上游重构 `DesktopTray` 时
  锚点失配会当场失败，而不是静默少一个菜单项。
- 新增 `tests/test_tray_restart.py` + `tests/tray-restart-runtime.cjs`：用例跑的是
  补丁后的真实字节 —— 从 `main.js` 切出 `DesktopTray` 类体塞进 vm，真实点击菜单项，
  断言顺序（打开/分隔符/重启/退出）、中英文案、`relaunch` 一次且跳过退出确认、
  `quitting` 下无动作、退出项仍只 `quit`。

### 为什么不再用插件

插件那半边的托盘能力本质是「对成品 main.js 做事后字节补丁」，与构建期补丁做的是同一件事，
却多出一层版本指纹维护和一条 asar 改写风险。托盘菜单由主进程构造，插件（profile 层）
根本够不到 —— 要做就必须动 `main.js`，那就应该由构建期补丁统一负责，升级时和其余 8 项
一起重打、一起核验。

---
## [3.5.0] — 2026-11-13 — 修复 netlink 失败重试刷爆 syslog

Ubuntu 上有实例在夜间将 `/var/log/syslog` 写到约 **444 GB**。重复日志为
`Failed to recv from netlink socket: Permission denied (13)`。

### 根因

问题来自 Electron 内的 Chromium `AddressTrackerLinux::ReadMessages()`：`recv()` 失败后只记录错误并返回，
readable-fd watcher 与 socket 都保留，事件循环随即再次调用，形成无退避的日志风暴。
这不是 Harness 业务 JS 的日志，也不是 Agent 插件导致。rsyslog 的 `maxsize` 能限制损失上限，
但不能消除进程内的高频重试。

### 修复

- 新增 `netlink-guard/netlink_guard.c`：只跟踪 `AF_NETLINK` fd，在 `EACCES` / `EPERM` /
  `ENOBUFS` 上施加 **1、2、4…60 秒**指数退避；成功收包后重置，关闭 fd 后清除状态。
- 原始 `errno` 原样返回，不伪装成功、不全局关闭 Chromium 错误日志；普通 socket 与 `EAGAIN`
  不施加退避。
- AppImage、deb、rpm、pkg.tar.zst 的标准启动入口统一加载守卫；系统 Electron 的 CLI 同样覆盖。
- `scripts/assemble-tree.sh` 与 `build-packages.sh` 自动构建并安装守卫，避免旧 `.so` 残留。
- 新增 `DSH_NETLINK_GUARD=0` 诊断开关；详见 `docs/NETLINK-GUARD.md`。

### 验证

`tests/test-netlink-guard.sh` 使用 seccomp 人为返回 `EACCES`，不写真实 syslog：

- 无守卫：`0,0,0,0,0 ms`；
- 有守卫（测试上限 8ms）：`1,2,4,8,8 ms`，验证指数增长及封顶；
- 普通 AF_UNIX socket：始终 `0 ms`；
- `DSH_NETLINK_GUARD=0`：恢复 `0 ms` 透传。

x64 编译与集成测试通过；arm64 交叉编译需在具备 `aarch64-linux-gnu-gcc`（或 `CC_ARM64`）
的构建机上验证。

## [3.4.0] — 2026-11-07 — Arch 依赖修复：放行 Electron 39–45

上一版（3.3.0）在真机 Arch 上装不上，报两条错：

```
警告：electron45：软件包描述中有未知的密钥 'conflicts'
警告：无法解决 "libuuid"，"electron45" 的一个依赖关系
```

本版把 Arch 侧的两个硬伤都修掉，并把「只有一个 Electron 也行」做成真的。

### 修复

- **`libuuid` 不是 Arch 包**：它属于 `util-linux`。整张依赖表按 `DT_NEEDED`
  反推重写，包名逐个在 archlinux.org 核过（gtk3 / glib2 / pango / cairo /
  at-spi2-core / nss / nspr / alsa-lib / libcups / libdrm / mesa / libxkbcommon /
  libxcomposite / libxdamage / libxfixes / libxrandr / libxext / libx11 / libxcb /
  libxss / libxtst / dbus / expat / systemd-libs / util-linux / zlib / glibc / libgcc），
  `libsecret` / `libnotify` / `xdg-utils` 降为 `optdepend`。
- **`conflicts` 是错误键名**：libalpm 只认单数 `conflict`。该行本就无意义
  （冲突对象不存在），直接删除。
- **`.PKGINFO` 里不再写注释**：pacman 只解析 `key = value`，多余行会被当成未知键
  （就是上面那条警告的来源）。
- **`pkg.tar.zst` 去掉写死的 `depend`**：原来 `depend = electron45` 会让只装了
  `electron` / `electron44` 的机器被 pacman 直接拦下。现在 Electron 39–45 任意版本
  都不阻塞安装，`electron45` / `electron` / `nodejs-electron` 改为 `optdepend`，
  `post_install` 检测不到任何 Electron 时只提示、不失败。

### 改进

- **启动器自动选最高版本**：`electron45 → electron44 → … → electron39` 依次探测
  （PATH 上的 `electronNN`/`electron-NN`、`/usr/lib/electronNN/electron`、
  `/usr/lib64`、`/usr/local/lib`、`/opt`），全都没有再退到 `electron` /
  `nodejs-electron`；支持 `DSH_ELECTRON_BIN` 强制指定。
- 三种内置 Electron 的格式（AppImage / deb / rpm）统一升级到 **Electron 45.2.3**，
  与 `electron45` 包同源。

### 测试

- **Electron 39 → 45 逐版本实机启动**：全部输出 `dsh web`（明细见
  `docs/COMPAT-TOOLCHAIN.md` 的版本矩阵）。
- 双架构 8 个包全部重出，x64 四种格式逐个解包启动实测通过。

---

## [3.4.0-本地分支] — 2026-11-07 — 同步上游 `bfb6fc84`；工具链对齐官方 0.2.2-rc.1 做法

上游在 11-07 13:46 推了 `bfb6fc84`「适配 0.2.2-rc.1（PlatformView 补丁兼容新签名，
更新脚本与文档版本检测）」。本地在 11-06 已独立完成同一版本适配（`1f28e915`），
两边从 `147c5d7b` 分叉：本地 3 个提交、上游 1 个提交。本次按**逐文件对方法**合并，
不整段覆盖。

### 吸收 — 上游确实更稳的地方

| 文件 | 上游做法 | 为什么吸收 |
|---|---|---|
| `patches/patch-main.py` | PlatformView 锚点要求「恰好一处」且必须落在 `new DesktopPlatformView(` 实参内 | 本地只校验「锚点唯一」，锚点若被上游挪到别处同名三元上会**改错地方**。合入时改成括号范围判定，兼容跨行调用（上游用行内判定） |
| `install-image-worker.sh` | 支持绝对路径；facade 版本从原生 `sharp/package.json` 读 | 本地靠 `basename` 绕路（受 cwd 影响）；facade 版本**写死 0.35.4，而上游已升到 0.35.5** |
| `swap-native-linux.sh` | `dsh-sandbox-windows-acl` 版本不符也重装（原来只在缺失时装） | dmg 自带旧版本时会静默留下版本不符，症状是官方四预设 roster 全 broken，不报启动错误 |
| `build-linux-ready-archive.sh` | —（本地修）| 上游把 `swap-native-linux.sh` 实参改成 `app.asar.unpacked`，但 base 分支里旧调用传的是 `.../unpacked/dsh`，**多套了一层 `dsh/`，`node_modules` 直接找不到** —— 这条打包路径此前是坏的 |
| `build-packages.sh` | rpm 描述里的 Electron 版本从构建树 `version` 文件读 | 写死 `44.4.5`，与实际的 44.7.0 不符 |
| `verify-launch-x64.sh` | 用 glob 找产物、4 种格式、deb 支持 `data.tar.zst` | 原先写死 `0.2.0-rc.2` 文件名，还测早已不产出的 `system.deb`，等于跑不起来 |
| `README*.md` / `docs/AGENT_PROMPT*` | 版本号、原生包精确版本表、zstd 系统要求、`swap` 实参说明 | 本地文档还停在 44.4.5 / 0.2.1-rc.2 |

### 保留 — 本地比上游强的部分

- `upgrade-dsh.sh` 一条命令升级（8 步，含回滚点、O3/O4 重放、四预设回归）；
- `image-worker-src/` 句柄租约（`dsh-image-worker/2`、`SOURCE_GONE` 重传）——
  上游仍是插入序 LRU 缓存，多图并发会误报 `Unsupported or malformed image data.`；
- `install-image-worker.sh` 可重复执行（`.sharp-native-backup` 回读）+ 装完 PNG 自检。

### 修复 — 本轮自查发现

- **facade 版本失真**：实机与构建树里 `sharp/package.json` 都写 `0.35.4`，原生包实为
  `0.35.5`；`client.cjs` 的 `sharp.versions` 也是硬编码。改为从 worker 私有闭包读版本，
  实测输出 `{ sharp: '0.35.5+dsh-worker', vips: 'isolated' }`。
- **仓库误纳构建产物**：`work/`（解包 dmg，1.0G，6457 文件）与 `out-0.2.2-rc.1/`
  （构建树，1.2G，32715 文件）被提交进版本库，`.git` 涨到 672M，任何 diff/合并都被
  3.9 万条目淹没。已 `git rm --cached` 并补 `.gitignore`（`/work/`、`/out-*/`、`/.tmp-*/`）。
- **打包暂存区**：`build-linux-ready-archive.sh` 原来无条件用 `/tmp`（本机是 16G tmpfs，
  1.3G 应用树全进内存）；改为与仓库同盘，仅当文件系统不支持符号链接时才退回 `/tmp`。

### 新增 — 防止下次再「上游更新了不知道」

- `upgrade-dsh.sh --check` 现在同时报**工具链**是否落后 `origin/main`；
- 第 4 步断言 `dsh-sandbox-windows-acl` 版本 == `dsh-sandbox-local`；
- 第 5 步断言 facade 的 sharp 版本 == `.sharp-native-backup` 里的原生版本；
- `docs/UPGRADE-FLOW.md` 增加「工具链自身也要跟着上游走」：合并方式、冲突处理原则、
  合并后必须仍在的四项判据。

### 验证

- `patch-main.py` 对 **dmg 原始 `lib/main.js`**（未打补丁，820712 字节）全量通过：
  15 项补丁全命中，其中 `PlatformView 平台参数透传` ✓；
- 反向用例两个都**按预期失败**：调用被改名 → `三元命中 1 处，DesktopPlatformView 调用 0 处`；
  别处插入同形三元 → `三元命中 2 处`；
- `install-image-worker.sh <绝对路径> x64` 幂等重跑：闭包 121 文件 / 20M，
  `worker 闭包自检: png 8x8`，facade 版本 → `0.35.5`；
- `verify-image-worker.cjs` 13 项全过（24 并发不同源 24/24、坏数据抛错、进程内无 libvips、
  句柄租约版本断言）；
- `python3 -m unittest discover -s tests -p 'test_*.py'`：12 项 OK；
- `bash -n` 全部脚本通过；`build-linux-ready-archive.sh` 干跑选中
  `DeepSeek Harness 0.2.2-rc.1-arm64`（不是 `others/dmg` 里遗留的 0.2.1-rc.5）。

---

## [3.3.0] — 2026-11-07 — Electron 45 运行时包 + 工具链升级测试

新增 `electron45` Arch 包，并把 `pkg.tar.zst` 的 Electron 依赖从笼统的 `electron`
改为 `electron45`（带完整回退链）。同轮做了 pnpm / npm / Node / Python 的升级实测，
结论见 `docs/COMPAT-TOOLCHAIN.md`。

### 新增

- `scripts/build-electron-pkg.sh`：把 Electron 官方 linux 预编译包打成 Arch 包
  `electron45`（`/usr/lib/electron45` + `/usr/bin/electron45`，`chrome-sandbox` 4755，
  `provides = electron45, electron`）。x86_64 93 MB / aarch64 92 MB。
- `scripts/swap-electron.sh`：只替换应用树的 Electron 骨架（保留 `resources/app`、
  `resources/runtime`、托盘图标），换运行时不必重跑装配。
- `docs/COMPAT-TOOLCHAIN.md`：Electron 45.2.3 / Node 26.13.0 / pnpm 12.18.0 /
  npm 12.2.2 / Python 3.15.2 的逐项实测记录。

### 修复

- **pkg.tar.zst 不认 electron45**：`.PKGINFO` 原写 `depend = electron`，启动器搜索链
  也没有 `electron45`，装了 45 运行时用不上。现改为 `depend = electron45`，
  搜索顺序 `electron45 → electron → electron44/43/42/41/40/39 → nodejs-electron`，
  `/usr/lib/electron45/electron` 提到路径列表首位；发行版 Electron 仍可通过
  `optdepend` 满足。
- **CLI 入口在 Linux 上必然失效**：`runtime/cli/bin/dsh` 是 macOS 专用
  （`$resources/../MacOS/DeepSeek Harness`、`app.asar/dsh/...`）。`pkg.tar.zst`
  打包时重写为按系统查找 Electron + `app/dsh` 直连，实测 `dsh --version` 输出
  `0.2.2-rc.1`。
- **`ZSTD_OPTS` / `ZSTD_LEVEL` 未定义**：脚本单独运行在 `set -u` 下直接
  `unbound variable`（deb、pkg.tar.zst 两处都用到），历史构建靠外部环境变量掩盖。
  现在脚本内自带默认值。
- **只能整包构建**：新增 `FORMATS`（`deb,pkgtar,rpm,appimage` 子集）与 `DSH_OUT`
  （产物目录），验证单个格式不必再跑 1.3 GB 的 AppImage。

### 测试

- Electron 45.2.3：9 个原生模块全部加载（ABI 150 / Node 24.22.2 / V8
  15.6.75.27-electron.0），四预设 `broken=(无)`，托盘图 32×32 非空。
- 指纹补丁不需要改：符号定位的 `Matches(...)` 在 45 下仍唯一命中 `@0x1808f`。
- `pkg.tar.zst` 按真实安装布局（`/usr/lib` + `/usr/bin`）落盘后，GUI 出
  `dsh web`、CLI 出版本号；移除 `electron45` 只留 `electron` 时启动器自动回退，同样正常。

---

## [3.3.0-本地分支] — 2026-11-06 — 随上游重建 0.2.2-rc.1；修复多图并发误报

### 修复 — 图片附件偶发 `Unsupported or malformed image data.`

**症状**：聊天里连续读几张图（`read_image`）之后，本轮运行失败，界面只显示
`本轮运行失败 Unsupported or malformed image data.`；重启应用后又恢复正常，
但图片一多仍会复现。不是图片损坏，也不是模型或 provider 的问题。

**根因**：`image-worker` 的源码句柄缓存是插入序 LRU，而且两端各有一份：

- 客户端 `state.handles` 上限 8：添加第 9 个 digest 时直接删最旧的一条，
  **不检查该源是否还有 terminal 调用在途**；
- worker `HANDLES` 也是上限 8：每次 upload 都删最旧句柄，于是源可能在
  `upload` 与 `run` 之间被删掉，worker 返回
  `image worker: source bytes are no longer available`；
- 同一 digest 的并发 upload 没有 in-flight 去重，会生成两个 worker 句柄，
  而客户端只记住一个，两份缓存从此错位；之后某些图片会持续失败。

`@deepseek-ai/dsh-attachment-local` 的 `probeImage()` 会把 worker 的任何错误
统一包装成 `AttachmentError("Unsupported or malformed image data.", "INVALID_IMAGE")`，
所以底层是“句柄丢了”，用户看到的却是“图片格式不对”。

实测旧版在 16 并发、36 张附件下 **15/36 失败**，报错正是这一句；
同一条链路在 1–2 并发下通常正常，因此很容易被误判为“偶发/某张图坏了”。

**修法**（`image-worker-src/client.cjs` / `worker.cjs`）：

- 客户端改为**按 digest 租约**：terminal 调用期间 pin 住源，淘汰只挑
  `pins === 0` 的最旧条目；同一 digest 的并发 upload 合并为一个 Promise；
- 淘汰时向 worker 发送 `release`，两端缓存保持同步；
- worker 按 digest 去重，句柄按**空闲时间**（60s）回收，而不是插入序；
  另有 `busy` 标记与 5s 最短年龄保护，刚上传、等待 `run` 的源不会被清掉；
- 句柄真的丢失时 worker 返回 `code=SOURCE_GONE`，客户端自动重新上传并重试一次，
  不再把内部错误冒泡成“图片格式错误”；
- 一次成功响应会把连续失败计数清零，避免三次瞬时故障后永久禁用图片；
- `install-image-worker.sh` 支持重复执行：第二次安装会从
  `.sharp-native-backup/sharp` 取原生包，不再把 facade 复制进 worker 闭包；
  安装末尾用自带 Node 对私有闭包做一次 PNG 编解码自检；
- `verify-image-worker.cjs` 增加 24 个不同源并发回归与 facade 版本断言
  （`dsh-image-worker/2`）；`upgrade-dsh.sh` 在 5c/8 步强制跑这项回归。

**验证**：

- `verify-image-worker.cjs`：13 项全过，含 24 并发不同源、四种图片类型、
  坏数据抛错、Electron 进程无 libvips、facade 版本 `dsh-image-worker/2`；
- 独立压测：120 张不同图片、120 并发 metadata + 编码 + 全量解码，0 失败；
- 旧版同条件 16 并发即出现 `Unsupported or malformed image data.`，修复后同条件 0 失败；
- 实机桌面端替换 worker 后，`read_image` 之后的下一轮模型请求正常，无复现。

### 变更

- `docs/UPGRADE-FLOW.md` 的漏装症状表增加“多图并发误报”一行；
- `README.md` / `README.zh.md` 的 Sharp 隔离章节补充句柄租约说明与回归命令；
- `~/.dsh/OVERRIDE-MANIFEST.md` 登记为 O5，`~/.dsh/verify-overrides.sh`
  增加只读检查（升级后 O5 丢失会显形）。

---

## [3.2.0] — 2026-10-31 — 随上游重建 `0.2.1-rc.5`

上游从 `0.2.1-rc.2` 升级到 **0.2.1-rc.5**，整套 Linux 移植随之重建。
产 x86_64 与 aarch64 各 4 种格式，共 8 个产物。

### 上游变化

- 应用包 `@deepseek-ai/dsh-desktop` **0.2.1-rc.2 → 0.2.1-rc.5**
- 全部原生模块版本随上游对齐（`dsh-sandbox-windows-acl`、`dsh-sandbox-local` 等均为 rc.5）
- 运行时不变：Electron 44.7.0 / Node 24.21.0 / Python 3.12.14 / pnpm 11.28.5
- 补丁全部适用：`patch-main`（14 项）、`patch-titlebar`、`patch-mac-chrome`、
  `patch-fingerprint`（符号定位，x64 `Matches@0x1808f → b8010000` ✓）

### 两个 Linux 修复的回归验证（全部通过）

| 修复 | 验证方式 | 结果 |
|---|---|---|
| **Agent 预设** | 加载真实 desktop profile 调 `agentPresets.list()` | standard/ptc/minimal/cordis 全部 `broken=(无)` |
| **托盘图标** | `nativeImage.createFromPath(resources/tray.png)` 后构造 `Tray` | `isEmpty=false`、32×32，图标可见 |

### 结构校验

- `sha256sum -c SHA256SUMS.txt`：**8/8 通过**
- 四格式压缩：deb `data.tar.zst`、rpm `zstd(19)`、pkg `Zstandard`、AppImage squashfs `compression=6`
- 架构纯度：x64 包无 arm64 残留、arm64 包无 x64 残留（各抽查 60 个 `.node`）
- AppImage `--appimage-extract` 正常

### 产物体积

| 格式 | x86_64 | aarch64 |
|---|---|---|
| AppImage | 287.5 MB | 282.0 MB |
| bundled.deb | 258.8 MB | 252.1 MB |
| rpm | 273.8 MB | 268.4 MB |
| pkg.tar.zst | 169.6 MB | 163.4 MB |

---

## [3.1.0] — 2026-10-25 — 修复 Agent 预设与托盘图标

上游从 `0.2.0-rc.2` 升级到 **0.2.1-rc.2**。产出 x86_64 与 aarch64 各 4 种格式，共 8 个产物
（不再提供 `system.deb`）。

### 压缩：四种格式统一改为 zstd

| 格式 | 之前 | 现在 |
|---|---|---|
| `.deb` | `data.tar.xz`（xz 默认 -6） | `data.tar.zst`（zstd -19 --long=27） |
| `.rpm` | `_binary_payload w6.xzdio` | `_binary_payload w19.zstdio` |
| `.pkg.tar.zst` | `zstd -19 -T4` | `zstd -19 -T0 --long=27` |
| `.AppImage` | squashfs zstd L19、`-b 1M` | 增加 `-Xdict-size 100%`、`processors 0` |

> rpm 原先强制 `w6.xzdio`，**低于** rpm 6 的默认 `w19.zstdio`，属于性能倒退，已修正。

压缩参数抽成 `build-packages.sh` 顶部常量 `ZSTD_LEVEL` / `ZSTD_OPTS`，四处引用同一来源。

#### 最低系统要求（已逐条查证）

| 格式 | 要求 | 不支持 |
|---|---|---|
| deb | Ubuntu **21.04+**（dpkg 1.20.9ubuntu1+）；Debian **12+**（dpkg 1.21.18+） | **Debian 11 及更早**、Ubuntu 20.04 及更早 |
| rpm | `rpm >= 4.14`（Fedora 31+ / openSUSE Leap 15.3+） | 更早版本报 `Unsupported payload compressor` |
| pkg.tar.zst | pacman 5.x+ | — |
| AppImage | squashfs-tools 4.4+ | — |

> **Ubuntu 与 Debian 的 zstd 支持不同步，不能按 dpkg 版本号统一判断。**
> - 上游 Debian 在 **1.21.18** 引入：`libdpkg: Add zstd support for .deb archives.
>   Closes: #892664`
> - Ubuntu **21.04（hirsute）** 就已通过自己的 patch 引入：
>   `dpkg 1.20.9ubuntu1` 的 `Add Zstd compression and decompression support for
>   binary packages`；并在 `1.21.1ubuntu1`（jammy）把默认压缩从 xz 改为 zstd
>   （LP: #1923845）
>
> 因此 Ubuntu 22.04（dpkg 1.21.1ubuntu2）**可以**安装 zstd 压缩的 deb，
> 而 Debian 11（dpkg 1.20.13）**不能**。

### 修正：三处版本号硬编码

| 位置 | 之前 | 影响 |
|---|---|---|
| rpm 文件名 | `deepseek-harness-0.2.0-0.rc2.*.rpm` | 产物名字与实际版本不符 |
| AppImage 文件名 | `DeepSeek-Harness-0.2.0-rc.2-*.AppImage` | 同上 |
| rpm spec | `Version: 0.2.0` / `Release: 0.rc2` | **rpm 把自己标成 0.2.0**，与 0.2.1-rc.2 不符 |

现在统一由 `VER` 派生：`RPM_VERSION=0.2.1`、`RPM_RELEASE=0.rc2`、`RPMVER=0.2.1-0.rc2.<arch>`。

### 修正：`patch-fingerprint.py` 改为按 ELF 符号定位

旧实现用硬编码偏移，偏移不匹配时回退到「序言扫描 + 取最近候选」。
在 0.2.1 的新 addon（`node-addon-require-builtin` 0.1.9）上，该扫描命中 **233 个无关函数**，
最终把 `0x1e174` 当成 `Matches`（真实位于 `0x1e1e4`），**静默损坏二进制却报告成功**。

现解析 ELF 符号表定位 `MatchesERKNS2_19ElectronProfileSpecE`，
找不到唯一符号即**拒绝打补丁**。已实测 x64/arm64 双架构、幂等性、以及对非目标文件的拒绝行为。

### 修正：`patch-main.py` 适配 0.2.1 的 pnpm 布局

pnpm 从 `runtime/pnpm/` 移至 `runtime/primary-runtime/dependencies/pnpm/`。
新增 `sub_optional()` 容忍跨版本的二选一锚点（两种布局各匹配其一，缺另一个不算错误）。
0.2.0 与 0.2.1 两版应用树均已实测通过。

### 新增：裁剪运行时冗余（`trim-app-tree.sh`）

在四种打包路径复制应用树后统一调用，减少解包后占用实测 **94.9 MB**（1167.1 → 1072.3 MB）。

裁剪项及依据：

| 项 | 依据 |
|---|---|
| `node/lib/node_modules/npm` + `corepack` | 应用只调用 pnpm，`main.js` 中 0 处引用 npm |
| `node/share` | man 手册 + gdb/lldb 脚本，运行期不读取 |
| `node/include/node/openssl/archs` | 21 个平台变体中只保留本架构 |
| python `idlelib`/`tkinter`/`turtledemo` | GUI 组件，桌面应用不启动 |
| python `ensurepip`/`pip`/`site-packages/pip` | 运行期不安装 Python 包（站点包已预置） |
| python `lib2to3`/`pydoc_data` | 已废弃 / 文档数据 |
| `dsh-sandbox-windows-acl` | Windows 专用 |
| `LICENSES.chromium.html` | 合规文件，非运行时资源 |

**刻意未裁剪**：
- `node/include/node` 的核心头文件 —— pnpm 内置 `node-gyp`，用户安装带原生扩展的插件时
  需要它们；删掉会破坏该功能，而只省约 3 MB。
- `pnpm/dist` —— 运行期插件安装的实际实现。

> **关于压缩后收益的诚实说明**：上述内容多为文本/头文件，xz 压缩率约 17:1
> （实测 100.4 MB → 6.0 MB）。在 257 MB 的成品 deb 中，下载体积仅减少约 0.2 MB。
> 成品体积主要由 Electron(62MB) / app 依赖(66MB) / python(53MB) / node(28MB) 决定，
> 均为功能必需。**本改动的实际价值是减少解包后磁盘占用，而非显著缩小下载包。**

安全性验证：
- 裁剪后 Python 科学栈正常（numpy 2.3.5 / pandas / PIL / lxml / docx / pptx / openpyxl 均可导入）
- node v24.21.0 正常；pnpm 11.28.5 正常，且 `pnpm add is-odd` 实际安装成功
- 应用启动对照实验：裁剪树与未裁剪树日志完全一致（均为缺登录凭据导致的
  `connection (required) missing credentials`），证明裁剪未引入退化
- 脚本幂等

### 修复 — Linux 托盘图标不显示（空白托盘）

**症状**：托盘栏里有一个位置，但**什么都不显示**（不是没有托盘，是图标空白）。

**根因**：补丁把 Linux 的托盘图标指向 `desktopResourcesRoot()/tray.png`，
但**这个文件从来不存在**：

- 上游打包分支读的是 `tray.ico`，而官方 dmg 的 `Resources/` 只有
  `icon.png` / `icon.icns`，没有 `tray.ico`；
- 移植时也从未把任何图标放进 `resources/` 根 —— 实测成品 deb 的
  `resources/` 下只有 `app/`、`runtime/`、`image-worker/` 三个目录，
  连 `icon.png` 都没有（应用图标只装到了 `usr/share/icons/hicolor/`）。

关键在于**失败是静默的**：`nativeImage.createFromPath()` 对不存在的文件
返回**空图**而不是抛错：

```
① createFromPath(不存在)   → isEmpty=true  size={"width":0,"height":0}
   new Tray(空图)           → 成功（但图标不可见）
② createFromPath(32x32 PNG) → isEmpty=false size={"width":32,"height":32}
   new Tray(有效图)         → 成功
```

所以 `new Tray(...)` 不抛错、托盘被创建，只是渲染不出任何东西。

**修复**：
1. `build-packages.sh` 把 `icons/32x32/deepseek-harness.png` 装为
   每个构建树的 `resources/tray.png`（约 2.2 KB）。
2. `patch-main.py` 的托盘路径改为**回退链**：
   `tray.png` → `icon.png` → 开发模式路径，全部用 `existsSync()` 判定，
   找不到才回落到 `tray.png`。即便图标文件意外缺失，也不会再出现
   "创建成功但不可见"的空白托盘。

实测（Electron 真实构造 Tray）：
```
路径: /usr/lib/deepseek-harness/resources/tray.png
isEmpty: false | size: {"width":32,"height":32}
Tray 创建: 成功 | 图像非空: true
```

> 与「无托盘时关窗直接退出」那条修复是配套的：托盘真正可用后，
> 关窗隐藏窗口 + 托盘召回才是完整闭环。

### 修复 — Agent 预设「加载失败」（非个例，四个模式中三个失效）

**症状**：设置 → Agent 预设页，标准模式 / PTC 模式 / 创造模式 三个卡片都带红色
「加载失败」徽章，只有「极简模式」正常。tooltip 显示各自的行在等一个运行时服务：

```
standard:  tool-bash (@deepseek-ai/dsh-tool-bash): waiting for shell
ptc:       workflow-ptc (@deepseek-ai/dsh-workflow-ptc): waiting for ptcRuntime
cordis:    tool-workflow (@deepseek-ai/dsh-tool-workflow): waiting for workflowEngine
```

**根因**：上一轮「裁剪运行时冗余」把 `@deepseek-ai/dsh-sandbox-windows-acl` 当成
「Windows 专用、Linux 不使用」删掉了。但 `dsh-sandbox-local` 在**顶层静态 import** 它：

```js
// dsh-sandbox-local/lib/index.js:9
import { AclWriteGrant, assertTempRootOutsideWorkspace, ... }
  from "@deepseek-ai/dsh-sandbox-windows-acl";
```

ESM 的静态 import 无法按平台条件化，Linux 上同样会被求值。包一缺失：

```
sandbox (@deepseek-ai/dsh-sandbox-local): failed to import:
  Error [ERR_MODULE_NOT_FOUND]: Cannot find package '@deepseek-ai/dsh-sandbox-windows-acl'
bash-sandbox (@deepseek-ai/dsh-bash-sandbox): pending (waiting for service: sandbox)
permission (@deepseek-ai/dsh-permission-presets): pending (waiting for service: shell)
ptc-runtime (@deepseek-ai/dsh-ptc-runtime-node): pending (waiting for service: sandbox)
```

`sandbox` 服务加载失败 → `shell` / `ptcRuntime` / `workflowEngine` 全部缺失 →
预设挂载后审计出 pending 行 → 被判定为 broken。
「极简模式」不含依赖这些服务的插件，因此独善其身 —— 与症状完全吻合。

**对照实验**（同一环境，只切换该包是否存在）：

| | standard | ptc | minimal | cordis |
|---|---|---|---|---|
| 移除该包 | `waiting for shell` | `waiting for shell` | 正常 | `waiting for shell` |
| 装回该包 | 正常 | 正常 | 正常 | 正常 |

**修复**：
1. `trim-app-tree.sh` 不再删除该包，并写明原因。
2. `swap-native-linux.sh` 增加**自动补装**：若该包缺失，按 `dsh-sandbox-local` 的
   版本号从 npm 取回（实测自动装上 `0.2.1-rc.2`，与 app 版本对齐）。
3. `trim-app-tree.sh` 末尾增加**静态 import 完整性自检**：解析所有
   `@deepseek-ai` 包的顶层静态 import，核对目标是否仍可解析，缺失则非零退出。
   自检在本次修复后的树上通过（107 个目标全部可解析），
   故意删掉 `dsh-shell` 时能立即报出缺失及其被谁引用。

代价：该包 72 KB（压缩后几乎不占体积）。

### 新增：`swap-native-linux.sh`（双架构平台替换）

把 darwin 原生包替换为对应的 Linux 包（x64 / arm64）。应用按平台 `require.resolve`，
darwin 包永不加载，但**对应 Linux 包必须存在**，否则 require 失败、Host 启动中止。
脚本同时清理 `*:com.apple.provenance`，并对全部 `.node`/`.so` 做架构核验（不符即非零退出）。

### 新增：`docs/AGENT_PROMPT.md`

交给新 Agent 的完整构建 + 验证提示词，覆盖前置依赖版本表、补丁顺序与原因、
压缩要求、兼容性声明、已知坑、验证清单与汇报格式。

---

## [2.0.0] — 2026-10-01 — 适配 `0.2.0-rc.2`

上游从 `0.1.7-rc.1` 升级到 **0.2.0-rc.2**。本次以官方 **macOS arm64** dmg 为唯一载荷来源
（用户已删除先前的 Windows 安装包），重新完成整套 Linux 移植，产出 x86_64 与 aarch64
各 5 种格式，共 10 个产物。

> 上一版（1.0.0，基于 0.1.7-rc.1）的构建产物与下载缓存已被用户全部删除，
> 本次为完整重建：Electron、Node、Python、全部原生模块、打包工具，以及此前的
> 补丁与 image-worker 方案，均按新版本重新实现并重新验证。

### 新增

- **产物 10 个**（体积为 MiB，1 MiB = 1048576 B）：

  | 格式 | x86_64 | aarch64 |
  |---|---|---|
  | AppImage | 291 | 282 |
  | `bundled.deb` | 255 | 238 |
  | `system.deb` | **167** | **157** |
  | `pkg.tar.zst` / `.gz` | **181** | **172** |
  | `.rpm` | 255 | 239 |

- **支持 0.2.0 新增的 `runtime/cli`**（官方新增的 CLI 安装功能）：
  其 macOS 启动器引用了 `../MacOS/DeepSeek Harness` 与 `resources/app.asar/...`，
  已改写为 Linux 版本，可自动定位发行版 electron 或内置二进制，
  再以 `ELECTRON_RUN_AS_NODE` 运行 `dsh-desktop-host/lib/cli.js`。

### 修复 — Linux 图片附件崩溃（Sharp / libvips 段错误）

与 0.1.7 同源问题，方案不变（进程隔离），按新版重新实现：

```
resources/
├── app/dsh/node_modules/sharp/     替身包：只转发调用，不含原生库
└── image-worker/
    ├── client.cjs                  Sharp API 兼容层（记录链式调用 → 转发）
    ├── worker.cjs                  在独立 Node 进程中重放并执行 libvips 调用
    └── worker-modules/node_modules/ 私有依赖闭包（约 20 MB / 120 文件）
```

- worker 跑在载荷自带的 standalone Node 上，不含 Chromium/GTK 符号空间；
- 私有依赖闭包置于 asar 之外（standalone Node 无 asar 支持）；
- 子进程环境清理为 `PATH`/`HOME`/`LANG`/`TMPDIR`；
- worker 崩溃只影响当次操作，客户端自动重启，连续 3 次失败后熔断。

实测：`/proc/self/maps` 全程无 libvips；三条 attachment 路径与 jpeg / png(alpha) /
webp / gif 四种类型全部通过；坏数据抛错而非崩溃。

### 修复 — Linux 托盘

四个独立问题（与上一版同类，按新版重新定位）：

| 问题 | 修复 |
|---|---|
| Electron 44.0.0 的 Linux 托盘回归 | 内置 Electron 升级至 44.4.5 |
| 托盘仅 win32 时创建 | 放行 Linux |
| 图标为 Windows `.ico` | 改用 PNG `tray.png`（32×32） |
| 无托盘时关窗隐藏 → 失联 | 无托盘时直接退出 |

实测：真实 Electron 主进程构造 `Tray` 成功。

### 修复 — Linux 原生标题栏

上游仅给 win32（`titleBarStyle:"hidden"` + `titleBarOverlay`）与 darwin（`hiddenInset`）
配置了自绘标题栏，Linux 分支为空，导致原生标题栏与应用头双层叠加。
因渲染层无拖拽区、preload 无窗口控制 API，裸 `hidden` 会得到无法拖动/关闭的窗口，
故同样走 `titleBarOverlay`（GTK 绘制系统按钮、标题区可拖动），主窗口 40px、欢迎窗口 42px。

### 新增 — macOS 风格窗口装饰（左置交通灯 + 侧栏毛玻璃）

上游只为 win32 与 darwin 配置窗口装饰，Linux 分支为空；本次让 Linux 与 macOS 视觉对齐：

- **三大金刚键强制左置**：改用应用自身的「自绘标题栏」模式
  （`html[data-windows-titlebar]`，原本仅 Windows 启用）获得 48px 顶部预留带、
  自动拖拽区与页面内边距，再按 macOS 常量 `trafficLightPosition {x:16, y:18}`
  在左上角绘制红黄绿交通灯；点击经新增 IPC（`dsh-desktop:linux-window-control`）
  执行最小化 / 最大化切换 / 关闭。移除上一版把按钮放到右上角的 `titleBarOverlay`。
- **侧栏毛玻璃**：复刻应用自身 `[data-platform=darwin]` 的材质配方 ——
  `color-mix(in srgb, var(--dsw-specific-sidebar-fill) 50%, transparent)` 叠竖向渐变，
  再补 `backdrop-filter: blur(40px) saturate(150%)`；同时清掉 `body` 与侧栏内层
  `._3WPZCG_root` 的不透明底（后者正是先前"看不到透明"的原因）。
- **不改 `data-platform`**：该属性同时决定快捷键 `primary` → Meta(⌘) 还是 Control，
  伪造 darwin 会破坏 Linux 快捷键语义，故只复刻材质数值。
- **窗口层**：主窗口与欢迎窗改为 `titleBarStyle:"hidden"` + `transparent:true`
  （欢迎窗额外 `frame:false`），使半透明真正透出桌面。
- **Wayland 兜底**：niri 等合成器不实现 `isMaximized()`，最大化切换改为
  「已铺满工作区即视为最大化」，避免点了没反应。

验证：侧栏像素实测 `srgba(28,28,28,0.5)`（真 50% 透明）、内容区 `alpha=1`；
拖拽带 48px 且 `app-region:drag`；交通灯 (16,18) 三色正确。

### 修复 — deb 的 control 文件存在空行，导致 dpkg/apt 拒绝安装

**（社区反馈：[issue #1](https://github.com/macOS-Terminal/deepseek-harness-desktop-linux/issues/1)）**

现象：`dpkg -i` / `apt install ./*.deb` 报控制文件格式错误，无法安装。

根因在 `build-packages.sh` 生成 `DEBIAN/control` 的那段 heredoc：

```sh
Depends: $deps
${rec:+Recommends: $rec}      # ← bundled 变体下 rec 为空，这一行展开成空行
Homepage: https://harness.deepseek.com
```

`${rec:+...}` 在 `rec` 未设置时展开为**空字符串**，但模板里该行本身还在，
于是输出一个真正的空行。而 Debian 控制文件的语法中，**空行是段落分隔符** ——
dpkg 会把后面的 `Homepage:` / `Description:` 当成「第二个包」的起始，
而该段缺少必需的 `Package:` / `Version:`，解析随即失败。

这一点已用严格的分段解析器复现并验证：

| 版本 | 解析出的段落数 | 结果 |
|---|---|---|
| 修复前 | **2**（Homepage 起被当作新包） | ✗ 非法 |
| 修复后 · bundled | 1 | ✓ 合法 |
| 修复后 · system | 1 | ✓ 合法 |

修复：把可选字段先拼成变量，为空时**整行不输出**（而不是留空行），
同时保留 `Recommends` 行尾换行，避免与下一字段粘连：

```sh
local recommends_line=""
if [ -n "$rec" ]; then
  recommends_line="Recommends: $rec
"
fi
...
${recommends_line}Homepage: https://harness.deepseek.com
```

> 注意：`system` 变体因为有 `Recommends` 字段，原本不会触发该问题；
> 只有 **`bundled` 变体**（`rec` 为空）会产生空行 —— 这也解释了为何只有部分用户遇到。

### 修复 — 采纳社区 PR #2 的三项修正，并为 KDE 增加不透明回退

（对应 [PR #2](https://github.com/macOS-Terminal/deepseek-harness-desktop-linux/pull/2) 提出的问题）

**1. `[class*="_fade"]` 选择器过宽，误伤进程步骤的淡出**

应用的列表淡出类不止一个：

| 类名 | 来源 | 绘制方式 |
|---|---|---|
| `_7514NG_fade` | workspace（侧栏列表） | `background` 渐变 |
| `TXqvFW_fadeTop/Bottom`、`JXrxFq_fadeTop/Bottom` | chat（进程步骤） | **仅** `mask-image` |

原规则同时命中这 5 个类，给只该用遮罩的元素强加了背景渐变。

修复：限定到侧栏 —— `html[data-dsh-mac-chrome] [class*="_sidebarCol"] [class*="_fade"]`。
已确认 `_7514NG_fade` 位于侧栏内（layout 的 `sidebarCol` 以 `children: sidebar` 渲染
`renderSlot("sidebar")`，正是 workspace 注册的插槽），因此限定后仍能命中目标。

实测（Chromium 内加载真实注入的 CSS）：

| 元素 | 修复前 | 修复后 |
|---|---|---|
| 侧栏 fade | 渐变 | `linear-gradient(rgba(0,0,0,0), color(srgb …))` ✓ 修复保留 |
| 进程步骤 fade | 被加上 `linear-gradient(…, rgb(200,30,30))` | **`none`** ✓ 不再误伤 |

**2. 欢迎页样式被 CSP 丢弃**

欢迎页的 CSP 为 `style-src 'self'`，不含 `'unsafe-inline'`。实测该策略下
`<style>` 节点**能插入但规则不生效**：

```
PROBE_BEFORE_INSERT {"styleTags":1,"inlineApplied":"rgba(0, 0, 0, 0)"}   ← 节点在，样式没生效
PROBE_AFTER_INSERTCSS bg=rgb(1, 2, 3)                                    ← insertCSS 有效
```

修复：样式改由 `webContents.insertCSS()` 注入（经 `chrome-style` IPC 送达），
不受页面 `style-src` 约束；`preload` 侧不再创建 `<style>` 节点。

**3. 侧栏折叠按钮存在废弃规则与声明顺序缺陷**

- `preload-welcome.cjs` 残留 3 条旧的 `left: 88px` 规则（已被 128px 规则以更高
  特异性覆盖，属死代码；已删除以免误导维护）；
- 更严重的是 `observedSidebar` / `sidebarObserver` 声明位于 `apply()` **首次调用之后**，
  `const`/`let` 的暂时性死区导致首次 `apply()` 抛 `ReferenceError`，
  **整块 chrome 注入失效**（交通灯与 vibrancy 层都不创建）。实测捕获到：

  ```
  CONSOLE Uncaught ReferenceError: sidebarObserver is not defined
  STATE {"bodyKids":["root"],"hasLights":false,"hasVib":false}
  ```

  修复：把两个声明前置到 `apply` 定义之前。修复后：

  ```
  IPC_CALLS [{"action":"chrome-style","cssLen":7521}]
  ATTRS {"mac":true,"titlebar":true,"lights":true,"vib":true}
  ```

**4. KDE 会话下侧栏改为不透明（设计取舍）**

PR 主张默认不透明、显式开启才透明。本移植保留**透明为默认**（符合 macOS 观感），
仅在检测到 KDE 会话时回退为不透明 —— KDE 的 X11 合成对半透明窗口支持较差、
Wayland 下模糊按窗口生效，半透明侧栏易显得发灰或不可读。

检测在 preload 内完成（已实测 sandbox preload 可读 `process.env`，
`XDG_CURRENT_DESKTOP` 等 91 个变量可见），命中 `kde` / `plasma` 或 `KDE_FULL_SESSION`
时设置 `data-dsh-opaque-sidebar`，对应 CSS 把侧栏还原为 `--dsw-specific-sidebar-fill`
并隐藏 vibrancy 层。

实测（Chromium 内验证规则匹配）：
```
KDECHECK {"kdeRuleCount":4,"sidebarMatchedUnderKde":true,
          "sample":"html[data-dsh-mac-chrome][data-dsh-opaque-sidebar] [class*=\"_sidebarCol\"] { background: var(--ds…"}
```

> 说明：PR 另有「最大化即全屏」的回退（删除 `syncTilingFullscreen`）和整套
> 自动构建工具链，本次**未采纳** —— 前者在 niri 等平铺合成器上会重现
> 「全屏不隐藏交通灯」（本机实测 niri 全屏后 `isFullScreen()=false`），
> 后者属于新增能力而非缺陷修复，留待单独评估。

### 修复 — 折叠侧栏时新建按钮与交通灯重叠（用户实测反馈）

折叠侧栏后，应用的导轨按钮位置是**写死**的：

```css
[data-windows-titlebar] ._3WPZCG_collapsed ._3WPZCG_newSession {
  position: fixed; left: 48px;
}
```

这是为 Windows 设计的 —— Windows 的窗口按钮在**右侧**，左侧 12px 起是空的，
所以从 48px 开始排「新建」「展开」两个圆钮正合适。
但本移植把交通灯放在左侧 16–68px，于是折叠态的新建按钮（48px）正好压在灯上；
全屏时灯会隐藏，所以那个状态下看不出问题 —— 这正是「窗口模式重叠、全屏正常」的原因。

修复：**仅在窗口模式**把折叠态两个导轨按钮右移（新建 `88px`、展开 `128px`），
避开 16–68px 的灯区；**全屏时交通灯已隐藏，不需要让位**，因此保留应用原本的
leading-edge 位置（新建 `48px`、展开 `12px`），维持原生观感。
展开态的侧栏 toggle 同样只在窗口模式贴右缘（`--dsh-linux-toggle-left`），全屏回 `12px`。

实测（真实矩形相交判定）：

| 状态 | 交通灯 | 新建按钮 | 展开按钮 | 矩形相交 |
|---|---|---|---|---|
| 展开·窗口 | 16–68 | 12,102（整行） | 240 | 否 |
| 折叠·窗口 | 16–68 | **88** | **128** | **否** |
| 折叠·全屏 | 隐藏 | **48** | **12** | 否 |
| 展开·全屏 | 隐藏 | 整行 | **12** | 否 |

同时把失焦态的交通灯从「变灰」改为「降饱和 + 压暗」（`saturate(.55) brightness(.72)`），
与 macOS 行为一致 —— 后者窗口失焦时灯仍保留色相，只是变暗。

### 修复 — 真全屏不生效 / 侧栏底部暗条 / 登录页无文字（用户实测反馈）

**1. 真全屏时交通灯不隐藏、按钮重叠**

两层原因，缺一不可：

- 主进程把 Linux 排除在全屏事件之外：`if (process.platform === "darwin" || process.platform === "win32")`
  → 从未注册 `enter-full-screen` / `maximize` 监听，`data-fullscreen` 永不置位；
- preload 的监听同样早退：`syncWindowFullscreen()` 里的
  `if (process.platform !== "darwin" && process.platform !== "win32") return;`
  → 即使主进程发了事件，渲染层也收不到。

此外，**平铺合成器（niri / Hyprland / sway）根本不向 Electron 报告全屏**：
实测窗口铺满 2560×1440 时 `isFullScreen()` 与 `isMaximized()` 均为 false。
因此在渲染层补了一个视口自检：视口覆盖屏幕可用区域即视为全屏，并与主进程状态取并集，
`resize` 时重新计算。

实测：窗口态 `data-fullscreen=false`、交通灯显示、折叠键 240px；
铺满屏幕后 `true`、交通灯 `display:none`、折叠键 12px；还原后全部复原，全程无重叠。

**2. 侧栏底部出现不透明暗条**

应用自身有一个列表滚动淡出层：

```css
._7514NG_fade { background: linear-gradient(to bottom, transparent, var(--dsw-specific-sidebar-fill)); }
```

它渐变到 `--dsw-specific-sidebar-fill`（不透明的 `rgb(27,27,28)`）。侧栏改为半透明后，
这个终点色不再匹配，于是底部露出一条实心暗带。修法不是在 fade 上打补丁，
而是让 `--dsh-linux-sidebar-tint` 承载半透明值并让 fade 使用它，
这样任何引用该变量的组件都会自动跟随。

**3. 登录页文字全部消失**

`preload-welcome.cjs` 中 `const VIBRANCY_ID` 被重复声明（`SyntaxError`），
导致 preload 加载失败、页面拿不到 locale 数据，界面只剩空壳。
已在两个 preload、两棵架构树中各去掉重复声明。

### 修复 — 全屏与清晰度（用户实测反馈）

三个问题，均已修复：

**1. 侧栏文字/图标发灰、清晰度不足**

初版把 `backdrop-filter` 加在侧栏元素上，使整棵侧栏子树参与模糊面合成，
文字被混合到模糊层里，边缘发虚、对比度下降。

修复：模糊层独立为 `#dsh-mac-vibrancy` 后，进一步把它移到 `#root` **之前**并设
`z-index:-1`，让它真正位于整个 UI 之下；侧栏自身 `background:0 0` 且不再带
`backdrop-filter`，文字重新落在独立合成层上。

**2. 内容区左上角圆角造成空白缺口**

应用为 Windows 无边框窗口加了 `[data-windows-titlebar] ._centerCol{border-radius:16px 0 0 0}`。
我们复用该模式后，窗口铺满屏幕时这个圆角的外侧就是露出的空白（KDE Plasma 同样可见）。

修复：`html[data-dsh-mac-chrome] [class*="_centerCol"]{border-radius:0}` —— 该圆角在
无窗口装饰、铺满屏幕的场景下没有意义。

**3. 全屏布局未对齐 macOS**

应用自身已有 macOS 全屏规则（`[data-platform=darwin][data-fullscreen]`），
但我们的 `data-windows-titlebar` 模式没有对应处理。

修复：按 macOS 行为补两条 —— 全屏时**隐藏红黄绿交通灯**，折叠键回到左侧
（`left:12px`），与应用的 darwin 全屏规则一致；退出全屏自动恢复。

实测：`vibZ=-1` 且位于 `#root` 之前；`_centerCol` 圆角 `0px`；
模拟全屏后交通灯 `display:none`、折叠键 `left=12`，退出后恢复 `flex` / `240`。

### 修复 — 毛玻璃引入的两个回归（用户实测发现）

初版把 `backdrop-filter` 直接加在侧栏元素上，触发了 `backdrop-filter` 的两个规范行为，
造成两个可复现的故障，均已修复：

| 现象 | 根因 | 修复 |
|---|---|---|
| 侧栏右缘出现一条缺口（截图里"中间缺一块"） | `backdrop-filter` 使其元素成为新的 backdrop root，配合 `_frame` 的 `overflow:hidden` 导致该区域合成被裁切 | 模糊不再放在侧栏上 |
| **侧栏折叠后无法再展开**（按钮消失） | `backdrop-filter` 会让元素成为 `position:fixed` 后代的**包含块**并按自身 `overflow` 裁切。应用的折叠按钮本是 `position:fixed`，被改为相对侧栏定位；侧栏宽度收到 0 时按钮一起被裁掉 | 见下 |

修复方式：把 `backdrop-filter`（连同半透明配色）**移到一个独立的背景层**
`#dsh-mac-vibrancy`（`position:fixed; inset:0 auto 0 0; width:var(--dsh-linux-sidebar-width);
pointer-events:none`），侧栏本身只保留 `background:0 0`。这样：

- 模糊与色调的视觉效果保持不变（仍是应用自身的 darwin 配方）；
- 不再有元素因 `backdrop-filter` 成为包含块，折叠按钮恢复视口级 fixed 定位；
- 背景层 `pointer-events:none`，不拦截任何点击。

同时让折叠态按钮停在 `left:88px`（避让左上交通灯；应用原本在 Windows 上给它的是
`left:12px`，那会与交通灯重叠），展开态仍贴侧栏右缘。

实测（CDP 逐点命中 + 尺寸断言）：

| 状态 | 侧栏宽 | 折叠按钮 | 可点击（命中测试） | 模糊层 |
|---|---|---|---|---|
| 展开 | 280px | (240, 10) | ✓ | 280px / `blur(40px) saturate(1.5)` |
| 折叠 | 0 | **(88, 10) 可见** | ✓ | 保持 |
| 再次展开 | **280px** | (240, 10) | ✓ | 保持 |

按钮的视口 y 坐标由 58 恢复为 10，证明包含块效应已消除；侧栏右缘逐点命中连续，缺口消失。

### 修复 — 平台与系统 Electron 兼容

- 平台白名单加入 `linux`；`x-client-platform` 上报 `desktop-linux`。
- 原生模块全部替换为 linux 预编译产物（sharp / koffi / sherpa-onnx / ripgrep /
  node-addon-require-builtin / node-addon-system(landlock) / node-pty / reflink），两架构各一套。
- Office 引擎改用 `@deepseek-ai/libreoffice-kit-wasm@0.1.0`（Linux 走 WASM 回退）。
- `runtime.json` 的 `platform`/`arch` 修正为 `linux` / `x64|arm64`。
- `DSH_DESKTOP_RESOURCES_DIR` 覆盖 resources 根；`DSH_DESKTOP_FORCE_PACKAGED=1`
  修正系统 Electron 下 `app.isPackaged` 为 false 的误判（共 12 处判定改用 helper）。
- **V8 指纹门禁**：`node-addon-require-builtin` 只接受 Electron 43.0.0 / 44.0.0 /
  45.0.0-alpha.6 的精确 V8 指纹，44.4.5 会被拒并导致 Host 启动失败
  （`unsupported Electron runtime fingerprint`）。已对其匹配函数做二进制放宽：
  x64 `0x17cdd`（`mov eax,1; ret`）、arm64 `0x1df14`（`mov w0,#1; ret`）。
  三个 profile 的 ABI 字段为编译期常量、仅版本标签不同，放宽安全，无需降级 Electron。

### 打包与元数据

- 桌面项 `Name=DeepSeek Harness Desktop`（含中文名）、`Exec=deepseek-harness`、
  16→512 hicolor 图标、`StartupWMClass`。
- Arch 包名 `deepseek-harness-desktop`（避免顶掉 archlinuxcn 的 npm 版
  `deepseek-harness`；两者零路径冲突，可共存）。
- 移除 `app-update.yml`（官方无 Linux 更新源）。
- `chrome-sandbox` setuid 由 deb `postinst` / rpm `%attr(4755)` / pacman `.INSTALL` 设置；
  rpm 用 `%defattr(-,root,root,-)` 保留归一化权限；归档属主统一 `root:root`；
  禁止 rpmbuild strip 厂商预编译二进制。
- **本次主机环境为 NTFS（fuseblk），chmod 无效且一切文件显示为 0777**，
  因此改为在 tmpfs 上暂存并按文件内容（ELF / `#!` / `.so` / `.node`）恢复权限后再打包。

### 验证

| 项目 | 结果 |
|---|---|
| x64 五种格式解包实测启动 | ✅ 5/5 |
| Sharp 隔离（maps 无 libvips + 路径与类型覆盖） | ✅ |
| 托盘（真实 Electron 主进程） | ✅ |
| ARM64 node / python / sharp（qemu，取自成品 deb） | ✅ |
| 架构审计（两树互无错位残留） | ✅ 0 处 |
| 交通灯左置 + 侧栏透明（像素级验证 alpha=0.5） | ✅ |
| 折叠按钮可见可点、折叠后可再次展开侧栏 | ✅ |
| 侧栏右缘无缺口（逐点命中连续） | ✅ |
| 文字清晰度（模糊层移到 #root 之前，侧栏不再带 filter） | ✅ |
| 内容区圆角归零、全屏隐藏交通灯 + 折叠键靠左 | ✅ |
| 真全屏（平铺合成器）检测：铺满屏幕即隐藏交通灯 | ✅ |
| 侧栏底部淡出条跟随半透明底色、无实心暗带 | ✅ |
| 折叠态导轨按钮避开交通灯（新建 88px / 展开 128px） | ✅ |
| deb control 文件无空行（分段解析段落数=1） | ✅ |
| fade 规则不误伤进程步骤（侧栏 fade 保留、chat fade 背景为 none） | ✅ |
| 欢迎页样式经 insertCSS 生效（CSP style-src 'self' 下） | ✅ |
| KDE 会话回退不透明侧栏（规则匹配验证） | ✅ |
| 标题栏补丁存在于两架构包内 | ✅ 10/10 |
| ARM64 node / python / sharp（qemu，取自成品 deb） | ✅ |
| `sha256sum -c`（10 个包） | ✅ 10/10 |

### 已知问题（非移植引入）

- `dsh-connect-workbuddy@1.4.0` 字段名不匹配（读 `info.multimodal`，
  而接口返回 `supportsImages`），导致 16/16 模型被算出 `inputModalities=["text"]`，
  发图报 `session/agent-busy`（真因被包装）。macOS/Windows 同理。
  规避：在设置中开启模型的图像开关。

---

## [1.0.0] — 2026-09-26 — 适配 `0.1.7-rc.1`

首个完整 Linux 移植版本（基于 Windows x64 安装包载荷），
覆盖 x86_64 与 aarch64 各 5 种格式，并首次实现：

- Sharp/libvips **进程隔离**方案（方案 A），解决 Linux 图片附件段错误；
- Linux 托盘修复（Electron 44.0.0 → 44.4.5、win32 门禁放行、PNG 图标、无托盘退出兜底）；
- 系统 Electron 兼容（`DSH_DESKTOP_RESOURCES_DIR`、`DSH_DESKTOP_FORCE_PACKAGED`、
  V8 指纹放宽）；
- 体积优化：Python 载荷 421 → 231 MB、Node 载荷 204 → 104 MB，压缩改用 xz / zstd。

> 该版产物与缓存后续被用户删除，其补丁与方案已在 2.0.0 中按新版重新实现。
