"""Post time of TikTok videos from their IDs (the top 32 bits of the ID are the Unix time in seconds).

Usage: python tiktok_date.py <id or link> [<id or link> ...]
Prints: id<TAB>UTC time
"""

import re
import sys
from datetime import datetime, timezone

for arg in sys.argv[1:]:
    m = re.search(r"(\d{15,})", arg)
    if not m:
        print(f"{arg}\tno id")
        continue
    vid = int(m.group(1))
    print(f"{vid}\t{datetime.fromtimestamp(vid >> 32, timezone.utc):%Y-%m-%d %H:%M} UTC")
