"""Versioned export profiles backed by property names extracted from plugin headers."""
from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent / "data"


@dataclass(frozen=True)
class ExportProfile:
    id: str
    label: str
    plugin_version: str
    repository: str
    commit: str
    source_files: tuple
    node_properties: frozenset
    physics_settings_properties: frozenset
    enums: dict
    python_apply: bool
    notes: str

    def has(self, property_name: str) -> bool:
        return property_name in self.node_properties


def _load(file_name, profile_id, label, python_apply, notes):
    data_path = DATA_DIR / file_name
    if not data_path.is_file():
        raise FileNotFoundError(
            f"No se encontraron los metadatos de Kawaii Physics: {data_path}"
        )
    data = json.loads(data_path.read_text(encoding="utf-8"))
    return ExportProfile(
        id=profile_id,
        label=label,
        plugin_version=data["version_name"],
        repository=data["repository"],
        commit=data["commit"],
        source_files=tuple(data["source_files"]),
        node_properties=frozenset(data["anim_node_properties"]),
        physics_settings_properties=frozenset(data["physics_settings_properties"]),
        enums=data["enums"],
        python_apply=python_apply,
        notes=notes,
    )


PROFILES = {
    "kawaii_1_22": _load(
        "kawaii_1_22_properties.json",
        "kawaii_1_22",
        "Kawaii Physics 1.22.0 (script Python de editor)",
        True,
        "Incluye KawaiiPhysicsEditorLibrary: el script puede añadir/actualizar nodos. "
        "Requiere el plugin Kawaii Physics y Python Editor Script Plugin activados.",
    ),
    "kawaii_1_11": _load(
        "kawaii_1_11_properties.json",
        "kawaii_1_11",
        "Kawaii Physics 1.11.1 (valores para copiar)",
        False,
        "Esta versión no tiene la API de scripting del editor; los valores se copian manualmente.",
    ),
}


def get_profile(profile_id: str) -> ExportProfile:
    try:
        return PROFILES[profile_id]
    except KeyError:
        available = ", ".join(PROFILES)
        raise ValueError(f"Perfil desconocido: {profile_id!r}. Disponibles: {available}") from None
