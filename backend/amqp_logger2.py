import os
import pika
import json,sys
from datetime import datetime
from pika import DeliveryMode
from pika.exchange_type import ExchangeType
import logging

logger = logging.getLogger(__name__)

class amqp_logger2:
    applicationID =''
    def __init__(self, applicationid = 'amqp_logger'):
        global pikacfg
        self.applicationID = applicationid
        # global credentials,parameters
        try :
            with open("conf/amqp_log_conf.json", "r") as jsonfile:
                pikacfg = json.load(jsonfile)
        except Exception as er:
            print('Error:'+str(er))
            sys.exit(f'Error: ${er}') 
                    
    def send_critical(self,messages):
        connection = pika.BlockingConnection(pika.ConnectionParameters(host= pikacfg['PIKA_SVR'], port=pikacfg['PIKA_PORT'],virtual_host=pikacfg['PIKA_LOG_VHOSTS'],
                credentials=pika.PlainCredentials(pikacfg['PIKA_CRES_USER'], pikacfg['PIKA_CRES_PWD'])))        
        channel = connection.channel()
        channel.confirm_delivery()
        channel.basic_publish(exchange='', routing_key=pikacfg['CRITICAL_QUEUE'], body=messages, properties=pika.BasicProperties(delivery_mode=2))
        connection.close()    
        
    def send_errors(self,messages):
        connection = pika.BlockingConnection(pika.ConnectionParameters(host= pikacfg['PIKA_SVR'], port=pikacfg['PIKA_PORT'],virtual_host=pikacfg['PIKA_LOG_VHOSTS'],
                credentials=pika.PlainCredentials(pikacfg['PIKA_CRES_USER'], pikacfg['PIKA_CRES_PWD'])))        
        channel = connection.channel()
        channel.confirm_delivery()
        channel.basic_publish(exchange='', routing_key=pikacfg['ERROR_QUEUE'], body=messages, properties=pika.BasicProperties(delivery_mode=2))
        connection.close()            

    def send_events(self,messages):
        connection = pika.BlockingConnection(pika.ConnectionParameters(host= pikacfg['PIKA_SVR'], port=pikacfg['PIKA_PORT'],virtual_host=pikacfg['PIKA_LOG_VHOSTS'],
                credentials=pika.PlainCredentials(pikacfg['PIKA_CRES_USER'], pikacfg['PIKA_CRES_PWD'])))        
        channel = connection.channel()
        channel.confirm_delivery()
        channel.basic_publish(exchange='', routing_key=pikacfg['SYSTEM_EVENTS'], body=messages, properties=pika.BasicProperties(delivery_mode=2))
        connection.close()            
        
    def send_tests(self,messages):
        connection = pika.BlockingConnection(pika.ConnectionParameters(host= pikacfg['PIKA_SVR'], port=pikacfg['PIKA_PORT'],virtual_host=pikacfg['PIKA_LOG_VHOSTS'],
                credentials=pika.PlainCredentials(pikacfg['PIKA_CRES_USER'], pikacfg['PIKA_CRES_PWD'])))        
        channel = connection.channel()
        channel.confirm_delivery()
        channel.basic_publish(exchange='', routing_key=pikacfg['TESTING'], body=messages, properties=pika.BasicProperties(delivery_mode=2))
        connection.close()     
        
    def __del__(self):
        logger.info(f'amqp_logger class destruct  : {self.applicationID} :{datetime.now()}')             
        
        