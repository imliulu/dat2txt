#!/usr/bin/env bash
# 按 lists.conf 从 geosite.dat / dlc.dat 导出域名清单
# 用法:
#   scripts/export-lists.sh <geosite.dat> [lists.conf] [输出根目录]   导出
#   scripts/export-lists.sh --paths [lists.conf]                       只打印各清单的输出路径
set -euo pipefail

# 输出名 -> 输出路径: 带 / 时当作路径（cn/china-list -> cn/china-list.txt），否则 <名>/<名>.txt
out_path() {
  if [[ "$1" == */* ]]; then echo "$1.txt"; else echo "$1/$1.txt"; fi
}

# 逐行读取配置，跳过空行和注释
read_conf() {
  local name cats rest
  while read -r name cats rest; do
    [[ -z "${name:-}" || "$name" == \#* ]] && continue
    echo "$name ${cats:-}"
  done < "$1"
}

if [[ "${1:-}" == "--paths" ]]; then
  read_conf "${2:-lists.conf}" | while read -r name _; do out_path "$name"; done
  exit 0
fi

DAT=${1:?用法: $0 <geosite.dat> [lists.conf] [输出根目录]}
CONF=${2:-lists.conf}
OUTROOT=${3:-.}
ROOT=$(cd "$(dirname "$0")/.." && pwd)
CLI="$ROOT/dat2txt.py"

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

status=0
while read -r name cats; do
  if [[ -z "${cats:-}" ]]; then
    echo "::error::$CONF: '$name' 没有指定分类"; status=1; continue
  fi
  if [[ "$name" == /* || "$name" == *..* ]]; then
    echo "::error::$CONF: '$name' 必须是相对路径，且不能包含 .."; status=1; continue
  fi
  IFS=',' read -ra arr <<< "$cats"
  rm -rf "$tmp/out"
  if ! python3 -I "$CLI" -d "$DAT" export "${arr[@]}" -o "$tmp/out" -q; then
    echo "::error::$name: 导出失败（分类名是否正确？）"; status=1; continue
  fi
  merged="$tmp/merged.txt"
  : > "$merged"
  for c in "${arr[@]}"; do
    cat "$tmp/out/$(echo "$c" | tr '[:lower:]' '[:upper:]').TXT" >> "$merged"
  done
  awk '!seen[$0]++' "$merged" > "$merged.dedup"
  lines=$(wc -l < "$merged.dedup" | tr -d ' ')
  if [[ "$lines" -eq 0 ]]; then
    echo "::error::$name: 导出结果为空，跳过"; status=1; continue
  fi
  dest="$OUTROOT/$(out_path "$name")"
  mkdir -p "$(dirname "$dest")"
  mv "$merged.dedup" "$dest"
  echo "$name: $lines 个域名 <- $cats -> $(out_path "$name")"
done < <(read_conf "$CONF")

exit $status
