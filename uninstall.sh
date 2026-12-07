#!/bin/bash
# NeedleLight - uninstaller
#
# Copyright (C) 2026 Andrew Cox (SoftCox Developments)
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Removes the services, the ndl command, its Tab completion and the sudoers rule. Leaves
# this folder (settings, skins, PeppyMeter, PeppySpectrum, Roon pairing) and the HDMI
# setting in cmdline.txt alone, so you can delete or keep them as you like.

set -u
echo "Removing NeedleLight's services and the ndl command..."
sudo systemctl disable --now rpf-slideshow rpf-restore rpf-vis rpf-display rpf-audio rpf-roon 2>/dev/null
sudo rm -f /etc/systemd/system/rpf-{audio,roon,display,vis,restore,slideshow}.service
sudo rm -f /etc/systemd/system/rpf-audio.service.d/vis.conf
sudo rmdir /etc/systemd/system/rpf-audio.service.d 2>/dev/null
grep -qs NeedleLight /usr/local/bin/ndl && sudo rm -f /usr/local/bin/ndl
sudo rm -f /etc/bash_completion.d/ndl /etc/sudoers.d/roon-peppymeter-frame /etc/sudoers.d/roon-peppymeter-frame-vis
sudo systemctl daemon-reload
echo "Done. Remember to remove the extension in Roon > Settings > Extensions."
echo "To remove everything else, delete this folder. The HDMI mode setting, if added,"
echo "is in /boot/firmware/cmdline.txt (backup: cmdline.txt.rpf-backup)."
