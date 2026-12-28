#include <cstdint>
#include <string_view>

#include "crom/crom.hpp"
#include "crom/std_msgs/msg/u_int32.hpp"

using Reading = crom::std_msgs::msg::UInt32;

class Sensor : public crom::Component
{
public:
  Sensor() : crom::Component("sensor"), raw(connect_out<Reading>("/raw"))
  {}

  void read(crom::Cycle & cycle)
  {
    Reading reading;
    reading.data = static_cast<std::uint32_t>(cycle.number());
    raw.set(reading);
  }

  crom::Out<Reading> raw;
};

class Filter : public crom::Component
{
public:
  Filter()
  : crom::Component("filter"),
    raw(connect_in<Reading>("/raw")),
    filtered(connect_out<Reading>("/filtered"))
  {}

  void pass(crom::Cycle &)
  {
    if (const auto * reading = raw.get()) {
      filtered.set(*reading);
    }
  }

  crom::In<Reading> raw;
  crom::Out<Reading> filtered;
};

class Controller : public crom::Component
{
public:
  Controller() : crom::Component("controller"), filtered(connect_in<Reading>("/filtered"))
  {}

  void decide(crom::Cycle & cycle)
  {
    if (const auto * reading = filtered.get()) {
      const auto age = cycle.number() - reading->data;
      info("Cycle %llu: reading %u (%llu cycles old)",
        static_cast<unsigned long long>(cycle.number()), reading->data,
        static_cast<unsigned long long>(age));
    }
  }

  crom::In<Reading> filtered;
};

int main(int argc, char ** argv)
{
  crom::init(argc, argv);
  Sensor sensor;
  Filter filter;
  Controller controller;

  crom::Activity chain("pipeline", crom::hz(10.0).max_cycles(6));
  const bool reverse = argc > 1 && std::string_view(argv[1]) == "reverse";
  if (reverse) {
    chain.add(controller, crom::Ports(controller.filtered), &Controller::decide);
    chain.add(filter, crom::Ports(filter.raw, filter.filtered), &Filter::pass);
    chain.add(sensor, crom::Ports(sensor.raw), &Sensor::read);
  } else {
    chain.add(sensor, crom::Ports(sensor.raw), &Sensor::read);
    chain.add(filter, crom::Ports(filter.raw, filter.filtered), &Filter::pass);
    chain.add(controller, crom::Ports(controller.filtered), &Controller::decide);
  }
  crom::run(chain);
}
