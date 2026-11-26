#!/usr/bin/env python3
"""Fretboard mapping tool for any tuning. Returns note positions for scales, chords, and intervals.

Usage:
    python3 fretboard.py map DADGAD                         # full fretboard map
    python3 fretboard.py scale DADGAD "D Mixolydian"        # scale overlay
    python3 fretboard.py chord DADGAD "D major"             # chord tones on fretboard
    python3 fretboard.py note DADGAD 3 5                    # note at string 3, fret 5
    python3 fretboard.py intervals DADGAD 2 0 2 2 0 0       # notes for specific fret positions
"""

import sys
import json

CHROMATIC = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']
NOTE_TO_IDX = {}
for i, n in enumerate(CHROMATIC):
    NOTE_TO_IDX[n] = i
    if '#' in n:
        flat = CHROMATIC[(i + 1) % 12] + 'b'
        NOTE_TO_IDX[flat.replace('B' + 'b', 'Bb').replace('E' + 'b', 'Eb').replace('A' + 'b', 'Ab').replace('D' + 'b', 'Db').replace('G' + 'b', 'Gb')] = i

FLAT_MAP = {'Db': 'C#', 'Eb': 'D#', 'Gb': 'F#', 'Ab': 'G#', 'Bb': 'A#'}
for flat, sharp in FLAT_MAP.items():
    NOTE_TO_IDX[flat] = NOTE_TO_IDX[sharp]

TUNING_PRESETS = {
    'STANDARD':   ['E', 'A', 'D', 'G', 'B', 'E'],
    'EADGBE':     ['E', 'A', 'D', 'G', 'B', 'E'],
    'DROPD':      ['D', 'A', 'D', 'G', 'B', 'E'],
    'DADGAD':     ['D', 'A', 'D', 'G', 'A', 'D'],
    'OPENG':      ['D', 'G', 'D', 'G', 'B', 'D'],
    'OPEND':      ['D', 'A', 'D', 'F#', 'A', 'D'],
    'OPENC':      ['C', 'G', 'C', 'G', 'C', 'E'],
    'OPENEM':     ['E', 'B', 'E', 'G', 'B', 'E'],
    'CGCGCE':     ['C', 'G', 'C', 'G', 'C', 'E'],
    'DROPC':      ['C', 'G', 'C', 'F', 'A', 'D'],
    'DSTANDARD':  ['D', 'G', 'C', 'F', 'A', 'D'],
    'HALFSTEPDOWN': ['Eb', 'Ab', 'Db', 'Gb', 'Bb', 'Eb'],
    'NASHVILLE':  ['E', 'A', 'D', 'G', 'B', 'E'],
    'ALLfourths': ['E', 'A', 'D', 'G', 'C', 'F'],
    'NST':        ['C', 'G', 'D', 'A', 'E', 'G'],
}

SCALE_INTERVALS = {
    'major':            [0, 2, 4, 5, 7, 9, 11],
    'ionian':           [0, 2, 4, 5, 7, 9, 11],
    'minor':            [0, 2, 3, 5, 7, 8, 10],
    'natural minor':    [0, 2, 3, 5, 7, 8, 10],
    'aeolian':          [0, 2, 3, 5, 7, 8, 10],
    'dorian':           [0, 2, 3, 5, 7, 9, 10],
    'phrygian':         [0, 1, 3, 5, 7, 8, 10],
    'lydian':           [0, 2, 4, 6, 7, 9, 11],
    'mixolydian':       [0, 2, 4, 5, 7, 9, 10],
    'locrian':          [0, 1, 3, 5, 6, 8, 10],
    'harmonic minor':   [0, 2, 3, 5, 7, 8, 11],
    'melodic minor':    [0, 2, 3, 5, 7, 9, 11],
    'pentatonic major': [0, 2, 4, 7, 9],
    'pentatonic minor': [0, 3, 5, 7, 10],
    'blues':            [0, 3, 5, 6, 7, 10],
    'whole tone':       [0, 2, 4, 6, 8, 10],
    'diminished':       [0, 2, 3, 5, 6, 8, 9, 11],
    'chromatic':        list(range(12)),
    'hungarian minor':  [0, 2, 3, 6, 7, 8, 11],
    'phrygian dominant':[0, 1, 4, 5, 7, 8, 10],
    'double harmonic':  [0, 1, 4, 5, 7, 8, 11],
}

CHORD_INTERVALS = {
    'major':     [0, 4, 7],
    'minor':     [0, 3, 7],
    'dim':       [0, 3, 6],
    'aug':       [0, 4, 8],
    '7':         [0, 4, 7, 10],
    'maj7':      [0, 4, 7, 11],
    'min7':      [0, 3, 7, 10],
    'dim7':      [0, 3, 6, 9],
    'sus2':      [0, 2, 7],
    'sus4':      [0, 5, 7],
    'add9':      [0, 4, 7, 14],
    '6':         [0, 4, 7, 9],
    'min6':      [0, 3, 7, 9],
    '9':         [0, 4, 7, 10, 14],
    'min9':      [0, 3, 7, 10, 14],
    'maj9':      [0, 4, 7, 11, 14],
    '11':        [0, 4, 7, 10, 14, 17],
    '13':        [0, 4, 7, 10, 14, 17, 21],
    '7sus4':     [0, 5, 7, 10],
    'minmaj7':   [0, 3, 7, 11],
    'aug7':      [0, 4, 8, 10],
    '5':         [0, 7],
}

NUM_FRETS = 24


def parse_tuning(tuning_str):
    key = tuning_str.upper().replace(' ', '').replace('-', '')
    if key in TUNING_PRESETS:
        return TUNING_PRESETS[key]
    notes = []
    i = 0
    s = tuning_str.strip()
    while i < len(s):
        if i + 1 < len(s) and s[i + 1] in '#b':
            notes.append(s[i:i+2])
            i += 2
        elif s[i].isalpha():
            notes.append(s[i])
            i += 1
        else:
            i += 1
    if len(notes) < 4:
        print(f"Error: Could not parse tuning '{tuning_str}'. Use format like DADGAD or D-A-D-G-A-D", file=sys.stderr)
        sys.exit(1)
    return notes


def note_at_fret(open_note, fret):
    idx = NOTE_TO_IDX.get(open_note)
    if idx is None:
        return '?'
    return CHROMATIC[(idx + fret) % 12]


def fretboard_map(tuning, num_frets=NUM_FRETS):
    result = {}
    for s_num, open_note in enumerate(tuning, 1):
        string_data = {}
        for fret in range(num_frets + 1):
            string_data[fret] = note_at_fret(open_note, fret)
        result[f"S{s_num}_{open_note}"] = string_data
    return result


def scale_on_fretboard(tuning, root, scale_name, num_frets=NUM_FRETS):
    scale_name_lower = scale_name.lower()
    if scale_name_lower not in SCALE_INTERVALS:
        print(f"Error: Unknown scale '{scale_name}'. Available: {', '.join(sorted(SCALE_INTERVALS.keys()))}", file=sys.stderr)
        sys.exit(1)
    intervals = SCALE_INTERVALS[scale_name_lower]
    root_idx = NOTE_TO_IDX.get(root)
    if root_idx is None:
        print(f"Error: Unknown root note '{root}'", file=sys.stderr)
        sys.exit(1)
    scale_notes = set(CHROMATIC[(root_idx + iv) % 12] for iv in intervals)
    result = {}
    for s_num, open_note in enumerate(tuning, 1):
        positions = []
        for fret in range(num_frets + 1):
            n = note_at_fret(open_note, fret)
            if n in scale_notes:
                is_root = (n == CHROMATIC[root_idx])
                positions.append({'fret': fret, 'note': n, 'root': is_root})
        result[f"S{s_num}_{open_note}"] = positions
    result['_scale_notes'] = sorted(scale_notes, key=lambda n: NOTE_TO_IDX.get(n, 0))
    return result


def chord_on_fretboard(tuning, root, chord_type, num_frets=NUM_FRETS):
    chord_type_lower = chord_type.lower().strip()
    if chord_type_lower not in CHORD_INTERVALS:
        print(f"Error: Unknown chord type '{chord_type}'. Available: {', '.join(sorted(CHORD_INTERVALS.keys()))}", file=sys.stderr)
        sys.exit(1)
    intervals = CHORD_INTERVALS[chord_type_lower]
    root_idx = NOTE_TO_IDX.get(root)
    if root_idx is None:
        print(f"Error: Unknown root note '{root}'", file=sys.stderr)
        sys.exit(1)
    chord_notes = set(CHROMATIC[(root_idx + iv) % 12] for iv in intervals)
    result = {}
    for s_num, open_note in enumerate(tuning, 1):
        positions = []
        for fret in range(num_frets + 1):
            n = note_at_fret(open_note, fret)
            if n in chord_notes:
                is_root = (n == CHROMATIC[root_idx])
                positions.append({'fret': fret, 'note': n, 'root': is_root})
        result[f"S{s_num}_{open_note}"] = positions
    result['_chord_notes'] = sorted(chord_notes, key=lambda n: NOTE_TO_IDX.get(n, 0))
    return result


def note_at_position(tuning, string_num, fret):
    if string_num < 1 or string_num > len(tuning):
        return {'error': f'String {string_num} out of range (1-{len(tuning)})'}
    return {'string': string_num, 'fret': fret, 'note': note_at_fret(tuning[string_num - 1], fret)}


def notes_from_frets(tuning, fret_list):
    results = []
    for s_num, fret in enumerate(fret_list, 1):
        if s_num > len(tuning):
            break
        if fret < 0:
            results.append({'string': s_num, 'fret': 'X', 'note': 'muted'})
        else:
            results.append({'string': s_num, 'fret': fret, 'note': note_at_fret(tuning[s_num - 1], fret)})
    return results


def print_fretboard_ascii(tuning, highlight_notes=None, num_frets=15):
    """Print an ASCII fretboard diagram."""
    if highlight_notes is None:
        highlight_notes = set()
    header = "     " + "".join(f"{f:<4}" for f in range(num_frets + 1))
    print(header)
    print("     " + "─" * (4 * (num_frets + 1)))
    for s_num, open_note in reversed(list(enumerate(tuning, 1))):
        row = f"S{s_num} {open_note:>2}│"
        for fret in range(num_frets + 1):
            n = note_at_fret(open_note, fret)
            if n in highlight_notes:
                row += f"[{n:>2}]"
            else:
                row += f" {n:>2} "
        print(row)
    print("     " + "─" * (4 * (num_frets + 1)))


if __name__ == '__main__':
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(0)

    cmd = sys.argv[1].lower()
    tuning_str = sys.argv[2]
    tuning = parse_tuning(tuning_str)

    if cmd == 'map':
        data = fretboard_map(tuning)
        print(f"Tuning: {' '.join(tuning)} (low to high)")
        print(json.dumps(data, indent=2))

    elif cmd == 'scale':
        if len(sys.argv) < 4:
            print("Usage: fretboard.py scale TUNING 'ROOT SCALE_NAME'")
            sys.exit(1)
        parts = ' '.join(sys.argv[3:]).strip().split(None, 1)
        root = parts[0]
        scale_name = parts[1] if len(parts) > 1 else 'major'
        data = scale_on_fretboard(tuning, root, scale_name)
        print(f"Tuning: {' '.join(tuning)} | Scale: {root} {scale_name}")
        print(f"Scale notes: {', '.join(data['_scale_notes'])}")
        print()
        root_idx = NOTE_TO_IDX.get(root, 0)
        highlight = set(CHROMATIC[(root_idx + iv) % 12] for iv in SCALE_INTERVALS[scale_name.lower()])
        print_fretboard_ascii(tuning, highlight)
        print()
        print(json.dumps(data, indent=2))

    elif cmd == 'chord':
        if len(sys.argv) < 4:
            print("Usage: fretboard.py chord TUNING 'ROOT CHORD_TYPE'")
            sys.exit(1)
        parts = ' '.join(sys.argv[3:]).strip().split(None, 1)
        root = parts[0]
        chord_type = parts[1] if len(parts) > 1 else 'major'
        data = chord_on_fretboard(tuning, root, chord_type)
        print(f"Tuning: {' '.join(tuning)} | Chord: {root} {chord_type}")
        print(f"Chord notes: {', '.join(data['_chord_notes'])}")
        print()
        root_idx = NOTE_TO_IDX.get(root, 0)
        highlight = set(CHROMATIC[(root_idx + iv) % 12] for iv in CHORD_INTERVALS[chord_type.lower()])
        print_fretboard_ascii(tuning, highlight)
        print()
        print(json.dumps(data, indent=2))

    elif cmd == 'note':
        if len(sys.argv) < 5:
            print("Usage: fretboard.py note TUNING STRING_NUM FRET")
            sys.exit(1)
        result = note_at_position(tuning, int(sys.argv[3]), int(sys.argv[4]))
        print(json.dumps(result, indent=2))

    elif cmd == 'intervals' or cmd == 'frets':
        if len(sys.argv) < 4:
            print("Usage: fretboard.py intervals TUNING FRET1 FRET2 ... (-1 for muted)")
            sys.exit(1)
        frets = [int(f) for f in sys.argv[3:]]
        result = notes_from_frets(tuning, frets)
        print(f"Tuning: {' '.join(tuning)}")
        print(json.dumps(result, indent=2))

    else:
        print(f"Unknown command: {cmd}")
        print(__doc__)
        sys.exit(1)
