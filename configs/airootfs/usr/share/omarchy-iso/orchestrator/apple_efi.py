"""Keep this internal disk's T1 boot and calibration files across a whole-disk install."""

import filecmp
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile

ESP_TYPE = "c12a7328-f81f-11d2-ba4b-00a0c93ec93b"
EMBEDDED_OS = Path("EFI/APPLE/EMBEDDEDOS")
FILES = ("FDRData", "combined.memboot", "version.plist")


def copy_records(source: Path, destination: Path) -> bool:
    """Copy regular files only. An interrupted run can safely resume."""
    if not source.is_dir():
        return False
    copied = False
    for name in FILES:
        src = source / name
        if not src.exists() and not src.is_symlink():
            continue
        if not stat.S_ISREG(src.lstat().st_mode):
            raise RuntimeError(f"Unexpected Apple EFI file type for {name}")
        destination.mkdir(mode=0o700, parents=True, exist_ok=True)
        dst = destination / name
        if dst.exists() or dst.is_symlink():
            if not stat.S_ISREG(dst.lstat().st_mode) or not filecmp.cmp(src, dst, shallow=False):
                raise RuntimeError(f"Existing Apple EFI {name} differs. Both copies have been kept.")
        else:
            with tempfile.NamedTemporaryFile(dir=destination, delete=False) as out:
                tmp = Path(out.name)
                try:
                    with src.open("rb") as inp:
                        shutil.copyfileobj(inp, out)
                    out.flush()
                    os.fsync(out.fileno())
                    if not filecmp.cmp(src, tmp, shallow=False):
                        raise RuntimeError(f"Could not verify the copy of Apple EFI {name}")
                    os.replace(tmp, dst)
                finally:
                    tmp.unlink(missing_ok=True)
        copied = True
    return copied


def stage(disk: str) -> Path | None:
    # The USB descriptor may already be absent on a Mac with a damaged ESP.
    model = Path("/sys/class/dmi/id/product_name")
    if not model.is_file() or model.read_text().strip() not in {
        "MacBookPro13,2", "MacBookPro13,3", "MacBookPro14,2", "MacBookPro14,3"
    }:
        return None
    device = Path(disk).resolve()
    if not device.is_block_device():
        return None
    result = subprocess.check_output(
        ["lsblk", "--json", "--tree", "--paths", "-o", "PATH,TYPE,RM,TRAN,PARTTYPE", str(device)], text=True
    )
    roots = json.loads(result)["blockdevices"]
    if len(roots) != 1 or roots[0]["path"] != str(device):
        raise RuntimeError(f"Could not identify the selected disk {device} in the lsblk tree. Stopping before partitioning.")
    drive = roots[0]
    if drive["type"] != "disk" or drive["rm"] or drive["tran"] == "usb":
        return None
    # diskseq changes on device replacement; /run disappears on reboot.
    sequence = (Path("/sys/class/block") / device.name / "diskseq").read_text().strip()
    # Outside the installer state/log bundle: calibration never goes into diagnostics.
    state_dir = Path("/run/omarchy-apple-efi")
    state_dir.mkdir(mode=0o700, exist_ok=True)
    saved = state_dir / f"t1-efi-{device.name}-{sequence}"
    if saved.is_dir():
        return saved
    with tempfile.TemporaryDirectory(dir=state_dir) as scratch:
        root = Path(scratch)
        mount = root / "esp"
        mount.mkdir()
        for part in drive.get("children", ()):
            if part["type"] != "part" or (part.get("parttype") or "").lower() != ESP_TYPE:
                continue
            subprocess.run(["mount", "-t", "vfat", "-o", "ro,nosuid,nodev,noexec,umask=077", part["path"], mount], check=True)
            try:
                copy_records(mount / EMBEDDED_OS, root / "records")
            finally:
                subprocess.run(["umount", mount], check=True)
        if (root / "records").is_dir():
            (root / "records").rename(saved)
            return saved
    return None


def restore(saved: Path, esp: Path, disk: str) -> None:
    # Never place private calibration in an unmounted directory or on the
    # EFI partition of a different drive.
    fields = subprocess.check_output(["findmnt", "-nro", "FSTYPE,SOURCE", "-M", esp], text=True).split()
    if len(fields) != 2 or fields[0] != "vfat":
        raise RuntimeError("The target Apple EFI system partition is not mounted")
    parent = subprocess.check_output(["lsblk", "-dnpo", "PKNAME", fields[1]], text=True).strip()
    if Path(parent).resolve() != Path(disk).resolve():
        raise RuntimeError("Target EFI partition is on a different disk")
    copy_records(saved, esp / EMBEDDED_OS)
