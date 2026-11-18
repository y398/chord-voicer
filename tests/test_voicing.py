from music21 import harmony

from chord_voicer.voicing import (
    BASS_MIDI_MAX,
    BASS_MIDI_MIN,
    get_clean_upper_pitch_classes,
    has_minor_ninth,
    select_best_bass,
    select_best_upper,
    voice_chord,
)


def test_has_minor_ninth() -> None:
    """短9度(13半音・25半音)の検出とそれ以外の非検出を確認する"""
    assert has_minor_ninth([48, 61]) is True
    assert has_minor_ninth([48, 73]) is True
    assert has_minor_ninth([48, 49]) is False  # 短2度は除外対象外である
    assert has_minor_ninth([48, 62]) is False  # 長9度は除外対象外である


def test_get_clean_upper_pitch_classes_drops_root_and_fifth_for_five_note_chord() -> None:
    """5音以上のコードではルート音と完全5度が順に間引かれることを確認する"""
    cs = harmony.ChordSymbol("C9")  # C, E, G, Bb, D の5音
    pcs_with_root_bass = get_clean_upper_pitch_classes(cs, bass_pc=0)
    assert len(pcs_with_root_bass) == 4
    assert 0 not in pcs_with_root_bass

    cs11 = harmony.ChordSymbol("C11")  # C, E, G, Bb, D, F の6音
    pcs_six = get_clean_upper_pitch_classes(cs11, bass_pc=0)
    assert len(pcs_six) == 4
    assert 0 not in pcs_six
    assert 7 not in pcs_six


def test_select_best_bass_stays_in_range_and_prefers_smooth_motion() -> None:
    """ベース音が規定範囲に収まり直前の音に近い候補が選ばれることを確認する"""
    b1 = select_best_bass(0, prev_bass=None)  # C2(36) または C3(48) で中心43に近いのは48
    assert BASS_MIDI_MIN <= b1 <= BASS_MIDI_MAX
    assert b1 == 48

    b2 = select_best_bass(11, prev_bass=48)  # C3(48) -> B2(47) が最も近い
    assert b2 == 47


def test_select_best_upper_constraints() -> None:
    """上声部がベースより高く1オクターブ以内で短9度を回避することを確認する"""
    best_bass = 43  # G2
    cs = harmony.ChordSymbol("Gmaj7")
    pcs = get_clean_upper_pitch_classes(cs, bass_pc=7)
    upper = select_best_upper(pcs, best_bass, prev_upper=[60, 64, 67], allow_b9=False)
    assert upper[0] > best_bass
    assert upper[-1] - upper[0] <= 12
    assert not has_minor_ninth([best_bass] + upper)


def test_voice_chord_allows_minor_ninth_for_b9_tag() -> None:
    """b9系コードではallow_b9=Trueにより短9度を含むボイシングが許容されることを確認する"""
    cs = harmony.ChordSymbol("G7b9")
    bass, upper = voice_chord(cs, bass_pc=7, prev_bass=43, prev_upper=[60, 65, 67], allow_b9=True)
    assert bass % 12 == 7
    assert upper[0] > bass
    assert upper[-1] - upper[0] <= 12
