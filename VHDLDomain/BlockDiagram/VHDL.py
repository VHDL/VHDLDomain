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
Conversion of an architecture, as modelled by pyVHDLModel, into a block diagram.

Each statement of the architecture becomes a block, each signal a net:

* An instance has the pins of the interface symbol (see :mod:`VHDLDomain.Symbol.VHDL`) of the instantiated entity or
  component. A port, whose elements are associated individually, has a pin per associated element, e.g. ``Input(0)`` and
  ``Input(1)``, because each of them is connected to another signal.
* A process, a concurrent signal assignment and a concurrent procedure call have a pin on the left edge per signal they
  read, and on the right edge per signal they drive, also if they read it, too (see
  :mod:`VHDLDomain.BlockDiagram.Signals`). No logic is inferred from the statements.
* With a depth, the block of an instance contains the blocks and nets of its architecture.
* An expression with signals as actual of an input port becomes a block, as IEEE Std 1076-2008, 6.5.6.3 defines it as a
  concurrent signal assignment. An expression without signals becomes a net without driver, named by the expression.

An assertion drives no signal, so it isn't converted. Generate and block statements aren't supported yet: each one is
reported by an :exc:`UndrawnStatementWarning`, and the nets of the signals it uses are marked
(:attr:`~VHDLDomain.BlockDiagram.Net.HasHiddenDriver`, :attr:`~VHDLDomain.BlockDiagram.Net.HasHiddenReader`).
"""
from __future__                      import annotations

from typing                          import Callable, Generator, Iterable, Optional as Nullable, TypeAlias

from pyTooling.Common                import getFullyQualifiedName
from pyTooling.Decorators            import export, readonly
from pyTooling.MetaClasses           import ExtendedType
from pyTooling.Warning               import WarningCollector

from pyVHDLModel.Association         import PortAssociationItem
from pyVHDLModel.Base                import ModelEntity
from pyVHDLModel.Concurrent          import CaseGenerateStatement, ComponentInstantiation, ConcurrentAssertStatement, \
                                            ConcurrentBlockStatement, ConcurrentProcedureCall, \
                                            ConcurrentSignalAssignment, ConcurrentStatement, \
                                            ConcurrentStatementsMixin, ConfigurationInstantiation, \
                                            EntityInstantiation, ForGenerateStatement, GenerateStatement, \
                                            IfGenerateStatement, Instantiation, ProcessStatement
from pyVHDLModel.DesignUnit          import Architecture, Component, Entity
from pyVHDLModel.Formatting.VHDL     import VHDLWriter
from pyVHDLModel.Name                import AttributeName, Name, OpenName, ParenthesisName, SimpleName, SlicedName
from pyVHDLModel.Object              import Signal
from pyVHDLModel.Symbol              import Symbol

from VHDLDomain.BlockDiagram         import Block, BlockKind, Connection, ConnectionKind, Net
from VHDLDomain.BlockDiagram.Signals import BlockDiagramWarning, SignalCollector, SignalUse, connectionKind, \
                                            formalName, instantiatedUnit, procedureName
from VHDLDomain.Symbol               import Pin, PinGroup, PinSide
from VHDLDomain.Symbol.VHDL          import VHDLConverter


_PortPins: TypeAlias = dict[str, list[tuple[Pin, Nullable[str]]]]
"""
The pins of an instance by port:

* Key: the port's normalized identifier.
* Value: a list of 2-tuples consisting of:

  * The pin.
  * The formal as written, e.g. ``Data(3)``, or ``None``, if the pin is the whole port.
"""


@export
class UndrawnStatementWarning(BlockDiagramWarning):
	"""
	A statement of a kind, which isn't supported yet, isn't in the block diagram.

	.. important::

	   As a critical warning, it must be collected by a :class:`~pyTooling.Warning.WarningCollector` up the
	   call-hierarchy, otherwise :exc:`~pyTooling.Warning.UnhandledCriticalWarningError` is raised.
	"""


@export
class UnresolvedUnitWarning(BlockDiagramWarning):
	"""
	An instantiated unit isn't resolved, so the sides of the instance's pins are unknown.

	.. important::

	   As a critical warning, it must be collected by a :class:`~pyTooling.Warning.WarningCollector` up the
	   call-hierarchy, otherwise :exc:`~pyTooling.Warning.UnhandledCriticalWarningError` is raised.
	"""


@export
class UnsupportedActualWarning(BlockDiagramWarning):
	"""
	The actual of an output port isn't a signal the block diagram knows, so the pin isn't connected.

	.. important::

	   As a critical warning, it must be collected by a :class:`~pyTooling.Warning.WarningCollector` up the
	   call-hierarchy, otherwise :exc:`~pyTooling.Warning.UnhandledCriticalWarningError` is raised.
	"""


@export
class BlockDiagramBuilder(metaclass=ExtendedType, slots=True):
	"""
	Builds the block diagram of an architecture.

	The design is analyzed before, so an instance knows its entity or component. pyVHDLModel doesn't resolve the instance
	of a configuration yet: it is reported by an :exc:`UnresolvedUnitWarning`.
	"""

	_converter: VHDLConverter            #: Converts a port into a pin.
	_formatter: Callable[[object], str]  #: Writes a model element - a subtype, an expression - as VHDL source text.
	_depth:     int                      #: Number of levels, in which the instances contain their architecture.
	_processes: bool                     #: ``True``, if processes and concurrent assignments are blocks.

	def __init__(
		self,
		formatter: Nullable[Callable[[object], str]] = None,
		*,
		depth:     int = 0,
		processes: bool = True
	) -> None:
		"""
		Initializes a builder of block diagrams.

		:param formatter:   Optional, a function writing a model element as VHDL source text. Default: the
		                    :meth:`~pyVHDLModel.Formatting.VHDL.VHDLWriter.Format` method of a
		                    :class:`~pyVHDLModel.Formatting.VHDL.VHDLWriter`.
		:param depth:       Optional, number of levels, in which the block of an instance contains the blocks and nets of
		                    its architecture. Default: ``0``, an instance is a block with pins only.
		:param processes:   Optional, ``False`` to leave out processes, concurrent signal assignments and concurrent
		                    procedure calls, so the diagram shows the instances only. Default: ``True``.
		:raises TypeError:  If parameter 'formatter' is not callable.
		:raises ValueError: If parameter 'depth' is None.
		:raises TypeError:  If parameter 'depth' is not of type :class:`int`.
		:raises ValueError: If parameter 'depth' is negative.
		:raises ValueError: If parameter 'processes' is None.
		:raises TypeError:  If parameter 'processes' is not of type :class:`bool`.
		"""
		super().__init__()

		if formatter is not None and not callable(formatter):
			ex = TypeError("Parameter 'formatter' is not callable.")
			ex.add_note(f"Got type '{getFullyQualifiedName(formatter)}'.")
			raise ex

		if depth is None:
			raise ValueError("Parameter 'depth' is None.")
		elif not isinstance(depth, int):
			ex = TypeError("Parameter 'depth' is not of type 'int'.")
			ex.add_note(f"Got type '{getFullyQualifiedName(depth)}'.")
			raise ex
		elif depth < 0:
			ex = ValueError("Parameter 'depth' is negative.")
			ex.add_note(f"Got value '{depth}'.")
			raise ex

		if processes is None:
			raise ValueError("Parameter 'processes' is None.")
		elif not isinstance(processes, bool):
			ex = TypeError("Parameter 'processes' is not of type 'bool'.")
			ex.add_note(f"Got type '{getFullyQualifiedName(processes)}'.")
			raise ex

		self._formatter = VHDLWriter().Format if formatter is None else formatter  # type: ignore[assignment]
		self._converter = VHDLConverter(self._formatter)
		self._depth =     depth
		self._processes = processes

	@readonly
	def Depth(self) -> int:
		"""
		Read-only property to access the number of levels, in which the instances contain their architecture
		(:attr:`_depth`).

		:returns: The number of levels.
		"""
		return self._depth

	@readonly
	def Processes(self) -> bool:
		"""
		Check if processes and concurrent assignments are blocks (:attr:`_processes`).

		:returns: ``True``, if they are blocks; ``False``, if they are left out.
		"""
		return self._processes

	def Build(self, architecture: Architecture) -> Block:
		"""
		Build the block diagram of an architecture.

		:param architecture:                   The architecture of an analyzed design.
		:returns:                              The diagram: a block, whose pins are the entity's ports.
		:raises ValueError:                    If parameter 'architecture' is None.
		:raises TypeError:                     If parameter 'architecture' is not of type
		                                       :class:`~pyVHDLModel.DesignUnit.Architecture`.
		:raises ValueError:                    If parameter 'architecture' isn't linked to its entity. |br|
		                                       Analyze the design before.
		:raises UnhandledCriticalWarningError: If something isn't converted, and no
		                                       :class:`~pyTooling.Warning.WarningCollector` collects the
		                                       :exc:`BlockDiagramWarning`.
		"""
		if architecture is None:
			raise ValueError("Parameter 'architecture' is None.")
		elif not isinstance(architecture, Architecture):
			ex = TypeError("Parameter 'architecture' is not of type 'Architecture'.")
			ex.add_note(f"Got type '{getFullyQualifiedName(architecture)}'.")
			raise ex
		elif (entity := architecture.Entity.Reference) is None:
			ex = ValueError("Parameter 'architecture' isn't linked to its entity.")
			ex.add_note("Analyze the design before.")
			raise ex

		pins: _PortPins = {}
		diagram = Block(f"{entity.Identifier}({architecture.Identifier})", BlockKind.Architecture)
		if len(entity.PortItems) > 0:
			group = PinGroup(parent=diagram)
			for port in entity.IterateSinglePortDeclarations():
				pins[port.NormalizedIdentifier] = [(self._converter._Pin(port, group), None)]

		self._AddContent(diagram, architecture, entity, pins, self._depth)

		return diagram

	def _AddContent(
		self,
		block:        Block,
		architecture: Architecture,
		entity:       Entity,
		pins:         _PortPins,
		depth:        int
	) -> None:
		"""
		Add the blocks and nets of an architecture to a block, whose pins are the entity's ports.

		:param block:        The block.
		:param architecture: The architecture.
		:param entity:       The entity.
		:param pins:         The block's pins, by port.
		:param depth:        Number of levels, in which the instances contain their architecture.
		"""
		netlist = _Netlist(block, self._converter)
		for port in entity.IterateSinglePortDeclarations():
			# seen from inside, an input port drives its net
			if (kind := connectionKind(port)) is ConnectionKind.Reader:
				kind = ConnectionKind.Driver
			elif kind is ConnectionKind.Driver:
				kind = ConnectionKind.Reader

			signal = SignalUse(port.Declaration, port.NormalizedIdentifier)  # type: ignore[arg-type]
			for pin, formal in pins.get(port.NormalizedIdentifier, ()):
				netlist.Connect(pin, signal, kind, formal)

		for statement in architecture.Statements:
			if isinstance(statement, Instantiation):
				self._AddInstance(statement, netlist, depth)
			elif isinstance(statement, ConcurrentAssertStatement):
				continue
			elif isinstance(statement, (ProcessStatement, ConcurrentSignalAssignment, ConcurrentProcedureCall)):
				collector = SignalCollector()
				statement.Visit(collector)
				if self._processes:
					self._AddStatement(statement, collector.Uses, netlist)
				else:
					netlist.Hide(collector.Uses)
			else:
				self._HideStatement(statement, f"{entity.Identifier}({architecture.Identifier})", netlist)

		netlist.MarkHiddenUses()

	def _AddStatement(self, statement: ConcurrentStatement, uses: Iterable[SignalUse], netlist: _Netlist) -> None:
		"""
		Add the block of a process, a concurrent signal assignment or a concurrent procedure call.

		:param statement: The statement.
		:param uses:      The signals the statement reads and drives.
		:param netlist:   The nets of the architecture.
		"""
		unitName = None
		if isinstance(statement, ProcessStatement):
			kind = BlockKind.Process
			name = "process"
		elif isinstance(statement, ConcurrentProcedureCall):
			kind =     BlockKind.ProcedureCall
			unitName = str(procedureName(statement))
			name =     unitName
		else:
			kind = BlockKind.Assignment
			name = "<="

		if (label := statement.Label) is not None:
			name = label

		self._AddUses(Block(name, kind, unitName, parent=netlist.Block), uses, netlist)

	@staticmethod
	def _AddUses(block: Block, uses: Iterable[SignalUse], netlist: _Netlist) -> PinGroup:
		"""
		Add a pin per signal to a block: on the right edge, if the block drives the signal, otherwise on the left edge.

		:param block:   The block.
		:param uses:    The signals the block reads and drives.
		:param netlist: The nets of the architecture.
		:returns:       The group of the pins.
		"""
		group = PinGroup(parent=block)
		for use in uses:
			if not use.IsDriven:
				kind = ConnectionKind.Reader
			elif use.IsRead:
				kind = ConnectionKind.Bidirectional
			else:
				kind = ConnectionKind.Driver

			side = PinSide.Right if use.IsDriven else PinSide.Left
			netlist.Connect(netlist.CreatePin(use, side, group), use, kind)

		return group

	def _AddInstance(self, instantiation: Instantiation, netlist: _Netlist, depth: int) -> None:
		"""
		Add the block of an instance, which contains the blocks and nets of its architecture, if the depth isn't ``0``.

		:param instantiation: The instantiation statement.
		:param netlist:       The nets of the architecture.
		:param depth:         Number of levels, in which the instances contain their architecture.
		"""
		symbol: Symbol
		if isinstance(instantiation, ComponentInstantiation):
			kind =   BlockKind.Component
			symbol = instantiation.Component
		elif isinstance(instantiation, EntityInstantiation):
			kind =   BlockKind.Entity
			symbol = instantiation.Entity
		else:
			kind =   BlockKind.Configuration
			symbol = instantiation.Configuration  # type: ignore[attr-defined]

		unitName = str(symbol.Name) if symbol.Reference is None else symbol.Reference.Identifier
		block =    Block(instantiation.Label, kind, unitName, parent=netlist.Block)  # type: ignore[arg-type]
		group =    PinGroup(parent=block)
		items =    instantiation.PortAssociationItems
		if (unit := instantiatedUnit(instantiation)) is None:
			WarningCollector.Raise(UnresolvedUnitWarning(
				f"{kind.name} '{unitName}' of instance '{block.Name}' isn't resolved: its pins are drawn as inputs.",
				element=instantiation
			))
			for position, item in enumerate(items, start=1):
				name = str(position) if (formal := formalName(item)) is None else self._formatter(formal)
				self._Associate(Pin(name, "", PinSide.Left, parent=group), ConnectionKind.Reader, item, netlist)

			return

		ports = {port.NormalizedIdentifier: port for port in unit.IterateSinglePortDeclarations()}
		names = list(ports)
		associations: dict[str, list[PortAssociationItem]] = {name: [] for name in names}
		for position, item in enumerate(items):
			name = names[position] if (formal := formalName(item)) is None else self._PortName(formal, ports)
			associations[name].append(item)

		pins: _PortPins = {}
		for name, port in ports.items():
			portItems = associations[name]
			portKind =  connectionKind(port)
			portPins:   list[tuple[Pin, Nullable[str]]] = []
			pins[name] = portPins
			if len(portItems) == 0:
				portPins.append((self._converter._Pin(port, group), None))
			elif len(portItems) == 1 and self._IsWholePort(formalName(portItems[0])):
				portPins.append((pin := self._converter._Pin(port, group), None))
				self._Associate(pin, portKind, portItems[0], netlist)
			else:
				side = PinSide.Left if portKind is ConnectionKind.Reader else PinSide.Right
				for item in portItems:
					formal =  formalName(item)
					pinName = self._formatter(formal)
					pin =     self._converter._NamedPin(pinName, "", side, isinstance(formal, SlicedName), group)
					portPins.append((pin, pinName))
					self._Associate(pin, portKind, item, netlist)

		entity = unit.Entity if isinstance(unit, Component) else unit
		if depth > 0 and entity is not None and (architecture := self._ArchitectureOf(instantiation, entity)) is not None:
			block._unitName = f"{entity.Identifier}({architecture.Identifier})"
			self._AddContent(block, architecture, entity, pins, depth - 1)

	@staticmethod
	def _ArchitectureOf(instantiation: Instantiation, entity: Entity) -> Nullable[Architecture]:
		"""
		Return the architecture of an instance.

		It's the architecture the instantiation or the configuration names, otherwise the one analyzed last, as IEEE Std
		1076-2008, 7.3.3 defines the default binding.

		:param instantiation: The instantiation statement.
		:param entity:        The entity.
		:returns:             The architecture, or ``None``, if the entity has none in the design.
		"""
		name: Nullable[Name] = None
		if isinstance(instantiation, EntityInstantiation):
			if instantiation.Architecture is not None:
				name = instantiation.Architecture.Name
		elif isinstance(instantiation, ConfigurationInstantiation):
			name = instantiation.Configuration.Reference.BlockConfiguration.BlockSpecification.Name

		architectures = entity.Architectures
		if name is not None:
			return architectures.get(name.NormalizedIdentifier, None)

		return None if len(architectures) == 0 else list(architectures.values())[-1]

	@staticmethod
	def _PortName(formal: Name, ports: Iterable[str]) -> str:
		"""
		Return the port a formal names.

		It's ``Data`` for ``Data``, ``Data(3)`` and ``to_slv(Data)``.

		:param formal: The formal of an association.
		:param ports:  The normalized identifiers of the unit's ports.
		:returns:      The port's normalized identifier.
		"""
		while (name := formal.Root.NormalizedIdentifier) not in ports:
			formal = formal.Associations[0].Name  # type: ignore[attr-defined]

		return name

	@staticmethod
	def _IsWholePort(formal: Nullable[Name]) -> bool:
		"""
		Check if a formal is the whole port, also if it's converted.

		``Data`` and ``to_slv(Data)`` are the whole port, ``Data(3)`` isn't.

		:param formal: The formal of an association, or ``None`` for a positional association.
		:returns:      ``True``, if the formal is the whole port; ``False``, if it's an element or a slice.
		"""
		while isinstance(formal, ParenthesisName) and isinstance(inner := formal.Associations[0], Symbol):
			formal = inner.Name

		return formal is None or isinstance(formal, SimpleName)

	def _Associate(self, pin: Pin, kind: ConnectionKind, association: PortAssociationItem, netlist: _Netlist) -> None:
		"""
		Connect an instance's pin to the actual of its association.

		:param pin:         The pin.
		:param kind:        What the instance does to the signal.
		:param association: The association.
		:param netlist:     The nets of the architecture.
		"""
		actual = association.Actual
		if actual is None or isinstance(actual, OpenName):
			return

		if (signal := self._ActualSignal(actual)) is not None:
			text = None if isinstance(actual.Name, SimpleName) else self._formatter(actual)
			netlist.Connect(pin, signal, kind, text)
			return

		text = self._formatter(actual)
		if kind is not ConnectionKind.Reader:
			WarningCollector.Raise(UnsupportedActualWarning(
				f"Actual '{text}' of pin '{pin.Name}' of instance '{pin.Parent.Parent.Name}' isn't a signal of the "
				f"architecture: the pin isn't connected.",
				element=association
			))
			return

		collector = SignalCollector()
		actual.Visit(collector)
		block = netlist.Block
		if len(uses := collector.Uses) == 0:
			Connection(pin, kind, parent=Net(text, pin.IsBus, parent=block))
		elif self._processes:
			assignment = Block(text, BlockKind.Assignment, parent=block)
			group =      self._AddUses(assignment, uses, netlist)
			net =        Net(pin.Name, pin.IsBus, parent=block)
			output =     self._converter._NamedPin(pin.Name, pin.TypeLabel, PinSide.Right, pin.IsBus, group)
			Connection(output, ConnectionKind.Driver, parent=net)
			Connection(pin, kind, parent=net)
		else:
			netlist.Hide(uses)
			Connection(pin, kind, parent=Net(text, pin.IsBus, hasHiddenDriver=True, parent=block))

	@staticmethod
	def _ActualSignal(actual: ModelEntity) -> Nullable[SignalUse]:
		"""
		Return the signal an actual connects a pin to: a signal, an element or a slice of it, or its conversion.

		:param actual: The actual.
		:returns:      The signal, or ``None`` for any other expression.
		"""
		while isinstance(actual, Symbol):
			name = actual.Name
			if isinstance(name, AttributeName):
				return None
			elif (signal := SignalCollector.FindSignal(name)) is not None:
				return signal
			elif not isinstance(name, ParenthesisName) or len(name.Associations) != 1:
				return None

			actual = name.Associations[0]

		return None

	def _HideStatement(self, statement: ConcurrentStatement, architectureName: str, netlist: _Netlist) -> None:
		"""
		Warn about a statement, which isn't supported, and mark the signals it uses.

		:param statement:        The statement.
		:param architectureName: Name of the architecture.
		:param netlist:          The nets of the architecture.
		"""
		if isinstance(statement, GenerateStatement):
			description = "Generate statement"
		elif isinstance(statement, ConcurrentBlockStatement):
			description = "Block statement"
		else:
			description = statement.__class__.__name__

		if (label := statement.Label) is not None:
			description += f" '{label}'"

		WarningCollector.Raise(UndrawnStatementWarning(
			f"{description} of architecture '{architectureName}' isn't supported yet: it's not drawn.",
			element=statement
		))
		collector = SignalCollector()
		for innerStatement in self._IterateInnerStatements(statement):
			innerStatement.Visit(collector)

		netlist.Hide(collector.Uses)

	@classmethod
	def _IterateInnerStatements(cls, statement: ConcurrentStatement) -> Generator[ConcurrentStatement, None, None]:
		"""
		Iterate the statements in a generate or block statement, also in nested ones, but no assertions.

		:param statement: The generate or block statement.
		:returns:         A generator to iterate the statements, which contain no concurrent statements.
		"""
		regions: list[ConcurrentStatementsMixin]
		if isinstance(statement, IfGenerateStatement):
			regions = [statement.IfBranch, *statement.ElsifBranches]
			if statement.ElseBranch is not None:
				regions.append(statement.ElseBranch)
		elif isinstance(statement, CaseGenerateStatement):
			regions = [*statement.Cases]
		elif isinstance(statement, (ForGenerateStatement, ConcurrentBlockStatement)):
			regions = [statement]
		else:
			if not isinstance(statement, ConcurrentAssertStatement):
				yield statement

			return

		for region in regions:
			for innerStatement in region.Statements:
				yield from cls._IterateInnerStatements(innerStatement)


class _Netlist(metaclass=ExtendedType, slots=True):
	"""
	The nets of one architecture, by their signals.
	"""

	_block:     Block                         #: The block containing the nets.
	_converter: VHDLConverter                 #: Creates the pins.
	_nets:      dict[tuple[Signal, str], Net] #: The nets, by the signal's declaration and normalized identifier.
	_hidden:    list[SignalUse]               #: The uses by statements, which aren't in the diagram.

	def __init__(self, block: Block, converter: VHDLConverter) -> None:
		"""
		Initializes a netlist without nets.

		:param block:     The block containing the nets.
		:param converter: Creates the pins.
		"""
		super().__init__()

		self._block =     block
		self._converter = converter
		self._nets =      {}
		self._hidden =    []

	@readonly
	def Block(self) -> Block:
		"""
		Read-only property to access the block containing the nets (:attr:`_block`).

		:returns: The block.
		"""
		return self._block

	def CreatePin(self, signal: SignalUse, side: PinSide, group: PinGroup) -> Pin:
		"""
		Create a pin named by a signal.

		:param signal: The signal.
		:param side:   The edge of the block the pin is drawn on.
		:param group:  The pin group.
		:returns:      The pin.
		"""
		declaration = signal.Declaration
		typeLabel =   "" if declaration.Subtype is None else self._converter._formatter(declaration.Subtype)
		return self._converter._NamedPin(signal.Identifier, typeLabel, side, self._IsBus(declaration), group)

	def Connect(self, pin: Pin, signal: SignalUse, kind: ConnectionKind, actual: Nullable[str] = None) -> None:
		"""
		Connect a pin to the net of a signal. The first pin creates the net.

		:param pin:    The pin.
		:param signal: The signal.
		:param kind:   What the pin does to the net.
		:param actual: Optional, the actual as written, if it isn't the whole signal. Default: ``None``.
		"""
		key = (signal.Declaration, signal.NormalizedIdentifier)
		if (net := self._nets.get(key, None)) is None:
			self._nets[key] = net = Net(signal.Identifier, self._IsBus(signal.Declaration), parent=self._block)

		Connection(pin, kind, actual, parent=net)

	def _IsBus(self, declaration: Signal) -> bool:
		"""
		Check if a signal carries several bits.

		:param declaration: The signal's declaration.
		:returns:           ``True``, if the signal is a bus, or has no subtype, but a mode view.
		"""
		return declaration.Subtype is None or self._converter._IsBus(declaration.Subtype)

	def Hide(self, uses: Iterable[SignalUse]) -> None:
		"""
		Note the uses of a statement, which isn't in the diagram.

		:param uses: The signals the statement reads and drives.
		"""
		self._hidden.extend(uses)

	def MarkHiddenUses(self) -> None:
		"""
		Mark the nets of the signals, which a statement uses, which isn't in the diagram.
		"""
		for use in self._hidden:
			if (net := self._nets.get((use.Declaration, use.NormalizedIdentifier), None)) is not None:
				net._hasHiddenDriver |= use.IsDriven
				net._hasHiddenReader |= use.IsRead
