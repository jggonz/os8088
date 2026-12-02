#!/usr/bin/env python3
"""Hardware-free imager safety and workflow tests: python3 tests/unit/t_imager.py."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
import os88imager as imager
import os88disk


def disk(**changes):
    data = dict(DeviceIdentifier='disk4', WholeDisk=True, Internal=False,
                BusProtocol='USB', Writable=True, RemovableMedia=True,
                TotalSize=64 * 1024**2, MediaName='USB flash drive',
                DeviceTreePath='IOService/USB/stick', MediaUUID='medium-1')
    data.update(changes)
    return data


def hdd(path, nsec=200):
    """A --hdd image as image_kind and os88disk.hdd_retarget both read it:
    one active type-04 entry at LBA 63 whose CHS columns agree with the
    boot record's 16 x 63 BPB there."""
    img = bytearray(nsec * 512)
    ent = bytearray(16)
    ent[0], ent[4] = 0x80, 0x04
    ent[1:4] = os88disk.hdd_chs(63)
    ent[5:8] = os88disk.hdd_chs(nsec - 1)
    struct.pack_into('<II', ent, 8, 63, nsec - 63)
    img[446:462] = ent
    img[510:512] = b'\x55\xaa'
    struct.pack_into('<HHI', img, 63 * 512 + 24, 63, 16, 63)
    img[63 * 512 + 510:63 * 512 + 512] = b'\x55\xaa'
    path.write_bytes(img)
    return path


def floppy(path, size=1440 * 1024):
    header = bytearray(512)
    header[510:] = b'\x55\xaa'
    struct.pack_into('<H', header, 11, 512)
    struct.pack_into('<H', header, 19, size // 512)
    header[16] = 2
    with path.open('wb') as out:
        out.write(header)
        out.truncate(size)
    return path


def cd_image(path):
    with path.open('wb') as out:
        out.seek(16 * 2048)
        out.write(b'\x01CD001\x01')
    return path


def fat16(path):
    hdd(path, 20000)
    data = bytearray(path.read_bytes())
    lay = os88disk.hdd_layout(20000 - 63)
    base = 63 * 512
    struct.pack_into('<HBHBHH', data, base + 11, 512, lay.spc, lay.rsvd,
                     lay.nfats, lay.root_ent, lay.tot)
    struct.pack_into('<H', data, base + 22, lay.fatsz)
    fat = os88disk.Fat(lay, 0xf8)
    for i in range(2):
        off = base + (lay.fat_lba + i * lay.fatsz) * 512
        data[off:off + len(fat.buf)] = fat.buf
    path.write_bytes(data)
    return path


class ImagerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()

    def test_catalog_all_floppy_geometries_nested_and_iso_usb(self):
        for size in imager.FLOPPY_SIZES:
            floppy(self.root / ('os8088-%d.img' % size), size)
        sub = self.root / 'small'
        sub.mkdir()
        floppy(sub / 'apps.img')
        cd_image(self.root / 'os8088.iso')
        usb = self.root / 'os8088-usb.img'
        header = bytearray(512)
        header[510:] = b'\x55\xaa'
        header[446] = 0x80
        header[450] = 4
        struct.pack_into('<II', header, 454, 63, 100)
        with usb.open('wb') as out:
            out.write(header)
            out.truncate(163 * 512)
        (self.root / 'bad.img').write_bytes(header)  # partition past EOF
        (self.root / 'bad.iso').write_bytes(b'not an iso')
        (self.root / 'scratch.img').write_bytes(bytes(1440 * 1024))
        catalog, errors = imager.images(self.root)
        self.assertEqual(errors, [])
        self.assertEqual(sorted(i['kind'] for i in catalog), ['cd'] + ['floppy'] * 5 + ['usb'])

    def test_setup_build_and_release_catalog(self):
        media = {
            'setup.img': ('floppy', 1440, False),
            'setup-120.img': ('floppy', 1200, False),
            'setup-720.img': ('floppy', 720, False),
            'setup-360.img': ('floppy', 360, False),
            'megasetup.img': ('floppy', 1440, True),
            'megasetup120.img': ('floppy', 1200, True),
            'setup-usb.img': ('usb', None, False),
            'megasetup-usb.img': ('usb', None, True),
            'setup.iso': ('cd', None, False),
            'megasetup.iso': ('cd', None, True),
            '1440K/SETUP144.IMG': ('floppy', 1440, False),
            '1200K/SETUP120.IMG': ('floppy', 1200, False),
            '720K/SETUP720.IMG': ('floppy', 720, False),
            '360K/SETUP360.IMG': ('floppy', 360, False),
            '1440K/286-PLUS/SETUP144.IMG': ('floppy', 1440, True),
            '1200K/286-PLUS/SETUP120.IMG': ('floppy', 1200, True),
            'LIVE/SETUPUSB.IMG': ('usb', None, False),
            'LIVE/SETUP.ISO': ('cd', None, False),
            'LIVE/286-PLUS/SETUPUSB.IMG': ('usb', None, True),
            'LIVE/286-PLUS/SETUP.ISO': ('cd', None, True),
        }
        for name, (kind, size, _) in media.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            if kind == 'floppy':
                floppy(path, size * 1024)
            elif kind == 'usb':
                hdd(path)
            else:
                cd_image(path)
        hdd(self.root / 'LIVE/LIVEUSB.IMG')
        cd_image(self.root / 'LIVE/OS8088.ISO')
        invalid = self.root / 'invalid/SETUPUSB.IMG'
        invalid.parent.mkdir()
        invalid.write_bytes(b'no disk header')

        catalog, errors = imager.images(self.root)
        self.assertFalse(errors)
        by_name = {Path(item['path']).relative_to(self.root).as_posix(): item
                   for item in catalog}
        self.assertEqual(set(by_name), set(media) | {'LIVE/LIVEUSB.IMG', 'LIVE/OS8088.ISO'})
        for name, (kind, size, protected) in media.items():
            with self.subTest(name=name):
                item = by_name[name]
                self.assertEqual(item['kind'], kind)
                edition = '286+ protected mode' if protected else '8088 real mode'
                self.assertEqual(item['label'], 'Setup installer, ' + edition)
                if size:
                    self.assertTrue(imager.compatible({'kind': 'floppy', 'size': size * 1024}, item))
                    self.assertFalse(imager.compatible({'kind': 'floppy', 'size': size * 1024 + 512}, item))
        for name in ('LIVE/LIVEUSB.IMG', 'LIVE/OS8088.ISO'):
            self.assertEqual(by_name[name]['label'], 'Live desktop, 8088 real mode')

    def test_missing_catalog(self):
        catalog, errors = imager.images(self.root / 'missing')
        self.assertFalse(catalog)
        self.assertTrue(errors)

    def test_reject_unsafe_or_unknown_disks(self):
        for changes in ({'Internal': True}, {'Internal': None}, {'WholeDisk': False},
                        {'BusProtocol': 'Thunderbolt'}, {'Writable': False},
                        {'RemovableMedia': False}, {'DeviceIdentifier': 'disk4s1'},
                        {'TotalSize': 0}):
            with self.subTest(changes=changes):
                self.assertIsNone(imager.disk_device(disk(**changes), {'disk0'}))
        self.assertIsNone(imager.disk_device(disk(), {'disk4'}))
        self.assertEqual(imager.disk_device(disk(), {'disk0'})['kind'], 'usb')

    def test_diskutil_usb_inventory_uses_whole_disk_key(self):
        # Fields observed on the attached 16 GB USB stick. diskutil emits
        # WholeDisk, not Whole; the latter silently hid every physical disk.
        observed = {
            'DeviceIdentifier': 'disk7', 'ParentWholeDisk': 'disk7',
            'WholeDisk': True, 'Internal': False, 'BusProtocol': 'USB',
            'RemovableMedia': True, 'Writable': True,
            'TotalSize': 15728640000, 'MediaName': 'ProductCode',
        }
        with patch.object(imager, 'boot_disks', return_value={'disk0'}), \
                patch.object(imager, 'plist', return_value={'WholeDisks': ['disk7']}), \
                patch.object(imager, 'info', return_value=observed):
            found = imager.disks()
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]['id'], 'disk7')
        self.assertEqual(found[0]['kind'], 'usb')
        self.assertEqual(found[0]['size'], 15728640000)
        for value in (False, None):
            self.assertIsNone(imager.disk_device(dict(observed, WholeDisk=value), {'disk0'}))
        self.assertIsNone(imager.disk_device(observed, {'disk7'}))

    def test_whole_boot_device_without_parent(self):
        with patch.object(imager, 'info', return_value={
                'DeviceIdentifier': 'disk7', 'WholeDisk': True}):
            self.assertEqual(imager.boot_disks(), {'disk7'})

    def test_floppy_bridge_capacity_and_empty_drive(self):
        device = imager.disk_device(disk(MediaName='TEAC UF000x Media',
                                         TotalSize=720 * 1024), {'disk0'})
        self.assertEqual(device['kind'], 'floppy')
        self.assertTrue(imager.compatible(device, {'kind': 'floppy', 'size': 720 * 1024}))
        self.assertFalse(imager.compatible(device, {'kind': 'floppy', 'size': 360 * 1024}))
        self.assertFalse(imager.compatible(device, {'kind': 'usb', 'size': 720 * 1024}))
        empty = imager.disk_device(disk(MediaName='USB FDD', TotalSize=0), {'disk0'})
        self.assertEqual(empty['kind'], 'floppy')
        self.assertFalse(imager.compatible(empty, {'kind': 'floppy', 'size': 720 * 1024}))

    def test_usb_capacity(self):
        self.assertFalse(imager.compatible({'kind': 'usb', 'size': 10}, {'kind': 'usb', 'size': 11}))
        self.assertTrue(imager.compatible({'kind': 'usb', 'size': 11}, {'kind': 'usb', 'size': 11}))

    def test_apfs_physical_boot_stores(self):
        values = {'/': {'ParentWholeDisk': 'disk3', 'APFSPhysicalStores': [
            {'APFSPhysicalStore': 'disk0s2'}, {'APFSPhysicalStore': 'disk4s2'}]},
            'disk0s2': {'ParentWholeDisk': 'disk0'}, 'disk4s2': {'ParentWholeDisk': 'disk4'}}
        with patch.object(imager, 'info', side_effect=values.__getitem__):
            self.assertEqual(imager.boot_disks(), {'disk0', 'disk4'})
        for data in ({}, {'APFSContainerReference': 'disk3', 'ParentWholeDisk': 'disk3'}):
            with patch.object(imager, 'info', return_value=data), self.assertRaises(imager.ImagerError):
                imager.boot_disks()

    def test_burners_filter_read_only_and_preserve_ids(self):
        outputs = [b'   Vendor Product Rev Bus SupportLevel\n1: wrong shape\n1  V CD-ROM 1 USB\n2  V Burner 2 USB\n',
                   b'CD-Write: none\n', b'CD-Write: -R, -RW\n']
        with patch.object(imager, 'command', side_effect=outputs):
            result = imager.burners()
        self.assertEqual([d['id'] for d in result], ['2'])

    def test_changed_device_and_unknown_boot_prevent_write(self):
        device = imager.disk_device(disk(), {'disk0'})
        with patch.object(imager, 'disks', return_value=[]), patch.object(imager, 'command') as cmd:
            with self.assertRaises(imager.ImagerError):
                imager.write_disk(self.root / 'missing.img', device, '')
            cmd.assert_not_called()

    def test_cancel_never_unmounts_or_escalates(self):
        path = floppy(self.root / 'system.img')
        device = imager.disk_device(disk(TotalSize=path.stat().st_size), {'disk0'})
        image = {'path': str(path), 'kind': 'floppy', 'size': path.stat().st_size}
        with patch('builtins.input', return_value='no'), patch.object(imager, 'command') as cmd, \
                patch.object(imager.subprocess, 'call') as call, contextlib.redirect_stdout(io.StringIO()):
            imager.perform(device, image)
            cmd.assert_not_called()
            call.assert_not_called()

    def test_selected_burner_and_verify_flag(self):
        path = cd_image(self.root / 'SETUP.ISO')
        catalog, _ = imager.images(self.root)
        device = {'id': '2', 'kind': 'cd', 'name': 'second burner'}
        with patch('builtins.input', return_value='2'), patch.object(imager, 'revalidate'), \
                patch.object(imager.subprocess, 'call', return_value=0) as call, \
                contextlib.redirect_stdout(io.StringIO()):
            imager.perform(device, catalog[0])
        self.assertEqual(call.call_args.args[0], ['drutil', '-drive', '2', 'burn', '-verify', str(path)])

    def test_stream_verifies_actual_bytes_and_preserves_trailing_capacity(self):
        payload = bytes(range(256)) * 4100
        target_path = self.root / 'target'
        target_path.write_bytes(b'X' * (len(payload) + 512))
        with target_path.open('r+b', buffering=0) as target, contextlib.redirect_stdout(io.StringIO()):
            imager.stream_and_verify(io.BytesIO(payload), target, len(payload), hashlib.sha256(payload).hexdigest())
        self.assertEqual(target_path.read_bytes(), payload + b'X' * 512)

    def test_setup_raw_writes_and_readback_use_selected_image(self):
        setup_floppy = floppy(self.root / 'SETUP720.IMG', 720 * 1024)
        setup_usb = hdd(self.root / 'SETUPUSB.IMG')
        for path, geometry in ((setup_floppy, None), (setup_usb, (64, 63))):
            with self.subTest(name=path.name):
                payload = path.read_bytes()
                device = imager.disk_device(disk(TotalSize=len(payload)) if geometry is None
                                            else disk(), {'disk0'})
                target = self.root / 'target'
                target.write_bytes(b'X' * len(payload))
                open_file = imager.os.open
                with patch.object(imager, 'revalidate') as revalidate, \
                        patch.object(imager, 'command') as command, \
                        patch.object(imager.os, 'open', side_effect=lambda *_: open_file(
                            target, imager.os.O_RDWR)), \
                        patch.object(imager.stat, 'S_ISCHR', return_value=True), \
                        contextlib.redirect_stdout(io.StringIO()) as out:
                    imager.write_disk(path, device, imager.digest_file(path), geometry)
                self.assertEqual(revalidate.call_count, 2)
                self.assertEqual([call.args[0][1] for call in command.call_args_list],
                                 ['unmountDisk', 'eject'])
                self.assertIn('Verified: SHA-256 match.', out.getvalue())
                want = os88disk.hdd_retarget(payload, *geometry) if geometry else payload
                self.assertEqual(target.read_bytes(), want)
                self.assertEqual(path.read_bytes(), payload)

    def test_zero_write_does_not_loop(self):
        class Stalled(io.BytesIO):
            def write(self, data):
                return 0
        with self.assertRaisesRegex(imager.ImagerError, 'stopped accepting'):
            imager.stream_and_verify(io.BytesIO(b'123'), Stalled(), 3, '')

    def test_readback_corruption_detected(self):
        class Corrupt:
            def __init__(self, f):
                self.f = f
            def __getattr__(self, name):
                return getattr(self.f, name)
            def read(self, size):
                data = self.f.read(size)
                return b'X' * len(data)
        with (self.root / 'target').open('w+b', buffering=0) as target, \
                contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(imager.ImagerError, 'mismatch'):
            imager.stream_and_verify(io.BytesIO(b'123'), Corrupt(target), 3, hashlib.sha256(b'123').hexdigest())

    def test_partial_writes_complete(self):
        class Partial:
            def __init__(self, f):
                self.f = f
            def __getattr__(self, name):
                return getattr(self.f, name)
            def write(self, data):
                return self.f.write(data[:2])
        payload = b'partial write test'
        with (self.root / 'target').open('w+b', buffering=0) as target, \
                contextlib.redirect_stdout(io.StringIO()):
            imager.stream_and_verify(io.BytesIO(payload), Partial(target), len(payload),
                                     hashlib.sha256(payload).hexdigest())
        self.assertEqual((self.root / 'target').read_bytes(), payload)

    def test_unmount_failure_never_opens_target(self):
        path = floppy(self.root / 'system.img')
        device = imager.disk_device(disk(TotalSize=path.stat().st_size), {'disk0'})
        with patch.object(imager, 'revalidate'), \
                patch.object(imager, 'command', side_effect=imager.ImagerError('busy')), \
                patch.object(imager.os, 'open') as raw_open, self.assertRaisesRegex(imager.ImagerError, 'busy'):
            imager.write_disk(path, device, imager.digest_file(path))
        raw_open.assert_not_called()

    def test_changed_image_never_unmounts(self):
        path = floppy(self.root / 'system.img')
        device = imager.disk_device(disk(TotalSize=path.stat().st_size), {'disk0'})
        with patch.object(imager, 'revalidate'), patch.object(imager, 'command') as cmd, \
                self.assertRaisesRegex(imager.ImagerError, 'Image changed'):
            imager.write_disk(path, device, 'old checksum')
        cmd.assert_not_called()

    def test_device_swap_after_unmount_never_opens_target(self):
        path = floppy(self.root / 'system.img')
        device = imager.disk_device(disk(TotalSize=path.stat().st_size), {'disk0'})
        with patch.object(imager, 'revalidate', side_effect=[None, imager.ImagerError('swapped')]), \
                patch.object(imager, 'command'), patch.object(imager.os, 'open') as raw_open, \
                self.assertRaisesRegex(imager.ImagerError, 'swapped'):
            imager.write_disk(path, device, imager.digest_file(path))
        raw_open.assert_not_called()

    def test_menu_rescan_selection_and_cancel(self):
        path = floppy(self.root / 'SETUP720.IMG', 720 * 1024)
        device = imager.disk_device(disk(TotalSize=path.stat().st_size), {'disk0'})
        with patch.object(imager.sys, 'platform', 'darwin'), \
                patch.object(imager, 'detect', return_value=([device], [])) as scan, \
                patch('builtins.input', side_effect=['r', '1', '1', 'cancel', 'q']), \
                patch.object(imager.subprocess, 'call') as call, contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(imager.main(['--images', str(self.root)]), 0)
        self.assertIn('SETUP720.IMG (720 KiB, Setup installer, 8088 real mode)', out.getvalue())
        self.assertEqual(scan.call_count, 3)
        call.assert_not_called()

    def test_build_setup_without_a_device_then_rescan(self):
        with patch.object(imager.sys, 'platform', 'darwin'), \
                patch.object(imager, 'detect', return_value=([], [])) as scan, \
                patch('builtins.input', side_effect=['1', 'q']), \
                patch.object(imager.subprocess, 'run') as run, \
                patch.object(imager, 'perform') as write, \
                contextlib.redirect_stdout(io.StringIO()):
            run.return_value.returncode = 0
            self.assertEqual(imager.main(['--offer-build', '--images', str(self.root)]), 0)
        run.assert_called_once_with(['make', 'BUILD=' + str(self.root), 'setup-media'], cwd=imager.ROOT)
        self.assertEqual(scan.call_count, 2)
        write.assert_not_called()

    def test_scan_never_writes(self):
        with patch.object(imager.sys, 'platform', 'darwin'), patch.object(imager, 'detect', return_value=([], [])), \
                patch.object(imager.subprocess, 'call') as call, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(imager.main(['--scan', '--images', str(self.root)]), 0)
            call.assert_not_called()

    def test_preserve_prompt_defaults_decline_retry_and_cancel(self):
        with patch('builtins.input', side_effect=['', 'no', 'bad', 'q']), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertIs(imager.ask_preserve_settings({'kind': 'usb'}), True)
            self.assertIs(imager.ask_preserve_settings({'kind': 'usb'}), False)
            self.assertEqual(imager.ask_preserve_settings({'kind': 'usb'}), 'q')
        with patch('builtins.input') as ask:
            self.assertFalse(imager.ask_preserve_settings({'kind': 'floppy'}))
            self.assertFalse(imager.ask_preserve_settings({'kind': 'cd'}))
            ask.assert_not_called()

    def test_settings_roundtrip_fragmented_and_replace(self):
        path = fat16(self.root / 'live.img')
        original = path.read_bytes()
        src = io.BytesIO(original)
        vol = imager.SettingsVolume(src, len(original))
        # Reserve cluster 3 for another file: settings must use 2, 4, 5.
        for i in range(2):
            src.seek(vol.base + (vol.lay.fat_lba + i * vol.lay.fatsz) * 512 + 6)
            src.write(b'\xff\xff')
        payload = bytes(range(256)) * 20
        imager.SettingsVolume(src, len(original)).restore(payload)
        saved = imager.SettingsVolume(src, len(original))
        self.assertEqual(saved.chain(), [2, 4, 5])
        self.assertEqual(saved.settings(), payload)
        self.assertEqual(saved.root[saved.slot + 11], 6)
        saved.restore(b'new settings')
        self.assertEqual(imager.SettingsVolume(src, len(original)).settings(), b'new settings')
        self.assertEqual(path.read_bytes(), original)

    def test_preservation_backup_and_verified_image_with_geometry(self):
        path = fat16(self.root / 'live.img')
        original = path.read_bytes()
        target = io.BytesIO(original)
        payload = b'old control panel settings' * 150
        imager.SettingsVolume(target, len(original)).restore(payload)
        src, size, _ = imager.retargeted(path, (64, 63))
        real_temp = tempfile.NamedTemporaryFile
        def backup_file(**kwargs):
            kwargs['dir'] = self.root
            return real_temp(**kwargs)
        with patch.object(imager.tempfile, 'NamedTemporaryFile', side_effect=backup_file), \
                contextlib.redirect_stdout(io.StringIO()):
            digest = imager.preserve_settings(target, len(original), src, size)
            with (self.root / 'card').open('w+b', buffering=0) as card:
                imager.stream_and_verify(src, card, size, digest)
        self.assertEqual(next(self.root.glob('os8088-SYSTEM-*.CFG')).read_bytes(), payload)
        with (self.root / 'card').open('rb') as card:
            self.assertEqual(imager.SettingsVolume(card, size).settings(), payload)
        self.assertEqual(path.read_bytes(), original)
        self.assertEqual(struct.unpack_from('<HH', src.getvalue(), 63 * 512 + 24), (63, 64))

    def test_settings_reject_missing_corrupt_chain_and_fat_disagreement(self):
        path = fat16(self.root / 'live.img')
        data = path.read_bytes()
        src = io.BytesIO(data)
        with self.assertRaisesRegex(imager.ImagerError, 'No SYSTEM.CFG'):
            imager.SettingsVolume(src, len(data)).settings()
        imager.SettingsVolume(src, len(data)).restore(b'settings')
        good = src.getvalue()
        vol = imager.SettingsVolume(src, len(data))
        for value in (0, 2, 0xfff7):
            broken = io.BytesIO(good)
            for i in range(2):
                broken.seek(vol.base + (vol.lay.fat_lba + i * vol.lay.fatsz) * 512 + 4)
                broken.write(struct.pack('<H', value))
            with self.assertRaises(imager.ImagerError):
                imager.SettingsVolume(broken, len(data)).settings()
        # An interrupted flush off the settings chain does not cost the
        # settings, but the copies must agree before a restore writes both.
        torn = io.BytesIO(good)
        torn.seek(vol.base + vol.lay.fat_lba * 512 + 2 * 100)
        torn.write(b'\xff\xff')
        self.assertEqual(imager.SettingsVolume(torn, len(data)).settings(), b'settings')
        with self.assertRaisesRegex(imager.ImagerError, 'FAT copies disagree'):
            imager.SettingsVolume(torn, len(data)).restore(b'x')
        src.seek(vol.base + vol.lay.fat_lba * 512 + 4)
        src.write(b'\0\0')
        with self.assertRaisesRegex(imager.ImagerError, 'FAT copies disagree'):
            imager.SettingsVolume(src, len(data)).settings()

    def test_settings_on_every_fat16_partition_type(self):
        # 06h is what os8088's installer writes at 32MB and over, 0Eh the LBA
        # flavour; the kernel mounts all three (hdcom.inc hd_part_isfat).
        data = fat16(self.root / 'live.img').read_bytes()
        good = io.BytesIO(data)
        imager.SettingsVolume(good, len(data)).restore(b'kept')
        for ptype, ok in ((0x04, True), (0x06, True), (0x0E, True),
                          (0x0B, False), (0x05, False)):
            card = bytearray(good.getvalue())
            card[446 + 4] = ptype
            with self.subTest(ptype=ptype):
                if ok:
                    self.assertEqual(imager.SettingsVolume(
                        io.BytesIO(card), len(card)).settings(), b'kept')
                else:
                    with self.assertRaisesRegex(imager.ImagerError, 'FAT16 partition'):
                        imager.SettingsVolume(io.BytesIO(card), len(card))

    def test_restore_refuses_full_root_and_full_volume(self):
        path = fat16(self.root / 'live.img')
        original = path.read_bytes()
        for full_root in (True, False):
            src = io.BytesIO(original)
            vol = imager.SettingsVolume(src, len(original))
            if full_root:
                src.seek(vol.base + vol.lay.root_lba * 512)
                src.write(os88disk.dirent(b'OTHER   TXT', 0x20, 0, 0) * vol.lay.root_ent)
            else:
                for i in range(2):
                    src.seek(vol.base + (vol.lay.fat_lba + i * vol.lay.fatsz) * 512 + 4)
                    src.write(b'\xff\xff' * vol.lay.nclus)
            before = src.getvalue()
            with self.assertRaisesRegex(imager.ImagerError, 'no root directory slot|no space'):
                imager.SettingsVolume(src, len(original)).restore(b'settings')
            self.assertEqual(src.getvalue(), before)

    def test_settings_reject_invalid_volume_bounds_and_short_reads(self):
        data = bytearray(fat16(self.root / 'live.img').read_bytes())
        for offset, value in ((454, 0xffffffff), (63 * 512 + 11, 0), (63 * 512 + 22, 1)):
            broken = bytearray(data)
            struct.pack_into('<I' if offset == 454 else '<H', broken, offset, value)
            with self.assertRaises(imager.ImagerError):
                imager.SettingsVolume(io.BytesIO(broken), len(broken))
        with self.assertRaisesRegex(imager.ImagerError, 'Short read'):
            imager.SettingsVolume(io.BytesIO(data[:512]), len(data))

    def test_preserve_option_reaches_privileged_writer_and_can_cancel(self):
        path = hdd(self.root / 'live.img')
        device = imager.disk_device(disk(), {'disk0'})
        image = {'path': str(path), 'kind': 'usb', 'size': path.stat().st_size}
        for answers, called in ((['', '', 'disk4'], True), (['', 'q'], False),
                                (['', 'yes', 'cancel'], False)):
            with patch('builtins.input', side_effect=answers), \
                    patch.object(imager, 'revalidate'), \
                    patch.object(imager.subprocess, 'call', return_value=0) as call, \
                    contextlib.redirect_stdout(io.StringIO()):
                imager.perform(device, image)
            self.assertEqual(call.called, called)
            if called:
                self.assertEqual(call.call_args.args[0][-1], '--_preserve-settings')
        with patch.object(imager.sys, 'platform', 'darwin'), patch.object(imager, 'write_disk') as write:
            imager.main(['--_write', str(path), json.dumps(device), 'digest', '-', '--_preserve-settings'])
            write.assert_called_once_with(path, device, 'digest', None, True)

    def test_backup_failure_leaves_new_image_and_target_unchanged(self):
        path = fat16(self.root / 'live.img')
        original = path.read_bytes()
        target = io.BytesIO(original)
        imager.SettingsVolume(target, len(original)).restore(b'saved settings')
        old = target.getvalue()
        src = io.BytesIO(original)
        with patch.object(imager.tempfile, 'NamedTemporaryFile', side_effect=OSError('disk full')), \
                self.assertRaisesRegex(OSError, 'disk full'):
            imager.preserve_settings(target, len(old), src, len(original))
        self.assertEqual(target.getvalue(), old)
        self.assertEqual(src.getvalue(), original)

    def test_preserve_failure_never_writes_device(self):
        path = fat16(self.root / 'live.img')
        device = imager.disk_device(disk(), {'disk0'})
        target = self.root / 'card'
        target.write_bytes(path.read_bytes())
        real_open = imager.os.open
        def raw_open(*args):
            return real_open(target, imager.os.O_RDWR)
        with patch.object(imager, 'revalidate'), patch.object(imager, 'command'), \
                patch.object(imager.os, 'open', side_effect=raw_open), \
                patch.object(imager.stat, 'S_ISCHR', return_value=True), \
                patch.object(imager, 'stream_and_verify') as write, \
                self.assertRaisesRegex(imager.ImagerError, 'No SYSTEM.CFG'):
            imager.write_disk(path, device, imager.digest_file(path), preserve=True)
        write.assert_not_called()
        self.assertEqual(target.read_bytes(), path.read_bytes())

    # --- SPEC.md 80.5: the geometry a period ROM reports ---------------------

    def test_xtide_geometry_by_capacity(self):
        MiB = 1024 ** 2
        self.assertIsNone(imager.xtide_geometry(256 * MiB))          # NORMAL: the card's own
        self.assertIsNone(imager.xtide_geometry(504 * MiB))          # 1024 cylinders exactly
        self.assertEqual(imager.xtide_geometry(505 * MiB), (32, 63, 'LARGE'))
        self.assertEqual(imager.xtide_geometry(1000 * MiB), (32, 63, 'LARGE'))
        self.assertEqual(imager.xtide_geometry(1953 * MiB), (64, 63, 'LARGE'))   # a "2GB" card
        self.assertEqual(imager.xtide_geometry(2048 * MiB), (128, 63, 'LARGE'))  # just past 2016
        self.assertEqual(imager.xtide_geometry(4032 * MiB), (128, 63, 'LARGE'))  # 8192 cylinders
        self.assertEqual(imager.xtide_geometry(4096 * MiB), (255, 63, 'LBA'))
        self.assertEqual(imager.xtide_geometry(16 * 1024 * MiB), (255, 63, 'LBA'))

    def test_ask_geometry_only_for_a_partitioned_image_on_a_usb_device(self):
        usb = {'kind': 'usb', 'size': 1000 * 1024 ** 2}
        image = {'kind': 'usb'}
        with patch('builtins.input') as ask:
            self.assertIsNone(imager.ask_geometry({'kind': 'floppy', 'size': 0}, {'kind': 'floppy'}))
            self.assertIsNone(imager.ask_geometry({'kind': 'cd', 'size': 0}, {'kind': 'cd'}))
            ask.assert_not_called()
        with patch('builtins.input', side_effect=['', '16/63', 'q', 'junk', '16/64', '64/63',
                                                  '1985/16/63', '10/16/63', '100/16/63']), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertIsNone(imager.ask_geometry(usb, image))
            self.assertIsNone(imager.ask_geometry(usb, image))       # the stock shape typed
            self.assertEqual(imager.ask_geometry(usb, image), 'q')
            self.assertEqual(imager.ask_geometry(usb, image), (64, 63))   # after two refusals
            self.assertIsNone(imager.ask_geometry(usb, image))       # a whole C/H/S line, stock
            # a C/H/S line is checked against the image: 10 cylinders of 16x63 are
            # 10,080 sectors and cannot hold 20,000; 100 can, and 16/63 is stock
            self.assertIsNone(imager.ask_geometry(usb, dict(image, size=20000 * 512)))
        self.assertIn('cannot hold it', out.getvalue())
        self.assertIn('LARGE mode, which reports 32/63', out.getvalue())
        with patch('builtins.input', return_value=''), contextlib.redirect_stdout(io.StringIO()) as out:
            imager.ask_geometry({'kind': 'usb', 'size': 256 * 1024 ** 2}, image)
        self.assertIn('NORMAL mode', out.getvalue())

    def test_retargeted_stream_is_what_is_hashed_and_written(self):
        path = hdd(self.root / 'os8088-usb.img')
        stock = path.read_bytes()
        src, size, digest = imager.retargeted(path, None)
        self.assertEqual((src.read(), size, digest), (stock, len(stock), hashlib.sha256(stock).hexdigest()))
        src, size, digest = imager.retargeted(path, (64, 63))
        want = os88disk.hdd_retarget(stock, 64, 63)
        self.assertNotEqual(want, stock)
        self.assertEqual(digest, hashlib.sha256(want).hexdigest())
        target_path = self.root / 'card'
        target_path.write_bytes(b'X' * (size + 512))
        with target_path.open('r+b', buffering=0) as target, contextlib.redirect_stdout(io.StringIO()):
            imager.stream_and_verify(src, target, size, digest)
        self.assertEqual(target_path.read_bytes(), want + b'X' * 512)
        self.assertEqual(path.read_bytes(), stock)                   # the file is never touched
        with self.assertRaisesRegex(imager.ImagerError, 'Cannot retarget'):
            imager.retargeted(hdd(self.root / 'big.img', nsec=1200), (1, 1))   # cylinder 1199

    def test_perform_hands_the_geometry_to_the_escalated_write(self):
        path = hdd(self.root / 'os8088-usb.img')
        device = imager.disk_device(disk(), {'disk0'})
        image = {'path': str(path), 'kind': 'usb', 'size': path.stat().st_size}
        for answers, tail in ((['64/63', 'n', 'disk4'], '64/63'), (['', 'n', 'disk4'], '-')):
            with self.subTest(answers=answers), patch('builtins.input', side_effect=answers), \
                    patch.object(imager, 'revalidate'), \
                    patch.object(imager.subprocess, 'call', return_value=0) as call, \
                    contextlib.redirect_stdout(io.StringIO()):
                imager.perform(device, image)
            self.assertEqual(call.call_args.args[0][-1], tail)
            self.assertEqual(call.call_args.args[0][-4:-1], [str(path), json.dumps(device), imager.digest_file(path)])
        with patch('builtins.input', side_effect=['q']), patch.object(imager.subprocess, 'call') as call, \
                contextlib.redirect_stdout(io.StringIO()):
            imager.perform(device, image)
            call.assert_not_called()

    def test_write_mode_parses_the_geometry(self):
        path = hdd(self.root / 'os8088-usb.img')
        device = imager.disk_device(disk(), {'disk0'})
        with patch.object(imager.sys, 'platform', 'darwin'), patch.object(imager, 'write_disk') as write:
            imager.main(['--_write', str(path), json.dumps(device), 'digest', '64/63'])
            write.assert_called_once_with(path, device, 'digest', (64, 63), False)
            write.reset_mock()
            imager.main(['--_write', str(path), json.dumps(device), 'digest', '-'])
            write.assert_called_once_with(path, device, 'digest', None, False)


if __name__ == '__main__':
    unittest.main()
