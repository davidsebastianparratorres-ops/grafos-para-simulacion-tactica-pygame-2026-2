from __future__ import annotations

import pygame

from src.models.TypeSoldier import SOLDIER_CATALOG, TypeSoldier
from src.views import theme
from src.views.app_view import AppView
from src.views.components.side_panel import Panel
from src.views.components.widgets.button import Button
from src.views.components.widgets.table import Table
from src.views.view_state import ViewState


class SoldiersPanel(Panel):
    key = "soldiers"
    title = "Soldados"

    def __init__(self, rect: pygame.Rect, fonts: theme.Fonts, app: AppView) -> None:
        super().__init__(rect)
        self.fonts = fonts
        self.app = app
        self.view_state = ViewState.empty()
        self._status = ""
        self._status_ok = True

        self.table = Table(
            rect=pygame.Rect(0, 0, 100, 150),
            header_font=fonts.small,
            body_font=fonts.small,
            headers=["ID", "Tipo", "Ubicacion"],
            col_ratios=[0.35, 0.35, 0.30],
        )

        self.buy_buttons: list[tuple[TypeSoldier, Button]] = []
        for s_type in (TypeSoldier.INFANTRY, TypeSoldier.SNIPER, TypeSoldier.ARTILLERY):
            cost = SOLDIER_CATALOG[s_type]["cost"]
            label = f"Comprar {s_type.value} (${cost})"
            btn = Button(
                rect=pygame.Rect(0, 0, 100, 30),
                text=label,
                font=fonts.small,
                on_click=lambda t=s_type: self._buy(t),
                bg_color=theme.SUCCESS_COLOR,
            )
            self.buy_buttons.append((s_type, btn))

    def on_state_changed(self, view_state: ViewState) -> None:
        self.view_state = view_state
        rows: list[list[str]] = []
        for v in view_state.vertices:
            v_id = v["id"]
            for s in v.get("soldiers", []):
                s_type = s.get("type")
                name = s_type.value if isinstance(s_type, TypeSoldier) else str(s_type)
                rows.append([str(s.get("id", "")), name, str(v_id)])
        rows.sort(key=lambda r: (r[2], r[0]))
        self.table.set_rows(rows)

    def _buy(self, soldier_type: TypeSoldier) -> None:
        result = self.app.commands.buy_soldier(soldier_type)
        self._status_ok = result.ok
        self._status = result.explanation if result.ok else result.reason
        self.app.refresh_state()

    def _sync_layout(self) -> None:
        pad = theme.PADDING
        x = self.rect.x + pad
        w = max(40, self.rect.width - pad * 2)

        info_h = 62
        table_top = self.rect.y + 34 + info_h
        btn_area_h = 3 * 36 + 26
        table_h = max(80, self.rect.bottom - table_top - btn_area_h - pad)
        self.table.rect = pygame.Rect(x, table_top, w, table_h)

        y = self.table.rect.bottom + 8
        for _, btn in self.buy_buttons:
            btn.rect = pygame.Rect(x, y, w, 30)
            y += 36

    def handle_event(self, event: pygame.event.Event) -> bool:
        self._sync_layout()
        if self.table.handle_event(event):
            return True
        for _, btn in self.buy_buttons:
            if btn.handle_event(event):
                return True
        return False

    def draw(self, surface: pygame.Surface) -> None:
        self._sync_layout()
        prev_clip = surface.get_clip()
        surface.set_clip(self.rect)

        hdr = self.fonts.subtitle.render("Gestion de Soldados", True, theme.TEXT_COLOR)
        surface.blit(hdr, (self.rect.x + theme.PADDING, self.rect.y + 10))

        vs = self.view_state
        info_lines = [
            f"Presupuesto: ${vs.available_budget:.0f}  Reservado: ${vs.reserved_budget:.0f}",
            f"Total soldados en mapa: {sum(len(v.get('soldiers', [])) for v in vs.vertices)}",
            f"Comprados: {vs.total_soldiers_purchased}",
        ]
        y = self.rect.y + 34
        for line in info_lines:
            surf = self.fonts.small.render(line, True, theme.MUTED_TEXT)
            surface.blit(surf, (self.rect.x + theme.PADDING, y))
            y += 18

        self.table.draw(surface)
        for _, btn in self.buy_buttons:
            btn.draw(surface)

        if self._status:
            color = theme.SUCCESS_COLOR if self._status_ok else theme.ERROR_COLOR
            msg = self._status if len(self._status) <= 52 else self._status[:49] + "..."
            status_surf = self.fonts.small.render(msg, True, color)
            surface.blit(status_surf, (self.rect.x + theme.PADDING, self.rect.bottom - 18))

        surface.set_clip(prev_clip)
