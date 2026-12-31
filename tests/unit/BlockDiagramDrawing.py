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
Unit tests for the layout and the drawing of a block diagram.
"""
from typing                          import Iterable, Optional as Nullable

from pyTooling.Cartesian2D.Drawing   import ArrowMarker, CircleMarker, CurrentColor, LineSegment2D, Polyline, \
                                            RectangleMarker, RGBAColor
from pyTooling.Cartesian2D.Groups    import Canvas2D, Group2D
from pyTooling.Cartesian2D.Shapes    import MarkerPlacement
from pyTooling.Graph.Layout          import GraphLayout, LayoutDirection, PortSide, VertexPlacement
from pyTooling.Sphinx.Drawing        import LegendPosition
from pyTooling.Testing               import Testcase

from VHDLDomain.BlockDiagram         import Block, BlockKind, Connection, ConnectionKind, Net
from VHDLDomain.BlockDiagram.Drawing import BUS_WIDTH, BlockDiagramCanvasBuilder, BlockDiagramLayout, Junction, Terminal
from VHDLDomain.Symbol               import Pin, PinGroup, PinKind, PinSide


if __name__ == "__main__":  # pragma: no cover
	print("ERROR: you called a testcase declaration file as an executable module.")
	print("Use: 'python -m unitest <testcase module>'")
	exit(1)


def addBlock(
	name:     str,
	inputs:   Iterable[str],
	outputs:  Iterable[str],
	kind:     BlockKind = BlockKind.Process,
	unitName: Nullable[str] = None,
	parent:   Nullable[Block] = None
) -> Block:
	"""
	Create a block with pins.

	:param name:     The block's name.
	:param inputs:   Names of the pins on the left edge. A name ending in ``*`` is a bus.
	:param outputs:  Names of the pins on the right edge.
	:param kind:     The block's kind.
	:param unitName: Name of the instantiated unit.
	:param parent:   The block containing it.
	:returns:        The block.
	"""
	block = Block(name, kind, unitName, parent=parent)
	group = PinGroup(parent=block)
	for side, pinNames in (
		(PinSide.Left,  inputs),
		(PinSide.Right, outputs)
	):
		for pinName in pinNames:
			pinKind = PinKind.Clock if pinName == "Clock" else PinKind.Signal
			Pin(pinName.rstrip("*"), "", side, pinKind, pinName.endswith("*"), pinName.endswith("_n"), parent=group)

	return block


def connect(net: Net, *ends: tuple[Block, str, ConnectionKind] | tuple[Block, str, ConnectionKind, str]) -> Net:
	"""
	Connect pins to a net.

	:param net:  The net.
	:param ends: Per pin, its block, its name, the kind of the connection and - optionally - the actual.
	:returns:    The net.
	"""
	for block, pinName, kind, *actual in ends:
		pin = next(pin for pin in block.Pins if pin.Name == pinName)
		Connection(pin, kind, *actual, parent=net)

	return net


Driver =        ConnectionKind.Driver
Reader =        ConnectionKind.Reader
Bidirectional = ConnectionKind.Bidirectional


class DrawingTestcase(Testcase):
	"""A diagram of one entity port ``Clock``, one entity port ``LED``, and the blocks of the testcase."""

	_diagram: Block

	def setUp(self) -> None:
		self._diagram = addBlock("Top(rtl)", ("Clock", ), ("LED", ), BlockKind.Architecture)

	def _add(
		self,
		name:    str,
		inputs:  Iterable[str],
		outputs: Iterable[str],
		kind:    BlockKind = BlockKind.Process
	) -> Block:
		"""
		Add a block to the diagram.

		:param name:    The block's name.
		:param inputs:  Names of the pins on the left edge.
		:param outputs: Names of the pins on the right edge.
		:param kind:    The block's kind.
		:returns:       The block.
		"""
		return addBlock(name, inputs, outputs, kind, parent=self._diagram)

	def _content(self, direction: LayoutDirection = LayoutDirection.LeftToRight) -> GraphLayout:
		"""
		Lay the diagram out, and return the layout of its content.

		:param direction: The layout's direction.
		:returns:         The layout of the content.
		"""
		return BlockDiagramLayout(direction).Compute(self._diagram).Placements[0].Regions[0].Layout

	def _placements(self) -> dict[str, VertexPlacement]:
		"""
		Lay the diagram out, and return the placements of its content.

		:returns: The placements, by block name, ``->`` and the name of a net's end, or ``+`` and the name of a net's point.
		"""
		result = {}
		for placement in self._content().Placements:
			value = placement.Vertex.Value
			if isinstance(value, Block):
				result[value.Name] = placement
			else:
				result[f"{'->' if isinstance(value, Terminal) else '+'}{value.Net.Name}"] = placement

		return result

	def _edges(self) -> list[str]:
		"""
		Lay the diagram out, and return the routed edges.

		:returns: Per edge, ``<source>.<pin> <label> <destination>.<pin>``.
		"""
		def end(vertex, port) -> str:
			"""
			Nested function describing the end of an edge.

			:param vertex: The vertex.
			:param port:   Name of the port.
			:returns:      The block's and the pin's name, or the net's name.
			"""
			if isinstance(vertex.Value, Block):
				return f"{'' if vertex.Value is self._diagram else vertex.Value.Name}.{port.Name}"

			return f"{'->' if isinstance(vertex.Value, Terminal) else '+'}{vertex.Value.Net.Name}"

		layout = BlockDiagramLayout().Compute(self._diagram)
		return [
			f"{end(edge.Source, edge['sourcePort'])} -{edge['label']}- {end(edge.Destination, edge['destinationPort'])}"
			for edge in (route.Edge for route in (*layout.Routes, *layout.Placements[0].Regions[0].Layout.Routes))
		]


class Layout(DrawingTestcase):
	def test_Block(self) -> None:
		"""Inputs are on the left, outputs on the right side; the name is in a header row above the pins."""
		self._add("reg", ("Clock", "D"), ("Q", ))

		layout =    BlockDiagramLayout().Compute(self._diagram)
		placement = self._placements()["reg"]

		self.assertEqual(1, len(layout.Placements))
		self.assertEqual("Top(rtl)", layout.Placements[0].Label)
		self.assertTrue(layout.Placements[0].IsCompound)
		self.assertEqual("reg", placement.Label)
		self.assertIsNotNone(placement.Header)
		self.assertEqual(
			[("Clock", PortSide.West), ("D", PortSide.West), ("Q", PortSide.East)],
			[(port.Label, port.Side) for port in placement.Ports.values()]
		)

	def test_Assignment(self) -> None:
		"""An assignment is a small block without pin names."""
		self._add("<=", ("a", "b"), ("c", ), BlockKind.Assignment)

		placement = self._placements()["<="]

		self.assertIsNone(placement.Header)
		self.assertEqual([None, None, None], [port.Label for port in placement.Ports.values()])

	def test_UnitName(self) -> None:
		for name, unitName, label in (
			("u1",   "Counter", "u1 : Counter"),
			("copy", "copy",    "copy"),
			("p1",   None,      "p1"),
		):
			with self.subTest(name=name):
				block = addBlock(name, (), (), BlockKind.Entity, unitName, parent=self._diagram)

				self.assertEqual(label, self._placements()[block.Name].Label)

	def test_LongName(self) -> None:
		"""An expression is shortened to 40 characters."""
		self._add("not " + 50 * "x", (), (), BlockKind.Assignment)

		self.assertEqual("not " + 33 * "x" + "...", next(iter(self._placements().values())).Label)

	def test_Direction(self) -> None:
		self._add("reg", ("D", ), ("Q", ))
		for direction, inputSide, outputSide in (
			(LayoutDirection.LeftToRight, PortSide.West,  PortSide.East),
			(LayoutDirection.RightToLeft, PortSide.East,  PortSide.West),
			(LayoutDirection.TopToBottom, PortSide.North, PortSide.South),
			(LayoutDirection.BottomToTop, PortSide.South, PortSide.North),
		):
			with self.subTest(direction=direction.name):
				self.assertIs(direction, BlockDiagramLayout(direction).Direction)
				placement = self._content(direction).Placements[0]
				self.assertEqual([inputSide, outputSide], [port.Side for port in placement.Ports.values()])

	def test_Direction_PinNames(self) -> None:
		"""The names of pins side by side don't overlap."""
		self._add("reg", ("ALongName", "AnotherLongName", "x"), ())
		placement = self._content(LayoutDirection.TopToBottom).Placements[0]
		boxes =     [port.LabelBoundingBox for port in placement.Ports.values()]

		for left, right in zip(boxes, boxes[1:]):
			self.assertLess(left.MaxX, right.MinX)

	def test_Net(self) -> None:
		"""A net connects its driver to each reader; it's not labelled, if a pin has the signal's name."""
		first =  self._add("p1", ("Clock", ), ("a", ))
		second = self._add("p2", ("a", ), ("LED", ))
		third =  self._add("p3", ("a", ), ())
		connect(Net("Clock", parent=self._diagram), (self._diagram, "Clock", Driver), (first, "Clock", Reader))
		connect(Net("LED", parent=self._diagram), (self._diagram, "LED", Reader), (second, "LED", Driver))
		connect(Net("a", parent=self._diagram), (first, "a", Driver), (second, "a", Reader), (third, "a", Reader))

		self.assertEqual({".Clock -- p1.Clock", "p2.LED -- .LED", "p1.a -- p2.a", "p1.a -- p3.a"}, set(self._edges()))

	def test_Net_Label(self) -> None:
		"""A net, whose name isn't at a pin, is labelled once. The pins of an assignment show no names."""
		first =  self._add("u1", (), ("Q", ), BlockKind.Entity)
		second = self._add("u2", ("D", ), (), BlockKind.Entity)
		third =  self._add("<=", ("Tick", ), (), BlockKind.Assignment)
		connect(Net("Tick", parent=self._diagram), (first, "Q", Driver), (second, "D", Reader), (third, "Tick", Reader))

		self.assertEqual({"u1.Q -Tick- u2.D", "u1.Q -- <=.Tick"}, set(self._edges()))

	def test_Net_Actual(self) -> None:
		"""A part of the signal is the label of the edge, without the signal's name, if a pin has the name."""
		for pinName, actual, label in (
			("Data", "Data(3)",             "(3)"),
			("Data", "data.Valid",          ".Valid"),
			("Data", "DataType(Data)",      "DataType(Data)"),
			("Q",    "Data(3)",             "Data(3)"),
		):
			with self.subTest(pin=pinName, actual=actual):
				self.setUp()
				first =  self._add("u1", (), (pinName, ), BlockKind.Entity)
				second = self._add("u2", ("D", ), (), BlockKind.Entity)
				connect(Net("Data", parent=self._diagram), (first, pinName, Driver), (second, "D", Reader, actual))

				self.assertEqual([f"u1.{pinName} -{label}- u2.D"], self._edges())

	def test_Net_NoDriver(self) -> None:
		"""A net without driver starts at its name, e.g. a constant value."""
		block = self._add("u1", ("D", "E"), (), BlockKind.Entity)
		connect(Net("'0'", parent=self._diagram), (block, "D", Reader), (block, "E", Reader))

		self.assertEqual("'0'", self._placements()["->'0'"].Label)
		self.assertEqual({"->'0' -- u1.D", "->'0' -- u1.E"}, set(self._edges()))

	def test_Net_NoReader(self) -> None:
		"""A net without reader ends at its name."""
		block = self._add("u1", (), ("Q", ), BlockKind.Entity)
		connect(Net("Tick", parent=self._diagram), (block, "Q", Driver))

		self.assertEqual(["u1.Q -- ->Tick"], self._edges())

	def test_Net_OnePin(self) -> None:
		"""A net has no line, if its only pin has its name; a use, which isn't in the diagram, is shown by dots."""
		block = self._add("p1", (), ("a", "b"))
		connect(Net("a", parent=self._diagram), (block, "a", Driver))
		connect(Net("b", hasHiddenReader=True, parent=self._diagram), (block, "b", Driver))

		self.assertEqual([], self._edges())
		self.assertEqual(["a", "b ..."], [port.Label for port in self._placements()["p1"].Ports.values()])

	def test_Net_OnePin_Actual(self) -> None:
		"""The line of a part of a signal is drawn, also if it's the net's only pin."""
		block = self._add("u1", ("Data", ), (), BlockKind.Entity)
		connect(Net("Data", parent=self._diagram), (block, "Data", Reader, "Data(3)"))

		self.assertEqual(["->Data -(3)- u1.Data"], self._edges())

	def test_Net_SeveralDrivers(self) -> None:
		"""All lines of a net with several drivers and readers pass one point."""
		drivers = [self._add(f"d{index}", (), ("a", )) for index in range(2)]
		readers = [self._add(f"r{index}", ("a", ), ()) for index in range(2)]
		connect(
			Net("a", parent=self._diagram),
			*((block, "a", Driver) for block in drivers), *((block, "a", Reader) for block in readers)
		)

		self.assertIsInstance(self._placements()["+a"].Vertex.Value, Junction)
		self.assertEqual({"d0.a -- +a", "d1.a -- +a", "+a -- r0.a", "+a -- r1.a"}, set(self._edges()))

	def test_Net_SameBlock(self) -> None:
		"""A net from a block's output to its input is drawn around the block."""
		block = self._add("u1", ("Carry", ), ("Overflow", ), BlockKind.Entity)
		connect(
			Net("Chain", parent=self._diagram),
			(block, "Overflow", Driver, "Chain(1)"), (block, "Carry", Reader, "Chain(0)")
		)

		self.assertEqual({"u1.Overflow -Chain(1)- +Chain", "+Chain -Chain(0)- u1.Carry"}, set(self._edges()))

	def test_Net_Bidirectional(self) -> None:
		"""Pins of mode ``inout`` are all on the right side: the first one is connected to the other ones."""
		blocks = [self._add(name, (), ("Pad", ), BlockKind.Entity) for name in ("u1", "u2", "u3")]
		connect(Net("Bus", parent=self._diagram), *((block, "Pad", Bidirectional) for block in blocks))

		self.assertEqual({"u1.Pad -Bus- u2.Pad", "u1.Pad -- u3.Pad"}, set(self._edges()))

	def test_Depth(self) -> None:
		"""A block containing blocks is a compound vertex, whose pins connect the nets outside and inside."""
		outer = self._add("u1", ("Enable", ), ("Tick", ), BlockKind.Entity)
		inner = addBlock("cnt", ("Enable", ), ("Tick", ), parent=outer)
		connect(Net("Clock", parent=self._diagram), (self._diagram, "Clock", Driver), (outer, "Enable", Reader))
		connect(Net("Enable", parent=outer), (outer, "Enable", Driver), (inner, "Enable", Reader))
		connect(Net("Tick", parent=outer), (outer, "Tick", Reader), (inner, "Tick", Driver))

		placement = self._placements()["u1"]
		self.assertTrue(placement.IsCompound)
		self.assertEqual(["Enable", "Tick"], [port.Label for port in placement.Ports.values()])
		self.assertTrue(all(port.IsHierarchical for port in placement.Ports.values()))

		innerPlacement = placement.Regions[0].Layout.Placements[0]
		self.assertIs(inner, innerPlacement.Vertex.Value)
		self.assertLess(placement.BoundingBox.MinX, innerPlacement.BoundingBox.MinX)
		self.assertGreater(placement.BoundingBox.MaxX, innerPlacement.BoundingBox.MaxX)

	def test_Feedback(self) -> None:
		"""Lines leading back to the same block have a distance of at least 3 points."""
		forward = [f"f{index}" for index in range(7)]
		back =    [f"b{index}" for index in range(6)]
		first =   self._add("p1", back, forward)
		second =  self._add("p2", forward, back)
		for names, source, destination in ((forward, first, second), (back, second, first)):
			for name in names:
				connect(Net(name, parent=self._diagram), (source, name, Driver), (destination, name, Reader))

		columns = sorted(
			route.Points[-2].X for route in self._content().Routes if route.Edge.Destination.Value is first
		)
		self.assertEqual(6, len(columns))
		for left, right in zip(columns, columns[1:]):
			self.assertGreater(right - left, 3)

	def test_Errors(self) -> None:
		for function, exceptionType, message in (
			(lambda: BlockDiagramLayout(None),           ValueError, "'direction' is None."),
			(lambda: BlockDiagramLayout("left"),         TypeError,  "'direction' is not of type 'LayoutDirection'."),
			(lambda: BlockDiagramLayout().Compute(None), ValueError, "'diagram' is None."),
			(lambda: BlockDiagramLayout().Compute(5),    TypeError,  "'diagram' is not of type 'Block'."),
		):
			with self.subTest(message=message), self.assertRaises(exceptionType) as context:
				function()

			self.assertEqual(f"Parameter {message}", str(context.exception))


class Drawing(DrawingTestcase):
	def _draw(self, symbols: bool = True) -> Canvas2D[float]:
		"""
		Draw the diagram.

		:param symbols: Whether instances are drawn like interface symbols.
		:returns:       The canvas.
		"""
		return BlockDiagramCanvasBuilder(symbols).Build(BlockDiagramLayout().Compute(self._diagram))

	@staticmethod
	def _shape(canvas: Canvas2D[float], block: Block):
		"""
		Return the shape of a block.

		:param canvas: The canvas.
		:param block:  The block.
		:returns:      The shape.
		"""
		for child in canvas.Children:
			shape = child.Children[0] if isinstance(child, Group2D) else child
			if getattr(shape.Value, "Value", None) is block:
				return shape

		raise AssertionError(f"Block '{block.Name}' isn't drawn.")

	def test_Colors(self) -> None:
		"""Each kind of block has a color of its own, and a black name; the diagram is transparent."""
		kinds =  [kind for kind in BlockKind if kind is not BlockKind.Architecture]
		blocks = [self._add(kind.name, (), (), kind) for kind in kinds]
		canvas = self._draw()

		fills = {self._shape(canvas, block).Fill.Color for block in blocks}
		self.assertEqual(len(kinds), len(fills))
		for block in blocks:
			self.assertEqual(RGBAColor(0, 0, 0), self._shape(canvas, block).Labels["label"].Text.Fill.Color)

		self.assertIsNone(self._shape(canvas, self._diagram).Fill)
		self.assertIs(CurrentColor(), self._shape(canvas, self._diagram).Labels["label"].Text.Fill.Color)

	def test_Symbols(self) -> None:
		"""An instance's clock has a triangle inside, a low-active pin a circle outside; a process has no marks."""
		instance = self._add("u1", ("Clock", "Reset_n", "D"), (), BlockKind.Entity)
		process =  self._add("p1", ("Clock", "Reset_n"), ())
		canvas =   self._draw()

		clock, reset, data = self._shape(canvas, instance).Ports.values()
		self.assertIsInstance(clock.Marker, ArrowMarker)
		self.assertIs(MarkerPlacement.Inside, clock.MarkerPlacement)
		self.assertTrue(clock.MarkerPointsInwards)
		self.assertIsInstance(reset.Marker, CircleMarker)
		self.assertIs(MarkerPlacement.Outside, reset.MarkerPlacement)
		self.assertIsNone(data.Marker)
		self.assertEqual([None, None], [port.Marker for port in self._shape(canvas, process).Ports.values()])

	def test_NoSymbols(self) -> None:
		instance = self._add("u1", ("Clock", "Reset_n"), (), BlockKind.Entity)

		self.assertEqual([None, None], [port.Marker for port in self._shape(self._draw(False), instance).Ports.values()])

	def test_EntityPorts(self) -> None:
		"""The ports of the diagram are marked by squares."""
		for port in self._shape(self._draw(), self._diagram).Ports.values():
			self.assertIsInstance(port.Marker, RectangleMarker)

	def test_Depth(self) -> None:
		"""A block containing blocks is transparent, its pins are marked by squares; the legend names the inner blocks."""
		outer =  self._add("u1", ("Clock", ), (), BlockKind.Entity)
		inner =  addBlock("reg", ("Clock", ), (), parent=outer)
		layout = BlockDiagramLayout().Compute(self._diagram)
		canvas = BlockDiagramCanvasBuilder().Build(layout)

		self.assertIsNone(self._shape(canvas, outer).Fill)
		self.assertIsNotNone(self._shape(canvas, inner).Fill)
		self.assertIsInstance(next(iter(self._shape(canvas, outer).Ports.values())).Marker, RectangleMarker)

		legend = BlockDiagramCanvasBuilder().BuildWithLegend(layout, LegendPosition.Bottom).Children[1]
		self.assertEqual(["Process"], [shape.Content for shape in legend.Children if hasattr(shape, "Content")])

	def test_Bus(self) -> None:
		"""A line between two buses is thick, one to an element is thin."""
		first =  self._add("u1", (), ("Q*", ))
		second = self._add("u2", ("D*", ), ())
		third =  self._add("u3", ("E", ), ())
		net =    Net("Data", True, parent=self._diagram)
		connect(net, (first, "Q", Driver), (second, "D", Reader), (third, "E", Reader, "Data(0)"))

		widths = {}
		for child in self._draw().Children:
			if isinstance(child, Group2D) and child.Value is not None:
				name =         child.Value.Destination.Value.Name
				widths[name] = next(shape for shape in child.Children if isinstance(shape, Polyline)).Stroke.Width

		self.assertEqual({"u2": BUS_WIDTH, "u3": 1.0}, widths)

	def test_Junction(self) -> None:
		"""The point of a net with several drivers and readers is a line."""
		drivers = [self._add(f"d{index}", (), ("a", )) for index in range(2)]
		readers = [self._add(f"r{index}", ("a", ), ()) for index in range(2)]
		connect(
			Net("a", parent=self._diagram),
			*((block, "a", Driver) for block in drivers), *((block, "a", Reader) for block in readers)
		)

		lines = [child for child in self._draw().Children if isinstance(child, LineSegment2D)]
		self.assertEqual(1, len(lines))
		self.assertEqual(lines[0].Start.Y, lines[0].End.Y)
		self.assertLess(lines[0].Start.X, lines[0].End.X)

	def test_Legend(self) -> None:
		"""The legend names the kinds of the blocks in the diagram."""
		self._add("u1", (), (), BlockKind.Entity)
		self._add("p1", (), ())
		layout = BlockDiagramLayout().Compute(self._diagram)
		canvas = BlockDiagramCanvasBuilder().BuildWithLegend(layout, LegendPosition.Bottom)

		self.assertEqual(
			["Entity", "Process"], [shape.Content for shape in canvas.Children[1].Children if hasattr(shape, "Content")]
		)

	def test_Errors(self) -> None:
		for symbols, exceptionType, message in (
			(None, ValueError, "Parameter 'symbols' is None."),
			(1,    TypeError,  "Parameter 'symbols' is not of type 'bool'."),
		):
			with self.subTest(symbols=symbols), self.assertRaises(exceptionType) as context:
				BlockDiagramCanvasBuilder(symbols)

			self.assertEqual(message, str(context.exception))
