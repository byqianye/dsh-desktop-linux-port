# DSH Desktop Linux 验证记录

## 0.3.0-rc.4 本轮记录

验证日期：2026-12-18（Asia/Shanghai）。产品版本号沿用上游。

- 官方 DMG 响应文件名 `deepseek-harness-0.3.0-rc.4-mac-arm64.dmg`，287,456,312 字节，SHA-256 `64d420cec68f609e176d02242b251bd97d887fa3244a12e7311c06ca52c11e95`。载荷 Electron 44.11.5、Node 24.22.3、Python 3.12.14、pnpm 11.28.5。
- 主线程复跑 `python3 -m unittest discover -s tests -p 'test_*.py' -v`：115 项通过。新版本检查回归 8 项，含 HTTP/2 状态行 `200\\r\\n` CRLF 解析；守卫/launcher 回归 13 项。
- 通过修复后的 `upgrade-dsh.sh --dmg <rc4 DMG>` 重建并安装：资源清单生成/复核 **34,637 项**；原生包架构 x86-64，无 Darwin 残留；sandbox-acl 与载荷版本一致；image-worker 四格式、大图、动画、坏图及 24 源并发通过；O3/O4 重放通过；隔离 Host 冒烟 HTTP 200（50,365 字节）。
- 安装到 `0.3.0-rc.4-official`，资源清单在安装副本再次复核通过，`current` 已原子切换。`0.3.0-rc.3-official` 保留为回滚点。切换后再次从 `current` 运行隔离冒烟 HTTP 200（50,365 字节）。随后实际用安装内 Electron 44.11.5 的 `ELECTRON_RUN_AS_NODE=1` 启动探针，`/proc/self/maps` 确认父进程加载守卫，并启动 Node 子进程再次确认守卫已加载；参数、Node mode 与无空格 runtime alias 均正确。
- 修复专项由独立终审者复跑：HTTP metadata 8/8、netlink/launcher 13/13；真实 `cc` 编译的 `.so` 在含空格路径实际加载，覆盖 8 并发启动、双安装 alias 隔离、子进程继承、已有 preload、失败关闭。C 退避输出为无守卫 `0,0,0,0,0`、启用 `1,2,4,8,8 ms`、禁用 `0,0,0,0,0`；普通 socket 延迟为 0。Shell 语法及 `git diff --check` 通过。
- `./upgrade-dsh.sh --check` 退出 2，报告远端与本地均为 rc.4；不下载 DMG、不调用 7z。
- 升级后 override 校验退出 1；升级前日志亦同样报告 O1/O2 缺失、O6 漂移。O3/O4/O5/O7 与 file:// 项通过，O3 登记 hash 因升级后载荷重建而更新；未改私有 override 文件以消除既有差异。
- 独立 PTC Stack 仓库在隔离副本中对本轮实际 rc.4 `app/dsh` 做集成测试：2.9.9 主包 793 项（791 通过、2 跳过、0 失败），`npm run check`、TUI 14/14、rc.4 预设派生 10 组、27 项工具 parity、Group System 7 场景及宿主选择回归 4/4 通过。修复已独立终审并推送至 PTC 仓库 `main`，活动 `link:` 目标从 2.9.8 fast-forward 到 2.9.9；profile manifest 和 lockfile 未改。未重启 Desktop，因而未确认运行进程加载新插件代码。
- 未生成本轮 AppImage/deb/rpm/Arch 发行包。未验证 GUI 人工操作、真实账号、模型请求、真实 profile/插件业务流程或长时间稳定性。

## 2026-12-18 升级前检查（历史快照）

- 安装仍为 `0.3.0-rc.3` 时，`./upgrade-dsh.sh --check` 报告远端 `0.3.0-rc.4`；这次只做 metadata 和工具链检查。它已被上面的实际 rc.4 构建/安装记录取代。

## 0.3.0-rc.3 历史记录

验证日期：2026-12-16（Asia/Shanghai）。产品版本号沿用上游。

- 官方滚动 DMG 的响应文件名为 `deepseek-harness-0.3.0-rc.3-mac-arm64.dmg`；287,408,636 字节，SHA-256 `f857a6553134b2a7936044b5283e80099a8640bc3c201f061efaa09c5353eda5`。载荷版本为 Electron 44.11.5、Node 24.22.3、Python 3.12.14、pnpm 11.28.5。
- 执行 `bash ./upgrade-dsh.sh --dmg ./others/dsh-latest-macos-arm64.dmg`：Linux x86_64 重建、Linux 原生包架构核验和 34,636 项资源清单生成/检查通过；O3 `hide-model-scaffold-tags` 按 rc.3 结构适配，O4 覆盖和 O7 托盘重启项通过。
- `python3 -m unittest discover -s tests -p 'test_*.py' -v`：94 项通过。图片链路并发回归通过；构建树启动冒烟和安装后启动冒烟均返回 HTTP 200（50,365 字节）。
- 已安装到 `~/Applications/DSH Desktop/0.3.0-rc.3-official`；安装副本的 34,636 项资源清单复核通过，`current` 原子切到新目录，旧 `0.3.0-rc.1-official` 安装目录仍保留。
- 未完成桌面 GUI、真实账号、模型请求、用户插件和长时间稳定性人工验收；以上 HTTP 冒烟只证明隔离 Host 可启动并提供页面。

## 0.3.0-rc.1 历史记录（2026-12-14）

验证日期：2026-12-14（Asia/Shanghai）。

- 当时的回归为 92 项通过；build-only 资源清单 34,596 项，O3/O4 重放通过，构建树隔离 HTTP 冒烟返回 200（50,365 字节）。
- 当时尚未安装或切换 `current`；此状态已被 rc.3 本轮安装记录取代。

## 0.2.2-rc.5 历史记录（2026-12-08）

验证日期：2026-12-08（Asia/Shanghai）。未更改产品版本号。

## 历史输入与上游（0.2.2-rc.5 记录）

- 官方滚动下载仍为 `0.2.2-rc.5`：[macOS arm64 DMG](https://download.deepseek.com/desktop/dsh-latest-macos-arm64.dmg)。本次下载 276,235,917 字节，SHA256 `a257ded3fbcb9211d5ea0329cec68a07bbd05a5caaa73fd46693c02aa02c52e9`，HTTP Last-Modified 为 2026-11-27 03:23:01 GMT。
- fork 基线 `122fb23752c62e843fe2f2bdc3f88607f2d042dd` 包含已核验上游 main `345e2bc4f5cb1d7da0a6c9b031071b36b7e1a1f0`。无缺失的上游提交。
- 缓存 Linux 原生包对照载荷检查：sharp 0.35.5、libvips 1.3.4、sherpa 1.13.8、koffi 3.1.1、ripgrep 1.18.0、addon-require-builtin 0.1.9、addon-system 0.1.2、node-pty 1.2.0-beta.15。LibreOffice JS 包为 0.2.3，Linux wasm 后端包为 0.1.5，二者是不同包。
- 实际解释器：Electron 44.7.0、Node 24.21.0、Python 3.12.14；运行载荷沿用已安装的同版本 Linux runtime。

## 实测

- `python3 -m unittest discover -s tests -p 'test_*.py'`：66 项通过。包括补丁锚点、生命周期、脱敏诊断、资源清单、同版重建入口、隔离环境、cookie 跳转、失败清理与同版复制/指针切换。负向锚点样本输出错误是预期断言。
- `bash -n upgrade-dsh.sh`、新增 Python 脚本编译检查通过。
- `--rebuild --build-only` 真实构建通过，提取打包内文件 20,151 与 unpacked 文件 1,675；32,283 条 Linux 资源清单生成与复核通过，原生 ELF 架构均为 x86-64。
- 图片链路验证 JPEG/PNG/WebP/GIF、大图、动画 GIF、坏数据、24 源并发及 Electron 无 libvips，全部通过。
- 独立 HOME/DSH_HOME/userData 中实际启动 Electron Wayland 主窗口，主界面与标准/PTC/极简/创造模式菜单显示正常。
- 独立 HTTP 冒烟：带 cookie 完成 token 跳转后 HTTP 200，页面 41,916 字节；结束后回收进程组。
- 完整 `--rebuild --keep --dmg <DMG>` 在临时 HOME 中退出 0，覆盖构建、冒烟、复制、安装清单复核与桌面元数据刷新。
- 正式新目录安装后从该路径再次隔离启动，HTTP 200；启动前后均通过 32,283 项清单复核。旧安装保留原路径，`current` 原子切到新目录，下次启动生效。

## 已发现并修正的失败

发布树升级入口原来引用缺失的 `tools/unpack-asar.py`，真实构建在提取步骤退出。现改用仓库内提取脚本并传入 `app.asar` 文件，重跑构建成功。旧冒烟使用真实 HOME、本机私有 roster 脚本及无效 ERE 前瞻；现改成隔离 HTTP 检查，模式菜单另做真实 GUI 验证。

## 边界

未生成本轮 AppImage/deb/rpm/pacman 发行包；未验证 arm64、真实模型请求、用户账号、第三方插件联调及长时间稳定性。托盘取消重启、退出与诊断有源码回归；真实桌面逐项人工操作仍应复验。

最短人工检查：退出旧版后从原桌面入口启动，确认工作区/历史会话/插件可见；新建会话发送文本和图片；在有运行任务时点托盘重启并取消，确认任务继续；正常退出后检查 Host 子进程退出。发现异常时将 `current` 指回保留的旧安装目录。
