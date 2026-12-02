#!/bin/bash
# 一条命令完成「上游新版 → 本地 Linux 安装」的全流程。
#
# 为什么需要它：升级 DSH 不是「装个新包」这么简单。每次上游升版都要重做五件事，
# 任何一件漏掉都会静默出问题：
#   1. 应用载荷要重打包（官方只发 macOS dmg，Linux 分支基本是空实现）
#   2. 五个补丁要重打，其中 patch-main 的锚点会随上游重构漂移（含托盘重启项）
#   3. dsh-tui / dsh-stack 这类插件锁死的 peer 会让 preset 整个 broken
#   4. 安装目录层的越层改动（O3/O4/O7）会被整体替换，必须以补丁形式重放
#   5. 回滚点要留，否则升坏了没退路
#
# 用法:
#   upgrade-dsh.sh                 # 升级到官方当前 dmg 的版本
#   upgrade-dsh.sh --check         # 只检查有没有新版，不构建
#   upgrade-dsh.sh --dmg <path>    # 用指定 dmg
#   upgrade-dsh.sh --keep          # 构建完不切换 current
#
# 退出码: 0 成功 / 1 失败 / 2 无需升级
set -uo pipefail

B="$(cd "$(dirname "$0")" && pwd)"
APPS="$HOME/Applications/DSH Desktop"
DMG_URL="https://download.deepseek.com/desktop/dsh-latest-macos-arm64.dmg"
DL="$B/dl"
OTHERS="$B/others"
WORKTREE="$B/work"
LOG_PREFIX="[upgrade]"
UPSTREAM_REMOTE="${DSH_UPSTREAM_REMOTE:-upstream}"
if ! git -C "$B" remote get-url "$UPSTREAM_REMOTE" >/dev/null 2>&1; then
  UPSTREAM_REMOTE="${DSH_FALLBACK_REMOTE:-origin}"
fi

MODE=upgrade
DMG_SRC=""
SWITCH=1

while [ $# -gt 0 ]; do
  case "$1" in
    --check) MODE=check; shift ;;
    --dmg) DMG_SRC="${2:?--dmg 需要路径}"; shift 2 ;;
    --keep) SWITCH=0; shift ;;
    -h|--help) sed -n '2,30p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "未知参数: $1" >&2; exit 1 ;;
  esac
done

say()  { printf '\n\033[1m== %s\033[0m\n' "$*"; }
info() { printf '%s %s\n' "$LOG_PREFIX" "$*"; }
fail() { printf '\033[31m%s ✗ %s\033[0m\n' "$LOG_PREFIX" "$*" >&2; exit 1; }
ok()   { printf '  \033[32m✓\033[0m %s\n' "$*"; }

mkdir -p "$DL" "$OTHERS" "$WORKTREE"

# ── 1. 取 dmg 并确认版本 ──────────────────────────────────────────────────
say "1/8 获取官方 dmg"

if [ -n "$DMG_SRC" ]; then
  DMG="$DMG_SRC"
  info "使用指定 dmg: $DMG"
  [ -f "$DMG" ] || fail "dmg 不存在: $DMG"
else
  DMG="$OTHERS/dsh-latest-macos-arm64.dmg"
  # 版号判定优先看 content-disposition 的文件名：dsh-latest 是滚动链接，
  # 它的 content-length 会变，但只有拿到它才能判断"要不要下载"；而 --check 不需要
  # 下载，只需要版号 —— 文件名里就写着 deepseek-harness-<ver>-mac-arm64.dmg。
  # 旧逻辑只比 content-length，host 不给（走代理/被拦）时退回解本地旧 dmg 读版号，
  # 于是永远报「旧 dmg 的版号 == 已装版号」= 永远"已是最新"（0.2.2-rc.1→rc.2 就漏报过）。
  HDRS="$(curl -sIL --max-time 30 "$DMG_URL")"
  remote_len="$(printf '%s' "$HDRS" | awk 'tolower($1)=="content-length:"{print $2}' | tr -d '\r' | tail -1)"
  remote_ver="$(printf '%s' "$HDRS" | tr -d '\r' |
    sed -nE 's/.*filename="?deepseek-harness-([0-9A-Za-z._-]+)-mac-arm64\.dmg"?.*/\1/p' | tail -1)"
  local_len=0
  [ -f "$DMG" ] && local_len="$(stat -c%s "$DMG")"

  if [ -n "$remote_len" ] && [ "$remote_len" = "$local_len" ]; then
    info "本地 dmg 已是官方当前版本（${local_len} 字节），跳过下载"
    [ -z "$remote_ver" ] || info "远端版号: $remote_ver"
  elif [ "$MODE" = check ] && [ -f "$DMG" ]; then
    # --check 不下载，只比版号。远端版号拿得到就以它为准。
    if [ -n "$remote_ver" ]; then
      info "远端版号: $remote_ver（本地 dmg ${local_len} 字节 / 远端 ${remote_len:-未知}）"
      REMOTE_ONLY_VER="$remote_ver"
    else
      info "无法确认远端版号（离线或被墙？），改用本地 dmg 比对版本"
    fi
  else
    info "官方 dmg 已变化（本地 ${local_len} → 远端 ${remote_len:-未知}${remote_ver:+，版号 $remote_ver}），下载中…"
    curl -fL --progress-bar -o "$DMG.part" "$DMG_URL" || fail "下载失败"
    mv -f "$DMG.part" "$DMG"
    ok "已下载 $(stat -c%s "$DMG") 字节"
  fi
fi

CUR_VER=""
[ -f "$APPS/current/resources/app/dsh/package.json" ] &&
  CUR_VER="$(python3 -c "import json;print(json.load(open('$APPS/current/resources/app/dsh/package.json'))['version'])" 2>/dev/null)"
info "当前已装: ${CUR_VER:-（无）}"

# 上游应用没动，不代表工具链没动：补丁锚点、原生包版本、安装脚本都可能已修正。
toolchain_check() {
  git -C "$B" rev-parse --git-dir >/dev/null 2>&1 || return 0
  if ! timeout 25 git -C "$B" fetch -q "$UPSTREAM_REMOTE" 2>/dev/null; then
    info "（未取得 $UPSTREAM_REMOTE 更新，跳过工具链检查）"
    return 0
  fi
  local behind remote_ref
  remote_ref="$UPSTREAM_REMOTE/main"
  if ! behind="$(git -C "$B" rev-list --count "HEAD..$remote_ref" 2>/dev/null)"; then
    info "（未取得 $remote_ref 引用，跳过工具链检查）"
    return 0
  fi
  if [ "${behind:-0}" -gt 0 ]; then
    info "!! 工具链落后上游 $behind 个提交：先 git merge $remote_ref 再升级（新版补丁/脚本可能已修掉你正踩的坑）"
  else
    ok "工具链与 $remote_ref 一致"
  fi
}

# --check 且已拿到远端版号：不必解包本地 dmg（省一次 260MB 解包，也不依赖 7z）
if [ "$MODE" = check ] && [ -n "${REMOTE_ONLY_VER:-}" ]; then
  toolchain_check
  if [ "$REMOTE_ONLY_VER" = "$CUR_VER" ]; then
    ok "已是最新: $CUR_VER"
    exit 2
  fi
  info "可升级: ${CUR_VER:-（无）} → $REMOTE_ONLY_VER"
  exit 0
fi

# 解包目录名自带版本，用它判定版本
EXTRACT="$WORKTREE/dmg"
rm -rf "$EXTRACT"; mkdir -p "$EXTRACT"
7z x -o"$EXTRACT" -y "$DMG" >/dev/null 2>&1 || fail "7z 解包 dmg 失败"
APP_DIR="$(find "$EXTRACT" -maxdepth 1 -type d -name 'DeepSeek Harness *' | head -1)"
[ -n "$APP_DIR" ] || fail "dmg 里找不到 'DeepSeek Harness *' 目录"
NEW_VER="$(basename "$APP_DIR" | sed -E 's/^DeepSeek Harness (.*)-arm64$/\1/')"
RES="$APP_DIR/DeepSeek Harness.app/Contents/Resources"
[ -d "$RES" ] || fail "找不到 app 的 Resources 目录"
ok "上游版本: $NEW_VER"

if [ "$NEW_VER" = "$CUR_VER" ] && [ "$MODE" = upgrade ]; then
  info "已是最新版本，无需升级（要强制重建请先删 current 或换 --dmg）"
  exit 2
fi
if [ "$MODE" = check ]; then
  toolchain_check
  if [ "$NEW_VER" = "$CUR_VER" ]; then
    ok "已是最新: $CUR_VER"
    exit 2
  fi
  info "可升级: $CUR_VER → $NEW_VER"
  exit 0
fi

# 原生模块版本是复用 dl/ 的前提：上游换版就必须重新取包，否则 ABI 可能不匹配。
say "2/8 核对原生模块版本"
NATIVE_VER="$(python3 - "$RES" <<'PY'
import json, os, struct, sys
res = sys.argv[1]
asar = os.path.join(res, 'app.asar')
# 注意：文件句柄必须活到下面 seek 完才关。写成 with 块只包住读头，
# 后面 ver() 里的 f.seek 会撞 "seek of closed file"（0.2.2-rc.2 实测踩到）。
f = open(asar, 'rb')
_, pickle, _, hdr = struct.unpack('<IIII', f.read(16))
base = 8 + pickle
j = json.loads(f.read(hdr).decode('utf8'))
nm = j['files']['dsh']['files']['node_modules']['files']
def lookup(path):
    node = {'files': nm}
    for part in path.split('/'):
        node = node.get('files', {}).get(part)
        if node is None:
            return None
    return node
def ver(path):
    e = lookup(path + '/package.json')
    if not e:
        return ''
    if 'offset' not in e:                      # unpacked 条目
        up = os.path.join(res, 'app.asar.unpacked', 'dsh', path, 'package.json')
        try:
            return json.load(open(up)).get('version', '')
        except OSError:
            return ''
    f.seek(base + int(e['offset']))
    return json.loads(f.read(e['size']).decode('utf8')).get('version', '')
for pkg in ('@img/sharp-darwin-arm64', '@img/sharp-libvips-darwin-arm64',
            'sherpa-onnx-darwin-arm64', '@vscode/ripgrep-darwin-arm64',
            'node-addon-require-builtin-darwin-arm64',
            '@deepseek-ai/node-addon-system-darwin-arm64',
            '@deepseek-ai/libreoffice-kit'):
    print(f'{pkg}={ver(pkg)}')
f.close()
PY
)"
echo "$NATIVE_VER" | sed 's/^/  /'

# 已装的 Linux 包版本是「复用 dl/ 是否安全」的判据
INSTALLED_NATIVE=""
if [ -d "$APPS/current/resources/app/dsh/node_modules" ]; then
  INSTALLED_NATIVE="$(python3 - "$APPS/current/resources/app/dsh/node_modules" <<'PY'
import json, sys, os
nm = sys.argv[1]
for pkg in ('@img/sharp-linux-x64', '@img/sharp-libvips-linux-x64',
            'sherpa-onnx-linux-x64', '@vscode/ripgrep-linux-x64',
            'node-addon-require-builtin-linux-x64-gnu',
            '@deepseek-ai/node-addon-system-linux-x64',
            '@deepseek-ai/libreoffice-kit-wasm'):
    try:
        v = json.load(open(os.path.join(nm, pkg, 'package.json')))['version']
    except (OSError, KeyError):
        v = ''
    print(f'{pkg}={v}')
PY
)"
fi

if [ -d "$DL/linux-x64" ] && [ "$(ls -1 "$DL/linux-x64" 2>/dev/null | wc -l)" -ge 8 ]; then
  ok "dl/linux-x64 已就绪（$(ls -1 "$DL/linux-x64" | wc -l) 个包），复用"
  REUSE_DL=1
else
  REUSE_DL=0
fi

# ── 3. 展开应用树 ────────────────────────────────────────────────────────
say "3/8 展开应用载荷"
OUT_TREE="$B/out-$NEW_VER"
rm -rf "$OUT_TREE"; mkdir -p "$OUT_TREE/resources"
python3 "$B/tools/unpack-asar.py" "$RES" "$OUT_TREE/resources/app" || fail "asar 展开失败"

# Electron 骨架
[ -f "$DL/electron-44.7.0-linux-x64.zip" ] || fail "缺少 dl/electron-44.7.0-linux-x64.zip"
(cd "$OUT_TREE" && unzip -oq "$DL/electron-44.7.0-linux-x64.zip" && mv electron deepseek-harness && rm -f resources/default_app.asar) ||
  fail "Electron 骨架铺设有误"
ok "Electron 骨架就绪"

# ── 4. 平台运行载荷与原生模块 ─────────────────────────────────────────────
say "4/8 平台适配"

if [ "$REUSE_DL" = 1 ]; then
  "$B/swap-native-linux.sh" "$OUT_TREE/resources/app" "$DL/linux-x64" x64 || fail "原生模块替换失败"
  # dsh-sandbox-windows-acl 是 dsh-sandbox-local 的静态 import，版本必须严格跟随。
  # 旧版脚本只在「缺失」时补装，dmg 里带着旧版本时会静默留下版本不符 —— 表现是
  # 官方四预设 roster 全 broken，而不是启动失败，很难联想到这里。
  ACL_VER="$(python3 -c "import json;print(json.load(open('$OUT_TREE/resources/app/dsh/node_modules/@deepseek-ai/dsh-sandbox-windows-acl/package.json'))['version'])" 2>/dev/null || echo 缺失)"
  SBOX_VER="$(python3 -c "import json;print(json.load(open('$OUT_TREE/resources/app/dsh/node_modules/@deepseek-ai/dsh-sandbox-local/package.json'))['version'])" 2>/dev/null || echo 缺失)"
  [ "$ACL_VER" = "$SBOX_VER" ] || fail "dsh-sandbox-windows-acl 版本 $ACL_VER ≠ dsh-sandbox-local $SBOX_VER"
  ok "sandbox-acl 版本对齐（$ACL_VER）"
else
  fail "dl/linux-x64 不完整，需按 docs/AGENT_PROMPT_REBUILD.md §3.4 补齐"
fi

# runtime：node/python/pnpm 版本未变时可从现有安装复用（528 MB，避免重复下载）
R_TARGET="$OUT_TREE/resources/runtime"
mkdir -p "$R_TARGET"
cp -a "$RES/runtime/office-skills" "$RES/runtime/cli" "$RES/runtime/versions.json" "$R_TARGET/" 2>/dev/null
mkdir -p "$R_TARGET/bin"; cp -a "$RES/runtime/bin/." "$R_TARGET/bin/" 2>/dev/null
if [ -d "$APPS/current/resources/runtime/primary-runtime" ]; then
  cp -a "$APPS/current/resources/runtime/primary-runtime" "$R_TARGET/" || fail "runtime 复用失败"
  ok "runtime 复用现有安装"
else
  fail "找不到可复用的 primary-runtime，请按文档 §3.3 准备"
fi

# 修正 runtime.json：版本号与平台必须与本次构建一致
python3 - "$R_TARGET/primary-runtime/runtime.json" "$NEW_VER" <<'PY'
import json, sys
p, ver = sys.argv[1], sys.argv[2]
d = json.load(open(p))
d['desktopVersion'] = ver
d['platform'] = 'linux'
d['arch'] = 'x64'
json.dump(d, open(p, 'w'), ensure_ascii=False, indent=2)
PY
ok "runtime.json → $NEW_VER / linux / x64"

cp -a "$B/icons/32x32/deepseek-harness.png" "$OUT_TREE/resources/tray.png" || fail "托盘图标缺失"

# ── 5. 补丁 ──────────────────────────────────────────────────────────────
say "5/8 打补丁（顺序不可颠倒）"
P="$B/patches"
MAIN_JS="$OUT_TREE/resources/app/lib/main.js"

apply_or_die() {
  local label="$1"; shift
  local out
  out="$("$@" 2>&1)"; local rc=$?
  echo "$out" | sed 's/^/  /'
  if [ $rc -ne 0 ]; then fail "$label 失败"; fi
  if echo "$out" | grep -q '✗'; then fail "$label 有未命中的补丁项 —— 上游可能重构了锚点，需人工适配"; fi
}

apply_or_die "patch-main"       python3 "$P/patch-main.py"       "$MAIN_JS"
install -m 0644 "$B/diagnostics-src/dsh-diagnostics.cjs" "$OUT_TREE/resources/app/lib/dsh-diagnostics.cjs" || fail "诊断模块复制失败"
apply_or_die "patch-diagnostics" python3 "$P/patch-diagnostics.py" "$MAIN_JS"
python3 "$P/patch-diagnostics.py" "$MAIN_JS" --check >/dev/null || fail "诊断补丁校验失败"
apply_or_die "patch-titlebar"   python3 "$P/patch-titlebar.py"   "$MAIN_JS"
apply_or_die "patch-mac-chrome" python3 "$P/patch-mac-chrome.py" "$OUT_TREE/resources/app"
# 以下三个静默写入，被 mac-chrome 内置，跑一遍确保幂等
python3 "$P/patch-kde-material.py"      "$OUT_TREE/resources/app" || fail "patch-kde-material 失败"
python3 "$P/patch-linux-identity.py"    "$OUT_TREE/resources/app" || fail "patch-linux-identity 失败"
python3 "$P/patch-fullscreen-reveal.py" "$OUT_TREE/resources/app" || fail "patch-fullscreen-reveal 失败"
ok "平台补丁完成"

FP="$OUT_TREE/resources/app/dsh/node_modules/node-addon-require-builtin-linux-x64-gnu/prebuilt/linux-x64-gnu-napi-v9.node"
python3 "$P/patch-fingerprint.py" "$FP" 2>&1 | sed 's/^/  /' || fail "patch-fingerprint 失败"

# 传绝对路径（脚本已支持），避免受当前工作目录影响。
"$B/install-image-worker.sh" "$OUT_TREE" x64 >/dev/null 2>&1 || fail "image-worker 安装失败"
grep -q 'dsh-image-worker/2' "$OUT_TREE/resources/image-worker/client.cjs" || fail "image-worker 客户端不是句柄租约版"
grep -q 'SOURCE_GONE' "$OUT_TREE/resources/image-worker/worker.cjs" || fail "image-worker worker 不是句柄租约版"
# facade 的版本号必须跟着真正的 sharp 走，否则诊断时看到的版本是假的。
FACADE_VER="$(python3 -c "import json;print(json.load(open('$OUT_TREE/resources/app/dsh/node_modules/sharp/package.json'))['version'])" 2>/dev/null || echo 缺失)"
NATIVE_SHARP_VER="$(python3 -c "import json;print(json.load(open('$OUT_TREE/resources/app/dsh/node_modules/.sharp-native-backup/sharp/package.json'))['version'])" 2>/dev/null || echo 缺失)"
[ "$FACADE_VER" = "$NATIVE_SHARP_VER" ] || fail "sharp facade 版本 $FACADE_VER ≠ 原生 sharp $NATIVE_SHARP_VER"
ok "Sharp 进程隔离已安装（句柄租约版）"

# 标记普查：三个静默补丁若不生效，这里会抓到
say "5b/8 补丁生效核验"
for marker in desktopResourcesRoot desktopIsPackaged linux-window-control; do
  grep -q "$marker" "$MAIN_JS" || fail "main.js 缺少标记 $marker"
done
# 托盘"重启"项：上游重构 DesktopTray 时锚点会静默失配，这里兜住
grep -q 'dsh-tray-restart' "$MAIN_JS" || fail "main.js 缺少托盘重启项标记 dsh-tray-restart"
grep -q 'dsh-mac-chrome' "$OUT_TREE/resources/app/lib/preload-app.cjs" || fail "mac-chrome 未注入 preload"
grep -q 'dsh-kde-material' "$OUT_TREE/resources/app/lib/preload-app.cjs" || fail "kde-material 未注入"
grep -q 'dsh-fullscreen-reveal' "$OUT_TREE/resources/app/lib/preload-app.cjs" || fail "fullscreen-reveal 未注入"
ok "全部标记在位"

# 图片链路回归：多图并发 + 四种格式 + 坏数据处理。旧版句柄缓存会在并发下
# 丢掉仍在途的源，Host 把它包装成 "Unsupported or malformed image data."。
say "5c/8 图片链路回归"
DSH_DESKTOP_RESOURCES_DIR="$OUT_TREE/resources" ELECTRON_RUN_AS_NODE=1 \
  timeout 180 "$OUT_TREE/deepseek-harness" "$B/image-worker-src/verify-image-worker.cjs" 2>&1 | sed 's/^/  /' \
  || fail "图片链路回归失败（image-worker 句柄租约或隔离失效）"
ok "图片链路回归通过"

# ── 6. 越层改动重放（O3/O4）──────────────────────────────────────────────
# O7（托盘重启项）不在这里：它是 patch-main 的第 9 项，已随第 5 步打上，
# 由 5b 的 dsh-tray-restart 标记核验。
say "6/8 重放安装目录层越层改动"
DSH_ROOT="$OUT_TREE/resources/app/dsh"
for patchfile in hide-model-scaffold-tags run-code-unknown-tool; do
  pf="$HOME/.dsh/patches/$patchfile.patch"
  [ -f "$pf" ] || { info "跳过 $patchfile（无补丁文件）"; continue; }
  if (cd "$DSH_ROOT" && patch -p1 --dry-run --silent < "$pf" >/dev/null 2>&1); then
    (cd "$DSH_ROOT" && patch -p1 --silent < "$pf") || fail "$patchfile 应用失败"
    ok "$patchfile 已重放"
  elif (cd "$DSH_ROOT" && patch -p1 --dry-run --reverse --silent < "$pf" >/dev/null 2>&1); then
    ok "$patchfile 已在位（幂等）"
  else
    info "!! $patchfile 锚点漂移，需人工适配（见 ~/.dsh/profiles/desktop/OVERRIDE-MANIFEST.md）"
    O3O4_NEEDS_WORK=1
  fi
done

# ── 7. 冒烟测试 ──────────────────────────────────────────────────────────
say "7/8 冒烟测试"
"$B/trim-app-tree.sh" "$OUT_TREE" >/dev/null 2>&1 || fail "静态 import 自检或裁剪失败"
info "静态 import 自检与裁剪完成"
python3 "$P/patch-quit-lifecycle.py" "$MAIN_JS" --check >/dev/null || fail "退出生命周期补丁校验失败"
python3 "$P/patch-diagnostics.py" "$MAIN_JS" --check >/dev/null || fail "诊断补丁校验失败"
node --check "$MAIN_JS" >/dev/null || fail "最终 main.js 语法检查失败"
python3 "$B/scripts/runtime-manifest.py" "$OUT_TREE/resources" --arch x64 || fail "Linux资源清单生成失败"
python3 "$B/scripts/runtime-manifest.py" "$OUT_TREE/resources" --arch x64 --check || fail "Linux资源清单校验失败"

NODE_BIN="$OUT_TREE/resources/runtime/primary-runtime/dependencies/node/bin/node"
SMOKE_UD="$(mktemp -d)"
info "启动测试（独立 userData，避免单实例锁）…"
( cd "$OUT_TREE" && env -u ELECTRON_RUN_AS_NODE timeout 75 ./deepseek-harness \
    --user-data-dir="$SMOKE_UD" > "$WORKTREE/smoke.log" 2>&1 ) &
SMOKE_PID=$!
for _ in $(seq 1 30); do
  sleep 2
  grep -q 'dsh web: http://' "$WORKTREE/smoke.log" && break
done
if grep -q 'dsh web: http://' "$WORKTREE/smoke.log"; then
  URL="$(grep -o 'dsh web: http://[^ ]*' "$WORKTREE/smoke.log" | head -1 | sed 's/dsh web: //')"
  ok "服务已起: ${URL%%\?*}"
  CODE="$(curl -s -o /dev/null -w '%{http_code}' "$URL" 2>/dev/null)"
  info "登录页 HTTP $CODE（303 表示 token 换 cookie，正常）"
  TOKEN_OK="$(curl -s -c "$SMOKE_UD/ck" -L -o "$SMOKE_UD/p.html" -w '%{http_code}' "$URL" 2>/dev/null)"
  [ "$TOKEN_OK" = 200 ] && ok "跟随重定向后 HTTP 200（页面 $(stat -c%s "$SMOKE_UD/p.html" 2>/dev/null) 字节）" ||
    info "!! 页面取回异常: HTTP $TOKEN_OK"
else
  pkill -f "$OUT_TREE/deepseek-harness" 2>/dev/null
  rm -rf "$SMOKE_UD"
  fail "启动测试失败，日志见 $WORKTREE/smoke.log"
fi
pkill -f "$OUT_TREE/deepseek-harness" 2>/dev/null; sleep 1
rm -rf "$SMOKE_UD"

# Agent 预设回归：标准/PTC/极简/cordis 必须全部 broken=(无)
if [ -f "$HOME/.dsh/tools/roster.mjs" ]; then
  info "Agent 预设回归…"
  ROSTER_OUT="$(DSH_HOME="$HOME/.dsh" timeout 150 "$NODE_BIN" "$HOME/.dsh/tools/roster.mjs" \
      "$OUT_TREE/resources/app/dsh" "$HOME/.dsh/profiles/desktop" 2>&1)"
  echo "$ROSTER_OUT" | grep -E '^  [a-z-]+: broken=' | sed 's/^/  /'
  if echo "$ROSTER_OUT" | grep -qE '^  (standard|ptc|minimal|cordis): broken=(?!\(无\)).+'; then
    fail "官方四预设存在 broken —— 通常是 dsh-sandbox-windows-acl 缺失或版本不符"
  fi
  if echo "$ROSTER_OUT" | grep -qE '^  .+: broken='; then
    BROKEN_ANY="$(echo "$ROSTER_OUT" | grep -E '^  .+: broken=' | grep -v '(无)')"
    [ -n "$BROKEN_ANY" ] && info "!! 非官方预设 broken（多为插件 peer 不匹配，见下）:
$BROKEN_ANY"
  fi
  ok "官方四预设全部正常"
else
  info "跳过 roster（~/.dsh/tools/roster.mjs 不存在）"
fi

# ── 8. 安装与切换 ────────────────────────────────────────────────────────
say "8/8 安装"
TARGET="$APPS/$NEW_VER-official"
if [ -e "$TARGET" ]; then
  BAK="$TARGET.rollback-$(date +%Y%m%d%H%M%S)"
  info "目标已存在，改名为回滚点: $(basename "$BAK")"
  mv "$TARGET" "$BAK"
fi
cp -a "$OUT_TREE" "$TARGET" || fail "复制到 $TARGET 失败"
ok "已安装 $TARGET ($(du -sh "$TARGET" | cut -f1))"

if [ "$SWITCH" = 1 ]; then
  PREV="$(readlink "$APPS/current" 2>/dev/null)"
  ( cd "$APPS" && ln -s "$NEW_VER-official" current.new && mv -Tf current.new current ) || fail "切换 current 失败"
  ok "current → $NEW_VER-official"
  [ -n "$PREV" ] && info "回滚命令: cd '$APPS' && ln -s '$PREV' current.new && mv -Tf current.new current"
else
  info "--keep：未切换 current，产物在 $TARGET"
fi

# 桌面项/启动器的版本号是手写描述，不会跟 current 软链走。不刷新的话，任务栏与
# 跳转列表会一直自称升级前的版本 —— 而它看上去像"没升级成功"。
say "8b/8 刷新桌面项与启动器版本号"
if [ -x "$B/refresh-desktop-entry.sh" ]; then
  "$B/refresh-desktop-entry.sh" "$NEW_VER" 2>&1 | sed 's/^/  /'
else
  info "跳过（refresh-desktop-entry.sh 不存在）"
fi

# 越层改动登记值随构建变化，更新后自检才不会误报
say "收尾：更新越层改动登记"
if [ -f "$HOME/.dsh/verify-overrides.sh" ]; then
  TS="$(date +%Y%m%dT%H%M%S)"
  CHAT="$TARGET/resources/app/dsh/node_modules/@deepseek-ai/dsh-client-ui-chat/lib/client.js"
  if [ -f "$CHAT" ]; then
    NEW_HASH="$(sha256sum "$CHAT" | cut -d' ' -f1)"
    sed -i "s/^O3_PATCHED=.*/O3_PATCHED=$NEW_HASH/" "$HOME/.dsh/verify-overrides.sh"
    info "O3_PATCHED 已更新为 $NEW_HASH"
  fi
  bash "$HOME/.dsh/verify-overrides.sh" 2>&1 | sed 's/^/  /'
fi

printf '\n\033[1m完成：%s → %s\033[0m\n' "${CUR_VER:-（全新）}" "$NEW_VER"
[ "${O3O4_NEEDS_WORK:-0}" = 1 ] && printf '\033[33m注意：O3/O4 有补丁需人工适配，见上。\033[0m\n'
info "重启应用生效：~/Applications/DSH Desktop/current/deepseek-harness"
