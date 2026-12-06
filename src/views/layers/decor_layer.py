"""Purely aesthetic map layers. They never read or modify backend state
beyond what is already exposed in ViewState."""
from __future__ import annotations

import math
import pygame

from src.views import theme
from src.views.components.map_view import Camera, MapLayer
from src.views.ui_state import UIState
from src.views.view_state import ViewState


class TowerHaloLayer(MapLayer):
    """Soft translucent halo behind built towers (drawn under G_E)."""

    z_order = 15
    RADIUS_PX = 16

    def draw(
        self,
        surface: pygame.Surface,
        camera: Camera,
        view_state: ViewState,
        ui_state: UIState,
    ) -> None:
        size = self.RADIUS_PX * 2
        halo = pygame.Surface((size, size), pygame.SRCALPHA)
        pygame.draw.circle(halo, theme.TOWER_HALO_COLOR, (self.RADIUS_PX, self.RADIUS_PX), self.RADIUS_PX)
        for tower in view_state.towers:
            if not tower.get("is_built"):
                continue
            v = view_state.get_vertex_e(tower["id"])
            if not v:
                continue
            sx, sy = camera.world_to_screen(v["x"], v["y"])
            surface.blit(halo, (sx - self.RADIUS_PX, sy - self.RADIUS_PX))


class CompassLayer(MapLayer):
    """Decorative compass rose, fixed to the bottom-left corner of the map."""

    z_order = 90

    def __init__(self, fonts: theme.Fonts) -> None:
        self.fonts = fonts

    def draw(
        self,
        surface: pygame.Surface,
        camera: Camera,
        view_state: ViewState,
        ui_state: UIState,
    ) -> None:
        vp = camera.viewport
        r = 40
        cx, cy = vp.x + r + 36, vp.bottom - r - 36
        col = theme.COMPASS_COLOR

        pygame.draw.circle(surface, col, (cx, cy), r, 1)
        pygame.draw.circle(surface, col, (cx, cy), r - 9, 1)

        for i in range(8):
            a = math.radians(i * 45)
            length = r + 6 if i % 2 == 0 else r * 0.55
            w = 6 if i % 2 == 0 else 3
            tip = (cx + math.sin(a) * length, cy - math.cos(a) * length)
            left = (cx + math.sin(a - math.pi / 2) * w, cy - math.cos(a - math.pi / 2) * w)
            right = (cx + math.sin(a + math.pi / 2) * w, cy - math.cos(a + math.pi / 2) * w)
            color = theme.ACCENT_COLOR if i == 0 else col  # north highlighted
            pygame.draw.polygon(surface, color, [tip, left, (cx, cy), right])

        for label, ang in (("N", 0), ("E", 90), ("S", 180), ("O", 270)):
            a = math.radians(ang)
            text_color = theme.TEXT_COLOR if label == "N" else theme.MUTED_TEXT
            surf = self.fonts.small.render(label, True, text_color)
            rect = surf.get_rect(center=(cx + math.sin(a) * (r + 20), cy - math.cos(a) * (r + 20)))
            surface.blit(surf, rect)


class CornerBracketsLayer(MapLayer):
    """Tactical-viewfinder corners drawn over the map border."""

    z_order = 95
    ARM = 14
    INSET = 4

    def draw(
        self,
        surface: pygame.Surface,
        camera: Camera,
        view_state: ViewState,
        ui_state: UIState,
    ) -> None:
        vp = camera.viewport
        l, t = vp.x + self.INSET, vp.y + self.INSET
        r, b = vp.right - self.INSET - 1, vp.bottom - self.INSET - 1
        a = self.ARM
        col = theme.ACCENT_COLOR
        corners = (
            ((l, t), (1, 1)),
            ((r, t), (-1, 1)),
            ((l, b), (1, -1)),
            ((r, b), (-1, -1)),
        )
        for (x, y), (dx, dy) in corners:
            pygame.draw.line(surface, col, (x, y), (x + dx * a, y), 2)
            pygame.draw.line(surface, col, (x, y), (x, y + dy * a), 2)


class ScaleBarLayer(MapLayer):
    """Scale bar in bottom-right corner, computed from camera.scale."""

    z_order = 92
    NICE_VALUES = (1, 2, 5, 10, 20, 50, 100, 200, 500)

    def __init__(self, fonts: theme.Fonts) -> None:
        self.fonts = fonts

    def _pick_length(self, scale: float) -> int:
        for value in self.NICE_VALUES:
            if 60 <= value * scale <= 160:
                return value
        # Fallback: closest value to 100 px
        return min(self.NICE_VALUES, key=lambda v: abs(v * scale - 100))

    def draw(
        self,
        surface: pygame.Surface,
        camera: Camera,
        view_state: ViewState,
        ui_state: UIState,
    ) -> None:
        if camera.scale <= 0:
            return
        value = self._pick_length(camera.scale)
        px = int(value * camera.scale)
        vp = camera.viewport
        x2 = vp.right - 28
        x1 = x2 - px
        y = vp.bottom - 28
        col = theme.COMPASS_COLOR

        pygame.draw.line(surface, col, (x1, y), (x2, y), 2)
        pygame.draw.line(surface, col, (x1, y - 5), (x1, y + 5), 2)
        pygame.draw.line(surface, col, (x2, y - 5), (x2, y + 5), 2)

        label = self.fonts.small.render(f"{value} u", True, theme.MUTED_TEXT)
        surface.blit(label, label.get_rect(midbottom=((x1 + x2) // 2, y - 6)))