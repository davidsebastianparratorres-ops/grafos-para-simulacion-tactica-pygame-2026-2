from __future__ import annotations

import pygame

from src.models.TransportMode import TransportMode
from src.models.TypeSoldier import TypeSoldier
from src.views import theme
from src.views.app_view import AppView
from src.views.components.side_panel import Panel
from src.views.components.widgets.button import Button
from src.views.components.widgets.dropdown import Dropdown
from src.views.view_state import ViewState


class TransportPanel(Panel):
    key = "transport"
    title = "Transporte"

    def __init__(self, rect: pygame.Rect, fonts: theme.Fonts, app: AppView) -> None:
        super().__init__(rect)
        self.fonts = fonts
        self.app = app
        self.view_state = ViewState.empty()
        self._status = "Selecciona origen, destino, modo y soldados."
        self._status_ok = True
        self._selected_soldier_ids: set[str] = set()

        self.origin_dd = Dropdown(pygame.Rect(0, 0, 100, 28), fonts.small, placeholder="Origen",
                                  on_change=lambda _v: self._on_origin_changed())
        self.target_dd = Dropdown(pygame.Rect(0, 0, 100, 28), fonts.small, placeholder="Destino")
        self.mode_dd = Dropdown(
            pygame.Rect(0, 0, 100, 28),
            fonts.small,
            options=[
                ("walk", "A pie"),
                ("moto", "Motocicleta"),
                ("helicopter", "Helicoptero"),
            ],
        )

        self.preview_button = Button(
            rect=pygame.Rect(0, 0, 100, 30),
            text="Prever ruta",
            font=fonts.small,
            on_click=self._preview_route,
            bg_color=theme.SURFACE_BG,
            hover_color=theme.SURFACE_HOVER,
        )
        self.clear_button = Button(
            rect=pygame.Rect(0, 0, 100, 30),
            text="Limpiar",
            font=fonts.small,
            on_click=self._clear,
            bg_color=theme.SURFACE_BG,
            hover_color=theme.SURFACE_HOVER,
        )
        self.send_button = Button(
            rect=pygame.Rect(0, 0, 100, 32),
            text="Confirmar traslado",
            font=fonts.small,
            on_click=self._send,
            bg_color=theme.SUCCESS_COLOR,
        )
        self._soldier_buttons: list[Button] = []

    def on_state_changed(self, view_state: ViewState) -> None:
        self.view_state = view_state
        options = [(v["id"], f"{v['id']} ({v.get('type', '')})") for v in view_state.vertices]
        self.origin_dd.set_options(options, keep_selection=True)
        self.target_dd.set_options(options, keep_selection=True)
        origin = self.origin_dd.selected_value
        available = {s["id"] for s in self._soldiers_at(origin)} if origin else set()
        self._selected_soldier_ids = {sid for sid in self._selected_soldier_ids if sid in available}
        self.app.ui_state.selected_soldier_ids = list(self._selected_soldier_ids)
        self._rebuild_soldier_buttons()

    def _soldiers_at(self, vertex_id: str | None) -> list[dict]:
        if not vertex_id:
            return []
        v = self.view_state.get_vertex_e(str(vertex_id))
        if not v:
            return []
        return list(v.get("soldiers", []))

    def _on_origin_changed(self) -> None:
        self._selected_soldier_ids.clear()
        self.app.ui_state.selected_soldier_ids.clear()
        self._rebuild_soldier_buttons()

    def _rebuild_soldier_buttons(self) -> None:
        self._soldier_buttons = []
        origin = self.origin_dd.selected_value
        for s in self._soldiers_at(origin):
            sid = str(s.get("id"))
            stype = s.get("type")
            name = stype.value if isinstance(stype, TypeSoldier) else str(stype)
            selected = sid in self._selected_soldier_ids
            prefix = "[x]" if selected else "[ ]"
            btn = Button(
                rect=pygame.Rect(0, 0, 100, 24),
                text=f"{prefix} {sid} ({name})",
                font=self.fonts.small,
                on_click=lambda i=sid: self._toggle_soldier(i),
                bg_color=theme.ACCENT_COLOR if selected else theme.SURFACE_BG,
                hover_color=theme.ACCENT_HOVER if selected else theme.SURFACE_HOVER,
            )
            self._soldier_buttons.append(btn)

    def _toggle_soldier(self, soldier_id: str) -> None:
        if soldier_id in self._selected_soldier_ids:
            self._selected_soldier_ids.remove(soldier_id)
        else:
            self._selected_soldier_ids.add(soldier_id)
        self.app.ui_state.selected_soldier_ids = list(self._selected_soldier_ids)
        self._rebuild_soldier_buttons()

    def _preview_route(self) -> None:
        origin = self.origin_dd.selected_value
        target = self.target_dd.selected_value
        mode = self.mode_dd.selected_value
        if not origin or not target or not mode:
            self._status_ok = False
            self._status = "Selecciona origen, destino y modo."
            return
        path = self.app.commands.preview_route(str(origin), str(target), str(mode))
        self.app.ui_state.preview_route = path
        self.app.ui_state.preview_mode = str(mode)
        if path:
            self._status_ok = True
            self._status = f"Ruta propuesta: {' -> '.join(path)}"
        else:
            self._status_ok = False
            self._status = "No hay ruta disponible para esa seleccion."

    def _clear(self) -> None:
        self._selected_soldier_ids.clear()
        self.app.ui_state.clear_selection()
        self.app.ui_state.clear_route_preview()
        self._status_ok = True
        self._status = "Seleccion limpiada."
        self._rebuild_soldier_buttons()

    def _send(self) -> None:
        origin = self.origin_dd.selected_value
        target = self.target_dd.selected_value
        mode = self.mode_dd.selected_value
        ids = list(self._selected_soldier_ids)
        if not origin or not target or not mode:
            self._status_ok = False
            self._status = "Faltan origen, destino o modo."
            return
        if not ids:
            self._status_ok = False
            self._status = "Debes seleccionar al menos un soldado."
            return

        if mode == "helicopter":
            result = self.app.commands.request_helicopter_flight(ids, str(origin), str(target))
        else:
            result = self.app.commands.request_ground_move(ids, str(origin), str(target), str(mode))

        self._status_ok = result.ok
        self._status = result.explanation if result.ok else result.reason
        if result.ok:
            self._selected_soldier_ids.clear()
            self.app.ui_state.selected_soldier_ids.clear()
            self.app.ui_state.clear_route_preview()
            self.app.refresh_state()

    def _sync_layout(self) -> None:
        pad = theme.PADDING
        x = self.rect.x + pad
        w = max(40, self.rect.width - pad * 2)
        self.origin_dd.rect = pygame.Rect(x, self.rect.y + 34, w, 28)
        self.target_dd.rect = pygame.Rect(x, self.rect.y + 70, w, 28)
        self.mode_dd.rect = pygame.Rect(x, self.rect.y + 106, w, 28)

        half = (w - 8) // 2
        self.preview_button.rect = pygame.Rect(x, self.rect.y + 142, half, 30)
        self.clear_button.rect = pygame.Rect(x + half + 8, self.rect.y + 142, half, 30)
        self.send_button.rect = pygame.Rect(x, self.rect.y + 178, w, 32)

        list_top = self.rect.y + 236
        y = list_top
        max_y = self.rect.bottom - 30
        for btn in self._soldier_buttons:
            if y + 24 > max_y:
                btn.rect = pygame.Rect(-1000, -1000, 0, 0)  # hide overflow
                continue
            btn.rect = pygame.Rect(x, y, w, 24)
            y += 28

    def handle_event(self, event: pygame.event.Event) -> bool:
        self._sync_layout()
        for dd in (self.origin_dd, self.target_dd, self.mode_dd):
            if dd.is_open:
                return dd.handle_event(event)
        for dd in (self.origin_dd, self.target_dd, self.mode_dd):
            if dd.handle_event(event):
                return True
        if self.preview_button.handle_event(event):
            return True
        if self.clear_button.handle_event(event):
            return True
        if self.send_button.handle_event(event):
            return True
        for btn in self._soldier_buttons:
            if btn.handle_event(event):
                return True
        return False

    def draw(self, surface: pygame.Surface) -> None:
        self._sync_layout()
        prev_clip = surface.get_clip()
        surface.set_clip(self.rect)

        hdr = self.fonts.subtitle.render("Transporte de Soldados", True, theme.TEXT_COLOR)
        surface.blit(hdr, (self.rect.x + theme.PADDING, self.rect.y + 10))

        self.origin_dd.draw(surface)
        self.target_dd.draw(surface)
        self.mode_dd.draw(surface)
        self.preview_button.draw(surface)
        self.clear_button.draw(surface)
        self.send_button.draw(surface)

        label = self.fonts.small.render("Soldados en origen (clic para seleccionar):", True, theme.MUTED_TEXT)
        surface.blit(label, (self.rect.x + theme.PADDING, self.rect.y + 218))

        for btn in self._soldier_buttons:
            if btn.rect.x >= 0:
                btn.draw(surface)
        if not self._soldier_buttons:
            none_surf = self.fonts.small.render("(sin soldados en el origen seleccionado)", True, theme.MUTED_TEXT)
            surface.blit(none_surf, (self.rect.x + theme.PADDING, self.rect.y + 240))

        status_color = theme.SUCCESS_COLOR if self._status_ok else theme.ERROR_COLOR
        msg = self._status
        max_chars = 52
        if len(msg) > max_chars:
            msg = msg[: max_chars - 3] + "..."
        status = self.fonts.small.render(msg, True, status_color)
        surface.blit(status, (self.rect.x + theme.PADDING, self.rect.bottom - 20))

        for dd in (self.origin_dd, self.target_dd, self.mode_dd):
            dd.draw_expanded(surface)
        surface.set_clip(prev_clip)
