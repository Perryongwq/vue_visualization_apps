import pika
import functools
import os
from retry import retry

class AmqpConnection:
    def __init__(self, hostname='localhost', port=5672, username='guest', password='guest',vhosts='',connection_name='',exchanges='',queues='',routingkeys='',qdurable='',queuetype=''):
        self.hostname = hostname
        self.port = port
        self.username = username
        self.password = password
        self.virtual_host = vhosts
        self.connection_name = connection_name
        self.exchanges = exchanges
        self.queues = queues
        self.routingkeys = routingkeys
        self.qdurable = qdurable
        self.queuetype = queuetype
        self.connection = None
        self.channel = None
        
        
    def send_message(self,message):

        self.connection = pika.BlockingConnection(pika.ConnectionParameters(host= self.hostname,
                port=self.port,
                virtual_host=self.virtual_host,
                credentials=pika.PlainCredentials(self.username, self.password)))        
        self.channel = self.connection.channel()
        self.channel.confirm_delivery()
        self.channel.basic_publish(exchange=self.exchanges, routing_key=self.routingkeys, body=message, properties=pika.BasicProperties(delivery_mode=2))
        self.connection.close()

    def connect(self):
        print('Attempting to connect to', self.hostname)
        params = pika.ConnectionParameters(
            host=self.hostname,
            port=self.port,
            credentials=pika.PlainCredentials(self.username, self.password),
            virtual_host = self.virtual_host,
            client_properties={'connection_name': self.connection_name})
        self.connection = pika.BlockingConnection(parameters=params)
        self.channel = self.connection.channel()
        # print('Connected Successfully to', self.hostname)
        # print('Connection Name ',self.connection_name)
        
    def extended_connect(self):
        print('Attempting to connect to', self.hostname)
        params = pika.ConnectionParameters(
            host=self.hostname,
            port=self.port,
            credentials=pika.PlainCredentials(self.username, self.password),
            virtual_host = self.virtual_host,
            client_properties={'connection_name': self.connection_name},
            heartbeat=600,blocked_connection_timeout=300)
        self.connection = pika.BlockingConnection(parameters=params)
        self.channel = self.connection.channel()
        print('Connected Successfully to', self.hostname)
        print('Connection Name ',self.connection_name)
        
    def setup_queues_fanout(self):
        #self.channel.exchange_declare(self.exchanges, exchange_type='fanout')
        if self.qdurable == 'True':
            self.channel.queue_declare(self.queues,durable=True)
        else:
            self.channel.queue_declare(self.queues,durable=False)            
        self.channel.basic_qos(prefetch_count=1)
        self.channel.queue_bind(self.queues, exchange=self.exchanges, routing_key='')
        
    def setup_queues_task(self):
        # self.channel.exchange_declare(self.exchanges, exchange_type='direct')
        if self.qdurable == 'True':
            self.channel.queue_declare(self.queues,durable=True)
        else:
            self.channel.queue_declare(self.queues,durable=False)
        # self.channel.queue_bind(self.queues, exchange=self.exchanges, routing_key=self.routingkeys)        
        
    def do_async(self, callback, *args, **kwargs):
        if self.connection.is_open:
            # print(f'calling do_sync ')
            self.connection.add_callback_threadsafe(functools.partial(callback, *args, **kwargs))
    
    def publish(self, payload):
        # print('doing publish')        
        if self.connection.is_open and self.channel.is_open:
            self.channel.basic_publish(
                exchange=self.exchanges,
                routing_key=self.routingkeys,
                body=payload
            )
            # print('publish message',payload)
        else:
            print(f'connection is close thus not sending messages')
        
    def publish_persistent(self, payload):
        # print('doing publish')        
        if self.connection.is_open and self.channel.is_open:
            self.channel.confirm_delivery()
            self.channel.basic_publish(
                exchange=self.exchanges,
                routing_key=self.routingkeys,
                body=payload,
                properties=pika.BasicProperties(delivery_mode=2)
                )
            # print('publish message',payload)
        else:
            print(f'connection is close thus not sending messages')  

    @retry(pika.exceptions.AMQPConnectionError, delay=1, backoff=2)
    def consume(self, on_message):
        if self.connection.is_closed or self.channel.is_closed:
            self.connect()
            self.setup_queues_task()
        try:
            self.channel.basic_consume(queue=self.queues, auto_ack=True, on_message_callback=on_message)
            self.channel.start_consuming()
        except KeyboardInterrupt:
            print('Keyboard interrupt received')
            self.channel.stop_consuming()
            self.connection.close()
            os._exit(1)
        except pika.exceptions.ChannelClosedByBroker:
            print('Channel Closed By Broker Exception')

    @retry(pika.exceptions.AMQPConnectionError, delay=1, backoff=2)
    def consume2(self, on_message):
        if self.connection.is_closed or self.channel.is_closed:
            self.connect()
            if self.queuetype == 'QUEUE':
                self.setup_queues_task()
            else:
                self.setup_queues_fanout()
        try:
            self.channel.basic_consume(queue=self.queues, auto_ack=True, on_message_callback=on_message)
            self.channel.start_consuming()
        except KeyboardInterrupt:
            print('Keyboard interrupt received')
            self.channel.stop_consuming()
            self.connection.close()
            os._exit(1)
        except pika.exceptions.ChannelClosedByBroker:
            print('Channel Closed By Broker Exception')            

    @retry(pika.exceptions.AMQPConnectionError, delay=1, backoff=2)
    def consume_noack(self, on_message):
        if self.connection.is_closed or self.channel.is_closed:
            self.connect()
            if self.queuetype == 'QUEUE':
                self.setup_queues_task()
            else:
                self.setup_queues_fanout()
        try:
            self.channel.basic_consume(queue=self.queues, auto_ack=False, on_message_callback=on_message)
            self.channel.start_consuming()
        except KeyboardInterrupt:
            print('Keyboard interrupt received')
            self.channel.stop_consuming()
            self.connection.close()
            os._exit(1)
        except pika.exceptions.ChannelClosedByBroker:
            print('Channel Closed By Broker Exception') 