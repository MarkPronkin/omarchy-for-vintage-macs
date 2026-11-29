# SPDX-License-Identifier: MIT
"""MacBook9,1 speaker graph for the CS4208. See README.md for the measured target."""
import argparse
import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
LIBRARY = "macbook91_linked_limiter.so"
SYSTEM_LIBRARY = "/usr/lib/ladspa/" + LIBRARY
SYSTEM_GRAPH = "/usr/share/macbook91-audio/filter-graph.conf"
RAW_SINK = "macbook91_speaker_raw"
FILTER = "macbook_speaker_tuning_internal"
PROFILE = "macbook91-open-v3"
SPEAKER_LABEL = "Internal Speakers"
POSITIONS = ["FL", "FR", "RL", "RR"]

# Rounded, broad filters fitted to external small-signal observations.
# The two high-pass Qs form a fourth-order Butterworth filter.
BANDS = (
    ("rumble1", "bq_highpass", 130, 0.541196, 0),
    ("rumble2", "bq_highpass", 130, 1.306563, 0),
    ("balance", "bq_highshelf", 390, 0.707107, -7),
    ("low_mid", "bq_peaking", 840, 1.0, -13),
    ("mid", "bq_peaking", 1800, 0.8, -7),
    ("top", "bq_peaking", 12600, 0.85, -8),
)


def build_library(output, compiler=("cc",)):
    subprocess.run([*compiler, "-O2", "-std=c11", "-Wall", "-Wextra", "-Werror",
                    "-fPIC", "-shared", str(HERE / "linked-limiter.c"), "-o", str(output),
                    "-lm"], check=True)


def filter_graph(plugin, channels=4):
    if channels not in (2, 4):
        raise ValueError("The speaker output requires two or four channels")
    nodes, links, inputs = [], [], []
    for side, rear in (("FL", "RL"), ("FR", "RR")):
        last = None
        for band, kind, frequency, q, gain in BANDS:
            name = f"{side}_{band}"
            nodes.append({"type": "builtin", "label": kind, "name": name,
                          "control": {"Freq": frequency, "Q": q, "Gain": gain}})
            if last is None:
                inputs.append(f"{name}:In")
            else:
                links.append({"output": last, "input": f"{name}:In"})
            last = f"{name}:Out"
        trim = f"{side}_trim"
        nodes.append({"type": "builtin", "label": "linear", "name": trim,
                      "control": {"Mult": 10 ** (4 / 20), "Add": 0}})
        links.append({"output": last, "input": f"{trim}:In"})
        links.append({"output": f"{trim}:Out", "input": f"limit:In {side}"})
        # The dedicated PCM's rear slots measured 3 dB below the front pair.
        pad = f"{rear}_pad"
        nodes.append({"type": "builtin", "label": "linear", "name": pad,
                      "control": {"Mult": 2 ** -0.5, "Add": 0}})
        links.append({"output": f"{trim}:Out", "input": f"{pad}:In"})
        links.append({"output": f"{pad}:Out", "input": f"limit:In {rear}"})
    nodes.append({"type": "ladspa", "plugin": str(plugin), "label": "mbp143_linked_limiter",
                  "name": "limit", "control": {"Ceiling": 10 ** (-3 / 20)}})
    return {"nodes": nodes, "links": links, "inputs": inputs,
            "outputs": [f"limit:Out {p}" for p in POSITIONS[:channels]]}


def arguments(plugin, target=RAW_SINK, channels=4, *, smart=True):
    capture = {"node.name": "macbook_speaker_tuning", "media.class": "Audio/Sink",
               "node.description": SPEAKER_LABEL, "node.nick": SPEAKER_LABEL, "audio.channels": 2,
               "audio.position": POSITIONS[:2], "macbook91.tuning.profile": PROFILE}
    playback = {"node.name": "macbook_speaker_tuning_output", "target.object": target,
                "audio.channels": channels, "audio.position": POSITIONS[:channels],
                "node.passive": True, "node.dont-fallback": True, "node.dont-move": True,
                "stream.dont-remix": True}
    args = {"filter.graph": filter_graph(plugin, channels),
            "capture.props": capture, "playback.props": playback}
    if smart:
        args["node.link-group"] = "macbook91-speaker-dsp"
        capture.update({"node.name": FILTER, "filter.smart": True,
                        "filter.smart.name": "macbook91-speaker-dsp",
                        "filter.smart.target": {"node.name": target},
                        "filter.smart.targetable": False, "node.hidden": True})
    return args


def policy(graph_path=SYSTEM_GRAPH):
    speakers = [{"alsa.name": "CS4208 MacBook Speakers"}]
    return {"wireplumber.profiles": {"main": {"node.software-dsp": "required"}},
            "monitor.alsa.rules": [{"matches": speakers, "actions": {"update-props": {
                "node.description": SPEAKER_LABEL, "node.nick": SPEAKER_LABEL}}}],
            "node.software-dsp.rules": [{"matches": speakers,
                                         "actions": {"create-filter": {"filter-path": graph_path}}}]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", choices=("graph", "policy"))
    args = parser.parse_args()
    print(json.dumps(arguments(SYSTEM_LIBRARY) if args.output == "graph" else policy(), indent=2))
