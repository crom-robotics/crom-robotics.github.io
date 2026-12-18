:nosearch:

1. Getting ready
################

CROM lives in a ROS 2 workspace, next to the examples of this book. If you followed
:doc:`../getting_started/index`, you have it already; if not:

.. code-block:: console

   $ mkdir -p crom_ws/src && cd crom_ws
   $ git clone https://github.com/crom-robotics/CROM.git src/CROM
   $ git clone https://github.com/crom-robotics/crom_examples.git src/crom_examples
   $ rosdep install --from-paths src --ignore-src -y
   $ colcon build --symlink-install
   $ source install/setup.bash

What you got
============

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Package
     - What it is
   * - ``crom``
     - The core, written in Rust; the ``cromd`` daemon; the ``crom`` command.
   * - ``crom_cpp``, ``crom_py``, ``crom_ada``, ``crom_ts``
     - The APIs for C++, Python, Ada and TypeScript, on top of the C interface of the core.
       The Rust API is the ``crom`` crate itself.
   * - ``crom_idl``, ``crom_interfaces``
     - The message types of ROS 2 interface packages, generated once for every language.
   * - ``crom_examples``
     - The programs of this book, each in several languages: ``talker`` is Rust,
       ``talker_cpp`` C++, ``talker_py`` Python, ``talker_ada`` Ada (the Ada ones are
       built only where there is an Ada compiler).

Three words
===========

A **component** is a participant with a name: what ROS 2 calls a node. It connects to
**topics** to read or write them. The components of a machine that share a **domain**
(``ROS_DOMAIN_ID``, 0 by default) exchange data through shared memory, and the **daemon**,
``cromd``, connects them with the rest of the ROS 2 world. The first component of a domain
starts it; it leaves by itself when the domain has been empty for a while. The components
keep exchanging data without it: only the ROS 2 side and the cleaning up after a component
that dies need it.

One more terminal
=================

Start something to look at — a talker, which publishes on ``/chatter`` once per second:

.. code-block:: console

   $ ros2 run crom_examples talker

and keep another terminal for watching:

.. code-block:: console

   $ crom ps
   COMPONENT  WHERE  PID     STATE  IN  OUT  SRV  CYCLE
   /talker    local  612034  alive  0   1    0    -

It lists the components and the ROS 2 nodes of the domain, their state and what their
cycles are doing. Run it whenever a chapter starts something.

.. container:: crom-dark-nav

   :doc:`The Dark Book <index>` · :doc:`Next → <ch02_topics>`
