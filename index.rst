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

   CROM schedules control loops, exchanges local data through shared memory
   and deploys robot software. Use activities inside existing ROS 2 nodes or
   build CROM components that join the same graph over Zenoh.

.. container:: crom-mascot

   .. image:: /images/crom_mascot.png
      :alt: CROM otter mascot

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
