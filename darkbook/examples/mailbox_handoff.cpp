#include <string_view>

#include "crom/crom.hpp"

class NumberProducer : public crom::Component
{
public:
  explicit NumberProducer(crom::MailboxSender<unsigned> & sender)
  : crom::Component("producer"), sender_(sender)
  {}

  void produce(crom::Cycle &)
  {
    if (!sender_.send(++number_)) {
      warn("Mailbox full. Dropped %u", number_);
    }
  }

private:
  crom::MailboxSender<unsigned> & sender_;
  unsigned number_ = 0;
};

class NumberConsumer : public crom::Component
{
public:
  explicit NumberConsumer(crom::MailboxReceiver<unsigned> & receiver)
  : crom::Component("consumer"), receiver_(receiver)
  {}

  void consume(crom::Cycle &)
  {
    while (const auto number = receiver_.take()) {
      info("Received %u", *number);
    }
  }

private:
  crom::MailboxReceiver<unsigned> & receiver_;
};

int main(int argc, char ** argv)
{
  crom::init(argc, argv);
  crom::Mailbox<unsigned> mailbox("numbers", 8);
  auto sender = mailbox.sender();
  auto receiver = mailbox.receiver();
  NumberProducer producer(sender);
  NumberConsumer consumer(receiver);

  if (argc > 1 && std::string_view(argv[1]) == "--ordered") {
    crom::Activity chain("handoff", crom::hz(5.0));
    chain.add(producer, crom::Ports(sender), &NumberProducer::produce);
    chain.add(consumer, crom::Ports(receiver), &NumberConsumer::consume);
    crom::run(chain);
  } else {
    producer.activity("send", crom::hz(5.0).outputs(sender), &NumberProducer::produce);
    consumer.activity("receive", crom::hz(2.0).inputs(receiver), &NumberConsumer::consume);
    crom::run(producer, consumer);
  }
}
