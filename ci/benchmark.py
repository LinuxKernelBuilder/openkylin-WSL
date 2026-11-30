"""Measure three compression levels on identical uncompressed input and two workers."""
import json
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

source = Path(sys.argv[1])
rows = []
with tempfile.TemporaryFile() as out:
    for level in (1, 6, 9):
        times = []
        for _ in range(3):
            out.seek(0)
            out.truncate()
            start = time.monotonic()
            subprocess.run(["pigz", "-n", "-p", "2", f"-{level}", "-c", source],
                           stdout=out, check=True)
            times.append(round(time.monotonic() - start, 3))
        rows.append({"level": level, "workers": 2, "compressed_bytes": out.tell(),
                     "seconds": times, "median_seconds": statistics.median(times)})
print(json.dumps({"input_bytes": source.stat().st_size, "samples": rows}, indent=2))
