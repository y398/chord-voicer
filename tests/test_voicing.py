from music21 import harmony

from chord_voicer.normalizer import normalize_chord_symbol, parse_chord_and_bass
from chord_voicer.voicing import (
    BASS_MIDI_MAX,
    BASS_MIDI_MIN,
    UPPER_MIDI_MAX,
    UPPER_MIDI_MIN,
    analyze_chord_for_voicing,
    get_clean_upper_pitch_classes,
    has_minor_ninth,
    select_best_bass,
    select_best_upper,
    voice_chord,
    voice_progression,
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
    b1 = select_best_bass(0, prev_bass=None)  # C2(36) または C3(48) で中心45に近いのは48
    assert BASS_MIDI_MIN <= b1 <= BASS_MIDI_MAX
    assert b1 == 48

    b2 = select_best_bass(11, prev_bass=48)  # C3(48) -> B2(47) が最も近い
    assert b2 == 47


def test_select_best_bass_supports_upper_extension_to_b3() -> None:
    """ベース音域の上方拡張によりG3〜B3の滑らかな接続が可能になることを確認する"""
    assert BASS_MIDI_MAX == 59
    b_g3 = select_best_bass(7, prev_bass=54)  # F#3(54) -> G3(55)
    assert b_g3 == 55
    b_b3 = select_best_bass(11, prev_bass=57)  # A3(57) -> B3(59)
    assert b_b3 == 59


def test_select_best_upper_constraints() -> None:
    """上声部がベースより高く新音域かつ1オクターブ以内で短9度を回避することを確認する"""
    best_bass = 43  # G2
    cs = harmony.ChordSymbol("Gmaj7")
    pcs = get_clean_upper_pitch_classes(cs, bass_pc=7)
    upper = select_best_upper(pcs, best_bass, prev_upper=[60, 64, 67], allow_b9=False)
    assert UPPER_MIDI_MIN <= upper[0]
    assert upper[-1] <= UPPER_MIDI_MAX
    assert upper[0] > best_bass
    assert upper[-1] - upper[0] <= 12
    assert not has_minor_ninth([best_bass] + upper)


def test_select_best_upper_shifted_range_boundaries() -> None:
    """上声部がE3〜E5の範囲内に収まることを確認する"""
    assert UPPER_MIDI_MIN == 52
    assert UPPER_MIDI_MAX == 76
    cs = harmony.ChordSymbol("C")
    pcs = get_clean_upper_pitch_classes(cs, bass_pc=0)

    low_pulled = select_best_upper(pcs, best_bass=36, prev_upper=[48, 52, 55], allow_b9=False)
    assert low_pulled[0] >= UPPER_MIDI_MIN

    high_pulled = select_best_upper(pcs, best_bass=48, prev_upper=[72, 76, 79], allow_b9=False)
    assert high_pulled[-1] <= UPPER_MIDI_MAX


def test_voice_chord_allows_minor_ninth_for_b9_tag() -> None:
    """b9系コードではallow_b9=Trueにより短9度を含むボイシングが許容されることを確認する"""
    cs = harmony.ChordSymbol("G7b9")
    bass, upper = voice_chord(cs, bass_pc=7, prev_bass=43, prev_upper=[60, 65, 67], allow_b9=True)
    assert bass % 12 == 7
    assert upper[0] > bass
    assert upper[-1] - upper[0] <= 12


def test_inversion_duplication_rules_for_triads() -> None:
    """3和音の第一転回形・第二転回形・減三和音の重複規則を確認する"""
    # 第一転回形(C/E, G/B)は第3音を含まず、根音または第5音を重複した3音パターンになる
    cs_ce, b_ce = parse_chord_and_bass("C/E")
    spec_ce = analyze_chord_for_voicing(cs_ce, b_ce)
    assert all(b_ce not in pat for pat, _ in spec_ce.upper_patterns)
    assert all(len(pat) == 3 for pat, _ in spec_ce.upper_patterns)

    # 第二転回形(C/G)は第5音重複を維持する
    cs_cg, b_cg = parse_chord_and_bass("C/G")
    spec_cg = analyze_chord_for_voicing(cs_cg, b_cg)
    assert len(spec_cg.upper_patterns) == 1
    assert b_cg in spec_cg.upper_patterns[0][0]
    assert spec_cg.upper_patterns[0][0] == (0, 4, 7)

    # 減三和音第一転回形(Bdim/D)は例外として第3音(D=2)を含むパターンも許容される
    cs_dim, b_dim = parse_chord_and_bass("Bdim/D")
    spec_dim = analyze_chord_for_voicing(cs_dim, b_dim)
    assert any(b_dim in pat for pat, _ in spec_dim.upper_patterns)


def test_inversion_rules_for_four_note_chords() -> None:
    """4和音転回形ではベース担当音を上声部から除いた3音配置になることを確認する"""
    for sym in ("G7/B", "G7/D", "G7/F"):
        cs, bpc = parse_chord_and_bass(sym)
        spec = analyze_chord_for_voicing(cs, bpc)
        assert len(spec.upper_patterns) == 1
        pat = spec.upper_patterns[0][0]
        assert len(pat) == 3
        assert bpc not in pat


def test_voice_progression_dp_lookahead_smooth_bass() -> None:
    """DPの先読みにより転調後の下降ベースラインが跳躍せず繋がることを確認する"""
    prog = ["G7b9", "D", "A/C#", "Bm7", "D/A"]
    items = [(*parse_chord_and_bass(sym), "b9" in sym) for sym in prog]
    voiced = voice_progression(items)
    basses = [b for b, _ in voiced]
    # G2(43) -> D3(50) -> C#3(49) -> B2(47) -> A2(45)
    assert basses[1:] == [50, 49, 47, 45]
    # A/C#では第3音(C#=1)が上声部に重複しない
    assert all(p % 12 != 1 for p in voiced[2][1])
    # D/Aでは第5音(A=9)が上声部に重複する
    assert any(p % 12 == 9 for p in voiced[4][1])


def test_voice_progression_resolves_tendency_tones() -> None:
    """導音の上行解決と第7音の下行解決がソフト制約で機能することを確認する"""
    # G7 -> Cmaj7: 導音B3(59)がC4(60)へ解決し、B3保留にならない
    items_maj = [(*parse_chord_and_bass(sym), False) for sym in ("G7", "Cmaj7")]
    voiced_maj = voice_progression(items_maj)
    assert 59 in voiced_maj[0][1]
    assert 59 not in voiced_maj[1][1]
    assert 60 in voiced_maj[1][1]

    # G7/F -> C/E: 第3転回形ベースF2(41)がE2(40)へ2度下行解決する
    items_3rd = [(*parse_chord_and_bass(sym), False) for sym in ("G7/F", "C/E")]
    voiced_3rd = voice_progression(items_3rd)
    assert voiced_3rd[0][0] == 41
    assert voiced_3rd[1][0] == 40
    assert voiced_3rd[0][0] - voiced_3rd[1][0] == 1


def test_voice_progression_handles_sus4_and_slash_without_minor_ninth() -> None:
    """sus4やFmaj7/Eでも破綻せず上声部内の短9度とベース短2度を回避することを確認する"""
    items = [(*parse_chord_and_bass(sym), False) for sym in ("D7", "Gsus4", "Fmaj7/E")]
    voiced = voice_progression(items)
    assert len(voiced) == 3
    for idx, (b, u) in enumerate(voiced):
        assert u[0] - b >= 2
        assert not has_minor_ninth(u)
        if idx < 2:
            assert not has_minor_ninth([b] + u)


def test_thirteenth_removes_avoid_eleventh_while_altered_keeps_fifth() -> None:
    """13thコードでは自動補完11thが除外され、omit無指定の変位テンションでは完全5度が維持されることを確認する"""
    cs_g13, b_g13 = parse_chord_and_bass(normalize_chord_symbol("G13"))
    pcs_g13 = get_clean_upper_pitch_classes(cs_g13, b_g13)
    assert len(pcs_g13) == 4
    assert 0 not in pcs_g13  # C (11th) が除外されている

    cs_a7b13, b_a7b13 = parse_chord_and_bass(normalize_chord_symbol("A7(b13)"))
    pcs_a7b13 = get_clean_upper_pitch_classes(cs_a7b13, b_a7b13)
    assert len(pcs_a7b13) == 4
    assert 4 in pcs_a7b13  # E (完全5度) が維持されている

    cs_omit5, b_omit5 = parse_chord_and_bass(normalize_chord_symbol("A7(b13,omit5)"))
    pcs_omit5 = get_clean_upper_pitch_classes(cs_omit5, b_omit5)
    assert 4 not in pcs_omit5  # 明示的omit5では完全5度が除かれる


def test_bass_minor_ninth_preferred_over_minor_second_when_no_strict_candidate() -> None:
    """回避不能な分数コードでベースとの短2度よりベースとの短9度が優先されることを確認する"""
    for raw in ("Db/G", "Abmaj7/G"):
        cs, bpc = parse_chord_and_bass(normalize_chord_symbol(raw))
        voiced = voice_progression([(cs, bpc, False)])
        bass, upper = voiced[0]
        # ベースと右手最低音の短2度衝突(差が1)は発生しない
        assert upper[0] - bass >= 2
        # 上声部内部には短9度を作らない
        assert not has_minor_ninth(upper)
