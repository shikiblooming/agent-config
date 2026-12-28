# agent-config

Claude Code の指示、設定、自作スキルをまとめて管理するリポジトリ。

## 構成と置き場所

| このリポジトリ | 置き場所 | PC | クラウド |
| --- | --- | --- | --- |
| `claude/CLAUDE.md` | `~/.claude/CLAUDE.md` | リンク | コピー |
| `claude/rules/desktop.md` | `~/.claude/rules/desktop.md` | リンク | - |
| `claude/rules/cloud.md` | `~/.claude/rules/cloud.md` | - | コピー |
| `claude/settings.json` | `~/.claude/settings.json` | リンク | コピー |
| `skills/<スキル名>/` | `~/.claude/skills/` | リンク | コピー |

共通のルールは`CLAUDE.md`に、片方だけのルールは`rules/`に書く。

## 反映

### PC

```sh
./link.sh
```

内容が違うファイルは上書きせずに知らせる。差分を確認し、どちらかに揃えてから再実行する。

### クラウド

環境のセットアップスクリプトが`main`の内容をコピーする。結果はしばらくキャッシュされるので、変更がすぐに反映されないことがある。

## スキル

| スキル | 内容 | 必要なもの |
| --- | --- | --- |
| `apple-calendar` | Appleカレンダーの予定を読む | `uv`、環境変数`CALENDAR_URL`（2つ目からは`CALENDAR_URL_2`、`CALENDAR_URL_3`…） |

環境変数の値はこのリポジトリに書かず、PCとクラウドの環境にそれぞれ設定する。

### 追加

`skills/<スキル名>/SKILL.md` を作り、`./link.sh` を実行する。名前の変更や削除をしたときは、古いリンクを手で消す。

## このリポジトリに含めないもの

公開リポジトリなので、個人的なことも書かない。

- 認証情報、API キー、履歴、セッション記録
- サードパーティ製のスキル。例: `natural-japanese` は `npx skills add coji/natural-japanese` で入れる
- `~/.claude/skills/synced` 配下: claude.ai から同期されるスキル
