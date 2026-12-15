"""Suap kamera OAK-D Lite ke DepthAI Viewer (Luxonis/Rerun) yang sudah jalan.

Prasyarat: viewer sudah jalan di port 9876:
    python -m depthai_viewer --port 9876

Lalu (kamera tercolok):
    python viewer_feed.py
Tekan Ctrl+C untuk berhenti (viewer tetap hidup).
"""
import time

import numpy as np

import depthai_viewer as dv

from capture import DEFAULT_CONFIG, build_pipeline, load_config

dv.init("oak_feed", spawn=False)
dv.connect("127.0.0.1:9876")

cfg = load_config(DEFAULT_CONFIG)
p, depth_out, rgb_out = build_pipeline(cfg)
dq = depth_out.createOutputQueue(maxSize=8, blocking=False)
rq = rgb_out.createOutputQueue(maxSize=4, blocking=False)

p.start()
time.sleep(float(cfg.get("settle_s", 2.0)))
try:
    while True:
        d = dq.tryGet()
        if d is not None:
            mm = np.array(d.getFrame(), dtype=np.float32)
            m = mm / 1000.0
            m[mm == 0] = np.nan
            dv.log_depth_image("camera/depth", m, meter=1.0)
        r = rq.tryGet()
        if r is not None:
            dv.log_image("camera/rgb", r.getCvFrame())
        time.sleep(0.01)
except KeyboardInterrupt:
    pass
finally:
    import os
    os._exit(0)  # hindari crash close DepthAI di Windows
