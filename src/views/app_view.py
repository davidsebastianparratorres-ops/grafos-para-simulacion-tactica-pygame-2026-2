from __future__ import annotations

import pygame
from src.controllers.ScenarioController import ScenarioController
from src.views import theme
from src.views.commands import Commands
from src.views.components.base_component import BaseComponent
from src.views.ui_state import UIState
from src.views.view_state import ViewState


class Screen(BaseComponent):
    def on_enter(self, view_state: ViewState) -> None:
        pass

    def on_state_changed(self, view_state: ViewState) -> None:
        pass


class AppView:
    LOGICAL_STEP = 1.0

    def __init__(self, controller: ScenarioController | None = None) -> None:
        pygame.init()
        pygame.display.set_caption("La derrota del General P. Tardo")

        self.screen_surface = pygame.display.set_mode(theme.WINDOW_SIZE)
        self.clock = pygame.time.Clock()
        self.fonts = theme.Fonts()

        self.controller = controller or ScenarioController()
        self.commands = Commands(self.controller)
        self.ui_state = UIState()
        self.view_state = ViewState.empty()

        self.screens: dict[str, Screen] = {}
        self.result_overlay: Screen | None = None

        self._accumulator: float = 0.0
        self._running: bool = False

    @property
    def window_rect(self) -> pygame.Rect:
        return pygame.Rect(0, 0, theme.WINDOW_SIZE[0], theme.WINDOW_SIZE[1])

    def register_screen(self, name: str, screen: Screen) -> None:
        self.screens[name] = screen

    def register_result_overlay(self, overlay: Screen) -> None:
        self.result_overlay = overlay

    def refresh_state(self) -> None:
        self.view_state = self.commands.build_view_state()
        active = self.screens.get(self.ui_state.active_screen)
        if active is not None:
            active.on_state_changed(self.view_state)
        if self.result_overlay is not None and self.ui_state.active_screen == "RESULT":
            self.result_overlay.on_state_changed(self.view_state)

    def transition_to(self, screen_name: str) -> None:
        self.ui_state.active_screen = screen_name
        self._accumulator = 0.0
        self.view_state = self.commands.build_view_state()

        if screen_name == "RESULT":
            # Freeze simulation on result screen and render over SIMULATION screen
            sim_screen = self.screens.get("SIMULATION")
            if sim_screen is not None:
                sim_screen.on_state_changed(self.view_state)
            if self.result_overlay is not None:
                self.result_overlay.on_enter(self.view_state)
            return

        target = self.screens.get(screen_name)
        if target is not None:
            target.on_enter(self.view_state)

    def run(self) -> None:
        self._running = True
        self.transition_to(self.ui_state.active_screen)

        while self._running:
            real_dt = self.clock.tick(theme.FPS) / 1000.0
            self._handle_events()
            self._update(real_dt)
            self._draw()

        pygame.quit()

    def _handle_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self._running = False
                return

            if self.ui_state.active_screen == "RESULT" and self.result_overlay is not None:
                self.result_overlay.handle_event(event)
                continue

            active = self.screens.get(self.ui_state.active_screen)
            if active is not None:
                active.handle_event(event)

    def _update(self, real_dt: float) -> None:
        # Stop logical updates once simulation reaches RESULT
        if self.ui_state.active_screen == "RESULT":
            return

        if self.ui_state.active_screen == "SIMULATION":
            self._accumulator += real_dt * self.ui_state.speed_factor
            while self._accumulator >= self.LOGICAL_STEP:
                self._accumulator -= self.LOGICAL_STEP
                res = self.commands.step_simulation()
                if not res.ok:
                    print(f"[STEP ERROR] {res.reason}")
                self.refresh_state()

                if self.view_state.result is not None:
                    self.transition_to("RESULT")
                    return

        active = self.screens.get(self.ui_state.active_screen)
        if active is not None:
            active.update(real_dt)

    def _draw(self) -> None:
        self.screen_surface.fill(theme.BG_COLOR)

        if self.ui_state.active_screen == "RESULT":
            sim_screen = self.screens.get("SIMULATION")
            if sim_screen is not None:
                sim_screen.draw(self.screen_surface)
            if self.result_overlay is not None:
                self.result_overlay.draw(self.screen_surface)
        else:
            active = self.screens.get(self.ui_state.active_screen)
            if active is not None:
                active.draw(self.screen_surface)
            else:
                self._draw_placeholder()

        pygame.display.flip()

    def _draw_placeholder(self) -> None:
        msg = f"Pantalla '{self.ui_state.active_screen}' pendiente de registrar"
        surf = self.fonts.subtitle.render(msg, True, theme.MUTED_TEXT)
        rect = surf.get_rect(center=self.window_rect.center)
        self.screen_surface.blit(surf, rect)