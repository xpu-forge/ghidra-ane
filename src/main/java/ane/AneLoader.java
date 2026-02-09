package ane;

import java.util.ArrayList;
import java.util.Collection;
import java.util.List;

import ghidra.app.util.bin.ByteProvider;
import ghidra.app.util.opinion.LoadSpec;
import ghidra.app.util.opinion.RawBinaryLoader;

/**
 * Placeholder loader for Apple Neural Engine (ANE) binaries.
 *
 * Apple does not publish an ANE object format. ANE programs are produced by
 * Core ML / Espresso and submitted as opaque command buffers through the
 * AppleNeuralEngine / ANEServices kexts (macOS / iOS) — there is no
 * equivalent of the EM_CUDA / EM_AMDGPU / EM_INTELGT ELF machine codes for
 * ANE, and the on-disk Core ML container (.mlmodelc) wraps the ANE payload
 * inside Apple-internal serialization.
 *
 * Until a target container format is identified and parsed, users should
 * import as a raw binary with the appropriate ANE:LE:64:&lt;variant&gt;
 * language manually.
 *
 * This subclass exists so the extension registers an ANE-aware loader entry
 * point; today it offers no opinions beyond the base raw-binary loader.
 */
public class AneLoader extends RawBinaryLoader {

    @Override
    public String getName() {
        return "Apple Neural Engine (raw)";
    }

    @Override
    public Collection<LoadSpec> findSupportedLoadSpecs(ByteProvider provider) {
        List<LoadSpec> specs = new ArrayList<>();
        return specs;
    }
}
