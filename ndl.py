#!/usr/bin/env python3
# NeedleLight - the ndl command: choose what the display shows, keep your list, run slideshows
#
# Copyright (C) 2026 Andrew Cox (SoftCox Developments)
# SPDX-License-Identifier: GPL-3.0-or-later
#
# This program is free software: you can redistribute it and/or modify it under the terms of
# the GNU General Public License as published by the Free Software Foundation, either
# version 3 of the License, or (at your option) any later version. See LICENSE.
"""The ndl command (install.sh puts a small launcher for it in /usr/local/bin/ndl).

One list holds everything the display can show, in four groups: meters, meters with
spectrum, spectrum and the scopes and analysers. Each item has a key, FOLDER/NAME, which
is what every file here stores; the list shows a tidier name and numbers the items by
their position. Numbers change as items are hidden; keys don't, so saved slideshow
loops keep working.

Standard library only, so it starts quickly and runs with the system Python.
"""
import glob
import json
import os
import random
import re
import shutil
import subprocess
import sys
import time
from collections import namedtuple

DIR = os.path.dirname(os.path.realpath(__file__))


def path(name):
    return os.path.join(DIR, name)


PEPPY_CONF = path("PeppyMeter/config.txt")
METER_FOLDERS = path("meter_folders.txt")
VIS_SKINS = path("vis_skins")
VIS_HYBRID = path("vis_hybrid")
HIDDEN = path("ndl_hidden.txt")            # hidden items, one key per line
DEFAULT_HIDDEN = path("default_hidden.txt")
CURRENT = path("ndl_current.txt")          # the last item chosen (by hand or by the slideshow)
VIS_CURRENT = path("vis_current.txt")      # read by the visualiser display
METER_STRIP = path("meter_strip.txt")      # per-meter strip background
VIS_STRIP = path("vis_strip.txt")          # per-visualiser strip setting
SLIDESHOW = path("ndl_slideshow.conf")     # the loop the slideshow is playing
LOOPS = path("ndl_loops")                  # saved loops, one NAME.txt each
NOW_PLAYING = "/run/roon-peppymeter-frame/now_playing.json"
VERSION_FILE = path("VERSION")

HIFI = ["Oscilloscope", "Goniometer", "GOS", "Waterfall", "Note wheel", "Ridgeline", "NRS"]
GROUPS = [("meter", "Meters"), ("hybrid", "Meters with spectrum"),
          ("spectrum", "Spectrum"), ("hifi", "Scopes and analysers")]
MIN_SECONDS = 10
TIME_RE = re.compile(r"^(\d+(?:\.\d+)?)([smh])$", re.I)
LOOP_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")

Item = namedtuple("Item", "key kind name size")


def version():
    try:
        with open(VERSION_FILE, encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return "?"


HELP = """\
NeedleLight {version}: VU meters and visualisers on your TV, following what Roon plays.

Usage: ndl [COMMAND] [ARGUMENTS]

Choosing what's on screen
  ndl                   List your items; * marks the one on screen
  ndl N                 Show item N
  ndl NAME              Show an item by name, e.g.  ndl "Note wheel"
  ndl next | prev       Show the next or previous item
  ndl random            Show a random item

Your list
  ndl all               List everything, hidden items included
  ndl hide [ITEMS]      Hide items from your list (no ITEMS: the one on screen)
  ndl unhide ITEMS      Bring items back (numbers from 'ndl all')
  ndl keep ITEMS        Keep only these (numbers from 'ndl all'); hide the rest
  ndl reset             Go back to the default list

Slideshow (moves on only while Roon is playing)
  ndl slideshow                       Show what's running and your saved loops
  ndl slideshow TIME [ITEMS] [OPTIONS]
                                      Loop ITEMS (default: your whole list)
      -s, --shuffle                   Random order
      --save NAME                     Save the loop as NAME
  ndl slideshow NAME [TIME]           Run a saved loop
  ndl slideshow off                   Stop
  ndl slideshow --delete NAME         Delete a saved loop
  Choosing an item by hand stops the slideshow.

Adjusting what's on screen
  ndl strip [MODE]      The now-playing strip: clear, dim or black
                        (visualisers also: off, for the whole screen)
  ndl shift [PIXELS]    Move a meter up (negative) or down, e.g. ndl shift -250

  ndl -h, --help        This help
  ndl -V, --version     The version

ITEMS   numbers from the list: 7   2,3,7   9-12   or mixed: 2,3 7 9-12
TIME    a number with s, m or h: 30s  1m  2h  (at least 10s)

Examples
  ndl 15
  ndl hide 20-40
  ndl slideshow 1m 2,3,7,9-12 --save evening
  ndl slideshow evening

Settings: {dir}/settings.conf     More: README.md"""


# ---------------------------------------------------------------- small helpers

def die(msg):
    print(msg, file=sys.stderr)
    sys.exit(1)


def read_lines(p):
    try:
        with open(p, encoding="utf-8", errors="replace") as f:
            return [l.rstrip("\r\n") for l in f if l.strip()]
    except OSError:
        return []


def write_lines(p, lines):
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.writelines(l + "\n" for l in lines)
    os.replace(tmp, p)


def sections(p):
    """The [section] names in a PeppyMeter/PeppySpectrum skin file, in order."""
    out = []
    for l in read_lines(p):
        m = re.match(r"^\[(.*)\]\s*$", l)
        if m:
            out.append(m.group(1))
    return out


def size_of(folder):
    m = re.match(r"^\d+x(\d+)", folder)
    return m.group(1) if m else ""


def tidy(name):
    """Gelo5 numbers his designs (01G5_, 101G5_); the number only orders his own folders."""
    return re.sub(r"^\d+G5_", "", name)


def active(unit):
    return subprocess.run(["systemctl", "is-active", "--quiet", unit]).returncode == 0


def ctl(*args):
    """systemctl through sudo (install.sh's sudoers rule allows exactly these calls)."""
    return subprocess.run(["sudo", "systemctl", *args], stderr=subprocess.DEVNULL).returncode == 0


def seconds(spec):
    m = TIME_RE.match(spec)
    if not m:
        return None
    return float(m.group(1)) * {"s": 1, "m": 60, "h": 3600}[m.group(2).lower()]


# ---------------------------------------------------------------- the catalogue

def peppy_value(key):
    for l in read_lines(PEPPY_CONF):
        m = re.match(r"^" + re.escape(key) + r"\s*=\s*(.*)$", l)
        if m:
            return m.group(1).strip()
    return ""


def meter_skins_dir():
    return peppy_value("base.folder") or path("skins")


def catalogue():
    items = []
    base = meter_skins_dir()
    for folder in read_lines(METER_FOLDERS):
        folder = folder.strip()
        for s in sections(os.path.join(base, folder, "meters.txt")):
            items.append(Item(f"{folder}/{s}", "meter", tidy(s), size_of(folder)))
    for m in sorted(globs(os.path.join(VIS_HYBRID, "*", "templates", "*", "meters.txt"))):
        folder = os.path.basename(os.path.dirname(m))
        for s in sections(m):
            items.append(Item(f"{folder}/{s}", "hybrid", tidy(s), size_of(folder)))
    for d in sorted(globs(os.path.join(VIS_SKINS, "*", "spectrum.txt"))):
        folder = os.path.basename(os.path.dirname(d))
        for s in sections(d):
            items.append(Item(f"{folder}/{s}", "spectrum", s, size_of(folder)))
    if os.path.isfile(path("vis_hifi_display.py")):
        items += [Item(f"hifi/{n}", "hifi", n, "") for n in HIFI]
    order = {k: i for i, (k, _) in enumerate(GROUPS)}
    return sorted(items, key=lambda it: order[it.kind])     # stable: keeps file order within a group


def globs(pattern):
    return glob.glob(pattern)


class State:
    def __init__(self):
        self.all = catalogue()
        self.by_key = {it.key: it for it in self.all}
        self.hidden_keys = set(read_lines(HIDDEN))
        self.shown = [it for it in self.all if it.key not in self.hidden_keys]
        self.vis_on = active("rpf-vis")
        self.meter_on = active("rpf-display")
        if self.vis_on:
            k = (read_lines(VIS_CURRENT) or [""])[0]
        elif self.meter_on:
            k = f"{peppy_value('meter.folder')}/{peppy_value('meter')}"
        else:
            k = (read_lines(CURRENT) or [""])[0]
        self.current = self.by_key.get(k)
        self.current_key = k

    def label(self, it):
        """Name plus size when another item has the same name."""
        twins = [o for o in self.all if o.name == it.name]
        return f"{it.name} ({it.size})" if len(twins) > 1 and it.size else it.name


# ---------------------------------------------------------------- listing

def slideshow_line():
    if not active("rpf-slideshow"):
        return ""
    c = read_loop(SLIDESHOW)
    if not c:
        return ""
    name = f'"{c["name"]}", ' if c.get("name") else ""
    order = ", shuffled" if c.get("shuffle") else ""
    return f"  (slideshow {name}every {c['time']}{order})"


def print_list(st, items, show_hidden=False):
    if st.current:
        head = f"NeedleLight - on screen: {st.label(st.current)}"
        if st.current.key in st.hidden_keys:
            head += " [hidden]"
    elif st.vis_on or st.meter_on:
        head = f"NeedleLight - on screen: {st.current_key or 'unknown'}"
    else:
        head = "NeedleLight - the display is not running"
    print(head + slideshow_line())
    width = max([len(it.name) for it in items] + [10]) + 2
    for kind, title in GROUPS:
        group = [(i, it) for i, it in enumerate(items) if it.kind == kind]
        if not group:
            continue
        print(title)
        for i, it in group:
            mark = "*" if st.current and it.key == st.current.key else " "
            line = f" {mark}{i + 1:4d}  {it.name:<{width}}{it.size:>5}"
            if show_hidden and it.key in st.hidden_keys:
                line += "   hidden"
            print(line.rstrip())
    print()
    n_hidden = len(st.all) - len(st.shown)
    if show_hidden:
        print(f"{len(st.all)} items, {n_hidden} hidden. 'ndl unhide N' or 'ndl keep ITEMS' use these numbers.")
    elif n_hidden:
        print(f"{len(st.shown)} shown, {n_hidden} hidden - 'ndl all' lists everything.   Help: ndl -h")
    else:
        print("Help: ndl -h")


# ---------------------------------------------------------------- choosing numbers

def parse_numbers(args, count, what="the list"):
    """'2,3 7 9-12' -> [1, 2, 6, 8, 9, 10, 11] (0-based, in order, repeats kept)."""
    toks = [t for t in re.split(r"[,\s]+", " ".join(args)) if t]
    if not toks:
        return []
    out = []
    for t in toks:
        m = re.match(r"^(\d+)(?:-(\d+))?$", t)
        if not m:
            die(f"'{t}' is not an item number or range (like 7 or 9-12).")
        a = int(m.group(1))
        b = int(m.group(2) or a)
        if a > b:
            a, b = b, a
        if a < 1 or b > count:
            die(f"No item {t} in {what} (1-{count}).")
        out += range(a - 1, b)
    return out


def unique(seq):
    seen = set()
    return [x for x in seq if not (x in seen or seen.add(x))]


def find_by_name(st, want):
    if want in st.by_key:
        return st.by_key[want]
    w = want.lower()
    m = re.match(r"^(.*?)\s*\(?(\d{3,4})\)?$", want)
    for pool in (st.shown, st.all):
        hits = [it for it in pool if it.name.lower() == w]
        if not hits and m:
            hits = [it for it in pool if it.name.lower() == m.group(1).lower() and it.size == m.group(2)]
        if len(hits) == 1:
            return hits[0]
        if len(hits) > 1:
            nums = [f"{it.name} ({it.size})" if it.size else it.key for it in hits]
            die(f"More than one item is called '{want}': {', '.join(nums)}. Add the size, e.g. ndl \"{nums[0]}\", or use its number.")
    die(f"No item called '{want}'. Run 'ndl' (or 'ndl all') to list them.")


# ---------------------------------------------------------------- showing an item

def show(item, stop_slideshow=True):
    if stop_slideshow and active("rpf-slideshow"):
        ctl("disable", "--now", "rpf-slideshow")
        print("Slideshow stopped ('ndl slideshow' shows your saved loops).")
    if item.kind == "meter":
        folder, name = item.key.split("/", 1)
        try:
            with open(PEPPY_CONF, encoding="utf-8") as f:
                text = f.read()
        except OSError:
            die(f"Can't read {PEPPY_CONF}. Run install.sh again.")
        text = re.sub(r"(?m)^meter\s*=.*$", lambda _: f"meter = {name}", text)
        text = re.sub(r"(?m)^meter\.folder\s*=.*$", lambda _: f"meter.folder = {folder}", text)
        with open(PEPPY_CONF + ".tmp", "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(PEPPY_CONF + ".tmp", PEPPY_CONF)
        ok = ctl("restart", "rpf-display")
    else:
        write_lines(VIS_CURRENT, [item.key])
        ok = ctl("restart", "rpf-vis")
    write_lines(CURRENT, [item.key])
    if not ok:
        print("Warning: the display could not be restarted (see: journalctl -u rpf-display -u rpf-vis -n 20)")


# ---------------------------------------------------------------- the list commands

def cmd_hide(st, args):
    if args:
        idx = unique(parse_numbers(args, len(st.shown), "your list"))
        keys = [st.shown[i].key for i in idx]
    else:
        if not st.current:
            die("Nothing on screen to hide. Use 'ndl hide N'.")
        keys = [st.current.key]
    new = [k for k in keys if k not in st.hidden_keys]
    write_lines(HIDDEN, read_lines(HIDDEN) + new)
    if len(keys) == 1:
        it = st.by_key[keys[0]]
        print(f"Hidden: {st.label(it)}" if new else f"Already hidden: {st.label(it)}")
    else:
        print(f"Hidden {len(new)} items.")
    if new:
        print("The numbers have changed - run 'ndl' to see the new list.")


def cmd_unhide(st, args):
    if not args:
        die("Usage: ndl unhide ITEMS   (numbers from 'ndl all', e.g. ndl unhide 12 or 12,14 20-25)")
    idx = unique(parse_numbers(args, len(st.all), "'ndl all'"))
    keys = {st.all[i].key for i in idx}
    back = [k for k in keys if k in st.hidden_keys]
    write_lines(HIDDEN, [k for k in read_lines(HIDDEN) if k not in keys])
    if len(idx) == 1:
        it = st.all[idx[0]]
        print(f"Unhidden: {st.label(it)}" if back else f"Not hidden: {st.label(it)}")
    else:
        print(f"Unhidden {len(back)} items.")
    if back:
        print("Run 'ndl' to see the new list.")


def cmd_keep(st, args):
    if not args:
        die("Usage: ndl keep ITEMS   (numbers from 'ndl all'; everything else is hidden)")
    idx = set(parse_numbers(args, len(st.all), "'ndl all'"))
    if os.path.exists(HIDDEN):
        shutil.copy2(HIDDEN, HIDDEN + ".bak")
    keep = {st.all[i].key for i in idx}
    others = [l for l in read_lines(HIDDEN) if l not in st.by_key]   # items not installed now: leave as they were
    write_lines(HIDDEN, others + [it.key for it in st.all if it.key not in keep])
    print(f"Kept {len(keep)}; the other {len(st.all) - len(keep)} are hidden. 'ndl reset' goes back to the default list.")


def cmd_reset(st):
    if os.path.exists(HIDDEN):
        shutil.copy2(HIDDEN, HIDDEN + ".bak")
    write_lines(HIDDEN, read_lines(DEFAULT_HIDDEN))
    st = State()
    print(f"Back to the default list: {len(st.shown)} shown, {len(st.all) - len(st.shown)} hidden.")


def cmd_step(st, how):
    if not st.shown:
        die("Every item is hidden. 'ndl all' lists them; 'ndl reset' restores the default list.")
    n = len(st.shown)
    i = next((j for j, it in enumerate(st.shown) if st.current and it.key == st.current.key), -1)
    if how == "next":
        t = st.shown[(i + 1) % n]
    elif how == "prev":
        t = st.shown[(i - 1) % n] if i >= 0 else st.shown[-1]
    else:
        choices = [it for it in st.shown if not st.current or it.key != st.current.key] or st.shown
        t = random.choice(choices)
    show(t)
    st = State()
    print_list(st, st.shown)


# ---------------------------------------------------------------- strip and shift

def current_or_die(st):
    if not st.current:
        die("Nothing chosen yet. Run 'ndl' to list the items.")
    return st.current


def table_get(p, key):
    for l in read_lines(p):
        k, _, v = l.partition("\t")
        if k == key:
            return v
    return ""


def table_set(p, key, value):
    lines = [l for l in read_lines(p) if l.partition("\t")[0] != key]
    if value:
        lines.append(f"{key}\t{value}")
    write_lines(p, lines)


def cmd_strip(st, args):
    it = current_or_die(st)
    label = st.label(it)
    if it.kind == "hybrid":
        print(f"{label} is a meter + spectrum design with its own places for the track details, so it has no strip.")
        return
    if it.kind == "meter":
        modes, table, unit, default = ("clear", "dim", "black"), METER_STRIP, "rpf-display", "clear"
    else:
        modes, table, unit = ("clear", "dim", "black", "off"), VIS_STRIP, "rpf-vis"
        default = "default (on, or off over a full-screen spectrum)"
    now = table_get(table, it.key)
    if not args:
        print(f"{label}: strip = {now or default}")
        return
    mode = args[0].lower()
    if mode not in modes:
        die(f"Usage: ndl strip [{'|'.join(modes)}]")
    if it.kind == "meter":
        table_set(table, it.key, "" if mode == "clear" else mode)
    else:
        table_set(table, it.key, mode)
    if active(unit):
        ctl("restart", unit)
    print(f"{label}: strip = {mode} (was {now or default.split(' ')[0]})")


def cmd_shift(st, args):
    it = current_or_die(st)
    if it.kind != "meter":
        die(f"'ndl shift' moves meters; {st.label(it)} isn't one.")
    folder, name = it.key.split("/", 1)
    mt = os.path.join(meter_skins_dir(), folder, "meters.txt")
    with open(mt, encoding="utf-8", errors="replace") as f:
        lines = f.read().replace("\r", "").split("\n")
    sec, now = None, "0"
    for l in lines:
        m = re.match(r"^\[(.*)\]\s*$", l)
        if m:
            sec = m.group(1)
        elif sec == name and re.match(r"^meter\.y\s*=", l):
            now = l.split("=", 1)[1].strip() or "0"
    if not args:
        print(f"{st.label(it)}: shift = {now}")
        return
    if not re.match(r"^-?\d+$", args[0]):
        die("Usage: ndl shift PIXELS   (negative moves the meter up, e.g. -250; 0 puts it back)")
    if not os.path.exists(mt + ".orig"):
        shutil.copy2(mt, mt + ".orig")
    out, sec = [], None
    for l in lines:
        m = re.match(r"^\[(.*)\]\s*$", l)
        if m:
            sec = m.group(1)
            out.append(l)
            if sec == name:
                out.append(f"meter.y = {args[0]}")
            continue
        if sec == name and re.match(r"^meter\.y\s*=", l):
            continue
        out.append(l)
    with open(mt + ".tmp", "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    os.replace(mt + ".tmp", mt)
    if active("rpf-display"):
        ctl("restart", "rpf-display")
    print(f"{st.label(it)}: shift = {args[0]} (was {now})")


# ---------------------------------------------------------------- slideshow loops

def read_loop(p):
    """time, shuffle, name and items (a list of keys, or None for 'your whole list')."""
    conf = {"time": "", "shuffle": False, "name": "", "items": None}
    lines = read_lines(p)
    if not lines:
        return None
    for l in lines:
        if l.startswith("#"):
            continue
        k, _, v = l.partition("=")
        k, v = k.strip(), v.strip()
        if k == "time":
            conf["time"] = v
        elif k == "shuffle":
            conf["shuffle"] = v.lower() in ("yes", "true", "1")
        elif k == "name":
            conf["name"] = v
        elif k == "items" and v == "your list":
            conf["items"] = None
        elif k == "item":
            conf["items"] = (conf["items"] or []) + [v]
    if seconds(conf["time"]) is None:
        return None
    return conf


def write_loop(p, conf):
    lines = ["# NeedleLight slideshow loop. Each item is FOLDER/NAME, as in 'ndl all'.",
             f"time = {conf['time']}",
             f"shuffle = {'yes' if conf['shuffle'] else 'no'}"]
    if conf.get("name"):
        lines.append(f"name = {conf['name']}")
    if conf["items"] is None:
        lines.append("items = your list")
    else:
        lines += [f"item = {k}" for k in conf["items"]]
    write_lines(p, lines)


def loop_path(name):
    return os.path.join(LOOPS, f"{name}.txt")


def saved_loops():
    try:
        return sorted(f[:-4] for f in os.listdir(LOOPS) if f.endswith(".txt"))
    except OSError:
        return []


def loop_items(st, conf):
    """The loop's items that exist now, and the names of any that don't."""
    if conf["items"] is None:
        return list(st.shown), []
    have = [st.by_key[k] for k in conf["items"] if k in st.by_key]
    missing = [k for k in conf["items"] if k not in st.by_key]
    return have, missing


def describe(st, conf):
    order = "in random order" if conf["shuffle"] else "in order"
    items, missing = loop_items(st, conf)
    what = "your whole list" if conf["items"] is None else f"{len(items)} items"
    out = [f"every {conf['time']}, {what}, {order}"]
    if conf["items"] is not None:
        out += [f"    {st.label(it)}" for it in items[:12]]
        if len(items) > 12:
            out.append(f"    ... and {len(items) - 12} more")
    out += [f"    (not found, skipped: {k})" for k in missing]
    return out


def valid_loop_name(name):
    return (LOOP_NAME_RE.match(name) and re.search(r"[A-Za-z]", name)
            and not TIME_RE.match(name) and name.lower() != "off")


def cmd_slideshow(st, args):
    if not args:
        running = active("rpf-slideshow")
        conf = read_loop(SLIDESHOW)
        if running and conf:
            name = f' "{conf["name"]}"' if conf.get("name") else ""
            lines = describe(st, conf)
            print(f"Slideshow{name}: on, {lines[0]}, while Roon is playing")
            for l in lines[1:]:
                print(l)
        else:
            print("Slideshow: off")
        loops = saved_loops()
        print("Saved loops: " + (", ".join(loops) if loops else "none yet (add --save NAME when you start one)"))
        return
    if args[0].lower() == "off":
        ctl("disable", "--now", "rpf-slideshow")
        print("Slideshow off.")
        return

    shuffle, save, delete, pos = None, None, None, []
    i = 0
    while i < len(args):
        a = args[i]
        if a in ("-s", "--shuffle"):
            shuffle = True
        elif a in ("--save", "--delete") or a.startswith(("--save=", "--delete=")):
            if "=" in a:
                opt, val = a.split("=", 1)
            else:
                if i + 1 >= len(args):
                    die(f"{a} needs a name, e.g. {a} evening")
                opt, val = a, args[i + 1]
                i += 1
            if opt == "--save":
                save = val
            else:
                delete = val
        elif a.startswith("-") and not re.match(r"^-?\d", a):
            die(f"ndl slideshow: unknown option '{a}'. Try 'ndl -h'.")
        else:
            pos.append(a)
        i += 1

    if delete:
        if not os.path.exists(loop_path(delete)):
            die(f"No saved loop called '{delete}'. Saved loops: {', '.join(saved_loops()) or 'none'}")
        os.remove(loop_path(delete))
        print(f"Deleted the saved loop '{delete}'.")
        return
    if not pos:
        die("Usage: ndl slideshow TIME [ITEMS]  or  ndl slideshow NAME  (see ndl -h)")

    if seconds(pos[0]) is not None:
        conf = {"time": pos[0].lower(), "shuffle": bool(shuffle), "name": "", "items": None}
        idx = parse_numbers(pos[1:], len(st.shown), "your list")
        if idx:
            conf["items"] = [st.shown[j].key for j in idx]
    elif os.path.exists(loop_path(pos[0])):
        conf = read_loop(loop_path(pos[0]))
        if not conf:
            die(f"The saved loop '{pos[0]}' couldn't be read ({loop_path(pos[0])}).")
        conf["name"] = pos[0]
        if len(pos) > 2 or (len(pos) == 2 and seconds(pos[1]) is None):
            die(f"Usage: ndl slideshow {pos[0]} [TIME]   (a saved loop already has its items)")
        if len(pos) == 2:
            conf["time"] = pos[1].lower()
        if shuffle:
            conf["shuffle"] = True
    else:
        loops = saved_loops()
        die(f"'{pos[0]}' is not a time (like 30s, 1m or 2h) or a saved loop"
            + (f" (saved: {', '.join(loops)})." if loops else "."))

    if seconds(conf["time"]) < MIN_SECONDS:
        die(f"{conf['time']} is too quick: at least {MIN_SECONDS}s, because each change restarts the display.")
    items, missing = loop_items(st, conf)
    if not items:
        die("None of the loop's items are available. 'ndl all' lists what there is.")

    if save:
        if not valid_loop_name(save):
            die(f"'{save}' can't be a loop name: use letters, digits, - or _, with at least one letter "
                "(and not 'off' or something that looks like a time).")
        os.makedirs(LOOPS, exist_ok=True)
        existed = os.path.exists(loop_path(save))
        stored = dict(conf, name="")
        write_loop(loop_path(save), stored)
        conf["name"] = save
        print(f"Saved as '{save}'" + (" (replacing the old one)." if existed else "."))

    write_loop(SLIDESHOW, conf)
    ctl("enable", "--now", "rpf-slideshow")
    ctl("restart", "rpf-slideshow")
    lines = describe(st, conf)
    name = f' "{conf["name"]}"' if conf.get("name") else ""
    print(f"Slideshow{name} on: {lines[0]}, while Roon is playing.")
    for l in lines[1:]:
        print(l)
    if len(items) == 1:
        print("(Only one item, so it will just stay on screen.)")


def playing():
    try:
        with open(NOW_PLAYING, encoding="utf-8") as f:
            return json.load(f).get("state") == "playing"
    except (OSError, ValueError):
        return False


def run_loop():
    """The rpf-slideshow service: show the loop's items in turn, timing only while playing."""
    def log(msg):
        print(msg, flush=True)

    stamp, conf, order, pos, played, warned = None, None, [], -1, 0.0, set()
    while True:
        try:
            m = os.stat(SLIDESHOW).st_mtime
        except OSError:
            m = None
        if m != stamp:                                       # a new loop: start from its first item
            stamp, conf = m, read_loop(SLIDESHOW)
            if not conf:
                log("No slideshow loop set ('ndl slideshow TIME ...' sets one). Waiting.")
                order, pos = [], -1
            else:
                order, pos, played, warned = [], -1, 0.0, set()
                log(f"Slideshow: every {conf['time']}" + (", shuffled" if conf["shuffle"] else ""))
        if conf and (pos < 0 or played >= seconds(conf["time"])):
            st = State()
            items, missing = loop_items(st, conf)
            for k in missing:
                if k not in warned:
                    log(f"Not found, skipping: {k}")
                    warned.add(k)
            if items:
                keys = [it.key for it in items]
                if conf["shuffle"]:
                    if pos < 0 or pos + 1 >= len(order) or set(order) != set(keys):
                        last = order[pos] if 0 <= pos < len(order) else None
                        order = random.sample(keys, len(keys))
                        if len(order) > 1 and order[0] == last:
                            order.append(order.pop(0))
                        pos = 0
                    else:
                        pos += 1
                else:
                    last = order[pos] if 0 <= pos < len(order) else None
                    if conf["items"] is None and last in keys:
                        pos = keys.index(last) + 1     # your whole list may have changed: step on from the last one
                    else:
                        pos += 1
                    order = keys
                    pos %= len(order)
                it = st.by_key[order[pos]]
                if not (st.current and st.current.key == it.key):
                    show(it, stop_slideshow=False)
                    log(f"Slideshow: {it.key}")
            played = 0.0
        time.sleep(1)
        if conf and playing():
            played += 1


def restore():
    """At boot: the meters start by themselves; bring back a visualiser if one was last chosen."""
    if active("rpf-slideshow"):
        return
    k = (read_lines(CURRENT) or [""])[0]
    st = State()
    it = st.by_key.get(k)
    if it and it.kind != "meter":
        write_lines(VIS_CURRENT, [it.key])
        ctl("restart", "rpf-vis")


# ---------------------------------------------------------------- install-time setup

def setup():
    """Run by install.sh: create the hidden list and carry over choices from version 2."""
    st_all = catalogue()
    keys = {it.key for it in st_all}
    meter_hidden = path("meter_hidden.txt")
    msgs = []
    if not os.path.exists(HIDDEN):
        defaults = read_lines(DEFAULT_HIDDEN)
        if os.path.exists(meter_hidden):            # upgrading from version 2
            meter_keys = {it.key for it in st_all if it.kind == "meter"}
            vis_hidden = path("vis_hidden.txt")
            vis = read_lines(vis_hidden) if os.path.exists(vis_hidden) else [k for k in defaults if k not in meter_keys]
            merged = unique(read_lines(meter_hidden) + vis)
            write_lines(HIDDEN, merged)
            msgs.append(f"Kept your hidden meters and visualisers ({len(merged)} hidden).")
        else:
            write_lines(HIDDEN, defaults)
            msgs.append("Created the default list.")
    if not os.path.exists(CURRENT):
        vis_cur = (read_lines(VIS_CURRENT) or [""])[0]
        if active("rpf-vis") and vis_cur in keys:
            k = vis_cur
        else:
            k = f"{peppy_value('meter.folder')}/{peppy_value('meter')}"
        write_lines(CURRENT, [k])
    old = path("meter_slideshow.conf")
    if os.path.exists(old) and not os.path.exists(SLIDESHOW):
        mins = (read_lines(old) or ["10"])[0].strip()
        mins = mins if mins.isdigit() and int(mins) >= 1 else "10"
        hidden = set(read_lines(HIDDEN))
        meters = [it.key for it in st_all if it.kind == "meter" and it.key not in hidden]
        conf = {"time": f"{mins}m", "shuffle": True, "name": "meters", "items": meters}
        os.makedirs(LOOPS, exist_ok=True)
        if not os.path.exists(loop_path("meters")):
            write_loop(loop_path("meters"), dict(conf, name=""))
        write_loop(SLIDESHOW, conf)
        msgs.append(f"Your meter slideshow is now the saved loop 'meters' (every {mins}m, shuffled).")
    for m in msgs:
        print(f"    {m}")


# ---------------------------------------------------------------- main

def main(argv):
    cmd = argv[0] if argv else ""
    args = argv[1:]
    if cmd in ("-h", "--help", "help"):
        print(HELP.format(version=version(), dir=DIR))
        return
    if cmd in ("-V", "--version", "version"):
        print(f"NeedleLight {version()}")
        return
    if cmd == "_loop":
        return run_loop()
    if cmd == "_restore":
        return restore()
    if cmd == "_setup":
        return setup()
    if cmd == "_loops":
        print("\n".join(saved_loops()))
        return
    if cmd.startswith("-") and not cmd[1:].isdigit():
        die(f"ndl: unknown option '{cmd}'. Try 'ndl -h'.")

    st = State()
    if not st.all:
        die(f"Nothing to show: no meters or visualisers found in {DIR}. Run install.sh again.")
    if cmd == "":
        print_list(st, st.shown)
    elif cmd == "all":
        print_list(st, st.all, show_hidden=True)
    elif cmd == "hide":
        cmd_hide(st, args)
    elif cmd == "unhide":
        cmd_unhide(st, args)
    elif cmd == "keep":
        cmd_keep(st, args)
    elif cmd == "reset":
        cmd_reset(st)
    elif cmd in ("next", "prev", "random"):
        cmd_step(st, cmd)
    elif cmd == "slideshow":
        cmd_slideshow(st, args)
    elif cmd == "strip":
        cmd_strip(st, args)
    elif cmd == "shift":
        cmd_shift(st, args)
    else:
        want = " ".join(argv).strip()
        if re.match(r"^\d+$", want):
            n = int(want)
            if not 1 <= n <= len(st.shown):
                die(f"No item {n} in your list (1-{len(st.shown)}).")
            it = st.shown[n - 1]
        elif re.match(r"^[\d,\s-]+$", want):
            die("Choose one item at a time: ndl N   (a list of numbers is for hide, keep or slideshow)")
        else:
            it = find_by_name(st, want)
        show(it)
        print(f"Now showing: {st.label(it)}")


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except KeyboardInterrupt:
        sys.exit(130)
    except BrokenPipeError:
        pass
