# LINE Sticker Generator System

Stable DiffusionとGemini APIを活用した、LINEスタンプ自動生成システムです。
コンセプト生成から画像生成、背景透過、リサイズ、パッケージングまでを一気通貫で行います。

## 必要条件

- Windows 10/11
- NVIDIA GPU (VRAM 8GB以上推奨) - CUDA対応
- Python 3.10以上

## ディレクトリ構成

- `config/`: 設定ファイル
- `src/`: ソースコード
- `output/`: 生成物の出力先

## セットアップ手順

1. **Python環境の準備**

```bash
# 仮想環境の作成（推奨）
python -m venv venv
.\venv\Scripts\activate
```

2. **依存ライブラリのインストール**

```bash
pip install -r requirements.txt
```
※ PyTorchやxformersはCUDAバージョンに合わせて適切なものをインストールしてください。`requirements.txt`には一般的なCUDA 12.1用のリンクが含まれています。

3. **環境変数の設定**

`config/.env.example` をコピーして `config/.env` を作成し、Gemini APIキーを設定してください。

```bash
cp config/.env.example config/.env
# エディタでGEMINI_API_KEYを編集
```

## 使い方

プロジェクトのルートディレクトリで以下のコマンドを実行します。

### 1. テンプレートから生成 (推奨)

あらかじめ用意されたテンプレート（例: ゆるかわ白猫）を使用してスタンプを生成します。

```bash
python src/main.py --template 1
```
※ テンプレートIDは `config/concepts_template.json` を参照してください。

### 2. 新しいコンセプトを自動生成

Gemini APIに新しいコンセプトを考案させて生成します。

```bash
python src/main.py --new --genre "犬"
```

### 3. テスト実行 (5枚のみ)

動作確認用に枚数を減らして実行します。

```bash
python src/main.py --template 1 --test
```

### 4. バッチ生成

複数のセットを連続で生成します。

```bash
python src/main.py --new --batch 3
```

### 5. Slack Bot モード

Slackから対話的にスタンプを生成します。

```bash
python src/slack_bot.py
```

**Slack App 設定 (必須権限):**
Slack API管理画面 (Features > OAuth & Permissions) で以下の **Bot Token Scopes** を追加してください。

- `chat:write`: メッセージの送信
- `files:write`: 画像・ファイル・動画のアップロード
- `files:read`: ユーザーがアップロードした参照画像の読み取り
- `channels:history`: チャンネル内のメッセージ・イベントの取得（ファイル検知、コマンド検知用）
- `app_mentions:read`: メンションへの応答（任意）
- `groups:history`: プライベートチャンネルで使用する場合
- `im:history`: DMで使用する場合

※ **Socket Mode** を必ず「On」に設定し、App-Level Token (`xapp-...`) を取得して `.env` に設定してください。

**Slackコマンド:**
- `テンプレート`: テンプレート一覧を表示し、選択ボタンを出します。
- `コンセプト [テーマ]`: 新しいコンセプトを生成します（例: `コンセプト 犬`）。

**モバイル確認機能:**
全40枚生成後、ZIPファイルと共に**コンタクトシート（一覧画像）**がSlackにアップロードされます。これにより、スマホからでも全スタンプのデザインを一覧で確認できます。

**プロモーション動画生成:**
スタンプ生成完了後、「動画を生成する」ボタンを押すと、TikTokやInstagramリール用の縦型ショート動画（9:16）が自動生成されます。
LINEのトーク画面風にスタンプが使用されている様子をシミュレーションした動画です。

## 生成物の確認

`output/packages/` ディレクトリにZIPファイルが生成されます。
解凍すると以下のファイルが含まれています。

- `01.png` ~ `40.png`: スタンプ画像
- `main.png`: メイン画像
- `tab.png`: タブ画像
- `metadata.json`: タイトル、説明文、タグ情報

## LINE Creators Market 申請方法

1. [LINE Creators Market](https://creator.line.me/) にログイン。
2. 「新規登録」→「スタンプ」を選択。
3. `metadata.json` の内容（タイトル、説明文）を入力。
4. スタンプ画像の編集画面で、ZIPファイルをアップロードするか、解凍した画像をそれぞれ登録します。
5. リジェクト（審査落ち）対策:
    - 背景が完全に透過されているか確認してください。
    - 性的・暴力的な表現が含まれていないか確認してください。
    - 誤字脱字がないか確認してください。

## トラブルシューティング

- **CUDA Out of Memory**: 
  - `config/config.yaml` の `width`, `height` を小さくするか、ブラウザなどを閉じてVRAMを空けてください。
  - `main.py` のバッチ処理間での `cleanup()` が効いているか確認してください。
- **rembgのエラー**:
  - 初回実行時にモデル（u2net）のダウンロードが行われます。インターネット接続を確認してください。
- **生成画像の品質が低い**:
  - `src/prompt_generator.py` のプロンプト調整を行うか、`config.yaml` の `steps` や `cfg_scale` を調整してください。

