"""コード進行テキストから滑らかなピアノボイシングのMusicXMLとMIDIを生成するパッケージ"""

from chord_voicer.cli import main
from chord_voicer.normalizer import (
    has_flat_ninth_tension,
    normalize_chord_symbol,
    parse_chord_and_bass,
    parse_chord_and_bass_pitch,
)
from chord_voicer.parser import ChordEvent, ControlEvent, Event, parse_chord_string, parse_chord_text
from chord_voicer.score import build_score, generate_scores, hide_key_signature_accidentals
from chord_voicer.voicing import (
    DEFAULT_WEIGHTS,
    ChordVoicingSpec,
    VoicingWeights,
    analyze_chord_for_voicing,
    get_clean_upper_pitch_classes,
    has_minor_ninth,
    select_best_bass,
    select_best_upper,
    voice_chord,
    voice_progression,
)

__all__ = [
    "ChordEvent",
    "ChordVoicingSpec",
    "ControlEvent",
    "DEFAULT_WEIGHTS",
    "Event",
    "VoicingWeights",
    "analyze_chord_for_voicing",
    "build_score",
    "generate_scores",
    "get_clean_upper_pitch_classes",
    "has_flat_ninth_tension",
    "has_minor_ninth",
    "hide_key_signature_accidentals",
    "main",
    "normalize_chord_symbol",
    "parse_chord_and_bass",
    "parse_chord_and_bass_pitch",
    "parse_chord_string",
    "parse_chord_text",
    "select_best_bass",
    "select_best_upper",
    "voice_chord",
    "voice_progression",
]
