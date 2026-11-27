# OV9281 exposure control: read-back and units (27 Nov 2026)

## Done
- The V4L2 exposure and analogue-gain controls are read back when the capture opens; the values are in the run summary (`v4l2_ctrl_readback_at_start`) and the console line "V4L2 controls read back". Measured: exposure 681, analogue_gain 100 (the driver defaults, 26-27 Nov).
- `scripts/track_view.py --exposure-ctrl N --analogue-gain-ctrl G` sets the raw control values before capture; the values requested and read back are both in the summary.
- Control ids (from v4l2-ctl): exposure 0x00980911, analogue_gain 0x009e0903. ioctl numbers checked against the kernel header (tests/test_v4l2_controls.py).

## NOT verified (units)
- The unit of the `exposure` value is NOT known. Its range is 1 to 65523 (control default 681). The frame period at 1280x800 GREY is 12.5 ms, so if the unit were microseconds the control's range would exceed the frame time; that is a hint, not a proof. The unit may be sensor lines.
- Flight needs a short exposure (2-4 ms). Do NOT use `--exposure-ctrl` for flight until the units are verified.

## How to verify on the camera (operator, nothing else running)
1. Mains-flicker method: point the camera at a lamp on mains power (India: 50 Hz mains, so the light flickers at 100 Hz, period 10 ms) with no other light. Mean brightness of frames then oscillates with the exposure time; the modulation is smallest when the exposure is a multiple of 10 ms.
2. Sweep the control (for example 100, 200, 400, ..., 4000) and record the frame-to-frame brightness modulation of 60 frames each. The control value where the modulation is minimal near the multiples of 10 ms gives the scale: value per millisecond.
3. A flicker-free LED lamp will not show this; use a mains incandescent or fluorescent lamp.
4. Record the result (scale, lamp type, date) before any flight use.
