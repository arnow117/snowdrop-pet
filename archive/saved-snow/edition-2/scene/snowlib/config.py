"""Shared, Blender-free constants for the 3D snow diorama (edition 2).

Edition 2 changes the photographic language: the shot is staged as macro
photography of a hand made plush toy, so the aperture is pushed far open
and the window behind falls away into large circular bokeh.
"""

from __future__ import annotations

# --- camera ---------------------------------------------------------------
CAMERA_RADIUS = 6.95          # distance from the camera arc centre to the subject
CAMERA_HEIGHT = 1.05          # eye height above the sill surface
CAMERA_TARGET = (0.0, -0.05, 1.00)
CAMERA_LENS = 65.0            # mm on a 36 mm sensor
ARC_DEGREES = 12.0            # half sweep of the parallax arc
# A macro lens wide open. At this focal length and working distance this
# is the equivalent of a very shallow depth of field: the eyes and the fur
# stay sharp while the mug, the tree and the whole window behind melt into
# large soft discs.
APERTURE_FSTOP = 0.32
APERTURE_BLADES = 16          # many blades keep the bokeh round
FOCUS_POINT = (0.0, -0.40, 1.12)   # the forehead between the eyes

# --- frame naming ---------------------------------------------------------
FRAME_COUNT = 25              # frames/00.png .. frames/24.png
FRONT_INDEX = 12              # the on-axis view lives at frames/12.png
FRAME_OFFSET = 1              # blender frame == output index + FRAME_OFFSET
SLEEP_FRAME = 30
WISH_FRAME = 31

# --- output ---------------------------------------------------------------
FRAME_SIZE = (1152, 648)
STILL_SIZE = (1920, 1080)
PREVIEW_SIZE = (1152, 648)

# --- scene layout (world units, Z up, camera looks towards +Y) -------------
SILL_TOP_Z = 0.0
SILL_FRONT_Y = -2.60
SILL_BACK_Y = 1.78

WINDOW_PLANE_Y = 1.86         # the wall plane holding the opening
WINDOW_HALF_WIDTH = 1.80
WINDOW_TOP_Z = 2.22
WINDOW_BOTTOM_Z = 0.02

HAMSTER_X = 0.0
LAMP_POS = (-1.30, 0.16)
MUG_POS = (-0.94, -0.70)      # pushed forward so the cup falls slightly soft
TREE_POS = (1.16, 0.32)

BALL_CENTER = (0.0, -0.53, 0.52)
BALL_RADIUS = 0.215

# --- fur ------------------------------------------------------------------
FUR_SEGMENTS = 5              # control points per strand, matching the profiles
FUR_ROOT_RADIUS = 0.0019
FUR_TIP_RADIUS = 0.00016
