; HDDTOOL.DRV / INSTALL.O88 driver-selection extension, SPEC.md 117.11.3.
%ifndef IN_DRVCHOICE_INC
%define IN_DRVCHOICE_INC
HDI_GO_CFG     equ 5
HDI_SETUP_DEVS equ 6
HDI_SETUP_GO   equ 7
HDI_LIBRARY    equ 8
HDIV_SOURCE    equ 2           ; the setup disk itself
HDIV_UNSAFE    equ 3           ; BIOS identity unresolved
HDIC_WANT   equ HDIB_SIZE
HDIC_ANS    equ HDIC_WANT + 2
HDIC_RESULT equ HDIC_ANS + 2     ; 0 no choice, 1 saved, 2 not saved
HDIL_SERIAL    equ HDIC_RESULT + 1  ; expected FAT volume serial, dword
HDIC_SIZE   equ HDIL_SERIAL + 4
IN_DRIVER_MASK equ (1 << 0) | (1 << 4) | (1 << 7) | (1 << 8) | (1 << 9)
%define IN_DRIVER_BITS (1 << 0), (1 << 4), (1 << 7), (1 << 8), (1 << 9)
%define IN_DRIVER_FILES 'SOUND.DRV', 'ETHER.DRV', 'EMS.DRV', 'CDROM.DRV', 'VESA.DRV'
%endif
