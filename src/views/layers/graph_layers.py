from __future__ import annotations

import math
import pygame

from src.models.TypeSoldier import SOLDIER_CATALOG, TypeSoldier
from src.views import theme
from src.views.components.map_view import Camera, MapLayer
from src.views.ui_state import UIState
from src.views.view_state import ViewState


def _point_to_segment_distance(
    px: float, py: float, x1: float, y1: float, x2: float, y2: float
) -> float:
    dx, dy = x2 - x1, y2 - y1
    seg_len_sq = dx * dx + dy * dy
    if seg_len_sq == 0:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / seg_len_sq))
    proj_x = x1 + t * dx
    proj_y = y1 + t * dy
    return math.hypot(px - proj_x, py - proj_y)


def _draw_dashed_line(
    surface: pygame.Surface,
    color: tuple[int, int, int],
    start: tuple[int, int],
    end: tuple[int, int],
    width: int = 2,
    dash_len: int = 8,
    gap_len: int = 6,
) -> None:
    x1, y1 = start
    x2, y2 = end
    total_len = math.hypot(x2 - x1, y2 - y1)
    if total_len <= 0:
        return
    dx = (x2 - x1) / total_len
    dy = (y2 - y1) / total_len
    dist = 0.0
    while dist < total_len:
        seg_end = min(dist + dash_len, total_len)
        p1 = (int(x1 + dx * dist), int(y1 + dy * dist))
        p2 = (int(x1 + dx * seg_end), int(y1 + dy * seg_end))
        pygame.draw.line(surface, color, p1, p2, width)
        dist += dash_len + gap_len


class GraphMLayer(MapLayer):
    z_order = 10

    def __init__(self, fonts: theme.Fonts) -> None:
        self.fonts = fonts

    def is_visible(self, ui_state: UIState) -> bool:
        self.visible = ui_state.show_gm
        return self.visible

    def hit_test(
        self,
        world_pos: tuple[float, float],
        camera: Camera,
        view_state: ViewState,
    ) -> tuple[str, str] | None:
        if not self.visible:
            return None
        wx, wy = world_pos
        v_tol = 10.0 / max(camera.scale, 1.0)
        for vm in view_state.vertices_m:
            if math.hypot(wx - vm["x"], wy - vm["y"]) <= v_tol:
                return ("vertex", vm["id"])

        e_tol = 6.0 / max(camera.scale, 1.0)
        for em in view_state.edges_m:
            orig = view_state.get_vertex_m(em["origin"])
            targ = view_state.get_vertex_m(em["target"])
            if orig and targ:
                dist = _point_to_segment_distance(
                    wx, wy, orig["x"], orig["y"], targ["x"], targ["y"]
                )
                if dist <= e_tol:
                    return ("edge", em["id"])
        return None

    def draw(
        self,
        surface: pygame.Surface,
        camera: Camera,
        view_state: ViewState,
        ui_state: UIState,
    ) -> None:
        self.visible = ui_state.show_gm
        if not self.visible:
            return

        # Draw underground corridors (edges_m)
        for em in view_state.edges_m:
            orig = view_state.get_vertex_m(em["origin"])
            targ = view_state.get_vertex_m(em["target"])
            if not orig or not targ:
                continue
            p1 = camera.world_to_screen(orig["x"], orig["y"])
            p2 = camera.world_to_screen(targ["x"], targ["y"])
            is_selected = ui_state.selected_edge_id == em["id"]
            color = theme.ACCENT_COLOR if is_selected else theme.GM_EDGE_COLOR
            width = 4 if is_selected else 2
            pygame.draw.line(surface, color, p1, p2, width)

        # Draw G_M vertices
        for vm in view_state.vertices_m:
            sx, sy = camera.world_to_screen(vm["x"], vm["y"])
            is_selected = ui_state.selected_vertex_id == vm["id"]

            if vm.get("is_entry"):
                color = theme.GM_ENTRY_COLOR
            elif vm.get("is_exit"):
                color = theme.GM_EXIT_COLOR
            else:
                color = theme.GM_EDGE_COLOR

            radius = 8 if is_selected else 6
            pygame.draw.circle(surface, color, (sx, sy), radius)
            if is_selected:
                pygame.draw.circle(surface, theme.TEXT_COLOR, (sx, sy), radius + 3, 2)

            lbl = self.fonts.small.render(vm["id"], True, theme.MUTED_TEXT)
            surface.blit(lbl, (sx + 8, sy - 6))


class GraphELayer(MapLayer):
    z_order = 20

    def __init__(self, fonts: theme.Fonts) -> None:
        self.fonts = fonts

    def is_visible(self, ui_state: UIState) -> bool:
        self.visible = ui_state.show_ge
        return self.visible

    def hit_test(
        self,
        world_pos: tuple[float, float],
        camera: Camera,
        view_state: ViewState,
    ) -> tuple[str, str] | None:
        if not self.visible:
            return None
        wx, wy = world_pos
        v_tol = 12.0 / max(camera.scale, 1.0)
        for v in view_state.vertices:
            if math.hypot(wx - v["x"], wy - v["y"]) <= v_tol:
                return ("vertex", v["id"])

        e_tol = 7.0 / max(camera.scale, 1.0)
        for edge in view_state.roads + view_state.bridges:
            orig = view_state.get_vertex_e(edge["origin"])
            targ = view_state.get_vertex_e(edge["target"])
            if orig and targ:
                dist = _point_to_segment_distance(
                    wx, wy, orig["x"], orig["y"], targ["x"], targ["y"]
                )
                if dist <= e_tol:
                    return ("edge", edge["id"])
        return None

    def draw(
        self,
        surface: pygame.Surface,
        camera: Camera,
        view_state: ViewState,
        ui_state: UIState,
    ) -> None:
        self.visible = ui_state.show_ge
        if not self.visible:
            return

        # 1. Roads
        for road in view_state.roads:
            orig = view_state.get_vertex_e(road["origin"])
            targ = view_state.get_vertex_e(road["target"])
            if not orig or not targ:
                continue
            p1 = camera.world_to_screen(orig["x"], orig["y"])
            p2 = camera.world_to_screen(targ["x"], targ["y"])
            is_selected = ui_state.selected_edge_id == road["id"]
            color = theme.ACCENT_COLOR if is_selected else theme.GE_ROAD_COLOR
            pygame.draw.line(surface, color, p1, p2, 4 if is_selected else 2)

        # 2. Bridges (broken = dashed red; rebuilt/intact = normal bridge color)
        for bridge in view_state.bridges:
            orig = view_state.get_vertex_e(bridge["origin"])
            targ = view_state.get_vertex_e(bridge["target"])
            if not orig or not targ:
                continue
            p1 = camera.world_to_screen(orig["x"], orig["y"])
            p2 = camera.world_to_screen(targ["x"], targ["y"])
            is_selected = ui_state.selected_edge_id == bridge["id"]
            available = bridge.get("available", True)

            if not available:
                _draw_dashed_line(surface, theme.GE_BRIDGE_BROKEN, p1, p2, width=3)
            else:
                color = theme.ACCENT_COLOR if is_selected else theme.GE_BRIDGE_COLOR
                pygame.draw.line(surface, color, p1, p2, 5 if is_selected else 3)

        # 3. Vertices
        built_towers = {t["id"]: t for t in view_state.towers}
        for v in view_state.vertices:
            sx, sy = camera.world_to_screen(v["x"], v["y"])
            v_id = v["id"]
            v_type = v.get("type", "VertexE")
            is_selected = ui_state.selected_vertex_id == v_id

            if v_type == "Base":
                rect = pygame.Rect(sx - 9, sy - 9, 18, 18)
                pygame.draw.rect(surface, theme.BASE_COLOR, rect, border_radius=3)
            elif v_type == "Tower":
                tower_info = built_towers.get(v_id, {})
                is_built = tower_info.get("is_built", False)
                color = theme.TOWER_BUILT_COLOR if is_built else theme.TOWER_CANDIDATE_COLOR
                pts = [(sx, sy - 11), (sx + 10, sy + 8), (sx - 10, sy + 8)]
                pygame.draw.polygon(surface, color, pts)
            elif v_type == "Heliport":
                pts = [(sx, sy - 10), (sx + 10, sy), (sx, sy + 10), (sx - 10, sy)]
                pygame.draw.polygon(surface, theme.HELIPORT_COLOR, pts)
            else:
                pygame.draw.circle(surface, theme.TRANSIT_COLOR, (sx, sy), 6)

            if is_selected:
                pygame.draw.circle(surface, theme.TEXT_COLOR, (sx, sy), 14, 2)

            lbl = self.fonts.small.render(v_id, True, theme.TEXT_COLOR)
            surface.blit(lbl, (sx + 10, sy - 12))


class PlanningLayer(MapLayer):
    z_order = 30

    def draw(
        self,
        surface: pygame.Surface,
        camera: Camera,
        view_state: ViewState,
        ui_state: UIState,
    ) -> None:
        if not ui_state.show_mst and not ui_state.show_surveillance_radius:
            return

        # 1. Surveillance radius (RV) & watched G_M corridors
        if ui_state.show_surveillance_radius:
            overlay = pygame.Surface(camera.viewport.size, pygame.SRCALPHA)
            built_towers = [t for t in view_state.towers if t.get("is_built")]

            for tower in built_towers:
                v = view_state.get_vertex_e(tower["id"])
                if not v:
                    continue
                sx, sy = camera.world_to_screen(v["x"], v["y"])
                px_radius = int(round(float(tower.get("surveillance_radius", 0.0)) * camera.scale))
                if px_radius > 0:
                    local_pos = (sx - camera.viewport.x, sy - camera.viewport.y)
                    pygame.draw.circle(overlay, theme.SURVEILLANCE_COLOR, local_pos, px_radius)
                    pygame.draw.circle(surface, theme.SURVEILLANCE_OUTLINE_COLOR, (sx, sy), px_radius, 1)

            surface.blit(overlay, camera.viewport.topleft)

            # Highlight watched corridors in G_M (midpoint inside any built tower RV)
            for em in view_state.edges_m:
                orig = view_state.get_vertex_m(em["origin"])
                targ = view_state.get_vertex_m(em["target"])
                if not orig or not targ:
                    continue
                mid_x = (orig["x"] + targ["x"]) / 2.0
                mid_y = (orig["y"] + targ["y"]) / 2.0

                is_watched = False
                for tower in built_towers:
                    tv = view_state.get_vertex_e(tower["id"])
                    if tv and math.hypot(tv["x"] - mid_x, tv["y"] - mid_y) <= float(
                        tower.get("surveillance_radius", 0.0)
                    ):
                        is_watched = True
                        break

                if is_watched:
                    p1 = camera.world_to_screen(orig["x"], orig["y"])
                    p2 = camera.world_to_screen(targ["x"], targ["y"])
                    pygame.draw.line(surface, theme.SUCCESS_COLOR, p1, p2, 3)

        # 2. Minimum Spanning Tree (T_E)
        if ui_state.show_mst:
            for orig_id, targ_id, _ in view_state.mst_edges:
                orig = view_state.get_vertex_e(orig_id)
                targ = view_state.get_vertex_e(targ_id)
                if not orig or not targ:
                    continue
                p1 = camera.world_to_screen(orig["x"], orig["y"])
                p2 = camera.world_to_screen(targ["x"], targ["y"])
                pygame.draw.line(surface, theme.MST_EDGE_COLOR, p1, p2, 3)


class EffectiveRangeLayer(MapLayer):
    z_order = 40

    def draw(
        self,
        surface: pygame.Surface,
        camera: Camera,
        view_state: ViewState,
        ui_state: UIState,
    ) -> None:
        if not ui_state.show_effective_range:
            return

        beta = float(view_state.parameters.get("beta_height", 0.0))
        overlay = pygame.Surface(camera.viewport.size, pygame.SRCALPHA)

        for tower in view_state.towers:
            if not tower.get("is_built"):
                continue
            v = view_state.get_vertex_e(tower["id"])
            if not v or not v.get("soldiers"):
                continue

            height = float(tower.get("height", 0.0))
            max_ref = 0.0
            for s in v["soldiers"]:
                s_type = s["type"] if isinstance(s["type"], TypeSoldier) else TypeSoldier(s["type"])
                r_base = float(SOLDIER_CATALOG[s_type]["range_base"])
                ref = r_base * (1.0 + beta * height)
                if ref > max_ref:
                    max_ref = ref

            if max_ref > 0:
                sx, sy = camera.world_to_screen(v["x"], v["y"])
                px_radius = int(round(max_ref * camera.scale))
                local_pos = (sx - camera.viewport.x, sy - camera.viewport.y)
                pygame.draw.circle(overlay, theme.EFFECTIVE_RANGE_COLOR, local_pos, px_radius)
                pygame.draw.circle(surface, theme.ERROR_COLOR, (sx, sy), px_radius, 1)

        surface.blit(overlay, camera.viewport.topleft)