# punipuni-kako-lite

公開過去ログ板 https://bbs.punipuni.eu/kakovaporeon/ （約9万スレ、subject.txt 約5.9MB）の
最新500スレだけをミラーした軽量版。5ch専用ブラウザ（twinkle等）に外部板として登録して読むためのもの。

- 板URL: https://yyrtjhgjj-byte.github.io/punipuni-kako-lite/
- `subject.txt` は先頭500行（約32KB）、Shift_JISのまま無変換
- `dat/<id>.dat` も無変換ミラー
- GitHub Actions が30分ごとに更新（新規datだけ取得、古いdatは削除）
- サイトは `gh-pages` ブランチに単一コミットで上書き公開（履歴肥大化防止）
- 読み取り専用。書き込みは元板でどうぞ

注意: 現在の自動更新はローカル定期ジョブ（30分ごと、`update.sh`）で回している。
GitHub Actions版は `docs/github-actions-update.yml.txt` に用意済みだが、
ghトークンに `workflow` スコープがないため未投入（`gh auth refresh -s workflow` 後、
`.github/workflows/update.yml` として置けば移行可能）。
