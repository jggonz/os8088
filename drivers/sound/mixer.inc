; Hardware mixer, SPEC.md 34.15. No IRQ/DMA/routing/filter registers here.
; Descriptors: left register, right (0=mono, FF=packed), shift, native max.
; The percentage ABI hides the chip's resolution, never its capabilities.
; Each table is the chip's channels 0..n-1 and NOTHING after them; n is
; [mix_n], which mix_probe sets with the table. A native max of 0 is a channel
; the chip does not have, refused by mix_desc like one past n: an ESS
; AudioDrive's 6..8, which hold only the place of its AuxB at 9. They name
; AuxB's register so the probe's save and the detach's restore, which walk
; all n, read and write a real register and change nothing (driver size pass
; 1 dropped the zero entries that used to pad each table to MIX_NCHAN, and
; this change the count byte in front of each table: [mix_n] is one byte)
MIX_DSZ equ 4
mix_1335:
    db 02h,0,1,7, 0Ah,0,1,3, 06h,0,1,7, 08h,0,1,7
mix_1335e:
mix_1345:                       ; ...and an ESS AudioDrive's 0..5: the SB Pro
    db 22h,0FFh,1,7, 04h,0FFh,1,7, 26h,0FFh,1,7     ; registers it answers
    db 28h,0FFh,1,7, 2Eh,0FFh,1,7, 0Ah,0,0,3        ; (28h is its AuxA)
mix_1345e:
    db 3Ah,0FFh,0,0, 3Ah,0FFh,0,0, 3Ah,0FFh,0,0     ; ESS 6..8: none
    db 3Ah,0FFh,0,15            ; ESS 9 Aux: AuxB, left in the high nibble
mix_esse:                       ; (Linux es1688.c / es18xx.c "Aux", 3Ah)
mix_1745:
    db 30h,31h,3,31, 32h,33h,3,31, 34h,35h,3,31
    db 36h,37h,3,31, 38h,39h,3,31, 3Ah,0,3,31
    db 3Bh,0,6,3, 46h,47h,4,15, 44h,45h,4,15
mix_1745e:
%if (mix_1335e - mix_1335) != 4 * MIX_DSZ || (mix_1345e - mix_1345) != 6 * MIX_DSZ || (mix_esse - mix_1345) != MIX_NCHAN * MIX_DSZ || (mix_1745e - mix_1745) != 9 * MIX_DSZ
  %error "a mixer table's channels are no longer 4, 6, MIX_NCHAN (ESS) and 9: mix_probe sets [mix_n] and INFO's mask (0Fh, 3Fh, 23Fh, 1FFh) from them"
%endif

; --- MIX_ONCE: ATTACH-ONLY (SPEC.md 34.15.1) ------------------------------
; mix_probe runs inside the attach and never after.
; Defined as a macro and expanded HERE unless SND_SPLIT is set; SOUND.DRV
; sets it and expands MIX_ONCE past snd_keepmix, the end of what the driver
; keeps once its attach has answered, so these bytes leave the claim.
%macro MIX_ONCE 0
; Probe after the first successful DSP attach; own the base independently of
; stream tier teardown. Test two patterns so a floating/stuck bus cannot pass.
mix_probe:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov ax, [sbl_base]
    mov [mix_base], ax
    mov si, mix_1335
    mov bl, 1                   ; BL = the kind, DI = the table's channels
    mov di, 4
    cmp byte [sbl_verhi], 3
    jb .test
    mov si, mix_1345
    inc bx
    mov di, 6
    cmp byte [sbl_verhi], 4
    jb .test
    mov si, mix_1745
    inc bx
    mov di, 9
.test:
    pushf
    cli
    mov ah, [si]
    call mix_rd
    mov bh, al                  ; original register, restored even on failure
    mov cl, [si+2]
    mov al, [si+3]
    shl al, cl
    mov ch, al                  ; defined mask (left side is enough to test)
    mov al, [si+3]
    shr al, 1
    shl al, cl
    mov dl, al                  ; pattern one
    call mix_wr
    call mix_rd
    and al, ch
    cmp al, dl
    jne .bad
    mov al, dl
    xor al, ch                  ; pattern two: every defined bit changes
    mov dl, al
    call mix_wr
    call mix_rd
    and al, ch
    cmp al, dl
    jne .bad
    mov al, bh
    call mix_wr
    popf
    mov [mix_kind], bl          ; (an ESS stays kind 2: its SB Pro stereo
                                ; switch is the CT1345's, SBL_PRO's)
    mov cx, di                  ; CL = the table's channels, and INFO's mask
    mov ax, 1                   ; one bit each: 0Fh, 3Fh, 1FFh
    shl ax, cl
    dec ax
    cmp byte [sbl_essid], 0     ; an ESS AudioDrive (sb.inc, DSP 3.01 and so
    je .mask                    ; the CT1345's table): its AuxB too, as
    mov cl, MIX_NCHAN           ; channel 9 (SPEC.md 34.15)
    mov ax, 0x023F
.mask:
    mov [mix_mask], ax
    mov [mix_n], cl
    mov [mix_table], si
    ; Preserve the original native registers before the first user write.
    mov di, mix_orig
    mov ch, 0                   ; CX = the channels
.save:
    pushf
    cli
    mov ah, [si]
    call mix_rd
    mov [di], al
    mov al, [si+1]              ; a right register of its own? Not 0 (mono)
    inc ax                      ; and not 0FFh (packed): 1 and 0 after the
    cmp al, 2                   ; INC are the two that are not
    jb .saved
    mov ah, [si+1]
    call mix_rd
    mov [di+1], al
.saved:
    popf
    add si, MIX_DSZ
    add di, 2
    loop .save
    or word [snd_services+DSV_CAPS], SND_CAP_MIXER
    jmp short .out
.bad:
    mov al, bh
    call mix_wr
    popf
    mov word [mix_base], 0
.out:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

%endmacro
%ifndef SND_SPLIT
    MIX_ONCE
%endif
mix_info:                       ; (no mix_kind test in any verb here:
    xor ax, ax                  ; snd_pkg refuses them all without a mixer)
    mov al, [mix_kind]          ; (CF = 0 from the XOR)
    mov cx, [mix_mask]
    ret
mix_arg:
    mov ax, SNDE_MIXARG
    stc
    ret

; AL=channel -> SI=descriptor, CF; AX = the channel, zero-extended. Callers
; bank SI. A channel past the table, or one it holds no place for (native
; max 0: an ESS's 6..8), is refused - exactly INFO's mask
mix_desc:
    mov si, [mix_table]
    cmp al, [mix_n]             ; the table's channel count
    jae mix_arg
    cbw                         ; AL < 10: AH = 0
    add si, ax
    add si, ax
    add si, ax
    add si, ax                  ; SI += 4 x channel (MIX_DSZ)
    cmp byte [si+3], 0          ; CF = 0 whatever it holds: nothing is below
    je mix_arg                  ; zero (and the offsets do not wrap)
    ret
%if MIX_DSZ != 4
  %error "mix_desc adds the channel MIX_DSZ times"
%endif

mix_get:
    push bx
    push si
    push di
    call mix_desc
    jc .out
    mov di, ax                  ; channel, for the tone flag (zero-extended)
    pushf
    cli
    call mix_rawget             ; AL=left raw, AH=right raw
    popf
    mov bh, ah
    call mix_to_pct
    mov bl, al
    mov al, bh                  ; (packed right is already in the low nibble)
    call mix_to_pct
    mov ch, al
    mov cl, bl
    xor dx, dx
    cmp dl, [si+1]              ; CF = 1: a right register, separate or packed
    adc dl, dl                  ; ...and DL = MIX_STEREO
%if MIX_STEREO != 1
  %error "mix_get takes MIX_STEREO from the carry"
%endif
    lea ax, [di-7]              ; Bass and Treble, 7 and 8 - not Aux, 9
    cmp ax, 2
    jae .ok
    or dl, MIX_TONE
.ok:
    mov dh, [si+3]
    clc
.out:
    pop di
    pop si
    pop bx
    ret

; Native register image AL (still shifted) -> percentage, nearest step.
; AX/CL/DX scratch.
mix_to_pct:
    mov cl, [si+2]
    shr al, cl
    and al, [si+3]
    mov dl, 100
    mul dl                      ; AX = AL * 100
    mov dl, [si+3]              ; DL = the native max...
    mov dh, dl
    shr dh, 1                   ; ...and half of it, to round
    add al, dh
    adc ah, 0
    div dl                      ; <= 100: it fits AL
    xor ah, ah
    ret

mix_set:
    push bx
    push cx
    push dx
    push si
    call mix_desc
    jc .out
    cmp cl, 100
    ja .arg
    cmp ch, 100
    ja .arg
    mov bl, ch
    mov al, cl
    call mix_from_pct
    mov bh, al                  ; native left, shifted
    mov al, bl
    call mix_from_pct
    mov bl, al                  ; native right, shifted
    pushf
    cli
    mov ah, [si]
    cmp byte [si+1], 0FFh
    jne .separate
    mov al, bh
    mov cl, 4
    shl al, cl
    or al, bl
    call mix_wr
    jmp short .done
.separate:
    mov al, bh
    call mix_wr
    cmp byte [si+1], 0
    je .done
    mov ah, [si+1]
    mov al, bl
    call mix_wr
.done:
    popf
    xor ax, ax
    jmp short .out
.arg:
    call mix_arg
.out:
    pop si
    pop dx
    pop cx
    pop bx
    ret
mix_from_pct:
    mul byte [si+3]
    add ax, 50
    mov dl, 100
    div dl
    mov cl, [si+2]
    shl al, cl
    ret

; AL=left raw, AH=right raw; packed left aligned to low nibble first.
mix_rawget:
    mov ah, [si]
    call mix_rd
    mov dh, al
    cmp byte [si+1], 0
    je .mono
    cmp byte [si+1], 0FFh
    je .packed
    mov ah, [si+1]
    call mix_rd
    mov ah, al
    mov al, dh
    ret
.packed:
    mov ah, al
    mov cl, 4
    shr al, cl
    ret
.mono:
    mov ah, al
    ret

; AH=index, AL=value. No implicit interrupt-state change: caller brackets
; the whole stereo transaction. DX is preserved (probe holds pattern in DL).
mix_rd:
    push dx
    call mix_idx
    in al, dx
    pop dx
    ret
mix_wr:
    push dx
    push ax
    call mix_idx
    pop ax
    out dx, al
    pop dx
    ret
; mix_idx - AH to the index port (2x4h); out DX = the data port, AL = AH
mix_idx:
    mov dx, [mix_base]
    add dx, 4
    mov al, ah
    out dx, al
    inc dx
    ret

mix_detach:
    push ax
    push cx
    push si
    push di                     ; (snd_detach tests mix_kind for us)
    mov si, [mix_table]
    mov di, mix_orig
    mov cl, [mix_n]             ; CX = the table's channels
    mov ch, 0
.more:
    pushf
    cli
    mov ah, [si]
    mov al, [di]
    call mix_wr
    mov al, [si+1]              ; separate right register: not 0, not 0FFh
    inc ax                      ; (mix_probe's .save test)
    cmp al, 2
    jb .done
    mov ah, [si+1]
    mov al, [di+1]
    call mix_wr
.done:
    popf
    add si, MIX_DSZ
    add di, 2
    loop .more
    mov byte [mix_kind], 0
.out:
    pop di
    pop si
    pop cx
    pop ax
    ret

%macro MIX_STATE 0               ; (mix_kind is the core's: sound.asm)
mix_base:  dw 0
mix_mask:  dw 0
mix_table: dw 0
mix_n:     db 0                ; the table's channels, holes and all
mix_orig:  times MIX_NCHAN*2 db 0
%endmacro
