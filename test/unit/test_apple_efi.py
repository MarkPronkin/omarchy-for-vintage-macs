import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "configs/airootfs/usr/share/omarchy-iso"))
from orchestrator import apple_efi


class AppleFirmware(unittest.TestCase):
    def test_preserve_and_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, saved, esp = root / "original", root / "private", root / "esp"
            source.mkdir()
            for name in apple_efi.FILES:
                (source / name).write_bytes(name.encode())
            (source / "other").touch()
            self.assertTrue(apple_efi.copy_records(source, saved))
            self.assertEqual(set(p.name for p in saved.iterdir()), set(apple_efi.FILES))
            for _ in range(2):
                with mock.patch("subprocess.check_output", side_effect=["vfat /dev/vda1", "/dev/vda"]):
                    apple_efi.restore(saved, esp, "/dev/vda")
            target = esp / apple_efi.EMBEDDED_OS / "FDRData"
            self.assertEqual(target.read_bytes(), b"FDRData")
            target.write_bytes(b"custom")
            with self.assertRaisesRegex(RuntimeError, "differs"):
                apple_efi.copy_records(saved, target.parent)
            self.assertEqual(target.read_bytes(), b"custom")
            with mock.patch("subprocess.check_output", side_effect=["vfat /dev/vdb1", "/dev/vdb"]):
                with self.assertRaisesRegex(RuntimeError, "different disk"):
                    apple_efi.restore(saved, esp, "/dev/vda")

    def test_stage_selected_internal_esp_before_wipe(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            disk = root / "nvme0n1"
            disk.touch()
            model = root / "model"
            model.write_text("MacBookPro14,3")
            block = root / "block"
            (block / disk.name).mkdir(parents=True)
            (block / disk.name / "diskseq").write_text("18")
            private = root / "private"
            paths = {"/sys/class/dmi/id/product_name": model, "/sys/class/block": block,
                     "/run/omarchy-apple-efi": private}
            partitions = [
                {"type": "part", "parttype": "other", "path": "/dev/unused"},
                {"type": "part", "parttype": apple_efi.ESP_TYPE, "path": "/dev/selected-esp"}]
            drive = {"type": "disk", "path": str(disk), "rm": False, "tran": "usb", "children": partitions}

            def lsblk(command, *, text):
                self.assertEqual(command[-1], str(disk))
                # Without NAME or --tree, lsblk returns all three records at the top level.
                records = [drive] if "--tree" in command else [
                    {k: v for k, v in drive.items() if k != "children"}, *partitions]
                return json.dumps({"blockdevices": records})

            def mount(command, *, check):
                self.assertTrue(check)
                if command[0] == "mount":
                    self.assertIn("ro,nosuid,nodev,noexec,umask=077", command)
                    self.assertEqual(command[-2], "/dev/selected-esp")
                    data = command[-1] / apple_efi.EMBEDDED_OS
                    data.mkdir(parents=True)
                    (data / "FDRData").write_bytes(b"same machine")

            with mock.patch.object(apple_efi, "Path", side_effect=lambda path: paths.get(str(path), Path(path))), \
                 mock.patch.object(Path, "is_block_device", return_value=True), \
                 mock.patch("subprocess.check_output", side_effect=lsblk), \
                 mock.patch("subprocess.run", side_effect=mount) as operations:
                self.assertIsNone(apple_efi.stage(str(disk)))
                operations.assert_not_called()
                with mock.patch("subprocess.check_output", return_value=json.dumps({"blockdevices": [
                        {**drive, "path": "/dev/unselected"}]})):
                    with self.assertRaisesRegex(RuntimeError, "Stopping before partitioning"):
                        apple_efi.stage(str(disk))
                operations.assert_not_called()
                drive["tran"] = "nvme"
                saved = apple_efi.stage(str(disk))
                self.assertEqual((saved / "FDRData").read_bytes(), b"same machine")
                self.assertEqual(private.stat().st_mode & 0o777, 0o700)
                self.assertEqual(operations.call_count, 2)
                drive["children"] = []  # Retrying after partitioning keeps the staged copy.
                self.assertEqual(apple_efi.stage(str(disk)), saved)
                self.assertEqual(operations.call_count, 2)
                model.write_text("MacBookPro15,1")
                self.assertIsNone(apple_efi.stage(str(disk)))

    def test_absent_data_and_special_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dst = root / "stage"
            self.assertFalse(apple_efi.copy_records(root, dst))
            self.assertFalse(dst.exists())
            (root / "FDRData").symlink_to(__file__)
            with self.assertRaisesRegex(RuntimeError, "file type"):
                apple_efi.copy_records(root, dst)


if __name__ == "__main__":
    unittest.main()
