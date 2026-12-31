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
The directives ``vhdl:dependency-graph``, ``vhdl:compile-order-graph`` and ``vhdl:hierarchy-graph``, which draw a
design's graphs.

Each directive draws one of pyVHDLModel's graphs of a design - or a portion of it -, laid out once by pyTooling's
:class:`~pyTooling.Graph.Layout.Layered.LayeredLayout`, and returns it as :class:`~pyTooling.Sphinx.Node.Drawing`:
inline SVG or a PNG image in HTML, a TikZ picture or a PNG image in LaTeX. Every other builder writes the picture's
text, a listing of the vertices and edges.
"""
from __future__                     import annotations

from functools                      import partial
from pathlib                        import Path, PurePath
from typing                         import Callable, ClassVar, Optional as Nullable

from docutils                       import nodes
from docutils.nodes                 import Node
from docutils.parsers.rst           import directives
from sphinx.util.logging            import getLogger

from pyTooling.Cartesian2D          import Size2D
from pyTooling.Cartesian2D.Drawing  import Font
from pyTooling.Cartesian2D.Groups   import Canvas2D
from pyTooling.Decorators           import export
from pyTooling.Graph                import Edge, Graph, Vertex
from pyTooling.Graph.Layout         import GraphLayout, LayoutDirection, Port, PortSide
from pyTooling.Graph.Layout.Layered import LayeredLayout
from pyTooling.Sphinx.Drawing       import DiagramDirection, DrawingFormat, LegendPosition
from pyTooling.Sphinx.Node          import Drawing

from pyVHDLModel                    import Design, DependencyGraphVertexKind

from VHDLDomain.Directive           import VHDLDirective
from VHDLDomain.Graph               import DesignGraphBuilder, EntityWithArchitecture, FollowEdges, declaringVertex, \
                                           joinArchitectures, selectPortion, vertexLabel


_logger = getLogger(__name__)


@export
class DrawingDirective(VHDLDirective):
	"""
	Base-class of the directives drawing a laid out graph as picture.

	Option ``:direction:`` sets the layout's direction, ``:format:`` the picture's format, ``:legend:`` draws a legend of
	the boxes' colors, and ``:caption:`` puts the picture into a figure.

	In LaTeX, a wide picture is put on a landscape page, see
	:class:`~pyTooling.Sphinx.Drawing.PutDrawingsOnLandscapePages`. Option ``:landscape:`` puts any picture there, and
	``:no-landscape:`` keeps it on the page.
	"""

	_DIRECTION: ClassVar[DiagramDirection]  #: The direction of the edges by default.

	has_content = False  #: The directive has no content.
	option_spec = {
		"design":       directives.unchanged_required,
		"direction":    DiagramDirection.Parse,
		"format":       DrawingFormat.Parse,
		"alt":          directives.unchanged,
		"caption":      directives.unchanged,
		"name":         directives.unchanged,
		"legend":       LegendPosition.Parse,
		"landscape":    directives.flag,
		"no-landscape": directives.flag,
	}  #: The design, if not the current one; the layout direction; the picture's format, alternative text and caption; a
	#: name to refer to the picture; the legend's position; whether LaTeX puts the picture on a landscape page.

	def _LayoutDirection(self) -> LayoutDirection:
		"""
		Return the direction, in which the edges point: of option ``:direction:``, or the directive's default.

		:returns: The layout's direction.
		"""
		return self.options.get("direction", self._DIRECTION).ToLayoutDirection()  # type: ignore[no-any-return]

	def _Picture(self, canvas: Canvas2D[float], alt: str, text: str, cssClass: str) -> list[Node]:
		"""
		Create the picture's node, in a figure if it has a caption.

		:param canvas:   The drawing.
		:param alt:      The alternative text without option ``:alt:``.
		:param text:     The text replacing the picture in the builders without pictures.
		:param cssClass: The picture's class in addition to ``vhdl``.
		:returns:        The picture's node, followed by the messages of the caption.
		"""
		node = Drawing.FromCanvas(
			canvas,
			self.options.get("format", DrawingFormat.DEFAULT),
			self.options.get("alt", alt),
			location=self.get_location(),
			cacheDirectory=Path(self.env.doctreedir),
			text=text,
			classes=["vhdl", cssClass]
		)
		if "landscape" in self.options:
			node["landscape"] = True
		elif "no-landscape" in self.options:
			node["landscape"] = False

		self.set_source_info(node)

		picture:  nodes.Element = node
		messages: list[Node]    = []
		if (caption := self.options.get("caption", None)) is not None:
			inlines, messages = self.parse_inline(caption, lineno=self.lineno)
			picture = nodes.figure("", node)
			picture += nodes.caption(caption, "", *inlines)
			self.set_source_info(picture)

		self.add_name(picture)

		return [picture, *messages]


@export
class GraphDirective(DrawingDirective):
	"""
	Base-class of the directives drawing a design's graph, or a portion of it.

	The optional argument names the vertex a portion starts at; the portion holds the vertices reached from it by
	following edges, see :func:`~VHDLDomain.Graph.selectPortion`. Without argument, the whole graph is drawn. Option
	``:libraries:`` keeps the vertices of the named libraries only. An edge to a vertex, which isn't drawn, is left out.

	In LaTeX, a wide picture is put on a landscape page, see
	:class:`~pyTooling.Sphinx.Drawing.PutDrawingsOnLandscapePages`. Option ``:landscape:`` puts any picture there, and
	``:no-landscape:`` keeps it on the page.
	"""

	_GRAPH:     ClassVar[str]               #: Name of the property of :class:`~pyVHDLModel.Design` holding the graph.
	_TITLE:     ClassVar[str]               #: Title of the graph, the start of the picture's alternative text.
	_DIRECTION: ClassVar[DiagramDirection]  #: The direction of the edges by default.

	has_content =               False  #: The directive has no content.
	optional_arguments =        1      #: The vertex the portion starts at.
	final_argument_whitespace = True   #: A file name may contain spaces.

	@staticmethod
	def _ParseNames(argument: Nullable[str]) -> list[str]:
		"""
		Convert the value of an option naming libraries: names separated by commas or white space.

		:param argument:    The option's value.
		:returns:           The names.
		:raises ValueError: If the value names nothing.
		"""
		if argument is None or len(names := argument.replace(",", " ").split()) == 0:
			raise ValueError("No name given.")

		return names

	option_spec = {
		**DrawingDirective.option_spec,
		"depth":                directives.nonnegative_int,
		"follow":               FollowEdges.Parse,
		"libraries":            _ParseNames,
		"add-library-names":    directives.flag,
		"no-add-library-names": directives.flag,
	}  #: The options of every picture; the portion's depth and followed edges; the drawn libraries; whether a label
	#: contains the library's name.

	def run(self) -> list[Node]:
		"""
		Select the vertices, lay them out and render the picture.

		:returns: The picture's node - in a figure, if it has a caption -, or nothing if there is nothing to draw.
		"""
		designName, design = self._CurrentDesign()
		if design is None:
			return []

		graph: Graph = getattr(design, self._GRAPH)
		if (candidates := self._Candidates(design, graph)) is None:
			return []

		start = None
		if len(self.arguments) == 1:
			if (start := self._Start(graph, candidates, self.arguments[0].strip())) is None:
				return []
		else:
			for option in ("depth", "follow"):
				if option in self.options:
					_logger.warning(
						f"{self.directiveName}: Option ':{option}:' without a start vertex is ignored.",
						location=self.get_location(), type=self._WARNING_TYPE, subtype="graph"
					)

		portion = selectPortion(
			candidates, start, self.options.get("depth", None), self.options.get("follow", FollowEdges.DEFAULT)
		)
		if len(portion) == 0:
			_logger.warning(
				f"{self.directiveName}: Nothing to draw.",
				location=self.get_location(), type=self._WARNING_TYPE, subtype="graph"
			)
			return []

		for document in design.Documents:
			self.env.note_dependency(str(document.Path))

		alt = f"{self._TITLE} of design {designName}"
		if len(self.arguments) == 1:
			alt += f", from {self.arguments[0].strip()}"

		label =  partial(vertexLabel, addLibraryName=self._AddLibraryNames())
		canvas = DesignGraphBuilder(label).BuildWithLegend(
			self._Layout(graph, portion, label), self.options.get("legend", LegendPosition.Hidden)
		)

		return self._Picture(canvas, alt, self._Text(portion, label), "vhdl-graph")

	def _Layout(self, graph: Graph, portion: list[Vertex], label: Callable[[Vertex], str]) -> GraphLayout:
		"""
		Lay out a portion of the design's graph.

		:param graph:   The design's graph.
		:param portion: The vertices drawn.
		:param label:   The function returning a vertex' label.
		:returns:       The layout.
		"""
		return LayeredLayout(direction=self._LayoutDirection(), label=label).Compute(graph, portion)

	def _AddLibraryNames(self) -> bool:
		"""
		Return whether a design unit's label contains the library's name.

		It does with option ``:add-library-names:``, else not with ``:no-add-library-names:``, else per
		``vhdl_add_library_names``.

		:returns: ``True``, if a label contains the library's name.
		"""
		if "add-library-names" in self.options:
			return True
		elif "no-add-library-names" in self.options:
			return False

		return self.config.vhdl_add_library_names  # type: ignore[no-any-return]

	def _Candidates(self, design: Design, graph: Graph) -> Nullable[list[Vertex]]:
		"""
		Return the vertices the options let be drawn: those of the libraries of option ``:libraries:``.

		A library, which isn't in the design, is warned about.

		:param design: The design.
		:param graph:  The design's graph.
		:returns:      The vertices, in the graph's order, or ``None`` if a library isn't in the design.
		"""
		if (names := self.options.get("libraries", None)) is None:
			return list(graph.IterateVertices())

		libraries = set()
		for name in names:
			if (library := design.Libraries.get(name.lower(), None)) is None:
				_logger.warning(
					f"{self.directiveName}: Library '{name}' is not in the design.",
					location=self.get_location(), type=self._WARNING_TYPE, subtype="library"
				)
				return None

			libraries.add(library)

		candidates = []
		for vertex in graph.IterateVertices():
			if (kind := vertex["kind"]) is DependencyGraphVertexKind.Library:
				library = vertex.Value
			elif kind is DependencyGraphVertexKind.Component:
				library = declaringVertex(vertex).Value.Library
			else:
				library = vertex.Value.Library

			if library in libraries:
				candidates.append(vertex)

		return candidates

	def _Start(self, graph: Graph, candidates: list[Vertex], name: str) -> Nullable[Vertex]:
		"""
		Find the vertex a portion starts at.

		A name matching no vertex or several vertices, and a vertex, which the options don't let be drawn, are warned
		about.

		:param graph:      The design's graph.
		:param candidates: The vertices the options let be drawn.
		:param name:       The argument naming the vertex.
		:returns:          The vertex, or ``None``.
		"""
		matches = self._FindVertices(graph, name)
		if len(matches) == 0:
			_logger.warning(
				f"{self.directiveName}: '{name}' is not in the {self._TITLE.lower()}.",
				location=self.get_location(), type=self._WARNING_TYPE, subtype="graph"
			)
			return None
		elif len(matches) > 1:
			_logger.warning(
				f"{self.directiveName}: '{name}' is ambiguous, candidates: "
				f"{', '.join(sorted(vertexLabel(vertex) for vertex in matches))}.",
				location=self.get_location(), type=self._WARNING_TYPE, subtype="graph"
			)
			return None
		elif (start := matches[0]) not in candidates:
			_logger.warning(
				f"{self.directiveName}: '{name}' is left out by the options.",
				location=self.get_location(), type=self._WARNING_TYPE, subtype="graph"
			)
			return None

		return start

	def _FindVertices(self, graph: Graph, name: str) -> list[Vertex]:
		"""
		Find the vertices a name names, by vertex ID: the name as given, and in the current library.

		pyVHDLModel's IDs are lower-case: a library ``lib_a``, a design unit ``lib_a.counter``, an architecture
		``lib_a.counter(rtl)``, a package body ``lib_a.utilities(body)``, a component ``lib_a.utilities:counter``, which is
		named as ``lib_a.utilities.counter``.

		:param graph: The design's graph.
		:param name:  The name.
		:returns:     The matching vertices.
		"""
		normalized =  "".join(name.split()).lower()
		identifiers = [normalized]
		if (library := self.env.ref_context.get("vhdl:library", None)) is not None:
			identifiers.append(f"{library.lower()}.{normalized}")

		identifiers.extend([":".join(identifier.rsplit(".", 1)) for identifier in identifiers if "." in identifier])

		return [graph.GetVertexByID(identifier) for identifier in identifiers if graph.ContainsVertexByID(identifier)]

	@staticmethod
	def _Text(portion: list[Vertex], label: Callable[[Vertex], str]) -> str:
		"""
		List the vertices drawn, and the edges between them.

		:param portion: The vertices drawn.
		:param label:   The function returning a vertex' label.
		:returns:       A line per vertex, followed by a line per edge to a vertex drawn.
		"""
		labels = {vertex: label(vertex) for vertex in portion}
		lines =  []
		for vertex, text in labels.items():
			lines.append(text)
			for edge in vertex.IterateOutboundEdges():
				if (destination := edge.Destination) in labels:
					lines.append(f"  -> {labels[destination]}")

		return "\n".join(lines)


@export
class DependencyGraphDirective(GraphDirective):
	"""
	The directive ``vhdl:dependency-graph``: a design's dependency graph, or a portion of it.

	.. code-block:: rst

	   .. vhdl:dependency-graph:: lib_StopWatch.toplevel(rtl)
	      :depth: 1

	The argument names a library, a design unit as ``[library.]unit``, an architecture as ``[library.]entity(name)``, a
	package body as ``[library.]package(body)`` or a component as ``[library.]package.component``. An edge points from a
	design unit to what it references: a library, a package, a context, a component or entity it instantiates, an entity
	it implements; and from a component to its entity and to the design unit declaring it. Option ``:kinds:`` selects the
	kinds of vertices drawn, by default the design units and components; the predefined libraries ``std`` and ``ieee``
	are drawn with option ``:predefined:`` only.
	"""

	directiveName: ClassVar[str] =             "vhdl:dependency-graph"      #: Name the directive is invoked by.
	_GRAPH:        ClassVar[str] =              "DependencyGraph"             #: The graph's property of the design.
	_TITLE:        ClassVar[str] =              "Dependency graph"            #: The graph's title.
	_DIRECTION:    ClassVar[DiagramDirection] = DiagramDirection.TopToBottom  #: Used units below their users.

	_KINDS: ClassVar[dict[str, DependencyGraphVertexKind]] = {
		"library":       DependencyGraphVertexKind.Library,
		"context":       DependencyGraphVertexKind.Context,
		"package":       DependencyGraphVertexKind.Package,
		"package-body":  DependencyGraphVertexKind.PackageBody,
		"entity":        DependencyGraphVertexKind.Entity,
		"architecture":  DependencyGraphVertexKind.Architecture,
		"component":     DependencyGraphVertexKind.Component,
		"configuration": DependencyGraphVertexKind.Configuration,
		"document":      DependencyGraphVertexKind.Document,
	}  #: The vertex kinds, by their name in option ``:kinds:``.

	_DEFAULT_KINDS: ClassVar[DependencyGraphVertexKind] = (
		DependencyGraphVertexKind.Context | DependencyGraphVertexKind.Package | DependencyGraphVertexKind.PackageBody |
		DependencyGraphVertexKind.Entity | DependencyGraphVertexKind.Architecture | DependencyGraphVertexKind.Component |
		DependencyGraphVertexKind.Configuration
	)  #: The vertex kinds drawn without option ``:kinds:``: the design units and components.

	@staticmethod
	def _ParseKinds(argument: Nullable[str]) -> DependencyGraphVertexKind:
		"""
		Convert the value of option ``:kinds:`` - kinds separated by commas or white space - to the combined kinds.

		:param argument:    The option's value.
		:returns:           The kinds.
		:raises ValueError: If the value names no kind.
		:raises ValueError: If a name is no vertex kind. |br|
		                    The note lists the allowed values.
		"""
		allowed = DependencyGraphDirective._KINDS
		kinds =   DependencyGraphVertexKind(0)
		for name in GraphDirective._ParseNames(argument):
			if (kind := allowed.get(name, None)) is None:
				ex = ValueError(f"'{name}' is not a vertex kind.")
				ex.add_note(f"Allowed values: {', '.join(allowed)}.")
				raise ex

			kinds |= kind

		return kinds

	option_spec = {
		**GraphDirective.option_spec,
		"kinds":      _ParseKinds,
		"predefined": directives.flag,
	}  #: The options of every graph directive, the kinds of vertices drawn, and whether ``std`` and ``ieee`` are drawn.

	def _Candidates(self, design: Design, graph: Graph) -> Nullable[list[Vertex]]:
		"""
		Return the vertices the options let be drawn: those of the libraries of option ``:libraries:``, of the kinds of
		option ``:kinds:``, and - without option ``:predefined:`` - not of a predefined library.

		:param design: The design.
		:param graph:  The design's dependency graph.
		:returns:      The vertices, in the graph's order, or ``None`` if a library isn't in the design.
		"""
		if (candidates := super()._Candidates(design, graph)) is None:
			return None

		kinds = self.options.get("kinds", self._DEFAULT_KINDS)
		if "predefined" in self.options:
			return [vertex for vertex in candidates if vertex["kind"] in kinds]

		return [
			vertex for vertex in candidates if vertex["kind"] in kinds and vertex.get("predefined", False) is False
		]


@export
class CompileOrderGraphDirective(GraphDirective):
	"""
	The directive ``vhdl:compile-order-graph``: a design's compile-order graph, or a portion of it.

	.. code-block:: rst

	   .. vhdl:compile-order-graph:: StopWatch.vhdl
	      :follow: used-by

	A vertex is a source file. The argument names a file by its name or the end of its path, e.g. ``Counter.vhdl`` or
	``StopWatch/Counter.vhdl``. An edge points from a file to a file compiled before it. By default, the picture is laid
	out from bottom to top: a file is drawn below the files compiled before it.
	"""

	directiveName: ClassVar[str] =             "vhdl:compile-order-graph"   #: Name the directive is invoked by.
	_GRAPH:        ClassVar[str] =              "CompileOrderGraph"           #: The graph's property of the design.
	_TITLE:        ClassVar[str] =              "Compile order"               #: The graph's title.
	_DIRECTION:    ClassVar[DiagramDirection] = DiagramDirection.BottomToTop  #: Files compiled first on top.

	def _FindVertices(self, graph: Graph, name: str) -> list[Vertex]:
		"""
		Find the source files a name names: those, whose path ends in the name's parts.

		:param graph: The design's compile-order graph.
		:param name:  The file's name, or the end of its path.
		:returns:     The matching vertices.
		"""
		parts = PurePath(name).parts
		return [vertex for vertex in graph.IterateVertices() if vertex.Value.Path.parts[-len(parts):] == parts]


@export
class HierarchyGraphDirective(GraphDirective):
	"""
	The directive ``vhdl:hierarchy-graph``: a design's hierarchy graph, or a portion of it.

	.. code-block:: rst

	   .. vhdl:hierarchy-graph:: lib_StopWatch.toplevel

	A vertex is an entity or an architecture. The argument names an entity as ``[library.]entity``, or an architecture as
	``[library.]entity(name)``. An edge points from an entity to its architectures, and from an architecture to the
	entities it instantiates.

	An entity and its only architecture are drawn as one box with two parts, so the edge between them isn't needed. An
	entity with several architectures is a box of its own, connected to the box of each architecture.
	"""

	directiveName: ClassVar[str] =             "vhdl:hierarchy-graph"       #: Name the directive is invoked by.
	_GRAPH:        ClassVar[str] =              "HierarchyGraph"              #: The graph's property of the design.
	_TITLE:        ClassVar[str] =              "Hierarchy"                   #: The graph's title.
	_DIRECTION:    ClassVar[DiagramDirection] = DiagramDirection.TopToBottom  #: The top-level on top.

	def _Layout(self, graph: Graph, portion: list[Vertex], label: Callable[[Vertex], str]) -> GraphLayout:
		"""
		Lay out a portion of the hierarchy graph, with one vertex for an entity and its only architecture.

		From left to right and from right to left, an edge ends beside the entity's name, and starts beside the
		architecture's name.

		:param graph:   The design's graph.
		:param portion: The vertices drawn.
		:param label:   The function returning a vertex' label.
		:returns:       The layout.
		"""
		direction = self._LayoutDirection()
		drawing =   joinArchitectures(portion)
		font =      Font("monospace", 10)
		padding =   4.0
		height =    font.Size + 2 * padding

		def size(vertex: Vertex) -> Nullable[Size2D[float]]:
			"""
			Nested function computing the size of an entity's box joined with its architecture's one.

			:param vertex: The vertex.
			:returns:      The size, or ``None`` for the vertex of one design unit.
			"""
			if not isinstance(unit := vertex.Value, EntityWithArchitecture):
				return None

			length = max(len(label(unit.Entity)), len(label(unit.Architecture)))
			return Size2D(length * font.CharacterWidth * font.Size + 2 * padding, 2 * height)

		def port(vertex: Vertex, edge: Edge) -> Nullable[Port]:
			"""
			Nested function requesting the port of an edge at a joined box, if the edges are horizontal.

			:param vertex: The vertex.
			:param edge:   The edge.
			:returns:      The port, or ``None`` to let the layout choose it.
			"""
			if (
				not direction.IsHorizontal or edge.Source is edge.Destination
				or not isinstance(vertex.Value, EntityWithArchitecture)
			):
				return None
			elif vertex is edge.Source:
				side = PortSide.East if direction is LayoutDirection.LeftToRight else PortSide.West
				return Port(side, offset=1.5 * height)

			side = PortSide.West if direction is LayoutDirection.LeftToRight else PortSide.East
			return Port(side, offset=0.5 * height)

		return LayeredLayout(
			direction=direction,
			font=font,
			padding=padding,
			mergeEdges=direction.IsHorizontal,
			label=lambda vertex: "" if isinstance(vertex.Value, EntityWithArchitecture) else label(vertex),
			size=size,
			port=port
		).Compute(drawing)
