from __future__ import annotations

import math
import pygame

from src.models.TypeSoldier import SOLDIER_CATALOG, TypeSoldier
from src.views import theme
from src.views.components.map_view import Camera, MapLayer
from src.views.ui_state import UIState
from src.views.view_state import ViewState


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def _edge_progress(info: dict, current_time: int) -> float:
    # Prefer explicit ratio from backend when present.
    if "edge_progress_ratio" in info and info["edge_progress_ratio"] is not None:
        try:
            return max(0.0, min(1.0, float(info["edge_progress_ratio"])))
        except (TypeError, ValueError):
            pass
    dep = info.get("departure_time")
    arr = info.get("arrival_time")
    if dep is None or arr is None:
        return 0.0
    dep_f = float(dep)
    arr_f = float(arr)
    if arr_f <= dep_f:
        return 1.0
    return max(0.0, min(1.0, (float(current_time) - dep_f) / (arr_f - dep_f)))


def _position_along_path(
    path: list[str], t: float, vertex_lookup
) -> tuple[float, float] | None:
    if not path:
        return None
    points: list[tuple[float, float]] = []
    for vid in path:
        v = vertex_lookup(vid)
        if v is not None:
            points.append((float(v["x"]), float(v["y"])))
    if not points:
        return None
    if len(points) == 1:
        return points[0]
    # distribute t across segments by equal segment count (visual approximation)
    total_segments = len(points) - 1
    scaled = max(0.0, min(0.999999, t)) * total_segments
    seg_idx = int(math.floor(scaled))
    local_t = scaled - seg_idx
    if seg_idx >= total_segments:
        return points[-1]
    x1, y1 = points[seg_idx]
    x2, y2 = points[seg_idx + 1]
    return (_lerp(x1, x2, local_t), _lerp(y1, y2, local_t))


class EntitiesLayer(MapLayer):
    z_order = 50

    def __init__(self, fonts: theme.Fonts) -> None:
        self.fonts = fonts
        self._last_time: int | None = None
        self._last_convoy_life: dict[str, int] = {}
        self._flashes: list[dict] = []  # {"x":..,"y":..,"ttl":float}

    def is_visible(self, ui_state: UIState) -> bool:
        # entities visible in simulation/planning as long as layer registered; keep simple
        return True

    def _push_flash(self, x: float, y: float) -> None:
        self._flashes.append({"x": x, "y": y, "ttl": 0.6})

    def _update_flashes(self, dt: float) -> None:
        for f in self._flashes:
            f["ttl"] -= dt
        self._flashes = [f for f in self._flashes if f["ttl"] > 0]

    def update(self, dt: float) -> None:
        # called manually by screen
        self._update_flashes(dt)

    def _detect_attacks(self, view_state: ViewState) -> None:
        # v1: flash when a convoy machine loses life (delta) between snapshots
        convoy = view_state.convoy or {}
        current_time = int(view_state.current_time)
        if self._last_time == current_time:
            return
        # map machine id -> life
        new_life: dict[str, int] = {}
        for m in view_state.convoy_machines:
            mid = str(m.get("id"))
            new_life[mid] = int(m.get("current_resistance", 0))
            prev = self._last_convoy_life.get(mid)
            if prev is not None and new_life[mid] < prev:
                # flash near convoy position / target vertex
                pos = self._convoy_world_pos(view_state)
                if pos is not None:
                    self._push_flash(pos[0], pos[1])
        self._last_convoy_life = new_life
        self._last_time = current_time

    def _convoy_world_pos(self, view_state: ViewState) -> tuple[float, float] | None:
        convoy = view_state.convoy
        if convoy is None:
            return None
        # if backend gives numeric position
        pos = convoy.get("position")
        if isinstance(pos, dict) and "x" in pos and "y" in pos:
            try:
                return (float(pos["x"]), float(pos["y"]))
            except (TypeError, ValueError):
                pass
        origin = convoy.get("current_origin")
        target = convoy.get("current_target")
        v_orig = view_state.get_vertex_m(str(origin)) if origin else None
        v_targ = view_state.get_vertex_m(str(target)) if target else None
        if v_orig and v_targ:
            t = _edge_progress(convoy, int(view_state.current_time))
            return (_lerp(float(v_orig["x"]), float(v_targ["x"]), t),
                    _lerp(float(v_orig["y"]), float(v_targ["y"]), t))
        if v_orig:
            return (float(v_orig["x"]), float(v_orig["y"]))
        if v_targ:
            return (float(v_targ["x"]), float(v_targ["y"]))
        return None

    def draw(
        self,
        surface: pygame.Surface,
        camera: Camera,
        view_state: ViewState,
        ui_state: UIState,
    ) -> None:
        self._detect_attacks(view_state)

        # 1. Tower occupancy indicators (n/3) on built towers
        for tower in view_state.towers:
            if not tower.get("is_built"):
                continue
            v = view_state.get_vertex_e(tower["id"])
            if not v:
                continue
            sx, sy = camera.world_to_screen(v["x"], v["y"])
            occ = int(tower.get("occupied", 0))
            cap = int(tower.get("capacity", 3))
            reserved = int(tower.get("reserved", 0))
            label = f"{occ + reserved}/{cap}"
            color = theme.SUCCESS_COLOR if (occ + reserved) < cap else theme.ERROR_COLOR
            surf = self.fonts.small.render(label, True, color)
            bg = pygame.Rect(sx + 10, sy + 2, surf.get_width() + 6, surf.get_height() + 2)
            pygame.draw.rect(surface, theme.SURFACE_BG, bg, border_radius=3)
            pygame.draw.rect(surface, color, bg, width=1, border_radius=3)
            surface.blit(surf, (bg.x + 3, bg.y + 1))

        # 2. Soldiers in transit (G_E) - small dots moving along path
        for mv in view_state.moving_soldiers:
            route = list(mv.get("route") or [])
            if len(route) < 2:
                continue
            total = float(mv.get("total_edge_time") or 0.0)
            if mv.get("waiting") or total <= 0:
                t = 0.0
            else:
                t = max(0.0, min(1.0, 1.0 - float(mv["remaining_time"]) / total))
            pos = _position_along_path(route[:2], t, view_state.get_vertex_e)
            if pos is None:
                continue
            sx, sy = camera.world_to_screen(pos[0], pos[1])
            pygame.draw.circle(surface, theme.SOLDIER_COLOR, (sx, sy), 5)
            pygame.draw.circle(surface, theme.BORDER_COLOR, (sx, sy), 5, 1)

        # 3. Helicopter flights
        for fl in view_state.flights:
            origin = view_state.get_vertex_e(str(fl.get("origin", "")))
            target = view_state.get_vertex_e(str(fl.get("target", "")))
            if not origin or not target:
                continue
            t = _edge_progress(fl, int(view_state.current_time))
            x = _lerp(float(origin["x"]), float(target["x"]), t)
            y = _lerp(float(origin["y"]), float(target["y"]), t)
            sx, sy = camera.world_to_screen(x, y)
            # helicopter marker (diamond-ish)
            pts = [(sx, sy - 8), (sx + 8, sy), (sx, sy + 8), (sx - 8, sy)]
            pygame.draw.polygon(surface, theme.HELICOPTER_COLOR, pts)
            pygame.draw.polygon(surface, theme.TEXT_COLOR, pts, 1)
            hid = str(fl.get("helicopter_id", "H"))
            label = self.fonts.small.render(hid, True, theme.HELICOPTER_COLOR)
            surface.blit(label, (sx + 8, sy - 14))

        # 4. Convoy (single marker)
        convoy = view_state.convoy
        if convoy is not None:
            pos = self._convoy_world_pos(view_state)
            if pos is not None:
                sx, sy = camera.world_to_screen(pos[0], pos[1])
                # convoy body
                rect = pygame.Rect(sx - 10, sy - 8, 20, 16)
                pygame.draw.rect(surface, theme.CONVOY_COLOR, rect, border_radius=3)
                pygame.draw.rect(surface, theme.TEXT_COLOR, rect, width=1, border_radius=3)
                living = int(convoy.get("living_machines", 0))
                total = int(convoy.get("total_machines", 0))
                label = self.fonts.small.render(f"{living}/{total}", True, theme.TEXT_COLOR)
                surface.blit(label, (sx - label.get_width() // 2, sy - 26))

        # 5. Attack flashes (visual v1)
        for f in self._flashes:
            sx, sy = camera.world_to_screen(float(f["x"]), float(f["y"]))
            alpha_ratio = max(0.0, min(1.0, float(f["ttl"]) / 0.6))
            radius = 10 + int((1.0 - alpha_ratio) * 10)
            # simple flash: concentric circles
            pygame.draw.circle(surface, theme.ATTACK_FLASH_COLOR, (sx, sy), radius, 2)
            pygame.draw.circle(surface, theme.ERROR_COLOR, (sx, sy), max(2, radius // 2), 1)
