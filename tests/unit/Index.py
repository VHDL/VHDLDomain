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
# Copyright 2026-2026 Patrick Lehmann - Bötzingen, Germany                                                             #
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
"""Unit tests for the indices of the Sphinx domain ``vhdl``."""
from textwrap              import dedent

from sphinx.domains        import IndexEntry

from VHDLDomain.Index      import EntityIndex, PackageIndex, SubprogramIndex, TypeIndex

from tests.unit.DesignUnit import DesignUnitProject
from tests.unit.Domain     import Project


if __name__ == "__main__":  # pragma: no cover
	print("ERROR: you called a testcase declaration file as an executable module.")
	print("Use: 'python -m unitest <testcase module>'")
	exit(1)


class Indices(DesignUnitProject):
	def test_Pages(self) -> None:
		body = ".. vhdl:entity:: Counter\n\n.. vhdl:package:: Utilities\n\n:ref:`vhdl-entities` :ref:`vhdl-subprograms`\n"
		self._page(body)

		self.assertEqual([], self._warningLines())
		for name, text in (
			("vhdl-entities",    "Counter"),
			("vhdl-packages",    "Utilities"),
			("vhdl-subprograms", "to_index(unsigned, positive, positive)"),
			("vhdl-types",       "T_SMALL"),
		):
			with self.subTest(index=name):
				self.assertIn(text, self._html(name))

		html = self._html("page")
		self.assertIn('href="vhdl-entities.html"', html)
		self.assertIn('href="vhdl-subprograms.html"', html)

	def test_TableOfContents(self) -> None:
		"""An index page is a generated document, which a table of contents lists, as ``genindex``."""
		index = "Index\n#####\n\n.. toctree::\n\n   Entities <vhdl-entities>\n   vhdl-types\n"
		self._page(".. vhdl:entity:: Counter\n", {"index": index})

		self.assertEqual([], self._warningLines())
		html = self._html("index")
		self.assertIn('<a class="reference internal" href="vhdl-entities.html">Entities</a>', html)
		self.assertIn('<a class="reference internal" href="vhdl-types.html">Type Index</a>', html)

	def test_NoEntries(self) -> None:
		"""An index without entries has a page, as a table of contents or a reference may name it."""
		index = "Index\n#####\n\n:ref:`vhdl-views`\n\n.. toctree::\n\n   vhdl-packages\n"
		self._page(".. vhdl:entity:: Counter\n", {"index": index})

		self.assertEqual([], self._warningLines())
		self.assertIn("<p>The documentation describes no packages.</p>", self._html("vhdl-packages"))
		self.assertIn("<p>The documentation describes no mode views.</p>", self._html("vhdl-views"))
		self.assertNotIn("The documentation describes no", self._html("vhdl-entities"))
		self.assertNotIn('title="Package Index"', self._html("page"))

	def test_NoEntries_Configuration(self) -> None:
		"""``html_domain_indices`` selects the indices, with and without entries."""
		self._page(".. vhdl:entity:: Counter\n", html_domain_indices=["vhdl-views"])

		self.assertIn("<p>The documentation describes no mode views.</p>", self._html("vhdl-views"))
		with self.assertRaises(FileNotFoundError):
			self._html("vhdl-packages")

	def test_Entries(self) -> None:
		domain = self._page(".. vhdl:entity:: Counter\n\n.. vhdl:package:: Utilities\n")

		content, collapse = SubprogramIndex(domain).generate()

		self.assertFalse(collapse)
		extra = "function in lib_A.Utilities"
		anchor = "vhdl-function-demo.lib_a.utilities"
		self.assertEqual(
			[
				("C", [
					IndexEntry("clip(natural)", 0, "page", f"{anchor}.clip-natural", extra, "", ""),
				]),
				("I", [
					IndexEntry(
						"Increment(positive)", 0, "page", "vhdl-procedure-demo.lib_a.utilities.t_counter.increment-positive",
						"procedure in lib_A.Utilities.T_COUNTER", "", ""
					),
				]),
				("M", [
					IndexEntry("maximum(T_VALUE, T_VALUE)", 0, "page", f"{anchor}.maximum-t_value-t_value", extra, "", ""),
				]),
				("R", [
					IndexEntry("random()", 0, "page", f"{anchor}.random", extra, "", ""),
					IndexEntry(
						"reset(natural)", 0, "page", "vhdl-procedure-demo.lib_a.utilities.reset-natural",
						"procedure in lib_A.Utilities", "", ""
					),
				]),
				("S", [
					IndexEntry(
						"swap(T_VALUE, T_VALUE)", 0, "page", "vhdl-procedure-demo.lib_a.utilities.swap-t_value-t_value",
						"procedure in lib_A.Utilities", "", ""
					),
				]),
				("T", [
					IndexEntry("to_index(natural)", 0, "page", f"{anchor}.to_index-natural", extra, "", ""),
					IndexEntry(
						"to_index(unsigned, positive, positive)", 0, "page", f"{anchor}.to_index-unsigned-positive-positive",
						extra, "", ""
					),
				]),
				("V", [
					IndexEntry(
						"Value()", 0, "page", f"{anchor}.t_counter.value", "function in lib_A.Utilities.T_COUNTER", "", ""
					),
				]),
			],
			content
		)

	def test_Types(self) -> None:
		domain = self._page(".. vhdl:package:: Utilities\n")

		content, _ = TypeIndex(domain).generate()

		self.assertEqual(
			[(
				"T",
				[
					"type in lib_A.Utilities", "type in lib_A.Utilities", "type in lib_A.Utilities", "subtype in lib_A.Utilities",
					"type in lib_A.Utilities"
				]
			)],
			[(letter, [entry.extra for entry in entries]) for letter, entries in content]
		)

	def test_DocNames(self) -> None:
		"""Only the objects of the given documents are listed."""
		domain = self._page(".. vhdl:entity:: Counter\n")

		self.assertEqual(1, len(EntityIndex(domain).generate(["page"])[0]))
		self.assertEqual([], EntityIndex(domain).generate(["other"])[0])
		self.assertEqual([], PackageIndex(domain).generate()[0])


class SeveralDesigns(Project):
	"""With several designs described, an entry's extra information starts with the design."""

	def test_Design(self) -> None:
		page = dedent("""\
			Page
			####

			.. vhdl:entity:: lib_A.Counter
			   :design: Demo

			.. vhdl:entity:: lib_A.Counter
			   :design: Other
			""")
		app = self._build({"page": page})

		self.assertEqual([], self._warningLines())
		content, _ = EntityIndex(app.env.get_domain("vhdl")).generate()
		self.assertEqual(
			[("C", ["entity in Demo.lib_A", "entity in Other.lib_A"])],
			[(letter, [entry.extra for entry in entries]) for letter, entries in content]
		)
