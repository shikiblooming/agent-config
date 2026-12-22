# agent-config

Claude Code と Codex の指示、設定、自作スキルをまとめて管理するリポジトリ。

## 構成と置き場所

| このリポジトリ | 置き場所 | 反映方法 |
| --- | --- | --- |
| `claude/CLAUDE.md` | `~/.claude/CLAUDE.md` | リンク |
| `claude/settings.json` | `~/.claude/settings.json` | リンク |
| `codex/AGENTS.md` | `~/.codex/AGENTS.md` | リンク |
| `codex/config.toml` | `~/.codex/config.toml` | 控えのみ。手で写す |
| `skills/<スキル名>/` | `~/.agents/skills/`（Codex）と `~/.claude/skills/`（Claude Code） | リンク |

`~/.codex/config.toml` は、アプリがこの PC 専用のパスなどを書き込むため、リンクせずに自分で選んだ設定だけを控える。

## 反映

```sh
./link.sh
```

内容が違うファイルは上書きせずに知らせる。差分を確認し、どちらかに揃えてから再実行する。

## スキルの追加

`skills/<スキル名>/SKILL.md` を作り、`./link.sh` を実行する。名前の変更や削除をしたときは、古いリンクを手で消す。

## このリポジトリに含めないもの

- 認証情報、API キー、履歴、セッション記録
- サードパーティ製のスキル。例: `natural-japanese` は `npx skills add coji/natural-japanese` で入れる
- `~/.claude/skills/synced` 配下: claude.ai から同期されるスキル
