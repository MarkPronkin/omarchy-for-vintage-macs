#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Reconstruct the static internal-speaker EQ from Monterey AppleHDA layout 54."""

import argparse
import json
import math
from pathlib import Path
import plistlib
import struct
import zlib

GRAPH_RATES = (44100, 48000, 88200, 96000, 176400, 192000)
EQ_STAGE_SIZES = {0: 2, 3: 4, 5: 13, 8: 7, 9: 9}


def float32(bits):
    value = struct.unpack("<f", struct.pack("<I", bits & 0xffffffff))[0]
    if not math.isfinite(value):
        raise ValueError("Non-finite layout value")
    return value


def load_layout(path):
    raw = path.read_bytes()
    layout = plistlib.loads(b'<plist version="1.0">' + zlib.decompress(raw) + b"</plist>")
    paths = [
        entry for entry in layout["PathMapRef"]
        if entry["PathMapID"] == 34 and 0x10138409 in entry["CodecID"]
    ]
    if layout["LayoutID"] != 54 or len(paths) != 1:
        raise ValueError("Expected layout 54, path map 34, and the CS8409 codec")
    chain = paths[0]["IntSpeaker"]["SignalProcessing"][0]["SoftwareDSP"]
    filters = {}
    for index, count in EQ_STAGE_SIZES.items():
        stage = chain[f"DspFunction{index}"]
        params = stage["ParameterInfo"]
        if (stage["FunctionInfo"]["DspFuncName"] != "DspEqualization32"
                or params["1"] or params["9"]):
            raise ValueError(f"Unsupported equalizer stage {index}")
        channels = [{}, {}]
        for band in params["Filter"]:
            channel, section, flags, kind = (band[key] for key in ("2", "3", "4", "5"))
            if channel not in (0, 1) or flags or kind not in (0, 1, 4, 6):
                raise ValueError(f"Unsupported filter in equalizer stage {index}")
            frequency, q, gain = (float32(band[key]) for key in ("6", "7", "8"))
            if (not 0 < frequency < GRAPH_RATES[0] / 2 or not 0.05 <= q <= 100 or abs(gain) > 24
                    or section in channels[channel]):
                raise ValueError(f"Invalid or duplicate filter in equalizer stage {index}")
            channels[channel][section] = (kind, frequency, q, gain)
        if any(len(channel) != count for channel in channels):
            raise ValueError(f"Unexpected filter count in equalizer stage {index}")
        filters[index] = [tuple(sorted(channel.items())) for channel in channels]

    for index, slot_offset in ((8, 0), (9, 2)):
        inputs = chain[f"DspFunction{index}"]["PatchbayInfo"].values()
        routes = sorted((p["PortInstance"], p["SourceFuncInstance"], p["SourcePortIndex"]) for p in inputs)
        if routes != [(0, 7, slot_offset), (1, 7, slot_offset + 1)]:
            raise ValueError(f"Unexpected speaker routes in stage {index}")

    gain_stage = chain["DspFunction6"]
    if (gain_stage["FunctionInfo"]["DspFuncName"] != "DspGainStage"
            or gain_stage["ParameterInfo"]["1"]):
        raise ValueError("Unsupported speaker gain stage")
    gains = [float32(gain_stage["ParameterInfo"][key]) for key in ("2", "3")]
    if any(not 0 < gain <= 4 for gain in gains):
        raise ValueError("Invalid speaker gain")
    return filters, gains


def coefficients(rate, kind, frequency, q, gain):
    angle = math.tau * frequency / rate
    cosine, sine = math.cos(angle), math.sin(angle)
    # Analysis of the MacBook9,1 AppleHDA build found this Q convention for
    # high-pass and peaking sections. Apply it to the low-pass sections too.
    alpha = sine * math.sinh(0.5 / q)
    amplitude = 10 ** (gain / 40)
    if kind in (0, 1):
        half = (1 - cosine) / 2 if kind == 0 else (1 + cosine) / 2
        b = (half, 2 * half if kind == 0 else -2 * half, half)
        a = (1 + alpha, -2 * cosine, 1 - alpha)
    elif kind == 4:
        b = (1 + alpha * amplitude, -2 * cosine, 1 - alpha * amplitude)
        a = (1 + alpha / amplitude, -2 * cosine, 1 - alpha / amplitude)
    else:
        # Type 6 used a fixed shelf slope in the reference analysis.
        plus, minus = amplitude + 1, amplitude - 1
        beta = sine * math.sqrt((amplitude ** 2 + 1) / math.sqrt(0.5) - minus ** 2)
        b = (
            amplitude * (plus + minus * cosine + beta),
            -2 * amplitude * (minus + plus * cosine),
            amplitude * (plus + minus * cosine - beta),
        )
        a = (plus - minus * cosine + beta, 2 * (minus - plus * cosine), plus - minus * cosine - beta)
    return {
        "rate": rate, "b0": b[0] / a[0], "b1": b[1] / a[0], "b2": b[2] / a[0],
        "a0": 1, "a1": a[1] / a[0], "a2": a[2] / a[0],
    }


def reference_graph(filters, gains, limiter):
    nodes, links, inputs, outputs = [], [], [], {}
    peak = 10 ** (-12 / 20)
    positions = ("FL", "FR", "RL", "RR")

    def add(name, label, *, control=None, config=None, previous=None):
        node = {"type": "builtin", "name": name, "label": label}
        if control is not None:
            node["control"] = control
        if config is not None:
            node["config"] = config
        nodes.append(node)
        if previous:
            links.append({"output": previous + ":Out", "input": name + ":In"})
        return name

    def apply_stages(side, channel, previous, stages):
        for stage in stages:
            for section, band in filters[stage][channel]:
                previous = add(
                    f"{side}_eq{stage}_{section}", "bq_raw", previous=previous,
                    config={"coefficients": [coefficients(rate, *band) for rate in GRAPH_RATES]},
                )
        return previous

    for channel, (side, high, low) in enumerate((("left", "FL", "RL"), ("right", "FR", "RR"))):
        # Layout 54 has no fixed input pad. Peak control follows the four output branches.
        trim = add(f"{side}_trim", "linear", control={"Mult": 1.0, "Add": 0})
        inputs.append(trim + ":In")
        common = apply_stages(side, channel, trim, (0, 3, 5))
        common = add(f"{side}_gain", "linear", control={"Mult": gains[channel], "Add": 0}, previous=common)
        for stage, position in ((8, high), (9, low)):
            branch = apply_stages(side, channel, common, (stage,))
            outputs[position] = branch + ":Out"

    nodes.append({
        "type": "ladspa", "name": "linked_limiter", "plugin": str(limiter),
        "label": "mbp143_linked_limiter", "control": {"Ceiling": peak},
    })
    for position in positions:
        links.append({"output": outputs[position], "input": "linked_limiter:In " + position})
        outputs[position] = "linked_limiter:Out " + position

    return {"nodes": nodes, "links": links, "inputs": inputs,
            "outputs": [outputs[name] for name in positions]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("layout", type=Path, help="AppleHDA layout54.xml.zlib")
    parser.add_argument("limiter", type=Path, help="compiled linked-limiter.so")
    parser.add_argument("output", type=Path, help="reference graph file for measure.py")
    args = parser.parse_args()
    filters, gains = load_layout(args.layout)
    graph = reference_graph(filters, gains, args.limiter.resolve(strict=True))
    config = {"context.modules": [{"name": "libpipewire-module-filter-chain",
                                   "args": {"filter.graph": graph}}]}
    args.output.write_text(json.dumps(config, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
