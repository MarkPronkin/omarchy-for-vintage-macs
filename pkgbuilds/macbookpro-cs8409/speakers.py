#!/usr/bin/env python3
# SPDX-License-Identifier: MIT

import argparse
import math
import re
import signal
import json
import os
from contextlib import contextmanager
from pathlib import Path
import select
import subprocess
import time
import tempfile


CODECS = {"MacBookPro14,3": "0x106b3900", "MacBookPro13,2": "0x106b3600"}
CARD = "alsa_card.pci-0000_00_1f.3"
SINK_PREFIX = "alsa_output.pci-0000_00_1f.3."
SURROUND = "output:analog-surround-40"
STEREO = "output:analog-stereo"
CHANNEL_MAP = "front-left,front-right,rear-left,rear-right"


class WiredHeadsetConnected(ValueError):
    pass


def client_config(target, sink, description, graph):
    return {
        "context.spa-libs": {
            "audio.convert.*": "audioconvert/libspa-audioconvert",
            "support.*": "support/libspa-support",
        },
        "context.modules": [
            {"name": "libpipewire-module-rt", "flags": ["ifexists", "nofail"]},
            {"name": "libpipewire-module-protocol-native"},
            {"name": "libpipewire-module-client-node"},
            {"name": "libpipewire-module-adapter"},
            {
                "name": "libpipewire-module-filter-chain",
                "args": {
                    "node.description": description,
                    "media.name": description,
                    "filter.graph": graph,
                    "capture.props": {
                        "node.name": sink,
                        "node.description": description,
                        "media.class": "Audio/Sink",
                        "priority.session": 1,
                        "audio.channels": 2,
                        "audio.position": ["FL", "FR"],
                    },
                    "playback.props": {
                        "node.name": sink + ".playback",
                        "target.object": target,
                        "node.passive": True,
                        "node.dont-fallback": True,
                        "node.dont-move": True,
                        "node.dont-reconnect": True,
                        "stream.dont-remix": True,
                        "audio.channels": 4,
                        "audio.position": POSITIONS,
                    },
                },
            },
        ],
    }


def pactl_list(kind):
    result = subprocess.run(
        ["pactl", "--format=json", "list", kind],
        check=True, capture_output=True, text=True, timeout=3,
        env={**os.environ, "LC_ALL": "C"},
    )
    return json.loads(result.stdout)


def card_info():
    for item in pactl_list("cards"):
        if item["name"] == CARD:
            return item
    raise ValueError(f"PipeWire did not find the built-in card {CARD}")


def card():
    item = card_info()
    for name, port in item.get("ports", {}).items():
        if (name.startswith(("analog-output-headphone", "analog-input-headset"))
                and port.get("availability") in ("yes", "available")):
            raise WiredHeadsetConnected("The wired headphone or headset port is in use")
    return item


def speaker(sinks):
    matches = [
        sink["name"] for sink in sinks
        if sink["name"].startswith(SINK_PREFIX)
        and sink.get("active_port") == "analog-output-speaker"
        and sink.get("channel_map", "").split(",") == CHANNEL_MAP.split(",")
    ]
    if len(matches) != 1:
        raise ValueError("Select Analog Surround 4.0 with the Speakers port on Built-in Audio")
    return matches[0]


def check_hardware():
    model = Path("/sys/class/dmi/id/product_name").read_text().strip()
    if model not in CODECS:
        raise ValueError(f"No speaker routing for {model}")
    for codec in Path("/proc/asound").glob("card*/codec#*"):
        identifiers = codec.read_text().splitlines()
        if "Vendor Id: 0x10138409" in identifiers and f"Subsystem Id: {CODECS[model]}" in identifiers:
            return model
    raise ValueError(f"Missing CS8409 subsystem {CODECS[model]}")


def ensure_route(target, sinks):
    card()
    if speaker(sinks) != target:
        raise ValueError("The four-channel speaker route changed")


@contextmanager
def route_events():
    # Start listening before querying the route so a jack change during the
    # query is still in the pipe. Ignore the client events from pactl itself.
    with subprocess.Popen(["pactl", "subscribe"], stdout=subprocess.PIPE,
                          env={**os.environ, "LC_ALL": "C"}) as listener:
        pending = b""

        def wait(timeout):
            nonlocal pending
            deadline = time.monotonic() + timeout
            while (remaining := deadline - time.monotonic()) > 0:
                if not select.select([listener.stdout], [], [], remaining)[0]:
                    return
                block = os.read(listener.stdout.fileno(), 65536)
                if not block:
                    raise ValueError("The PipeWire route subscription closed")
                *lines, pending = (pending + block).split(b"\n")
                if any(b" on card #" in line or b" on sink #" in line for line in lines):
                    return

        try:
            yield wait
        finally:
            listener.terminate()


def run_tuning(config, target, description, *, on_ready):
    with route_events() as wait, subprocess.Popen(["pipewire", "-c", str(config)]) as process:
        try:
            deadline = time.monotonic() + 5
            announced = False
            while process.poll() is None:
                sinks = pactl_list("sinks")
                ensure_route(target, sinks)
                if any(item["name"] == SINK for item in sinks):
                    if not announced:
                        on_ready()
                        print(f"Select {description} as your output. Ctrl+C stops tuning.", flush=True)
                        announced = True
                elif announced or time.monotonic() >= deadline:
                    raise ValueError("The PipeWire tuning sink is unavailable")
                wait(30 if announced else 0.1)
            raise ValueError(f"PipeWire filter client exited with status {process.returncode}")
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    process.kill()


def stop(_signal, _frame):
    raise KeyboardInterrupt


SINK = "omarchy_speaker_tuning"
DESCRIPTION = "MacBook Pro Speakers"
PROFILE = Path(__file__).with_name("measured-speaker-profile.json")
POSITIONS = ("FL", "FR", "RL", "RR")
COEFFICIENTS = ("b0", "b1", "b2", "a1", "a2")
PEAK = 10 ** (-6 / 20)


def matched_graph(profile, limiter, ceiling=PEAK):
    nodes, links, inputs, outputs = [], [], [], {}
    rates = profile["rates"]

    def add(name, label, properties, previous=None):
        nodes.append({"type": "builtin", "name": name, "label": label, **properties})
        if previous is not None:
            links.append({"output": previous + ":Out", "input": name + ":In"})
        return name

    def gain(name, value, previous=None):
        if not math.isfinite(value) or not 0 < value < 10:
            raise ValueError(f"Invalid gain for {name}")
        return add(name, "linear", {"control": {"Mult": value, "Add": 0}}, previous)

    def sections(side, band, previous):
        for index, table in enumerate(profile[band]):
            rows = [
                {"rate": rate, "a0": 1, **dict(zip(COEFFICIENTS, values, strict=True))}
                for rate, values in zip(rates, table, strict=True)
            ]
            previous = add(
                f"{side}_{band}_{index}", "bq_raw", {"config": {"coefficients": rows}}, previous
            )
        return previous

    for side, high, low in (("left", "FL", "RL"), ("right", "FR", "RR")):
        trim = gain(f"{side}_input", profile["input_gain"])
        inputs.append(trim + ":In")
        common = sections(side, "shared", trim)
        common = gain(f"{side}_branch_gain", profile["branch_gain"], common)
        outputs[high] = sections(side, "tweeters", common)
        outputs[low] = sections(side, "woofers", common)

    nodes.append({
        "type": "ladspa", "name": "limiter", "plugin": str(limiter),
        "label": "mbp143_linked_limiter", "control": {"Ceiling": ceiling},
    })
    for position in POSITIONS:
        links.append({"output": outputs[position] + ":Out", "input": "limiter:In " + position})
    return {"nodes": nodes, "links": links, "inputs": inputs,
            "outputs": ["limiter:Out " + position for position in POSITIONS]}


def pactl(*arguments, timeout=3):
    return subprocess.check_output(["pactl", *arguments], text=True, timeout=timeout).strip()


def configured_sink():
    metadata = subprocess.check_output(["pw-metadata", "-n", "default"], text=True, timeout=3)
    match = re.search(r"key:'default\.configured\.audio\.sink' value:'(.*)' type:", metadata)
    return json.loads(match.group(1)).get("name") if match else None


@contextmanager
def speaker_route(manage_profile):
    device = card()
    sinks = pactl_list("sinks")
    if any(sink["name"] == SINK for sink in sinks):
        raise ValueError(f"The output {SINK} is already running")
    previous_profile = device["active_profile"]
    if not previous_profile.startswith((STEREO, SURROUND)):
        raise ValueError(f"Keeping selected card profile {previous_profile}")
    selected_profile = None
    try:
        try:
            target = speaker(sinks)
        except ValueError:
            if not manage_profile:
                raise
            profiles = device["profiles"]
            desired = (SURROUND + "+input:analog-stereo", SURROUND)
            selected_profile = next((name for name in desired if profiles.get(name, {}).get("available")), None)
            if selected_profile is None:
                raise ValueError("The CS8409 card does not expose a usable Analog Surround 4.0 profile")
            pactl("set-card-profile", CARD, selected_profile, timeout=15)
            deadline = time.monotonic() + 5
            while True:
                card()
                try:
                    target = speaker(pactl_list("sinks"))
                    break
                except ValueError:
                    if time.monotonic() >= deadline:
                        raise
                    time.sleep(0.1)
        yield target, selected_profile is not None
    finally:
        if selected_profile and selected_profile != previous_profile:
            current = next((item for item in pactl_list("cards") if item["name"] == CARD), None)
            if current and current["active_profile"] == selected_profile:
                pactl("set-card-profile", CARD, previous_profile, timeout=15)


def run_mode(description, make_config, *, manage_profile, select_default=False):
    check_hardware()
    signal.signal(signal.SIGTERM, stop)
    name = SINK
    previous_default = configured_sink()
    owns_output = False
    try:
        with speaker_route(manage_profile) as (target, switched_profile):
            def ready():
                nonlocal owns_output
                owns_output = True
                if (select_default or switched_profile) and (not previous_default or previous_default.startswith(SINK_PREFIX) or previous_default == name):
                    pactl("set-default-sink", name)
                pactl("set-sink-volume", name, "100%")

            with tempfile.TemporaryDirectory(prefix="mbp143-speaker-mode-") as folder:
                path = Path(folder) / "speaker-mode.conf"
                path.write_text(make_config(target))
                run_tuning(path, target, description, on_ready=ready)
    finally:
        if owns_output and configured_sink() == name:
            if previous_default and any(sink["name"] == previous_default for sink in pactl_list("sinks")):
                pactl("set-default-sink", previous_default)
            else:
                subprocess.run(["wpctl", "clear-default", "0"], check=True, timeout=3)


def run_default(description, make_config):
    while True:
        try:
            run_mode(description, make_config, manage_profile=True, select_default=True)
            return
        except WiredHeadsetConnected:
            device = card_info()
            if device["active_profile"].startswith(SURROUND):
                profiles = device["profiles"]
                stereo = next(
                    (name for name in (STEREO + "+input:analog-stereo", STEREO)
                     if profiles.get(name, {}).get("available")),
                    None,
                )
                if stereo:
                    pactl("set-card-profile", CARD, stereo, timeout=15)
            print("Using the normal audio route while wired headphones are connected.", flush=True)
            with route_events() as wait:
                while True:
                    try:
                        card()
                        break
                    except WiredHeadsetConnected:
                        wait(30)

def main():
    parser = argparse.ArgumentParser(description="Route the MacBook Pro's measured four-channel speaker tuning.")
    parser.add_argument("--print-config", metavar="SINK")
    args = parser.parse_args()
    limiter = Path(__file__).with_name("linked-limiter.so")
    model = Path("/sys/class/dmi/id/product_name").read_text().strip()
    if model == "MacBookPro13,2":
        profile = PROFILE.with_name("mbp132-speaker-profile.json")
        graph = matched_graph(json.loads(profile.read_text()), limiter, 10 ** (-12 / 20))
    else:
        graph = matched_graph(json.loads(PROFILE.read_text()), limiter)
    def config(target):
        # PipeWire truncates very long config lines. The coefficient tables exceed 64 KiB.
        return json.dumps(client_config(target, SINK, DESCRIPTION, graph), indent=2, allow_nan=False)
    if args.print_config:
        print(config(args.print_config))
    else:
        run_default(DESCRIPTION, config)


if __name__ == "__main__":
    main()
