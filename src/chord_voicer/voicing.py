from collections.abc import Sequence
import itertools

from music21 import harmony

BASS_CENTER = 43  # G2
UPPER_CENTER = 62  # D4
BASS_MIDI_MIN = 36  # C2
BASS_MIDI_MAX = 54  # F#3 (rangeの上限55は非包含)
UPPER_MIDI_MIN = 48  # C3
UPPER_MIDI_MAX = 72  # C5 (rangeの上限73は非包含)


def has_minor_ninth(pitches: Sequence[int]) -> bool:
    """構成音リストの中に短9度（13半音, 25半音...）の不協和な衝突が含まれるか判定する"""
    sorted_p = sorted(pitches)
    for i in range(len(sorted_p)):
        for j in range(i + 1, len(sorted_p)):
            diff = sorted_p[j] - sorted_p[i]
            if diff >= 13 and diff % 12 == 1:
                return True
    return False


def get_clean_upper_pitch_classes(cs: harmony.ChordSymbol, bass_pc: int) -> list[int]:
    """構成音からピッチクラス（0〜11）のリストを取得する

    5音以上のテンションコードで団子になるのを防ぐため、重要度の低い音を間引く
    """
    pcs = list(dict.fromkeys(p.pitchClass for p in cs.pitches))  # 順序を保持しつつ重複を排除する
    if len(pcs) <= 4:
        return pcs

    root_pc = cs.root().pitchClass
    fifth_pc = (root_pc + 7) % 12

    # 1. ベースがすでにルートを弾いている場合、上声部のルートを省略する
    if bass_pc == root_pc and root_pc in pcs and len(pcs) > 4:
        pcs.remove(root_pc)

    # 2. それでも5音以上ある場合、完全5度を省略する
    if fifth_pc in pcs and len(pcs) > 4:
        pcs.remove(fifth_pc)

    return pcs


def select_best_bass(bass_pc: int, prev_bass: int | None = None) -> int:
    """直前のベース音からの移動距離と音域中心を評価し、最適なベースMIDIノート番号を選ぶ"""
    bass_candidates = [p for p in range(BASS_MIDI_MIN, BASS_MIDI_MAX + 1) if p % 12 == bass_pc]
    return min(
        bass_candidates,
        key=lambda b: (abs(b - prev_bass) if prev_bass is not None else 0) + abs(b - BASS_CENTER) * 0.3,
    )


def select_best_upper(
    pcs: Sequence[int],
    best_bass: int,
    prev_upper: Sequence[int] | None = None,
    *,
    allow_b9: bool = False,
) -> list[int]:
    """上声部のボイシング候補からボイスリーディングが最も滑らかな配置を選ぶ"""
    candidate_notes = [
        [p for p in range(UPPER_MIDI_MIN, UPPER_MIDI_MAX + 1) if p % 12 == pc]
        for pc in pcs
    ]

    best_upper: list[int] | None = None
    best_upper_score = float("inf")

    for comb in itertools.product(*candidate_notes):
        voicing = sorted(comb)
        # ベース音より低いまたは同じ音を含む配置は除外する
        if voicing[0] <= best_bass:
            continue
        # 右手のスパンが1オクターブを超える配置は除外する
        if voicing[-1] - voicing[0] > 12:
            continue
        # b9/alt系以外のコードでは短9度の衝突を回避する
        if not allow_b9 and has_minor_ninth([best_bass] + voicing):
            continue

        avg_pitch = sum(voicing) / len(voicing)
        center_penalty = abs(avg_pitch - UPPER_CENTER) * 0.4
        move_cost = 0.0
        if prev_upper is not None:
            for p_curr in voicing:
                move_cost += min(abs(p_curr - p_prev) for p_prev in prev_upper)

        total_score = move_cost + center_penalty
        if total_score < best_upper_score:
            best_upper_score = total_score
            best_upper = voicing

    if best_upper is None:
        return [p + 60 for p in sorted(pcs)]

    return best_upper


def voice_chord(
    cs: harmony.ChordSymbol,
    bass_pc: int,
    prev_bass: int | None = None,
    prev_upper: Sequence[int] | None = None,
    *,
    allow_b9: bool = False,
) -> tuple[int, list[int]]:
    """コードシンボルとベースピッチクラスからベース音と上声部ボイシングの組を返す"""
    best_bass = select_best_bass(bass_pc, prev_bass=prev_bass)
    pcs = get_clean_upper_pitch_classes(cs, bass_pc)
    best_upper = select_best_upper(pcs, best_bass, prev_upper=prev_upper, allow_b9=allow_b9)
    return best_bass, best_upper
