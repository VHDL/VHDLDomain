.. _DEP:

Dependencies
############

.. hint::

   The licenses and repositories in the dependency tables are what the package index publishes. Where it publishes one
   wrongly or not at all, the license overrides shared by every repository correct it: the file of the latest release of
   :gh:`pyTooling/PackageOverrides <pyTooling/PackageOverrides>`, read when this documentation is built. A corrected
   entry is followed by a pencil (✎): hovering it shows the override's justification. A warning sign (⚠) shows a
   finding on the license, e.g. a license text deviating from the license it names.

.. _DEP/package:

VHDLDomain Package (Mandatory)
******************************

.. rubric:: Manually Installing Package Requirements

Use the :file:`requirements.txt` file to install all dependencies via ``pip3`` or install the package directly from
PyPI (see :ref:`INSTALL`).

.. tab-set::

   .. tab-item:: Linux/macOS
      :sync: Linux

      .. code-block:: bash

         pip3 install -U -r requirements.txt

   .. tab-item:: Windows
      :sync: Windows

      .. code-block:: powershell

         pip install -U -r requirements.txt

.. rubric:: Dependency List

.. dependency-table:: package
   :caption: Mandatory dependencies of the VHDLDomain package.


.. _DEP/markdown:

Markdown Documentation Comments (Optional)
******************************************

Documentation comments in Markdown (see :ref:`CONFIG/doc-syntax`) are parsed by :pypi:`markdown-it-py` and
:pypi:`mdit-py-plugins` and translated by :pypi:`pyTooling.Sphinx`; the extra ``markdown`` installs them:

.. tab-set::

   .. tab-item:: Linux/macOS
      :sync: Linux

      .. code-block:: bash

         pip3 install -U VHDLDomain[markdown]

   .. tab-item:: Windows
      :sync: Windows

      .. code-block:: powershell

         pip install -U VHDLDomain[markdown]

.. rubric:: Dependency List

.. dependency-table:: markdown
   :caption: Dependencies added by the ``markdown`` extra.


.. _DEP/testing:

Unit Testing / Coverage (Optional)
**********************************

Additional Python packages needed for testing and code coverage collection. These packages are only needed for
developers or on a CI server.

.. rubric:: Manually Installing Test Requirements

Use the :file:`tests/unit/requirements.txt` file to install all dependencies via ``pip3``. The file will recursively
install the mandatory dependencies too.

.. tab-set::

   .. tab-item:: Linux/macOS
      :sync: Linux

      .. code-block:: bash

         pip3 install -U -r tests/unit/requirements.txt

   .. tab-item:: Windows
      :sync: Windows

      .. code-block:: powershell

         pip install -U -r tests\unit\requirements.txt

.. rubric:: Dependency List

.. dependency-table:: unittest
   :caption: Dependencies for unit testing and code coverage.


.. _DEP/typing:

Static Type Checking (Optional)
*******************************

Additional Python packages needed for static type checking. These packages are only needed for developers or on a CI
server.

.. rubric:: Manually Installing Static Type Checking Requirements

Use the :file:`tests/typing/requirements.txt` file to install all dependencies via ``pip3``. The file will recursively
install the mandatory dependencies too.

.. tab-set::

   .. tab-item:: Linux/macOS
      :sync: Linux

      .. code-block:: bash

         pip3 install -U -r tests/typing/requirements.txt

   .. tab-item:: Windows
      :sync: Windows

      .. code-block:: powershell

         pip install -U -r tests\typing\requirements.txt

.. rubric:: Dependency List

.. dependency-table:: typing
   :caption: Dependencies for static type checking.


.. _DEP/documentation:

Sphinx Documentation (Optional)
*******************************

Additional Python packages needed for building the documentation. These packages are only needed for developers or on
a CI server.

.. rubric:: Manually Installing Documentation Requirements

Use the :file:`doc/requirements.txt` file to install all dependencies via ``pip3``. The file will recursively install
the mandatory dependencies too.

.. tab-set::

   .. tab-item:: Linux/macOS
      :sync: Linux

      .. code-block:: bash

         pip3 install -U -r doc/requirements.txt

   .. tab-item:: Windows
      :sync: Windows

      .. code-block:: powershell

         pip install -U -r doc\requirements.txt

.. rubric:: Dependency List

.. dependency-table:: documentation
   :caption: Dependencies for building the documentation.


.. _DEP/packaging:

Packaging (Optional)
********************

Additional Python packages needed for installation package generation. These packages are only needed for developers or
on a CI server.

.. rubric:: Building an Installation Package

:file:`pyproject.toml` lists them as build requirements (``[build-system]``), so ``build`` installs them into an
isolated build environment itself.

.. tab-set::

   .. tab-item:: Linux/macOS
      :sync: Linux

      .. code-block:: bash

         python3 -m build --wheel

   .. tab-item:: Windows
      :sync: Windows

      .. code-block:: powershell

         python -m build --wheel

.. rubric:: Dependency List

.. dependency-table:: packaging
   :caption: Dependencies for generating an installation package.


.. _DEP/publishing:

Publishing (CI-Server only)
***************************

Additional Python packages needed for publishing the generated installation package to e.g, PyPI or any equivalent
services. These packages are only needed for maintainers or on a CI server.

.. rubric:: Manually Installing Publishing Requirements

Use the :file:`dist/requirements.txt` file to install all dependencies via ``pip3``. The file will recursively
install the mandatory dependencies too.

.. tab-set::

   .. tab-item:: Linux/macOS
      :sync: Linux

      .. code-block:: bash

         pip3 install -U -r dist/requirements.txt

   .. tab-item:: Windows
      :sync: Windows

      .. code-block:: powershell

         pip install -U -r dist\requirements.txt

.. rubric:: Dependency List

.. dependency-table:: publishing
   :caption: Dependencies for publishing the package.
