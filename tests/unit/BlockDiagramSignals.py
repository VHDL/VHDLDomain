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
Unit tests for finding the signals, which a statement of an architecture reads and drives.

The architectures are built by hand - no frontend needed - and analyzed by pyVHDLModel.
"""
from pathlib                         import Path
from typing                          import Iterable, Optional as Nullable

from pyTooling.Testing               import Testcase
from pyTooling.Warning               import WarningCollector

from pyVHDLModel                     import Design, Document
from pyVHDLModel.Association         import ParameterAssociationItem, PortAssociationItem
from pyVHDLModel.Base                import Direction, ExpressionUnion, Mode, ModelEntity, SimpleRange, WaveformElement
from pyVHDLModel.Concurrent          import ConcurrentProcedureCall, ConcurrentSimpleSignalAssignment, \
                                            ConcurrentStatement, EntityInstantiation, ProcessStatement
from pyVHDLModel.Declaration         import Alias
from pyVHDLModel.DesignUnit          import Architecture, Component, Entity
from pyVHDLModel.Expression          import IntegerLiteral, InverseExpression, SimpleAggregateElement
from pyVHDLModel.Interface           import ParameterSimpleSignalInterfaceItem, PortSimpleSignalInterfaceItem
from pyVHDLModel.Name                import AttributeName, IndexedName, Name, ParenthesisName, SelectedName, SimpleName
from pyVHDLModel.Object              import Signal, Variable
from pyVHDLModel.Sequential          import ForLoopStatement, SequentialProcedureCall, \
                                            SequentialSimpleSignalAssignment, SequentialVariableAssignment
from pyVHDLModel.Subprogram          import ProcedureDeclaration
from pyVHDLModel.Symbol              import AggregateSymbol, EntityInstantiationSymbol, EntitySymbol, \
                                            IndexedObjectOrFunctionCallSymbol, PossibleReference, SignalSymbol, \
                                            SimpleObjectOrFunctionCallSymbol, SimpleSubtypeSymbol, Symbol, \
                                            VariableSymbol

from VHDLDomain.BlockDiagram.Signals import SignalCollector, UnresolvedProcedureWarning


if __name__ == "__main__":  # pragma: no cover
	print("ERROR: you called a testcase declaration file as an executable module.")
	print("Use: 'python -m unitest <testcase module>'")
	exit(1)


def subtype(name: str = "bit") -> SimpleSubtypeSymbol:
	"""
	Create a subtype indication of a type mark.

	:param name: The type mark.
	:returns:    The subtype symbol.
	"""
	return SimpleSubtypeSymbol(SimpleName(name))


def port(name: str, mode: Mode, typeMark: str = "bit") -> PortSimpleSignalInterfaceItem:
	"""
	Create a port.

	:param name:     The port's name.
	:param mode:     The port's mode.
	:param typeMark: The type mark.
	:returns:        The port.
	"""
	return PortSimpleSignalInterfaceItem((name, ), mode, subtype(typeMark))


def element(name: str, index: int) -> IndexedName:
	"""
	Create the name of an element, ``<name>(<index>)``.

	:param name:  The name of the signal.
	:param index: The index.
	:returns:     The name.
	"""
	return IndexedName(SimpleName(name), [IntegerLiteral(index)])


def read(name: str | Name) -> SimpleObjectOrFunctionCallSymbol | IndexedObjectOrFunctionCallSymbol:
	"""
	Create an expression reading an object.

	:param name: The object's name; a string is a simple name.
	:returns:    The expression.
	"""
	if isinstance(name, str):
		return SimpleObjectOrFunctionCallSymbol(SimpleName(name))

	return IndexedObjectOrFunctionCallSymbol(name)


def assign(
	target:   str | Name,
	*sources: str | Name | ExpressionUnion,
	label:    Nullable[str] = None
) -> ConcurrentSimpleSignalAssignment:
	"""
	Create a concurrent signal assignment.

	:param target:  The target; a string is a simple name.
	:param sources: The expressions of the waveform; a name is read.
	:param label:   The statement's label.
	:returns:       The statement.
	"""
	return ConcurrentSimpleSignalAssignment(
		label, SignalSymbol(SimpleName(target) if isinstance(target, str) else target),
		[WaveformElement(read(source) if isinstance(source, (str, Name)) else source) for source in sources]
	)


def sequentialAssign(target: str, source: str) -> SequentialSimpleSignalAssignment:
	"""
	Create a sequential signal assignment of an object to a signal.

	:param target: The signal's name.
	:param source: The object's name.
	:returns:      The statement.
	"""
	return SequentialSimpleSignalAssignment(SignalSymbol(SimpleName(target)), [WaveformElement(read(source))])


def instance(label: str, *associations: tuple[Nullable[str | Name], ModelEntity]) -> EntityInstantiation:
	"""
	Create an instance of entity ``Leaf``.

	:param label:        The instance's label.
	:param associations: The formal - ``None`` for a positional association - and the actual of each association.
	:returns:            The statement.
	"""
	return EntityInstantiation(
		label, EntityInstantiationSymbol(SelectedName("Leaf", SimpleName("work"))),
		portAssociationItems=[
			PortAssociationItem(SimpleName(formal) if isinstance(formal, str) else formal, actual)
			for formal, actual in associations
		]
	)


def top(*statements: ConcurrentStatement, declaredItems: Iterable[ModelEntity] = ()) -> Architecture:
	"""
	Build and analyze a design of the entities ``Leaf``, ``Cell`` and ``Top``, and return the architecture ``Top(rtl)``.

	``Leaf`` has the ports ``Clock`` and ``Data`` (a vector) of mode ``in``, ``Value`` (a vector) of mode ``out`` and
	``Pad`` of mode ``inout``. ``Top`` has the ports ``Clock``, ``Button`` (a vector) of mode ``in``, ``LED`` of mode
	``out`` and ``Pad`` of mode ``inout``. The architecture declares the signals ``a``, ``b``, ``c`` and the vectors
	``v``, ``w``, and the component ``Cell`` with the ports ``Clock`` and ``Data``.

	:param statements:    The architecture's statements.
	:param declaredItems: The items declared in addition to the signals.
	:returns:             The architecture.
	"""
	design =   Design("Demo")
	document = Document(Path("top.vhdl"))
	design.LoadStdLibrary()
	for unit in (
		Entity("Leaf", portItems=[
			port("Clock", Mode.In), port("Data", Mode.In, "bit_vector"), port("Value", Mode.Out, "bit_vector"),
			port("Pad", Mode.InOut)
		]),
		Entity("Cell", portItems=[port("Clock", Mode.In), port("Data", Mode.In, "bit_vector")]),
		Entity("Top", portItems=[
			port("Clock", Mode.In), port("Button", Mode.In, "bit_vector"), port("LED", Mode.Out), port("Pad", Mode.InOut)
		]),
		architecture := Architecture(
			"rtl", EntitySymbol(SimpleName("Top")),
			declaredItems=[
				Signal(("a", "b", "c"), subtype()), Signal(("v", "w"), subtype("bit_vector")),
				Component("Cell", portItems=[port("Clock", Mode.In), port("Data", Mode.In, "bit_vector")]), *declaredItems
			],
			statements=statements
		)
	):
		document._AddDesignUnit(unit)

	design.AddDocument(document, design.GetLibrary("lib"))
	design.Analyze()

	return architecture


class Collector(Testcase):
	"""Tests of the signals a statement reads and drives."""

	def _uses(self, *statements: ConcurrentStatement, declaredItems: Iterable[ModelEntity] = ()) -> dict[str, str]:
		"""
		Collect the signals the statements of an architecture use.

		:param statements:    The statements.
		:param declaredItems: The items declared in addition to the signals.
		:returns:             Per signal, ``r`` for read, ``d`` for driven, ``rd`` for both.
		"""
		collector = SignalCollector()
		for statement in top(*statements, declaredItems=declaredItems).Statements:
			statement.Visit(collector)

		return {use.Identifier: f"{'r' if use.IsRead else ''}{'d' if use.IsDriven else ''}" for use in collector.Uses}

	def test_Assignment(self) -> None:
		self.assertEqual({"a": "d", "b": "r"}, self._uses(assign("a", "b")))

	def test_Port(self) -> None:
		"""A port is a signal."""
		self.assertEqual({"LED": "d", "Clock": "r"}, self._uses(assign("led", "CLOCK")))

	def test_ReadAndDriven(self) -> None:
		self.assertEqual({"a": "rd"}, self._uses(assign("a", InverseExpression(read("a")))))

	def test_Index(self) -> None:
		"""The index of a target is read."""
		target = IndexedName(SimpleName("v"), [read("a")])

		self.assertEqual({"v": "d", "a": "r", "w": "r"}, self._uses(assign(target, element("w", 1))))

	def test_AggregateTarget(self) -> None:
		statement = ConcurrentSimpleSignalAssignment(
			None, AggregateSymbol([SimpleAggregateElement(SignalSymbol(SimpleName(name))) for name in ("a", "b")]),
			[WaveformElement(read("v"))]
		)

		self.assertEqual({"a": "d", "b": "d", "v": "r"}, self._uses(statement))

	def test_Attribute(self) -> None:
		"""An attribute of the signal's type doesn't read the signal."""
		self.assertEqual({"a": "d"}, self._uses(assign("a", AttributeName("length", SimpleName("v")))))
		self.assertEqual({"a": "d", "b": "r"}, self._uses(assign("a", AttributeName("event", SimpleName("b")))))

	def test_Function(self) -> None:
		"""A function isn't a signal, its parameter is read."""
		self.assertEqual({"a": "d", "b": "r"}, self._uses(assign("a", ParenthesisName(SimpleName("f"), [read("b")]))))

	def test_Alias(self) -> None:
		"""An alias is the signal it names, also an alias of an alias."""
		anyReference = PossibleReference.Object
		aliases =      [
			Alias("x", Symbol(element("v", 0), anyReference)),
			Alias("y", Symbol(SimpleName("x"), anyReference))
		]

		self.assertEqual({"a": "d", "v": "r"}, self._uses(assign("a", "y"), declaredItems=aliases))

	def test_Process(self) -> None:
		"""A signal of the sensitivity list is read; a variable and a loop index hide a signal."""
		loop =    ForLoopStatement(
			"c", SimpleRange(IntegerLiteral(0), IntegerLiteral(1), Direction.To),
			[SequentialSimpleSignalAssignment(
				SignalSymbol(IndexedName(SimpleName("v"), [read("c")])), [WaveformElement(read("b"))]
			)]
		)
		process = ProcessStatement(
			declaredItems=[Variable(("b", ), subtype())],
			statements=[SequentialVariableAssignment(VariableSymbol(SimpleName("b")), read("a")), loop],
			sensitivityList=[SimpleName("Clock")]
		)

		self.assertEqual({"Clock": "r", "a": "r", "v": "d"}, self._uses(process))

	def test_ProcedureCall(self) -> None:
		"""The mode of a parameter decides, if the signal is read or driven."""
		procedure = ProcedureDeclaration("copy", parameterItems=[
			ParameterSimpleSignalInterfaceItem(("source", ), Mode.In, subtype()),
			ParameterSimpleSignalInterfaceItem(("target", ), Mode.Out, subtype()),
			ParameterSimpleSignalInterfaceItem(("both", ), Mode.InOut, subtype())
		])
		named =     ConcurrentProcedureCall(None, Symbol(SimpleName("copy"), PossibleReference.Procedure), [
			ParameterAssociationItem(SimpleName(formal), read(actual))
			for formal, actual in (("both", "a"), ("target", "b"), ("source", "c"))
		])
		expected =  {"a": "rd", "b": "d", "c": "r"}

		self.assertEqual(expected, self._uses(named, declaredItems=[procedure]))

	def test_ProcedureCall_Positional(self) -> None:
		procedure = ProcedureDeclaration("copy", parameterItems=[
			ParameterSimpleSignalInterfaceItem(("source", "enable"), Mode.In, subtype()),
			ParameterSimpleSignalInterfaceItem(("target", ), Mode.Out, subtype())
		])
		process =   ProcessStatement(statements=[
			SequentialProcedureCall(
				Symbol(SimpleName("copy"), PossibleReference.Procedure),
				[ParameterAssociationItem(None, read(name)) for name in ("a", "b", "c")]
			)
		])

		self.assertEqual({"a": "r", "b": "r", "c": "d"}, self._uses(process, declaredItems=[procedure]))

	def test_ProcedureCall_Unknown(self) -> None:
		"""An unknown procedure is warned about once per call."""
		call = ConcurrentProcedureCall(None, Symbol(SimpleName("copy"), PossibleReference.Procedure), [
			ParameterAssociationItem(None, read(name)) for name in ("a", "b")
		])
		with WarningCollector() as warnings:
			uses = self._uses(call)

		self.assertEqual({"a": "r", "b": "r"}, uses)
		self.assertEqual(1, len(warnings))
		self.assertIsInstance(warnings[0], UnresolvedProcedureWarning)
		self.assertIs(call, warnings[0].Element)
		self.assertEqual(
			"Procedure 'copy' isn't found: the signals it is called with are drawn as read.", str(warnings[0])
		)
