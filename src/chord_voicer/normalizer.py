import re

from music21 import harmony, pitch


def normalize_chord_symbol(raw_symbol: str) -> str:
    """日本のポップス・アニソン特有のコード表記をmusic21が解釈できる形式に正規化する"""
    s = raw_symbol.strip()
    s = s.replace("△", "maj")

    # "on" 表記をスラッシュ "/" に変換する（例: ConE, C on E -> C/E）
    s = re.sub(r"\s+on\s+", "/", s, flags=re.IGNORECASE)
    s = re.sub(r"(?<=[A-G0-9#b)])on(?=[A-G])", "/", s)

    # カッコやカンマを除去する（music21は G7b9, C7b9#11 のような連結表記を直接解釈する）
    s = s.replace("(", "").replace(")", "").replace(",", "")

    # ハーフディミニッシュ・オルタード・オーギュメント等をmusic21標準表記に変換する
    s = re.sub(r"ø7?", "m7b5", s)
    s = re.sub(r"(?<!7)alt", "7b9#11b13", s)
    s = s.replace("alt", "b9#11b13")
    s = s.replace("+5", "#5")

    return s


def parse_chord_and_bass(norm_symbol: str) -> tuple[harmony.ChordSymbol, int]:
    """正規化済みコード文字列からChordSymbolとベースのピッチクラス(0〜11)を返す

    スラッシュコードはコード本体とベース音を分離して処理し、非構成音ベースにも対応する
    """
    if "/" in norm_symbol:
        chord_part, bass_part = norm_symbol.split("/", 1)
        cs = harmony.ChordSymbol(chord_part)
        # music21のPitchはフラットを "-" で表すため先頭の "b" を変換する
        bass_pitch_str = re.sub(r"^([A-G])b", r"\1-", bass_part.strip())
        bass_pc = pitch.Pitch(bass_pitch_str).pitchClass
        return cs, bass_pc

    cs = harmony.ChordSymbol(norm_symbol)
    return cs, cs.root().pitchClass
