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
#   upgrade-dsh.sh --rebuild       # 同版本也重新构建（载荷或工具链更新）
#   upgrade-dsh.sh --build-only    # 清单校验后退出，不启动、不安装、不刷新桌面项
#
# 退出码: 0 成功 / 1 失败 / 2 无需升级
set -uo pipefail

B="$(cd "$(dirname "$0")" && pwd)"
APPS="$HOME/Applications/DSH Desktop"
DMG_URL="https://download.deepseek.com/desktop/dsh-latest-macos-arm64.dmg"
DL="$B/dl"
OTHERS="$B/others"
WORKTREE="${DSH_WORK_DIR:-$B/work}"
LOG_PREFIX="[upgrade]"
UPSTREAM_REMOTE="${DSH_UPSTREAM_REMOTE:-upstream}"
if ! git -C "$B" remote get-url "$UPSTREAM_REMOTE" >/dev/null 2>&1; then
  UPSTREAM_REMOTE="${DSH_FALLBACK_REMOTE:-origin}"
fi

MODE=upgrade
DMG_SRC=""
SWITCH=1
REBUILD=0
BUILD_ONLY=0

while [ $# -gt 0 ]; do
  case "$1" in
    --check) MODE=check; shift ;;
    --dmg) DMG_SRC="${2:?--dmg 需要路径}"; shift 2 ;;
    --keep) SWITCH=0; shift ;;
    --rebuild) REBUILD=1; shift ;;
    --build-only) BUILD_ONLY=1; shift ;;
    -h|--help) sed -n '2,30p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "未知参数: $1" >&2; exit 1 ;;
  esac
done

say()  { printf '\n\033[1m== %s\033[0m\n' "$*"; }
info() { printf '%s %s\n' "$LOG_PREFIX" "$*"; }
fail() { printf '\033[31m%s ✗ %s\033[0m\n' "$LOG_PREFIX" "$*" >&2; exit 1; }
ok()   { printf '  \033[32m✓\033[0m %s\n' "$*"; }

if [ "$MODE" = check ] && { [ "$REBUILD" = 1 ] || [ "$BUILD_ONLY" = 1 ]; }; then
  fail "--check 与 --rebuild/--build-only 冲突"
fi

# ── 1. 取 dmg 并确认版本 ──────────────────────────────────────────────────
say "1/8 获取官方 dmg"

cached_dmg_version() {
  [ -f "$1" ] || return 1
  7z l "$1" 2>/dev/null | sed -nE 's/.*DeepSeek Harness ([0-9A-Za-z._-]+)-arm64\/?$/\1/p' | tail -1
}

if [ -n "$DMG_SRC" ]; then
  DMG="$DMG_SRC"
  info "使用指定 dmg: $DMG"
  [ -f "$DMG" ] || fail "dmg 不存在: $DMG"
else
  DMG="$OTHERS/dsh-latest-macos-arm64.dmg"
  HDRS="$(curl -sSIL --max-time 30 "$DMG_URL")"
  header_rc=$?
  remote_status="$(printf '%s\n' "$HDRS" | tr -d '\r' | awk 'tolower($1) ~ /^http/ {code=$2} END{print code}')"
  remote_len="$(printf '%s\n' "$HDRS" | awk 'tolower($1)=="content-length:"{print $2}' | tr -d '\r' | tail -1)"
  remote_ver="$(printf '%s\n' "$HDRS" | tr -d '\r' |
    sed -nE 's/.*filename="?deepseek-harness-([0-9A-Za-z._-]+)-mac-arm64\.dmg"?.*/\1/p' | tail -1)"
  remote_valid=0
  if [ "$header_rc" = 0 ] && [[ "$remote_status" =~ ^2[0-9][0-9]$ ]] && [ -n "$remote_ver" ]; then
    remote_valid=1
  fi
  local_len=0
  cached_ver=""
  if [ "$MODE" != check ] && [ -f "$DMG" ]; then
    local_len="$(stat -c%s "$DMG")"
    cached_ver="$(cached_dmg_version "$DMG" || true)"
  fi

  if [ "$MODE" = check ] && [ "$remote_valid" = 1 ]; then
    # --check is a metadata-only operation: compare the official filename version,
    # never download/extract or infer upstream freshness from an old local cache.
    info "远端版号: $remote_ver（远端 ${remote_len:-未知} 字节；未下载或检查本地 dmg）"
    REMOTE_ONLY_VER="$remote_ver"
  elif [ "$MODE" = check ]; then
    fail "无法确认官方远端版本（HTTP ${remote_status:-未知}，curl 退出 $header_rc）；未使用本地缓存推断最新版本"
  elif [ "$remote_valid" = 1 ] && [ -f "$DMG" ] &&
       [ -n "$remote_len" ] && [ "$remote_len" = "$local_len" ] &&
       [ "$cached_ver" = "$remote_ver" ]; then
    info "本地 dmg 版本与官方一致（$remote_ver，${local_len} 字节），跳过下载"
  elif [ "$remote_valid" = 0 ] && [ -f "$DMG" ]; then
    info "无法确认远端版本（HTTP ${remote_status:-未知}，curl 退出 $header_rc）；使用缓存 dmg $cached_ver，不宣称为最新"
  else
    [ "$remote_valid" = 1 ] || fail "无法确认官方远端版本，且没有可用的本地 dmg"
    mkdir -p "$OTHERS"
    info "官方 dmg 缓存不匹配（缓存 ${cached_ver:-无}/${local_len} 字节 → 远端 $remote_ver/${remote_len:-未知} 字节），下载中…"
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

mkdir -p "$DL" "$OTHERS" "$WORKTREE"

# 解包目录名自带版本，用它判定版本
EXTRACT="$WORKTREE/dmg"
rm -rf "$EXTRACT"; mkdir -p "$EXTRACT"
7z x -o"$EXTRACT" -y "$DMG" >/dev/null 2>&1 || fail "7z 解包 dmg 失败"
APP_DIR="$(find "$EXTRACT" -maxdepth 1 -type d -name 'DeepSeek Harness *' | head -1)"
[ -n "$APP_DIR" ] || fail "dmg 里找不到 'DeepSeek Harness *' 目录"
NEW_VER="$(basename "$APP_DIR" | sed -E 's/^DeepSeek Harness (.*)-arm64$/\1/')"
RES="$APP_DIR/DeepSeek Harness.app/Contents/Resources"
[ -d "$RES" ] || fail "找不到 app 的 Resources 目录"
RELEASE_INFO="$(python3 "$B/scripts/runtime-inputs.py" inspect-release --resources "$RES")" ||
  fail "读取官方 runtime 元数据失败"
read -r PAYLOAD_VER ELECTRON_VER NODE_VER PYTHON_VER PNPM_VER < <(
  printf '%s\n' "$RELEASE_INFO" | python3 -c 'import json,sys; d=json.load(sys.stdin); print(d["desktop"], d["electron"], d["node"], d["python"], d["pnpm"])'
)
[ "$NEW_VER" = "$PAYLOAD_VER" ] || fail "DMG 目录版本 $NEW_VER ≠ runtime.json 版本 $PAYLOAD_VER"
ELECTRON_ARCHIVE="$DL/electron-${ELECTRON_VER}-linux-x64.zip"
DSH_BUILD_ID="${DSH_BUILD_ID:-$(date -u +%Y%m%dT%H%M%SZ)}"
ok "上游版本: $NEW_VER（Electron $ELECTRON_VER / Node $NODE_VER / Python $PYTHON_VER / pnpm $PNPM_VER）"

if [ "$NEW_VER" = "$CUR_VER" ] && [ "$MODE" = upgrade ] && [ "$REBUILD" = 0 ]; then
  info "已安装相同版本；载荷或工具链更新时使用 --rebuild 重建"
  exit 2
fi
if [ "$MODE" = check ]; then
  toolchain_check
  if [ "$NEW_VER" = "$CUR_VER" ]; then
    if [ -n "$DMG_SRC" ]; then
      info "指定本地 DMG 与当前安装版本一致（$CUR_VER）；未检查远端更新状态"
    else
      ok "已是最新: $CUR_VER"
    fi
    exit 2
  fi
  if [ -n "$DMG_SRC" ]; then
    info "指定本地 DMG 版本可用: $CUR_VER → $NEW_VER（未检查远端更新状态）"
  else
    info "可升级: $CUR_VER → $NEW_VER"
  fi
  exit 0
fi

say "2/8 校验 Linux 原生模块与 runtime 缓存"

# ── 3. 展开应用树 ────────────────────────────────────────────────────────
say "3/8 展开应用载荷"
OUT_TREE="$B/out-$NEW_VER"
rm -rf "$OUT_TREE"; mkdir -p "$OUT_TREE/resources"
python3 "$B/scripts/extract-asar.py" "$RES/app.asar" "$OUT_TREE/resources/app" || fail "asar 展开失败"
python3 "$B/scripts/runtime-inputs.py" verify-cache \
  --resources "$RES" --app-tree "$OUT_TREE/resources/app" --cache-dir "$DL" --arch x64 ||
  fail "Linux runtime / Electron / 原生模块缓存与官方载荷不匹配"

# Electron 骨架
[ -f "$ELECTRON_ARCHIVE" ] || fail "缺少 $ELECTRON_ARCHIVE"
(cd "$OUT_TREE" && unzip -oq "$ELECTRON_ARCHIVE" && mv electron deepseek-harness && rm -f resources/default_app.asar) ||
  fail "Electron 骨架铺设有误"
ok "Electron 骨架就绪"

# ── 4. 平台运行载荷与原生模块 ─────────────────────────────────────────────
say "4/8 平台适配"

"$B/swap-native-linux.sh" "$OUT_TREE/resources/app" "$DL/linux-x64" x64 || fail "原生模块替换失败"
# dsh-sandbox-windows-acl 是 dsh-sandbox-local 的静态 import，版本必须严格跟随。
# 旧版脚本只在「缺失」时补装，dmg 里带着旧版本时会静默留下版本不符。
ACL_VER="$(python3 -c "import json;print(json.load(open('$OUT_TREE/resources/app/dsh/node_modules/@deepseek-ai/dsh-sandbox-windows-acl/package.json'))['version'])" 2>/dev/null || echo 缺失)"
SBOX_VER="$(python3 -c "import json;print(json.load(open('$OUT_TREE/resources/app/dsh/node_modules/@deepseek-ai/dsh-sandbox-local/package.json'))['version'])" 2>/dev/null || echo 缺失)"
[ "$ACL_VER" = "$SBOX_VER" ] || fail "dsh-sandbox-windows-acl 版本 $ACL_VER ≠ dsh-sandbox-local $SBOX_VER"
ok "sandbox-acl 版本对齐（$ACL_VER）"

# 以现有 Linux runtime 为底，按本次 DMG 的版本元数据替换 Node 与 pypdf。
R_TARGET="$OUT_TREE/resources/runtime"
mkdir -p "$R_TARGET"
cp -a "$RES/runtime/office-skills" "$RES/runtime/cli" "$RES/runtime/versions.json" "$R_TARGET/" 2>/dev/null
mkdir -p "$R_TARGET/bin"; cp -a "$RES/runtime/bin/." "$R_TARGET/bin/" 2>/dev/null
if [ -d "$APPS/current/resources/runtime/primary-runtime" ]; then
  cp -a "$APPS/current/resources/runtime/primary-runtime" "$R_TARGET/" || fail "runtime 复用失败"
else
  fail "找不到可复用的 primary-runtime，请按文档 §3.3 准备"
fi
python3 "$B/scripts/runtime-inputs.py" prepare-runtime \
  --official-primary "$RES/runtime/primary-runtime" \
  --linux-primary "$R_TARGET/primary-runtime" \
  --target "$R_TARGET/primary-runtime" \
  --node-archive "$DL/node-v${NODE_VER}-linux-x64.tar.xz" \
  --app-version "$NEW_VER" --arch x64 || fail "primary-runtime 与官方版本不兼容"
ok "primary-runtime → $NEW_VER / linux / x64"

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
# 关于页版本标记：同版本重打包后两套安装的界面版本号一模一样，分不出在跑哪一份。
# 只加 semver build metadata（+linux.<构建戳>），上游版本字段一律不动 ——
# 更新策略读的是 desktop-runtime.json 的 release.version，不受这里影响。
apply_or_die "patch-version-label" python3 "$P/patch-version-label.py" "$OUT_TREE/resources/app" "$DSH_BUILD_ID"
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
# Keep the standard executable path stable while routing Electron and its Node-mode
# image-worker/Host children through a path-safe LD_PRELOAD alias.
"$B/scripts/install-netlink-guard.sh" "$OUT_TREE" x64 --launcher || fail "netlink 退避守卫安装失败"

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
# 关于页版本标记：上游改文案时锚点会静默失配，这里兜住
SETTINGS_CLIENT="$OUT_TREE/resources/app/dsh/node_modules/@deepseek-ai/dsh-client-ui-settings-general/lib/client.js"
grep -q '+linux.' "$SETTINGS_CLIENT" || fail "关于页版本标记未写入"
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
  elif [ "$patchfile" = "hide-model-scaffold-tags" ] &&
       python3 "$P/patch-hide-model-scaffold-tags.py" \
         "$DSH_ROOT/node_modules/@deepseek-ai/dsh-client-ui-chat/lib/client.js" "$NEW_VER"; then
    ok "$patchfile 已按 DSH $NEW_VER 结构适配重放"
  else
    info "!! $patchfile 锚点漂移，需人工适配（见 ~/.dsh/profiles/desktop/OVERRIDE-MANIFEST.md）"
    O3O4_NEEDS_WORK=1
  fi
done

# A build-only run may produce an inspectable tree, but an unresolved user
# overlay must never flow into smoke/install even with --keep (which still copies).
if [ "${O3O4_NEEDS_WORK:-0}" = 1 ] && [ "$BUILD_ONLY" = 0 ]; then
  fail "O3/O4 覆盖锚点未适配；拒绝启动、安装或切换 current，请先完成隔离验证"
fi

# ── 7. 冒烟测试 ──────────────────────────────────────────────────────────
say "7/8 冒烟测试"
"$B/trim-app-tree.sh" "$OUT_TREE" >/dev/null 2>&1 || fail "静态 import 自检或裁剪失败"
info "静态 import 自检与裁剪完成"
python3 "$P/patch-quit-lifecycle.py" "$MAIN_JS" --check >/dev/null || fail "退出生命周期补丁校验失败"
python3 "$P/patch-diagnostics.py" "$MAIN_JS" --check >/dev/null || fail "诊断补丁校验失败"
node --check "$MAIN_JS" >/dev/null || fail "最终 main.js 语法检查失败"
python3 "$B/scripts/runtime-manifest.py" "$OUT_TREE/resources" --arch x64 || fail "Linux资源清单生成失败"
python3 "$B/scripts/runtime-manifest.py" "$OUT_TREE/resources" --arch x64 --check || fail "Linux资源清单校验失败"

if [ "$BUILD_ONLY" = 1 ]; then
  info "--build-only：构建与清单校验完成，产物在 $OUT_TREE；尚未启动或安装"
  exit 0
fi

info "启动测试（独立 HOME/DSH_HOME/userData）…"
python3 "$B/scripts/smoke-tree.py" "$OUT_TREE" --work "$WORKTREE" || fail "启动测试失败，日志见 $WORKTREE/smoke.log"

# ── 8. 安装与切换 ────────────────────────────────────────────────────────
say "8/8 安装"
TARGET="$APPS/$NEW_VER-official"
if [ -e "$TARGET" ]; then
  TARGET="$(mktemp -d "$APPS/$NEW_VER-official.rebuild-XXXXXX")" || fail "创建同版安装目录失败"
  info "保留现有目录，同版重建安装到: $(basename "$TARGET")"
else
  mkdir "$TARGET" || fail "创建安装目录失败"
fi
cp -a "$OUT_TREE/." "$TARGET/" || fail "复制到 $TARGET 失败"
python3 "$B/scripts/runtime-manifest.py" "$TARGET/resources" --arch x64 --check || fail "安装副本清单校验失败"
ok "已安装 $TARGET ($(du -sh "$TARGET" | cut -f1))"

if [ "$SWITCH" = 1 ]; then
  PREV="$(readlink "$APPS/current" 2>/dev/null)"
  ( cd "$APPS" && ln -s "$(basename "$TARGET")" "current.new.$$" && mv -Tf "current.new.$$" current ) || fail "切换 current 失败"
  ok "current → $(basename "$TARGET")"
  [ -n "$PREV" ] && info "回滚命令: cd '$APPS' && ln -s '$PREV' current.new && mv -Tf current.new current"
else
  info "--keep：未切换 current，产物在 $TARGET"
fi

# 桌面项/启动器的版本号是手写描述，不会跟 current 软链走。不刷新的话，任务栏与
# 跳转列表会一直自称升级前的版本 —— 而它看上去像"没升级成功"。
say "8b/8 刷新桌面项与启动器版本号"
if [ "$SWITCH" = 1 ]; then
  if [ -x "$B/refresh-desktop-entry.sh" ]; then
    "$B/refresh-desktop-entry.sh" "$NEW_VER" 2>&1 | sed 's/^/  /'
  else
    info "跳过（refresh-desktop-entry.sh 不存在）"
  fi
else
  info "--keep：current 未切换，不刷新桌面项或启动器版本号"
fi

# 越层改动登记值随构建变化，更新后自检才不会误报。
# --keep 安装尚未激活，不能把登记指向未激活的构建树。
say "收尾：更新越层改动登记"
if [ "$SWITCH" = 1 ] && [ -f "$HOME/.dsh/verify-overrides.sh" ]; then
  CHAT="$TARGET/resources/app/dsh/node_modules/@deepseek-ai/dsh-client-ui-chat/lib/client.js"
  if [ -f "$CHAT" ]; then
    NEW_HASH="$(sha256sum "$CHAT" | cut -d' ' -f1)"
    sed -i "s/^O3_PATCHED=.*/O3_PATCHED=$NEW_HASH/" "$HOME/.dsh/verify-overrides.sh"
    info "O3_PATCHED 已更新为 $NEW_HASH"
  fi
  bash "$HOME/.dsh/verify-overrides.sh" 2>&1 | sed 's/^/  /'
elif [ "$SWITCH" = 0 ] && [ -f "$HOME/.dsh/verify-overrides.sh" ]; then
  info "--keep：current 未切换，跳过活动安装的覆盖登记更新"
fi

printf '\n\033[1m完成：%s → %s\033[0m\n' "${CUR_VER:-（全新）}" "$NEW_VER"
[ "${O3O4_NEEDS_WORK:-0}" = 1 ] && printf '\033[33m注意：O3/O4 有补丁需人工适配，见上。\033[0m\n'
info "重启应用生效：~/Applications/DSH Desktop/current/deepseek-harness"
