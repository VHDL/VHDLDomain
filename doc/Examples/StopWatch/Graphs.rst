.. _EX/StopWatch/graphs:

StopWatch Graphs
################

.. vhdl:current-design:: StopWatch

The graphs of the :ref:`StopWatch example <EX/StopWatch>`, drawn by the graph directives (see :ref:`DIR/graphs`): each
picture next to the reStructuredText of its directive.


Hierarchy
*********

The whole hierarchy: the top-level ``toplevel`` with its architecture, and the entities it instantiates, down to the
counters.

.. tab-set::

   .. tab-item:: Rendering

      .. vhdl:hierarchy-graph::

   .. tab-item:: reStructuredText

      .. code-block:: rst

         .. vhdl:hierarchy-graph::

The entities below ``StopWatch``, as figure with a caption, from left to right:

.. tab-set::

   .. tab-item:: Rendering

      .. vhdl:hierarchy-graph:: lib_StopWatch.StopWatch
         :direction: left-to-right
         :caption: The entities below ``StopWatch``.

   .. tab-item:: reStructuredText

      .. code-block:: rst

         .. vhdl:hierarchy-graph:: lib_StopWatch.StopWatch
            :direction: left-to-right
            :caption: The entities below ``StopWatch``.

The entities using ``Counter``, as PNG image:

.. tab-set::

   .. tab-item:: Rendering

      .. vhdl:hierarchy-graph:: lib_Utilities.Counter
         :follow: used-by
         :format: raster

   .. tab-item:: reStructuredText

      .. code-block:: rst

         .. vhdl:hierarchy-graph:: lib_Utilities.Counter
            :follow: used-by
            :format: raster


Dependencies
************

The design units of ``lib_Utilities``, with a legend of the colors:

.. tab-set::

   .. tab-item:: Rendering

      .. vhdl:dependency-graph::
         :libraries: lib_Utilities
         :legend: bottom

   .. tab-item:: reStructuredText

      .. code-block:: rst

         .. vhdl:dependency-graph::
            :libraries: lib_Utilities
            :legend: bottom

What the architecture of ``toplevel`` uses directly, from left to right:

.. tab-set::

   .. tab-item:: Rendering

      .. vhdl:dependency-graph:: lib_StopWatch.toplevel(rtl)
         :depth: 1
         :direction: left-to-right

   .. tab-item:: reStructuredText

      .. code-block:: rst

         .. vhdl:dependency-graph:: lib_StopWatch.toplevel(rtl)
            :depth: 1
            :direction: left-to-right

What the entity ``Counter`` references, with its library and the predefined libraries ``std`` and ``ieee``:

.. tab-set::

   .. tab-item:: Rendering

      .. vhdl:dependency-graph:: lib_Utilities.Counter
         :depth: 1
         :kinds: library, package, entity
         :predefined:

   .. tab-item:: reStructuredText

      .. code-block:: rst

         .. vhdl:dependency-graph:: lib_Utilities.Counter
            :depth: 1
            :kinds: library, package, entity
            :predefined:


Compile Order
*************

The source files in compile order: a file below the files compiled before it.

.. tab-set::

   .. tab-item:: Rendering

      .. vhdl:compile-order-graph::

   .. tab-item:: reStructuredText

      .. code-block:: rst

         .. vhdl:compile-order-graph::

The files compiled before :file:`seg7_Display.vhdl`:

.. tab-set::

   .. tab-item:: Rendering

      .. vhdl:compile-order-graph:: seg7_Display.vhdl

   .. tab-item:: reStructuredText

      .. code-block:: rst

         .. vhdl:compile-order-graph:: seg7_Display.vhdl
