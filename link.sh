#!/bin/sh
# このリポジトリの指示、設定、スキルを、各エージェントの置き場所にリンクする。
# 何度実行してもよい。内容が同じ通常ファイルはリンクに置き換え、内容が違うものは上書きしない。
set -eu
root=$(cd "$(dirname "$0")" && pwd -P)
status=0

link() {
  src=$1 dest=$2
  mkdir -p "$(dirname "$dest")"
  if [ -L "$dest" ] && [ "$(readlink "$dest")" = "$src" ]; then
    echo "済み: $dest"
  elif [ ! -e "$dest" ] && [ ! -L "$dest" ]; then
    ln -s "$src" "$dest"
    echo "作成: $dest"
  elif [ -f "$dest" ] && [ ! -L "$dest" ] && [ -f "$src" ] && cmp -s "$src" "$dest"; then
    ln -sf "$src" "$dest"
    echo "置き換え: $dest"
  else
    echo "スキップ（内容が違うか、別のものがあります）: $dest" >&2
    status=1
  fi
}

link "$root/claude/CLAUDE.md" "$HOME/.claude/CLAUDE.md"
link "$root/claude/settings.json" "$HOME/.claude/settings.json"
link "$root/codex/AGENTS.md" "$HOME/.codex/AGENTS.md"

for file in "$root"/skills/*/SKILL.md; do
  [ -f "$file" ] || continue
  dir=$(dirname "$file")
  name=$(basename "$dir")
  link "$dir" "$HOME/.agents/skills/$name"
  link "$dir" "$HOME/.claude/skills/$name"
done
exit $status
