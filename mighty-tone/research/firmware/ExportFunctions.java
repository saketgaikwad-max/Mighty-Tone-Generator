import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.Function;
import ghidra.program.model.listing.FunctionIterator;
import java.io.FileWriter;
import java.io.PrintWriter;

public class ExportFunctions extends GhidraScript {
    @Override
    public void run() throws Exception {
        String outPath = System.getProperty("user.dir") + "/ghidra-functions.txt";
        PrintWriter out = new PrintWriter(new FileWriter(outPath));

        FunctionIterator funcs = currentProgram.getFunctionManager().getFunctions(true);
        int count = 0;
        while (funcs.hasNext()) {
            Function f = funcs.next();
            long addr = f.getEntryPoint().getOffset();
            long size = f.getBody().getNumAddresses();
            out.printf("0x%08x  %6d  %s%n", addr, size, f.getName());
            count++;
        }
        out.close();
        println("Exported " + count + " functions to " + outPath);
    }
}
