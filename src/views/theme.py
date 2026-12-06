import pygame

WINDOW_SIZE = (1280, 720)
FPS = 60

# Layout dimensions and spacing
TOP_BAR_HEIGHT = 48
SIDE_PANEL_WIDTH = 340
EVENT_LOG_HEIGHT = 130
PADDING = 12
MARGIN = 8
BORDER_RADIUS = 6
CONTROL_HEIGHT = 32
ROW_HEIGHT = 28

# ---------------------------------------------------------------------------
# Tactical military palette: olive/charcoal base, sand and brass accents.
# Rule: one hue family per category so the eye separates "my network"
# (cool tones and sands) from "the enemy network" (warm rust tones).
# ---------------------------------------------------------------------------

# Base UI colors
BG_COLOR = (17, 21, 17)
PANEL_BG = (26, 31, 25)
SURFACE_BG = (35, 42, 33)
SURFACE_HOVER = (47, 56, 44)
ROW_ALT_BG = (30, 36, 29)
BORDER_COLOR = (66, 77, 60)
BORDER_FOCUS = (201, 176, 110)

TEXT_COLOR = (226, 228, 212)
MUTED_TEXT = (138, 147, 126)
DISABLED_BG = (38, 43, 36)
DISABLED_TEXT = (96, 104, 88)

ACCENT_COLOR = (190, 163, 94)        # brass
ACCENT_HOVER = (212, 186, 116)
SUCCESS_COLOR = (112, 168, 92)       # moss
WARNING_COLOR = (222, 158, 58)       # amber
ERROR_COLOR = (196, 69, 54)          # brick

# Graph colors - G_M (enemy, underground): warm / rust
GM_EDGE_COLOR = (128, 94, 80)
GM_ENTRY_COLOR = (226, 140, 56)
GM_EXIT_COLOR = (200, 56, 46)

# Graph colors - G_E (human, elevated)
GE_ROAD_COLOR = (194, 178, 128)      # sand
GE_BRIDGE_COLOR = (92, 160, 178)     # steel blue
GE_BRIDGE_BROKEN = (196, 69, 54)
MST_EDGE_COLOR = (74, 200, 164)      # signal teal
ROUTE_PREVIEW_COLOR = (244, 232, 112)  # pale yellow, distinct from amber alerts
SURVEILLANCE_COLOR = (112, 168, 92, 38)
SURVEILLANCE_OUTLINE_COLOR = (112, 168, 92)
EFFECTIVE_RANGE_COLOR = (196, 69, 54, 50)

# Vertex colors
BASE_COLOR = (86, 140, 196)
TOWER_BUILT_COLOR = (122, 184, 92)
TOWER_CANDIDATE_COLOR = (108, 116, 96)
HELIPORT_COLOR = (158, 128, 190)
TRANSIT_COLOR = (168, 173, 156)

# Entity colors
CONVOY_COLOR = (228, 84, 58)
SOLDIER_COLOR = (118, 210, 222)
HELICOPTER_COLOR = (204, 172, 232)
ATTACK_FLASH_COLOR = (255, 226, 110)

# Decoration
GRID_COLOR = (24, 29, 23)
COMPASS_COLOR = (150, 140, 100)
TOWER_HALO_COLOR = (122, 184, 92, 45)

# SysFont accepts a comma-separated list and uses the first one available.
FONT_UI = "segoeui,calibri,arial,dejavusans"
FONT_MONO = "consolas,couriernew,dejavusansmono"


class Fonts:
    def __init__(self) -> None:
        self.title = pygame.font.SysFont(FONT_UI, 24, bold=True)
        self.subtitle = pygame.font.SysFont(FONT_UI, 16, bold=True)
        self.body = pygame.font.SysFont(FONT_UI, 14)
        self.small = pygame.font.SysFont(FONT_UI, 12)
        self.mono = pygame.font.SysFont(FONT_MONO, 12)