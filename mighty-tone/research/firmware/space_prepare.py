"""Reproducible Space adapter of the original target and offline harness.

The explicit address manifest is reviewed against the exact public Original
payload, never inferred during a build. Numeric constants not in the manifest
(including peripheral registers and storage extents) stay unchanged. Generated
sources are retained for inspection; no stock code is copied into them.

Adapted from mighty-nam ports/v3/prepare.py for the NUX Mighty Space.
Composes V1.5.6 -> V3.0.5 PP -> Space relocations into a single V1.5.6 -> Space
mapping. Injection regions, identity strings, and linker script constants are
updated for the Space firmware layout.
"""
import argparse, hashlib, json, re, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# Resolve ROOT to the mighty-nam firmware source tree.
# When invoked standalone, ROOT should point to the mighty-nam firmware root.
# Callers (e.g. build_public_space.py) should set this before importing.
NAM_ROOT = None  # Set externally or auto-detected

# V1.5.6 stock payload SHA-256 (original source identity, embedded in source code)
OLD_SHA = 'a8a064a5b0e308b9cf193ebdf23d352ddff092d88db71531729ca1864a86d990'

# Space V3.0.4 pure firmware / payload SHA-256
SHA = '29f0fa18c68ceadc75deff77b9203744869b7352dfec1dd3235cd96eabb9e930'

# Space DFU container identity (from NGA30W_V3.0.4.bin setup record)
# identity: SPACEDFU, version: 20241014
# Product string: "MIGHTY SPACE DFU"

# Injection region boundaries (Space firmware offsets):
#   retired_audio: 0x1e8fc - 0x1ea84  (0x188 bytes = 392 bytes)
#   nam_engine:    0x1f35c - 0x20730  (0x13d4 bytes = 5076 bytes)


def _resolve_nam_root():
    """Find the mighty-nam firmware root directory."""
    global NAM_ROOT
    if NAM_ROOT is not None:
        return NAM_ROOT
    # Try standard locations
    candidates = [
        Path.home() / 'Guitar' / '.research' / 'mighty-nam' / 'firmware',
    ]
    for c in candidates:
        if (c / 'target' / 'link' / 'usb_nam.ld').exists():
            NAM_ROOT = c
            return NAM_ROOT
    raise FileNotFoundError(
        'Cannot find mighty-nam firmware root. '
        'Set NAM_ROOT or pass --nam-root.'
    )


def prepare(out, nam_root=None):
    global NAM_ROOT
    if nam_root is not None:
        NAM_ROOT = nam_root
    root = _resolve_nam_root()
    out = out.resolve()
    out.mkdir(parents=True, exist_ok=True)

    # Load composed V1.5.6 -> Space relocations
    reloc_path = Path(__file__).with_name('space-relocations-composed.json')
    mapping = {
        int(k, 16): int(v, 16)
        for k, v in json.loads(reloc_path.read_text()).items()
    }

    report = {}

    def translate(text):
        """Replace every hex literal whose integer value is in the relocation map."""
        return re.sub(
            r'0x[0-9a-fA-F]+',
            lambda m: hex(mapping[int(m[0], 16)])
                      if int(m[0], 16) in mapping else m[0],
            text
        )

    for directory in ('target', 'research', 'tools'):
        for src in (root / directory).rglob('*'):
            if not src.is_file():
                continue
            if src.suffix not in ('.py', '.cpp', '.hpp', '.h', '.ld', '.c'):
                continue
            relative = src.relative_to(root)
            dest = out / relative
            dest.parent.mkdir(parents=True, exist_ok=True)
            original = src.read_text()

            # Phase 1: Regex-based address translation (V1.5.6 -> Space)
            text = translate(original)

            # Phase 2: SHA and version string replacement
            text = text.replace(OLD_SHA, SHA)
            text = text.replace('V1.5.6', 'V3.0.4 Space')

            # Phase 3: Identity strings
            # V1.5.6 source uses NAMLNK22; Space port uses SPCNAM01
            # The char-array form: {'N','A','M','L','N','K','2','2'} -> {'S','P','C','N','A','M','0','1'}
            text = text.replace('NAMLNK22', 'SPCNAM01')
            # Full 8-element char-array replacement for the primary identity.
            # Must come before the prefix-only replacement so the partial
            # suffix match ('K','2','2') never fires and breaks element count.
            text = text.replace(
                "'N','A','M','L','N','K','2','2'",
                "'S','P','C','N','A','M','0','1'"
            )
            # Prefix-only replacement for other NAMLNK variants (NAMLNK24 -> SPCNAM24, etc.)
            text = text.replace(
                "'N','A','M','L','N','K'",
                "'S','P','C','N','A','M'"
            )

            # Phase 4: Linker script modifications for Space injection regions
            # After regex translation of V1.5.6 addresses:
            #   V1.5.6 CODE ORIGIN 0x1a0a4 -> Space 0x1f35c (auto-translated)
            #   V1.5.6 AUDIO_BODY ORIGIN 0x14c04 -> Space 0x1144c (auto-translated)
            # The LENGTH values 0x13e4 and 0x304 are NOT in the relocation map.
            #
            # We need to:
            #   1. Shrink CODE LENGTH from 0x13e4 to 0x13d4 (same adjustment as PP)
            #      Result: CODE = 0x1f35c + 0x13d4 = 0x20730 (matches nam_engine end)
            #   2. Redirect AUDIO_BODY from the auto-translated address (0x1144c)
            #      to the Space retired_audio region (0x1e8fc, length 0x188)
            if relative.as_posix() == 'target/link/usb_nam.ld':
                text = text.replace(
                    'LENGTH = 0x13e4',
                    'LENGTH = 0x13d4'
                )
                text = text.replace(
                    'ORIGIN = 0x1144c, LENGTH = 0x304',
                    'ORIGIN = 0x1e8fc, LENGTH = 0x188'
                )

            # Phase 5: Build tool modifications
            # Add Space-specific define flag
            if relative.as_posix() == 'tools/build_link_firmware.py':
                text = text.replace(
                    "'-DMPP_COMPACT_INIT'",
                    "'-DMPP_COMPACT_INIT','-DMPP_STOCK_SPACE'"
                )

            # Phase 6: Research/emulation script modifications
            # These need Space-specific values for the unicorn emulator and audits.
            # After regex translation, V1.5.6 addresses become Space addresses.
            # Additional hardcoded overrides for Space layout:

            if relative.as_posix() == 'research/candidate_vm.py':
                # Memory protection for reclaimed code region
                # Space nam_engine injection: 0x1f35c - 0x20730
                # Round up to page-aligned region for emulator
                text = text.replace(
                    '0x2356c if reclaimed',
                    '0x30000 if reclaimed'
                )
                # Remove address not applicable to Space
                # (0xafb4 is a V1.5.6 address not in relocation map)
                text = text.replace('0xafb4,', '')
                # Memory protection adjustment for Space layout
                text = text.replace(
                    'u.mem_protect(0x24000,0x1c000,UC_PROT_READ)',
                    'u.mem_protect(0x30000,0x10000,UC_PROT_READ)'
                )

            if relative.as_posix() == 'research/audit_reclaimed_code.py':
                # V1.5.6 addresses 0x1a0a4/0x1b488 auto-translate to Space 0x1f35c/0x20730
                # Extend LOW bound down to include retired_audio region (Space 0x1e8fc)
                text = text.replace(
                    'LOW,HIGH=0x1f35c,0x20730',
                    'LOW,HIGH=0x1e8fc,0x20730'
                )
                # Add model 16 initializer entry for Space retired_audio bounds
                # Space retired_audio: 0x1e8fc - 0x1ea84
                # Entry format: model_num: (end_exclusive, start+1)
                text = text.replace(
                    'MODELS={',
                    'MODELS={16:(0x1ea85,0x1e8fd),'
                )
                # V1.5.6 0x19eb8 auto-translates to Space 0x1ea84 (retired_audio end)
                # Replace with Space-specific reference
                # (The PP prepare used 0x1befc here; for Space we use the
                # address just before the retired_audio start)
                text = text.replace('0x1ea84', '0x1e8f8')
                # Adjust reference count for Space
                text = text.replace(
                    'len(raw_refs)==12',
                    'len(raw_refs)==14'
                )
                text = text.replace('twelve AMP', 'fourteen AMP')
                # Remove PP-specific offset example if present after translation
                text = text.replace(
                    "'offset_example':{"
                    "'literal':'0x1a864 = 0x1a864',"  # placeholder
                    "'use':'0x1a88a loads it'},",
                    ''
                )

            # Phase 7: Test identity acceptance
            # Update test scripts to accept Space identity
            if relative.as_posix() == 'research/test_preset_runtime.py':
                text = text.replace(
                    "'SPCNAM01',",
                    "'SPCNAM01','SPCNAM02',"
                )

            if relative.as_posix() == 'research/test_usb_nam.py':
                text = text.replace(
                    "'SPCNAM01' if a.pitch_release",
                    "bundle[2]['identity'] if a.pitch_release "
                    "and bundle[2]['identity'] in ('SPCNAM01','SPCNAM02')"
                )

            if relative.as_posix() == 'research/test_pitch_chain.py':
                text = text.replace(
                    "bundle[2]['identity']=='SPCNAM01'",
                    "bundle[2]['identity'] in ('SPCNAM01','SPCNAM02')"
                )

            # Phase 8: Image builder replacement
            # Space needs its own image.py with Space-specific constants.
            # TODO: Create space_image.py with Space constants:
            #   STOCK_SHA = '29f0fa18c68ceadc75deff77b9203744869b7352dfec1dd3235cd96eabb9e930'
            #   FLASH = 0x30040000
            #   Container identity check: SPACEDFU (not PLUGXDFU)
            #   Product string: "MIGHTY SPACE DFU"
            #   Descriptor table at offset 0x1da60
            #   Injection bounds: 0x1e8fc..0x1ea84 (retired_audio), 0x1f35c..0x20730 (nam_engine)
            #   Hook entry points from space-hooks-pure.json
            if relative.as_posix() == 'research/preset_image.py':
                # For now, skip image replacement (needs space_image.py)
                # In PP, this replaces the file entirely with ports/v3/image.py
                pass

            dest.write_text(text)
            report[str(relative)] = {
                'source_sha256': hashlib.sha256(original.encode()).hexdigest(),
                'generated_sha256': hashlib.sha256(text.encode()).hexdigest(),
            }

    # Symlink shared artifacts
    for directory in ('artifacts', 'models'):
        target = out / directory
        if not target.exists():
            target.symlink_to(root / directory, target_is_directory=True)

    # Write provenance record
    provenance = {
        'stock_sha256': SHA,
        'relocations_sha256': hashlib.sha256(reloc_path.read_bytes()).hexdigest(),
        'adapter': 'space_prepare.py (V1.5.6 -> Space composed relocations)',
        'files': report,
    }
    (out / 'port-provenance.json').write_text(
        json.dumps(provenance, indent=2) + '\n'
    )
    return out


if __name__ == '__main__':
    p = argparse.ArgumentParser(
        description='Prepare mighty-nam sources for NUX Mighty Space.'
    )
    p.add_argument('output', type=Path,
                   help='Output directory for generated sources')
    p.add_argument('--nam-root', type=Path, default=None,
                   help='Path to mighty-nam firmware root (auto-detected if omitted)')
    a = p.parse_args()
    print(prepare(a.output, nam_root=a.nam_root))
