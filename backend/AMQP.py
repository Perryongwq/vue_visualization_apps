import json
import logging
from amqpconnection import AmqpConnection
from configreader.configreader import return_config
from util.utilfunc import utilfunc

logger = logging.getLogger(__name__)
format = "%Y/%m/%d %H:%M:%S"

class AMQP:
    def __init__(self) -> None:
        
        self.cfg = return_config(0)

        pass

    def initializequeue(self):
        try:
            global dataqueue

            dataqueue = AmqpConnection()
            dataqueue.__init__(self.cfg['PIKA_SVR'],self.cfg['PIKA_PORT'],self.cfg['PIKA_CRES_USER'],self.cfg['PIKA_CRES_PWD'],vhosts=self.cfg['PIKA_VHOSTS'],connection_name=self.cfg['QUEUE_NAME'],exchanges='',queues=self.cfg['QUEUE_NAME'],routingkeys=self.cfg['QUEUE_NAME'],qdurable='True',queuetype='QUEUE')
            dataqueue.connect()
            dataqueue.setup_queues_task()
        except Exception as e:
            funcname='initializequeue'
            logger.info('Error Occured on  %s: %s', funcname,e)
            utilfun = utilfunc(self.cfg["APP_NAME"],funcname)
            utilfun.amqp_message(e)
    

    def createsendjson(self, sql,data):

        data = {
        "sql": sql,
        "data":data,
        "token" : self.cfg['tokens']
        }

        data = json.dumps(data)

        return data

    def send_pika_json(self,sql,data):
        try:
            temp = self.createsendjson(sql,data) 
            self.send_message_loop(dataqueue,temp)

        except Exception as e:
            print('in pika send json' , e)
            funcname='send_pika_json'
            logger.info('Error Occured on  %s: %s', funcname,e)
            utilfun = utilfunc(self.cfg["APP_NAME"],funcname)
            utilfun.amqp_message(e)

    def send_message_loop(self,dataqueue,payload):
        try:
            dataqueue.send_message(payload)

        except Exception as e:
            funcname='send_pika_json'
            logger.info('Error Occured on  %s: %s', funcname,e)
            utilfun = utilfunc(self.cfg["APP_NAME"],funcname)
            utilfun.amqp_message(e)
