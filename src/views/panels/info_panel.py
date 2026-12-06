from __future__ import annotations

import pygame

from src.views import theme
from src.views.app_view import AppView
from src.views.components.side_panel import Panel
from src.views.components.widgets.button import Button
from src.views.components.widgets.table import Table
from src.views.view_state import ViewState


class InfoPanel(Panel):
    key = "info"
    title = "Info"
    SELECTION_BOX_HEIGHT = 185

    def __init__(self, rect: pygame.Rect, fonts: theme.Fonts, app: AppView) -> None:
        super().__init__(rect)
        self.fonts = fonts
        self.app = app
        self.view_state = ViewState.empty()
        self._status = ""
        self._status_ok = True
        self._selection_lines: list[tuple[str, tuple[int, int, int]]] = []
        self._selection_box_height = self.SELECTION_BOX_HEIGHT

        self.mst_table = Table(
            rect=pygame.Rect(0, 0, 100, 150),
            header_font=fonts.small,
            body_font=fonts.small,
            headers=["Origen", "Destino", "Costo"],
            col_ratios=[0.33, 0.33, 0.34],
        )
        self.build_button = Button(
            rect=pygame.Rect(0, 0, 100, 30),
            text="Construir torre",
            font=fonts.small,
            on_click=self._build_selected_tower,
            bg_color=theme.SUCCESS_COLOR,
        )
        self._show_build_button = False

    def on_state_changed(self, view_state: ViewState) -> None:
        self.view_state = view_state
        rows = [[u, v, f"{cost:.1f}"] for u, v, cost in view_state.mst_edges]
        self.mst_table.set_rows(rows)

    def _build_selected_tower(self) -> None:
        tower_id = self.app.ui_state.selected_vertex_id
        if not tower_id:
            self._status_ok = False
            self._status = "Selecciona una torre candidata en el mapa."
            return
        result = self.app.commands.build_tower(tower_id)
        self._status_ok = result.ok
        self._status = result.explanation if result.ok else result.reason
        self.app.refresh_state()

    def _build_selection_lines(self) -> list[tuple[str, tuple[int, int, int]]]:
        vs = self.view_state
        v_id = self.app.ui_state.selected_vertex_id
        e_id = self.app.ui_state.selected_edge_id
        self._show_build_button = False

        if v_id:
            ve = vs.get_vertex_e(v_id)
            if ve:
                lines = [
                    (f"Vertice G_E: {v_id} ({ve.get('type')})", theme.ACCENT_COLOR),
                    (f"Coordenadas: ({ve['x']:.1f}, {ve['y']:.1f})", theme.TEXT_COLOR),
                ]
                tower = vs.get_tower(v_id)
                if tower:
                    estado = "Construida" if tower.get("is_built") else "Candidata (sin construir)"
                    lines.append((f"Estado torre: {estado}", theme.TOWER_BUILT_COLOR))
                    lines.append((f"Altura (z): {tower.get('height', 0)} m", theme.TEXT_COLOR))
                    lines.append((f"Radio vigilancia (RV): {tower.get('surveillance_radius', 0)}", theme.TEXT_COLOR))
                    lines.append(
                        (
                            f"Cupo: {tower.get('occupied', 0)}/{tower.get('capacity', 3)} "
                            f"(Res: {tower.get('reserved', 0)})",
                            theme.TEXT_COLOR,
                        )
                    )
                    built = sum(1 for t in vs.towers if t.get("is_built"))
                    kmax = vs.parameters.get("max_towers_k", 0)
                    lines.append((f"Torres construidas: {built}/{kmax}", theme.MUTED_TEXT))
                    if not tower.get("is_built"):
                        self._show_build_button = True
                        lines.append(("Accion: puedes construir esta torre.", theme.WARNING_COLOR))
                soldiers = ve.get("soldiers", [])
                lines.append((f"Soldados presentes: {len(soldiers)}", theme.SOLDIER_COLOR))
                for s in soldiers[:5]:
                    s_type = getattr(s["type"], "value", s["type"])
                    lines.append((f"  - {s['id']} ({s_type})", theme.MUTED_TEXT))
                return lines

            vm = vs.get_vertex_m(v_id)
            if vm:
                role = "Entrada Convoy" if vm.get("is_entry") else ("Salida Objetivo" if vm.get("is_exit") else "Nodo Transito")
                return [
                    (f"Vertice G_M: {v_id}", theme.GM_ENTRY_COLOR),
                    (f"Rol: {role}", theme.TEXT_COLOR),
                    (f"Coordenadas: ({vm['x']:.1f}, {vm['y']:.1f})", theme.TEXT_COLOR),
                ]

        if e_id:
            for r in vs.roads:
                if r["id"] == e_id:
                    return [
                        (f"Camino G_E: {e_id}", theme.GE_ROAD_COLOR),
                        (f"Tramo: {r['origin']} -> {r['target']}", theme.TEXT_COLOR),
                        (f"Tiempo a pie: {r['walk_time']} s", theme.TEXT_COLOR),
                        (f"Tiempo moto: {r['moto_time'] or 'No permitido'}", theme.TEXT_COLOR),
                    ]
            for b in vs.bridges:
                if b["id"] == e_id:
                    status = "Operativo" if b.get("available", True) else "COLAPSADO"
                    col = theme.SUCCESS_COLOR if b.get("available", True) else theme.ERROR_COLOR
                    return [
                        (f"Puente G_E: {e_id} [{status}]", col),
                        (f"Tramo: {b['origin']} -> {b['target']}", theme.TEXT_COLOR),
                        (f"Resistencia: {b['resistance']}/{b['max_resistance']}", theme.TEXT_COLOR),
                        (f"Tiempo a pie: {b['walk_time']} s | Moto: {b['moto_time']} s", theme.TEXT_COLOR),
                    ]
            for em in vs.edges_m:
                if em["id"] == e_id:
                    w_e = vs.edge_weights_m.get(e_id, em["travel_time"])
                    return [
                        (f"Corredor G_M: {e_id}", theme.GM_EDGE_COLOR),
                        (f"Tramo: {em['origin']} -> {em['target']}", theme.TEXT_COLOR),
                        (f"Longitud: {em['length']} | Velocidad: {em['speed']}", theme.TEXT_COLOR),
                        (f"Tiempo base t(e): {em['travel_time']:.2f} s", theme.TEXT_COLOR),
                        (f"Peso dinamico w(e): {w_e:.2f}", theme.WARNING_COLOR),
                    ]

        return [
            ("Haz clic en un nodo o arista del mapa", theme.MUTED_TEXT),
            ("para inspeccionar sus propiedades.", theme.MUTED_TEXT),
        ]

    def _sync_layout(self) -> None:
        pad = theme.PADDING
        w = max(40, self.rect.width - pad * 2)
        self._selection_lines = self._build_selection_lines()
        self._selection_box_height = max(
            self.SELECTION_BOX_HEIGHT,
            len(self._selection_lines) * 20 + 20,
        )
        box_bottom = self.rect.y + 34 + self._selection_box_height
        self.build_button.rect = pygame.Rect(
            self.rect.x + pad,
            box_bottom + 6,
            w,
            30,
        )

        selection_bottom = (
            self.build_button.rect.bottom if self._show_build_button else box_bottom
        )
        if self._status:
            status_y = (
                self.build_button.rect.bottom + 2
                if self._show_build_button
                else box_bottom + 4
            )
            selection_bottom = status_y + self.fonts.small.get_linesize()

        table_top = (
            selection_bottom
            + pad
            + self.fonts.subtitle.get_linesize()
            + 8
        )
        table_h = max(70, self.rect.bottom - table_top - pad)
        self.mst_table.rect = pygame.Rect(self.rect.x + pad, table_top, w, table_h)

    def handle_event(self, event: pygame.event.Event) -> bool:
        self._sync_layout()
        if self._show_build_button and self.build_button.handle_event(event):
            return True
        return self.mst_table.handle_event(event)

    def draw(self, surface: pygame.Surface) -> None:
        self._sync_layout()
        prev_clip = surface.get_clip()
        surface.set_clip(self.rect)

        hdr = self.fonts.subtitle.render("Elemento Seleccionado", True, theme.TEXT_COLOR)
        surface.blit(hdr, (self.rect.x + theme.PADDING, self.rect.y + 10))

        box = pygame.Rect(
            self.rect.x + theme.PADDING,
            self.rect.y + 34,
            self.rect.width - theme.PADDING * 2,
            self._selection_box_height,
        )
        pygame.draw.rect(surface, theme.SURFACE_BG, box, border_radius=theme.BORDER_RADIUS)
        pygame.draw.rect(surface, theme.BORDER_COLOR, box, width=1, border_radius=theme.BORDER_RADIUS)

        y = box.y + 10
        for text, color in self._selection_lines:
            surf = self.fonts.small.render(text, True, color)
            surface.blit(surf, (box.x + 10, y))
            y += 20

        if self._show_build_button:
            self.build_button.draw(surface)

        if self._status:
            color = theme.SUCCESS_COLOR if self._status_ok else theme.ERROR_COLOR
            msg = self._status if len(self._status) <= 52 else self._status[:49] + "..."
            status_surf = self.fonts.small.render(msg, True, color)
            status_y = self.build_button.rect.bottom + 2 if self._show_build_button else box.bottom + 4
            surface.blit(status_surf, (self.rect.x + theme.PADDING, status_y))

        mst_hdr = self.fonts.subtitle.render(
            f"Arbol de Expansion Minima T_E ({len(self.view_state.mst_edges)})",
            True,
            theme.MST_EDGE_COLOR,
        )
        mst_hdr_y = (
            self.mst_table.rect.y - self.fonts.subtitle.get_linesize() - 8
        )
        surface.blit(mst_hdr, (self.rect.x + theme.PADDING, mst_hdr_y))
        self.mst_table.draw(surface)

        surface.set_clip(prev_clip)
