import argparse
from collections.abc import Sequence
import logging
from pathlib import Path
import sys

from chord_voicer.parser import parse_chord_text
from chord_voicer.score import generate_scores

SAMPLE_SONG_TEXT = """# 曲の基本設定（テンポ124、ハ長調、4/4拍子）
@tempo=124 @key=0 @time=4/4

# イントロ（1小節ブレイク）
| R |

# Aメロ（下降ベースライン ＋ 準固有和音）
| C G/B | Am7 C/G | F△7:3 Fm6:1 | C/E G7 |

# Bメロ（ドッペルドミナント ＋ オルタード）
| Fmaj7 | Em7 Am7 | D7 | Gsus4 G7(b9) |

# サビ（Dメジャーへ半音2つ上の転調！）
@key=2
| D A/C# | Bm7 D/A | Gmaj7 Gm6 | D/F# A7 |
| D |
"""


def build_arg_parser() -> argparse.ArgumentParser:
    """CLI引数のパーサを構築する"""
    parser = argparse.ArgumentParser(
        prog="chord-voicer",
        description="コード進行テキストファイルから滑らかなピアノボイシングのMusicXMLとMIDIを生成する",
    )
    parser.add_argument(
        "input_file",
        nargs="?",
        help="入力コード進行テキストファイルのパス",
    )
    parser.add_argument(
        "--xml",
        dest="xml_path",
        default=None,
        help="出力MusicXMLファイルのパス（未指定時は入力ファイル名.musicxml）",
    )
    parser.add_argument(
        "--midi",
        dest="midi_path",
        default=None,
        help="出力MIDIファイルのパス（未指定時は入力ファイル名.mid）",
    )
    parser.add_argument(
        "--no-xml",
        action="store_true",
        help="MusicXMLファイルを出力しない",
    )
    parser.add_argument(
        "--no-midi",
        action="store_true",
        help="MIDIファイルを出力しない",
    )
    parser.add_argument(
        "-o",
        "--output-dir",
        dest="output_dir",
        default=None,
        help="出力先ディレクトリ（--xml / --midi が未指定の場合に適用される）",
    )
    parser.add_argument(
        "--title",
        default="Chord Progression",
        help="楽譜メタデータに設定するタイトル",
    )
    parser.add_argument(
        "--init-sample",
        nargs="?",
        const="sample_song.txt",
        default=None,
        metavar="PATH",
        help="サンプル入力テキストファイルを生成する（デフォルト: sample_song.txt）",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLIのエントリーポイント"""
    logging.basicConfig(
        level=logging.WARNING,
        format="[%(levelname)s] %(message)s",
    )

    arg_parser = build_arg_parser()
    args = arg_parser.parse_args(argv)

    if args.init_sample is not None:
        sample_path = Path(args.init_sample)
        sample_path.parent.mkdir(parents=True, exist_ok=True)
        sample_path.write_text(SAMPLE_SONG_TEXT, encoding="utf-8")
        print(f"サンプル入力ファイル '{sample_path}' を作成した")
        if args.input_file is None:
            return 0

    if args.input_file is None:
        arg_parser.print_help()
        return 1

    input_path = Path(args.input_file)
    if not input_path.is_file():
        print(f"[エラー] 入力ファイルが見つからない: {input_path}", file=sys.stderr)
        return 1

    base_dir = Path(args.output_dir) if args.output_dir is not None else input_path.parent
    default_xml = base_dir / f"{input_path.stem}.musicxml"
    default_midi = base_dir / f"{input_path.stem}.mid"

    xml_out: Path | None = None if args.no_xml else Path(args.xml_path or default_xml)
    midi_out: Path | None = None if args.no_midi else Path(args.midi_path or default_midi)

    events = parse_chord_text(input_path)
    written_xml, written_midi = generate_scores(
        events,
        xml_output_path=xml_out,
        midi_output_path=midi_out,
        title=args.title,
    )

    print("生成完了:")
    if written_xml is not None:
        print(f"  - 楽譜用 (MusicXML): {written_xml}")
    if written_midi is not None:
        print(f"  - 音源確認用 (MIDI) : {written_midi}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
