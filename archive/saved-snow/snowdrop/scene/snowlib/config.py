"""Shared constants for the snowdrop scene (baseline D).

The character is measured from the user's own frames: the hamster is
1.68 units tall including its feet and its curl, which puts 250 pixels of
the source frame at one unit. The camera frames it as a long lens
portrait, four to three, with headroom for the story text.
"""

from __future__ import annotations

# --- camera ---------------------------------------------------------------
CAMERA_RADIUS = 7.05          # distance from the arc centre to the subject
CAMERA_HEIGHT = 1.05
CAMERA_TARGET = (0.0, 0.0, 0.96)
CAMERA_LENS = 73.0            # balance the seated character and the surrounding room
ARC_DEGREES = 12.0
APERTURE_FSTOP = 1.6
APERTURE_BLADES = 12
FOCUS_POINT = (0.0, -0.40, 1.20)   # the eyes

# --- frame naming ---------------------------------------------------------
FRAME_COUNT = 25
FRONT_INDEX = 12
FRAME_OFFSET = 1
SLEEP_FRAME = 30
WISH_FRAME = 31

# --- output ---------------------------------------------------------------
FRAME_SIZE = (1200, 900)
STILL_SIZE = (1920, 1440)
PREVIEW_SIZE = (1200, 900)

# --- character ------------------------------------------------------------
CHARACTER_HEIGHT = 1.68       # feet to the top of the curl
BODY_HEIGHT = 1.00
HEAD_BOTTOM_Z = 0.78
HEAD_TOP_Z = 1.58
EYE_X = 0.205
EYE_Z = 1.20
EYE_WIDTH = 0.090             # the visible black width
NOSE_Z = 1.10
NOSE_WIDTH = 0.105
MOUTH_Z = 1.00
MOUTH_WIDTH = 0.29
EAR_X = 0.38
EAR_Z = 1.45
EAR_RADIUS = 0.155
CURL_WIDTH = 0.22
CURL_HEIGHT = 0.12
BALL_CENTER = (0.0, -0.70, 0.57)
BALL_RADIUS = 0.215

# --- room -----------------------------------------------------------------
ROOM_HALF_WIDTH = 1.62
ROOM_BACK_Y = 1.16
ROOM_FRONT_Y = -1.45
ROOM_HEIGHT = 2.62
FLOOR_Z = 0.0

# --- fur ------------------------------------------------------------------
FUR_SEGMENTS = 5
FUR_ROOT_RADIUS = 0.0026
FUR_TIP_RADIUS = 0.00012
