:orphan:
:nosearch:

The Dark Book of CROM
#####################

.. container:: crom-dark-book

   .. image:: /images/crom_dark_book.webp
      :alt: The Dark Book of CROM

You found it. This is the other Book: the one that begins with the component, as if
nothing had been there before, and builds everything else on top of it. :doc:`The Book of
CROM <../book/index>` starts from the ROS 2 node you already have. This one starts from
the stone.

This book teaches CROM by building with it. Each chapter adds one idea to the ones before,
with programs you run on your machine and tools that show what they do. By the end you will
have written components that talk to each other and to ROS 2, keep their pace, refuse stale
data, start and stop as one, serve and ask, know where things are and what time it is — and
you will have seen a whole navigation stack do the same.

Every listing comes from :repo:`crom_examples`, in each language it is written in: pick
yours in the tabs, and the others follow. The examples are built and tested every day
against CROM, so what you read is what runs.

Who this book is for
====================

For anybody who writes robot software. Knowing ROS 2 helps — CROM is part of its world, and
the book says where things are the same and where they differ — but it is not needed. You
can follow it in Rust, C++, Python, Ada or TypeScript; the ideas are the same in all of them.

How to read it
==============

In order, the first time: chapters build on each other. Keep a terminal for ``crom ps``
open while you read — seeing your components from outside is half of the lesson.

.. toctree::
   :maxdepth: 1
   :caption: Chapters

   ch01_getting_ready
   ch02_topics
   ch03_cycles
   ch04_sequences
   ch05_activities
   ch06_life_cycle
   ch07_parameters
   ch08_services
   ch09_actions
   ch10_transforms
   ch11_time
   ch12_watching
   ch13_real_time
   ch14_ros2
   ch15_easynav
   ch16_deploying
