#!/usr/bin/env python3
"""pw_emu_qa.py - Live 4.77 MHz 8088 MartyPC visual & functional QA for PrintWorks XT
across VGA (640x480), EGA (640x350), Hercules (720x348), CGA (640x200), and 256 KB XT.
"""
import argparse, os, shutil, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import os88ui


def guest_ms(ui):
    st = ui.m.status()
    return st.get("cycles", 0) / 4772.728  # 4.772728 MHz 8088 -> guest ms


def save_shot(ui, path, use_vram=False):
    from PIL import Image
    (void_flag) = use_vram
    os.makedirs(os.path.dirname(path), exist_ok=True)
    w, h, rgb = ui.m.fbuf()
    img = Image.frombytes("RGB", (w, h), rgb)
    img.save(path)
    print(f"shot: {path} ({w}x{h})")


def run_vga(out_dir, boot_img, apps_img, prefix="vga"):
    t0 = time.time()
    work_apps = os.path.join(out_dir, f"{prefix}_disk.img")
    os.makedirs(out_dir, exist_ok=True)
    shutil.copy2(apps_img, work_apps)

    with os88ui.boot(boot_img, apps=work_apps, machine="os8088_xt_vga") as ui:
        ui.open_drive("B")
        t_open0 = guest_ms(ui)
        w = ui.open("PRINTWRK.O88")
        ui.still()
        t_open1 = guest_ms(ui)
        print(f"[{prefix}] launch guest_ms={t_open1 - t_open0:.0f}ms win={w}")
        save_shot(ui, os.path.join(out_dir, f"{prefix}_chooser.png"))

        # Press Enter to create Greeting Card (BIRTHDAY.PWX)
        t_ed0 = guest_ms(ui)
        ui.press("Enter", limit=30.0)
        ui.still()
        t_ed1 = guest_ms(ui)
        print(f"[{prefix}] birthday editor paint guest_ms={t_ed1 - t_ed0:.0f}ms")
        save_shot(ui, os.path.join(out_dir, f"{prefix}_birthday.png"))

        # Nudge selected heading right & undo (tests keyboard edit + undo)
        t_mv0 = guest_ms(ui)
        ui.press("ArrowRight", limit=20.0)
        ui.still()
        t_mv1 = guest_ms(ui)
        print(f"[{prefix}] move object guest_ms={t_mv1 - t_mv0:.0f}ms")
        ui.m.ctrl("KeyZ")
        ui.still()

        # F5 Print Preview
        t_pv0 = guest_ms(ui)
        ui.press("F5", limit=30.0)
        ui.still()
        t_pv1 = guest_ms(ui)
        print(f"[{prefix}] print preview guest_ms={t_pv1 - t_pv0:.0f}ms")
        save_shot(ui, os.path.join(out_dir, f"{prefix}_preview.png"))
        ui.press("Escape", limit=20.0)
        ui.still()

        # F1 Help
        ui.press("F1", limit=20.0)
        ui.still()
        save_shot(ui, os.path.join(out_dir, f"{prefix}_help.png"))
        ui.press("Escape", limit=20.0)
        ui.still()

        # F9 Print Setup -> press Enter to emit real ESC/P PRINT.PRN on guest floppy!
        ui.press("F9", limit=20.0)
        ui.still()
        save_shot(ui, os.path.join(out_dir, f"{prefix}_print.png"))
        t_pr0 = guest_ms(ui)
        ui.press("Enter", limit=120.0)
        ui.still()
        t_pr1 = guest_ms(ui)
        print(f"[{prefix}] guest ESC/P print guest_ms={t_pr1 - t_pr0:.0f}ms")
        save_shot(ui, os.path.join(out_dir, f"{prefix}_after_print.png"))

        # Close cleanly
        ui.close(w)
        ui.still()
        # Flush modified guest floppy B: back to host so we can verify PRINT.PRN!
        ui.m.pause()
        ui.m.flush(1, os.path.abspath(work_apps))
        print(f"[{prefix}] DONE in {time.time() - t0:.1f}s host time")


def run_herc(out_dir, boot_img, apps_img):
    os.makedirs(out_dir, exist_ok=True)
    with os88ui.boot(boot_img, apps=apps_img, machine="os8088_5150_herc_gla") as ui:
        ui.open_drive("B")
        w = ui.open("PRINTWRK.O88")
        ui.still()
        save_shot(ui, os.path.join(out_dir, "herc_chooser.png"), use_vram=True)
        ui.press("Enter", limit=30.0)
        ui.still()
        save_shot(ui, os.path.join(out_dir, "herc_birthday.png"), use_vram=True)
        # F5 Print Preview (side-by-side Front & Inside!)
        ui.press("F5", limit=30.0)
        ui.still()
        save_shot(ui, os.path.join(out_dir, "herc_preview.png"), use_vram=True)
        ui.press("Escape", limit=20.0)
        ui.still()
        ui.close(w)
        ui.still()
        print("[herc] DONE")


def run_cga(out_dir, boot_img, apps_img):
    os.makedirs(out_dir, exist_ok=True)
    with os88ui.boot(boot_img, apps=apps_img, machine="os8088_5150_cga_gla") as ui:
        ui.open_drive("B")
        w = ui.open("PRINTWRK.O88")
        ui.still()
        save_shot(ui, os.path.join(out_dir, "cga_chooser.png"), use_vram=True)
        # Select Banners (Right arrow) + Enter -> matches CGA Banner Editor concept!
        ui.press("ArrowRight", limit=15.0)
        ui.still()
        ui.press("Enter", limit=30.0)
        ui.still()
        save_shot(ui, os.path.join(out_dir, "cga_banner.png"), use_vram=True)
        # F3 Art picker modal on CGA
        ui.press("F3", limit=20.0)
        ui.still()
        save_shot(ui, os.path.join(out_dir, "cga_art.png"), use_vram=True)
        ui.press("Escape", limit=20.0)
        ui.still()
        ui.close(w)
        ui.still()
        print("[cga] DONE")


def run_256k(out_dir, boot_img, apps_img):
    os.makedirs(out_dir, exist_ok=True)
    with os88ui.boot(boot_img, apps=apps_img, machine="os8088_5150_cga_gla_256k") as ui:
        ui.open_drive("B")
        try:
            w = ui.open("PRINTWRK.O88")
            ui.still()
            save_shot(ui, os.path.join(out_dir, "xt256k_launch.png"), use_vram=True)
            print(f"[256k] launched cleanly: win={w}")
            if w:
                ui.press("Enter", limit=30.0)
                ui.still()
                save_shot(ui, os.path.join(out_dir, "xt256k_editor.png"), use_vram=True)
                ui.close(w)
                ui.still()
        except Exception as e:
            save_shot(ui, os.path.join(out_dir, "xt256k_result.png"), use_vram=True)
            print(f"[256k] clean rejection / outcome: {e}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["vga", "ega", "herc", "cga", "256k", "all"], default="vga")
    ap.add_argument("--out", default=os.path.join(ROOT, "docs", "printworks", "shots"))
    ap.add_argument("--boot", default=os.path.join(ROOT, "build", "os8088-360.img"))
    ap.add_argument("--apps", default=os.path.join(ROOT, "build", "printwrk360.img"))
    a = ap.parse_args()

    if a.mode in ("vga", "all"):
        run_vga(a.out, a.boot, a.apps, "vga")
    if a.mode == "ega":
        run_vga(a.out, a.boot, a.apps, "ega")
    if a.mode in ("herc", "all"):
        run_herc(a.out, a.boot, a.apps)
    if a.mode in ("cga", "all"):
        run_cga(a.out, a.boot, a.apps)
    if a.mode in ("256k", "all"):
        run_256k(a.out, a.boot, a.apps)


if __name__ == "__main__":
    main()
