// Disassemble ANE programs from entry points.
//
// ANE has no observed container format on disk — programs are submitted via
// IOKit message dispatch (H11ANEInterface) and there is no public "entry
// point" concept. This script falls back to disassembling from the start of
// every executable memory block plus any user-defined symbols.
//
// @category ANE
// @keybinding
// @menupath Analysis.ANE.Disassemble Entry

import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.mem.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;

public class DisassembleEntry extends GhidraScript {

    @Override
    protected void run() throws Exception {
        Memory memory = currentProgram.getMemory();
        SymbolTable symbolTable = currentProgram.getSymbolTable();
        int blockCount = 0;
        int symFuncCount = 0;

        println("Phase 1: Creating functions from symbol table...");
        SymbolIterator symIter = symbolTable.getAllSymbols(true);
        while (symIter.hasNext()) {
            if (monitor.isCancelled()) break;
            Symbol sym = symIter.next();

            if (sym.getSource() == SourceType.DEFAULT) continue;
            if (sym.isExternal()) continue;

            Address symAddr = sym.getAddress();
            if (symAddr == null) continue;

            MemoryBlock block = memory.getBlock(symAddr);
            if (block == null || !block.isExecute()) continue;

            String symName = sym.getName();
            if (symName == null || symName.isEmpty()) continue;

            try {
                disassemble(symAddr);
                if (getFunctionAt(symAddr) == null) {
                    createFunction(symAddr, symName);
                    println("  Created function: " + symName + " at " + symAddr);
                    symFuncCount++;
                }
            } catch (Exception e) {
                println("  Warning: could not create function " + symName +
                        " at " + symAddr + ": " + e.getMessage());
            }
        }

        println("Phase 2: Disassembling from executable block starts...");
        for (MemoryBlock block : memory.getBlocks()) {
            if (monitor.isCancelled()) break;
            if (!block.isExecute() || !block.isInitialized()) continue;

            Address blockStart = block.getStart();
            long blockSize = block.getSize();
            String name = block.getName();

            println("Processing block: " + name + " [" + blockStart + "] (" +
                    blockSize + " bytes)");

            try {
                disassemble(blockStart);
            } catch (Exception e) {
                println("  Disassembly failed at " + blockStart + ": " + e.getMessage());
                continue;
            }

            if (getFunctionAt(blockStart) == null) {
                String funcName = name.isEmpty() ? "_ane_program" : name;
                try {
                    createFunction(blockStart, funcName);
                    println("  Created function: " + funcName + " at " + blockStart);
                } catch (Exception e) {
                    println("  Function creation skipped: " + e.getMessage());
                }
            }
            blockCount++;
        }

        println("Disassembled " + blockCount + " executable block(s), " +
                symFuncCount + " function(s) from symbol table");
    }
}
