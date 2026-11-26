// Exports every function as: address, size, Thumb flag, name. Output path is the first script argument.
//@category Export
import ghidra.app.script.GhidraScript;
import ghidra.program.model.lang.Register;
import ghidra.program.model.listing.Function;
import java.io.PrintWriter;
import java.math.BigInteger;

public class ExportFunctions extends GhidraScript {
    @Override
    public void run() throws Exception {
        String[] args = getScriptArgs();
        String outPath = args.length > 0 ? args[0] : "/tmp/space-functions.tsv";
        Register tmode = currentProgram.getRegister("TMode");
        int count = 0, thumb = 0;
        try (PrintWriter out = new PrintWriter(outPath)) {
            out.println("address\tsize\tthumb\tname");
            for (Function f : currentProgram.getFunctionManager().getFunctions(true)) {
                BigInteger t = tmode == null ? null
                    : currentProgram.getProgramContext().getValue(tmode, f.getEntryPoint(), false);
                boolean isThumb = t != null && t.intValue() == 1;
                if (isThumb) thumb++;
                out.printf("0x%08x\t%d\t%d\t%s%n", f.getEntryPoint().getOffset(),
                    f.getBody().getNumAddresses(), isThumb ? 1 : 0, f.getName());
                count++;
            }
        }
        println("Exported " + count + " functions (" + thumb + " Thumb) to " + outPath);
    }
}
