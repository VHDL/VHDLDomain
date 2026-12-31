.. _NEWS:

News
####

See :gh:`VHDLDomain Release Pages <VHDL/VHDLDomain/releases>` for detail release notes on every release.


Version 0.5.0 (2026)
********************

.. topic:: :gh:`v0.5.0 - unreleased <VHDL/VHDLDomain/releases/v0.5.0>`

   .. rubric:: Changes

   * New package ``VHDLDomain.BlockDiagram``: a data model of an architecture's block diagram - blocks, pins and nets -,
     and a builder filling it from an architecture of pyVHDLModel (:ref:`DATA/BlockDiagram`).
   * New directive ``vhdl:blockdiagram``: the inside of an architecture as block diagram - instances, processes and
     concurrent assignments with their pins, connected by the signals -, as SVG in HTML and TikZ in LaTeX, or as PNG
     image (:ref:`DIR/blockdiagram`). Option ``:depth:`` draws the architectures of the instances in their blocks.
   * pyTooling 10.11 is required.

   .. rubric:: Bug Fixes

   * An index without entries, e.g. ``vhdl-views`` in a design without mode views, has a page. A table of contents
     naming it linked to a missing page (:ref:`INDEX`).

   .. rubric:: Documentation

   * New example :ref:`Interfaces <EX/Interfaces>`: three packages of :gh:`VHDL/Interfaces` with mode views (VHDL-2019).


Version 0.4.0 (2026)
********************

.. topic:: :gh:`v0.4.0 - 30.12.2026 <VHDL/VHDLDomain/releases/v0.4.0>`

   .. rubric:: Changes

   * pyVHDLModel 0.48 and pyTooling.Sphinx 1.4 are required.
   * VHDLDomain loads the extension ``pyTooling.Sphinx`` itself. :file:`conf.py` may still list it.
   * ``vhdl:package`` describes mode view declarations (VHDL-2019) with their elements; new role ``:vhdl:view:`` and
     new index ``vhdl-views``. The mode view of a port, a parameter or an element of a mode view refers to the
     description.
   * New key ``version`` of a design in ``vhdl_designs``: the VHDL version of its source files, ``"2008"`` (default) or
     ``"2019"``.
   * New directives ``vhdl:current-design`` and ``vhdl:current-library``: they set the current design and library
     without describing them. ``vhdl:library`` with ``:no-index:`` describes the library now, without target and index
     entry.
   * ``vhdl:entity`` draws the entity's interface symbol with the new option ``:symbol: show``; the new configuration
     value ``vhdl_symbol`` sets it for every entity.
   * ``vhdl:library`` describes its design units with the new options ``:context:``, ``:entity:``, ``:package:`` and
     ``:configuration:``, and ``vhdl:design`` its libraries with ``:library:``. Their values are the options of the
     directives describing the units. The new key ``options`` of a design in ``vhdl_designs`` sets them for generated
     pages.
   * A design with a source file, which can't be read, is logged as an error naming the file and GHDL's messages. It
     ended the build with an exception.
   * ``vhdl:entity`` and ``vhdl:package`` show the mode view indication of a port or parameter as it's declared, e.g.
     ``view Source of T_STREAM``, or ``view (Source) of T_STREAMS`` for an array. ``vhdl:symbol`` writes the name of an
     array's mode view in parentheses.
   * New directives ``vhdl:dependency-graph``, ``vhdl:compile-order-graph`` and ``vhdl:hierarchy-graph``: a design's
     dependency, compile-order and hierarchy graph - or a portion of it -, as SVG in HTML and TikZ in LaTeX, or as PNG
     image. A picture can have a legend of the colors; LaTeX puts a wide one on a landscape page.

   .. rubric:: Bug Fixes

   * The error about a missing package names VHDLDomain as the package needing it, instead of pyTooling: for pyGHDL,
     markdown-it-py and mdit-py-plugins.

   .. rubric:: Documentation

   * The published documentation shows the StopWatch example: the documentation job installs pyGHDL from PyPI,
     which reads it.
   * The documentation reads the StopWatch example with a nightly build of pyGHDL, which requires pyVHDLModel 0.48.
   * The documentation is built with pyTooling.Sphinx 1.4 and its common style: the dependency tables read the license
     overrides shared by every repository (:gh:`pyTooling/PackageOverrides <pyTooling/PackageOverrides>`); they state
     every package :file:`doc/Dependency.PackageOverrides.yaml` named, so the file is removed.
   * The StopWatch example's graphs, drawn by the new graph directives.


Version 0.3.0 (2026)
********************

.. topic:: :gh:`v0.3.1 - 03.12.2026 <VHDL/VHDLDomain/releases/v0.3.1>`

   .. rubric:: Documentation

   * News: the release date of v0.3.0.


.. topic:: :gh:`v0.3.0 - not released, included in v0.3.1 <VHDL/VHDLDomain/releases/v0.3.1>`

   .. rubric:: Changes

   * New package ``VHDLDomain.Symbol``: a format-independent interface symbol (parameters, pin groups, clock/reset
     pins, buses, low-active pins) with renderers for SVG, TikZ and - with the new extra ``diagram`` (matplotlib) - PNG.
   * New directive ``vhdl:symbol``: an entity's or a component's interface symbol, as SVG in HTML and TikZ in LaTeX.
   * Sphinx 9.2 is required, so Python 3.13 to 3.15 are supported (Python 3.12 is dropped).
   * pyTooling 10.3 is required: without matplotlib, the PNG renderer's error names the extra ``VHDLDomain[diagram]``
     as installation hint.
   * ``vhdl:entity`` and ``vhdl:package`` write generics and ports as fields, as Sphinx writes a Python function's
     parameters, instead of tables.
   * ``vhdl:package`` describes signals, shared variables and components (roles ``:vhdl:sig:``, ``:vhdl:var:``,
     ``:vhdl:comp:``); a type's or subtype's definition as pyVHDLModel's writer writes it, a record's elements, a
     physical type's units, a constant's value, and a subprogram's parameter modes, default values and documentation.
     A deferred constant is marked ``deferred constant``; a component refers to the entity it is bound to.
   * A generic subprogram's signature names its generics, as Python's type parameters; its description has the field
     *Generics*.
   * ``vhdl:package`` describes a protected type's methods, in the type's description.
   * New configuration values ``vhdl_architectures`` and ``vhdl_architecture_descriptions``, and options
     ``:architectures:`` and ``:architecture-descriptions:`` of ``vhdl:entity``: which architectures an entity lists -
     always, only several, never -, with or without their documentation.
   * A type mark in a description - an object's or interface item's subtype, a function's return type, a type's
     definition - refers to the type's description.
   * A reference to a declaration of a package shows the declaration in a popup in HTML - its signature, its
     documentation's first paragraph, a record's elements, an enumeration's literals, a physical type's units -,
     without JavaScript; new configuration value ``vhdl_reference_popups``.
   * A description has a CSS class ``vhdl-<variant>`` per variant of its object type, e.g. ``vhdl-deferred``,
     ``vhdl-protected``, ``vhdl-generic``; the documentation shades the descriptions by them.
   * The index pages - e.g. ``vhdl-entities`` - are generated documents, which a table of contents lists, as
     ``genindex``.
   * New configuration value ``vhdl_style`` and option ``:style:`` of ``vhdl:entity`` and ``vhdl:package``: the style
     of the interface lists, ``auto``, ``list`` or - not supported yet, written as a list - ``table``.
   * New configuration value ``vhdl_add_library_names``: a design unit's signature names its library, e.g.
     ``entity lib_Utilities.Counter``, as Sphinx' ``add_module_names`` a Python class' module.
   * New configuration value ``vhdl_undoc_members`` and options ``:undoc-members:`` and ``:no-undoc-members:`` of
     ``vhdl:package``: whether declarations without documentation comment are described - by default, they are.
   * New configuration value ``vhdl_doc_syntax`` and option ``:doc-syntax:`` of the design-unit directives: the
     documentation comments are reStructuredText, CommonMark or GitHub-flavoured Markdown, the latter two converted by
     pyTooling.Sphinx' Markdown translator; new extra ``markdown``.

   .. rubric:: Documentation

   * The StopWatch example is documented again, where pyGHDL is installed; the entity ``Counter``, the packages and
     the context ``Utilities_ctx`` show their VHDL source and the directive next to the output. Their documentation
     comments use reStructuredText markup, with cross-references to other units.
   * New section *Examples*, holding the StopWatch example; the navigation lists the domain's index pages.
   * Every design unit, generic, port and declaration of a package of the StopWatch example has a documentation
     comment; the configuration's comment no longer is the encoder's.


Version 0.2.0 (2026)
********************

.. topic:: :gh:`v0.2.0 - 30.10.2026 <VHDL/VHDLDomain/releases/v0.2.0>`

   .. rubric:: Changes

   * The domain ``vhdl`` is rebuilt on pyVHDLModel: objects, references by qualified name or a part of it, the
     directives ``vhdl:design`` and ``vhdl:library``, and design-unit directives for entities, packages, contexts and
     configurations.
   * Indices of the described entities, packages, subprograms and types.
   * Generated pages: a page per library and design unit of a design.
   * pyTooling 10.1, pyTooling.Sphinx 1.0 and pyVHDLModel 0.40 are required; Python 3.12 to 3.15 are supported.

   .. rubric:: Documentation

   * The documentation is built with the ReadTheDocs theme and pyTooling.Sphinx.


Version 0.x (2023)
******************

.. topic:: Initial Implementation of a VHDL Domain (Jan. 2023)

   * Connecting pyGHDL.dom, pyVHDLModel and Sphinx with this extension.
