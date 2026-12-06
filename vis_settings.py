# Roon PeppyMeter Frame - VISUALISER EXTENSION - shared settings and paths
#
# Copyright (C) 2026 Andrew Cox (SoftCox Developments)
# SPDX-License-Identifier: GPL-3.0-or-later
#
# This program is free software: you can redistribute it and/or modify it under the terms of
# the GNU General Public License as published by the Free Software Foundation, either
# version 3 of the License, or (at your option) any later version. See LICENSE.
"""Paths and settings for the visualiser extension (all files named vis_*).

Settings live in an optional [vis] section of the main settings.conf; every key has a
default here, so the section can be left out. Nothing in rpf_settings.py is changed.
"""
import configparser
import os

import rpf_settings

BASE_DIR = rpf_settings.BASE_DIR
SPECTRUM_DIR = os.path.join(BASE_DIR, "PeppySpectrum")   # upstream PeppySpectrum, cloned by vis_install.sh
SKINS_DIR = os.path.join(BASE_DIR, "vis_skins")           # spectrum skins (made by vis_make_skins.py)
RUN_DIR = os.path.join(BASE_DIR, "vis_run")               # generated PeppySpectrum config.txt lives here
CURRENT_FILE = os.path.join(BASE_DIR, "vis_current.txt")  # the chosen visualiser: FOLDER/NAME
STRIP_FILE = os.path.join(BASE_DIR, "vis_strip.txt")      # per-skin strip mode (vis strip)
HIDDEN_FILE = os.path.join(BASE_DIR, "vis_hidden.txt")    # hidden skins (vis hide / unhide)
HYBRID_DIR = os.path.join(BASE_DIR, "vis_hybrid")         # meter + spectrum skin packs (downloaded by vis_install.sh)
FONT_DIR = os.path.join(BASE_DIR, "vis_fonts")            # the digital-clock font for those skins

# One FIFO per bar count: the display creates /tmp/rpf_spectrum_<bars> and reads it;
# the audio hub finds it by name and sends frames of that many bars. No other coordination.
PCM_PIPE = "/tmp/rpf_pcm"                                 # raw audio (S16 stereo) for the hi-fi displays, on request
SPECTRUM_PIPE_PREFIX = "/tmp/rpf_spectrum_"
DEFAULT_BARS = 20
MAX_BARS = 128

DEFAULTS = {
    "spectrum_fps": "60",        # spectrum frames sent per second (the display polls at display_fps)
    "analysis_fps": "30",        # times per second the audio is re-analysed (frames in between reuse the last result)
    "display_fps": "30",         # screen updates per second for visualisers
    "fft_size": "4096",          # samples analysed per frame (4096 at 44.1 kHz = 93 ms, 10.8 Hz resolution)
    "freq_low": "40",            # Hz, left edge of the first bar
    "freq_high": "16000",        # Hz, right edge of the last bar
    "db_floor": "-60",           # level (dB below a full-scale sine) drawn as an empty bar
    "db_top": "-12",             # level drawn as a full bar
    "tilt_db_per_octave": "3",   # lifts treble / lowers bass around 1 kHz so music fills the screen evenly
    "gain_db": "0",              # raise or lower all bars
    "attack": "0.7",             # 0-1: how fast bars rise (1 = instantly)
    "fall_time": "0.5",          # seconds for a full bar to fall to nothing
    "format_image": "",          # meter + spectrum skins: picture for the format badge box (blank = leave empty)
    "format_text": "",           # meter + spectrum skins: text for the resolution box, e.g. DSD 1024
    "time_display": "remaining", # meter + spectrum skins: time box shows remaining or elapsed time
    "hifi_gain_db": "0",         # hi-fi displays: enlarge (+) or shrink (-) the picture of the signal
    "scope_ms": "20",            # oscilloscope: milliseconds of sound across the screen
    "gonio_decay": "0.86",       # goniometer: how much of the glow survives each frame (0.3 - 0.98)
    "waterfall_seconds": "12",   # waterfall: seconds of sound across the screen
    "ridge_lines": "32",         # ridgeline: how many spectra stand in the range
    "ridge_seconds": "3.2",      # ridgeline: seconds of sound from the front line to the back
    "ridge_colours": "height",   # ridgeline: height = colours spread over the hills; meter = the GOS dB scale
    "wheel_trail_seconds": "10",  # note wheel: seconds of harmony the trail inside the wheel shows
    "wheel_key_seconds": "4",    # note wheel: seconds of music the key is judged over
    "wheel_rings": "yes",        # note wheel: yes = each note in rings by register (bass inside, treble outside); no = one block
    "wheel_note_floor": "0.3",   # note wheel: notes weaker than this share of the strongest stay dark (0 - 0.8)
    "wheel_smoothing": "0.35",   # note wheel: seconds the lit notes take to follow the music
    "wheel_chord_smoothing": "0.5",  # note wheel: seconds of music each chord is judged on
    "wheel_chord_hold": "0.13",  # note wheel: seconds a new chord must hold before it is named
    "wheel_chords": "full",      # note wheel: full = 18 chord types (sus, 6, 9, dim, aug ...); basic = the first five
    "wheel_other_notes": "0.5",  # note wheel: brightness of notes outside the named chord (1 = same as chord notes)
    "wheel_glow": "0.36",         # note wheel: the even glow of every sounding note (0 = none)
    "wheel_chord_match": "0.8",  # note wheel: how closely the notes must fit a chord to name it (0.5 - 0.95)
    "wheel_log": "no",           # note wheel: yes = write each chord and key change to the journal
}


class VisSettings:
    def __init__(self):
        self._c = configparser.ConfigParser(interpolation=None)
        self._c.read_dict({"vis": DEFAULTS})
        self._c.read(rpf_settings.SETTINGS_FILE, encoding="utf-8")

    def get(self, key):
        return self._c.get("vis", key).strip()

    def getfloat(self, key):
        try:
            return float(self._c.get("vis", key).strip())
        except ValueError:
            return float(DEFAULTS[key])

    def getint(self, key):
        return int(round(self.getfloat(key)))


def load():
    return VisSettings()


def hybrid_pack(folder):
    """The pack folder holding meter + spectrum skin folder `folder`, or None."""
    import glob
    for path in sorted(glob.glob(os.path.join(HYBRID_DIR, "*", "templates", folder, "meters.txt"))):
        return os.path.dirname(os.path.dirname(os.path.dirname(path)))
    return None


def spectrum_pipe(bars):
    return f"{SPECTRUM_PIPE_PREFIX}{int(bars)}"
