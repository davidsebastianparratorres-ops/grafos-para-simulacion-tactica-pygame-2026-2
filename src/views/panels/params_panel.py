from __future__ import annotations

from typing import Callable
import pygame

from src.views import theme
from src.views.commands import Commands
from src.views.components.side_panel import Panel
from src.views.components.widgets.button import Button
from src.views.components.widgets.table import Table
from src.views.components.widgets.text_input import TextInput
from src.views.ui_state import UIState
from src.views.view_state import ViewState


class ParamsPanel(Panel):
    key = "params"
    title = "Parámetros"

    def __init__(
        self,
        rect: pygame.Rect,
        fonts: theme.Fonts,
        ui_state: UIState,
        commands: Commands,
        on_fit_map: Callable[[], None] | None = None,
        on_params_updated: Callable[[], None] | None = None,
        editable: bool = True,
    ) -> None:
        super().__init__(rect)
        self.fonts = fonts
        self.ui_state = ui_state
        self.commands = commands
        self.on_fit_map = on_fit_map
        self.on_params_updated = on_params_updated
        self.editable = editable
        self.view_state = ViewState.empty()

        self._feedback_text = ""
        self._feedback_color = theme.MUTED_TEXT

        self.params_table = Table(
            rect=pygame.Rect(0, 0, 100, 150),
            header_font=fonts.small,
            body_font=fonts.small,
            headers=["Parámetro", "Valor"],
            col_ratios=[0.65, 0.35],
        )

        self.k_input = TextInput(
            rect=pygame.Rect(0, 0, 80, 26),
            font=fonts.small,
            placeholder="K",
            on_submit=lambda _: self._apply_parameters(),
            max_length=6,
        )
        self.d0_input = TextInput(
            rect=pygame.Rect(0, 0, 80, 26),
            font=fonts.small,
            placeholder="D0",
            on_submit=lambda _: self._apply_parameters(),
            max_length=10,
        )
        self.apply_button = Button(
            rect=pygame.Rect(0, 0, 100, 28),
            text="Aplicar K / D0",
            font=self.fonts.small,
            on_click=self._apply_parameters,
            bg_color=theme.SUCCESS_COLOR,
        )

        self._toggle_buttons: list[tuple[str, str, Button]] = []
        self._build_controls()

    def _build_controls(self) -> None:
        toggles = [
            ("show_gm", "Capa Laberinto (G_M)"),
            ("show_ge", "Capa Elevada (G_E)"),
            ("show_mst", "Árbol Expansión Mínima (T_E)"),
            ("show_surveillance_radius", "Radio Vigilancia (RV)"),
            ("show_effective_range", "Alcance Efectivo (Ref)"),
        ]
        self._toggle_buttons.clear()
        for attr_name, label in toggles:
            btn = Button(
                rect=pygame.Rect(0, 0, 100, 26),
                text=label,
                font=self.fonts.small,
                on_click=lambda a=attr_name: self._toggle_layer(a),
            )
            self._toggle_buttons.append((attr_name, label, btn))

        self.fit_button = Button(
            rect=pygame.Rect(0, 0, 100, 28),
            text="Centrar Mapa",
            font=self.fonts.small,
            on_click=self._handle_fit_map,
            bg_color=theme.SURFACE_BG,
            hover_color=theme.SURFACE_HOVER,
        )

    def _toggle_layer(self, attr_name: str) -> None:
        current = bool(getattr(self.ui_state, attr_name, False))
        setattr(self.ui_state, attr_name, not current)

    def _handle_fit_map(self) -> None:
        if self.on_fit_map:
            self.on_fit_map()

    def _apply_parameters(self) -> None:
        if not self.editable:
            return
        p = self.view_state.parameters
        raw_k = self.k_input.text.strip()
        raw_d0 = self.d0_input.text.strip()

        try:
            # Priority: user value -> current JSON value -> default 1
            k_val = int(raw_k) if raw_k else int(p.get("max_towers_k", 1))
            d0_val = float(raw_d0) if raw_d0 else float(p.get("d0_time_reference", 1.0))
        except ValueError:
            self._feedback_text = "K debe ser entero y D0 numérico."
            self._feedback_color = theme.ERROR_COLOR
            return

        res = self.commands.update_planning_parameters(k_val, d0_val)
        if not res.ok:
            self._feedback_text = res.reason
            self._feedback_color = theme.ERROR_COLOR
            return

        self._feedback_text = res.explanation
        self._feedback_color = theme.SUCCESS_COLOR
        if self.on_params_updated:
            self.on_params_updated()

    def on_state_changed(self, view_state: ViewState) -> None:
        self.view_state = view_state
        p = view_state.parameters
        built_towers = sum(1 for t in view_state.towers if t.get("is_built"))

        if not self.k_input.focused:
            self.k_input.text = str(p.get("max_towers_k", 1))
        if not self.d0_input.focused:
            self.d0_input.text = str(p.get("d0_time_reference", 1.0))

        rows = [
            ["Presupuesto actual", f"${view_state.available_budget:.0f}"],
            ["Máx. torres (K)", f"{built_towers} / {p.get('max_towers_k', 1)}"],
            ["Ref. tiempo (D0)", f"{p.get('d0_time_reference', 1.0)} s"],
            ["Factor altura (β)", f"{p.get('beta_height', 0)}"],
            ["Factor peligro (α)", f"{p.get('alpha_danger', 0)}"],
            ["Reconstrucción puente", f"{p.get('bridge_rebuild_time', 0)} s"],
            ["Obreros disponibles", f"{view_state.available_repair_workers}"],
        ]
        self.params_table.set_rows(rows)

    def _sync_layout(self) -> None:
        pad = theme.PADDING
        w = max(40, self.rect.width - pad * 2)
        x = self.rect.x + pad

        self.params_table.rect = pygame.Rect(x, self.rect.y + 30, w, 175)
        y = self.params_table.rect.bottom + 8

        if self.editable:
            half_w = (w - 8) // 2
            self.k_input.rect = pygame.Rect(x, y + 18, half_w, 26)
            self.d0_input.rect = pygame.Rect(x + half_w + 8, y + 18, half_w, 26)
            self.apply_button.rect = pygame.Rect(x, y + 50, w, 26)
            y = self.apply_button.rect.bottom + (22 if self._feedback_text else 10)

        y += 24  # Space for "Capas del Mapa" subtitle
        for _, _, btn in self._toggle_buttons:
            btn.rect = pygame.Rect(x, y, w, 26)
            y += 31

        self.fit_button.rect = pygame.Rect(x, y + 4, w, 28)

    def handle_event(self, event: pygame.event.Event) -> bool:
        self._sync_layout()
        if self.editable:
            if self.k_input.handle_event(event):
                return True
            if self.d0_input.handle_event(event):
                return True
            if self.apply_button.handle_event(event):
                return True

        if self.params_table.handle_event(event):
            return True
        for _, _, btn in self._toggle_buttons:
            if btn.handle_event(event):
                return True
        if self.fit_button.handle_event(event):
            return True
        return False

    def update(self, dt: float) -> None:
        if self.editable:
            self.k_input.update(dt)
            self.d0_input.update(dt)

    def draw(self, surface: pygame.Surface) -> None:
        self._sync_layout()
        prev_clip = surface.get_clip()
        surface.set_clip(self.rect)

        hdr1 = self.fonts.subtitle.render("Parámetros del Escenario", True, theme.TEXT_COLOR)
        surface.blit(hdr1, (self.rect.x + theme.PADDING, self.rect.y + 8))
        self.params_table.draw(surface)

        if self.editable:
            lbl_k = self.fonts.small.render("Máx. Torres (K):", True, theme.MUTED_TEXT)
            lbl_d0 = self.fonts.small.render("Ref. Tiempo (D0):", True, theme.MUTED_TEXT)
            surface.blit(lbl_k, (self.k_input.rect.x, self.k_input.rect.y - 16))
            surface.blit(lbl_d0, (self.d0_input.rect.x, self.d0_input.rect.y - 16))

            self.k_input.draw(surface)
            self.d0_input.draw(surface)
            self.apply_button.draw(surface)

            if self._feedback_text:
                fb_surf = self.fonts.small.render(self._feedback_text, True, self._feedback_color)
                surface.blit(fb_surf, (self.rect.x + theme.PADDING, self.apply_button.rect.bottom + 4))

        layers_y = self._toggle_buttons[0][2].rect.y - 22
        hdr2 = self.fonts.subtitle.render("Capas del Mapa", True, theme.TEXT_COLOR)
        surface.blit(hdr2, (self.rect.x + theme.PADDING, layers_y))

        for attr_name, label, btn in self._toggle_buttons:
            active = bool(getattr(self.ui_state, attr_name, False))
            btn.text = f"[ON] {label}" if active else f"[OFF] {label}"
            btn.bg_color = theme.ACCENT_COLOR if active else theme.SURFACE_BG
            btn.hover_color = theme.ACCENT_HOVER if active else theme.SURFACE_HOVER
            btn.draw(surface)

        self.fit_button.draw(surface)
        surface.set_clip(prev_clip)