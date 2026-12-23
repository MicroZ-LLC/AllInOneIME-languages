#!/usr/bin/env python3
"""Prints the one time that the files made for a pack version get, for `touch -t` with TZ=UTC. So two builds are equal.

  pack-time.py VERSION

Every version has another time. Rime builds a schema again on people's machines only when the time of a file is another
one than before, so a file that changed must never keep its time.
"""
import sys
import time

import entries

if len(sys.argv) != 2 or not entries.is_version(sys.argv[1]):
    print(__doc__, file=sys.stderr)
    sys.exit(2)
major, minor, patch, fourth = entries.number(sys.argv[1])
# 2026-01-01, and two seconds or more for each step.
seconds = 1767225600 + ((major * 100 + minor) * 1000 + patch) * 20 + fourth * 2
print(time.strftime("%Y%m%d%H%M.%S", time.gmtime(seconds)))
