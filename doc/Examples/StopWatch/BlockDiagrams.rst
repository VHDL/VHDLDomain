.. _EX/StopWatch/blockdiagrams:

StopWatch Block Diagrams
########################

.. vhdl:current-design:: StopWatch

The architectures of the :ref:`StopWatch example <EX/StopWatch>`, drawn by ``vhdl:blockdiagram`` (see
:ref:`DIR/blockdiagram`): each picture next to the reStructuredText of its directive.


Top-Level
*********

The instances of ``toplevel``. The other statements are left out: ``...`` marks a port, which is connected to one of
them, and a line ends at the name of a signal, e.g. ``Deb_Reset``.

.. tab-set::

   .. tab-item:: Rendering

      .. vhdl:blockdiagram:: lib_StopWatch.toplevel(rtl)
         :processes: no

   .. tab-item:: reStructuredText

      .. code-block:: rst

         .. vhdl:blockdiagram:: lib_StopWatch.toplevel(rtl)
            :processes: no

   .. tab-item:: VHDL source

      .. literalinclude:: ../../../examples/StopWatch/toplevel.vhdl
         :language: VHDL
         :tab-width: 2
         :start-at: begin
         :end-at: end architecture;

The whole architecture, with the concurrent signal assignments and a legend:

.. tab-set::

   .. tab-item:: Rendering

      .. vhdl:blockdiagram:: lib_StopWatch.toplevel(rtl)
         :legend: bottom

   .. tab-item:: reStructuredText

      .. code-block:: rst

         .. vhdl:blockdiagram:: lib_StopWatch.toplevel(rtl)
            :legend: bottom


7-Segment Display
*****************

Processes, assignments and an instance, as figure with a caption:

.. tab-set::

   .. tab-item:: Rendering

      .. vhdl:blockdiagram:: lib_StopWatch.seg7_Display
         :legend: bottom
         :caption: The architecture ``rtl`` of ``seg7_Display``.

   .. tab-item:: reStructuredText

      .. code-block:: rst

         .. vhdl:blockdiagram:: lib_StopWatch.seg7_Display
            :legend: bottom
            :caption: The architecture ``rtl`` of ``seg7_Display``.

   .. tab-item:: VHDL source

      .. literalinclude:: ../../../examples/StopWatch/seg7_Display.vhdl
         :language: VHDL
         :tab-width: 2
         :start-at: begin
         :end-at: end architecture;

With ``:depth: 1``, the block of the instance ``enc`` shows the inside of ``seg7_Encoder``:

.. tab-set::

   .. tab-item:: Rendering

      .. vhdl:blockdiagram:: lib_StopWatch.seg7_Display
         :depth: 1

   .. tab-item:: reStructuredText

      .. code-block:: rst

         .. vhdl:blockdiagram:: lib_StopWatch.seg7_Display
            :depth: 1

``Counter`` has two architectures, so the directive names one. The picture is a PNG image:

.. tab-set::

   .. tab-item:: Rendering

      .. vhdl:blockdiagram:: lib_Utilities.Counter(rtl)
         :format: png

   .. tab-item:: reStructuredText

      .. code-block:: rst

         .. vhdl:blockdiagram:: lib_Utilities.Counter(rtl)
               :format: png
