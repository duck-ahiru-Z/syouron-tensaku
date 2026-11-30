# 受験生向け 小論文添削システム

課題文と小論文を入力し、Geminiによる採点・添削・改善案を確認するStreamlitアプリです。画像からの文字読み取りにも対応します。

## 使い方

1. サイドバーでモデル、採点の厳しさ、配点（10〜200点）を選びます。
2. 課題文と小論文を入力します。画像を使う場合は読み取り後のテキストを確認・修正します。
3. 「採点スタート」で総合点、論理性・内容／構成力／表現・表記・文法の項目別評価、添削、改善ポイント、構成案を表示します。

## ローカルで準備する

Python 3 の仮想環境を作り、有効化します。

```sh
python -m venv .venv
```

Windows PowerShellでは `.venv\Scripts\Activate.ps1`、macOS / Linuxでは `source .venv/bin/activate` を実行します。

```sh
python -m pip install -r requirements.txt
```
## API設定と起動

ローカルの `.streamlit/secrets.toml` に `GOOGLE_API_KEY` を設定します。ファイルの内容は次の形式です（値はプレースホルダーです）。

```toml
GOOGLE_API_KEY = "YOUR_GEMINI_API_KEY"
```

このリポジトリには現在 `.gitignore` がないため、設定ファイルをGitへ追加しないよう注意してください。Streamlit Community CloudではアプリのSecretsに設定し、実際のキーをREADMEやソースに記載しないでください。

```sh
python -m streamlit run app.py
```

起動後、ターミナルに表示されるローカルURLを開きます。

## AIとデータの扱い

画像読み取り・採点は外部のGemini APIを呼び出します。課題文・答案・読み取り画像が送信されるため、本人の許可がない個人情報を含めないでください。APIの契約・割当量によって利用料や制限が生じます。

モデル対応は実装上「はいぱーあひる」が `gemini-2.5-pro`、「のーまるあひる」が `gemini-2.0-flash` です。現在の利用可能性は未確認です。採点結果・OCRは誤る場合があるため、原文と照合し、人による確認の補助として利用します。

## 構成

- `app.py`: 入力、画像読み取り、プロンプト、採点、結果表示
- `requirements.txt`: Streamlit、google-generativeai、Pillow
