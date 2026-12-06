from __future__ import annotations

from dataclasses import dataclass
import pygame
from src.views import theme
from src.views.components.base_component import BaseComponent
from src.views.ui_state import UIState
from src.views.view_state import ViewState


@dataclass
class Camera:
    viewport: pygame.Rect
    scale: float = 6.0
    offset_x: float = 0.0
    offset_y: float = 0.0

    def world_to_screen(self, wx: float, wy: float) -> tuple[int, int]:
        sx = int(round(self.viewport.x + self.offset_x + wx * self.scale))
        sy = int(round(self.viewport.y + self.offset_y + wy * self.scale))
        return sx, sy

    def screen_to_world(self, sx: int, sy: int) -> tuple[float, float]:
        if self.scale == 0:
            return 0.0, 0.0
        wx = (sx - self.viewport.x - self.offset_x) / self.scale
        wy = (sy - self.viewport.y - self.offset_y) / self.scale
        return wx, wy


class MapLayer:
    z_order: int = 0
    visible: bool = True

    def is_visible(self, ui_state: UIState) -> bool:
        return self.visible

    def draw(
        self,
        surface: pygame.Surface,
        camera: Camera,
        view_state: ViewState,
        ui_state: UIState,
    ) -> None:
        pass

    def hit_test(
        self,
        world_pos: tuple[float, float],
        camera: Camera,
        view_state: ViewState,
    ) -> tuple[str, str] | None:
        """Return ('vertex', id) or ('edge', id) or None."""
        return None


class MapView(BaseComponent):
    MIN_SCALE = 1.5
    MAX_SCALE = 30.0

    def __init__(
        self,
        rect: pygame.Rect,
        fonts: theme.Fonts,
        ui_state: UIState,
    ) -> None:
        super().__init__(rect)
        self.fonts = fonts
        self.ui_state = ui_state
        self.view_state = ViewState.empty()
        self.layers: list[MapLayer] = []
        self.camera = Camera(viewport=rect)
        self._dragging = False
        self._drag_last_pos: tuple[int, int] = (0, 0)
        self._fitted = False

    def register_layer(self, layer: MapLayer) -> None:
        self.layers.append(layer)
        self.layers.sort(key=lambda lyr: lyr.z_order)

    def clear_layers(self) -> None:
        self.layers.clear()

    def update_state(self, view_state: ViewState) -> None:
        self.view_state = view_state
        if not self._fitted and (view_state.vertices or view_state.vertices_m):
            self.fit_to_world()
            self._fitted = True

    def reset_camera_fit(self) -> None:
        self._fitted = False

    def fit_to_world(self, padding_px: int = 48) -> None:
        xs: list[float] = []
        ys: list[float] = []
        for v in self.view_state.vertices:
            xs.append(float(v["x"]))
            ys.append(float(v["y"]))
        for v in self.view_state.vertices_m:
            xs.append(float(v["x"]))
            ys.append(float(v["y"]))

        if not xs or not ys:
            return

        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        world_w = max(max_x - min_x, 1.0)
        world_h = max(max_y - min_y, 1.0)

        avail_w = max(self.rect.width - padding_px * 2, 50)
        avail_h = max(self.rect.height - padding_px * 2, 50)
        scale = min(avail_w / world_w, avail_h / world_h)
        scale = max(self.MIN_SCALE, min(self.MAX_SCALE, scale))

        center_wx = (min_x + max_x) / 2.0
        center_wy = (min_y + max_y) / 2.0

        self.camera.scale = scale
        self.camera.offset_x = (self.rect.width / 2.0) - center_wx * scale
        self.camera.offset_y = (self.rect.height / 2.0) - center_wy * scale
        self._sync_ui_camera()

    def world_to_screen(self, wx: float, wy: float) -> tuple[int, int]:
        return self.camera.world_to_screen(wx, wy)

    def screen_to_world(self, sx: int, sy: int) -> tuple[float, float]:
        return self.camera.screen_to_world(sx, sy)

    def _sync_ui_camera(self) -> None:
        self.ui_state.camera_zoom = self.camera.scale
        self.ui_state.camera_offset_x = self.camera.offset_x
        self.ui_state.camera_offset_y = self.camera.offset_y

    def handle_event(self, event: pygame.event.Event) -> bool:
        if event.type == pygame.MOUSEWHEEL and self.rect.collidepoint(pygame.mouse.get_pos()):
            mx, my = pygame.mouse.get_pos()
            wx, wy = self.camera.screen_to_world(mx, my)
            factor = 1.15 if event.y > 0 else (1.0 / 1.15)
            new_scale = max(self.MIN_SCALE, min(self.MAX_SCALE, self.camera.scale * factor))
            self.camera.scale = new_scale
            self.camera.offset_x = (mx - self.rect.x) - wx * new_scale
            self.camera.offset_y = (my - self.rect.y) - wy * new_scale
            self._sync_ui_camera()
            return True

        if event.type == pygame.MOUSEBUTTONDOWN and event.button in (2, 3):
            if self.rect.collidepoint(event.pos):
                self._dragging = True
                self._drag_last_pos = event.pos
                return True

        if event.type == pygame.MOUSEBUTTONUP and event.button in (2, 3):
            if self._dragging:
                self._dragging = False
                return True

        if event.type == pygame.MOUSEMOTION and self._dragging:
            dx = event.pos[0] - self._drag_last_pos[0]
            dy = event.pos[1] - self._drag_last_pos[1]
            self._drag_last_pos = event.pos
            self.camera.offset_x += dx
            self.camera.offset_y += dy
            self._sync_ui_camera()
            return True

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if not self.rect.collidepoint(event.pos):
                return False
            world_pos = self.camera.screen_to_world(event.pos[0], event.pos[1])
            hit = self._pick_element(world_pos)
            if hit is not None:
                kind, elem_id = hit
                if kind == "vertex":
                    self.ui_state.selected_vertex_id = elem_id
                    self.ui_state.selected_edge_id = None
                elif kind == "edge":
                    self.ui_state.selected_edge_id = elem_id
                    self.ui_state.selected_vertex_id = None
            else:
                self.ui_state.selected_vertex_id = None
                self.ui_state.selected_edge_id = None
            return True

        return False

    def _pick_element(self, world_pos: tuple[float, float]) -> tuple[str, str] | None:
        """Vertex selection always takes priority over edge selection."""
        edge_hit: tuple[str, str] | None = None
        for layer in reversed(self.layers):
            if not layer.is_visible(self.ui_state):
                continue
            hit = layer.hit_test(world_pos, self.camera, self.view_state)
            if hit is None:
                continue
            if hit[0] == "vertex":
                return hit
            if hit[0] == "edge" and edge_hit is None:
                edge_hit = hit
        return edge_hit

    def draw(self, surface: pygame.Surface) -> None:
        self.camera.viewport = self.rect
        prev_clip = surface.get_clip()
        surface.set_clip(self.rect)

        pygame.draw.rect(surface, theme.BG_COLOR, self.rect)
        self._draw_grid(surface)

        for layer in self.layers:
            if layer.is_visible(self.ui_state):
                layer.draw(surface, self.camera, self.view_state, self.ui_state)

        pygame.draw.rect(surface, theme.BORDER_COLOR, self.rect, width=1)
        surface.set_clip(prev_clip)

    def _draw_grid(self, surface: pygame.Surface) -> None:
        step = max(24, int(10 * self.camera.scale))
        start_x = self.rect.x + int(self.camera.offset_x % step)
        start_y = self.rect.y + int(self.camera.offset_y % step)
        grid_color = theme.GRID_COLOR

        for x in range(start_x, self.rect.right, step):
            pygame.draw.line(surface, grid_color, (x, self.rect.y), (x, self.rect.bottom), 1)
        for y in range(start_y, self.rect.bottom, step):
            pygame.draw.line(surface, grid_color, (self.rect.x, y), (self.rect.right, y), 1)