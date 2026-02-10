// Force disassembly of every address in executable blocks at 4-byte boundaries.
// ANE bundle headers in the current speculative model are 32 bits (4 bytes).
//
// Unlike DisassembleEntry which follows control flow, this script brute-forces
// disassembly to handle code missed by the linear disassembler — ANE programs
// are command buffers, not linear instruction streams, so the engine's
// "control flow" lives outside the bundle stream.
//
// @category ANE
// @keybinding
// @menupath Analysis.ANE.Disassemble All

import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import ghidra.program.model.mem.*;
import ghidra.program.model.address.*;

public class DisassembleAll extends GhidraScript {

    @Override
    protected void run() throws Exception {
        Memory memory = currentProgram.getMemory();
        int disCount = 0;

        for (MemoryBlock block : memory.getBlocks()) {
            if (monitor.isCancelled()) break;
            if (!block.isExecute() || !block.isInitialized()) continue;

            Address start = block.getStart();
            Address end = block.getEnd();
            long size = block.getSize();

            println("Force-disassembling: " + block.getName() +
                    " [" + start + " - " + end + "] (" + size + " bytes)");

            Address addr = start;
            long offset = addr.getOffset();
            if (offset % 4 != 0) {
                addr = addr.add(4 - (offset % 4));
            }

            while (addr.compareTo(end) <= 0) {
                if (monitor.isCancelled()) break;

                Instruction existing = getInstructionAt(addr);
                if (existing == null) {
                    try {
                        disassemble(addr);
                        disCount++;
                    } catch (Exception e) {
                        // skip addresses that fail to disassemble
                    }
                }
                try {
                    addr = addr.add(4);
                } catch (Exception e) {
                    break;
                }
            }
        }

        InstructionIterator iter = currentProgram.getListing().getInstructions(true);
        int total = 0, unknown = 0;
        while (iter.hasNext()) {
            if (monitor.isCancelled()) break;
            Instruction instr = iter.next();
            total++;
            String m = instr.getMnemonicString();
            if ("UNKNOWN".equals(m) || "unk_bundle".equals(m)) unknown++;
        }

        println("Force disassembly touched " + disCount + " new address(es)");
        println("Total: " + total + " bundles, " + unknown + " unrecognized");
    }
}
