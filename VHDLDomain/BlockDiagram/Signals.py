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
The signals, which a statement of an architecture reads and drives.

pyVHDLModel states the names in a statement, not what they denote. :class:`SignalCollector` visits a statement or an
expression, looks its names up, and notes each signal as :class:`SignalUse`. A statement of a process, a concurrent
statement and an expression are treated alike:

.. code-block:: python

   from VHDLDomain.BlockDiagram.Signals import SignalCollector

   collector = SignalCollector()
   statement.Visit(collector)
   for use in collector.Uses:
     print(use.Identifier, use.IsRead, use.IsDriven)
"""
from __future__              import annotations

from typing                  import ClassVar, Optional as Nullable

from pyTooling.Decorators    import export, readonly
from pyTooling.MetaClasses   import ExtendedType
from pyTooling.Warning       import CriticalWarning, WarningCollector

from pyVHDLModel.Association import AssociationItem
from pyVHDLModel.Base        import Mode, ModelEntity
from pyVHDLModel.Common      import ProcedureCallMixin
from pyVHDLModel.Concurrent  import ComponentInstantiation, ConfigurationInstantiation, EntityInstantiation, \
                                    ForGenerateStatement, Instantiation, ProcessStatement
from pyVHDLModel.Declaration import Alias
from pyVHDLModel.DesignUnit  import Component, Entity, Package
from pyVHDLModel.Expression  import IndexedAggregateElement
from pyVHDLModel.Interface   import ParameterInterfaceItemMixin, SingleDeclarationMixin, \
                                    SingleDeclarationWithModeMixin, SingleParameterFileDeclaration
from pyVHDLModel.Name        import AttributeName, Name, PredefinedAttribute, SimpleName
from pyVHDLModel.Object      import Signal
from pyVHDLModel.Regions     import DeclarativeRegionMixin
from pyVHDLModel.Sequential  import ForLoopStatement
from pyVHDLModel.Subprogram  import Procedure
from pyVHDLModel.Symbol      import RecordElementSymbol, SignalSymbol, Symbol
from pyVHDLModel.Visitor     import Visitor

from VHDLDomain.BlockDiagram import ConnectionKind


@export
class BlockDiagramWarning(CriticalWarning):
	"""
	Base-class of the warnings about a block diagram, which lacks something of its architecture.

	.. important::

	   As a critical warning, it must be collected by a :class:`~pyTooling.Warning.WarningCollector` up the
	   call-hierarchy, otherwise :exc:`~pyTooling.Warning.UnhandledCriticalWarningError` is raised.
	"""

	_element: ModelEntity  #: The model element, which isn't converted completely.

	def __init__(self, message: str, /, *, element: ModelEntity) -> None:
		"""
		Initializes the warning with the model element it is about.

		:param message: The warning's message.
		:param element: The model element, which isn't converted completely.
		"""
		super().__init__(message)
		self._element = element

	@readonly
	def Element(self) -> ModelEntity:
		"""
		Read-only property to access the model element the warning is about (:attr:`_element`).

		:returns: The model element.
		"""
		return self._element


@export
class UnresolvedProcedureWarning(BlockDiagramWarning):
	"""
	The declaration of a called procedure isn't found, so the modes of its parameters are unknown.

	.. important::

	   As a critical warning, it must be collected by a :class:`~pyTooling.Warning.WarningCollector` up the
	   call-hierarchy, otherwise :exc:`~pyTooling.Warning.UnhandledCriticalWarningError` is raised.
	"""


@export
def connectionKind(declaration: SingleDeclarationMixin) -> ConnectionKind:
	"""
	Return what the pin of a port does to the net it is connected to, or a procedure to the actual of a parameter.

	A port or parameter with a mode view is bidirectional, as its elements have different modes.

	:param declaration: The single declaration of the port or parameter.
	:returns:           The kind of the connection, seen from outside of the unit or procedure.
	"""
	if isinstance(declaration, SingleDeclarationWithModeMixin):
		if (mode := declaration.Mode) is Mode.Default or mode is Mode.In:
			return ConnectionKind.Reader
		elif mode is Mode.Out or mode is Mode.Buffer:
			return ConnectionKind.Driver
	elif isinstance(declaration, SingleParameterFileDeclaration):
		return ConnectionKind.Reader

	return ConnectionKind.Bidirectional


@export
def instantiatedUnit(instantiation: Instantiation) -> Nullable[Entity | Component]:
	"""
	Return the entity or component an instance is of, whose ports are the instance's ports.

	:param instantiation: The instantiation statement.
	:returns:             The entity, also for the instance of a configuration, or the component, or ``None``, if it isn't
	                      in the design.
	"""
	if isinstance(instantiation, ComponentInstantiation):
		return instantiation.Component.Reference
	elif isinstance(instantiation, EntityInstantiation):
		return instantiation.Entity.Reference
	elif isinstance(instantiation, ConfigurationInstantiation):
		if (configuration := instantiation.Configuration.Reference) is not None:
			return configuration.Entity.Reference  # type: ignore[no-any-return]

	return None


@export
def procedureName(call: ProcedureCallMixin) -> Name:
	"""
	Return the name of a called procedure.

	:param call: The procedure call, which refers to the procedure by a symbol or a name.
	:returns:    The name.
	"""
	return call.Procedure.Name if isinstance(call.Procedure, Symbol) else call.Procedure


@export
def formalName(association: AssociationItem) -> Nullable[Name]:
	"""
	Return the name of an association's formal.

	:param association: The association, which refers to the formal by a symbol or a name.
	:returns:           The name, or ``None`` for a positional association.
	"""
	return association.Formal.Name if isinstance(association.Formal, Symbol) else association.Formal


@export
class SignalUse(metaclass=ExtendedType, slots=True):
	"""
	A signal, which a statement or an expression reads, drives, or both.
	"""

	_declaration:          Signal  #: The declaration of the signal, or of the port.
	_normalizedIdentifier: str     #: The signal's normalized identifier; a declaration may declare several signals.
	_isRead:               bool    #: ``True``, if the signal is read.
	_isDriven:             bool    #: ``True``, if the signal is driven.

	def __init__(self, declaration: Signal, normalizedIdentifier: str) -> None:
		"""
		Initializes a signal, which is neither read nor driven yet.

		:param declaration:          The declaration of the signal, or of the port.
		:param normalizedIdentifier: The signal's normalized identifier.
		"""
		super().__init__()

		self._declaration =          declaration
		self._normalizedIdentifier = normalizedIdentifier
		self._isRead =               False
		self._isDriven =             False

	@readonly
	def Declaration(self) -> Signal:
		"""
		Read-only property to access the declaration of the signal (:attr:`_declaration`).

		:returns: The declaration of the signal, or of the port.
		"""
		return self._declaration

	@readonly
	def NormalizedIdentifier(self) -> str:
		"""
		Read-only property to access the signal's normalized identifier (:attr:`_normalizedIdentifier`).

		:returns: The normalized (lower case) identifier.
		"""
		return self._normalizedIdentifier

	@readonly
	def Identifier(self) -> str:
		"""
		Read-only property to return the signal's identifier as declared.

		:returns: The identifier.
		"""
		return self._declaration.GetIdentifier(self._normalizedIdentifier)

	@readonly
	def IsRead(self) -> bool:
		"""
		Check if the signal is read (:attr:`_isRead`).

		:returns: ``True``, if the signal is read.
		"""
		return self._isRead

	@readonly
	def IsDriven(self) -> bool:
		"""
		Check if the signal is driven (:attr:`_isDriven`).

		:returns: ``True``, if the signal is driven.
		"""
		return self._isDriven


@export
class SignalCollector(Visitor):
	"""
	Collects the signals, which a statement or an expression reads and drives.

	* A signal is driven, if it's the target of an assignment, or the actual of a parameter or port of mode ``out``. Any
	  other use reads it, e.g. in an expression, a condition, an index or a sensitivity list.
	* An attribute of the signal's type, e.g. ``Data'length`` or ``Data'range``, doesn't read the signal.
	* An alias is the signal it names.
	* A variable, a parameter or a loop index hides a signal of the same name.
	* The procedures declared in a process belong to the process. A signal, which a subprogram declared elsewhere reads
	  without having it as parameter, isn't found.
	"""

	_VALUE_ATTRIBUTES: ClassVar[frozenset[PredefinedAttribute]] = frozenset({
		PredefinedAttribute.Active, PredefinedAttribute.Delayed, PredefinedAttribute.Driving,
		PredefinedAttribute.DrivingValue, PredefinedAttribute.Event, PredefinedAttribute.Image,
		PredefinedAttribute.LastActive, PredefinedAttribute.LastEvent, PredefinedAttribute.LastValue,
		PredefinedAttribute.Quiet, PredefinedAttribute.Stable, PredefinedAttribute.Transaction
	})  #: The predefined attributes, which read the signal.

	_uses:            dict[tuple[Signal, str], SignalUse]  #: The signals found, in the order they are used.
	_unresolvedCalls: set[ProcedureCallMixin]              #: The calls, whose procedure isn't found.

	def __init__(self) -> None:
		"""
		Initializes a collector, which hasn't found a signal yet.
		"""
		super().__init__()

		self._uses =            {}
		self._unresolvedCalls = set()

	@readonly
	def Uses(self) -> tuple[SignalUse, ...]:
		"""
		Read-only property to return the signals found in the visited model elements.

		:returns: A tuple containing the signals, in the order they are used first.
		"""
		return tuple(self._uses.values())

	@staticmethod
	def _Lookup(name: Name, user: Nullable[ModelEntity]) -> tuple[ModelEntity, ...]:
		"""
		Return the declarations of a simple name, which are visible, where the name is used.

		:param name: The simple name.
		:param user: The model element using the name.
		:returns:    A tuple containing the declarations, or no declaration, if the name is a loop's index.
		"""
		normalizedIdentifier = name.NormalizedIdentifier
		element =              user
		while element is not None:
			if isinstance(element, (ForLoopStatement, ForGenerateStatement)):
				if element.LoopIndex.lower() == normalizedIdentifier:
					return ()

			if isinstance(element, DeclarativeRegionMixin):
				return element._namespace.Lookup(normalizedIdentifier).Declarations  # type: ignore[attr-defined, no-any-return]

			element = element.Parent

		return ()

	@classmethod
	def FindSignal(cls, name: Name, user: Nullable[ModelEntity] = None) -> Nullable[SignalUse]:
		"""
		Find the signal a name starts with.

		``Data(3).Valid`` starts with ``Data``.

		:param name: The name.
		:param user: Optional, the model element using the name. Default: ``None``, the name's parent.
		:returns:    The signal, or ``None`` if the name starts with something else, e.g. a constant or a function.
		"""
		root =         name.Root
		declarations = cls._Lookup(root, root.Parent if user is None else user)
		while len(declarations) == 1 and isinstance(alias := declarations[0], Alias):
			root =         alias.Name.Name.Root
			declarations = cls._Lookup(root, alias)

		if (
			len(declarations) != 1
			or not isinstance(declaration := declarations[0], Signal)
			or isinstance(declaration, ParameterInterfaceItemMixin)
		):
			return None

		return SignalUse(declaration, root.NormalizedIdentifier)

	def _Note(self, signal: SignalUse, kind: ConnectionKind) -> None:
		"""
		Note the use of a signal.

		:param signal: The signal.
		:param kind:   What the visited model element does to the signal.
		"""
		use =            self._uses.setdefault((signal._declaration, signal._normalizedIdentifier), signal)
		use._isRead |=   kind.Reads
		use._isDriven |= kind.Drives

	def VisitSensitivityList(self, process: ProcessStatement) -> None:
		"""
		Collect the signals of a process' sensitivity list.

		:param process: The process.
		"""
		# The names of a sensitivity list have no parent in pyVHDLModel, so they are looked up in the process.
		for name in process.SensitivityList:
			if (signal := self.FindSignal(name, process)) is not None:
				self._Note(signal, ConnectionKind.Reader)

	def VisitSimpleName(self, name: SimpleName) -> None:
		"""
		Collect the signal a simple name denotes.

		The simple name may be the start of a longer name, whose user decides, if the signal is read or driven.

		:param name: The simple name.
		"""
		if name.Root is not name or (signal := self.FindSignal(name)) is None:
			return

		fullName: Name = name
		while isinstance(longerName := fullName.Parent, Name) and longerName.Prefix is fullName:
			if isinstance(longerName, AttributeName) and longerName.PredefinedAttribute not in self._VALUE_ATTRIBUTES:
				return

			fullName = longerName

		kind = ConnectionKind.Reader
		user = fullName.Parent
		if isinstance(user, (AssociationItem, RecordElementSymbol)):
			return
		elif isinstance(user, SignalSymbol):
			kind = ConnectionKind.Driver
		elif isinstance(user, Symbol):
			place = user.Parent
			if isinstance(place, IndexedAggregateElement) and place.Index is user:
				return
			elif isinstance(place, AssociationItem) and place.Actual is user:
				kind = self._AssociationKind(place)

		self._Note(signal, kind)

	def _AssociationKind(self, association: AssociationItem) -> ConnectionKind:
		"""
		Return what an association does to the signal, which is its actual.

		A procedure, which isn't found, is warned about; the signal is read then. If several overloads fit, whose
		parameters have different modes, the signal is read and driven.

		:param association: The association of a parameter or port.
		:returns:           The kind of the use.
		"""
		interfaces: list[tuple[SingleDeclarationMixin, ...]] = []
		user =     association.Parent
		position = 0
		if isinstance(user, ProcedureCallMixin):
			position = user.ParameterAssociationItems.index(association)  # type: ignore[arg-type]
			for procedure in self._FindProcedures(user):
				interfaces.append(tuple(procedure.IterateSingleParameterDeclarations()))
		elif isinstance(user, Instantiation):
			position = user.PortAssociationItems.index(association)  # type: ignore[arg-type]
			if (unit := instantiatedUnit(user)) is not None:
				interfaces.append(tuple(unit.IterateSinglePortDeclarations()))

		formal = formalName(association)
		kinds =  set()
		for declarations in interfaces:
			if formal is None:
				if position < len(declarations):
					kinds.add(connectionKind(declarations[position]))
			else:
				for declaration in declarations:
					if declaration.NormalizedIdentifier == formal.Root.NormalizedIdentifier:
						kinds.add(connectionKind(declaration))

		if len(kinds) == 1:
			return kinds.pop()
		elif len(kinds) > 1:
			return ConnectionKind.Bidirectional

		if isinstance(user, ProcedureCallMixin) and user not in self._unresolvedCalls:
			self._unresolvedCalls.add(user)
			WarningCollector.Raise(UnresolvedProcedureWarning(
				f"Procedure '{procedureName(user)!s}' isn't found: the signals it is called with are drawn as read.",
				element=user
			))

		return ConnectionKind.Reader

	def _FindProcedures(self, call: ProcedureCallMixin) -> tuple[Procedure, ...]:
		"""
		Find the declarations of a called procedure: by its simple name, or in the package its name states.

		:param call: The procedure call.
		:returns:    A tuple containing the procedures of that name.
		"""
		name =         procedureName(call)
		declarations = self._Lookup(name.Root, call)  # type: ignore[arg-type]
		if name.HasPrefix and len(declarations) == 1 and isinstance(package := declarations[0], Package):
			declarations = package.FindMemberDeclarations(name.NormalizedIdentifier)

		return tuple(declaration for declaration in declarations if isinstance(declaration, Procedure))
