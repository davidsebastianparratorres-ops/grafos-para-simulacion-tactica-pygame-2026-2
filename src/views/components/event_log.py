from typing import Any
import pygame
from src.views import theme
from src.views.components.base_component import BaseComponent
from src.views.view_state import ViewState


class EventLog(BaseComponent):
    HEADER_HEIGHT = 24
    LINE_HEIGHT = 20

    def __init__(self, rect: pygame.Rect, fonts: theme.Fonts) -> None:
        super().__init__(rect)
        self.fonts = fonts
        self.entries: list[dict[str, Any]] = []
        self.scroll_from_bottom: int = 0

    def update_state(self, view_state: ViewState) -> None:
        if len(view_state.event_log) != len(self.entries):
            self.entries = list(view_state.event_log)
            self.scroll_from_bottom = 0

    def _visible_lines(self) -> int:
        usable_h = max(0, self.rect.height - self.HEADER_HEIGHT - 6)
        return max(1, usable_h // self.LINE_HEIGHT)

    def _color_for_type(self, event_type: str) -> tuple[int, int, int]:
        if "collapsed" in event_type or "defeat" in event_type or "blocked" in event_type:
            return theme.ERROR_COLOR
        if "rebuilt" in event_type or "victory" in event_type or "rewarded" in event_type:
            return theme.SUCCESS_COLOR
        if "helicopter" in event_type:
            return theme.HELICOPTER_COLOR
        if "purchased" in event_type or "repair" in event_type:
            return theme.WARNING_COLOR
        return theme.TEXT_COLOR

    def handle_event(self, event: pygame.event.Event) -> bool:
        if event.type == pygame.MOUSEWHEEL and self.rect.collidepoint(pygame.mouse.get_pos()):
            max_scroll = max(0, len(self.entries) - self._visible_lines())
            self.scroll_from_bottom = max(
                0, min(max_scroll, self.scroll_from_bottom + event.y)
            )
            return True
        return False

    def draw(self, surface: pygame.Surface) -> None:
        prev_clip = surface.get_clip()
        surface.set_clip(self.rect)

        pygame.draw.rect(surface, theme.PANEL_BG, self.rect)

        header_rect = pygame.Rect(
            self.rect.x, self.rect.y, self.rect.width, self.HEADER_HEIGHT
        )
        pygame.draw.rect(surface, theme.SURFACE_BG, header_rect)
        title_surf = self.fonts.small.render("BITÁCORA DE EVENTOS", True, theme.ACCENT_COLOR)
        surface.blit(title_surf, (self.rect.x + theme.PADDING, self.rect.y + 4))

        visible = self._visible_lines()
        total = len(self.entries)
        end_idx = max(0, total - self.scroll_from_bottom)
        start_idx = max(0, end_idx - visible)

        y = self.rect.y + self.HEADER_HEIGHT + 4
        for entry in self.entries[start_idx:end_idx]:
            t = entry.get("time", 0)
            msg = entry.get("message", "")
            ev_type = str(entry.get("type", ""))
            color = self._color_for_type(ev_type)

            line_text = f"[t={t:>3}s] {msg}"
            line_surf = self.fonts.mono.render(line_text, True, color)
            surface.blit(line_surf, (self.rect.x + theme.PADDING, y))
            y += self.LINE_HEIGHT

        pygame.draw.rect(surface, theme.BORDER_COLOR, self.rect, width=1)
        surface.set_clip(prev_clip)