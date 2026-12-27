:layout: landing

CROM
####

.. container:: crom-hero

   .. image:: /images/crom_logo.png
      :alt: CROM - Critical Robotics Open Middleware
      :class: light-only

   .. image:: /images/crom_logo_dark.png
      :alt: CROM - Critical Robotics Open Middleware
      :class: dark-only

.. rst-class:: lead

   An extension of ROS 2 for robots where timing, fault detection and controlled
   deployment matter. Give the loops of the nodes you already have a fixed rate,
   a deadline and real time, and see what they really do. Keep every node, tool
   and package you use.

.. container:: crom-mascot

   .. image:: /images/crom_mascot.png
      :alt: CROM otter mascot

ROS 2 gave robotics a common language for messages, tools, simulators and
thousands of packages that work together. CROM builds on that language for
robots where a late cycle, a stale reading or a crashed process can cause a
failure. It adds **control loops with explicit timing, input freshness
contracts and memory owned by the writer**. You choose the process boundaries
that contain faults and validate the resulting system on your robot.
:doc:`critical/guarantees` explains the conditions for each property.

.. grid:: 1 1 2 3
   :gutter: 2

   .. grid-item-card:: Build and run
      :link: getting_started/index
      :link-type: doc

      Set up a workspace and run the first examples.

   .. grid-item-card:: The Book of CROM
      :link: book/index
      :link-type: doc

      Replace a ROS 2 timer with an activity, then build, check and deploy a system.

   .. grid-item-card:: API reference
      :link: api/reference
      :link-type: doc

      Look up public functions, types and fields in each language.

.. toctree::
   :hidden:

   getting_started/index
   book/index
   api/reference
   developer/index
   critical/index
   about/index
