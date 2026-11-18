from collections.abc import Sequence
import logging
from pathlib import Path
from typing import Any

from music21 import chord, clef, instrument, key, layout, metadata, meter, note, stream, tempo

from chord_voicer.normalizer import normalize_chord_symbol, parse_chord_and_bass
from chord_voicer.parser import ChordEvent, ControlEvent, Event
from chord_voicer.voicing import voice_chord

logger = logging.getLogger(__name__)


def hide_key_signature_accidentals(part: stream.Part) -> None:
    """小節ごとの調号にすでに含まれている臨時記号（転調後の重複♯や♭）を非表示にする"""
    current_ks = key.KeySignature(0)
    for m in part.getElementsByClass(stream.Measure):
        ks_list = m.getElementsByClass(key.KeySignature)
        if ks_list:
            current_ks = ks_list[-1]
        # 現在の調号に含まれる音名と変化記号のマップ（例: {'F': 'sharp', 'C': 'sharp'}）を構築する
        altered_map = {p.step: p.accidental.name for p in current_ks.alteredPitches if p.accidental}

        for n in m.notes:
            pitches = n.pitches if isinstance(n, chord.Chord) else [n.pitch]
            for p in pitches:
                if p.accidental:
                    expected = altered_map.get(p.step)
                    if expected == p.accidental.name:
                        p.accidental.displayStatus = False
                    elif expected is None and p.accidental.name == "natural":
                        p.accidental.displayStatus = False


def _coerce_event(item: Event | dict[str, Any] | tuple[str, float]) -> Event:
    """互換性のため辞書・タプル形式のイベントもControlEvent/ChordEventに変換する"""
    if isinstance(item, (ControlEvent, ChordEvent)):
        return item
    if isinstance(item, dict):
        return ControlEvent(
            tempo=item.get("tempo"),
            key=item.get("key"),
            time=item.get("time"),
        )
    raw_symbol, duration = item
    return ChordEvent(symbol=raw_symbol, duration=duration)


def build_score(
    events: Sequence[Event | dict[str, Any] | tuple[str, float]],
    title: str = "Chord Progression",
) -> stream.Score:
    """解析済みイベントリストからピアノ大譜表（右手:和音 / 左手:ベース）のScoreオブジェクトを構築する"""
    score = stream.Score()
    score.insert(0, metadata.Metadata(title=title, composer=""))

    # 上声部（ピアノ右手）を初期化する
    upper_part = stream.Part(id="UpperChords")
    upper_part.insert(0, instrument.Piano())
    upper_part.partName = "Piano"
    upper_part.append(clef.TrebleClef())

    # ベース部（ピアノ左手）を初期化する
    bass_part = stream.Part(id="BassLine")
    bass_part.insert(0, instrument.Piano())
    bass_part.partName = ""
    bass_part.append(clef.BassClef())

    initialized_key = False
    initialized_time = False
    prev_bass: int | None = None
    prev_upper: list[int] | None = None

    for raw_item in events:
        item = _coerce_event(raw_item)
        if isinstance(item, ControlEvent):
            if item.tempo is not None:
                upper_part.append(tempo.MetronomeMark(number=item.tempo))
            if item.key is not None:
                upper_part.append(key.KeySignature(item.key))
                bass_part.append(key.KeySignature(item.key))
                initialized_key = True
            if item.time is not None:
                upper_part.append(meter.TimeSignature(item.time))
                bass_part.append(meter.TimeSignature(item.time))
                initialized_time = True
            continue

        if not initialized_key:
            upper_part.append(key.KeySignature(0))
            bass_part.append(key.KeySignature(0))
            initialized_key = True
        if not initialized_time:
            upper_part.append(meter.TimeSignature("4/4"))
            bass_part.append(meter.TimeSignature("4/4"))
            initialized_time = True

        raw_symbol = item.symbol
        duration = item.duration

        if raw_symbol.upper() == "R":
            upper_part.append(note.Rest(quarterLength=duration))
            bass_part.append(note.Rest(quarterLength=duration))
            continue

        norm_symbol = normalize_chord_symbol(raw_symbol)
        try:
            cs, bass_pc = parse_chord_and_bass(norm_symbol)
        except Exception as e:
            logger.error("コード '%s' (%s) の解析に失敗した: %s", raw_symbol, norm_symbol, e)
            upper_part.append(note.Rest(quarterLength=duration))
            bass_part.append(note.Rest(quarterLength=duration))
            continue

        allow_b9 = any(tag in norm_symbol for tag in ("b9", "-9", "alt"))
        best_bass, best_upper = voice_chord(
            cs,
            bass_pc,
            prev_bass=prev_bass,
            prev_upper=prev_upper,
            allow_b9=allow_b9,
        )

        prev_bass = best_bass
        prev_upper = best_upper

        u_chord = chord.Chord(best_upper, quarterLength=duration)
        b_note = note.Note(best_bass, quarterLength=duration)

        for p in list(u_chord.pitches) + [b_note.pitch]:
            if p.accidental and p.accidental.name == "natural":
                p.accidental = None
            if allow_b9 and p.name in ("E#", "G#"):
                p.getEnharmonic(inPlace=True)

        upper_part.append(u_chord)
        bass_part.append(b_note)

    score.insert(0, upper_part)
    score.insert(0, bass_part)

    # ピアノ大譜表（中括弧 { で上下段を連結）を設定する
    staff_group = layout.StaffGroup([upper_part, bass_part], name="Piano", symbol="brace", barTogether=True)
    score.insert(0, staff_group)

    # 小節化・臨時記号の再計算と調号重複シャープの非表示化を実行する
    score.makeMeasures(inPlace=True)
    score.makeAccidentals(inPlace=True, overrideStatus=True)
    hide_key_signature_accidentals(upper_part)
    hide_key_signature_accidentals(bass_part)

    return score


def generate_scores(
    events: Sequence[Event | dict[str, Any] | tuple[str, float]],
    xml_output_path: str | Path | None = "output_score.musicxml",
    midi_output_path: str | Path | None = "output_chords.mid",
    title: str = "Chord Progression",
) -> tuple[Path | None, Path | None]:
    """解析済みイベントリストからMusicXMLおよびMIDIファイルを生成する"""
    score = build_score(events, title=title)

    written_xml: Path | None = None
    written_midi: Path | None = None

    if xml_output_path is not None:
        written_xml = Path(xml_output_path)
        written_xml.parent.mkdir(parents=True, exist_ok=True)
        score.write("musicxml", fp=str(written_xml))

    if midi_output_path is not None:
        written_midi = Path(midi_output_path)
        written_midi.parent.mkdir(parents=True, exist_ok=True)
        score.write("midi", fp=str(written_midi))

    return written_xml, written_midi
