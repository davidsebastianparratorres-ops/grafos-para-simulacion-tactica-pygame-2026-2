from src.views.app_view import AppView
from src.views.screens.load_screen import LoadScreen
from src.views.screens.planning_screen import PlanningScreen
from src.views.screens.result_overlay import ResultOverlay
from src.views.screens.simulation_screen import SimulationScreen


def main() -> None:
    app = AppView()
    app.register_screen("LOAD", LoadScreen(app))
    app.register_screen("PLANNING", PlanningScreen(app))
    app.register_screen("SIMULATION", SimulationScreen(app))
    app.register_result_overlay(ResultOverlay(app))
    app.run()


if __name__ == "__main__":
    main()
