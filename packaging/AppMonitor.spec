# Same recipe can be inspected on POSIX; Windows binaries must be built on Windows.
from pathlib import Path
import runpy
import sys

from PyInstaller.utils.hooks import collect_data_files, collect_submodules, copy_metadata

root = Path(SPECPATH).parent
app_version = runpy.run_path(str(root / "backend/app/__init__.py"))["__version__"]
version_resource = None
if sys.platform == "win32":
    from PyInstaller.utils.win32 import versioninfo

    numeric_version = tuple(int(part) for part in app_version.split(".")) + (0,)
    version_resource = versioninfo.VSVersionInfo(
        ffi=versioninfo.FixedFileInfo(filevers=numeric_version, prodvers=numeric_version),
        kids=[
            versioninfo.StringFileInfo([
                versioninfo.StringTable("040904B0", [
                    versioninfo.StringStruct("FileDescription", "AppMonitor AI"),
                    versioninfo.StringStruct("FileVersion", app_version),
                    versioninfo.StringStruct("ProductName", "AppMonitor AI"),
                    versioninfo.StringStruct("ProductVersion", app_version),
                    versioninfo.StringStruct("OriginalFilename", "AppMonitor.exe"),
                ])
            ]),
            versioninfo.VarFileInfo([versioninfo.VarStruct("Translation", [0x0409, 1200])]),
        ],
    )
frontend = root / "frontend" / "dist"
if not (frontend / "index.html").is_file():
    raise SystemExit("Build the production frontend first: cd frontend; npm ci; npm run build")

datas = [
    (str(frontend), "frontend"),
    (str(root / "backend/app/agents/semgrep_rules.yml"), "app/agents"),
    (str(root / "frontend/src/assets/fonts/SPACE-GROTESK-LICENSE.txt"), "licenses"),
]
hiddenimports = [
    "uvicorn.logging", "uvicorn.loops.asyncio", "uvicorn.protocols.http.h11_impl",
    "uvicorn.protocols.websockets.websockets_impl", "uvicorn.lifespan.on",
    "sklearn.tree._tree",
    # skops' legacy serializers live in a namespace directory without __init__.py.
    # pkgutil/collect_submodules does not enumerate it, but _persist imports it.
    "skops.io.old", "skops.io.old._general_v0", "skops.io.old._numpy_v0",
    "skops.io.old._numpy_v1",
]
if sys.platform == "win32":
    hiddenimports += ["tkinter", "tkinter.ttk", "tkinter.messagebox"]

def production_module(name):
    return not any(part in {"tests", "test", "testing"} for part in name.split("."))

# Runtime discovery: stevedore scanner entry points, skops serializers and AI schemas.
for package in ("app", "sklearn", "skops", "bandit", "langgraph", "langchain_google_genai", "google.genai"):
    hiddenimports += collect_submodules(package, filter=production_module)
for package in ("matplotlib", "reportlab", "skops", "bandit"):
    datas += collect_data_files(package, excludes=["**/tests/**", "**/test/**"])
for distribution in (
    "bandit", "skops", "scikit-learn", "langgraph", "langgraph-checkpoint",
    "langgraph-prebuilt", "langgraph-sdk", "langchain-core", "langchain-google-genai",
    "google-genai",
):
    datas += copy_metadata(distribution, recursive=True)

# Standard PyInstaller/hooks-contrib hooks supply NumPy/SciPy/sklearn/Pandas DLLs,
# Tcl/Tk, ReportLab extensions, certifi CAs and Matplotlib's DejaVu fonts/Agg backend.
a = Analysis(
    [str(root / "packaging/entry.py")], pathex=[str(root / "backend")],
    binaries=[], datas=datas, hiddenimports=hiddenimports,
    excludes=["pytest", "IPython", "notebook", "pypdfium2", "pypdf"] + (
        ["tkinter"] if sys.platform != "win32" else []
    ),
    hooksconfig={"matplotlib": {"backends": ["Agg"]}}, noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, a.binaries, a.datas, [], name="AppMonitor", debug=False,
    strip=False, upx=False, console=True, disable_windowed_traceback=False,
    version=version_resource,
)
# Console-capable bootloader preserves scanner-worker pipes and CLI shutdown.
# The native UI hides only a newly owned console, never the operator's terminal.
