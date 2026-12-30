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
Unit tests for the pictures of a design's graphs: labels, portions and the canvas builder.

The design is built by hand - no frontend needed - and analyzed by pyVHDLModel, which creates its graphs.
"""
from pathlib                        import Path
from typing                         import Optional as Nullable

from pyTooling.Cartesian2D          import Size2D
from pyTooling.Cartesian2D.Drawing  import CurrentColor, Fill, RGBAColor, Rectangle, Text
from pyTooling.Cartesian2D.Groups   import Canvas2D
from pyTooling.Graph                import Graph, Vertex
from pyTooling.Graph.Layout         import GraphLayout, LayoutDirection
from pyTooling.Graph.Layout.Layered import LayeredLayout
from pyTooling.Sphinx.Drawing       import LegendPosition
from pyTooling.Testing              import Testcase

from pyVHDLModel                    import Design, DependencyGraphVertexKind, Document
from pyVHDLModel.Concurrent         import ComponentInstantiation, EntityInstantiation
from pyVHDLModel.DesignUnit         import Architecture, Component, DesignUnit, Entity, LibraryClause, Package, \
                                           PackageBody, UseClause
from pyVHDLModel.Name               import AllName, SelectedName, SimpleName
from pyVHDLModel.Symbol             import AllPackageMembersReferenceSymbol, ComponentInstantiationSymbol, \
                                           EntityInstantiationSymbol, EntitySymbol, LibraryReferenceSymbol, \
                                           PackageSymbol

from VHDLDomain.Graph               import DesignGraphBuilder, EntityWithArchitecture, FollowEdges, declaringVertex, \
                                           joinArchitectures, selectPortion, vertexLabel


if __name__ == "__main__":  # pragma: no cover
	print("ERROR: you called a testcase declaration file as an executable module.")
	print("Use: 'python -m unitest <testcase module>'")
	exit(1)


def demo() -> Design:
	"""
	Build and analyze design ``Demo``.

	* :file:`pkg.vhdl` in ``lib_A``: package ``Types`` and its body.
	* :file:`leaf.vhdl` in ``lib_A``: entity ``Leaf``, using ``Types``, and its architecture ``rtl``.
	* :file:`top.vhdl` in ``lib_B``: entity ``Top`` and its architecture ``rtl``, instantiating ``lib_A.Leaf``.
	* :file:`lib_B/pkg.vhdl` in ``lib_B``: package ``Types``.

	:returns: The design.
	"""
	def addDocument(library: str, path: str, *units: DesignUnit) -> None:
		"""
		Nested function adding a document with design units to a library.

		:param library: The library's name.
		:param path:    The document's path.
		:param units:   The design units.
		"""
		document = Document(Path(path))
		for unit in units:
			document._AddDesignUnit(unit)

		design.AddDocument(document, design.GetLibrary(library))

	design = Design("Demo")
	design.LoadStdLibrary()
	design.LoadIEEELibrary()

	addDocument("lib_A", "pkg.vhdl", Package("Types"), PackageBody(PackageSymbol(SimpleName("Types"))))
	addDocument(
		"lib_A", "leaf.vhdl",
		Entity(
			"Leaf",
			contextItems=[UseClause([AllPackageMembersReferenceSymbol(AllName(SelectedName("Types", SimpleName("work"))))])]
		),
		Architecture("rtl", EntitySymbol(SimpleName("Leaf")))
	)
	addDocument(
		"lib_B", "top.vhdl",
		Entity("Top", contextItems=[LibraryClause([LibraryReferenceSymbol(SimpleName("lib_A"))])]),
		Architecture(
			"rtl", EntitySymbol(SimpleName("Top")),
			statements=[EntityInstantiation("leaf", EntityInstantiationSymbol(SelectedName("Leaf", SimpleName("lib_A"))))]
		)
	)
	addDocument("lib_B", "lib_B/pkg.vhdl", Package("Types"))
	design.Analyze()

	return design


def demoComponents() -> Design:
	"""
	Build and analyze design ``Demo`` of one library and one document: architecture ``Top(rtl)`` instantiates entity
	``Leaf`` by a component, which package ``Components`` declares, and entity ``Local`` by a component it declares.

	:returns: The design.
	"""
	design =   Design("Demo")
	document = Document(Path("top.vhdl"))
	design.LoadStdLibrary()
	for unit in (
		Package("Components", declaredItems=[Component("Leaf")]),
		Entity("Leaf"),
		Entity("Local"),
		Entity("Top"),
		Architecture(
			"rtl", EntitySymbol(SimpleName("Top")),
			contextItems=[
				UseClause([AllPackageMembersReferenceSymbol(AllName(SelectedName("Components", SimpleName("work"))))])
			],
			declaredItems=[Component("Local")],
			statements=[
				ComponentInstantiation("leaf1", ComponentInstantiationSymbol(SimpleName("Leaf"))),
				ComponentInstantiation("local1", ComponentInstantiationSymbol(SimpleName("Local")))
			]
		)
	):
		document._AddDesignUnit(unit)

	design.AddDocument(document, design.GetLibrary("lib_A"))
	design.Analyze()

	return design


class Labels(Testcase):
	def test_DesignUnits(self) -> None:
		graph = demo().DependencyGraph

		self.assertEqual("lib_A", vertexLabel(graph.GetVertexByID("lib_a")))
		self.assertEqual("lib_A.Types", vertexLabel(graph.GetVertexByID("lib_a.types")))
		self.assertEqual("lib_A.Types(body)", vertexLabel(graph.GetVertexByID("lib_a.types(body)")))
		self.assertEqual("lib_A.Leaf", vertexLabel(graph.GetVertexByID("lib_a.leaf")))
		self.assertEqual("lib_A.Leaf(rtl)", vertexLabel(graph.GetVertexByID("lib_a.leaf(rtl)")))
		self.assertEqual("Std.Standard", vertexLabel(graph.GetVertexByID("std.standard")))

	def test_WithoutLibrary(self) -> None:
		"""A design unit is named without its library; a library keeps its name."""
		graph = demo().DependencyGraph

		for vertexID, label in (
			("lib_a",             "lib_A"),
			("lib_a.types",       "Types"),
			("lib_a.types(body)", "Types(body)"),
			("lib_a.leaf(rtl)",   "Leaf(rtl)"),
		):
			with self.subTest(vertex=vertexID):
				self.assertEqual(label, vertexLabel(graph.GetVertexByID(vertexID), addLibraryName=False))

	def test_Components(self) -> None:
		"""A component is named with the package or architecture declaring it."""
		graph = demoComponents().DependencyGraph

		for vertexID, label, short in (
			("lib_a.components:leaf", "lib_A.Components.Leaf", "Components.Leaf"),
			("lib_a.top(rtl):local",  "lib_A.Top(rtl).Local",  "Top(rtl).Local"),
		):
			with self.subTest(vertex=vertexID):
				self.assertEqual(label, vertexLabel(graph.GetVertexByID(vertexID)))
				self.assertEqual(short, vertexLabel(graph.GetVertexByID(vertexID), addLibraryName=False))

		with self.assertRaises(ValueError) as context:
			declaringVertex(graph.GetVertexByID("lib_a.leaf"))

		self.assertEqual("Parameter 'vertex' is not a component's vertex.", str(context.exception))

	def test_Documents(self) -> None:
		graph = demo().CompileOrderGraph

		self.assertEqual(
			["pkg.vhdl", "leaf.vhdl", "top.vhdl", "pkg.vhdl"], [vertexLabel(vertex) for vertex in graph.IterateVertices()]
		)

	def test_NoKind(self) -> None:
		"""A vertex without key ``kind`` is named by its ID."""
		self.assertEqual("A", vertexLabel(Vertex(vertexID="A", graph=Graph())))


class Portions(Testcase):
	def test_All(self) -> None:
		vertices = list(demo().HierarchyGraph.IterateVertices())

		self.assertEqual(vertices, selectPortion(vertices))

	def test_Uses(self) -> None:
		graph = demo().HierarchyGraph

		portion = selectPortion(graph.IterateVertices(), graph.GetVertexByID("lib_b.top(rtl)"))

		self.assertEqual(["lib_a.leaf", "lib_a.leaf(rtl)", "lib_b.top(rtl)"], [vertex.ID for vertex in portion])

	def test_Depth(self) -> None:
		graph = demo().HierarchyGraph

		portion = selectPortion(graph.IterateVertices(), graph.GetVertexByID("lib_b.top"), 2)

		self.assertEqual(["lib_a.leaf", "lib_b.top", "lib_b.top(rtl)"], [vertex.ID for vertex in portion])

	def test_Depth_Zero(self) -> None:
		graph = demo().HierarchyGraph

		portion = selectPortion(graph.IterateVertices(), graph.GetVertexByID("lib_b.top"), 0)

		self.assertEqual(["lib_b.top"], [vertex.ID for vertex in portion])

	def test_UsedBy(self) -> None:
		graph = demo().HierarchyGraph

		portion = selectPortion(graph.IterateVertices(), graph.GetVertexByID("lib_a.leaf"), follow=FollowEdges.UsedBy)

		self.assertEqual(["lib_a.leaf", "lib_b.top", "lib_b.top(rtl)"], [vertex.ID for vertex in portion])

	def test_Both(self) -> None:
		graph = demo().HierarchyGraph

		portion = selectPortion(graph.IterateVertices(), graph.GetVertexByID("lib_a.leaf"), 1, FollowEdges.Both)

		self.assertEqual(["lib_a.leaf", "lib_a.leaf(rtl)", "lib_b.top(rtl)"], [vertex.ID for vertex in portion])

	def test_Restricted(self) -> None:
		"""An edge to a vertex not given isn't followed."""
		graph =    demo().HierarchyGraph
		vertices = [vertex for vertex in graph.IterateVertices() if vertex.ID != "lib_a.leaf"]

		portion = selectPortion(vertices, graph.GetVertexByID("lib_b.top"))

		self.assertEqual(["lib_b.top", "lib_b.top(rtl)"], [vertex.ID for vertex in portion])

	def test_Vertices_None(self) -> None:
		with self.assertRaises(ValueError) as context:
			selectPortion(None)

		self.assertEqual("Parameter 'vertices' is None.", str(context.exception))

	def test_Vertices_NotIterable(self) -> None:
		with self.assertRaises(TypeError) as context:
			selectPortion(1)

		self.assertEqual("Parameter 'vertices' is not iterable.", str(context.exception))
		self.assertEqual(["Got type 'int'."], context.exception.__notes__)

	def test_Vertices_Element(self) -> None:
		with self.assertRaises(TypeError) as context:
			selectPortion(["A"])

		self.assertEqual("Element of parameter 'vertices' is not of type 'Vertex'.", str(context.exception))
		self.assertEqual(["Got type 'str'."], context.exception.__notes__)

	def test_Start_Type(self) -> None:
		with self.assertRaises(TypeError) as context:
			selectPortion([], "A")

		self.assertEqual("Parameter 'start' is not of type 'Vertex'.", str(context.exception))
		self.assertEqual(["Got type 'str'."], context.exception.__notes__)

	def test_Start_NotGiven(self) -> None:
		with self.assertRaises(ValueError) as context:
			selectPortion([], Vertex(vertexID="A", graph=Graph()))

		self.assertEqual("Parameter 'start' is not an element of parameter 'vertices'.", str(context.exception))
		self.assertEqual(["Got vertex 'A'."], context.exception.__notes__)

	def test_Depth_Type(self) -> None:
		with self.assertRaises(TypeError) as context:
			selectPortion([], depth=1.0)

		self.assertEqual("Parameter 'depth' is not of type 'int'.", str(context.exception))
		self.assertEqual(["Got type 'float'."], context.exception.__notes__)

	def test_Depth_Negative(self) -> None:
		with self.assertRaises(ValueError) as context:
			selectPortion([], depth=-1)

		self.assertEqual("Parameter 'depth' is negative.", str(context.exception))
		self.assertEqual(["Got value '-1'."], context.exception.__notes__)

	def test_Follow_None(self) -> None:
		with self.assertRaises(ValueError) as context:
			selectPortion([], follow=None)

		self.assertEqual("Parameter 'follow' is None.", str(context.exception))

	def test_Follow_Type(self) -> None:
		with self.assertRaises(TypeError) as context:
			selectPortion([], follow="both")

		self.assertEqual("Parameter 'follow' is not of type 'FollowEdges'.", str(context.exception))
		self.assertEqual(["Got type 'str'."], context.exception.__notes__)


class JoinedArchitectures(Testcase):
	def test_OnlyArchitecture(self) -> None:
		"""An entity and its only architecture are one vertex; the instantiation is the only edge."""
		graph = joinArchitectures(demo().HierarchyGraph.IterateVertices())

		pairs = [(vertex.Value.Entity.ID, vertex.Value.Architecture.ID) for vertex in graph.IterateVertices()]
		self.assertEqual([("lib_a.leaf", "lib_a.leaf(rtl)"), ("lib_b.top", "lib_b.top(rtl)")], pairs)
		self.assertEqual(
			[("lib_b.top", "lib_a.leaf")], [(edge.Source.ID, edge.Destination.ID) for edge in graph.IterateEdges()]
		)

	def test_NotDrawn(self) -> None:
		"""An entity, whose architecture isn't drawn, stays a vertex of its own."""
		hierarchy = demo().HierarchyGraph
		graph =     joinArchitectures([hierarchy.GetVertexByID("lib_a.leaf"), hierarchy.GetVertexByID("lib_b.top(rtl)")])

		self.assertEqual(["lib_A.Leaf", "lib_B.Top(rtl)"], [vertexLabel(vertex) for vertex in graph.IterateVertices()])
		self.assertEqual(1, graph.EdgeCount)

	def test_SeveralArchitectures(self) -> None:
		"""An entity with two architectures isn't joined, even if only one of them is drawn."""
		hierarchy =      demo().HierarchyGraph
		leaf =           hierarchy.GetVertexByID("lib_a.leaf")
		second =         Vertex("lib_a.leaf(sim)", value=hierarchy.GetVertexByID("lib_a.leaf(rtl)").Value, graph=hierarchy)
		second["kind"] = DependencyGraphVertexKind.Architecture
		leaf.EdgeToVertex(second)

		for vertices, edges in (
			([leaf, second],                                              1),
			([leaf, second, hierarchy.GetVertexByID("lib_a.leaf(rtl)")], 2)
		):
			with self.subTest(vertices=len(vertices)):
				graph = joinArchitectures(vertices)

				self.assertEqual(len(vertices), graph.VertexCount)
				self.assertEqual(edges, graph.EdgeCount)

	def test_Recursion(self) -> None:
		"""An architecture instantiating its own entity is a loop at the joined vertex."""
		hierarchy = demo().HierarchyGraph
		vertices =  [hierarchy.GetVertexByID("lib_a.leaf"), hierarchy.GetVertexByID("lib_a.leaf(rtl)")]
		vertices[1].EdgeToVertex(vertices[0])

		(edge, ) = joinArchitectures(vertices).IterateEdges()

		self.assertIs(edge.Source, edge.Destination)


class Options(Testcase):
	def test_FollowEdges(self) -> None:
		self.assertIs(FollowEdges.Uses, FollowEdges.Parse(None))
		self.assertIs(FollowEdges.UsedBy, FollowEdges.Parse("used-by"))
		self.assertIs(FollowEdges.Both, FollowEdges.Parse("both"))


class Builder(Testcase):
	def test_Fills(self) -> None:
		"""Each box is filled in the color of its kind, its label is black; lines are in the current color."""
		design = demo()
		layout = LayeredLayout(label=vertexLabel).Compute(design.HierarchyGraph)

		canvas = DesignGraphBuilder().Build(layout)

		fills = {}
		for rectangle in canvas.Children[-layout.PlacementCount:]:
			text =                rectangle.Labels["label"].Text
			fills[text.Content] = rectangle.Fill.Color.ToHex()
			self.assertIs(CurrentColor(), rectangle.Stroke.Color)
			self.assertEqual(RGBAColor(0, 0, 0), text.Fill.Color)

		self.assertEqual(
			{
				"lib_A.Leaf":      "#dcffdc",
				"lib_A.Leaf(rtl)": "#fff0d2",
				"lib_B.Top":       "#dcffdc",
				"lib_B.Top(rtl)":  "#fff0d2",
			},
			fills
		)
		for group in canvas.Children[:layout.RouteCount]:
			line, arrowhead = group.Children
			self.assertIs(CurrentColor(), line.Stroke.Color)

	def test_JoinedArchitecture(self) -> None:
		"""An entity and its architecture are two boxes of the same width, which touch each other."""
		graph = joinArchitectures(demo().HierarchyGraph.IterateVertices())
		for direction, names in (
			(LayoutDirection.TopToBottom, ["lib_B.Top", "lib_B.Top(rtl)"]),
			(LayoutDirection.BottomToTop, ["lib_B.Top(rtl)", "lib_B.Top"])
		):
			with self.subTest(direction=direction):
				layout = LayeredLayout(direction=direction, label=lambda vertex: "", size=lambda vertex: Size2D(100, 36))
				canvas = DesignGraphBuilder().Build(layout.Compute(graph))

				shapes = canvas.Children
				texts =  [shape for shape in shapes if isinstance(shape, Text) and shape.Content in names]
				upper, lower = (shapes[shapes.index(text) - 1] for text in texts)
				self.assertEqual(names, [text.Content for text in texts])
				self.assertIsInstance(upper, Rectangle)
				self.assertIsInstance(lower, Rectangle)
				self.assertEqual({"#dcffdc", "#fff0d2"}, {upper.Fill.Color.ToHex(), lower.Fill.Color.ToHex()})
				self.assertEqual(upper.BoundingBox.MinX, lower.BoundingBox.MinX)
				self.assertEqual(upper.BoundingBox.MaxX, lower.BoundingBox.MaxX)
				self.assertEqual(upper.BoundingBox.MaxY, lower.BoundingBox.MinY)

	def test_NoKind(self) -> None:
		"""A box without kind is transparent, its label in the current color."""
		graph = Graph()
		Vertex(vertexID="A", graph=graph)
		layout = LayeredLayout().Compute(graph)

		rectangle = DesignGraphBuilder().Build(layout).Children[0]
		text =      rectangle.Labels["label"].Text

		self.assertIsNone(rectangle.Fill)
		self.assertEqual(Fill(CurrentColor()).Color, text.Fill.Color)


class Legend(Testcase):
	"""The legend of the hierarchy graph of :func:`demo`: a chain of entities and architectures."""

	def _build(self, position: LegendPosition, layout: Nullable[GraphLayout] = None) -> tuple[Canvas2D, Canvas2D]:
		"""
		Build the canvas without and with legend.

		:param position: The legend's position.
		:param layout:   Optional, the layout. Default: ``None``, the layout of the design's hierarchy graph.
		:returns:        A 2-tuple consisting of:

		                 * The canvas without legend.
		                 * The canvas with legend.
		"""
		if layout is None:
			layout = LayeredLayout(label=vertexLabel).Compute(demo().HierarchyGraph)

		return DesignGraphBuilder().Build(layout), DesignGraphBuilder().BuildWithLegend(layout, position)

	def _assertEqualSize(self, expected: Canvas2D, canvas: Canvas2D) -> None:
		"""
		Check that two canvases have the same width and height.

		:param expected: The canvas of the expected size.
		:param canvas:   The canvas to check.
		"""
		self.assertEqual(expected.Size.Width, canvas.Size.Width)
		self.assertEqual(expected.Size.Height, canvas.Size.Height)

	def test_Hidden(self) -> None:
		plain, canvas = self._build(LegendPosition.Hidden)

		self.assertEqual(len(plain.Children), len(canvas.Children))
		self._assertEqualSize(plain, canvas)

	def test_Entries(self) -> None:
		"""The legend lists the kinds drawn, each with its color."""
		_, canvas = self._build(LegendPosition.Bottom)

		shapes = canvas.Children[1].Children
		self.assertEqual(["Entity", "Architecture"], [text.Content for text in shapes[1::2]])
		self.assertEqual(["#dcffdc", "#fff0d2"], [box.Fill.Color.ToHex() for box in shapes[0::2]])

	def test_Rows(self) -> None:
		"""Above or below, the picture gets higher: the graph moves down for a legend above."""
		plain, top = self._build(LegendPosition.Top)
		_, bottom =  self._build(LegendPosition.Bottom)

		self.assertGreater(top.Size.Height, plain.Size.Height)
		self._assertEqualSize(top, bottom)
		self.assertGreater(top.Children[0].Offset.YOffset, 0)
		self.assertEqual(0, top.Children[1].Offset.YOffset)
		self.assertEqual(0, bottom.Children[0].Offset.YOffset)
		self.assertGreater(bottom.Children[1].Offset.YOffset, 0)

	def test_Beside(self) -> None:
		"""If a corner is occupied, the legend is beside the graph: the picture gets wider."""
		for position, graphMoved in (
			(LegendPosition.TopLeft,     True),
			(LegendPosition.TopRight,    False),
			(LegendPosition.BottomLeft,  True),
			(LegendPosition.BottomRight, False),
		):
			with self.subTest(position=position):
				plain, canvas = self._build(position)

				self.assertGreater(canvas.Size.Width, plain.Size.Width)
				self.assertEqual(plain.Size.Height, canvas.Size.Height)
				self.assertEqual(graphMoved, canvas.Children[0].Offset.XOffset > 0)
				self.assertEqual(not graphMoved, canvas.Children[1].Offset.XOffset > 0)

	def test_FreeCorner(self) -> None:
		"""In a free corner, the picture keeps its size."""
		graph =    Graph()
		vertices = [Vertex(vertexID=f"Vertex_{index}", graph=graph) for index in range(6)]
		root =     vertices[0]
		for vertex in vertices:
			vertex["kind"] = DependencyGraphVertexKind.Entity

		for vertex in vertices[1:]:
			root.EdgeToVertex(vertex)

		layout =        LayeredLayout().Compute(graph)
		plain, canvas = self._build(LegendPosition.TopRight, layout)

		self._assertEqualSize(plain, canvas)
		self.assertEqual(0, canvas.Children[0].Offset.XOffset)
		self.assertGreater(canvas.Children[1].Offset.XOffset, 0)

	def test_NoKind(self) -> None:
		"""Without a colored box, there is no legend."""
		graph = Graph()
		Vertex(vertexID="A", graph=graph)

		plain, canvas = self._build(LegendPosition.Bottom, LayeredLayout().Compute(graph))

		self._assertEqualSize(plain, canvas)

	def test_Checks(self) -> None:
		layout = LayeredLayout(label=vertexLabel).Compute(demo().HierarchyGraph)

		with self.assertRaises(ValueError):
			DesignGraphBuilder().BuildWithLegend(layout, None)

		with self.assertRaises(TypeError):
			DesignGraphBuilder().BuildWithLegend(layout, "top")
