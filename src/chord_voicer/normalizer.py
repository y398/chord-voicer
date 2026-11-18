import re

from music21 import harmony, pitch


def _convert_leading_flat(note_expr: str) -> str:
    """コードルートまたはベース音先頭のフラット表記 'b' をmusic21形式 '-' に変換する"""
    return re.sub(
        r"^([A-G])b(b?)",
        lambda m: m.group(1) + ("--" if m.group(2) else "-"),
        note_expr.strip(),
    )


def normalize_chord_symbol(raw_symbol: str) -> str:
    """日本のポップス・アニソン特有のコード表記をmusic21が解釈できる形式に正規化する"""
    s = raw_symbol.strip()
    s = s.replace("△", "maj")

    # "on" 表記をスラッシュ "/" に変換する（例: ConE, C on E -> C/E）
    s = re.sub(r"\s+on\s+", "/", s, flags=re.IGNORECASE)
    s = re.sub(r"(?<=[A-G0-9#b)])on(?=[A-G])", "/", s)

    # "6/9" 表記はスラッシュコードではないため先に music21 が解釈できる "6add9" へ変換する
    s = s.replace("6/9", "6add9")

    # カッコやカンマを除去する（music21は G7b9, C7b9#11 のような連結表記を直接解釈する）
    s = s.replace("(", "").replace(")", "").replace(",", "")

    # マイナーメジャー系および major 9th/11th/13th 表記を music21 の CHORD_TYPES に合わせる
    s = s.replace("mmaj", "mM")
    s = re.sub(r"maj(9|11|13)", r"Maj\1", s)

    # ハーフディミニッシュ・オルタード・オーギュメント等をmusic21標準表記に変換する
    s = re.sub(r"ø7?", "m7b5", s)
    s = re.sub(r"(?<!7)alt", "7b9#11b13", s)
    s = s.replace("alt", "b9#11b13")

    # コード部とベース部に分離してそれぞれの表記を正規化する
    if "/" in s:
        chord_part, bass_part = s.split("/", 1)
    else:
        chord_part, bass_part = s, None

    # 単独の "+5"（例: C+5）は aug に、テンション内の "+5/+9/+11" や "-5/-9/-13" は "#/b" に変換する
    chord_part = re.sub(r"^([A-G][#b]?)\+5$", r"\1aug", chord_part)
    chord_part = re.sub(r"(?<=[0-9mMa-z#b])\+(?=(?:5|9|11))", "#", chord_part)
    chord_part = re.sub(r"(?<=[0-9mM#b])-(?=(?:5|9|13))", "b", chord_part)
    chord_part = re.sub(r"no([1357])", r"omit\1", chord_part)
    chord_part = _convert_leading_flat(chord_part)

    if bass_part is not None:
        bass_part = _convert_leading_flat(bass_part)
        return f"{chord_part}/{bass_part}"

    return chord_part


def has_flat_ninth_tension(norm_symbol: str) -> bool:
    """正規化済みコード文字列が b9 / -9 / alt テンションを含むか判定する

    ルート音のフラット記号 '-' (例: B-9) を誤検出しないよう、ルート部以降のクオリティのみで判定する
    """
    chord_part = norm_symbol.split("/", 1)[0]
    quality = re.sub(r"^[A-G](?:#|-)*", "", chord_part)
    return any(tag in quality for tag in ("b9", "-9", "alt"))


def parse_chord_and_bass_pitch(norm_symbol: str) -> tuple[harmony.ChordSymbol, pitch.Pitch]:
    """正規化済みコード文字列からChordSymbolとベース音のPitchオブジェクトを返す

    スラッシュコードはコード本体とベース音を分離して処理し、スペリング情報も保持する
    """
    if "/" in norm_symbol:
        chord_part, bass_part = norm_symbol.split("/", 1)
        cs = harmony.ChordSymbol(_convert_leading_flat(chord_part))
        bass_pitch_str = _convert_leading_flat(bass_part)
        return cs, pitch.Pitch(bass_pitch_str)

    cs = harmony.ChordSymbol(_convert_leading_flat(norm_symbol))
    return cs, pitch.Pitch(cs.root().name)


def parse_chord_and_bass(norm_symbol: str) -> tuple[harmony.ChordSymbol, int]:
    """正規化済みコード文字列からChordSymbolとベースのピッチクラス(0〜11)を返す

    スラッシュコードはコード本体とベース音を分離して処理し、非構成音ベースにも対応する
    """
    cs, bass_pitch = parse_chord_and_bass_pitch(norm_symbol)
    return cs, bass_pitch.pitchClass
