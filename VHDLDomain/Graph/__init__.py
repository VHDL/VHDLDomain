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
Pictures of a design's graphs: the dependency graph, the compile-order graph and the hierarchy graph of pyVHDLModel.

A design analyzed by pyVHDLModel holds three graphs of :mod:`pyTooling.Graph`, whose vertices carry a key-value-pair
``kind``, a :class:`~pyVHDLModel.DependencyGraphVertexKind`. :func:`selectPortion` selects a part of a graph: the
vertices reached from a start vertex, optionally only up to a depth. :func:`vertexLabel` names a vertex as a design
names its unit, e.g. ``lib_Utilities.Counter(rtl)`` or ``Counter(rtl)``. pyTooling's
:class:`~pyTooling.Graph.Layout.Layered.LayeredLayout` lays the vertices out, and :class:`DesignGraphBuilder` draws the
layout on a canvas, each box filled in the color of its kind. :func:`joinArchitectures` joins each entity with its only
architecture, so they are drawn as one box with two parts.

.. code-block:: python

   from pyTooling.Graph.Layout.Layered import LayeredLayout
   from VHDLDomain.Graph               import DesignGraphBuilder, vertexLabel

   layout = LayeredLayout(label=vertexLabel).Compute(design.HierarchyGraph)
   canvas = DesignGraphBuilder().Build(layout)
"""
from __future__                     import annotations

from enum                           import Enum
from typing                         import Callable, ClassVar, Generator, Iterable, Mapping, Optional as Nullable

from pyTooling.Cartesian2D          import Offset2D, Point2D, Size2D
from pyTooling.Cartesian2D.Drawing  import CurrentColor, Fill, Font, Rectangle, RGBAColor, Stroke, Text, \
                                           TextAlignment, VerticalAnchor
from pyTooling.Cartesian2D.Groups   import Canvas2D, Group2D
from pyTooling.Common               import StringEnum, getFullyQualifiedName
from pyTooling.Decorators           import export, readonly
from pyTooling.Graph                import Graph, Vertex
from pyTooling.Graph.Layout         import GraphLayout, LayoutDirection, VertexPlacement
from pyTooling.Graph.Layout.Drawing import CanvasBuilder
from pyTooling.MetaClasses          import ExtendedType, abstractmethod
from pyTooling.Sphinx.Drawing       import LegendPosition

from pyVHDLModel                    import DependencyGraphEdgeKind, DependencyGraphVertexKind


@export
class FollowEdges(StringEnum):
	"""
	The edges followed from a portion's start vertex, as option ``:follow:`` states it.

	pyVHDLModel's edges point from a user to what it uses: from a design unit to the units it references, from an
	architecture to the entities it instantiates, from a source file to the files compiled before it.
	"""

	Uses =    "uses"     #: Along the edges: what the start uses.
	UsedBy =  "used-by"  #: Against the edges: what uses the start.
	Both =    "both"     #: Both directions.

	DEFAULT = Uses       #: Without a value, the edges are followed to what the start uses.


@export
def declaringVertex(vertex: Vertex) -> Vertex:
	"""
	Return the vertex of the design unit, which declares a component.

	:param vertex:      The component's vertex in a design's dependency graph.
	:returns:           The vertex of the package or architecture declaring the component.
	:raises ValueError: If parameter 'vertex' has no edge to a declaring package or architecture.
	"""
	for edge in vertex.IterateOutboundEdges():
		kind = edge["kind"]
		if kind is DependencyGraphEdgeKind.DeclaringPackage or kind is DependencyGraphEdgeKind.DeclaringArchitecture:
			return edge.Destination

	ex = ValueError("Parameter 'vertex' is not a component's vertex.")
	ex.add_note(f"Got vertex '{vertex.ID}'.")
	raise ex


@export
def vertexLabel(vertex: Vertex, addLibraryName: bool = True) -> str:
	"""
	Return the label of a vertex of a design's graph: the name of the library, design unit or source file it represents.

	A design unit is named with its library, e.g. ``lib_Utilities.Counter``; an architecture adds its name to the
	entity's, e.g. ``lib_Utilities.Counter(rtl)``, a package body ``(body)`` to the package's. A component is named with
	the design unit declaring it, e.g. ``lib_Utilities.Utilities_pkg.Debouncer``. A source file is named by its file name,
	e.g. ``Counter.vhdl``. A vertex without kind is named by its ID.

	:param vertex:         The vertex, whose value is a :class:`~pyVHDLModel.Library`, a design unit, a component or a
	                       :class:`~pyVHDLModel.Document`.
	:param addLibraryName: Optional, if ``True``, a design unit is named with its library, otherwise ``Counter(rtl)``.
	                       Default: ``True``.
	:returns:              The label.
	"""
	kind =  vertex.get("kind", None)
	value = vertex.Value
	if kind is DependencyGraphVertexKind.Document:
		return value.Path.name
	elif kind is DependencyGraphVertexKind.Library:
		return value.Identifier
	elif kind is None:
		return str(vertex.ID)
	elif kind is DependencyGraphVertexKind.Component:
		return f"{vertexLabel(declaringVertex(vertex), addLibraryName)}.{value.Identifier}"
	elif kind is DependencyGraphVertexKind.Architecture:
		label = f"{value.Entity.Name.Identifier}({value.Identifier})"
	elif kind is DependencyGraphVertexKind.PackageBody:
		label = f"{value.Package.Name.Identifier}(body)"
	else:
		label = value.Identifier

	return f"{value.Library.Identifier}.{label}" if addLibraryName else label


@export
def selectPortion(
	vertices: Iterable[Vertex],
	start:    Nullable[Vertex] = None,
	depth:    Nullable[int] = None,
	follow:   FollowEdges = FollowEdges.Uses
) -> list[Vertex]:
	"""
	Select a portion of a graph: the vertices reached from a start vertex, following edges up to a depth.

	The search runs on the given vertices only: an edge to a vertex not given isn't followed, so a portion of the
	vertices of a library doesn't reach into another library. Without a start vertex, the portion is every given vertex.

	:param vertices:    The vertices to select from, e.g. a graph's vertices of a library.
	:param start:       Optional, the vertex the portion starts at. Default: ``None``, every given vertex.
	:param depth:       Optional, the number of edges followed from the start vertex. Default: ``None``, as many as
	                    there are.
	:param follow:      Optional, the edges followed from the start vertex. Default: ``FollowEdges.Uses``.
	:returns:           The selected vertices, in the order of parameter 'vertices'.
	:raises ValueError: If parameter 'vertices' is None.
	:raises TypeError:  If parameter 'vertices' is not iterable.
	:raises TypeError:  If an element of parameter 'vertices' is not of type :class:`~pyTooling.Graph.Vertex`.
	:raises TypeError:  If parameter 'start' is not of type :class:`~pyTooling.Graph.Vertex`.
	:raises ValueError: If parameter 'start' is not an element of parameter 'vertices'.
	:raises TypeError:  If parameter 'depth' is not of type :class:`int`.
	:raises ValueError: If parameter 'depth' is negative.
	:raises ValueError: If parameter 'follow' is None.
	:raises TypeError:  If parameter 'follow' is not of type :class:`FollowEdges`.
	"""
	if vertices is None:
		raise ValueError("Parameter 'vertices' is None.")
	elif not isinstance(vertices, Iterable):
		ex = TypeError("Parameter 'vertices' is not iterable.")
		ex.add_note(f"Got type '{getFullyQualifiedName(vertices)}'.")
		raise ex

	candidates = []
	for vertex in vertices:
		if not isinstance(vertex, Vertex):
			ex = TypeError("Element of parameter 'vertices' is not of type 'Vertex'.")
			ex.add_note(f"Got type '{getFullyQualifiedName(vertex)}'.")
			raise ex

		candidates.append(vertex)

	allowed = set(candidates)
	if start is not None:
		if not isinstance(start, Vertex):
			ex = TypeError("Parameter 'start' is not of type 'Vertex'.")
			ex.add_note(f"Got type '{getFullyQualifiedName(start)}'.")
			raise ex
		elif start not in allowed:
			ex = ValueError("Parameter 'start' is not an element of parameter 'vertices'.")
			ex.add_note(f"Got vertex '{start.ID}'.")
			raise ex

	if depth is not None:
		if not isinstance(depth, int):
			ex = TypeError("Parameter 'depth' is not of type 'int'.")
			ex.add_note(f"Got type '{getFullyQualifiedName(depth)}'.")
			raise ex
		elif depth < 0:
			ex = ValueError("Parameter 'depth' is negative.")
			ex.add_note(f"Got value '{depth}'.")
			raise ex

	if follow is None:
		raise ValueError("Parameter 'follow' is None.")
	elif not isinstance(follow, FollowEdges):
		ex = TypeError("Parameter 'follow' is not of type 'FollowEdges'.")
		ex.add_note(f"Got type '{getFullyQualifiedName(follow)}'.")
		raise ex

	if start is None:
		return candidates

	outbound = follow is not FollowEdges.UsedBy
	inbound =  follow is not FollowEdges.Uses
	reached =  {start}
	frontier = [start]
	steps =    len(candidates) if depth is None else depth
	while steps > 0 and len(frontier) > 0:
		steps -= 1
		neighbours = []
		for vertex in frontier:
			if outbound:
				for edge in vertex.IterateOutboundEdges():
					if (destination := edge.Destination) in allowed and destination not in reached:
						reached.add(destination)
						neighbours.append(destination)

			if inbound:
				for edge in vertex.IterateInboundEdges():
					if (source := edge.Source) in allowed and source not in reached:
						reached.add(source)
						neighbours.append(source)

		frontier = neighbours

	return [vertex for vertex in candidates if vertex in reached]


@export
class EntityWithArchitecture(metaclass=ExtendedType, slots=True):
	"""
	An entity and its only architecture, which are drawn as one box with a part per design unit.

	It's the value of a vertex of the graph :func:`joinArchitectures` returns.
	"""

	_entity:       Vertex  #: The entity's vertex in the design's graph.
	_architecture: Vertex  #: The architecture's vertex in the design's graph.

	def __init__(self, entity: Vertex, architecture: Vertex) -> None:
		"""
		Initializes the pair of an entity and its architecture.

		:param entity:       The entity's vertex in the design's graph.
		:param architecture: The architecture's vertex in the design's graph.
		:raises ValueError:  If parameter 'entity' is None.
		:raises TypeError:   If parameter 'entity' is not of type :class:`~pyTooling.Graph.Vertex`.
		:raises ValueError:  If parameter 'architecture' is None.
		:raises TypeError:   If parameter 'architecture' is not of type :class:`~pyTooling.Graph.Vertex`.
		"""
		super().__init__()

		for name, vertex in (
			("entity",       entity),
			("architecture", architecture)
		):
			if vertex is None:
				raise ValueError(f"Parameter '{name}' is None.")
			elif not isinstance(vertex, Vertex):
				ex = TypeError(f"Parameter '{name}' is not of type 'Vertex'.")
				ex.add_note(f"Got type '{getFullyQualifiedName(vertex)}'.")
				raise ex

		self._entity =       entity
		self._architecture = architecture

	@readonly
	def Entity(self) -> Vertex:
		"""
		Read-only property to access the entity's vertex (:attr:`_entity`).

		:returns: The vertex in the design's graph.
		"""
		return self._entity

	@readonly
	def Architecture(self) -> Vertex:
		"""
		Read-only property to access the architecture's vertex (:attr:`_architecture`).

		:returns: The vertex in the design's graph.
		"""
		return self._architecture


@export
def joinArchitectures(vertices: Iterable[Vertex]) -> Graph:
	"""
	Return a graph for drawing a portion of a hierarchy graph: an entity and its only architecture are one vertex.

	The value of such a vertex is an :class:`EntityWithArchitecture`. An entity with several architectures in the design
	isn't joined, even if the portion has only one of them, nor is an entity, whose architecture isn't in the portion.

	:param vertices: The vertices of the portion.
	:returns:        The graph of the joined and the copied vertices, with the edges between them.
	"""
	portion = list(vertices)
	drawn =   set(portion)
	graph =   Graph()
	joined: dict[Vertex, Vertex] = {}
	for vertex in portion:
		if vertex["kind"] is not DependencyGraphVertexKind.Entity:
			continue

		architectures = [edge.Destination for edge in vertex.IterateOutboundEdges()]
		if len(architectures) == 1 and (architecture := architectures[0]) in drawn:
			joinedVertex =         Vertex(vertex.ID, value=EntityWithArchitecture(vertex, architecture), graph=graph)
			joined[vertex] =       joinedVertex
			joined[architecture] = joinedVertex

	for vertex in portion:
		if vertex not in joined:
			joined[vertex] = vertex.Copy(graph, copyDict=True)

	for vertex in portion:
		source = joined[vertex]
		for edge in vertex.IterateOutboundEdges():
			if (destination := edge.Destination) not in drawn:
				continue
			elif joined[destination] is source and vertex["kind"] is DependencyGraphVertexKind.Entity:
				continue

			source.EdgeToVertex(joined[destination])

	return graph


@export
class LegendCanvasBuilder(CanvasBuilder):
	"""
	Base-class of the canvas builders filling each box in the color of its kind, with a legend of the colors.

	A derived class lists the kinds and their colors in :attr:`_FILLS` and :attr:`_KIND_NAMES`, and returns the kinds of a
	box from :meth:`_Kinds`.

	Lines and box outlines are drawn in :class:`~pyTooling.Cartesian2D.Drawing.CurrentColor`, so an SVG picture takes
	the text color of the page it is embedded in, also of a dark page. A label in a filled box is black, as the fills are
	light colors; a box of a kind without color is transparent, its label in the current color.
	"""

	_FILLS:        ClassVar[Mapping[Enum, Fill]]              #: The fill of a box, by its kind.
	_KIND_NAMES:   ClassVar[Mapping[Enum, str]]               #: The kinds' names in a legend, in their order.
	_FILLED_LABEL: ClassVar[Fill] = Fill(RGBAColor(0, 0, 0))  #: The fill of a label in a filled box.

	@abstractmethod
	def _Kinds(self, placement: VertexPlacement) -> tuple[Nullable[Enum], ...]:
		"""
		Return the kinds, whose colors a vertex' box has.

		:param placement: The vertex' placement.
		:returns:         A tuple containing the kinds; ``None`` for a vertex without kind.
		"""

	@classmethod
	def _IteratePlacements(cls, layout: GraphLayout) -> Generator[VertexPlacement, None, None]:
		"""
		Iterate the placements of a layout, and of the layouts in its compound vertices.

		:param layout: The layout.
		:returns:      A generator to iterate the placements, a compound vertex before the vertices in it.
		"""
		for placement in layout.Placements:
			yield placement
			for region in placement.Regions:
				yield from cls._IteratePlacements(region.Layout)

	def _VertexFill(self, placement: VertexPlacement) -> Nullable[Fill]:
		"""
		Return the fill of a vertex' box: the color of its kind.

		:param placement: The vertex' placement.
		:returns:         The fill of the vertex' kind, or ``None`` for a vertex without a kind of :attr:`_FILLS`, or with
		                  several kinds.
		"""
		kinds = self._Kinds(placement)
		return self._FILLS.get(kinds[0], None) if len(kinds) == 1 else None

	def _LabelFill(self, placement: VertexPlacement) -> Fill:
		"""
		Return the fill of a vertex' label: black in a filled box, otherwise the current color.

		:param placement: The vertex' placement.
		:returns:         The fill of the label.
		"""
		return self._labelFill if self._VertexFill(placement) is None else self._FILLED_LABEL

	def BuildWithLegend(self, layout: GraphLayout, position: LegendPosition) -> Canvas2D[float]:
		"""
		Build a canvas from a graph layout, with a legend of the colors of the kinds drawn.

		A legend above or below the graph is written in rows as wide as the graph. In a corner, it's a column: in the
		picture's corner, if no box and no edge is there, otherwise beside the graph, aligned to its top or bottom.

		:param layout:      The layout to draw.
		:param position:    Where the legend is drawn.
		:returns:           A new canvas; without a legend, if the position is :attr:`LegendPosition.Hidden`, or no box is
		                    colored.
		:raises ValueError: If parameter 'position' is None.
		:raises TypeError:  If parameter 'position' is not of type :class:`LegendPosition`.
		"""
		if position is None:
			raise ValueError("Parameter 'position' is None.")
		elif not isinstance(position, LegendPosition):
			ex = TypeError("Parameter 'position' is not of type 'LegendPosition'.")
			ex.add_note(f"Got type '{getFullyQualifiedName(position)}'.")
			raise ex

		canvas = self.Build(layout)
		drawn =  {kind for placement in self._IteratePlacements(layout) for kind in self._Kinds(placement)}

		kinds =  [kind for kind in self._KIND_NAMES if kind in drawn]
		if position is LegendPosition.Hidden or len(kinds) == 0:
			return canvas

		margin =      self._margin
		graphWidth =  canvas.Size.Width
		graphHeight = canvas.Size.Height
		graphX =      0.0
		graphY =      0.0
		legendX =     0.0
		legendY =     0.0
		if position is LegendPosition.Top or position is LegendPosition.Bottom:
			shapes, legendWidth, legendHeight = self._DrawLegend(kinds, layout.Font, graphWidth)
			width =  max(graphWidth, legendWidth)
			height = graphHeight + legendHeight - margin
			if position is LegendPosition.Top:
				graphY = legendHeight - margin
			else:
				legendY = graphHeight - margin
		else:
			shapes, legendWidth, legendHeight = self._DrawLegend(kinds, layout.Font, None)
			isLeft = position is LegendPosition.TopLeft or position is LegendPosition.BottomLeft
			isTop =  position is LegendPosition.TopLeft or position is LegendPosition.TopRight
			width =  graphWidth
			height = max(graphHeight, legendHeight)
			if not isLeft:
				legendX = graphWidth - legendWidth

			if not isTop:
				graphY =  height - graphHeight
				legendY = height - legendHeight

			if (
				legendWidth > graphWidth or legendHeight > graphHeight
				or not self._IsFree(layout, legendX, legendY, legendX + legendWidth, legendY + legendHeight)
			):
				width = graphWidth + legendWidth - margin
				if isLeft:
					graphX = legendWidth - margin
				else:
					legendX = graphWidth - margin

		children = canvas.Children
		for child in children:
			canvas.RemoveChild(child)

		return Canvas2D(
			canvas.Direction, Size2D(width, height),
			[Group2D(Offset2D(graphX, graphY), children), Group2D(Offset2D(legendX, legendY), shapes)]
		)

	def _DrawLegend(
		self,
		kinds: Iterable[Enum],
		font:  Font,
		width: Nullable[float]
	) -> tuple[list[Rectangle[float] | Text[float]], float, float]:
		"""
		Draw a legend: per kind, a small box in the kind's color, followed by the kind's name.

		:param kinds: The kinds, in the order they are listed.
		:param font:  The font of the names.
		:param width: The width of a row, or ``None`` for one kind per row.
		:returns:     A 3-tuple consisting of:

		              * The shapes and texts, relative to the legend's top left corner.
		              * The legend's width, with the margin on both sides.
		              * The legend's height, with the margin on both sides.
		"""
		size =        font.Size
		boxWidth =    1.6 * size
		rowHeight =   1.8 * size
		x =           self._margin
		y =           self._margin
		legendWidth = 0.0

		shapes: list[Rectangle[float] | Text[float]] = []
		for kind in kinds:
			name =      self._KIND_NAMES[kind]
			itemWidth = boxWidth + 0.5 * size + len(name) * font.CharacterWidth * size
			if len(shapes) > 0 and (width is None or x + itemWidth + self._margin > width):
				x =  self._margin
				y += rowHeight

			shapes.append(Rectangle(
				Point2D(x, y), Point2D(x + boxWidth, y), Point2D(x + boxWidth, y + size), Point2D(x, y + size),
				stroke=self._vertexStroke, fill=self._FILLS[kind]
			))
			shapes.append(Text(
				Point2D(x + boxWidth + 0.5 * size, y + size / 2), name,
				font=font, anchor=VerticalAnchor.Middle, fill=self._labelFill
			))
			legendWidth = max(legendWidth, x + itemWidth + self._margin)
			x +=          itemWidth + 1.5 * size

		return shapes, legendWidth, y + size + self._margin

	def _IsFree(self, layout: GraphLayout, left: float, top: float, right: float, bottom: float) -> bool:
		"""
		Return whether an area of the canvas holds no box and no edge.

		:param layout: The drawn layout.
		:param left:   The area's left border, in the canvas' coordinates.
		:param top:    The area's top border.
		:param right:  The area's right border.
		:param bottom: The area's bottom border.
		:returns:      ``True``, if no box and no edge touches the area.
		"""
		box =     layout.BoundingBox
		xOffset = self._margin - box.MinX
		yOffset = self._margin - box.MinY
		areas =   []
		for placement in layout.Placements:
			box = placement.BoundingBox
			areas.append((box.MinX, box.MinY, box.MaxX, box.MaxY))

		for route in layout.Routes:
			points = route.Points
			for start, end in zip(points, points[1:]):
				areas.append((min(start.X, end.X), min(start.Y, end.Y), max(start.X, end.X), max(start.Y, end.Y)))

		return not any(
			minX + xOffset < right and maxX + xOffset > left and minY + yOffset < bottom and maxY + yOffset > top
			for minX, minY, maxX, maxY in areas
		)


@export
class DesignGraphBuilder(LegendCanvasBuilder):
	"""
	Builds the canvas of a design's graph: each box filled in the color of its vertex' kind.

	A vertex of an entity and its architecture (:class:`EntityWithArchitecture`) is drawn as two boxes of the same width,
	which touch each other.
	"""

	_FILLS: ClassVar[Mapping[Enum, Fill]] = {
		DependencyGraphVertexKind.Document:      Fill(RGBAColor(255, 255, 210)),
		DependencyGraphVertexKind.Library:       Fill(RGBAColor(230, 230, 230)),
		DependencyGraphVertexKind.Context:       Fill(RGBAColor(250, 220, 250)),
		DependencyGraphVertexKind.Package:       Fill(RGBAColor(210, 230, 255)),
		DependencyGraphVertexKind.PackageBody:   Fill(RGBAColor(230, 240, 255)),
		DependencyGraphVertexKind.Entity:        Fill(RGBAColor(220, 255, 220)),
		DependencyGraphVertexKind.Architecture:  Fill(RGBAColor(255, 240, 210)),
		DependencyGraphVertexKind.Component:     Fill(RGBAColor(220, 245, 245)),
		DependencyGraphVertexKind.Configuration: Fill(RGBAColor(255, 220, 220)),
	}  #: The fill of a box, by the kind of its vertex.
	_KIND_NAMES: ClassVar[Mapping[Enum, str]] = {
		DependencyGraphVertexKind.Document:      "Source file",
		DependencyGraphVertexKind.Library:       "Library",
		DependencyGraphVertexKind.Context:       "Context",
		DependencyGraphVertexKind.Package:       "Package",
		DependencyGraphVertexKind.PackageBody:   "Package body",
		DependencyGraphVertexKind.Entity:        "Entity",
		DependencyGraphVertexKind.Architecture:  "Architecture",
		DependencyGraphVertexKind.Component:     "Component",
		DependencyGraphVertexKind.Configuration: "Configuration",
	}  #: The kinds' names in a legend, in the order they are listed.

	_label: Callable[[Vertex], str]  #: Function returning the label of a design unit's vertex.

	def __init__(self, label: Callable[[Vertex], str] = vertexLabel) -> None:
		"""
		Initializes a canvas builder drawing lines and labels in the current color.

		:param label: Optional, function returning the label of a design unit's vertex, for the two boxes of an entity and
		              its architecture. Default: :func:`vertexLabel`.
		"""
		super().__init__(
			vertexStroke=Stroke(1, CurrentColor()),
			labelFill=Fill(CurrentColor()),
			edgeStroke=Stroke(1, CurrentColor())
		)

		self._label = label

	def Build(self, layout: GraphLayout) -> Canvas2D[float]:
		"""
		Build a canvas from a graph layout, with two boxes for each entity joined with its architecture.

		The entity's box is on the side, where the edges enter: below the architecture's box, if the edges point upwards,
		otherwise above it.

		:param layout: The layout to draw.
		:returns:      A new canvas.
		"""
		canvas = super().Build(layout)
		font =   layout.Font
		for placement in layout.Placements:
			if not isinstance(unit := placement.Vertex.Value, EntityWithArchitecture):
				continue

			isUpwards = layout.Direction is LayoutDirection.BottomToTop
			box =       placement.BoundingBox
			left =      box.MinX - layout.BoundingBox.MinX + self._margin
			top =       box.MinY - layout.BoundingBox.MinY + self._margin
			right =     left + box.MaxX - box.MinX
			height =    (box.MaxY - box.MinY) / 2
			for vertex in (unit.Architecture, unit.Entity) if isUpwards else (unit.Entity, unit.Architecture):
				bottom = top + height
				canvas.AddChild(Rectangle(
					Point2D(left, top), Point2D(right, top), Point2D(right, bottom), Point2D(left, bottom),
					stroke=self._vertexStroke, fill=self._FILLS[vertex["kind"]], value=vertex
				))
				canvas.AddChild(Text(
					Point2D((left + right) / 2, (top + bottom) / 2), self._label(vertex),
					font=font, alignment=TextAlignment.Center, anchor=VerticalAnchor.Middle, fill=self._FILLED_LABEL
				))
				top = bottom

		return canvas

	def _Kinds(self, placement: VertexPlacement) -> tuple[Nullable[Enum], ...]:
		"""
		Return the kinds, whose colors a vertex' box has.

		:param placement: The vertex' placement.
		:returns:         A tuple containing the vertex' kind, or the kinds of an entity and its architecture.
		"""
		vertex = placement.Vertex
		if isinstance(vertex.Value, EntityWithArchitecture):
			return DependencyGraphVertexKind.Entity, DependencyGraphVertexKind.Architecture

		return (vertex.get("kind", None), )
