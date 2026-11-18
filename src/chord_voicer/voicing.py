from collections.abc import Sequence
from dataclasses import dataclass
import itertools

from music21 import harmony

BASS_CENTER = 45  # A2
UPPER_CENTER = 64  # E4
BASS_MIDI_MIN = 36  # C2
BASS_MIDI_MAX = 59  # B3 (全12音で2オクターブを確保する)
UPPER_MIDI_MIN = 52  # E3
UPPER_MIDI_MAX = 76  # E5


@dataclass(frozen=True)
class VoicingWeights:
    """DPおよびボイシング評価で使用するコスト重みの組"""

    bass_move: float = 1.0
    bass_center: float = 0.3
    upper_move: float = 1.0
    upper_center: float = 0.4
    first_inv_fifth_dup_penalty: float = 0.3
    seventh_resolve_bonus: float = 2.5
    seventh_violation_penalty: float = 3.5
    bass_seventh_resolve_bonus: float = 3.0
    bass_seventh_violation_penalty: float = 5.0
    leading_resolve_bonus: float = 2.5
    leading_soprano_penalty: float = 3.5
    leading_violation_penalty: float = 1.5


DEFAULT_WEIGHTS = VoicingWeights()


@dataclass(frozen=True)
class ChordVoicingSpec:
    """コード1つ分の上声部パターン候補と限定進行音情報を保持する"""

    pcs: tuple[int, ...]
    bass_pc: int
    allow_b9: bool
    upper_patterns: tuple[tuple[tuple[int, ...], float], ...]
    seventh_pc: int | None
    leading_pc: int | None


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

    13thコードではアボイドとなる自動補完11thを除外し、5音以上時は重要度の低い音を間引く
    """
    pcs = list(dict.fromkeys(p.pitchClass for p in cs.pitches))  # 順序を保持しつつ重複を排除する
    root_pc = cs.root().pitchClass

    # 13th系コードではmusic21が自動補完する完全11度（アボイドノート）を除外する
    chord_kind = getattr(cs, "chordKind", "") or ""
    if chord_kind.endswith("-13th"):
        eleventh_pc = (root_pc + 5) % 12
        if eleventh_pc in pcs and len(pcs) > 4:
            pcs.remove(eleventh_pc)

    if len(pcs) <= 4:
        return pcs

    fifth_pc = (root_pc + 7) % 12

    # 1. ベースがすでにルートまたは構成音を弾いている場合、上声部から省略する
    if bass_pc == root_pc and root_pc in pcs and len(pcs) > 4:
        pcs.remove(root_pc)
    elif bass_pc in pcs and len(pcs) > 4:
        pcs.remove(bass_pc)

    # 2. それでも5音以上ある場合、完全5度を省略する
    if fifth_pc in pcs and len(pcs) > 4:
        pcs.remove(fifth_pc)

    return pcs


def analyze_chord_for_voicing(
    cs: harmony.ChordSymbol,
    bass_pc: int,
    *,
    allow_b9: bool = False,
    weights: VoicingWeights = DEFAULT_WEIGHTS,
) -> ChordVoicingSpec:
    """和音構造・転回形の重複規則・限定進行音（第7音と導音）を解析する"""
    root_pc = cs.root().pitchClass
    pcs = list(dict.fromkeys(p.pitchClass for p in cs.pitches))
    intervals = {(pc - root_pc) % 12 for pc in pcs}
    bass_iv = (bass_pc - root_pc) % 12

    is_triad_with_third = len(pcs) == 3 and (3 in intervals or 4 in intervals)
    is_dim_triad = len(pcs) == 3 and intervals == {0, 3, 6}

    upper_patterns: list[tuple[tuple[int, ...], float]] = []

    if len(pcs) <= 4:
        if is_triad_with_third:
            if bass_iv in (3, 4):
                # 3和音の第一転回形は第3音重複を避け、根音または第5音を重複させる
                non_bass = [pc for pc in pcs if pc != bass_pc and pc != root_pc]
                if len(non_bass) == 1:
                    fifth_pc = non_bass[0]
                    upper_patterns.append((tuple(sorted([root_pc, root_pc, fifth_pc])), 0.0))
                    upper_patterns.append(
                        (tuple(sorted([root_pc, fifth_pc, fifth_pc])), weights.first_inv_fifth_dup_penalty)
                    )
                if is_dim_triad or not upper_patterns:
                    # 減三和音の第一転回形は第3音を含む配置も標準候補として許容する
                    upper_patterns.append((tuple(sorted(pcs)), 0.0))
            elif bass_iv in (6, 7, 8):
                # 3和音の第二転回形は和声学の原則通り第5音重複を維持する
                upper_patterns.append((tuple(sorted(pcs)), 0.0))
            else:
                upper_patterns.append((tuple(sorted(pcs)), 0.0))
        else:
            if len(pcs) == 4 and bass_pc in pcs and bass_pc != root_pc:
                # 4和音の転回形はベース担当音を上声部から除き、完全4声配置にする
                upper_patterns.append((tuple(sorted(pc for pc in pcs if pc != bass_pc)), 0.0))
            else:
                upper_patterns.append((tuple(sorted(pcs)), 0.0))
    else:
        cleaned = get_clean_upper_pitch_classes(cs, bass_pc)
        upper_patterns.append((tuple(sorted(cleaned)), 0.0))

    # 下降限定進行音（短7度または減7和音の第7音）を特定する
    seventh_pc: int | None = None
    if 10 in intervals:
        seventh_pc = (root_pc + 10) % 12
    elif intervals == {0, 3, 6, 9}:
        seventh_pc = (root_pc + 9) % 12

    # 上行限定進行音（ドミナント7th系の長3度＝導音的音）を特定する
    leading_pc: int | None = None
    if 4 in intervals and 10 in intervals:
        leading_pc = (root_pc + 4) % 12

    return ChordVoicingSpec(
        pcs=tuple(pcs),
        bass_pc=bass_pc,
        allow_b9=allow_b9,
        upper_patterns=tuple(upper_patterns),
        seventh_pc=seventh_pc,
        leading_pc=leading_pc,
    )


def select_best_bass(bass_pc: int, prev_bass: int | None = None) -> int:
    """直前のベース音からの移動距離と音域中心を評価し、最適なベースMIDIノート番号を選ぶ"""
    bass_candidates = [p for p in range(BASS_MIDI_MIN, BASS_MIDI_MAX + 1) if p % 12 == bass_pc]
    return min(
        bass_candidates,
        key=lambda b: (abs(b - prev_bass) if prev_bass is not None else 0) + abs(b - BASS_CENTER) * 0.3,
    )


def _generate_pattern_voicings(
    pat_pcs: Sequence[int],
    best_bass: int,
    *,
    allow_b9: bool = False,
    allow_bass_minor_ninth: bool = False,
    allow_bass_minor_second: bool = False,
) -> list[tuple[int, ...]]:
    """指定されたピッチクラス列（重複許可）から制約を満たす上声部ボイシング候補列を生成する"""
    counts: dict[int, int] = {}
    for pc in pat_pcs:
        counts[pc] = counts.get(pc, 0) + 1

    per_pc_combos: list[list[tuple[int, ...]]] = []
    for pc, cnt in counts.items():
        notes = [p for p in range(UPPER_MIDI_MIN, UPPER_MIDI_MAX + 1) if p % 12 == pc]
        # 同一ピッチクラスを複数置く場合は異なるオクターブの組み合わせのみ生成する
        per_pc_combos.append(list(itertools.combinations(notes, cnt)))

    results: list[tuple[int, ...]] = []
    for grouped in itertools.product(*per_pc_combos):
        flat = sorted(note_val for tup in grouped for note_val in tup)
        if not flat:
            continue
        # ベース音より低いまたは同じ音を含む配置は除外する
        if flat[0] <= best_bass:
            continue
        # ベース音と上声部最低音との短2度(1半音)隣接を除外する
        if not allow_bass_minor_second and flat[0] - best_bass == 1:
            continue
        # 右手のスパンが1オクターブを超える配置は除外する
        if flat[-1] - flat[0] > 12:
            continue
        # b9/alt系以外のコードでは短9度の衝突を回避する
        if not allow_b9:
            if allow_bass_minor_ninth:
                # 候補がない場合の緩和時は上声部内の短9度禁止だけ維持し、ベースとの短9度のみ許可する
                if has_minor_ninth(flat):
                    continue
            elif has_minor_ninth([best_bass] + flat):
                continue
        results.append(tuple(flat))

    return results


def _collect_pattern_voicings_with_fallback(
    patterns: Sequence[tuple[tuple[int, ...], float]],
    bass: int,
    *,
    allow_b9: bool = False,
) -> list[tuple[tuple[int, ...], float]]:
    """制約を段階的に緩和しつつ、指定ベース音に対する上声部候補を収集する"""
    for allow_bass_m9, allow_bass_m2 in (
        (False, False),
        # 通常候補がない場合はベースとの短9度のみを短2度より優先して許可する
        (True, False),
        (True, True),
    ):
        collected: list[tuple[tuple[int, ...], float]] = []
        for pat_pcs, pat_penalty in patterns:
            for voicing in _generate_pattern_voicings(
                pat_pcs,
                bass,
                allow_b9=allow_b9,
                allow_bass_minor_ninth=allow_bass_m9,
                allow_bass_minor_second=allow_bass_m2,
            ):
                collected.append((voicing, pat_penalty))
        if collected:
            return collected
    return []


def select_best_upper(
    pcs: Sequence[int],
    best_bass: int,
    prev_upper: Sequence[int] | None = None,
    *,
    allow_b9: bool = False,
) -> list[int]:
    """上声部のボイシング候補からボイスリーディングが最も滑らかな配置を選ぶ"""
    best_upper: list[int] | None = None
    best_upper_score = float("inf")

    for voicing, _ in _collect_pattern_voicings_with_fallback(
        [(tuple(pcs), 0.0)],
        best_bass,
        allow_b9=allow_b9,
    ):
        avg_pitch = sum(voicing) / len(voicing)
        center_penalty = abs(avg_pitch - UPPER_CENTER) * 0.4
        move_cost = 0.0
        if prev_upper is not None:
            for p_curr in voicing:
                move_cost += min(abs(p_curr - p_prev) for p_prev in prev_upper)

        total_score = move_cost + center_penalty
        if total_score < best_upper_score:
            best_upper_score = total_score
            best_upper = list(voicing)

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
    """単一コードに対して直前の音高のみを参照しベース音と上声部ボイシングの組を返す"""
    best_bass = select_best_bass(bass_pc, prev_bass=prev_bass)
    spec = analyze_chord_for_voicing(cs, bass_pc, allow_b9=allow_b9)

    best_upper: list[int] | None = None
    best_score = float("inf")

    for voicing, pat_penalty in _collect_pattern_voicings_with_fallback(
        spec.upper_patterns,
        best_bass,
        allow_b9=allow_b9,
    ):
        avg_pitch = sum(voicing) / len(voicing)
        center_penalty = abs(avg_pitch - UPPER_CENTER) * DEFAULT_WEIGHTS.upper_center
        move_cost = 0.0
        if prev_upper is not None:
            for p_curr in voicing:
                move_cost += min(abs(p_curr - p_prev) for p_prev in prev_upper)
        total_score = pat_penalty + move_cost + center_penalty
        if total_score < best_score:
            best_score = total_score
            best_upper = list(voicing)

    if best_upper is None:
        cleaned = get_clean_upper_pitch_classes(cs, bass_pc)
        best_upper = [p + 60 for p in sorted(cleaned)]

    return best_bass, best_upper


def _generate_states_for_chord(spec: ChordVoicingSpec) -> list[tuple[int, tuple[int, ...], float]]:
    """DPの1時刻分となる(ベース, 上声部, パターンペナルティ)状態リストを生成する"""
    bass_candidates = [p for p in range(BASS_MIDI_MIN, BASS_MIDI_MAX + 1) if p % 12 == spec.bass_pc]

    for allow_bass_m9, allow_bass_m2 in (
        (False, False),
        # すべてのベース候補で通常条件が満たせない場合、ベースとの短9度のみを短2度より優先して許可する
        (True, False),
        (True, True),
    ):
        unique_states: dict[tuple[int, tuple[int, ...]], float] = {}
        for bass in bass_candidates:
            for pat_pcs, pat_penalty in spec.upper_patterns:
                for voicing in _generate_pattern_voicings(
                    pat_pcs,
                    bass,
                    allow_b9=spec.allow_b9,
                    allow_bass_minor_ninth=allow_bass_m9,
                    allow_bass_minor_second=allow_bass_m2,
                ):
                    key = (bass, voicing)
                    if key not in unique_states or pat_penalty < unique_states[key]:
                        unique_states[key] = pat_penalty
        if unique_states:
            return [(b, u, pen) for (b, u), pen in unique_states.items()]

    # すべての制約で候補が空になった場合は従来のフォールバック配置を1つ以上用意する
    fallback_bass = select_best_bass(spec.bass_pc, prev_bass=None)
    fallback_upper = tuple(p + 60 for p in sorted(spec.upper_patterns[0][0]))
    return [(fallback_bass, fallback_upper, 0.0)]


def _compute_tendency_cost(
    prev_spec: ChordVoicingSpec,
    prev_bass: int,
    prev_upper: tuple[int, ...],
    curr_spec: ChordVoicingSpec,
    curr_bass: int,
    curr_upper: tuple[int, ...],
    weights: VoicingWeights,
) -> float:
    """限定進行音（第7音の下行・導音の上行）に関するソフト制約コストを計算する"""
    cost = 0.0
    curr_pc_set = set(curr_spec.pcs)

    # 1. 第7音の2度下行誘導（解決先が次コードに存在する場合のみ適用する）
    if prev_spec.seventh_pc is not None:
        has_seventh_target = (
            ((prev_spec.seventh_pc - 1) % 12 in curr_pc_set)
            or ((prev_spec.seventh_pc - 2) % 12 in curr_pc_set)
        )
        if has_seventh_target:
            if prev_spec.bass_pc == prev_spec.seventh_pc:
                bass_diff = curr_bass - prev_bass
                if bass_diff in (-1, -2):
                    cost -= weights.bass_seventh_resolve_bonus
                elif bass_diff != 0:
                    cost += weights.bass_seventh_violation_penalty

            for p_note in prev_upper:
                if p_note % 12 == prev_spec.seventh_pc:
                    nearest = min(curr_upper, key=lambda c: (abs(c - p_note), c))
                    diff = nearest - p_note
                    if diff in (-1, -2):
                        cost -= weights.seventh_resolve_bonus
                    elif diff != 0:
                        cost += weights.seventh_violation_penalty

    # 2. ドミナント長3度（導音的機能）の半音上行誘導（解決先が次コードに存在する場合のみ適用する）
    if prev_spec.leading_pc is not None and ((prev_spec.leading_pc + 1) % 12 in curr_pc_set):
        for p_note in prev_upper:
            if p_note % 12 == prev_spec.leading_pc:
                nearest = min(curr_upper, key=lambda c: (abs(c - p_note), c))
                diff = nearest - p_note
                if diff == 1:
                    cost -= weights.leading_resolve_bonus
                elif p_note == prev_upper[-1]:
                    # 最上声（ソプラノ相当）の導音未解決には強いペナルティを与える
                    cost += weights.leading_soprano_penalty
                elif diff not in (-1, -2):
                    # 内声の2度下行は完全和音を作る伝統的例外として許容し、それ以外の跳躍のみ減点する
                    cost += weights.leading_violation_penalty

    return cost


def voice_progression(
    items: Sequence[tuple[harmony.ChordSymbol, int, bool]],
    *,
    weights: VoicingWeights = DEFAULT_WEIGHTS,
) -> list[tuple[int, list[int]]]:
    """連続したコード列に対しDP（ビタビ探索）で全体最適なボイシング列を算出する"""
    if not items:
        return []

    specs = [
        analyze_chord_for_voicing(cs, bass_pc, allow_b9=allow_b9, weights=weights)
        for cs, bass_pc, allow_b9 in items
    ]
    all_states = [_generate_states_for_chord(spec) for spec in specs]

    n_chords = len(specs)
    dp_costs: list[list[float]] = []
    back_ptrs: list[list[int]] = []

    # 初期時刻のノードコストを計算する
    init_costs = [
        pen
        + abs(bass - BASS_CENTER) * weights.bass_center
        + abs((sum(upper) / len(upper)) - UPPER_CENTER) * weights.upper_center
        for bass, upper, pen in all_states[0]
    ]
    dp_costs.append(init_costs)
    back_ptrs.append([-1] * len(all_states[0]))

    # 遷移コストを累積し各状態の最適前任状態を記録する
    for idx in range(1, n_chords):
        prev_spec = specs[idx - 1]
        curr_spec = specs[idx]
        prev_states = all_states[idx - 1]
        curr_states = all_states[idx]
        prev_dp = dp_costs[idx - 1]

        curr_dp: list[float] = []
        curr_back: list[int] = []

        for curr_bass, curr_upper, curr_pen in curr_states:
            node_cost = (
                curr_pen
                + abs(curr_bass - BASS_CENTER) * weights.bass_center
                + abs((sum(curr_upper) / len(curr_upper)) - UPPER_CENTER) * weights.upper_center
            )
            best_total = float("inf")
            best_prev_idx = 0

            for p_idx, (prev_bass, prev_upper, _) in enumerate(prev_states):
                bass_move_cost = abs(curr_bass - prev_bass) * weights.bass_move
                forward_move = sum(min(abs(c - p) for p in prev_upper) for c in curr_upper)
                backward_move = sum(min(abs(c - p) for c in curr_upper) for p in prev_upper)
                upper_move_cost = 0.5 * (forward_move + backward_move) * weights.upper_move

                tendency_cost = _compute_tendency_cost(
                    prev_spec,
                    prev_bass,
                    prev_upper,
                    curr_spec,
                    curr_bass,
                    curr_upper,
                    weights,
                )

                total = prev_dp[p_idx] + node_cost + bass_move_cost + upper_move_cost + tendency_cost
                if total < best_total:
                    best_total = total
                    best_prev_idx = p_idx

            curr_dp.append(best_total)
            curr_back.append(best_prev_idx)

        dp_costs.append(curr_dp)
        back_ptrs.append(curr_back)

    # 最終時刻の最小コスト状態からバックトラックしてボイシング列を復元する
    best_last_idx = min(range(len(dp_costs[-1])), key=lambda k: dp_costs[-1][k])
    chosen_indices = [0] * n_chords
    cur = best_last_idx
    for idx in range(n_chords - 1, -1, -1):
        chosen_indices[idx] = cur
        cur = back_ptrs[idx][cur]

    return [
        (all_states[idx][chosen_indices[idx]][0], list(all_states[idx][chosen_indices[idx]][1]))
        for idx in range(n_chords)
    ]
