package ane;

import ghidra.app.services.AbstractAnalyzer;
import ghidra.app.services.AnalysisPriority;
import ghidra.app.services.AnalyzerType;
import ghidra.app.util.importer.MessageLog;
import ghidra.program.model.address.AddressSetView;
import ghidra.program.model.listing.Program;
import ghidra.util.Msg;
import ghidra.util.task.TaskMonitor;

/**
 * Skeleton analyzer for Apple Neural Engine (ANE) binaries.
 *
 * Intentionally minimal at this stage — the ANE ISA is proprietary across
 * all shipping generations (ANEv1 through ANEv4) and the SLEIGH specs in
 * data/languages/ are scaffolds. As encoding tables get filled in, this
 * analyzer should grow to cover:
 *
 *   - Command-buffer bundle reconstruction
 *   - Convolution / matmul layer detection
 *   - Pooling and activation layer annotation
 *   - DMA descriptor parsing for weight / activation buffers
 *   - Core ML / Espresso intrinsic annotation
 */
public class AneAnalyzer extends AbstractAnalyzer {

    private static final String NAME = "ANE Analysis";
    private static final String DESCRIPTION =
        "Apple Neural Engine analyzer scaffold. Currently a no-op placeholder; " +
        "will grow to handle command-buffer layout, convolution / matmul " +
        "detection, and DMA / sync annotation as the ISA is recovered.";

    public AneAnalyzer() {
        super(NAME, DESCRIPTION, AnalyzerType.BYTE_ANALYZER);
        setDefaultEnablement(true);
        setPriority(AnalysisPriority.DISASSEMBLY.after());
        setSupportsOneTimeAnalysis();
    }

    @Override
    public boolean canAnalyze(Program program) {
        String processorName = program.getLanguage().getProcessor().toString();
        return processorName.equalsIgnoreCase("ANE");
    }

    @Override
    public boolean added(Program program, AddressSetView set,
                        TaskMonitor monitor, MessageLog log) {
        String variant = program.getLanguage().getLanguageDescription().getVariant();
        String msg = "ANE analyzer: variant=" + variant + " (scaffold — no analysis performed yet)";
        log.appendMsg(msg);
        Msg.info(this, msg);
        return true;
    }
}
