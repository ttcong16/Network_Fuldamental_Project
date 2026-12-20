"""Build the ns-3 simulator and the optional NetAnim viewer."""

from hashlib import sha256
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
from urllib.request import urlretrieve

# ns-3 is downloaded once into .deps/ and pinned by version and checksum.
ROOT = Path(__file__).resolve().parents[1]
NS3_VERSION = "3.41"
NS3_DIR = ROOT / ".deps" / f"ns-{NS3_VERSION}"
SOURCE_FILE = ROOT / "mmc-queue.cc"
BINARY = NS3_DIR / "build/scratch" / f"ns{NS3_VERSION}-mmc-queue"
ARCHIVE_SHA256 = "d76b054abf95248e6bf0db69dc7af8739cc43d9ab73b35a7b066df02e7e5f967"
SOURCE_URL = "https://codeload.github.com/nsnam/ns-3-dev-git/tar.gz/refs/tags/ns-3.41"

# Optional NetAnim viewer and the Qt 5 packages it needs to compile.
NETANIM_DIR = ROOT / ".deps/netanim-3.109"
QT_DIR = ROOT / ".deps/qt5"
QT_PACKAGES = (
    "qtbase5-dev", "qt5-qmake", "qt5-qmake-bin", "qtbase5-dev-tools",
    "libqt5xml5t64", "libqt5printsupport5t64", "libqt5opengl5-dev", "libqt5opengl5t64",
    "libgl-dev", "libglx-dev", "libopengl-dev",
)


def _prepare_ns3():
    """Locate the build tools, unpack ns-3 if needed and link the scratch source.

    Raises:
        RuntimeError: if a build tool is missing, the archive checksum is wrong, or
            another file already uses the scratch name.
    """
    for tool in ("cmake", "g++", "make"):
        if not shutil.which(tool):
            raise RuntimeError(f"Missing {tool}; install build-essential and cmake first")
    # First use: download the release, verify it and unpack it into .deps/.
    if not (NS3_DIR / "ns3").exists():
        archive = NS3_DIR.parent / f"ns-{NS3_VERSION}.tar.gz"
        archive.parent.mkdir(exist_ok=True)
        if not archive.exists():
            print(f"Downloading ns-3 {NS3_VERSION} ...", flush=True)
            urlretrieve(SOURCE_URL, archive)
        if sha256(archive.read_bytes()).hexdigest() != ARCHIVE_SHA256:
            raise RuntimeError(f"Unexpected archive checksum: {archive}")
        with tarfile.open(archive) as source:
            source.extractall(archive.parent, filter="data")
        (archive.parent / f"ns-3-dev-git-ns-{NS3_VERSION}").rename(NS3_DIR)

    # Use one source file for both main.py and native ./ns3 build/run commands.
    scratch = NS3_DIR / "scratch" / SOURCE_FILE.name
    if not scratch.is_symlink() or scratch.resolve() != SOURCE_FILE:
        if scratch.exists() and scratch.read_bytes() != SOURCE_FILE.read_bytes():
            raise RuntimeError(f"Different source already exists at {scratch}. Save it before building.")
        scratch.unlink(missing_ok=True)
        scratch.symlink_to(os.path.relpath(SOURCE_FILE, scratch.parent))


def build_ns3():
    """Install the pinned release on first use and compile the C++ target.

    Returns:
        Path of the compiled simulator.
    """
    _prepare_ns3()
    command = [sys.executable, str(NS3_DIR / "ns3")]
    # Configure only once, with just the modules this project uses.
    if not (NS3_DIR / "cmake-cache/CMakeCache.txt").exists():
        subprocess.run(command + [
            "configure", "--build-profile=release",
            "--enable-modules=core,network,internet,point-to-point,netanim",
            "--disable-examples", "--disable-tests",
        ], cwd=NS3_DIR, check=True)
    subprocess.run(command + ["build", "mmc-queue", "-j", "2"], cwd=NS3_DIR, check=True)
    if not BINARY.is_file():
        raise RuntimeError(f"ns-3 did not produce {BINARY}")
    print(f"Built {BINARY}", flush=True)
    return BINARY


def ns3_binary():
    """Build on first use or after a C++ edit, and otherwise reuse the binary.

    Returns:
        Path of an up-to-date simulator binary.
    """
    scratch = NS3_DIR / "scratch" / SOURCE_FILE.name
    # Rebuild when ns-3, the binary or the source link is missing, or mmc-queue.cc is newer.
    if (not (NS3_DIR / "ns3").is_file() or not BINARY.is_file()
            or not scratch.is_symlink() or scratch.resolve() != SOURCE_FILE
            or SOURCE_FILE.stat().st_mtime_ns > BINARY.stat().st_mtime_ns):
        return build_ns3()
    return BINARY


def build_netanim():
    """Build the optional NetAnim viewer and register its desktop launcher.

    Steps: clone NetAnim 3.109, find or unpack a local Qt 5 toolchain, compile it,
    then add a menu entry that runs visualize.py.
    """
    for tool in ("git", "g++", "make", "apt-get", "dpkg-deb"):
        if not shutil.which(tool):
            raise RuntimeError(f"Required tool is missing: {tool}")
    ROOT.joinpath(".deps").mkdir(exist_ok=True)
    if not NETANIM_DIR.exists():
        subprocess.run(["git", "clone", "--depth", "1", "--branch", "netanim-3.109",
                        "https://gitlab.com/nsnam/netanim.git", str(NETANIM_DIR)], check=True)
    qmake = shutil.which("qmake")
    extra_include = []
    if not qmake:
        # Use Ubuntu's development files with the system Qt runtime, without installing globally.
        packages = ROOT / ".deps/qt5-packages"
        packages.mkdir(exist_ok=True)
        subprocess.run(["apt-get", "download", *QT_PACKAGES], cwd=packages, check=True)
        for package in sorted(packages.glob("*.deb")):
            subprocess.run(["dpkg-deb", "-x", str(package), str(QT_DIR)], check=True)
        qmake = QT_DIR / "usr/lib/qt5/bin/qmake"
        qt_conf = qmake.parent / "qt.conf"
        qt_conf.write_text(f"[Paths]\nPrefix={QT_DIR / 'usr'}\n"
                           "Headers=include/x86_64-linux-gnu/qt5\nLibraries=lib/x86_64-linux-gnu\n"
                           "ArchData=lib/x86_64-linux-gnu/qt5\nHostData=lib/x86_64-linux-gnu/qt5\n"
                           "HostBinaries=lib/qt5/bin\nLibraryExecutables=lib/qt5/bin\n")
        # Point the unpacked .so links at the Qt libraries already installed on the system.
        for library in (QT_DIR / "usr/lib/x86_64-linux-gnu").glob("*.so"):
            if library.is_symlink() and not library.exists():
                installed = Path("/usr/lib/x86_64-linux-gnu") / library.readlink()
                if installed.exists():
                    library.unlink()
                    library.symlink_to(installed)
        extra_include = [f"INCLUDEPATH+={QT_DIR / 'usr/include'}",
                         f"LIBS+=-L{QT_DIR / 'usr/lib/x86_64-linux-gnu'}"]
    # Generate the Makefile and compile.
    subprocess.run([str(qmake), "NetAnim.pro", *extra_include], cwd=NETANIM_DIR, check=True)
    subprocess.run(["make", "-j2"], cwd=NETANIM_DIR, check=True)
    # Add a launcher to the user's app menu, pointing to this project's demo.
    applications = Path.home() / ".local/share/applications"
    applications.mkdir(parents=True, exist_ok=True)
    (applications / "csktm-netanim.desktop").write_text(
        "[Desktop Entry]\nType=Application\nName=CSKTM M-M-c - NetAnim\n"
        "Comment=Run the ns-3 queue demo and open its animation viewer\n"
        f'Exec="{sys.executable}" "{ROOT / "visualize.py"}"\n'
        f"Path={ROOT}\nIcon={NETANIM_DIR / 'resources/netanim-logo.png'}\n"
        "Terminal=false\nCategories=Education;Science;\n", encoding="utf-8")
    print("NetAnim is ready. Run: .venv/bin/python visualize.py", flush=True)
