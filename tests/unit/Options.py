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
"""Unit tests for the options handed over to the directives of design units."""
from typing                import ClassVar

from pyTooling.Testing     import Testcase

from VHDLDomain.DesignUnit import ArchitectureListing, SymbolDisplay
from VHDLDomain.Options    import convertOptions, optionsOf, parseOptions

from tests.unit.DesignUnit import CONF, DesignUnitProject


if __name__ == "__main__":  # pragma: no cover
	print("ERROR: you called a testcase declaration file as an executable module.")
	print("Use: 'python -m unitest <testcase module>'")
	exit(1)


class Parse(Testcase):
	def test_OptionsOf(self) -> None:
		"""Every option of a directive can be handed over, except the design."""
		self.assertIn("symbol", optionsOf("entity"))
		self.assertIn("undoc-members", optionsOf("package"))
		self.assertNotIn("design", optionsOf("entity"))

	def test_Options(self) -> None:
		self.assertEqual({}, parseOptions("entity", None))
		self.assertEqual(
			{"symbol": SymbolDisplay.Show, "architectures": ArchitectureListing.Multiple},
			parseOptions("entity", ":symbol:\n:architectures: multiple")
		)

	def test_Continuation(self) -> None:
		"""An option's value may start on the next line."""
		self.assertEqual({"symbol": SymbolDisplay.Hide}, parseOptions("entity", ":symbol:\n   hide"))

	def test_Nested(self) -> None:
		self.assertEqual(
			{"entity": {"symbol": SymbolDisplay.Show}, "package": {}},
			parseOptions("library", ":entity:\n   :symbol: show\n:package:")
		)

	def test_Errors(self) -> None:
		options = "no-index, doc-syntax, architectures, architecture-descriptions, style, symbol"
		for text, message in (
			(":ports: x",               f"'vhdl:entity' has no option ':ports:', options: {options}."),
			(":design: Demo",           f"'vhdl:entity' has no option ':design:', options: {options}."),
			(":symbol: left",           "Option ':symbol:' of 'vhdl:entity': 'left' is not a valid SymbolDisplay."),
			("symbol",                  "'symbol' isn't an option of 'vhdl:entity', e.g. ':style: list'."),
			(":symbol:\nshow",          "'show' isn't an option of 'vhdl:entity', e.g. ':style: list'."),
			(":symbol:\n:symbol: hide", "Option ':symbol:' of 'vhdl:entity' is given twice."),
		):
			with self.subTest(text=text):
				with self.assertRaises(ValueError) as context:
					parseOptions("entity", text)

				self.assertEqual(message, str(context.exception))

	def test_Convert(self) -> None:
		self.assertEqual({"no-undoc-members": None}, convertOptions("package", {"no-undoc-members": None}))


class LibraryUnits(DesignUnitProject):
	"""``vhdl:library`` describes its design units with the options handed over."""

	def test_Units(self) -> None:
		"""The units of the named kinds are described; the other kinds are listed only."""
		domain = self._page(
			".. vhdl:library:: lib_A\n   :entity:\n      :symbol: show\n      :architectures: never\n   :configuration:\n"
		)

		html = self._html("page")
		self.assertIn("<p>A counter.</p>", html)
		self.assertIn('<div class="vhdl vhdl-symbol"', html)
		self.assertNotIn("Architectures", html)
		self.assertIn(("entity", "demo.lib_a.counter"), domain.Objects)
		self.assertIn(("entity", "demo.lib_a.adder"), domain.Objects)
		self.assertIn(("configuration", "demo.lib_a.cfg"), domain.Objects)
		self.assertNotIn(("package", "demo.lib_a.utilities"), domain.Objects)
		self.assertLess(html.index("vhdl-library-units"), html.index("<p>A counter.</p>"))

	def test_NoUnits(self) -> None:
		"""Without these options, the units are listed only."""
		domain = self._page(".. vhdl:library:: lib_A\n")

		self.assertEqual({("library", "demo.lib_a")}, set(domain.Objects))

	def test_NoIndex(self) -> None:
		"""Option ``:no-index:`` of the library is handed over."""
		domain = self._page(".. vhdl:library:: lib_A\n   :no-index:\n   :entity:\n")

		self.assertIn("<p>A counter.</p>", self._html("page"))
		self.assertEqual({}, domain.Objects)

	def test_InvalidOption(self) -> None:
		self._page(".. vhdl:library:: lib_A\n   :entity:\n      :symbol: left\n")

		self.assertIn(
			"Option ':symbol:' of 'vhdl:entity': 'left' is not a valid SymbolDisplay.", "\n".join(self._warningLines())
		)


class DesignLibraries(DesignUnitProject):
	"""``vhdl:design`` describes its libraries with the options handed over."""

	def test_Libraries(self) -> None:
		app = self._build({
			"page": "Page\n####\n\n.. vhdl:design:: Demo\n   :library:\n      :entity:\n         :architectures: never\n"
		})

		html = self._html("page")
		self.assertIn('<p class="rubric" id="vhdl-library-demo.lib_a">', html)
		self.assertIn("Library lib_A</p>", html)
		self.assertIn("vhdl-library-units", html)
		self.assertIn("<p>A counter.</p>", html)
		self.assertNotIn("Architectures", html)
		objects = app.env.get_domain("vhdl").Objects
		for key in (("design", "demo"), ("library", "demo.lib_a"), ("entity", "demo.lib_a.counter")):
			with self.subTest(key=key):
				self.assertIn(key, objects)

	def test_CurrentLibrary(self) -> None:
		"""No library is current after the libraries' descriptions."""
		self._build({"page": "Page\n####\n\n.. vhdl:design:: Demo\n   :library:\n\n.. vhdl:entity:: Counter\n"})

		self.assertEqual(
			[
				"/src/page.rst:7: WARNING: vhdl:entity: No library: name it as '<library>.Counter' or place a 'vhdl:library' "
				"before it. [vhdl.library]"
			],
			self._warningLines()
		)

	def test_WithoutOption(self) -> None:
		app = self._build({"page": "Page\n####\n\n.. vhdl:design:: Demo\n"})

		self.assertEqual({("design", "demo")}, set(app.env.get_domain("vhdl").Objects))


class GeneratedPages(DesignUnitProject):
	"""Design ``Demo`` with pages, whose directives get options."""

	_CONF: ClassVar[str] = CONF.replace(
		'AddDesign("Demo", demo())',
		'AddDesign("Demo", demo(), "designs/Demo", unitOptions={"entity": {"symbol": None, "architectures": "never"}})'
	)  #: The project's :file:`conf.py`.

	def test_UnitOptions(self) -> None:
		self._build({"index": "Index\n#####\n\n.. vhdl:design:: Demo\n"})

		html = self._html("designs/Demo/lib_A/Counter")
		self.assertIn('<div class="vhdl vhdl-symbol"', html)
		self.assertNotIn("Architectures", html)

	def test_SecondDescription(self) -> None:
		"""The units with a generated page are described a second time without target and index entry."""
		app = self._build({"index": "Index\n#####\n\n.. vhdl:design:: Demo\n   :library:\n      :entity:\n"})

		self.assertNotIn("Duplicate", "\n".join(self._warningLines()))
		html = self._html("index")
		self.assertIn("<p>A counter.</p>", html)
		self.assertNotIn('id="vhdl-entity-demo.lib_a.counter"', html)
		domain = app.env.get_domain("vhdl")
		self.assertEqual("designs/Demo/lib_A/Counter", domain.Objects[("entity", "demo.lib_a.counter")][0])
		self.assertEqual("designs/Demo/lib_A", domain.Objects[("library", "demo.lib_a")][0])
