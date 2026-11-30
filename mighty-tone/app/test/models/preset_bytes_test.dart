import 'dart:io';
import 'dart:typed_data';

import 'package:test/test.dart';

import 'package:space_tones/core/models/preset_bytes.dart';
import 'package:space_tones/core/models/preset_validator.dart';

/// Expected values for each of the 7 r22 seeded slots.
///
/// Source: seed_v5_bank_r21.py CAPTURES list + extraction output.
/// All 7 slots were seeded with bass=12, mid=12, treble=12, mix=100
/// (NAM_DEFAULTS from r21: 48/12/12/12/100/48, with per-slot gain/out/level).
const _expectedSlots = [
  // slot 0
  {
    'name': 'Twin Reverb 73',
    'masterVolume': 80,
    'namGain': 30,
    'namBass': 12,
    'namMid': 12,
    'namTreble': 12,
    'namMix': 100,
    'namOut': 48,
    'namMarker': [78, 1, 7],
    'ampP7P8': [50, 50],
  },
  // slot 1
  {
    'name': 'Dumble SSS',
    'masterVolume': 58,
    'namGain': 35,
    'namBass': 12,
    'namMid': 12,
    'namTreble': 12,
    'namMix': 100,
    'namOut': 48,
    'namMarker': [78, 1, 7],
    'ampP7P8': [50, 50],
  },
  // slot 2
  {
    'name': 'Dumble ODS 102',
    'masterVolume': 55,
    'namGain': 50,
    'namBass': 12,
    'namMid': 12,
    'namTreble': 12,
    'namMix': 100,
    'namOut': 48,
    'namMarker': [78, 1, 7],
    'ampP7P8': [50, 50],
  },
  // slot 3
  {
    'name': 'Marshall JTM45',
    'masterVolume': 55,
    'namGain': 60,
    'namBass': 12,
    'namMid': 12,
    'namTreble': 12,
    'namMix': 100,
    'namOut': 48,
    'namMarker': [78, 1, 7],
    'ampP7P8': [50, 50],
  },
  // slot 4
  {
    'name': 'Mesa Mark IIC+',
    'masterVolume': 55,
    'namGain': 62,
    'namBass': 12,
    'namMid': 12,
    'namTreble': 12,
    'namMix': 100,
    'namOut': 48,
    'namMarker': [78, 1, 7],
    'ampP7P8': [50, 50],
  },
  // slot 5
  {
    'name': 'AER Compact XL',
    'masterVolume': 66,
    'namGain': 35,
    'namBass': 12,
    'namMid': 12,
    'namTreble': 12,
    'namMix': 100,
    'namOut': 90,
    'namMarker': [78, 1, 7],
    'ampP7P8': [50, 50],
  },
  // slot 6
  {
    'name': 'Vox AC30',
    'masterVolume': 52,
    'namGain': 55,
    'namBass': 12,
    'namMid': 12,
    'namTreble': 12,
    'namMix': 100,
    'namOut': 48,
    'namMarker': [78, 1, 7],
    'ampP7P8': [50, 50],
  },
];

/// Load a fixture file relative to the project test/fixtures directory.
Uint8List _loadFixture(String filename) {
  // Resolve relative to this test file's location.
  final testDir = Directory(
    '${Directory.current.path}/test/fixtures',
  );
  final file = File('${testDir.path}/$filename');
  if (!file.existsSync()) {
    // Try from the app root (when run from the app directory).
    final altFile = File('test/fixtures/$filename');
    if (!altFile.existsSync()) {
      throw FileSystemException('Fixture not found', filename);
    }
    return altFile.readAsBytesSync();
  }
  return file.readAsBytesSync();
}

void main() {
  // ======================================================================
  // Golden tests: 7 seeded slots from r22 binary
  // ======================================================================
  group('golden fixtures (r22 seeded bank)', () {
    for (var slot = 0; slot < 7; slot++) {
      final expected = _expectedSlots[slot];

      group('slot $slot (${expected['name']})', () {
        late Uint8List rawBytes;
        late PresetBytes preset;

        setUpAll(() {
          rawBytes = _loadFixture('r22_slot$slot.bin');
          preset = PresetBytes(rawBytes);
        });

        test('fixture is 128 bytes', () {
          expect(rawBytes.length, 128);
        });

        test('name matches', () {
          expect(preset.name, expected['name']);
        });

        test('hasNamMarker is true', () {
          expect(preset.hasNamMarker, isTrue);
        });

        test('namMix is 100 (all seeded presets have full wet)', () {
          expect(preset.namMix, 100);
        });

        test('masterVolume matches expected', () {
          expect(preset.masterVolume, expected['masterVolume']);
        });

        test('NAM controls match expected', () {
          expect(preset.namGain, expected['namGain']);
          expect(preset.namBass, expected['namBass']);
          expect(preset.namMid, expected['namMid']);
          expect(preset.namTreble, expected['namTreble']);
          expect(preset.namMix, expected['namMix']);
          expect(preset.namOut, expected['namOut']);
        });

        test('NAM marker bytes match expected', () {
          final markerExpected = expected['namMarker'] as List;
          expect(preset[125], markerExpected[0]);
          expect(preset[126], markerExpected[1]);
          expect(preset[127], markerExpected[2]);
        });

        test('AMP P7/P8 are stock values (50, 50)', () {
          expect(preset.ampP7, 50);
          expect(preset.ampP8, 50);
        });

        test('round-trip: toBytes() == original bytes', () {
          expect(preset.toBytes(), equals(rawBytes.toList()));
        });

        test('chain order is [0,1,2,3,4,5,6,7,8,9,10]', () {
          expect(preset.chainOrder, [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10]);
        });

        test('all bytes are <= 127', () {
          for (var i = 0; i < 128; i++) {
            expect(preset[i], lessThanOrEqualTo(127),
                reason: 'p[$i] = ${preset[i]}');
          }
        });
      });
    }
  });

  // ======================================================================
  // Range validation
  // ======================================================================
  group('range validation', () {
    late PresetBytes preset;

    setUp(() {
      preset = PresetBytes(_loadFixture('r22_slot0.bin'));
    });

    test('namGain = 101 throws RangeError', () {
      expect(() => preset.namGain = 101, throwsRangeError);
    });

    test('namGain = 100 succeeds (r24 stored range)', () {
      preset.namGain = 100;
      expect(preset.namGain, 100);
    });

    test('namGain = 0 succeeds', () {
      preset.namGain = 0;
      expect(preset.namGain, 0);
    });

    test('namBass = 101 throws RangeError', () {
      expect(() => preset.namBass = 101, throwsRangeError);
    });

    test('namMid = -1 throws RangeError', () {
      expect(() => preset.namMid = -1, throwsRangeError);
    });

    test('namTreble = 101 throws RangeError', () {
      expect(() => preset.namTreble = 101, throwsRangeError);
    });

    test('namMix = 101 throws RangeError', () {
      expect(() => preset.namMix = 101, throwsRangeError);
    });

    test('namOut = 101 throws RangeError', () {
      expect(() => preset.namOut = 101, throwsRangeError);
    });

    test('masterVolume = 101 throws RangeError', () {
      expect(() => preset.masterVolume = 101, throwsRangeError);
    });

    test('masterVolume = -1 throws RangeError', () {
      expect(() => preset.masterVolume = -1, throwsRangeError);
    });

    test('namRecordLevel = 97 throws RangeError', () {
      expect(() => preset.namRecordLevel = 97, throwsRangeError);
    });

    test('node index out of range throws RangeError', () {
      expect(() => preset.isNodeBypassed(11), throwsRangeError);
      expect(() => preset.isNodeBypassed(-1), throwsRangeError);
    });

    test('model index > 63 throws RangeError', () {
      expect(() => preset.setNodeModel(0, 64), throwsRangeError);
    });

    test('byte operator[] out of range throws RangeError', () {
      expect(() => preset[128], throwsRangeError);
      expect(() => preset[-1], throwsRangeError);
    });

    test('byte operator[]= value > 127 throws RangeError', () {
      expect(() => preset[0] = 128, throwsRangeError);
    });

    test('constructor with wrong length throws ArgumentError', () {
      expect(() => PresetBytes(List.filled(100, 0)), throwsArgumentError);
      expect(() => PresetBytes(List.filled(129, 0)), throwsArgumentError);
    });
  });

  // ======================================================================
  // Preserve bytes: only the targeted byte should change
  // ======================================================================
  group('preserve bytes', () {
    test('setting masterVolume changes only byte 84', () {
      final original = _loadFixture('r22_slot0.bin');
      final preset = PresetBytes(original);
      final before = preset.toBytes();

      preset.masterVolume = 50;

      final after = preset.toBytes();
      for (var i = 0; i < 128; i++) {
        if (i == 84) {
          expect(after[i], 50, reason: 'byte 84 should be 50');
        } else {
          expect(after[i], before[i], reason: 'byte $i should be unchanged');
        }
      }
    });

    test('setting namGain changes only byte 27', () {
      final original = _loadFixture('r22_slot0.bin');
      final preset = PresetBytes(original);
      final before = preset.toBytes();

      preset.namGain = 80;

      final after = preset.toBytes();
      for (var i = 0; i < 128; i++) {
        if (i == 27) {
          expect(after[i], 80);
        } else {
          expect(after[i], before[i], reason: 'byte $i should be unchanged');
        }
      }
    });

    test('setting name changes only bytes 100..115', () {
      final original = _loadFixture('r22_slot0.bin');
      final preset = PresetBytes(original);
      final before = preset.toBytes();

      preset.name = 'Test';

      final after = preset.toBytes();
      for (var i = 0; i < 128; i++) {
        if (i >= 100 && i < 116) {
          // Name bytes changed
        } else {
          expect(after[i], before[i], reason: 'byte $i should be unchanged');
        }
      }
      expect(preset.name, 'Test');
    });

    test('setNodeBypass changes only the node head byte', () {
      final original = _loadFixture('r22_slot0.bin');
      final preset = PresetBytes(original);
      final before = preset.toBytes();

      // CMP is node 1, currently bypassed (0x41 = model 1 | 0x40)
      expect(preset.isNodeBypassed(1), isTrue);
      preset.setNodeBypass(1, false);
      expect(preset.isNodeBypassed(1), isFalse);

      final after = preset.toBytes();
      for (var i = 0; i < 128; i++) {
        if (i == 1) {
          expect(after[i], before[i] & ~0x40);
        } else {
          expect(after[i], before[i], reason: 'byte $i should be unchanged');
        }
      }
    });

    test('setNodeModel preserves bypass bit', () {
      final original = _loadFixture('r22_slot0.bin');
      final preset = PresetBytes(original);

      // EFX is node 2, currently bypassed with model 1
      expect(preset.isNodeBypassed(2), isTrue);
      expect(preset.nodeModel(2), 1);

      preset.setNodeModel(2, 5);

      expect(preset.nodeModel(2), 5);
      expect(preset.isNodeBypassed(2), isTrue);
    });
  });

  // ======================================================================
  // valid_effects: all 7 r22 slots pass validation
  // ======================================================================
  group('valid_effects', () {
    for (var slot = 0; slot < 7; slot++) {
      test('r22 slot $slot passes isValidPreset()', () {
        final bytes = _loadFixture('r22_slot$slot.bin');
        final preset = PresetBytes(bytes);
        final errors = validatePresetErrors(preset);
        expect(isValidPreset(preset), isTrue,
            reason: errors ?? 'no errors');
      });

      test('r22 slot $slot passes isValidPresetR24()', () {
        final bytes = _loadFixture('r22_slot$slot.bin');
        final preset = PresetBytes(bytes);
        expect(isValidPresetR24(preset), isTrue);
      });
    }

    test('empty preset fails validation', () {
      final preset = PresetBytes.empty();
      expect(isValidPreset(preset), isFalse);
    });

    test('preset with byte > 127 fails validation', () {
      final bytes = List<int>.from(_loadFixture('r22_slot0.bin'));
      bytes[50] = 200;
      final preset = PresetBytes(bytes);
      expect(isValidPreset(preset), isFalse);
    });

    test('preset with AMP model = 0 fails validation', () {
      final bytes = List<int>.from(_loadFixture('r22_slot0.bin'));
      bytes[3] = 0; // AMP model zero
      final preset = PresetBytes(bytes);
      expect(isValidPreset(preset), isFalse);
    });

    test('preset with broken chain permutation fails validation', () {
      final bytes = List<int>.from(_loadFixture('r22_slot0.bin'));
      bytes[90] = 1;
      bytes[91] = 1; // duplicate node 1
      final preset = PresetBytes(bytes);
      expect(isValidPreset(preset), isFalse);
    });

    test('preset with NAM marker cleared fails validation', () {
      final bytes = List<int>.from(_loadFixture('r22_slot0.bin'));
      bytes[125] = 0;
      bytes[126] = 0;
      bytes[127] = 0;
      final preset = PresetBytes(bytes);
      expect(isValidPreset(preset), isFalse);
    });

    test('preset with NAM gain > 96 fails strict r21 validation', () {
      final bytes = List<int>.from(_loadFixture('r22_slot0.bin'));
      bytes[27] = 97;
      final preset = PresetBytes(bytes);
      expect(isValidPreset(preset), isFalse);
    });

    test('preset with NAM gain = 97 passes r24 validation', () {
      final bytes = List<int>.from(_loadFixture('r22_slot0.bin'));
      bytes[27] = 97;
      final preset = PresetBytes(bytes);
      expect(isValidPresetR24(preset), isTrue);
    });

    test('preset with NAM bass = 25 fails strict r21 validation', () {
      final bytes = List<int>.from(_loadFixture('r22_slot0.bin'));
      bytes[28] = 25;
      final preset = PresetBytes(bytes);
      expect(isValidPreset(preset), isFalse);
    });

    test('preset with NAM bass = 50 passes r24 validation (50 = flat)', () {
      final bytes = List<int>.from(_loadFixture('r22_slot0.bin'));
      bytes[28] = 50;
      final preset = PresetBytes(bytes);
      expect(isValidPresetR24(preset), isTrue);
    });

    test('parameter byte > 100 fails validation', () {
      final bytes = List<int>.from(_loadFixture('r22_slot0.bin'));
      bytes[20] = 101; // EFX P1
      final preset = PresetBytes(bytes);
      expect(isValidPreset(preset), isFalse);
    });

    test('p[89] != 0 fails validation', () {
      final bytes = List<int>.from(_loadFixture('r22_slot0.bin'));
      bytes[89] = 1;
      final preset = PresetBytes(bytes);
      expect(isValidPreset(preset), isFalse);
    });

    test('p[99] != 10 fails validation', () {
      final bytes = List<int>.from(_loadFixture('r22_slot0.bin'));
      bytes[99] = 9;
      final preset = PresetBytes(bytes);
      expect(isValidPreset(preset), isFalse);
    });

    test('EFX model 14 (Touch Wah) fails validation', () {
      final bytes = List<int>.from(_loadFixture('r22_slot0.bin'));
      bytes[2] = 14; // EFX model 14
      final preset = PresetBytes(bytes);
      expect(isValidPreset(preset), isFalse);
    });

    test('DLY model 6 (Phi Delay) fails validation', () {
      final bytes = List<int>.from(_loadFixture('r22_slot0.bin'));
      bytes[7] = 6; // DLY model 6
      final preset = PresetBytes(bytes);
      expect(isValidPreset(preset), isFalse);
    });

    test('CAB model 35 (user IR) fails validation', () {
      final bytes = List<int>.from(_loadFixture('r22_slot0.bin'));
      bytes[9] = 35; // CAB model 35, beyond the 34 factory cabs
      final preset = PresetBytes(bytes);
      expect(isValidPreset(preset), isFalse);
    });
  });

  // ======================================================================
  // NAM marker details
  // ======================================================================
  group('NAM marker', () {
    test('slot 0 has marker version 1 and record level 7', () {
      final preset = PresetBytes(_loadFixture('r22_slot0.bin'));
      expect(preset.hasNamMarker, isTrue);
      expect(preset[125], 78); // 'N'
      expect(preset[126], 1); // version 1
      expect(preset[127], 7); // record level (factory tail value)
      expect(preset.namMarkerVersion, 1);
      expect(preset.namRecordLevel, 7);
    });

    test('preset without marker: hasNamMarker is false', () {
      final bytes = List<int>.filled(128, 0);
      bytes[3] = 1; // AMP model must be non-zero
      final preset = PresetBytes(bytes);
      expect(preset.hasNamMarker, isFalse);
    });

    test('version 2 marker is recognized', () {
      final bytes = List<int>.from(_loadFixture('r22_slot0.bin'));
      bytes[126] = 2; // version 2
      bytes[127] = 48; // record level
      final preset = PresetBytes(bytes);
      expect(preset.hasNamMarker, isTrue);
      expect(preset.namMarkerVersion, 2);
      expect(preset.namRecordLevel, 48);
    });
  });

  // ======================================================================
  // Constructor and copy
  // ======================================================================
  group('constructors', () {
    test('PresetBytes.from creates an independent copy', () {
      final original = PresetBytes(_loadFixture('r22_slot0.bin'));
      final copy = PresetBytes.from(original);

      expect(copy.toBytes(), equals(original.toBytes()));

      copy.masterVolume = 99;
      expect(original.masterVolume, 80);
      expect(copy.masterVolume, 99);
    });

    test('modifying input list does not change PresetBytes', () {
      final input = List<int>.from(_loadFixture('r22_slot0.bin'));
      final preset = PresetBytes(input);

      input[84] = 0;
      expect(preset.masterVolume, 80);
    });

    test('toBytes returns a copy, not the internal buffer', () {
      final preset = PresetBytes(_loadFixture('r22_slot0.bin'));
      final bytes1 = preset.toBytes();
      bytes1[84] = 0;
      expect(preset.masterVolume, 80);
    });
  });

  // ======================================================================
  // Equality
  // ======================================================================
  group('equality', () {
    test('two PresetBytes with same data are equal', () {
      final a = PresetBytes(_loadFixture('r22_slot0.bin'));
      final b = PresetBytes(_loadFixture('r22_slot0.bin'));
      expect(a, equals(b));
      expect(a.hashCode, equals(b.hashCode));
    });

    test('different data are not equal', () {
      final a = PresetBytes(_loadFixture('r22_slot0.bin'));
      final b = PresetBytes(_loadFixture('r22_slot1.bin'));
      expect(a, isNot(equals(b)));
    });
  });

  // ======================================================================
  // Name field
  // ======================================================================
  group('name field', () {
    test('slot 0 name is "Twin Reverb 73"', () {
      final preset = PresetBytes(_loadFixture('r22_slot0.bin'));
      expect(preset.name, 'Twin Reverb 73');
    });

    test('set name and read back', () {
      final preset = PresetBytes(_loadFixture('r22_slot0.bin'));
      preset.name = 'My Tone';
      expect(preset.name, 'My Tone');
    });

    test('long name is truncated to 16 chars', () {
      final preset = PresetBytes(_loadFixture('r22_slot0.bin'));
      preset.name = 'This name is way too long for the field';
      expect(preset.name, 'This name is way');
    });

    test('empty name sets all bytes to 0', () {
      final preset = PresetBytes(_loadFixture('r22_slot0.bin'));
      preset.name = '';
      expect(preset.name, '');
      for (var i = 100; i < 116; i++) {
        expect(preset[i], 0);
      }
    });
  });

  // ======================================================================
  // validatePresetErrors diagnostic output
  // ======================================================================
  group('validatePresetErrors', () {
    test('valid preset returns null', () {
      final preset = PresetBytes(_loadFixture('r22_slot0.bin'));
      expect(validatePresetErrors(preset), isNull);
    });

    test('invalid preset returns non-null error string', () {
      final preset = PresetBytes.empty();
      expect(validatePresetErrors(preset), isNotNull);
    });
  });

  // ======================================================================
  // toString
  // ======================================================================
  group('toString', () {
    test('includes name and key fields', () {
      final preset = PresetBytes(_loadFixture('r22_slot0.bin'));
      final s = preset.toString();
      expect(s, contains('Twin Reverb 73'));
      expect(s, contains('master=80'));
      expect(s, contains('namGain=30'));
    });
  });
}
