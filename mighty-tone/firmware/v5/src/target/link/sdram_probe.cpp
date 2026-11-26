// sdram_probe.cpp — Minimal external-SDRAM probe for SPCNAM01 / Mighty Space V5
// Companion drop-in for stock_chain_firmware.cpp.  Zero SDRAM assumptions: if the
// bootloader did not configure SEMC, this file reports a clean fail and boots
// normally.  If SEMC is already up (bootloader configured it), it writes a 64-byte
// test pattern, reads it back, and reports pass or fail via SysEx page 119.
//
// Integration:
//   1. Add "sdram_probe.o" to the BANKCODE section of usb_nam.ld.
//   2. In stock_chain_firmware.cpp, declare and call mpp_sdram_probe_init() near the
//      END of mpp_stock_amp_init(), AFTER mpp_link.ready=1.
//   3. The report SysEx is queued on the first foreground query (mpp_probe_query 'P'
//      page 119); alternatively call mpp_sdram_report_sysex(0) from mpp_bank_service.
//
// SysEx report format (sub-page of existing query mechanism, page 119 = 0x77):
//   Request:  F0 43 58 70 04 02 N P 77 F7
//   Response: F0 43 58 70 04 02 N P [result-byte] 00 00 00 00 F7
//             result-byte = 0x01 → SDRAM pass   (SdY)
//             result-byte = 0x00 → SDRAM absent  (SdN)
//             result-byte = 0x02 → SEMC disabled, not tested
//             result-byte = 0x03 → write/read mismatch (chip present but defective)
//
// Safety:
//   • Never writes to 0x80000000 unless SEMC_BR0.VLD=1 AND SEMC_MCR.MDIS=0.
//   • Reads/writes are 32-bit only; no burst initialisation that could corrupt state.
//   • All writes use a volatile pointer — compiler cannot reorder or elide them.

#include <stdint.h>

// ─── peripheral addresses ────────────────────────────────────────────────────
static constexpr uint32_t SEMC_BASE     = 0x402F0000u;
static constexpr uint32_t SEMC_MCR      = SEMC_BASE + 0x00u;
static constexpr uint32_t SEMC_BR0      = SEMC_BASE + 0x10u;

static constexpr uint32_t SEMC_MCR_MDIS = (1u << 1);
static constexpr uint32_t SEMC_BR0_VLD  = (1u << 0);

static constexpr uint32_t SDRAM_BASE    = 0x80000000u;

// ─── stock firmware ABI ───────────────────────────────────────────────────────
static constexpr uint32_t kSysexTxFn   = 0x15239u;

// ─── probe state ─────────────────────────────────────────────────────────────
namespace {

enum ProbeResult : uint8_t {
    kNotRun   = 0xFFu,
    kNoSdram  = 0x00u,
    kPass     = 0x01u,
    kDisabled = 0x02u,
    kMismatch = 0x03u,
};

volatile ProbeResult g_sdram_result = kNotRun;

} // namespace

// ─── helpers ─────────────────────────────────────────────────────────────────
static inline uint32_t reg_rd(uint32_t addr) {
    return *(volatile uint32_t*)(uintptr_t)addr;
}
static inline void dmb() {
    __asm__ volatile("dmb sy" ::: "memory");
}

// ─── SEMC guard ───────────────────────────────────────────────────────────────
static bool semc_looks_ready() {
    uint32_t mcr = reg_rd(SEMC_MCR);
    if (mcr & SEMC_MCR_MDIS) return false;
    uint32_t br0 = reg_rd(SEMC_BR0);
    if (!(br0 & SEMC_BR0_VLD)) return false;
    if ((br0 & 0xFFFFF000u) != (SDRAM_BASE & 0xFFFFF000u)) return false;
    return true;
}

// ─── 64-byte write / readback test ────────────────────────────────────────────
static ProbeResult semc_probe_64bytes() {
    static const uint32_t kPat[16] = {
        0xA5A5A5A5u, 0x5A5A5A5Au, 0xDEADBEEFu, 0x01234567u,
        0xA5A5A5A5u, 0x5A5A5A5Au, 0xCAFEBABEu, 0x89ABCDEFu,
        0x5A5A5A5Au, 0xA5A5A5A5u, 0x01234567u, 0xDEADBEEFu,
        0x5A5A5A5Au, 0xA5A5A5A5u, 0x89ABCDEFu, 0xCAFEBABEu,
    };
    volatile uint32_t* sdram = (volatile uint32_t*)(uintptr_t)SDRAM_BASE;
    dmb();
    for (unsigned i = 0; i < 16; ++i)
        sdram[i] = kPat[i] ^ (uint32_t)(i * 0x11111111u);
    dmb();
    for (unsigned i = 0; i < 16; ++i) {
        if (sdram[i] != (kPat[i] ^ (uint32_t)(i * 0x11111111u))) return kMismatch;
    }
    return kPass;
}

// ─── public init ─────────────────────────────────────────────────────────────
extern "C" void mpp_sdram_probe_init() {
    uint32_t mcr = reg_rd(SEMC_MCR);
    if (mcr & SEMC_MCR_MDIS) {
        g_sdram_result = kDisabled;
    } else if (!semc_looks_ready()) {
        g_sdram_result = kNoSdram;
    } else {
        g_sdram_result = semc_probe_64bytes();
    }
    // No display banner — amp has no display.
}

// ─── SysEx report page 119 (0x77) ─────────────────────────────────────────────
// Hook into mpp_probe_query: add  if(page==119){value=mpp_sdram_result_page();error=0;}
extern "C" uint32_t mpp_sdram_result_page() {
    return (uint32_t)g_sdram_result;
}

// ─── one-shot boot SysEx push ─────────────────────────────────────────────────
// Call mpp_sdram_report_sysex(0) from mpp_bank_service on first boot.
// Frame: F0 43 58 70 FF [result] F7  (7 bytes)
extern "C" void mpp_sdram_report_sysex(unsigned channel) {
    if (g_sdram_result == kNotRun) return;
    if (channel > 1) return;
    uint8_t buf[7] = {0xF0u, 0x43u, 0x58u, 0x70u, 0xFFu,
                      (uint8_t)g_sdram_result, 0xF7u};
    typedef void (*tx_fn)(const uint8_t*, unsigned, unsigned);
    ((tx_fn)(uintptr_t)kSysexTxFn)(buf, 7, channel);
}

// ─── linker guard ────────────────────────────────────────────────────────────
static_assert(sizeof(ProbeResult) == 1, "ProbeResult must be one byte");
