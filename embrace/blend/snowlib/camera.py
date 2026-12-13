"""The pinhole maths of the plate camera.

Both the Blender scene and the browser have to agree on where a world point
lands in the frame, otherwise the photographic projection and the geometry
drift apart.  This module is the one place that maths lives; the Blender
camera is driven from it and the browser is told about it in the manifest.
"""

from __future__ import annotations

import math
from typing import Sequence

import bpy
import numpy as np
from mathutils import Matrix, Vector

Vec3 = tuple[float, float, float]


class PlateCamera:
    """A level camera described by its position, lens and sensor."""

    def __init__(
        self,
        position: Sequence[float],
        look_at: Sequence[float],
        lens: float,
        sensor: float,
        resolution: int = 1024,
    ) -> None:
        self.position = Vector(position)
        self.look_at = Vector(look_at)
        self.lens = float(lens)
        self.sensor = float(sensor)
        self.resolution = int(resolution)
        self.forward = (self.look_at - self.position).normalized()
        self.right = Vector((0.0, 0.0, 0.0))
        self.up = Vector((0.0, 0.0, 0.0))
        self._basis()

    def _basis(self) -> None:
        """Build the camera basis for a level, yawed camera."""
        world_up = Vector((0.0, 0.0, 1.0))
        self.right = self.forward.cross(world_up).normalized()
        self.up = self.right.cross(self.forward).normalized()

    # --- geometry ---------------------------------------------------------
    def half_height(self, depth: float) -> float:
        """Half the frame height, in world units, at a given depth."""
        return depth * (self.sensor / 2.0) / self.lens

    def half_width(self, depth: float) -> float:
        """Half the frame width, in world units, at a given depth.

        The frame is square, so the two are the same.
        """
        return self.half_height(depth)

    def depth_of(self, point: Sequence[float]) -> float:
        """Distance from the lens along the view axis."""
        return (Vector(point) - self.position).dot(self.forward)

    def to_camera(self, point: Sequence[float]) -> tuple[float, float, float]:
        """World point to camera space (right, up, forward)."""
        offset = Vector(point) - self.position
        return (offset.dot(self.right), offset.dot(self.up), offset.dot(self.forward))

    def to_ndc(self, point: Sequence[float]) -> tuple[float, float]:
        """World point to normalised frame coordinates, v from the bottom."""
        right, up, depth = self.to_camera(point)
        if depth <= 1e-6:
            raise ValueError(f"point is behind the camera: {tuple(point)}")
        half = self.half_height(depth)
        return (0.5 + 0.5 * right / half, 0.5 + 0.5 * up / half)

    def to_ndc_top(self, point: Sequence[float]) -> tuple[float, float]:
        """World point to normalised frame coordinates, v from the top."""
        u, v = self.to_ndc(point)
        return (u, 1.0 - v)

    def from_ndc(
        self,
        u: float,
        v: float,
        depth: float,
        lateral: float = 0.0,
    ) -> Vector:
        """Frame coordinates (v from the bottom) at a given depth."""
        half = self.half_height(depth)
        right = (u - 0.5) * 2.0 * half + lateral
        up = (v - 0.5) * 2.0 * half
        return self.position + self.right * right + self.up * up + self.forward * depth

    def from_ndc_top(self, u: float, v: float, depth: float) -> Vector:
        """Frame coordinates with v measured from the top, as the plates are."""
        return self.from_ndc(u, 1.0 - v, depth)

    def radius_for_screen_radius(self, screen_radius: float, depth: float) -> float:
        """The world radius of a sphere that covers a screen radius."""
        return screen_radius * depth * self.sensor / self.lens

    def screen_radius_for_radius(self, radius: float, depth: float) -> float:
        """The screen radius of a world sphere seen at a given depth."""
        return radius * self.lens / (depth * self.sensor)

    # --- blender ----------------------------------------------------------
    def apply_to(self, camera: bpy.types.Object) -> None:
        """Drive a Blender camera from this description."""
        camera.location = self.position
        direction = self.look_at - self.position
        camera.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        data = camera.data
        data.lens = self.lens
        data.sensor_width = self.sensor
        data.sensor_fit = "HORIZONTAL"
        data.clip_start = 0.05
        data.clip_end = 120.0

    def manifest(self) -> dict[str, object]:
        """The description the browser needs to build the same camera."""
        return {
            "position": [round(v, 6) for v in self.position],
            "forward": [round(v, 6) for v in self.forward],
            "right": [round(v, 6) for v in self.right],
            "up": [round(v, 6) for v in self.up],
            "lens": self.lens,
            "sensor": self.sensor,
            "resolution": self.resolution,
            "fov": round(
                2.0 * math.degrees(math.atan((self.sensor / 2.0) / self.lens)), 6
            ),
        }
