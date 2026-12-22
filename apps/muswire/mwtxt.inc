; =============================================================================
; os8088 - apps/muswire/mwtxt.inc
;
; EVERY STRING MUSIC WIRE SHOWS, and the tables of the source list
; (SPEC.md 147.5). Included at the DATA end of muswire.asm, after the code,
; so nothing here sits between the header and the icon block.
;
; Three dots and never an ellipsis character: the font is ASCII 0x20..0x7E.
; =============================================================================

mw_ttl:      db 'Music Wire', 0         ; the window title, the menu-bar name
                                        ; and the About card's first line
mw_s_desc:   db 'Music, by wire', 0
mw_s_tag:    db 'ProTracker modules from modarchive.org', 0
mw_s_tagm:   db 'MIDI files from mutopiaproject.org', 0
mw_s_cred:   db 'os8088.com/music/v1/credits', 0
mw_s_by:     db 'Contributed by Jorge Gonzalez', 0
mw_ablines:  dw mw_ttl, mw_s_desc, mw_s_tag, mw_s_tagm, mw_s_cred, mw_s_by, 0

; --- the menus (SPEC.md 12.2): a greyed spelling is the same bytes behind
; MENU_DIS, pointed at one byte lower (mw_menufix's `sbb`) -------------------
mw_m_file:   db 'File', 0
                 db MENU_DIS
mw_it_dl:    db 'Download...', 0
                 db MENU_DIS
mw_it_play:  db 'Play', 0
mw_it_close: db 'Close', 0
mw_m_song:   db 'Song', 0
                 db MENU_DIS
mw_it_prev:  db 'Previous Page', 0
                 db MENU_DIS
mw_it_next:  db 'Next Page', 0

; --- the buttons: one record, seven controls (muswire.asm, MWB_*) ------------
mw_b_prev:   db '< Prev', 0
mw_b_next:   db 'Next >', 0
mw_b_dlc:    db 'Download', 0           ; the compact face's narrower caption
mw_b_lt:     db '<', 0
mw_b_gt:     db '>', 0
; the transport's three are OS88UI_OWN: the entry is the painter (13.8.10)
mw_lblw:     dw mw_tpaint, mw_tpaint, mw_tpaint, mw_it_dl, mw_it_play, mw_b_prev, mw_b_next
mw_lblc:     dw mw_tpaint, mw_tpaint, mw_tpaint, mw_b_dlc, mw_it_play, mw_b_lt, mw_b_gt

; --- the LCD, the status line and the detail strip ---------------------------
    TOASTSTR mw_s_nonet, 'No network'
mw_s_conn:   db 'Connecting...', 0
mw_s_ask:    db 'Asking Music Wire...', 0
mw_s_dling:  db 'Downloading ', 0       ; + 'NNK of MMK'
mw_s_load:   db 'Loading ', 0           ; ...Play's (147.11)
mw_s_playing: db 'Playing ', 0          ; + 'M:SS of M:SS'
mw_s_paused: db 'Paused ', 0
mw_s_stopd:  db 'Stopped ', 0
mw_s_of:     db ' of ', 0
mw_s_songs:  db ' songs', 0
mw_s_song1:  db ' song', 0
mw_s_page:   db ' - page ', 0
mw_s_ondisk: db ' on this disk', 0
mw_s_bydash: db 'by ', 0
mw_s_dash:   db ' - ', 0
mw_s_chans:  db ' channels', 0
mw_s_ch:     db ' ch', 0
mw_s_dlded:  db 'Downloaded ', 0
mw_s_times:  db ' times', 0
mw_s_dls:    db ' downloads', 0
mw_s_pick:   db 'Pick a song from the list.', 0
mw_s_type:   db 'Type a search and press Enter.', 0
mw_s_store:  db 'Store: ', 0
mw_s_midi:   db 'MIDI: ', 0            ; (the compact chooser, on a MIDI row)
mw_s_maker:  db ' - Typeset by ', 0
mw_s_saved:  db 'Saved ', 0             ; + the file name (a toast too)
mw_s_onlib:  db 'On this disk, ready to play', 0
mw_s_nosongs: db 'No songs', 0
mw_s_kunk:   db '     ', 0              ; a size the archive did not say: blank, as an unknown rating is

; --- no driver (SPEC.md 147.8): the strip's three lines, the MID face's two,
; and the compact status line's one ----------------------------------------
mw_nd1:      db 'Music Wire needs ETHER.DRV and a', 0
mw_nd2:      db 'network card. Control Panel >', 0
mw_nd3:      db 'Drivers turns it on.', 0
mw_ndm1:     db 'Needs ETHER.DRV and a network card.', 0
mw_ndm2:     db 'Control Panel > Drivers turns it on', 0
mw_ndc:      db 'No network: Control Panel > Drivers', 0

; --- refusals (SPEC.md 47: a greyed control says why when pressed), toasts,
; so TOASTSTR measures each against TOAST_MAX (SPEC.md 59.10) ---------------
    TOASTSTR mw_r_busy, 'A download is running'
    TOASTSTR mw_r_nosel, 'Select a song first'
    TOASTSTR mw_r_wait, 'Song details loading'
    TOASTSTR mw_r_toobig, 'That module is too big'
    TOASTSTR mw_r_mem, 'Not enough memory'
    TOASTSTR mw_r_dlg, 'Save chooser is busy'
    TOASTSTR mw_r_nopage, 'No other page'
    TOASTSTR mw_r_load, 'A song is loading'
    TOASTSTR mw_r_big, 'Too big for memory'
; ...and the player's LCD refusal (147.11): the reason on line 1 and
; mw_s_dlsav under it - mw_lcdcomp gives every message from mw_m2lo up to
; mw_m2hi the two lines
mw_m2lo:
mw_m_big:    db 'Too big for memory', 0
mw_m2hi:
mw_s_dlsav:  db 'Download... saves it', 0
mw_s_spk:    db 'Spk ', 0
mw_s_keys:   db ' Space pause Esc stop', 0
mw_s_esc:    db '  Esc stop', 0
mw_r_front:  db 'Bring to front and press Play', 0
mw_r_spk:    db 'PC speaker unavailable', 0
mw_r_nosnd:  db 'The sound card would not play', 0
mw_r_read:   db 'Could not read ', 0    ; + the file name
; ...and the LCD's sentences, which may be longer
mw_r_badlist: db 'Music Wire list not understood', 0
mw_r_not4:   db 'Not a 4-channel module', 0
mw_r_notmid: db 'Not a MIDI file', 0
mw_r_midfmt: db 'MIDI file of an unplayed kind', 0
mw_s_pagec:  db 'Page ', 0
mw_r_badinfo: db 'Music Wire song not understood', 0

; --- what The Wire's client says (apps/thewire/wrhttp.inc reads these names;
; SPEC.md 147.2's sentence for every status but 200) ------------------------
wr_s_lost:   db 'Music Wire stopped answering', 0
wr_s_refus:  db 'Music Wire refused the connection', 0
wr_s_answ:   db 'Music Wire did not answer (', 0  ; + 'NNN)'
wr_s_badarc: db 'That song is not the size it said', 0
wr_s_toobig: db 'That answer is too big', 0
wr_s_nodrv   equ mw_s_nonet
wr_s_badpic  equ wr_s_lost              ; WK_PIC is never asked for here

; --- the request (SPEC.md 147.2: 92.4's request, The Wire's wrtxt.inc) -------
; **`Connection: keep-alive`, NOT `close`.** Asked to close, Cloudflare's edge
; sends its FIN the moment the body is out and RESETS the socket ~8.5 s later
; if we have not closed ours - and under QEMU's and 86Box's libslirp that reset
; throws away every byte slirp has not yet handed us. An XT drains a module at
; a few KB a second, so the tail was lost and the LCD said 'Music Wire stopped
; answering'. Kept alive, the edge waits for US: wr_finish closes the socket at
; Content-Length, which 147.2 requires of every answer. Still HTTP/1.0, so the
; body is never chunked.
wr_s_get:    db 'GET ', 0
wr_s_http:   db ' HTTP/1.0', 13, 10, 'Host: ', 0
wr_s_tail:   db 13, 10, 'User-Agent: os8088 Wire 1.0', 13, 10
             db 'Connection: keep-alive', 13, 10, 13, 10, 0
wr_s_clen:   db 'content-length:', 0            ; matched case-blind
wr_pfx:      db '/music/v1/', 0         ; ALWAYS (SPEC.md 147.1): WIRE.CFG
                                        ; names the host and the port only
wr_p_pkg:    db 'get?id=', 0            ; WK_ARC's path: prefix, this, then
                                        ; [wr_fname] - the id in decimal
wr_p_pic     equ wr_p_pkg               ; ...the three kinds Music Wire never
wr_f_idx     equ wr_p_pkg               ; asks for, which wr_pathbuild still
wr_x_cat     equ wr_p_pkg               ; names
wr_x_pic     equ wr_p_pkg
mw_q_list:   db 'list?src=', 0
mw_q_page:   db '&p=', 0
mw_q_q:      db '&q=', 0
mw_q_info:   db 'info?id=', 0

; --- WIRE.CFG (SPEC.md 19.9, 92.4) -------------------------------------------
mw_def_host: db 'os8088.com', 0
mw_cfg_name: db 'WIRE.CFG', 0
mw_d_system: db 'SYSTEM', 0
mw_d_appdat: db 'APPDATA', 0
mw_d_media:  db 'MEDIA', 0
mw_x_mid:    db 'MID'
mw_x_mod:    db 'MOD'                   ; a library entry's extension...
mw_empty:    db 0                       ; ...and OSAPI_PKG_START's empty name:
                                        ; THE DOCUMENT'S EXTENSION NAMES THE
                                        ; PROGRAM (SPEC.md 21.5.3)

; =============================================================================
; THE SOURCE LIST (SPEC.md 147.5) - four headings, six STORE rows, the MIDI
; library's, seventeen GENRES and the LIBRARY. A row is a byte of kind and a byte of
; argument; the text is the parallel pointer table.
;   MSK_HEAD  a heading, never selectable
;   MSK_SRC   a STORE row: the argument indexes mw_srcq (the `src=` word)
;   MSK_GENRE a genre: the argument is The Mod Archive's genre number
;   MSK_LIB   LIBRARY > Downloaded
; =============================================================================
MSK_HEAD    equ 0
MSK_SRC     equ 1
MSK_GENRE   equ 2
MSK_LIB     equ 3
MSK_MIDI    equ 4                       ; a MIDI shelf: `midistyle`'s number
MSK_MALL    equ 5                       ; the whole MIDI library
MSK_MSRCH   equ 6                       ; ...and a search of it (icon 0)

mw_srck:
    db MSK_HEAD, 0
    db MSK_SRC, 0, MSK_SRC, 1, MSK_SRC, 2, MSK_SRC, 3, MSK_SRC, 4, MSK_SRC, 5
    db MSK_HEAD, 0
    db MSK_MSRCH, 0, MSK_MALL, 0
    db MSK_MIDI, 32, MSK_MIDI, 33, MSK_MIDI, 34     ; Piano, Guitar, Organ
    db MSK_MIDI, 1, MSK_MIDI, 2, MSK_MIDI, 3, MSK_MIDI, 8
    db MSK_MIDI, 4, MSK_MIDI, 5, MSK_MIDI, 6, MSK_MIDI, 7
    db MSK_HEAD, 0
    db MSK_GENRE, 54, MSK_GENRE, 55, MSK_GENRE, 1, MSK_GENRE, 7
    db MSK_GENRE, 71, MSK_GENRE, 2, MSK_GENRE, 6, MSK_GENRE, 8
    db MSK_GENRE, 43, MSK_GENRE, 29, MSK_GENRE, 32, MSK_GENRE, 13
    db MSK_GENRE, 12, MSK_GENRE, 20, MSK_GENRE, 50, MSK_GENRE, 59
    db MSK_GENRE, 72
    db MSK_HEAD, 0
    db MSK_LIB, 0
MW_NSRC     equ ($ - mw_srck) / 2

mw_srct:
    dw mw_h_store, mw_t_search, mw_t_top, mw_t_rated, mw_t_feat, mw_t_new
    dw mw_t_rand
    dw mw_h_midi, mw_t_msrch, mw_t_mall
    dw mw_g_piano, mw_t_mguit, mw_t_morg
    dw mw_t_mbar, mw_g_class, mw_t_mrom, mw_t_mren
    dw mw_t_mfolk, mw_t_mhymn, mw_g_jazz, mw_t_mmod
    dw mw_h_genre
    dw mw_g_chip, mw_g_demo, mw_g_elec, mw_g_tech, mw_g_tran, mw_g_amb
    dw mw_g_dnb, mw_g_vg, mw_g_sound, mw_g_jazz, mw_g_funk, mw_g_rock
    dw mw_g_pop, mw_g_class, mw_g_orch, mw_g_piano, mw_g_xmas
    dw mw_h_lib, mw_t_dl
%if ($ - mw_srct) / 2 != MW_NSRC
  %error "mw_srct and mw_srck disagree about the source rows"
%endif
MWS_SEARCH  equ 1                       ; the rows the code names
MWS_MSEARCH equ 8                       ; (the row after MIDI's heading)
MWS_LIB     equ MW_NSRC - 1

mw_h_store:  db 'STORE', 0
mw_t_search: db 'Search', 0
mw_t_top:    db 'Top Downloads', 0
mw_t_rated:  db 'Top Rated', 0
mw_t_feat:   db 'Featured', 0
mw_t_new:    db 'New Additions', 0
mw_t_rand:   db 'Random', 0
mw_h_midi:   db 'MIDI', 0
mw_t_msrch:  db 'Search MIDI', 0
mw_t_mall:   db 'All Pieces', 0
mw_t_mguit:  db 'Guitar', 0
mw_t_morg:   db 'Organ', 0
mw_t_mbar:   db 'Baroque', 0
mw_t_mrom:   db 'Romantic', 0
mw_t_mren:   db 'Renaissance', 0
mw_t_mfolk:  db 'Folk', 0
mw_t_mhymn:  db 'Hymns', 0
mw_t_mmod:   db 'Modern', 0
mw_h_genre:  db 'GENRES', 0
mw_g_chip:   db 'Chiptune', 0
mw_g_demo:   db 'Demo Style', 0
mw_g_elec:   db 'Electronic', 0
mw_g_tech:   db 'Techno', 0
mw_g_tran:   db 'Trance', 0
mw_g_amb:    db 'Ambient', 0
mw_g_dnb:    db 'Drum & Bass', 0
mw_g_vg:     db 'Video Game', 0
mw_g_sound:  db 'Soundtrack', 0
mw_g_jazz:   db 'Jazz', 0
mw_g_funk:   db 'Funk', 0
mw_g_rock:   db 'Rock', 0
mw_g_pop:    db 'Pop', 0
mw_g_class:  db 'Classical', 0
mw_g_orch:   db 'Orchestral', 0
mw_g_piano:  db 'Piano', 0
mw_g_xmas:   db 'Christmas', 0
mw_h_lib:    db 'LIBRARY', 0
mw_t_dl:     db 'Downloaded', 0

; the `src=` words, indexed by a STORE row's argument (SPEC.md 147.2)
mw_srcq:     dw mw_q_search, mw_q_tophits, mw_q_topscore, mw_q_featured
             dw mw_q_new, mw_q_random
mw_q_search: db 'search', 0
mw_q_tophits: db 'tophits', 0
mw_q_topscore: db 'topscore', 0
mw_q_featured: db 'featured', 0
mw_q_new:    db 'new', 0
mw_q_random: db 'random', 0
mw_q_genre:  db 'genre', 0
mw_q_midi:   db 'midi', 0
mw_q_mstyle: db 'midistyle', 0

