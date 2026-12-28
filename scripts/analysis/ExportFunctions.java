// Headless Ghidra script. Arguments: output path, optional start/end VAs,
// followed by any verified entry VAs that analysis has left as labels.
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.DecompInterface;
import ghidra.app.decompiler.DecompileResults;
import ghidra.program.model.listing.Function;
import ghidra.program.model.listing.FunctionIterator;
import java.io.PrintWriter;

public class ExportFunctions extends GhidraScript {
    public void run() throws Exception {
        String[] args = getScriptArgs();
        long start = args.length > 1 ? Long.decode(args[1]) : 0;
        long end = args.length > 2 ? Long.decode(args[2]) : Long.MAX_VALUE;
        for (int i = 3; i < args.length; ++i) {
            var entry = toAddr(Long.decode(args[i]));
            if (getFunctionAt(entry) == null && createFunction(entry, null) == null)
                throw new IllegalStateException("Cannot define function at " + entry);
        }
        DecompInterface decompiler = new DecompInterface();
        decompiler.openProgram(currentProgram);
        try (PrintWriter output = new PrintWriter(args[0])) {
            FunctionIterator functions = currentProgram.getFunctionManager().getFunctions(true);
            while (functions.hasNext() && !monitor.isCancelled()) {
                Function function = functions.next();
                long address = function.getEntryPoint().getOffset();
                if (address < start || address >= end) continue;
                output.println("// Entry: " + function.getEntryPoint());
                DecompileResults result = decompiler.decompileFunction(function, 60, monitor);
                if (result.decompileCompleted()) output.println(result.getDecompiledFunction().getC());
                else output.println("// " + result.getErrorMessage());
            }
        } finally {
            decompiler.dispose();
        }
    }
}
