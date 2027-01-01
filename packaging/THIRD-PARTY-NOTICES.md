# Third-party software in the OGR Slip2D installers

OGR Slip2D is free software under the GNU Affero General Public License,
version 3 or later (`LICENSE.txt`). Its source code, for this version and
every other, is at <https://github.com/samuelsl27/OGR-Slip2D>. Its shared
core, OGR Core (`ogr_core`), and the shared pieces of its interface, OGR GUI
(`ogr_ui`), are under the same licence, at
<https://github.com/samuelsl27/OGR-Core> and
<https://github.com/samuelsl27/OGR-GUI>.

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
| Font Awesome Free 5 and 6, by Fonticons, Inc. (<https://fontawesome.com>) | SIL Open Font License 1.1 (the fonts) and CC BY 4.0 (the icons, recoloured and otherwise as published) |
| Elusive Icons | SIL Open Font License 1.1 |
| Material Design Icons | Apache 2.0 |
| Phosphor Icons | MIT |
| Remix Icon | Apache 2.0 |
| Codicons | CC BY 4.0 |

## Colour tables (in OGR GUI)

Five of the contour palettes OGR GUI offers are tables published by other
authors, changed only in form (eight bits a channel): **Turbo** (Anton
Mikhailov, Google LLC; Apache 2.0), **Magma** and **Plasma** (Nathaniel J.
Smith and Stéfan van der Walt; CC0 1.0), **Cividis** (Jamie R. Nuñez,
Christopher R. Anderton and Ryan S. Renslow, Battelle Memorial Institute;
BSD-style) and **Batlow** (Fabio Crameri; MIT). Their licences are at the end
of this file.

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

## The licences of the colour tables

The file `LICENSE-PALETTES.txt` of OGR GUI, whole:

````text
Colour tables of other authors in OGR GUI
==============================================================================

ogr_ui/palette_tables.py and tests/data/palettes/ hold five colour tables
published by other authors. Each keeps its own licence, all of them compatible
with the AGPL-3.0-or-later of the rest of the package. They were taken on
2026-12-25 and changed only in form: from fractions of one to eight bits a
channel in ogr_ui/palette_tables.py.

Turbo
  Anton Mikhailov, Google LLC. Apache License 2.0 (1).
  https://gist.github.com/mikhailov-work/ee72ba4191942acecc03fe6da94fc73f
Magma, Plasma
  Nathaniel J. Smith and Stefan van der Walt. CC0 1.0 (2).
  https://github.com/BIDS/colormap (colormaps.py)
Cividis
  Jamie R. Nunez, Christopher R. Anderton and Ryan S. Renslow, Pacific
  Northwest National Laboratory. BSD-style licence of Battelle (3).
  https://github.com/pnnl/cmaputil (colormaps/cividisHexValues.txt)
  Described in PLoS ONE 13(7), e0199239 (2018),
  https://doi.org/10.1371/journal.pone.0199239
Batlow
  Fabio Crameri. MIT License (4).
  Scientific colour maps 8.0.1, https://doi.org/10.5281/zenodo.8409685
  (batlow/batlow.txt)


==============================================================================
(1) Turbo
==============================================================================

Copyright 2019 Google LLC.
SPDX-License-Identifier: Apache-2.0
Author: Anton Mikhailov

                                 Apache License
                           Version 2.0, January 2004
                        http://www.apache.org/licenses/

   TERMS AND CONDITIONS FOR USE, REPRODUCTION, AND DISTRIBUTION

   1. Definitions.

      "License" shall mean the terms and conditions for use, reproduction,
      and distribution as defined by Sections 1 through 9 of this document.

      "Licensor" shall mean the copyright owner or entity authorized by
      the copyright owner that is granting the License.

      "Legal Entity" shall mean the union of the acting entity and all
      other entities that control, are controlled by, or are under common
      control with that entity. For the purposes of this definition,
      "control" means (i) the power, direct or indirect, to cause the
      direction or management of such entity, whether by contract or
      otherwise, or (ii) ownership of fifty percent (50%) or more of the
      outstanding shares, or (iii) beneficial ownership of such entity.

      "You" (or "Your") shall mean an individual or Legal Entity
      exercising permissions granted by this License.

      "Source" form shall mean the preferred form for making modifications,
      including but not limited to software source code, documentation
      source, and configuration files.

      "Object" form shall mean any form resulting from mechanical
      transformation or translation of a Source form, including but
      not limited to compiled object code, generated documentation,
      and conversions to other media types.

      "Work" shall mean the work of authorship, whether in Source or
      Object form, made available under the License, as indicated by a
      copyright notice that is included in or attached to the work
      (an example is provided in the Appendix below).

      "Derivative Works" shall mean any work, whether in Source or Object
      form, that is based on (or derived from) the Work and for which the
      editorial revisions, annotations, elaborations, or other modifications
      represent, as a whole, an original work of authorship. For the purposes
      of this License, Derivative Works shall not include works that remain
      separable from, or merely link (or bind by name) to the interfaces of,
      the Work and Derivative Works thereof.

      "Contribution" shall mean any work of authorship, including
      the original version of the Work and any modifications or additions
      to that Work or Derivative Works thereof, that is intentionally
      submitted to Licensor for inclusion in the Work by the copyright owner
      or by an individual or Legal Entity authorized to submit on behalf of
      the copyright owner. For the purposes of this definition, "submitted"
      means any form of electronic, verbal, or written communication sent
      to the Licensor or its representatives, including but not limited to
      communication on electronic mailing lists, source code control systems,
      and issue tracking systems that are managed by, or on behalf of, the
      Licensor for the purpose of discussing and improving the Work, but
      excluding communication that is conspicuously marked or otherwise
      designated in writing by the copyright owner as "Not a Contribution."

      "Contributor" shall mean Licensor and any individual or Legal Entity
      on behalf of whom a Contribution has been received by Licensor and
      subsequently incorporated within the Work.

   2. Grant of Copyright License. Subject to the terms and conditions of
      this License, each Contributor hereby grants to You a perpetual,
      worldwide, non-exclusive, no-charge, royalty-free, irrevocable
      copyright license to reproduce, prepare Derivative Works of,
      publicly display, publicly perform, sublicense, and distribute the
      Work and such Derivative Works in Source or Object form.

   3. Grant of Patent License. Subject to the terms and conditions of
      this License, each Contributor hereby grants to You a perpetual,
      worldwide, non-exclusive, no-charge, royalty-free, irrevocable
      (except as stated in this section) patent license to make, have made,
      use, offer to sell, sell, import, and otherwise transfer the Work,
      where such license applies only to those patent claims licensable
      by such Contributor that are necessarily infringed by their
      Contribution(s) alone or by combination of their Contribution(s)
      with the Work to which such Contribution(s) was submitted. If You
      institute patent litigation against any entity (including a
      cross-claim or counterclaim in a lawsuit) alleging that the Work
      or a Contribution incorporated within the Work constitutes direct
      or contributory patent infringement, then any patent licenses
      granted to You under this License for that Work shall terminate
      as of the date such litigation is filed.

   4. Redistribution. You may reproduce and distribute copies of the
      Work or Derivative Works thereof in any medium, with or without
      modifications, and in Source or Object form, provided that You
      meet the following conditions:

      (a) You must give any other recipients of the Work or
          Derivative Works a copy of this License; and

      (b) You must cause any modified files to carry prominent notices
          stating that You changed the files; and

      (c) You must retain, in the Source form of any Derivative Works
          that You distribute, all copyright, patent, trademark, and
          attribution notices from the Source form of the Work,
          excluding those notices that do not pertain to any part of
          the Derivative Works; and

      (d) If the Work includes a "NOTICE" text file as part of its
          distribution, then any Derivative Works that You distribute must
          include a readable copy of the attribution notices contained
          within such NOTICE file, excluding those notices that do not
          pertain to any part of the Derivative Works, in at least one
          of the following places: within a NOTICE text file distributed
          as part of the Derivative Works; within the Source form or
          documentation, if provided along with the Derivative Works; or,
          within a display generated by the Derivative Works, if and
          wherever such third-party notices normally appear. The contents
          of the NOTICE file are for informational purposes only and
          do not modify the License. You may add Your own attribution
          notices within Derivative Works that You distribute, alongside
          or as an addendum to the NOTICE text from the Work, provided
          that such additional attribution notices cannot be construed
          as modifying the License.

      You may add Your own copyright statement to Your modifications and
      may provide additional or different license terms and conditions
      for use, reproduction, or distribution of Your modifications, or
      for any such Derivative Works as a whole, provided Your use,
      reproduction, and distribution of the Work otherwise complies with
      the conditions stated in this License.

   5. Submission of Contributions. Unless You explicitly state otherwise,
      any Contribution intentionally submitted for inclusion in the Work
      by You to the Licensor shall be under the terms and conditions of
      this License, without any additional terms or conditions.
      Notwithstanding the above, nothing herein shall supersede or modify
      the terms of any separate license agreement you may have executed
      with Licensor regarding such Contributions.

   6. Trademarks. This License does not grant permission to use the trade
      names, trademarks, service marks, or product names of the Licensor,
      except as required for reasonable and customary use in describing the
      origin of the Work and reproducing the content of the NOTICE file.

   7. Disclaimer of Warranty. Unless required by applicable law or
      agreed to in writing, Licensor provides the Work (and each
      Contributor provides its Contributions) on an "AS IS" BASIS,
      WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or
      implied, including, without limitation, any warranties or conditions
      of TITLE, NON-INFRINGEMENT, MERCHANTABILITY, or FITNESS FOR A
      PARTICULAR PURPOSE. You are solely responsible for determining the
      appropriateness of using or redistributing the Work and assume any
      risks associated with Your exercise of permissions under this License.

   8. Limitation of Liability. In no event and under no legal theory,
      whether in tort (including negligence), contract, or otherwise,
      unless required by applicable law (such as deliberate and grossly
      negligent acts) or agreed to in writing, shall any Contributor be
      liable to You for damages, including any direct, indirect, special,
      incidental, or consequential damages of any character arising as a
      result of this License or out of the use or inability to use the
      Work (including but not limited to damages for loss of goodwill,
      work stoppage, computer failure or malfunction, or any and all
      other commercial damages or losses), even if such Contributor
      has been advised of the possibility of such damages.

   9. Accepting Warranty or Additional Liability. While redistributing
      the Work or Derivative Works thereof, You may choose to offer,
      and charge a fee for, acceptance of support, warranty, indemnity,
      or other liability obligations and/or rights consistent with this
      License. However, in accepting such obligations, You may act only
      on Your own behalf and on Your sole responsibility, not on behalf
      of any other Contributor, and only if You agree to indemnify,
      defend, and hold each Contributor harmless for any liability
      incurred by, or claims asserted against, such Contributor by reason
      of your accepting any such warranty or additional liability.

   END OF TERMS AND CONDITIONS

   APPENDIX: How to apply the Apache License to your work.

      To apply the Apache License to your work, attach the following
      boilerplate notice, with the fields enclosed by brackets "[]"
      replaced with your own identifying information. (Don't include
      the brackets!)  The text should be enclosed in the appropriate
      comment syntax for the file format. We also recommend that a
      file or class name and description of purpose be included on the
      same "printed page" as the copyright notice for easier
      identification within third-party archives.

   Copyright [yyyy] [name of copyright owner]

   Licensed under the Apache License, Version 2.0 (the "License");
   you may not use this file except in compliance with the License.
   You may obtain a copy of the License at

       http://www.apache.org/licenses/LICENSE-2.0

   Unless required by applicable law or agreed to in writing, software
   distributed under the License is distributed on an "AS IS" BASIS,
   WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
   See the License for the specific language governing permissions and
   limitations under the License.


==============================================================================
(2) Magma and Plasma
==============================================================================

mpl-colormaps by Nathaniel Smith & Stefan van der Walt

To the extent possible under law, the persons who associated CC0 with
mpl-colormaps have waived all copyright and related or neighboring rights
to mpl-colormaps.

You should have received a copy of the CC0 legalcode along with this
work.  If not, see <http://creativecommons.org/publicdomain/zero/1.0/>.


==============================================================================
(3) Cividis
==============================================================================

Copyright (c) 2017, Battelle Memorial Institute

1.  Battelle Memorial Institute (hereinafter Battelle) hereby grants
permission to any person or entity lawfully obtaining a copy of this software
and associated documentation files (hereinafter “the Software”) to
redistribute and use the Software in source and binary forms, with or without
modification. Such person or entity may use, copy, modify, merge, publish,
distribute, sublicense, and/or sell copies of the Software, and may permit
others to do so, subject to the following conditions:

+ Redistributions of source code must retain the above copyright notice, this
list of conditions and the following disclaimers.

+ Redistributions in binary form must reproduce the above copyright notice,
this list of conditions and the following disclaimer in the documentation
and/or other materials provided with the distribution.

+ Other than as used herein, neither the name Battelle Memorial Institute or
Battelle may be used in any form whatsoever without the express written
consent of Battelle.

2.  THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS
"AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO,
THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE
ARE DISCLAIMED. IN NO EVENT SHALL BATTELLE OR CONTRIBUTORS BE LIABLE FOR ANY
DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES
(INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES;
LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON
ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT
(INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS
SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.


==============================================================================
(4) Batlow
==============================================================================

Copyright (c) 2023, Fabio Crameri

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the ”Software”), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED ”AS IS”, WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
````
