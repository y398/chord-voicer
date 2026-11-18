import pytest

from chord_voicer.normalizer import (
    has_flat_ninth_tension,
    normalize_chord_symbol,
    parse_chord_and_bass,
    parse_chord_and_bass_pitch,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("F△7", "Fmaj7"),
        ("Cm△7", "CmM7"),
        ("Cmaj9", "CMaj9"),
        ("Fmaj11", "FMaj11"),
        ("Cmaj13", "CMaj13"),
        ("C6/9", "C6add9"),
        ("Cm6/9", "Cm6add9"),
        ("ConE", "C/E"),
        ("C on E", "C/E"),
        ("F△7onA", "Fmaj7/A"),
        ("C(add9)onE", "Cadd9/E"),
        ("Bø7", "Bm7b5"),
        ("Bø", "Bm7b5"),
        ("Galt", "G7b9#11b13"),
        ("G7alt", "G7b9#11b13"),
        ("G7(alt)", "G7b9#11b13"),
        ("C+5", "Caug"),
        ("C7+5", "C7#5"),
        ("Cm7-5", "Cm7b5"),
        ("G7-9", "G7b9"),
        ("A7(b13,no5)", "A7b13omit5"),
        ("G7(b9,13)", "G7b913"),
        ("Db/G", "D-/G"),
        ("Abmaj7/G", "A-maj7/G"),
        ("Ebmaj7", "E-maj7"),
        ("Bb7", "B-7"),
        ("Ab7", "A-7"),
    ],
)
def test_normalize_chord_symbol(raw: str, expected: str) -> None:
    """日本のポップス表記がmusic21向け形式に正規化されることを確認する"""
    assert normalize_chord_symbol(raw) == expected


def test_parse_chord_and_bass_root() -> None:
    """通常コードではルートのピッチクラスがベースになることを確認する"""
    cs, bass_pc = parse_chord_and_bass("Am7")
    assert cs.root().name == "A"
    assert bass_pc == 9


def test_parse_chord_and_bass_flat_roots_and_tensions() -> None:
    """フラットルートのコードや6/9およびmaj9が正しい構成音として解釈されることを確認する"""
    cs_bb7, b_bb7 = parse_chord_and_bass(normalize_chord_symbol("Bb7"))
    assert cs_bb7.root().name == "B-"
    assert b_bb7 == 10
    assert [p.name for p in cs_bb7.pitches] == ["B-", "D", "F", "A-"]

    cs_db_g, b_db_g = parse_chord_and_bass(normalize_chord_symbol("Db/G"))
    assert cs_db_g.root().name == "D-"
    assert b_db_g == 7
    assert [p.name for p in cs_db_g.pitches] == ["D-", "F", "A-"]

    cs_maj9, _ = parse_chord_and_bass(normalize_chord_symbol("Cmaj9"))
    assert [p.name for p in cs_maj9.pitches] == ["C", "E", "G", "B", "D"]

    cs_69, _ = parse_chord_and_bass(normalize_chord_symbol("C6/9"))
    assert [p.name for p in cs_69.pitches] == ["C", "E", "G", "A", "D"]


def test_parse_chord_and_bass_slash_with_flat() -> None:
    """スラッシュコードでフラット付きベース音が正しく解釈されることを確認する"""
    cs, bass_pc = parse_chord_and_bass("C/Bb")
    assert cs.root().name == "C"
    assert bass_pc == 10


def test_parse_chord_and_bass_slash_with_sharp() -> None:
    """スラッシュコードでシャープ付きベース音が正しく解釈されることを確認する"""
    cs, bass_pc = parse_chord_and_bass("D/F#")
    assert cs.root().name == "D"
    assert bass_pc == 6


def test_has_flat_ninth_tension() -> None:
    """フラットルートの9thとb9テンションを誤検出なく区別できることを確認する"""
    assert has_flat_ninth_tension("B-9") is False
    assert has_flat_ninth_tension("D-9/G") is False
    assert has_flat_ninth_tension("B-7b9") is True
    assert has_flat_ninth_tension("G7b9#11b13") is True


def test_parse_chord_and_bass_pitch_preserves_spelling() -> None:
    """ベース音のPitch表記がスラッシュコードの指定通りに保持されることを確認する"""
    cs, bass_p = parse_chord_and_bass_pitch(normalize_chord_symbol("C/Bb"))
    assert cs.root().name == "C"
    assert bass_p.name == "B-"

    cs_db, bass_g = parse_chord_and_bass_pitch(normalize_chord_symbol("Db/G"))
    assert [p.name for p in cs_db.pitches] == ["D-", "F", "A-"]
    assert bass_g.name == "G"
