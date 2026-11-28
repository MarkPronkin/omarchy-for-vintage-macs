#!/usr/bin/env python3
# SPDX-License-Identifier: MIT

"""Measure normalized stages of a reference PipeWire graph with PCM probes."""

import argparse
import copy
import json
from pathlib import Path
import shlex
import struct
import subprocess
import tempfile


POSITIONS = ("FL", "FR", "RL", "RR")


def build_renderer(directory):
    flags = subprocess.check_output(
        ["pkg-config", "--cflags", "--libs", "libpipewire-0.3"], text=True
    )
    executable = directory / "render"
    subprocess.run(
        ["cc", "-Wall", "-Wextra", "-Werror", str(Path(__file__).with_name("render.c")),
         "-o", str(executable), *shlex.split(flags)],
        check=True,
    )
    return executable


def render(executable, path, rate, source, inputs, outputs, block=256):
    return subprocess.check_output(
        [str(executable), str(path), str(rate), str(inputs), str(outputs), str(block)],
        input=source,
    )


def reference_graph(path):
    config = json.loads(path.read_text())
    return next(module["args"]["filter.graph"] for module in config["context.modules"]
                if module["name"] == "libpipewire-module-filter-chain")


def paths(graph):
    nodes = {node["name"]: node for node in graph["nodes"]}
    incoming = {link["input"]: link["output"].split(":", 1)[0] for link in graph["links"]}
    starts = {port.split(":", 1)[0] for port in graph["inputs"]}
    branches = []
    for output, position in zip(graph["outputs"], POSITIONS, strict=True):
        limiter, port = output.split(":", 1)
        if port != "Out " + position or nodes[limiter]["label"] != "mbp143_linked_limiter":
            raise ValueError("Expected a shared four-channel limiter at the output")
        name = incoming[f"{limiter}:In {position}"]
        branch = [nodes[name]]
        visited = {name}
        while name not in starts:
            name = incoming[name + ":In"]
            if name in visited:
                raise ValueError(f"A cycle appears in the {position} signal path")
            visited.add(name)
            branch.append(nodes[name])
        branches.append(branch[::-1])
    return branches


def probe(executable, directory, stages, rate, mask):
    nodes = copy.deepcopy(stages)
    for node in nodes:
        if node["label"] == "bq_raw":
            for row in node["config"]["coefficients"]:
                row.update(mask)
    graph = {
        "nodes": nodes,
        "inputs": [node["name"] + ":In" for node in nodes],
        "outputs": [node["name"] + ":Out" for node in nodes],
    }
    path = directory / "probe.json"
    path.write_text(json.dumps(graph))
    n = len(nodes)
    impulse = struct.pack(f"<{3*n}f", *([1.0]*n), *([0.0]*(2*n)))
    output = render(executable, path, rate, impulse, n, n)
    return list(struct.iter_unpack(f"<{n}f", output))


def measure_side(executable, directory, high, low):
    count = 0
    for high_node, low_node in zip(high, low):
        if high_node["name"] != low_node["name"]:
            break
        count += 1
    common = high[:count]
    if (len(common) < 3 or common[0]["label"] != "linear" or common[-1]["label"] != "linear"
            or count == len(high) or count == len(low)):
        raise ValueError("Expected two branches sharing EQ and two gain stages")
    stages = common[1:-1] + high[count:] + low[count:]
    if not all(node["label"] == "bq_raw" for node in stages):
        raise ValueError("Expected raw biquads on all measured paths")
    rates = [row["rate"] for row in stages[0]["config"]["coefficients"]]
    if any([row["rate"] for row in node["config"]["coefficients"]] != rates for node in stages):
        raise ValueError("The raw biquads must share a rate table")
    numerators = {"a1": 0, "a2": 0}
    identity = {"b0": 1, "b1": 0, "b2": 0}
    tables = [[] for _ in stages]
    gains = []
    for rate in rates:
        response = probe(executable, directory, stages + [common[0], common[-1]], rate, numerators)
        a1 = probe(executable, directory, stages, rate, {**identity, "a2": 0})[1]
        a2 = probe(executable, directory, stages, rate, {**identity, "a1": 0})[2]
        gains.append(response[0][-2:])
        for i, table in enumerate(tables):
            table.append([response[0][i], response[1][i], response[2][i], -a1[i], -a2[i]])
    if any(gain != gains[0] for gain in gains):
        raise ValueError("Expected constant input and branch gains")
    first = count - 2
    second = first + len(high) - count
    return {
        "rates": rates, "input_gain": gains[0][0], "branch_gain": gains[0][1],
        "shared": tables[:first], "tweeters": tables[first:second], "woofers": tables[second:],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path, help="a generated reference PipeWire client config")
    parser.add_argument("output", type=Path, help="destination for the measured filter table")
    args = parser.parse_args()
    fl, fr, rl, rr = paths(reference_graph(args.config))
    with tempfile.TemporaryDirectory(prefix="mbp143-probe-") as work:
        directory = Path(work)
        renderer = build_renderer(directory)
        left = measure_side(renderer, directory, fl, rl)
        right = measure_side(renderer, directory, fr, rr)
    if left != right:
        raise ValueError("The left and right responses differ")
    args.output.write_text(json.dumps(left, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
