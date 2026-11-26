// GhidraScript: Export detailed function information for binary diffing
// Outputs: address, size, byte hash (masking relative branches), call targets, instruction count
import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import ghidra.program.model.mem.*;
import ghidra.program.model.address.*;
import java.io.*;
import java.security.MessageDigest;
import java.util.*;

public class ExportDetailedFunctions extends GhidraScript {
    @Override
    public void run() throws Exception {
        String outputPath = getScriptArgs()[0];
        PrintWriter pw = new PrintWriter(new FileWriter(outputPath));

        FunctionManager fm = currentProgram.getFunctionManager();
        Memory mem = currentProgram.getMemory();
        Listing listing = currentProgram.getListing();

        pw.println("address\tsize\tinstr_count\tbyte_hash\tcall_targets\tfirst_bytes_hex");

        FunctionIterator funcs = fm.getFunctions(true);
        while (funcs.hasNext()) {
            Function f = funcs.next();
            Address entry = f.getEntryPoint();
            long size = f.getBody().getNumAddresses();

            // Count instructions
            int instrCount = 0;
            InstructionIterator instrs = listing.getInstructions(f.getBody(), true);
            while (instrs.hasNext()) {
                instrs.next();
                instrCount++;
            }

            // Get raw bytes and create masked hash
            byte[] rawBytes = new byte[(int)Math.min(size, 4096)];
            try {
                mem.getBytes(entry, rawBytes);
            } catch (Exception e) {
                continue;
            }

            // Create a masked version: zero out bytes at positions 1-3 of BL/B.W instructions
            // ARM Thumb-2 BL: 11110xxxxxxxxxxx 11x1xxxxxxxxxxxx (4 bytes)
            // We mask the immediate fields to ignore relocated addresses
            byte[] masked = Arrays.copyOf(rawBytes, rawBytes.length);
            for (int i = 0; i < masked.length - 3; i += 2) {
                int hw = ((masked[i+1] & 0xFF) << 8) | (masked[i] & 0xFF);
                if ((hw & 0xF800) == 0xF000) { // first halfword of BL/B.W
                    int hw2 = (i + 3 < masked.length) ?
                        ((masked[i+3] & 0xFF) << 8) | (masked[i+2] & 0xFF) : 0;
                    if ((hw2 & 0xD000) == 0xD000 || (hw2 & 0xD000) == 0x9000) {
                        // Mask out the immediate bits in both halfwords
                        masked[i] = 0;
                        masked[i+1] = (byte)(masked[i+1] & 0xF8);
                        masked[i+2] = 0;
                        masked[i+3] = (byte)(masked[i+3] & 0xD0);
                        i += 2; // skip second halfword
                    }
                }
            }

            MessageDigest md = MessageDigest.getInstance("SHA-256");
            md.update(masked);
            byte[] hash = md.digest();
            StringBuilder hashStr = new StringBuilder();
            for (int i = 0; i < 8; i++) {
                hashStr.append(String.format("%02x", hash[i]));
            }

            // Get first 32 bytes as hex for visual comparison
            StringBuilder firstBytes = new StringBuilder();
            for (int i = 0; i < Math.min(32, rawBytes.length); i++) {
                firstBytes.append(String.format("%02x", rawBytes[i] & 0xFF));
            }

            // Collect call targets (addresses of functions called by this function)
            StringBuilder callTargets = new StringBuilder();
            Set<Address> calledAddrs = f.getCalledFunctions(monitor);
            List<String> sortedCalls = new ArrayList<>();
            for (Address a : calledAddrs) {
                sortedCalls.add(a.toString());
            }
            Collections.sort(sortedCalls);
            for (int i = 0; i < sortedCalls.size(); i++) {
                if (i > 0) callTargets.append(",");
                callTargets.append(sortedCalls.get(i));
            }

            pw.printf("%s\t%d\t%d\t%s\t%s\t%s%n",
                entry.toString(), size, instrCount,
                hashStr.toString(), callTargets.toString(), firstBytes.toString());
        }

        pw.close();
        println("Exported to: " + outputPath);
    }
}
