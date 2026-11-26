// GhidraResolveRemaining.java
// Ghidra headless script to verify the 4 remaining firmware relocation entries.
// Imports both PlugPro and Space binaries and creates functions at key addresses,
// then exports call graph data for cross-matching.
//
// Usage:
//   export JAVA_HOME=~/tools/jdk-21.0.5+11/Contents/Home
//   ~/tools/ghidra_12.1.4_PUBLIC/support/analyzeHeadless /tmp/ghidra_crack crack \
//     -import <binary> -processor "ARM:LE:32:Cortex" -loader BinaryLoader \
//     -loader-baseAddr 0x30040000 -scriptPath ~/Guitar/mighty-tone/research/firmware \
//     -postScript GhidraResolveRemaining.java
//
// The script produces console output for offline analysis.

import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;

public class GhidraResolveRemaining extends GhidraScript {

    // Base address for both firmwares
    private static final long BASE = 0x30040000L;

    // PP target offsets (file-relative, add BASE for absolute)
    private static final long[] PP_TARGETS = {
        0x5be4,  // Entry 1: Audio config (LDR r0, [PC, #0x2c8])
        0x8f44,  // Entry 2 target: function that PP 0x8f6c trampolines to
        0x8f6c,  // Entry 2: Trampoline B instruction
        0x8f6e,  // Entry 3 callee: ADC read function
        0x8f86,  // Entry 3 tail-call: Accumulator loop
        0x8fe8,  // Entry 3: ADC wrapper function
        0xa05e,  // Entry 4 parent: Button handler function
        0xa144,  // Entry 4: End-of-run MOVS r0, #0
    };

    // SP resolved offsets
    private static final long[] SP_TARGETS = {
        0x5c7e,  // Entry 1 resolved: inline audio config (LDR.W)
        0xa3ee,  // Entry 2 resolved: direct SAI init function (PUSH {LR})
        0xa40c,  // Entry 3 callee: ADC read function (SP equivalent)
        0xa474,  // Entry 3 tail-call: Accumulator loop (SP equivalent)
        0xa55e,  // Entry 3 resolved: ADC wrapper (PUSH {r7, LR})
        0xc718,  // Entry 4 parent: Button handler function (SP equivalent)
        0xc830,  // Entry 4 convergence: BL instruction (branch target)
        0xc834,  // Entry 4 resolved: MOVS r0, #0 (flag clear)
    };

    @Override
    protected void run() throws Exception {
        String programName = currentProgram.getName().toLowerCase();
        boolean isSpace = programName.contains("space");
        long[] targets = isSpace ? SP_TARGETS : PP_TARGETS;

        println("=== GhidraResolveRemaining ===");
        println("Program: " + currentProgram.getName());
        println("Firmware: " + (isSpace ? "Space" : "PlugPro"));
        println("Base address: 0x" + Long.toHexString(BASE));

        AddressSpace addressSpace = currentProgram.getAddressFactory().getDefaultAddressSpace();
        FunctionManager funcMgr = currentProgram.getFunctionManager();
        ReferenceManager refMgr = currentProgram.getReferenceManager();
        Listing listing = currentProgram.getListing();

        // Force Thumb disassembly and create functions at each target
        for (long offset : targets) {
            long absAddr = BASE + offset;
            Address addr = addressSpace.getAddress(absAddr);

            println("\n--- Offset 0x" + Long.toHexString(offset) +
                    " (abs 0x" + Long.toHexString(absAddr) + ") ---");

            // Disassemble at address if not already done
            if (listing.getInstructionAt(addr) == null) {
                try {
                    disassemble(addr);
                    println("  Disassembled at " + addr);
                } catch (Exception e) {
                    println("  ERROR disassembling: " + e.getMessage());
                    continue;
                }
            }

            Instruction instr = listing.getInstructionAt(addr);
            if (instr != null) {
                println("  Instruction: " + instr.toString());
            }

            // Try to create a function
            Function func = funcMgr.getFunctionAt(addr);
            if (func == null) {
                try {
                    func = createFunction(addr, "func_" + Long.toHexString(offset));
                    if (func != null) {
                        println("  Created function: " + func.getName());
                    }
                } catch (Exception e) {
                    println("  Could not create function: " + e.getMessage());
                }
            } else {
                println("  Existing function: " + func.getName());
            }

            // Show references TO this address (callers)
            println("  References TO (callers):");
            ReferenceIterator refsTo = refMgr.getReferencesTo(addr);
            int refCount = 0;
            while (refsTo.hasNext()) {
                Reference ref = refsTo.next();
                long fromOffset = ref.getFromAddress().getOffset() - BASE;
                println("    From 0x" + Long.toHexString(fromOffset) +
                        " type=" + ref.getReferenceType());
                refCount++;
            }
            if (refCount == 0) {
                println("    (none)");
            }

            // Show references FROM this address (callees)
            if (func != null) {
                println("  References FROM (callees):");
                Address bodyStart = func.getBody().getMinAddress();
                Address bodyEnd = func.getBody().getMaxAddress();
                AddressIterator addrIter = func.getBody().getAddresses(true);
                int calleeCount = 0;
                while (addrIter.hasNext()) {
                    Address a = addrIter.next();
                    Reference[] refsFrom = refMgr.getReferencesFrom(a);
                    for (Reference ref : refsFrom) {
                        if (ref.getReferenceType().isCall() || ref.getReferenceType().isJump()) {
                            long toOffset = ref.getToAddress().getOffset() - BASE;
                            println("    To 0x" + Long.toHexString(toOffset) +
                                    " type=" + ref.getReferenceType());
                            calleeCount++;
                        }
                    }
                }
                if (calleeCount == 0) {
                    println("    (none found in function body)");
                }
            }
        }

        println("\n=== Analysis complete ===");
    }
}
