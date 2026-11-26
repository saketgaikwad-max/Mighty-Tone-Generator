#!/usr/bin/env python3
"""
test_cc_controls.py — Hardware test for V5 NAM CC controls over USB MIDI

Tests that MIDI CC messages (CC 23-28) correctly update the NAM preset bytes
(p[27]-p[32]) and are picked up by V5's decode() function when the NAM marker
is set at p[125]=78 (p[0x7D]).

Background (source: src/target/link/nam_controls.cpp + SPACE-PLATFORM-REFERENCE.md §1.7)
-----------
There is NO separate CC-interception hook.  The stock CC handler (0xcc78/0xf216)
already writes AMP P1-P6 (CC 23-28) to p[27]-p[32] of the live preset.  V5's
mpp_nam_input() calls decode() on every audio block, which reads p[27]-p[32] IF:
  - p[0x7D] = p[125] = 78 (NAM marker 'N', set by NG write or the seeded TAIL)
  - p[0x7E] = p[126] in {1, 2}
  - mpp::tone::valid(p+27) passes: gain<=96, bass<=24, mid<=24, treble<=24, mix<=100, out<=96

CC map (SPACE-PLATFORM-REFERENCE.md §1.7, confirmed by firmware RE):
  CC 23  →  p[27]  NAM input gain    0..96   (48=0 dB, 0.5 dB/step)
  CC 24  →  p[28]  NAM bass EQ       0..24   (12=0 dB)   ← V5 range, NOT 0..100!
  CC 25  →  p[29]  NAM mid EQ        0..24   (12=0 dB)   ← V5 range
  CC 26  →  p[30]  NAM treble EQ     0..24   (12=0 dB)   ← V5 range
  CC 27  →  p[31]  NAM wet/dry mix   0..100  (100=full wet)
  CC 28  →  p[32]  NAM output gain   0..96   (48=0 dB)

WARNING: bass/mid/treble (CC 24/25/26) have a V5-specific valid range of 0..24.
If ANY of the 6 control values in p[27..32] is out of range, decode() falls back
to ALL SIX defaults (48, 12, 12, 12, 100, 48) silently — it does NOT clamp.

Requirements
------------
  - NUX NGA-30W with V5 r9+ firmware flashed (r13 seeded firmware recommended)
  - A seeded preset must be active (slot 0-6).  Seeded presets have the NAM
    marker set at p[125]=78, p[126]=1.  Stock or legacy presets will not have
    the marker; the CC byte-write tests (Test 5) will still pass, but NG decoded
    tests (Tests 3-4, 6, 7) will show defaults because decode() finds no marker.
  - USB MIDI cable connected to the amp.

Usage
-----
  .venv-midi/bin/python test_cc_controls.py [port-substring]

  port-substring defaults to 'NUX'.  Use 'list' to list available ports.

Expected output on a healthy V5 r13 amp:
  Test 1 (V5 presence)      → PASS
  Test 2 (marker)           → PASS
  Test 3 (NG baseline)      → PASS
  Test 4 (CC send + NG)     → PASS (all 6 controls update)
  Test 5 (CC send + bytes)  → PASS (p[27..32] in preset match CC values)
  Test 6 (out-of-range CC)  → PASS (NG returns all defaults after CC 24=50)
  Test 7 (restore)          → PASS (NG recovers after CC 24=12)
"""

import sys
import time
import mido

# ── constants ────────────────────────────────────────────────────────────────

HDR = [0x43, 0x58, 0x70]       # SysEx common prefix (without leading F0)
N_CMD = [4, 2, ord('N')]       # V5 'N'-family command id=4, handler A, 'N' letter

# NAM default controls: (gain, bass, mid, treble, mix, out)
NAM_DEFAULTS = (48, 12, 12, 12, 100, 48)

# Valid V5 ranges per control
NAM_RANGES = [(0, 96), (0, 24), (0, 24), (0, 24), (0, 100), (0, 96)]

# CC numbers that map to p[27..32]
CC_NUMBERS = [23, 24, 25, 26, 27, 28]

# Human labels for the 6 NAM controls
NAM_LABELS = ['gain', 'bass', 'mid', 'treble', 'mix', 'output']

# Test values (all in valid V5 range)
TEST_VALUES = (60, 18, 15, 20, 80, 54)


# ── MIDI helper class ─────────────────────────────────────────────────────────

class Amp:
    """USB MIDI interface to the NUX NGA-30W running V5 firmware."""

    def __init__(self, out_port, in_port):
        self.out = out_port
        self.inp = in_port

    def flush(self):
        """Drain any pending input."""
        for _ in self.inp.iter_pending():
            pass

    def ask(self, data, match, minlen, timeout=1.5):
        """Send a SysEx and wait for a reply matching the given prefix."""
        self.flush()
        self.out.send(mido.Message('sysex', data=data))
        end = time.time() + timeout
        while time.time() < end:
            for m in self.inp.iter_pending():
                d = list(m.data) if m.type == 'sysex' else []
                if d[:len(match)] == match and len(d) >= minlen:
                    return d
            time.sleep(0.002)
        return None

    # -- V5 'NP' status pages --------------------------------------------------

    def page(self, page_num):
        """Read a V5 NP status page.  Returns (error, value) or (None, None)."""
        d = self.ask(
            HDR + N_CMD + [ord('P'), page_num],
            HDR + [4, 2, 1, page_num],
            13,
        )
        if d is None:
            return None, None
        return d[7], sum(v << (7 * i) for i, v in enumerate(d[8:13]))

    # -- Live preset via stock 0x0C --------------------------------------------

    def preset_live(self):
        """Read the 128-byte live preset via SysEx 0x0C.
        Returns (slot, bytes_128) or (None, None) on failure.
        On USB the firmware sends one frame: F0 43 58 70 0C 02 slot p[0..127] F7
        (source: probe_extended_v5.py, confirmed in SPACE-PLATFORM-REFERENCE.md §1.6.3)
        """
        d = self.ask(HDR + [0x0C, 2], HDR + [0x0C, 2], 134)
        if d is None:
            return None, None
        # d[5]=slot, d[6:134]=128 preset bytes
        if len(d) < 134:
            return None, None
        return d[5], bytes(d[6:134])

    # -- V5 NG (NAM controls) query/write -------------------------------------

    def ng_read(self, nonce=1):
        """NG op=0 read: returns dict(error, active, controls[6]) or None.
        controls are the values as decoded by mpp::tone::decode() — reflects the
        NAM marker check and valid() range check in the firmware source.
        """
        nL = nonce & 0x7F
        nH = (nonce >> 7) & 0x7F
        d = self.ask(
            HDR + N_CMD + [ord('G'), 1, 0, 127, nL, nH],
            HDR + N_CMD + [ord('G'), 1, 64],   # d[8]=64 = op(0)|0x40
            20,
        )
        if d is None:
            return None
        # d[12]=error, d[13]=active_slot, d[14:20]=6 controls
        return {'error': d[12], 'active': d[13], 'controls': list(d[14:20])}

    def ng_write(self, controls, model_crc, active_slot, nonce=2):
        """NG op=1 write: set 6 NAM control values and write the NAM marker.
        Returns dict(error, active) or None on timeout.
        Requires the correct model CRC (NP page 5) and the active slot (NP page 25).
        """
        nL = nonce & 0x7F
        nH = (nonce >> 7) & 0x7F
        # model_crc as 5×7 bits LE
        crc5 = [(model_crc >> (7 * i)) & 0x7F for i in range(5)]
        payload = HDR + N_CMD + [ord('G'), 1, 1, active_slot, nL, nH, 0] + crc5 + list(controls)
        d = self.ask(
            payload,
            HDR + N_CMD + [ord('G'), 1, 65],   # d[8]=65 = op(1)|0x40
            15,
        )
        if d is None:
            return None
        return {'error': d[12], 'active': d[13]}

    # -- MIDI CC ---------------------------------------------------------------

    def cc(self, number, value):
        """Send a MIDI CC on channel 0 (stock handler expects channel 0 on USB)."""
        self.out.send(mido.Message('control_change', channel=0, control=number, value=value))


# ── test runner ───────────────────────────────────────────────────────────────

def run_tests(amp):
    results = []
    total = 0
    passed = 0

    def check(name, cond, detail=''):
        nonlocal total, passed
        total += 1
        ok = bool(cond)
        if ok:
            passed += 1
        sym = '✓' if ok else '✗'
        label = 'PASS' if ok else 'FAIL'
        msg = f'  [{sym}] {label}  {name}'
        if detail:
            msg += f'  ({detail})'
        print(msg)
        results.append({'name': name, 'pass': ok, 'detail': detail})
        return ok

    def skip(name, reason=''):
        print(f'  [–] SKIP  {name}' + (f'  ({reason})' if reason else ''))
        results.append({'name': name, 'pass': None, 'detail': reason})

    # ═══════════════════════════════════════════════════════════════════════
    # Test 1 — V5 firmware presence
    # ═══════════════════════════════════════════════════════════════════════
    print('\n── Test 1: V5 firmware presence ────────────────────────────────')

    err, v = amp.page(0)
    v5_ok = check(
        'NP page 0 magic = 0x4E4C4B31 (NLK1)',
        v == 0x4E4C4B31,
        f'got {"0x{:08x}".format(v) if v else "NO REPLY"}',
    )
    if not v5_ok:
        print('  → V5 not detected on this port.  Aborting remaining tests.')
        _print_summary(results, passed, total)
        return results

    _, faults  = amp.page(4)
    _, running = amp.page(9)
    check('NP page 4 faults = 0',  faults == 0,  f'faults={faults}')
    check('NP page 9 running = 1', running == 1, f'running={running}')

    _, bank = amp.page(25)
    current_slot = bank & 0xFF if bank is not None else None
    occupied_mask = (bank >> 8) & 0xFF if bank is not None else None
    check('NP page 25 bank readable', bank is not None, f'bank=0x{bank:08x}' if bank else 'NO REPLY')
    if bank is not None:
        print(f'  current_slot={current_slot}  '
              f'occupied=0b{occupied_mask:07b}  ({bin(occupied_mask).count("1")} presets)')

    _, model_crc = amp.page(5)
    check('NP page 5 model_crc != 0 (model loaded)', model_crc and model_crc != 0,
          f'model_crc=0x{model_crc:08x}' if model_crc else 'NO REPLY')

    # ═══════════════════════════════════════════════════════════════════════
    # Test 2 — NAM marker in the live preset
    # ═══════════════════════════════════════════════════════════════════════
    print('\n── Test 2: NAM marker in live preset ───────────────────────────')
    print('  (marker must be at p[125]=78, p[126]∈{1,2} — set by seeded TAIL or NG write)')

    slot, preset = amp.preset_live()
    marker_ok = False
    initial_controls = None

    if preset is None:
        check('Live preset readable via 0x0C', False, 'NO REPLY')
    else:
        check('Live preset readable via 0x0C', True, f'slot={slot}')
        p125, p126, p127 = preset[125], preset[126], preset[127]

        marker_ok = check(
            'p[125] = 78 (0x4E "N", NAM marker byte)',
            p125 == 78,
            f'p[125]={p125}' + ('' if p125 == 78 else ' — marker NOT set; decode() will use defaults'),
        )
        check(
            'p[126] ∈ {1, 2} (marker version)',
            p126 in (1, 2),
            f'p[126]={p126}',
        )
        initial_controls = list(preset[27:33])
        controls_valid = all([
            preset[27] <= 96, preset[28] <= 24, preset[29] <= 24,
            preset[30] <= 24, preset[31] <= 100, preset[32] <= 96,
        ])
        check(
            'p[27..32] initial values in V5 valid range',
            controls_valid,
            f'p[27..32]={initial_controls}',
        )
        print(f'  Initial NAM controls p[27..32]:')
        for i, (lbl, lo, hi) in enumerate(zip(NAM_LABELS, [b for b, _ in NAM_RANGES], [b for _, b in NAM_RANGES])):
            v = initial_controls[i]
            print(f'    CC {23+i}  p[{27+i}]  {lbl:7s} = {v:3d}  (range 0..{hi})')

    if not marker_ok:
        print()
        print('  ⚠ WARNING: NAM marker not set in this preset.')
        print('    decode() will return defaults for Tests 3/4/6/7.')
        print('    Flash the r13 seeded firmware and recall a seeded slot (0-6) to fix this.')
        print('    Test 5 (raw byte checks) will still verify the CC→byte path.')

    # ═══════════════════════════════════════════════════════════════════════
    # Test 3 — NG read baseline
    # ═══════════════════════════════════════════════════════════════════════
    print('\n── Test 3: NG read baseline (SysEx NG op=0) ────────────────────')
    print('  (NG=NAM controls SysEx, letter G; dispatched by MPP_USB_NAM_CONTROLS build flag)')

    ng = amp.ng_read()
    if ng is None:
        check('NG read (F0 43 58 70 04 02 4E 47 …) responds', False, 'NO REPLY')
        print('  → NG handler not responding.  Is MPP_USB_NAM_CONTROLS in this build?')
    else:
        c = ng['controls']
        ng_ok = check('NG read responds, error=0', ng['error'] == 0,
                      f'error={ng["error"]}, active_slot={ng["active"]}')
        if ng_ok:
            check('NG baseline controls in valid range', all([
                c[0] <= 96, c[1] <= 24, c[2] <= 24, c[3] <= 24, c[4] <= 100, c[5] <= 96,
            ]), f'controls={c}')
        print(f'  NG decoded controls:')
        for i, (lbl, cc) in enumerate(zip(NAM_LABELS, CC_NUMBERS)):
            v = c[i]
            print(f'    CC {cc}  p[{27+i}]  {lbl:7s} = {v:3d}')

    # ═══════════════════════════════════════════════════════════════════════
    # Test 4 — Send valid CCs, verify via NG read (the full decode() path)
    # ═══════════════════════════════════════════════════════════════════════
    print('\n── Test 4: CC 23-28 valid values → NG read (decode() path) ─────')
    print(f'  Sending CC 23..28 = {TEST_VALUES}')
    print(f'  Then verifying NG read returns those values (requires marker).')

    for cc_num, val in zip(CC_NUMBERS, TEST_VALUES):
        amp.cc(cc_num, val)
    time.sleep(0.15)   # wait for CC foreground service to apply all values

    ng2 = amp.ng_read(nonce=3)
    if ng2 is None:
        check('NG read after CC send responds', False, 'NO REPLY')
    else:
        c2 = ng2['controls']
        check('NG read after CC send, error=0', ng2['error'] == 0,
              f'error={ng2["error"]}')
        if marker_ok:
            for i, (lbl, exp) in enumerate(zip(NAM_LABELS, TEST_VALUES)):
                check(
                    f'CC {23+i} ({lbl}) → NG[{i}] = {exp}',
                    c2[i] == exp,
                    f'got {c2[i]}, expected {exp}',
                )
        else:
            print(f'  [–] SKIP  NG value checks (marker not set → decode() returns defaults)')
            print(f'  NG returned: {c2}  (expected defaults: {list(NAM_DEFAULTS)})')

    # ═══════════════════════════════════════════════════════════════════════
    # Test 5 — Verify raw preset bytes p[27..32] via 0x0C (stock CC path)
    # ═══════════════════════════════════════════════════════════════════════
    print('\n── Test 5: CC 23-28 → preset bytes p[27..32] (0x0C byte check) ─')
    print('  Verifies the stock CC handler (0xcc78/0xf216) wrote the correct bytes,')
    print('  independent of the NAM marker / decode() path.')

    slot3, preset3 = amp.preset_live()
    if preset3 is None:
        check('Live preset readable after CC writes', False, 'NO REPLY')
    else:
        actual = list(preset3[27:33])
        print(f'  p[27..32] after CCs: {actual}')
        for i, (lbl, exp) in enumerate(zip(NAM_LABELS, TEST_VALUES)):
            check(
                f'p[{27+i}] ({lbl}) = {exp} (CC {23+i})',
                actual[i] == exp,
                f'got {actual[i]}, expected {exp}',
            )
        # Also confirm marker bytes were NOT changed by CCs 23-28
        m125, m126 = preset3[125], preset3[126]
        check(
            'p[125] unchanged by CC (marker byte protected)',
            m125 == (78 if marker_ok else preset[125] if preset else m125),
            f'p[125]={m125}',
        )

    # ═══════════════════════════════════════════════════════════════════════
    # Test 6 — Out-of-range CC 24=50 → ALL 6 controls revert to defaults
    # ═══════════════════════════════════════════════════════════════════════
    print('\n── Test 6: Out-of-range CC 24=50 → all 6 defaults via NG ───────')
    print('  CC 24 (bass) valid range is 0..24.  Sending 50 makes valid() fail.')
    print('  mpp::tone::decode() falls back to ALL SIX defaults (48,12,12,12,100,48).')

    if not marker_ok:
        skip('Out-of-range fallback (all 6 defaults)', 'marker not set — decode() already uses defaults')
    else:
        # First set all to valid test values
        for cc_num, val in zip(CC_NUMBERS, TEST_VALUES):
            amp.cc(cc_num, val)
        time.sleep(0.1)

        # Now send bass=50 (> 24 valid max)
        amp.cc(24, 50)
        time.sleep(0.1)

        ng3 = amp.ng_read(nonce=4)
        if ng3 is None:
            check('NG read after out-of-range CC 24=50', False, 'NO REPLY')
        else:
            c3 = ng3['controls']
            print(f'  NG after CC 24=50: {c3}  (expected ALL defaults: {list(NAM_DEFAULTS)})')
            check('All 6 NG controls = defaults after CC 24=50 (decode() rejects)',
                  c3 == list(NAM_DEFAULTS),
                  f'got {c3}')
            check('NG[0] gain reverted to 48 (not the 60 we set)',
                  c3[0] == 48, f'got gain={c3[0]}')
            check('NG[1] bass = 12 (default, not the 50 we sent)',
                  c3[1] == 12, f'got bass={c3[1]}')

        # Also verify p[28]=50 WAS physically written by the CC handler
        _, preset4 = amp.preset_live()
        if preset4:
            check('p[28] was physically written to 50 by CC handler (decode() rejects it)',
                  preset4[28] == 50, f'got p[28]={preset4[28]}')

    # ═══════════════════════════════════════════════════════════════════════
    # Test 7 — Restore: send CC 24=12, decode() recovers
    # ═══════════════════════════════════════════════════════════════════════
    print('\n── Test 7: Restore — CC 24=12 recovers decode() ────────────────')
    print('  After out-of-range bass, send valid CC 24=12 to fix p[28].')
    print('  decode() should recover and return the full set of live values.')

    if not marker_ok:
        skip('Restore after out-of-range', 'marker not set')
    else:
        amp.cc(24, 12)   # bass=12 (valid)
        time.sleep(0.1)

        ng4 = amp.ng_read(nonce=5)
        if ng4 is None:
            check('NG read after CC 24=12 restore', False, 'NO REPLY')
        else:
            c4 = ng4['controls']
            # After CC 24=12:  p[28]=12 (this CC), p[27]=60 (from test 4), etc.
            # (CC 24=50 wrote p[28]=50, now CC 24=12 writes p[28]=12)
            # Other CCs (23,25,26,27,28) still have test values: 60,15,20,80,54
            expected_restored = [60, 12, 15, 20, 80, 54]
            print(f'  NG after restore: {c4}  expected: {expected_restored}')
            check('NG[0] gain = 60 (decode() recovered, picks up p[27]=60)',
                  c4[0] == 60, f'got gain={c4[0]}')
            check('NG[1] bass = 12 (CC 24=12 restores valid range)',
                  c4[1] == 12, f'got bass={c4[1]}')
            check('All 6 controls match expected after restore',
                  c4 == expected_restored, f'got {c4}')

    # ═══════════════════════════════════════════════════════════════════════
    # Cleanup — restore defaults via CC
    # ═══════════════════════════════════════════════════════════════════════
    print('\n── Cleanup: restoring NAM defaults via CC ───────────────────────')
    for cc_num, val in zip(CC_NUMBERS, NAM_DEFAULTS):
        amp.cc(cc_num, val)
    time.sleep(0.1)
    ng_final = amp.ng_read(nonce=6)
    if ng_final and marker_ok:
        c_final = ng_final['controls']
        print(f'  Final NG state: {c_final}  (defaults: {list(NAM_DEFAULTS)})')
        if c_final == list(NAM_DEFAULTS):
            print('  ✓ Defaults restored.')
        else:
            print('  ✗ Defaults not fully restored — check the preset manually.')
    else:
        print('  (Cannot verify restore — NG not responding or marker not set)')

    # ═══════════════════════════════════════════════════════════════════════
    # Summary
    # ═══════════════════════════════════════════════════════════════════════
    _print_summary(results, passed, total)
    return results


def _print_summary(results, passed, total):
    skipped = sum(1 for r in results if r.get('pass') is None)
    actual_total = total - skipped
    print()
    print('━' * 66)
    print(f'  RESULT: {passed}/{actual_total} tests passed  ({skipped} skipped)')
    print('━' * 66)
    failures = [r['name'] for r in results if r.get('pass') is False]
    if not failures:
        print('  ✓ ALL PASS — CC controls are correctly routed and decoded.')
        print()
        print('  Interpretation:')
        print('    - CCs 23-28 write directly to p[27]-p[32] via the stock CC handler.')
        print('    - V5 decode() reads those bytes each audio block IF marker is set.')
        print('    - Marker at p[125]=78 is safe from CC 29/30 (tail bytes, never CC-written).')
    else:
        print('  ✗ FAILURES:')
        for name in failures:
            print(f'    - {name}')
        print()
        print('  Likely causes:')
        print('    - V5 firmware not flashed, or wrong firmware version')
        print('    - No seeded preset active (marker not set → decode() path fails)')
        print('    - Stale preset state — try recalling a seeded slot with PC 0')
        print('    - USB MIDI port mismatch — try specifying port substring explicitly')
    print()


# ── entry point ───────────────────────────────────────────────────────────────

def pick(names, want):
    if want == 'list':
        print('Available MIDI ports:')
        for n in names:
            print(f'  {n!r}')
        sys.exit(0)
    for n in names:
        if want.lower() in n.lower():
            return n
    sys.exit(
        f'No MIDI port matching {want!r}.\n'
        f'Available: {names}\n'
        f'Run with "list" to show all ports.'
    )


def main():
    want = sys.argv[1] if len(sys.argv) > 1 else 'NUX'
    print('test_cc_controls.py — V5 NAM CC controls hardware test')
    print('=' * 66)
    print('MIDI inputs: ', mido.get_input_names())
    print('MIDI outputs:', mido.get_output_names())

    out_name = pick(mido.get_output_names(), want)
    in_name = pick(mido.get_input_names(), want)
    with mido.open_output(out_name) as out_port:
        with mido.open_input(in_name) as in_port:
            run_tests(Amp(out_port, in_port))


if __name__ == '__main__':
    main()
