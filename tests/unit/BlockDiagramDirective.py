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
"""
Unit tests for the directive ``vhdl:blockdiagram``.

Most tests build the text output, which lists the blocks with their pins.
"""
from importlib.util                    import find_spec
from pathlib                           import Path
from textwrap                          import dedent
from typing                            import ClassVar
from unittest                          import skipUnless
from unittest.mock                     import patch

from pyTooling.Graph.Layout            import LayoutDirection
from pyTooling.Testing                 import Testcase

from pyVHDLModel                       import Design, Document
from pyVHDLModel.Association           import PortAssociationItem
from pyVHDLModel.Concurrent            import ConcurrentBlockStatement, EntityInstantiation
from pyVHDLModel.DesignUnit            import Architecture, Entity
from pyVHDLModel.Expression            import InverseExpression
from pyVHDLModel.Name                  import SelectedName, SimpleName
from pyVHDLModel.Object                import Signal
from pyVHDLModel.Symbol                import EntityInstantiationSymbol, EntitySymbol

from VHDLDomain.BlockDiagram.Directive import BlockDiagramDirective
from VHDLDomain.BlockDiagram.Drawing   import BlockDiagramCanvasBuilder, BlockDiagramLayout
from VHDLDomain.Options                import parseBoolean

from tests.unit.BlockDiagramSignals    import assign, element, instance, read, subtype, top
from tests.unit.GraphDirective         import HEAD, GraphProject


if __name__ == "__main__":  # pragma: no cover
	print("ERROR: you called a testcase declaration file as an executable module.")
	print("Use: 'python -m unitest <testcase module>'")
	exit(1)


def demo() -> Design:
	"""
	Build design ``Demo``: architecture ``Top(rtl)`` with an instance, an assignment and a block statement, and
	architecture ``Outer(rtl)`` instantiating ``Top`` twice.

	:returns: The design.
	"""
	library =  top(
		instance("u1", ("Clock", read("Clock")), ("Data", read(element("v", 0))), ("Value", read("w"))),
		assign("LED", InverseExpression(read("a"))),
		ConcurrentBlockStatement("b1", statements=[assign("a", "Clock")])
	).Parent
	design =   library.Parent
	document = Document(Path("outer.vhdl"))
	document._AddDesignUnit(Entity("Outer"))
	document._AddDesignUnit(Architecture(
		"rtl", EntitySymbol(SimpleName("Outer")), declaredItems=[Signal(("x", ), subtype())],
		statements=[
			EntityInstantiation(
				label, EntityInstantiationSymbol(SelectedName("Top", SimpleName("work"))),
				portAssociationItems=[PortAssociationItem(SimpleName("LED"), read("x"))]
			) for label in ("t1", "t2")
		]
	))
	design.AddDocument(document, library)
	design.Analyze()

	return design


def twoArchitectures() -> Design:
	"""
	Build design ``Demo``, whose entity ``Top`` has the architectures ``rtl`` and ``sim``.

	:returns: The design.
	"""
	design = demo()
	design.Libraries["lib"].Entities["top"].Architectures["sim"] = Architecture("sim", EntitySymbol(SimpleName("Top")))

	return design


#: A :file:`conf.py` adding design ``Demo`` of :func:`demo`.
CONF = dedent("""\
	from tests.unit.BlockDiagramDirective import demo

	extensions = ["VHDLDomain"]


	def addDesigns(app):
		app.env.get_domain("vhdl").AddDesign("Demo", demo())


	def setup(app):
		app.connect("builder-inited", addDesigns)
""")

#: The warning about the block statement of design ``Demo``.
WARNING = (
	"/src/page.rst:6: WARNING: vhdl:blockdiagram: Block statement 'b1' of architecture 'Top(rtl)' isn't supported yet: "
	"it's not drawn. [vhdl.blockdiagram]"
)

#: Whether matplotlib is installed, which draws a PNG image.
matplotlibIsInstalled = find_spec("matplotlib") is not None


class Boolean(Testcase):
	"""The value of an option written as ``yes`` or ``no``."""

	def test_Values(self) -> None:
		for argument, expected in (("yes", True), ("true", True), (" Yes ", True), ("no", False), ("false", False)):
			with self.subTest(argument=argument):
				self.assertIs(expected, parseBoolean(argument))

	def test_Errors(self) -> None:
		for argument, value in ((None, ""), ("1", "1"), ("on", "on")):
			with self.subTest(argument=argument), self.assertRaises(ValueError) as context:
				parseBoolean(argument)

			self.assertEqual(f"'{value}' is not a boolean value (yes/true, no/false).", str(context.exception))


class BlockDiagramProject(GraphProject):
	"""A project with design ``Demo`` of :func:`demo`."""

	_CONF: ClassVar[str] = CONF  #: The project's :file:`conf.py`.


class Text(BlockDiagramProject):
	def test_Diagram(self) -> None:
		text = self._text(".. vhdl:blockdiagram:: lib.Top(rtl)\n")

		self.assertEqual([WARNING], self._warningLines())
		self.assertEqual(
			"   Top(rtl)\n"
			"     left  Clock\n"
			"     left  Button\n"
			"     right LED\n"
			"     right Pad\n"
			"   u1 : Leaf\n"
			"     left  Clock <- Clock\n"
			"     left  Data <- v(0)\n"
			"     right Value -> w\n"
			"     right Pad\n"
			"   <=\n"
			"     right LED -> LED\n"
			"     left  a <- a\n",
			text
		)

	def test_Processes(self) -> None:
		text = self._text(".. vhdl:blockdiagram:: lib.Top\n   :processes: no\n")

		self.assertIn("u1 : Leaf", text)
		self.assertNotIn("<=", text)

	def test_Depth(self) -> None:
		"""The blocks in an instance follow it, indented; a warning about an architecture is written once."""
		text = self._text(".. vhdl:blockdiagram:: lib.Outer\n   :depth: 1\n")

		self.assertEqual([WARNING], self._warningLines())
		self.assertEqual(
			"   Outer(rtl)\n"
			"   t1 : Top(rtl)\n"
			"     left  Clock\n"
			"     left  Button\n"
			"     right LED -> x\n"
			"     right Pad\n"
			"     u1 : Leaf\n"
			"       left  Clock <- Clock\n"
			"       left  Data <- v(0)\n"
			"       right Value -> w\n"
			"       right Pad\n"
			"     <=\n"
			"       right LED -> LED\n"
			"       left  a <- a\n",
			text.partition("   t2 : ")[0]
		)

	def test_CurrentLibrary(self) -> None:
		"""The entity is looked up in the current library; names are case-insensitive, spaces are ignored."""
		for name in ("top", "TOP (RTL)", "LIB.top( rtl )"):
			with self.subTest(name=name):
				text = self._text(f".. vhdl:current-library:: lib\n\n.. vhdl:blockdiagram:: {name}\n")

				self.assertTrue(text.startswith("   Top(rtl)\n"))


class Errors(BlockDiagramProject):
	def test_Names(self) -> None:
		for name, message, subtype in (
			("Top",          "No library: name it as '<library>.Top' or place a 'vhdl:library' before it.", "library"),
			("lib.Nothing",  "Entity 'lib.Nothing' is not in design 'Demo'.",                               "blockdiagram"),
			("work.Top",     "Entity 'work.Top' is not in design 'Demo'.",                                  "blockdiagram"),
			("lib.Top(sim)", "Entity 'Top' has no architecture 'sim', architectures: rtl.",                 "blockdiagram"),
			("lib.Leaf",     "'lib.Leaf' names no architecture: entity 'Leaf' has 0.",                      "blockdiagram"),
		):
			with self.subTest(name=name):
				text = self._text(f".. vhdl:blockdiagram:: {name}\n")

				self.assertEqual(
					[f"/src/page.rst:6: WARNING: vhdl:blockdiagram: {message} [vhdl.{subtype}]"], self._warningLines()
				)
				self.assertEqual("", text.removeprefix("Page\n****\n"))

	def test_SeveralArchitectures(self) -> None:
		with patch.object(BlockDiagramDirective, "_CurrentDesign", return_value=("Demo", twoArchitectures())):
			self._text(".. vhdl:blockdiagram:: lib.Top\n")

		self.assertEqual(
			[
				"/src/page.rst:6: WARNING: vhdl:blockdiagram: 'lib.Top' names no architecture: entity 'Top' has 2 (rtl, sim). "
				"[vhdl.blockdiagram]"
			],
			self._warningLines()
		)


class Pictures(BlockDiagramProject):
	def test_HTML(self) -> None:
		self._build({"page": f"{HEAD}.. vhdl:blockdiagram:: lib.Top\n"})

		self.assertEqual([WARNING], self._warningLines())
		html = self._html("page")
		self.assertIn('class="vhdl vhdl-blockdiagram', html)
		self.assertIn("<title>Block diagram of lib.Top(rtl)</title>", html)
		self.assertIn(">u1 : Leaf</text>", html)

	def test_Caption(self) -> None:
		self._build({"page": (
			f"{HEAD}.. vhdl:blockdiagram:: lib.Top\n   :caption: The *top*-level.\n   :alt: Blocks\n   :name: top-level\n\n"
			f"See :ref:`top-level`.\n"
		)})

		html = self._html("page")
		self.assertIn("The <em>top</em>-level.", html)
		self.assertIn("<title>Blocks</title>", html)
		self.assertIn('href="#top-level"', html)

	def test_Options(self) -> None:
		"""Direction and symbols are handed over to the layout and the drawing."""
		module = "VHDLDomain.BlockDiagram.Directive"
		with (
			patch(f"{module}.BlockDiagramLayout", wraps=BlockDiagramLayout) as layout,
			patch(f"{module}.BlockDiagramCanvasBuilder", wraps=BlockDiagramCanvasBuilder) as builder
		):
			self._build({"page": (
				f"{HEAD}.. vhdl:blockdiagram:: lib.Top\n\n"
				f".. vhdl:blockdiagram:: lib.Top\n   :direction: right-to-left\n   :symbols: no\n"
			)})

		directions = [LayoutDirection.LeftToRight, LayoutDirection.RightToLeft]
		self.assertEqual(directions, [call.args[0] for call in layout.call_args_list])
		self.assertEqual([True, False], [call.args[0] for call in builder.call_args_list])

	def test_Legend(self) -> None:
		self._build({"page": f"{HEAD}.. vhdl:blockdiagram:: lib.Top\n   :legend: bottom\n"})

		self.assertIn(">Signal assignment</text>", self._html("page"))

	def test_LaTeX(self) -> None:
		self._build({"page": f"{HEAD}.. vhdl:blockdiagram:: lib.Top\n"}, builder="latex")

		self.assertEqual([WARNING], self._warningLines())
		tex = self._tex()
		self.assertIn("\\begin{tikzpicture}", tex)
		self.assertIn("u1 : Leaf", tex)

	@skipUnless(matplotlibIsInstalled, "matplotlib isn't installed.")
	def test_PNG(self) -> None:
		self._build({"page": f"{HEAD}.. vhdl:blockdiagram:: lib.Top\n   :format: png\n"})

		self.assertEqual([WARNING], self._warningLines())
		self.assertIn('<img src="_images/drawing-', self._html("page"))
