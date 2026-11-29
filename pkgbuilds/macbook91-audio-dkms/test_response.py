# SPDX-License-Identifier: MIT
"""Exercise the PipeWire graph with float samples, without opening an audio device."""
from array import array
import csv
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from speaker_graph import HERE, LIBRARY, filter_graph

BUILD = Path.cwd() / "build"


def process(graph, left, right, *, rate=44100, block=257, plugin_dir=None):
    samples = array("f")
    for pair in zip(left, right, strict=True):
        samples.extend(pair)
    channels = len(graph["outputs"])
    env = os.environ.copy()
    if plugin_dir is not None:
        env["LADSPA_PATH"] = str(plugin_dir)
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "graph.json"
        path.write_text(json.dumps(graph))
        result = subprocess.run([BUILD / "graph-host", path, str(rate), str(block), str(channels)],
                                input=samples.tobytes(), capture_output=True, env=env)
        if result.returncode:
            raise RuntimeError(f"graph-host exited {result.returncode}: {result.stderr.decode()}")
    output = array("f")
    output.frombytes(result.stdout)
    if len(output) != channels * len(samples) // 2:
        raise ValueError("Incomplete graph output")
    return [output[i::channels] for i in range(channels)]


def response_errors():
    rate = 44100
    graph = filter_graph(BUILD / LIBRARY)
    with (HERE / "reference.csv").open() as data:
        for row in csv.DictReader(data):
            hz = int(row["frequency_hz"])
            tone = [0.003 * math.sin(math.tau * hz * i / rate) for i in range(rate)]
            front = process(graph, tone, [0] * rate, rate=rate)[0]
            # Measure steady-state power after the startup transient.
            gain = 10 * math.log10(sum(x*x for x in front[rate//2:]) /
                                   sum(x*x for x in tone[rate//2:]))
            target = float(row["reference_gain_db"]) + 3
            yield hz, gain, gain - target


class ResponseTests(unittest.TestCase):
    def test_quiet_tone_response(self):
        errors = [error for _, _, error in response_errors()]
        self.assertLess(max(map(abs, errors)), 2.5)
        self.assertLess(math.sqrt(sum(e*e for e in errors) / len(errors)), 1.0)

    def test_channel_mapping_and_lookahead(self):
        for rate in (44100, 48000, 96000):
            for channels in (2, 4):
                graph = filter_graph(BUILD / LIBRARY, channels)
                for side in range(2):
                    inputs = [[0.0] * 2048 for _ in range(2)]
                    inputs[side][0] = 0.2
                    outputs = process(graph, *inputs, rate=rate, block=127)
                    first = next(i for i, x in enumerate(outputs[side]) if abs(x) > 1e-8)
                    self.assertEqual(first, math.ceil(rate / 200))
                    self.assertGreater(max(map(abs, outputs[side])), 0.001)
                    self.assertFalse(any(outputs[1-side]))
                    if channels == 4:
                        self.assertFalse(any(outputs[3-side]))
                        for front, rear in zip(outputs[side], outputs[side+2]):
                            self.assertAlmostEqual(rear, front / math.sqrt(2), places=6)

    def test_limiter_bounds_peaks_and_preserves_stereo_balance(self):
        rate = 48000
        left = [4 * math.sin(math.tau * 220 * i / rate) for i in range(12000)]
        out = process(filter_graph(BUILD / LIBRARY), left, [x * 0.25 for x in left], rate=rate)
        peak = max(abs(x) for channel in out for x in channel)
        self.assertAlmostEqual(peak, 10 ** (-3 / 20), places=6)
        for l, r in zip(out[0], out[1]):
            self.assertAlmostEqual(r, l * 0.25, places=6)
