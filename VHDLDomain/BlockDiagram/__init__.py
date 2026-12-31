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
A data model of a block diagram, independent of the format drawing it.

A block diagram shows the inside of an architecture: a :class:`Block` for each instance, process and concurrent
assignment, and a :class:`Net` for each signal connecting them. A block is an
:class:`~VHDLDomain.Symbol.InterfaceSymbol`, so its pins are the pins of an interface symbol. The outermost block is the
architecture itself: it contains the other blocks and the nets, and its pins are the entity's ports.

:class:`~VHDLDomain.BlockDiagram.VHDL.BlockDiagramBuilder` fills the model from an architecture of pyVHDLModel:

.. code-block:: python

   from VHDLDomain.BlockDiagram.VHDL import BlockDiagramBuilder

   diagram = BlockDiagramBuilder().Build(architecture)
   for net in diagram.Nets:
     print(net.Name, [connection.Pin.Name for connection in net.Connections])
"""
from __future__            import annotations

from enum                  import Enum
from typing                import ClassVar, Optional as Nullable

from pyTooling.Common      import getFullyQualifiedName
from pyTooling.Decorators  import export, readonly

from VHDLDomain.Symbol     import Element, InterfaceSymbol, Pin


_Pin = Pin  # A field annotation of class Pin, where the class has a property 'Pin'.


@export
class BlockKind(Enum):
	"""What a block of a block diagram represents."""

	Architecture =  0  #: An architecture with its blocks and nets.
	Entity =        1  #: An instance of an entity.
	Component =     2  #: An instance of a component.
	Configuration = 3  #: An instance of a configuration.
	Process =       4  #: A process.
	Assignment =    5  #: A concurrent signal assignment, or an expression as actual of a port.
	ProcedureCall = 6  #: A concurrent procedure call.


@export
class ConnectionKind(Enum):
	"""
	What a pin does to the net it is connected to.

	It's seen from inside the diagram: a pin of the diagram itself for an input port drives its net.
	"""

	Driver =        0  #: The pin drives the net.
	Reader =        1  #: The pin reads the net.
	Bidirectional = 2  #: The pin drives and reads the net.

	@readonly
	def Drives(self) -> bool:
		"""
		Check if a pin of this kind drives its net.

		:returns: ``True``, if the pin drives the net, also if it reads the net, too.
		"""
		return self is not ConnectionKind.Reader

	@readonly
	def Reads(self) -> bool:
		"""
		Check if a pin of this kind reads its net.

		:returns: ``True``, if the pin reads the net, also if it drives the net, too.
		"""
		return self is not ConnectionKind.Driver


@export
class Block(InterfaceSymbol):
	"""
	A block of a block diagram: a named box with pins, which may contain blocks and nets.

	A block without a containing block is the diagram. The contained blocks and nets are created with this block as
	parent; they append themselves in creation order.
	"""

	_parent:    Nullable[Block]  #: The block containing this block, or ``None`` for the diagram.
	_kind:      BlockKind        #: What the block represents.
	_unitName:  Nullable[str]    #: Name of the instantiated unit or the called procedure, or ``None``.
	_blocks:    list[Block]      #: The blocks in this block, in declaration order.
	_nets:      list[Net]        #: The nets in this block, in the order of their signals.

	def __init__(
		self,
		name:     str,
		kind:     BlockKind,
		unitName: Nullable[str] = None,
		*,
		parent:   Nullable[Block] = None
	) -> None:
		"""
		Initializes a block without pins, blocks and nets, and appends it to the block containing it.

		:param name:        Name of the block, e.g. an instance's label.
		:param kind:        What the block represents.
		:param unitName:    Optional, name of the instantiated unit or the called procedure. Default: ``None``.
		:param parent:      Optional, the block containing this block. Default: ``None``, the block is a diagram.
		:raises ValueError: If parameter 'name' is None.
		:raises TypeError:  If parameter 'name' is not of type :class:`str`.
		:raises ValueError: If parameter 'name' is empty.
		:raises ValueError: If parameter 'kind' is None.
		:raises TypeError:  If parameter 'kind' is not of type :class:`BlockKind`.
		:raises TypeError:  If parameter 'unitName' is not of type :class:`str`.
		:raises TypeError:  If parameter 'parent' is not of type :class:`Block`.
		"""
		super().__init__(name)

		if kind is None:
			raise ValueError("Parameter 'kind' is None.")
		elif not isinstance(kind, BlockKind):
			ex = TypeError("Parameter 'kind' is not of type 'BlockKind'.")
			ex.add_note(f"Got type '{getFullyQualifiedName(kind)}'.")
			raise ex

		if unitName is not None and not isinstance(unitName, str):
			ex = TypeError("Parameter 'unitName' is not of type 'str'.")
			ex.add_note(f"Got type '{getFullyQualifiedName(unitName)}'.")
			raise ex

		if parent is not None and not isinstance(parent, Block):
			ex = TypeError("Parameter 'parent' is not of type 'Block'.")
			ex.add_note(f"Got type '{getFullyQualifiedName(parent)}'.")
			raise ex

		self._parent =   parent
		self._kind =     kind
		self._unitName = unitName
		self._blocks =   []
		self._nets =     []

		if parent is not None:
			parent._blocks.append(self)

	@readonly
	def Parent(self) -> Nullable[Block]:
		"""
		Read-only property to access the block containing this block (:attr:`_parent`).

		:returns: The containing block, or ``None`` for the diagram.
		"""
		return self._parent

	@readonly
	def Kind(self) -> BlockKind:
		"""
		Read-only property to access what the block represents (:attr:`_kind`).

		:returns: The block's kind.
		"""
		return self._kind

	@readonly
	def UnitName(self) -> Nullable[str]:
		"""
		Read-only property to access the name of the instantiated unit or the called procedure (:attr:`_unitName`).

		:returns: The unit's or procedure's name, or ``None``, if the block is neither an instance nor a procedure call.
		"""
		return self._unitName

	@readonly
	def Pins(self) -> tuple[Pin, ...]:
		"""
		Read-only property to return the pins of all pin groups.

		:returns: A tuple containing the pins, in declaration order.
		"""
		return tuple(pin for group in self._pinGroups for pin in group._pins)

	@readonly
	def Blocks(self) -> list[Block]:
		"""
		Read-only property to access the blocks in this block (:attr:`_blocks`).

		:returns: List of blocks, in declaration order.
		"""
		return self._blocks

	@readonly
	def Nets(self) -> list[Net]:
		"""
		Read-only property to access the nets in this block (:attr:`_nets`).

		:returns: List of nets, in the order the signals are used.
		"""
		return self._nets


@export
class Net(Element[Block]):
	"""
	A net of a block diagram: a signal and the pins connected to it.

	A constant value or an expression without signals, which is the actual of an input port, is a net without driver,
	named by its VHDL source text.
	"""

	_PARENT_TYPE: ClassVar[tuple[type, ...]] = (Block, )  #: A net is in a block.

	_name:            str               #: Name of the signal, or a constant value as written.
	_isBus:           bool              #: ``True``, if the signal carries several bits.
	_hasHiddenDriver: bool              #: ``True``, if a statement, which isn't in the diagram, drives the signal.
	_hasHiddenReader: bool              #: ``True``, if a statement, which isn't in the diagram, reads the signal.
	_connections:     list[Connection]  #: The connections to pins, in the order they are created.

	def __init__(
		self,
		name:            str,
		isBus:           bool = False,
		hasHiddenDriver: bool = False,
		hasHiddenReader: bool = False,
		*,
		parent:          Block
	) -> None:
		"""
		Initializes a net without connections, and appends it to its block.

		:param name:            Name of the signal, or a constant value as written.
		:param isBus:           Optional, ``True`` if the signal carries several bits. Default: ``False``.
		:param hasHiddenDriver: Optional, ``True`` if a statement, which isn't in the diagram, drives the signal. Default:
		                        ``False``.
		:param hasHiddenReader: Optional, ``True`` if a statement, which isn't in the diagram, reads the signal. Default:
		                        ``False``.
		:param parent:          The block containing the net.
		:raises ValueError:     If parameter 'name' is None.
		:raises TypeError:      If parameter 'name' is not of type :class:`str`.
		:raises ValueError:     If parameter 'name' is empty.
		:raises ValueError:     If parameter 'isBus' is None.
		:raises TypeError:      If parameter 'isBus' is not of type :class:`bool`.
		:raises ValueError:     If parameter 'hasHiddenDriver' is None.
		:raises TypeError:      If parameter 'hasHiddenDriver' is not of type :class:`bool`.
		:raises ValueError:     If parameter 'hasHiddenReader' is None.
		:raises TypeError:      If parameter 'hasHiddenReader' is not of type :class:`bool`.
		:raises ValueError:     If parameter 'parent' is None.
		:raises TypeError:      If parameter 'parent' is not of type :class:`Block`.
		"""
		super().__init__(parent=parent)

		if name is None:
			raise ValueError("Parameter 'name' is None.")
		elif not isinstance(name, str):
			ex = TypeError("Parameter 'name' is not of type 'str'.")
			ex.add_note(f"Got type '{getFullyQualifiedName(name)}'.")
			raise ex
		elif name == "":
			raise ValueError("Parameter 'name' is empty.")

		for flagName, flag in (
			("isBus",           isBus),
			("hasHiddenDriver", hasHiddenDriver),
			("hasHiddenReader", hasHiddenReader)
		):
			if flag is None:
				raise ValueError(f"Parameter '{flagName}' is None.")
			elif not isinstance(flag, bool):
				ex = TypeError(f"Parameter '{flagName}' is not of type 'bool'.")
				ex.add_note(f"Got type '{getFullyQualifiedName(flag)}'.")
				raise ex

		self._name =            name
		self._isBus =           isBus
		self._hasHiddenDriver = hasHiddenDriver
		self._hasHiddenReader = hasHiddenReader
		self._connections =     []
		parent._nets.append(self)

	@readonly
	def Name(self) -> str:
		"""
		Read-only property to access the signal's name (:attr:`_name`).

		:returns: Name of the signal, or a constant value as written.
		"""
		return self._name

	@readonly
	def IsBus(self) -> bool:
		"""
		Check if the signal carries several bits (:attr:`_isBus`).

		:returns: ``True``, if the net is a bus.
		"""
		return self._isBus

	@readonly
	def HasHiddenDriver(self) -> bool:
		"""
		Check if a statement, which isn't in the diagram, drives the signal (:attr:`_hasHiddenDriver`).

		:returns: ``True``, if the signal has a driver, which isn't in the diagram.
		"""
		return self._hasHiddenDriver

	@readonly
	def HasHiddenReader(self) -> bool:
		"""
		Check if a statement, which isn't in the diagram, reads the signal (:attr:`_hasHiddenReader`).

		:returns: ``True``, if the signal has a reader, which isn't in the diagram.
		"""
		return self._hasHiddenReader

	@readonly
	def Connections(self) -> list[Connection]:
		"""
		Read-only property to access the connections to pins (:attr:`_connections`).

		:returns: List of connections, in the order they are created.
		"""
		return self._connections

	@readonly
	def Drivers(self) -> tuple[Connection, ...]:
		"""
		Read-only property to return the connections driving the net.

		:returns: A tuple containing the driving connections, the bidirectional ones included.
		"""
		return tuple(connection for connection in self._connections if connection._kind.Drives)

	@readonly
	def Readers(self) -> tuple[Connection, ...]:
		"""
		Read-only property to return the connections reading the net.

		:returns: A tuple containing the reading connections, the bidirectional ones included.
		"""
		return tuple(connection for connection in self._connections if connection._kind.Reads)


@export
class Connection(Element[Net]):
	"""
	A connection of a net to a pin.

	If the pin is connected to a part of the signal only, or by a conversion, :attr:`Actual` holds the actual as written,
	e.g. ``Button(0)`` or ``unsigned(Count)``.
	"""

	_PARENT_TYPE: ClassVar[tuple[type, ...]] = (Net, )  #: A connection is in a net.

	_pin:    _Pin            #: The connected pin.
	_kind:   ConnectionKind  #: What the pin does to the net.
	_actual: Nullable[str]   #: The actual as written, or ``None`` for the whole signal.

	def __init__(self, pin: _Pin, kind: ConnectionKind, actual: Nullable[str] = None, *, parent: Net) -> None:
		"""
		Initializes a connection, and appends it to its net.

		:param pin:         The connected pin.
		:param kind:        What the pin does to the net.
		:param actual:      Optional, the actual as written, if it isn't the whole signal. Default: ``None``.
		:param parent:      The net the pin is connected to.
		:raises ValueError: If parameter 'pin' is None.
		:raises TypeError:  If parameter 'pin' is not of type :class:`~VHDLDomain.Symbol.Pin`.
		:raises ValueError: If parameter 'kind' is None.
		:raises TypeError:  If parameter 'kind' is not of type :class:`ConnectionKind`.
		:raises TypeError:  If parameter 'actual' is not of type :class:`str`.
		:raises ValueError: If parameter 'parent' is None.
		:raises TypeError:  If parameter 'parent' is not of type :class:`Net`.
		"""
		super().__init__(parent=parent)

		if pin is None:
			raise ValueError("Parameter 'pin' is None.")
		elif not isinstance(pin, Pin):
			ex = TypeError("Parameter 'pin' is not of type 'Pin'.")
			ex.add_note(f"Got type '{getFullyQualifiedName(pin)}'.")
			raise ex

		if kind is None:
			raise ValueError("Parameter 'kind' is None.")
		elif not isinstance(kind, ConnectionKind):
			ex = TypeError("Parameter 'kind' is not of type 'ConnectionKind'.")
			ex.add_note(f"Got type '{getFullyQualifiedName(kind)}'.")
			raise ex

		if actual is not None and not isinstance(actual, str):
			ex = TypeError("Parameter 'actual' is not of type 'str'.")
			ex.add_note(f"Got type '{getFullyQualifiedName(actual)}'.")
			raise ex

		self._pin =    pin
		self._kind =   kind
		self._actual = actual
		parent._connections.append(self)

	@readonly
	def Pin(self) -> _Pin:
		"""
		Read-only property to access the connected pin (:attr:`_pin`).

		:returns: The pin.
		"""
		return self._pin

	@readonly
	def Kind(self) -> ConnectionKind:
		"""
		Read-only property to access what the pin does to the net (:attr:`_kind`).

		:returns: The connection's kind.
		"""
		return self._kind

	@readonly
	def Actual(self) -> Nullable[str]:
		"""
		Read-only property to access the actual as written (:attr:`_actual`).

		:returns: The actual, or ``None``, if the pin is connected to the whole signal.
		"""
		return self._actual
