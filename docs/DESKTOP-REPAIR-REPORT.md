# DSH Desktop rc.5 Linux 修复交付报告

交付状态：已完成确认范围内的代码修复、rc.5 派生资源树重放、回归及生效 skill 更新。现用安装保持只读，current 未切换；本轮没有创建提交或推送。真实桌面操作与发行包完整构建另列为未验证项。

- 交付日期：2026-12-02（Asia/Shanghai）。
- 工作树：dsh-linux-repair；分支 fix-desktop-audit；HEAD 保持 d43499ad1f0d43416dfe932bc1c667eabc2fec11。
- 原始发现与证据：[只读审计报告](<../../dsh-desktop-audit-report.md>)。

## 已修复内容

| 审计项 | 实现结果 | 代码与证据 |
|---|---|---|
| RUNTIME-01 无托盘关闭 | 移除提前设置 quitting，关闭进入普通退出确认及统一清理 | [patches/patch-quit-lifecycle.py](</home/qianye/文档/deepseek-harness/default-workspace/dsh-linux-repair/patches/patch-quit-lifecycle.py>)；[tests/quit-lifecycle-runtime.cjs](</home/qianye/文档/deepseek-harness/default-workspace/dsh-linux-repair/tests/quit-lifecycle-runtime.cjs>) |
| RUNTIME-02 托盘重启 | 按用户确认复用普通任务检查；取消清空重启意图、relaunch 为 0；批准后先清理再安排一次 relaunch，清理重入仍受保护 | [patches/patch-main.py](</home/qianye/文档/deepseek-harness/default-workspace/dsh-linux-repair/patches/patch-main.py>)；[tests/test_tray_restart.py](</home/qianye/文档/deepseek-harness/default-workspace/dsh-linux-repair/tests/test_tray_restart.py>) |
| RUNTIME-03 Linux 来源与完整性 | 保留上游描述原始字节，生成 Linux/arch 派生元数据和完整资源摘要；检查新增、删除、篡改与符号链接 | [scripts/runtime-manifest.py](</home/qianye/文档/deepseek-harness/default-workspace/dsh-linux-repair/scripts/runtime-manifest.py>)；[tests/test_runtime_manifest.py](</home/qianye/文档/deepseek-harness/default-workspace/dsh-linux-repair/tests/test_runtime_manifest.py>) |
| RUNTIME-04 持久诊断 | 固定事件码持久化 console.error/warn 和启动 fatal；目录 0700、文件 0600、最多 5 个文件、单文件 256 KiB、每进程最多 512 事件 | [diagnostics-src/dsh-diagnostics.cjs](</home/qianye/文档/deepseek-harness/default-workspace/dsh-linux-repair/diagnostics-src/dsh-diagnostics.cjs>)；[patches/patch-diagnostics.py](</home/qianye/文档/deepseek-harness/default-workspace/dsh-linux-repair/patches/patch-diagnostics.py>)；[tests/diagnostics-runtime.cjs](</home/qianye/文档/deepseek-harness/default-workspace/dsh-linux-repair/tests/diagnostics-runtime.cjs>) |

诊断记录只含时间、级别和预设事件码；原始 URL、Cookie、Authorization、配置和异常参数不进入新日志，原有 console 输出行为保留。取舍是诊断粒度较粗；没有新增逐插件详情或完整 host stderr 原文存档。

## 更新后保留修复的方式

- [upgrade-dsh.sh](</home/qianye/文档/deepseek-harness/default-workspace/dsh-linux-repair/upgrade-dsh.sh>) 和 [scripts/apply-patches.sh](</home/qianye/文档/deepseek-harness/default-workspace/dsh-linux-repair/scripts/apply-patches.sh>) 接入生命周期与诊断修复及最终语法/清单校验。
- [build-packages.sh](</home/qianye/文档/deepseek-harness/default-workspace/dsh-linux-repair/build-packages.sh>) 的 deb、rpm、Arch、AppImage 四个打包分支均在最终资源裁剪或改写之后生成、复核各自清单。
- [trim-app-tree.sh](</home/qianye/文档/deepseek-harness/default-workspace/dsh-linux-repair/trim-app-tree.sh>) 与 [scripts/clean-runtime-shims.py](</home/qianye/文档/deepseek-harness/default-workspace/dsh-linux-repair/scripts/clean-runtime-shims.py>) 只清理名字、链接目标都匹配且已经悬空的标准 npm/npx/corepack 入口；未知坏链接保留并由清单报错。
- [scripts/apply-desktop-repairs.sh](</home/qianye/文档/deepseek-harness/default-workspace/dsh-linux-repair/scripts/apply-desktop-repairs.sh>) 先做内存变换和 Node 语法预检，再清理标准 shim、运行清单只读预检，通过后写 payload。锚点漂移或未知坏链接会非零退出。
- [scripts/sync-repair-skill.py](</home/qianye/文档/deepseek-harness/default-workspace/dsh-linux-repair/scripts/sync-repair-skill.py>) 将 16 个固定映射资产同步到生效 skill，校验哈希、模式和来源元数据，支持两代回滚。
- 日常同步、重放、回归和回滚步骤见 [docs/UPGRADE-FLOW.md](</home/qianye/文档/deepseek-harness/default-workspace/dsh-linux-repair/docs/UPGRADE-FLOW.md>)；技能入口见 [portable-tauri-app-install](</home/qianye/.dsh/skills/portable-tauri-app-install/SKILL.md>)，具体步骤见 [macOS→Linux 模块](</home/qianye/.dsh/skills/portable-tauri-app-install/modules/port-macos-to-linux/GUIDE.md>)。

这是一套可重复重放和校验的更新流程：后续上游同步仍需执行这些门禁。上游改动锚点时流程停止，先适配、复测、同步，再继续打包；原样覆盖本地工具链会失去这层集成。

## 实测结果

| 检查 | 结果 | 原始证据 |
|---|---|---|
| 工作树完整回归 | 51 项通过；清理后再次通过，4.434 秒 | [evidence/worktree-tests.log](</home/qianye/文档/deepseek-harness/default-workspace/dsh-linux-repair/evidence/worktree-tests.log>)；[evidence/post-cleanup-tests.log](</home/qianye/文档/deepseek-harness/default-workspace/dsh-linux-repair/evidence/post-cleanup-tests.log>) |
| 生效 skill 资产回归 | 在已修复 rc.5 bundle 上 25 项通过，3.584 秒 | [evidence/skill-asset-tests.log](</home/qianye/文档/deepseek-harness/default-workspace/dsh-linux-repair/evidence/skill-asset-tests.log>) |
| rc.5 真实资源重放 | 32351 个清单条目通过；二次重放文件哈希、来源与清单保持不变 | [evidence/first-replay.log](</home/qianye/文档/deepseek-harness/default-workspace/dsh-linux-repair/evidence/first-replay.log>)；[evidence/second-replay.log](</home/qianye/文档/deepseek-harness/default-workspace/dsh-linux-repair/evidence/second-replay.log>)；[evidence/real-resource-hashes.json](</home/qianye/文档/deepseek-harness/default-workspace/dsh-linux-repair/evidence/real-resource-hashes.json>) |
| 负向门禁 | 锚点变异、未知悬空链接均非零停止，payload 未写；恢复后清单再次通过 | [evidence/real-resource-validation.log](</home/qianye/文档/deepseek-harness/default-workspace/dsh-linux-repair/evidence/real-resource-validation.log>) |
| 静态校验 | Bash 语法、Node 语法、skill 同步检查、git diff --check 通过 | [evidence/static-checks.log](</home/qianye/文档/deepseek-harness/default-workspace/dsh-linux-repair/evidence/static-checks.log>)；[evidence/skill-sync.log](</home/qianye/文档/deepseek-harness/default-workspace/dsh-linux-repair/evidence/skill-sync.log>) |

51 项与 25 项存在覆盖交集，分别按各自套件记录。日志中的 KDE 锚点失败、diagnostics 漂移栈和未知坏链接报错属于明确断言的负向测试，成功执行重放与预期失败探针分别记录。

重复完整回归：

```bash
cd "$HOME/文档/deepseek-harness/default-workspace/dsh-linux-repair"
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p "test_*.py"
PYTHONDONTWRITEBYTECODE=1 python3 scripts/sync-repair-skill.py --check
bash -n upgrade-dsh.sh build-packages.sh trim-app-tree.sh scripts/apply-patches.sh scripts/apply-desktop-repairs.sh
node --check diagnostics-src/dsh-diagnostics.cjs
git diff --check
```

## 生效 skill 与已知评分限制

F9/F10 保持：skill 主副本是实体目录，frontmatter name 仍为 portable-tauri-app-install，已按该名称实际加载。[DSH-local 来源元数据](</home/qianye/.dsh/skills/portable-tauri-app-install/modules/port-macos-to-linux/assets/dsh-desktop-linux/DSH-LOCAL.json>) 保存固定资产的哈希和上游来源路径，原 UPSTREAM 元数据保留。

通用 skill-tester：script_tester 退出 0，但其旧脚本有 PARTIAL 项；结构 validator 退出 1（45.8），quality scorer 退出 1（28.5/F）。原因包括通用模板要求顶层至少 100 行、README/英文段落和旧 extract 脚本的 argparse/stdlib 规范；本轮未据此扩写无关顶层或改旧提取器。原始结果：[evidence/skill-validator.json](</home/qianye/文档/deepseek-harness/default-workspace/dsh-linux-repair/evidence/skill-validator.json>)、[evidence/skill-scripts.json](</home/qianye/文档/deepseek-harness/default-workspace/dsh-linux-repair/evidence/skill-scripts.json>)、[evidence/skill-quality.json](</home/qianye/文档/deepseek-harness/default-workspace/dsh-linux-repair/evidence/skill-quality.json>)。这些通用评分没有计为通过。

## 未验证项与最短人工验收

下列操作放在独立桌面会话、可丢弃 profile 和应用派生副本中执行：

1. 托盘重启：创建一个活动任务，再点托盘重启并选取消；窗口、任务和进程应继续，且没有新实例。再确认重启，观察清理后只出现一个新实例。计划提醒同样各测一次。
2. 无托盘关闭：在无托盘环境启动派生副本，创建活动任务后关闭主窗；取消应保留窗口，确认后 backend、journal 和 sidecar 应全部回收。
3. OS 会话结束：在可丢弃会话注销，观察退出清理完成、子进程与端口释放，且没有安排重启。自动控制流测试覆盖了 sessionEnding 分支，实际 OS 信号和 GUI 清理时序仍未测。
4. 更新对话框：打开更新对话框，依次按 Tab、Shift+Tab、Escape，确认初始焦点、按钮焦点和焦点回收可见。UI-CAND-01 仍是未确认候选，未按已修复统计。
5. 发行包验收：在对应平台执行完整构建、安装、启动和卸载。此次验证了入口顺序、语法和 rc.5 资源树；四种发行包未完整构建，arm64 未真机执行，未做真实 current 切换或升级安装。
6. 长跑性能、renderer/host 真故障恢复、全部插件业务和复杂 GUI 交互保持原审计中的未验证状态。

## 终检与现场

- 现用 main 的 SHA-256 仍为 fe3e4196c6858c4d637a9dba738b7a763ad6b6df34e5b4a2289f47b7843284af；current 仍指向 0.2.2-rc.5-official。
- HEAD 与修复前相同，代码留在未提交工作树；没有执行 commit 或 push。
- 临时派生树删除前 du 为 1.9G；df 即时可用空间净增 6017024 字节（5.74 MiB）。两者口径不同，只把 df 实测值记为净回收量。见 [evidence/cleanup.log](</home/qianye/文档/deepseek-harness/default-workspace/dsh-linux-repair/evidence/cleanup.log>) 和 [evidence/cleanup.json](</home/qianye/文档/deepseek-harness/default-workspace/dsh-linux-repair/evidence/cleanup.json>)。
- 已清除验证树、临时脚本和相关 Python 缓存，保留回归证据及最多两代 skill 备份。进程/服务/端口快照见 [evidence/environment.json](</home/qianye/文档/deepseek-harness/default-workspace/dsh-linux-repair/evidence/environment.json>)；最终文件与版本清单见 [evidence/final-state.json](</home/qianye/文档/deepseek-harness/default-workspace/dsh-linux-repair/evidence/final-state.json>)。
- 最终环境检查只认本轮测试标记；现有 DSH、OpenViking 与其他用户服务保持原状。GUI 端口随会话重新取值，最终快照以当前 45645 为准，不沿用旧 42389。

## 沉淀

修复重放、漂移止步、最终清单、回归、同步和两代回滚已并入现有 [port-macos-to-linux 模块](</home/qianye/.dsh/skills/portable-tauri-app-install/modules/port-macos-to-linux/GUIDE.md>) 及其资产目录，属于既有桌面应用移植域。未新增顶层 skill；原用户安装与 GUI 候选不作未经验证的修改。
