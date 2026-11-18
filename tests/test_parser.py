import logging
from pathlib import Path

import pytest

from chord_voicer.parser import ChordEvent, ControlEvent, parse_chord_string, parse_chord_text


def test_parse_control_commands_and_measures() -> None:
    """制御コマンドと均等割り小節が正しく解析されることを確認する"""
    text = """
# コメント行
@tempo=124 @key=0 @time=4/4
| C G/B | Am7 C/G |
@time=3/4
| D A/C# Bm7 |
"""
    events = parse_chord_string(text)
    assert events == [
        ControlEvent(tempo=124, key=0, time="4/4"),
        ChordEvent(symbol="C", duration=2.0),
        ChordEvent(symbol="G/B", duration=2.0),
        ChordEvent(symbol="Am7", duration=2.0),
        ChordEvent(symbol="C/G", duration=2.0),
        ControlEvent(tempo=None, key=None, time="3/4"),
        ChordEvent(symbol="D", duration=1.0),
        ChordEvent(symbol="A/C#", duration=1.0),
        ChordEvent(symbol="Bm7", duration=1.0),
    ]


def test_parse_explicit_durations_and_inline_comment() -> None:
    """拍数の個別指定と行内コメントの除去が正しく機能することを確認する"""
    text = "| F△7:3 Fm6:1 | C:2 G Am | # 行末コメント"
    events = parse_chord_string(text)
    assert events == [
        ChordEvent(symbol="F△7", duration=3.0),
        ChordEvent(symbol="Fm6", duration=1.0),
        ChordEvent(symbol="C", duration=2.0),
        ChordEvent(symbol="G", duration=1.0),
        ChordEvent(symbol="Am", duration=1.0),
    ]


def test_parse_sharp_in_chord_is_not_treated_as_comment() -> None:
    """コード記号内のシャープがコメントとして誤除去されないことを確認する"""
    text = "| D A/C# | D/F# A7 |"
    events = parse_chord_string(text)
    assert [e.symbol for e in events if isinstance(e, ChordEvent)] == ["D", "A/C#", "D/F#", "A7"]


def test_parse_beat_mismatch_logs_warning(caplog: pytest.LogCaptureFixture) -> None:
    """小節の合計拍数が拍子と一致しない場合に警告ログが出力されることを確認する"""
    with caplog.at_level(logging.WARNING):
        events = parse_chord_string("| C:2 G:1 |")
    assert len(events) == 2
    assert "合計拍数が 3.0 拍" in caplog.text


def test_parse_chord_text_from_file(tmp_path: Path) -> None:
    """ファイルパスからコード進行を読み込めることを確認する"""
    file_path = tmp_path / "song.txt"
    file_path.write_text("@tempo=100\n| C | G |\n", encoding="utf-8")
    events = parse_chord_text(file_path)
    assert events == [
        ControlEvent(tempo=100, key=None, time=None),
        ChordEvent(symbol="C", duration=4.0),
        ChordEvent(symbol="G", duration=4.0),
    ]
