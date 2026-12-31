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
"""Unit tests for the data model of a block diagram."""
from typing                  import Any

from pyTooling.Testing       import Testcase

from VHDLDomain.BlockDiagram import Block, BlockKind, Connection, ConnectionKind, Net
from VHDLDomain.Symbol       import InterfaceSymbol, Pin, PinGroup, PinSide


if __name__ == "__main__":  # pragma: no cover
	print("ERROR: you called a testcase declaration file as an executable module.")
	print("Use: 'python -m unitest <testcase module>'")
	exit(1)


class CheckedTestcase(Testcase):
	"""A testcase checking the exceptions of an initializer's parameters."""

	def _assertRaises(
		self,
		exceptionType: type[Exception],
		message:       str,
		note:          str,
		cls:           type,
		*args:         Any,
		**kwargs:      Any
	) -> None:
		"""
		Create an object, and check the exception it raises.

		:param exceptionType: Type of the exception.
		:param message:       The exception's message.
		:param note:          The exception's note, or an empty string for none.
		:param cls:           The object's class.
		:param args:          Positional arguments of the initializer.
		:param kwargs:        Named arguments of the initializer.
		"""
		with self.subTest(message=message), self.assertRaises(exceptionType) as context:
			cls(*args, **kwargs)

		self.assertEqual(message, str(context.exception))
		self.assertEqual([] if note == "" else [note], getattr(context.exception, "__notes__", []))


class Kinds(Testcase):
	def test_ConnectionKind(self) -> None:
		for kind, drives, reads in (
			(ConnectionKind.Driver,        True,  False),
			(ConnectionKind.Reader,        False, True),
			(ConnectionKind.Bidirectional, True,  True),
		):
			with self.subTest(kind=kind.name):
				self.assertIs(drives, kind.Drives)
				self.assertIs(reads, kind.Reads)


class Blocks(CheckedTestcase):
	def test_Diagram(self) -> None:
		diagram = Block("Counter(rtl)", BlockKind.Architecture)

		self.assertIsInstance(diagram, InterfaceSymbol)
		self.assertEqual("Counter(rtl)", diagram.Name)
		self.assertIs(BlockKind.Architecture, diagram.Kind)
		self.assertIsNone(diagram.UnitName)
		self.assertIsNone(diagram.Parent)
		self.assertEqual((), diagram.Pins)
		self.assertEqual([], diagram.Blocks)
		self.assertEqual([], diagram.Nets)

	def test_Instance(self) -> None:
		diagram =  Block("Top(rtl)", BlockKind.Architecture)
		instance = Block("cnt", BlockKind.Entity, "Counter", parent=diagram)

		self.assertIs(diagram, instance.Parent)
		self.assertIs(BlockKind.Entity, instance.Kind)
		self.assertEqual("Counter", instance.UnitName)
		self.assertEqual([instance], diagram.Blocks)

	def test_Pins(self) -> None:
		"""The pins of every group are listed, in the order of the groups."""
		block =  Block("cnt", BlockKind.Entity)
		first =  PinGroup(parent=block)
		second = PinGroup("Out", parent=block)
		value =  Pin("Value", "bit", PinSide.Right, parent=second)
		clock =  Pin("Clock", "bit", PinSide.Left, parent=first)

		self.assertEqual((clock, value), block.Pins)

	def test_Errors(self) -> None:
		diagram = Block("Top(rtl)", BlockKind.Architecture)

		self._assertRaises(ValueError, "Parameter 'name' is None.", "", Block, None, BlockKind.Process)
		self._assertRaises(
			TypeError, "Parameter 'name' is not of type 'str'.", "Got type 'int'.", Block, 5, BlockKind.Process
		)
		self._assertRaises(ValueError, "Parameter 'name' is empty.", "", Block, "", BlockKind.Process)
		self._assertRaises(ValueError, "Parameter 'kind' is None.", "", Block, "p", None)
		self._assertRaises(
			TypeError, "Parameter 'kind' is not of type 'BlockKind'.", "Got type 'str'.", Block, "p", "process"
		)
		self._assertRaises(
			TypeError, "Parameter 'unitName' is not of type 'str'.", "Got type 'int'.", Block, "p", BlockKind.Entity, 5
		)
		self._assertRaises(
			TypeError, "Parameter 'parent' is not of type 'Block'.", "Got type 'VHDLDomain.Symbol.InterfaceSymbol'.",
			Block, "p", BlockKind.Process, parent=InterfaceSymbol("s")
		)
		self.assertEqual([], diagram.Blocks)


class Nets(CheckedTestcase):
	def test_Net(self) -> None:
		diagram = Block("Top(rtl)", BlockKind.Architecture)
		net =     Net("Tick", parent=diagram)

		self.assertEqual("Tick", net.Name)
		self.assertIs(diagram, net.Parent)
		self.assertFalse(net.IsBus)
		self.assertFalse(net.HasHiddenDriver)
		self.assertFalse(net.HasHiddenReader)
		self.assertEqual([], net.Connections)
		self.assertEqual((), net.Drivers)
		self.assertEqual((), net.Readers)
		self.assertEqual([net], diagram.Nets)

	def test_Flags(self) -> None:
		diagram = Block("Top(rtl)", BlockKind.Architecture)
		for name in ("isBus", "hasHiddenDriver", "hasHiddenReader"):
			with self.subTest(name=name):
				net = Net("Tick", **{name: True}, parent=diagram)

				self.assertEqual(
					{name: True},
					{
						flag: value for flag, value in (
							("isBus",           net.IsBus),
							("hasHiddenDriver", net.HasHiddenDriver),
							("hasHiddenReader", net.HasHiddenReader)
						) if value
					}
				)

	def test_Errors(self) -> None:
		diagram = Block("Top(rtl)", BlockKind.Architecture)

		self._assertRaises(ValueError, "Parameter 'name' is None.", "", Net, None, parent=diagram)
		self._assertRaises(TypeError, "Parameter 'name' is not of type 'str'.", "Got type 'int'.", Net, 5, parent=diagram)
		self._assertRaises(ValueError, "Parameter 'name' is empty.", "", Net, "", parent=diagram)
		for name in ("isBus", "hasHiddenDriver", "hasHiddenReader"):
			self._assertRaises(ValueError, f"Parameter '{name}' is None.", "", Net, "n", **{name: None}, parent=diagram)
			self._assertRaises(
				TypeError, f"Parameter '{name}' is not of type 'bool'.", "Got type 'int'.",
				Net, "n", **{name: 1}, parent=diagram
			)

		self._assertRaises(ValueError, "Parameter 'parent' is None.", "", Net, "n", parent=None)
		self._assertRaises(TypeError, "Parameter 'parent' is not of type 'Block'.", "Got type 'str'.", Net, "n", parent="d")
		self.assertEqual([], diagram.Nets)


class Connections(CheckedTestcase):
	_net: Net
	_pin: Pin

	def setUp(self) -> None:
		diagram =   Block("Top(rtl)", BlockKind.Architecture)
		instance =  Block("cnt", BlockKind.Entity, parent=diagram)
		self._net = Net("Tick", parent=diagram)
		self._pin = Pin("Enable", "bit", PinSide.Left, parent=PinGroup(parent=instance))

	def test_Connection(self) -> None:
		connection = Connection(self._pin, ConnectionKind.Reader, "Tick(0)", parent=self._net)

		self.assertIs(self._pin, connection.Pin)
		self.assertIs(ConnectionKind.Reader, connection.Kind)
		self.assertEqual("Tick(0)", connection.Actual)
		self.assertIs(self._net, connection.Parent)
		self.assertEqual([connection], self._net.Connections)

	def test_DriversAndReaders(self) -> None:
		"""A bidirectional connection is a driver and a reader."""
		reader =        Connection(self._pin, ConnectionKind.Reader, parent=self._net)
		bidirectional = Connection(self._pin, ConnectionKind.Bidirectional, parent=self._net)
		driver =        Connection(self._pin, ConnectionKind.Driver, parent=self._net)

		self.assertIsNone(reader.Actual)
		self.assertEqual([reader, bidirectional, driver], self._net.Connections)
		self.assertEqual((bidirectional, driver), self._net.Drivers)
		self.assertEqual((reader, bidirectional), self._net.Readers)

	def test_Errors(self) -> None:
		net =    self._net
		pin =    self._pin
		reader = ConnectionKind.Reader

		self._assertRaises(ValueError, "Parameter 'pin' is None.", "", Connection, None, reader, parent=net)
		self._assertRaises(
			TypeError, "Parameter 'pin' is not of type 'Pin'.", "Got type 'str'.", Connection, "p", reader, parent=net
		)
		self._assertRaises(ValueError, "Parameter 'kind' is None.", "", Connection, pin, None, parent=net)
		self._assertRaises(
			TypeError, "Parameter 'kind' is not of type 'ConnectionKind'.", "Got type 'int'.", Connection, pin, 1, parent=net
		)
		self._assertRaises(
			TypeError, "Parameter 'actual' is not of type 'str'.", "Got type 'int'.", Connection, pin, reader, 1, parent=net
		)
		self._assertRaises(ValueError, "Parameter 'parent' is None.", "", Connection, pin, reader, parent=None)
		self._assertRaises(
			TypeError, "Parameter 'parent' is not of type 'Net'.", "Got type 'VHDLDomain.BlockDiagram.Block'.",
			Connection, pin, reader, parent=net.Parent
		)
		self.assertEqual([], net.Connections)
