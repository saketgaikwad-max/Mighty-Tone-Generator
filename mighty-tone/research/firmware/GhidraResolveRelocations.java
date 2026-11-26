// Ghidra headless script: resolve suspect relocations by cross-referencing
// PP and Space firmware binaries.
//
// For FLASH entries: find function at PP address, get structural signature
// (size, num calls, num callers, prologue), search Space for matching function.
//
// For RAM entries: find all literal pool references to each RAM address in PP,
// identify the containing function, match that function in Space, then read
// the Space literal pool value.
//
// Usage: analyzeHeadless <projectDir> <projectName> -import <pp.bin> -import <sp.bin> \
//   -processor ARM:LE:32:Cortex -postScript GhidraResolveRelocations.java
//
// @category Firmware
// @author Claude

import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import ghidra.program.model.address.*;
import ghidra.program.model.symbol.*;
import ghidra.program.model.mem.*;
import ghidra.app.decompiler.*;
import ghidra.program.model.lang.*;
import java.util.*;
import java.io.*;

public class GhidraResolveRelocations extends GhidraScript {

    // Suspect flash entries: PP V3.0.5 offset -> need Space equivalent
    static final long[] SUSPECT_FLASH = {
        0x5be4, 0x8f6c, 0x8fe8, 0xa144, 0xe5dc
    };

    // Suspect RAM entries: PP V3.0.5 address -> need Space equivalent
    static final long[] SUSPECT_RAM = {
        0x20009838L, 0x20013800L,
        0x20014970L, 0x20014978L, 0x2001498cL, 0x20014a0cL, 0x20014aecL,
        0x200183a0L, 0x200183c0L, 0x200184a0L, 0x200184c0L,
        0x20018ff0L, 0x20019080L, 0x20019104L, 0x20019180L
    };

    static final long FLASH_BASE = 0x30040000L;

    @Override
    public void run() throws Exception {
        Program program = currentProgram;
        if (program == null) {
            println("ERROR: No program loaded");
            return;
        }

        String name = program.getName();
        println("=== Analyzing: " + name + " ===");

        Listing listing = program.getListing();
        FunctionManager funcMgr = program.getFunctionManager();
        ReferenceManager refMgr = program.getReferenceManager();
        Memory memory = program.getMemory();
        AddressFactory addrFactory = program.getAddressFactory();
        AddressSpace defaultSpace = addrFactory.getDefaultAddressSpace();

        // Output file
        String outPath = System.getProperty("user.dir") + "/ghidra_reloc_" + name.replace(".bin", "") + ".tsv";
        PrintWriter out = new PrintWriter(new FileWriter(outPath));

        if (name.contains("plugpro")) {
            println("--- PP analysis: extracting function signatures for suspect entries ---");
            out.println("type\tpp_offset\tfunc_addr\tfunc_size\tnum_calls\tprologue_hex\tcallers");

            // Flash entries
            for (long ppOff : SUSPECT_FLASH) {
                long addr = FLASH_BASE + ppOff;
                Address a = defaultSpace.getAddress(addr);
                Function func = funcMgr.getFunctionContaining(a);

                if (func != null) {
                    long funcAddr = func.getEntryPoint().getOffset() - FLASH_BASE;
                    long funcSize = func.getBody().getNumAddresses();

                    // Count outgoing calls
                    int numCalls = 0;
                    Set<Long> callTargets = new TreeSet<>();
                    for (Instruction instr : listing.getInstructions(func.getBody(), true)) {
                        if (instr.getFlowType().isCall()) {
                            for (Reference ref : instr.getReferencesFrom()) {
                                if (ref.getReferenceType().isCall()) {
                                    callTargets.add(ref.getToAddress().getOffset() - FLASH_BASE);
                                    numCalls++;
                                }
                            }
                        }
                    }

                    // Get prologue bytes (first 8 bytes)
                    byte[] prologue = new byte[8];
                    memory.getBytes(func.getEntryPoint(), prologue);
                    StringBuilder prologueHex = new StringBuilder();
                    for (byte b : prologue) prologueHex.append(String.format("%02x", b & 0xFF));

                    // Get callers
                    Set<Long> callerAddrs = new TreeSet<>();
                    for (Reference ref : refMgr.getReferencesTo(func.getEntryPoint())) {
                        if (ref.getReferenceType().isCall()) {
                            Function callerFunc = funcMgr.getFunctionContaining(ref.getFromAddress());
                            if (callerFunc != null) {
                                callerAddrs.add(callerFunc.getEntryPoint().getOffset() - FLASH_BASE);
                            }
                        }
                    }

                    out.printf("flash\t0x%x\t0x%x\t%d\t%d\t%s\t%s%n",
                        ppOff, funcAddr, funcSize, numCalls, prologueHex,
                        callTargets.toString());

                    println(String.format("  FLASH 0x%x: func@0x%x size=%d calls=%d targets=%s callers=%s",
                        ppOff, funcAddr, funcSize, numCalls, callTargets, callerAddrs));
                } else {
                    out.printf("flash\t0x%x\tNO_FUNC\t0\t0\t\t%n", ppOff);
                    println(String.format("  FLASH 0x%x: no function found", ppOff));
                }
            }

            // RAM entries: find literal pool references
            out.println();
            out.println("type\tram_addr\tpool_offset\tfunc_addr\tfunc_size\tprologue_hex\tldr_offset_in_func");

            for (long ramAddr : SUSPECT_RAM) {
                Address ramA = defaultSpace.getAddress(ramAddr);

                // Search for this value in the binary (literal pools)
                // Scan the first 0x40000 bytes for the 4-byte LE value
                byte[] needle = new byte[4];
                needle[0] = (byte)(ramAddr & 0xFF);
                needle[1] = (byte)((ramAddr >> 8) & 0xFF);
                needle[2] = (byte)((ramAddr >> 16) & 0xFF);
                needle[3] = (byte)((ramAddr >> 24) & 0xFF);

                Address searchStart = defaultSpace.getAddress(FLASH_BASE);
                Address searchEnd = defaultSpace.getAddress(FLASH_BASE + 0x40000);

                int found = 0;
                Address searchAddr = searchStart;
                while (searchAddr != null && searchAddr.compareTo(searchEnd) < 0) {
                    Address matchAddr = memory.findBytes(searchAddr, searchEnd, needle, null, true, null);
                    if (matchAddr == null) break;

                    long poolOff = matchAddr.getOffset() - FLASH_BASE;

                    // Find what function references this pool entry
                    ReferenceIterator refsToIter = refMgr.getReferencesTo(matchAddr);
                    List<Reference> refsToList = new ArrayList<>();
                    while (refsToIter.hasNext()) refsToList.add(refsToIter.next());
                    Reference[] refsTo = refsToList.toArray(new Reference[0]);
                    for (Reference ref : refsTo) {
                        Function refFunc = funcMgr.getFunctionContaining(ref.getFromAddress());
                        if (refFunc != null) {
                            long funcAddr = refFunc.getEntryPoint().getOffset() - FLASH_BASE;
                            long funcSize = refFunc.getBody().getNumAddresses();
                            long ldrOff = ref.getFromAddress().getOffset() - refFunc.getEntryPoint().getOffset();

                            byte[] prologue = new byte[8];
                            memory.getBytes(refFunc.getEntryPoint(), prologue);
                            StringBuilder prologueHex = new StringBuilder();
                            for (byte b : prologue) prologueHex.append(String.format("%02x", b & 0xFF));

                            out.printf("ram\t0x%x\t0x%x\t0x%x\t%d\t%s\t%d%n",
                                ramAddr, poolOff, funcAddr, funcSize, prologueHex, ldrOff);

                            println(String.format("  RAM 0x%x: pool@0x%x func@0x%x size=%d ldr+%d",
                                ramAddr, poolOff, funcAddr, funcSize, ldrOff));
                            found++;
                        }
                    }

                    // Also log pool entries without references
                    if (refsTo.length == 0) {
                        out.printf("ram\t0x%x\t0x%x\tNO_REF\t0\t\t0%n", ramAddr, poolOff);
                        println(String.format("  RAM 0x%x: pool@0x%x (no xrefs)", ramAddr, poolOff));
                        found++;
                    }

                    searchAddr = matchAddr.add(4);
                }

                if (found == 0) {
                    // Try MOVW/MOVT scan
                    out.printf("ram\t0x%x\tNO_POOL\tNO_FUNC\t0\t\t0%n", ramAddr);
                    println(String.format("  RAM 0x%x: no literal pool reference found", ramAddr));
                }
            }
        } else if (name.contains("space")) {
            println("--- Space analysis: dumping all functions for cross-reference ---");
            out.println("func_addr\tfunc_size\tprologue_hex\tnum_calls\tcall_targets");

            int count = 0;
            FunctionIterator funcIter = funcMgr.getFunctions(true);
            while (funcIter.hasNext()) {
                Function func = funcIter.next();
                long funcAddr = func.getEntryPoint().getOffset() - FLASH_BASE;

                // Only functions in the different region
                if (funcAddr < 0 || funcAddr > 0x40000) continue;

                long funcSize = func.getBody().getNumAddresses();

                byte[] prologue = new byte[8];
                try {
                    memory.getBytes(func.getEntryPoint(), prologue);
                } catch (Exception e) {
                    continue;
                }
                StringBuilder prologueHex = new StringBuilder();
                for (byte b : prologue) prologueHex.append(String.format("%02x", b & 0xFF));

                Set<Long> callTargets = new TreeSet<>();
                for (Instruction instr : listing.getInstructions(func.getBody(), true)) {
                    if (instr.getFlowType().isCall()) {
                        for (Reference ref : instr.getReferencesFrom()) {
                            if (ref.getReferenceType().isCall()) {
                                callTargets.add(ref.getToAddress().getOffset() - FLASH_BASE);
                            }
                        }
                    }
                }

                out.printf("0x%x\t%d\t%s\t%d\t%s%n",
                    funcAddr, funcSize, prologueHex, callTargets.size(), callTargets);
                count++;
            }
            println("Exported " + count + " functions from different region");

            // Also dump all literal pool values in the different region
            out.println();
            out.println("pool_offset\tpool_value");
            Address poolStart = defaultSpace.getAddress(FLASH_BASE);
            Address poolEnd = defaultSpace.getAddress(FLASH_BASE + 0x40000);

            for (long off = 0; off < 0x40000; off += 4) {
                Address a = defaultSpace.getAddress(FLASH_BASE + off);
                try {
                    int val = memory.getInt(a);
                    long uval = val & 0xFFFFFFFFL;
                    // Only RAM addresses
                    if ((uval & 0xFFF00000L) == 0x20000000L) {
                        out.printf("0x%x\t0x%x%n", off, uval);
                    }
                } catch (Exception e) {
                    // skip
                }
            }
        }

        out.close();
        println("Output written to: " + outPath);
    }
}
