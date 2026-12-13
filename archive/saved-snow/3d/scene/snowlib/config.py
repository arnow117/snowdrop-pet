"""Shared, Blender-free constants for the 3D snow diorama.

Keeping the layout numbers in one module means the build script and the
render script can never disagree about where the camera is, which frame is
the front view, or which frames carry the sleeping and wishing poses.
"""

from __future__ import annotations

# --- camera ---------------------------------------------------------------
CAMERA_RADIUS = 7.74          # distance from the camera arc centre to the subject
CAMERA_HEIGHT = 1.05          # eye height above the sill surface
CAMERA_TARGET = (0.0, -0.05, 0.95)
CAMERA_LENS = 65.0            # mm on a 36 mm sensor
ARC_DEGREES = 12.0            # half sweep of the parallax arc
APERTURE_FSTOP = 2.0
FOCUS_POINT = (0.0, -0.26, 1.02)

# --- frame naming ---------------------------------------------------------
FRAME_COUNT = 25              # frames/00.png .. frames/24.png
FRONT_INDEX = 12              # the on-axis view lives at frames/12.png
FRAME_OFFSET = 1              # blender frame == output index + FRAME_OFFSET
SLEEP_FRAME = 30
WISH_FRAME = 31

# --- output ---------------------------------------------------------------
FRAME_SIZE = (1152, 648)
STILL_SIZE = (1920, 1080)
PREVIEW_SIZE = (960, 540)

# --- scene layout (world units, Z up, camera looks towards +Y) -------------
SILL_TOP_Z = 0.0
SILL_FRONT_Y = -1.15
SILL_BACK_Y = 1.78

WINDOW_PLANE_Y = 1.86         # the wall plane holding the opening
WINDOW_HALF_WIDTH = 1.80
WINDOW_TOP_Z = 2.22
WINDOW_BOTTOM_Z = 0.02

HAMSTER_X = 0.0
LAMP_POS = (-1.30, 0.16)
MUG_POS = (-0.92, -0.42)
TREE_POS = (1.28, 0.32)

BALL_CENTER = (0.0, -0.53, 0.52)
BALL_RADIUS = 0.215

# --- fur ------------------------------------------------------------------
FUR_SEGMENTS = 5              # control points per strand, matching the profiles
FUR_ROOT_RADIUS = 0.0019
FUR_TIP_RADIUS = 0.00016
