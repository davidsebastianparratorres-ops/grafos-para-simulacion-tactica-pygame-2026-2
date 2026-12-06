
from __future__ import annotations
from src.views.layers.decor_layer import (
    CompassLayer, CornerBracketsLayer, ScaleBarLayer, TowerHaloLayer,
)
import pygame

from src.views import theme
from src.views.app_view import AppView, Screen
from src.views.components.event_log import EventLog
from src.views.components.map_view import Camera, MapLayer, MapView
from src.views.components.side_panel import SidePanel
from src.views.components.top_bar import TopBar
from src.views.components.widgets.button import Button
from src.views.layers.graph_layers import (
    EffectiveRangeLayer,
    GraphELayer,
    GraphMLayer,
    PlanningLayer,
)
from src.views.panels.info_panel import InfoPanel
from src.views.panels.params_panel import ParamsPanel
from src.views.panels.routes_panel import RoutesPanel
from src.views.ui_state import UIState
from src.views.view_state import ViewState


class RoutePreviewLayer(MapLayer):
    z_order = 60

    def draw(
        self,
        surface: pygame.Surface,
        camera: Camera,
        view_state: ViewState,
        ui_state: UIState,
    ) -> None:
        if len(ui_state.preview_route) < 2:
            return
        points: list[tuple[int, int]] = []
        for v_id in ui_state.preview_route:
            v = view_state.get_vertex_e(v_id)
            if v:
                points.append(camera.world_to_screen(v["x"], v["y"]))
        if len(points) >= 2:
            pygame.draw.lines(surface, theme.ROUTE_PREVIEW_COLOR, False, points, width=4)
            for pt in points:
                pygame.draw.circle(surface, theme.ROUTE_PREVIEW_COLOR, pt, 6)


class PlanningScreen(Screen):
    ACTION_BAR_HEIGHT = 44

    def __init__(self, app_view: AppView) -> None:
        super().__init__(app_view.window_rect)
        self.app = app_view
        self.fonts = app_view.fonts

        win_w, win_h = theme.WINDOW_SIZE
        top_h = theme.TOP_BAR_HEIGHT
        side_w = theme.SIDE_PANEL_WIDTH
        log_h = theme.EVENT_LOG_HEIGHT

        top_rect = pygame.Rect(0, 0, win_w, top_h)
        map_rect = pygame.Rect(0, top_h, win_w - side_w, win_h - top_h - log_h)
        log_rect = pygame.Rect(0, win_h - log_h, win_w - side_w, log_h)
        side_rect = pygame.Rect(
            win_w - side_w, top_h, side_w, win_h - top_h - self.ACTION_BAR_HEIGHT
        )
        action_rect = pygame.Rect(
            win_w - side_w,
            win_h - self.ACTION_BAR_HEIGHT,
            side_w,
            self.ACTION_BAR_HEIGHT,
        )

        self.top_bar = TopBar(
            top_rect, self.fonts, self.app.ui_state, show_playback_controls=False
        )
        self.map_view = MapView(map_rect, self.fonts, self.app.ui_state)
        self.event_log = EventLog(log_rect, self.fonts)
        self.side_panel = SidePanel(side_rect, self.fonts, self.app.ui_state)
        self.action_rect = action_rect

        # Register Integrante 1 map layers
        self.map_view.register_layer(GraphMLayer(self.fonts))
        self.map_view.register_layer(GraphELayer(self.fonts))
        self.map_view.register_layer(PlanningLayer())
        self.map_view.register_layer(EffectiveRangeLayer())
        self.map_view.register_layer(RoutePreviewLayer())
        self.map_view.register_layer(TowerHaloLayer())
        self.map_view.register_layer(ScaleBarLayer(self.fonts))
        self.map_view.register_layer(CompassLayer(self.fonts))
        self.map_view.register_layer(CornerBracketsLayer())
        

        # Register Integrante 1 tabs
        content_r = self.side_panel.content_rect
        self.side_panel.add_tab(
            ParamsPanel(
                content_r,
                self.fonts,
                self.app.ui_state,
                self.app.commands,
                on_fit_map=self.map_view.fit_to_world,
                on_params_updated=self.app.refresh_state,
                editable=True,
            )
        )
        self.side_panel.add_tab(InfoPanel(content_r, self.fonts, self.app))
        self.side_panel.add_tab(
            RoutesPanel(content_r, self.fonts, self.app.ui_state, self.app.commands)
        )

        # Bottom action buttons under side panel
        btn_w = (side_w - theme.PADDING * 3) // 2
        self.back_button = Button(
            rect=pygame.Rect(
                action_rect.x + theme.PADDING, action_rect.y + 6, btn_w, 32
            ),
            text="Cambiar JSON",
            font=self.fonts.small,
            on_click=self._on_back_to_load,
            bg_color=theme.SURFACE_BG,
            hover_color=theme.SURFACE_HOVER,
        )
        self.start_button = Button(
            rect=pygame.Rect(
                self.back_button.rect.right + theme.PADDING,
                action_rect.y + 6,
                btn_w,
                32,
            ),
            text="Iniciar Combate",
            font=self.fonts.small,
            on_click=self._on_start_combat,
            bg_color=theme.SUCCESS_COLOR,
        )

    def on_enter(self, view_state: ViewState) -> None:
        self.map_view.reset_camera_fit()
        self.on_state_changed(view_state)

    def on_state_changed(self, view_state: ViewState) -> None:
        self.top_bar.update_state(view_state)
        self.map_view.update_state(view_state)
        self.event_log.update_state(view_state)
        self.side_panel.on_state_changed(view_state)

    def _on_back_to_load(self) -> None:
        self.app.transition_to("LOAD")

    def _on_start_combat(self) -> None:
        res = self.app.commands.start_combat()
        if res.ok:
            self.app.ui_state.clear_route_preview()
            self.app.transition_to("SIMULATION")

    def handle_event(self, event: pygame.event.Event) -> bool:
        if self.back_button.handle_event(event):
            return True
        if self.start_button.handle_event(event):
            return True
        if self.side_panel.handle_event(event):
            return True
        if self.map_view.handle_event(event):
            return True
        if self.event_log.handle_event(event):
            return True
        return False

    def update(self, dt: float) -> None:
        self.side_panel.update(dt)

    def draw(self, surface: pygame.Surface) -> None:
        self.map_view.draw(surface)
        self.top_bar.draw(surface)
        self.event_log.draw(surface)
        self.side_panel.draw(surface)

        pygame.draw.rect(surface, theme.PANEL_BG, self.action_rect)
        pygame.draw.rect(surface, theme.BORDER_COLOR, self.action_rect, width=1)
        self.back_button.draw(surface)
        self.start_button.draw(surface)
