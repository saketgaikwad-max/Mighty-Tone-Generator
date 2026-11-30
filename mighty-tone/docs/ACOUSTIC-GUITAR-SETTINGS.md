# Acoustic Guitar — NAM Preset Reference

> ⚠️ HISTORICAL NOTE (Nov 2026): The compressor settings in this document were written
> to fix a level problem that turned out to be the r23 version-hook firmware bug (now
> fixed in r24). The heavy compression (Ratio 62–78, Gain 35–40) was overcorrection and
> will make acoustic sound worse on r24. Do not apply these settings on r24 firmware.
> See FIRMWARE-HANDOFF-V3.md Session 11+ for the actual fix.

> **Purpose:** How to dial in the Studio Comp block so an acoustic guitar with a piezo pickup plays correctly through each NAM preset.
>
> **Why this is needed:** Piezo pickups are ~12 dB hotter than passive electric pickups and have a much brighter frequency response. NAM captures expect an electric guitar signal. Without correction, you get static, noise, or no sound.
>
> **How to do it:** In the NUX Tone app, switch to the target preset → enable the CMP block → select **Studio Comp** (model 3) → dial in the values below → play. Do **not** save from the NUX app (it wipes the NAM marker). Settings are for live use only until the Space Tones app is built.
>
> **Alternative (zero compromise):** DI box with -20 dB PAD → amp input. No compressor needed. Sounds exactly like electric guitar going in.

---

## Studio Comp Parameters (what each one does)

| Parameter | What it controls | Acoustic goal |
|-----------|-----------------|---------------|
| **Threshold** | Below this level = no compression. Lower = catches everything | Low (20–25): catches even soft fingerpicked notes |
| **Ratio** | How much level reduction above threshold | Moderate-high (65–80): consistently brings piezo down to electric range |
| **Gain** | Output makeup level after compression | Lower than default (33–40): compensates so NAM receives the right level |
| **Release** | How long compression holds after the note | Medium (40–55): preserves natural decay, doesn't pump |

---

## Per-Preset Settings

### Slot 1 — Fender Twin Reverb 1973
**Character:** Clean, warm, very dynamic. Cleans up dramatically when you roll off guitar volume.
**Acoustic challenge:** Most dynamics-sensitive preset — too much compression kills the clean/dirty interplay.
**Quality with comp:** 80% — slight loss of dramatic clean-to-dirty transitions. Still excellent.

| Threshold | Ratio | Gain | Release |
|-----------|-------|------|---------|
| **22** | **62** | **36** | **50** |

> Tip: Roll your guitar volume to 7–8 for clean sparkle, up to 10 for gentle edge-of-breakup. The Fender Twin responds to this beautifully even with acoustic.

---

### Slot 2 — Dumble Steel String Singer
**Character:** Warm, glassy clean with singing sustain. Light breakup when pushed.
**Acoustic challenge:** Dumble's signature is in the clean-to-breakup transition — dynamics must be preserved.
**Quality with comp:** 82% — Dumble still sounds like a Dumble. Transition point shifts slightly.

| Threshold | Ratio | Gain | Release |
|-----------|-------|------|---------|
| **22** | **63** | **36** | **52** |

> Tip: Slightly longer release than Fender Twin preserves the sustain character the Dumble SS is known for.

---

### Slot 3 — Dumble ODS 102
**Character:** Medium gain, articulate, complex harmonics. Blues and rock tones.
**Acoustic challenge:** More forgiving than the clean Dumbles — midrange character comes through well.
**Quality with comp:** 87% — most of the ODS character survives. Picking articulation slightly reduced.

| Threshold | Ratio | Gain | Release |
|-----------|-------|------|---------|
| **20** | **68** | **38** | **46** |

> Tip: The ODS rewards firm picking. With acoustic, dig in harder than you would on electric to feel the NAM character.

---

### Slot 4 — Marshall JTM45
**Character:** Medium-high gain, British bark, classic rock. Pick attack is everything.
**Acoustic challenge:** Marshall's attack transient needs to get through or it sounds flat.
**Quality with comp:** 85% — the Marshall crunch is there. Slightly less pick aggression.

| Threshold | Ratio | Gain | Release |
|-----------|-------|------|---------|
| **22** | **65** | **37** | **40** |

> Tip: Shorter release (40) deliberately keeps pick transients punchy — this is the Marshall "bite" coming through. Don't go below 35 or it pumps.

---

### Slot 5 — Mesa Boogie IIC+
**Character:** High gain, tight, saturated. Classic metal/hard rock.
**Acoustic challenge:** Minimal — high-gain NAM is least sensitive to input dynamics. NAM itself compresses heavily.
**Quality with comp:** 95% — nearly full experience. The Mesa doesn't care much about dynamics at this gain level.

| Threshold | Ratio | Gain | Release |
|-----------|-------|------|---------|
| **15** | **78** | **40** | **40** |

> Tip: Most aggressive settings across all presets — the Mesa can handle it. If you hear pumping, increase Release to 50.

---

### Slot 6 — AER Compact XL ⭐ BEST FOR ACOUSTIC
**Character:** Flat full-range acoustic amp. Warm, natural, articulate. Designed for acoustic instruments.
**Acoustic challenge:** This is THE acoustic preset — but paradoxically it's the most sensitive to overload because it's so transparent.
**Quality with comp:** 93% — genuinely excellent. The AER capture was trained on an acoustic instrument scenario and sounds natural with these settings.

| Threshold | Ratio | Gain | Release |
|-----------|-------|------|---------|
| **20** | **70** | **35** | **52** |

> Tip: Start here with acoustic guitar. The AER Compact XL is used by professional acoustic guitarists (Eric Clapton, Norah Jones, many others). With these comp settings it should sound convincingly like a mic'd acoustic combo. Try fingerpicking — it responds beautifully.

---

### Slot 7 — Vox AC30
**Character:** Chime, jangle, complex harmonics. The "British clean" that sparkles.
**Acoustic challenge:** AC30's high-frequency chime is what makes it special — the comp must not kill the top end.
**Quality with comp:** 84% — the chime is there but slightly softened. Still sounds like a Vox.

| Threshold | Ratio | Gain | Release |
|-----------|-------|------|---------|
| **22** | **65** | **37** | **45** |

> Tip: Acoustic guitar actually works surprisingly well through the AC30 — the natural brightness of the piezo complements the Vox's chimey character after the comp brings it into range. Good for strumming.

---

## Quick Reference Card

| Slot | Preset | Threshold | Ratio | Gain | Release | Quality |
|------|--------|-----------|-------|------|---------|---------|
| 1 | Fender Twin | 22 | 62 | 36 | 50 | 80% |
| 2 | Dumble SS Singer | 22 | 63 | 36 | 52 | 82% |
| 3 | Dumble ODS 102 | 20 | 68 | 38 | 46 | 87% |
| 4 | Marshall JTM45 | 22 | 65 | 37 | 40 | 85% |
| 5 | Mesa Boogie IIC+ | 15 | 78 | 40 | 40 | 95% |
| **6** | **AER Compact XL** | **20** | **70** | **35** | **52** | **93%** |
| 7 | Vox AC30 | 22 | 65 | 37 | 45 | 84% |

*All values 0–100 as shown in the NUX Tone app. Compressor model: **Studio Comp** (model 3).*

---

## Notes

- These values are starting points. Dial in by ear — especially Gain (if NAM sounds too loud/quiet, adjust ±5).
- The settings assume a standard piezo undersaddle pickup at typical acoustic guitar volume. Active preamp systems may need Gain reduced by another 5 points.
- None of these settings persist after power off — the NUX app doesn't save safely on V5. When the Space Tones app is built, these will be baked into a saved acoustic preset automatically.
- For zero-compromise use: Radial J48 or any passive DI box with a -20 dB PAD. Run acoustic → DI PAD → amp. No compressor needed.
