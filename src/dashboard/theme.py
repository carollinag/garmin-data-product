"""Cores dos gráficos por tema do Streamlit (claro/escuro).

Validadas (contraste, separação entre degraus) contra os fundos do Streamlit: #ffffff e #0e1117.
As zonas de FC são uma escala ordinal de um só azul; no escuro a escala inverte para a zona
mais intensa continuar sendo a de maior contraste.
"""

from dataclasses import dataclass
from typing import Literal

ThemeType = Literal["light", "dark"]


@dataclass(frozen=True)
class ChartPalette:
    surface: str
    series: str
    text: str
    muted: str
    zones: tuple[str, str, str, str, str]  # Z1 → Z5

    def zone_color(self, zone_number: int) -> str:
        """Z0 (abaixo da Z1) e Z6 (acima da FC máx.) ficam neutras: são fora da escala."""
        return self.zones[zone_number - 1] if 1 <= zone_number <= 5 else self.muted


_PALETTES: dict[ThemeType, ChartPalette] = {
    "light": ChartPalette(
        surface="#ffffff",
        series="#2a78d6",
        text="#52514e",
        muted="#898781",
        zones=("#86b6ef", "#5598e7", "#2a78d6", "#1c5cab", "#104281"),
    ),
    "dark": ChartPalette(
        surface="#0e1117",
        series="#3987e5",
        text="#c3c2b7",
        muted="#898781",
        zones=("#184f95", "#2a78d6", "#5598e7", "#86b6ef", "#b7d3f6"),
    ),
}


def palette_for(theme: str | None) -> ChartPalette:
    return _PALETTES["dark" if theme == "dark" else "light"]
