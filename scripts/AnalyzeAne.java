// Apple Neural Engine master analysis script.
// Runs the basic ANE analysis passes available in this scaffold.
//
// Status: most passes are placeholders pending a validation oracle. See
// docs/ENCODING.md for the unvalidated-status caveat.
//
// @category ANE
// @keybinding
// @menupath Analysis.ANE.Analyze All

import ghidra.app.script.GhidraScript;

public class AnalyzeAne extends GhidraScript {

    @Override
    protected void run() throws Exception {
        println("=== Apple Neural Engine Analysis (SPECULATIVE) ===");
        println("Program: " + currentProgram.getName());
        println("Processor: " + currentProgram.getLanguage().getProcessor());
        println("Variant: " + currentProgram.getLanguage().getLanguageDescription().getVariant());
        println("");
        println("NOTE: ANE decoding is UNVALIDATED. Cross-check before trusting output.");
        println("");

        // 1. Force-disassemble on 4-byte boundaries.
        println("--- Phase 1: Force Disassembly ---");
        runScript("DisassembleAll");

        // 2. Summarize known vs unknown bundles.
        println("");
        println("--- Phase 2: Coverage Summary ---");
        runScript("DumpUnknown");

        println("");
        println("=== ANE Analysis Complete (speculative output) ===");
    }
}
