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
The layout and the drawing of a block diagram.

:class:`BlockDiagramLayout` hands a diagram over to pyTooling's
:class:`~pyTooling.Graph.Layout.Layered.LayeredLayout`: the diagram is a compound vertex, whose hierarchical ports are
the entity's ports, each block in it is a vertex with a named port per pin, and each net is a set of edges, which share
their lines. :class:`BlockDiagramCanvasBuilder` draws the layout on a canvas.

.. code-block:: python

   from VHDLDomain.BlockDiagram.Drawing import BlockDiagramCanvasBuilder, BlockDiagramLayout

   layout = BlockDiagramLayout().Compute(diagram)
   canvas = BlockDiagramCanvasBuilder().Build(layout)

.. rubric:: Signal names

A pin shows its name, except the pins of a concurrent signal assignment, which is a small block. A net is labelled with
its signal's name, if none of its pins shows the name.

.. rubric:: Nets without driver or reader

A net, which has no driver or no reader in the diagram, ends at its name - a :class:`Terminal` -, e.g. if the processes
are left out. If its only pin shows the signal's name, there is no line; ``...`` follows the pin's name, if a statement,
which isn't in the diagram, uses the signal.
"""
from __future__                     import annotations

from enum                           import Enum
from typing                         import Any, ClassVar, Generator, Hashable, Mapping, Optional as Nullable

from pyTooling.Cartesian2D          import Point2D
from pyTooling.Cartesian2D.Drawing  import ArrowMarker, CircleMarker, CurrentColor, Fill, LineSegment2D, Marker, \
                                           RectangleMarker, RGBAColor, Stroke
from pyTooling.Cartesian2D.Groups   import Canvas2D
from pyTooling.Cartesian2D.Shapes   import MarkerPlacement
from pyTooling.Common               import getFullyQualifiedName
from pyTooling.Decorators           import export, readonly
from pyTooling.Graph                import Graph, Subgraph, Vertex
from pyTooling.Graph.Layout         import EdgeRoute, GraphLayout, LayoutDirection, Port, PortPlacement, PortSide, \
                                           VertexPlacement
from pyTooling.Graph.Layout.Layered import BoxStyle, LayeredLayout
from pyTooling.MetaClasses          import ExtendedType

from VHDLDomain.BlockDiagram        import Block, BlockKind, Connection, Net
from VHDLDomain.Graph               import LegendCanvasBuilder
from VHDLDomain.Symbol              import Pin, PinKind, PinSide
from VHDLDomain.Symbol.Layout       import CHARACTER_WIDTH, CLOCK_HEIGHT, CLOCK_WIDTH, INVERSION_RADIUS, \
                                           LINE_WIDTH, PADDING


__all__ = ["BUS_WIDTH", "MAXIMUM_LENGTH"]

BUS_WIDTH = 2.5
"""Width of a bus' line in points."""

MAXIMUM_LENGTH = 40
"""Maximum number of characters of an expression in the drawing. A longer one ends in ``...``."""


@export
class Terminal(metaclass=ExtendedType, slots=True):
	"""
	The end of a net, which has no driver or no reader in the diagram: the signal's name, or a constant value.

	It's the value of a vertex of the laid out graph.
	"""

	_net: Net  #: The net.

	def __init__(self, net: Net) -> None:
		"""
		Initializes the end of a net.

		:param net: The net.
		"""
		super().__init__()

		self._net = net

	@readonly
	def Net(self) -> Net:
		"""
		Read-only property to access the net (:attr:`_net`).

		:returns: The net.
		"""
		return self._net


@export
class Junction(metaclass=ExtendedType, slots=True):
	"""
	A point all lines of a net pass, which has several drivers and readers, or connects two pins of one block.

	It's the value of a vertex of the laid out graph.
	"""

	_net: Net  #: The net.

	def __init__(self, net: Net) -> None:
		"""
		Initializes the point of a net.

		:param net: The net.
		"""
		super().__init__()

		self._net = net

	@readonly
	def Net(self) -> Net:
		"""
		Read-only property to access the net (:attr:`_net`).

		:returns: The net.
		"""
		return self._net


@export
class BlockDiagramLayout(metaclass=ExtendedType, slots=True):
	"""
	Lays a block diagram out.

	From left to right, the input pins are on the left side of a block and the other ones on the right side. The sides
	turn with the direction: from top to bottom, the input pins are on top.
	"""

	_SIDES: ClassVar[Mapping[LayoutDirection, Mapping[PinSide, PortSide]]] = {
		LayoutDirection.LeftToRight: {PinSide.Left: PortSide.West,  PinSide.Right: PortSide.East},
		LayoutDirection.RightToLeft: {PinSide.Left: PortSide.East,  PinSide.Right: PortSide.West},
		LayoutDirection.TopToBottom: {PinSide.Left: PortSide.North, PinSide.Right: PortSide.South},
		LayoutDirection.BottomToTop: {PinSide.Left: PortSide.South, PinSide.Right: PortSide.North},
	}  #: The side of a box the pins of a block's side are on, by the layout's direction.
	_PORT_SPACING:     ClassVar[float] = 16.0 #: Distance of two pins on the left or right side of a block in points.
	_CHANNEL_MARGIN:   ClassVar[float] = 7.0  #: Smallest distance between a block and a line beside it in points.
	_FEEDBACK_SPACING: ClassVar[float] = 5.0  #: Distance of two lines leading back around a block in points.

	_direction: LayoutDirection  #: The direction from the input ports to the output ports.

	def __init__(self, direction: LayoutDirection = LayoutDirection.LeftToRight) -> None:
		"""
		Initializes the layout of block diagrams.

		:param direction:   Optional, the direction from the input ports to the output ports. Default:
		                    ``LayoutDirection.LeftToRight``.
		:raises ValueError: If parameter 'direction' is None.
		:raises TypeError:  If parameter 'direction' is not of type :class:`~pyTooling.Graph.Layout.LayoutDirection`.
		"""
		super().__init__()

		if direction is None:
			raise ValueError("Parameter 'direction' is None.")
		elif not isinstance(direction, LayoutDirection):
			ex = TypeError("Parameter 'direction' is not of type 'LayoutDirection'.")
			ex.add_note(f"Got type '{getFullyQualifiedName(direction)}'.")
			raise ex

		self._direction = direction

	@readonly
	def Direction(self) -> LayoutDirection:
		"""
		Read-only property to access the direction from the input ports to the output ports (:attr:`_direction`).

		:returns: The direction.
		"""
		return self._direction

	def Compute(self, diagram: Block) -> GraphLayout:
		"""
		Lay a block diagram out.

		:param diagram:     The diagram.
		:returns:           The layout of a graph with one vertex: the diagram, which is a compound vertex.
		:raises ValueError: If parameter 'diagram' is None.
		:raises TypeError:  If parameter 'diagram' is not of type :class:`~VHDLDomain.BlockDiagram.Block`.
		"""
		if diagram is None:
			raise ValueError("Parameter 'diagram' is None.")
		elif not isinstance(diagram, Block):
			ex = TypeError("Parameter 'diagram' is not of type 'Block'.")
			ex.add_note(f"Got type '{getFullyQualifiedName(diagram)}'.")
			raise ex

		graph =  Graph()
		vertex = Vertex(vertexID=diagram, value=diagram, graph=graph)
		regions:    dict[Vertex, Subgraph] = {}
		hiddenPins: set[Pin]               = set()
		self._AddRegion(vertex, graph, regions, hiddenPins)

		sides =       self._SIDES[self._direction]
		portSpacing = self._PORT_SPACING
		if not self._direction.IsHorizontal:
			# the names of the pins on the upper and lower side are side by side
			longest =     max((len(pin.Name) for pin in self._IterateNamedPins(diagram)), default=0)
			portSpacing = max(portSpacing, (longest + 2) * CHARACTER_WIDTH)

		def ports(vertex: Vertex) -> Nullable[dict[Hashable, Port]]:
			"""
			Nested function returning the named ports of a vertex: a block's pins, or the two sides of a net's point.

			:param vertex: The vertex.
			:returns:      The ports, or ``None`` for the end of a net.
			"""
			if isinstance(block := vertex.Value, Block):
				isLabelled = self._HasPinNames(block)
				result: dict[Hashable, Port] = {}
				for order, pin in enumerate(block.Pins):
					name =        f"{pin.Name} ..." if pin in hiddenPins else pin.Name
					result[pin] = Port(sides[pin.Side], order=order, label=name if isLabelled else None)

				return result
			elif isinstance(block, Junction):
				return {side: Port(sides[side]) for side in PinSide}

			return None

		def compute(channelMargin: float) -> GraphLayout:
			"""
			Nested function laying out the graph.

			:param channelMargin: The distance between a rank and the nearest line parallel to it.
			:returns:             The layout.
			"""
			return LayeredLayout(
				direction=self._direction,
				padding=PADDING + 2,
				portSpacing=portSpacing,
				portMarkerLength=2 * INVERSION_RADIUS,
				channelMargin=channelMargin,
				mergeEdges=True,
				label=self._Label,
				boxStyle=lambda vertex: BoxStyle(header=isinstance(vertex.Value, Block) and self._HasPinNames(vertex.Value)),
				edgeLabel=lambda edge: edge["label"],
				ports=ports,
				edgePort=lambda vertex, edge: edge["sourcePort" if vertex is edge.Source else "destinationPort"],
				children=lambda vertex: (regions[vertex], ) if vertex in regions else None
			).Compute(graph)

		# The lines leading back around a block share the channel margin: it's widened for a block with many of them.
		layout = compute(self._CHANNEL_MARGIN)
		if (margin := self._CountFeedbackLines(layout) * self._FEEDBACK_SPACING) > self._CHANNEL_MARGIN:
			layout = compute(margin)

		return layout

	@classmethod
	def _CountFeedbackLines(cls, layout: GraphLayout) -> int:
		"""
		Return the largest number of lines leading back around a block, which start or end at one of its sides.

		:param layout: The layout.
		:returns:      The number of lines, ``0`` without feedback.
		"""
		lines: dict[tuple[Vertex, PortSide], set[Hashable]] = {}
		count = 0
		for route in layout.Routes:
			if route.IsReversed:
				edge = route.Edge
				lines.setdefault((edge.Source, route.SourceSide), set()).add(edge["sourcePort"])
				lines.setdefault((edge.Destination, route.DestinationSide), set()).add(edge["destinationPort"])

		for placement in layout.Placements:
			for region in placement.Regions:
				count = max(count, cls._CountFeedbackLines(region.Layout))

		return max(count, *(len(ports) for ports in lines.values()), 0)

	@staticmethod
	def _HasPinNames(block: Block) -> bool:
		"""
		Check if the pins of a block show their names.

		:param block: The block.
		:returns:     ``False`` for a concurrent signal assignment, otherwise ``True``.
		"""
		return block.Kind is not BlockKind.Assignment

	@classmethod
	def _IterateNamedPins(cls, block: Block) -> Generator[Pin, None, None]:
		"""
		Iterate the pins showing their names, of a block and the blocks in it.

		:param block: The block.
		:returns:     A generator to iterate the pins.
		"""
		if cls._HasPinNames(block):
			yield from block.Pins

		for innerBlock in block.Blocks:
			yield from cls._IterateNamedPins(innerBlock)

	@staticmethod
	def _Shorten(text: str) -> str:
		"""
		Shorten an expression, which is too long for the drawing.

		:param text: The expression.
		:returns:    The expression, or its start followed by ``...``.
		"""
		return text if len(text) <= MAXIMUM_LENGTH else f"{text[:MAXIMUM_LENGTH - 3].rstrip()}..."

	@classmethod
	def _Label(cls, vertex: Vertex) -> str:
		"""
		Return the label of a vertex: a block's name, followed by the instantiated unit, or the name of a net.

		:param vertex: The vertex.
		:returns:      The label.
		"""
		value = vertex.Value
		if isinstance(value, Terminal):
			return cls._Shorten(value.Net.Name)
		elif isinstance(value, Junction):
			return ""
		elif value.UnitName is None or value.UnitName == value.Name:
			return cls._Shorten(value.Name)

		return f"{value.Name} : {value.UnitName}"

	def _AddRegion(
		self,
		vertex:     Vertex,
		graph:      Graph,
		regions:    dict[Vertex, Subgraph],
		hiddenPins: set[Pin]
	) -> None:
		"""
		Add the content of a block to the graph, as a subgraph: a vertex per block, and the edges of the nets.

		A block containing blocks is a compound vertex, whose content is added, too.

		:param vertex:     The block's vertex.
		:param graph:      The graph.
		:param regions:    The subgraphs by their vertex, to which the subgraph is added.
		:param hiddenPins: The pins, whose signal is used by a statement, which isn't in the diagram. The block's ones are
		                   added.
		"""
		block =    vertex.Value
		region =   Subgraph(graph, name=block.Name)
		vertices = {block: vertex}

		regions[vertex] = region
		for innerBlock in block.Blocks:
			vertices[innerBlock] = innerVertex = Vertex(vertexID=innerBlock, value=innerBlock, subgraph=region)
			if len(innerBlock.Blocks) > 0:
				self._AddRegion(innerVertex, graph, regions, hiddenPins)

		for net in block.Nets:
			connections = net.Connections
			isNamed =     any(
				connection.Pin.Name == net.Name and self._HasPinNames(connection.Pin.Parent.Parent)
				for connection in connections
			)
			if isNamed and len(connections) == 1 and connections[0].Actual is None:
				if net.HasHiddenDriver or net.HasHiddenReader:
					hiddenPins.add(connections[0].Pin)

				continue

			self._AddNet(net, isNamed, block, vertices, region)

	def _AddNet(
		self,
		net:      Net,
		isNamed:  bool,
		block:    Block,
		vertices: Mapping[Block, Vertex],
		region:   Subgraph
	) -> None:
		"""
		Add the edges of a net to a block's subgraph.

		An edge points in the layout's direction: from a pin on the right side of a block, or on the left side of the
		enclosing block, to a pin on the opposite side.

		:param net:      The net.
		:param isNamed:  ``True``, if a pin of the net shows the signal's name.
		:param block:    The block containing the net.
		:param vertices: The vertices of the block and the blocks in it.
		:param region:   The block's subgraph.
		"""
		sources:      list[Connection] = []
		destinations: list[Connection] = []
		for connection in net.Connections:
			isInput = connection.Pin.Side is PinSide.Left
			isOwn =   connection.Pin.Parent.Parent is block
			(sources if isInput is isOwn else destinations).append(connection)

		if len(destinations) == 0 and len(sources) > 1:
			# pins on the same side, e.g. of ports of mode 'inout'
			destinations = sources[1:]
			sources =      sources[:1]

		netLabel = None if isNamed or len(sources) == 0 or len(destinations) == 0 else self._Shorten(net.Name)
		labelOf: dict[Connection, str] = {}
		for connection in net.Connections:
			if (actual := connection.Actual) is not None:
				length = len(net.Name)
				if isNamed and actual[:length].lower() == net.Name.lower() and actual[length:length + 1] in ("(", "."):
					actual = actual[length:]

				labelOf[connection] = self._Shorten(actual)

		def connect(
			source:          Vertex,
			sourcePort:      Nullable[Hashable],
			destination:     Vertex,
			destinationPort: Nullable[Hashable],
			*connections:    Connection
		) -> None:
			"""
			Nested function adding an edge, or a link to the enclosing block, whose label is written once per net.

			:param source:          The vertex the edge starts at.
			:param sourcePort:      Name of the port at the source, or ``None`` for the end of a net.
			:param destination:     The vertex the edge ends at.
			:param destinationPort: Name of the port at the destination, or ``None`` for the end of a net.
			:param connections:     The connections of the pins the edge connects.
			"""
			nonlocal netLabel

			labels = [label for connection in connections if (label := labelOf.pop(connection, None)) is not None]
			if len(labels) == 0 and netLabel is not None:
				labels.append(netLabel)

			if len(labels) > 0:
				netLabel = None

			attributes: dict[Hashable, Any] = {
				"sourcePort":      sourcePort,
				"destinationPort": destinationPort,
				"label":           " / ".join(labels),
				"isBus":           net.IsBus and all(connection.Pin.IsBus for connection in connections)
			}
			if source is vertices[block] or destination is vertices[block]:
				source.LinkToVertex(destination, keyValuePairs=attributes)
			else:
				source.EdgeToVertex(destination, keyValuePairs=attributes)

		ends = {connection: vertices[connection.Pin.Parent.Parent] for connection in net.Connections}
		if len(sources) == 0 or len(destinations) == 0:
			terminal = Vertex(vertexID=net, value=Terminal(net), subgraph=region)
			for source in sources:
				connect(ends[source], source.Pin, terminal, None, source)

			for destination in destinations:
				connect(terminal, None, ends[destination], destination.Pin, destination)
		elif (
			(len(sources) > 1 and len(destinations) > 1)
			or any(ends[source] is ends[destination] for source in sources for destination in destinations)
		):
			junction = Vertex(vertexID=net, value=Junction(net), subgraph=region)
			for source in sources:
				connect(ends[source], source.Pin, junction, PinSide.Left, source)

			for destination in destinations:
				connect(junction, PinSide.Right, ends[destination], destination.Pin, destination)
		else:
			for source in sources:
				for destination in destinations:
					connect(ends[source], source.Pin, ends[destination], destination.Pin, source, destination)


@export
class BlockDiagramCanvasBuilder(LegendCanvasBuilder):
	"""
	Builds the canvas of a block diagram: each block filled in the color of its kind, each bus as thick line.

	With symbols, the pins of an instance are marked like in an interface symbol: a clock by a triangle, a low-active pin
	by a circle. A block containing blocks is transparent, and its ports are marked with a small square.
	"""

	_FILLS: ClassVar[Mapping[Enum, Fill]] = {
		BlockKind.Entity:        Fill(RGBAColor(220, 255, 220)),
		BlockKind.Component:     Fill(RGBAColor(220, 245, 245)),
		BlockKind.Configuration: Fill(RGBAColor(255, 220, 220)),
		BlockKind.Process:       Fill(RGBAColor(210, 230, 255)),
		BlockKind.Assignment:    Fill(RGBAColor(230, 230, 230)),
		BlockKind.ProcedureCall: Fill(RGBAColor(250, 220, 250)),
	}  #: The fill of a block, by its kind. An instance has the color of its unit in a design's graph.
	_KIND_NAMES: ClassVar[Mapping[Enum, str]] = {
		BlockKind.Entity:        "Entity",
		BlockKind.Component:     "Component",
		BlockKind.Configuration: "Configuration",
		BlockKind.Process:       "Process",
		BlockKind.Assignment:    "Signal assignment",
		BlockKind.ProcedureCall: "Procedure call",
	}  #: The kinds' names in a legend, in the order they are listed.
	_INSTANCES: ClassVar[frozenset[BlockKind]] = frozenset({
		BlockKind.Entity, BlockKind.Component, BlockKind.Configuration
	})  #: The kinds of the blocks, which are instances.

	_symbols: bool  #: ``True``, if the pins of an instance are marked like in an interface symbol.

	def __init__(self, symbols: bool = True) -> None:
		"""
		Initializes a canvas builder drawing lines and labels in the current color.

		:param symbols:     Optional, ``False`` to draw an instance as a plain box with the names of its pins. Default:
		                    ``True``, its clock and low-active pins are marked like in an interface symbol.
		:raises ValueError: If parameter 'symbols' is None.
		:raises TypeError:  If parameter 'symbols' is not of type :class:`bool`.
		"""
		super().__init__(
			vertexStroke=Stroke(LINE_WIDTH, CurrentColor()),
			labelFill=Fill(CurrentColor()),
			edgeStroke=Stroke(LINE_WIDTH, CurrentColor()),
			junctionSize=2 * INVERSION_RADIUS,
			edgeEndMarker=None
		)

		if symbols is None:
			raise ValueError("Parameter 'symbols' is None.")
		elif not isinstance(symbols, bool):
			ex = TypeError("Parameter 'symbols' is not of type 'bool'.")
			ex.add_note(f"Got type '{getFullyQualifiedName(symbols)}'.")
			raise ex

		self._symbols = symbols

	def Build(self, layout: GraphLayout) -> Canvas2D[float]:
		"""
		Build a canvas from the layout of a block diagram.

		:param layout: The layout to draw.
		:returns:      A new canvas.
		"""
		canvas =  super().Build(layout)
		xOffset = self._margin - layout.BoundingBox.MinX
		yOffset = self._margin - layout.BoundingBox.MinY
		for placement in self._IteratePlacements(layout):
			if isinstance(placement.Vertex.Value, Junction):
				start = placement.Ports[PinSide.Left].Position
				end =   placement.Ports[PinSide.Right].Position
				canvas.AddChild(LineSegment2D(
					Point2D(start.X + xOffset, start.Y + yOffset), Point2D(end.X + xOffset, end.Y + yOffset),
					stroke=self._NetStroke(placement.Vertex.Value.Net.IsBus), value=placement.Vertex
				))

		return canvas

	def _Kinds(self, placement: VertexPlacement) -> tuple[Nullable[Enum], ...]:
		"""
		Return the kind of a block.

		:param placement: The vertex' placement.
		:returns:         A tuple containing the kind, or ``None`` for a block containing blocks and for a net.
		"""
		if placement.IsCompound or not isinstance(block := placement.Vertex.Value, Block):
			return (None, )

		return (block.Kind, )

	def _VertexStroke(self, placement: VertexPlacement) -> Stroke:
		"""
		Return the outline of a vertex' box.

		:param placement: The vertex' placement.
		:returns:         The outline of a block, or an invisible one for a net.
		"""
		if isinstance(placement.Vertex.Value, Block):
			return self._vertexStroke

		return Stroke(LINE_WIDTH, RGBAColor(0, 0, 0, 0))

	def _PortLabelFill(self, port: PortPlacement) -> Fill:
		"""
		Return the fill of a pin's name: black in a filled block, otherwise the current color.

		:param port: The port.
		:returns:    The fill of the label.
		"""
		return self._LabelFill(port.Parent)

	def _PortMarker(self, placement: VertexPlacement, portID: Hashable, side: PortSide) -> Nullable[Marker]:
		"""
		Return the marker of a pin.

		:param placement: The vertex' placement.
		:param portID:    The pin.
		:param side:      The side of the box, the pin is on.
		:returns:         A square for the port of a block containing blocks, a triangle for an instance's clock, a circle
		                  for its low-active pin, otherwise ``None``.
		"""
		if not isinstance(portID, Pin):
			return None
		elif placement.IsCompound:
			return RectangleMarker(stroke=self._vertexStroke)
		elif not self._symbols or placement.Vertex.Value.Kind not in self._INSTANCES:
			return None
		elif portID.Kind is PinKind.Clock:
			stroke = Stroke(LINE_WIDTH, self._LabelFill(placement).Color)
			return ArrowMarker(CLOCK_WIDTH, CLOCK_HEIGHT, filled=False, stroke=stroke)
		elif portID.IsInverted:
			return CircleMarker(2 * INVERSION_RADIUS, filled=False, stroke=self._vertexStroke)

		return None

	def _PortMarkerPlacement(self, placement: VertexPlacement, portID: Hashable, side: PortSide) -> MarkerPlacement:
		"""
		Return where the marker of a pin is drawn.

		:param placement: The vertex' placement.
		:param portID:    The pin.
		:param side:      The side of the box, the pin is on.
		:returns:         Inside of the box for a clock's triangle, outside for the circle of a low-active pin, otherwise
		                  centered.
		"""
		if placement.IsCompound or not isinstance(portID, Pin):
			return MarkerPlacement.Centered

		return MarkerPlacement.Inside if portID.Kind is PinKind.Clock else MarkerPlacement.Outside

	def _PortMarkerPointsInwards(self, placement: VertexPlacement, portID: Hashable, side: PortSide) -> bool:
		"""
		Return whether the marker of a pin points into the box.

		:param placement: The vertex' placement.
		:param portID:    The pin.
		:param side:      The side of the box, the pin is on.
		:returns:         ``True``, as a clock's triangle does.
		"""
		return True

	def _NetStroke(self, isBus: bool) -> Stroke:
		"""
		Return the line of a net.

		:param isBus: ``True``, if the net carries several bits.
		:returns:     A thick line for a bus, otherwise a thin one.
		"""
		return Stroke(BUS_WIDTH, self._edgeStroke.Color) if isBus else self._edgeStroke

	def _EdgeStroke(self, route: EdgeRoute) -> Stroke:
		"""
		Return the line of an edge: thick, if it connects two pins carrying several bits.

		:param route: The edge's route.
		:returns:     The line.
		"""
		return self._NetStroke(route.Edge["isBus"])
