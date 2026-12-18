# DSH Linux 升级流程

在仓库根目录运行：`./upgrade-dsh.sh`。

## 为什么需要专门流程

官方只发 macOS 版（`.dmg`），Linux 版是把 dmg 里的**应用载荷**重新打包，
再用补丁补齐上游空着的 Linux 分支。所以「升级」= 重打包 + 重打补丁 + 重放越层改动，
五件事漏一件都会静默出问题：

| 漏掉的环节 | 症状 |
|---|---|
| 展开 `app.asar` 为目录 | `Cannot find module '.../app.asar/dsh/node_modules/...'` |
| 替换 darwin → linux 原生包 | require 失败，Host 起不来 |
| `patch-main` | 启动即 `desktop policy: unsupported platform`；托盘少「重启」项（标记 `dsh-tray-restart`，5b 会抓） |
| `patch-fingerprint` | `unsupported Electron runtime fingerprint` |
| 补 `dsh-sandbox-windows-acl` | Agent 预设标准/PTC/创造三模式显示「加载失败」 |
| `install-image-worker` | 贴图片时整个桌面端 SIGSEGV；或图片一多偶发 `Unsupported or malformed image data.`（旧句柄缓存） |
| `install-netlink-guard --launcher` | 自动升级树虽能启动，却未加载 netlink 退避守卫；只给含空格的 `LD_PRELOAD` 路径加引号仍会被动态加载器拆开 |
| `resources/tray.png` | 托盘空白 |
| 重放 O3/O4/O7 | 模型脚手架裸奔；`run_code` 报 `tools.x is not a function`；托盘没有「重启」 |
| `refresh-desktop-entry` | 任务栏/跳转列表里应用自称升级前的旧版本号（看起来像没升级成功） |

## 用法

```bash
git clone https://github.com/byqianye/dsh-desktop-linux-port.git
cd dsh-desktop-linux-port
git remote add upstream https://github.com/macOS-Terminal/deepseek-harness-desktop-linux.git
git fetch upstream
./upgrade-dsh.sh              # 升级到官方当前 dmg 的版本
./upgrade-dsh.sh --check      # 只查有没有新版（exit 2 = 已最新）
./upgrade-dsh.sh --keep       # 构建但不切 current
./upgrade-dsh.sh --dmg <path> # 用指定 dmg
./upgrade-dsh.sh --rebuild    # 版本相同时仍重建
./upgrade-dsh.sh --rebuild --build-only # 只构建并校验；不启动、不安装、不刷新桌面项
```

脚本做八步：取 dmg → 核对原生模块版本 → 展开载荷 → 平台适配 → 打补丁 →
重放 O3/O4 → 隔离冒烟（独立 HOME/DSH_HOME/userData、带 cookie 跟随重定向的 HTTP 200；图片链路已在 5c 验证）→ 安装并切 current。

`--build-only` 在生命周期、诊断、语法和资源清单校验后退出，不执行启动验证。启动验证通常另行运行 `python3 scripts/smoke-tree.py <产物目录> --work work`，但必须先确认没有未解决的补丁锚点。**构建与清单通过不等于本机覆盖已通过验证**：

### 0.3.0-rc.4 本轮状态（截至 2026-12-18）

官方 DMG 为 287,456,312 字节，SHA-256 `64d420cec68f609e176d02242b251bd97d887fa3244a12e7311c06ca52c11e95`；载荷 Electron 44.11.5、Node 24.22.3、Python 3.12.14、pnpm 11.28.5。修复后全仓 Python 回归 115 项通过；完整升级构建 34,637 项 Linux 资源清单并复核通过，原生架构核验、image-worker 回归、O3/O4 重放及隔离 HTTP 200 冒烟通过。

守卫专项实际编译并从含空格安装路径加载 `.so`，检查父/Node-mode 子进程 `/proc/self/maps`、preload 继承、双安装 alias 隔离、并发启动和错误失败关闭。安装 launcher 保留原 Electron ELF 为 `deepseek-harness.bin`，同名标准入口注入守卫后 `exec`；因此要从标准 `deepseek-harness` 入口启动，不能直接执行 `.bin`。它在当前用户且模式为 0700 的 `XDG_RUNTIME_DIR` 建无空格 alias，保留到桌面会话结束以供后代加载。

产物已安装到 `~/Applications/DSH Desktop/0.3.0-rc.4-official`；安装副本资源清单再次通过，`current` 已原子切换，`0.3.0-rc.3-official` 保留作回滚点。安装后隔离启动 HTTP 200（50,365 字节）；真实安装 Electron Node-mode 父子进程均实测加载守卫。`--check` 返回 2（无更新）。

override 校验仍报告升级前已有 O1/O2 缺失和 O6 漂移；O3/O4/O5/O7 及 file:// 检查通过。此次没有改私有 override 文件。未生成 AppImage/deb/rpm/Arch 包，未进行人工 GUI、真实账号、模型请求、真实用户 profile/插件流程或长时间稳定性验收。

#### 0.3.0-rc.3 历史状态（截至 2026-12-16）

使用官方滚动地址 `https://download.deepseek.com/desktop/dsh-latest-macos-arm64.dmg`。响应文件名为 `deepseek-harness-0.3.0-rc.3-mac-arm64.dmg`，大小 287,408,636 字节，SHA-256 `f857a6553134b2a7936044b5283e80099a8640bc3c201f061efaa09c5353eda5`。载荷元数据为 Electron 44.11.5、Node 24.22.3、Python 3.12.14、pnpm 11.28.5。

执行 `bash ./upgrade-dsh.sh --dmg ./others/dsh-latest-macos-arm64.dmg` 成功：Linux x86_64 资源清单 34,636 项生成与复核通过；Linux 原生包架构核验通过；O3 `hide-model-scaffold-tags` 按 rc.3 结构适配重放，O4 补丁和 O7 托盘重启标记通过；图片隔离回归（含 24 个不同源并发）通过。`python3 -m unittest discover -s tests -p 'test_*.py' -v` 为 94 项通过。

产物已安装到 `~/Applications/DSH Desktop/0.3.0-rc.3-official`（约 1.4 GiB），安装副本再次通过 34,636 项资源清单检查；`current` 已原子切换至新目录，旧 `0.3.0-rc.1-official` 目录保留。安装后隔离启动冒烟返回 HTTP 200（50,365 字节）。构建脚本输出的回滚目标为 `0.3.0-rc.1-official`。

本轮没有进行桌面 GUI、真实账号、模型请求或用户插件人工验收；启动新 GUI 后仍需做人工复验。冒烟仅使用独立 HOME/DSH_HOME/userData，不读取本机配置或用户插件。

#### 0.3.0-rc.1 历史验证（截至 2026-12-14）

此前的 rc.1 build-only 记录为 34,596 项资源清单、O3/O4 覆盖重放和构建树隔离 HTTP 200；当时尚未安装或切换 `current`。该历史状态不代表当前安装版本。

若 O3/O4 锚点漂移，`--build-only` 仍可生成供检查的构建树，但普通升级与 `--keep` 都会在启动冒烟、复制或切换前失败关闭；`--keep` 不是跳过安装复制的选项。不要忽略告警或强行应用旧覆盖；保留现有安装与 profile 数据不变。

冒烟仅使用内置默认 profile，不加载用户插件或本机私有 roster 脚本。它检查 HTTP 页面就绪；四模式菜单与账号/插件业务流程需要分别验证。失败会停止安装并保存脱敏日志。

同版本目标已存在时，使用新的 `*-official.rebuild-*` 目录；旧安装保留原路径。复制完成后再次校验清单，再原子切换 `current`。当前进程继续使用旧目录，下次启动生效。回滚时按脚本输出将 `current` 原子指回原目标。

> 图片链路回归（5c/8）会跑 `image-worker-src/verify-image-worker.cjs`：四种格式、
> 24 个不同源并发、坏数据、Electron 进程无 libvips、facade 版本
> `dsh-image-worker/2`。这项失败通常意味着 `install-image-worker.sh` 没装好，
> 或 worker 闭包被重复安装成了 facade。

**遇到 `✗ 有未命中的补丁项` 会直接停**：这几乎总是上游重构了锚点，
需要改 `patches/*.py` 的锚点。改法见下节「锚点漂移」。

## 版本与输入复用规则

- 不带 `--dmg` 的 `--check` 只读取官方 HEAD 元数据：无论有无缓存都不下载或调用 7z；HTTP/网络失败或缺少文件名版号时退出 1，不能用旧缓存推断“已是最新”。Git 工具链检查仍可能 fetch remote。显式 `--check --dmg <path>` 会解包该本地文件，只比较本地载荷，不证明远端最新。
- 实际升级只有缓存长度和归档目录版本都与官方元数据一致时才复用 DMG；同长度异版本必须重取。离线时可使用已有缓存，但会明确提示未确认远端；不要将缓存构建记作最新发行验证。
- 版本号自动取自 dmg 内目录名，再写进 `runtime.json` 的 `desktopVersion`。
- 入口从 DMG 的 `runtime.json` 与 Electron `Info.plist` 读取版本，要求目录版本一致；`runtime-inputs.py verify-cache` 逐项校验 Electron archive、Node archive、9 个 Linux 原生包的名称及版本范围，并确认 `node-pty` 含目标架构预构建文件。缺失、版本不符或载荷结构不符会停止，不以缓存文件数量代替校验。
- `prepare-runtime` 要求现有 Linux runtime 的 Python 与 pnpm 版本和 DMG 声明一致；Node 从已验证的 Linux archive 更新，pypdf 从 DMG 官方 runtime 复制。对应输入缺失或不一致会失败关闭。
- 历史记录：0.2.1-rc.5 → 0.2.2-rc.1 时，Electron 44.7.0、Node 24.21.0、Python 3.12.14 及列出的原生包版本未变，因此当时可以复用 `dl/` 缓存。不要把该历史版本表当作当前 DMG 的预期版本。
- 升级树会编译 netlink 守卫并安装 `deepseek-harness` 包装入口；必须从标准入口启动，不能直接执行保留的 `deepseek-harness.bin`。入口依赖用户拥有、非符号链接且权限为 0700 的 `XDG_RUNTIME_DIR` 创建不含空格的 `LD_PRELOAD` alias；每次桌面会话保留 alias 供后续 Host/image-worker 子进程继承，登录会话结束后由 runtime 清理。
- 真要重取原生包时按 `docs/AGENT_PROMPT_REBUILD.md` §3.3 与当前载荷 manifests 核对包名和版本；不要复用历史固定版本表。

## 锚点漂移怎么修

补丁是「精确字符串替换」，上游改了那行代码就命中不了。`patch-main.py` 的写法是
硬匹配 + 计数校验（`sub(old, new, label)`），所以失配会明确报出来，不会静默打歪。

托盘重启项（第 9 项）的锚点就是 `DesktopTray.relabel()` 的菜单模板与构造实参，两处
各要求「恰好命中 1 次」。上游若重排托盘菜单或给 `DesktopTray` 换签名，需要重新定位这两处；
补丁会打印 `✗ 未应用：托盘重启项 托盘锚点命中 N 处菜单 / M 处构造参数`，而不是默默少一项。
已装好的树只需重打这一项：

```bash
python3 patches/patch-main.py <DSH>/resources/app/lib/main.js --tray-restart-only
```

0.2.2-rc.1 的实际漂移只有一处：

```
✗ 未应用：PlatformView 平台参数透传 (found 0, expected 1)
```

原因：上游给 `PlatformView` 构造函数加了第 4 个参数，三元表达式后面从 `);`
变成了 `, (owner) =>`。修法是把锚点缩短到三元本身（它在整个 bundle 里唯一）：

```python
'process.platform === "win32" ? "win32" : "darwin"'
```

**原则**：锚点只取「语义上必须存在」的最短片段，不要连带后面的标点或参数。

## 插件 peer 约束

`dsh-app-boot` 加载插件时用 `semver.satisfies(range, runtimeVersion,
{ includePrerelease: true })` 判定。注意是 `includePrerelease: true` ——
用 npm 默认语义判断会得出相反结论。

0.2.2-rc.1 的实测结果：15 个插件里只有 `@deepseek-harness-tui/dsh-tui@0.18.0`
被挡（36 个 peer 全部精确锁到 0.2.1-rc.5），升到 **0.19.0** 即可。

**盘查方法**：

```bash
DSH_PROFILE="${DSH_PROFILE:-$HOME/.dsh/profiles/desktop}" && cd "$DSH_PROFILE" && node -e '
const semver=require("semver"),fs=require("fs"),path=require("path");
const b=JSON.parse(fs.readFileSync("package.json","utf8"));
const RT=process.argv[1], OPT={includePrerelease:true};
for(const p of b.dsh.profile.bundles){
  const f=path.join("node_modules",p,"package.json"); if(!fs.existsSync(f))continue;
  const d=JSON.parse(fs.readFileSync(f,"utf8"));
  const peer=(d.peerDependencies||{}), eng=(d.engines||{}).dsh;
  let bad=[];
  if(eng!==undefined){ if(!semver.satisfies(RT,eng,OPT)) bad.push("engines.dsh "+eng); }
  else for(const [n,r] of Object.entries(peer)){
    if(n!=="@deepseek-ai/dsh"&&!n.startsWith("@deepseek-ai/dsh-"))continue;
    if(!semver.satisfies(RT,r,OPT)) bad.push(n);
  }
  if(bad.length) console.log("✗",p,d.version,bad.length+" peers");
}' 0.2.2-rc.1
```

## 破坏性变更记录

### 0.2.2-rc.1

- `@deepseek-ai/dsh-tool-subagent-control` **删掉了 `./list-agents` 子路径导出**，
  把 `list_agents` 合进主入口（`apply` 里直接 `registerListAgents`）。
  任何 preset 里单列
  `name: '@deepseek-ai/dsh-tool-subagent-control/list-agents'` 都会让整个 preset
  `broken=tool-subagent-list-agents ... never started`。
  → 删掉那一行即可（主入口已注册 `list_agents`，不会再重复）。
  已从对应 profile 的 agent preset 配置中移除这条过时条目。
- `dsh` 内部 `dump-config-<hash>.js` 的文件名会随版本变化。
  任何硬编码该 hash 的检查脚本都会失效。应从实际安装中定位配置导出入口，并按稳定前缀扫描。仓库不包含本机 profile 转储工具。

## 已知非问题

- `desktop-product-telemetry ... $.serviceVersion missing required value` ——
  旧版同样存在，telemetry 未激活，不影响功能。
- GTK `Theme parsing error: 'color-mix' is not a valid color name` ——
  系统 GTK 主题用了新版 CSS 语法，与应用无关。
- 首启必须带独立 `--user-data-dir`，否则单实例锁会让新进程立刻退出。

## 回滚

先设置安装根目录与要恢复的版本目录，再切回该版本：

```bash
cd "$DSH_INSTALL_ROOT"
ln -s "$PREVIOUS_VERSION" current.new && mv -Tf current.new current
```

若安装环境会校验本地补丁覆盖，需同时恢复与上一版本匹配的校验清单。不要将本机覆盖清单或绝对路径提交到仓库。

## 工具链自身也要跟着上游走

本仓库 fork 自 [`macOS-Terminal/deepseek-harness-desktop-linux`](https://github.com/macOS-Terminal/deepseek-harness-desktop-linux)，并在其 Linux 移植工具链上维护 DSH Desktop 修复。
**上游升版时改的往往正是你正在踩的坑**（补丁锚点、原生包版本、脚本参数），
所以「应用没新版」不等于「不用同步」：

```bash
./upgrade-dsh.sh --check     # 同时报：应用版本 + 移植工具链上游更新状态
```

fork clone 将 `origin` 指向个人仓库，`upstream` 指向参考仓库。升级脚本优先检查 `upstream/main`；没有该 remote 时回退到 `origin/main`。其他 remote 名可通过 `DSH_UPSTREAM_REMOTE` 指定。

跟进方式（别把本地增强覆盖掉）：

```bash
cd dsh-desktop-linux-port
git fetch upstream && git merge upstream/main
python3 -m unittest discover -s tests -p 'test_*.py'
```

冲突只会出现在两边都动过的文件，按「本地增强优先、上游修正吸收」处理：

| 文件 | 处理原则 |
|---|---|
| `patches/patch-main.py` | 上游的锚点校验更严 → 吸收；本地「只取三元当锚点」的写法更耐上游改签名 → 保留，两者可并存 |
| `install-image-worker.sh` | 上游的绝对路径支持、动态 sharp 版本 → 吸收；本地的 `.sharp-native-backup` 回读与 PNG 自检 → 保留 |
| `README*.md` / `docs/*` | 上游的版本号与依赖表更新 → 吸收；本地 image-worker 句柄租约段落 → 保留 |
| `upgrade-dsh.sh` / `docs/UPGRADE-FLOW.md` | 上游没有，**不能丢** |
| `docs/CHANGELOG.md` | **必冲突**：上游发布号可能与本地同号条目撞名（3.3.0 / 3.4.0 已经撞过，内容完全不同）。上游保持原编号，本地既有条目加 `-本地分支` 后缀并按日期重排，新同步另起一条 `[未发布] — 同步上游 <sha>` |

同步后必须四项仍在（缺一项就是没合好）：

| 项 | 判据 |
|---|---|
| 一条命令升级 | `./upgrade-dsh.sh --check` 能跑 |
| image-worker 句柄租约 | `grep -q dsh-image-worker/2 resources/image-worker/client.cjs` |
| 安装脚本可重复执行 | `install-image-worker.sh` 里有 `.sharp-native-backup` 分支与 PNG 自检 |
| O3/O4 重放 | `upgrade-dsh.sh` 第 6 步存在 |

> 部分上游脚本会把暂存数据写入 `/tmp`。若系统将 `/tmp` 挂载为 tmpfs，运行大体积构建前先改到仓库所在磁盘上的临时目录。

> 本地比上游强的两处（上游目前没有）：**image-worker 句柄租约**（修多图并发误报）与
> **`upgrade-dsh.sh` 一条命令升级**。若哪天回上游 PR，这两项是主要增量。
## DSH Desktop rc.5 修复层的升级门

每次合并上游或重建 rc.5 资源后，先在隔离树重放修复，再执行回归；不对 current 或用户数据做试跑。升级流水线中的 `patch-main.py --tray-restart-only` 同时调用生命周期变换，诊断模块随后安装，最终裁剪完成后必须通过生命周期/诊断检查、`node --check` 和 Linux 清单生成及复核。四种包格式各自在最终资源改写之后生成清单。

```bash
cd "$PORT_ROOT"
git fetch upstream && git merge upstream/main
python3 -m unittest discover -s tests -p "test_*.py"
bash -n upgrade-dsh.sh build-packages.sh scripts/apply-patches.sh scripts/apply-desktop-repairs.sh
python3 scripts/sync-repair-skill.py
python3 scripts/sync-repair-skill.py --check
```

对刚抽取的可丢弃 `resources` 树执行 skill overlay；先定义真实路径和目标架构：

```bash
PORT_ROOT="/path/to/dsh-linux-repair"
RESOURCES="/path/to/disposable/resources"
ARCH=x64                         # arm64 目标写 arm64
ASSETS="$HOME/.dsh/skills/portable-tauri-app-install/modules/port-macos-to-linux/assets/dsh-desktop-linux"
bash "$ASSETS/apply-repairs.sh" "$RESOURCES" "$ARCH"
DSH_TEST_MAIN="$RESOURCES/app/lib/main.js" python3 -m unittest discover -s "$ASSETS/tests" -p "test_*.py"
python3 "$ASSETS/scripts/runtime-manifest.py" "$RESOURCES" --arch "$ARCH" --check
```

重放先在内存中验证托盘、生命周期、诊断锚点及 JavaScript 语法，再精确清理目标已被裁剪的 npm/npx/corepack 标准 shim，然后对完整资源树做只读清单预检；锚点漂移或未知悬空链接会以非零状态停止，payload 写入发生在预检通过后。清理只作用于名字和链接目标均匹配的三条标准入口，其他悬空链接保留并由清单报错。成功后重跑同一命令应为幂等；确认上游 `desktop-runtime.json` 原始字节仍等于 `desktop-runtime.upstream.json`，派生 Linux 元数据与 `linux-port-manifest.json` 则应通过 `--check`。

skill 资产由 `scripts/sync-repair-skill.py` 固定映射同步到 `~/.dsh/skills/portable-tauri-app-install`；`--check` 校验文件哈希、模式和 `DSH-LOCAL.json`。原 `modules/port-macos-to-linux/UPSTREAM.json` 保持原样，本地来源摘要与 overlay 文件哈希只写在资产目录的 `DSH-LOCAL.json`。遇到漂移先修正并复测工具链，再同步；不可通过放宽锚点检查继续构建。

回滚：资源树仅从升级前保存的 disposable 快照恢复；不切换 `current`。skill overlay 若需撤回，先确认备份代次，再执行 `python3 scripts/sync-repair-skill.py --rollback 1`，然后运行该代资产的回归。`--check` 比较当前工作树和已安装资产：源也回退到同一代时应通过，旧资产对最新源会按预期报告漂移。同步器最多保留两代备份。

真实托盘菜单点击、OS 会话结束信号与 GUI 清理顺序尚需在实际桌面手工验收；自动测试只证明 bundle 控制流、取消时零 relaunch、清理重入保护、资源清单及工具链门禁。
