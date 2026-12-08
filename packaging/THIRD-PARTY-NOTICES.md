# Third-party software in the OGR Slip2D installers

OGR Slip2D is free software under the GNU Affero General Public License,
version 3 or later (`LICENSE.txt`). Its source code, for this version and
every other, is at <https://github.com/samuelsl27/OGR-Slip2D>. Its shared
core, OGR Core (`ogr_core`), is under the same licence, at
<https://github.com/samuelsl27/OGR-Core>.

The installed program bundles the following libraries, each under its own
licence. Their files are in the program folder (`_internal/` on Windows and
Linux, `OGR Slip2D.app/Contents/Frameworks/` on macOS).

| Library | Licence | Source |
|---|---|---|
| Python | PSF License 2 | <https://www.python.org> |
| Qt 6 | GNU LGPL 3 | <https://download.qt.io/official_releases/qt/> |
| PySide6 and Shiboken6 (Qt for Python) | GNU LGPL 3 | <https://code.qt.io/cgit/pyside/pyside-setup.git/> |
| NumPy | BSD 3-Clause (bundled OpenBLAS: BSD 3-Clause; GCC runtime libraries: GPL 3 with the GCC Runtime Library Exception) | <https://github.com/numpy/numpy> |
| SciPy | BSD 3-Clause (bundled OpenBLAS and GCC runtime libraries as NumPy) | <https://github.com/scipy/scipy> |
| Shapely | BSD 3-Clause | <https://github.com/shapely/shapely> |
| GEOS (bundled with Shapely) | GNU LGPL 2.1 | <https://github.com/libgeos/geos> |
| Matplotlib | Matplotlib License (PSF-based) | <https://github.com/matplotlib/matplotlib> |
| h5py | BSD 3-Clause | <https://github.com/h5py/h5py> |
| HDF5 (bundled with h5py) | HDF5 License (BSD-style) | <https://github.com/HDFGroup/hdf5> |
| ReportLab | BSD 3-Clause | <https://www.reportlab.com/opensource/> |
| ezdxf | MIT | <https://github.com/mozman/ezdxf> |
| QtAwesome | MIT | <https://github.com/spyder-ide/qtawesome> |
| QtPy | MIT | <https://github.com/spyder-ide/qtpy> |
| Pillow | MIT-CMU (HPND) | <https://github.com/python-pillow/Pillow> |
| contourpy | BSD 3-Clause | <https://github.com/contourpy/contourpy> |
| cycler | BSD 3-Clause | <https://github.com/matplotlib/cycler> |
| fontTools | MIT | <https://github.com/fonttools/fonttools> |
| kiwisolver | BSD 3-Clause | <https://github.com/nucleic/kiwi> |
| packaging | Apache 2.0 or BSD 2-Clause | <https://github.com/pypa/packaging> |
| pyparsing | MIT | <https://github.com/pyparsing/pyparsing> |
| python-dateutil | Apache 2.0 and BSD 3-Clause | <https://github.com/dateutil/dateutil> |
| charset-normalizer | MIT | <https://github.com/jawah/charset_normalizer> |
| tzdata | Apache 2.0 | <https://github.com/python/tzdata> |
| typing_extensions | PSF License 2 | <https://github.com/python/typing_extensions> |
| OpenSSL (Python's `ssl`) | Apache 2.0 | <https://github.com/openssl/openssl> |
| libffi (Python's `ctypes`) | MIT | <https://github.com/libffi/libffi> |
| PyInstaller bootloader | GPL 2 or later, with the bootloader exception | <https://github.com/pyinstaller/pyinstaller> |

## Icon fonts (bundled with QtAwesome)

| Font | Licence |
|---|---|
| Font Awesome Free 5 and 6 | SIL Open Font License 1.1 |
| Elusive Icons | SIL Open Font License 1.1 |
| Material Design Icons | Apache 2.0 |
| Phosphor Icons | MIT |
| Remix Icon | Apache 2.0 |
| Codicons | CC BY 4.0 |

## Qt and PySide6 (LGPL 3)

Qt and PySide6 are linked dynamically: they are separate shared libraries
in the program folder, and you may replace them with your own builds of
the same version. The GNU Lesser General Public License, version 3, is at
<https://www.gnu.org/licenses/lgpl-3.0.html>; the source code of the Qt and
Qt for Python versions bundled here is at the addresses above. GEOS (LGPL
2.1) is likewise a separate shared library next to Shapely.

## The installers

The installers carry code of the tools that build them, which is not part
of OGR Slip2D:

| Tool | Licence | Source |
|---|---|---|
| Inno Setup (the Windows setup program and its uninstaller) | Inno Setup License (zlib-style) | <https://github.com/jrsoftware/issrc> |
| WiX Toolset v7 (the `.msi` wizard dialogs and their custom actions) | Microsoft Reciprocal License (MS-RL) | <https://github.com/wixtoolset/wix> |

On Windows the program folder also holds Microsoft's Visual C++ and
Universal C runtime libraries, redistributed under Microsoft's terms.
