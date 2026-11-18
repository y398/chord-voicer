"""コード進行テキストから滑らかなピアノボイシングのMusicXMLとMIDIを生成するパッケージ"""

from chord_voicer.cli import main
from chord_voicer.normalizer import normalize_chord_symbol, parse_chord_and_bass
from chord_voicer.parser import ChordEvent, ControlEvent, Event, parse_chord_string, parse_chord_text
from chord_voicer.score import build_score, generate_scores, hide_key_signature_accidentals
from chord_voicer.voicing import (
    get_clean_upper_pitch_classes,
    has_minor_ninth,
    select_best_bass,
    select_best_upper,
    voice_chord,
)

__all__ = [
    "ChordEvent",
    "ControlEvent",
    "Event",
    "build_score",
    "generate_scores",
    "get_clean_upper_pitch_classes",
    "has_minor_ninth",
    "hide_key_signature_accidentals",
    "main",
    "normalize_chord_symbol",
    "parse_chord_and_bass",
    "parse_chord_string",
    "parse_chord_text",
    "select_best_bass",
    "select_best_upper",
    "voice_chord",
]
