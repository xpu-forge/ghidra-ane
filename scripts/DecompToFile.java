// Decompile all functions in the ANE program and write pseudo-C output
// to /tmp/ghidra_decompile_ane.txt.
//
// Status: ANE programs have no observed branching ISA and currently no
// loader creates functions, so this script typically produces empty output.
// It is provided for symmetry with the sister projects.
//
// @category ANE
// @keybinding
// @menupath Analysis.ANE.Decompile To File

import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.listing.*;
import java.io.*;

public class DecompToFile extends GhidraScript {

    @Override
    protected void run() throws Exception {
        String outPath = "/tmp/ghidra_decompile_ane.txt";
        PrintWriter pw = new PrintWriter(new FileWriter(outPath));

        pw.println("Program: " + currentProgram.getName());
        pw.println("Language: " + currentProgram.getLanguageID());
        pw.println("NOTE: ANE decoding is UNVALIDATED.");
        pw.println("");

        InstructionIterator iter = currentProgram.getListing().getInstructions(true);
        int total = 0, unknown = 0;
        while (iter.hasNext()) {
            if (monitor.isCancelled()) break;
            Instruction instr = iter.next();
            total++;
            if (instr.toString().contains("UNKNOWN")) unknown++;
        }
        pw.println("Bundles: " + total + " total, " + unknown + " UNKNOWN");
        pw.println("");

        DecompInterface decomp = new DecompInterface();
        decomp.openProgram(currentProgram);

        FunctionIterator funcs = currentProgram.getListing().getFunctions(true);
        int funcCount = 0;
        while (funcs.hasNext()) {
            if (monitor.isCancelled()) break;

            Function func = funcs.next();
            funcCount++;
            pw.println("// === " + func.getName() + " at " + func.getEntryPoint() + " ===");

            DecompileResults results = decomp.decompileFunction(func, 30, monitor);
            if (results.decompileCompleted()) {
                DecompiledFunction df = results.getDecompiledFunction();
                if (df != null) {
                    pw.println(df.getC());
                } else {
                    pw.println("// (no C output)");
                }
            } else {
                pw.println("// DECOMPILE FAILED: " + results.getErrorMessage());
            }
            pw.println("");
        }

        decomp.dispose();
        pw.close();
        println("Decompiler output for " + funcCount + " function(s) written to: " + outPath);
    }
}
