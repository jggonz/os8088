; =============================================================================
; os8088 - apps/flipper/ffthead.inc - the head of a table's image (fftab.inc
; FFTH_*), from FFT_NFL, FFT_REGO, FFT_NTSZ, FFT_Z0, FFT_Z1 and FFT_HOOKS, which
; the table has named: its procs, in FFTH_INIT's order.
; =============================================================================
fft_base:
    dw FF_IFACE, FFX_COUNT
    dw fft_end - fft_base, fft_bss
    dw FFT_NFL, FFQ_SIZE, FFO_SIZE, FFT_REGO, FFEV_LAST
    dw fft_ntab, FFT_NTSZ
    dw FFT_Z0, FFT_Z1 - FFT_Z0
%if $ - fft_base != FFTH_INIT
 %error "ffthead.inc: the hooks begin elsewhere"
%endif
%macro FFT_PUT 1-*
 %rep %0
    dw %1
  %rotate 1
 %endrep
%endmacro
    FFT_PUT FFT_HOOKS
%if $ - fft_base != FFTH_SIZE
 %error "a table names every hook of fftab.inc, in its order"
%endif
%if FFQ_SIZE > FFQ_CAP || FFO_SIZE > FFO_CAP
 %error "the engine has no room for this table's constants or props (ffabi.inc)"
%endif
%if FFT_NFL > FFE_NFLMAX
 %error "the engine takes FFE_NFLMAX flippers"
%endif
