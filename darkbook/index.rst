:orphan:
:nosearch:

The Dark Book of CROM
#####################

.. container:: crom-dark-book

   .. image:: /images/crom_dark_book.webp
      :alt: The Dark Book of CROM

The seal opened. Start with a CROM component and use the ROS 2 graph to
watch it grow into a system. The first examples register a name, run a step
and exchange data. Later chapters cover deployment, execution contracts and
operation on a robot.

Read the first exercise in each chapter on your first pass. Return to the
advanced sections for options, failure handling and other ways to use the
same mechanism. The code tabs follow your language selection. Packaged
examples link to their source in ``crom_examples``. The C topic exercises
include downloadable sources. Use the
:doc:`API reference <../api/reference>` for signatures, defaults and symbols
in each binding.

.. toctree::
   :maxdepth: 1
   :caption: From a component to a running workspace

   ch01_getting_ready
   ch03_cycles
   ch05_activities
   ch02_topics
   subscribing
   sharing
   ch16_deploying
   security

.. toctree::
   :maxdepth: 1
   :caption: Build a system that keeps its contracts

   ch13_real_time
   ch04_sequences
   ch07_parameters
   ch06_life_cycle
   ch08_services
   ch09_actions
   ch10_transforms
   ch11_time
   ch14_ros2
   systems

.. toctree::
   :maxdepth: 1
   :caption: Operate the robot

   modes
   ch12_watching
   manager
   ch15_easynav
   cli

:doc:`Return to the Book of CROM <../book/index>`.
