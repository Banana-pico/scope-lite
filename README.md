<p align="center">
  <img src="src/scopelite/assets/scopelite.png" alt="ScopeLite Icon" width="96" />
</p>

<h1 align="center">ScopeLite</h1>

<p align="center">
  Windows 環境で汎用 USB マイクロスコープ（UVC / PC Cam モード対応）を<strong>完全オフライン・安全・快適</strong>に使用するためのデスクトップビューアアプリケーションです。
</p>

<p align="center">
  <img src="docs/images/screenshot-main-dark.png" alt="ScopeLite メイン画面（ダークテーマ・日本語）" width="100%" />
</p>

付属ユーティリティの不要な通信や権限要求を排除し、ローカル完結で軽快に動作する観察・撮影・測長ツールを目指しています。

---

## スクリーンショット

| 拡張ツール（画質調整・測長・スケールバー・注釈描画） | ライトテーマ / 英語 UI |
| :---: | :---: |
| ![ScopeLite 拡張ツール画面](docs/images/screenshot-tools-measure.png) | ![ScopeLite ライトテーマ・英語UI](docs/images/screenshot-light-en.png) |

<sub>※ プレビュー内のサンプル顕微鏡映像には Wikimedia Commons の CC0 1.0 素材を使用しています。</sub>

---

## 主な機能

### カメラ接続・プレビュー
- **完全ローカル動作**: 外部通信・アカウント登録・管理者権限不要
- **自動検出と切替**: UVC / DirectShow 経由でカメラ名・対応解像度を自動検出し、ワンクリックで切替
- **安全な切断ハンドリング**: USB ケーブル抜線時もクラッシュせず録画を安全終了し、再接続を自動待機
- **プレビュー全画面表示**（`F11`）および **テーマ切替**（ダーク / ライト / システム設定に追従）・**言語切替**（日本語 / English）

### 撮影・録画・クリップボードコピー
- **静止画保存**: PNG / JPG 切替、タイムスタンプ自動命名、シャッターフラッシュ・トースト通知・シャッター音（設定で ON/OFF）
- **動画録画**: MP4 録画、内蔵マイク等の音声録音 ON/OFF（FFmpeg 検出時は音声付き MP4 に自動合成）
- **クリップボードコピー**: ライブプレビュー・拡大画像ビューワ・ギャラリーから画像を直接コピー（`Ctrl+C` で Excel・Word・チャット等へそのまま貼付可能）
- **タイムラプス撮影**: 間隔・最大枚数を指定した連番撮影と終了時の MP4 自動生成
- **簡易ギャラリー＆拡大ビューワ**: プレビュー下部の折りたたみ式フィルムストリップから撮影済み画像・動画を即確認（拡大表示・前後送り・コピー・フォルダ表示・削除）

### 表示・画像調整
- **デジタルズーム＆パン**: 100%〜800% 拡大、マウスホイールズーム、拡大時ドラッグ移動
- **回転・傾き補正・反転**: `0° / 90° / 180° / 270°` プリセットと連動する `0° 〜 360°` 任意角度回転、ベースとなる `-45.0° 〜 +45.0°`（0.1° 刻み）の傾き補正、左右・上下反転
- **画質調整**: 明るさ・コントラスト・彩度のリアルタイム調整

### 測長・校正・注釈
- **ピクセル校正＆プリセット**: 既知寸法の 2 点ドラッグによる校正と、倍率別校正プリセットの保存・切替
- **距離計測＆スケールバー**: 2 点間距離計測、4 種類のスケール表示（シンプルバー / 目盛り付きルーラー / 中央クロスヘア＋バー / 方眼グリッド＋バー）
- **注釈描画**: 矢印・枠・テキストの描画（5 色カラー・戻す・全消去）、保存画像・コピー画像へのオーバーレイ焼き込み ON/OFF

---

## ダウンロード・使い方（Windows 10 / 11）

[Releases](https://github.com/Banana-pico/scope-lite/releases) ページから最新バージョンを入手してください。

- **インストーラー版**: `ScopeLite-Setup-X.Y.Z.exe`（スタートメニュー登録・アンインストーラー付き）
- **ポータブル版**: `ScopeLite-X.Y.Z-win64-portable.zip`（展開して `ScopeLite.exe` をそのまま実行）

> **補足**:
> - 配布バイナリはコード署名を行っていないため、初回起動時に Windows Defender SmartScreen の警告が表示される場合があります。必要に応じて `SHA256SUMS.txt` でファイルの整合性を確認してください。
> - 動画録画で「音声 ON」を使う場合、環境変数 `PATH` に `ffmpeg` があると音声付き MP4 を自動合成します（未導入時は映像 MP4 と音声 WAV を別々に保存します）。

---

## ショートカットキー

| キー | 動作 |
| :--- | :--- |
| `Space` / `Ctrl+S` | 静止画保存 |
| `Ctrl+C` | プレビュー画像をクリップボードへコピー |
| `R` / `Ctrl+R` | 動画録画の開始・停止 |
| `+` / `-`（またはホイール） | ズームイン / ズームアウト |
| `0` / `Ctrl+0` | ズーム等倍（100%）リセット |
| `F11` / `Esc` | プレビュー全画面の切替 / 終了 |

---

## 対応機器

Windows 標準の **UVC（USB Video Class）** または **DirectShow** に対応した USB マイクロスコープ（液晶付き顕微鏡の PC Cam モードを含む）、USB 顕微鏡カメラ、内視鏡、書画カメラ、Web カメラ等で動作します。

技術的な条件や代表機種リスト、非対応機器の詳細は [docs/SUPPORTED_DEVICES.md](docs/SUPPORTED_DEVICES.md) を参照してください。

---

## 開発環境セットアップ・ビルド

- **動作環境**: Windows 10 / 11 (64-bit), Python 3.12
- **主な依存ライブラリ**: PySide6 (LGPLv3), OpenCV (`opencv-python`), NumPy, `sounddevice`

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"

# アプリ起動
python -m scopelite

# Lint & テスト
ruff check src tests
pytest -v

# Windows 実行ファイル & インストーラーのビルド
powershell -ExecutionPolicy Bypass -File scripts\build_exe.ps1
iscc installer\ScopeLite.iss
```

ビルド成果物は `dist/ScopeLite/ScopeLite.exe` および `dist/installer/ScopeLite-Setup-<version>.exe` に出力されます。

---

## ライセンス

- 本ソフトウェア: [MIT License](LICENSE)
- 同梱サードパーティライブラリ（PySide6 / OpenCV / NumPy / sounddevice 等）: [THIRD_PARTY_LICENSES.txt](THIRD_PARTY_LICENSES.txt)
