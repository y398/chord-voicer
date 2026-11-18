import logging
from pathlib import Path

from music21 import layout, note, stream
import pytest

from chord_voicer.cli import SAMPLE_SONG_TEXT, main
from chord_voicer.parser import ChordEvent, parse_chord_string
from chord_voicer.score import build_score, generate_scores


def test_build_score_from_sample_text() -> None:
    """サンプルコード進行からピアノ大譜表のScoreが正しく構築されることを確認する"""
    events = parse_chord_string(SAMPLE_SONG_TEXT)
    score = build_score(events, title="Test Song")

    parts = list(score.parts)
    assert len(parts) == 2
    assert parts[0].id == "UpperChords"
    assert parts[1].id == "BassLine"

    staff_groups = list(score.getElementsByClass(layout.StaffGroup))
    assert len(staff_groups) == 1
    assert staff_groups[0].symbol == "brace"

    # 1小節目は休符 R である
    first_measure_upper = list(parts[0].getElementsByClass(stream.Measure))[0]
    assert any(isinstance(el, note.Rest) for el in first_measure_upper.notesAndRests)

    # 転調コマンド(@key=2)を跨いでもDPの先読みが維持され、サビ冒頭D -> A/C# -> Bm7 -> D/AがD3 -> C#3 -> B2 -> A2になる
    bass_midis = [n.pitch.midi for n in parts[1].recurse().notes]
    # Rの後のAメロ+Bメロ(14コード)の次がサビ冒頭4コード
    assert bass_midis[14:18] == [50, 49, 47, 45]


def test_build_score_handles_invalid_chord_with_rest(caplog: pytest.LogCaptureFixture) -> None:
    """不正なコード記号でも例外終了せず休符にフォールバックすることを確認する"""
    events = [ChordEvent(symbol="INVALID_CHORD_XYZ", duration=4.0)]
    with caplog.at_level(logging.ERROR):
        score = build_score(events)

    assert "解析に失敗した" in caplog.text
    upper_part = score.parts[0]
    first_measure = list(upper_part.getElementsByClass(stream.Measure))[0]
    rests = [el for el in first_measure.notesAndRests if isinstance(el, note.Rest)]
    assert len(rests) == 1
    assert rests[0].quarterLength == 4.0


def test_build_score_accepts_legacy_dict_and_tuple_events() -> None:
    """辞書・タプル形式のイベントリストでもScore構築できることを確認する"""
    legacy_events = [
        {"tempo": 120, "key": 2, "time": "4/4"},
        ("D", 2.0),
        ("A/C#", 2.0),
    ]
    score = build_score(legacy_events)
    assert len(list(score.parts[0].getElementsByClass(stream.Measure))) == 1


def test_generate_scores_writes_musicxml_and_midi(tmp_path: Path) -> None:
    """MusicXMLとMIDIの両ファイルが生成されることを確認する"""
    events = parse_chord_string("| C G/B | Am7 F |")
    xml_path = tmp_path / "out" / "score.musicxml"
    midi_path = tmp_path / "out" / "score.mid"

    written_xml, written_midi = generate_scores(
        events,
        xml_output_path=xml_path,
        midi_output_path=midi_path,
        title="Unit Test",
    )

    assert written_xml == xml_path
    assert written_midi == midi_path
    assert xml_path.is_file() and xml_path.stat().st_size > 0
    assert midi_path.is_file() and midi_path.stat().st_size > 0


def test_cli_init_sample_and_convert(tmp_path: Path) -> None:
    """CLIのサンプル生成とスコア生成が一連で動作することを確認する"""
    sample_file = tmp_path / "sample.txt"
    out_dir = tmp_path / "dist"

    rc_init = main(["--init-sample", str(sample_file)])
    assert rc_init == 0
    assert sample_file.is_file()

    rc_run = main([str(sample_file), "-o", str(out_dir), "--title", "Sample"])
    assert rc_run == 0
    assert (out_dir / "sample.musicxml").is_file()
    assert (out_dir / "sample.mid").is_file()


def test_build_score_preserves_chord_spelling_regardless_of_key_signature() -> None:
    """調号(@key=0)に引きずられずコード本来の異名同音綴りが保持されることを確認する"""
    events = parse_chord_string("@key=0\n| F#7 | Db/G | E7(b9) |\n")
    score = build_score(events)
    measures = list(score.parts[0].getElementsByClass(stream.Measure))

    f_sharp_names = [p.name for p in measures[0].notes[0].pitches]
    assert set(f_sharp_names) == {"F#", "A#", "C#", "E"}

    db_names = [p.name for p in measures[1].notes[0].pitches]
    assert set(db_names) == {"D-", "F", "A-"}

    e7b9_names = [p.name for p in measures[2].notes[0].pitches]
    assert "G#" in e7b9_names
    assert "F" in e7b9_names
