# punipuni-kako-lite

公開過去ログ板 https://bbs.punipuni.eu/kakovaporeon/ （約9万スレ、subject.txt 約5.9MB）から
原神スレの最新100件だけをミラーした軽量版。5ch専用ブラウザ（twinkle等）に外部板として登録して読むためのもの。

- 板URL: https://yyrtjhgjj-byte.github.io/punipuni-kako-lite/
- `subject.txt` は原神スレ最新100行（約4.5KB）、Shift_JISのまま無変換
- `dat/<id>.dat` も無変換ミラー（100件から外れたdatは削除）
- GitHub Actions が5分ごとに更新（新規datだけ取得）。公開リポジトリなのでActions利用は無料枠内
- サイトは `gh-pages` ブランチに単一コミットをamend＋force pushで上書き公開（履歴・容量が増え続けない）
- 更新が失敗したら `mirror update failing` というIssueを作成（既に開いていればそこにコメント）して所有者に通知
- 読み取り専用。書き込みは元板でどうぞ
