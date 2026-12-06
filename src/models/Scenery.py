from dataclasses import dataclass, field
from math import isfinite
from src.models.GraphE import GraphE
from src.models.GraphM import GraphM
from src.models.Parameters import Parameters
from src.models.Helicopter import Helicopter


@dataclass
class Scenery:
    graph_e: GraphE
    graph_m: GraphM
    parameters: Parameters
    helicopters: list[Helicopter] = field(default_factory=list)
    available_budget: float = field(init=False)

    def __post_init__(self) -> None:
        """Initialize the shared simulation budget."""

        if (
            not isfinite(self.parameters.initial_budget)
            or self.parameters.initial_budget < 0
        ):
            raise ValueError("El presupuesto inicial debe ser finito y no negativo.")

        self.available_budget = self.parameters.initial_budget

    def spend_budget(self, amount: float) -> None:
        """Deduct an expense from the shared budget."""

        if not isfinite(amount) or amount < 0:
            raise ValueError("El costo debe ser finito y no negativo.")

        if amount > self.available_budget:
            raise ValueError("Presupuesto insuficiente.")

        self.available_budget -= amount

    def credit_budget(self, amount: float) -> None:
        """Add income to the shared budget."""

        if not isfinite(amount) or amount < 0:
            raise ValueError("El ingreso debe ser finito y no negativo.")

        new_budget: float = self.available_budget + amount

        if not isfinite(new_budget):
            raise ValueError("El presupuesto resultante debe ser finito.")

        self.available_budget = new_budget

    # Team 2: call spend_budget(soldier.cost)
    # when the purchase of a soldier is authorized.

    # Team 2: call credit_budget(machine.reward)
    # when a machine is eliminated for the first time.

    # Purchases, rewards, and flights must use
    # available_budget. Do not create another independent balance.
