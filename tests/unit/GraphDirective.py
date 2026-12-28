# ==================================================================================================================== #
# __     ___   _ ____  _     ____                        _                                                             #
# \ \   / / | | |  _ \| |   |  _ \  ___  _ __ ___   __ _(_)_ __                                                        #
#  \ \ / /| |_| | | | | |   | | | |/ _ \| '_ ` _ \ / _` | | '_ \                                                       #
#   \ V / |  _  | |_| | |___| |_| | (_) | | | | | | (_| | | | | |                                                      #
#    \_/  |_| |_|____/|_____|____/ \___/|_| |_| |_|\__,_|_|_| |_|                                                      #
#                                                                                                                      #
# ==================================================================================================================== #
# Authors:                                                                                                             #
#   Patrick Lehmann                                                                                                    #
#                                                                                                                      #
# License:                                                                                                             #
# ==================================================================================================================== #
# Copyright 2026-2026 Patrick Lehmann - Boetzingen, Germany                                                            #
#                                                                                                                      #
# Licensed under the Apache License, Version 2.0 (the "License");                                                      #
# you may not use this file except in compliance with the License.                                                     #
# You may obtain a copy of the License at                                                                              #
#                                                                                                                      #
#   http://www.apache.org/licenses/LICENSE-2.0                                                                         #
#                                                                                                                      #
# Unless required by applicable law or agreed to in writing, software                                                  #
# distributed under the License is distributed on an "AS IS" BASIS,                                                    #
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.                                             #
# See the License for the specific language governing permissions and                                                  #
# limitations under the License.                                                                                       #
#                                                                                                                      #
# SPDX-License-Identifier: Apache-2.0                                                                                  #
# ==================================================================================================================== #
#
"""
Unit tests for the directives ``vhdl:dependency-graph``, ``vhdl:compile-order-graph`` and ``vhdl:hierarchy-graph``,
and the visitors of their node.

Most tests build the text output, which lists a picture's vertices and edges.
"""
from importlib.util                 import find_spec
from re                             import search
from textwrap                       import dedent
from typing                         import Any, ClassVar
from unittest                       import skipUnless
from unittest.mock                  import patch

from pyTooling.Graph.Layout         import LayoutDirection
from pyTooling.Graph.Layout.Layered import LayeredLayout

from VHDLDomain.Graph.Directive     import GraphNode

from tests.unit.Domain              import Project


if __name__ == "__main__":  # pragma: no cover
	print("ERROR: you called a testcase declaration file as an executable module.")
	print("Use: 'python -m unitest <testcase module>'")
	exit(1)


#: A :file:`conf.py` adding design ``Demo`` of :func:`tests.unit.Graph.demo`.
CONF = dedent("""\
	from tests.unit.Graph import demo

	extensions = ["VHDLDomain"]
	vhdl_add_library_names = True


	def addDesigns(app):
		app.env.get_domain("vhdl").AddDesign("Demo", demo())


	def setup(app):
		app.connect("builder-inited", addDesigns)
""")

#: The beginning of a page: design ``Demo`` is current.
HEAD = "Page\n####\n\n.. vhdl:current-design:: Demo\n\n"

#: Whether matplotlib is installed, which draws a PNG image.
matplotlibIsInstalled = find_spec("matplotlib") is not None


class GraphProject(Project):
	"""A project with design ``Demo``."""

	_CONF: ClassVar[str] = CONF  #: The project's :file:`conf.py`.

	def _text(self, body: str, **config: Any) -> str:
		"""
		Build a page placing the body after ``vhdl:current-design`` as text, and return the text below the page's title.

		:param body:   The page's body.
		:param config: Configuration values overriding the defaults.
		:returns:      The page's text, without the title.
		"""
		self._build({"page": f"{HEAD}{body}"}, builder="text", **config)
		return (self._path / "build" / "text" / "page.txt").read_text(encoding="utf-8").removeprefix("Page\n****\n\n")

	def _tex(self) -> str:
		"""
		Return the document LaTeX builder wrote.

		:returns: The document's LaTeX source text.
		"""
		return next((self._path / "build" / "latex").glob("*.tex")).read_text(encoding="utf-8")


class Hierarchy(GraphProject):
	def test_All(self) -> None:
		text = self._text(".. vhdl:hierarchy-graph::\n")

		self.assertEqual([], self._warningLines())
		self.assertEqual(
			"   lib_A.Leaf\n"
			"     -> lib_A.Leaf(rtl)\n"
			"   lib_A.Leaf(rtl)\n"
			"   lib_B.Top\n"
			"     -> lib_B.Top(rtl)\n"
			"   lib_B.Top(rtl)\n"
			"     -> lib_A.Leaf\n",
			text
		)

	def test_Start(self) -> None:
		text = self._text(".. vhdl:hierarchy-graph:: lib_B.Top\n   :depth: 1\n")

		self.assertEqual([], self._warningLines())
		self.assertEqual("   lib_B.Top\n     -> lib_B.Top(rtl)\n   lib_B.Top(rtl)\n", text)

	def test_Start_Architecture(self) -> None:
		text = self._text(".. vhdl:hierarchy-graph:: lib_A.Leaf(rtl)\n   :follow: used-by\n")

		self.assertEqual([], self._warningLines())
		self.assertEqual(
			"   lib_A.Leaf\n     -> lib_A.Leaf(rtl)\n   lib_A.Leaf(rtl)\n   lib_B.Top\n     -> lib_B.Top(rtl)\n"
			"   lib_B.Top(rtl)\n     -> lib_A.Leaf\n",
			text
		)

	def test_Start_CurrentLibrary(self) -> None:
		text = self._text(".. vhdl:current-library:: lib_A\n\n.. vhdl:hierarchy-graph:: leaf\n")

		self.assertEqual([], self._warningLines())
		self.assertEqual("   lib_A.Leaf\n     -> lib_A.Leaf(rtl)\n   lib_A.Leaf(rtl)\n", text)

	def test_Libraries(self) -> None:
		text = self._text(".. vhdl:hierarchy-graph::\n   :libraries: lib_B\n")

		self.assertEqual([], self._warningLines())
		self.assertEqual("   lib_B.Top\n     -> lib_B.Top(rtl)\n   lib_B.Top(rtl)\n", text)

	def test_AddLibraryNames(self) -> None:
		"""``vhdl_add_library_names`` is off by default; the options override it."""
		short = "   Top\n     -> Top(rtl)\n   Top(rtl)\n"
		long =  "   lib_B.Top\n     -> lib_B.Top(rtl)\n   lib_B.Top(rtl)\n"
		for option, config, expected in (
			("",                          False, short),
			("   :add-library-names:\n",    False, long),
			("",                          True,  long),
			("   :no-add-library-names:\n", True,  short),
		):
			with self.subTest(option=option, config=config):
				text = self._text(f".. vhdl:hierarchy-graph::\n   :libraries: lib_B\n{option}", vhdl_add_library_names=config)

				self.assertEqual([], self._warningLines())
				self.assertEqual(expected, text)

	def test_Direction(self) -> None:
		with patch("VHDLDomain.Graph.Directive.LayeredLayout", wraps=LayeredLayout) as layout:
			self._text(".. vhdl:hierarchy-graph::\n\n.. vhdl:hierarchy-graph::\n   :direction: left-to-right\n")

		self.assertEqual([], self._warningLines())
		self.assertEqual(
			[LayoutDirection.TopToBottom, LayoutDirection.LeftToRight],
			[call.kwargs["direction"] for call in layout.call_args_list]
		)


class Dependencies(GraphProject):
	def test_DesignUnits(self) -> None:
		"""Without options, the design units are drawn: no libraries, no source files, nothing of ``std`` or ``ieee``."""
		text = self._text(".. vhdl:dependency-graph::\n")

		self.assertEqual([], self._warningLines())
		self.assertEqual(
			"   lib_A.Types\n"
			"   lib_A.Types(body)\n"
			"     -> lib_A.Types\n"
			"   lib_A.Leaf\n"
			"     -> lib_A.Types\n"
			"   lib_A.Leaf(rtl)\n"
			"     -> lib_A.Leaf\n"
			"   lib_B.Types\n"
			"   lib_B.Top\n"
			"   lib_B.Top(rtl)\n"
			"     -> lib_B.Top\n"
			"     -> lib_A.Leaf\n",
			text
		)

	def test_Kinds(self) -> None:
		text = self._text(".. vhdl:dependency-graph:: lib_B.Top\n   :kinds: library, entity\n")

		self.assertEqual([], self._warningLines())
		self.assertEqual("   lib_A\n   lib_B\n   lib_B.Top\n     -> lib_B\n     -> lib_A\n", text)

	def test_Predefined(self) -> None:
		text = self._text(".. vhdl:dependency-graph:: lib_B.Top\n   :kinds: library entity package\n   :predefined:\n")

		self.assertEqual([], self._warningLines())
		self.assertEqual(
			"   Std\n   Std.Standard\n     -> Std\n   lib_A\n   lib_B\n   lib_B.Top\n     -> Std\n     -> lib_B\n"
			"     -> lib_A\n     -> Std.Standard\n",
			text
		)

	def test_Kinds_Unknown(self) -> None:
		self._text(".. vhdl:dependency-graph::\n   :kinds: entity, unit\n")

		self.assertEqual(
			[
				'/src/page.rst:6: ERROR: Error in "vhdl:dependency-graph" directive:',
				'invalid option value: (option: "kinds"; value: \'entity, unit\')',
				"'unit' is not a vertex kind..",
			],
			self._warningLines()[:3]
		)


class Components(GraphProject):
	"""Design ``Demo`` of :func:`tests.unit.Graph.demoComponents`."""

	_CONF: ClassVar[str] = CONF.replace("import demo", "import demoComponents as demo")  #: The project's :file:`conf.py`.

	def test_Default(self) -> None:
		"""Components are drawn by default: they connect an architecture with the entities it instantiates."""
		text = self._text(".. vhdl:dependency-graph:: lib_A.Top(rtl)\n   :libraries: lib_A\n")

		self.assertEqual([], self._warningLines())
		for line in (
			"     -> lib_A.Components.Leaf\n",
			"   lib_A.Components.Leaf\n     -> lib_A.Components\n     -> lib_A.Leaf\n",
			"   lib_A.Top(rtl).Local\n     -> lib_A.Top(rtl)\n     -> lib_A.Local\n",
		):
			with self.subTest(line=line):
				self.assertIn(line, text)

	def test_Start(self) -> None:
		"""A component is named as ``[library.]package.component``."""
		for name in ("lib_A.Components.Leaf", "Components.Leaf"):
			with self.subTest(name=name):
				text = self._text(
					f".. vhdl:current-library:: lib_A\n\n.. vhdl:dependency-graph:: {name}\n   :kinds: component entity\n"
				)

				self.assertEqual([], self._warningLines())
				self.assertEqual("   lib_A.Leaf\n   lib_A.Components.Leaf\n     -> lib_A.Leaf\n", text)


class CompileOrder(GraphProject):
	def test_All(self) -> None:
		with patch("VHDLDomain.Graph.Directive.LayeredLayout", wraps=LayeredLayout) as layout:
			text = self._text(".. vhdl:compile-order-graph::\n")

		self.assertEqual([], self._warningLines())
		self.assertEqual(
			"   pkg.vhdl\n   leaf.vhdl\n     -> pkg.vhdl\n   top.vhdl\n     -> leaf.vhdl\n   pkg.vhdl\n", text
		)
		self.assertIs(LayoutDirection.BottomToTop, layout.call_args.kwargs["direction"])

	def test_Start(self) -> None:
		text = self._text(".. vhdl:compile-order-graph:: lib_B/pkg.vhdl\n")

		self.assertEqual([], self._warningLines())
		self.assertEqual("   pkg.vhdl\n", text)

	def test_Start_UsedBy(self) -> None:
		text = self._text(".. vhdl:compile-order-graph:: leaf.vhdl\n   :follow: used-by\n")

		self.assertEqual([], self._warningLines())
		self.assertEqual("   leaf.vhdl\n   top.vhdl\n     -> leaf.vhdl\n", text)

	def test_Start_Ambiguous(self) -> None:
		self._text(".. vhdl:compile-order-graph:: pkg.vhdl\n")

		self.assertEqual(
			[
				"/src/page.rst:6: WARNING: vhdl:compile-order-graph: 'pkg.vhdl' is ambiguous, candidates: pkg.vhdl, pkg.vhdl. "
				"[vhdl.graph]"
			],
			self._warningLines()
		)


class Errors(GraphProject):
	def test_NoDesign(self) -> None:
		self._build({"page": "Page\n####\n\n.. vhdl:hierarchy-graph::\n"})

		self.assertEqual(
			[
				"/src/page.rst:4: WARNING: vhdl:hierarchy-graph: No design: give option ':design:' or place a 'vhdl:design' "
				"before it. [vhdl.design]"
			],
			self._warningLines()
		)

	def test_Unknown(self) -> None:
		self._text(".. vhdl:hierarchy-graph:: lib_A.Types\n")

		self.assertEqual(
			["/src/page.rst:6: WARNING: vhdl:hierarchy-graph: 'lib_A.Types' is not in the hierarchy. [vhdl.graph]"],
			self._warningLines()
		)

	def test_LeftOut(self) -> None:
		"""A library is no design unit, which is drawn by default."""
		self._text(".. vhdl:dependency-graph:: lib_A\n")

		self.assertEqual(
			["/src/page.rst:6: WARNING: vhdl:dependency-graph: 'lib_A' is left out by the options. [vhdl.graph]"],
			self._warningLines()
		)

	def test_UnknownLibrary(self) -> None:
		self._text(".. vhdl:hierarchy-graph::\n   :libraries: lib_A, lib_X\n")

		self.assertEqual(
			["/src/page.rst:6: WARNING: vhdl:hierarchy-graph: Library 'lib_X' is not in the design. [vhdl.library]"],
			self._warningLines()
		)

	def test_NothingToDraw(self) -> None:
		self._text(".. vhdl:dependency-graph::\n   :libraries: lib_B\n   :kinds: configuration\n")

		self.assertEqual(
			["/src/page.rst:6: WARNING: vhdl:dependency-graph: Nothing to draw. [vhdl.graph]"],
			self._warningLines()
		)

	def test_DepthWithoutStart(self) -> None:
		text = self._text(".. vhdl:hierarchy-graph::\n   :depth: 1\n   :follow: both\n")

		self.assertEqual(
			[
				f"/src/page.rst:6: WARNING: vhdl:hierarchy-graph: Option ':{option}:' without a start vertex is ignored. "
				"[vhdl.graph]"
				for option in ("depth", "follow")
			],
			self._warningLines()
		)
		self.assertIn("   lib_B.Top(rtl)\n", text)

	def test_Direction_Unknown(self) -> None:
		self._text(".. vhdl:hierarchy-graph::\n   :direction: sideways\n")

		self.assertEqual(
			[
				'/src/page.rst:6: ERROR: Error in "vhdl:hierarchy-graph" directive:',
				'invalid option value: (option: "direction"; value: \'sideways\')',
				"'sideways' is not a layout direction..",
			],
			self._warningLines()[:3]
		)


class Visitors(GraphProject):
	def test_HTML(self) -> None:
		"""HTML writes the SVG image with its alternative text as title, and not the node's text."""
		self._build({"page": f"{HEAD}.. vhdl:hierarchy-graph:: lib_B.Top\n"})

		self.assertEqual([], self._warningLines())
		html = self._html("page")
		self.assertIn('<div class="vhdl vhdl-graph" style="overflow-x: auto;">\n<svg xmlns=', html)
		self.assertIn("<title>Hierarchy of design Demo, from lib_B.Top</title>", html)
		self.assertIn(">lib_A.Leaf(rtl)</text>", html)
		self.assertIn('stroke="currentColor"', html)
		self.assertNotIn("-&gt; lib_B.Top(rtl)", html)

	def test_HTML_Alt(self) -> None:
		self._build({"page": f"{HEAD}.. vhdl:hierarchy-graph::\n   :alt: The hierarchy.\n"})

		self.assertIn("<title>The hierarchy.</title>", self._html("page"))

	def test_HTML_Caption(self) -> None:
		self._build({
			"page": f"{HEAD}.. vhdl:hierarchy-graph::\n   :caption: The *hierarchy*.\n   :name: fig-hierarchy\n\n"
			"See :ref:`fig-hierarchy`.\n"
		})

		self.assertEqual([], self._warningLines())
		html = self._html("page")
		self.assertIsNotNone(
			search(r'<figure class="align-default" id="fig-hierarchy">\s*<div class="vhdl vhdl-graph"', html)
		)
		self.assertIn("The <em>hierarchy</em>.", html)
		self.assertIn('href="#fig-hierarchy"', html)

	def test_HTML_Name(self) -> None:
		self._build({"page": f"{HEAD}.. vhdl:hierarchy-graph::\n   :name: hierarchy\n"})

		self.assertIn('<div class="vhdl vhdl-graph" id="hierarchy" style="overflow-x: auto;">', self._html("page"))

	@skipUnless(matplotlibIsInstalled, "matplotlib isn't installed.")
	def test_HTML_PNG(self) -> None:
		self._build({"page": f"{HEAD}.. vhdl:hierarchy-graph::\n   :format: png\n"})

		self.assertEqual([], self._warningLines())
		html = self._html("page")
		self.assertIsNotNone(
			match := search(
				r'<img src="_images/(vhdl-graph-[0-9a-f]{40}\.png)" alt="Hierarchy of design Demo" '
				r'style="width: [0-9.]+pt;" />',
				html
			)
		)
		self.assertNotIn("<svg", html)
		png = (self._path / "build" / "html" / "_images" / match[1]).read_bytes()
		self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))

	def test_PNG_MissingDependency(self) -> None:
		"""Without matplotlib, the picture is drawn as vector picture."""
		with patch.dict("sys.modules", {"matplotlib": None}):
			self._build({"page": f"{HEAD}.. vhdl:hierarchy-graph::\n   :format: png\n"})

		self.assertEqual(
			[
				"/src/page.rst:6: WARNING: vhdl:hierarchy-graph: Drawn as vector picture, as matplotlib isn't installed: "
				"install the extra 'VHDLDomain[diagram]'. [vhdl.graph]"
			],
			self._warningLines()
		)
		self.assertIn("<svg", self._html("page"))

	def test_LaTeX(self) -> None:
		"""LaTeX writes the TikZ picture, scaled down to the line width."""
		self._build({"page": f"{HEAD}.. vhdl:hierarchy-graph::\n"}, builder="latex")

		self.assertEqual([], self._warningLines())
		tex = self._tex()
		self.assertIn(
			"\\resizebox{\\ifdim\\width>\\linewidth\\linewidth\\else\\width\\fi}{!}{%\n\\begin{tikzpicture}[x=1pt, y=1pt]",
			tex
		)
		self.assertIn("lib\\_A.Leaf(rtl)", tex)
		self.assertNotIn("-> lib_B.Top(rtl)", tex)

	@skipUnless(matplotlibIsInstalled, "matplotlib isn't installed.")
	def test_LaTeX_PNG(self) -> None:
		self._build({"page": f"{HEAD}.. vhdl:hierarchy-graph::\n   :format: png\n"}, builder="latex")

		self.assertEqual([], self._warningLines())
		tex = self._tex()
		self.assertIsNotNone(match := search(r"\\sphinxincludegraphics\{(vhdl-graph-[0-9a-f]{40}\.png)\}", tex))
		self.assertTrue((self._path / "build" / "latex" / match[1]).exists())
		self.assertNotIn("tikzpicture", tex)

	def test_Parallel(self) -> None:
		"""The node's pictures travel between parallel readers and writers."""
		pages = {
			f"page{index}": f"Page {index}\n######\n\n.. vhdl:hierarchy-graph:: lib_B.Top\n   :design: Demo\n"
			for index in range(8)
		}
		self._build(pages, parallel=2)

		self.assertEqual([], self._warningLines())
		for index in range(8):
			with self.subTest(page=index):
				self.assertIn(">lib_A.Leaf(rtl)</text>", self._html(f"page{index}"))


class Formats(GraphProject):
	def test_Vector(self) -> None:
		"""``auto``, ``vector`` and ``svg`` are inline SVG in HTML."""
		for imageFormat in ("auto", "vector", "svg"):
			with self.subTest(format=imageFormat):
				self._build({"page": f"{HEAD}.. vhdl:hierarchy-graph::\n   :format: {imageFormat}\n"})

				self.assertEqual([], self._warningLines())
				self.assertIn("<svg", self._html("page"))

	@skipUnless(matplotlibIsInstalled, "matplotlib isn't installed.")
	def test_Raster(self) -> None:
		self._build({"page": f"{HEAD}.. vhdl:hierarchy-graph::\n   :format: raster\n"})

		self.assertEqual([], self._warningLines())
		self.assertIn('<img src="_images/vhdl-graph-', self._html("page"))

	def test_LaTeX_SVG(self) -> None:
		"""LaTeX can't draw SVG: the picture is warned about, and drawn as TikZ picture."""
		self._build({"page": f"{HEAD}.. vhdl:hierarchy-graph::\n   :format: svg\n"}, builder="latex")

		self.assertEqual(
			[
				"/src/page.rst:6: WARNING: LaTeX can't draw a graph as SVG: drawn as TikZ picture. Use format 'auto' or "
				"'vector'. [vhdl.graph]"
			],
			self._warningLines()
		)
		self.assertIn("\\begin{tikzpicture}", self._tex())


class Legend(GraphProject):
	def test_Legend(self) -> None:
		self._build({"page": f"{HEAD}.. vhdl:hierarchy-graph::\n   :legend: top-right\n"})

		self.assertEqual([], self._warningLines())
		html = self._html("page")
		self.assertIn(">Entity</text>", html)
		self.assertIn(">Architecture</text>", html)

	def test_Default(self) -> None:
		self._build({"page": f"{HEAD}.. vhdl:hierarchy-graph::\n"})

		self.assertNotIn(">Entity</text>", self._html("page"))


class LandscapePage(GraphProject):
	"""Design ``Demo`` with the extension ``pyTooling.Sphinx``, whose container LaTeX puts on a landscape page."""

	#: The project's :file:`conf.py`.
	_CONF: ClassVar[str] = CONF.replace('["VHDLDomain"]', '["VHDLDomain", "pyTooling.Sphinx"]')

	def _isLandscape(self, options: str = "", textWidth: float = 450.0) -> bool:
		"""
		Build the hierarchy graph from left to right, and return whether LaTeX puts it on a landscape page.

		:param options:   Optional, further options of the directive. Default: ``""``, none.
		:param textWidth: Optional, width of a line in points. Default: ``450.0``.
		:returns:         ``True``, if the picture is on a landscape page.
		"""
		with patch("VHDLDomain.Graph.Directive.GraphDirective._TEXT_WIDTH", textWidth):
			self._build(
				{"page": f"{HEAD}.. vhdl:hierarchy-graph::\n   :direction: left-to-right\n{options}"}, builder="latex"
			)

		self.assertEqual([], self._warningLines())
		return "\\begin{landscape}" in self._tex()

	def test_Automatic(self) -> None:
		"""A picture gets a landscape page, if it had to be scaled below 60 % to fit a line."""
		self.assertFalse(self._isLandscape())
		self.assertTrue(self._isLandscape(textWidth=100.0))

	def test_Options(self) -> None:
		"""The options override the automatism; ``:landscape:`` wins."""
		self.assertTrue(self._isLandscape("   :landscape:\n"))
		self.assertFalse(self._isLandscape("   :no-landscape:\n", textWidth=100.0))
		self.assertTrue(self._isLandscape("   :no-landscape:\n   :landscape:\n"))

	def test_Caption(self) -> None:
		"""The figure is on the landscape page."""
		self.assertTrue(self._isLandscape("   :landscape:\n   :caption: The hierarchy.\n"))

		tex = self._tex()
		self.assertLess(tex.index("\\begin{landscape}"), tex.index("\\begin{figure}"))
		self.assertLess(tex.index("\\end{figure}"), tex.index("\\end{landscape}"))


class WithoutLandscape(GraphProject):
	"""Design ``Demo`` without the extension ``pyTooling.Sphinx``."""

	def test_Option(self) -> None:
		self._build({"page": f"{HEAD}.. vhdl:hierarchy-graph::\n   :landscape:\n"}, builder="latex")

		self.assertEqual(
			[
				"/src/page.rst:6: WARNING: vhdl:hierarchy-graph: Option ':landscape:' is ignored: extension 'pyTooling.Sphinx' "
				"isn't loaded. [vhdl.graph]"
			],
			self._warningLines()
		)
		self.assertNotIn("\\begin{landscape}", self._tex())


class WriteImage(Project):
	def test_Written(self) -> None:
		node = GraphNode("", "", png=b"\x89PNG")

		name = node.WriteImage(self._path / "images")

		self.assertEqual("vhdl-graph-", name[:11])
		self.assertEqual(b"\x89PNG", (self._path / "images" / name).read_bytes())

	def test_Unchanged(self) -> None:
		"""A file named by the same content isn't written again."""
		node = GraphNode("", "", png=b"\x89PNG")
		name = node.WriteImage(self._path)
		(self._path / name).write_bytes(b"marker")

		self.assertEqual(name, node.WriteImage(self._path))
		self.assertEqual(b"marker", (self._path / name).read_bytes())
