import subprocess
import sys


def test_core_package_imports_without_optional_runtime_modules():
    code = """
import sys
import kawaii_physics_lab.core
forbidden = {"PySide6", "pyqtgraph", "OpenGL", "assimp_py", "unreal"}
assert not any(name.split(".")[0] in forbidden for name in sys.modules)
"""
    subprocess.run([sys.executable, "-c", code], check=True)
