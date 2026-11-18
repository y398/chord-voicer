import pytest

from chord_voicer.normalizer import normalize_chord_symbol, parse_chord_and_bass


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("F△7", "Fmaj7"),
        ("ConE", "C/E"),
        ("C on E", "C/E"),
        ("F△7onA", "Fmaj7/A"),
        ("C(add9)onE", "Cadd9/E"),
        ("Bø7", "Bm7b5"),
        ("Bø", "Bm7b5"),
        ("Galt", "G7b9#11b13"),
        ("G7alt", "G7b9#11b13"),
        ("G7(alt)", "G7b9#11b13"),
        ("C7+5", "C7#5"),
        ("G7(b9,13)", "G7b913"),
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
