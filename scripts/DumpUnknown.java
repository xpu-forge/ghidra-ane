// Collect unknown/unrecognized opcodes from Apple Neural Engine disassembly
// and dump them to /tmp/ghidra_unknown_ane.txt for analysis.
//
// ANE bundles in the current speculative model are 32 bits (4 bytes), so this
// script reads 4-byte chunks per instruction (with up to 16 bytes of context).
//
// @category ANE
// @keybinding
// @menupath Analysis.ANE.Dump Unknown

import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import ghidra.program.model.mem.Memory;
import java.io.*;

public class DumpUnknown extends GhidraScript {

    @Override
    protected void run() throws Exception {
        String outPath = "/tmp/ghidra_unknown_ane.txt";
        PrintWriter pw = new PrintWriter(new FileWriter(outPath));
        Memory memory = currentProgram.getMemory();
        InstructionIterator iter = currentProgram.getListing().getInstructions(true);

        int total = 0, unknown = 0;
        java.util.Map<String, Integer> opcodes = new java.util.TreeMap<>();

        pw.println("Program: " + currentProgram.getName());
        pw.println("Language: " + currentProgram.getLanguageID());
        pw.println("NOTE: ANE decoding is UNVALIDATED. Output below is speculative.");
        pw.println("");

        while (iter.hasNext()) {
            if (monitor.isCancelled()) break;

            Instruction instr = iter.next();
            total++;
            String mnemonic = instr.getMnemonicString();

            boolean isUnknown =
                "UNKNOWN".equals(mnemonic) || "??".equals(mnemonic) ||
                (mnemonic != null && (mnemonic.startsWith("UNKNOWN") ||
                                      mnemonic.equals("unk_bundle")));

            if (isUnknown) {
                unknown++;
                try {
                    int instrLen = instr.getLength();
                    int readLen = Math.min(instrLen > 0 ? instrLen : 4, 16);
                    byte[] bytes = new byte[readLen];
                    memory.getBytes(instr.getAddress(), bytes);

                    StringBuilder keyBuilder = new StringBuilder();
                    for (int i = 0; i < Math.min(readLen, 4); i++) {
                        keyBuilder.append(String.format("%02X", bytes[i] & 0xFF));
                    }
                    String key = keyBuilder.toString();
                    opcodes.merge(key, 1, Integer::sum);

                    StringBuilder hexAll = new StringBuilder();
                    for (int i = 0; i < readLen; i++) {
                        hexAll.append(String.format("%02X ", bytes[i] & 0xFF));
                    }
                    pw.println("  " + instr.getAddress() + ": " + hexAll.toString().trim());
                } catch (Exception e) {
                    pw.println("  " + instr.getAddress() + ": (read error)");
                }
            }
        }

        pw.println("");
        pw.println("Total: " + total + " bundles, " + unknown + " unrecognized");
        pw.println("");
        pw.println("Unrecognized bundle headers (first 4 bytes):");
        for (var entry : opcodes.entrySet()) {
            pw.println("  " + entry.getValue() + "x " + entry.getKey());
        }

        pw.close();
        println("Unknown analysis written to " + outPath);
        println("Total: " + total + " bundles, " + unknown + " unrecognized");
    }
}
