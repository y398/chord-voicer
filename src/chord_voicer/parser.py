from dataclasses import dataclass
import logging
from pathlib import Path
import re
from typing import TypeAlias

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ControlEvent:
    """テンポ・調号・拍子などの制御コマンドを表すイベント"""

    tempo: int | None = None
    key: int | None = None
    time: str | None = None


@dataclass(frozen=True)
class ChordEvent:
    """コード記号（または休符R）と拍数（4分音符=1.0基準）を表すイベント"""

    symbol: str
    duration: float


Event: TypeAlias = ControlEvent | ChordEvent


def parse_chord_string(text: str) -> list[Event]:
    """小節線(|)区切りのコード進行テキストを解析し、イベントリストを返す

    例: | C G/B | Am7:3 C/G:1 |
    """
    events: list[Event] = []
    current_beats_per_measure = 4.0  # デフォルトは4/4拍子

    for line_num, raw_line in enumerate(text.splitlines(), 1):
        # 行頭または空白の後ろにある "#" 以降のみをコメントとして除去し、A/C# や D/F# の # を保護する
        line = re.sub(r"(?:^|\s+)#.*$", "", raw_line).strip()
        if not line:
            continue

        # 制御コマンド行 (@tempo=120 @key=2 @time=3/4 など) を解析する
        if line.startswith("@"):
            tempo_val: int | None = None
            key_val: int | None = None
            time_val: str | None = None

            for token in line.split():
                if token.startswith("@") and "=" in token:
                    k, v = token[1:].split("=", 1)
                    k = k.lower()
                    if k == "tempo":
                        tempo_val = int(v)
                    elif k == "key":
                        key_val = int(v)
                    elif k == "time":
                        time_val = v
                        num, den = map(int, v.split("/"))
                        current_beats_per_measure = num * (4.0 / den)

            if tempo_val is not None or key_val is not None or time_val is not None:
                events.append(ControlEvent(tempo=tempo_val, key=key_val, time=time_val))
            continue

        # 小節(|)ごとの解析を行う
        measures = [m.strip() for m in line.split("|") if m.strip()]
        for m in measures:
            tokens = m.split()
            if not tokens:
                continue

            # 拍数の個別指定 (:3 など) があるか確認する
            if any(":" in t for t in tokens):
                total_b = 0.0
                for t in tokens:
                    if ":" in t:
                        sym, b_str = t.split(":", 1)
                        b = float(b_str)
                    else:
                        sym, b = t, 1.0
                    events.append(ChordEvent(symbol=sym, duration=b))
                    total_b += b

                # 拍数ズレがある場合は警告を出す
                if abs(total_b - current_beats_per_measure) > 1e-5:
                    logger.warning(
                        "%d行目: 小節の合計拍数が %s 拍である（規定: %s拍）",
                        line_num,
                        total_b,
                        current_beats_per_measure,
                    )
            else:
                # 拍数指定がなければ小節内のコード数で均等割りにする
                dur = current_beats_per_measure / len(tokens)
                for sym in tokens:
                    events.append(ChordEvent(symbol=sym, duration=dur))

    return events


def parse_chord_text(filepath: str | Path) -> list[Event]:
    """外部テキストファイルを読み込み、コード進行イベントリストを返す"""
    path = Path(filepath)
    content = path.read_text(encoding="utf-8")
    return parse_chord_string(content)
