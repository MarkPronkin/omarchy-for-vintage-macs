#!/usr/bin/env python3
# SPDX-License-Identifier: MIT

import argparse
import ctypes as c
import os
from pathlib import Path
import tempfile


PANEL_IDS = {(0x0610, 0xA030), (0x0610, 0xA039)}


def read_edid(data):
    if (len(data) < 128 or len(data) != 128 * (1 + data[126])
            or data[:8] != bytes.fromhex("00 ff ff ff ff ff ff 00")
            or any(sum(data[i:i + 128]) % 256 for i in range(0, len(data), 128))):
        raise ValueError("Invalid EDID header, size, or checksum")
    panel_id = (int.from_bytes(data[8:10], "big"), int.from_bytes(data[10:12], "little"))
    if panel_id not in PANEL_IDS:
        raise ValueError(f"Unsupported panel {panel_id[0]:04x}:{panel_id[1]:04x}")
    if data[18] != 1 or not data[20] & 0x80 or data[23] == 0xff:
        raise ValueError("The panel must report digital EDID 1.x color data and gamma")

    # Two low bits per coordinate precede the eight high bits in the base block.
    low_bits = int.from_bytes(data[25:27], "big")
    xy = [
        ((upper << 2) | ((low_bits >> (14 - 2 * i)) & 3)) / 1024
        for i, upper in enumerate(data[27:35])
    ]
    coordinates = list(zip(xy[::2], xy[1::2]))
    if any(x <= 0 or y <= 0 or x + y > 1 for x, y in coordinates):
        raise ValueError("Invalid RGB or white-point chromaticities")
    return coordinates, (data[23] + 100) / 100


def find_panel():
    matches = []
    for connector in sorted(Path("/sys/class/drm").glob("card*-eDP-*")):
        if (connector / "status").read_text().strip() != "connected":
            continue
        data = (connector / "edid").read_bytes()
        if (int.from_bytes(data[8:10], "big"), int.from_bytes(data[10:12], "little")) in PANEL_IDS:
            matches.append((connector.name.split("-", 1)[1], data))
    if len(matches) != 1:
        raise ValueError("Expected one supported Apple eDP panel. Use --edid for a saved EDID.")
    return matches[0]


class XyY(c.Structure):
    _fields_ = [("x", c.c_double), ("y", c.c_double), ("Y", c.c_double)]


class Primaries(c.Structure):
    _fields_ = [("red", XyY), ("green", XyY), ("blue", XyY)]


def write_icc(path, coordinates, gamma, product=0xA030):
    lcms = c.CDLL("liblcms2.so.2")
    for name, result, args in (
        ("cmsBuildGamma", c.c_void_p, [c.c_void_p, c.c_double]),
        ("cmsFreeToneCurve", None, [c.c_void_p]),
        ("cmsCreateRGBProfile", c.c_void_p, [c.POINTER(XyY), c.POINTER(Primaries), c.POINTER(c.c_void_p)]),
        ("cmsCloseProfile", c.c_int, [c.c_void_p]),
        ("cmsMLUalloc", c.c_void_p, [c.c_void_p, c.c_uint32]),
        ("cmsMLUsetASCII", c.c_int, [c.c_void_p, c.c_char_p, c.c_char_p, c.c_char_p]),
        ("cmsMLUfree", None, [c.c_void_p]),
        ("cmsWriteTag", c.c_int, [c.c_void_p, c.c_uint32, c.c_void_p]),
        ("cmsSaveProfileToFile", c.c_int, [c.c_void_p, c.c_char_p]),
    ):
        func = getattr(lcms, name)
        func.restype, func.argtypes = result, args

    red, green, blue, white = (XyY(x, y, 1) for x, y in coordinates)
    curve = lcms.cmsBuildGamma(None, gamma)
    if not curve:
        raise ValueError("Little CMS could not build the EDID gamma curve")
    try:
        profile = lcms.cmsCreateRGBProfile(
            c.byref(white), c.byref(Primaries(red, green, blue)), (c.c_void_p * 3)(curve, curve, curve)
        )
    finally:
        lcms.cmsFreeToneCurve(curve)
    if not profile:
        raise ValueError("Little CMS could not create the RGB profile")
    try:
        description = lcms.cmsMLUalloc(None, 1)
        if not description:
            raise ValueError("Little CMS could not allocate a profile description")
        try:
            if not (lcms.cmsMLUsetASCII(description, b"en", b"US", f"Color LCD 0610:{product:04x} (EDID)".encode("ascii"))
                    and lcms.cmsWriteTag(profile, int.from_bytes(b"desc", "big"), description)):
                raise ValueError("Little CMS could not name the profile")
        finally:
            lcms.cmsMLUfree(description)
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".panel-", delete=False) as output:
            staging = Path(output.name)
        try:
            if not lcms.cmsSaveProfileToFile(profile, os.fsencode(staging)):
                raise ValueError("Little CMS could not write the profile")
            staging.replace(path)
        finally:
            staging.unlink(missing_ok=True)
    finally:
        lcms.cmsCloseProfile(profile)


def lua_string(value):
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\r", "\\r") + '"'


def main():
    parser = argparse.ArgumentParser(description="Generate an ICC profile for a supported Apple Color LCD.")
    parser.add_argument("output", type=Path, help="output ICC file")
    parser.add_argument("--edid", type=Path, help="read a saved EDID instead of the live panel")
    args = parser.parse_args()
    try:
        connector, data = (None, args.edid.read_bytes()) if args.edid else find_panel()
        coordinates, gamma = read_edid(data)
        path = args.output.absolute()
        write_icc(path, coordinates, gamma, int.from_bytes(data[10:12], "little"))
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")

    print(f"Wrote {path} (EDID gamma {gamma:.2f})")
    if connector:
        print(f"hl.monitor({{ output = {lua_string(connector)}, icc = {lua_string(str(path))} }})")


if __name__ == "__main__":
    main()
