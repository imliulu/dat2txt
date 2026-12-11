#!/usr/bin/env bash
# 按 lists.conf 从 geosite.dat / dlc.dat 导出域名清单
# 用法: scripts/export-lists.sh <geosite.dat> [lists.conf] [输出根目录]
set -euo pipefail

DAT=${1:?用法: $0 <geosite.dat> [lists.conf] [输出根目录]}
CONF=${2:-lists.conf}
OUTROOT=${3:-.}
ROOT=$(cd "$(dirname "$0")/.." && pwd)
CLI="$ROOT/dat2txt.py"

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

status=0
while read -r name cats _; do
  [[ -z "${name:-}" || "$name" == \#* ]] && continue
  if [[ -z "${cats:-}" ]]; then
    echo "::error::$CONF: '$name' 没有指定分类"; status=1; continue
  fi
  IFS=',' read -ra arr <<< "$cats"
  rm -rf "$tmp/out"
  if ! python3 -I "$CLI" -d "$DAT" export "${arr[@]}" -o "$tmp/out" -q; then
    echo "::error::$name: 导出失败（分类名是否正确？）"; status=1; continue
  fi
  merged="$tmp/$name.txt"
  : > "$merged"
  for c in "${arr[@]}"; do
    cat "$tmp/out/$(echo "$c" | tr '[:lower:]' '[:upper:]').TXT" >> "$merged"
  done
  awk '!seen[$0]++' "$merged" > "$merged.dedup"
  lines=$(wc -l < "$merged.dedup" | tr -d ' ')
  if [[ "$lines" -eq 0 ]]; then
    echo "::error::$name: 导出结果为空，跳过"; status=1; continue
  fi
  mkdir -p "$OUTROOT/$name"
  mv "$merged.dedup" "$OUTROOT/$name/$name.txt"
  echo "$name: $lines 个域名 <- $cats"
done < "$CONF"

exit $status
