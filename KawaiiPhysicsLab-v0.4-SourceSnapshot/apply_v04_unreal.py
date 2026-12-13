"""Inject the Unreal export action into the generated v0.4 application tree."""
from __future__ import annotations

import sys
from pathlib import Path

root = Path(sys.argv[1]).resolve()
app_path = root / "kawaii_lab" / "app.py"
app = app_path.read_text(encoding="utf-8")


def replace_once(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"Expected exactly one insertion point for {label}; found {count}.")
    return source.replace(old, new, 1)


import_line = "from kawaii_lab.exporter import export_universal, export_report\n"
if "from kawaii_lab.unreal_export import " not in app:
    app = replace_once(
        app,
        import_line,
        import_line + "from kawaii_lab.unreal_export import PROFILES, ExportError, export_unreal_package\n",
        "Unreal exporter import",
    )

button_line = '            ("Exportar perfil", self.export_profile),\n'
if '("Exportar a Unreal", self.export_unreal)' not in app:
    app = replace_once(
        app,
        button_line,
        button_line + '            ("Exportar a Unreal", self.export_unreal),\n',
        "Unreal toolbar button",
    )

method_anchor = "    def export_report_file(self):\n"
if "    def export_unreal(self):\n" not in app:
    method = '''    def export_unreal(self):
        """Genera un paquete de configuración para el plugin Kawaii Physics de Unreal."""
        self.update_group(silent=True)
        self.update_curve(silent=True)
        labels = [profile.label for profile in PROFILES.values()]
        choice, ok = QInputDialog.getItem(
            self, "Exportar a Unreal Engine", "Versión del plugin Kawaii Physics:", labels, 0, False
        )
        if not ok:
            return
        profile_id = next(pid for pid, profile in PROFILES.items() if profile.label == choice)
        folder = QFileDialog.getExistingDirectory(self, "Carpeta de salida")
        if not folder:
            return
        anim_blueprint = ""
        if PROFILES[profile_id].python_apply:
            anim_blueprint, _ = QInputDialog.getText(
                self, "AnimBlueprint (opcional)", "Ruta del AnimBlueprint en Unreal:"
            )
        try:
            files = export_unreal_package(
                self.project, folder, profile_id, anim_bp_path=(anim_blueprint or "").strip()
            )
        except ExportError as exc:
            QMessageBox.warning(self, "No se puede exportar", str(exc))
            return
        except Exception as exc:
            QMessageBox.critical(self, "Error de exportación", str(exc))
            return
        names = "\\n".join(f"- {path.name}" for path in files.values())
        QMessageBox.information(
            self,
            "Paquete para Unreal generado",
            "Archivos creados:\\n" + names
            + "\\n\\nEl script no se ha ejecutado dentro de Unreal. Consulta la guía incluida.",
        )
        self.statusBar().showMessage(f"Paquete de Unreal generado en {folder}")

'''
    app = replace_once(app, method_anchor, method + method_anchor, "Unreal export method")

app_path.write_text(app, encoding="utf-8", newline="\n")

entry_path = root / "kawaii_lab" / "__main__.py"
entry = entry_path.read_text(encoding="utf-8")
self_test_anchor = '        check("selected-bone-inspector", window.selected_bone_label is not None)\n'
if 'check("unreal-export-action"' not in entry:
    entry = replace_once(
        entry,
        self_test_anchor,
        self_test_anchor
        + "        from kawaii_lab.unreal_export import PROFILES\n"
        + '        check("unreal-export-action", callable(window.export_unreal))\n'
        + '        check("unreal-profile-1-11", "kawaii_1_11" in PROFILES)\n',
        "Unreal packaged self-test",
    )
entry_path.write_text(entry, encoding="utf-8", newline="\n")

print("Acción de exportación a Unreal integrada en la interfaz y auto-prueba.")
