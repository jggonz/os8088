; §145.2. Optional screen recordings. Only the foreground reads the file.
; The driver consumes the external ring in place. No PCM work in race_tick.
PCM_RING equ 32768
PCM_BLOCK equ 8192
pcm_title db 'TITLE.PCM',0
pcm_garage db 'GARAGE.PCM',0
pcm_files db 0
pcm_ring dw 0
pcm_handle db 0
pcm_file dw 0
pcm_cursor times FSEQ_SIZE db 0

; Scan once per fullscreen entry. Reuse the directory buffer before vrc_first.
pcm_scan:
    mov byte [pcm_files],0
    call OSAPI_SND_CAPS
    test ax,SND_CAP_PCM_BG
    jz .done
    or bl,bl
    jz .done
    push es
    push ds
    pop es
    xor cx,cx
.next:
    mov di,vrc_file
    mov al,1
    call OSAPI_FILE_FIND_SEQ
    jc .end
    cmp word [di+14],OSAPI_FT_DIR
    jae .next
    test word [di+18],PCM_BLOCK-1
    jnz .next
    cmp word [di+20],0
    jne .name
    cmp word [di+18],PCM_RING
    jb .next
.name:
    push cx
    cld
    mov si,pcm_title
    mov cx,pcm_garage-pcm_title
    repe cmpsb
    jne .garage
    or byte [pcm_files],1
    jmp .more
.garage:
    mov di,vrc_file
    mov si,pcm_garage
    mov cx,pcm_files-pcm_garage
    repe cmpsb
    jne .more
    or byte [pcm_files],2
.more:
    pop cx
    cmp byte [pcm_files],3
    jne .next
.end:
    pop es
.done:
    ret

; ES = DS. Rewind at a clean EOF only. A partial read never reaches the card.
pcm_rewind:
    xor ax,ax
    mov di,pcm_cursor
    mov cx,FSEQ_SIZE/2
    cld
    rep stosw
    ret
pcm_read:
    mov si,[pcm_file]
    mov di,pcm_cursor
    mov dx,[pcm_ring]
    call OSAPI_FILE_READ_SEQ
    ret

; CF clear if a recording replaces the FM score. The file buffer must
; remain conventional and the DMA head includes both control words.
pcm_open:
    mov si,pcm_title
    mov al,1
    cmp byte [phase],0
    je .check
    cmp byte [phase],4
    jne .skip
    mov si,pcm_garage
    mov al,2
.check:
    test [pcm_files],al
    jz .skip
    mov [pcm_file],si
    mov ax,PCM_RING/16+1
    call pcm_alloc
    jc .skip
    push es
    push ds
    pop es
    call pcm_rewind
    xor bx,bx
    mov cx,PCM_RING
    call pcm_read
    jc .bad
    cmp ax,PCM_RING
    jne .bad
    mov di,[pcm_ring]
    mov es,di
    xor si,si
    mov [es:PCM_RING+SND_EXT_TOTAL],cx
    mov [es:PCM_RING+SND_EXT_CONS],si
    mov dx,22222
    mov ax,(SND_OPENF_EXT | SND_OPENF_RING | (3 << SND_OPENF_RLSH)) << 8
    call OSAPI_SND_STREAM
    jc .bad
    mov [pcm_handle],ah
    pop es
    ret
.bad:
    pop es
    call pcm_free
.skip:
    stc
    ret

; AX paragraphs. Screen recordings and race engines are mutually exclusive.
pcm_alloc:
    mov cx,ax
    mov bl,MEMP_CLAIM_HI | MEMP_CONV
    call OSAPI_MEM_P
    jc .done
    mov [pcm_ring],dx
.done:
    ret

pcm_close:
    cmp word [pcm_ring],0
    je .done
    mov al,2
    mov ah,[pcm_handle]
    call OSAPI_SND_STREAM
    call pcm_free
.done:
    ret
pcm_free:
    mov dx,[pcm_ring]
    call OSAPI_MEM_FREE
    mov word [pcm_ring],0
    ret

; One block at most per idle tick. The free-running words wrap at 64K.
pcm_tick:
    push es
    mov al,3
    mov ah,[pcm_handle]
    call OSAPI_SND_STREAM
    jc .failed
    cmp ax,SND_ST_UNDER
    ja .failed
    mov es,[pcm_ring]
    mov bx,[es:PCM_RING+SND_EXT_TOTAL]
    mov ax,bx
    sub ax,dx
    cmp ax,PCM_RING-PCM_BLOCK
    ja .done
    and bx,PCM_RING-1
    push ds
    pop es
    mov cx,PCM_BLOCK
    call pcm_read
    jc .failed
    or ax,ax
    jnz .check
    call pcm_rewind
    mov cx,PCM_BLOCK
    call pcm_read
    jc .failed
.check:
    cmp ax,PCM_BLOCK
    jne .failed
    mov es,[pcm_ring]
    add [es:PCM_RING+SND_EXT_TOTAL],ax
    mov cx,[es:PCM_RING+SND_EXT_TOTAL]
    mov ah,[pcm_handle]
    mov al,1                    ; also resumes an underrun after slow media
    call OSAPI_SND_STREAM
    jc .failed
.done:
    pop es
    ret
.failed:
    pop es
    call pcm_close
    jmp audio_fm_claim
