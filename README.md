# NeedleLight

Classic VU meters, spectrum analysers and hi-fi scopes and analysers, on a TV or monitor, following whatever Roon is playing, with the track, artist, album, progress and cover art alongside, and the album art filling the screen when you pause.

It runs on a Raspberry Pi 4 behind the screen. The needles and bars move with the **actual analogue output of your DAC**, so they show exactly what you hear, whatever the source and whatever DSP, upsampling or HQPlayer processing sits in between. The track details come from Roon through a small Roon extension.

<img src="images/meters-berlant.jpg" width="640" alt="Berlant VU meters with the now-playing strip underneath" />

<img src="images/hybrid-free.jpg" width="640" alt="One of Gelo5's meter + spectrum designs, with its own boxes for the cover art, time, format and track" />

<img src="images/spectrum-aurora.jpg" width="640" alt="Spectrum analyser with the now-playing strip underneath" />

<img src="images/hifi-gos.jpg" width="640" alt="GOS: goniometer, oscilloscope and spectrum" />

<img src="images/hifi-nrs.jpg" width="640" alt="NRS: the note wheel naming the chord and key, a ridgeline and a spectrum" />

<sub>The format badge in these photos is the HQPlayer logo, a trademark of Signalyst, shown on the owner's own screen to indicate what is being sent to the DAC. It is not part of this project: the badge is a picture each user supplies.</sub>

<img src="images/meters-luxman-radio.jpg" width="640" alt="Power meters while playing internet radio" />

<img src="images/paused.jpg" width="640" alt="Paused: large cover art" />

NeedleLight was called Roon PeppyMeter Frame until version 3. [Upgrading from version 2](#upgrading-from-version-2) explains what changes.

## Features

- **One list, four kinds of display**, chosen with the `ndl` command:
  - **Meters**: dozens of VU and power meter designs by Gelo5 and balbuze, driven by [PeppyMeter](https://github.com/project-owner/PeppyMeter) and redrawn 60 times a second.
  - **Meters with spectrum**: twenty of Gelo5's designs with needles and a spectrum analyser together.
  - **Spectrum**: dancing frequency bars, built on [PeppySpectrum](https://github.com/project-owner/PeppySpectrum).
  - **Scopes and analysers**: an oscilloscope, a goniometer, a waterfall, a ridgeline, a note wheel that names the chords and key being played, and two combined screens, GOS and NRS.
- **Your own short list**: hide what you don't use; everything stays one command away.
- **Slideshows**: a loop of your chosen items, changing every few seconds, minutes or hours while music plays. Save loops by name and start them again with one word.
- **Now playing** strip: title, artist, album, a progress bar with elapsed/total time (hidden for internet radio and other streams without a length), and cover art.
- **Paused**: the display gives way to large cover art. **Stopped**: the display stays, and the strip clears.
- **Format badge** (optional): a small picture and text of your choice beside the cover art, for example your upsampler's logo and what your DAC is being sent.
- **Starts by itself** at power-on, finds your Roon Core automatically, and comes back to what you last chose.
- Everything that changes all the time lives in memory, not on the SD card.

## What you need

| | Tested with | Notes |
|---|---|---|
| Raspberry Pi | Pi 4 Model B, 1 GB | The meters use about a third of one core; the busiest analysers about four fifths of one. The Pi 4 has four. |
| Operating system | Raspberry Pi OS Lite 64-bit (Debian 13 "trixie") | No desktop needed. |
| USB audio capture | Behringer UCA222 | Any USB line-in that Linux recognises should work. |
| A second analogue output | DAC with both XLR and RCA outputs | NeedleLight needs its own line-level feed: a spare DAC output, a preamp's tape/record out, or a splitter. |
| Screen | Samsung Frame TV, 1920x1080 | Any HDMI screen. |
| Roon | Roon 2.x | The extension follows one zone. |

## How it works

```
 DAC analogue out ──> USB capture ──> audio hub ──> levels ───> meters (PeppyMeter) ──────────┐
                                                ├─> spectrum ─> spectrum bars (PeppySpectrum) ├─> HDMI
                                                └─> sound ────> scopes and analysers ─────────┤
 Roon Core ──> Roon extension ──> now-playing info + art (in RAM) ──> strip, paused screen ───┘
```

Services on the Pi:

| Service | Program | Job |
|---|---|---|
| `rpf-audio` | `vis_audio_hub.py` | Reads the capture device once and feeds whichever display is on: peak levels for the meters, spectrum data for the bars, the sound itself for the scopes and analysers |
| `rpf-roon` | `roon_bridge.py` | The Roon extension: follows your zone, saves title, artist, album, position and art |
| `rpf-display` | `frame_display.py` | The meters: PeppyMeter (unmodified) with the now-playing strip drawn on top |
| `rpf-vis` | `vis_spectrum_display.py` | Everything else in the list. It and `rpf-display` stop each other, since only one program can drive the screen |
| `rpf-restore` | `ndl` | At start-up, brings back a visualiser if one was last chosen |
| `rpf-slideshow` | `ndl` | Runs only while a slideshow is on |

The service names come from the project's old name. They are only seen in the troubleshooting commands below.

## Installing

### 1. Prepare the Pi

1. Use [Raspberry Pi Imager](https://www.raspberrypi.com/software/) to put **Raspberry Pi OS Lite (64-bit)** on a microSD card. In its settings, choose a username and password, turn on **SSH**, and set up Wi-Fi if you're not using Ethernet (Ethernet is recommended).
2. Connect the Pi's HDMI port nearest the power socket (HDMI 0) to the screen, plug in the USB capture device, and run a cable from your DAC's spare analogue output to the capture device's input.
3. Start the Pi and log in over SSH.

### 2. Download and install

Paste each of these two lines on its own, and press Enter after each. (Each is a single line on purpose: when a multi-line paste reaches `sudo`, the lines after it can be swallowed.)

```
sudo apt update && sudo apt install -y git
```
```
git clone https://github.com/SoftCox-Developments/needlelight.git && cd needlelight && bash install.sh
```

The installer takes several minutes the first time. It:

1. Offers to stop any existing `peppymeter` service, so two copies don't fight over the screen.
2. Installs the system packages it needs: Python tools, ALSA, the DejaVu font, Debian's pygame and the Pi's graphics libraries.
3. Downloads [PeppyMeter](https://github.com/project-owner/PeppyMeter), the [meter skin collection](https://github.com/balbuze/Meter-peppymeter) and [PeppySpectrum](https://github.com/project-owner/PeppySpectrum) from their own GitHub pages. None of them is included in this project.
4. Sets up a private Python environment in `venv/`. If the connection is patchy you may see orange "Retrying" warnings here; they mean a download was interrupted and is being tried again, so let it carry on.
5. Creates `settings.conf`, and fills in your capture device if it finds exactly one.
6. Points PeppyMeter at the skins, the screen size and the audio pipe (keeping a copy of its original `config.txt`).
7. Makes the spectrum skins, and downloads Gelo5's meter + spectrum designs (about 30 MB) and the digital-clock font they use.
8. Installs the `ndl` command (with Tab completion) and the services, and a sudoers rule that lets `ndl` switch the display without a password. If a different program called `ndl` is already in `/usr/local/bin`, the installer stops rather than replace it.
9. Offers to fix the HDMI output at 1920x1080, 60 Hz. Without this, many TVs end up at 4K/30 Hz.
10. Starts everything.
11. Connects to Roon: it asks you to enable the extension in Roon, then lists your zones so you can choose the one to follow, by number.

### 3. Connect to Roon

The installer's last step does this with you. When it asks, open Roon's **Settings > Extensions** and click **Enable** next to **NeedleLight**. It then lists your Roon zones: type the number of the one to follow.

If you skipped that step, or want to follow a different zone later, the easiest way is to run the installer again: it's safe to repeat, keeps your settings, and offers the list of zones again whenever no zone is set. To change to a different zone, first clear the old one (leave `zone =` empty in `settings.conf`), then run `bash install.sh`.

Or set it by hand:

1. Make sure **NeedleLight** is enabled in Roon's **Settings > Extensions**.
2. List the zones it can see:
   ```
   journalctl -u rpf-roon -n 20 --no-pager
   ```
3. Put the name, exactly as Roon shows it, in `settings.conf` (`nano settings.conf`, then save with Ctrl+O, Enter, Ctrl+X):
   ```
   [roon]
   zone = Living Room
   ```
   then restart the extension:
   ```
   sudo systemctl restart rpf-roon
   ```

If you let the installer set the HDMI mode, reboot once: `sudo reboot`.

Play something, and the meters and track details should appear. `ndl` lists everything else.

### Upgrading from version 2

Version 2 was called Roon PeppyMeter Frame and had two commands, `meter` and `vis`. To upgrade, go to its folder, fetch version 3 and run the installer:

```
cd ~/roon-peppymeter-frame && git pull && bash install.sh
```

The installer:

- replaces `meter` and `vis` with `ndl`, merging the two lists into one;
- keeps the meters and visualisers you had hidden, hidden;
- turns a meter slideshow into a saved loop called `meters` (start it with `ndl slideshow meters`);
- installs the visualisers if you hadn't added them (they were optional in version 2: `vis_install.sh` and `vis_uninstall.sh` are no longer needed);
- renames the extension in Roon to NeedleLight, unless you had chosen your own name. Roon keeps it enabled.

Your folder keeps its old name, and nothing else changes. The old GitHub address forwards to the new one.

## Choosing what's on screen: the `ndl` command

```
ndl                   list your items, numbered; * marks the one on screen
ndl 15                show number 15
ndl "Note wheel"      show an item by name
ndl next / prev       step through the list
ndl random            pick one at random
ndl -h                everything else
```

`ndl` on its own shows the list under four headings:

```
NeedleLight - on screen: Note wheel
Meters
     1  McIntosh Hybrid       720
     2  NAD HD                720
     ...
Meters with spectrum
     9  Free S+M             1080
     ...
Spectrum
    15  Aurora 48             720
     ...
Scopes and analysers
    18  Oscilloscope
     ...
 *  22  Note wheel
     ...

24 shown, 89 hidden - 'ndl all' lists everything.   Help: ndl -h
```

The number on the right is the design's height. Several meter designs come in more than one size, and the shorter ones leave room for the now-playing strip underneath. Where two items share a name, add the size to choose by name, e.g. `ndl "Naim 720"`.

Each switch restarts the display, so the screen blanks for a second or two.

### Your list

The full list has more than a hundred items, so `ndl` shows a shorter list of your own, and `ndl all` shows everything with the hidden ones marked.

```
ndl hide 20-40        hide items 20 to 40 (ndl hide on its own: the one on screen)
ndl unhide 57         bring back item 57 of 'ndl all'
ndl keep 1,4 9-12 60  keep only these items of 'ndl all'; hide the rest
ndl reset             back to the default list
```

Numbers can be written singly, with commas, as ranges, or mixed: `2,3 7 9-12`. `hide` uses the numbers in your list; `unhide` and `keep` use the numbers in `ndl all`, since that's where hidden items appear. Hiding changes the numbers, so run `ndl` again before hiding more by number. Nothing is ever deleted: hidden items can still be chosen by name, and `ndl all` always lists them. New items in later versions appear in your list automatically.

### Slideshows

```
ndl slideshow 1m 2,3,7,9-12               show items 2, 3, 7 and 9 to 12 in turn, a minute each
ndl slideshow 30s 1-20 --shuffle          the first twenty, 30 seconds each, in random order
ndl slideshow 5m                          your whole list, five minutes each
ndl slideshow 1m 2,3,7 --save evening     start a loop and save it as "evening"
ndl slideshow evening                     start the saved loop "evening"
ndl slideshow evening 2m                  the same loop, two minutes each this time
ndl slideshow                             what's running, and your saved loops
ndl slideshow off                         stop
ndl slideshow --delete evening            delete a saved loop
```

- The time is a number with `s`, `m` or `h`: `30s`, `1m`, `90s`, `2h`. The shortest is 10 seconds.
- The slideshow only counts time while Roon is playing. When the music stops it holds where it is, and carries on when the music does.
- Items play in the order you give them, and a number can appear more than once. `-s` or `--shuffle` plays them in random order instead.
- Choosing an item by hand (`ndl 5`, `next`, `random`) stops the slideshow.
- A loop remembers its items by name, not number, so hiding or unhiding things later doesn't change it. Saved loops are plain text files in `ndl_loops/`.
- A slideshow keeps going after a restart of the Pi.

### Adjusting what's on screen

```
ndl strip dim         darken the background behind the track details: clear, dim or black
ndl strip off         visualisers only: no strip, the whole screen for the picture
ndl shift -250        meters only: move the design up 250 pixels (ndl shift 0 puts it back)
```

Both are remembered for each item, so they're there again after a switch, a slideshow change or a restart.

- **Full-screen meter designs** (1080) fill the whole screen, so the track details sit over the lower part of the picture. Try `ndl shift -250` to lift the design and free a clean strip at the bottom. Values like `-300` or more give a taller strip with bigger text. For designs too pretty to move, `ndl strip dim` or `ndl strip black` keeps the text readable instead.
- **Shorter meter designs** (720, 515 and 480) sit at the top of the screen with the track details below them.

## What's in the list

### Meters

Gelo5's BASIC sets and balbuze's circular and linear designs, from the [PeppyMeter skin collection](https://github.com/balbuze/Meter-peppymeter), at 1920x1080, 1920x720, 1920x515 and 1920x480. The folders included are listed in `meter_folders.txt`; other 1920-wide folders from the collection can be added there.

### Meters with spectrum

Twenty full-screen designs by Gelo5, made for the PeppyMeter screensaver plugin for Volumio, with needles and a spectrum analyser together. They don't use the now-playing strip: each design has its own places for the cover art, title, artist, album and a digital time display, plus two small boxes that on Volumio show the file format and resolution. Roon doesn't pass those on, so here:

| Box | Shows |
|-----|-------|
| Time | time remaining for tracks (`time_display = elapsed` for elapsed time); the time of day (24 hour) for radio and anything else without a length |
| Format badge | a picture of your choice: `format_image` in `settings.conf` |
| Resolution | a text of your choice: `format_text` in `settings.conf`, for example what your DAC is being sent |

Both boxes stay empty until you set them (see [Format badge](#format-badge)). `ndl strip` and `ndl shift` don't apply to these designs.

### Spectrum

Seven looks, from 20 wide bars to 96 fine ones, some with falling peak markers. The 720 versions leave room for the strip underneath; the 1080 versions fill the whole screen and are hidden in the default list, since with the strip over them they are the same looks with the bars partly covered.

### Scopes and analysers

Drawn from the sound itself:

| Item | What it shows |
|------|---------------|
| Oscilloscope | the waveform of the left and right channels |
| Goniometer | the stereo image: mono is a vertical line, wide stereo fills out, out-of-phase sound lies sideways. The PHASE meter beside it reads +1 for mono, 0 for unrelated channels, below 0 for out of phase |
| GOS | Goniometer, Oscilloscope and Spectrum on one screen: the goniometer on the left, the two scope traces top right, and below them a 24-bar spectrum coloured like a level meter (green, yellow from -5 dB, orange from -3 dB, red from 0 dB) with falling peak markers |
| Waterfall | the spectrum scrolling right to left: pitch from bottom to top, brightness is loudness |
| Note wheel | the harmony: the twelve notes round the circle of fifths, lit as they sound, in rings from bass (inside) to treble (outside), with the chord and key named beside it and a trail showing where the harmony has been |
| Ridgeline | the last few seconds of the spectrum as a range of hills, each line a moment, the newest at the front, coloured like the GOS spectrum. Silence leaves the screen black |
| NRS | Note wheel, Ridgeline and Spectrum together, laid out like GOS |

They sit above the now-playing strip; `ndl strip off` gives them the whole screen. Nothing adjusts itself to the music: a quiet recording looks quiet. If the traces or spectra sit too low or too high on your music, change `hifi_gain_db` (see [Settings](#settings)).

The note wheel works out notes, chords and key from the sound alone, with no access to the score, so it is a good guess rather than a transcription. It does best with clear harmony, such as solo piano or guitar, and gets busier with dense mixes and drums.

## Format badge

When `format_image` or `format_text` is set in `settings.conf`, the now-playing strip shows the picture with the text centred under it, level with the bottom of the cover art. This applies to everything with a strip. The meter + spectrum designs show them in their own badge and resolution boxes.

```
[vis]
format_image = my_badge.png
format_text = DSD 1024
```

`format_image` is a PNG or JPEG, either a full path or a file name in the install folder. A square picture of 256 pixels or so with a transparent background works well. The picture is your own choice and stays on your Pi; nothing is downloaded or included. If you use a product's logo (the photos above show the HQPlayer logo, a trademark of Signalyst), it remains its owner's trademark. Choose the item again (`ndl N`) to see a change.

## Settings

Everything you might need to change is in `settings.conf`, with comments explaining each line. The main ones:

| Setting | Default | |
|---|---|---|
| `[roon] zone` | (empty) | The Roon zone to follow |
| `[roon] core_ip` | (empty) | Leave empty to find the Core automatically; set it if discovery doesn't work on your network |
| `[roon] extension_name` | NeedleLight | The name shown in Roon |
| `[audio] device` | (set by installer) | e.g. `plughw:CARD=CODEC,DEV=0`; list devices with `arecord -l` |
| `[display] width`, `height` | 1920, 1080 | Screen size |
| `[display] dim_level` | 150 | How dark `ndl strip dim` is (0-255, higher is darker) |

After a change, restart the part concerned: `sudo systemctl restart rpf-roon`, `rpf-audio` or `rpf-display`.

The visualisers have an optional `[vis]` section. Leave out anything you don't want to change; the defaults are:

```
[vis]
spectrum_fps = 60          # spectrum frames sent per second
analysis_fps = 30          # times per second the audio is re-analysed
display_fps = 30           # screen updates per second
fft_size = 4096            # samples analysed per frame
freq_low = 40              # Hz, first bar
freq_high = 16000          # Hz, last bar
db_floor = -60             # level drawn as an empty bar (dB below full scale)
db_top = -12               # level drawn as a full bar
tilt_db_per_octave = 3     # lifts treble, lowers bass, around 1 kHz
gain_db = 0                # raise or lower all bars
attack = 0.7               # 0-1, how fast bars rise
fall_time = 0.5            # seconds for a full bar to fall
format_image =             # format badge picture (see Format badge)
format_text =              # format text
time_display = remaining   # meter + spectrum designs: remaining or elapsed
hifi_gain_db = 0           # scopes and analysers: enlarge (+) or shrink (-) the picture of the signal
scope_ms = 20              # oscilloscope: milliseconds of sound across the screen
gonio_decay = 0.86         # goniometer: how much glow survives each frame (0.3 - 0.98)
waterfall_seconds = 12     # waterfall: seconds of sound across the screen
ridge_lines = 32           # ridgeline: how many lines stand in the range
ridge_seconds = 3.2        # ridgeline: seconds of sound from the front line to the back
ridge_colours = height     # ridgeline: height = colours spread over the hills; meter = the GOS dB scale
wheel_trail_seconds = 10   # note wheel: seconds of harmony the trail shows
wheel_key_seconds = 4      # note wheel: seconds of music the key is judged over
wheel_rings = yes          # note wheel: rings by register (yes) or one block per note (no)
wheel_note_floor = 0.3     # note wheel: notes weaker than this share of the strongest stay dark (0 - 0.8)
wheel_smoothing = 0.35     # note wheel: seconds the lit notes take to follow the music
wheel_chord_smoothing = 0.5   # note wheel: seconds of music each chord is judged on
wheel_chord_hold = 0.13    # note wheel: seconds a new chord must hold before it is named
wheel_chords = full        # note wheel: full = 18 chord types (sus, 6, 9, dim, aug ...); basic = the first five
wheel_other_notes = 0.5    # note wheel: brightness of notes outside the named chord (1 = same as chord notes)
wheel_glow = 0.36          # note wheel: the even glow of every sounding note (0 = none)
wheel_chord_match = 0.8    # note wheel: how closely the notes must fit a chord to name it (0.5 - 0.95)
wheel_log = no             # note wheel: yes = write each chord and key change to the journal
```

After a change: `sudo systemctl restart rpf-audio`, then choose the item again (`ndl N`). If the bars sit too low or hit the top on your music, change `gain_db` first.

### Your own spectrum skins

`vis_skins/<WIDTH>x<HEIGHT>-anything/spectrum.txt` in PeppySpectrum's format, one `[section]` per skin. Add `rpf.bars = N` for the number of bars; without it the display fits as many as the skin's bar width allows. `vis_make_skins.py` rewrites only its own two folders.

## Troubleshooting

Each service writes a log. These show the latest lines:

```
journalctl -u rpf-audio -n 20 --no-pager
journalctl -u rpf-roon -n 20 --no-pager
journalctl -u rpf-display -n 20 --no-pager
journalctl -u rpf-vis -n 20 --no-pager
journalctl -u rpf-slideshow -n 20 --no-pager
```

**The needles don't move.** Check the audio is reaching the Pi. Stop the display, run a 10-second level test with music playing, then start them again:
```
sudo systemctl stop rpf-display rpf-vis rpf-audio; arecord -D plughw:CARD=CODEC,DEV=0 -f S16_LE -r 44100 -c 2 -d 10 -V stereo /dev/null; sudo systemctl start rpf-audio rpf-display
```
(Use your own device name from `settings.conf`.) The text meter should swing with the music. If it doesn't, check the cable and that the DAC output is live. If the level is very low, check whether volume is being reduced digitally before the DAC.

**No track details.** Check the extension is enabled in Roon and the zone name in `settings.conf` matches exactly. The `rpf-roon` log lists the zones it can see.

**The extension doesn't appear in Roon.** Automatic discovery may be blocked on your network. Set `core_ip` in `settings.conf` to your Roon Core's address and restart `rpf-roon`.

**The picture is the wrong size or blurry.** Check the HDMI mode: `cat /sys/class/graphics/fb0/virtual_size` should say `1920,1080`. Your TV's info screen should report 1080p at 60 Hz.

**Checking the Pi is comfortable:**
```
ps -o pid,pcpu,rss,etime,cmd -C python
vcgencmd measure_temp; vcgencmd get_throttled
```
`throttled=0x0` means the Pi has never slowed down for heat or power.

## Notes from the field

A few things worth knowing if you build on this:

- **PeppyMeter's pipe reader has a speed limit.** It reads one record, pauses for a tenth of its polling interval, and repeats until the pipe is empty. Feed it much faster than it can drain (a few hundred records a second at 60 fps) and it never gets to the end, so the needles freeze. Feed it slower than it polls and it reads an empty pipe as silence, so the needles dip. The audio hub sends 120 peak readings a second for PeppyMeter's 60 polls.
- **PeppyMeter takes the screen size from the skin folder's name**, so a `1920x720-...` folder would otherwise open a 1920x720 screen. This project sets the size from `settings.conf` instead.
- **Pasting multi-line commands into an SSH window** can go wrong whenever a line uses `sudo`: the lines pasted after it can be swallowed, even when no password is asked for. Put the commands on one line joined with `&&`, or wrap a block in `{ ... }`.
- **Don't keep service files in `/dev/shm`.** It looks like the ideal RAM folder, but systemd-logind empties a user's files there when that user's last login session ends, so the now-playing info vanished as soon as the SSH window closed. This project uses `/run/roon-peppymeter-frame`, created by systemd for the Roon bridge.
- **Use Debian's pygame on a headless Pi.** The pygame from the Python package site bundles its own SDL without KMS/DRM support, so it can't draw to the screen without a desktop ("kmsdrm not available"). Debian's `python3-pygame` uses the system SDL, which can. SDL then needs the EGL/GLES libraries and should be told to use OpenGL ES (`SDL_RENDER_DRIVER=opengles2`); left to itself it may pick desktop OpenGL, which Raspberry Pi OS Lite doesn't have, and the screen stays black with no error.
- **Roon's extension API doesn't share the waveform** shown in Roon's seek bar, so the progress bar is a plain line.

## Uninstalling

```
bash uninstall.sh
```

This removes the services, the `ndl` command and the sudoers rule. It leaves this folder and the HDMI setting alone (see the script's message for where those are), and you can remove the extension in Roon's settings.

## Credits and licence

This project stands on the work of others. See [CREDITS.md](CREDITS.md).

Copyright (C) 2026 Andrew Cox (SoftCox Developments).

This program is free software: you can redistribute it and/or modify it under the terms of the GNU General Public License as published by the Free Software Foundation, either version 3 of the License, or (at your option) any later version. It is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See [LICENSE](LICENSE).

Roon is a trademark of Roon Labs LLC. This project is not affiliated with or endorsed by Roon Labs.

HQPlayer and the HQPlayer logo are trademarks of Signalyst. This project is not affiliated with or endorsed by Signalyst.
