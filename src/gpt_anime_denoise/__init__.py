"""Remove GPT-flavoured noise from anime images."""

import os

# AMD ROCm: by default MIOpen benchmarks every convolution algorithm the first time it meets a new input size,
# single-threaded on the CPU while the GPU sits idle. On an RX 7700 XT that is ~90 s per new image size for the
# ESRGAN layers. FAST picks a kernel by heuristics instead (~0.3 s); each pass is a few ms slower, which is noise
# next to that. Must be set before torch loads MIOpen; has no effect on NVIDIA or CPU. An explicit value wins.
os.environ.setdefault("MIOPEN_FIND_MODE", "FAST")

__version__ = "0.1.0"
