#!/bin/bash
# Usage: build_elf.sh <source-tree> <build-dir>
set -euo pipefail
cd "$1"
python3 tools/build_link_firmware.py "$2" \
  --stock-chain --m7-conv --fast-bypass --m7-dense --prime-state \
  --irq-timing --listening --early-output --output-buffer \
  --preset-bank --performance --tuner --fx-blocks --cut-eq \
  --responsive-controls --nam-pointer --adc-short-delay \
  --global-buffer --driver-timing --active-chain \
  --usb-nam-controls --pitch-quality >/dev/null
shasum -a 256 "$2/nam-link-offline.elf"
