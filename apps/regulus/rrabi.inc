; =============================================================================
; os8088 - apps/regulus/rrabi.inc - REGULUS RUN's shared contract
;
; Assembled into the SPINE (regulus.asm) and into EVERY MODULE. Everything a
; module and the spine agree on is here and nowhere else; docs/REGULUS-SPEC.md
; is this file in words and is binding. Change one, change the other, and bump
; RR_ABI: until the game merges nothing old is kept (overall plan 10.1), so a
; bump means "rebuild everything", never "support both".
;
; THE FIVE RULES A MODULE LIVES BY (REGULUS-SPEC 3):
;   1. NO OSAPI. A module calls the kernel never; it asks the spine (RR_SVC).
;   2. A MODULE CALLS ONLY A MODULE RESIDENT WHENEVER IT RUNS (the owner,
;      2026-12-10); otherwise modules meet in the shared segments.
;   3. NOTHING THROUGH CS. No `cs:` override, read or write: under kern_mega's
;      protected mode a module's code and data are two selectors.
;   4. NO BANKED SEGMENT. A segment is read out of the context block at the
;      moment of use; the spine rewrites the block whenever one could change.
;   5. NO BOUNDARY IN A LOOP. A far call is ~280 cycles; 16 a frame at most.
; =============================================================================
%ifndef RRABI_INC
%define RRABI_INC

RR_ABI          equ 197         ; the spine refuses a module built with another
                                ; (2: the planar present - RRSV_PAGE, the COMPOSE
                                ; page header, white at colour 15; 3: kern_mega -
                                ; RRG_VSEG1 a segment where RRG_PSTEP was a step,
                                ; RRSV_SEGAT, the INFO record's cache words; 4:
                                ; the areas - RRSN_AREA, a planet's night vector
                                ; a direction, an object of no model a held place; 5:
                                ; the sound's clock - every period to SERVICE,
                                ; RRV_S_HUSH, RRSV_SNDPOLL, the sound-due word; 6:
                                ; the options - the record at RR_OPT_OFF,
                                ; RRSV_OPTSET, RRSF_ILACE, RRDR_ILACE; 7: the
                                ; pages without a wait - RRP_NOW, RRSV_LATCH,
                                ; RRM_R3DH, the Hercules card's hidden page; 8:
                                ; an option is APPLIED, not read - RRV_W1_OPTS,
                                ; RRV_S_OPTS, RRDN_ILACE, RRMB_OPT; 9:
                                ; combat extras - RRSC_FLASH, the marks, the
                                ; RRSX block, RRIN_FLARE; 10: Phase 2's spine -
                                ; slot M2, the cache directory over two rows,
                                ; the debug block's eighth slot, RRIN_NAV/JUMP/
                                ; ACT, the modes SYSTEM/JUMP/MAP/DOCK, RRSV_KEY
                                ; a cursor a mode slot, RRDF_RESUME; 11: the
                                ; cockpit's Wave 7 - RRM_VIDC (VID split by
                                ; adapter), RRV_V_OPTS (RRV_V_PANEL moves to
                                ; 9), the ART in TABLES (RRA_*); 12:
                                ; RR_SIMVER 8 - STATE's block grew W, the
                                ; enemy-present flag and the local object,
                                ; RRSNF_SYS, RRSIF_NOTGT, the local object as
                                ; object 1, .RRC format 2; 13: what
                                ; R3D draws for Phase 2 (Wave N3) - RRSF_NAVX
                                ; read, the markers, streaks and sub-window,
                                ; RRSOL_BIG with its growth RRSOL_GROW,
                                ; RRSB_PHASE drawn, RRD_MAXLRECT 255); 14:
                                ; RR_SIMVER 10 - the AREA THINGS in STATE's
                                ; block (FSIM_SIZE 360), the RRSA record in
                                ; SCENE after RRSX (REGULUS-SPEC 12.10); 15:
                                ; NAV's screens (Wave N6) - RRSI_CONS, RRSP_HOLD,
                                ; RRSP_STING, the ART's RRA_BLANKP and
                                ; RRA_LARGE, the TEXT part in MODELS, the cache's
                                ; row 1 40KB; 16: the DEBRIS FIELD drawn by the
                                ; renderer - RRSF_FIELD, the RRSC_FIELD records
                                ; after the marks (REGULUS-SPEC 12.10.7); 17:
                                ; slot M3 and NAV's SCREENS a module of their
                                ; own (RRM_SCR), the slot table re-tuned (V 20,
                                ; W2 44), the cache's rows 64 + 56, the debug
                                ; block's ninth slot, RRMF_KEYM3, the NAV LINK
                                ; record in SCENE (RRSL, REGULUS-SPEC 17.21);
                                ; 18:
                                ; the field as WRECKAGE - its plates, embers
                                ; and clustered table, RRSFD_HOT, a record 14;
                                ; 19: a Skirmish's S - SCR in slot M3 on
                                ; demand, FLIGHT's row calls its FRAME, the
                                ; link's RRSL_SSCAN (REGULUS-SPEC 17.21);
                                ; and RRSIF_LOCAL - with no enemy, the
                                ; instruments' contact is the local object
                                ; (13.3);
                                ; 20: the field TURNS with the view -
                                ; RRSFD_ROLL, R3D's table polar;
                                ; 21: NAV's tones - RRSV_SNDCUE, SND's
                                ; control block's RRSNC_CUE (its pad byte);
                                ; 22: RRSIF_FIELD - with no enemy and no
                                ; local object, a debris field is the
                                ; contact (13.5.1); NAV defers to it;
                                ; 23: the PROPS (Wave
                                ; N7) - MODELS 28KB with the PROPS part at
                                ; RRP_OFF, the part table's row RR_ROW_PROPS,
                                ; R3D's guest slot, model ids 16 up drawn
                                ; (REGULUS-SPEC 11.6); (24 unused);
                                ; 25: the RUN block's RRRN_* and
                                ; RRSNF_RUN (REGULUS-SPEC 18.17, Wave G4),
                                ; the debugger on Shift+F10, F10 reserved;
                                ; (26 unused); 27: the GALAXY MAP and
                                ; the gate's choosing form (Wave G5,
                                ; REGULUS-SPEC 18.19) - the link's RRSL_LANE,
                                ; RRSL_SIZE 12, slot M3 28KB; 28: the LANE
                                ; (18.20, Wave G6): RRMO_LANE, the choice
                                ; flown, RRSRF_LOST, EVT_SYSREC, M2 32 KB;
                                ; 29: the SAVE (Wave G7, REGULUS-SPEC 18.22) -
                                ; RRSV_RUN, the run record at RR_RUN_OFF
                                ; (RRRS_*, RRMS_*, RRRW_*), RRRQ_*, RRMT_*,
                                ; RRSNF_CONT; plain F10 queued; (30 another
                                ; wave's); 31: G7's follow-ups - slot M1
                                ; 32 KB, cache row 1 64 KB, RR_SPINE_MAX
                                ; 16 KB (REGULUS-SPEC 2), the run's
                                ; ship record (RRSH_*, REGULUS.RUN v2), the
                                ; link's RRSL_SAVE and RRSL_NHOLD (18.22);
                                ; (32, 33 other waves'); 34: THE LAYOUT
                                ; DERIVED (REGULUS-SPEC 2) - the slots' KB
                                ; out of this file into the spine's
                                ; generated rrlayout.inc, RR_SPINE_MAX gone,
                                ; STATE 10 KB and RRST_PRIV 2400h; 35:
                                ; RRSOL_PERSP - a model in true perspective,
                                ; the lanegate's ring flown through
                                ; (REGULUS-SPEC 11.3.3); 36: R3D RESIDENT -
                                ; its four builds RRMC_PIN, its EXIT putting
                                ; back every site it patches (r3_sites), INIT
                                ; converting the models once an image (7.4);
                                ; 37: RRO_FACET and RRSF_FACET - the nebula's
                                ; blobs with fewer sides, an option (5.3);
                                ; 38: SHIPS (Wave H2, REGULUS-SPEC 19): the
                                ; stat block 22 (44 bytes: plant, armour,
                                ; drive) and the block's proute (FSS_*, FS_*
                                ; generated), RRSN_PLAYER a CLASS (0..5),
                                ; the link's RRSL_ROUTE..RRSL_PICK (SIZE 20),
                                ; RRSX_ROUTE (RRSX_SIZE 20), RRST_DSTAT
                                ; 39: Wave H4's first half -
                                ; slot M4 and STN (RRM_STN, RRMC_KEEP until 87), the
                                ; mode rows HOLD and STATION, RRMF_KEYM4 and a
                                ; third place in the key queue, the debug
                                ; block's tenth slot (RRDB_* from SLOTID on
                                ; renumbered), the link's RRSL_HOLD and
                                ; RRSL_POD (RRSL_SIZE 20), H4's staging of the
                                ; RUN block v3 (RRST_RUN3, REGULUS-SPEC 19.14);
                                ; 40: THE SAVE SLOTS
                                ; (REGULUS-SPEC 19.6, 19.7, Wave H1) - the
                                ; RUN block v3 (RRRN_*, RRSH_* 32 bytes,
                                ; RRRN_DSTAT), REGULUS.SAV's nine slot
                                ; records (RRRS_* a record, RRMS_* its META,
                                ; RRSW_*), the save directory at RR_RUN_OFF
                                ; (RRSAV_*), RRRQ_SEL/DEL/NEW/ABANDON,
                                ; RRO_SLOT and RRO_DEBUG
                                ; 41: the cockpit build (RRSX_SIZE 22, MODELS 33KB,
                                ; RR_ARTB_OFF, rrckp in M4 at run entry);
                                ; 42: THE TITLE'S VIEW (REGULUS-SPEC 11.3.5,
                                ; 15.9) - RRSF_BDKEEP (a backdrop kept, not
                                ; drawn again) and RRSF_DUSTX with RRSC_DUSTX
                                ; (the dust's exclusion box)
                                ; 43: THE FLIGHT KIND AND THE PILOT
                                ; (REGULUS-SPEC 12.8.1, 13.5.2) - RRSX_TPILOT
                                ; (RRSX's spare byte 21: the target's pilot,
                                ; 0 none), RRST_FIGHTS counts SPAWNS and
                                ; RRST_SETUPS setups, RRLN_SETUPS, the spawn
                                ; record's pilot (FS_epilot, FSIM_* generated:
                                ; RR_SIMVER 24), RRPL_*
                                ; 44: a STATION's services - RRSL_SVC
                                ; (RRSL_SIZE 21) and RRSS_* (REGULUS-SPEC
                                ; 19.13)
                                ; 45: THE SHARED GAUGE (REGULUS-SPEC 13.3.1,
                                ; the weapons plan 12.5) - RRSX_GAUGE and
                                ; RRSX_GVAL (RRSX_SIZE 24: RRSA 594 -> 596),
                                ; RRGA_*; the composer's RRCK_POLL
                                ; (46-48 other waves'); 49: THE RENDERER
                                ; DELTAS AND THE RESIDENT TOOLS (REGULUS-SPEC
                                ; 7.4, 7.5) - RRMC_DELTA (a build read as a
                                ; listing-aligned delta against its slot's
                                ; first row, the base, decoded in slot M1),
                                ; the directory and part table reordered
                                ; (every slot's alternates first), NAV and SCR
                                ; RRMC_PIN, RR_NCROW 1, DBG only in a debug
                                ; package (make RRDEBUG=1)
                                ; (50-52 other waves')
                                ; 53: ARMS A0 (REGULUS-SPEC 12.7, 19.6;
                                ; REGULUS-WEAPONS-PLAN 9.4) - STATE re-laid:
                                ; RRST_SIMMAX 1024, RRST_NAV 768, RRNV_MAX
                                ; 256, everything from RRST_SCEN on moved,
                                ; RRST_PRIV and STATE's KB DERIVED; the weapon
                                ; record's split byte (RR_SIMVER 25, FSW_SIZE
                                ; 12, FSS_SIZE 48); the SHIP RECORD v4 (40
                                ; bytes: utilities, upgrades, reserves, fuel)
                                ; and the RUN block's ARMOURY, the saved part
                                ; 260; REGULUS.SAV v4 (built as 46,
                                ; renumbered at the merge onto 49)
                                ; 54: THE FUEL INSTRUMENTS (REGULUS-SPEC
                                ; 13.3.2, the weapons plan 12.2) - RRSX_JFUEL,
                                ; RRSX_JCAP, RRSX_SFUEL, RRSX_FUELF, RRFU_*
                                ; (RRSX_SIZE 36: RRSA 596 -> 608); RRSX_LNAME (the place's
                                ; name, out of the enemy's words); RRDF_VHOLD
                                ; (NEW RUN's first save under LOADING, 13.2.1)
                                ; (built as 50, renumbered at the merge onto 53)
                                ; (55-57 other waves')
                                ; 58: THE SHIP HULLS (built as 47, renumbered at
                                ; the merge onto 54) (REGULUS-SPEC 11.6.1,
                                ; 19.9): prop ids 30-37 in the PROPS part,
                                ; RRP_KB 15, RRP_OFF 17408 (the TEXT 7KB:
                                ; RR_TEXT_MAX, NVP_SAVE 7168) and
                                ; RR_MODELS_KB 37, RRP_SHIP0, the enemy
                                ; table's new rows (RR_SIMVER 26)
                                ; 59: THE TEXT TOPICS AND THE NEW RUN PAGES
                                ; (built as 55 and 56, merged onto 58):
                                ; 55: THE TEXT TOPICS
                                ; (REGULUS-SPEC 19.11, Wave H3) - RRI_TOPIC
                                ; and RRI_TREAD (RRI_SIZE 28), the mode
                                ; rows' topic byte (RRTP_*), four TOPIC parts
                                ; after the composers (RR_ROW_TOPIC);
                                ; 56: THE NEW RUN PAGES (REGULUS-SPEC 15.10,
                                ; Wave H5) - RRSV_TOPIC (RRSV_COUNT 26),
                                ; THE TOPIC STORE (RRI_TOK, RRI_TCOPY, RRI_TSSEG:
                                ; RRI_SIZE 32; the part table's last row)
                                ; 60: ARMS A1 (REGULUS-SPEC 12.7.9): the hit's
                                ; SPLIT applied (RR_SIMVER 27: FLT's damage)
                                ; (61 another wave's); 62: THE STATIONS
                                ; (REGULUS-SPEC 19.18) - the link's RRSL_STN
                                ; (the station's POI + 1) and RRSL_REFIT (the
                                ; ship record changed while docked), RRSL_SIZE
                                ; 23; RRSS_JFUEL, RRSS_OUTFIT, RRSS_MARKET
                                ; (built as 57, renumbered at the merge onto 59)
                                ; 65: ARMS A2 (built as 61; 63, 64 other waves') (REGULUS-SPEC 12.7.10): the
                                ; ARC and the BURST (RR_SIMVER 28), the guns'
                                ; tracer dots in FRAME's lines (no packet
                                ; field moved); (66 another wave's) 67: ARMS
                                ; A3 (REGULUS-SPEC 12.7.11): the block's
                                ; `pheat` (RR_SIMVER 30) - HEAT, DRAW, NOVA,
                                ; PAIR, EMP, TRUE; FLT's gauge weapon in
                                ; RRSX_GAUGE (DRW, HOT, HOT locked); the
                                ; racks' refill (EVT_RELOAD 11, FLT's link)
                                ; field moved)
                                ; (66-69 other waves'); 70: THE MODULE CACHE
                                ; GONE (REGULUS-SPEC 7.4) - STN resident in
                                ; slot M4 (RRMC_KEEP: a module that shares its
                                ; slot with the cockpit composer), RR_NCROW,
                                ; RRCD_* and RRMC_FRESH retired, the debug
                                ; block's RRDB_CDIR now RRDB_SRES (RRDB_CTOP
                                ; gone), RRI_CPARA and RRI_CLOAD always 0
                                ; racks' refill (EVT_RELOAD 11, FLT's link);
                                ; (68 another wave's) 69: A3u (12.7.12): the
                                ; block's `putil`, `utim` (RR_SIMVER 31), the
                                ; link's RRSL_UTIL (U, V; RRSL_SIZE 24), the
                                ; input's bit 15 RRIN_BURN (B: COURSER)
                                ; 72: THE DOCK (built as 66; REGULUS-SPEC
                                ; 12.7.13, 17.10, 19.18.6): the DERIVED SHIP
                                ; (rrderive.inc in FLT and STN, putil from the
                                ; record's utilities), the launch (RRSL_LAUNCH,
                                ; EVT_LAUNCH, EVT_REFIT 12: RR_SIMVER 32), the
                                ; dock opening STATION, the run's DOCK byte
                                ; (71 another wave's); 73: THE PODS (H6,
                                ; 19.10): RRMDL_POD (R3D's own, RRMDL_OWN 5),
                                ; the link's RRSL_PICK taken and RRSL_POD
                                ; made a pod by FLT, RRSL_PSTAT 2 (FLT's
                                ; re-derive), RR_SIMVER 33; (74 another
                                ; wave's) 75: THE BREACH APPLIED (H-S21,
                                ; 19.5): SCR loses a hold section at each
                                ; hull threshold, RRSL_PSTAT 2, the note
                                ; HULL BREACH (RR_SIMVER unchanged: no tick
                                ; rule moved)
                                ; 76: THE ARRIVAL'S PAGES (REGULUS-SPEC 19.13.1):
                                ; STATE's RRST_PGREQ (SCR's H), STN's pages
                                ; in the HOLD and STATION rows (RRSL_HOLD 3, 4)
                                ; (77 the fuel wave's) 78: NEW RUN THROUGH A
                                ; RETURN DOOR (REGULUS-SPEC 7.4, 18.22):
                                ; STATE's RRST_NPIL, SHL's INIT rebuilding the
                                ; first save owed from RRDF_VHOLD under
                                ; RRDF_RESUME
                                ; (77 F1's, 78 another wave's) 79: ARMS A4's
                                ; flight half (REGULUS-SPEC 13.3.4): RRSX_UTIL
                                ; (the utility LAMPS, RRUL_*) and RRSX_UNOTE
                                ; (a utility NOTE, RRUN_*), RRSX_SIZE 38 (RRSA
                                ; 608 -> 610); VIGIL's one line, THISTLE's
                                ; spray (FRAME's lines: no field moved)
                                ; (80 another wave's) 81: ARMS A5 (REGULUS-SPEC
                                ; 12.7.14, 19.9.2, 19.10.3): the block's eheat,
                                ; eutil, eutim, etier (RR_SIMVER 36); a kill
                                ; pod's tloot LOOT_KILL | the tier; SCR's
                                ; weapon drop (rrloadt's rl_kmodel, rl_kdrop)
                                ; 82: the cockpit while docked (REGULUS-SPEC
                                ; 19.18.9): RRV_V_HELD in the HOLD and STATION
                                ; rows, STN writing the player's RRSI / RRSX
                                ; cells from the ship record (st_hud)
                                ; 83: REFUEL's page and jump fuel's STOCK
                                ; (REGULUS-SPEC 19.18.10): RRRN_STNS (the
                                ; reserved hooks' first 24 bytes), a station
                                ; POI's byte 15 the lanes sold at the
                                ; arrival (NAV's stamp; RR_SIMVER 37); the
                                ; stations' run records RRRN_STNS (RRFS_*)
                                ; (84-86 other waves') 87: THE GROUPS
                                ; (REGULUS-SPEC 7.6): FLT, NAV, SCR and SHL,
                                ; SND, STN read as two GROUP parts, a read
                                ; each (RRMC_GRP; RRMC_KEEP retired), the
                                ; carve's slot rows reordered into the two
                                ; blocks, the cockpit composer in a home of
                                ; its own (STN never displaced, rr_ckstn gone)
                                ; 88: A WEAPON'S ROUNDS ARE ITS OWN
                                ; (REGULUS-SPEC 19.18.11): the ARMOURY entry
                                ; 5 bytes (dw rounds), the RUN block's saved
                                ; part 276, REGULUS.SAV v5 (RRRS_V); OUTFIT's
                                ; SELL and REMOVE; a bought weapon's first rack
                                ; (89, 90 other waves') 91: A GROUP IS ANY
                                ; SIZE (REGULUS-SPEC 7.6.6): the group part
                                ; 'RG', 2 - a dword length, a stream's offset
                                ; 24 bits (RRGE_SOFFH) - its row OP_BIG, read
                                ; in as many READ_ATs as it needs
                                ; 92 (built as 85, then 90): CONVERSATIONS
                                ; (REGULUS-SPEC 20): STATE's talk block
                                ; RRST_TALK, RRST_PGREQ 2 a talk, the RUN
                                ; block's talk flags RRRN_TFLAGS, the STORY
                                ; topic's NODE entries; the link's RRSL_TALK
                                ; and EVT_TALK (RR_SIMVER 38)
                                ; 93 (built as 89, then 92): NEW RUN'S PAGES (REGULUS-SPEC 15.10;
                                ; built as 89 on its branch): RRRQ_META,
                                ; REGULUS.SAV v6 (store, perk slots,
                                ; run_perks), RRST_NPICK, SHPF_FULL pages
                                ; (94 another wave's) 95: EARNING CREDITS
                                ; (REGULUS-SPEC 12.10.9, 19.10.4, 19.18.12):
                                ; SALVAGE - the link's RRSL_SALV, EVT_SALVAGE
                                ; (RR_SIMVER 39); a POD on the scanner
                                ; (RRSIF_POD); the RECYCLING YARD
                                ; 96: THE STATION'S DETAIL PANEL (REGULUS-SPEC
                                ; 19.18.13): the ART's RRA_ICONS, the items'
                                ; 16 x 16 icons (rricons.py) in TABLES
                                ; 97 (built as 96): SALVAGE BY KEY, WRECKS AND BELTS
                                ; (REGULUS-SPEC 12.10.10): R works a field,
                                ; a wreck (SCRAP) or a belt (ROCK, item 9:
                                ; the parts' items one on); RRSL_SALV 80h |
                                ; 1 (a pod) the local object worked
                                ; (RR_SIMVER 40: TK_WORK); RRFS_WORKED
                                ; 98 (built as 96, then 97): THE FACTIONS (REGULUS-SPEC 21): a talk's
                                ; TOPIC is its speaker's (none STORY, a station
                                ; HAILS, a pilot PARLEY - STN's st_ttop), the
                                ; stations' hails and the parleys by faction
                                ; (rrtopic.inc's RRTK_FTABLES), eighteen pilots
                                ; (RR_SIMVER 41)
                                ; 99 (built as 96): THE FACTION HULLS AND LIVERIES
                                ; (REGULUS-SPEC 11.6.2, 11.6.3, 19.9.3):
                                ; prop ids 38-48, RRP_NSHIP 19, RRP_KB 23
                                ; and RR_MODELS_KB 45, the PROPS part's
                                ; LIVERY trailer, RRSOL_LIV (an object's
                                ; livery in RRSO_LEVEL bits 2-5), VID's and
                                ; SHL's names; RR_SIMVER 42 (the enemy
                                ; table, the ladders, FS_elivery)
                                ; 100 (built as 96): TEMPLATE BACKDROPS (REGULUS-SPEC 11.7):
                                ; RRBD_* 4..14, RRSB_VARIANT; RRO_FACET is
                                ; FAST BACKDROPS; a POI's byte 15 its FORM and
                                ; variant (17.1.2), the decoration (17.1.3)
                                ; 101 (built as 99): THE PILOT STORE (REGULUS-
                                ; SPEC 21.8): every
                                ; pilot's portrait in TABLES past RRF_OFF (the
                                ; data group's 'F' member, this machine's
                                ; adapter's), RRA_DIR retired; the VOICES
                                ; (RRA_VOICE): a comm candidate names a cell of
                                ; its speaker's pilot's voice; the pick by the
                                ; seed's bit 5 (RR_SIMVER 43), the parley for every
                                ; faction's fighter and raider rows
                                ; 102: THE SHIPS' SCANS OUT OF THE STORE
                                ; (REGULUS-SPEC 19.11.3): RRSV_TENTRY (26,
                                ; RRSV_COUNT 27), SHIPS' kind SCAN, the TEXT
                                ; part without TK_SHIP, a ship's FACTION live
                                ; 103: A TALK'S REQUIREMENT (REGULUS-SPEC
                                ; 20.13): the ops HAS, TAKE, GIVE (06h, 29h,
                                ; 2Ah: a RESOURCE byte and an amount), the
                                ; grey's reason made (rrtk_why 0FFh)
                                ; 104: THE FACTION AREAS (REGULUS-SPEC 21.5,
                                ; 21.10, 21.11; GENVER 6, GALVER 3): RRST_SYS
                                ; head byte 15 the jump fuel odds (STN reads
                                ; it), a POI's byte 10 its area's faction, the
                                ; RUN block's node record tier | sec2 << 4,
                                ; primary | sec1 << 3 | froll << 6
                                ; 105: THINGS AS TALK RESOURCES (20.13.1):
                                ; parts, weapons, utilities granted as a
                                ; purchase lands, ROOM (07h, was IFROOM: a
                                ; resource and an amount), LEFT BEHIND said
                                ; 106 (built as 103): THE SAVE'S PLACE AND THE SYSTEM'S PODS
                                ; (REGULUS-SPEC 18.22.1, 19.10.5, 19.18.10):
                                ; no save at NEW RUN (RRRNF_SAVE, RRRNF_FRESH;
                                ; RRDF_VHOLD retired), the launch's writes the
                                ; slot; RRRN_PLACE (CONTINUE resumes there);
                                ; RRRN_PODS and RRSL_PODB (EVT_PODBACK,
                                ; RR_SIMVER 45); 36 stations' records; the
                                ; block 1,962, REGULUS.SAV v7 (RRRS_V)
                                ; 107 (built as 103): WHAT A BREACH LOST (REGULUS-SPEC 19.5.2,
                                ; Q65): the link's RRSL_LOSS (RRSL_SIZE 50),
                                ; NAV's note NVRF_LOST after HULL BREACH
                                ; 108 (built as 104): SLOT X2 RETIRED (REGULUS-SPEC 2, Q69):
                                ; REC was never built - RR_NSLOT 9, M2 M3 M4
                                ; slots 6 7 8 (names kept), RRDB_SLOTID 46
                                ; (55..57 spare), RRM_REC, RRV_X2_TAP and
                                ; RRDF_REC gone; the launch claim 1KB less
                                ; 109 (built as 106): INSTALLS AND SHIP UPGRADES (20.13.1,
                                ; 20.13.2): `give/room THING n fit` (the
                                ; amount's 8000h), a take the BARE first,
                                ; CANUP (0Bh) and UPGRADE (36h), SHIP FULL
                                ; 110: THE FACTS OF THE SYSTEMS SEEN (21.14):
                                ; RRRN_FACTS 48 bytes in the saved part, every
                                ; RRRN_* after it 48 up, RRRS_V 8
                                ; 111: THE KEYMAP (REGULUS-SPEC 19.12.2, Q160-Q169):
                                ; RRSV_PAUSE (27, RRSV_COUNT 28) and RRDF_PAUSE
                                ; (80h): a paused frame runs no tick and no
                                ; sound service; SHL's TICK verb is the
                                ; screens' F keys outside DEMO (the screen
                                ; rows' M1.TICK); rrkeys.inc's scancodes
                                ; (110 left to the branch's other wave)
                                ; 113: INTEL (REGULUS-SPEC 21.15): the slot
                                ; record 1,024 bytes (RRRS_V 10; the SITES
                                ; contract's growth, 22.4, built here first),
                                ; RRRN_SITES' 80 reserved, RRRN_INTEL 32 and
                                ; RRRN_MKEY 64 in the saved part (every
                                ; RRRN_* after them 176 up), RRSL_INTEL
                                ; (RRSL_SIZE 53; 50-51 the sites' RRSL_SITE)
                                ; 114: THE SITES (REGULUS-SPEC 22) built: the
                                ; table at RRRN_SITES in use (RRRS_V 11), the
                                ; link's RRSL_SITE (RRSIQ_SHOW), the lane's
                                ; RRLN_SANCH and RRLN_SHERE, POI bytes 9 and 11
                                ; 115: INTEL x SITES (REGULUS-SPEC 22.14): the
                                ; RUN block's RRRN_SDIG (the sites' DIGEST, 64,
                                ; unsaved; RRRN_SIZE 2250), RRSIQ_SHOW shows
                                ; EVERY known site of HERE's not in the record
                                ; (the id byte reserved), RRIN_BEACON
                                ; 116: CIVIL SHIPS and SPENT AT THE TAKE
                                ; (REGULUS-SPEC 22.15, 22.16): FS_edisp
                                ; (FSIM_SIZE 387), FSF_CIVIL, FSF_PROV, the
                                ; RUN block's RRRN_CIVF (278, the hooks 279
                                ; up, 5), NVF_CONTACT COMBAT only, CONTACT's
                                ; POI a pod, talk flag 15 TF_TAKEN
                                ; 117: STN SPLIT (REGULUS-SPEC 19.13.2): TLK,
                                ; the pages and the talks, a module of its own
                                ; (RRM_TLK 19) in a slot of its own (RRS_M5 9,
                                ; RR_NSLOT 10: the debug block's RRDB_SLOTID
                                ; 46 -> 48, to 57, the spare), read with a
                                ; GROUP of its own (7.6.7); the link's RRSL_PG,
                                ; RRSL_PGSVC, RRSL_PGSEG, RRSL_PGB (RRSL_SIZE 60)
                                ; 118: RRSV_FLUSH (28, RRSV_COUNT 29): a kept
                                ; write wanted now - the return door (15.4.1:
                                ; SHL's black box shares NEW RUN's bss)
                                ; 119: THE PACKED STORE (19.11.5) - a topic's
                                ; 'RRZ' record in the store, unpacked into the
                                ; window; RRSV_TENTRY refuses a packed topic;
                                ; RRI_TOK a host's mirror of ids 1-8
                                ; 120: MODELS sized to what it holds (11.6.4)
                                ; - RRP_OFF 14848, RRP_ROOM (RRP_KB gone),
                                ; RR_ARTB_SIZE (RR_ARTB_KB gone), MODELS 41KB
                                ; 121: slot X1's carve row a DEBUG package's
                                ; alone (2.1.2): a release's X1 words are V's
                                ; 122: RRSV_UNLZB (29, RRSV_COUNT 30) - a
                                ; module's own data kept packed (19.11.6):
                                ; SHL's attract demo
                                ; 123: RRSV_RUNRAM (30, RRSV_COUNT 31) - THE
                                ; RUN'S RAM (13.2.2): the composer's home lent
                                ; to an in-run module once the run's cockpit
                                ; is composed; RRCK_LENT, RRCK_LHEAD
                                ; 124: THE STATION CORE a module of its own
                                ; (REGULUS-SPEC 19.13.3): STC (RRM_STC 20) in
                                ; slot M6 (RRS_M6 10, RR_NSLOT 11), far-called
                                ; by STN and TLK through RRC_STC (the context
                                ; block 52 bytes); the debug block's
                                ; RRDB_SLOTID 48 -> 50, RRDB_FSXM, RRDB_CROSS,
                                ; RRDB_NTICK 58-60 -> 78-80 (the spare)
                                ; 125: THE ADAPTER'S BLOCK (REGULUS-SPEC
                                ; 2.4): V, W2, COMPOSE, TABLES and the
                                ; composer's home one carve row cut at the
                                ; door; RRSV_RUNRAM's CX this machine's
                                ; home, AL=0 after a re-cut (13.2.2)
                                ; 126: the station core's own small
                                ; tables (the hull's patterns, the grade
                                ; squares, the lamps) out of THE FRONT into
                                ; STC, read cs: (19.13.3): the front 26
                                ; bytes shorter in all three
                                ; 127: PANNIER's two hold cells (19.4.1):
                                ; the class record's STNC_PMASK, STC's
                                ; st_pnmask entry, the fence's masks a
                                ; PANNIER's cells too, SCR's rl_cpmask
                                ; 128: OUT OF SUBSPACE FUEL (F2, REGULUS-SPEC
                                ; 17.8.2): the NAV block 132 bytes (fstate,
                                ; ftime), RRSL_TANKER (the link's RRSL_STN
                                ; 0FFh: STN on THE TANKER), the slot state
                                ; RRS_ADRIFT 7 and the run's RRRNF_ADRIFT 64
                                ; 129: ONE FILE A SLOT (REGULUS-SPEC 19.7.4):
                                ; REGULUSn.SAV, ONE record in the spine - the
                                ; directory's RRSAV_CUR, RRSW_FILE, RRRQ_LOAD,
                                ; RRSAV_IMG the one record; RRRS_V 12
                                ; 130: WHERE YOU HAVE BEEN PER SYSTEM (REGULUS-
                                ; SPEC 17.12.1.4): RRRN_VMAP, a dw a node, the
                                ; saved part 586 -> 650 and RRRN_NODES on up
                                ; 64; RRRN_VNODE/RRRN_VIS back to the hooks;
                                ; RRRS_V 13
                                ; 131: A FUEL POD (REGULUS-SPEC 19.10.7): a
                                ; pod's tloot LOOT_FUEL 40h, tseed its units,
                                ; taken by FLT into NAV's sub tank; NAV's note
                                ; RF_TFULL 30 (SUB TANK FULL)
                                ; 132: THE GAS CLOUD A TALK (17.8.2): the talk
                                ; op FILLSUB 39h, RRTE_FILL 4 (EVT_TALK 3),
                                ; NAV's fstate FE_GAS 6
                                ; 133: THE RESULT SCENES (REGULUS-SPEC
                                ; 18.22.2): RRBD_GATE 15, a template kind
                                ; (RRBD_TPLMAX 15); RESULT's mode row draws
                                ; 134: THE ENCOUNTER PACK (REGULUS-SPEC
                                ; 23.14, Wave E3): RRSV_ENCRD 31 (RRSV_COUNT
                                ; 32), RRSV_TOPIC's RRK_ENC, RRSV_RUNRAM's BX the
                                ; least machine's run's RAM, RRTS_ENC (a
                                ; speaker's bit 7: the talk is a chunk's),
                                ; RRNV_ECHK - the block 31KB longer (23.14.1)
                                ; 135: THE EVERYTHING PART AND THE KITS
                                ; (REGULUS-SPEC 7.6): the groups, the
                                ; alternates' parts and the composers' parts
                                ; gone - THE IMAGE one stream of the module
                                ; block, the bases and the data its section
                                ; A, a machine's deltas, pilot store and
                                ; composer its KIT; SCR no delta; RRMC_GRP a
                                ; module of THE IMAGE
                                ; 136: THE BASE (REGULUS-SPEC 23.15, Wave
                                ; E5): THE RUN'S RAM's head word RRE_HBASE
                                ; the base's place (RRE_BASE bytes, the
                                ; spine's read unpacks the first set's chunk
                                ; there); RRK_ENC's open stages it in front
                                ; 137: THE CGA STORE DERIVED (REGULUS-SPEC
                                ; 21.8.2) - an OPTION, make RRCGAD=1, off as
                                ; shipped (one number both arms: one package,
                                ; one make): under it no CGA pilot store is
                                ; shipped - CGA's kit reads mode 0Dh's
                                ; (RRF_ADP 2) and VIDC's INIT makes the
                                ; CGA's (1) out of it in place
                                ; 138: MISSIONS (REGULUS-SPEC 24): RRRN_MSN
                                ; 80 bytes at 650 (the log, standing), the
                                ; saved part 650 -> 730 and RRRN_NODES on up
                                ; 80; RRRS_V 14; the link's RRSL_MSN and
                                ; RRSL_MOFF (RRSL_SIZE 70); NE_MSN, NE_KILLS
                                ; 139: ENCOUNTER VALUES AND OPS (REGULUS-SPEC
                                ; 23.16): a record's V0 / V1 SCALED at the fire
                                ; by the place's tier, a REWARD (ER_SPAWN bits
                                ; 5-6) nudged by standing; TLK's IFFUEL,
                                ; TAKEFUEL, GIVEFUEL built (SUBSPACE fuel) and a
                                ; resource's amount $0 / $1 resolved; THE
                                ; HELD PLACE (23.4.3, 23.16.5): NE 38 bytes
                                ; (NE_HDIR, NE_HOLD)
                                ; 140: MISSIONS PLAYED (REGULUS-SPEC 24.6,
                                ; 24.11, Wave M2): NE 40 bytes (NE_MPEND,
                                ; NE_MPI); TLK's CANMSN, IFREP, MISSION,
                                ; MSTEP, BRANCH, REP and the MCARGO / JFUEL
                                ; resources built; the link's RRSL_MSN the
                                ; talk's log slot + 1
                                ; 141: FIVE GOODS MORE (REGULUS-SPEC
                                ; 19.18.16): items 48-52 in THE FRONT's item
                                ; table (STN_NITEM 53), ITF_GOODS the trade
                                ; goods' flag (STN_IGOODS gone,
                                ; st_tisg folded into st_tcargo), a market's
                                ; ten goods (st_stk 14), the record's tables
                                ; the station core's (STN_CTABLES, cs:)
                                ; 142: THE BOARD (REGULUS-SPEC 24.9, Wave
                                ; M4): TLK's HAILS talk BOARD, tokens
                                ; {B1}-{B3}, IFBOARD 11h, BOARD 3Ah; STN's
                                ; MISSIONS item opens it; a DOCK step's talk
                                ; before the station menu (24.6)
                                ; 143: STANDING (REGULUS-SPEC 24.10, Wave
                                ; M4R): the core's st_srec prices by the
                                ; station faction's standing; STN's st_mbar
                                ; opens HAILS' BARRED in place of the menu
                                ; at MS_REPBAR, {0} the fine; TLK's UNBAR 3Bh
                                ; 144: THE ROLL (REGULUS-SPEC 20.14, talk
                                ; rolls R1): TLK's ROLL 3Ch (operand kind L,
                                ; rrtk_olen 0FFh), FITTED 12h, IFCLASS 13h,
                                ; IFTIER 14h, IFKILLS 15h; BRANCH 34h retired
                                ; 145: NAV'S EXPORTS (REGULUS-SPEC 17.21.1,
                                ; the shared-RAM plan's N1): RRC_LNAV (the
                                ; context block 52 -> 58, STC_F0 80 -> 86),
                                ; NAV's verb 6 its jump table, SCR seven
                                ; verbs and far thunks for NAV's arithmetic
                                ; 146: THE STATION ONE MODULE (REGULUS-SPEC
                                ; 19.13.4): TLK back in STN (RRM_TLK 19
                                ; retired, slot M5 gone, the link's
                                ; RRSL_PG..RRSL_PGB 53-59 spare), then STC
                                ; folded in as source (RRM_STC 20 retired,
                                ; slot M6 gone, RRC_STC gone: the context
                                ; block 58 -> 54 bytes) - RR_NSLOT 9, the debug
                                ; block's RRDB_SLOTID 50 -> 46
                                ; 147: THE DERIVATION FAR-CALLED (REGULUS-SPEC
                                ; 12.7.13.1, the shared-RAM plan's F1):
                                ; RRC_LSTN (the context block 54 -> 60),
                                ; STN's verb 6 its exports' jump table, FLT
                                ; without rrderive.inc, rrdtab.inc and
                                ; rrw_rec - it far-calls STN's rd_derive;
                                ; then THE PRESETS ONCE (3.2, the plan's H2):
                                ; RRC_LFLT (60 -> 62), RRFLT_PRESETS, SHL
                                ; without fs_pship0-7/fs_eship0-21
                                ; 148: THE TALKS' NEGATIVE OUTCOMES (REGULUS-
                                ; SPEC 20.15, talk rolls R2-R3): TLK's HURT
                                ; 3Dh, DRAIN 3Eh, LOSE 3Fh, REP's SPK (0FFh),
                                ; the resource SFUEL (0FCh); the link's
                                ; RRSL_HURT (53-54) and FLT's EVT_HURT
                                ; (RR_SIMVER 55)
                                ; 149: THE TALKS' LASTING COSTS (REGULUS-SPEC
                                ; 20.16, talk rolls R4): RRRN_TALKX 4 bytes
                                ; at 730 (the saved part 734, RRRN_NODES on
                                ; up 4; RRRS_V 15) - the TRACKER, the JAMMED
                                ; slots, the DEBT; TLK's TRACK 40h, JAM 41h,
                                ; DEBT 42h, PINCH 43h, UNRACK 44h; NAV's odds
                                ; byte's bit 7 the tracker (RR_SIMVER 56)
                                ; 150: MISSION SITES (REGULUS-SPEC 24.4.5):
                                ; site kind 12 SK_MSN (rrsitet's SI_MSN), a
                                ; run-time record a SITE step makes and its
                                ; step's end releases; ML_STATE's SITE with
                                ; RESOLVED: ML_TPOI that record; the map's
                                ; filled diamond and `!`
                                ; 152: NAV's export row 9, nvx_mend (17.21.1):
                                ; SCR's log page ABANDONs through NAV's ms_end
                                ; and assembles no ms_end, ms_sfree of its own
                                ; (rrmsnc.inc's MS_NOEND, 3.1); NVX_N 10
                                ; 153: NEGATIVE STANDING (REGULUS-SPEC
                                ; 23.16.2.1): NE_HOST at NE + 37; a HOLD
                                ; fire of a faction at -5..-7 hostile by
                                ; the dice, at <= REP_BAR always; a reward
                                ; shrinks with a negative standing (23.16.2)
                                ; 154: THE MEETINGS (REGULUS-SPEC 23.18):
                                ; STN's `unlock` (35h) sets RRRN_PMEET (279),
                                ; RRRN_PKNOWN (280) the cards known at NEW
                                ; RUN (STATE's RRST_NMET 1041), the hooks
                                ; 281 up, 3; a MEETING set's flags bits 5-7
                                ; its card, ENC_MEETS a galaxy, PICKED after CORE;
                                ; ER_SPAWN bit 7 ERS_PILOT the card's pilot
                                ; 155: THE PILOTS FINISHED (REGULUS-SPEC 25):
                                ; player pilots 13 + card; RRRN_PKNOWN the
                                ; cards ROTATED (bits 6,7,0); the END MISSION
                                ; in log slot 6 (RRE_PEND0 + card, RRE_PENDH),
                                ; RRMG_EGIVEN; MF_FIXED (MS_MODEL a REGULUS
                                ; POI); the win wants slot 6 done
                                ; 156: THE END IS THE SPHERE (REGULUS-SPEC
                                ; 25.8): RG_REGFIN 0 (REGULUS, not
                                ; KEYSTONE); an END MISSION's fight must be
                                ; WON - NAV's ne_mgone places a slot-6 KILL
                                ; step not won again (ms_put's FIXED arm is
                                ; NAV's too)
                                ; 157: CONTENT GROUPS (REGULUS-SPEC 23.19):
                                ; ARRIVALS (set 1, was CORE) and MISSIONS
                                ; A/B/C rolled, not SF_CORE; the pilot sets
                                ; the directory's rows 1-6, so RRE_PENDH 0;
                                ; MAX_LOAD 64, the directory 128 rows (the
                                ; roll's scratch ES_ORD before ES_CAND); the
                                ; read list in two passes, the base and the
                                ; mission sets first (a header's pool index
                                ; < 128, STN's board: 23.19.5)
                                ; 158: MIXED GROUPS (REGULUS-SPEC 23.19.9):
                                ; HAILS and MISSIONS A/B/C gone - a faction's
                                ; missions and encounters one group; the read
                                ; list the roll's order and THE POOL in two
                                ; passes over it, every MISSION record (a
                                ; header, a step) first; the board's bound
                                ; off the pack (ENC_BOARDB <= ST_BELN)
                                ; 159: THE CONTENT VERSION (REGULUS-SPEC
                                ; 23.19.10): RRRN_PKEY, the pack's key in
                                ; the log's spare word; NAV's ne_pool fences
                                ; a log written against another pack
                                ; 160: INTERDICTION (REGULUS-SPEC 17.8.3,
                                ; RR_SIMVER 57): FLT's flags bit FSF_CLOSE
                                ; (20h, NAV sets it, a spawn and a despawn
                                ; clear it); the NAV block's odds byte bit 6
                                ; NV_OSLIP (the PILGRIM), its fraction 3Fh
                                ; 161: A CIVIL SHIP'S KILL (REGULUS-SPEC
                                ; 22.15.8, RR_SIMVER 58): a kill pod's tloot
                                ; bit 3 LOOT_CIVIL (FLT writes it, SCR's
                                ; nv_kcargo reads rl_kitem's second row);
                                ; NAV's si_tick moves RRRN_STAND and says
                                ; it in RRSL_LOSS
                                ; 162: THE WREN'S PANNIER (REGULUS-SPEC
                                ; 19.4.1): its two cells (3, 11) in STC's
                                ; st_pnmask, SCR's rl_cpmask and the
                                ; fence's mask; its hold grid 4 x 2
                                ; 163: THE SKIRMISH IN A SYSTEM (REGULUS-SPEC
                                ; 18.26.5, RR_SIMVER 60): the scenario's
                                ; RRSNF_SKIRM (80h; SHL sets it, NAV places
                                ; the player, FLT spawns RRSN_ENEMY) and
                                ; FLT's flags bit FSF_SKIRM (40h)
                                ; 164: THE SWEEP MARK (REGULUS-SPEC
                                ; 20.13.1, 24.7): a `room`'s amount word
                                ; 4000h (RRTK_VSWP, the packer's, a literal's
                                ; alone) - the choice ends the talk's
                                ; mission, its I_MSN<slot> crates counted
                                ; free cells (STN's st_troom)
                                ; 165: JUMP FUEL IN UNITS (REGULUS-SPEC 27,
                                ; RR_SIMVER 61): RRSH_JFUEL, the NAV block's
                                ; tanks and RRSX_JFUEL / RRSX_JCAP in UNITS,
                                ; the stations' records' nibble units sold,
                                ; the galaxy cache's byte 2 fuel flags
                                ; (GALVER 4), the record's byte 15 (GENVER 10)
                                ; and head byte 2 (STRANDING's facts),
                                ; REGULUS.SAV v16
                                ; 166: COMBAT BY TIER (REGULUS-SPEC 26.2-26.4,
                                ; RR_SIMVER 62): STATE's sim block grows
                                ; FS_epress, FS_ecommit, FS_ppark (FSIM_SIZE
                                ; 387 -> 390, rrsim.inc, which SHL assembles
                                ; too); FLT's fs_ait, the AI tier table
                                ; 167: TRADE ON THE GUEST (REGULUS-SPEC 28,
                                ; wave C1): items 53-55 and ITF_CONTRA's ban
                                ; byte, RRUF_FENCE, RRIN_BACK (RRIN_ROOM to
                                ; 20h), the trade records and the stations'
                                ; kinds (RRRN_TRADE, RRRN_MKIND, REGULUS.SAV
                                ; v17), the link to SCR (RRC_LSCR)
                                ; 168: SKIMMING A GAS GIANT (REGULUS-SPEC
                                ; 27.12, 27.13): RRSL_SALV's SALV_LOCAL |
                                ; WORK_SKIM | units (FLT's tick: the sub
                                ; tank), a giant's run record's low nibble
                                ; its passes, NAV's export nv_pskim (row 11)
                                ; 169: CONTRABAND AND THE SURFACE MARKETS ON
                                ; THE GUEST (REGULUS-SPEC 28.11, 28.12, wave
                                ; C1): the six talk ops (16h-19h, 45h, 46h),
                                ; speaker kinds 3 and 4 (RRTS_BACK, RRTS_SETL)
                                ; and the SIDE topic, RRSL_SREQ (RRSQ_SCAN,
                                ; RRSQ_LAND), RRFS_LOW, SCR's engine row 3
                                ; (tr_xcon) and the surface market (a POI |
                                ; 80h)
                                ; 170: A RELEASED MISSION SITE HELD (24.4.5):
                                ; ms_sfree leaves a run-time site record
                                ; SK_MSN | SPENT << 6 while HERE's record has
                                ; its POI, si_enter frees it; a MISSION
                                ; SITE's POI named by its model (si_mmdl)
                                ; 171: SETUP's ENEMY TIER (REGULUS-SPEC 26.11):
                                ; RRSN_AREA's bits 5-7 carry the tier of a
                                ; SKIRMISH's enemy (SHL's T on the ENEMY row);
                                ; FLT's fl_setup puts it in the spawn record's
                                ; byte 3 and reads the area as bits 0-4
                                ; 172: THE SIZE PASS (docs/plans/completed/REGULUS-SIZE-
                                ; PASS.md): one carve row cut at paragraphs
                                ; (REGULUS-SPEC 2.5), MODELS/TEXT/PROPS laid
                                ; tighter and the PROPS and topics kept LZB
                                ; packed (11.6.5, 19.11.5.1-2), COMPOSE the
                                ; list and frame alone and the 'L' canvas in
                                ; its home (8.2.1), NAV's state and peer rows
                                ; for SCR, STN and SHL (17.21.2-3), SCR's row
                                ; 4, RRP_GUEST 720
                                ; 173: THE FOUR RETIRED NOTES (REGULUS-SPEC
                                ; 17.6.1): RF/RRCUE 6 is FUEL SKIMMED (a skim
                                ; pass, its own tone SFX_SKIM) where it was NO
                                ; CREDITS YET; 8, 9 and 14 are free - G, I, H
                                ; and R out of a run, and the panel's unbuilt
                                ; PAY, say nothing
                                ; 174: C1 FINISHED, C2 BEGUN (REGULUS-SPEC 28.16):
                                ; SCR's INTEL priced BY ROLE through the
                                ; engine (tr_key, tr_kprices: a keyed node's
                                ; economy from RRRN_MKEY and RRRN_MKIND), the
                                ; galaxy scan's LAW word (nv_gsv's twelfth),
                                ; STN's hidden-cell frame and words, B's hint,
                                ; the encounters ENCPATM, ENCPATO, ENCSMUG
                                ; 175: A LANE'S COST A DRAW (REGULUS-SPEC
                                ; 27.3.1, GALVER 5): the RUN block's
                                ; RRRN_LCOST (32, unsaved: a byte a node, its
                                ; lane slots' costs), so RRRN_SIZE and
                                ; RRST_PRIV move; the NAV block's NVB_LCOST;
                                ; EVT_LANE's node byte bits 5-6 the cost
                                ; 176: THE PILGRIM'S PANNIER (19.4.1): its
                                ; PANNIER_PMASK 00200020h (cells 5, 21 - outside
                                ; the hull, the owner's), STNC_PMASK and
                                ; rl_cpmask with it, the fence one wider
                                ; 177: THE BOARD TAKEN (24.9.1): RRRN_BTAKE
                                ; (run_hooks' first two bytes) - one board
                                ; mission a system a visit (STN's st_tmsn
                                ; writes it, st_bget reads it)
                                ; 178: THE ALARM NOTE (15.5.1): RRSI_NALARM,
                                ; SHL's note serials 41h..7Fh for its save
                                ; failures - VID's message slot draws them
                                ; red (reversed on Hercules)
                                ; 179: THE ROLES BY DISTANCE (REGULUS-SPEC
                                ; 28.17): RRRN_MNEAR (32, saved: the keyed
                                ; stations beside a settlement), everything
                                ; after it 32 up; REGULUS.SAV v18; the sixth
                                ; role R_N, NEEDED, in the engine's records
                                ; 180: A BOARD ROLLED ONCE (24.9.1, the
                                ; owner's correction 2026-12-12): RRRN_BTAKE
                                ; gone (run_hooks 3 again); RRRN_BMASK (18,
                                ; saved: each station run record's TAKEN
                                ; ROWS, a nibble) - the saved part 880,
                                ; RRRN_NODES on up 18, RRRS_V 19; NAV's
                                ; sr_make rotates the nibbles with the records
                                ; 181: EACH PRODUCER ITS OWN GOOD (REGULUS-
                                ; SPEC 28.18): RRRN_MPLAN (32, saved: the
                                ; settled planets' goods) after RRRN_BMASK,
                                ; everything after it 32 up; RRRN_MNEAR's
                                ; bits 3-5 (a WORLD); REGULUS.SAV v20
                                ; 182: THE POOL UNDER LOADING (23.19.13):
                                ; NAV's peer row +26 (ne_pool, a module
                                ; row) the spine's rr_video calls with the
                                ; cockpit composed; the read COALESCED in
                                ; file order (rr_encrd); a docked start's
                                ; view emptied (nv_dkhide)
                                ; 183: THE REAL PERKS AND UPGRADES (REGULUS-
                                ; SPEC 15.10.2-15.10.5): run_perks the PERK
                                ; FLAGS word, META's upgrade flags and the
                                ; tank level (RRPB_*/RRPM_*, RRPU_*);
                                ; RRST_NPICK three 4-bit picks; RR_JTANK
                                ; fenced at RRSHP_JRUNMAX; FSF_JINK; the
                                ; class tanks down (GALVER 6); RRRS_V 21
                                ; 184: THE STATION'S NEWS (21.15.7): the talk
                                ; op IFNEWS (1Ah, a failing one HIDES its
                                ; choice: st_tdraw), the reserved talk flag
                                ; TF_NEWS (RRTK_TFNEWS, SCR's nv_news at a
                                ; first hail); ANY NEWS? moved off the
                                ; RE-HAIL to the first hail's CLEARED
                                ; 185: THE LINE LISTS LEFT OUT (19.11.7): a
                                ; topic or a chunk stored without its line
                                ; lists (RRKH_LISTS), made again at the open
                                ; (rr_kfix, rr_kwrap); a chunk cut by its
                                ; stored bytes; the base covered as stored
                                ; 186: THE CROWNS BALANCE PASS 1 (REGULUS-
                                ; SPEC 18.22, 15.10.3-15.10.7): RRMT_* 50 30
                                ; 8 500 (sh_award's systems term a byte's
                                ; multiply), the catalogue's prices
                                ; 187: THE WAY BACK (24.4.1.4): a backward
                                ; offer's pay x MS_BACKM 3 (ms_offer's mul);
                                ; a DONE deeper than its giver's node refunds
                                ; MS_BACKJF units of jump fuel (st_tmstep)
                                ; 188: ONE MESH A MODEL (11.6.6, 2026-12-13):
                                ; the levels of detail gone - a blob 'RM', 2,
                                ; radius, its mesh (rrmodel BLOB_VER); RRSO_LEVEL's
                                ; level bits 0 (R3D reads none); r3_hfp a row a
                                ; model; RRP_ROOM 14464 -> 9632, RRP_GUEST 720 -> 352
                                ; 189: THE SPLIT (REGULUS-SPEC 23.20, 2026-12-14):
                                ; THE RUN'S RAM two segments - the home
                                ; (RRE_ESEG) and THE MISSION SEGMENT (RRE_MSEG)
                                ; behind it, RRSV_RUNRAM's DX; a pool row's
                                ; record and set words bit 0 the segment; no
                                ; STEP has a pool row (a step is its header's
                                ; record + 16 x k); RRNV_ECHK's packed word
                                ; bit 15 the mission segment
                                ; 190: NO ROOM, LEAVE IT HIDDEN (24.11.1,
                                ; 2026-12-14): the talk op IFNOROOM (1Bh,
                                ; ROOM's inverse; a failing one HIDES its
                                ; choice, a node's LAST: st_tdraw)
                                ; 191: THE END FIGHTS (REGULUS-SPEC 26.18,
                                ; 2026-12-14): the spawn record's SHIP byte
                                ; bit 6 SPAWN_END (an END MISSION's fight: the
                                ; END TIER S, FS_etier 8, its row's own
                                ; profile, no flee), the class its low six
                                ; bits; FS_etier 0..8
                                ; 192 (191 left to a sibling branch): THE
                                ; SYSTEM'S CAP (24.9.4, 2026-12-14) - a
                                ; system's boards draw at most MS_BCAP rows,
                                ; a station's share seeded (st_bquota); FIVE
                                ; UPGRADE GRADES (12.7.5.3) - RATE, POWER,
                                ; CAPACITY, TURN, SPEED to grade 5 (grade 5
                                ; the old 3's effect), the price ladder and
                                ; the worth tables (stn_uppr, stn_upw), each
                                ; stat's cap (stn_upcap); REGULUS.SAV v22
                                ; 193: THE LEAD PIP (REGULUS-SPEC 13.7,
                                ; 2026-12-16) - a mark of kind RRMK_PIP (4):
                                ; two 3-pixel bars above and below its head,
                                ; no tail
                                ; 195 (194 left to a sibling branch): THE
                                ; GUARANTEED MEETING (REGULUS-SPEC 23.18.7,
                                ; 2026-12-18) - RRRN_PGUAR (281, a hook's
                                ; byte: RRRN_HOOKS 282, 2 bytes), NAV's ne_pg
                                ; at a lane's arrival, STN's board row
                                ; 196: THE GUARANTEED MEETING AMENDED (23.18.7,
                                ; the owner's "FEEL like they discovered it")
                                ; - RRRN_PGSEL (282: the card | the POI << 3),
                                ; NAV's ne_pg a uniform pilot and a random
                                ; place, ne_pgat in ne_entry; RRRN_HOOKS 283
                                ; 197: SAVE NOT READ A SLOT'S (19.7.4) -
                                ; RRSW_ERR (4): a read that failed keeps the
                                ; file, read again on Enter; RRRW_ERR unused;
                                ; RRRQ_META on an EMPTY or BAD slot makes it
                                ; a FRESH record (15.10.1)

; --- module ids (RRH_ID) -----------------------------------------------------
RRM_NONE        equ 0
RRM_VID         equ 1           ; slot V   video: mode, present, panel - its
                                ;          HERCULES build (VIDH, rrvid.asm); the
                                ;          mode rows' name for slot V
RRM_FLT         equ 2           ; slot W1  flight and combat simulation
RRM_R3D         equ 3           ; slot W2  the space renderer: the mode rows' name
                                ;          for it, and its 1bpp build (Hercules).
                                ;          The door loads RRM_R3DC or RRM_R3DP IN
                                ;          ITS PLACE by adapter (REGULUS-SPEC 11.5)
RRM_SHL         equ 4           ; slot M1  title, menus, Skirmish setup
RRM_SND         equ 5           ; slot S   effects and music
RRM_DBG         equ 6           ; slot X1  the debugger
                                ; (7 was REC, the black box's slot X2 module:
                                ;  never built, retired with the slot - RR_ABI 107)
RRM_NAV         equ 8           ; slot M2  the system: navigation, the jump,
                                ;          the map (REGULUS-SPEC 17; Phase 2)
RRM_GAL         equ 9           ; slot M1  (Phase 3)
RRM_STN         equ 10          ; slot M4  the STATION and the HOLD's screens:
                                ;          the inventory, the station menu
                                ;          (REGULUS-SPEC 19.13, 19.14; Wave H4)
RRM_OUT         equ 11          ; slot M1  (Phase 4)
RRM_MIS         equ 12          ; slot M1  (Phase 5)
RRM_VP          equ 13          ; slot V   video on a VGA or an EGA: mode 0Dh in
                                ;          16 colours, two pages (REGULUS-SPEC 8.3).
                                ;          The door loads it IN PLACE OF RRM_VID
RRM_R3DC        equ 14          ; slot W2  the renderer's 2bpp build (CGA)
RRM_R3DP        equ 15          ; slot W2  ...and its planar build (VP's mode 0Dh)
RRM_R3DH        equ 16          ; slot W2  ...and its 1bpp build onto the HIDDEN
                                ;          Hercules page, no COMPOSE (a lone
                                ;          Hercules: REGULUS-SPEC 8.4)
RRM_VIDC        equ 17          ; slot V   VID's CGA build (rrvid.asm -DVIDB_CGA):
                                ;          the door loads it IN PLACE OF RRM_VID
                                ;          where R3DC draws (REGULUS-SPEC 13)
RRM_SCR         equ 18          ; slot M3  NAV's SCREENS: the panel's two forms,
                                ;          the hails, the map and the dock
                                ;          screen (REGULUS-SPEC 17.21)
                                ; (19 was TLK, slot M5's - STN's pages and
                                ;  talks, RR_ABI 117-145: back in STN, 19.13.4)
                                ; (20 was STC, slot M6's - THE STATION CORE,
                                ;  RR_ABI 124-145: STN's source, 19.13.4)
RRM_CK          equ 0xFE        ; (no module: the cockpit composer's home, a
                                ;  name for RRMB_EVICT alone - RR_ABI 87)

; --- slots: where a module is loaded, one occupant each ----------------------
; A slot is a fixed region of the launch claim (THE CARVE, the spine's one
; OP_ZERO row cut at paragraphs, REGULUS-SPEC 2.5). Its SIZE IS DERIVED, not
; kept (RR_ABI 34, REGULUS-SPEC 2): tools/rrbudget.py --emit writes RRS_*_N
; and RRS_*_AT into build/rrgen/rrlayout.inc from the modules' own headers -
; its largest occupant's image + bss (or image + RR_LOAD_ROOM) in whole
; paragraphs - and only the spine includes it. No module may depend on its
; slot's size.
RRS_V           equ 0
RRS_W1          equ 1
RRS_W2          equ 2
RRS_M1          equ 3
RRS_S           equ 4
RRS_X1          equ 5           ; (6 was X2, REC's - never built, RETIRED at
                                ; RR_ABI 107: M2, M3 and M4 moved down a number
                                ; and keep their names, REGULUS-SPEC 2)
RRS_M2          equ 6           ; the SECOND mode slot: a mode module that runs
                                ; BESIDE the world and M1 (NAV; later MIS)
RRS_M3          equ 7           ; the THIRD: NAV's screens (SCR), beside NAV
RRS_M4          equ 8           ; the FOURTH: STN, the view screens of the
                                ; hold and the station (REGULUS-SPEC 19.13),
                                ; named only by the rows HOLD and STATION
                                ; (9 and 10 were M5 and M6 - TLK's, RR_ABI
                                ; 117-145, and the station core STC's, 124-145:
                                ; STN's again, REGULUS-SPEC 19.13.4)
RR_NSLOT        equ 9

; THE SLOT IS ALSO THE LOADER'S READ BUFFER (apps/os88pinto.inc): the packed
; stream is read into the top of the slot and expanded down onto offset 0, so
; a slot holds its module's IMAGE and this much more at least (rrbudget's
; `need`, the larger of this and the bss).
RR_LOAD_ROOM    equ 1536

; --- shared data segments: no code, layouts below ----------------------------
; Pieces of THE CARVE (REGULUS-SPEC 2.5), zeroed at launch, each its contents'
; bytes in whole paragraphs. A module reaches one through its context block
; (RRC_*), and reaches nothing past its last placed byte: STATE's is FLT's
; scratch end, SCENE's RR_SCENE_USED, MODELS' RR_MODELS_KB.
RRSEG_STATE     equ 0           ; the run and the meta
RRSEG_SCENE     equ 1           ; simulation -> renderer packet
RRSEG_COMPOSE   equ 2           ; the dirty list and the frame buffer
RRSEG_TABLES    equ 3           ; sine, reciprocals, inks
RRSEG_MODELS    equ 4           ; meshes
RR_NSEG         equ 5

                                ; STATE's size is DERIVED (RR_ABI 53, REGULUS-
                                ; SPEC 2.1, 2.5): FLT's scratch end, in
                                ; paragraphs (rrbudget.py's state_used). No
                                ; module may depend on it.
RR_SCENE_KB     equ 2           ; the most SCENE's regions may plan (its
                                ; carve piece is RR_SCENE_USED, 2.5). INTERIOR RESERVED: defined with the
RR_TABLES_KB    equ 8           ; simulation (Wave 1+), in this file, by the
                                ; agents that own those modules. (MODELS: RR_MODELS_SIZE, below - 11.6.4, 2.5. SCENE is
RR_COMPOSE_KB   equ 16          ; defined below: REGULUS-SPEC 11)

; TABLES holds THE ART (REGULUS-SPEC 13.5): the portraits and the comms'
; text, data, not a module's image - a PART of REGULUS.O88 (the part table's
; last row), read whole by the spine AT THE DOOR (rr_artld) and kept for the
; window's life. Slot V's INIT looks for it there and draws no portraits and
; says no comms without it (tools/rrface.py --art writes it; its docstring is
; the format)
RRA_SIZE        equ 4           ; dw its bytes (0: 'RRA', db 1)
RRA_COMM        equ 6           ; dw the comm table: RRA_NCOMM x dw, a list
RRA_DIR         equ 8           ; 6 x dw, RETIRED (0): a portrait by [adapter
                                ;   0 Hercules, 1 CGA, 2 mode 0Dh][side] until
                                ;   RR_ABI 101 - THE PILOT STORE holds them all
                                ;   now, by pilot id (RRF_*, REGULUS-SPEC 21.8)
RRA_BLANK       equ 20          ; 3 x dw by adapter: a base's bytes of a dark
                                ;   panel, a well with the portraits OFF
                                ;   (RRO_NOFACE, 13.5; rrface.py art_blank)
RRA_BLANKP      equ 26          ; 3 x dw by adapter: the BLANK PORTRAIT, an RFA
                                ;   whose base and overlays are the dark panel
                                ;   (the target's well with no target: N6)
RRA_LARGE       equ 32          ; 6 x dw by [adapter][side]: a LARGE portrait's
                                ;   RFA, 0 absent - double the small (17.12);
                                ;   all 0 (none drawn)
RRA_ICONS       equ 44          ; dw the ITEM ICONS (RR_ABI 96, REGULUS-SPEC
                                ;   19.18.13): 32 bytes an icon, by an item's
                                ;   glyph byte (tools/rricons.py), 0 absent
RRA_VOICE       equ 46          ; dw THE VOICES (RR_ABI 101, REGULUS-SPEC 21.8):
                                ;   a dw a pilot id 0..RRPL_N - its voice, 0
                                ;   nobody's (every cell the empty pool) - then
                                ;   the ship's COMPUTER's (RRA_VCOMP). A voice:
                                ;   a dw a trigger (rrface TRIGGERS), its pool
                                ;   (db n, n x (db length, the text)); a comm
                                ;   candidate's word is its trigger's CELL, read
                                ;   in the voice of the pilot in its speaker's
                                ;   well (VID's vid_vdir)
RRA_VCOMP       equ 38          ; (the COMPUTER's: the index's last)
RRA_HEAD        equ 48
RRA_ICONB       equ 32          ; (an icon's bytes: 16 rows of two)
RRA_NCOMM       equ 11          ; the lists: 0 a fight's START, then RRCM_*
; THE PILOT STORE (RR_ABI 101, REGULUS-SPEC 21.8): every pilot's portrait, for
; THIS machine's adapter, in TABLES past its first RR_TABLES_KB (the ART and
; the glyphs) - the data group's 'F' member whose id is the door's VID
; (rr_vid), read with the ART at the door, so no disk read in play. Its RFAs'
; offsets are TABLES' own: a module reads a pilot's portrait at
; [RRF_OFF + RRF_DIR + id * 2], id 0 nobody's the ART's BLANK PORTRAIT.
; Under make RRCGAD=1 (off as shipped) a CGA machine reads mode 0Dh's
; (RRF_ADP 2) and VIDC's INIT makes the CGA's out of it in place before any
; module reads a portrait (RR_ABI 137, REGULUS-SPEC 21.8.2: rrcgad.inc)
RRF_OFF         equ RR_TABLES_KB * 1024
RRF_SIZE        equ 4           ; 'RRF', db 1; dw its bytes
RRF_ADP         equ 6           ; db the adapter (0 Hercules, 1 CGA, 2 0Dh)
RRF_N           equ 7           ; db the ids: RRPL_N + 1
RRF_DIR         equ 8           ; (RRPL_N + 1) x dw: an RFA by pilot id
RRFA_NB         equ 0           ; a portrait: db its base's bytes a row,
RRFA_H          equ 1           ;   db rows, db planes (1, 4), db overlays,
RRFA_PL         equ 2
RRFA_NOV        equ 3
RRFA_BASE       equ 4           ;   dw the base's data,
RRFA_FR         equ 6           ;   8 x (db eyes, db mouth): overlay indices
RRFA_OV         equ 22          ;   overlays: db x byte, db row, db bytes, db
RRFO_SIZE       equ 6           ;   rows, dw data (rows x bytes, plane by plane)

; THE MODULE CACHE is gone (RR_ABI 70, REGULUS-SPEC 7.4): every module
; lives in its own SLOT, resident from the read that put it there to the
; window's close, so no load inside the bracket reads the disk and nothing
; is held twice. (RR_ABI 34-69: RR_NCROW OP_ZERO rows held a second copy of
; the modules that shared a slot - STN alone at the end.)
; a module's CLASS (the spine's directory, rr_mdir's fourth byte):
RRMC_PIN        equ 0           ; every bracket of this machine runs it:
                                ; RESIDENT in its slot from the first door to
                                ; the window's close, NEVER cached (RR_ABI 34:
                                ; its INIT must take the image its EXIT left)
RRMC_GRP        equ 1           ; | (RR_ABI 87; 135) a module of THE IMAGE
                                ; (REGULUS-SPEC 7.6): the row's part is THE
                                ; EVERYTHING PART, whose one stream lays every
                                ; such module in its slot at a door. PIN in
                                ; every other way (RRMC_KEEP, STN's while the
                                ; cockpit composer shared its slot, retired).
                                ; The host may forget its image (RRMB_EVICT):
                                ; the next door reads THE IMAGE
RRMC_ALT        equ 0x80        ; | one of its slot's ALTERNATES: a machine
                                ; loads ONE of them, the door's pick (rr_alt)
RRMC_DELTA      equ 0x40        ; | (RR_ABI 49, an alternate) its part is a
                                ; DELTA against its slot's BASE build, the
                                ; alternate that is none (tools/rrdelta.py;
                                ; REGULUS-SPEC 7.5): this member of its KIT
                                ; into its slot, the base out of THE
                                ; EVERYTHING PART into the module block's
                                ; bottom, the runs added (7.6) - the slot then
                                ; holds the build byte for byte

; --- SCENE: the simulation -> renderer packet (REGULUS-SPEC 11) --------------
; tools/rrrender.py's scene dict as bytes; rrrender.pack_scene/unpack_scene
; read these equs, so this is the one place the layout is written. View
; space: x right, y DOWN, z forward. Lengths in half-metres, unit vectors in
; s2.14, an ink is material * 8 + shade (tools/rrtables.py).
RRSC_FLAGS      equ 0           ; db RRSF_*
RRSC_NOBJ       equ 1           ; db objects in RRSC_OBJ, 0..RRSC_MAXOBJ
RRSC_SEQ        equ 2           ; dw the producer bumps it with every packet
RRSC_DRAWN      equ 4           ; dw R3D: the SEQ it last drew (RRSF_EXT)
RRSC_LIGHT      equ 6           ; 3 x dw, s2.14, pointing TOWARD the light
RRSC_OBJ        equ 12          ; RRSC_MAXOBJ x RRSO_SIZE
RRSC_MAXOBJ     equ 2
RRSO_MODEL      equ 0           ;   db RRMDL_*
RRSO_LEVEL      equ 1           ;   db bits 0-1 0 (the level of detail until
RRSOL_LEV       equ 0x03        ;   RR_ABI 188: one mesh a model, 11.6.6);
                                ;   | RRSOL_BIG | growth << RRSOL_GSH
RRSOL_BIG       equ 0x80        ;   a LARGE object (a station close up): its
                                ;   vertices' x is kept in 1/128 pixel, so it
                                ;   may pass 127 pixels from its centre, and
                                ;   its scale is GROWN by g/32 (S += (S >> 5)
                                ;   * g): x1.25 is g = 8 (REGULUS-SPEC 17.9).
                                ;   R3D reads it only under RRSF_NAVX
RRSOL_GROW      equ 0x7C        ;   g, 0..31 (bits 2-6), with RRSOL_BIG only
RRSOL_LIV       equ 0x3C        ;   WITHOUT RRSOL_BIG: the object's LIVERY
RRSOL_LSH       equ 2           ;   (RR_ABI 99, 11.6.3), 1..15 (0 as authored)
                                ;   in bits 2-5 - a prop's, or R3D's own
                                ;   ships 0..2 drawn through the guest slot
RRSOL_PERSP     equ 0x40        ;   WITHOUT RRSOL_BIG: TRUE PERSPECTIVE, every
                                ;   vertex placed and projected on its own,
                                ;   clipped by a near plane and the view's
                                ;   sides - a model the eye flies INTO (the
                                ;   lanegate's ring, REGULUS-SPEC 11.3.3).
                                ;   Read in every packet; one a frame
RRSOL_GSH       equ 2
RRSO_CENTRE     equ 2           ;   3 x dw, half-metres, int16
RRSO_BASIS      equ 8           ;   9 x dw: the model's X axis (x, y, z) in
                                ;   view space, then Y, then Z; s2.14
RRSO_RANGE      equ 26          ;   dw half-metres, u16 (the sim's length)
RRSO_SIZE       equ 28
RRSC_BD         equ RRSC_OBJ + RRSC_MAXOBJ * RRSO_SIZE  ; the backdrop
RRSB_KIND       equ 0           ;   db RRBD_*
RRSB_NBLOB      equ 1           ;   db blobs used (sun, planet 1; nebula 1..6)
RRSB_NIGHTX     equ 2           ;   db planet: night offset, s.7 of the
RRSB_NIGHTY     equ 3           ;   db   radius
RRSB_NIGHTINK   equ 4           ;   db planet: the night side's ink
RRSB_VARIANT    equ 4           ;   db a TEMPLATE kind (RRBD_TPL0..): which of
                                ;   its op lists (REGULUS-SPEC 11.7; past its
                                ;   count, the last); NIGHTX/Y turn it
RRSB_PHASE      equ 5           ;   db planet: its PHASE, s.7 - the cosine of
                                ;   the angle between the light and the view
                                ;   at the disc: 0 half lit (as before Phase
                                ;   2), +127 full, -127 new (REGULUS-SPEC
                                ;   17.9: an elliptical terminator). R3D
                                ;   reads it only under RRSF_NAVX
RRSB_BLOB       equ 8           ;   RRSB_MAXBLOB x RRSD_SIZE
RRSB_MAXBLOB    equ 6
RRSD_DIR        equ 0           ;     3 x dw s2.14
RRSD_RADIUS     equ 6           ;     dw tangent 4.12
RRSD_INK        equ 8           ;     db
RRSD_SIZE       equ 10
RRSB_SIZE       equ RRSB_BLOB + RRSB_MAXBLOB * RRSD_SIZE
RRSC_NDUST      equ RRSC_BD + RRSB_SIZE                 ; db
RRSC_NLINE      equ RRSC_NDUST + 1                      ; db
RRSC_DUST       equ RRSC_NLINE + 1  ; RRSC_MAXDUST x (dw x, dw y, db layer, db 0):
                                ; R3D's dust STATE, which it advances itself
                                ; (x, y in 1/64 view pixel from the view's
                                ; centre, layer 0..7 far..near); the producer
                                ; asks for RRSC_NDUST particles and reports
                                ; its motion in RRSC_MOVE..RRSC_ROLL
RRSC_MAXDUST    equ 32
RRSC_DUSTSZ     equ 6
RRSC_LINE       equ RRSC_DUST + RRSC_MAXDUST * RRSC_DUSTSZ
RRSC_MAXLINE    equ 8           ; x (dw x0, y0, x1, y1 view pixels, db ink, db 0)
RRSC_LINESZ     equ 10
RRSC_MOVE       equ RRSC_LINE + RRSC_MAXLINE * RRSC_LINESZ
                                ; dw half-metres flown forward since the
                                ; producer's previous packet (< 0: backward)
RRSC_YAW        equ RRSC_MOVE + 2   ; dw turn OWED since then (REGULUS-SPEC 12.5.1.1), 1/65536 turn:
RRSC_PITCH      equ RRSC_MOVE + 4   ;   nose right, nose up, right wing down
RRSC_ROLL       equ RRSC_MOVE + 6   ;   (R3D clamps each to +-2048)
RRSC_DSEED      equ RRSC_MOVE + 8   ; dw the dust's cosmetic generator, R3D's
                                ; to keep; 0 = scatter the field afresh
RRSC_SIZE       equ RRSC_MOVE + 10  ; (what R3D copies: the rest is after it)
; THE PACKET'S EXTENSION (REGULUS-SPEC 11.1, RR_ABI 7), after RRSC_SIZE so
; nothing above moves: what FLT publishes for the renderer's flash and the
; missiles and flares. R3D reads it when it draws them (none does yet).
RRSC_FLASH      equ RRSC_SIZE       ; db x RRSC_MAXOBJ: frames left to draw the
                                    ; object in its FLASH ink (a hit on it);
                                    ; 0 = as lit. An ink swap, never a redraw
RRSC_NMARK      equ RRSC_FLASH + RRSC_MAXOBJ    ; db marks, 0..RRSC_MAXMARK
RRSC_MARK       equ RRSC_NMARK + 2  ; RRSC_MAXMARK x RRSM_SIZE: a missile or a
RRSC_MAXMARK    equ 4               ; flare, as a few pixels
RRSM_X0         equ 0               ;   dw x, y: its head, view pixels
RRSM_Y0         equ 2
RRSM_X1         equ 4               ;   dw x, y: a missile's tail (two ticks
RRSM_Y1         equ 6               ;   back); a flare's point again
RRSM_KIND       equ 8               ;   db RRMK_*
RRSM_INK        equ 9               ;   db an ink (material * 8 + shade)
RRSM_SIZE       equ 10
RRMK_MSL        equ 1               ; a missile
RRMK_FLARE      equ 2               ; a flare
RRMK_PIP        equ 4               ; the LEAD PIP (13.7, RR_ABI 193): two bars, no tail
RRMK_ENEMY      equ 80h             ; ...the enemy's (else the player's)
; THE DEBRIS FIELDS (REGULUS-SPEC 12.10.7, RR_ABI 16), read only in a packet
; whose RRSC_FLAGS has RRSF_FIELD: R3D draws each field's pieces from its
; own table of points, the seed picking the run and the mirror, scaled by the
; radii round its centre, as single bytes the dust's erase, list and page
; history carry (rrrender.field_pieces)
RRSC_NFIELD     equ RRSC_MARK + RRSC_MAXMARK * RRSM_SIZE    ; db fields, 0..2
RRSC_FIELD      equ RRSC_NFIELD + 2 ; RRSC_MAXFIELD x RRSFD_SIZE
RRSC_MAXFIELD   equ 2
RRSFD_CX        equ 0               ;   dw x, y: its centre, view pixels (signed:
RRSFD_CY        equ 2               ;   the pieces are clipped to the view)
RRSFD_RX        equ 4               ;   db its radius across, pixels (<= 127)
RRSFD_RY        equ 5               ;   db ...and down, rows (<= 127)
RRSFD_SEED      equ 6               ;   dw its pieces' seed: the run, the mirror
RRSFD_N         equ 8               ;   db its pieces, 0..RRSFD_MAXN
RRSFD_TICK      equ 9               ;   db the tick, low byte: the shards' tumble
RRSFD_INK       equ 10              ;   db x 2: its two inks (material * 8 + shade):
                                    ;   the dots and plates' bodies, the shards
                                    ;   and plates' top rows
RRSFD_HOT       equ 12              ;   db its EMBERS' ink, or RRSFD_COLD (RR_ABI
RRSFD_COLD      equ 0FFh            ;   18)
RRSFD_ROLL      equ 13              ;   db the view's ROLL, 0..255 a turn: where
                                    ;   the world's up is on the view (RR_ABI 19)
RRSFD_SIZE      equ 14
RRSFD_MAXN      equ 16
RRSC_DUSTX      equ RRSC_FIELD + RRSC_MAXFIELD * RRSFD_SIZE ; 4 x dw: x0, y0,
                                    ; x1, y1 (view pixels, exclusive ends): the
                                    ; dust keeps out of it, read under
                                    ; RRSF_DUSTX alone (RR_ABI 42, 11.3.5)
RRSC_XEND       equ RRSC_DUSTX + 8
%if RRSC_XEND > RR_SCENE_KB * 1024
 %error "rrabi: the SCENE packet outgrew its segment"
%endif
; PHASE 2's PART OF SCENE (REGULUS-SPEC 17.9, 17.12; RR_ABI 10). CONTRACT
; ONLY in Wave N1: NAV writes these from Wave N4, R3D reads them from N3, V
; draws the console form from N6. The gap up to RRSNX is RRSX's to grow into.
RRSNX           equ 640         ; THE NAV EXTENSION's offset in SCENE: live in
                                ; a packet whose RRSC_FLAGS has RRSF_NAVX
RRSNX_NMARK     equ 0           ; db markers in RRSNX_MARK, 0..RRSNX_MAXMARK
RRSNX_FLAGS     equ 1           ; db RRSNXF_*
RRSNX_SUBX      equ 4           ; db x 4: a SUB-WINDOW of the view the packet's
RRSNX_SUBY      equ 5           ;   objects are drawn in (the viewfinder panel:
RRSNX_SUBW      equ 6           ;   x, w in view BYTES, y, h in rows); w = 0:
RRSNX_SUBH      equ 7           ;   the whole view
RRSNX_MARK      equ 8           ; RRSNX_MAXMARK x RRSNM_SIZE
RRSNX_MAXMARK   equ 8
RRSNM_X         equ 0           ;   dw x, y: the marker's centre, view pixels
RRSNM_Y         equ 2
RRSNM_HALF      equ 4           ;   db its half-height, rows (half-width =
                                ;   half x RRG_FX / RRG_FY: square on the glass)
RRSNM_STYLE     equ 5           ;   db RRNM_*
RRSNM_INK       equ 6           ;   db an ink (material * 8 + shade)
RRSNM_TAG       equ 7           ;   db 0, or a POI's index + 1: its label, once
                                ;   a renderer draws text (reserved)
RRSNM_SIZE      equ 8
RRNM_GLARE      equ 0           ; a 5-pixel plus: a POI during a jump
RRNM_SQUARE     equ 1           ; a square: a POI in view
RRNM_SELECT     equ 2           ; a doubled square: the selection
RRNM_EDGE       equ 3           ; a mark on the view's border: the selection,
                                ; out of view
RRSNXF_STREAK   equ 1           ; the dust is STREAKS: each particle a line
                                ; from where it was to where this packet's
                                ; motion took it
RRSNX_SIZE      equ RRSNX_MARK + RRSNX_MAXMARK * RRSNM_SIZE
; THE PANEL RECORD (REGULUS-SPEC 17.12): the open entry of the one text
; source, and which FORM shows it. Its opener writes it; slot V draws the
; CONSOLE form, the panel's module the VIEWFINDER form (mode RRMO_PANEL).
RRSP            equ 1024        ; its offset in SCENE
RRSP_SERIAL     equ 0           ; db 0: no panel; else bumped with every entry
RRSP_FORM       equ 1           ; db RRPF_*
RRSP_SIT        equ 2           ; db the situation (RRPS_*) that opened it
RRSP_FLAGS      equ 3           ; db RRSPF_*
RRSP_LEN        equ 4           ; dw bytes of text at RRSP_TEXT
RRSP_PIC        equ 6           ; db what stands beside the text in the
                                ;   viewfinder: 0 nothing, 1 the packet's
                                ;   object (RRSNX_SUB*), 2 a planet (the
                                ;   packet's backdrop), 3 a portrait
RRSP_PICID      equ 7           ; db the pilot (a portrait's)
RRSP_COLS       equ 8           ; db x 2: WRITTEN BY V at its SETUP - the
RRSP_ROWS       equ 9           ;   console form's box in characters (0: this
                                ;   V draws no console form)
RRSP_ANSWER     equ 10          ; db the option taken (1..), 0 none yet
RRSP_HOLD       equ 11          ; db 1: NAV took this frame's Esc (it closed a
                                ;   panel): SHL does not leave on it (N6)
RRSP_STING      equ 12          ; db a STING NAV asks SND for: RRSTG_*, 0 none;
                                ;   SND takes it (and zeroes it) at its poll
RRSTG_ICPT      equ 1           ;   an interception
RRSTG_HAIL      equ 2           ;   a hail
RRSP_TEXT       equ 16          ; the entry, RRSP_MAXTEXT bytes at most
RRSP_MAXTEXT    equ 496
RRPF_CONSOLE    equ 1           ; in the cockpit's lower console; the view,
                                ; the scanner and the message line stay live
RRPF_VIEW       equ 2           ; the VIEWFINDER: takes the 3D view, the
                                ; simulation stands still (mode RRMO_PANEL)
RRSPF_CHOICE    equ 1           ; the entry ends in options: an answer is owed
; THE NAV LINK (REGULUS-SPEC 17.21): what NAV (slot M2) and its SCREENS (slot
; M3) say to each other, two modules that never call each other. In SCENE
; after the panel record. The screens' FRAME runs before NAV's in every row
; that has both, so a cell written there is read by NAV the same frame
RRSL            equ 1536        ; its offset in SCENE
RRSL_HK         equ 0           ; dw the hail the screens hold: db its kind
                                ;   (RRT_TK_*, 0 none), db its entry
RRSL_HSAID      equ 2           ; db 1: it is RAISED - NAV's message line says
                                ;   <NAME> C:ANSWER
RRSL_MJUMP      equ 3           ; db 1: the map's J - NAV's next TICK takes
RRSL_MCHO       equ 4           ;   db the choice as the selection, an EVENT
RRSL_VBACK      equ 5           ; db 1: a viewfinder just closed - NAV's next
                                ;   SYSTEM frame ends R3D's window (nv_vend)
RRSL_VPOI       equ 6           ; db a PLANET for the viewfinder: NAV's PANEL
                                ;   frame writes its backdrop (0FFh none)...
RRSL_SSCAN      equ 7           ; db 1: a SKIRMISH's S (RR_ABI 19, 17.21): SHL
                                ;   sets it and asks for SCR in M3; SCR's next
                                ;   FLIGHT frame takes it - the enemy's class
                                ;   in the console form, or the form down.
                                ;   SCR's INIT keeps it (the load it asked for)
RRSL_VTAN       equ 8           ; dw ...at this tangent, then sets VPOI 0FFh
RRSL_LANE       equ 10          ; db a GATE's choice (RR_ABI 27, 18.19): the
                                ;   node + 1 (0 none) - SCR writes it when
                                ;   the ship is in a run's gate's ring (the
                                ;   gate's own node, 18.25; a test host may
                                ;   too), NAV's
                                ;   next TICK takes it in a run's AREA and
                                ;   writes 0: the block's lane and llen, an
                                ;   EVT_LANE, and that tick the lane (G6)
RRSL_SAVE       equ 11          ; db 1: F10 on a map or in the dock, in a
                                ;   run (RR_ABI 31, 18.22): SCR writes it and
                                ;   asks for SYSTEM; SHL's first SYSTEM frame
                                ;   takes it (writes 0) as an F10 - SAVE NOW
RRSL_NHOLD      equ 12          ; db 1: a run's save note holds the message
                                ;   line (RR_ABI 31, 18.22): SHL sets it with
                                ;   SAVING RUN and its answer, and clears it
                                ;   when the note's time (SH_NOTET) is up or
                                ;   another note of SHL's replaces it; NAV
                                ;   writes none of its untimed lines (a hail,
                                ;   an offer, the selection) while it is set
RRSL_ROUTE      equ 14          ; db P presses not yet taken (RR_ABI 38,
                                ;   REGULUS-SPEC 19.8, 19.12): SHL adds one a
                                ;   P in a flying mode; FLT's next TICK takes
                                ;   them all - the routing (BAL -> SHD -> WPN)
                                ;   advanced by their count mod 3, an
                                ;   EVT_ROUTE in its ring - and writes 0
RRSL_PSTAT      equ 15          ; db 1: a new stat block for the player is
                                ;   (2, RR_ABI 73: FLT makes it first - the
                                ;   class's stock block loaded by the hold,
                                ;   rrship.rederive - after SCR's pick-up or
                                ;   breach; then as 1)
                                ;   at STATE's RRST_DSTAT (a derivation's:
                                ;   eject, pick-up, breach, repair, a part;
                                ;   a test host pokes one). FLT's next TICK
                                ;   takes it (rrsim apply_stat: the block,
                                ;   hull, shield, energy, rounds clamped), an
                                ;   EVT_PSTAT in its ring, and writes 0
RRSL_LAUNCH     equ 16          ; db a LAUNCH asked for (RR_ABI 68, 17.10):
                                ;   the station's POI + 1, 0 none - STN's
                                ;   LEAVE writes it; NAV's next TICK takes it
                                ;   before its steps (rrnav.launch), records
                                ;   EVT_LAUNCH and writes 0
RRSL_HOLD       equ 17          ; db what STN opens (19.13): 1 HOLD, 2 STATION,
                                ;   3 TUTOR, 4 STORY - SCR's I writes 1; its
                                ;   mode row says which today, a later wave's
                                ;   PAGES row reads it. | RRSLH_VIEW: STN drew
                                ;   over the view and has left (its rows keep
                                ;   the cockpit, CKPT) - R3D's next packet, of
                                ;   any kind, makes its geometry afresh, the
                                ;   view whole again (r3_draw), and clears it
RRSLH_VIEW      equ 80h
RRSL_POD        equ 18          ; db an EJECT's request (19.10): the POD's
                                ;   group (1..15; the loot records LIVE | POD
                                ;   with it), 0 none - STN writes it; FLT's
                                ;   tick takes it (H6): the area's pod thing
                                ;   for that group, made if there is none
                                ;   (ONE POD AN AREA, several stacks), EVT_POD
RRSL_PICK       equ 19          ; db a PICK-UP (H6, 19.10): the pod thing + 1 -
                                ;   SCR writes it; FLT's tick takes it (rrsim
                                ;   thing_drop, EVT_PICK) and writes 0
RRSL_SVC        equ 20          ; db the services the station STN opens on
                                ;   does NOT offer (RRSS_*; 0: every one) -
                                ;   whoever opens STATION writes it (a later
                                ;   wave's station record); repair, rearm and
                                ;   refuel are a station's only, never flight's
RRSS_REPAIR     equ 1           ;   (RR_ABI 57: STN ORs these into its own
RRSS_REARM      equ 2           ;   STATION RECORD's, 19.18 - the record says
RRSS_REFUEL     equ 4           ;   what a station offers, the link takes
RRSS_JFUEL      equ 8           ;   more away: a test, a later TANKER's
RRSS_OUTFIT     equ 16          ;   REFUEL row. JFUEL: no JUMP fuel stocked
RRSS_MARKET     equ 32          ;   (subspace still sold); MARKET: BUY, SELL)
RRSL_STN        equ 21          ; db the STATION STN opens on (RR_ABI 62,
                                ;   REGULUS-SPEC 19.18): its POI in the system
                                ;   record (RRST_SYS) + 1; 0 the record's first
                                ;   station. Whoever opens STATION writes it
                                ;   (the dock, H7); STN makes the station's
                                ;   record from it (services, stock, prices)
RRSL_TANKER     equ 0FFh        ;   (F2, REGULUS-SPEC 17.8.2) RRSL_STN's value
                                ;   for THE TANKER: SCR's dock in open space -
                                ;   STN's record is the tanker's (no goods,
                                ;   REFUEL subspace only at its premium, SELL
                                ;   at half value, no LAUNCH at LEAVE)
RRSL_REFIT      equ 22          ; db 1: STN changed the SHIP RECORD while
                                ;   docked (REPAIR, REARM, REFUEL, a fit, an
                                ;   upgrade) - FLT's block is behind it, so
                                ;   the launch (H7) applies the record (a
                                ;   fresh setup's fl_shipin) BEFORE the next
                                ;   save's sh_ship copies the block back, and
                                ;   writes 0 (REGULUS-SPEC 19.18.6)
RRSL_UTIL       equ 23          ; db the UTILITY keys pressed (RR_ABI 69, 12.7.12):
                                ; bit 0 U (slot 0), bit 1 V (slot 1) - SHL sets,
                                ; FLT's link takes them (EVT_UTIL) and writes 0
RRSL_TALK       equ 24          ; db A TALK'S OUTCOME for the simulation (RR_ABI
                                ; 90, REGULUS-SPEC 20.8): rrsim TALK_ENGAGE 1,
                                ; TALK_LEAVE 2 - STN's st_tfin sets, FLT's link
                                ; takes it (EVT_TALK) and writes 0
RRSL_SALV       equ 25          ; db A SALVAGE (RR_ABI 95, REGULUS-SPEC 12.10.9):
                                ; the debris FIELD thing + 1 a load was taken
                                ; from into the hold - SCR's (rrpod.inc) sets,
                                ; FLT's link takes it (EVT_SALVAGE) and writes 0;
                                ; RR_ABI 96 (12.10.10): 80h the LOCAL OBJECT
                                ; worked (a wreck, a belt), | 1 with a pod;
                                ; RR_ABI 168 (27.12): 80h | 40h | units, a
                                ; GAS GIANT skimmed (the units into the
                                ; sub tank - no link byte of its own)
RRSL_PODB       equ 26          ; 4: A LISTED POD PUT BACK (RR_ABI 104, REGULUS-
                                ; SPEC 19.10.5): db tloot (0 none), dw tseed,
                                ; db tsrc - SCR's nv_plist writes it as the
                                ; ship returns to the pod's area; FLT's link
                                ; takes it (rrsim pod_back, EVT_PODBACK) and
                                ; writes 0
RRSL_LOSS       equ 30          ; 20 bytes: WHAT A BREACH LOST (RR_ABI 106,
                                ; REGULUS-SPEC 19.5.2, rrship.breach_note),
                                ; NUL-ended - SCR's nv_breach writes it beside
                                ; HULL BREACH, NAV's message line says it once
                                ; that note has run out and writes a 0 at its
                                ; first byte; 0 there: nothing to say
RRSL_SITE       equ 50          ; 2: SITES SHOWN (RR_ABI 114, REGULUS-SPEC
                                ; 22.8; 115: 22.14): db RRSIQ_SHOW (0 none), db
                                ; 0 (reserved) - a site of HERE's node made
                                ; KNOWN, or made, out of the tick (rrintel's
                                ; in_slearn, in_snew); NAV's next TICK appends
                                ; EVERY known or visited site of HERE not in
                                ; RRST_SYS, writes 0, and the segment is LOST
RRSIQ_SHOW      equ 1
RRSL_INTEL      equ 52          ; db 1: an INTEL grant is pending (REGULUS-SPEC
                                ; 21.15.5) - rrintel.inc's in_grant writes it,
                                ; NAV's next safe TICK makes the pending
                                ; nodes' systems (in_resolve) and writes 0
RRSL_HURT       equ 53          ; 2: A TALK'S HURT (RR_ABI 148, RR_SIMVER 55,
                                ; REGULUS-SPEC 12.12, 20.15): db the HULL's
                                ; percent, db the SHIELDS' - STN's `hurt` and
                                ; `drain` add to them (at 100 at most), FLT's
                                ; link takes each (EVT_HURT, before the tick's
                                ; EVT_TALK) and writes 0
RRSL_SREQ       equ 55          ; db (RR_ABI 169, REGULUS-SPEC 28.11.6, 28.12.5)
                                ; THE STATION REQUEST's notes, beside RRSL_STN:
                                ; SCR writes it at every approach, STN reads
                                ; and clears it at the dock
RRSQ_SCAN       equ 1           ;   the docking scan ran and found nothing:
                                ;   the dock note HOLD SCANNED: CLEAN
RRSQ_LAND       equ 2           ;   a LANDING: RRSL_STN names a SETTLED PLANET
                                ;   - STN's surface record, not a station's
                                ; 56..59: SPARE since RR_ABI 146 - the
                                ; pages' protocol between STN and TLK (RR_ABI
                                ; 117-145: RRSL_PG, RRSL_PGSVC, RRSL_PGSEG,
                                ; RRSL_PGB, REGULUS-SPEC 19.13.2) is STN's own
                                ; bss since TLK came back into it (19.13.4)
RRSL_MSN        equ 60          ; db (RR_ABI 138, REGULUS-SPEC 24.3) the talk
                                ; being opened is a MISSION's: 0 none, 1..7 a
                                ; log slot + 1, 80h the PENDING OFFER - STN's talk
                                ; takes it (reads and clears) at the open
RRSL_MSN_OFF    equ 80h
RRSL_MOFF       equ 61          ; 8: THE PENDING OFFER (the board's, STN's):
RRMO_HDR        equ 0           ;   db the header's pool index
RRMO_TNODE      equ 1           ;   db step 1's node
RRMO_TPOI       equ 2           ;   db its ordinal (or a DOCK's POI)
RRMO_FL         equ 3           ;   db bit 0 BACKWARD
RRMO_PAY        equ 4           ;   dw the pay
RRMO_V1         equ 6           ;   dw the scaled V1
RRSL_SIZE       equ 70
RR_SCENE_USED   equ RRSL + RRSL_SIZE ; SCENE's last placed byte (the link is its
                                ; last region): rrbudget's used/size line
%if RRSL < RRSP + RRSP_TEXT + RRSP_MAXTEXT || RRSL + RRSL_SIZE > RR_SCENE_USED
 %error "rrabi: the NAV link overlaps the panel record or leaves SCENE"
%endif
%if RRSNX + RRSNX_SIZE > RRSP || RRSP + RRSP_TEXT + RRSP_MAXTEXT > RR_SCENE_USED
 %error "rrabi: the NAV extension or the panel record leaves SCENE"
%endif
RRSF_NAVX       equ 4           ; the packet carries the NAV extension (RRSNX):
                                ; markers, streaks, a sub-window. A packet
                                ; without it costs R3D nothing (the flags
                                ; byte fails the compare it always made, 5.4)
RRSF_FIELD      equ 8           ; the packet carries DEBRIS FIELDS (RRSC_FIELD,
                                ; 12.10.7). A packet without it costs R3D
                                ; nothing (the compare it always made fails)
RRSF_EXT        equ 1           ; a producer (FLT, or the host) owns the
                                ; packet. Clear: R3D's demo writes it itself
RRSF_FACET      equ 16          ; the backdrop's OPTED-IN kinds (a nebula's
                                ; blobs: R3D's r3_fckind, rrrender
                                ; FACET_KINDS) drawn with fewer sides
                                ; (rrtables DISC_NRY_FACET; REGULUS-SPEC 5.3)
RRSF_BDKEEP     equ 32          ; (RR_ABI 42, REGULUS-SPEC 11.3.5) the
                                ; backdrop KEPT on a page that holds it
                                ; unchanged: not erased, drawn or listed
                                ; (rrrender.keep_rule). A packet without it
                                ; costs R3D nothing (the compare it always
                                ; made fails); with it, the frame is
                                ; interlace-aware (r3_ilframe)
RRSF_DUSTX      equ 64          ; (RR_ABI 42) the dust keeps out of the box
                                ; at RRSC_DUSTX: a producer's art in the view
RRSF_SHIP       equ 128         ; (REGULUS-SPEC 11.3.6) a mesh's rows KEPT: a
                                ; frame may put last frame's ship down at its
                                ; new centre (rrrender.ship_keep). A packet
                                ; without it costs R3D nothing (r3_ilframe's
                                ; patch); the planar renderer ignores it
RRSF_ILACE      equ 2           ; the backdrop's discs on EVEN view rows only
                                ; (REGULUS-SPEC 11.3.1); its box erased and
                                ; listed so (RRDR_ILACE) but a sun's (its flare)
RRBD_NONE       equ 0
RRBD_SUN        equ 1
RRBD_PLANET     equ 2
RRBD_NEBULA     equ 3
RRBD_TPL0       equ 4           ; (RR_ABI 100) 4..15: the TEMPLATE kinds
RRBD_RINGED     equ 4           ;   (REGULUS-SPEC 11.7, tools/rrbdtpl.py):
RRBD_MOONS      equ 5           ;   blob 0 places and scales an op list,
RRBD_BINARY     equ 6           ;   RRSB_NIGHTX/Y turns it, RRSB_VARIANT
RRBD_PULSAR     equ 7           ;   picks it
RRBD_BLACKHOLE  equ 8
RRBD_SHATTERED  equ 9
RRBD_GALAXY     equ 10
RRBD_COMET      equ 11
RRBD_ROCKS      equ 12
RRBD_DERELICT   equ 13          ;   three variants: warship, freighter, station
RRBD_DYSON      equ 14          ;   (never generated: REGULUS's own)
RRBD_GATE       equ 15          ;   (RR_ABI 133) a JUMP GATE, dark: never
                                ;   generated, RESULT's STRANDED (18.22.2)
RRBD_TPLMAX     equ 15
RRBD_SPHERE_MAX equ 15          ; 4..15: more kinds drawn from the blob list
RRBD_MODEL      equ 16          ; 16..: a MODEL as a backdrop (a background
                                ; ship): reserved, none is drawn
RRMDL_FIGHTER   equ 0           ; the models R3D carries, in this order
RRMDL_GUNSHIP   equ 1
RRMDL_RAIDER    equ 2
RRMDL_STATION   equ 3
RRMDL_COUNT     equ 4
RRMDL_POD       equ 4           ; (RR_ABI 73) the CARGO POD, R3D's own: drawn
                                ;   beside the local object's prop, so never
                                ;   the guest slot's (REGULUS-SPEC 19.10).
                                ;   RRMDL_COUNT stays the hulls' and the
                                ;   station's (VID's names)
RRMDL_OWN       equ 5           ; R3D's own models, the guest's index after

; THE PROPS (REGULUS-SPEC 11.6, Wave N7, RR_ABI 21): model ids RRP_FIRST up,
; every apps/regulus/models/props/*.rrm compiled by tools/rrmodel.py props
; into ONE part with a directory, read by the spine AT THE DOOR into MODELS
; at RRP_OFF (above the TEXT and the console form's save-under, 17.12; MODELS
; grew 16 -> 28KB for it). R3D copies the blob a packet names into its GUEST
; SLOT (RRP_GUEST bytes of its bss) and converts it there, once an id.
RRP_FIRST       equ 16          ; the first prop id (ids 0..15 are R3D's own)
RRP_SHIP0       equ 30          ; (RR_ABI 58) the SHIP HULLS' first id
RRP_NSHIP       equ 19          ; ...wren pilgrim atlas lantern magpie cutter
                                ; picket frigate (rrmodel.PROP_IDS, 11.6.1),
                                ; then (RR_ABI 99, 11.6.2) bigbox prowler
                                ; warden jalopy talon dropvan mattock skip
                                ; jerrycan liner bulker
; MODELS IS SIZED TO WHAT IT HOLDS (REGULUS-SPEC 11.6.4, RR_ABI 120): the
; window and save-under region below RRP_OFF ends where the larger of them
; does - the topic window RRK_WIN + RRK_MAX (6,144 + 8,704) against the save-
; under NVP_SAVE + NVP_CMAX + the message slot (7,168 + 6,912) - and the PROPS
; arrive as a GROUP member (7.6), no loader's room. rrbudget FAILS a PROPS
; part past RRP_ROOM and VID an art stream past RR_ARTB_SIZE: the author
; grows the one that binds, by the paragraphs it needs, and MODELS with it
RRP_OFF         equ 13056       ; (14848 until the size pass, 17408 until RR_ABI 120) MODELS: the part's first byte - rrtext.py's TOPIC_WIN + TOPIC_MAX
RRP_ROOM        equ 9632        ; ...its bytes, in paragraphs: 9,627 used, every
                                ; blob PACKED (11.6.5; 14464 until RR_ABI 188's
                                ; one mesh a model, 11.6.6; 22400 until the size
                                ; pass, RRP_KB 23 until RR_ABI 120)
; THE COCKPIT'S ART BUFFER (REGULUS-SPEC 13.2.1, RR_ABI 41): past the PROPS'
; room, the picked ship's cockpit as VID's art stream - db the key (80h | the
; format << 3 | the ship: 0 none, MODELS is zeroed at launch), db 0, the
; stream - written by the run-entry composer, read by VID at every mode set,
; across doors: no module owns it, so no load zeroes it
RR_ARTB_OFF     equ RRP_OFF + RRP_ROOM
RR_ARTB_SIZE    equ 4736            ; the largest ship's stream (rrvidhud.inc
                                    ; asserts it: RP_ABUF 4,732 at RR_ABI
                                    ; 120), and its key (RR_ARTB_KB 5 until)
RR_ARTK_ON      equ 80h             ; a key's "holds one" bit
RRCK_ENTRY      equ 6               ; the run-entry composer (13.2.1, read
                                    ; into slot M4 at the door): its header's
                                    ; word, the entry's offset
RRCK_LENT       equ 5852h           ; ('RX') the home's first word while it is THE
                                    ; RUN'S RAM (13.2.2); 'RR' the composer
RRCK_LHEAD      equ 16              ; ...and the header the lender is kept off
RRCK_POLL       equ 8               ; ...and its SOUND POLL, written by the
                                    ; spine before every call: dw the sound-
                                    ; due word's offset, dw its segment (the
                                    ; spine's; 0: no poll), dd RRSV's entry
RR_MODELS_SIZE  equ RR_ARTB_OFF + RR_ARTB_SIZE ; MODELS' BYTES (a piece of THE
                                ; CARVE in paragraphs, REGULUS-SPEC 2.5; RR_MODELS_KB
                                ; 41 until the size pass): the TEXT, the window, the
                                ; PROPS' room, then the art buffer, to its end
%if RR_MODELS_SIZE & 15
 %error "MODELS is a whole number of paragraphs"
%endif
%if (RRP_OFF | RRP_ROOM) & 15
 %error "the PROPS and the art buffer start on paragraphs (rrgroup.py)"
%endif
RRP_GUEST       equ 352         ; a blob's bytes at most (R3D's guest slot: the largest prop, jalopy, 352 unpacked, the largest built-in model 290 - rrmodel.py PROP_GUEST; 720 until RR_ABI 188's one mesh a model, 1024 until the size pass)
RRP_SIZE        equ 4           ; dw the part's bytes (0: 'RRP', db 1)
RRP_COUNT       equ 6           ; db props in the directory
RRP_ID0         equ 7           ; db the first row's id (RRP_FIRST)
RRP_DIR         equ 8           ; RRP_COUNT rows of RRPD_SIZE, by id:
RRPD_OFF        equ 0           ;   dw the blob, from the part's first byte
RRPD_LEN        equ 2           ;   dw its PACKED bytes: an LZB stream of the model, <= RRP_GUEST unpacked (11.6.5)
RRPD_CLASS      equ 4           ;   db RRPC_*
RRPD_RADIUS     equ 5           ;   db its lattice radius
RRPD_BUMP       equ 6           ;   dw the simulation's bump (rrsim.MODEL_BUMP,
                                ;   a copy: the tick reads NAV's own table)
RRPD_SIZE       equ 8
RRPC_STATION    equ 0           ; the classes (docs/plans/completed/REGULUS-PROPS.md)
RRPC_GATE       equ 1
RRPC_ROCK       equ 2
RRPC_SHIP       equ 3
RRPC_SMALL      equ 4
; THE LIVERIES (RR_ABI 99, REGULUS-SPEC 11.6.3): the part's TRAILER - its
; last byte RRP_NLIV liveries, before it RRP_NLIV records of RRL_PAIRS x
; (db from material, db to material; 0FFh 0FFh unused), livery 1 first.
; R3D applies livery k's pairs to a model's faces as it converts it into the
; guest slot; an object names its livery in RRSO_LEVEL (RRSOL_LIV)
RRL_PAIRS       equ 4
RRL_COUNT       equ 6           ; the liveries the part carries (SETUP's L
                                ; cycles 0..this; t_regulus_model holds it)
RRL_SIZE        equ 8           ; (RRL_PAIRS x 2)
%if RRL_SIZE != RRL_PAIRS * 2
 %error "RRL_SIZE"
%endif

; --- SCENE's INSTRUMENT block (REGULUS-SPEC 13.1) ----------------------------
; The simulation's FRAME copies its values here every frame, raw: VID turns
; them into bars, text and the scanner and keeps its own caches, so the block
; carries no pixels and no strings. A zeroed block (no FLT) reads as "no
; values": every bar empty, no target. Lengths in half-metres like the sim's.
RRSI            equ 512         ; the block's offset in SCENE
RRSI_FLAGS      equ 0           ; db RRSIF_LIVE: a producer wrote it
RRSI_RESULT     equ 1           ; db rrsim's RES_* (0 fighting, 1 won, 2 lost,
                                ;    3 the enemy escaped, 4 the player did)
RRSI_MODEL      equ 2           ; db the enemy's RRMDL_*
RRSI_AI         equ 3           ; db the enemy's AI state (rrsim AI_*; 5 FLEE)
RRSI_SPEED      equ 4           ; dw the player's speed (signed), dw its max
RRSI_ENERGY     equ 8           ; dw energy, dw max
RRSI_SHIELD     equ 12          ; dw the player's shield, dw max
RRSI_HULL       equ 16          ; dw the player's hull, dw max
RRSI_ESHIELD    equ 20          ; dw the enemy's shield, dw max
RRSI_EHULL      equ 24          ; dw the enemy's hull, dw max
RRSI_RANGE      equ 28          ; dw the TRUE range (u16)
RRSI_POS        equ 30          ; 3 x dw the enemy relative to the player, the
                                ;    sim's frame: x right, y UP, z forward
RRSI_FAR        equ 36          ; dw ticks the contact has been past the break
RRSI_EVENTS     equ 38          ; dw the last tick's rrsim EV_* word
RRSI_SIZE       equ 40
RRSIF_LIVE      equ 1
RRSIF_NOTGT     equ 2           ; NO TARGET (RR_ABI 11): no enemy is present
                                ; (a SYSTEM flight's no-enemy flight, 17.7) -
                                ; the enemy's fields are 0, RRSI_MODEL 0FFh;
                                ; the cockpit's target side shows nothing
RRSIF_LOCAL     equ 4           ; with NOTGT (RR_ABI 19): RANGE and POS are the
                                ;   area's LOCAL OBJECT's (a station), true
                                ;   range - FLT writes it; NAV leaves them be
                                ; (RRSI_LNAME, the local object's NAME, was
                                ;   the enemy's shield and hull words until
                                ;   RR_ABI 50: with an enemy in contact beside
                                ;   a station FLT's words read as the strip's
                                ;   place. It is RRSX_LNAME now)
RRSIF_FIELD     equ 8           ; with NOTGT, no LOCAL (RR_ABI 22): RANGE and
                                ;   POS are thing 0's, a debris FIELD (RRSA's
                                ;   TK_FIELD) - the contact rule's third
                                ;   source; FLT writes it, NAV defers
RRSIF_POD       equ 16          ; with NOTGT and FIELD (RR_ABI 95, 13.5.1): the
                                ;   contact is a CARGO POD (a TK_POD thing),
                                ;   its own blip and the name POD
; THE NOTE (REGULUS-SPEC 15.5): the mode module's line for the cockpit's
; message slot, right after the block so VID compares and copies the two as
; one. SHL writes it; VID shows its text over every derived message while the
; serial is not zero, and redraws when the serial changes.
RRSI_NOTE       equ RRSI_SIZE   ; db a serial: 0 = no note
RRSI_NOTET      equ RRSI_SIZE + 2   ; up to RRSI_NOTEN characters, NUL-padded
RRSI_NOTEN      equ 20
RRSI_NOTESZ     equ 2 + RRSI_NOTEN
RRSI_NALARM     equ 40h         ; (RR_ABI 178, 15.5.1) RRSI_NOTE's serial with
                                ; bit 6 set and bit 7 clear: an ALARM note
                                ; (SHL's SAVE FAILED, RUN SAVE FAILED, NO
                                ; SYSTEM\APPDATA) - VID draws it in its alarm
                                ; combo. SHL's plain serials are 1..3Fh, its
                                ; alarms 41h..7Fh, NAV's 80h..FFh
RRSI_CONS       equ RRSI_SIZE + 1   ; db 1: the panel's CONSOLE form - the
                                ; COMPACT SCAN - owns the console's RIGHT
                                ; block (N6; 17.12.2): VID draws no
                                ; instrument in it (the last RP_NBLOCK of
                                ; its list, the urgent ones' last RP_NUNDER)
                                ; until it is 0 again.
                                ; Inside the block VID compares, so a change
                                ; is a pass that looks
; THE COMBAT EXTRAS (REGULUS-SPEC 13.1.1, RR_ABI 7), after the NOTE: FLT's
; FRAME writes them, raw, for what the cockpit will show - the ammunition, the
; lock, the flash of a hit on the player, and a COMM for the portraits and
; the taunts. Nothing reads them yet.
RRSX            equ RRSI + RRSI_SIZE + RRSI_NOTESZ  ; the block's offset in SCENE
RRSX_FLAGS      equ 0           ; db RRSIF_LIVE: a producer wrote it
RRSX_LOCK       equ 1           ; db the player's missile lock: 0 none, 1
                                ;    locking, 2 locked (fire)
RRSX_PAMMO      equ 2           ; db x 2: the player's rounds by mount (0 the
                                ;    primary, 1 the alt); 0FFh: on energy
RRSX_PFLARE     equ 4           ; db the player's flares
RRSX_EFLARE     equ 5           ; db the enemy's flares
RRSX_EAMMO      equ 6           ; db x 2: the enemy's rounds, as RRSX_PAMMO
RRSX_FEV        equ 8           ; dw rrsim EV_* of every tick since the last
RRSX_FEV2       equ 10          ; dw ...and EV2_*: packet, ORed (a one-tick
                                ;    event is never missed between frames)
RRSX_COMM       equ 12          ; db the last COMM (RRCM_*), 0 none yet
RRSX_COMMN      equ 13          ; db its serial: bumped with every new COMM
RRSX_PFLASH     equ 14          ; db frames left to flash the cockpit: the
                                ;    player was hit (shield or hull)
RRSX_WARN       equ 15          ; db RRSXW_*
RRSX_PLOCK      equ 16          ; db the lock's count, 0..RRSX_LOCKT
RRSX_LOCKT      equ 17          ; db rrsim LOCK_T: the count that locks
RRSX_ROUTE      equ 18          ; db the player's power ROUTING (RR_ABI 38,
                                ;    REGULUS-SPEC 19.2): 0 BAL, 1 SHD, 2 WPN -
                                ;    the cockpit's TS_ROUTE field
RRSX_PARM       equ 19          ; db the player's ARMOUR rating (RR_ABI 41,
                                ;    13.1.1): the cockpit's ARM gauge - FLT's
                                ;    FS_pstat armour, display data
RRSX_EARM       equ 20          ; db the target's (FS_estat: the tier's)
RRSX_TPILOT     equ 21          ; db THE TARGET'S PILOT (RR_ABI 43, REGULUS-SPEC
                                ;    13.5.2): RRPL_* - who is in the TGT well,
                                ;    0 NOBODY (no enemy). Positive, so a block
                                ;    nobody wrote (zeros) shows nobody
RRSX_GAUGE      equ 22          ; db THE SHARED GAUGE's source (RR_ABI 45,
                                ;    REGULUS-SPEC 13.3.1): RRGA_* - 0 none.
                                ;    FLT's FRAME writes the word (0, or its
                                ;    gauge weapon's); NAV's FRAME, after it in
                                ;    a SYSTEM's rows, puts the drive's over it
                                ;    by priority
RRSX_GVAL       equ 23          ; db its value, 0..255: the bar's length
RRSX_JFUEL      equ 24          ; db THE FUEL INSTRUMENTS (RR_ABI 50,
                                ;    REGULUS-SPEC 13.3.2): JUMP fuel held, in
                                ;    LANES (whole lanes the tank can pay for:
                                ;    the cockpit's filled pips)
RRSX_JCAP       equ 25          ;    db the jump tank's CAPACITY in lanes (the
                                ;    pips drawn, filled or empty; 0 none)
RRSX_SFUEL      equ 26          ;    db SUBSPACE fuel, 0..255 of the tank (the
                                ;    SUB bar's length)
RRSX_FUELF      equ 27          ;    db RRFU_*: the LOW states, RESERVED (the
                                ;    fuel wave F1 sets them; nothing draws them)
                                ; FLT's FRAME writes all four as FULL tanks of
                                ; the class's planned capacity (rrship JTANK);
                                ; NAV's FRAME, after it, will put the real
                                ; tanks over them (the fuel wave F1)
RRSX_LNAME      equ 28          ; 8 cells under RRSIF_LOCAL (RR_ABI 22; its
                                ;    own bytes since RR_ABI 50): the local
                                ;    object's NAME, space-padded - NAV writes
                                ;    it, VID's TGT well and the strip's
                                ;    SYSTEM - PLACE show it (13.5.1, 13.2)
RRSX_UTIL       equ 36          ; db THE UTILITY LAMPS (RR_ABI 79, REGULUS-
                                ;    SPEC 13.3.4): a nibble a slot, slot 0 the
                                ;    low - bits 0-2 the label (RRUL_*, 0 dark),
                                ;    bit 3 LIT (drawn inverse). FLT's FRAME
RRSX_UNOTE      equ 37          ; db a UTILITY NOTE (RRUN_*, 0 none): FLT's
                                ;    FRAME holds it FL_UNOTEN frames; VID's
                                ;    message line shows it over every other
RRSX_SIZE       equ 38
RRUL_MNT        equ 1           ; the lamps' labels: MNT (MANTLE ready), JAM
RRUL_JAM        equ 2           ;   (PORTCULLIS: LIT on, flashing with the
RRUL_BRN        equ 3           ;   runner outside the reach), BRN (COURSER:
RRUL_THS        equ 4           ;   LIT burning), THS (THISTLE ready), RPV
RRUL_RPV        equ 5           ;   (REPRIEVE armed)
RRUL_LIT        equ 8
RRUN_MANTLE     equ 1           ; the notes: MANTLE UP, JAMMER ON, JAMMER OFF,
RRUN_JAMON      equ 2           ;   THEY TURN TO FIGHT, THEY OUTRANGE YOU
RRUN_JAMOFF     equ 3           ;   (rrsim RRUN_TEXT; VID's vid_m11..)
RRUN_TURN       equ 4
RRUN_OUTRANGE   equ 5
RRUN_COUNT      equ 5
RRFU_JLOW       equ 1           ; jump fuel under FUEL["jlow"] (27.5: the dearest lane): the next
                                ;   lane is the LAST (12.2's `LAST LANE`)
RRFU_SLOW       equ 2           ; subspace fuel short of the SELECTED jump
RRGA_NONE       equ 0           ; the gauge's sources (the weapons plan 12.5),
RRGA_JMP        equ 1           ;   by priority: 1 the drive SPOOLING (NAV),
RRGA_DRW        equ 2           ;   2 the gauge weapon's DRAW (FLT, the
RRGA_HOT        equ 3           ;   weapons wave), its HEAT, 4 its heat
RRGA_HOTL       equ 4           ;   LOCKED, 3 the drive RECHARGING after a
RRGA_CHG        equ 5           ;   jump (NAV). Label JMP DRW HOT HOT CHG
; THE PILOTS (REGULUS-SPEC 12.8.1, 13.5.2, 21.8): a portrait and a line set,
; BY ID - tools/rrfac.py is the table: THE PILOT STORE's RFA (RRF_DIR) and
; the ART's voice (RRA_VOICE), each indexed by the id; an id past RRPL_N
; reads as RRPL_KRAG's
RRPL_NONE       equ 0           ; nobody: the TGT well's blank portrait
RRPL_N          equ 18          ; the pilots (tools/rrfac.py): 1..12 the
                                ;   factions' enemy pilots, 13..18 the player's
RRPL_VANCE      equ 13          ; ...the first player pilot: NEW RUN's card 0,
RRPL_NCARD      equ 6           ;   a run's RRRN_BG the card (13 + it)
%if RRA_VCOMP != (RRPL_N + 1) * 2 || RRPL_VANCE + RRPL_NCARD != RRPL_N + 1
 %error "the voice index and the pilot ids disagree (tools/rrfac.py)"
%endif
RRPL_KRAG       equ 1           ; a Skirmish's enemy, and SCALLYWAGS' first
RRSXW_MSL       equ 1           ; an enemy missile is chasing you
RRSXW_LOCK      equ 2           ; the enemy's seeker has locked on you
; COMMs, in the order FRAME prefers them (the first since the last packet):
RRCM_DEATH      equ 1           ; the player's ship destroyed
RRCM_KILL       equ 2           ; the enemy destroyed
RRCM_E_JUMP     equ 3           ; the enemy jumped out
RRCM_MSL_IN     equ 4           ; the enemy launched a missile at you
RRCM_E_FLEE     equ 5           ; the enemy broke off (FLEE)
RRCM_P_SHDOWN   equ 6           ; your shields went down
RRCM_E_SHDOWN   equ 7           ; its shields went down
RRCM_P_HURT     equ 8           ; you took a hull hit or a missile
RRCM_E_HURT     equ 9           ; it did
RRCM_DECOY      equ 10          ; a flare took a missile
; THE AREA THINGS (REGULUS-SPEC 12.10, RR_ABI 14), after RRSX: FLT's FRAME
; writes them, raw, every frame - the debris fields a kill leaves (later the
; cargo pods and wrecks), for a radar, a SALVAGE prompt and a cargo readout.
; The records are rrsim's thing table in its order (PACKED: RRSA_N live ones
; first; a record of kind 0 is empty). Nothing reads them yet.
RRSA            equ RRSX + RRSX_SIZE    ; the record's offset in SCENE (610)
RRSA_FLAGS      equ 0           ; db RRSIF_LIVE: a producer wrote it
RRSA_N          equ 1           ; db the live things, 0..RRSA_MAX
RRSA_THING      equ 2           ; RRSA_MAX x RRSAT_SIZE:
RRSAT_KIND      equ 0           ;   db rrsim TK_*: 0 none, 1 a debris FIELD
RRSAT_FLAGS     equ 1           ;   db rrsim TF_*: 1 SALV, 2 CARGO (rolled at
                                ;      the kill), 4 IN (the player inside it)
RRSAT_RANGE     equ 2           ;   dw its range, half-metres (phase 0's)
RRSAT_POS       equ 4           ;   3 x dw its place from the player, the
                                ;      sim's frame (x right, y UP, z ahead), hu
RRSAT_AGE       equ 10          ;   db ticks since it was born, to 255 (an
                                ;      explosion plays while < 48)
RRSAT_LOOT      equ 11          ;   db its contents handle: 0FFh none yet
RRSAT_SIZE      equ 12
RRSA_MAX        equ 2
RRSA_SIZE       equ RRSA_THING + RRSA_MAX * RRSAT_SIZE
RRSAF_SALV      equ 1           ; (rrsim TF_SALV, TF_CARGO, TF_IN)
RRSAF_CARGO     equ 2
RRSAF_IN        equ 4
%if RRSC_XEND > RRSI || RRSX + RRSX_SIZE > RR_SCENE_USED || RRSA + RRSA_SIZE > RR_SCENE_USED
 %error "rrabi: the INSTRUMENT block overlaps the packet or leaves SCENE"
%endif
%if RRSA + RRSA_SIZE > RRSNX
 %error "rrabi: the RRSA record runs into the NAV extension"
%endif

; --- the module header: offset 0 of every module (overall plan 4.4) ----------
RRH_MAGIC       equ 0           ; db 'RRM1'
RRH_ID          equ 4           ; db RRM_*
RRH_ABI         equ 5           ; db RR_ABI
RRH_SLOT        equ 6           ; db RRS_*: the slot it must be loaded into
RRH_NVERBS      equ 7           ; db verbs in the table at RRH_VERBS
RRH_IMAGE       equ 8           ; dw bytes of image (the part's length)
RRH_BSS         equ 10          ; dw bytes the loader zeroes after the image
RRH_DS          equ 12          ; dw WRITTEN BY THE SPINE: the module's own
                                ;    data segment (so code that borrowed DS
                                ;    can find its way home through ES or SS)
RRH_CTX         equ 14          ; dw offset of the context block (RRC_*)
RRH_VERBS       equ 16          ; dw near offsets, one per verb

; --- verbs -------------------------------------------------------------------
; 0..3 are every module's. 4.. belong to the SLOT CLASS: whichever module
; occupies a slot answers that slot's verbs, which is what lets a second
; engine take the W slots later. A verb is entered by FAR call and ends in
; RETF; REGULUS-SPEC 4 is its register contract.
RRV_INIT        equ 0           ; after every load. CF=1 = refuse (unloaded)
RRV_EXIT        equ 1           ; before the slot is reused or the game ends
RRV_INFO        equ 2           ; out AX = the module's own version word
RRV_SELFTEST    equ 3           ; out CF=0 passed; CF=1, AX = the first failure
RRV_FIRST       equ 4           ; the first slot-class verb

RRV_V_PRESENT   equ 4           ; V: COMPOSE's dirty list -> the card
RRV_V_HUD       equ 5           ; V: at most one instrument (Wave 0: nothing)
RRV_V_PICK      equ 6           ; V: AX = FSX caps mask, DX = VID_* kind, CX =
                                ;    the attempt (0, 1, ..) -> AL = an FSXM_*
                                ;    id to try; CF=1 = no more candidates
RRV_V_SETUP     equ 7           ; V: the mode is set. DX:SI -> the kernel's
                                ;    FSI_* block (read-only, far). Fills
                                ;    RRC_GEOM in ITS OWN context; the spine
                                ;    copies that record to every module
RRV_V_OPTS      equ 8           ; V: the options changed (REGULUS-SPEC 5.4:
                                ;    RRO_NOFACE, the portraits and the comms)
RRV_V_PANEL     equ 9           ; V: RESERVED (REGULUS-SPEC 17.12) - the
                                ;    console form of the panel, if V.HUD
                                ;    cannot carry it. No V answers it yet
RRV_V_HELD      equ 10          ; V: the HUD under a HELD view (HOLD,
                                ;    STATION; RR_ABI 82, REGULUS-SPEC 19.13):
                                ;    every page at once, nothing flipped, the
                                ;    message line left to the screen
RRV_W1_TICK     equ 4           ; W1: one simulation tick. AX = the input word
RRV_W1_FRAME    equ 5           ; W1: write the SCENE packet
RRV_W1_OPTS     equ 6           ; W1: the options changed (REGULUS-SPEC 5.4)
RRV_W2_DRAW     equ 4           ; W2: SCENE -> COMPOSE and its dirty list
RRV_S_SERVICE   equ 4           ; S: AX = rate periods since the last call,
                                ;    all of them -> AX = periods it may sleep
                                ;    through (REGULUS-SPEC 14.2)
RRV_S_HUSH      equ 5           ; S: every voice keyed off - a gap nothing
                                ;    can service through follows
RRV_S_OPTS      equ 6           ; S: the options changed (REGULUS-SPEC 5.4)
RRV_X1_TAP      equ 4           ; X1: AL = the tap (RRT_*), AH = the stage
                                ;    (slot << 4 | verb) after a stage, else
                                ;    0; SI = low, DI = high word of the PIT
                                ;    counts since X1's previous tap returned,
                                ;    less the sound service's; CX = the sound
                                ;    service's counts (REGULUS-SPEC 9)
RRV_M_TICK      equ 4           ; M1, M2: one tick of a mode module. AX = input
RRV_M_FRAME     equ 5           ; M1, M2: draw
RRV_NAV_XJT     equ 6           ; NAV (M2): no row calls it - its word is
                                ; THE EXPORTS' jump table (REGULUS-SPEC
                                ; 17.21.1), what rr_bindall writes into
                                ; RRC_LNAV; SCR's verb 6 is a pad, so that
                                ; both lay rr_ctx at NVX_CTX
RRV_STN_XJT     equ 6           ; STN (M4): no row calls it - its word is
                                ; THE EXPORTS' jump table (REGULUS-SPEC
                                ; 12.7.13.1), what rr_bindall writes into
                                ; RRC_LSTN; FLT's verb 6 is its OPTS, so both
                                ; lay rr_ctx at NVX_CTX
RRV_SCR_XJT     equ 6           ; SCR (M3): THE PRICE ENGINE's jump table
                                ; (REGULUS-SPEC 28.14), what rr_bindall
                                ; writes into RRC_LSCR
%if RRV_STN_XJT != RRV_NAV_XJT || RRV_SCR_XJT != RRV_NAV_XJT
 %error "rrabi: the spine's rr_blink reads one verb's word for every link"
%endif
NVX_CTX         equ RRH_VERBS + 7 * 2   ; (rrnavx.inc checks NAV's and SCR's)
RRFLT_PRESETS   equ NVX_CTX + RRC_SIZE  ; in FLT's image, right after its
                                ; context block: dw fs_pship0, dw fs_eship0 -
                                ; the presets' offsets, each FSS_SIZE a class
                                ; (REGULUS-SPEC 3.2; rrflt.asm checks it)

; --- the taps (X1's RRV_X1_TAP, AX) ------------------------------------------
RRT_TICK_IN     equ 0           ; before a tick's stages (the input is sampled)
RRT_TICK_OUT    equ 1           ; after them
RRT_STAGE       equ 2           ; 2 + n: after the n'th FRAME stage of the mode
RRT_FRAME_END   equ 15          ; after the last one: mailbox time

; --- the adapter geometry record (RRC_GEOM, RRG_SIZE bytes) ------------------
; Filled by VID at RRV_V_SETUP, copied by the spine into every context block.
; EVERYTHING the renderer knows about the adapter is here: the simulation
; never reads it (overall plan 6.1).
RRG_MODE        equ 0           ; db the FSXM_* id; RRG_NOMODE = none set yet
RRG_FMT         equ 1           ; db RRF_*: how a COMPOSE byte becomes pixels
RRG_FLAGS       equ 2           ; db RRGF_*
RRG_GEN         equ 3           ; db bumped at every mode set: a module that
                                ;    derives tables from this record compares
RRG_VSEG        equ 4           ; dw the card's frame buffer segment
RRG_SW          equ 6           ; dw the screen, pixels
RRG_SH          equ 8           ; dw
RRG_SSTRIDE     equ 10          ; dw card bytes a row (a bank row)
RRG_VX          equ 12          ; dw the 3D view's origin on the screen, pixels
RRG_VY          equ 14          ; dw   (VX is on a card byte)
RRG_VW          equ 16          ; dw the view, pixels
RRG_VH          equ 18          ; dw the view, rows
RRG_VSTRIDE     equ 20          ; dw COMPOSE bytes a view row (no banks)
RRG_FX          equ 22          ; dw focal length in x, pixels
RRG_FY          equ 24          ; dw ...and in y: FY/FX is the pixel aspect
RRG_VXB         equ 26          ; dw VX in card bytes from the row's start
RRG_BANKS       equ 28          ; db interleaved banks of the card (1 linear)
RRG_PAGES       equ 29          ; db display pages the kernel reported
RRG_VSEG1       equ 30          ; dw the SECOND display page's SEGMENT when the
                                ;    mode presents by flipping (RRGF_FLIP), 0 =
                                ;    one page: whatever draws on the card OUTSIDE
                                ;    the view draws at RRG_VSEG and at this. Never
                                ;    RRG_VSEG + a step: VP asks the spine for it
                                ;    (RRSV_SEGAT), a selector under kern_mega's
                                ;    protected mode (REGULUS-SPEC 3 rule 4, 8.3)
RRG_SIZE        equ 32

RRG_NOMODE      equ 0xFF
RRF_1BPP        equ 1           ; 8 pixels a byte, bit 7 leftmost (Hercules)
RRF_2BPP        equ 2           ; 4 pixels a byte, bits 7-6 leftmost (CGA)
RRF_PLANAR16    equ 4           ; 8 pixels a byte, 4 planes (mode 0Dh): NO
                                ; COMPOSE pixels. R3D draws straight into the
                                ; hidden page (RRD_HSEG), VP flips to it
                                ; (REGULUS-SPEC 8.3). RRG_VSTRIDE is the CARD's
                                ; stride and RRG_VXB the view's byte in a row
RRGF_FLIP       equ 1           ; presents by page flip (VP's mode 0Dh)
RRGF_VGA        equ 2           ; the card has write mode 3 and a DAC (a VGA;
                                ; clear on an EGA: bit mask writes, palette regs)

; THE PLANAR GRAPHICS CONTROLLER'S RESTING STATE (REGULUS-SPEC 8.3): between
; verbs, write mode 0, read mode 0, set/reset disabled, the bit mask FFh and
; the map mask 0Fh - so a plain byte written to the card is that byte on all
; four planes (colour 15, white, where a bit is set). A verb that changes it
; puts it back before it returns.

; --- COMPOSE: the dirty list, then the pixels --------------------------------
; The renderer REWRITES the list every frame (it is not appended to across
; frames); VID copies each listed rectangle and byte to the card and leaves
; the list alone. Coordinates are in the VIEW: x in COMPOSE BYTES, y in rows.
RRD_NRECT       equ 0           ; db rectangles in RRD_RECT, 0..RRD_MAXRECT,
RRDN_ILACE      equ 0x80        ;   | this when its LAST ones are interlaced
                                ;   (RRDR_ILACE): the list's door to VID's
                                ;   interlaced pass - a whole list never tests
RRD_NDUST       equ 1           ; db single bytes in RRD_DUST, 0..RRD_MAXDUST
RRD_RECT        equ 2           ; RRD_MAXRECT x (db xb, db y, db wb, db h)
RRDR_ILACE      equ 0x80        ; in a rectangle's wb: INTERLACED - copy its
                                ; rows y, y + 2, ... (h of them, y even): the
                                ; backdrop's under RRSF_ILACE (REGULUS-SPEC 8.2)
RRD_MAXRECT     equ 22          ; R3D: 3 slots x (this frame's, last frame's)
RRD_DUST        equ RRD_RECT + RRD_MAXRECT * 4      ; RRD_MAXDUST x (db xb, db y)
RRD_MAXDUST     equ 80          ; R3D: 40 bytes this frame (the dust, then the
                                ; debris fields' pieces, 12.10.7) + 40 last
RRD_NLRECT      equ 250         ; db rectangles in RRD_LRECT, 0..RRD_MAXLRECT
RRD_HSEG        equ 252         ; a PAGED mode only (VP's, VID's Hercules pages:
                                ; no list, no pixels): dw the
                                ; segment of the HIDDEN page, VP's to write - R3D
                                ; draws there; and db R3D drew into it this frame
RRD_DREW        equ 254         ; (VP flips to it at PRESENT only then)
RRD_LRECT       equ 256         ; RRD_MAXLRECT x (db xb, db y, db wb, db h): the
RRD_MAXLRECT    equ 255         ; lines', marks', streaks' and markers' pieces
                                ; (8 x 8 + 4 + 12 x 4 + 8 a frame, two frames:
                                ; 248 - REGULUS-SPEC 17.9), BEFORE the pixels
                                ; since the size pass (REGULUS-SPEC 8.2.1: at
                                ; 0x3800 after them they left 2.4-5.9KB of
                                ; nothing between); RRD_NLRECT is a byte
RR_COMP_PIX     equ RRD_LRECT + RRD_MAXLRECT * 4    ; view row y starts at
                                ; RR_COMP_PIX + y * RRG_VSTRIDE (1,276)
RRD_FRAME1      equ 56 * 208 + 2 ; the most pixel bytes a COMPOSING format's
RRD_FRAME2      equ 64 * 128 + 2 ; view holds (tools/rrtables.py's geometry
                                ; rows, R3D's R3_WMAX x R3_HMAX), and a word
                                ; erase's odd byte: COMPOSE is RR_COMP_PIX +
                                ; this on a machine whose R3D composes (R3D
                                ; refuses a view past it; tools/rrbudget.py)
%if RRD_DUST + RRD_MAXDUST * 2 > RRD_NLRECT || RRD_DREW >= RRD_LRECT || RRD_HSEG <= RRD_NLRECT
 %error "rrabi: the dirty list runs into the lines' pieces"
%endif
%if RR_COMP_PIX + RRD_FRAME1 > RR_COMPOSE_KB * 1024 || RR_COMP_PIX + RRD_FRAME2 > RR_COMPOSE_KB * 1024
 %error "rrabi: the pixels run past COMPOSE"
%endif

; --- the context block (RRH_CTX -> RRC_SIZE bytes, zeros in the image) -------
RRC_STATE       equ 0           ; dw segment of STATE
RRC_SCENE       equ 2           ; dw segment of SCENE
RRC_COMPOSE     equ 4           ; dw segment of COMPOSE
RRC_TABLES      equ 6           ; dw segment of TABLES
RRC_MODELS      equ 8           ; dw segment of MODELS
RRC_SVC         equ 10          ; dd the spine's service entry (offset, segment)
RRC_SDS         equ 14          ; dw the spine's data segment: RR_SVC pushes it
RRC_GEOM        equ 16          ; RRG_SIZE bytes: the adapter geometry record
RRC_LNAV        equ RRC_GEOM + RRG_SIZE ; THE LINK TO NAV (RR_ABI 145,
                                ; REGULUS-SPEC 17.21.1): dw its exports' jump
                                ; table (NAV's verb 6), dw NAV's CODE segment,
                                ; dw its DATA segment - written from the IMAGE
                                ; (slot M2's header RRH_ID NAV's, not rr_sres:
                                ; RRMB_EVICT leaves it whole), not
                                ; from the occupant: SCR calls NAV in a
                                ; Skirmish's scan, where NAV is resident and
                                ; not loaded. 0:0:0 while M2 holds no NAV.
                                ; (RRC_STC, a dd before it, RR_ABI 124-145:
                                ; THE STATION CORE's far entry, gone with STC
                                ; into STN - REGULUS-SPEC 19.13.4)
RRC_LSTN        equ RRC_LNAV + 6 ; THE LINK TO STN (RR_ABI 147,
                                ; REGULUS-SPEC 12.7.13.1): dw its exports' jump
                                ; table (STN's verb 6), dw STN's CODE segment,
                                ; dw its DATA segment - from the IMAGE (slot M4
                                ; holding STN's, its RRH_ID), as RRC_LNAV:
                                ; FLT derives a CONTINUE's ship before the first
                                ; hold loads STN. Row 0 is called through the
                                ; link's first two words, a far pointer
RRC_LFLT        equ RRC_LSTN + 6 ; dw FLT'S DATA SEGMENT (RR_ABI 147, the
                                ; plan's H2, REGULUS-SPEC 3.2): slot W1's while
                                ; it holds FLT's image (RRH_ID), 0 else - SHL
                                ; reads the class presets out of FLT's image
                                ; (RRFLT_PRESETS), never a copy of its own
RRC_LSCR        equ RRC_LFLT + 2 ; THE LINK TO SCR (RR_ABI 167, REGULUS-SPEC
                                ; 28.14): dw its exports' jump table (SCR's
                                ; verb 6, THE PRICE ENGINE), dw SCR's CODE
                                ; segment, dw its DATA segment - from the IMAGE
                                ; (slot M3 holding SCR's, its RRH_ID), as
                                ; RRC_LNAV: STN far-calls the engine
RRC_SIZE        equ RRC_LSCR + 6
%if RRC_STATE != RRSEG_STATE * 2 || RRC_MODELS != RRSEG_MODELS * 2
 %error "rrabi: the context block's segment words are in RRSEG_* order"
%endif

; --- spine services (RR_SVC n; REGULUS-SPEC 5) -------------------------------
; A service keeps every register but AX and the flags, and its own outputs.
RRSV_FREAD      equ 0           ; DS:SI = a NUL 8.3 name, ES:DI = a buffer, CX
                                ;   = its bytes -> CF=0 AX = bytes read (the
                                ;   whole file); CF=1 AX = FERR_*
RRSV_FWRITE     equ 1           ; DS:SI = a name, ES:DI = bytes, CX = count:
                                ;   creates or replaces. CF=1 AX = FERR_*
RRSV_MODREQ     equ 2           ; AL = a module id to load into its slot, or
                                ;   RRQ_UNLOAD | a slot. QUEUED: done between
                                ;   frames. CF=1 = the queue is full. A module
                                ;   already in its slot is no request (19);
                                ;   one not cached is a RETURN DOOR
RRSV_MODEREQ    equ 3           ; AL = a mode row. Queued likewise
RRSV_TONE       equ 4           ; BX = Hz (0 = off), CX = ticks (0 = until off)
RRSV_RAND       equ 5           ; -> AX: random, STIRRED by the bracket's clock
                                ;   and the boot's ticks (18.17). Never feeds
                                ;   STATE but as a CHOICE written there - NEW
                                ;   RUN's galaxy seed (2026-12-13)
RRSV_TRACE      equ 6           ; BX = a word, left in the debug block
RRSV_PANIC      equ 7           ; AL = an RRE_* (or the module's own, 0x80+):
                                ;   recorded, and the game leaves the bracket
RRSV_QUIT       equ 8           ; leave the bracket after this frame
RRSV_GLYPHS     equ 9           ; RETIRED (RR_ABI 34): answers CF=1. The
                                ;   glyphs are in TABLES at RR_GLYPH_OFF,
                                ;   taken once at the door (REGULUS-SPEC 13.4)
RRSV_SNDINFO    equ 10          ; -> AL = RRSNI_*, AH = the chip (SND_OPL2 /
                                ;   SND_OPL3) when RRSNI_FM. No kernel call: the
                                ;   spine asked at the door (REGULUS-SPEC 14.1)
RRSV_FMCLAIM    equ 11          ; the FM chip's channels 0..7 (OPL2 mode) for
                                ;   the game -> CF=0 AL = RRSNI_*; CF=1 refused
                                ;   (no chip, somebody else's, or a real-mode
                                ;   bracket on kern_mega). Ask it at INIT: the
                                ;   door is where it works everywhere
RRSV_FMREL      equ 12          ; every channel off and the chip given back.
                                ;   The spine also does it after the bracket
RRSV_OPLW       equ 13          ; DS:SI -> CX {register, value} pairs: ONE
                                ;   SNDV_OPLW (SPEC.md 34.12) -> AX = pairs
                                ;   written; CF=1 AX = SNDE_* (no claim)
RRSV_SNDWAKE    equ 14          ; BL = an RRSEG_* (0FFh none), DI = an offset:
                                ;   slot S's WAKE WORD - while it is zero the
                                ;   spine may skip the calls SERVICE said it
                                ;   could sleep through (REGULUS-SPEC 14.2)
RRSV_KEY        equ 15          ; -> AX = the next key the frames took from the
                                ;   BIOS ring (int 16h's AX), 0 = none. Each MODE
                                ;   SLOT has its own place in the queue (the
                                ;   caller is told by its DS): M1, M3 and M4 each
                                ;   see every key once. The queue is the mode's
                                ;   OWNER slot's to empty (M1; M3 under
                                ;   RRMF_KEYM3, M4 under RRMF_KEYM4): the
                                ;   other reads what is there in its own stage of
                                ;   the frame. Only in a mode with RRMF_KEYS
RRSV_SETINP     equ 16          ; BX = the input word every later TICK stage of
                                ;   this tick receives (a recording's, played)
RRSV_INFO       equ 17          ; -> AX = the offset of the spine's INFO
                                ;   record (RRI_*) in its segment (RRC_SDS)
RRI_FREE        equ 0           ; dw the heap's free paragraphs, at the door
RRI_LARGE       equ 2           ; dw ...and its largest claim
RRI_KIND        equ 4           ; db the VID_* kind
RRI_SND         equ 5           ; db RRSNI_* (the spine's rr_sndf)
RRI_FM          equ 6           ; db SND_OPL2 / SND_OPL3
RRI_TDBG        equ 8           ; dd PIT counts X1's tap verb has taken (the
                                ;   spine adds, X1 clears)
RRI_CPARA       equ 12          ; dw 0 (the module cache's fill until RR_ABI 70)
RRI_CREAD       equ 14          ; dw module parts read off the disk since launch
RRI_CLOAD       equ 16          ; dw 0 (a copy out of the cache until RR_ABI 70)
RRI_CMISS       equ 18          ; dw loads it could not, inside a bracket: each
                                ;   a RETURN DOOR (REGULUS-SPEC 7.4)
RRI_CEVICT      equ 20          ; dw resident images forgotten (RRMB_EVICT)
RRI_DOORS       equ 22          ; dw brackets entered since launch
RRI_CRES        equ 24          ; dw loads a RESIDENT image answered: no
                                ;   copy, no read (REGULUS-SPEC 7.4, RR_ABI 34)
RRI_TOPIC       equ 26          ; db the TOPIC the window holds (RRK_*, 0
                                ;   none: REGULUS-SPEC 19.11, RR_ABI 55)
RRI_TREAD       equ 27          ; db topic parts read since launch (wraps)
RRI_TOK         equ 28          ; db THE TOPIC STORE's: a bit a topic it holds
                                ;   (ids 1-8: the spine's rr_tokb's first byte,
                                ;   mirrored for a host - 19.11.5)
RRI_TCOPY       equ 29          ; db copies out of it into the window (wraps)
RRI_TSSEG       equ 30          ; dw its segment (a host reads the store there)
RRI_SIZE        equ 32
RRSV_PAGE       equ 18          ; AL = a display page: OSAPI_FSX_PAGE (it waits
                                ;   for the retrace that latches it). CF=1 refused.
                                ;   AL | RRP_NOW: no wait - selected, and on a
                                ;   CRTC latched at the next retrace: RRSV_LATCH
                                ;   before drawing on the page left
RRSV_SEGAT      equ 19          ; BX = a segment (the card's), CX = paragraphs
                                ;   -> AX = a segment based there: the sum on a
                                ;   real-mode kernel and in a real-mode bracket,
                                ;   the spine's ONE window re-aimed under kern_mega's
                                ;   protected mode (so one is live at a time). CF=1
                                ;   none
RRSV_SNDPOLL    equ 20          ; the sound service point, from a module's long
                                ;   loop: through RR_SNDPOLL, never bare
RRSV_OPTSET     equ 21          ; BX = an option (RRO_*), AL = its value: the
                                ;   record at RR_OPT_OFF changed, RRO_GEN bumped,
                                ;   kept for the file at the bracket's exit
RRSV_LATCH      equ 22          ; the last RRP_NOW flip has LATCHED: returns at
                                ;   once when it has (the spine's prediction from
                                ;   the retrace it measured), else waits for the
                                ;   retrace. No flip pending: at once
RRSV_SNDCUE     equ 23          ; AL = a CUE (RRCUE_*): slot S is told one
                                ;   (its control block's RRSNC_CUE) and woken at
                                ;   the next service point - a key's answer is
                                ;   never a sleep late (REGULUS-SPEC 14.3). No
                                ;   slot S: nothing. COSMETIC: no state moves
RRSV_RUN        equ 24          ; AL = an RRRQ_*, on the SELECTED slot
                                ;   (RRO_SLOT), a file REGULUSn.SAV
                                ;   (REGULUS-SPEC 19.7.4): SAVE, END, NEW and
                                ;   ABANDON pack STATE's RUN block into the
                                ;   slot's record and write its file (CF=0
                                ;   AX 0 or RRSV_DEFER; CF=1 AX FERR_*);
                                ;   CONT: a LIVE slot's run into STATE (CF=0
                                ;   AX = the galaxy seed; CF=1 none, or not
                                ;   read); SEL: DL = the slot 1..9 selected,
                                ;   nothing read or written; DEL: its file
                                ;   deleted; LOAD: its file read
RRSV_TOPIC      equ 25          ; AL = a TOPIC (RRK_*): CF=0 the window holds
                                ;   it; CF=1 not - and with DL a LANDING byte
                                ;   (not 0) inside the bracket, THE RETURN DOOR
                                ;   is asked, which reads it (REGULUS-SPEC
                                ;   19.11.2, RR_ABI 56). AL = 0: AX = the
                                ;   landing kept, cleared (the caller's INIT)
RRSV_TENTRY     equ 26          ; AL = a TOPIC (RRK_*), BL = a kind, BH = an
                                ;   id, ES:DI -> a room of CX bytes: CF=0 CX =
                                ;   the entry's bytes, copied there out of THE
                                ;   STORE (no read, any bracket); CF=1 the store
                                ;   has no such topic or entry, or it is longer
                                ;   than the room (REGULUS-SPEC 19.11.3, RR_ABI 102)
RRSV_PAUSE      equ 27          ; AL = 1: PAUSE - RRDF_PAUSE set, SND's HUSH;
                                ;   AL = 0: resume (REGULUS-SPEC 19.12.2). A
                                ;   mode change resumes by itself
RRSV_FLUSH      equ 28          ; a write kept for the bracket's exit
                                ;   (RRSV_DEFER) wanted NOW: CF=0 none kept;
                                ;   CF=1 the return door after this frame,
                                ;   which writes it first (REGULUS-SPEC 15.4.1)
RRSV_UNLZB      equ 29          ; DS:SI -> an LZB stream of CX bytes (the
                                ;   caller's own image: rrpack.py's) -> ES:DI,
                                ;   unpacked by the spine's rr_unlzb; DI past
                                ;   the last byte. No read, any bracket, any
                                ;   kernel; the room is the caller's to know
                                ;   (REGULUS-SPEC 19.11.6, RR_ABI 122)
RRSV_RUNRAM     equ 30          ; THE RUN'S RAM (REGULUS-SPEC 13.2.2): in a
                                ;   run (RRSNF_RUN) whose cockpit the art buffer
                                ;   holds, CF=0 ES:DI -> the composer's home
                                ;   past its header, CX its bytes, AL = 1 lent
                                ;   before and as it was left, 0 fresh; CF=1
                                ;   not in a run, or its cockpit not composed.
                                ;   No read, any bracket; ask again after a door.
                                ;   BX: the LEAST machine's bytes of it (RR_ABI
                                ;   133, 23.14.1: every card loads the same sets)
                                ;   - RR_ABI 189, 23.20: CX the same (RRE_ESEG
                                ;   less the head, every machine) and DX THE
                                ;   MISSION SEGMENT (RRE_MSEG bytes behind it)
RRSV_ENCRD      equ 31          ; THE ENCOUNTER SETS' READ (REGULUS-SPEC 23.14.3):
                                ;   ES:DI -> THE RUN'S RAM's head ('EN', its list
                                ;   of CX rows: dw where, dw bytes, dd the set's
                                ;   offset in REGULUS.ENC), BX a staging offset
                                ;   past everything (a set and 1KB of room) -
                                ;   since RR_ABI 182 the END of the room is
                                ;   what is read (BX + ENC_STAGE): the read is
                                ;   COALESCED in file order into everything
                                ;   behind the sets (23.19.13), each set then
                                ;   moved to its place, THE BASE unpacked
                                ;   at RRE_HBASE if not 0 (23.15.2), the head's state
                                ;   RRES_READ (RRES_BAD a refused read). A
                                ;   real-mode bracket: AX = RRSV_DEFER, the
                                ;   state RRES_ASKED until the door reads it
RRSV_COUNT      equ 32
RRES_ASKED      equ 1           ; THE RUN'S RAM's head state (23.14.3): read asked
RRES_READY      equ 2           ;   ...the pool table built (NAV)
RRES_BAD        equ 3           ;   ...a read refused: no encounters this run
RRES_READ       equ 4           ;   ...the sets in, the table not yet built
RRE_HSTATE      equ 6           ; (the head's state byte)
RRE_HLIST       equ 16          ; (the head's size: the list follows)
RRE_HBASE       equ 12          ; (dw THE BASE's place, 0 none - 23.15.2: NAV
                                ;   writes it with the list, the spine's read
                                ;   unpacks the first row's set's one chunk
                                ;   there, RRK_ENC's open copies it in front
                                ;   of the chunk in the topic window)
RRE_BASE        equ 4096        ; THE BASE's bytes, unpacked (rrenc.BASE_BYTES)
RRE_ESEG        equ 36864       ; (23.20) THE RUN'S RAM's HOME, the encounter
                                ;   segment: its bytes on the least machine,
                                ;   the lender's head included (rrbudget's
                                ;   RUNRAM_E; RR_RUNRAM_LEAST is 16 less)
RRE_MSEG        equ 55296       ; (23.20) THE MISSION SEGMENT's bytes, at the
                                ;   home's paragraph + RRE_ESEG / 16 on every
                                ;   machine - THE ONE CONSTANT to raise it (to
                                ;   65536 at most); the build stops when the
                                ;   pack's mission region does not fit
RRE_MPLACE      equ 512         ; (23.20) the mission region's place in it: its
                                ;   sets at RRE_MPLACE + their offset in the
                                ;   region (a read's head slack, < 512, below)
RRE_MSEGB       equ 1           ; (23.20) a pool row's record / set word, a
                                ;   read list row's place: bit 0 THE MISSION
                                ;   SEGMENT (every place is even)
RRE_ECHKM       equ 8000h       ; (23.20) RRNV_ECHK's packed word: the chunk
                                ;   is in THE MISSION SEGMENT
RRK_ENC         equ 0FEh        ; RRSV_TOPIC's THE ENCOUNTER'S CHUNK (23.14.4):
                                ;   STATE's NAV block RRNV_ECHK (dw the chunk's
                                ;   offset in THE RUN'S RAM, dw packed, dw
                                ;   unpacked) into MODELS' topic window - behind
                                ;   THE BASE, then moved down to RRK_WIN (23.15.3) - and
                                ;   RRI_TOPIC while it holds one. No read, any
                                ;   bracket; CF=1 no run's RAM
RRNV_ECHK       equ 150         ; NAV block: the chunk descriptor (NE + 16; 148 until RR_ABI 175)
RRRQ_SAVE       equ 0           ;   the state from the block's flags; META
                                ;   as the record holds it
RRRQ_END        equ 1           ;   ES:DI -> the slot's new META (64 bytes,
                                ;   SHL's: the award paid), then as SAVE
RRRQ_CONT       equ 2
RRRQ_SEL        equ 3
RRRQ_DEL        equ 4
RRRQ_NEW        equ 5           ;   ES:DI -> the new pilot's META: as END
                                ;   (the slot's first LIVE write)
RRRQ_ABANDON    equ 6           ;   ES:DI -> META: as END, state ABANDONED,
                                ;   the record's node name kept
RRRQ_META       equ 7           ;   (RR_ABI 93, 15.10) ES:DI -> the slot's
                                ;   META: copied into its record (one the
                                ;   fence kept; an EMPTY or BAD slot's a
                                ;   FRESH one made, RR_ABI 197; a FILE or
                                ;   ERR slot's CF=1), the record's sum
                                ;   made again; DL bit 0: written (else in
                                ;   memory only - NEW RUN's first save, or
                                ;   the pages' Esc, writes it). The record's
                                ;   run is untouched
RRRQ_LOAD       equ 8           ;   (RR_ABI 129, 19.7.4) the slot's file read
                                ;   and fenced when its RRSW_* is FILE or
                                ;   ERR: CF=0 AX 0 nothing read, 1 read (the
                                ;   box changed), RRSV_DEFER the return door
                                ;   reads it; CF=1 AX FERR_* the read failed
                                ;   (RRSW_ERR)
RRCUE_NODEST    equ 1           ; RRSV_SNDCUE's cues: NAV's REFUSALS by their
RRCUE_JAMMED    equ 2           ;   own number (rrnav.py RF_*, 17.6) - NO
RRCUE_CHARGING  equ 3           ;   DESTINATION, DRIVE JAMMED, DRIVE CHARGING,
RRCUE_THERE     equ 4           ;   ALREADY THERE, NAV OFFLINE, a choice not
RRCUE_OFFLINE   equ 5           ;   FUEL SKIMMED (RR_ABI 173, 17.6.1: NO
RRCUE_SKIM      equ 6           ;   CREDITS YET's number until then, retired
RRCUE_NOREPLY   equ 7           ;   silent), NO REPLY
RRCUE_N         equ 7           ; ...the last
RRP_NOW         equ 80h         ; RRSV_PAGE's AL bit 7: OSAPI_FSX_PAGE's FSXP_NOW
RRSV_DEFER      equ 0FFFFh      ; RRSV_FWRITE's CF=0 AX: inside a real-mode
                                ;   bracket on kern_mega - written at its exit
RRSNI_TONE       equ 1           ; RRSV_SNDINFO: the speaker's tone service
RRSNI_FM         equ 2           ;   a SOUND.DRV with an FM chip is loaded
RRSNI_FMUP       equ 4           ;   ...and the game holds it (RRSV_FMCLAIM)
RRSNI_SPKMUS     equ 8           ;   the mode in force lets the SPEAKER play
                                ;   music (it never may over an effect)
RR_GLYPH_FIRST  equ 32
RR_GLYPH_LAST   equ 95          ; upper case, digits, punctuation
RR_GLYPH_BYTES  equ 512
; THE GLYPHS ARE HELD ONCE (REGULUS-SPEC 13.4, RR_ABI 34): the spine copies
; OSAPI_FONT_GLYPHS' table for RR_GLYPH_FIRST..LAST into TABLES' last 512
; bytes at every door, after the ART (whose read needs that room while it
; runs; zeros when the kernel has none: blank text). Until RR_ABI 34 VID,
; SHL, SCR and DBG each copied them into their own bss, four copies
RR_GLYPH_OFF    equ RR_TABLES_KB * 1024 - RR_GLYPH_BYTES
; RR_GLYPH8 buf - a module's near proc rr_glyph8: AX = a glyph's offset
; (index x 8) -> SI = `buf`, its eight rows copied out of TABLES into the
; module's own 8-byte `buf`, for a loop whose DS and ES are both taken (DS
; its tables, ES the card). Keeps every other register.
%macro RR_GLYPH8 1
rr_glyph8:
    push cx
    push di
    push es
    push ds
    push ds
    pop es
    mov di, %1
    mov si, ax
    add si, RR_GLYPH_OFF
    mov ds, [rr_ctx + RRC_TABLES]
    mov cx, RR_GLYPH8_W
    cld
    rep movsw
    pop ds
    pop es
    pop di
    pop cx
    mov si, %1
    ret
%endmacro
RR_GLYPH8_W     equ 4
RRQ_UNLOAD      equ 0x80

; --- SND's control block (REGULUS-SPEC 14.4): RRSNC_SIZE bytes right after
; SND's context block, so a host finds it at RRDB_SLOTSEG[RRS_S]:RRH_CTX +
; RRC_SIZE with no symbol map. The host writes RRSNC_REQ and RRSNC_FLAGS; the
; rest are SND's to write.
RRSNC_REQ       equ 0           ; db a song to play (SONG_*), 0FEh = none, or
                                ;    0FFh = no request (SND sets it back)
RRSNC_FXREQ     equ 1           ; db an effect to start (SFX_*), 0FFh none:
                                ;    the host's, to hear one alone (debug)
RRSNC_FLAGS     equ 2           ; db RRSNCF_*
RRSNC_BE        equ 3           ; db the backend: RRSNB_*
RRSNC_SONG      equ 4           ; db the song playing, 0FFh none
RRSNC_LAST      equ 5           ; db the last effect started (SFX_*), 0FFh none
RRSNC_NSVC      equ 6           ; dw SERVICE calls (wraps)
RRSNC_NPAIR     equ 8           ; dw register pairs sent (wraps)
RRSNC_NCALL     equ 10          ; dw kernel calls through the spine: OPLW
                                ;    batches and tones (wraps)
RRSNC_NFX       equ 12          ; db effects started (wraps)
RRSNC_CUE       equ 13          ; db a cue (RRCUE_*) the SPINE wrote for
                                ;    RRSV_SNDCUE, 0 none: SND takes it and
                                ;    zeroes it at its next service
RRSNC_SIZE      equ 14
RRSNCF_SPKMUS   equ 1           ; the speaker may play music whatever the mode
RRSNB_NONE      equ 0
RRSNB_SPK       equ 1
RRSNB_FM        equ 2

; --- errors (the debug block's RRDB_ERR; 0 = none) ---------------------------
RRE_NOMOD       equ 1           ; no such module id in the spine's directory
RRE_READ        equ 2           ; the part could not be read (disk, or a
                                ; real-mode bracket on kern_mega: SPEC 6)
RRE_FIT         equ 3           ; the read does not fit the slot
RRE_STREAM      equ 4           ; the stream was refused
RRE_MAGIC       equ 5           ; not an 'RRM1' module, or the wrong id/slot
RRE_ABI         equ 6           ; built with another RR_ABI
RRE_SIZE        equ 7           ; image + bss exceeds the slot
RRE_INIT        equ 8           ; the module's INIT refused
RRE_NOVERB      equ 9           ; rr_mcall: empty slot, or no such verb
RRE_VIDEO       equ 10          ; no mode this adapter and VID agree on
RRE_SEGS        equ 11          ; a part has no segment (the carve is wrong)
RRE_QUEUE       equ 12          ; the request queue was full
RRE_AGAIN       equ 13          ; NOT a failure: the module is not resident
                                ; in its slot, so the game leaves the bracket, reads it at
                                ; the door and comes back (the RETURN DOOR,
                                ; REGULUS-SPEC 7.4). Never left in RRDB_ERR

; --- the debug block: RR_DBG_OFF in the spine's segment, RRDB_SIZE bytes -----
; A host tool finds it through the package's window with no symbol map
; (tools/rrprobe.py). It sits right after the header and the icon, so it is
; at this offset in every build.
RR_DBG_OFF      equ 96
RRDB_MAGIC      equ 0           ; db 'RRDB'
RRDB_ABI        equ 4           ; db RR_ABI
RRDB_MODE       equ 5           ; db the mode row in force
RRDB_FLAGS      equ 6           ; db RRDF_*
RRDB_ERR        equ 7           ; db the last RRE_*
RRDB_TICKS      equ 8           ; dd simulation ticks since the bracket began
RRDB_FRAMES     equ 12          ; dd frames presented
RRDB_SPINE      equ 16          ; dw the spine's own data segment
RRDB_SEGS       equ 18          ; RR_NSEG x dw: STATE, SCENE, COMPOSE, ...
RRDB_SLOTSEG    equ 28          ; RR_NSLOT x dw: a slot's data segment, 0 empty
RRDB_SLOTID     equ 46          ; RR_NSLOT x db: its occupant's RRM_* (48 and
                                ;    50 while slots M5 and M6 took a word of
                                ;    SLOTSEG each, RR_ABI 117-145 - FSXM,
                                ;    CROSS and NTICK moved to 78..80 then and
                                ;    stay; 55..60 the WATCHDOG's since
                                ;    2026-12-16, REGULUS-SPEC 19.10.10)
RRDB_WBC        equ 55          ; dw THE LAST VERB CALLED: rr_mcall's BX (BL
                                ;    the slot, BH the verb), BL | 80h once it
                                ;    returned (the watchdog's breadcrumb)
RRDB_WSV        equ 57          ; db THE LAST SERVICE: rr_svc's AH, | 80h once
                                ;    it returned
RRDB_WDC        equ 58          ; dw the watchdog's count: rate periods with no
                                ;    sign of the foreground; from 8000h over a
                                ;    disk transfer (rr_hush) until the next
                                ;    sign - 20 s there fires it ('T', 19.10.10.1)
RRDB_WDOG       equ 60          ; db 1: THE WATCHDOG FIRED (latched for the
                                ;    bracket's life; its breadcrumbs painted);
                                ;    2 while it paints
RRDB_NMOD       equ 61          ; db rows of the module directory
RRDB_MB         equ 62          ; the mailbox, RRMB_*
RRDB_TRACE      equ 72          ; dw RRSV_TRACE's last word
RRDB_INFO       equ 74          ; dw the INFO record's offset in this segment
                                ;    (RRI_*: what RRSV_INFO answers a module)
RRDB_SRES       equ 76          ; dw rr_sres's offset: RR_NSLOT x db, by slot,
                                ;    the module whose image it holds as its last
                                ;    EXIT left it (0 none: the slot holds nothing
                                ;    resident)
RRDB_FSXM       equ 78          ; db the FSXM_* mode, RRG_NOMODE outside (58
                                ;    until RR_ABI 124)
RRDB_CROSS      equ 79          ; db boundary crossings, the last whole frame
RRDB_NTICK      equ 80          ; db ticks the last frame caught up; 81 spare
RRDB_MDIR       equ 82          ; dw the module directory's offset: RRDB_NMOD rows
                                ;    of db id, slot, part row, class (RRMC_*)
RRDB_SIZE       equ 84
%if RRDB_SLOTID != RRDB_SLOTSEG + 2 * RR_NSLOT || RRDB_FSXM < RRDB_SLOTID + RR_NSLOT || RRDB_MDIR < RRDB_SRES + 2
 %error "rrabi: the debug block's slot arrays overlap their neighbours"
%endif
RR_SDUE_OFF     equ RR_DBG_OFF + RRDB_SIZE  ; dw right after the block: the
                                ; rate periods the sound service point has not
                                ; taken (REGULUS-SPEC 9, 14.2). Modules READ it
; THE OPTIONS RECORD (REGULUS-SPEC 5.3), right after the sound-due word in the
; spine's segment (RRC_SDS): the player's choices; changed only through
; RRSV_OPTSET (a host: RRMB_OPT). A module reads it at its INIT and at its
; class's options verb (RRV_*_OPTS, called by the spine between two frames
; after a change) and APPLIES it to its own code and tables: no frame, row,
; rectangle or service tests an option (REGULUS-SPEC 5.4). COSMETIC: nothing
; here reaches STATE's simulation block or a recording.
RR_OPT_OFF      equ RR_SDUE_OFF + 2
RRO_ILACE       equ 0           ; db 1: the backdrop interlaced (RRSF_ILACE)
RRO_DUST        equ 1           ; db 0: 16 dust particles, 1: 12
RRO_SOUND       equ 2           ; db 1: sound on (SND keyed off and silent at 0)
RRO_MUSIC       equ 3           ; db 1: the songs play
RRO_NOFACE      equ 4           ; db 1: no portraits' animation and no comms
                                ;   (0, an old file's byte, is ON: 13.5)
RRO_FACET       equ 5           ; db 1: a nebula's blobs with fewer sides
                                ;   (RRSF_FACET; 0, an old file's byte: off)
RRO_SLOT        equ 6           ; db the selected save SLOT less one, 0..8
                                ;   (19.7; 0, an old file's byte: slot 1)
RRO_DEBUG       equ 7           ; db 1: debug mode (19.12, Wave H5)
RRO_NOPT        equ 8           ; the option bytes (all 8 used: RR_ABI 40)
RRO_GEN         equ 8           ; db bumped by every RRSV_OPTSET
RRO_DIRTY       equ 9           ; db 1: changed since the file was read/written
RRO_DEFS        equ 10          ; db 1: no file - the door sets the adapter's
                                ;   defaults (5.3: by processor and adapter)
RRO_SIZE        equ 12
RRO_NUSED       equ 8
; THE SAVE DIRECTORY (REGULUS-SPEC 19.7.4, RR_ABI 129): right after the
; options record. A slot is a FILE, SYSTEM\APPDATA\REGULUSn.SAV (one slot
; record; no file: EMPTY); the spine LISTS the folder once at launch and
; holds ONE record (CUR's), read on demand (RRRQ_LOAD) and FENCED
; (tools/rrship.py load_slot). This small record says which slot that is,
; where it is, and what is known of each slot. Only the spine writes either
; (RRSV_RUN); SHL and a host read them through the spine's segment (RRC_SDS)
RR_RUN_OFF      equ RR_OPT_OFF + RRO_SIZE
RRSAV_WHY        equ 0           ; db the FOLDER: RRRW_*
RRRW_OK         equ 0           ;   listed
RRRW_NONE       equ 1           ;   no SYSTEM\APPDATA: nine EMPTY slots
RRRW_BAD        equ 2           ;   (unused since RR_ABI 129)
RRRW_ERR        equ 3           ;   (unused since RR_ABI 197: RRSW_ERR)
RRSAV_CUR        equ 1           ; db the slot the record is (1..9), 0 none
RRSAV_IMG        equ 2           ; dw the ONE record's offset in the segment
RRSAV_SW         equ 4           ; db x 9: each slot's RRSW_*
RRSW_OK         equ 0           ;   CUR's record, fenced and kept (CUR's alone)
RRSW_EMPTY      equ 1           ;   no file: no pilot
RRSW_BAD        equ 2           ;   its file refused ("SLOT DAMAGED"), or not
                                ;   1,024 bytes: written over by its next save
RRSW_FILE       equ 3           ;   a file of 1,024 bytes there, not read
RRSW_ERR        equ 4           ;   its read FAILED ("SAVE NOT READ"): the file
                                ;   kept, read again on Enter, no NEW RUN over it
RRSAV_SIZE       equ 14
RRSS_N          equ 9           ; slots (REGULUS1.SAV .. REGULUS9.SAV)
; A SLOT RECORD (rrship.slot_bytes; offsets from the record's start)
RRRS_MAGIC      equ 0           ; 'RRSL'
RRRS_VER        equ 4           ; db RRRS_V
RRRS_V          equ 22          ;   (22: RR_ABI 192, FIVE UPGRADE GRADES -
                                ;   a grade 1-3 byte re-meant, so a v21
                                ;   save is refused, SLOT DAMAGED;
                                ;   21: RR_ABI 183, THE REAL PERKS -
                                ;   run_perks and perks_owned re-meant;
                                ;   20: RR_ABI 181, EACH PRODUCER ITS OWN
                                ;   GOOD - RRRN_MPLAN, the RUN part 912;
                                ;   19: RR_ABI 180, THE BOARDS' TAKEN
                                ;   ROWS, RRRN_BMASK - the RUN part 880;
                                ;   18: RR_ABI 179, THE STATIONS BESIDE A
                                ;   SETTLEMENT - RRRN_MNEAR, the RUN part 862;
                                ;   17: RR_ABI 167, THE TRADE RECORDS and
                                ;   the stations' kinds - the RUN part 830;
                                ;   16: RR_ABI 165, JUMP FUEL IN UNITS -
                                ;   the ship record's and the stations'
                                ;   records' fuel, REGULUS-SPEC 27.11)
                                ;   (15: RR_ABI 149, RRRN_TALKX - the
                                ;   RUN part 734)
                                ;   (14: RR_ABI 138, RRRN_MSN - the RUN
                                ;   part 730)
                                ;   (13: RR_ABI 130, RRRN_VMAP - the RUN
                                ;   part 650)
                                ;   (12: RR_ABI 129, ONE FILE A SLOT - the
                                ;   slot byte its file's, not fenced)
                                ;   (11: RR_ABI 114, THE SITES built - the
                                ;   table at RRRN_SITES holds states and
                                ;   run-time records, zero no longer meaning
                                ;   "reserved")
                                ;   (10: RR_ABI 113, INTEL - a record of 1,024
                                ;   bytes, the RUN part 586; 9 was the SITES
                                ;   contract's, 22.4)
                                ;   (8: RR_ABI 110, THE FACTS of the systems
                                ;   visited: the RUN part 410 bytes)
                                ;   (7: RR_ABI 104, 36 stations' records, the place, the system's pods:
                                ;   the RUN part 362 bytes)
                                ;   (6: RR_ABI 93, NEW RUN's store: META's perk slots 1 at birth, the
                                ;   jump tank level and upgrades in store[0..1], run_perks)
                                ;   (4: RR_ABI 53, the ship record v4; 5: RR_ABI 88, the ARMOURY's rounds; older are never read)
RRRS_SLOT       equ 5           ; db its slot, 1..9 (its file's: not fenced)
RRRS_STATE      equ 6           ; db RRS_*
RRS_LIVE        equ 1           ;   a run to continue
RRS_KILLED      equ 2           ;   its last run ended in a death
RRS_WON         equ 3           ;   ...reached REGULUS
RRS_FRESH       equ 4           ;   a pilot and no run (the RUN part zero)
RRS_ABANDONED   equ 5           ;   ...was abandoned (paid as a death)
RRS_STRANDED    equ 6           ;   ...ended STRANDED: no jump fuel (F1; paid as a death)
RRS_ADRIFT      equ 7           ;   ...ended ADRIFT: lost in subspace (F2, 17.8.2; a death)
RRRS_FLAGS      equ 7           ; db 0
RRRS_BYTES      equ 8           ; dw RRRS_SIZE
RRRS_NAME       equ 10          ; 8: the run's node, NUL-padded (the box's)
RRRS_META       equ 32          ; 64: META, RRMS_*
RRRS_RUN        equ 96          ; RRRN_NODES: the RUN block's saved part (650)
RRRS_SUM        equ 1022        ; dw s = rol(s, 1) + w over the 511 words
RRRS_SIZE       equ 1024        ; (512 until RR_ABI 113)
RRMS_PTS        equ 0           ; dw the CROWNS (saturating)
RRMS_RUNS       equ 2           ; dw runs ended
RRMS_DEATHS     equ 4
RRMS_WINS       equ 6
RRMS_ABANDONS   equ 8
RRMS_BSYS       equ 10          ; dw the best run's systems visited
RRMS_BJUMPS     equ 12          ; dw ...and lanes crossed
RRMS_LAST       equ 14          ; dw the last award
RRMS_MFLAGS     equ 16          ; db RRMF_*
RRMF_TUTOR      equ 1           ;   the tutorial pages shown
RRMS_LCLASS     equ 17          ; db the last run's class
RRMS_UNLOCKED   equ 18          ; dw a bit a class (bit 0 WREN, always)
RRMS_LBG        equ 20          ; db the last run's background
RRMS_PERKS      equ 21          ; db perk slots
RRMS_BGUNL      equ 22          ; dw a bit a background
RRMS_POWNED     equ 24          ; dd perks owned
RRMS_STORE      equ 28          ; 16 (Phase 6); 20 reserved
RRMS_SIZE       equ 64
RRMT_SYS        equ 50          ; THE AWARD (rrgal META_*): CROWNS a system
RRMT_JUMP       equ 30          ;   visited (a byte: sh_award), a lane crossed,
RRMT_KILL       equ 8           ;   a kill, and REGULUS reached (RR_ABI 185,
RRMT_WIN        equ 500         ;   the CROWNS balance pass 1: 10 5 3 100)
RRMT_EFX        equ 120         ; (19.7.1) REGULUS with the EFFECTS held: x 120/100
%if RRDB_SLOTSEG != RRDB_SEGS + RR_NSEG * 2 || RRDB_SLOTID != RRDB_SLOTSEG + RR_NSLOT * 2 || RRDB_FSXM < RRDB_SLOTID + RR_NSLOT
 %error "rrabi: the debug block's arrays overlap"
%endif

RRDF_BRACKET    equ 1           ; inside the fullscreen bracket
RRDF_DBG        equ 2           ; slot X1 is occupied: the taps are live
                                ; (4 was RRDF_REC, slot X2 occupied: retired
                                ;  with the slot, RR_ABI 107)
RRDF_PM         equ 8           ; the bracket runs in protected mode
RRDF_HOST       equ 16          ; the HOST drives the simulation: the loop
                                ; runs no tick off the clock, RRMB_STEP does
                                ; (128 was RRDF_VHOLD, RR_ABI 50-102: NEW RUN's
                                ;   first save, made under LOADING... with the
                                ;   view held. RR_ABI 104 made the launch's save
                                ;   the first, so nothing is held: RRRNF_SAVE)
RRDF_PAUSE      equ 128         ; PAUSED (REGULUS-SPEC 19.12.2, RRSV_PAUSE): the
                                ; loop runs no tick (as RRDF_HOST) and no sound
                                ; service; any mode change clears it
RRDF_FPS        equ 64          ; F7: VID shows FRAMES A SECOND at the top
                                ; right (REGULUS-SPEC 13.2), off by default
RRDF_RESUME     equ 32          ; a RETURN DOOR's loads (REGULUS-SPEC 7.4): the
                                ; game left the bracket to fetch a module and is
                                ; coming back into the same flight. Set while
                                ; the door INITs the modules, clear once the
                                ; bracket runs: an INIT that would start shared
                                ; state afresh (STATE, SCENE) LEAVES it instead

; The mailbox. The HOST writes the arguments, then a non-zero RRMB_CMD. The
; guest runs it at the frame's end, writes the results, zeroes RRMB_CMD and
; bumps RRMB_SEQ - so "done" is RRMB_SEQ changing, which the host waits for
; on the guest's own tick counter. Commands under RRMB_DBG0 are the spine's;
; the rest are the DBG module's, and answer RRMB_NONE with no DBG loaded.
RRMB_CMD        equ RRDB_MB + 0 ; db
RRMB_SEQ        equ RRDB_MB + 1 ; db
RRMB_ARG0       equ RRDB_MB + 2 ; dw
RRMB_ARG1       equ RRDB_MB + 4 ; dw
RRMB_RES0       equ RRDB_MB + 6 ; dw
RRMB_RES1       equ RRDB_MB + 8 ; dw
RRMB_PING       equ 1           ; -> RES0 = ARG0 + 1, RES1 = ticks (low)
RRMB_QUIT       equ 2           ; leave the bracket
RRMB_LOAD       equ 3           ; ARG0 = a module id -> RES0 = 0 or an RRE_*
RRMB_UNLOAD     equ 4           ; ARG0 = a slot
RRMB_MODE       equ 5           ; ARG0 = a mode row -> RES0 = 0 or an RRE_*
RRMB_HOST       equ 6           ; ARG0 = 1: RRDF_HOST on (the clock ticks
                                ; nothing), 0: off
RRMB_STEP       equ 7           ; ARG0 = an input word, ARG1 = n: n ticks with
                                ; that input, now -> RES1 = ticks (low)
RRMB_OPT        equ 8           ; ARG0 = an option (RRO_*), ARG1 = its value:
                                ; RRSV_OPTSET's change, not kept for the file
                                ; (a host never pokes the record: 5.4)
RRMB_EVICT      equ 9           ; ARG0 = a module id: its RESIDENT image
                                ; forgotten (a test's way to a miss; the cache
                                ; until RR_ABI 70) -> RES0 = 0, or RRE_NOMOD:
                                ; not resident, or not a GROUP's (an
                                ; alternate). ARG0 = RRM_CK: the cockpit
                                ; composer's home forgotten (RR_ABI 87) - the
                                ; next ship's composition is a return door
RRMB_DBG0       equ 16          ; the first command that is DBG's
RRMB_DBG_INFO   equ 16          ; -> RES0 = DBG's version, RES1 = fuzz left
RRMB_DBG_FUZZ   equ 17          ; ARG0 = a seed, ARG1 = ticks: every tick's
                                ; input is (lcg >> 8) & 0Fh (REGULUS-SPEC 16.3)
RRMB_NONE       equ 0xFFFF      ; RES0: nobody answers that command

; --- the input word: TICK's AX (REGULUS-SPEC 12.1; tools/rrsim.py IN_*) -----
; The spine samples the held keys once a FRAME into these bits. Bit 15 is
; reserved. Bits 12-14 are NAV's (REGULUS-SPEC 17.5): FLT's tick masks them
; off, NAV's acts on a RISING EDGE (a key held is one press).
RRIN_PITCH_UP   equ 0x0001      ; Down arrow (nose up, the stick pulled back)
RRIN_PITCH_DN   equ 0x0002      ; Up arrow
RRIN_YAW_L      equ 0x0004      ; Left arrow
RRIN_YAW_R      equ 0x0008      ; Right arrow
RRIN_ROLL_L     equ 0x0010      ; Q
RRIN_ROLL_R     equ 0x0020      ; E
RRIN_THR_UP     equ 0x0040      ; W (A until REGULUS-SPEC 19.12.1)
RRIN_THR_DN     equ 0x0080      ; S (Z until 19.12.1)
RRIN_FIRE1      equ 0x0100      ; Space: the PRIMARY (mount 0)
RRIN_FIRE2      equ 0x0200      ; Ctrl: the ALT (mount 1; a missile; X too until 19.12.1)
RRIN_NEXT       equ 0x0400      ; Tab: next target
RRIN_FLARE      equ 0x0800      ; F: drop a flare
RRIN_NAV        equ 0x1000      ; N: Subspace Navigation on and off
RRIN_JUMP       equ 0x2000      ; J: engage the drive; in a jump, abort
RRIN_ACT        equ 0x4000      ; Enter: the interaction on offer (dock, land)
RRIN_BURN       equ 0x8000      ; B held: COURSER burns (RR_ABI 69, 12.7.12)

; --- STATE: the simulation's block and its neighbours (REGULUS-SPEC 12) ------
; FLT owns every byte; a host reads them at these offsets (the segment is
; RRDB_SEGS + 0). The block itself is tools/rrsim.py's layout, which `rrsim.py
; emit` writes for the assembler: it is never written out twice.
RRST_SIM        equ 0           ; rrsim's state block, FSIM_SIZE bytes
RRST_SIMMAX     equ 1024        ; ...room reserved for it: the block's 768 and
                                ; the NAV block's 256 (RR_ABI 53: 384 + 128)
RRST_SCEN       equ 1024        ; the scenario INIT sets up (RRSN_*)
RRSN_PLAYER     equ 0           ;   db the player's CLASS (RR_ABI 38: rrship's
                                ;   0 WREN 1 KITE 2 CORSAIR 3 MASTIFF 4 PILGRIM
                                ;   5 ATLAS, FLT's fs_pship0..5, FS_NPSHIP);
RRSN_ENEMY      equ 1           ;   db the enemy's: 0 fighter, 1 gunship,
                                ;   2 raider (rrsim SHIP_NAMES)
RRSN_SEED       equ 2           ;   dw the seed
RRSN_FLAGS      equ 4           ;   db RRSNF_SET: use it. Clear (a zeroed
RRSNF_SET       equ 1           ;      STATE): fighter v fighter, seed 1,
                                ;      the default area (rrsim FA_DEFAULT)
RRSNF_NEW       equ 2           ;   a NEW FIGHT: FLT's next TICK sets the
                                ;   scenario up afresh instead of ticking
RRSNF_LOAD      equ 4           ;   ...or starts from the block at RRST_RSTART
                                ;   (a recording's start: the attract demo)
RRSNF_SYS       equ 8           ;   with SET: a SYSTEM flight (rrsim
                                ;   new_system: no enemy, the local object
                                ;   ARRIVE_HU ahead; RR_SIMVER 8, 17.7) - the
                                ;   enemy's byte is not read
RRSN_AREA       equ 5           ;   db the AREA, its backdrops (rrsim AREAS;
                                ;   COSMETIC: no recording carries it) in bits
                                ;   0-4; bits 5-7 (RR_ABI 170, REGULUS-SPEC
                                ;   26.11) a SKIRMISH's enemy TIER (RRSNA_TSH),
                                ;   taken into its spawn record - the start
                                ;   state carries the tier, so a replay does
RRSNA_TSH       equ 5
RRSNF_GEN       equ 0x10        ;   with SYS: the system is GENERATED from
                                ;   RRSN_SYSSEED at tier 1 (REGULUS-SPEC 18.3,
                                ;   18.10), not the pack's first record
RRSN_SYSSEED    equ 6           ;   dw the generated system's seed (18.3);
                                ;   with RRSNF_RUN, the GALAXY's seed
RRSNF_CONT      equ 0x40        ;   with RUN: CONTINUE - the block's saved
                                ;   part stands (RRSV_RUN's CONT), NAV makes
                                ;   its galaxy and node (REGULUS-SPEC 18.22)
RRSNF_RUN       equ 0x20        ;   with SYS: NEW RUN - the galaxy of
                                ;   RRSN_SYSSEED into the RUN block and its
                                ;   home node's system (REGULUS-SPEC 18.17)
RRSNF_SKIRM     equ 0x80        ;   with SYS: a SKIRMISH in the system (RR_ABI
                                ;   162, REGULUS-SPEC 18.26.5): NAV places the
                                ;   player at a random open-space point
                                ;   (nv_skpos), FLT spawns RRSN_ENEMY there as
                                ;   a Skirmish does, the fight FROZEN at its
                                ;   end (FSF_SKIRM) - SHL's RESULT
RRST_CKTICK     equ 1032        ; dw the sim's tick at the last checkpoint
RRST_CKCRC      equ 1034        ; dw rrsim's CRC-16 of the block at that tick
RRST_CKN        equ 1036        ; dw checkpoints since INIT (every 256 ticks)
RRST_FIGHTS     equ 1038        ; dw fights begun since INIT: SPAWNS - a
                                ;   Skirmish's setup or restart, an
                                ;   interception's (RR_ABI 43, 12.8.1); no
                                ;   other setup is a fight
RRST_RESTART    equ 1040        ; db ticks until a finished fight restarts
RRST_NMET       equ 1041        ; db (RR_ABI 154, REGULUS-SPEC 23.18) NEW RUN's
                                ;   PILOTS KNOWN: SHL's sh_ngo writes META's
                                ;   RRMS_BGUNL low byte | 1, NAV's rg_newrun
                                ;   copies it to the block's RRRN_PKNOWN (the
                                ;   block is zeroed between the two)
RRST_PGREQ      equ 1044        ; db STN's PAGES asked (RR_ABI 76, 19.13.1):
                                ;   1 the tutorial - SCR's H writes it, STN's
                                ;   next open takes it (0); 2 a TALK, the talk
                                ;   block RRST_TALK (RR_ABI 85). In STATE, not the
                                ;   link: a Skirmish's first H is a door, and
                                ;   the link (SCENE) does not outlive one
RRST_NPIL       equ 1045        ; db NEW RUN's PILOT (RR_ABI 78, 18.22): SHL
                                ;   writes it at NEW RUN, its first save reads
                                ;   it (sh_nrun3). In STATE, not SHL's bss: a
                                ;   return door between the two (the composer
                                ;   wanted with STN in M4) INITs SHL again
RRST_TALK       equ 1046        ; 8: THE TALK BLOCK (RR_ABI 90, REGULUS-SPEC
                                ;   20.6) - a talk asked with RRST_PGREQ 2 (in
                                ;   STATE: it outlives a door), and how it ended
RRTB_NODE       equ 0           ;   db the node to open (RRTK_<talk>)
RRTB_SPK        equ 1           ;   db the speaker: RRTS_*
RRTB_SID        equ 2           ;   db its id: a station's POI, a pilot
RRTB_OUT        equ 3           ;   db its end (STN writes it): RRTO_* below
RRTB_V0         equ 4           ;   dw V0 ({0}, $0)
RRTB_V1         equ 6           ;   dw V1
RRTS_NONE       equ 0
RRTS_STN        equ 1
RRTS_PILOT      equ 2
RRTS_BACK       equ 3           ; (RR_ABI 169, 28.11.12) a station's BACK ROOM
                                ; (CUSTOMS too): id its POI, the station's
                                ; name and faction; topic SIDE
RRTS_SETL       equ 4           ; (28.12.6) A SETTLEMENT: id the planet's POI,
                                ; the node's primary's; topic SIDE
RRTS_ENC        equ 80h         ; | a speaker: the talk is the encounter's
                                ;   chunk's (23.14.4, RRSV_ENCTOP), not a topic
RRTE_NONE       equ 0           ; RRTB_OUT: ended with no outcome (END, Esc)
RRTE_DOCK       equ 1
RRTE_FIGHT      equ 2
RRTE_LEAVE      equ 3
RRTE_FILL       equ 4           ; (RR_ABI 132, 17.8.2) the GAS CLOUD's FILLSUB: EVT_TALK 3
RRST_NPICK      equ 1054        ; dw NEW RUN's PERKS picked (RR_ABI 183,
                                ;   15.10.2): three of 4 bits, the first lowest
                                ;   (a perk's number + 1, 0 none) - SHL writes
                                ;   it at START RUN, the first save reads it
                                ;   (sh_nrun3), across a return door as
                                ;   RRST_NPIL is
%if RRST_NPICK < RRST_NPIL + 1 || RRST_NPICK + 2 > 1056
 %error "rrabi: RRST_NPICK overlaps"
%endif
%ifdef RRST_TALK
 %if RRST_TALK + 8 > RRST_NPICK && RRST_TALK < RRST_NPICK + 2
  %error "rrabi: RRST_NPICK overlaps RRST_TALK"
 %endif
%endif
RRST_SETUPS     equ 1042        ; dw flights SET UP since INIT (fl_setup, any
                                ;   kind: RR_ABI 43) - NAV's segment epoch
                                ;   (RRLN_SETUPS); RRST_FIGHTS was it before
RRST_REC        equ 1056        ; the input ring, RRSR_*: a fight's inputs
RRSR_N          equ 0           ;   dw records used
RRSR_FLAGS      equ 2           ;   db RRSRF_FULL: the ring ran out
RRSR_PLAYER     equ 3           ;   db the fight's scenario: ships and the seed
RRSR_ENEMY      equ 4           ;   db   new_state was given
RRSR_SEED       equ 6           ;   dw
RRSR_TICKS      equ 8           ;   dw ticks recorded
RRSR_T0         equ 10          ;   dw the sim's tick at the segment's start
                                ;   (a multiple of 256: the checkpoints align)
RRSR_NCK        equ 12          ;   dw checkpoint CRCs in RRST_RCK
RRSR_DATA       equ 16          ;   RRSR_MAX x (db hold 1..255, dw input word)
RRSR_MAX        equ 1024
RRSRF_FULL      equ 1
RRSRF_MID       equ 2           ; the segment starts mid-fight (RRST_RSTART)
RRSRF_LOST      equ 4           ; (with FULL) the segment's head record is
                                ; gone - a second lane in it (18.20): F9 saves
                                ; nothing until the next fresh segment
RRST_RSTART     equ 4160        ; the segment's START STATE: the block as it
                                ; was at RRSR_T0 (FLT copies it at a new fight
                                ; and at a fresh segment), RRST_SIMMAX bytes
RRST_RCK        equ RRST_RSTART + RRST_SIMMAX   ; RRCK_MAX x dw: the CRC of
RRCK_MAX        equ 128         ; the block after 256 n ticks of the segment
RRST_NAV        equ 768         ; THE NAV BLOCK (REGULUS-SPEC 17.7): NAV's
RRNV_MAX        equ 256         ; simulation state, inside the 512 bytes the
                                ; simulation has (RRST_SIMMAX) - so it rides
                                ; in the start state and the checkpoint CRC.
                                ; tools/rrnav.py's layout (`rrnav.py emit`)
RRST_SYS        equ RRST_RCK + RRCK_MAX * 2 ; THE SYSTEM RECORD (17.2): the
RRSY_MAX        equ 512         ; current system's, constant while in it
RRST_NPRIV      equ RRST_SYS + RRSY_MAX     ; NAV's derived scratch (each
RRNP_MAX        equ 512         ; POI's displayed direction, ...): outside
                                ; every CRC, rebuilt after any load
RRST_RUN        equ RRST_NPRIV + RRNP_MAX   ; reserved for the RUN block
                                ; (Phase 3), up to RRST_PRIV
; THE RUN BLOCK (REGULUS-SPEC 18.17; tools/rrgal.py RUN_LAYOUT, which
; t_regulus_genmod holds these to): offsets from RRST_RUN. NAV writes it at
; NEW RUN; what it writes ends at RRRN_LANE, the rest is scratch
RRRN_MAGIC      equ 0           ; dw 'RN'
RRRN_VER        equ 2           ; db GALVER
RRRN_GENVER     equ 3           ; db GENVER the run began with
RRRN_GSEED      equ 4           ; dw the galaxy seed
RRRN_NODE       equ 6           ; db the node the player is in
RRRN_FROM       equ 7           ; db the node they came from, 0FFh none
RRRN_FLAGS      equ 8           ; dw RRRNF_*
RRRNF_ALIVE     equ 1           ;   the run is on
RRRNF_REGULUS   equ 2           ;   it reached REGULUS (G7)
RRRNF_SAVE      equ 4           ;   NEW RUN's slot is owed its FIRST save -
                                ;   the launch's (RR_ABI 104, REGULUS-SPEC
                                ;   18.22.1): NAV's rg_newrun sets it, SHL's
                                ;   save writes RRRQ_NEW and clears it
RRRNF_FRESH     equ 32          ;   NEW RUN's SET-UP is owed (RR_ABI 104): the
                                ;   pilot, the bank, the cargo, the docked
                                ;   start - SHL's first frame (sh_nset) clears
                                ;   it. Both stand in STATE, so a return door
                                ;   keeps them; CONTINUE clears both (rg_cont)
RRRNF_STRANDED  equ 16          ;   it ended STRANDED: no jump fuel (F1, 18.20.1)
RRRNF_ADRIFT    equ 64          ;   it ended ADRIFT: lost in subspace (F2, 17.8.2)
RRNVF_FUEL      equ 64          ; the NAV block's flags (rrnav NVF_FUEL, NVF_STRAND;
RRNVF_STRAND    equ 128         ;   rrnavq.inc checks them): its tanks count; the
                                ;   run is STRANDED (F1, REGULUS-SPEC 17.8.1, 18.20.1)
RRRN_DOCK       equ 9           ; db (the flags' high byte, RR_ABI 68): the
                                ;   station's POI + 1 the run is DOCKED at, 0
                                ;   in flight - saved, so CONTINUE resumes in
                                ;   the station screen (REGULUS-SPEC 18.22)
RRRN_CLOCK      equ 10          ; dd ticks flown this run
RRRN_KILLS      equ 14          ; dw
RRRN_JUMPS      equ 16          ; dw lanes crossed
RRRN_VISITED    equ 18          ; dd a bit a node
RRRN_GAL        equ 22          ; db nodes, db home, db REGULUS, db attempts
RRRNF_DEBUG     equ 8           ;   begun in debug mode (19.7: a locked class)
RRRN_SHIP       equ 26          ; 40: the SHIP RECORD v4 (19.6, rrship.SHIP4;
                                ; RR_ABI 53 - the FITTED SHIP, REGULUS-SPEC
                                ; 12.7.4): offsets 0..23 as v3
RRSH_SET        equ 0           ;   db 1: written by a save (SHL, from FLT's
                                ;   block); 0: none - a fresh ship
RRSH_CLASS      equ 1           ;   db the class, RRSN_PLAYER's
RRSH_HULL       equ 2           ;   dw hull,
RRSH_SHIELD     equ 4           ;   dw shield,
RRSH_ENERGY     equ 6           ;   dw energy,
RRSH_AMMO       equ 8           ;   db db the RACKS: rounds ready by mount,
RRSH_FLARES     equ 10          ;   db flares,
RRSH_ROUTE      equ 11          ;   db the power routing (0 BAL, 1 SHD, 2 WPN)
RRSH_PARTS      equ 12          ;   db x 6: 0 GUN, 1 ALT a WEAPON id (0 the
                                ;   class's stock fit, 0FFh empty), 2 PLANT,
                                ;   3 DRIVE, 4 ARMOUR, 5 SHIELD a PART id (0
                                ;   stock)
RRSH_BRK        equ 18          ;   db breach thresholds taken,
RRSH_JFUEL      equ 19          ;   db JUMP fuel (wave F1; 0 until it lands)
RRSH_HDMG       equ 20          ;   dd the breached cells
RRSH_UTIL       equ 24          ;   db x 2 the UTILITY slots: a utility id (0
                                ;   the class's stock, 0FFh empty)
RRSH_UPG        equ 26          ;   db x 8 UPGRADES, (stat << 4) | grade: the
                                ;   GUN mount's two, the ALT's two, the SHIELD
                                ;   part's two, the PLANT part's two (12.7.5)
RRSH_RSV        equ 34          ;   dw x 2 the RESERVES: rounds by mount
RRSH_SFUEL      equ 38          ;   db SUBSPACE fuel (F1),
RRSH_DRVUP      equ 39          ;   db THE DRIVE's upgrades (REGULUS-SPEC
                                ;   12.7.5.2; 0 until then): the TURN grade
                                ;   the low nibble, the SPEED grade the high
                                ;   (1..3; past 3 none)
RRSH_SIZE       equ 40
RRRN_CREDITS    equ 66          ; dd the run's bank (at most 9,999,999)
RRRN_BG         equ 70          ; db the background
RRRN_INTRO      equ 71          ; db 0 done, 1 the tutorial due, 2 the story
RRRN_HOLD       equ 72          ; 64: 32 cells x (db item, db count)
RRRN_PERKS      equ 136         ; 4 (RR_ABI 183, REGULUS-SPEC 15.10.2): the
                                ;   PERK FLAGS (dw, bit k perk k picked:
                                ;   RRPB_*/RRPM_* below), META's upgrade
                                ;   flags (db, RRPU_*: RRRN_PUPF) and the
                                ;   JUMP TANK's run level (db, 0..4: RR_JTANK)
RRRN_PUPF       equ RRRN_PERKS + 2
RRRN_PJTL       equ RRRN_PERKS + 3
; A PERK'S BIT (15.10.3; rrship.PK_*, held equal by its selfcheck): the byte
; of run_perks it is in (RRPB_) and its mask there (RRPM_) - a reader's test
; is `test byte [es:RRST_RUN + RRRN_PERKS + RRPB_x], RRPM_x`
RRPB_HAG        equ 0           ; HAGGLER (28.4: SCR's price engine)
RRPM_HAG        equ 02h
RRPB_SMUG       equ 0           ; SMUGGLER (28.11.6 SCR's docking scan,
RRPM_SMUG       equ 08h         ;   28.11.3 STN's back room)
RRPB_CON        equ 0           ; CONTRACTOR (24.8 the offer's pay, 24.7
RRPM_CON        equ 20h         ;   SCR's abandon)
RRPB_SPARE      equ 0           ; SPARE HARDPOINT (STN's slots, the fence)
RRPM_SPARE      equ 80h
RRPB_KEEP       equ 1           ; KEEPSAKE (19.7.1: SHL's award)
RRPM_KEEP       equ 01h
RRPB_JINK       equ 1           ; JINK (26.13: FLT's FSF_JINK at the setup)
RRPM_JINK       equ 02h
; META's upgrade flags (store[1]), the run's copy at RRRN_PUPF
RRPU_PURSE      equ 01h         ; STARTER PURSE
RRPU_CAN2       equ 02h         ; RESERVE CAN II
RRPU_MEM1       equ 04h         ; MEMORIAL FUND I
RRPU_MEM2       equ 08h         ; MEMORIAL FUND II
RRPU_ATLAS      equ 10h         ; FUEL ATLAS (21.11: SCR's galaxy scan)
RRRN_LOOT       equ 140         ; 64: 16 x (db node, item, count, flags)
RRRN_STNS       equ 204         ; 72: THE STATIONS' RUN RECORDS (RR_ABI 83,
                                ; REGULUS-SPEC 19.18.10; rrstnrec.inc): 36 x
                                ; (db flags | node, db poi << 4 | jump-fuel
                                ; lanes sold), filled from the first (12
                                ; until RR_ABI 104)
RRSTR_N         equ 36
RRFS_LIVE       equ 80h         ; a record's flags: in use,
RRFS_GREET      equ 40h         ;   the station has hailed the player,
RRFS_SPARE      equ 20h         ;   the place's own once-only bit:
RRFS_WORKED     equ RRFS_SPARE  ;   a WRECK or BELT worked (RR_ABI 96, 12.10.10);
RRFS_LOW        equ RRFS_SPARE  ;   (RR_ABI 169, 28.11.3) a STATION: its back
                                ;   room LIES LOW (a sting) for the record's life;
RRFS_NODE       equ 1Fh         ;   the node, 0..31
RRRN_TFLAGS     equ 276         ; dw THE TALK FLAGS (RR_ABI 90, REGULUS-SPEC
                                ;   20.5): the reserved hooks' first two bytes,
                                ;   saved with the run; a talk's set/clear
RRRN_CIVF       equ 278         ; db (RR_ABI 116, REGULUS-SPEC 22.15.4) bit
                                ;   f - 1: the player DAMAGED a civil ship of
                                ;   faction f (NAV's si_tick); only rises
RRRN_PMEET      equ 279         ; db (RR_ABI 154, REGULUS-SPEC 23.18) THE
                                ;   PILOTS MET this run: a bit a card
                                ;   (rrship.PILOTS), STN's `unlock` sets it,
                                ;   SHL's sh_pay ORs it into META's
                                ;   RRMS_BGUNL at the run's end, any end
RRRN_PKNOWN     equ 280         ; db (RR_ABI 154, 23.18) the cards KNOWN when
                                ;   the run began (META's, VANCE's bit 0 always):
                                ;   NAV's rg_newrun copies RRST_NMET; THE
                                ;   ROLL leaves their MEETING sets out
RRRN_PGUAR      equ 281         ; db (RR_ABI 195, REGULUS-SPEC 23.18.7) THE
                                ;   GUARANTEED MEETING: 0 none (or a save
                                ;   from before it); 1..31 PENDING - D, the
                                ;   lanes from REGULUS of the system it waits
                                ;   for (rg_newrun rolls it); 80h | node
                                ;   USED there (NAV's ne_pg at the lane's
                                ;   arrival): an ENCOUNTER waits at
                                ;   RRRN_PGSEL's POI (ne_pgat); C0h | node:
                                ;   a MISSION on RRRN_PGSEL's station's board
                                ;   (STN's st_bget); RRRN_PGSEL 0: spent
RRPG_USED       equ 80h
RRPG_BOARD      equ 40h
RRPG_NODE       equ 1Fh
RRRN_PGSEL      equ 282         ; db (RR_ABI 196, 23.18.7 AMENDED) its choice:
                                ;   bits 0-2 the pilot's CARD, 3-6 the POI
RRRN_HOOKS      equ 283         ; 1 (reserved; RRRN_VNODE and RRRN_VIS
                                ;   279-281 until RR_ABI 130: RRRN_VMAP;
                                ;   RRRN_BTAKE 281-282 RR_ABI 177-178;
                                ;   281 RRRN_PGUAR since RR_ABI 195, 282
                                ;   RRRN_PGSEL since 196)
RRRN_ARMOURY    equ 284         ; 40: 8 x RRARM_SIZE (db weapon or part id, db
                                ; db its two upgrades, dw its ROUNDS: RR_ABI
                                ; 85) - an INSTANCE in the hold, items
                                ; 240..247 (REGULUS-SPEC 12.7.5, 19.18.11)
RRARM_SIZE      equ 5
RRARM_ROUNDS    equ 3
RRRN_PLACE      equ 324         ; 8: WHERE IN THE SYSTEM (RR_ABI 104, REGULUS-
                                ; SPEC 18.22.1): db NAV's HERE (0FFh open
                                ; space), db 0, dw x 3 its P - SHL's sh_ship
                                ; writes it at every save; CONTINUE resumes
                                ; there (NAV's nv_reinit), not at the first
                                ; station
RRRN_PODS       equ 332         ; 30: THE SYSTEM'S PODS (RR_ABI 104, REGULUS-
                                ; SPEC 19.10.5; rrship.pods_sync): RRPOD_N x
                                ; (db tloot (0 free), db POI | RRPODF_IN, db
                                ; tsrc, dw tseed) - SCR's nv_plist keeps it,
                                ; a lane empties it, CONTINUE marks all out
RRPOD_N         equ 6
RRPOD_ENT       equ 5
RRPODF_IN       equ 80h         ;   the pod STANDS in its area (a thing)
RRPODF_POI      equ 0Fh
RRRN_FACTS      equ 362         ; 48: THE FACTS of the systems seen (RR_ABI 110,
                                ; REGULUS-SPEC 21.14; rrship.node_facts): 32 x
                                ; db SUPPLY - bits 0-1 the stations (0..3),
                                ; 2-3 the jump fuel (0 no facts, 1 none sold,
                                ; 2 sold, 3 sold out), 4-7 REPAIR REARM
                                ; OUTFIT MARKET offered - then 16 x db two
                                ; HAZARD nibbles (node 2k low, 2k + 1 high):
                                ; NEBULA 1, PULSAR 2, ROCK FIELD 4, SALVAGE
                                ; 8. NAV stamps a node at NEW RUN (home), at
                                ; every arrival and every LAUNCH from a dock
RRFA_HAZ        equ 32          ;   (the nibbles' offset in RRRN_FACTS)
RRRN_SITES      equ 410         ; 80: THE SITES (RR_ABI 114, REGULUS-SPEC 22.4;
                                ; tools/rrsite.py): 32 x db the generated
                                ; sites' states (site k in bits 2k..2k+1: 0
                                ; HIDDEN, 1 KNOWN, 2 VISITED, 3 SPENT), then
                                ; RRSI_RTN x (db node, db kind | state << 6
                                ; (kind 0: free), db faction, db payload, dw
                                ; seed) the run-time sites
RRSI_RT         equ 32          ;   (the run-time records' offset)
RRRN_INTEL      equ 490         ; 32: INTEL (RR_ABI 113, REGULUS-SPEC 21.15): a
                                ; byte a node - RRIN_* what the run has been
                                ; TOLD of it
RRIN_STATS      equ 1           ;   its FACTS shown as a visited node's
RRIN_PRICES     equ 2           ;   its markets' prices (RRRN_MKEY)
RRIN_SITES      equ 4           ;   intel has named a site there (22.8's states)
RRIN_ALLS       equ 8           ;   (a talk's kinds only: every site, not one)
RRIN_BACK       equ 10h         ;   (28.11.3, C1) THE BACK ROOMS KNOWN: which of
                                ;   its stations have one (a talk's KIND `back`)
RRIN_ROOM       equ 20h         ;   (a talk's site/cansite only, 22.14: ROOM;
                                ;   10h until C1 - never stored)
RRIN_BEACON     equ 40h         ;   its BEACON was read (21.15.9, 22.14: S on
                                ;   it gave its chart, once a run)
RRIN_PEND       equ 80h         ;   NAV owes it a generation (in_resolve)
RRRN_MKEY       equ 522         ; 64: THE MARKET KEYS (21.15.4): a dw a node -
                                ; bits 0-3, 4-7, 8-11 its stations' POIs (0
                                ; none), 12-14 that one a YARD, 15 VALID.
                                ; fa_stamp writes it with the facts
RRMK_VALID      equ 8000h
RRRN_VMAP       equ 586         ; 64: WHERE YOU HAVE BEEN (RR_ABI 130, REGULUS-
                                ; SPEC 17.12.1.4; rrnav.visit_tick): a dw a
                                ; node, bit i POI i was HERE in this run - the
                                ; map's centred dot. NAV's si_tick sets it
RRRN_MSN        equ 650         ; 80: MISSIONS (RR_ABI 138, REGULUS-SPEC
                                ; 24.3; tools/rrmsn.py): the LOG, 7 x ML_*
RRRN_MLOG       equ RRRN_MSN    ; (slots 0-5 the player's, 6 the endgame's)
RRRN_STAND      equ RRRN_MSN + 70   ; 6: STANDING, a signed byte a faction
RRRN_MFLAGS     equ RRRN_MSN + 76   ; db the endgame's (REGULUS-SPEC 25.4):
RRMG_EGIVEN     equ 1           ;   SHL's sh_runtk gave the END MISSION (slot 6)
RRE_PEND0       equ 27          ; (25.4) the END MISSIONS' set ids: 27 + the
                                ;   card (tools/rrenc.py asserts its directory)
RRE_PENDH       equ 0           ;   ...and the header's POOL INDEX: the pilot
                                ;   sets follow THE BASE (no records), 23.19.3
RRRN_MDONE      equ RRRN_MSN + 77   ; db missions DONE this run
RRRN_PKEY       equ RRRN_MSN + 78   ; dw THE CONTENT VERSION (RR_ABI 159,
                                ; REGULUS-SPEC 23.19.10): the ENC_PKEY of the
                                ; pack the log was written against - 0 (a
                                ; save before 159) never a pack's; NAV's
                                ; ne_pkey ends the log on a mismatch
ML_SET          equ 0           ; A LOG ENTRY: db the header's set id (0 FREE)
ML_HDR          equ 1           ; db the header's POOL INDEX (23.14.3)
ML_STATE        equ 2           ; db MLS_*: the step in bits 0-2, flags
ML_GNODE        equ 3           ; db the giver's node
ML_GPOI         equ 4           ; db its station POI (0FFh an encounter's)
ML_TNODE        equ 5           ; db the step's node
ML_TPOI         equ 6           ; db its place (an ordinal until RESOLVED)
ML_LANES        equ 7           ; db lanes left (0FEh IN-SYSTEM, 0FFh none)
ML_PAY          equ 8           ; dw the pay, fixed at acceptance (24.8)
ML_SIZE         equ 10
ML_N            equ 7
ML_PLAYER       equ 6           ; (slots 0-5 the player's)
MLS_STEP        equ 07h
MLS_CARGO       equ 08h
MLS_SITE        equ 10h         ; (RR_ABI 150, 24.4.5: with RES, ML_TPOI a site record)
MLS_RES         equ 20h
MLS_FIRED       equ 40h
MLS_ANY         equ 80h
ML_INSYS        equ 0FEh
ML_NOLIM        equ 0FFh
RRRN_TALKX      equ 730         ; 4: THE TALKS' LASTING COSTS (RR_ABI 149,
                                ; REGULUS-SPEC 20.16; rrtalk.talkx_*): db the
                                ; flags (RRTX_*), db 0, dw THE DEBT (credits
                                ; owed to the faction in RRTX_CRED's bits)
RRTX_TRACK      equ 1           ;   a TRACKER on the hull: NAV's odds byte's
                                ;   bit 7 (x5/4); the next lane clears both
RRTX_JAM0       equ 4           ;   utility slot 0 JAMMED (bit 3 slot 1): the
RRTX_JAM        equ 0Ch         ;   derivation flies none there; the next
                                ;   DOCK clears them
RRTX_CRED       equ 70h         ;   the DEBT's creditor faction (1..6) << 4
RRTX_CREDSH     equ 4
RRTX_DEBT       equ 2           ;   (the debt's word)
RRRN_TRADE      equ 734         ; 64: THE TRADE RECORDS (RR_ABI 167, REGULUS-
                                ; SPEC 28.5; rrship.trade_get/trade_put): 16 x
                                ; (db RRTR_LIVE | node, db poi << 4 | the
                                ; good's index in MKT_GOODS, db net signed -
                                ; > 0 sold to it, < 0 bought from it - db the
                                ; run_jumps low byte when net last moved)
RRTR_LIVE       equ 80h
RRTR_N          equ 16
RRRN_MKIND      equ 798         ; 32: THE STATIONS' KINDS (RR_ABI 167, 28.6):
                                ; a byte a node, the market key's three
                                ; stations' kinds (2 bits each, key order: 0
                                ; STATION, 1 WORKS, 2 PORT, 3 FORT) - NAV's
                                ; fa_stamp writes it with the key
RRRN_MNEAR      equ 830         ; 32: THE STATIONS BESIDE A SETTLEMENT (RR_ABI
                                ; 176, REGULUS-SPEC 28.17.5): a byte a node,
                                ; bit k the market key's station k ORBITS a
                                ; settled planet (its POI's parent passes
                                ; 28.12.2's planet test; rrship.market_near) -
                                ; NAV's fa_stamp writes it with the key; the
                                ; engine's MADE NEARBY reads it; bit 3 + k
                                ; (RR_ABI 181, 28.18.4) that planet is a
                                ; WORLD (else a ROCK)
RRRN_BMASK      equ 862         ; 18: THE BOARDS' TAKEN ROWS (RR_ABI 180,
                                ; REGULUS-SPEC 24.9.1, 19.18.10): a NIBBLE a
                                ; station run record (record k: byte k >> 1,
                                ; the low nibble k even), bit r its board's
                                ; draw row r TAKEN this run (bit 3 spare) -
                                ; STN's st_tmsn sets it, st_bget hides the
                                ; row; NAV's sr_make drops the nibble with
                                ; its record and clears a new record's
RRRN_MPLAN      equ 880         ; 32: THE SETTLED PLANETS' GOODS (RR_ABI 181,
                                ; REGULUS-SPEC 28.18.4): a byte a node, bit j
                                ; a settled planet there makes the j-th of
                                ; rrship.PLANET_GOODS (the engine's tr_plg) -
                                ; NAV's fa_stamp writes it with the key
RRRN_NODES      equ 912         ; 32 x 8: x, y, tier | sector << 4, faction,
                                ; four neighbours (0FFh none) - the saved
                                ; part ends here (RRRS_RUN's 912 bytes; 880
                                ; until RR_ABI 181, 862
                                ; until RR_ABI 180, 830
                                ; until RR_ABI 179, 734
                                ; until RR_ABI 167, 730
                                ; until RR_ABI 149, 650
                                ; until RR_ABI 138, 586
                                ; until RR_ABI 130, 410 until 113, 362
                                ; until 110, 276 until 104)
%if RRRS_RUN + RRRN_NODES > RRRS_SUM
 %error "rrabi: a slot record holds the RUN block's saved part"
%endif
RRRN_NAMES      equ 1168         ; 32 x 8: the nodes' names, NUL-padded
RRRN_LANE       equ 1424        ; 16: the lane in flight (G6), RRLN_*:
RRLN_HDR        equ 0           ;   db 1: the recording's head record is
                                ;   run_stage (the system the segment began
                                ;   in), 0: RRST_SYS (18.20)
RRLN_GEN        equ 1           ;   db the destination's generation: 0 idle,
                                ;   1 under way, 2 made
RRLN_SETUPS     equ 2           ;   dw RRST_SETUPS (RRST_FIGHTS before RR_ABI
                                ;   43: it counted setups) and RRSR_T0 as NAV last saw
RRLN_T0         equ 4           ;   dw them (a fresh segment: the pair moved)
RRLN_ON         equ 6           ;   db 1 while a slice of the generation runs
                                ;   (rg_yield's door: 0 everywhere else)
RRLN_SANCH      equ 8           ;   3 x (db a hidden site's id, 0FFh none; db
                                ;   its ANCHOR POI): NAV writes them at every
                                ;   entry (REGULUS-SPEC 22.9); its tick finds
                                ;   by them (si_tick)
RRLN_SHERE      equ 14          ;   db HERE as si_tick last saw it (22.9: a
                                ;   change is an arrival)
RRLN_SFACT      equ 15          ;   db (RR_ABI 165, REGULUS-SPEC 27.7) the last
                                ;   ARRIVAL's STRANDING facts (nv_sfacts):
                                ;   SHL's EVT_SYSREC writes them as the
                                ;   record's head byte 2, so a replay reads
                                ;   what the guest did (RRST_SYS keeps 1)
RRRN_STAGE      equ 1440        ; 512: the next system's record (G6)
RRRN_WORK       equ 1952        ; 512: the galaxy generator's scratch
RRRN_DSTAT      equ 2464        ; 48: a DERIVED stat block (RR_ABI 38,
                                ; REGULUS-SPEC 19.3, 19.6): what the link's
                                ; RRSL_PSTAT hands FLT. Unsaved scratch, the
                                ; RUN block's last field (48 since RR_SIMVER
                                ; 25: the weapon record's split, 12.7.2)
RRST_DSTAT      equ RRST_RUN + RRRN_DSTAT
RRRN_SDIG       equ 2512        ; 64: THE SITES' DIGEST (RR_ABI 115, REGULUS-
                                ; SPEC 22.14; rrsite.digest): a dw a node, its
                                ; GENERATED sites' kinds (site k in bits
                                ; 4k..4k+3, 0 past the last). NAV's si_dig
                                ; writes it at NEW RUN and CONTINUE (rg_cent);
                                ; rrintel.inc's in_sent reads it, so a module
                                ; without the generator lists any node's
                                ; sites. Unsaved
RRRN_LCOST      equ 2576        ; 32: THE LANES' JUMP FUEL (RR_ABI 175,
                                ; REGULUS-SPEC 27.3.1; rrgal.lcost_bytes): a
                                ; byte a node, its lane slot k's cost (1-3)
                                ; in bits 2k..2k+1. NAV's g_lcost writes it
                                ; at NEW RUN and CONTINUE (with the galaxy);
                                ; NAV charges and SCR draws from it. Unsaved
RRRN_SIZE       equ 2608
RRST_PRIV       equ (RRST_RUN + RRRN_SIZE + 15) & ~15  ; FLT's private
                                ; scratch, from the RUN block's end to
                                ; STATE's (RR_ABI 53: DERIVED - the RUN block
                                ; grows and FLT's scratch and STATE follow,
                                ; REGULUS-SPEC 2.1; 0x2400 at RR_ABI 34-45)
%if RRST_NAV + RRNV_MAX > RRST_SIMMAX || RRST_RUN + RRRN_SIZE > RRST_PRIV
 %error "rrabi: Phase 2's part of STATE overlaps its neighbours"
%endif
; H4's NAMES FOR THE RUN BLOCK v3 (RR_ABI 39; JOINED in H1, RR_ABI 40).
; Until H1 STN read and wrote the v3 fields at RRST_RUN3, a staging image
; past RRST_DSTAT. H1 made the block v3 itself: RRST_RUN3 IS RRST_RUN, and
; every RRR3_* / RRS3_* is the RRRN_* / RRSH_* of the same value - so STN
; reads and writes the run's real ship record, credits, hold and loot, and
; the save carries them (19.7). The staging area is gone. The names stay
; for STN's source; a later STN edit may use RRRN_* / RRSH_* directly.
RRST_RUN3       equ RRST_RUN
RRR3_SHIP       equ RRRN_SHIP
RRS3_SET        equ RRSH_SET
RRS3_CLASS      equ RRSH_CLASS
RRS3_HULL       equ RRSH_HULL
RRS3_SHIELD     equ RRSH_SHIELD
RRS3_ENERGY     equ RRSH_ENERGY
RRS3_AMMO       equ RRSH_AMMO
RRS3_FLARES     equ RRSH_FLARES
RRS3_ROUTE      equ RRSH_ROUTE
RRS3_PARTS      equ RRSH_PARTS
RRS3_BRK        equ RRSH_BRK
RRS3_HDMG       equ RRSH_HDMG
RRR3_CREDITS    equ RRRN_CREDITS
RRR3_BG         equ RRRN_BG
RRR3_INTRO      equ RRRN_INTRO
RRR3_HOLD       equ RRRN_HOLD
RRR3_PERKS      equ RRRN_PERKS
RRR3_LOOT       equ RRRN_LOOT
RRR3_HOOKS      equ RRRN_HOOKS
RRR3_SAVED      equ RRRN_NODES      ; the saved part's length (912, RR_ABI 181; 880, 180; 862, 179; 830, 167; 734, 149; 730, 138; 650, 130; 586, 113)
%if RRR3_SAVED != 912 || RRR3_CREDITS != 66 || RRR3_HOLD != 72 || RRR3_LOOT != 140
 %error "rrabi: H4's names are the RUN block v3's offsets"
%endif
RRLF_LIVE       equ 1           ; a loot record's flags (19.10): LIVE, a POD's,
RRLF_POD        equ 2           ;   HERE (the pod is in the ship's area: H6
RRLF_HERE       equ 4           ;   keeps it), bits 4-7 the pod's GROUP 1..15
%if RRST_REC + RRSR_DATA + RRSR_MAX * 3 > RRST_RSTART || RRST_RCK + RRCK_MAX * 2 > RRST_RUN
 %error "rrabi: STATE's map overlaps itself"
%endif

; --- the modes: rows of the spine's mode table (REGULUS-SPEC 15) -----------
RRMO_TITLE      equ 0           ; the title, a ship turning (SHL) - the door's
RRMO_SETUP      equ 1           ; Skirmish setup (SHL)
RRMO_FLIGHT     equ 2           ; the fight (FLT, R3D, VID; SHL watches)
RRMO_RESULT     equ 3           ; the fight's result (SHL), the view frozen
RRMO_DEMO       equ 4           ; the attract demo: a shipped recording, played
RRMO_SYSTEM     equ 5           ; flying in a system: FLT and NAV tick (17)
RRMO_JUMP       equ 6           ; a jump: NAV ticks alone
RRMO_MAP        equ 7           ; the system map: NAV's screen, no tick
RRMO_DOCK       equ 8           ; an interaction's screen (docked): no tick
RRMO_PANEL      equ 9           ; a PANEL that takes the view (17.12): no tick
RRMO_LANE       equ 10          ; a LANE between systems (18.20): NAV ticks
RRMO_HOLD       equ 11          ; the INVENTORY in the view (STN, 19.13): no tick
RRMO_STATION    equ 12          ; the STATION screen in the view (STN): no tick
RR_NMODE        equ 13
; a mode row's TOPIC byte (rr_modetop; REGULUS-SPEC 19.11, 19.13): the low
; nibble a topic (RRK_*, 0 none) read into MODELS' topic window when the
; row is set and the window holds another - at a door, or by the return
; door from inside the bracket (a MISS)...
RRTP_ID         equ 0Fh
RRTP_SOFT       equ 40h         ; ...read at a door only: no return door for it
RRTP_CLOB       equ 80h         ; the row's frames may write the window (SCR's
                                ; save-under, NVP_SAVE): it holds no topic after
; the mode flags (the spine's rr_modeflg, a byte a row)
RRMF_SPKMUS     equ 1           ; the speaker may play music (RRSNI_SPKMUS)
RRMF_KEYS       equ 2           ; the keys, Esc too, go to the mode modules
RRMF_VSET       equ 4           ; entered inside the bracket: the video mode
                                ; is set afresh and VID draws its cockpit
RRMF_KEYM3      equ 8           ; the key queue's owner is slot M3 (NAV's
                                ; screens), not M1 - REGULUS-SPEC 17.21
RRMF_CKPT       equ 16          ; its frame keeps VID's cockpit as a VSET mode
                                ; drew it: a VSET mode entered from it sets no
                                ; video mode (JUMP -> SYSTEM, Wave N4)
RRMF_KEYM4      equ 32          ; the key queue's owner is slot M4 (STN: the
                                ; hold's and the station's screens, 19.13)

; --- the PANEL's situations (REGULUS-SPEC 17.12): which FORM a situation
; uses is a table of the panel's module (situation -> form), never a test
RRPS_POI        equ 1           ; the overlay is on and the crosshair is over
                                ; a POI: its info - CONSOLE; or, out of nav
                                ; mode, S on the LOCAL thing (HERE, 17.12.3)
RRPS_SCAN_FIGHT equ 2           ; a scan in combat (the enemy) - CONSOLE
RRPS_SCAN_DEEP  equ 3           ; a deep scan out of combat - VIEWFINDER
RRPS_HAIL_STN   equ 4           ; hailing a station - VIEWFINDER
RRPS_HAIL_TAKEN equ 5           ; a hail the player accepted (it may end in a
                                ; choice) - VIEWFINDER
RRPS_COUNT      equ 6

; --- the loop's clock --------------------------------------------------------
RR_RATE_DIV     equ 32768       ; FSXF_RATE's divisor: 36.41 Hz, 2 x the tick
RR_TICKCAP      equ 4           ; ticks one frame may catch up: slow, never spiral

; =============================================================================
; A MODULE'S SOURCE (rrvid.asm is the worked example):
;
;     %include "rrabi.inc"
;     RR_MODULE RRM_VID, RRS_V
;         RR_VERB vid_init          ; 0 INIT
;         RR_VERB vid_exit          ; 1 EXIT
;         RR_VERB vid_info          ; 2 INFO
;         RR_VERB vid_selftest      ; 3 SELFTEST
;         RR_VERB vid_present       ; 4.. the slot class's
;     RR_VERBS_END
;     ...code and data...
;     vid_rows equ rr_image_end + 0 ; bss: an equ chain off rr_image_end
;     RR_MODULE_END 416             ; bytes of bss
;
; rr_ctx is the context block; `mov es, [rr_ctx + RRC_COMPOSE]` is how a
; shared segment is reached, and RR_SVC is how the spine is asked.
; =============================================================================
%macro RR_MODULE 2
    cpu 8086
    bits 16
    org 0
rr_hdr:
    db 'RRM1'
    db %1, RR_ABI, %2
    db (rr_verbs_end - rr_verbs) / 2
    dw rr_image_end
    dw RR_MOD_BSS
rr_ds:
    dw 0
    dw rr_ctx
rr_verbs:
 %if ($ - $$) != RRH_VERBS
  %error "RR_MODULE: the header is RRH_VERBS bytes"
 %endif
%endmacro

%macro RR_VERB 1
    dw %1
%endmacro

%macro RR_VERBS_END 0
rr_verbs_end:
 %if (rr_verbs_end - rr_verbs) < RRV_FIRST * 2
  %error "RR_VERBS_END: a module has INIT, EXIT, INFO and SELFTEST at least"
 %endif
rr_ctx:
    times RRC_SIZE db 0
%endmacro

%macro RR_MODULE_END 1
rr_image_end:
RR_MOD_BSS equ (%1)
%endmacro

; RR_SVC n - ask the spine for service n (RRSV_*). AH is the service's, so a
; service's own byte argument rides in AL. The spine's data segment is pushed
; for it (it may read nothing through CS to find its own) and popped by its
; RETF. DS must be the MODULE's own at the call: the vector is in rr_ctx.
%macro RR_SVC 1
    mov ah, %1
    push word [rr_ctx + RRC_SDS]
    call far [rr_ctx + RRC_SVC]
%endmacro

; RR_SNDPOLL - the sound service point from inside a long loop (REGULUS-SPEC
; 5.2, 14.2): RRSV_SNDPOLL when the spine's sound-due word says a rate period
; is owed, else a compare. DS = the module's own. Keeps every register; the
; flags are lost
%macro RR_SNDPOLL 0
    push es
    mov es, [rr_ctx + RRC_SDS]
    cmp word [es:RR_SDUE_OFF], 0
    pop es
    je %%no
    push ax
    RR_SVC RRSV_SNDPOLL
    pop ax
%%no:
%endmacro

; RR_JTANK - (REGULUS-SPEC 15.10, 27.5, rrship.jtank_of) AL = a class's
; jump tank: + 1 a CROWNS level (UNITS since RR_ABI 165; 10 until then), the
; level the byte %1 (the run's run_perks[3]; at most RRSHP_JRUNMAX - the
; store's three and MOREL's kit, 15.10.4 - a hostile byte fenced, as
; rrship.jtank_of fences it). Clobbers DX
RR_JRUNMAX      equ 4           ; (rrship.JTANK_RUNMAX)
%macro RR_JTANK 1
    mov dl, %1
    cmp dl, RR_JRUNMAX
    jbe %%l
    mov dl, RR_JRUNMAX
%%l:
    add al, dl
%endmacro

; RR_JROW %1 - (15.10) STN's class row: SI -> its row of stn_classes ->
; SI -> %1, a copy of it in the module's BSS whose STNC_JTANK is the run's
; (RR_JTANK) - one row, made at every station's open: the table itself is
; never written, so a station opened twice adds the level once. %1 is bss
; (48 bytes at most), never the image: a resident module's code is not
; written (7.4's PIN rule, and on kern_mega a code selector). Keeps all but
; SI and the flags
%macro RR_JROW 1
    push ax
    push cx
    push dx
    push di
    push es
    push ds
    pop es
    mov di, %1
    mov cx, STNC_SIZE * (1 / (STNC_SIZE <= 48)) ; (a longer row: an error)
    cld
    rep movsb
    mov es, [rr_ctx + RRC_STATE]
    mov al, [%1 + STNC_JTANK]
    RR_JTANK [es:RRST_RUN + RRRN_PERKS + 3]
    mov [%1 + STNC_JTANK], al
    mov si, %1
    pop es
    pop di
    pop dx
    pop cx
    pop ax
%endmacro

%endif
