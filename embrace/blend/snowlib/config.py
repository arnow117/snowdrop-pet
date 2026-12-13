"""Shared constants for the embrace scene.

Every number here is derived from the two reference plates, so the build can
be checked against them instead of guessed at.

The plates are 1254 x 1254.  ``neutral.png`` shows the squirrel front on with
its paws open, in the room of ``room-clear.png``; ``torso.png`` shows the
same squirrel with its arms spread, so the chest and the belly are clean.
The ball that the character holds sits at (0.505, 0.685) of the frame with a
radius of 0.092, and moves to (0.59, 0.71) when the head tilts over it.

From those numbers the camera follows:

* the character is 1.70 units tall and fills 0.669 of the frame height,
* so half the frame height at the character plane is 1.70 / (2 * 0.669),
* with a level 85 mm lens on a 36 mm sensor that plane sits 6.0 units from
  the lens, and the lens has to be at z = 1.038 for the feet to land at
  ndc_y 0.091 and the crown at 0.761.

A unit is therefore 1/1.70 of the squirrel's own height, and one frame
fraction of width is 2 * 1.2706 = 2.5412 world units.

The widths below were measured on the neutral plate and then corrected for
the fur, which adds FUR_BODY_LENGTH to the silhouette on every side:

* belly   0.535 of the frame  -> 0.680 of half width -> 0.642 of mesh
* cheeks  0.490 of the frame  -> 0.623 of half width -> 0.585 of mesh
* ear tips at x 0.29 / 0.73 and y 0.27
* the outer edge of the feet at x 0.31 / 0.72
"""

from __future__ import annotations

import os

HERE = os.path.dirname(os.path.abspath(__file__))
BLEND_DIR = os.path.dirname(HERE)
EMBRACE_DIR = os.path.dirname(BLEND_DIR)
WORKSPACE_DIR = os.path.dirname(EMBRACE_DIR)

PLATES_DIR = os.path.join(WORKSPACE_DIR, "plates")
PLATE_NEUTRAL = os.path.join(PLATES_DIR, "neutral.png")
PLATE_TILT = os.path.join(PLATES_DIR, "tilt.png")
PLATE_TORSO = os.path.join(PLATES_DIR, "torso.png")
PLATE_ROOM = os.path.join(PLATES_DIR, "room-clear.png")

# The body texture is an atlas: the head comes from the neutral plate, which
# carries the face, and the chest down to the feet comes from the torso
# plate, whose short fur has no hand shadow left in it.  Both plates are the
# same camera, so the splice is a horizontal screen band.
ATLAS_BLEND_LOW = 0.620      # below this (measured from the top) the torso wins
ATLAS_BLEND_HIGH = 0.550     # above this the neutral plate wins

ASSETS_DIR = os.path.join(EMBRACE_DIR, "web", "assets")
GENERATED_DIR = os.path.join(EMBRACE_DIR, "generated")

# --- camera ---------------------------------------------------------------
CAMERA_LENS = 85.0
CAMERA_SENSOR = 36.0
CAMERA_POSITION = (0.0, -6.0, 1.038)
CAMERA_LOOK_AT = (0.0, 0.0, 1.038)
CAMERA_CLIP_START = 0.05
CAMERA_CLIP_END = 120.0
APERTURE_FSTOP = 2.8
APERTURE_BLADES = 9

# --- output ---------------------------------------------------------------
RENDER_SIZE = 1024
PREVIEW_SIZE = 512
SAMPLES_PREVIEW = 24
SAMPLES_FINAL = 128
BODY_TEXTURE_SIZE = 1024
BALL_TEXTURE_SIZE = 512

# --- character ------------------------------------------------------------
# The swept profile of the body and head: (z, half width, half depth,
# centre y).  The widths were measured off the reference frame: the head's
# cheeks bulge, the shoulders draw in below them, and the feet draw in
# again, so the outline reads as a pear with a round head rather than a
# stack of spheres.
RINGS: list[tuple[float, float, float, float]] = [
    (0.000, 0.360, 0.280, 0.020),
    (0.060, 0.502, 0.360, 0.010),
    (0.140, 0.570, 0.410, -0.005),
    (0.230, 0.578, 0.410, -0.012),
    (0.340, 0.580, 0.406, -0.015),
    (0.450, 0.578, 0.398, -0.015),
    (0.560, 0.577, 0.390, -0.016),
    (0.700, 0.575, 0.385, -0.025),
    (0.810, 0.500, 0.370, -0.032),
    (0.920, 0.530, 0.365, -0.040),
    (1.060, 0.570, 0.352, -0.040),
    (1.200, 0.540, 0.325, -0.034),
    (1.300, 0.460, 0.290, -0.026),
    (1.360, 0.395, 0.254, -0.018),
    (1.440, 0.307, 0.198, -0.010),
    (1.500, 0.195, 0.130, -0.002),
    (1.540, 0.110, 0.074, 0.002),
    (1.562, 0.032, 0.022, 0.004),
]

CHARACTER_HEIGHT = 1.700
CROWN_Z = 1.562
HEAD_HALF_WIDTH = 0.570
BELLY_HALF_WIDTH = 0.580

# Face anchors.  The eyes are found on the plate at build time; the radius
# is fixed, so both eyes are the same size whatever the plate measures.
EYE_X = 0.207
EYE_Z = 1.203
EYE_RADIUS = 0.044
EYE_SEARCH_REGION = (0.300, 0.372, 0.700, 0.498)
NOSE_Z = 1.094
NOSE_WIDTH = 0.072
MOUTH_Z = 1.030
MOUTH_WIDTH = 0.115
CHEEK_X = 0.330
CHEEK_Z = 1.090

EAR_X = 0.410
EAR_Y = -0.050
EAR_Z = 1.443
EAR_RADIUS = 0.153
EAR_DEPTH = 0.060
EAR_HEIGHT = 0.165
EAR_TILT = 0.30

CURL_Z = 1.548
CURL_WIDTH = 0.215
CURL_HEIGHT = 0.132

SHOULDER = {-1: (-0.470, -0.020, 0.760), 1: (0.470, -0.020, 0.760)}
# The forearm is drawn from the shoulder to the paw, and it stretches from
# this fixed length, the one the arm was built at, rather than from
# wherever the paw happens to be today.
ARM_REST_LENGTH = 0.693
PAW_RADIUS = 0.064

FOOT_X = 0.320
FOOT_Y = -0.175
FOOT_Z = 0.050
FOOT_AXES = (0.105, 0.165, 0.050)

# --- ball -----------------------------------------------------------------
# The ball sits in front of the chest.  The chest reaches y = -0.41, so the
# ball's centre has to be at -0.59 or it sinks into the body.  That puts it
# 5.41 units from the lens, and the radius follows from the measured screen
# radius: R = 0.0917 * 5.41 * 36 / 85.
BALL_CENTER = (0.0115, -0.590, 0.6081)
BALL_RADIUS = 0.2101
BALL_TILT_CENTER = (0.1630, -0.601, 0.7020)

# The band direction of the stripes, in the ball's own space.  The scale is
# low enough that one band of colour runs right around the ball.
BALL_BAND_DIRECTION = (0.57, 0.0, -0.82)
BALL_BAND_SCALE = 0.46
BALL_BAND_OFFSET = 0.50
BALL_PALETTE: list[tuple[float, float, float]] = [
    (0.94, 0.13, 0.24),
    (1.00, 0.44, 0.06),
    (1.00, 0.84, 0.10),
    (0.26, 0.82, 0.28),
    (0.07, 0.62, 0.90),
    (0.46, 0.22, 0.86),
    (0.92, 0.20, 0.56),
]

# --- fur ------------------------------------------------------------------
FUR_SEGMENTS = 5
FUR_ROOT_RADIUS = 0.00048
FUR_BODY_LENGTH = 0.012
FUR_GUARD_LENGTH = 0.021
BODY_FUR_COUNT = 150000
GUARD_FUR_COUNT = 24000
WEB_FUR_COUNT = 5200

# --- lights ---------------------------------------------------------------
# The first render came out white, so every lamp was brought down by this
# much; the catchlight came down further still.
LIGHT_SCALE = 0.072
CATCHLIGHT_SCALE = 0.018

# --- poses ----------------------------------------------------------------
FRAME_NEUTRAL = 1
FRAME_TILT = 2
HEAD_PIVOT = (0.0, -0.030, 1.030)
HEAD_TILT_ANGLE = 0.240
HEAD_TILT_PITCH = 0.085
NECK_BLEND_LOW = 0.780
NECK_BLEND_HIGH = 1.105

# The arms are photographed from the neutral plate, but only the clean
# blue and white pile is used: the patch on the left of the frame and the
# patch on the right, both of them above the paws.
ARM_UV_BOX_LEFT = (0.282, 0.612, 0.363, 0.720)
ARM_UV_BOX_RIGHT = (0.667, 0.612, 0.745, 0.720)

# --- room -----------------------------------------------------------------
# The photo plate is composited behind the render.  The shadow catcher is a
# real horizontal plane at z = 0; its far edge is placed where the plate's
# wall meets the floor so that no shadow can bleed onto the wall.
ROOM_FLOOR_Z = 0.0
ROOM_BACK_Y = 6.25
ROOM_FRONT_Y = -12.0
ROOM_HALF_WIDTH = 9.0

# --- palette --------------------------------------------------------------
# Sampled from the plate at build time and then written into the material.
BLUE_DEFAULT = (0.455, 0.640, 0.790)
CREAM_DEFAULT = (0.930, 0.905, 0.880)
PINK_DEFAULT = (0.905, 0.610, 0.600)
