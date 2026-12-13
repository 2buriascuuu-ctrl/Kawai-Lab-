"""Exportación FBX modificada mediante el puente nativo Assimp."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def bridge_path() -> Path:
    candidates = []
    configured = os.environ.get("KPL_ASSIMP_BRIDGE_PATH")
    if configured:
        candidates.append(Path(configured))
    if getattr(sys, "frozen", False):
        candidates.append(Path(sys._MEIPASS) / "tools" / "kpl_assimp_bridge.exe")
        candidates.append(Path(sys.executable).resolve().parent / "tools" / "kpl_assimp_bridge.exe")
    candidates.append(Path(__file__).resolve().parent.parent / "tools" / "kpl_assimp_bridge.exe")
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise RuntimeError(
        "No se encontró el exportador FBX nativo. Esta compilación no puede exportar FBX modificado."
    )


def export_modified_fbx(source_path, output_path, bone_rotations):
    source = Path(source_path).expanduser().resolve()
    target = Path(output_path).expanduser().resolve()
    if source.suffix.lower() != ".fbx":
        raise ValueError("La exportación FBX modificada requiere un archivo FBX de origen.")
    if not source.is_file():
        raise FileNotFoundError(f"No existe el FBX original: {source}")
    if not bone_rotations:
        raise ValueError("No hay modificaciones de huesos. No se generará una copia disfrazada de exportación.")
    cleaned = {}
    for name, values in bone_rotations.items():
        if not str(name).strip() or len(values) != 3:
            raise ValueError("Cada modificación requiere nombre de hueso y tres ángulos Euler.")
        rotation = tuple(float(v) for v in values)
        if not all(-180.0 <= v <= 180.0 for v in rotation):
            raise ValueError(f"Los ángulos de {name} deben estar entre -180° y 180°.")
        if max(abs(v) for v in rotation) > 1e-4:
            cleaned[str(name)] = rotation
    if not cleaned:
        raise ValueError("Todas las rotaciones son cero; aplica una modificación real antes de exportar.")

    bridge = bridge_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="kpl_fbx_") as temp_dir:
        override_file = Path(temp_dir) / "bone_rotations.tsv"
        report_file = Path(temp_dir) / "verification.json"
        with override_file.open("w", encoding="utf-8", newline="\n") as stream:
            for name, (rx, ry, rz) in sorted(cleaned.items()):
                if "\t" in name or "\n" in name or "\r" in name:
                    raise ValueError("El nombre de un hueso no puede contener tabuladores o saltos de línea.")
                stream.write(f"{name}\t{rx:.9f}\t{ry:.9f}\t{rz:.9f}\n")
        result = subprocess.run(
            [str(bridge), "export", str(source), str(target), str(override_file), str(report_file)],
            capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
        )
        if result.returncode != 0:
            detail = (result.stderr or result.stdout or "El puente FBX terminó con error.").strip()
            if target.exists():
                target.unlink()
            raise RuntimeError(detail)
        if not target.is_file() or target.stat().st_size == 0:
            raise RuntimeError("El exportador terminó sin producir un FBX válido.")
        if not report_file.is_file():
            target.unlink(missing_ok=True)
            raise RuntimeError("El puente no generó el informe de verificación.")
        report = json.loads(report_file.read_text(encoding="utf-8"))
        if not report.get("verified", False):
            target.unlink(missing_ok=True)
            raise RuntimeError(
                "El FBX exportado no superó la verificación de estructura, pesos y animaciones. "
                + str(report.get("message", ""))
            )
        return target, report, result.stdout.strip()
