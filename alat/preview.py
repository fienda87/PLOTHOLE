"""Preview live OAK-D Lite: RGB + depth (colormap) di jendela OpenCV.

Jalankan: python preview.py
Tekan q di jendela untuk berhenti.
"""
import os
import time

import cv2
import numpy as np

from capture import DEFAULT_CONFIG, build_pipeline, load_config

cfg = load_config(DEFAULT_CONFIG)
p, depth_out, rgb_out = build_pipeline(cfg)
dq = depth_out.createOutputQueue(maxSize=8, blocking=False)
rq = rgb_out.createOutputQueue(maxSize=4, blocking=False)

p.start()
time.sleep(float(cfg.get("settle_s", 2.0)))
while True:
    d = dq.tryGet()
    if d is not None:
        mm = np.array(d.getFrame(), dtype=np.float32)
        valid = mm > 0
        mm[~valid] = np.nan
        lo, hi = 300.0, 3000.0  # rentang tampil (mm)
        norm = np.clip((mm - lo) / (hi - lo), 0, 1)
        depth_u8 = (np.nan_to_num(norm, nan=0) * 255).astype(np.uint8)
        cv2.imshow("depth", cv2.applyColorMap(depth_u8, cv2.COLORMAP_JET))
    r = rq.tryGet()
    if r is not None:
        cv2.imshow("rgb", r.getCvFrame())
    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

cv2.destroyAllWindows()
# Bug DepthAI Windows: close native saat streaming -> crash dump. Lewati cleanup.
os._exit(0)