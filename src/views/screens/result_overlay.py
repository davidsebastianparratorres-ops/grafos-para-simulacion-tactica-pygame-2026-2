from __future__ import annotations

import pygame

from src.views import theme
from src.views.app_view import AppView, Screen
from src.views.components.widgets.button import Button
from src.views.view_state import ViewState


class ResultOverlay(Screen):
    def __init__(self, app_view: AppView) -> None:
        super().__init__(app_view.window_rect)
        self.app = app_view
        self.fonts = app_view.fonts
        self.view_state = ViewState.empty()

        panel_w, panel_h = 560, 420
        self.panel_rect = pygame.Rect(
            (self.rect.width - panel_w) // 2,
            (self.rect.height - panel_h) // 2,
            panel_w,
            panel_h,
        )
        btn_w = 150
        btn_h = 34
        y = self.panel_rect.bottom - 56
        x = self.panel_rect.x + 28
        self.log_button = Button(
            rect=pygame.Rect(x, y, btn_w, btn_h),
            text="Ver log",
            font=self.fonts.small,
            on_click=self._toggle_log,
            bg_color=theme.SURFACE_BG,
            hover_color=theme.SURFACE_HOVER,
        )
        self.restart_button = Button(
            rect=pygame.Rect(x + btn_w + 16, y, btn_w, btn_h),
            text="Reiniciar",
            font=self.fonts.small,
            on_click=self._restart,
            bg_color=theme.ACCENT_COLOR,
            hover_color=theme.ACCENT_HOVER,
        )
        self.load_button = Button(
            rect=pygame.Rect(x + (btn_w + 16) * 2, y, btn_w, btn_h),
            text="Cargar otro",
            font=self.fonts.small,
            on_click=self._load_other,
            bg_color=theme.WARNING_COLOR,
        )

        # simple log modal rect
        self.modal_rect = pygame.Rect(self.rect.x + 120, self.rect.y + 80, self.rect.width - 240, self.rect.height - 160)

    def on_enter(self, view_state: ViewState) -> None:
        self.view_state = view_state
        self.app.ui_state.show_result_log_modal = False

    def on_state_changed(self, view_state: ViewState) -> None:
        self.view_state = view_state

    def _toggle_log(self) -> None:
        self.app.ui_state.show_result_log_modal = not self.app.ui_state.show_result_log_modal

    def _restart(self) -> None:
        result = self.app.commands.restart_scenario()
        if result.ok:
            self.app.ui_state.reset_for_new_scenario()
            self.app.transition_to("PLANNING")

    def _load_other(self) -> None:
        self.app.ui_state.reset_for_new_scenario()
        self.app.transition_to("LOAD")

    def handle_event(self, event: pygame.event.Event) -> bool:
        if self.app.ui_state.show_result_log_modal:
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                # click outside modal closes it
                if not self.modal_rect.collidepoint(event.pos):
                    self.app.ui_state.show_result_log_modal = False
                    return True
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                self.app.ui_state.show_result_log_modal = False
                return True
            # still allow log button? keep simple: consume inside modal
            return True

        if self.log_button.handle_event(event):
            return True
        if self.restart_button.handle_event(event):
            return True
        if self.load_button.handle_event(event):
            return True
        return False

    def _title_and_reason(self) -> tuple[str, str, tuple[int, int, int]]:
        vs = self.view_state
        result = (vs.result or "finished").lower()
        convoy = vs.convoy or {}
        living = int(convoy.get("living_machines", 0))
        total = int(convoy.get("total_machines", 0))
        if result == "victory":
            if living <= 0 and total > 0:
                return ("Victoria por eliminacion", "Todas las maquinas del convoy fueron destruidas.", theme.SUCCESS_COLOR)
            if int(vs.current_time) >= 300:
                return ("Victoria por resistencia", "El convoy no llego a la salida antes del limite de 300s.", theme.SUCCESS_COLOR)
            return ("Victoria", "El convoy no completo su objetivo.", theme.SUCCESS_COLOR)
        if result == "defeat":
            return ("Derrota", "El convoy alcanzo la salida o se perdio la defensa.", theme.ERROR_COLOR)
        return ("Resultado", f"Estado final: {vs.result}", theme.WARNING_COLOR)

    def draw(self, surface: pygame.Surface) -> None:
        # dim background
        overlay = pygame.Surface(self.rect.size, pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 140))
        surface.blit(overlay, (0, 0))

        pygame.draw.rect(surface, theme.PANEL_BG, self.panel_rect, border_radius=theme.BORDER_RADIUS)
        pygame.draw.rect(surface, theme.BORDER_COLOR, self.panel_rect, width=1, border_radius=theme.BORDER_RADIUS)

        title, reason, color = self._title_and_reason()
        title_surf = self.fonts.title.render(title, True, color)
        surface.blit(title_surf, (self.panel_rect.x + 28, self.panel_rect.y + 24))

        reason_surf = self.fonts.body.render(reason, True, theme.TEXT_COLOR)
        surface.blit(reason_surf, (self.panel_rect.x + 28, self.panel_rect.y + 62))

        vs = self.view_state
        convoy = vs.convoy or {}
        living = int(convoy.get("living_machines", 0))
        total = int(convoy.get("total_machines", 0))
        destroyed = max(0, total - living)

        metrics = [
            f"Tiempo final: {vs.current_time}s / 300s",
            f"Enemigos destruidos: {destroyed}/{total}",
            f"Presupuesto final: ${vs.available_budget:.0f} (Reservado: ${vs.reserved_budget:.0f})",
            f"Soldados comprados: {vs.total_soldiers_purchased}",
            f"Recompensas obtenidas: ${vs.total_rewards_earned:.0f}",
            f"Puentes destruidos: {vs.bridges_collapsed_count}",
            f"Vuelos completados: {vs.flights_completed_count}",
        ]
        y = self.panel_rect.y + 110
        for line in metrics:
            surf = self.fonts.body.render(line, True, theme.TEXT_COLOR)
            surface.blit(surf, (self.panel_rect.x + 32, y))
            y += 28

        self.log_button.draw(surface)
        self.restart_button.draw(surface)
        self.load_button.draw(surface)

        if self.app.ui_state.show_result_log_modal:
            self._draw_log_modal(surface)

    def _draw_log_modal(self, surface: pygame.Surface) -> None:
        pygame.draw.rect(surface, theme.SURFACE_BG, self.modal_rect, border_radius=theme.BORDER_RADIUS)
        pygame.draw.rect(surface, theme.BORDER_COLOR, self.modal_rect, width=1, border_radius=theme.BORDER_RADIUS)
        hdr = self.fonts.subtitle.render("Bitacora de eventos (ESC/click fuera para cerrar)", True, theme.ACCENT_COLOR)
        surface.blit(hdr, (self.modal_rect.x + 12, self.modal_rect.y + 10))
        y = self.modal_rect.y + 40
        max_lines = max(1, (self.modal_rect.height - 56) // 20)
        entries = self.view_state.event_log[-max_lines:]
        for e in entries:
            line = f"[t={e.get('time', 0)}s] {e.get('message', '')}"
            if len(line) > 95:
                line = line[:92] + "..."
            surf = self.fonts.small.render(line, True, theme.TEXT_COLOR)
            surface.blit(surf, (self.modal_rect.x + 12, y))
            y += 20
