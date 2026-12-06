from __future__ import annotations

import pygame

from src.views import theme
from src.views.components.side_panel import Panel
from src.views.components.widgets.table import Table
from src.views.ui_state import UIState
from src.views.view_state import ViewState


class ConvoyPanel(Panel):
    key = "convoy"
    title = "Convoy"

    def __init__(self, rect: pygame.Rect, fonts: theme.Fonts, ui_state: UIState) -> None:
        super().__init__(rect)
        self.fonts = fonts
        self.ui_state = ui_state
        self.view_state = ViewState.empty()

        self.machines_table = Table(
            rect=pygame.Rect(0, 0, 100, 150),
            header_font=fonts.small,
            body_font=fonts.small,
            headers=["ID", "Tipo", "Vida", "Estado"],
            col_ratios=[0.20, 0.28, 0.30, 0.22],
        )
        self.corridors_table = Table(
            rect=pygame.Rect(0, 0, 100, 120),
            header_font=fonts.small,
            body_font=fonts.small,
            headers=["Corredor", "t(e)", "w(e)"],
            col_ratios=[0.40, 0.25, 0.35],
        )

    def on_state_changed(self, view_state: ViewState) -> None:
        self.view_state = view_state
        rows: list[list[str]] = []
        for m in view_state.convoy_machines:
            state = "Viva" if m.get("is_alive") else "Destruida"
            life = f"{m.get('current_resistance', 0)}/{m.get('max_resistance', 0)}"
            rows.append([str(m.get("id", "")), str(m.get("type", "")), life, state])
        self.machines_table.set_rows(rows)

        c_rows: list[list[str]] = []
        for em in view_state.edges_m:
            e_id = em["id"]
            t_e = float(em.get("travel_time", 0.0))
            w_e = float(view_state.edge_weights_m.get(e_id, t_e))
            c_rows.append([f"{e_id} {em['origin']}->{em['target']}", f"{t_e:.1f}", f"{w_e:.2f}"])
        self.corridors_table.set_rows(c_rows)

    def _sync_layout(self) -> None:
        pad = theme.PADDING
        x = self.rect.x + pad
        w = max(40, self.rect.width - pad * 2)
        info_h = 96
        top = self.rect.y + 34 + info_h
        # split remaining area between machines and corridors
        remaining = max(120, self.rect.bottom - top - pad)
        machines_h = max(90, int(remaining * 0.55))
        corridors_h = max(70, remaining - machines_h - 26)
        self.machines_table.rect = pygame.Rect(x, top, w, machines_h)
        self.corridors_table.rect = pygame.Rect(x, top + machines_h + 26, w, corridors_h)

    def handle_event(self, event: pygame.event.Event) -> bool:
        self._sync_layout()
        if self.machines_table.handle_event(event):
            return True
        return self.corridors_table.handle_event(event)

    def draw(self, surface: pygame.Surface) -> None:
        self._sync_layout()
        prev_clip = surface.get_clip()
        surface.set_clip(self.rect)

        hdr = self.fonts.subtitle.render("Convoy Enemigo", True, theme.TEXT_COLOR)
        surface.blit(hdr, (self.rect.x + theme.PADDING, self.rect.y + 10))

        convoy = self.view_state.convoy or {}
        route = convoy.get("route", [])
        route_txt = " -> ".join(route) if route else "(sin ruta)"
        if len(route_txt) > 38:
            route_txt = route_txt[:35] + "..."
        lines = [
            f"Estado: {convoy.get('state', 'N/A')}  Vivas: {convoy.get('living_machines', 0)}/{convoy.get('total_machines', 0)}",
            f"Posicion: {convoy.get('current_origin', '?')} -> {convoy.get('current_target', '?')}  ({float(convoy.get('edge_progress_ratio', 0.0))*100:.0f}%)",
            f"Ruta: {route_txt}",
            f"Dist/Restante: {float(convoy.get('distance_traveled', 0.0)):.1f} / {float(convoy.get('remaining_route_distance', 0.0)):.1f}",
        ]
        y = self.rect.y + 34
        for line in lines:
            surf = self.fonts.small.render(line, True, theme.MUTED_TEXT)
            surface.blit(surf, (self.rect.x + theme.PADDING, y))
            y += 18

        # section labels
        m_label = self.fonts.small.render("Maquinas", True, theme.CONVOY_COLOR)
        surface.blit(m_label, (self.rect.x + theme.PADDING, self.machines_table.rect.y - 18))
        c_label = self.fonts.small.render("Corredores G_M (w(e))", True, theme.ACCENT_COLOR)
        surface.blit(c_label, (self.rect.x + theme.PADDING, self.corridors_table.rect.y - 18))

        self.machines_table.draw(surface)
        self.corridors_table.draw(surface)
        surface.set_clip(prev_clip)
