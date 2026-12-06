from __future__ import annotations
from src.views.layers.decor_layer import (
    CompassLayer, CornerBracketsLayer, ScaleBarLayer, TowerHaloLayer,
)
import pygame

from src.views import theme
from src.views.app_view import AppView, Screen
from src.views.components.event_log import EventLog
from src.views.components.map_view import MapView
from src.views.components.side_panel import SidePanel
from src.views.components.top_bar import TopBar
from src.views.layers.entities_layer import EntitiesLayer
from src.views.layers.graph_layers import (
    EffectiveRangeLayer,
    GraphELayer,
    GraphMLayer,
    PlanningLayer,
)
from src.views.panels.convoy_panel import ConvoyPanel
from src.views.panels.info_panel import InfoPanel
from src.views.panels.params_panel import ParamsPanel
from src.views.panels.routes_panel import RoutesPanel
from src.views.panels.soldiers_panel import SoldiersPanel
from src.views.panels.transport_panel import TransportPanel
from src.views.screens.planning_screen import RoutePreviewLayer
from src.views.ui_state import UIState
from src.views.view_state import ViewState


class SimulationScreen(Screen):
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
        side_rect = pygame.Rect(win_w - side_w, top_h, side_w, win_h - top_h)

        self.top_bar = TopBar(
            top_rect,
            self.fonts,
            self.app.ui_state,
            show_playback_controls=True,
            on_end_simulation=self._on_end_simulation,
        )
        self.map_view = MapView(map_rect, self.fonts, self.app.ui_state)
        self.event_log = EventLog(log_rect, self.fonts)
        self.side_panel = SidePanel(side_rect, self.fonts, self.app.ui_state)

        # Map layers
        self.entities_layer = EntitiesLayer(self.fonts)
        self.map_view.register_layer(GraphMLayer(self.fonts))
        self.map_view.register_layer(GraphELayer(self.fonts))
        self.map_view.register_layer(PlanningLayer())
        self.map_view.register_layer(EffectiveRangeLayer())
        self.entities_layer.z_order = 50
        self.map_view.register_layer(self.entities_layer)
        self.map_view.register_layer(RoutePreviewLayer())
        self.map_view.register_layer(TowerHaloLayer())
        self.map_view.register_layer(ScaleBarLayer(self.fonts))
        self.map_view.register_layer(CompassLayer(self.fonts))
        self.map_view.register_layer(CornerBracketsLayer())
        

        # Tabs (Integrante 2 first, then supporting tabs)
        content_r = self.side_panel.content_rect
        self.side_panel.add_tab(SoldiersPanel(content_r, self.fonts, self.app))
        self.side_panel.add_tab(TransportPanel(content_r, self.fonts, self.app))
        self.side_panel.add_tab(ConvoyPanel(content_r, self.fonts, self.app.ui_state))
        self.side_panel.add_tab(InfoPanel(content_r, self.fonts, self.app))
        self.side_panel.add_tab(
            RoutesPanel(content_r, self.fonts, self.app.ui_state, self.app.commands)
        )
        self.side_panel.add_tab(
            ParamsPanel(
                            content_r,
                            self.fonts,
                            self.app.ui_state,
                            self.app.commands,
                            on_fit_map=self.map_view.fit_to_world,
                            on_params_updated=self.app.refresh_state,
                            editable=False,
                        )
        )

    def _on_end_simulation(self) -> None:
        self.app.ui_state.reset_for_new_scenario()
        self.app.transition_to("LOAD")

    def on_enter(self, view_state: ViewState) -> None:
        # keep current camera fit from planning; ensure we have state
        if not self.map_view._fitted:
            self.map_view.fit_to_world()
            self.map_view._fitted = True
        self.on_state_changed(view_state)

    def on_state_changed(self, view_state: ViewState) -> None:
        self.top_bar.update_state(view_state)
        self.map_view.update_state(view_state)
        self.event_log.update_state(view_state)
        self.side_panel.on_state_changed(view_state)

    def handle_event(self, event: pygame.event.Event) -> bool:
        if (
            event.type == pygame.KEYDOWN
            and event.key == pygame.K_SPACE
            and not getattr(event, "repeat", False)
        ):
            self.app.ui_state.toggle_pause()
            return True
        if self.top_bar.handle_event(event):
            return True
        if self.side_panel.handle_event(event):
            return True
        if self.map_view.handle_event(event):
            return True
        if self.event_log.handle_event(event):
            return True
        return False

    def update(self, dt: float) -> None:
        self.entities_layer.update(dt)
        self.side_panel.update(dt)

    def draw(self, surface: pygame.Surface) -> None:
        self.map_view.draw(surface)
        self.top_bar.draw(surface)
        self.event_log.draw(surface)
        self.side_panel.draw(surface)
