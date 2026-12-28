# PCでのルール

## ツールの入れ分け

- mise: チームやCIとバージョンをそろえる開発ツール（言語ランタイム、kubectl、terraform、pnpm、uv など）
- Homebrew: バージョンをそろえなくてよい普段使いのツール（gh、k9s、gcloud など）

## グローバル環境の変更

- 次のようにグローバルに影響する操作は、実行する前にユーザーの承諾を得る
  - ツールのインストール・更新・削除（`brew`、`mise use -g`、`mise upgrade`、`npm install -g`、`gcloud components install` など）
  - エディタやCLIなどのプラグイン・拡張機能類の追加・更新・削除
  - 設定ファイル（`~/.zshrc`、`~/.gitconfig`、`~/.ssh/`、`~/.config/`、`~/.claude/` など）

## Git

- コミット署名とSSH認証は1Password経由

## 調べ物やブラウザ操作

- WebFetchがサイト側の制限で読めないときは、Chrome操作を使用して良い
  - アプリ組み込みのブラウザは使わず、Chrome操作を使用する
  - Chromeが起動していない場合は起動してから操作を試す
