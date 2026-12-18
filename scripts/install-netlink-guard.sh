#!/bin/bash
# Build and install the netlink retry-backoff guard into one application tree.
#   install-netlink-guard.sh <out-x64|out-arm64|absolute-tree> <x64|arm64>
set -euo pipefail
B="$(cd "$(dirname "$0")/.." && pwd)"
TREE="${1:?用法: install-netlink-guard.sh <tree> <x64|arm64> [--launcher]}"
ARCH="${2:?用法: install-netlink-guard.sh <tree> <x64|arm64> [--launcher]}"
INSTALL_LAUNCHER=0
for option in "${@:3}"; do
  case "$option" in
    --launcher) INSTALL_LAUNCHER=1 ;;
    *) echo "未知参数: $option" >&2; exit 2 ;;
  esac
done
case "$TREE" in
  /*) OUT="$TREE" ;;
  *)  OUT="$B/$TREE" ;;
esac
case "$ARCH" in
  x64)
    CC_BIN="${CC_X64:-${CC:-cc}}"
    WANT='x86-64'
    ;;
  arm64)
    if [ "$(uname -m)" = aarch64 ]; then
      CC_BIN="${CC_ARM64:-${CC:-cc}}"
    else
      CC_BIN="${CC_ARM64:-aarch64-linux-gnu-gcc}"
    fi
    WANT='ARM aarch64'
    ;;
  *) echo "未知架构: $ARCH（应为 x64 或 arm64）" >&2; exit 1 ;;
esac
command -v "$CC_BIN" >/dev/null 2>&1 || {
  echo "找不到 $ARCH C 编译器: $CC_BIN（可用 CC_X64 / CC_ARM64 指定）" >&2
  exit 1
}
[ -d "$OUT/resources" ] || { echo "找不到应用 resources 目录: $OUT/resources" >&2; exit 1; }
if [ "$INSTALL_LAUNCHER" = 1 ]; then
  if [ -e "$OUT/deepseek-harness.bin" ]; then
    [ -x "$OUT/deepseek-harness.bin" ] &&
      grep -Fq 'DSH_NETLINK_GUARDED_LAUNCHER' "$OUT/deepseek-harness" 2>/dev/null || {
        echo "已有 deepseek-harness.bin，但没有匹配的受守卫 launcher" >&2; exit 1;
      }
  elif [ ! -x "$OUT/deepseek-harness" ]; then
    echo "找不到可执行文件: $OUT/deepseek-harness" >&2
    exit 1
  fi
fi

DEST_DIR="$OUT/resources/netlink-guard"
DEST="$DEST_DIR/libdsh-netlink-guard.so"
SRC="$B/netlink-guard/netlink_guard.c"
mkdir -p "$DEST_DIR"
TMP="$DEST.tmp.$$"
trap 'rm -f "$TMP"' EXIT
"$CC_BIN" -std=c11 -O2 -fPIC -shared -pthread \
  -Wall -Wextra -Werror -Wl,--no-undefined -Wl,-z,relro,-z,now \
  "$SRC" -ldl -o "$TMP"
GOT="$(file -b "$TMP")"
case "$GOT" in
  *"$WANT"*) ;;
  *) echo "编译产物架构错误：期望 $WANT，实际 $GOT" >&2; exit 1 ;;
esac
chmod 755 "$TMP"
mv -f "$TMP" "$DEST"
trap - EXIT
printf '  ✓ netlink 退避守卫: %s (%s)\n' "$DEST" "$WANT"

if [ "$INSTALL_LAUNCHER" = 1 ]; then
  ENTRY="$OUT/deepseek-harness"
  BINARY="$OUT/deepseek-harness.bin"
  if [ ! -e "$BINARY" ]; then
    mv "$ENTRY" "$BINARY"
  fi
  WRAPPER_TMP="$ENTRY.tmp.$$"
  trap 'rm -f "$WRAPPER_TMP"' EXIT
  cat > "$WRAPPER_TMP" <<'LAUNCHER'
#!/bin/bash
# DSH_NETLINK_GUARDED_LAUNCHER
set -euo pipefail
APP_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
ELECTRON="$APP_DIR/deepseek-harness.bin"
[ -x "$ELECTRON" ] || { echo "missing Electron binary: $ELECTRON" >&2; exit 1; }
if [ "${DSH_NETLINK_GUARD:-1}" != 0 ]; then
  GUARD="$APP_DIR/resources/netlink-guard/libdsh-netlink-guard.so"
  [ -r "$GUARD" ] || { echo "missing netlink guard: $GUARD" >&2; exit 1; }
  USER_ID="$(id -u)"
  RUNTIME_BASE="${XDG_RUNTIME_DIR:-/run/user/$USER_ID}"
  case "$RUNTIME_BASE" in *[[:space:]:]*) RUNTIME_BASE="/run/user/$USER_ID" ;; esac
  [ -d "$RUNTIME_BASE" ] && [ ! -L "$RUNTIME_BASE" ] &&
    [ "$(stat -c '%u:%a' "$RUNTIME_BASE")" = "$USER_ID:700" ] || {
      echo "unsafe or unavailable XDG runtime directory: $RUNTIME_BASE" >&2; exit 1;
    }
  # Keep one short, no-space alias in the session runtime for Electron/Node-mode
  # descendants; the desktop session manager removes it with XDG_RUNTIME_DIR.
  CACHE_DIR="$RUNTIME_BASE/dsh-netlink-guard"
  [ ! -L "$CACHE_DIR" ] || { echo "refusing symlink guard cache: $CACHE_DIR" >&2; exit 1; }
  mkdir -m 700 -p "$CACHE_DIR"
  chmod 700 "$CACHE_DIR"
  [ "$(stat -c '%u' "$CACHE_DIR")" = "$USER_ID" ] || {
    echo "guard cache is not owned by current user: $CACHE_DIR" >&2; exit 1;
  }
  GUARD_KEY="$( { printf '%s\n' "$GUARD"; sha256sum "$GUARD"; } | sha256sum | cut -c1-16)"
  GUARD_ALIAS="$CACHE_DIR/$GUARD_KEY.so"
  if [ -L "$GUARD_ALIAS" ]; then
    [ "$(readlink "$GUARD_ALIAS")" = "$GUARD" ] || {
      echo "guard cache alias points to another installation: $GUARD_ALIAS" >&2; exit 1;
    }
  elif [ -e "$GUARD_ALIAS" ]; then
    echo "refusing non-symlink guard cache entry: $GUARD_ALIAS" >&2
    exit 1
  else
    ln -s "$GUARD" "$GUARD_ALIAS" 2>/dev/null ||
      [ "$(readlink "$GUARD_ALIAS")" = "$GUARD" ] || {
        echo "cannot create guard cache alias: $GUARD_ALIAS" >&2; exit 1;
      }
  fi
  CURRENT_PRELOAD="${LD_PRELOAD:-}"
  NORMALIZED_PRELOAD="${CURRENT_PRELOAD//:/ }"
  case " $NORMALIZED_PRELOAD " in
    *" $GUARD_ALIAS "*) ;;
    *) LD_PRELOAD="$GUARD_ALIAS${CURRENT_PRELOAD:+:$CURRENT_PRELOAD}" ;;
  esac
  export LD_PRELOAD
fi
exec "$ELECTRON" "$@"
LAUNCHER
  chmod 755 "$WRAPPER_TMP"
  mv -f "$WRAPPER_TMP" "$ENTRY"
  trap - EXIT
  printf '  ✓ Electron launcher 已接入 netlink 守卫: %s\n' "$ENTRY"
fi
