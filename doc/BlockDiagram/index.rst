.. _DATA/BlockDiagram:

Block Diagrams
##############

A block diagram is a picture of an architecture's inside: a block for each instance, process and concurrent assignment,
and a net for each signal connecting them. The entity's ports are the pins of the diagram itself.

The package :mod:`VHDLDomain.BlockDiagram` describes a diagram in a data model, which knows nothing about VHDL and
nothing about the format drawing it. :class:`~VHDLDomain.BlockDiagram.VHDL.BlockDiagramBuilder` fills the model from an
architecture of a design read by pyVHDLModel. The directive ``vhdl:blockdiagram`` draws a diagram, see
:ref:`DIR/blockdiagram`.

.. contents:: Table of Contents
   :local:


.. _DATA/BlockDiagram/Model:

Data Model
**********

.. tree::

   - :class:`~VHDLDomain.BlockDiagram.Block`          | the diagram, an architecture
     - :class:`~VHDLDomain.Symbol.PinGroup`           | the entity's ports
       - :class:`~VHDLDomain.Symbol.Pin`              | a port
     - :class:`~VHDLDomain.BlockDiagram.Block`        | e.g. an instance or a process
       - :class:`~VHDLDomain.Symbol.PinGroup`         | the block's pins
         - :class:`~VHDLDomain.Symbol.Pin`            | e.g. a port of the instance
     - :class:`~VHDLDomain.BlockDiagram.Net`          | a signal
       - :class:`~VHDLDomain.BlockDiagram.Connection` | a pin connected to the signal

A block is an :class:`~VHDLDomain.Symbol.InterfaceSymbol` (see :ref:`DATA/Symbol/Model`), so it has the same pins as the
interface symbol of a design unit: with a side, a type label, and marks for clocks, resets, buses and low-active pins.
In addition, it has a kind (:class:`~VHDLDomain.BlockDiagram.BlockKind`) and contains blocks and nets. Each element is
created with its parent (``parent=...``) and appends itself to it.


.. _DATA/BlockDiagram/Model/Block:

Block
=====

**Condensed definition of class** :class:`~VHDLDomain.BlockDiagram.Block`:

.. condensed-class:: VHDLDomain.BlockDiagram.Block


.. _DATA/BlockDiagram/Model/Net:

Net and Connection
==================

A net has a :class:`~VHDLDomain.BlockDiagram.Connection` for each pin. Its kind
(:class:`~VHDLDomain.BlockDiagram.ConnectionKind`) states, if the pin drives the net, reads it, or both. The kind is
seen from inside the diagram: the diagram's pin of an input port drives its net.

If a pin is connected to a part of the signal only, or by a conversion,
:attr:`~VHDLDomain.BlockDiagram.Connection.Actual` holds the actual as written, e.g. ``Button(0)``.

**Condensed definition of class** :class:`~VHDLDomain.BlockDiagram.Net`:

.. condensed-class:: VHDLDomain.BlockDiagram.Net

**Condensed definition of class** :class:`~VHDLDomain.BlockDiagram.Connection`:

.. condensed-class:: VHDLDomain.BlockDiagram.Connection


.. _DATA/BlockDiagram/VHDL:

From VHDL to Blocks
*******************

.. code-block:: python

   from pyTooling.Warning            import WarningCollector
   from VHDLDomain.BlockDiagram.VHDL import BlockDiagramBuilder

   architecture = design.Libraries["lib_stopwatch"].Entities["toplevel"].Architectures["rtl"]
   with WarningCollector() as warnings:
     diagram = BlockDiagramBuilder().Build(architecture)

   for block in diagram.Blocks:
     print(block.Name, block.Kind, [pin.Name for pin in block.Pins])

   for warning in warnings:
     print(warning)

The design must be analyzed (:meth:`~pyVHDLModel.Design.Analyze`), so each instance knows its entity or component. An
instance, whose unit isn't resolved, has the pins of its port map, all on the left edge, and is reported by an
:exc:`~VHDLDomain.BlockDiagram.VHDL.UnresolvedUnitWarning`. pyVHDLModel doesn't resolve the instance of a configuration
yet.

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Statement
     - Block
   * - Instance of an entity, a component or a configuration
     - Named by its label. The ports are its pins, with the rules of ``vhdl:symbol`` (see :ref:`DIR/symbol`): mode
       ``in`` on the left edge, all others on the right edge, in the order of their declaration.
   * - Process
     - Named by its label, or ``process``.
   * - Concurrent signal assignment
     - Named by its label, or ``<=``.
   * - Concurrent procedure call
     - Named by its label, or by the procedure.
   * - Assertion
     - None, because it drives no signal.
   * - Generate statement, block statement
     - None: they aren't supported yet. Each one is reported by an
       :exc:`~VHDLDomain.BlockDiagram.VHDL.UndrawnStatementWarning`.

.. rubric:: Processes and concurrent statements

A process, an assignment and a procedure call have a pin for each signal they use: on the right edge, if they drive the
signal, otherwise on the left edge. A signal, which is driven and read by the same statement, has one pin on the right
edge. :class:`~VHDLDomain.BlockDiagram.Signals.SignalCollector` finds the signals:

* A signal in the sensitivity list, in an expression, in a condition or in an index is read.
* The target of an assignment is driven. For a procedure call, the modes of the parameters decide.
* An attribute like ``Data'length`` or ``Data'range`` doesn't read the signal, ``Clock'event`` does.
* An alias is the signal it names.
* A signal, which a function or procedure reads without having it as a parameter, isn't found.

No logic is inferred: a process isn't recognized as a register or a multiplexer.

.. rubric:: Port maps

* ``open``, or no association at all: the pin isn't connected.
* A signal, an element or a slice of a signal, or its conversion: the pin is connected to the net of the signal.
* An expression with signals, e.g. ``Enable => not Busy``: VHDL defines it as a concurrent signal assignment, so it is a
  block, named by the expression.
* Another expression, e.g. ``'0'``: a net without a driver, named by the expression.
* A port, whose elements are associated one by one, has a pin for each of them, e.g. ``Input(0)`` and ``Input(1)``: they
  are connected to different signals.

.. rubric:: Depth

With ``BlockDiagramBuilder(depth=1)``, the block of an instance contains the blocks and nets of its architecture, with
``depth=2`` also the instances in it. A pin of the instance is connected to two nets: to one in the containing block,
and to the net of the port inside. The architecture is the one the instantiation names, or the one analyzed last.

.. rubric:: Without processes

``BlockDiagramBuilder(processes=False)`` leaves out processes, assignments and procedure calls, so the diagram shows the
instances only. A net then may have no driver or no reader. The properties
:attr:`~VHDLDomain.BlockDiagram.Net.HasHiddenDriver` and :attr:`~VHDLDomain.BlockDiagram.Net.HasHiddenReader` tell that
there is one in a statement, which isn't in the diagram.


.. _DATA/BlockDiagram/Drawing:

Layout and Drawing
******************

.. code-block:: python

   from pyTooling.Cartesian2D.Render.SVG import SVGRenderer
   from VHDLDomain.BlockDiagram.Drawing  import BlockDiagramCanvasBuilder, BlockDiagramLayout

   layout = BlockDiagramLayout().Compute(diagram)
   canvas = BlockDiagramCanvasBuilder().Build(layout)
   svg =    SVGRenderer(canvas).Render()

:class:`~VHDLDomain.BlockDiagram.Drawing.BlockDiagramLayout` translates a diagram into a graph for pyTooling's
:class:`~pyTooling.Graph.Layout.Layered.LayeredLayout`:

* The diagram is a compound vertex. The entity's ports are its hierarchical ports, and its blocks are the vertices of a
  subgraph.
* A block containing blocks is a compound vertex, too.
* Each pin is a named port of its block's vertex. The edges of a net share their lines and branch at junctions.
* A net without driver or reader ends at a vertex with the signal's name
  (:class:`~VHDLDomain.BlockDiagram.Drawing.Terminal`).
* All lines of a net with several drivers and several readers pass one point
  (:class:`~VHDLDomain.BlockDiagram.Drawing.Junction`), as does a net, which connects two pins of the same block.

:class:`~VHDLDomain.BlockDiagram.Drawing.BlockDiagramCanvasBuilder` draws the layout. Lines are drawn in the text color
of the page, so a picture fits a light and a dark theme.
