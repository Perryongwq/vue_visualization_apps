#FROM 163.50.34.38:5002/system/python:3.13.1-slim-bullseye
FROM 163.50.34.38:5002/system/python:3.13.6-slim-bullseye-cryptography

WORKDIR /fastapi-app

COPY requirements.txt .

RUN pip install --no-cache-dir --index-url http://163.50.34.43:59090 pip --upgrade --trusted-host 163.50.34.43 
RUN pip install --no-cache-dir --index-url http://163.50.34.43:59090 -r requirements.txt --trusted-host 163.50.34.43 

ADD ./instantclient_19_25.tar.gz /
ENV LD_LIBRARY_PATH /instantclient_19_25

COPY . .

# RUN rm -rf ./instantclient_19_25.tar.gz && echo "163.50.34.61   mes-realtimedb01" >> /etc/hosts
RUN rm -rf ./instantclient_19_25.tar.gz 

CMD ["python","-W","ignore", "app.py"]
# CMD ["python", "app.py"]
