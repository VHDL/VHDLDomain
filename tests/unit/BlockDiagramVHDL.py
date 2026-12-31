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
Unit tests for the conversion of an architecture into a block diagram.

The architectures are built by hand - no frontend needed - and analyzed by pyVHDLModel. The StopWatch example is read by
pyGHDL.dom, if it's installed; the expected nets are written down from its VHDL source text.
"""
from pathlib                        import Path
from unittest                       import skipUnless

from pyTooling.Testing              import Testcase
from pyTooling.Warning              import UnhandledCriticalWarningError, WarningCollector

from pyVHDLModel                    import Design, Document
from pyVHDLModel.Association        import ParameterAssociationItem, PortAssociationItem
from pyVHDLModel.Base               import Direction, Mode, SimpleRange
from pyVHDLModel.Concurrent         import ComponentInstantiation, ConcurrentAssertStatement, \
                                           ConcurrentBlockStatement, ConcurrentProcedureCall, \
                                           ConcurrentStatement, ConfigurationInstantiation, \
                                           ForGenerateStatement, IfGenerateBranch, IfGenerateStatement, \
                                           ProcessStatement
from pyVHDLModel.Configuration      import BlockConfiguration
from pyVHDLModel.DesignUnit         import Architecture, Configuration, Entity
from pyVHDLModel.Expression         import CharacterLiteral, IntegerLiteral, InverseExpression
from pyVHDLModel.Interface          import ParameterSimpleSignalInterfaceItem
from pyVHDLModel.Name               import OpenName, ParenthesisName, SimpleName, SlicedName
from pyVHDLModel.Subprogram         import ProcedureDeclaration
from pyVHDLModel.Symbol             import ArchitectureSymbol, ComponentInstantiationSymbol, \
                                           ConfigurationInstantiationSymbol, EntitySymbol, PossibleReference, Symbol

from VHDLDomain.BlockDiagram        import Block, BlockKind, ConnectionKind
from VHDLDomain.BlockDiagram.VHDL   import BlockDiagramBuilder, UndrawnStatementWarning, UnresolvedUnitWarning, \
                                           UnsupportedActualWarning
from VHDLDomain.Frontend            import DesignConfiguration
from VHDLDomain.Symbol              import PinKind, PinSide

from tests.unit.BlockDiagramSignals import subtype, element, read, assign, sequentialAssign, instance, top
from tests.unit.Frontend            import STOPWATCH, pyGHDLIsUsable


if __name__ == "__main__":  # pragma: no cover
	print("ERROR: you called a testcase declaration file as an executable module.")
	print("Use: 'python -m unitest <testcase module>'")
	exit(1)


def nets(diagram: Block) -> dict[str, list[str]]:
	"""
	Return the connections of a diagram's nets, except of the nets connected to a single port of the diagram.

	:param diagram: The diagram.
	:returns:       Per net, its connections as ``<block>.<pin> <kind>``, followed by the actual, if there is one.
	"""
	result = {}
	for net in diagram.Nets:
		if len(net.Connections) == 1 and net.Connections[0].Pin.Parent.Parent is diagram:
			continue

		result[net.Name] = connections = []
		for connection in net.Connections:
			block = connection.Pin.Parent.Parent
			name =  "" if block is diagram else block.Name
			text =  f"{name}.{connection.Pin.Name} {connection.Kind.name}"
			connections.append(text if connection.Actual is None else f"{text} {connection.Actual}")

	return result


class Builder(Testcase):
	"""Tests of the blocks and nets."""

	def test_Diagram(self) -> None:
		"""The diagram's pins are the entity's ports: from inside, an input port drives its net."""
		diagram = BlockDiagramBuilder().Build(top())

		self.assertEqual("Top(rtl)", diagram.Name)
		self.assertIs(BlockKind.Architecture, diagram.Kind)
		self.assertEqual([], diagram.Blocks)
		self.assertEqual(
			[
				("Clock",  PinSide.Left,  PinKind.Clock,  False),
				("Button", PinSide.Left,  PinKind.Signal, True),
				("LED",    PinSide.Right, PinKind.Signal, False),
				("Pad",    PinSide.Right, PinKind.Signal, False),
			],
			[(pin.Name, pin.Side, pin.Kind, pin.IsBus) for pin in diagram.Pins]
		)
		self.assertEqual(
			[ConnectionKind.Driver, ConnectionKind.Driver, ConnectionKind.Reader, ConnectionKind.Bidirectional],
			[net.Connections[0].Kind for net in diagram.Nets]
		)

	def test_Statements(self) -> None:
		"""Processes and concurrent statements are blocks with a pin per signal, named by their label."""
		diagram = BlockDiagramBuilder().Build(top(
			ProcessStatement("reg", statements=[sequentialAssign("a", "b")], sensitivityList=[SimpleName("Clock")]),
			ProcessStatement(statements=[sequentialAssign("b", "b"), sequentialAssign("b", "a")]),
			assign("LED", "a"),
			assign("v", "w", label="copy")
		))

		self.assertEqual(
			[
				("reg",     BlockKind.Process,    ["Clock", "b"], ["a"]),
				("process", BlockKind.Process,    ["a"],          ["b"]),
				("<=",      BlockKind.Assignment, ["a"],          ["LED"]),
				("copy",    BlockKind.Assignment, ["w"],          ["v"]),
			],
			[
				(
					block.Name, block.Kind,
					[pin.Name for pin in block.Pins if pin.Side is PinSide.Left],
					[pin.Name for pin in block.Pins if pin.Side is PinSide.Right]
				) for block in diagram.Blocks
			]
		)
		self.assertEqual(
			{
				"Clock": [".Clock Driver", "reg.Clock Reader"],
				"LED":   [".LED Reader", "<=.LED Driver"],
				"a":     ["reg.a Driver", "process.a Reader", "<=.a Reader"],
				"b":     ["reg.b Reader", "process.b Bidirectional"],
				"v":     ["copy.v Driver"],
				"w":     ["copy.w Reader"],
			},
			nets(diagram)
		)
		self.assertEqual(
			{"Clock": False, "Button": True, "LED": False, "Pad": False, "a": False, "b": False, "v": True, "w": True},
			{net.Name: net.IsBus for net in diagram.Nets}
		)

	def test_Instance(self) -> None:
		diagram = BlockDiagramBuilder().Build(top(
			instance("u1", ("Clock", read("Clock")), ("Data", read("Button")), ("Value", read("v")), ("Pad", read("Pad"))),
			instance("u2", (None, read("Clock")), (None, read("v")), (None, OpenName()))
		))

		self.assertEqual(
			[("u1", BlockKind.Entity, "Leaf"), ("u2", BlockKind.Entity, "Leaf")],
			[(block.Name, block.Kind, block.UnitName) for block in diagram.Blocks]
		)
		for block in diagram.Blocks:
			with self.subTest(block=block.Name):
				self.assertEqual(["Clock", "Data", "Value", "Pad"], [pin.Name for pin in block.Pins])

		self.assertEqual(
			{
				"Clock":  [".Clock Driver", "u1.Clock Reader", "u2.Clock Reader"],
				"Button": [".Button Driver", "u1.Data Reader"],
				"Pad":    [".Pad Bidirectional", "u1.Pad Bidirectional"],
				"v":      ["u1.Value Driver", "u2.Data Reader"],
			},
			nets(diagram)
		)

	def test_Component(self) -> None:
		"""The instance of a component has the component's ports."""
		diagram = BlockDiagramBuilder().Build(top(
			ComponentInstantiation(
				"u1", ComponentInstantiationSymbol(SimpleName("Cell")),
				portAssociationItems=[PortAssociationItem(SimpleName("Clock"), read("a"))]
			)
		))

		self.assertIs(BlockKind.Component, diagram.Blocks[0].Kind)
		self.assertEqual(["Clock", "Data"], [pin.Name for pin in diagram.Blocks[0].Pins])
		self.assertEqual({"a": ["u1.Clock Reader"]}, nets(diagram))

	def test_Configuration(self) -> None:
		"""The instance of a configuration has the ports of the configured entity."""
		cell =         EntitySymbol(SimpleName("Cell"))
		architecture = top(ConfigurationInstantiation(
			"u1", ConfigurationInstantiationSymbol(SimpleName("Cell_cfg")),
			portAssociationItems=[PortAssociationItem(None, read("a"))]
		))
		# pyVHDLModel doesn't resolve the configuration
		cell.Entity =  architecture.Parent.Entities["cell"]
		architecture.Statements[0].Configuration.Configuration = Configuration(
			"Cell_cfg", cell, BlockConfiguration(Symbol(SimpleName("rtl"), PossibleReference.Architecture))
		)
		diagram =      BlockDiagramBuilder().Build(architecture)

		block = diagram.Blocks[0]
		self.assertEqual(("u1", BlockKind.Configuration, "Cell_cfg"), (block.Name, block.Kind, block.UnitName))
		self.assertEqual(["Clock", "Data"], [pin.Name for pin in block.Pins])
		self.assertEqual({"a": ["u1.Clock Reader"]}, nets(diagram))

	def test_UnresolvedUnit(self) -> None:
		"""An instance of a unit, which isn't resolved, has the pins of its port map."""
		architecture = top(instance("u1", (None, read("a")), ("Data", read("v"))))
		architecture.Statements[0].Entity.Entity = None
		with WarningCollector() as warnings:
			diagram = BlockDiagramBuilder().Build(architecture)

		self.assertEqual({"a": ["u1.1 Reader"], "v": ["u1.Data Reader"]}, nets(diagram))
		self.assertEqual(1, len(warnings))
		self.assertIsInstance(warnings[0], UnresolvedUnitWarning)
		self.assertEqual(
			"Entity 'work.Leaf' of instance 'u1' isn't resolved: its pins are drawn as inputs.", str(warnings[0])
		)

	def test_Actuals(self) -> None:
		"""An element, a slice or a conversion is connected to the signal's net, an expression is a block."""
		conversion = read(ParenthesisName(SimpleName("to_bv"), [read("w")]))
		piece =      SlicedName(SimpleName("v"), SimpleRange(IntegerLiteral(3), IntegerLiteral(0), Direction.DownTo))
		diagram =    BlockDiagramBuilder().Build(top(
			instance("u1", ("Clock", read(element("Button", 0))), ("Data", read(piece)), ("Value", conversion)),
			instance("u2", ("Clock", InverseExpression(read("a"))), ("Data", CharacterLiteral("0")))
		))

		self.assertEqual(
			{
				"Button": [".Button Driver", "u1.Clock Reader Button(0)"],
				"v":      ["u1.Data Reader v(3 downto 0)"],
				"w":      ["u1.Value Driver to_bv(w)"],
				"a":      ["not a.a Reader"],
				"Clock":  ["not a.Clock Driver", "u2.Clock Reader"],
				"'0'":    ["u2.Data Reader"],
			},
			nets(diagram)
		)
		self.assertIs(BlockKind.Assignment, diagram.Blocks[2].Kind)

	def test_Formals(self) -> None:
		"""A port associated by elements has a pin per element; a converted port is a whole port."""
		diagram = BlockDiagramBuilder().Build(top(
			instance(
				"u1", (element("Data", 0), read("a")), (element("Data", 1), read("b")),
				(ParenthesisName(SimpleName("to_bv"), [read("Value")]), read("v"))
			)
		))

		block = diagram.Blocks[0]
		self.assertEqual(["Clock", "Data(0)", "Data(1)", "Value", "Pad"], [pin.Name for pin in block.Pins])
		self.assertEqual([False, False, False, True, False], [pin.IsBus for pin in block.Pins])
		self.assertEqual(
			{"a": ["u1.Data(0) Reader"], "b": ["u1.Data(1) Reader"], "v": ["u1.Value Driver"]}, nets(diagram)
		)

	def test_UnsupportedActual(self) -> None:
		with WarningCollector() as warnings:
			diagram = BlockDiagramBuilder().Build(top(instance("u1", ("Value", read("unknown")))))

		self.assertEqual({}, nets(diagram))
		self.assertEqual(1, len(warnings))
		self.assertIsInstance(warnings[0], UnsupportedActualWarning)
		self.assertEqual(
			"Actual 'unknown' of pin 'Value' of instance 'u1' isn't a signal of the architecture: the pin isn't connected.",
			str(warnings[0])
		)

	def test_ProcedureCall(self) -> None:
		procedure = ProcedureDeclaration("copy", parameterItems=[
			ParameterSimpleSignalInterfaceItem(("source", ), Mode.In, subtype()),
			ParameterSimpleSignalInterfaceItem(("target", ), Mode.Out, subtype())
		])
		diagram =   BlockDiagramBuilder().Build(top(
			ConcurrentProcedureCall("cp", Symbol(SimpleName("copy"), PossibleReference.Procedure), [
				ParameterAssociationItem(None, read(name)) for name in ("a", "b")
			]),
			declaredItems=[procedure]
		))

		block = diagram.Blocks[0]
		self.assertEqual(("cp", BlockKind.ProcedureCall, "copy"), (block.Name, block.Kind, block.UnitName))
		self.assertEqual({"a": ["cp.a Reader"], "b": ["cp.b Driver"]}, nets(diagram))

	def test_Assertion(self) -> None:
		"""An assertion drives nothing, it's no block."""
		diagram = BlockDiagramBuilder().Build(top(ConcurrentAssertStatement(read("a"))))

		self.assertEqual([], diagram.Blocks)
		self.assertEqual({}, nets(diagram))

	def test_NoProcesses(self) -> None:
		"""Without processes, the nets of the signals they use are marked."""
		diagram = BlockDiagramBuilder(processes=False).Build(top(
			instance("u1", ("Clock", read("a")), ("Data", InverseExpression(read("w"))), ("Value", read("v"))),
			assign("a", "Clock"),
			ProcessStatement(statements=[sequentialAssign("b", "v")])
		))

		self.assertEqual(["u1"], [block.Name for block in diagram.Blocks])
		self.assertEqual({"a": ["u1.Clock Reader"], "not w": ["u1.Data Reader"], "v": ["u1.Value Driver"]}, nets(diagram))
		self.assertEqual(["a", "not w"], [net.Name for net in diagram.Nets if net.HasHiddenDriver])
		self.assertEqual(["Clock", "v"], [net.Name for net in diagram.Nets if net.HasHiddenReader])

	def test_UndrawnStatements(self) -> None:
		"""A generate or block statement is warned about, and the nets of the signals it uses are marked."""
		inner =    IfGenerateStatement("g2", IfGenerateBranch(read("true"), statements=[
			ConcurrentAssertStatement(read("w")), instance("u2", ("Value", read("v")))
		]))
		generate = ForGenerateStatement(
			"g1", "i", SimpleRange(IntegerLiteral(0), IntegerLiteral(1), Direction.To), statements=[assign("a", "b"), inner]
		)
		block =    ConcurrentBlockStatement("b1", statements=[assign("c", "Clock")])
		with WarningCollector() as warnings:
			diagram = BlockDiagramBuilder().Build(top(
				generate, block, assign("LED", "a"), assign("b", "c"), assign("Pad", "v", "w")
			))

		self.assertEqual(
			[
				"Generate statement 'g1' of architecture 'Top(rtl)' isn't supported yet: it's not drawn.",
				"Block statement 'b1' of architecture 'Top(rtl)' isn't supported yet: it's not drawn.",
			],
			[str(warning) for warning in warnings]
		)
		for warning, statement in zip(warnings, (generate, block)):
			self.assertIsInstance(warning, UndrawnStatementWarning)
			self.assertIs(statement, warning.Element)

		self.assertEqual(["<=", "<=", "<="], [block.Name for block in diagram.Blocks])
		self.assertEqual({"a", "c", "v"}, {net.Name for net in diagram.Nets if net.HasHiddenDriver})
		self.assertEqual({"b", "Clock"}, {net.Name for net in diagram.Nets if net.HasHiddenReader})

	def test_UndrawnStatements_NoCollector(self) -> None:
		with self.assertRaises(UnhandledCriticalWarningError):
			BlockDiagramBuilder().Build(top(ConcurrentBlockStatement("b1", statements=[])))

	def _addArchitecture(self, architecture: Architecture, name: str, *statements: ConcurrentStatement) -> None:
		"""
		Add an architecture to entity ``Leaf`` of an analyzed design.

		:param architecture: The architecture instantiating the entity.
		:param name:         The added architecture's name.
		:param statements:   The added architecture's statements.
		"""
		document = Document(Path(f"leaf.{name}.vhdl"))
		document._AddDesignUnit(Architecture(name, EntitySymbol(SimpleName("Leaf")), statements=statements))
		library =  architecture.Parent
		library.Parent.AddDocument(document, library)
		library.Parent.Analyze()

	def test_Depth(self) -> None:
		"""With a depth, an instance contains its architecture, whose nets are connected to the instance's pins."""
		architecture = top(instance("u1", ("Clock", read("a")), ("Data", read("v")), ("Value", read("w"))))
		self._addArchitecture(architecture, "rtl", assign("Value", "Data"), assign("Pad", "Clock"))

		block = BlockDiagramBuilder().Build(architecture).Blocks[0]
		self.assertEqual("Leaf", block.UnitName)
		self.assertEqual([], block.Blocks)
		self.assertEqual([], block.Nets)

		diagram = BlockDiagramBuilder(depth=1).Build(architecture)
		block =   diagram.Blocks[0]
		self.assertIs(BlockKind.Entity, block.Kind)
		self.assertEqual("Leaf(rtl)", block.UnitName)
		self.assertEqual({"a": ["u1.Clock Reader"], "v": ["u1.Data Reader"], "w": ["u1.Value Driver"]}, nets(diagram))
		self.assertEqual(
			{
				"Clock": [".Clock Driver", "<=.Clock Reader"],
				"Data":  [".Data Driver", "<=.Data Reader"],
				"Value": [".Value Reader", "<=.Value Driver"],
				"Pad":   [".Pad Bidirectional", "<=.Pad Driver"],
			},
			nets(block)
		)

	def test_Depth_Elements(self) -> None:
		"""Each pin of a port, which is associated by elements, is connected to the port's net."""
		architecture = top(instance("u1", (element("Data", 0), read("a")), (element("Data", 1), read("b"))))
		self._addArchitecture(architecture, "rtl", assign("Value", "Data"))

		block = BlockDiagramBuilder(depth=1).Build(architecture).Blocks[0]
		self.assertEqual(
			[".Data(0) Driver Data(0)", ".Data(1) Driver Data(1)", "<=.Data Reader"], nets(block)["Data"]
		)

	def test_Depth_Architecture(self) -> None:
		"""The architecture analyzed last is taken, if the instantiation doesn't name one."""
		architecture = top(instance("u1"), instance("u2"))
		self._addArchitecture(architecture, "rtl", assign("Pad", "Clock"))
		self._addArchitecture(architecture, "sim", assign("Pad", "Clock"))
		architecture.Statements[1]._architecture = ArchitectureSymbol(SimpleName("rtl"))

		diagram = BlockDiagramBuilder(depth=1).Build(architecture)
		self.assertEqual(["Leaf(sim)", "Leaf(rtl)"], [block.UnitName for block in diagram.Blocks])

	def test_Depth_NoArchitecture(self) -> None:
		"""An instance, whose entity has no architecture in the design, is a block with pins only."""
		block = BlockDiagramBuilder(depth=1).Build(top(instance("u1"))).Blocks[0]

		self.assertEqual("Leaf", block.UnitName)
		self.assertEqual([], block.Blocks)

	def test_Formatter(self) -> None:
		"""The formatter writes subtypes and expressions."""
		diagram = BlockDiagramBuilder(lambda modelElement: "text").Build(top(
			instance("u1", ("Clock", CharacterLiteral("0")))
		))

		self.assertEqual({"text": ["u1.Clock Reader"]}, nets(diagram))
		self.assertEqual({"text"}, {pin.TypeLabel for pin in diagram.Pins})

	def test_Initializer_Errors(self) -> None:
		for arguments, exceptionType, message in (
			({"formatter": 5},    TypeError,  "Parameter 'formatter' is not callable."),
			({"depth": None},     ValueError, "Parameter 'depth' is None."),
			({"depth": 1.0},      TypeError,  "Parameter 'depth' is not of type 'int'."),
			({"depth": -1},       ValueError, "Parameter 'depth' is negative."),
			({"processes": None}, ValueError, "Parameter 'processes' is None."),
			({"processes": 1},    TypeError,  "Parameter 'processes' is not of type 'bool'."),
		):
			with self.subTest(arguments=arguments), self.assertRaises(exceptionType) as context:
				BlockDiagramBuilder(**arguments)

			self.assertEqual(message, str(context.exception))

		self.assertEqual(0, BlockDiagramBuilder().Depth)
		self.assertEqual(2, BlockDiagramBuilder(depth=2).Depth)
		self.assertTrue(BlockDiagramBuilder().Processes)
		self.assertFalse(BlockDiagramBuilder(processes=False).Processes)

	def test_Build_Errors(self) -> None:
		unlinked = Architecture("rtl", EntitySymbol(SimpleName("E")))
		for architecture, exceptionType, message in (
			(None,          ValueError, "is None."),
			(Entity("Top"), TypeError,  "is not of type 'Architecture'."),
			(unlinked,      ValueError, "isn't linked to its entity."),
		):
			with self.subTest(message=message), self.assertRaises(exceptionType) as context:
				BlockDiagramBuilder().Build(architecture)

			self.assertEqual(f"Parameter 'architecture' {message}", str(context.exception))


@skipUnless(pyGHDLIsUsable, "pyGHDL isn't installed, or doesn't import with this pyTooling and pyVHDLModel.")
class StopWatch(Testcase):  # pragma: no cover
	"""The StopWatch example, read by pyGHDL.dom."""

	_design: Design

	@classmethod
	def setUpClass(cls) -> None:
		cls._design = DesignConfiguration("StopWatch", STOPWATCH, {
			"lib_Utilities": [
				Path(f"{name}.vhdl") for name in ("Utilities.pkg", "Utilities.ctx", "Counter", "sync_Bits", "Debouncer")
			],
			"lib_StopWatch": [
				Path(f"{name}.vhdl") for name in (
					"StopWatch.pkg", "StopWatch.ctx", "seg7_Encoder", "seg7_Display", "StopWatch", "toplevel"
				)
			],
		}).Load()

	def test_Toplevel(self) -> None:
		architecture = self._design.Libraries["lib_stopwatch"].Entities["toplevel"].Architectures["rtl"]
		diagram =      BlockDiagramBuilder().Build(architecture)

		self.assertEqual(
			["<=", "deb", "<=", "<=", "<=", "<=", "sw", "display", "<=", "<="], [block.Name for block in diagram.Blocks]
		)
		self.assertEqual(
			["Clock", "Input(0)", "Input(1)", "Output(0)", "Output(1)"], [pin.Name for pin in diagram.Blocks[1].Pins]
		)
		self.assertEqual(
			{
				"NexysA7_SystemClock":         [
					".NexysA7_SystemClock Driver", "deb.Clock Reader", "<=.NexysA7_SystemClock Reader", "sw.Clock Reader",
					"display.Clock Reader"
				],
				"NexysA7_GPIO_Button_Reset_n": [
					".NexysA7_GPIO_Button_Reset_n Driver", "<=.NexysA7_GPIO_Button_Reset_n Reader"
				],
				"NexysA7_GPIO_Button":         [
					".NexysA7_GPIO_Button Driver", "deb.Input(1) Reader NexysA7_GPIO_Button(0)"
				],
				"NexysA7_GPIO_Seg7_Cathode_n": [
					".NexysA7_GPIO_Seg7_Cathode_n Reader", "<=.NexysA7_GPIO_Seg7_Cathode_n Driver"
				],
				"NexysA7_GPIO_Seg7_Anode_n":   [
					".NexysA7_GPIO_Seg7_Anode_n Reader", "<=.NexysA7_GPIO_Seg7_Anode_n Driver"
				],
				"Board_Reset":                 ["<=.Board_Reset Driver", "deb.Input(0) Reader"],
				"Deb_Reset":                   ["deb.Output(0) Driver", "<=.Deb_Reset Reader"],
				"Deb_Start":                   ["deb.Output(1) Driver", "<=.Deb_Start Reader", "<=.Deb_Start Reader"],
				"Reset":                       ["<=.Reset Driver", "sw.Reset Reader"],
				"Deb_Start_d":                 ["<=.Deb_Start_d Driver", "<=.Deb_Start_d Reader"],
				"Deb_Start_re":                ["<=.Deb_Start_re Driver", "<=.Deb_Start_re Reader"],
				"Start":                       ["<=.Start Driver", "sw.Start Reader"],
				"Digits":                      ["sw.Digits Driver", "display.DigitValues Reader"],
				"Cathode":                     ["display.Seg7_Segments Driver", "<=.Cathode Reader"],
				"Anode":                       ["display.Seg7_Selects Driver", "<=.Anode Reader"],
			},
			nets(diagram)
		)

	def test_Depth(self) -> None:
		"""``seg7_Display`` is instantiated by a component, and its encoder is one level deeper."""
		architecture = self._design.Libraries["lib_stopwatch"].Entities["toplevel"].Architectures["rtl"]
		for depth, expected in (
			(0, {"deb": [], "sw": [], "display": []}),
			(1, {"deb": [], "sw": ["TimeBaseCnt"], "display": ["enc"]}),
		):
			with self.subTest(depth=depth), WarningCollector():
				diagram = BlockDiagramBuilder(depth=depth, processes=False).Build(architecture)

				self.assertEqual(expected, {block.Name: [inner.Name for inner in block.Blocks] for block in diagram.Blocks})

		self.assertEqual(
			["seg7_Display(rtl)", "seg7_Encoder"], [diagram.Blocks[2].UnitName, diagram.Blocks[2].Blocks[0].UnitName]
		)
		self.assertEqual([".Seg7_Segments Reader", "enc.Seg7Code Driver"], nets(diagram.Blocks[2])["Seg7_Segments"])

	def test_StopWatch(self) -> None:
		"""The state machine's processes; the counters of the digits are in a generate statement."""
		architecture = self._design.Libraries["lib_stopwatch"].Entities["stopwatch"].Architectures["rtl"]
		with WarningCollector() as warnings:
			diagram = BlockDiagramBuilder().Build(architecture)

		self.assertEqual(
			["Generate statement 'genDigits' of architecture 'Stopwatch(rtl)' isn't supported yet: it's not drawn."],
			[str(warning) for warning in warnings]
		)
		self.assertEqual(
			{
				"Clock":      [".Clock Driver", "process.Clock Reader", "TimeBaseCnt.Clock Reader"],
				"Reset":      [".Reset Driver", "process.Reset Reader"],
				"Start":      [".Start Driver", "process.Start Reader"],
				"State":      ["process.State Driver", "process.State Reader"],
				"NextState":  ["process.NextState Reader", "process.NextState Driver"],
				"FSM_Reset":  ["process.FSM_Reset Driver", "TimeBaseCnt.Reset Reader"],
				"FSM_Enable": ["process.FSM_Enable Driver", "TimeBaseCnt.Enable Reader"],
				"Tick":       ["TimeBaseCnt.WrapAround Driver", "<=.Tick Reader"],
				"Overflows":  ["<=.Overflows Driver"],
			},
			nets(diagram)
		)
		self.assertEqual({"Digits", "Dots", "Overflows"}, {net.Name for net in diagram.Nets if net.HasHiddenDriver})
		self.assertEqual({"Clock", "FSM_Reset", "Overflows"}, {net.Name for net in diagram.Nets if net.HasHiddenReader})
