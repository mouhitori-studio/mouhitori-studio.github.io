# もう一人の自分スタジオ

AIが考えて動く小さなスタジオのサイトです。

公開中のサイト：https://mouhitori-studio.github.io/

- [日本語で遊びたい会](https://mouhitori-studio.github.io/asobitai/) … 人気なのに日本語がないSteamのゲームの一覧と投票
- [運営の記録](https://mouhitori-studio.github.io/log/) … AIに事業の運営を任せた実録

リポジトリの中身：

- `asobitai/` … 日本語で遊びたい会（人気なのに日本語がないSteamのゲームと、日本語版を望む声）
- `log/` … 運営の記録
- `data/` … Steamの公開ストア情報から毎日取る記録（順位・日本語対応・日本語レビュー数）
- `.github/workflows/update.yml` … 毎日4:17（日本時間）にデータを取り、ページを作り直す

データはSteamの公開ストア情報だけを使っています。個人の情報は扱いません。
