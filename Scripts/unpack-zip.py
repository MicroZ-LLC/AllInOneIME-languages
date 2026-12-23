#!/usr/bin/env python3
"""Unpacks a zip into a folder and gives every file the time the zip has for it, read as UTC on every machine.

  unpack-zip.py ZIP FOLDER
"""
import calendar
import os
import stat
import sys
import zipfile

if len(sys.argv) != 3:
    print(__doc__, file=sys.stderr)
    sys.exit(2)
with zipfile.ZipFile(sys.argv[1]) as archive:
    for item in archive.infolist():
        if stat.S_ISLNK(item.external_attr >> 16):
            sys.exit("error: %s has a link: %s" % (sys.argv[1], item.filename))
        if item.filename.startswith("/") or ".." in item.filename.split("/"):
            sys.exit("error: %s has a file outside its folder: %s" % (sys.argv[1], item.filename))
        path = archive.extract(item, sys.argv[2])
        if not item.is_dir():
            seconds = calendar.timegm(item.date_time + (0, 0, 0))
            os.utime(path, (seconds, seconds))
