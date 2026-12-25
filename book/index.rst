The Book of CROM
################

.. container:: crom-book

   .. image:: /images/crom_book.webp
      :alt: The Book of CROM

This book is for people who write ROS 2 nodes every day. You know how to write a node,
create publishers and subscriptions, launch a system and look at it with ``ros2 topic echo``
and RViz. What you may be missing is a way to say, with numbers, **when** your code runs:
that the control loop runs every 2 ms and not "more or less every 2 ms", that it never acts
on a stale order, that somebody finds out when it is late, and that the same experiment
gives the same result twice.

CROM is an extension of ROS 2 that gives you that. It does not ask you to throw anything
away: your node is still your node, with its topics, its parameters and its tools, and it
gains what it needs to be predictable. In the first part you use CROM **inside** the nodes
you already have. Only in the second part will you meet the CROM component, and by then you
will know what it is for.

How the book is written
=======================

Each chapter adds one idea to the ones before, on the same small program: a node that
drives a motor from ``/cmd_vel``. The first part shows the code in C++ (``rclcpp``) and in
Python (``rclpy``): pick yours in the tabs, and the other pages follow. What uses only CROM
is shown in Rust, Ada and TypeScript too, already in the first part; the second part shows
every program in all five languages, where it exists in them.

The complete programs come from :repo:`crom_examples`, which is built and tested every day
against CROM. When a chapter says "this is :ex:`ros2_with_crom` in ``crom_examples``", you can
run it as it is with ``ros2 run``.

How to read it
==============

In order, the first time: every chapter builds on the ones before. Keep a terminal with
``crom ps`` open while you read. Seeing your program from outside is half of the lesson.

.. toctree::
   :maxdepth: 1
   :caption: Part one: CROM inside your ROS 2 node

   ch01_why
   ch02_getting_ready
   ch03_first_loop
   ch04_deadlines
   ch05_border
   ch06_activities
   ch07_real_time
   ch08_watching
   ch09_life_cycle
   ch10_time

.. toctree::
   :maxdepth: 1
   :caption: Part two: the CROM component

   ch11_component
   ch12_sequences
   ch13_without_callbacks
   ch14_system

.. toctree::
   :maxdepth: 1
   :caption: Appendix

   deploying
   manager
