// Seeds Thumb functions for a Cortex-M image loaded at its link base:
//  1. vector-table handlers (and the real ISR behind each "ldr pc,[pc]" veneer)
//  2. odd literal pointers into code that land on a push-with-lr prologue
// Optional script argument: code end address (default 0x2a000).
//@category Cortex-M
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.lang.Register;
import ghidra.program.model.listing.Function;
import ghidra.program.model.mem.Memory;
import ghidra.program.model.symbol.SourceType;
import java.math.BigInteger;
import java.util.TreeMap;

public class SeedCortexVectors extends GhidraScript {
    private static final String[] CORE = {
        "MasterStackPointer", "Reset", "NMI", "HardFault", "MemManage", "BusFault",
        "UsageFault", "Reserved7", "Reserved8", "Reserved9", "Reserved10", "SVCall",
        "DebugMon", "Reserved13", "PendSV", "SysTick"
    };

    private Register tmode;
    private Address base;
    private long codeEnd;

    @Override
    public void run() throws Exception {
        String[] args = getScriptArgs();
        codeEnd = args.length > 0 ? Long.decode(args[0]) : 0x2a000L;
        base = currentProgram.getMinAddress();
        tmode = currentProgram.getRegister("TMode");
        Memory mem = currentProgram.getMemory();

        TreeMap<Long, String> seeds = new TreeMap<>();
        for (int i = 1; i < 256; i++) {
            long v = mem.getInt(base.add(i * 4L)) & 0xffffffffL;
            if (v == 0) continue;
            if ((v & 1) == 0 || v >= codeEnd) break;
            String name = i < 16 ? CORE[i] + "_Handler" : String.format("IRQ%d_Handler", i - 16);
            long t = v & ~1L;
            seeds.put(t, name);
            createLabel(base.add(i * 4L), "vec_" + name, false);
            // veneer: 4800 4700 = ldr r0,[pc,#0]; bx r0; literal follows
            if ((mem.getShort(base.getNewAddress(t)) & 0xffff) == 0x4800
                    && (mem.getShort(base.getNewAddress(t + 2)) & 0xffff) == 0x4700) {
                long real = mem.getInt(base.getNewAddress(t + 4)) & 0xffffffffL;
                if ((real & 1) == 1 && real < codeEnd) {
                    seeds.putIfAbsent(real & ~1L, name.replace("_Handler", "_isr"));
                }
            }
        }

        int ptrSeeds = 0;
        for (long a = 0; a + 4 <= codeEnd; a += 4) {
            long v = mem.getInt(base.getNewAddress(a)) & 0xffffffffL;
            if ((v & 1) == 0 || v < 0x400 || v >= codeEnd) continue;
            long t = v & ~1L;
            int h = mem.getShort(base.getNewAddress(t)) & 0xffff;
            boolean push = (h & 0xff00) == 0xb500 || h == 0xe92d;
            if (push && !seeds.containsKey(t)) {
                seeds.put(t, null);
                ptrSeeds++;
            }
        }

        int made = 0, skipped = 0;
        for (var e : seeds.entrySet()) {
            Address target = base.getNewAddress(e.getKey());
            try {
                if (currentProgram.getListing().getInstructionAt(target) == null) {
                    currentProgram.getProgramContext().setValue(tmode, target, target, BigInteger.ONE);
                    disassemble(target);
                }
                Function f = getFunctionAt(target);
                if (f == null) f = createFunction(target, null);
                if (f == null) { skipped++; continue; }
                if (e.getValue() != null && f.getName().startsWith("FUN_")) {
                    f.setName(e.getValue(), SourceType.ANALYSIS);
                }
                made++;
            } catch (Exception ex) {
                skipped++;
            }
        }
        println(String.format("Seeded %d functions (%d from literal pointers), skipped %d", made, ptrSeeds, skipped));
    }
}
