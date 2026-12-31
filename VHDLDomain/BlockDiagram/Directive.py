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
The directive ``vhdl:blockdiagram``, which draws the inside of an architecture as block diagram.

The architecture is converted by :class:`~VHDLDomain.BlockDiagram.VHDL.BlockDiagramBuilder`, laid out by
:class:`~VHDLDomain.BlockDiagram.Drawing.BlockDiagramLayout`, and drawn by
:class:`~VHDLDomain.BlockDiagram.Drawing.BlockDiagramCanvasBuilder`. HTML shows inline SVG or a PNG image, LaTeX a TikZ
picture or a PNG image. Every other builder writes the picture's text, a listing of the blocks and their pins.
"""
from __future__                       import annotations

from typing                           import ClassVar, Optional as Nullable

from docutils.nodes                   import Node
from docutils.parsers.rst             import directives
from sphinx.util.logging              import getLogger

from pyTooling.Decorators             import export
from pyTooling.Sphinx.Drawing         import DiagramDirection, LegendPosition
from pyTooling.Warning                import WarningCollector

from pyVHDLModel                      import Design
from pyVHDLModel.DesignUnit           import Architecture

from VHDLDomain.BlockDiagram          import Block, Connection, ConnectionKind
from VHDLDomain.BlockDiagram.Drawing  import BlockDiagramCanvasBuilder, BlockDiagramLayout
from VHDLDomain.BlockDiagram.VHDL     import BlockDiagramBuilder
from VHDLDomain.Graph.Directive       import DrawingDirective
from VHDLDomain.Options               import parseBoolean
from VHDLDomain.Symbol                import Pin, PinSide


_logger = getLogger(__name__)


@export
class BlockDiagramDirective(DrawingDirective):
	"""
	The directive ``vhdl:blockdiagram``: the block diagram of an architecture.

	.. code-block:: rst

	   .. vhdl:blockdiagram:: lib_StopWatch.toplevel(rtl)
	      :processes: no

	The argument names an architecture as ``[library.]entity(architecture)``; the architecture's name can be left out, if
	the entity has only one. Option ``:processes: no`` leaves out processes, concurrent signal assignments and concurrent
	procedure calls. Option ``:symbols: no`` draws instances as plain boxes, without the marks of an interface symbol.
	Option ``:depth:`` draws the architectures of the instances in their blocks, up to that number of levels.

	What the diagram lacks, e.g. a generate statement, is warned about (warning type ``vhdl.blockdiagram``).
	"""

	directiveName: ClassVar[str] =              "vhdl:blockdiagram"           #: Name the directive is invoked by.
	_DIRECTION:    ClassVar[DiagramDirection] = DiagramDirection.LeftToRight  #: Input ports left, output ports right.

	_ARROWS: ClassVar[dict[ConnectionKind, str]] = {
		ConnectionKind.Reader:        "<-",
		ConnectionKind.Driver:        "->",
		ConnectionKind.Bidirectional: "<->",
	}  #: The sign between a pin and its signal in the listing, by the kind of the connection.

	required_arguments =        1     #: The architecture's name.
	final_argument_whitespace = True  #: A space may be between the entity's and the architecture's name.
	option_spec =               {
		**DrawingDirective.option_spec,
		"depth":     directives.nonnegative_int,
		"processes": parseBoolean,
		"symbols":   parseBoolean,
	}  #: The options of every picture; the levels of instances showing their content; whether processes are drawn;
	#: whether instances are drawn like interface symbols.

	def run(self) -> list[Node]:
		"""
		Find the architecture, convert it into a block diagram, and render the picture.

		:returns: The picture's node - in a figure, if it has a caption -, or nothing if the architecture isn't found.
		"""
		_, design = self._CurrentDesign()
		if design is None or (architecture := self._Architecture(design, self.arguments[0].strip())) is None:
			return []

		for document in design.Documents:
			self.env.note_dependency(str(document.Path))

		with WarningCollector() as warnings:
			diagram = BlockDiagramBuilder(
				self._Format, depth=self.options.get("depth", 0), processes=self.options.get("processes", True)
			).Build(architecture)

		# an architecture instantiated several times is warned about once
		for warning in dict.fromkeys(str(warning) for warning in warnings):
			_logger.warning(
				f"{self.directiveName}: {warning}",
				location=self.get_location(), type=self._WARNING_TYPE, subtype="blockdiagram"
			)

		canvas = BlockDiagramCanvasBuilder(self.options.get("symbols", True)).BuildWithLegend(
			BlockDiagramLayout(self._LayoutDirection()).Compute(diagram), self.options.get("legend", LegendPosition.Hidden)
		)

		return self._Picture(
			canvas, f"Block diagram of {architecture.Library.Identifier}.{diagram.Name}", self._Text(diagram),
			"vhdl-blockdiagram"
		)

	def _Architecture(self, design: Design, name: str) -> Nullable[Architecture]:
		"""
		Find the architecture the argument names.

		A name matching no architecture, and an entity with several architectures, are warned about.

		:param design: The design.
		:param name:   The architecture's name, as ``[library.]entity[(architecture)]``.
		:returns:      The architecture, or ``None``.
		"""
		unitName, _, architectureName = "".join(name.split()).removesuffix(")").partition("(")
		libraryName, _, entityName =    unitName.rpartition(".")
		if libraryName == "" and (libraryName := self.env.ref_context.get("vhdl:library", "")) == "":
			_logger.warning(
				f"{self.directiveName}: No library: name it as '<library>.{name}' or place a 'vhdl:library' before it.",
				location=self.get_location(), type=self._WARNING_TYPE, subtype="library"
			)
			return None

		library = design.Libraries.get(libraryName.lower(), None)
		if library is None or (entity := library.Entities.get(entityName.lower(), None)) is None:
			_logger.warning(
				f"{self.directiveName}: Entity '{unitName}' is not in design '{design.Name}'.",
				location=self.get_location(), type=self._WARNING_TYPE, subtype="blockdiagram"
			)
			return None

		architectures = entity.Architectures
		names =         ", ".join(sorted(architecture.Identifier for architecture in architectures.values()))
		if architectureName != "":
			if (architecture := architectures.get(architectureName.lower(), None)) is None:
				_logger.warning(
					f"{self.directiveName}: Entity '{entity.Identifier}' has no architecture '{architectureName}', "
					f"architectures: {names}.",
					location=self.get_location(), type=self._WARNING_TYPE, subtype="blockdiagram"
				)

			return architecture
		elif len(architectures) != 1:
			_logger.warning(
				f"{self.directiveName}: '{name}' names no architecture: entity '{entity.Identifier}' has {len(architectures)}"
				f"{'' if names == '' else f' ({names})'}.",
				location=self.get_location(), type=self._WARNING_TYPE, subtype="blockdiagram"
			)
			return None

		return next(iter(architectures.values()))

	@classmethod
	def _Text(cls, diagram: Block) -> str:
		"""
		List the blocks of a diagram with their pins, each with the signal it is connected to.

		A pin's line starts with its side. An arrow after the pin's name shows, if the pin reads (``<-``) or drives
		(``->``) the signal, or both (``<->``). A pin without arrow isn't connected; for a port of the diagram, no statement
		uses it. The blocks in an instance's block follow it, indented.

		:param diagram: The diagram.
		:returns:       The text.
		"""
		connections: dict[Pin, Connection] = {}
		lines = []

		def write(block: Block, indentation: str) -> None:
			"""
			Nested function for recursion.

			:param block:       The block, whose pins' connections are known.
			:param indentation: The indentation of the block's name.
			"""
			lines.append(f"{indentation}{block.Name if block.UnitName is None else f'{block.Name} : {block.UnitName}'}")
			for pin in block.Pins:
				line = f"{indentation}  {'left' if pin.Side is PinSide.Left else 'right':<5} {pin.Name}"
				if pin in connections:
					connection = connections[pin]
					signalName = connection.Parent.Name if connection.Actual is None else connection.Actual
					line += f" {cls._ARROWS[connection.Kind]} {signalName}"

				lines.append(line)

			for net in block.Nets:
				for connection in net.Connections:
					if connection.Pin.Parent.Parent is not block:
						connections[connection.Pin] = connection

			for innerBlock in block.Blocks:
				write(innerBlock, indentation if block is diagram else f"{indentation}  ")

		write(diagram, "")

		return "\n".join(lines)
