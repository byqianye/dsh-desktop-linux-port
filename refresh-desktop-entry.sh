#!/usr/bin/env bash
# 把桌面项/启动器里的"上游版本号"刷新成当前装的版本。
#
# 为什么需要它：`~/.local/share/applications/dsh-desktop.desktop` 的 Comment 写着
# 「官方 DeepSeek Harness <版本> 的 Linux 重打包版」。这一行是描述，不是指针 ——
# Exec 走 `current/` 软链，升级后启动路径自动跟着走，唯独这句描述留在旧版本上，
# 于是应用在 KDE/Plasma 的跳转列表、任务栏提示里一直自称旧版本。
# 仓库里此前没有任何脚本生成这个文件，它是 11-04 手工写的，所以每次升级都不更新。
#
# 幂等：只替换那两行里的版本号，其余键（用户改过的 Exec、图标、分类）一律不动
# —— 那是用户环境，不是构建产物。
#
# 用法：
#   refresh-desktop-entry.sh              # 版本号取 current 的 package.json
#   refresh-desktop-entry.sh 0.2.2-rc.1   # 显式指定
#   refresh-desktop-entry.sh --check      # 只报告，不写
#
# 退出码：0 一致或已更新 / 1 有目标文件不存在 / 2 参数或取版本失败
set -uo pipefail

APPS="${DSH_APPS_DIR:-$HOME/Applications/DSH Desktop}"
DESKTOP_FILE="${DSH_DESKTOP_FILE:-${XDG_DATA_HOME:-$HOME/.local/share}/applications/dsh-desktop.desktop}"
LAUNCHER="${DSH_LAUNCHER:-$HOME/.local/bin/dsh-desktop}"

CHECK_ONLY=0
VER=""
for arg in "$@"; do
  case "$arg" in
    --check) CHECK_ONLY=1 ;;
    -h|--help) sed -n '2,20p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    -*) printf '未知参数: %s\n' "$arg" >&2; exit 2 ;;
    *) VER="$arg" ;;
  esac
done

if [[ -z "$VER" ]]; then
  VER="$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['version'])" \
        "$APPS/current/resources/app/dsh/package.json" 2>/dev/null)"
fi
if [[ -z "$VER" ]]; then
  printf 'error: 取不到版本号（%s 读不到），请显式传一个\n' \
    "$APPS/current/resources/app/dsh/package.json" >&2
  exit 2
fi
# 版本号会被塞进 sed 的替换侧，收窄字符集比转义引号更省事。
if [[ "$VER" =~ [^0-9A-Za-z.-] ]]; then
  printf 'error: 版本号含非预期字符: %s\n' "$VER" >&2
  exit 2
fi

changed=0
missing=0

# rewrite <文件> <描述> <sed 表达式>
rewrite() {
  local file="$1" label="$2" expr="$3"
  if [[ ! -f "$file" ]]; then
    printf 'skip  %s — 文件不存在（%s）\n' "$label" "$file"
    missing=1
    return
  fi
  local before after
  before="$(cat "$file")"
  after="$(printf '%s\n' "$before" | sed -E "$expr")"
  if [[ "$before" == "$after" ]]; then
    printf 'ok    %s — 已是 %s\n' "$label" "$VER"
    return
  fi
  if (( CHECK_ONLY )); then
    printf 'DRIFT %s — 版本号与 %s 不符\n' "$label" "$VER"
    changed=1
    return
  fi
  printf '%s\n' "$after" >"$file"
  printf 'write %s — 版本号 → %s\n' "$label" "$VER"
  changed=1
}

rewrite "$DESKTOP_FILE" "桌面项 Comment" \
  "s|^Comment=官方 DeepSeek Harness [^ ]+ 的 Linux 重打包版$|Comment=官方 DeepSeek Harness $VER 的 Linux 重打包版|"

rewrite "$LAUNCHER" "启动器注释" \
  "s|^# [0-9][^ ]*-official 起使用官方|# $VER-official 起使用官方|"

if (( CHECK_ONLY )); then
  if (( changed )); then
    printf '\n结论：有版本号过期，运行 %s 刷新。\n' "$0"
    exit 1
  fi
  printf '\n结论：版本号与 %s 一致。\n' "$VER"
  exit 0
fi

if (( changed )); then
  if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$(dirname "$DESKTOP_FILE")" 2>/dev/null \
      && printf 'ok    desktop 数据库已刷新\n'
  fi
fi
# 目标文件缺失属于"没做成"，不是"无需做"。
exit "$missing"
