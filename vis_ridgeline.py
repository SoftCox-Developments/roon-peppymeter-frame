#!/usr/bin/env python3
# Roon PeppyMeter Frame - VISUALISER EXTENSION - ridgeline
#
# Copyright (C) 2026 Andrew Cox (SoftCox Developments)
# SPDX-License-Identifier: GPL-3.0-or-later
#
# This program is free software: you can redistribute it and/or modify it under the terms of
# the GNU General Public License as published by the Free Software Foundation, either
# version 3 of the License, or (at your option) any later version. See LICENSE.
"""The ridgeline: the last few seconds of the spectrum as a range of hills.

The newest spectrum is the line at the front; older ones step back and up the screen,
dimmer and a little lower, each hiding what lies behind it, so sustained notes run back as
ridges and drum hits as sharp peaks crossing the range. Bass is on the left, treble on the
right. A line with no sound in it isn't drawn, so silence leaves a black screen.

The lines are coloured by height with the GOS spectrum's colours: green, then yellow,
orange and red. With ridge_colours = height (the default) the colours are spread over the
hills' own height, so mid-height peaks turn yellow and the tallest orange or red; with
ridge_colours = meter they follow the GOS dB scale exactly (yellow from -5 dB, orange from
-3, red from 0), where most music stays green. Lines further back are dimmer.

Drawn by vis_hifi_display.py as hifi/Ridgeline.
"""

import numpy as np
import pygame

import vis_audio_hub as hub
import vis_settings

RATE = 44100
V = vis_settings.load()
FPS = max(5, V.getint("display_fps"))
GAIN = 10 ** (V.getfloat("hifi_gain_db") / 20.0)
BLACK = (0, 0, 0)
OVER = 3.0                                      # dB shown above 0, as on the GOS spectrum


def zone_colour(frac, f5, f3, f0):
    """The GOS spectrum's colour for a height (0..1 of the scale)."""
    if frac >= f0:
        return (255, 50, 30)
    if frac >= f3:
        return (255, 140, 0)
    if frac >= f5:
        return (255, 225, 0)
    t = frac / f5
    return (int(150 * t * t), int(120 + 135 * t), int(60 + 90 * t))


class Ridgeline:
    def __init__(self, screen, area, font, lines=None, bands=110):
        """lines: how many spectra stand in the range (default: the ridge_lines setting);
        bands: points across each line."""
        self.screen, self.area = screen, area
        self.lines_n = max(8, lines or V.getint("ridge_lines"))
        self.every = max(1, int(round(V.getfloat("ridge_seconds") * FPS / self.lines_n)))
        self.bands_n = bands
        self.bands = hub.Bands(self.bands_n, RATE)
        span = self.bands.span
        self.bands.span = span + OVER                   # room above 0 dB for the red zone
        self.n = self.bands.n
        self.lines = [np.zeros(self.bands_n) for _ in range(self.lines_n)]
        self.cur = np.zeros(self.bands_n)
        self.frame = 0
        self.gap = area.h * 0.62 / self.lines_n
        self.amp = area.h * 0.42
        self.front = area.bottom - max(10, int(area.h * 0.04))
        self.xs_px = np.linspace(area.x + area.w * 0.03, area.right - area.w * 0.03, self.bands_n).tolist()
        # colour steps: the green gradient in 8 steps, then yellow, orange, red; a step is
        # chosen per point and each line drawn as runs of one step (few calls, cheap)
        if V.get("ridge_colours").lower() == "meter":
            f5, f3, f0 = [(span + db) / (span + OVER) for db in (-5.0, -3.0, 0.0)]
        else:
            f5, f3, f0 = 0.40, 0.55, 0.70              # yellow, orange and red as shares of the height
        self.edges = np.array([f5 / 3, 2 * f5 / 3, f5, f3, f0])        # three greens, then the warm colours
        mids = [f5 / 6, f5 / 2, 5 * f5 / 6, (f5 + f3) / 2, (f3 + f0) / 2, 1.0]
        self.steps = [zone_colour(m, f5, f3, f0) for m in mids]

    def reset(self):
        for line in self.lines:
            line[:] = 0
        self.cur[:] = 0

    def draw(self, audio):
        s, a = self.screen, self.area
        mono = (audio.left[-self.n:] + audio.right[-self.n:]) * (0.5 * GAIN)
        lv = self.bands.levels(mono) / 100.0
        lv = np.convolve(lv, [0.25, 0.5, 0.25], mode="same")
        self.cur = np.maximum(lv, self.cur * 0.8)       # hold a line's peaks until it is laid down
        self.frame += 1
        if self.frame % self.every == 0:
            self.lines.insert(0, self.cur.copy())
            self.lines.pop()
            self.cur = lv
        s.fill(BLACK, a)
        frac = (self.frame % self.every) / self.every   # lines glide back smoothly between steps
        # front to back, with a horizon: a line shows only where it rises above every line in
        # front of it (the classic hidden-line method; no shapes to fill, so it is cheap)
        horizon = np.full(self.bands_n, float(a.bottom + 10))
        xs = self.xs_px
        for i in range(self.lines_n):
            d = i + frac
            depth = d / self.lines_n
            base = self.front - d * self.gap
            level = self.lines[i]
            ys = base - level ** 1.25 * self.amp * (1.0 - 0.3 * depth)
            gap = horizon - ys                          # > 0 where this line rises above those in front
            seen = gap > 0
            np.minimum(horizon, ys, out=horizon)
            if not seen.any():
                continue
            # a line with no sound in it isn't drawn (silence is a black screen); a faint one fades
            presence = min(1.0, max(0.0, (float(level.max()) - 0.03) / 0.09))
            if presence <= 0.0:
                continue
            dim = (0.35 + 0.65 * (1.0 - depth) ** 1.3) * presence
            width = 2 if i < 3 else 1
            step = np.searchsorted(self.edges, (level[:-1] + level[1:]) * 0.5)      # colour per segment
            show = seen[:-1] & seen[1:]                                            # both ends visible
            key = np.where(show, step, -1)
            cuts = [0] + (np.flatnonzero(np.diff(key)) + 1).tolist() + [len(key)]
            pts = list(zip(xs, ys.tolist()))
            colours = [(int(c[0] * dim), int(c[1] * dim), int(c[2] * dim)) for c in self.steps]
            for k in range(len(cuts) - 1):
                if key[cuts[k]] < 0:
                    continue
                pygame.draw.lines(s, colours[key[cuts[k]]], False, pts[cuts[k]:cuts[k + 1] + 1], width)
            # segments with one end hidden: draw the visible part, up to where the segment
            # meets the edge of the lines in front, so a line emerges smoothly, not in chunks
            for j in np.flatnonzero(seen[:-1] != seen[1:]).tolist():
                g0, g1 = gap[j], gap[j + 1]
                t = g0 / (g0 - g1)                          # where the gap closes, 0..1 along the segment
                x = xs[j] + (xs[j + 1] - xs[j]) * t
                y = ys[j] + (ys[j + 1] - ys[j]) * t
                end = pts[j] if g0 > 0 else pts[j + 1]
                pygame.draw.line(s, colours[step[j]], end, (x, y), width)
        return [a]
