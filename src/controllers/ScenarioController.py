from src.controllers.CombatController import CombatController
from src.controllers.ConvoyNavigationController import ConvoyNavigationController
from src.controllers.EconomyManagerController import EconomyManager
from src.controllers.GraphEController import GraphEController
from src.controllers.GraphMController import GraphMController
from src.controllers.ScenarioLoader import ScenarioLoader
from math import hypot, isfinite
from typing import Callable  # Nos permite indicar que un atributo almacena una función.
from src.models.Clock import Clock
from src.models.Convoy import Convoy
from src.models.EventQueue import EventQueue
from src.models.Bridge import Bridge
from src.models.Scenery import Scenery
from src.models.Helicopter import Helicopter
from src.models.Soldier import Soldier
from src.models.VertexE import VertexE
from src.models.Base import Base
from src.models.Heliport import Heliport
from src.models.TransportMode import TransportMode
from src.models.Tower import Tower
from src.models.Machine import Machine
from src.models.TypeSoldier import TypeSoldier
from src.models.Event import Event
from src.models.EventType import EventType


class ScenarioController:

    def __init__(self) -> None:
        self.scenario: Scenery | None = None
        self.graph_e_controller: GraphEController | None = None
        self.graph_m_controller: GraphMController | None = None
        self.economy_manager: EconomyManager | None = None
        self.mst_edges: list[tuple[str, str, float]] = []
        self.clock: Clock = Clock()
        self.event_queue: EventQueue = EventQueue()
        self.available_repair_workers: int = 0
        self.waiting_bridges: list[Bridge] = []
        self.simulation_result: str | None = None
        self.combat_controller: CombatController | None = None
        self.convoy: Convoy | None = None
        self._update_convoy_handler: Callable[[int], None] | None = None
        self._combat_handler: Callable[[int], None] | None = None
        self._convoy_status_handler: Callable[[], tuple[int, bool]] | None = None
        self.event_log: list[dict[str, int | str]] = []
        self.combat_started: bool = False

    def initialize_scenario(self, json_path: str) -> None:
        # 1. Solo parsea e instancia los modelos
        self.scenario = ScenarioLoader.load_from_file(json_path)
        self.clock.reset()
        self.event_log.clear()
        self.combat_started = False
        self.simulation_result = None
        self.event_queue = EventQueue()
        self.available_repair_workers = self.scenario.parameters.repair_workers_total
        self.waiting_bridges.clear()
        self.combat_controller = None
        self.convoy = None
        self._update_convoy_handler = None
        self._combat_handler = None
        self._convoy_status_handler = None

        # 2. Inicializa los controladores de cada grafo

        self.graph_m_controller = GraphMController(graph_m=self.scenario.graph_m)

        self.graph_e_controller = GraphEController(
            graph_e=self.scenario.graph_e,
            graph_m_controller=self.graph_m_controller,
            active_trips=[],
        )

        base = self.scenario.graph_e.get_base()
        self.economy_manager = EconomyManager(scenery=self.scenario)
        base.economy_manager = self.economy_manager

        # 3. Ejecuta la preparación inicial del mapa
        entry_id = self.scenario.graph_m.get_entry().id
        exit_id = self.scenario.graph_m.get_exit().id

        if not self.graph_m_controller.dfs_has_path(entry_id, exit_id):
            raise ValueError(
                f"Invalid scenario: no path exists between '{entry_id}' and '{exit_id}"
            )

        self.mst_edges = self.graph_e_controller.build_mst_prim()
        parameters = self.scenario.parameters
        towers_selected = self.graph_e_controller.select_towers(
            parameters.max_towers_k, parameters.d0_time_reference, self.mst_edges
        )

        self.graph_e_controller.build_towers(towers_selected)

        entry_vertex = self.scenario.graph_m.get_entry()
        self.convoy = Convoy(
            machines=list(entry_vertex.machines),
            current_vertex_id=entry_vertex.id,
        )
        self.connect_default_convoy_handlers()
        self.log_event("scenario_initialized", "Escenario inicializado correctamente.")

    def reconfigure_planning_parameters(
        self, max_towers_k: int, d0_time_reference: float
    ) -> None:
        """Update K and D0 during planning and recompute selected towers P*."""
        if self.scenario is None or self.graph_e_controller is None:
            raise ValueError("No se ha inicializado un escenario.")
        if self.clock.current_time > 0 or self.simulation_result is not None:
            raise ValueError("K y D0 solo pueden modificarse en la fase de planeación.")
        if max_towers_k <= 0:
            raise ValueError("El máximo de torres (K) debe ser un entero positivo.")
        if not isfinite(d0_time_reference) or d0_time_reference <= 0:
            raise ValueError("El tiempo de referencia (D0) debe ser mayor que 0.")

        params = self.scenario.parameters
        params.max_towers_k = int(max_towers_k)
        params.d0_time_reference = float(d0_time_reference)

        # Reset previous tower construction before recomputing P*
        for vertex in self.scenario.graph_e.vertex:
            if isinstance(vertex, Tower):
                vertex.is_built = False

        towers_selected = self.graph_e_controller.select_towers(
            params.max_towers_k, params.d0_time_reference, self.mst_edges
        )
        self.graph_e_controller.build_towers(towers_selected)
        self.log_event(
            "parameters_updated",
            f"Parámetros de planeación actualizados: K={params.max_towers_k}, D0={params.d0_time_reference:.2f}s.",
        )
        
    def _start_pending_repairs(self) -> None:
        """Start pending repairs when enough workers are available."""

        parameters = self.scenario.parameters
        required: int = parameters.bridge_rebuild_workers

        while self.waiting_bridges and self.available_repair_workers >= required:
            bridge: Bridge = self.waiting_bridges.pop(0)

            self.available_repair_workers -= required

            rebuild_time: float = (
                self.clock.current_time + parameters.bridge_rebuild_time
            )

            self.event_queue.schedule(rebuild_time, EventType.BRIDGE_REBUILD, bridge)

            self.log_event(
                "bridge_repair_started",
                f"Inició la reconstrucción del puente {bridge.id}.",
            )

    def register_bridge_crossing(self, bridge: Bridge) -> bool:
        """Register a crossing and schedule repairs if needed."""

        self._ensure_simulation_active()

        collapsed: bool = self.graph_e_controller.register_bridge_crossing(bridge)

        if collapsed:
            self.log_event("bridge_collapsed", f"El puente {bridge.id} ha colapsado.")

            self.waiting_bridges.append(bridge)
            self._start_pending_repairs()
            self.graph_e_controller.on_connectivity_changed()

        return collapsed

    def update_ground_and_bridges(self) -> None:
        """Update ground movements and scheduled events."""
        self._ensure_simulation_active()
        collapsed: list[Bridge] = self.graph_e_controller.update_ground_movements(1.0)

        # David: estos puentes ya perdieron resistencia
        # en el controlador de desplazamientos terrestres.
        self.waiting_bridges.extend(collapsed)
        for bridge in collapsed:
            self.log_event("bridge_collapsed", f"El puente {bridge.id} ha colapsado.")

        connectivity_changed: bool = bool(collapsed)

        if self._process_scheduled_events():
            connectivity_changed = True

        self._start_pending_repairs()

        if connectivity_changed:
            # David: reutilizamos el recalculo de rutas.
            self.graph_e_controller.on_connectivity_changed()

    def _is_valid_flight_vertex(self, vertex: VertexE) -> bool:
        """Check if a vertex supports helicopter operations."""

        if isinstance(vertex, Tower):
            return vertex.is_built

        return isinstance(vertex, (Base, Heliport))

    def _validate_helicopter_flight(
        self, helicopter: Helicopter, soldiers: list[Soldier], origin: str, target: str
    ) -> tuple[VertexE, VertexE]:
        """Validate a helicopter flight without modifying the state."""

        if self.scenario is None:
            raise ValueError("No se ha inicializado un escenario.")

        if not any(h is helicopter for h in self.scenario.helicopters):
            raise ValueError("El helicóptero no pertenece al escenario.")

        if not helicopter.can_start_operation(len(soldiers)):
            raise ValueError("El helicóptero no está disponible para esta operación.")

        if origin == target:
            raise ValueError("El origen y el destino deben ser diferentes.")

        if len({s.id for s in soldiers}) != len(soldiers):
            raise ValueError("No se puede seleccionar al mismo soldado dos veces.")

        v_origin: VertexE = self.scenario.graph_e.get_vertex_by_id(origin)
        v_target: VertexE = self.scenario.graph_e.get_vertex_by_id(target)

        if not self._is_valid_flight_vertex(v_origin):
            raise ValueError("El origen del vuelo no es válido.")

        if not self._is_valid_flight_vertex(v_target):
            raise ValueError("El destino del vuelo no es válido.")

        for soldier in soldiers:
            if soldier.in_transit:
                raise ValueError(f"El soldado {soldier.id} está en tránsito.")

            if not any(soldier is present for present in v_origin.soldiers):
                raise ValueError(
                    f"El soldado {soldier.id} no se encuentra en el origen."
                )

        return v_origin, v_target

    def _reserve_helicopter_arrival(
        self, target: VertexE, soldiers: list[Soldier]
    ) -> list[Soldier]:
        """Reserve available seats for the next helicopter arrival."""

        if not isinstance(target, Tower):
            return list(soldiers)

        count: int = len(soldiers)

        while count > 0 and not target.has_capacity(count):
            count -= 1

        reserved: list[Soldier] = soldiers[:count]

        # Reutilizamos las reservas de Tower para
        # evitar sobreocupaciones con otros desplazamientos.
        if reserved:
            target.reserve_soldiers(reserved)

        return reserved

    def _next_helicopter_target(self, origin: VertexE) -> VertexE:
        """Find the nearest built tower with free capacity."""

        if self.scenario is None:
            raise ValueError("No se ha inicializado un escenario.")

        candidates: list[Tower] = []

        for vertex in self.scenario.graph_e.vertex:
            if (
                isinstance(vertex, Tower)
                and vertex.is_built
                and vertex.id != origin.id
                and vertex.has_capacity()
            ):
                candidates.append(vertex)

        if not candidates:
            return self.scenario.graph_e.get_base()

        return min(
            candidates,
            key=lambda tower: (
                hypot(tower.x_coord - origin.x_coord, tower.y_coord - origin.y_coord),
                tower.id,
            ),
        )

    def _schedule_helicopter_leg(
        self,
        helicopter: Helicopter,
        soldiers: list[Soldier],
        origin: VertexE,
        target: VertexE,
    ) -> None:
        """Reserve seats and schedule the next flight arrival."""

        reserved: list[Soldier] = self._reserve_helicopter_arrival(target, soldiers)

        arrival_time: float = self.clock.current_time + helicopter.flight_duration(
            origin, target
        )

        self.event_queue.schedule(
            arrival_time,
            EventType.HELICOPTER_ARRIVAL,
            (helicopter, origin, target, self.clock.current_time, list(soldiers), reserved),
        )
        self.log_event(
            "helicopter_departure",
            f"El helicóptero {helicopter.id} salió de {origin.id} "
            f"hacia {target.id} con {len(soldiers)} pasajeros.",
        )

    def _complete_helicopter_arrival(
        self,
        helicopter: Helicopter,
        origin:VertexE,
        target: VertexE,
        departure_time:float,
        soldiers: list[Soldier],
        reserved: list[Soldier],
    ) -> None:
        """Unload passengers and continue the operation if needed."""

        remaining: list[Soldier] = soldiers[len(reserved) :]

        if isinstance(target, Tower):

            # David: reutilizamos la confirmacion de reservas de Tower.
            target.confirm_arrival(reserved)

            extra: list[Soldier] = self._reserve_helicopter_arrival(target, remaining)

            target.confirm_arrival(extra)

            arrived: list[Soldier] = reserved + extra
            remaining = remaining[len(extra) :]

        else:
            arrived = soldiers
            target.soldiers.extend(arrived)
            remaining = []

        for soldier in arrived:
            soldier.in_transit = False
        self.log_event(
            "helicopter_arrival",
            f"El helicóptero {helicopter.id} llegó a {target.id} desde {origin.id}. "
            f"Desembarcaron {len(arrived)} pasajeros.",
        )

        if remaining:
            next_target: VertexE = self._next_helicopter_target(target)

            self._schedule_helicopter_leg(helicopter, remaining, target, next_target)
        else:
            helicopter.finish_operation()

            self.log_event(
                "helicopter_finished",
                f"El helicóptero {helicopter.id} terminó su operación.",
            )

    def _process_scheduled_events(self) -> bool:
        """Process ready events and report changes in connectivity."""

        connectivity_changed: bool = False

        ready: list[Event] = self.event_queue.pop_ready(self.clock.current_time)

        while ready:

            for event in ready:

                if event.event_type == EventType.BRIDGE_REBUILD:
                    bridge = event.data

                    self.graph_e_controller.rebuild_bridge(bridge)

                    self.available_repair_workers += (
                        self.scenario.parameters.bridge_rebuild_workers
                    )

                    connectivity_changed = True

                    self.log_event(
                        "bridge_rebuilt", f"El puente {bridge.id} fue reconstruido."
                    )

                elif event.event_type == EventType.HELICOPTER_ARRIVAL:
                    self._complete_helicopter_arrival(*event.data)

                else:
                    raise ValueError(f"Tipo de evento desconocido: {event.event_type}")

            ready = self.event_queue.pop_ready(self.clock.current_time)

        return connectivity_changed

    def request_helicopter_flight(
        self, helicopter: Helicopter, soldiers: list[Soldier], origin: str, target: str
    ) -> None:
        """Authorize and start a helicopter transport operation."""

        self._ensure_simulation_active()

        v_origin, v_target = self._validate_helicopter_flight(
            helicopter, soldiers, origin, target
        )

        if self.scenario.available_budget < helicopter.cost:
            raise ValueError("Presupuesto insuficiente para autorizar el vuelo.")

        duration: float = helicopter.flight_duration(v_origin, v_target)

        if not isfinite(duration):
            raise ValueError("La duración del vuelo debe ser finita.")

        passengers: list[Soldier] = list(soldiers)

        # Integrante 2: las compras y recompensas deben
        # utilizar este mismo presupuesto compartido.
        self.scenario.spend_budget(helicopter.cost)

        helicopter.start_operation(len(passengers))

        v_origin.remove_soldiers(passengers)

        for soldier in passengers:
            soldier.in_transit = True

        self._schedule_helicopter_leg(helicopter, passengers, v_origin, v_target)

    def _advance_time_and_events(self) -> bool:
        """Advance one logical second and update scheduled events."""

        if self.scenario is None or self.graph_e_controller is None:
            raise ValueError("No se ha inicializado un escenario.")

        if self.simulation_result is not None:
            return False

        self.clock.tick()
        self.update_ground_and_bridges()

        return True

    def _update_simulation_result(
        self, living_machines: int, reached_exit: bool
    ) -> None:
        """Evaluate and register the simulation result."""

        if self.simulation_result is not None:
            return

        if living_machines == 0:
            self.simulation_result = "victory_elimination"

            self.log_event("simulation_finished", "Victoria por eliminación.")

        elif reached_exit:
            self.simulation_result = "defeat"

            self.log_event(
                "simulation_finished", "Derrota: una máquina llegó a la salida."
            )

        elif self.clock.current_time >= 300:
            self.simulation_result = "victory_resistance"

            self.log_event("simulation_finished", "Victoria por resistencia.")

    def connect_simulation_handlers(
        self,
        update_convoy: Callable[[int], None],
        resolve_combat_tick: Callable[[int], None],
        get_convoy_status: Callable[[], tuple[int, bool]],
    ) -> None:
        """Connect the convoy and combat operations."""

        # Integrante 2: conectar aqui las funciones
        # de movimiento, combate y consulta del convoy.

        self._update_convoy_handler = update_convoy
        self._combat_handler = resolve_combat_tick
        self._convoy_status_handler = get_convoy_status

    def connect_combat_controller(self, combat_controller: CombatController) -> None:
        """Connect a combat controller using the shared reward callback contract."""
        self.combat_controller = combat_controller
        self._combat_handler = combat_controller.resolve_combat_tick

    def build_default_combat_controller(self) -> CombatController:
        """Build an I2 combat controller wired to the convoy's shared position."""
        self._ensure_simulation_active()
        if self.convoy is None or self.scenario is None:
            raise ValueError("No hay convoy o escenario inicializado para combate.")
        combat_controller = CombatController(
            graph_e=self.scenario.graph_e,
            params=self.scenario.parameters,
            reward_callback=self.reward_machine_elimination,
        )
        self.attach_convoy_targeting(combat_controller)
        return combat_controller

    def attach_convoy_targeting(self, combat_controller: CombatController) -> None:
        """Opt-in convoy targeting: shared formation position, living machines only."""
        combat_controller.targets_provider = (
            lambda: self.convoy.living_machines() if self.convoy else []
        )
        combat_controller.target_position_provider = (
            lambda _machine: self._get_convoy_position()
        )

    def connect_default_convoy_handlers(self) -> None:
        """Connect default I2 convoy handlers while preserving I3 hook signatures."""
        self._ensure_simulation_active()
        if self.convoy is None or self.scenario is None or self.graph_m_controller is None:
            raise ValueError("No hay convoy inicializado para conectar handlers por defecto.")
        if self.combat_controller is None:
            self.combat_controller = self.build_default_combat_controller()
        else:
            self.attach_convoy_targeting(self.combat_controller)

        self.connect_simulation_handlers(
            update_convoy=self.update_convoy,
            resolve_combat_tick=self.combat_controller.resolve_combat_tick,
            get_convoy_status=self.get_convoy_status,
        )

    def update_convoy(self, current_time: int) -> None:
        """Advance convoy one logical tick using reactive G_M navigation."""
        del current_time
        if self.simulation_result is not None or self.convoy is None or self.scenario is None:
            return

        convoy = self.convoy
        if convoy.reached_exit or convoy.is_eliminated() or convoy.blocked:
            return

        graph_m = self.scenario.graph_m
        exit_id = graph_m.get_exit().id
        if convoy.current_vertex_id == exit_id:
            convoy.reached_exit = True
            self.log_event("convoy_reached_exit", "El convoy llegó a la salida.")
            return

        if convoy.current_edge_id is None:
            edge = ConvoyNavigationController.choose_next_edge(
                convoy, graph_m, self.scenario.graph_e, self.scenario.parameters
            )
            if edge is None:
                convoy.blocked = True
                self.log_event("convoy_blocked", f"Convoy bloqueado en {convoy.current_vertex_id}; sin ruta disponible.")
                return
            convoy.current_edge_id = edge.id
            convoy.edge_progress = 0.0
            self.log_event(
                "convoy_edge_selected",
                f"Convoy tomó corredor {edge.id} hacia {edge.destiny}.",
            )

        edge = self._get_convoy_current_edge()
        if edge is None:
            convoy.current_edge_id = None
            convoy.edge_progress = 0.0
            convoy.blocked = True
            self.log_event("convoy_blocked", "Convoy bloqueado: arista actual inválida.")
            return

        convoy.edge_progress += 1.0
        travel_time = edge.long / edge.speed
        if convoy.edge_progress + 1e-9 < travel_time:
            return

        convoy.previous_vertex_id = convoy.current_vertex_id
        convoy.current_vertex_id = edge.destiny
        convoy.current_edge_id = None
        convoy.edge_progress = 0.0
        if convoy.current_vertex_id == exit_id:
            convoy.reached_exit = True
            self.log_event("convoy_reached_exit", "El convoy llegó a la salida.")

    def get_convoy_status(self) -> tuple[int, bool]:
        if self.convoy is None:
            return 0, False
        return self.convoy.living_count(), self.convoy.reached_exit

    def _get_convoy_current_edge(self):
        if self.convoy is None or self.scenario is None or self.convoy.current_edge_id is None:
            return None
        vertex = self.scenario.graph_m.get_vertex_by_id(self.convoy.current_vertex_id)
        for edge in vertex.edges:
            if edge.id == self.convoy.current_edge_id:
                return edge
        return None

    def _get_convoy_position(self) -> tuple[float, float] | None:
        if self.convoy is None or self.scenario is None:
            return None
        graph_m = self.scenario.graph_m
        current = graph_m.get_vertex_by_id(self.convoy.current_vertex_id)
        edge = self._get_convoy_current_edge()
        if edge is None:
            return current.x_coord, current.y_coord

        destiny = graph_m.get_vertex_by_id(edge.destiny)
        travel_time = edge.long / edge.speed
        progress = 0.0 if travel_time <= 0 else min(max(self.convoy.edge_progress / travel_time, 0.0), 1.0)
        x = current.x_coord + (destiny.x_coord - current.x_coord) * progress
        y = current.y_coord + (destiny.y_coord - current.y_coord) * progress
        return x, y

    def get_convoy_snapshot(self) -> dict[str, object] | None:
        if self.convoy is None:
            return None
        pos = self._get_convoy_position()
        edge = self._get_convoy_current_edge()
        travel_time = (edge.long / edge.speed) if edge is not None else 0.0
        ratio = 0.0 if travel_time <= 0 else min(max(self.convoy.edge_progress / travel_time, 0.0), 1.0)
        return {
            "current_vertex_id": self.convoy.current_vertex_id,
            "previous_vertex_id": self.convoy.previous_vertex_id,
            "current_edge_id": self.convoy.current_edge_id,
            "edge_progress": self.convoy.edge_progress,
            "edge_progress_ratio": ratio,
            "reached_exit": self.convoy.reached_exit,
            "blocked": self.convoy.blocked,
            "living_machines": self.convoy.living_count(),
            "total_machines": len(self.convoy.machines),
            "position": {"x": pos[0], "y": pos[1]} if pos is not None else None,
        }

    def step_second(self) -> str | None:
        """Advance the simulation and evaluate its result."""

        if self.simulation_result is not None:
            return self.simulation_result

        if (
            self.scenario is None
            or self.graph_e_controller is None
            or self.graph_m_controller is None
        ):
            raise ValueError("No se ha inicializado un escenario.")

        if (
            self._update_convoy_handler is None
            or self._combat_handler is None
            or self._convoy_status_handler is None
        ):
            raise ValueError("Falta conectar el modulo del integrante 2.")

        self._advance_time_and_events()

        current_time: int = self.clock.current_time

        # Integrante 2: actualizar el movimiento del convoy
        # sin finalizar todavia la simulacion.
        self._update_convoy_handler(current_time)

        # Integrante 2: resolver el combate y acreditar
        # las recompensas una sola vez.
        self._combat_handler(current_time)

        # Integrante 2: retornar la cantidad de maquinas
        # vivas y si alguna se encuentra en la salida.
        living_machines, reached_exit = self._convoy_status_handler()

        self._update_simulation_result(living_machines, reached_exit)

        return self.simulation_result

    def get_simulation_snapshot(self) -> dict[str, object]:
        """Return the current simulation state for the interface."""

        if self.scenario is None or self.graph_e_controller is None:
            raise ValueError("No se ha inicializado un escenario.")

        towers: list[dict[str, object]] = []
        bridges: dict[str, dict[str, object]] = {}
        roads_e: dict[str, dict[str, object]] = {}
        vertices: list[dict[str, object]] = []
        vertices_m: list[dict[str, object]] = []
        edges_m: dict[str, dict[str, object]] = {}
        helicopters: list[dict[str, object]] = []
        moving_soldiers: list[dict[str, object]] = []
        flights: list[dict[str, object]] = []

        # 1. Vértices y aristas de G_E
        for vertex in self.scenario.graph_e.vertex:
            vertices.append(
                {
                    "id": vertex.id,
                    "x": vertex.x_coord,
                    "y": vertex.y_coord,
                    "type": type(vertex).__name__,
                    "soldiers": [
                        {"id": s.id, "type": s.type} for s in vertex.soldiers
                    ],
                }
            )

            if isinstance(vertex, Tower):
                towers.append(
                    {
                        "id": vertex.id,
                        "is_built": vertex.is_built,
                        "surveillance_radius": vertex.surveillance_radius,
                        "height": vertex.height,
                        "occupied": len(vertex.soldiers),
                        "reserved": len(vertex.reserved_soldiers),
                        "capacity": 3,
                    }
                )

            for edge in vertex.edges:
                if isinstance(edge, Bridge):
                    if edge.id not in bridges:
                        bridges[edge.id] = {
                            "id": edge.id,
                            "origin": edge.origin,
                            "target": edge.destiny,
                            "walk_time": edge.walk_time,
                            "moto_time": edge.moto_time,
                            "resistance": edge.currenly_resistence,
                            "max_resistance": edge.max_resistence,
                            "available": edge.aviable,
                        }
                elif edge.id not in roads_e:
                    roads_e[edge.id] = {
                        "id": edge.id,
                        "origin": edge.origin,
                        "target": edge.destiny,
                        "walk_time": edge.walk_time,
                        "moto_time": edge.moto_time,
                    }

        # 2. Vértices y corredores de G_M
        for v_m in self.scenario.graph_m.vertex:
            vertices_m.append(
                {
                    "id": v_m.id,
                    "x": v_m.x_coord,
                    "y": v_m.y_coord,
                    "is_entry": v_m.is_entry,
                    "is_exit": v_m.is_exit,
                }
            )
            for edge_m in v_m.edges:
                if edge_m.id not in edges_m:
                    edges_m[edge_m.id] = {
                        "id": edge_m.id,
                        "origin": edge_m.origin,
                        "target": edge_m.destiny,
                        "length": edge_m.long,
                        "speed": edge_m.speed,
                        "travel_time": edge_m.long / edge_m.speed,
                    }

        # 3. Helicópteros y vuelos activos
        for helicopter in self.scenario.helicopters:
            helicopters.append(
                {
                    "id": helicopter.id,
                    "capacity": helicopter.capacity,
                    "speed": helicopter.speed,
                    "available": helicopter.availability,
                    "uses_consumed": helicopter.uses_consumed,
                    "max_uses": helicopter.max_uses,
                    "cost": helicopter.cost,
                }
            )

        for event in self.event_queue.events:
            if event.event_type == EventType.HELICOPTER_ARRIVAL:
                helicopter, origin, target, departure_time, passengers, reserved = event.data
                flights.append(
                    {
                        "helicopter_id": helicopter.id,
                        "origin": origin.id,
                        "target": target.id,
                        "departure_time": departure_time,
                        "arrival_time": event.event_time,
                        "passengers": [s.id for s in passengers],
                    }
                )

        # 4. Soldados en tránsito terrestre
        for trip in self.graph_e_controller.active_trips:
            total_time = (
                trip.current_edge.get_travel_time(trip.transport_mode)
                if trip.current_edge is not None
                else 0.0
            )
            for soldier in trip.soldiers:
                moving_soldiers.append(
                    {
                        "id": soldier.id,
                        "type": soldier.type,
                        "mode": trip.transport_mode.value if trip.transport_mode else None,
                        "route": list(trip.route),
                        "remaining_time": trip.remaining_edge_time,
                        "total_edge_time": total_time,
                        "waiting": trip.current_edge is None,
                    }
                )

        params = self.scenario.parameters
        convoy = self.get_convoy_snapshot()

        return {
            "current_time": self.clock.current_time,
            "available_budget": self.scenario.available_budget,
            "result": self.simulation_result,
            "parameters": {
                "max_towers_k": params.max_towers_k,
                "d0_time_reference": params.d0_time_reference,
                "beta_height": params.beta_height,
                "alpha_danger": params.alpha_danger,
                "bridge_rebuild_time": params.bridge_rebuild_time,
            },
            "mst_edges": list(self.mst_edges),
            "vertices": vertices,
            "roads": list(roads_e.values()),
            "bridges": list(bridges.values()),
            "towers": towers,
            "vertices_m": vertices_m,
            "edges_m": list(edges_m.values()),
            "helicopters": helicopters,
            "moving_soldiers": moving_soldiers,
            "flights": flights,
            "available_repair_workers": self.available_repair_workers,
            "waiting_bridges": [b.id for b in self.waiting_bridges],
            "convoy": convoy,
            "event_log": self.get_event_log(),
        }

    def _ensure_simulation_active(self) -> None:
        """Prevent operations after the simulation has finished."""

        if self.scenario is None:
            raise ValueError("No se ha inicializado un escenario.")

        if self.simulation_result is not None:
            raise ValueError("La simulación ya ha finalizado.")

    def build_tower(self, tower_id: str) -> Tower:
        """Build a tower candidate respecting scenario rules."""
        self._ensure_simulation_active()
        if self.combat_started or self.clock.current_time > 0:
            raise ValueError("Las torres no pueden construirse una vez iniciado el enfrentamiento.")
        if self.scenario is None or self.graph_e_controller is None:
            raise ValueError("No se ha inicializado un escenario.")

        vertex = self.scenario.graph_e.get_vertex_by_id(tower_id)
        if not isinstance(vertex, Tower):
            raise ValueError(f"El vertice '{tower_id}' no es una torre.")
        
        reachable = {self.scenario.graph_e.get_base().id} | {v for _, v, _ in self.mst_edges}
        if tower_id not in reachable:
            raise ValueError(f"La torre '{tower_id}' está fuera de la componente de la base.")
        if vertex.is_built:
            raise ValueError(f"La torre '{tower_id}' ya esta construida.")

        built_count = sum(
            1 for v in self.scenario.graph_e.vertex if isinstance(v, Tower) and v.is_built
        )
        max_k = self.scenario.parameters.max_towers_k
        if built_count >= max_k:
            raise ValueError(
                f"No se puede construir '{tower_id}': limite de torres K={max_k} alcanzado."
            )

        vertex.build_tower()
        self.log_event("tower_built", f"Torre {tower_id} construida.")
        return vertex

    def request_ground_move(
        self, soldiers: list[Soldier], origin: str, target: str, mode: TransportMode
    ) -> None:
        """Validate and delegate a ground movement request."""

        self._ensure_simulation_active()

        if self.graph_e_controller is None:
            raise ValueError("El controlador terrestre no está disponible.")

        # David: reutilizamos el metodo existente sin duplicar
        # la navegacion ni la validacion de rutas.
        self.graph_e_controller.request_ground_move(soldiers, origin, target, mode)

    def buy_soldier(self, soldier_type: TypeSoldier) -> Soldier | None:
        """Buy a soldier using the shared scenario budget."""

        self._ensure_simulation_active()

        if self.scenario is None or self.economy_manager is None:
            raise ValueError("El gestor de economía no está disponible.")

        base = self.scenario.graph_e.get_base()
        soldier = base.add_soldier(soldier_type)
        if soldier is not None:
            self.log_event(
                "soldier_purchased",
                f"Soldado {soldier.id} ({soldier_type.value}) comprado por {soldier.cost}.",
            )

        return soldier

    def reward_machine_elimination(self, machine: "Machine") -> int:
        """Credit a machine reward once through the shared economy manager."""

        self._ensure_simulation_active()

        if self.economy_manager is None:
            raise ValueError("El gestor de economía no está disponible.")

        reward = self.economy_manager.reward(machine)
        if reward > 0:
            self.log_event(
                "machine_rewarded",
                f"Recompensa acreditada por máquina {machine.id}: {reward}.",
            )

        return reward

    def log_event(self, event_type: str, message: str) -> None:
        """Register an event with its logical timestamp."""

        self.event_log.append(
            {"time": self.clock.current_time, "type": event_type, "message": message}
        )

    def get_event_log(self) -> list[dict[str, int | str]]:
        """Return an independent copy of the event log."""

        return [event.copy() for event in self.event_log]

    # Integrante 2: utilizar log_event() para registrar
    # compras, recompensas, decisiones del convoy,
    # ataques y eliminaciones de maquinas.
