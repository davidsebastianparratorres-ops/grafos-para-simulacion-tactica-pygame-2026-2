from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from src.controllers.DangerController import DangerController
from src.controllers.ScenarioController import ScenarioController
from src.models.Helicopter import Helicopter
from src.models.Soldier import Soldier
from src.models.TransportMode import TransportMode
from src.models.TypeSoldier import SOLDIER_CATALOG, TypeSoldier
from src.views.view_state import ViewState


@dataclass(frozen=True)
class CommandResult:
    ok: bool
    reason: str = ""
    explanation: str = ""


class Commands:
    def __init__(self, controller: ScenarioController) -> None:
        self.controller = controller
        self._last_json_path: str | None = None

    def load_scenario(self, json_path: str) -> CommandResult:
        try:
            self.controller.initialize_scenario(json_path)
            self._last_json_path = json_path
            return CommandResult(
                ok=True,
                explanation=f"Escenario '{json_path}' cargado correctamente.",
            )
        except Exception as exc:
            return CommandResult(ok=False, reason=str(exc))

    def restart_scenario(self) -> CommandResult:
        if not self._last_json_path:
            return CommandResult(
                ok=False,
                reason="No hay un escenario cargado para reiniciar.",
            )
        return self.load_scenario(self._last_json_path)

    def start_combat(self) -> CommandResult:
        if self.controller.scenario is None:
            return CommandResult(ok=False, reason="No hay un escenario inicializado.")
        self.controller.combat_started = True
        self.controller.log_event("combat_started", "Inició la fase de combate.")
        return CommandResult(ok=True, explanation="Fase de combate iniciada.")

    def build_tower(self, tower_id: str) -> CommandResult:
        try:
            self.controller.build_tower(tower_id)
            return CommandResult(ok=True, explanation=f"Torre {tower_id} construida.")
        except Exception as exc:
            return CommandResult(ok=False, reason=str(exc))

    def step_simulation(self) -> CommandResult:
        try:
            self.controller.step_second()
            return CommandResult(ok=True)
        except Exception as exc:
            return CommandResult(ok=False, reason=str(exc))

    def buy_soldier(self, soldier_type: str | TypeSoldier) -> CommandResult:
        try:
            s_type = (
                soldier_type
                if isinstance(soldier_type, TypeSoldier)
                else TypeSoldier(soldier_type)
            )
            cost = SOLDIER_CATALOG[s_type]["cost"]
            soldier = self.controller.buy_soldier(s_type)
            if soldier is None:
                return CommandResult(
                    ok=False,
                    reason=f"Presupuesto insuficiente para reclutar {s_type.value} (costo: {cost}).",
                )
            return CommandResult(
                ok=True,
                explanation=f"Soldado {soldier.id} ({s_type.value}) reclutado en la base por {cost}.",
            )
        except Exception as exc:
            return CommandResult(ok=False, reason=str(exc))

    def request_ground_move(
        self,
        soldier_ids: list[str],
        origin: str,
        target: str,
        mode: str | TransportMode,
    ) -> CommandResult:
        try:
            t_mode = (
                mode if isinstance(mode, TransportMode) else TransportMode(mode)
            )
            soldiers = self._resolve_soldiers(origin, soldier_ids)
            self.controller.request_ground_move(soldiers, origin, target, t_mode)
            mode_label = "a pie" if t_mode == TransportMode.WALK else "en motocicleta"
            return CommandResult(
                ok=True,
                explanation=(
                    f"Traslado {mode_label} de {len(soldiers)} soldado(s) "
                    f"desde {origin} hacia {target} iniciado."
                ),
            )
        except Exception as exc:
            return CommandResult(ok=False, reason=str(exc))

    def request_helicopter_flight(
        self,
        soldier_ids: list[str],
        origin: str,
        target: str,
        helicopter_id: str | None = None,
    ) -> CommandResult:
        try:
            soldiers = self._resolve_soldiers(origin, soldier_ids)
            helicopter = self._select_helicopter(len(soldiers), helicopter_id)
            self.controller.request_helicopter_flight(
                helicopter, soldiers, origin, target
            )
            return CommandResult(
                ok=True,
                explanation=(
                    f"Vuelo en {helicopter.id} de {len(soldiers)} soldado(s) "
                    f"desde {origin} hacia {target} autorizado."
                ),
            )
        except Exception as exc:
            return CommandResult(ok=False, reason=str(exc))

    def preview_route(
        self, origin: str, target: str, mode: str
    ) -> list[str]:
        """Compute proposed route on G_E for visual highlight without modifying state."""
        if self.controller.scenario is None or self.controller.graph_e_controller is None:
            return []
        if not origin or not target or origin == target:
            return []
        try:
            if mode == "helicopter":
                v_orig = self.controller.scenario.graph_e.get_vertex_by_id(origin)
                v_targ = self.controller.scenario.graph_e.get_vertex_by_id(target)
                if (
                    self.controller._is_valid_flight_vertex(v_orig)
                    and self.controller._is_valid_flight_vertex(v_targ)
                ):
                    return [origin, target]
                return []
            t_mode = TransportMode(mode)
            path = self.controller.graph_e_controller.dijkstra_path_move(
                origin, target, t_mode
            )
            return list(path) if path else []
        except Exception:
            return []

    def build_view_state(self) -> ViewState:
        """Build an immutable ViewState snapshot from the active controller."""
        if self.controller.scenario is None:
            return ViewState.empty()

        raw = self.controller.get_simulation_snapshot()
        scenario = self.controller.scenario

        convoy_machines: list[dict[str, Any]] = []
        if self.controller.convoy is not None:
            for m in self.controller.convoy.machines:
                convoy_machines.append(
                    {
                        "id": m.id,
                        "type": m.type.value,
                        "current_resistance": m.current_resistance,
                        "max_resistance": m.max_resistance,
                        "is_alive": m.is_alive,
                        "reward": m.reward,
                    }
                )

        edge_weights_m: dict[str, float] = {}
        for v_m in scenario.graph_m.vertex:
            for edge_m in v_m.edges:
                if edge_m.id not in edge_weights_m:
                    edge_weights_m[edge_m.id] = DangerController.edge_weight_w_e(
                        edge_m, scenario.graph_e, scenario.graph_m, scenario.parameters
                    )

        logs = raw.get("event_log", [])
        soldiers_purchased = sum(
            1 for ev in logs if ev.get("type") == "soldier_purchased"
        )
        bridges_collapsed = sum(
            1 for ev in logs if ev.get("type") == "bridge_collapsed"
        )
        flights_completed = sum(
            1 for ev in logs if ev.get("type") == "helicopter_finished"
        )
        rewards_earned = sum(
            m.reward
            for m in (self.controller.convoy.machines if self.controller.convoy else [])
            if m.reward_claimed
        )

        extra = {
            "reserved_budget": 0.0,
            "convoy_machines": convoy_machines,
            "edge_weights_m": edge_weights_m,
            "total_soldiers_purchased": soldiers_purchased,
            "total_rewards_earned": rewards_earned,
            "bridges_collapsed_count": bridges_collapsed,
            "flights_completed_count": flights_completed,
        }
        return ViewState.from_snapshot(raw, extra=extra)

    def _resolve_soldiers(self, origin: str, soldier_ids: list[str]) -> list[Soldier]:
        if self.controller.scenario is None:
            raise ValueError("No se ha inicializado un escenario.")
        if not soldier_ids:
            raise ValueError("Debes seleccionar al menos un soldado.")

        vertex = self.controller.scenario.graph_e.get_vertex_by_id(origin)
        by_id = {s.id: s for s in vertex.soldiers}
        resolved: list[Soldier] = []
        for s_id in soldier_ids:
            if s_id not in by_id:
                raise ValueError(
                    f"El soldado {s_id} no se encuentra disponible en {origin}."
                )
            resolved.append(by_id[s_id])
        return resolved

    def _select_helicopter(
        self, passenger_count: int, helicopter_id: str | None
    ) -> Helicopter:
        if self.controller.scenario is None:
            raise ValueError("No se ha inicializado un escenario.")

        helicopters = self.controller.scenario.helicopters
        if not helicopters:
            raise ValueError("El escenario no cuenta con helicópteros.")

        if helicopter_id is not None:
            for heli in helicopters:
                if heli.id == helicopter_id:
                    return heli
            raise ValueError(f"No existe el helicóptero '{helicopter_id}'.")

        for heli in helicopters:
            if heli.can_start_operation(passenger_count):
                return heli

        return helicopters[0]
    
    def update_planning_parameters(
        self, max_towers_k: int, d0_time_reference: float
    ) -> CommandResult:
        try:
            self.controller.reconfigure_planning_parameters(
                max_towers_k, d0_time_reference
            )
            return CommandResult(
                ok=True,
                explanation=(
                    f"Parámetros actualizados: K={max_towers_k}, D0={d0_time_reference}s."
                ),
            )
        except Exception as exc:
            return CommandResult(ok=False, reason=str(exc))