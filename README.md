# chord-voicer

日本のポップス・アニソン向けコード進行テキストファイルから、滑らかなボイスリーディングを行ったピアノ大譜表（右手: 和音 / 左手: ベース）の MusicXML および MIDI を生成する Python ツールです。

## セットアップ（uv）

```bash
uv sync
```

## 使い方

### ドラッグ＆ドロップで実行する（Windows）

[chord-voicer.bat](chord-voicer.bat) に `.txt` ファイルをドラッグ＆ドロップすると、ドロップしたファイルと同じフォルダに `.musicxml` と `.mid` が出力されます（複数ファイルの同時ドロップにも対応）。

### 1. サンプル入力ファイルを使った実行

同梱のサンプルコード進行ファイル [examples/sample_song.txt](examples/sample_song.txt) から MusicXML と MIDI を生成できます。

```bash
uv run chord-voicer examples/sample_song.txt -o output
```

`output/sample_song.musicxml` と `output/sample_song.mid` が生成されます。

### 2. サンプルファイルを新規作成する

```bash
uv run chord-voicer --init-sample my_song.txt
```

### 3. 主な CLI オプション

- `--xml PATH`: 出力 MusicXML ファイルパスを指定
- `--midi PATH`: 出力 MIDI ファイルパスを指定
- `--no-xml`: MusicXML を出力しない
- `--no-midi`: MIDI を出力しない
- `-o, --output-dir DIR`: 出力先ディレクトリを指定
- `--title TITLE`: 楽譜のタイトルを指定
- `--init-sample [PATH]`: サンプル入力テキストファイルを生成

## コード進行テキストの記法

```text
# コメント（行頭または空白の後ろの # 以降をコメントとして扱う）
@tempo=124 @key=0 @time=4/4

# 休符は R、小節は | で区切る
| R |

# 1小節内のコード数で均等割り、または :拍数 で個別指定
| C G/B | Am7 C/G | F△7:3 Fm6:1 | C/E G7 |

# 転調・拍子変更
@key=2
| D A/C# | Bm7 D/A |
```

### 対応している主な表記

- `△`（例: `F△7` → `Fmaj7`）
- `on` 表記（例: `ConE`, `C on E` → `C/E`）
- ハーフディミニッシュ `ø`（例: `Bø`, `Bø7` → `Bm7b5`）
- オルタード `alt`（例: `Galt`, `G7alt` → `G7b9#11b13`）
- オーギュメント `+5`（例: `C7+5` → `C7#5`）
- テンションの括弧・カンマ（例: `G7(b9,13)` → `G7b913`）

## プロジェクト構成

- `src/chord_voicer/normalizer.py`: コード記号の正規化とベース音分離
- `src/chord_voicer/parser.py`: コード進行テキストの解析
- `src/chord_voicer/voicing.py`: ベース音域および上声部の滑らかなボイスリーディング探索
- `src/chord_voicer/score.py`: MusicXML / MIDI の構築と出力・調号重複臨時記号の非表示化
- `src/chord_voicer/cli.py`: CLI エントリーポイント (`chord-voicer`)

## テスト

```bash
uv run pytest
```

## ライセンス

[MIT License](LICENSE)
