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
# Copyright 2026-2026 Patrick Lehmann - Bötzingen, Germany                                                             #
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
The directives describing a design unit of a design read into the domain ``vhdl``: an entity, a package, a context or
a configuration.

A directive's argument is the unit's name, optionally preceded by its library, e.g. ``lib_Utilities.Counter``; without
a library, the unit is in the current one. A unit is described by its declaration - the kind and the name -, its
documentation comment, the directive's content, and its public interface: an entity's generics, ports and
architectures; a package's generics, types, subtypes, constants and subprograms; a context's context items; a
configuration's entity. Each of them is an object of the domain, which a role refers to.
"""
from __future__                  import annotations

from re                          import compile as re_compile
from typing                      import ClassVar, Iterable, Optional as Nullable

from docutils                    import nodes
from docutils.nodes              import Node
from docutils.parsers.rst        import directives
from sphinx                      import addnodes
from sphinx.util.logging         import getLogger

from pyTooling.Common            import StringEnum
from pyTooling.Decorators        import export
from pyTooling.MetaClasses       import abstractmethod

from pyVHDLModel                 import Library
from pyVHDLModel.Base            import DocumentedEntityMixin
from pyVHDLModel.DesignUnit      import Component, Configuration, Context, DesignUnit, Entity, Package
from pyVHDLModel.Interface       import ArrayModeViewElement, CompositeModeViewElement, GenericConstantInterfaceItem, \
                                        GenericFunctionInterfaceItem, GenericInterfaceItemMixin, \
                                        GenericPackageInterfaceItem, GenericTypeInterfaceItem, \
                                        InterfaceItemWithModeMixin, ModeViewDeclaration, ModeViewElement, \
                                        ModeViewIndicationMixin, ParameterArrayViewSignalInterfaceItem, \
                                        ParameterInterfaceItemMixin, PortArrayViewSignalInterfaceItem, \
                                        PortInterfaceItemMixin, SimpleModeViewElement
from pyVHDLModel.Name            import AttributeName, Name
from pyVHDLModel.Object          import Constant, DeferredConstant, SharedVariable, Signal, WithDefaultExpressionMixin
from pyVHDLModel.Subprogram      import Function, Procedure, Subprogram
from pyVHDLModel.Symbol          import SubtypeSymbol
from pyVHDLModel.Type            import AccessType, ArrayType, BaseType, EnumeratedType, FileType, IntegerType, \
                                        PhysicalType, ProtectedType, RealType, RecordType, Subtype

from VHDLDomain.Directive        import VHDLDirective
from VHDLDomain.Documentation    import DocumentationSyntax
from VHDLDomain.Popup            import PopupNode, popupContent
from VHDLDomain.Symbol.Directive import SymbolDirectiveMixin


_logger = getLogger(__name__)

_NAME = re_compile(r"[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)*")
"""A name in VHDL text: a basic identifier, or a selected name of them, e.g. ``ieee.numeric_std.unsigned``."""


@export
class InterfaceStyle(StringEnum):
	"""
	The style of a description's interface lists, as option ``:style:`` and ``vhdl_style`` state it.

	An interface list is e.g. an entity's generics or ports, a record's elements or a subprogram's parameters.
	"""

	Auto =  "auto"   #: The domain chooses the style: ``list``.
	List =  "list"   #: A field per list, an item per declaration, as Sphinx writes a Python function's parameters.
	Table = "table"  #: A table per list; not supported yet, written as ``list``.

	DEFAULT = Auto   #: Without a value, the domain chooses the style.


@export
class ArchitectureListing(StringEnum):
	"""
	Which architectures ``vhdl:entity`` lists, as option ``:architectures:`` and ``vhdl_architectures`` state it.
	"""

	Always =   "always"    #: Every architecture.
	Multiple = "multiple"  #: Every architecture, if the entity has more than one, e.g. a testbench with one per test.
	Never =    "never"     #: No architecture.

	DEFAULT =  Always      #: Without a value, every architecture is listed.


@export
class ArchitectureDescriptions(StringEnum):
	"""
	Whether a listed architecture shows its documentation comment, as option ``:architecture-descriptions:`` and
	``vhdl_architecture_descriptions`` state it.
	"""

	Show = "show"  #: The architecture's declaration and documentation comment.
	Hide = "hide"  #: The architecture's declaration only.

	DEFAULT = Show  #: Without a value, the documentation comment is shown.


@export
class SymbolDisplay(StringEnum):
	"""
	Whether ``vhdl:entity`` draws the entity's interface symbol, as option ``:symbol:`` and ``vhdl_symbol`` state it.
	"""

	Show = "show"  #: The interface symbol, as ``vhdl:symbol`` draws it.
	Hide = "hide"  #: No interface symbol.

	DEFAULT = Hide  #: Without a configuration value, no symbol is drawn.

	@classmethod
	def ParseOption(cls, value: Nullable[str]) -> SymbolDisplay:
		"""
		Convert the value of option ``:symbol:``.

		:param value:       The option's value, or ``None``, if the option has no value.
		:returns:           The member of that value; :attr:`Show`, if the option has no value.
		:raises ValueError: If no member has that value.
		"""
		return cls.Show if value is None else cls.Parse(value)  # type: ignore[return-value]


@export
class DesignUnitDirective(VHDLDirective):
	"""
	Base-class of the directives describing a design unit: finding the unit in the current design and library, and
	writing its declaration, documentation and content.

	A derived class names the unit's kind and the collection of :class:`~pyVHDLModel.Library` holding it, and writes
	the unit's interface.
	"""

	_KEYWORD:     ClassVar[str]  #: The unit's keyword in VHDL, as ``entity``.
	_COLLECTION:  ClassVar[str]  #: Name of the collection of :class:`~pyVHDLModel.Library` holding the unit.
	_OBJECT_TYPE: ClassVar[str]  #: The unit's object type in the domain.

	_style: InterfaceStyle  #: The style the interface lists are written in, see :meth:`_InterfaceStyle`.

	has_content =        True  #: The content describes the unit.
	required_arguments = 1     #: The unit's name, optionally with its library.
	option_spec =        {
		"design":     directives.unchanged_required,
		"no-index":   directives.flag,
		"doc-syntax": DocumentationSyntax.Parse,
	}  #: The design, if not the current one; ``:no-index:`` describes the unit without targets and index entries;
	#: ``:doc-syntax:`` is the syntax of the documentation comments.

	def run(self) -> list[Node]:
		"""
		Find the unit, and write its description.

		:returns: The index node and the unit's description, or nothing if the unit isn't found.
		"""
		givenLibrary, _, unitName = self.arguments[0].strip().rpartition(".")
		designName, design = self._CurrentDesign()
		if design is None:
			return []

		libraryName: Nullable[str] = givenLibrary if givenLibrary != "" else self.env.ref_context.get("vhdl:library", None)
		if libraryName is None:
			_logger.warning(
				f"{self.directiveName}: No library: name it as '<library>.{unitName}' or place a 'vhdl:library' before it.",
				location=self.get_location(), type=self._WARNING_TYPE, subtype="library"
			)
			return []

		if (library := design.Libraries.get(libraryName.lower(), None)) is None:
			_logger.warning(
				f"{self.directiveName}: Library '{libraryName}' is not in design '{designName}'.",
				location=self.get_location(), type=self._WARNING_TYPE, subtype="library"
			)
			return []

		if (unit := getattr(library, self._COLLECTION).get(unitName.lower(), None)) is None:
			_logger.warning(
				f"{self.directiveName}: {self._KEYWORD.capitalize()} '{unitName}' is not in library '{library.Identifier}' of "
				f"design '{designName}'.",
				location=self.get_location(), type=self._WARNING_TYPE, subtype=self._OBJECT_TYPE
			)
			return []

		document = getattr(unit, "Document", None)
		if document is not None and (path := getattr(document, "Path", None)) is not None:
			self.env.note_dependency(str(path))

		qualifiedName = f"{designName}.{library.Identifier}.{unit.Identifier}"
		description, content, index = self._Description(
			self._OBJECT_TYPE, qualifiedName, [self._KEYWORD], unit.Identifier,
			f"{unit.Identifier} (VHDL {self._KEYWORD} in {library.Identifier})",
			prefix=f"{library.Identifier}." if self.config.vhdl_add_library_names else ""
		)
		content.extend(self._Documentation(unit.Documentation))
		content.extend(self.parse_content_to_nodes())
		self._Interface(unit, library, qualifiedName, content)

		return [index, description]

	def _Description(
		self,
		objectType:    str,
		qualifiedName: str,
		keywords:      list[str],
		name:          str,
		indexText:     str,
		suffix:        Iterable[Node] = (),
		variants:      Iterable[str] = (),
		prefix:        str = ""
	) -> tuple[addnodes.desc, addnodes.desc_content, addnodes.index]:
		"""
		Create the description of an object: its signature line - keywords, prefix, name and suffix -, its content, its
		target and index entry, and register it in the domain.

		The description has the classes ``vhdl`` and the object type, e.g. ``vhdl function``, and a class ``vhdl-<variant>``
		per variant of the object type, e.g. ``vhdl-impure``, so a theme can style each kind of object.

		With ``:no-index:``, the signature has no target, and neither the index nor the domain records the object.

		:param objectType:    The object type, as ``function``.
		:param qualifiedName: The object's qualified name, as ``StopWatch.lib_Utilities.Utilities_pkg.log2(positive)``.
		:param keywords:      The VHDL keywords preceding the name, as ``["pure", "function"]``.
		:param name:          The object's name.
		:param indexText:     The text of the object's entry in the general index.
		:param suffix:        Optional, the nodes following the name, e.g. a subprogram's parameters. Default: none.
		:param variants:      Optional, the variants of the object type, as ``["impure", "generic"]``. Default: none.
		:param prefix:        Optional, the prefix of the name, e.g. a design unit's library ``lib_Utilities.``, as Sphinx
		                      writes a Python class' module. Default: ``""``, none.
		:returns:             The description, its content node the caller fills, and the index node.
		"""
		description = addnodes.desc(
			"", domain="vhdl", objtype=objectType, desctype=objectType,
			classes=["vhdl", objectType, *(f"vhdl-{variant}" for variant in variants)]
		)
		signature = addnodes.desc_signature("", "")
		for keyword in keywords:
			signature += addnodes.desc_annotation(f"{keyword} ", "", addnodes.desc_sig_keyword(keyword, keyword),
				addnodes.desc_sig_space())

		if prefix != "":
			signature += addnodes.desc_addname(prefix, prefix)

		signature += addnodes.desc_name(name, name)
		signature.extend(suffix)
		description += signature
		description += (content := addnodes.desc_content())

		index = addnodes.index(entries=[])
		if "no-index" not in self.options:
			nodeID = self._NodeID(objectType, qualifiedName)
			signature["ids"].append(nodeID)
			self.set_source_info(signature)
			self.state.document.note_explicit_target(signature)
			self._Domain().NoteObject(objectType, qualifiedName, nodeID, signature)
			index["entries"].append(("single", indexText, nodeID, "", None))

		return description, content, index

	@staticmethod
	def _Field(label: str, bodies: list[list[Node]]) -> nodes.field:
		"""
		Create a field of a description, as Sphinx writes the fields of a Python function.

		A field is e.g. a function's parameters. A field of one item writes it as paragraphs, a field of several items as
		a bullet list.

		:param label:  The field's name, as ``Ports``.
		:param bodies: Per item, its nodes: the paragraph declaring it, followed by further paragraphs of its documentation.
		:returns:      The field.
		"""
		if len(bodies) == 1:
			fieldBody = nodes.field_body("", *bodies[0])
		else:
			fieldBody = nodes.field_body("", nodes.bullet_list("", *(nodes.list_item("", *body) for body in bodies)))

		return nodes.field("", nodes.field_name(label, label), fieldBody)

	def _FieldList(self, *fields: nodes.field) -> nodes.field_list:
		"""
		Create the list of fields of a description.

		The fields are e.g. an entity's generics and ports. The list has the classes ``vhdl-interface`` and
		``vhdl-<style>``, e.g. ``vhdl-list``, of the style the interface lists are written in.

		:param fields: The fields.
		:returns:      The list of fields.
		"""
		return nodes.field_list("", *fields, classes=["vhdl-interface", f"vhdl-{self._style}"])

	def _InterfaceStyle(self) -> InterfaceStyle:
		"""
		Return the style the unit's interface lists are written in: option ``:style:``, default ``vhdl_style``.

		``auto`` is written as ``list``. ``table`` isn't supported yet: it is warned about, and written as ``list``.

		:returns: The style.
		"""
		if (style := self.options.get("style", self.config.vhdl_style)) is InterfaceStyle.Table:
			_logger.warning(
				f"{self.directiveName}: Style '{style}' isn't supported yet, written as '{InterfaceStyle.List}'.",
				location=self.get_location(), type=self._WARNING_TYPE, subtype="style"
			)

		return InterfaceStyle.List

	def _Item(self, paragraph: nodes.paragraph, documentation: Nullable[str]) -> list[Node]:
		"""
		Complete an item of a field by its documentation comment.

		The comment's first paragraph follows the item's declaration after a dash; its further paragraphs follow below.

		:param paragraph:     The paragraph declaring the item.
		:param documentation: The item's documentation comment, or ``None``.
		:returns:             The item's nodes.
		"""
		body: list[Node] = [paragraph]
		if len(description := self._Documentation(documentation)) > 0:
			paragraph += nodes.Text(" -- ")
			if isinstance(description[0], nodes.paragraph):
				paragraph.extend(list(description.pop(0).children))

			body.extend(description)

		return body

	def _InterfaceField(
		self,
		label:         str,
		objectType:    Nullable[str],
		qualifiedName: str,
		entries:       Iterable[tuple[Iterable[str], str, str, DocumentedEntityMixin]]
	) -> nodes.field:
		"""
		Create the field of an interface list, as Sphinx writes a Python function's parameters.

		An interface list is e.g. an entity's generics or ports. Each entry is an item of the list: its names in bold, its
		declaration - e.g. mode and subtype, its type mark referring to the type's description -, its default value and
		its documentation. Each item is the target of the objects it declares; an item declares several objects, if its
		declaration has an identifier list, e.g. a port ``Q0, Q1``.

		:param label:         The field's name, as ``Ports``.
		:param objectType:    The object type of the items, as ``port``, or ``None`` if they are no objects of the domain,
		                      as a subprogram's parameters.
		:param qualifiedName: The qualified name of the unit or declaration declaring the items.
		:param entries:       Per item: its identifiers, its declaration, its default value or an empty string, and the
		                      model element - with the documentation comment and the subtype.
		:returns:             The field.
		"""
		bodies: list[list[Node]] = []
		for identifiers, declaration, default, element in entries:
			names =     ", ".join(identifiers)
			paragraph = nodes.paragraph()
			paragraph += addnodes.literal_strong(names, names)
			paragraph += nodes.Text(" : ")
			paragraph += addnodes.literal_emphasis("", "", *self._TypeReferences(declaration, element, qualifiedName))
			if default != "":
				paragraph += nodes.Text(" := ")
				paragraph += addnodes.literal_emphasis(default, default)

			if objectType is not None and "no-index" not in self.options:
				for identifier in identifiers:
					itemName = f"{qualifiedName}.{identifier}"
					nodeID =   self._NodeID(objectType, itemName)
					paragraph["ids"].append(nodeID)
					self._Domain().NoteObject(objectType, itemName, nodeID, paragraph)

			bodies.append(self._Item(paragraph, element.Documentation))

		return self._Field(label, bodies)

	def _TypeReferences(self, text: str, element: object, qualifiedName: str) -> list[Node]:
		"""
		Write the VHDL text of a declaration, its type marks and mode view names referring to the descriptions.

		The type marks are the names of the subtypes the model element refers to: an object's or interface item's subtype,
		a function's return type, an array's element type, a subtype's type, an access or file type's designated subtype.
		Each is a reference by role ``:vhdl:type:``, in the design and library of the unit; the name of a mode view, a port,
		parameter or element of a mode view is declared with, is one by role ``:vhdl:view:``. A name of an undescribed
		declaration, e.g. ``std_logic``, or of several described ones, stays text without a warning.

		:param text:          The VHDL text, e.g. ``in unsigned(BITS - 1 downto 0)``.
		:param element:       The model element the text is written from.
		:param qualifiedName: The qualified name of the unit or declaration, giving the design and library.
		:returns:             The text and reference nodes.
		"""
		roles: dict[str, str] = {}
		for fieldName in ("Subtype", "ReturnType", "ElementType", "Type", "DesignatedSubtype"):
			if isinstance(symbol := getattr(element, fieldName, None), SubtypeSymbol):
				roles[symbol.TypeMark.lower()] = "type"

		if (modeViewName := self._ModeViewName(element)) is not None:
			while isinstance(modeViewName, AttributeName):
				modeViewName = modeViewName.Prefix

			roles[str(modeViewName).lower()] = "view"

		if len(roles) == 0:
			return [nodes.Text(text)]

		designName, libraryName, _ = qualifiedName.split(".", 2)
		result: list[Node] = []
		position = 0
		for match in _NAME.finditer(text):
			if (role := roles.get((name := match.group()).lower(), None)) is None:
				continue

			if match.start() > position:
				result.append(nodes.Text(text[position:match.start()]))

			reference = addnodes.pending_xref(
				"", nodes.Text(name), refdomain="vhdl", reftype=role, reftarget=name, refexplicit=True, refwarn=False,
				refdoc=self.env.docname
			)
			reference["vhdl:design"] =   designName
			reference["vhdl:library"] =  libraryName
			reference["vhdl:implicit"] = True
			result.append(reference)
			position = match.end()

		if position < len(text):
			result.append(nodes.Text(text[position:]))

		return result

	def _Generics(
		self,
		unit:          Entity | Package | Component | Subprogram,
		qualifiedName: str,
		*,
		objects:       bool = True
	) -> Nullable[nodes.field]:
		"""
		Create the field of a unit's generics: per generic its name, its subtype - or the kind of a generic type, package
		or subprogram -, its default value and its documentation.

		:param unit:          The entity, package, component or subprogram.
		:param qualifiedName: The unit's qualified name.
		:param objects:       Optional, whether the generics are objects of the domain. Default: ``True``.
		:returns:             The field, or ``None`` if the unit has no generics.
		"""
		if len(unit.GenericItems) == 0:
			return None

		entries: list[tuple[Iterable[str], str, str, DocumentedEntityMixin]] = []
		for item in unit.GenericItems:
			default = ""
			if isinstance(item, GenericConstantInterfaceItem):
				kind = self._Format(item.Subtype)
				if item.DefaultExpression is not None:
					default = self._Format(item.DefaultExpression)
			elif isinstance(item, GenericTypeInterfaceItem):
				kind = "type"
			elif isinstance(item, GenericPackageInterfaceItem):
				kind = "package"
			elif isinstance(item, GenericFunctionInterfaceItem):
				kind = "function"
			else:
				kind = "procedure"

			entries.append((self._Designators(item), kind, default, item))

		return self._InterfaceField("Generics", "generic" if objects else None, qualifiedName, entries)

	@staticmethod
	def _Designators(item: GenericInterfaceItemMixin) -> tuple[str, ...]:
		"""
		Return the designators a generic declares: its identifiers, or a generic function's operator symbol in quotes.

		pyVHDLModel keeps an operator symbol without quotes, e.g. ``<`` for the generic function ``"<"``.

		:param item: The generic.
		:returns:    The designators.
		"""
		return tuple(
			identifier if identifier[0].isalnum() or identifier[0] == "\\" else f'"{identifier}"'
			for identifier in item.Identifiers
		)

	@staticmethod
	def _ModeViewName(element: object) -> Nullable[Name]:
		"""
		Return the name of the mode view, a port, parameter or element of a mode view is declared with.

		:param element: The model element.
		:returns:       The mode view's name, e.g. ``V'converse``, or ``None`` if it isn't declared with a mode view.
		"""
		if isinstance(element, ModeViewIndicationMixin):
			return element.ModeViewIndication.Name
		elif isinstance(element, CompositeModeViewElement):
			return element.ModeViewName.Name

		return None

	def _SubtypeOrModeView(
		self,
		item: PortInterfaceItemMixin | ParameterInterfaceItemMixin | CompositeModeViewElement
	) -> str:
		"""
		Write a port's or parameter's subtype, or - if it's declared with a mode view - its mode view indication.

		The mode view's name is enclosed in parentheses, if the mode view applies to the elements of an array.

		**Format:** ``unsigned(7 downto 0)``, ``view Source``, ``view Source of Stream`` or ``view (Source) of Streams``

		:param item: The port or parameter, or an element of a mode view, which is declared with a mode view itself.
		:returns:    The VHDL text, or an empty string if the item has no subtype.
		"""
		subtype = "" if (symbol := getattr(item, "Subtype", None)) is None else self._Format(symbol)
		if (modeViewName := self._ModeViewName(item)) is None:
			return subtype

		modeView = str(modeViewName)
		if isinstance(
			item, (PortArrayViewSignalInterfaceItem, ParameterArrayViewSignalInterfaceItem, ArrayModeViewElement)
		):
			modeView = f"({modeView})"

		return f"view {modeView}" if subtype == "" else f"view {modeView} of {subtype}"

	def _Ports(self, unit: Entity | Component, qualifiedName: str, *, objects: bool = True) -> Nullable[nodes.field]:
		"""
		Create the field of a unit's ports: per port its name, its mode and subtype, its default value and its
		documentation.

		:param unit:          The entity or component.
		:param qualifiedName: The unit's qualified name.
		:param objects:       Optional, whether the ports are objects of the domain. Default: ``True``.
		:returns:             The field, or ``None`` if the unit has no ports.
		"""
		if len(unit.PortItems) == 0:
			return None

		entries: list[tuple[Iterable[str], str, str, DocumentedEntityMixin]] = []
		for item in unit.PortItems:
			mode =    str(item.Mode) if isinstance(item, InterfaceItemWithModeMixin) else ""
			subtype = self._SubtypeOrModeView(item)
			default = "" if (expression := getattr(item, "DefaultExpression", None)) is None else self._Format(expression)

			declaration = " ".join(part for part in (mode, subtype) if part != "")
			entries.append((item.Identifiers, declaration, default, item))

		return self._InterfaceField("Ports", "port" if objects else None, qualifiedName, entries)

	def _InterfaceFields(
		self,
		unit:          Entity | Component,
		qualifiedName: str,
		*,
		objects:       bool = True
	) -> Nullable[nodes.field_list]:
		"""
		Create the fields of an entity's or component's interface: its generics and its ports.

		:param unit:          The entity or component.
		:param qualifiedName: The unit's qualified name.
		:param objects:       Optional, whether the generics and ports are objects of the domain. Default: ``True``.
		:returns:             The fields, or ``None`` if the unit has neither generics nor ports.
		"""
		fields = self._FieldList()
		if (generics := self._Generics(unit, qualifiedName, objects=objects)) is not None:
			fields += generics

		if (ports := self._Ports(unit, qualifiedName, objects=objects)) is not None:
			fields += ports

		return fields if len(fields) > 0 else None

	def _EntityReference(self, designName: str, libraryName: str, entityName: str) -> addnodes.pending_xref:
		"""
		Create a reference to an entity's description.

		A configuration and a component refer to their entity. An entity without a description is written as its name,
		without a warning.

		:param designName:  The entity's design.
		:param libraryName: The entity's library.
		:param entityName:  The entity's name.
		:returns:           The reference.
		"""
		reference = addnodes.pending_xref(
			"", refdomain="vhdl", reftype="ent", reftarget=f"{libraryName}.{entityName}", refexplicit=True, refwarn=False,
			refdoc=self.env.docname
		)
		reference["vhdl:design"] =  designName
		reference["vhdl:library"] = libraryName
		reference += nodes.literal(entityName, entityName)

		return reference

	@abstractmethod
	def _Interface(self, unit: DesignUnit, library: Library, qualifiedName: str, content: addnodes.desc_content) -> None:
		"""
		Write a unit's public interface into its description.

		:param unit:          The design unit.
		:param library:       The unit's library.
		:param qualifiedName: The unit's qualified name.
		:param content:       The unit's description content.
		"""


@export
class EntityDirective(DesignUnitDirective, SymbolDirectiveMixin):
	"""
	The directive ``vhdl:entity``: an entity's declaration, documentation, symbol, generics, ports and architectures.

	.. code-block:: rst

	   .. vhdl:entity:: lib_Utilities.Counter
	      :architectures: multiple

	Each generic, port and listed architecture is an object of the domain: ``:vhdl:generic:`Counter.BITS```,
	``:vhdl:port:`Counter.Clock``` and ``:vhdl:arch:`Counter.rtl```. Option ``:architectures:`` - default:
	``vhdl_architectures`` - lists the architectures ``always``, only for ``multiple`` architectures, or ``never``;
	option ``:architecture-descriptions:`` - default: ``vhdl_architecture_descriptions`` - shows or hides their
	documentation. Option ``:style:`` - default: ``vhdl_style`` - selects the style of the generics and ports, see
	:class:`InterfaceStyle`. Option ``:symbol:`` - default: ``vhdl_symbol`` - shows or hides the entity's interface
	symbol.
	"""

	directiveName: ClassVar[str] = "vhdl:entity"  #: Name the directive is invoked by.

	option_spec = {
		**DesignUnitDirective.option_spec,
		"architectures":             ArchitectureListing.Parse,
		"architecture-descriptions": ArchitectureDescriptions.Parse,
		"style":                     InterfaceStyle.Parse,
		"symbol":                    SymbolDisplay.ParseOption,
	}  #: The options of every design-unit directive, which architectures are listed, with or without documentation, the
	#: style of the interface lists, and whether the interface symbol is drawn.

	_KEYWORD:     ClassVar[str] = "entity"    #: The unit's keyword in VHDL.
	_COLLECTION:  ClassVar[str] = "Entities"  #: The collection of :class:`~pyVHDLModel.Library` holding entities.
	_OBJECT_TYPE: ClassVar[str] = "entity"    #: The unit's object type in the domain.

	def _Interface(self, unit: DesignUnit, library: Library, qualifiedName: str, content: addnodes.desc_content) -> None:
		"""
		Write an entity's interface symbol, generics, ports and architectures.

		The symbol is drawn with ``:symbol: show`` - default: ``vhdl_symbol`` -, if the entity has generics or ports.

		The architectures are listed per option ``:architectures:`` - default: ``vhdl_architectures`` -: ``always``, only
		for more than one architecture (``multiple``), or ``never``. With ``:architecture-descriptions: hide`` - default:
		``vhdl_architecture_descriptions`` -, a listed architecture shows its declaration only.

		:param unit:          The entity.
		:param library:       The entity's library.
		:param qualifiedName: The entity's qualified name.
		:param content:       The entity's description content.
		"""
		entity: Entity = unit  # type: ignore[assignment]
		if (
			self.options.get("symbol", self.config.vhdl_symbol) is SymbolDisplay.Show
			and len(entity.GenericItems) + len(entity.PortItems) > 0
		):
			content += self._Symbol(entity)

		self._style = self._InterfaceStyle()
		if (fields := self._InterfaceFields(entity, qualifiedName)) is not None:
			content += fields

		listing = self.options.get("architectures", self.config.vhdl_architectures)
		if (
			(count := len(entity.Architectures)) == 0
			or listing is ArchitectureListing.Never
			or (listing is ArchitectureListing.Multiple and count == 1)
		):
			return

		descriptions = self.options.get("architecture-descriptions", self.config.vhdl_architecture_descriptions)
		content += nodes.rubric("Architectures", "Architectures")
		for architecture in entity.Architectures.values():
			description, archContent, index = self._Description(
				"architecture", f"{qualifiedName}.{architecture.Identifier}", ["architecture"], architecture.Identifier,
				f"{architecture.Identifier} (VHDL architecture of {entity.Identifier} in {library.Identifier})",
				[addnodes.desc_annotation(" of ", "", addnodes.desc_sig_space(), addnodes.desc_sig_keyword("of", "of"),
					addnodes.desc_sig_space()), addnodes.desc_addname(entity.Identifier, entity.Identifier)]
			)
			if descriptions is ArchitectureDescriptions.Show:
				archContent.extend(self._Documentation(architecture.Documentation))

			content += index
			content += description


@export
class PackageDirective(DesignUnitDirective):
	"""
	The directive ``vhdl:package``: a package's declaration, documentation, generics, and - in declaration order - its
	types, subtypes, constants, signals, shared variables, components, mode views and subprograms.

	.. code-block:: rst

	   .. vhdl:package:: lib_Utilities.Utilities_pkg

	Each declaration is an object of the domain: ``:vhdl:type:`Utilities_pkg.freq```,
	``:vhdl:const:`Utilities_pkg.IS_SIMULATION```, ``:vhdl:comp:`Utilities_pkg.Debouncer```,
	``:vhdl:view:`Streams_pkg.Source``` and ``:vhdl:func:`Utilities_pkg.to_index(natural, positive)```. A subprogram's
	qualified name ends in its signature, the type marks of its parameters. A protected type's methods are objects too,
	named after the type: ``:vhdl:proc:`T_ERROR_COUNTER.Increment```. A component's generics and ports are no objects: a
	reference to a port names the entity's port. Option ``:style:`` - default: ``vhdl_style`` - selects the style of the
	interface lists, see :class:`InterfaceStyle`.

	A declaration - or method - without documentation comment is described only with ``:undoc-members:``, the default
	of ``vhdl_undoc_members``; ``:no-undoc-members:`` leaves it out, as Sphinx' autodoc does. An interface - generics,
	ports, parameters, a record's elements, a physical type's units - is always complete.
	"""

	directiveName: ClassVar[str] = "vhdl:package"  #: Name the directive is invoked by.

	option_spec = {
		**DesignUnitDirective.option_spec,
		"style":            InterfaceStyle.Parse,
		"undoc-members":    directives.flag,
		"no-undoc-members": directives.flag,
	}  #: The options of every design-unit directive, the style of the interface lists, and whether undocumented
	#: declarations are described.

	_KEYWORD:     ClassVar[str] = "package"   #: The unit's keyword in VHDL.
	_COLLECTION:  ClassVar[str] = "Packages"  #: The collection of :class:`~pyVHDLModel.Library` holding packages.
	_OBJECT_TYPE: ClassVar[str] = "package"   #: The unit's object type in the domain.

	_TYPE_VARIANTS: ClassVar[dict[type[BaseType], str]] = {
		EnumeratedType: "enumeration",
		IntegerType:    "integer",
		RealType:       "real",
		PhysicalType:   "physical",
		ArrayType:      "array",
		RecordType:     "record",
		AccessType:     "access",
		FileType:       "file",
		ProtectedType:  "protected",
	}  #: The variant of a type's description, by kind of type.

	_POPUP_MEMBERS: ClassVar[int] = 8  #: The number of elements, literals or units a popup lists at most.

	_undocumentedMembers: bool  #: Whether declarations without documentation comment are described.

	def _Interface(self, unit: DesignUnit, library: Library, qualifiedName: str, content: addnodes.desc_content) -> None:
		"""
		Write a package's generics and declarations.

		A declaration without documentation comment is written only if undocumented members are described: with option
		``:undoc-members:``, else not with ``:no-undoc-members:``, else per ``vhdl_undoc_members``.

		:param unit:          The package.
		:param library:       The package's library.
		:param qualifiedName: The package's qualified name.
		:param content:       The package's description content.
		"""
		package: Package = unit  # type: ignore[assignment]
		self._style = self._InterfaceStyle()
		if "undoc-members" in self.options:
			self._undocumentedMembers = True
		elif "no-undoc-members" in self.options:
			self._undocumentedMembers = False
		else:
			self._undocumentedMembers = self.config.vhdl_undoc_members

		if (generics := self._Generics(package, qualifiedName)) is not None:
			content += self._FieldList(generics)

		for item in package.DeclaredItems:
			if not self._undocumentedMembers and self._DocumentationText(getattr(item, "Documentation", None)) == "":
				continue
			elif isinstance(item, BaseType):
				self._Type(content, qualifiedName, item)
			elif isinstance(item, Constant):
				self._Objects(content, "constant", ["constant"], qualifiedName, item)
			elif isinstance(item, DeferredConstant):
				self._Objects(content, "constant", ["deferred", "constant"], qualifiedName, item)
			elif isinstance(item, Signal):
				self._Objects(content, "signal", ["signal"], qualifiedName, item)
			elif isinstance(item, SharedVariable):
				self._Objects(content, "variable", ["shared", "variable"], qualifiedName, item)
			elif isinstance(item, Component):
				self._Component(content, qualifiedName, item)
			elif isinstance(item, ModeViewDeclaration):
				self._ModeView(content, qualifiedName, item)
			elif isinstance(item, (Function, Procedure)):
				self._Subprogram(content, qualifiedName, item)

	def _Declaration(
		self,
		content:       addnodes.desc_content,
		objectType:    str,
		qualifiedName: str,
		name:          str,
		suffix:        Iterable[Node],
		documentation: Nullable[str],
		keywords:      Nullable[list[str]] = None,
		variants:      Iterable[str] = (),
		members:       Iterable[Node] = ()
	) -> addnodes.desc_content:
		"""
		Write a declaration of a package - or a method of a protected type - as a description of its own, and note its
		popup in the domain: the library and design unit declaring it - and the protected type, for a method -, its
		signature, the first paragraph of its documentation, and the list of members.

		:param content:       The description content of the package or protected type.
		:param objectType:    The declaration's object type, as ``constant``.
		:param qualifiedName: The qualified name of the package or protected type.
		:param name:          The declared name, with a subprogram's signature.
		:param suffix:        The nodes following the name.
		:param documentation: The declaration's documentation comment.
		:param keywords:      Optional, the VHDL keywords preceding the name. Default: the object type.
		:param variants:      Optional, the variants of the object type, as ``["deferred"]``. Default: none.
		:param members:       Optional, the popup's list of members, see :meth:`_PopupMembers`. Default: none.
		:returns:             The declaration's description content, holding its documentation.
		"""
		displayName = name.partition("(")[0]
		owner =       qualifiedName.split(".", 2)[2]
		description, declarationContent, index = self._Description(
			objectType, f"{qualifiedName}.{name}", [objectType] if keywords is None else keywords, displayName,
			f"{displayName} (VHDL {objectType} in {owner})", suffix, variants
		)
		documentationNodes = self._Documentation(documentation)
		if "no-index" not in self.options:
			signature: addnodes.desc_signature = description[0]  # type: ignore[assignment]
			location = qualifiedName.split(".", 1)[1]
			popup =    PopupNode("", "", classes=["vhdl-popup", "no-search"])
			popup += nodes.inline(location, location, classes=["vhdl-popup-location"])
			popup += nodes.inline("", "", *popupContent(signature), classes=["vhdl-popup-signature"])
			if len(documentationNodes) > 0 and isinstance(first := documentationNodes[0], nodes.paragraph):
				popup += nodes.inline("", "", *popupContent(first), classes=["vhdl-popup-documentation"])

			popup.extend(members)
			self._Domain().NotePopup(objectType, f"{qualifiedName}.{name}", signature.astext(), popup)

		declarationContent.extend(documentationNodes)
		content += index
		content += description

		return declarationContent

	def _Type(self, content: addnodes.desc_content, qualifiedName: str, item: BaseType) -> None:
		"""
		Write a type or subtype declaration: its definition as pyVHDLModel's writer writes it, a record type's elements,
		a physical type's units and a protected type's methods. Its popup lists the elements, the units, or an
		enumeration's literals.

		The signature shows the definition's first line, e.g. ``is array (natural range <>) of T_BCD`` or ``is record``.
		A protected type's methods are descriptions of their own in the type's description, as a Python class' methods -
		without documentation comment only if undocumented members are described -; the protected type body isn't public
		interface.

		:param content:       The package's description content.
		:param qualifiedName: The package's qualified name.
		:param item:          The type or subtype.
		"""
		keyword =     "subtype" if isinstance(item, Subtype) else "type"
		prefix =      f"{keyword} {item.Identifier}"
		declaration = self._Format(item).strip().partition("\n")[0].removesuffix(";")

		suffix: list[Node] = []
		if declaration.startswith(prefix) and (definition := declaration[len(prefix):]) != "":
			suffix.append(addnodes.desc_annotation("", "", *self._TypeReferences(definition, item, qualifiedName)))

		variants = [variant for kind, variant in self._TYPE_VARIANTS.items() if isinstance(item, kind)]
		members: list[Node] = []
		if isinstance(item, RecordType):
			entries = [(element.Identifiers, self._Format(element.Subtype), "", element) for element in item.Elements]
			members = self._PopupMembers(
				"Elements", [f"{', '.join(identifiers)} : {subtype}" for identifiers, subtype, *_ in entries]
			)
		elif isinstance(item, PhysicalType):
			units = [
				(unit, "" if unit.Value is None else self._Format(unit.Value))
				for unit in (item.PrimaryUnit, *item.SecondaryUnits)
			]
			members = self._PopupMembers(
				"Units", [unit.Identifier if value == "" else f"{unit.Identifier} = {value}" for unit, value in units]
			)
		elif isinstance(item, EnumeratedType):
			members = self._PopupMembers("Literals", [literal.Value for literal in item.Literals])

		typeContent = self._Declaration(
			content, keyword, qualifiedName, item.Identifier, suffix, item.Documentation, variants=variants, members=members
		)
		if isinstance(item, RecordType) and len(entries) > 0:
			typeContent += self._FieldList(self._InterfaceField("Elements", None, qualifiedName, entries))
		elif isinstance(item, PhysicalType):
			bodies: list[list[Node]] = []
			for unit, value in units:
				paragraph = nodes.paragraph("", "", addnodes.literal_strong(unit.Identifier, unit.Identifier))
				if value != "":
					paragraph += nodes.Text(" = ")
					paragraph += addnodes.literal_emphasis(value, value)

				bodies.append(self._Item(paragraph, unit.Documentation))

			typeContent += self._FieldList(self._Field("Units", bodies))
		elif isinstance(item, ProtectedType):
			for method in item.Methods:
				if self._undocumentedMembers or self._DocumentationText(method.Documentation) != "":
					self._Subprogram(typeContent, f"{qualifiedName}.{item.Identifier}", method, method=True)

	@classmethod
	def _PopupMembers(cls, label: str, members: list[str]) -> list[Node]:
		"""
		Create a popup's list of members - a record's elements, an enumeration's literals or a physical type's units -:
		the label and the first :attr:`_POPUP_MEMBERS` members, followed by ``...`` if there are more.

		:param label:   The label, as ``Elements``.
		:param members: The members, each as text, e.g. ``Modulo : positive``.
		:returns:       The list's node, or nothing if there are no members.
		"""
		if len(members) == 0:
			return []

		memberList = nodes.inline(
			"", "", nodes.inline(label, label, classes=["vhdl-popup-label"]), classes=["vhdl-popup-members"]
		)
		for member in members[:cls._POPUP_MEMBERS]:
			memberList += nodes.inline(member, member, classes=["vhdl-popup-member"])

		if len(members) > cls._POPUP_MEMBERS:
			memberList += nodes.inline("...", "...", classes=["vhdl-popup-member"])

		return [memberList]

	def _Component(self, content: addnodes.desc_content, qualifiedName: str, item: Component) -> None:
		"""
		Write a component declaration: the entity it is bound to, its generics and its ports.

		The field *Entity* refers to the entity of the same name in the package's library, if pyVHDLModel linked the
		component to it.

		:param content:       The package's description content.
		:param qualifiedName: The package's qualified name.
		:param item:          The component.
		"""
		componentContent = self._Declaration(
			content, "component", qualifiedName, item.Identifier, [], item.Documentation
		)
		fields = self._InterfaceFields(item, f"{qualifiedName}.{item.Identifier}", objects=False)
		if (entity := item.Entity) is not None:
			reference = self._EntityReference(qualifiedName.partition(".")[0], entity.Library.Identifier, entity.Identifier)
			if fields is None:
				fields = self._FieldList()

			fields.insert(0, self._Field("Entity", [[nodes.paragraph("", "", reference)]]))

		if fields is not None:
			componentContent += fields

	def _ModeView(self, content: addnodes.desc_content, qualifiedName: str, item: ModeViewDeclaration) -> None:
		"""
		Write a mode view declaration (VHDL-2019): the subtype it applies to and its elements.

		An element shows its mode, or the mode view it's declared with, e.g. ``view Source`` or ``view (Source)``.

		:param content:       The package's description content.
		:param qualifiedName: The package's qualified name.
		:param item:          The mode view.
		"""
		entries: list[tuple[Iterable[str], str, str, ModeViewElement]] = []
		for element in item.Elements:
			mode = str(element.Mode) if isinstance(element, SimpleModeViewElement) else self._SubtypeOrModeView(element)
			entries.append((element.Identifiers, mode, "", element))

		subtype =     self._TypeReferences(f" of {self._Format(item.Subtype)}", item, qualifiedName)
		viewContent = self._Declaration(
			content, "view", qualifiedName, item.Identifier, [addnodes.desc_annotation("", "", *subtype)],
			item.Documentation,
			members=self._PopupMembers("Elements", [f"{', '.join(names)} : {mode}" for names, mode, *_ in entries])
		)
		if len(entries) > 0:
			viewContent += self._FieldList(self._InterfaceField("Elements", None, qualifiedName, entries))

	def _Objects(
		self,
		content:       addnodes.desc_content,
		objectType:    str,
		keywords:      list[str],
		qualifiedName: str,
		item:          Constant | DeferredConstant | Signal | SharedVariable
	) -> None:
		"""
		Write an object declaration - a constant, signal or shared variable -, a description per identifier: its subtype
		and its default value.

		A deferred constant has no value in the package, its signature is marked ``deferred constant``; a shared variable
		has no default value.

		:param content:       The package's description content.
		:param objectType:    The objects' object type, as ``signal``.
		:param keywords:      The VHDL keywords preceding the name, as ``["shared", "variable"]``.
		:param qualifiedName: The package's qualified name.
		:param item:          The object declaration.
		"""
		text = f" : {self._Format(item.Subtype)}"
		if isinstance(item, WithDefaultExpressionMixin) and item.DefaultExpression is not None:
			text += f" := {self._Format(item.DefaultExpression)}"

		for identifier in item.Identifiers:
			suffix = [addnodes.desc_annotation("", "", *self._TypeReferences(text, item, qualifiedName))]
			self._Declaration(
				content, objectType, qualifiedName, identifier, suffix, item.Documentation, keywords,
				["deferred"] if isinstance(item, DeferredConstant) else []
			)

	def _Subprogram(
		self,
		content:       addnodes.desc_content,
		qualifiedName: str,
		subprogram:    Function | Procedure,
		*,
		method:        bool = False
	) -> None:
		"""
		Write a function or procedure with its parameter list - and a function's return type - as a declaration.

		A generic subprogram's signature shows the names of its generics before the parameter list, as Sphinx writes a
		Python function's type parameters; its description has the field *Generics*, as an entity's. A parameter shows
		its mode, if the declaration gives one, its subtype and its default value. If a parameter is documented, the
		description has the field *Parameters*, as an entity's *Ports*. The description's variants are ``impure``,
		``generic`` and ``method``.

		:param content:       The description content of the package or protected type.
		:param qualifiedName: The qualified name of the package or protected type.
		:param subprogram:    The subprogram.
		:param method:        Optional, whether the subprogram is a method of a protected type. Default: ``False``.
		"""
		parameters = addnodes.desc_parameterlist()
		entries: list[tuple[Iterable[str], str, str, DocumentedEntityMixin]] = []
		for item in subprogram.ParameterItems:
			mode =    str(item.Mode) if isinstance(item, InterfaceItemWithModeMixin) else ""
			subtype = self._SubtypeOrModeView(item)
			default = "" if (expression := getattr(item, "DefaultExpression", None)) is None else self._Format(expression)

			declaration = " ".join(part for part in (mode, subtype) if part != "")
			for identifier in item.Identifiers:
				text = identifier if declaration == "" else f"{identifier} : {declaration}"
				if default != "":
					text += f" := {default}"

				parameters += addnodes.desc_parameter("", "", *self._TypeReferences(text, item, qualifiedName))

			entries.append((item.Identifiers, declaration, default, item))

		suffix: list[Node] = [parameters]
		variants: list[str] = ["method"] if method else []
		if len(subprogram.GenericItems) > 0:
			variants.append("generic")
			typeParameters = addnodes.desc_type_parameter_list()
			for generic in subprogram.GenericItems:
				for designator in self._Designators(generic):
					typeParameters += addnodes.desc_type_parameter(designator, designator)

			suffix.insert(0, typeParameters)

		if isinstance(subprogram, Function):
			objectType = "function"
			keywords =   ["function"] if subprogram.IsPure else ["impure", "function"]
			returnType = self._Format(subprogram.ReturnType)
			if not subprogram.IsPure:
				variants.append("impure")

			suffix.append(addnodes.desc_returns("", "", *self._TypeReferences(returnType, subprogram, qualifiedName)))
		else:
			objectType = "procedure"
			keywords =   ["procedure"]

		signature = ", ".join(subprogram.Signature.ParameterTypeNames)
		subprogramContent = self._Declaration(
			content, objectType, qualifiedName, f"{subprogram.Identifier}({signature})", suffix, subprogram.Documentation,
			keywords, variants
		)
		fields = self._FieldList()
		if (generics := self._Generics(subprogram, qualifiedName, objects=False)) is not None:
			fields += generics

		if any(item.Documentation is not None for *_, item in entries):
			fields += self._InterfaceField("Parameters", None, qualifiedName, entries)

		if len(fields) > 0:
			subprogramContent += fields


@export
class ContextDirective(DesignUnitDirective):
	"""
	The directive ``vhdl:context``: a context's declaration, documentation and context items - its library clauses, use
	clauses and context references, in this order.

	.. code-block:: rst

	   .. vhdl:context:: lib_Utilities.Utilities_ctx
	"""

	directiveName: ClassVar[str] = "vhdl:context"  #: Name the directive is invoked by.

	_KEYWORD:     ClassVar[str] = "context"   #: The unit's keyword in VHDL.
	_COLLECTION:  ClassVar[str] = "Contexts"  #: The collection of :class:`~pyVHDLModel.Library` holding contexts.
	_OBJECT_TYPE: ClassVar[str] = "context"   #: The unit's object type in the domain.

	def _Interface(self, unit: DesignUnit, library: Library, qualifiedName: str, content: addnodes.desc_content) -> None:
		"""
		Write a context's context items, as VHDL source text: its library clauses, use clauses and context references.

		:param unit:          The context.
		:param library:       The context's library.
		:param qualifiedName: The context's qualified name.
		:param content:       The context's description content.
		"""
		context: Context = unit  # type: ignore[assignment]
		lines = []
		for keyword, items in (
			("library", context.LibraryReferences),
			("use",     context.PackageReferences),
			("context", context.ContextReferences)
		):
			for item in items:
				lines.append(f"{keyword} {', '.join(self._Format(symbol) for symbol in item.Symbols)};")

		if len(lines) > 0:
			code = "\n".join(lines)
			content += nodes.literal_block(code, code, language="vhdl")


@export
class ConfigurationDirective(DesignUnitDirective):
	"""
	The directive ``vhdl:configuration``: a configuration's declaration - with the entity it configures, referring to
	the entity's description - and documentation.

	.. code-block:: rst

	   .. vhdl:configuration:: lib_StopWatch.seg7_Display_cfg
	"""

	directiveName: ClassVar[str] = "vhdl:configuration"  #: Name the directive is invoked by.

	_KEYWORD:     ClassVar[str] = "configuration"   #: The unit's keyword in VHDL.
	_COLLECTION:  ClassVar[str] = "Configurations"  #: The collection of :class:`~pyVHDLModel.Library` holding them.
	_OBJECT_TYPE: ClassVar[str] = "configuration"   #: The unit's object type in the domain.

	def _Interface(self, unit: DesignUnit, library: Library, qualifiedName: str, content: addnodes.desc_content) -> None:
		"""
		Write the entity a configuration configures, referring to the entity's description.

		:param unit:          The configuration.
		:param library:       The configuration's library.
		:param qualifiedName: The configuration's qualified name.
		:param content:       The configuration's description content.
		"""
		configuration: Configuration = unit  # type: ignore[assignment]
		reference = self._EntityReference(
			qualifiedName.partition(".")[0], library.Identifier, self._Format(configuration.Entity)
		)
		content += nodes.paragraph("", "Configures entity ", reference, nodes.Text("."))
