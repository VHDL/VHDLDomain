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
# Copyright 2017-2026 Patrick Lehmann - Boetzingen, Germany                                                            #
# Copyright 2016-2017 Patrick Lehmann - Dresden, Germany                                                               #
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
The directives of the domain ``vhdl``: each describes an object of a design read into the domain.

``vhdl:design`` and ``vhdl:library`` also set the design and library the following directives and references of the
document are in, until the next one. ``vhdl:current-design`` and ``vhdl:current-library`` only set them.
"""
from __future__                  import annotations

from typing                      import TYPE_CHECKING, Any, ClassVar, Mapping, Optional as Nullable

from docutils                    import nodes
from docutils.nodes              import Node
from docutils.parsers.rst        import directives
from docutils.statemachine       import StringList
from sphinx                      import addnodes
from sphinx.util.docutils        import SphinxDirective, is_node_registered
from sphinx.util.logging         import getLogger
from sphinx.util.nodes           import make_id

from pyTooling.Decorators        import export
from pyTooling.Exceptions        import MissingDependencyError
from pyTooling.Sphinx.Node       import TaskListCheckbox

from pyVHDLModel                 import Design, Library
from pyVHDLModel.Formatting.VHDL import VHDLWriter
from pyVHDLModel.Predefined      import PredefinedLibrary

from VHDLDomain.Documentation    import DocumentationSyntax, MarkdownConverter
from VHDLDomain.Options          import optionsParser
from VHDLDomain.Pages            import DesignPages

if TYPE_CHECKING:  # pragma: no cover
	from VHDLDomain                import VHDLDomain


_logger = getLogger(__name__)


@export
class VHDLDirective(SphinxDirective):
	"""
	Base-class of the directives of domain ``vhdl``: access to the domain, the current design and library, and the
	registration of a described object.
	"""

	_WARNING_TYPE: ClassVar[str] = "vhdl"  #: Type of the warnings the directives emit, the domain's name.

	directiveName: ClassVar[str]  #: Name the directive is invoked by, used in every warning.

	_markdownConverters: ClassVar[dict[DocumentationSyntax, MarkdownConverter]] = {}  #: The converters, by syntax.

	def _Domain(self) -> VHDLDomain:
		"""
		Return the domain ``vhdl``.

		:returns: The domain.
		"""
		return self.env.get_domain("vhdl")  # type: ignore[return-value]

	def _CurrentDesign(self) -> tuple[Nullable[str], Nullable[Design]]:
		"""
		Return the design the directive is in: the one of option ``:design:``, else the current one.

		A missing design is warned about.

		:returns: The design's name and the design, or ``None`` and ``None`` if no design is current, or the name and
		          ``None`` if the design wasn't read.
		"""
		if (name := self.options.get("design", self.env.ref_context.get("vhdl:design", None))) is None:
			_logger.warning(
				f"{self.directiveName}: No design: give option ':design:' or place a 'vhdl:design' before it.",
				location=self.get_location(), type=self._WARNING_TYPE, subtype="design"
			)
			return None, None

		if (design := self._Domain().GetDesign(name)) is None:
			_logger.warning(
				f"{self.directiveName}: Design '{name}' was not read.",
				location=self.get_location(), type=self._WARNING_TYPE, subtype="design"
			)

		return name, design

	def _Describe(self, directiveName: str, name: str, designName: str, options: Mapping[str, Any]) -> list[Node]:
		"""
		Describe an object by the directive for its kind, and hand options over to it.

		The object is described without target and index entry, if this directive has option ``:no-index:``, or if the
		design has generated pages, because the object is described there.

		:param directiveName: The directive's name in the domain, as ``entity``.
		:param name:          The object's name, the directive's argument.
		:param designName:    The design the object is in.
		:param options:       The converted options of the directive.
		:returns:             The nodes the directive creates.
		"""
		directiveOptions = {**options, "design": designName}
		if "no-index" in self.options or DesignPages.HasPages(designName.lower()):
			directiveOptions["no-index"] = None

		directive = self._Domain().directives[directiveName](
			f"vhdl:{directiveName}", [name], directiveOptions, StringList(), self.lineno, self.content_offset,
			self.block_text, self.state, self.state_machine
		)

		return directive.run()  # type: ignore[no-any-return]

	def _NodeID(self, objectType: str, qualifiedName: str) -> str:
		"""
		Return the anchor of a described object, unique in the document.

		The anchor is built from the object type and the lower-case qualified name, e.g.
		``vhdl-entity-stopwatch.lib_stopwatch.counter``.

		:param objectType:    The object type, as ``entity``.
		:param qualifiedName: The object's qualified name, as ``StopWatch.lib_StopWatch.Counter``.
		:returns:             The anchor, from the lower-case qualified name.
		"""
		return make_id(self.env, self.state.document, f"vhdl-{objectType}", qualifiedName.lower())

	def _Target(self, objectType: str, qualifiedName: str, indexText: str) -> list[Node]:
		"""
		Create the target and the index entry of a described object, and register it in the domain.

		:param objectType:    The object type, as ``entity``.
		:param qualifiedName: The object's qualified name, as ``StopWatch.lib_StopWatch.Counter``.
		:param indexText:     The text of the object's entry in the general index.
		:returns:             The index node and the target node.
		"""
		nodeID = self._NodeID(objectType, qualifiedName)
		target = nodes.target("", "", ids=[nodeID])
		self.set_source_info(target)
		self.state.document.note_explicit_target(target)
		self._Domain().NoteObject(objectType, qualifiedName, nodeID, target)

		return [addnodes.index(entries=[("single", indexText, nodeID, "", None)]), target]

	def _Documentation(self, documentation: Nullable[str]) -> list[Node]:
		"""
		Parse an object's documentation comment, in the syntax of option ``:doc-syntax:``, default ``vhdl_doc_syntax``.

		The comment's text is the comment without its comment markers, see :meth:`_DocumentationText`. A comment in
		reStructuredText is parsed as a Python doc-string is, a comment in Markdown converted, see :meth:`_Markdown`.

		:param documentation: The documentation comment, as the frontend extracted it, or ``None``.
		:returns:             The parsed nodes, none for no or an empty comment.
		"""
		if (text := self._DocumentationText(documentation)) == "":
			return []
		elif (syntax := self.options.get("doc-syntax", self.config.vhdl_doc_syntax)) is DocumentationSyntax.ReST:
			return self.parse_text_to_nodes(text)

		return self._Markdown(text, syntax)

	def _Markdown(self, text: str, syntax: DocumentationSyntax) -> list[Node]:
		"""
		Convert the text of a documentation comment in Markdown, by a :class:`~VHDLDomain.Documentation.MarkdownConverter`.

		Without the extra ``markdown``, or without the extension ``pyTooling.Sphinx`` - whose nodes write a task list's
		checkboxes and a line break -, the text is written as paragraphs, and warned about once per build.

		:param text:   The comment's text, without the comment markers.
		:param syntax: The Markdown syntax.
		:returns:      The nodes.
		"""
		if not is_node_registered(TaskListCheckbox):
			problem = "Extension 'pyTooling.Sphinx' isn't loaded."
		elif (converter := self._markdownConverters.get(syntax, None)) is not None:
			return converter.Convert(text, self.state.document, self.get_location())
		else:
			try:
				self._markdownConverters[syntax] = MarkdownConverter(syntax)
			except MissingDependencyError as ex:
				problem = f"{ex} {' '.join(ex.__notes__)}"
			else:
				return self._markdownConverters[syntax].Convert(text, self.state.document, self.get_location())

		_logger.warning(
			f"{self.directiveName}: Documentation comments in '{syntax}' written as text: {problem}",
			location=self.get_location(), type=self._WARNING_TYPE, subtype="markdown", once=True
		)
		return [nodes.paragraph(block, block) for block in text.split("\n\n") if block.strip() != ""]

	@staticmethod
	def _DocumentationText(documentation: Nullable[str]) -> str:
		"""
		Return the text of an object's documentation comment.

		A line's leading comment marker ``--`` and the space following it are removed, so a comment block reads as text.

		:param documentation: The documentation comment, as the frontend extracted it, or ``None``.
		:returns:             The text, without leading and trailing white space; ``""`` for no or an empty comment.
		"""
		if documentation is None:
			return ""

		lines = []
		for line in documentation.splitlines():
			line = line.strip()
			if line.startswith("--"):
				line = line[3:] if line.startswith("-- ") else line[2:]

			lines.append(line)

		return "\n".join(lines).strip()

	def _Format(self, element: object) -> str:
		"""
		Write a model element - a symbol, an expression - as VHDL source text.

		An element the writer of pyVHDLModel can't write yet is written by its name, if it has one, and warned about.

		:param element: The model element.
		:returns:       The VHDL source text.
		"""
		try:
			return VHDLWriter().Format(element)  # type: ignore[arg-type]
		except NotImplementedError:
			text = VHDLWriter().Format(name) if (name := getattr(element, "Name", None)) is not None else "..."
			_logger.warning(
				f"{self.directiveName}: pyVHDLModel can't write a '{type(element).__name__}' yet, written as '{text}'.",
				location=self.get_location(), type=self._WARNING_TYPE, subtype="writer"
			)
			return text


@export
class DesignDirective(VHDLDirective):
	"""
	The directive ``vhdl:design``: a design's target and index entry, and the current design of the document.

	.. code-block:: rst

	   .. vhdl:design:: StopWatch

	The argument is the design's name, a key of ``vhdl_designs``. Every directive and reference following it in the
	document is in this design. The directive writes no visible output except its content; placed above a page's title,
	its target is the title, as a label is. With ``:no-index:``, it has no target and index entry. On the other pages of
	a design, ``vhdl:current-design`` makes it the current one, see :class:`CurrentDesignDirective`.

	With option ``:library:``, the design's libraries are described too, except the predefined ones, each by
	``vhdl:library`` with the options given as the option's value.

	A design with generated pages (key ``pages`` in ``vhdl_designs``) lists its library pages in a hidden table of
	contents, so they are below the directive's document in the navigation.
	"""

	directiveName: ClassVar[str] = "vhdl:design"  #: Name the directive is invoked by.

	has_content =        True                            #: The content describes the design.
	required_arguments = 1                               #: The design's name.
	option_spec =        {
		"no-index": directives.flag,
		"library":  optionsParser("library"),
	}  #: Describe the design without a target and index entry; describe its libraries, with the options of
	#: ``vhdl:library``.

	def run(self) -> list[Node]:
		"""
		Register the design, make it the current one, parse the content, and describe the libraries.

		:returns: An index node, the design's target, the content's nodes and the libraries' descriptions.
		"""
		name = self.arguments[0].strip()
		self.env.ref_context["vhdl:design"] = name
		self.env.ref_context.pop("vhdl:library", None)

		if (design := self._Domain().GetDesign(name)) is None:
			_logger.warning(
				f"{self.directiveName}: Design '{name}' was not read.",
				location=self.get_location(), type=self._WARNING_TYPE, subtype="design"
			)

		result = [] if "no-index" in self.options else self._Target("design", name, f"{name} (VHDL design)")
		result.extend(self.parse_content_to_nodes())
		if design is not None and (libraryOptions := self.options.get("library", None)) is not None:
			result.extend(self._Libraries(name, design, libraryOptions))

		if "no-index" not in self.options and DesignPages.HasPages(name.lower()):
			result.append(DesignPages.GetPages(name.lower()).TableOfContents(self.env.docname))

		return result

	def _Libraries(self, designName: str, design: Design, options: Mapping[str, Any]) -> list[Node]:
		"""
		Describe the design's libraries, except the predefined ones, each below a rubric with its name.

		No library is current afterwards.

		:param designName: The design's name.
		:param design:     The design.
		:param options:    The converted options of ``vhdl:library``.
		:returns:          The libraries' descriptions.
		"""
		result: list[Node] = []
		for library in design.Libraries.values():
			if isinstance(library, PredefinedLibrary):
				continue

			title =       f"Library {library.Identifier}"
			description = self._Describe("library", library.Identifier, designName, options)
			while len(description) > 0 and isinstance(description[0], (addnodes.index, nodes.target)):
				result.append(description.pop(0))

			result.append(nodes.rubric(title, title))
			result.extend(description)

		self.env.ref_context.pop("vhdl:library", None)

		return result


@export
class LibraryDirective(VHDLDirective):
	"""
	The directive ``vhdl:library``: a library's target, index entry and design units, and the current library of the
	document.

	.. code-block:: rst

	   .. vhdl:library:: lib_StopWatch
	      :design: StopWatch

	The argument is the library's name; without ``:design:``, the library is in the current design. Every directive and
	reference following it in the document is in this library. The directive writes the library's documentation, its
	content, and a table of the library's design units - each name referring to the unit's description, if there is
	one. With ``:no-index:``, the library is described without a target and index entry. To make a library the current one
	without describing it, use ``vhdl:current-library``, see :class:`CurrentLibraryDirective`.

	The options ``:context:``, ``:entity:``, ``:package:`` and ``:configuration:`` describe the library's design units of
	that kind below the table, each by the directive of that name, with the options given as the option's value, see
	:mod:`VHDLDomain.Options`:

	.. code-block:: rst

	   .. vhdl:library:: lib_Utilities
	      :entity:
	         :symbol: show
	         :architectures: multiple
	      :package:
	"""

	directiveName: ClassVar[str] = "vhdl:library"  #: Name the directive is invoked by.

	has_content =        True  #: The content describes the library.
	required_arguments = 1     #: The library's name.
	option_spec =        {
		"design":        directives.unchanged_required,
		"no-index":      directives.flag,
		"context":       optionsParser("context"),
		"entity":        optionsParser("entity"),
		"package":       optionsParser("package"),
		"configuration": optionsParser("configuration"),
	}  #: The design, if not the current one; ``:no-index:`` describes the library without a target and index entry; per
	#: kind of design unit, describe the units, with the options of the kind's directive.

	#: The kinds of design units the table lists, with the collection of :class:`~pyVHDLModel.Library` and the role. The
	#: lower-case kind names the directive and the option describing its units.
	_UNIT_KINDS: ClassVar[tuple[tuple[str, str, str], ...]] = (
		("Context",       "Contexts",       "ctx"),
		("Entity",        "Entities",       "ent"),
		("Package",       "Packages",       "pack"),
		("Configuration", "Configurations", "config"),
	)

	def run(self) -> list[Node]:
		"""
		Register the library, make it the current one, write its documentation, content and table of design units, and
		describe the design units.

		:returns: An index node, the library's target, and the library's description.
		"""
		name = self.arguments[0].strip()
		designName, design = self._CurrentDesign()
		if designName is None:
			return []

		self.env.ref_context["vhdl:design"] =  designName
		self.env.ref_context["vhdl:library"] = name

		if "no-index" in self.options:
			result = []
		else:
			result = self._Target("library", f"{designName}.{name}", f"{name} (VHDL library in {designName})")

		if design is None:
			return result

		if (library := design.Libraries.get(name.lower(), None)) is None:
			_logger.warning(
				f"{self.directiveName}: Library '{name}' is not in design '{designName}'.",
				location=self.get_location(), type=self._WARNING_TYPE, subtype="library"
			)
			return result

		if library.Documentation is not None:
			result.append(nodes.paragraph(library.Documentation, library.Documentation))

		result.extend(self.parse_content_to_nodes())
		if (table := self._DesignUnits(library)) is not None:
			result.append(table)

		for kindName, collectionName, _ in self._UNIT_KINDS:
			if (options := self.options.get(directiveName := kindName.lower(), None)) is None:
				continue

			for unit in getattr(library, collectionName).values():
				result.extend(self._Describe(directiveName, f"{library.Identifier}.{unit.Identifier}", designName, options))

		return result

	def _DesignUnits(self, library: Library) -> Nullable[nodes.table]:
		"""
		Create the table of a library's design units: kind and name, the name referring to the unit's description.

		:param library: The library.
		:returns:       The table, or ``None`` if the library has no design units.
		"""
		rows: list[nodes.row] = []
		for kindName, collectionName, roleName in self._UNIT_KINDS:
			for unit in getattr(library, collectionName).values():
				reference = addnodes.pending_xref(
					"", refdomain="vhdl", reftype=roleName, reftarget=f"{library.Identifier}.{unit.Identifier}",
					refexplicit=True, refwarn=False, refdoc=self.env.docname
				)
				reference["vhdl:design"] =  self.env.ref_context["vhdl:design"]
				reference["vhdl:library"] = library.Identifier
				reference += nodes.literal(unit.Identifier, unit.Identifier)

				rows.append(nodes.row(
					"",
					nodes.entry("", nodes.paragraph(kindName, kindName)),
					nodes.entry("", nodes.paragraph("", "", reference))
				))

		if len(rows) == 0:
			return None

		table = nodes.table("", classes=["vhdl", "vhdl-library-units"])
		table += (tableGroup := nodes.tgroup(cols=2))
		tableGroup += nodes.colspec(colwidth=20)
		tableGroup += nodes.colspec(colwidth=80)
		tableGroup += (tableHeader := nodes.thead())
		tableHeader += nodes.row(
			"",
			nodes.entry("", nodes.paragraph("Kind", "Kind")),
			nodes.entry("", nodes.paragraph("Design Unit", "Design Unit"))
		)
		tableGroup += (tableBody := nodes.tbody())
		tableBody.extend(rows)

		return table


@export
class CurrentDesignDirective(VHDLDirective):
	"""
	The directive ``vhdl:current-design``: the current design of the document, without describing it.

	.. code-block:: rst

	   .. vhdl:current-design:: StopWatch

	The argument is the design's name, a key of ``vhdl_designs``. Every directive and reference following it in the
	document is in this design; no library is current until the next ``vhdl:library`` or ``vhdl:current-library``. The
	directive writes nothing, as ``py:currentmodule`` of Sphinx' Python domain.
	"""

	directiveName: ClassVar[str] = "vhdl:current-design"  #: Name the directive is invoked by.

	has_content =        False  #: The directive has no content.
	required_arguments = 1      #: The design's name.

	def run(self) -> list[Node]:
		"""
		Make the design the current one.

		:returns: No nodes.
		"""
		name = self.arguments[0].strip()

		self.env.ref_context["vhdl:design"] = name
		self.env.ref_context.pop("vhdl:library", None)

		if self._Domain().GetDesign(name) is None:
			_logger.warning(
				f"{self.directiveName}: Design '{name}' was not read.",
				location=self.get_location(), type=self._WARNING_TYPE, subtype="design"
			)

		return []


@export
class CurrentLibraryDirective(VHDLDirective):
	"""
	The directive ``vhdl:current-library``: the current library of the document, without describing it.

	.. code-block:: rst

	   .. vhdl:current-library:: lib_StopWatch
	      :design: StopWatch

	The argument is the library's name; without ``:design:``, the library is in the current design. Every directive and
	reference following it in the document is in this library. The directive writes nothing, as ``py:currentmodule`` of
	Sphinx' Python domain.
	"""

	directiveName: ClassVar[str] = "vhdl:current-library"  #: Name the directive is invoked by.

	has_content =        False                                      #: The directive has no content.
	required_arguments = 1                                          #: The library's name.
	option_spec =        {"design": directives.unchanged_required}  #: The design, if not the current one.

	def run(self) -> list[Node]:
		"""
		Make the library, and the design it is in, the current ones.

		:returns: No nodes.
		"""
		name = self.arguments[0].strip()
		designName, design = self._CurrentDesign()
		if designName is None:
			return []

		self.env.ref_context["vhdl:design"] =  designName
		self.env.ref_context["vhdl:library"] = name

		if design is not None and name.lower() not in design.Libraries:
			_logger.warning(
				f"{self.directiveName}: Library '{name}' is not in design '{designName}'.",
				location=self.get_location(), type=self._WARNING_TYPE, subtype="library"
			)

		return []
