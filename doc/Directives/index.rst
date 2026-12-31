.. _DIR:

Directives
##########

A directive describes an object of a design read into the domain (see :ref:`CONFIG`): a design, a library, or a
design unit - entity, package, context, configuration. ``vhdl:design`` and ``vhdl:library`` also set the design and
library, which the following directives and references of the document are in, until the next one;
``vhdl:current-design`` and ``vhdl:current-library`` only set them. ``vhdl:symbol`` draws an entity's or a component's
interface symbol; ``vhdl:dependency-graph``, ``vhdl:compile-order-graph`` and ``vhdl:hierarchy-graph`` draw a design's
graphs (see :ref:`DIR/graphs`), and ``vhdl:blockdiagram`` the inside of an architecture (see :ref:`DIR/blockdiagram`).

.. contents:: Table of Contents
   :local:


.. _DIR/design:

vhdl:design
***********

.. rst:directive:: .. vhdl:design:: name

   Describe a design: its target and index entry, and the content as the design's description.

   The argument is the design's name, a key of ``vhdl_designs``. Every directive and reference following it in the
   document is in this design. Placed above a page's title, its target is the title, as a label is. A design with
   generated pages lists its library pages in a hidden table of contents (see :ref:`CONFIG/pages`).

   .. rst:directive:option:: no-index

      Describe the design without target and index entry - e.g. a second description of the same design. To make a
      design the current one on its other pages, use :rst:dir:`vhdl:current-design`.

   .. rst:directive:option:: library

      Describe the design's libraries below the content, each by :rst:dir:`vhdl:library` and headed by its name. The
      value are the options of ``vhdl:library`` (see :ref:`DIR/options`). The predefined libraries ``std`` and ``ieee``
      are left out.

   .. code-block:: rst

      .. vhdl:design:: StopWatch
         :library:
            :entity:
               :symbol: show
            :package:

         A stop watch with a 7-segment display.


.. _DIR/library:

vhdl:library
************

.. rst:directive:: .. vhdl:library:: name

   Describe a library: its target and index entry, its documentation, the content, and a table of the library's
   design units - each name referring to the unit's description, if there is one.

   The argument is the library's name. Every directive and reference following it in the document is in this library.

   .. rst:directive:option:: design: name

      The design the library is in. Default: the current design.

   .. rst:directive:option:: no-index

      Describe the library without target and index entry - e.g. a second description of the same library. To make a
      library the current one without describing it, use :rst:dir:`vhdl:current-library`. The option is handed over to
      the descriptions of the design units.

   .. rst:directive:option:: context
                             entity
                             package
                             configuration

      Describe the library's design units of that kind below the table, each by the directive of that name. The value
      are the options of this directive (see :ref:`DIR/options`). A kind without its option is listed in the table only.

   .. code-block:: rst

      .. vhdl:library:: lib_StopWatch
         :design: StopWatch
         :entity:
            :symbol: show
            :architectures: multiple
         :package:


.. _DIR/options:

Options handed over
===================

``vhdl:library`` describes design units, and ``vhdl:design`` describes libraries, by the directives a page would use
too. An option named as such a directive turns the descriptions on, and holds the options for this directive as indented
lines. Every option of the directive can be handed over, except ``design``.

* A setting is searched in this order: the option handed over, the configuration value, e.g. :ref:`CONFIG/symbol`, and
  its default.
* The options are for the automatic descriptions only, not for a ``vhdl:entity`` written on the page. A design unit
  described by both is warned about as a duplicate.
* If the design has generated pages (see :ref:`CONFIG/pages`), its objects are described there. The descriptions of
  ``vhdl:library`` and ``vhdl:design`` are second ones then, without target and index entry. The options of the
  generated pages are set in :ref:`CONFIG/designs`.


.. _DIR/current:

Current design and library
**************************

A page describing neither the design nor the library its directives and references are in, names them by these
directives, as ``py:currentmodule`` does for a Python module. They write nothing, and create no target and index entry.

.. rst:directive:: .. vhdl:current-design:: name

   Make a design the current one: every directive and reference following it in the document is in this design. No
   library is current, until the next :rst:dir:`vhdl:library` or :rst:dir:`vhdl:current-library`.

   The argument is the design's name, a key of ``vhdl_designs``.

.. rst:directive:: .. vhdl:current-library:: name

   Make a library the current one: every directive and reference following it in the document is in this library.

   The argument is the library's name.

   .. rst:directive:option:: design: name

      The design the library is in; it becomes the current design. Default: the current design.

   .. code-block:: rst

      .. vhdl:current-library:: lib_Utilities
         :design: StopWatch

      .. vhdl:entity:: Counter


.. _DIR/units:

Design units
************

A design-unit directive's argument is the unit's name, optionally preceded by its library, e.g.
``lib_Utilities.Counter``; without a library, the unit is in the current one. The unit is described by its declaration,
its documentation comment - without the comment markers ``--``, parsed as reStructuredText or Markdown, see option
``doc-syntax`` below -, the directive's content, and its public interface. The interface's parts are objects of the
domain too, which the roles refer to. The declaration's signature names the library as well, if
:ref:`CONFIG/add-library-names` is set.

Types, default values and parameter subtypes are written as VHDL by pyVHDLModel's writer; an element the writer can't
write yet is written by its name and warned about (warning type ``vhdl.writer``). A type mark - e.g. ``T_BCD`` of
``array (natural range <>) of T_BCD``, or ``unsigned`` of ``unsigned(BITS - 1 downto 0)`` - refers to the type's
description, as :rst:role:`vhdl:type` does, in the unit's design and library - in HTML with the type's declaration as
popup (see :ref:`ROLE/popups`). A type mark of an undescribed type, e.g. ``std_logic``, or of several described types
stays text, without a warning.

Every design-unit directive takes these options:

.. rst:directive:option:: design: name
   :noindex:

   The design the unit is in. Default: the current design.

.. rst:directive:option:: no-index
   :noindex:

   Describe the unit without targets and index entries - e.g. a second description of the same unit.

.. rst:directive:option:: doc-syntax: rest | markdown | gfm
   :noindex:

   The syntax of the unit's documentation comments - and of its generics', ports' and declarations' comments -:
   reStructuredText, CommonMark or GitHub-flavoured Markdown. Default: :ref:`CONFIG/doc-syntax`.


.. _DIR/entity:

vhdl:entity
===========

.. rst:directive:: .. vhdl:entity:: [library.]name

   Describe an entity: its generics, its ports and its architectures.

   The generics and ports are the fields *Generics* and *Ports*, as Sphinx writes a Python function's parameters: per
   declaration its names in bold, its subtype - a port's with the mode -, its default value, and its documentation
   comment after a dash. A declaration with several names, e.g. ``Q0, Q1 : out std_logic``, is one item. A generic
   type, package or subprogram shows its kind: ``type``, ``package``, ``function`` or ``procedure``.

   The architectures follow, each with its documentation comment - which and whether with documentation, set the
   options below.

   .. rst:directive:option:: architectures: always | multiple | never

      Which architectures to list: ``always`` all, ``multiple`` all if there are more than one - e.g. a testbench with
      an architecture per test -, ``never`` none. Default: :ref:`CONFIG/architectures`.

   .. rst:directive:option:: architecture-descriptions: show | hide

      Whether a listed architecture shows its documentation comment, or its declaration only. Default:
      :ref:`CONFIG/architecture-descriptions`.

   .. rst:directive:option:: style: auto | list | table

      The style of the generics and ports: ``list`` - fields, as described above -, ``auto`` - the domain chooses,
      ``list`` -, or ``table``, which isn't supported yet: it is warned about, and written as ``list``. Default:
      :ref:`CONFIG/style`.

   .. rst:directive:option:: symbol: show | hide

      Whether to draw the entity's interface symbol, as :rst:dir:`vhdl:symbol` does, between the description and the
      generics and ports. Without a value, the option means ``show``. An entity without generics and ports, e.g. a
      testbench, has no symbol. Default: :ref:`CONFIG/symbol`.

   .. code-block:: rst

      .. vhdl:entity:: lib_Utilities.Counter
         :architectures: multiple
         :symbol: show

         The counter is used by the debouncer.

   Refer to its parts by ``:vhdl:generic:`Counter.BITS```, ``:vhdl:port:`Counter.Clock``` and
   ``:vhdl:arch:`Counter.rtl```; an architecture not listed is no object.


.. _DIR/package:

vhdl:package
============

.. rst:directive:: .. vhdl:package:: [library.]name

   Describe a package: its generics - the field *Generics*, as an entity's -, and - in declaration order - its
   declarations, each a description of its own with its documentation comment:

   .. list-table::
      :header-rows: 1
      :widths: 25 75

      * - Declaration
        - Description
      * - Type, subtype
        - The definition's first line, as pyVHDLModel's writer writes it, e.g. ``type T_BCD_Vector is array (natural
          range <>) of T_BCD``. A record type has the field *Elements*, a physical type the field *Units*. A protected
          type's methods are descriptions of their own in the type's description, as a Python class' methods; the
          protected type body isn't described.
      * - Constant, signal, shared variable
        - A description per name: the subtype and the value - a constant's, a signal's default value. A deferred
          constant has no value in the package; its signature starts with ``deferred constant``.
      * - Component
        - The field *Entity*, referring to the entity of the same name in the package's library, if pyVHDLModel bound
          the component to it, and the fields *Generics* and *Ports*, as an entity's.
      * - Mode view
        - The subtype the mode view (VHDL-2019) applies to and the field *Elements*: per element its mode, or the mode
          view it is declared with, e.g. ``view Source``. Reading VHDL-2019 needs the key ``version`` in
          :ref:`CONFIG/designs`.
      * - Function, procedure
        - The parameters - with their mode, if the declaration gives one, and their default values - and a function's
          return type. If a parameter is documented, the field *Parameters*. A generic subprogram (VHDL-2008) names its
          generics in brackets before the parameters, as Sphinx writes a Python function's type parameters, e.g.
          ``procedure swap[T_VALUE](A : inout T_VALUE, B : inout T_VALUE)``, and has the field *Generics*.

   .. rst:directive:option:: style: auto | list | table

      The style of the fields *Generics*, *Elements*, *Units*, *Ports* and *Parameters*, as
      :rst:dir:`vhdl:entity:style`. Default: :ref:`CONFIG/style`.

   .. rst:directive:option:: undoc-members

      Describe the declarations - and a protected type's methods - without documentation comment too. Default:
      :ref:`CONFIG/undoc-members`, on.

   .. rst:directive:option:: no-undoc-members

      Describe only the declarations - and methods - with a documentation comment.
      :rst:dir:`vhdl:package:undoc-members` wins over it, as in Sphinx' autodoc. The interface lists - generics, a
      record's elements, a physical type's units, a component's ports, a subprogram's parameters - are always complete.

   .. code-block:: rst

      .. vhdl:package:: lib_Utilities.Utilities_pkg

   Refer to its declarations by ``:vhdl:type:`Utilities_pkg.freq```, ``:vhdl:const:`IS_SIMULATION```,
   ``:vhdl:comp:`Debouncer```, ``:vhdl:view:`Source``` or ``:vhdl:func:`to_index(natural, positive)```. A subprogram's
   qualified name ends in its signature, the type marks of its parameters, so overloads are told apart. A component's
   generics and ports are no objects of the domain: ``:vhdl:port:`Debouncer.Clock``` refers to the entity's port.


.. _DIR/context:

vhdl:context
============

.. rst:directive:: .. vhdl:context:: [library.]name

   Describe a context: its library clauses, use clauses and context references, in this order.

   .. code-block:: rst

      .. vhdl:context:: lib_Utilities.Utilities_ctx


.. _DIR/configuration:

vhdl:configuration
==================

.. rst:directive:: .. vhdl:configuration:: [library.]name

   Describe a configuration, and the entity it configures, referring to the entity's description.

   .. code-block:: rst

      .. vhdl:configuration:: lib_StopWatch.seg7_Display_cfg


.. _DIR/symbol:

vhdl:symbol
***********

.. rst:directive:: .. vhdl:symbol:: [library.]name

   Draw an entity's or a component's interface symbol: a box named as the unit, its generics as parameters in a box on
   top, and its ports as pins on the left and right edge.

   The argument names an entity as ``[library.]entity``, a component declared in a package as
   ``[library.]package.component``, or a component declared in an architecture as
   ``[library.]entity.architecture.component``. The name is looked up in the current library and - if its first part
   names a library - in that library; a name matching no unit or several units is warned about (warning type
   ``vhdl.symbol``). The symbol describes no object of the domain: it has no target and no index entry.

   .. rst:directive:option:: design: name

      The design the unit is in. Default: the current design.

   .. code-block:: rst

      .. vhdl:symbol:: lib_Utilities.Counter

      .. vhdl:symbol:: lib_StopWatch.StopWatch_pkg.seg7_Display


Parameters and pins
===================

Each identifier of a generic or port declaration becomes a parameter or pin of its own: ``a, b : in bit`` gives two
pins. A generic constant's parameter shows its subtype and default value, written as VHDL by pyVHDLModel's writer
(warning type ``vhdl.writer`` for what it can't write yet); a generic type, package, function or procedure shows its
VHDL keyword. A pin shows the port's subtype, or ``view`` and the name of the port's mode view, in parentheses if it
applies to the elements of an array. A pin's properties follow from the port:

.. list-table::
   :header-rows: 1

   * - Property
     - Rule
   * - Side
     - Mode ``in`` - or no mode - on the left edge; ``out``, ``inout``, ``buffer``, ``linkage`` and a mode view on the
       right edge.
   * - Clock
     - The name is ``clk`` or ``clock``.
   * - Reset
     - The name is ``rst``, ``reset`` or ``reset_n``.
   * - Inverted (low-active)
     - The name ends in ``_n``.
   * - Bus
     - A constrained array or record subtype - as ``unsigned(BITS - 1 downto 0)`` -, a type mark of an array type of
       the libraries ``std`` and ``ieee`` - as ``std_logic_vector`` -, or a mode view.

Names are compared case-insensitively. The entity ``Counter`` of the StopWatch example gets the parameters ``MODULO``
and ``BITS``, the pins ``Clock`` (a clock), ``Reset`` (a reset) and ``Enable`` on the left edge, and ``Value`` (a bus)
and ``WrapAround`` on the right edge.


Output formats
==============

HTML
   An inline SVG picture.

LaTeX
   A TikZ picture; the LaTeX package ``tikz`` and the TikZ libraries the picture needs are loaded in the preamble.

Other builders, e.g. text
   A listing of the symbol: its name, a line per parameter and a line per pin with its side.


.. _DIR/graphs:

Graphs
******

pyVHDLModel analyzes a design into three graphs: the dependency graph of its libraries, design units and source files,
the compile-order graph of its source files, and the hierarchy graph of its entities and architectures. A graph
directive draws one of them - the whole graph, or a portion of it -, laid out in layers by pyTooling's
:class:`~pyTooling.Graph.Layout.Layered.LayeredLayout`: every edge points in the same direction, by default from top to
bottom. An edge points from a user to what it uses. A box is named as the design names its unit, e.g.
``Counter(rtl)`` - or ``lib_Utilities.Counter(rtl)`` with option ``add-library-names`` -, and filled in the color of
its kind:

.. list-table::
   :header-rows: 1
   :widths: 30 20 50

   * - Kind
     - Color
     - Name
   * - Library
     - grey
     - ``lib_Utilities``
   * - Context
     - violet
     - ``StopWatch_ctx``
   * - Package
     - blue
     - ``Utilities_pkg``
   * - Package body
     - light blue
     - ``Utilities_pkg(body)``
   * - Entity
     - green
     - ``Counter``
   * - Architecture
     - orange
     - ``Counter(rtl)``
   * - Component
     - light cyan
     - ``Utilities_pkg.Debouncer``
   * - Configuration
     - red
     - ``seg7_Display_cfg``
   * - Source file
     - yellow
     - ``Counter.vhdl``

Lines, box outlines and the labels of boxes without color are drawn in the text color of the page, so a picture fits a
light and a dark theme alike. Option ``legend`` draws a legend of the colors. A picture describes no object of the
domain: it has no target and no index entry. The :ref:`StopWatch example <EX/StopWatch/graphs>` shows each directive's
pictures.


.. _DIR/graphs/portion:

Portions
========

Without argument, a graph directive draws the whole graph. Its argument names the vertex a portion starts at: the
portion holds this vertex and the vertices reached from it, by following the edges up to ``depth`` times. An edge to a
vertex, which isn't drawn, is left out of the picture; the options select the vertices before the edges are followed,
so a portion doesn't reach through a left-out vertex. A name matching no vertex or several vertices, and a start vertex
left out by the options, are warned about (warning type ``vhdl.graph``).

Every graph directive takes these options:

.. rst:directive:option:: design: name
   :noindex:

   The design, whose graph is drawn. Default: the current design.

.. rst:directive:option:: depth: number
   :noindex:

   The number of edges followed from the start vertex; ``0`` draws the start vertex only. Default: as many as there
   are.

.. rst:directive:option:: follow: uses | used-by | both
   :noindex:

   The edges followed from the start vertex: ``uses`` to what the start uses, ``used-by`` back to what uses the start,
   or both. Default: ``uses``.

.. rst:directive:option:: libraries: names
   :noindex:

   The libraries, whose vertices are drawn, separated by commas or spaces. A library, which isn't in the design, is
   warned about (warning type ``vhdl.library``). Default: every library.

.. rst:directive:option:: direction: top-to-bottom | bottom-to-top | left-to-right | right-to-left
   :noindex:

   The direction the edges point in, from layer to layer. Default: ``top-to-bottom``; ``bottom-to-top`` for
   ``vhdl:compile-order-graph``.

.. rst:directive:option:: format: auto | vector | raster | svg | png
   :noindex:

   The picture's format, named as the formats of pyTooling.Sphinx' badges. Default: ``auto``.

   ``auto``, ``vector``
      A vector graphic: inline SVG in HTML, a TikZ picture in LaTeX.
   ``raster``, ``png``
      A PNG image in both, drawn by :term:`matplotlib` - installed by the extra ``diagram``; without it, the picture is
      a vector graphic and warned about.
   ``svg``
      Inline SVG in HTML. LaTeX can't draw SVG: the picture is warned about, and drawn as TikZ picture.

.. rst:directive:option:: legend: none | top | bottom | top-left | top-right | bottom-left | bottom-right
   :noindex:

   Draw a legend of the colors, listing the kinds drawn: above or below the graph in rows, or in a corner of the
   picture as a column. If a box or an edge is in the corner, the legend is drawn beside the graph, aligned to its top
   or bottom. Without a value, the option means ``bottom``. Default: ``none``.

.. rst:directive:option:: landscape
   :noindex:

   Put the picture on a landscape page in LaTeX. Without this option, a picture gets a landscape page, if it's wider
   than high, and had to be scaled below 60 % to fit a line of an A4 page.

.. rst:directive:option:: no-landscape
   :noindex:

   Keep a wide picture on the page, scaled down to the line width. ``landscape`` wins over it.

.. rst:directive:option:: add-library-names
   :noindex:

   Name a design unit with its library, e.g. ``lib_Utilities.Counter``, so units of the same name in several libraries
   are told apart. Default: :ref:`CONFIG/add-library-names`, off.

.. rst:directive:option:: no-add-library-names
   :noindex:

   Name a design unit without its library. ``add-library-names`` wins over it.

.. rst:directive:option:: alt: text
   :noindex:

   The picture's alternative text: the SVG image's title, or the PNG image's ``alt`` text. Default: the graph's title
   and the design's name, e.g. ``Hierarchy of design StopWatch, from lib_StopWatch.toplevel``.

.. rst:directive:option:: caption: text
   :noindex:

   A caption: the picture becomes a figure with this caption.

.. rst:directive:option:: name: label
   :noindex:

   A label to refer to the picture - or to its figure - by :rst:role:`ref` or :rst:role:`numref`.


.. _DIR/dependency-graph:

vhdl:dependency-graph
=====================

.. rst:directive:: .. vhdl:dependency-graph:: [name]

   Draw a design's dependency graph: an edge points from a design unit to what it references - a library, a package, a
   context, a component or entity it instantiates, an entity it implements. An edge points from a component to the
   entity it's bound to, and to the design unit declaring it.

   The argument names a library, a design unit as ``[library.]unit``, an architecture as ``[library.]entity(name)``, a
   package body as ``[library.]package(body)`` or a component as ``[library.]package.component``; without library, the
   unit is looked up in the current library too.

   .. rst:directive:option:: kinds: kinds

      The kinds of vertices drawn, separated by commas or spaces: ``library``, ``context``, ``package``,
      ``package-body``, ``entity``, ``architecture``, ``component``, ``configuration`` and ``document`` (a source file).
      Default: the design units and components, every kind but ``library`` and ``document``.

   .. rst:directive:option:: predefined

      Draw the vertices of the predefined libraries ``std`` and ``ieee`` too.

   .. code-block:: rst

      .. vhdl:dependency-graph:: lib_StopWatch.toplevel(rtl)
         :depth: 1
         :direction: left-to-right


.. _DIR/compile-order-graph:

vhdl:compile-order-graph
========================

.. rst:directive:: .. vhdl:compile-order-graph:: [file]

   Draw a design's compile-order graph: an edge points from a source file to a file compiled before it. Laid out from
   bottom to top by default, a file is drawn below the files compiled before it.

   The argument names a source file by its name or by the end of its path, e.g. ``Counter.vhdl`` or
   ``StopWatch/Counter.vhdl``.

   .. code-block:: rst

      .. vhdl:compile-order-graph::
         :libraries: lib_Utilities


.. _DIR/hierarchy-graph:

vhdl:hierarchy-graph
====================

.. rst:directive:: .. vhdl:hierarchy-graph:: [name]

   Draw a design's hierarchy graph: an edge points from an entity to its architectures, and from an architecture to the
   entities it instantiates.

   An entity and its only architecture are drawn as one box with two parts, without an edge between them. An entity with
   several architectures has a box of its own, with an edge to the box of each architecture.

   The argument names an entity as ``[library.]entity`` or an architecture as ``[library.]entity(name)``; without
   library, it is looked up in the current library too.

   .. code-block:: rst

      .. vhdl:hierarchy-graph:: lib_StopWatch.toplevel
         :caption: The design hierarchy of the StopWatch.


Output formats
==============

HTML
   An inline SVG picture in a ``div`` of the classes ``vhdl`` and ``vhdl-graph``, or an ``img`` of the PNG image. A
   picture wider than the page's content scrolls horizontally.

LaTeX
   A TikZ picture, or the PNG image; a picture wider than the line is scaled down to the line width, a picture higher
   than the page to 85 % of the page's height. A wide picture gets a landscape page.

Other builders, e.g. text
   A listing of the graph: a line per vertex, followed by a line per edge to a vertex drawn.

A PNG image is named by a hash of its content, e.g. :file:`_images/drawing-<hash>.png`, and written only if no file
of that name exists: an unchanged picture is written once.


.. _DIR/blockdiagram:

vhdl:blockdiagram
*****************

.. rst:directive:: .. vhdl:blockdiagram:: [library.]entity[(architecture)]

   Draw the inside of an architecture as block diagram: a block for each instance, process and concurrent signal
   assignment, and a line for each signal connecting them. The entity's ports are on the frame of the diagram.

   The name of the architecture can be left out, if the entity has only one. Without library, the entity is looked up in
   the current library. The directive describes no object of the domain: it has no target and no index entry.

   .. rst:directive:option:: depth: number

      The number of levels, in which the block of an instance shows its architecture: ``1`` draws the inside of the
      architecture's instances, ``2`` the inside of their instances, too. Default: ``0``, an instance is a block with
      pins only.

   .. rst:directive:option:: processes: yes | no

      With ``no``, processes, concurrent signal assignments and concurrent procedure calls are left out, so the diagram
      shows the instances only. Default: ``yes``.

   .. rst:directive:option:: symbols: yes | no

      With ``yes``, an instance is drawn like its interface symbol (see :ref:`DIR/symbol`): a triangle marks a clock, a
      circle a low-active pin. With ``no``, it is a plain box with the names of its pins. Default: ``yes``.

   .. rst:directive:option:: direction: left-to-right | right-to-left | top-to-bottom | bottom-to-top

      The direction from the input ports to the output ports. Default: ``left-to-right``. From top to bottom, the names
      of the pins are side by side, so the blocks are wide.

   .. rst:directive:option:: legend: none | top | bottom | top-left | top-right | bottom-left | bottom-right

      Draw a legend of the blocks' colors. Without a value, the option means ``bottom``. Default: ``none``.

   The options ``design``, ``format``, ``alt``, ``caption``, ``name``, ``landscape`` and ``no-landscape`` are those of
   the graph directives, see :ref:`DIR/graphs/portion`.

   .. code-block:: rst

      .. vhdl:blockdiagram:: lib_StopWatch.toplevel(rtl)
         :processes: no
         :caption: The instances of the StopWatch.

The :ref:`StopWatch example <EX/StopWatch/blockdiagrams>` shows pictures.


Blocks
======

.. list-table::
   :header-rows: 1
   :widths: 25 20 55

   * - Block
     - Color
     - Drawing
   * - Instance of an entity
     - green
     - Its label and the entity, e.g. ``sw : Stopwatch``. The pins are the ports.
   * - Instance of a component
     - light cyan
     - The same, with the component.
   * - Instance of a configuration
     - red
     - The same, with the configuration.
   * - Process
     - blue
     - Its label, or ``process``. The pins are the signals it uses.
   * - Concurrent signal assignment
     - grey
     - A small block with its label, or ``<=``. The pins have no names.
   * - Concurrent procedure call
     - violet
     - Its label and the procedure. The pins are the signals it uses.

Inputs are on the left side, outputs on the right side. A port of mode ``inout`` or ``buffer`` is on the right side, as
in the interface symbol. A process has a pin on the right side for each signal it drives, and on the left side for each
other signal it reads. :ref:`DATA/BlockDiagram/VHDL` describes the rules in detail.

With option ``depth``, the block of an instance is a transparent frame around the blocks of its architecture, named e.g.
``sw : Stopwatch(rtl)``. It's the architecture the instantiation names. If it names none, it's the one analyzed last, as
VHDL defines it: the last one in the order of the source files. An instance stays a block with pins, if its architecture
isn't in the design, or has no statements, which can be drawn.

An expression with signals in a port map, e.g. ``not Busy``, is drawn like a concurrent signal assignment, because VHDL
defines it as one. No logic is inferred: a process isn't recognized as a register, a multiplexer or a state machine. An
assertion isn't drawn, because it drives no signal.


Signals
=======

* A line connects the pins of a signal. A dot marks, where it branches. A bus is a thick line.
* If no pin has the signal's name, the name is written at the line, e.g. ``Deb_Reset``.
* If a pin is connected to a part of the signal, the part is written at the line, e.g. ``(0)``.
* If a signal has no driver or no reader in the diagram, the line ends at the signal's name. A constant value in a port
  map is drawn the same way, e.g. ``'0'``.
* ``...`` after the name of a pin: the signal is connected, but to something, which isn't in the diagram, e.g. to a
  process with ``:processes: no``.
* A pin without a line and without ``...`` isn't connected.


Limits
======

* Generate statements and block statements aren't drawn yet. Each one is warned about (warning type
  ``vhdl.blockdiagram``).
* An instance, whose entity or component isn't in the design, is warned about, too: its pins are those of the port map,
  all on the left side.
* A signal, which a function or procedure uses without having it as parameter, isn't found.


.. _DIR/css:

CSS classes
***********

A description is written as Sphinx writes a Python object's: an HTML ``dl`` with the classes ``vhdl`` and the object
type, e.g. ``<dl class="vhdl entity">``; its ``dt`` is the signature, its ``dd`` the content. A variant of the object
type adds a class ``vhdl-<variant>``, so a theme can shade each kind of object:

.. list-table::
   :header-rows: 1
   :widths: 25 30 45

   * - Object type
     - Variant classes
     - Description of
   * - ``type``
     - ``vhdl-enumeration``, ``vhdl-integer``, ``vhdl-real``, ``vhdl-physical``, ``vhdl-array``, ``vhdl-record``,
       ``vhdl-access``, ``vhdl-file``, ``vhdl-protected``
     - The kind of type, e.g. ``<dl class="vhdl type vhdl-protected">``.
   * - ``constant``
     - ``vhdl-deferred``
     - A deferred constant.
   * - ``function``, ``procedure``
     - ``vhdl-generic``, ``vhdl-method``, ``vhdl-impure``
     - A generic subprogram, a method of a protected type, an impure function.

The other object types - ``entity``, ``architecture``, ``package``, ``context``, ``configuration``, ``subtype``,
``view``, ``signal``, ``variable``, ``component`` - have no variants. The fields *Generics*, *Ports*, *Parameters*,
*Elements* and *Units* are a field list with the classes ``vhdl-interface`` and ``vhdl-<style>`` of the style of the
interface lists, e.g. ``vhdl-list`` (see :rst:dir:`vhdl:entity:style`); a library's table of design units has the
classes ``vhdl`` and ``vhdl-library-units``. The classes of a reference's popup: see :ref:`ROLE/popups`.

This documentation adds the style sheet :file:`_static/css/vhdl.css` (``html_css_files`` in :file:`conf.py`) for the
theme ``sphinx_rtd_theme``; the examples (see :ref:`EX`) show it:

.. literalinclude:: ../_static/css/vhdl.css
   :language: CSS
