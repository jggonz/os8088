; =============================================================================
; os8088 - apps/flipper/fftbegin.inc - a table's code begins (FLIPPER-SPEC 85): the
; engine's names and where the image will lie (fftlink.inc, which tools/fftlink.py
; writes from the engine's map), then what both sides are written against.
; =============================================================================
    cpu 8086
    bits 16
%include "fftlink.inc"          ; FFT_ORG, and every name in FF_EXPORTS
    org FFT_ORG
%include "ffabi.inc"
%include "fftab.inc"
%include "ffeqs.inc"
%include "ffpmac.inc"
