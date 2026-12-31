.. _EX/Interfaces:

Interfaces
##########

.. vhdl:design:: Interfaces

   Interfaces described by the mode views of VHDL-2019.

The example design :file:`examples/Interfaces` contains three packages of the Open-Source VHDL Group's interface library
:gh:`VHDL/Interfaces`. An interface is a record, and a mode view of the record states the mode of each element. The
design is read as VHDL-2019: its entry in :ref:`vhdl_designs <CONFIG/designs>` has the key ``version``.

* The transmitter of a UART drives ``TX`` and reads ``RX``: :vhdl:view:`UART_TransmitterView`.
* An element, which is a record itself, has a mode view of its own: :vhdl:view:`DifferentialLane_TransmitterView`.
* The mode view of an element can be declared in another package: :vhdl:view:`I2C_ControllerView` uses
  :vhdl:view:`Tristate_OutView`.

A reference to a mode view shows the view with its modes in a popup (see :ref:`ROLE/popups`), and the
:ref:`Mode View Index <vhdl-views>` lists all of them. An alias, e.g. for the converse of a mode view, isn't described
yet.

.. vhdl:library:: Interfaces

.. tab-set::

   .. tab-item:: Rendering

      .. vhdl:package:: UART

   .. tab-item:: VHDL source

      .. literalinclude:: ../../../examples/Interfaces/UART.vhdl
         :language: VHDL
         :tab-width: 2
         :start-at: -- Signal name mappings
         :end-at: end package;

   .. tab-item:: reStructuredText

      .. code-block:: rst

         .. vhdl:library:: Interfaces

         .. vhdl:package:: UART

   .. tab-item:: conf.py

      .. code-block:: Python

         vhdl_designs = {
           "Interfaces": {
             "directory": "../examples/Interfaces",
             "version":   "2019",
             "libraries": {
               "Interfaces": ["Common.vhdl", "UART.vhdl", "I2C.vhdl"],
             },
           },
         }

.. tab-set::

   .. tab-item:: Rendering

      .. vhdl:package:: I2C

   .. tab-item:: VHDL source

      .. literalinclude:: ../../../examples/Interfaces/I2C.vhdl
         :language: VHDL
         :tab-width: 2
         :start-at: -- Signal name mappings
         :end-at: end package;

   .. tab-item:: reStructuredText

      .. code-block:: rst

         .. vhdl:package:: I2C

.. vhdl:package:: Common
