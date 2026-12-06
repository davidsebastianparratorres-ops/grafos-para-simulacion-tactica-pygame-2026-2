from typing import Callable

import pygame
from src.views import theme
from src.views.components.base_component import BaseComponent
from src.views.components.widgets.button import Button
from src.views.ui_state import UIState
from src.views.view_state import ViewState


class TopBar(BaseComponent):
    MAX_SIMULATION_TIME = 300

    def __init__(
        self,
        rect: pygame.Rect,
        fonts: theme.Fonts,
        ui_state: UIState,
        show_playback_controls: bool = True,
        on_end_simulation: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(rect)
        self.fonts = fonts
        self.ui_state = ui_state
        self.show_playback_controls = show_playback_controls
        self.on_end_simulation = on_end_simulation
        self.view_state = ViewState.empty()

        self._speed_buttons: dict[int, Button] = {}
        self._end_simulation_button: Button | None = None
        if self.show_playback_controls:
            self._build_controls()

    def _build_controls(self) -> None:
        btn_h = 28
        btn_y = self.rect.y + (self.rect.height - btn_h) // 2
        x = self.rect.x + theme.PADDING

        specs = [
            (0, "Pausa", 72),
            (1, "x1", 38),
            (2, "x2", 38),
            (4, "x4", 38),
        ]
        for factor, label, width in specs:
            btn_rect = pygame.Rect(x, btn_y, width, btn_h)
            self._speed_buttons[factor] = Button(
                rect=btn_rect,
                text=label,
                font=self.fonts.small,
                on_click=(
                    self.ui_state.toggle_pause
                    if factor == 0
                    else lambda f=factor: self.ui_state.set_speed(f)
                ),
            )
            x += width + 6

        if self.on_end_simulation is not None:
            btn_w = 104
            self._end_simulation_button = Button(
                rect=pygame.Rect(
                    self.rect.right - theme.PADDING - btn_w,
                    btn_y,
                    btn_w,
                    btn_h,
                ),
                text="Cargar otro",
                font=self.fonts.small,
                on_click=self.on_end_simulation,
                bg_color=theme.WARNING_COLOR,
            )

    def update_state(self, view_state: ViewState) -> None:
        self.view_state = view_state

    def handle_event(self, event: pygame.event.Event) -> bool:
        if not self.show_playback_controls:
            return False
        if (
            self._end_simulation_button is not None
            and self._end_simulation_button.handle_event(event)
        ):
            return True
        for btn in self._speed_buttons.values():
            if btn.handle_event(event):
                return True
        return False

    def draw(self, surface: pygame.Surface) -> None:
        prev_clip = surface.get_clip()
        surface.set_clip(self.rect)

        pygame.draw.rect(surface, theme.PANEL_BG, self.rect)

        if self.show_playback_controls:
            for factor, btn in self._speed_buttons.items():
                if factor == 0:
                    btn.text = "Reanudar" if self.ui_state.speed_factor == 0 else "Pausa"
                is_selected = self.ui_state.speed_factor == factor
                if is_selected:
                    btn.bg_color = theme.WARNING_COLOR if factor == 0 else theme.SUCCESS_COLOR
                    btn.hover_color = btn.bg_color
                else:
                    btn.bg_color = theme.SURFACE_BG
                    btn.hover_color = theme.SURFACE_HOVER
                btn.draw(surface)
            metrics_start_x = max(
                btn.rect.right for btn in self._speed_buttons.values()
            ) + 18
        else:
            phase_surf = self.fonts.subtitle.render("FASE DE PLANIFICACIÓN", True, theme.ACCENT_COLOR)
            phase_rect = phase_surf.get_rect(midleft=(self.rect.x + theme.PADDING, self.rect.centery))
            surface.blit(phase_surf, phase_rect)
            metrics_start_x = phase_rect.right + 24

        vs = self.view_state
        convoy = vs.convoy or {}
        living = convoy.get("living_machines", 0)
        total_machines = convoy.get("total_machines", 0)
        built_towers = sum(1 for t in vs.towers if t.get("is_built"))
        total_towers = len(vs.towers)
        broken_bridges = sum(1 for b in vs.bridges if not b.get("available", True))

        metrics = [
            (f"Tiempo: {vs.current_time}s / {self.MAX_SIMULATION_TIME}s", theme.TEXT_COLOR),
            (
                f"Presupuesto: ${vs.available_budget:.0f} (Res: ${vs.reserved_budget:.0f})",
                theme.SUCCESS_COLOR,
            ),
            (f"Enemigos: {living}/{total_machines}", theme.CONVOY_COLOR),
            (f"Torres: {built_towers}/{total_towers}", theme.TOWER_BUILT_COLOR),
            (
                f"Puentes caídos: {broken_bridges}",
                theme.ERROR_COLOR if broken_bridges > 0 else theme.MUTED_TEXT,
            ),
        ]

        curr_x = metrics_start_x
        for text, color in metrics:
            surf = self.fonts.body.render(text, True, color)
            r = surf.get_rect(midleft=(curr_x, self.rect.centery))
            surface.blit(surf, r)
            curr_x = r.right + 20

        if self._end_simulation_button is not None:
            self._end_simulation_button.draw(surface)

        pygame.draw.line(
            surface,
            theme.BORDER_COLOR,
            (self.rect.x, self.rect.bottom - 1),
            (self.rect.right, self.rect.bottom - 1),
            width=1,
        )
        surface.set_clip(prev_clip)