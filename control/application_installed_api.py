"""Bounded local Engine HTTP used by the installed application adapter and reader."""
import http.client
import json
import socket
import time

from control.capture_native import require
from control.publisher_deadline import bounded, remaining


class API:
    def __init__(self, path, *, deadline=None):
        self.path, self.deadline = str(path), deadline

    def call(self, method, route, value=None, *, raw=None, content_type=None, headers=None, deadline=None):
        deadline = min(candidate for candidate in (deadline,self.deadline,time.monotonic()+10) if candidate is not None)
        with bounded(deadline,'APPLICATION_ENGINE_IO_DEADLINE'):
            channel = socket.socket(socket.AF_UNIX)
            channel.settimeout(remaining(deadline,10,'APPLICATION_ENGINE_IO_DEADLINE'))
            connection = http.client.HTTPConnection('localhost')
            connection.sock = channel
            try:
                channel.connect(self.path)
                payload = raw if raw is not None else json.dumps(value).encode() if value is not None else None
                connection.request(method,route,payload,{'Content-Type':content_type or 'application/json',**(headers or {})})
                response = connection.getresponse()
                body = response.read(4*1024**2+1)
                require(len(body) <= 4*1024**2,'APPLICATION_ENGINE_RESPONSE_LIMIT')
                return response.status,body
            finally:
                connection.close()

    def json(self, method, route, value=None, expected=200):
        status,raw = self.call(method,route,value)
        require(status == expected,'APPLICATION_ENGINE_STATUS_'+str(status))
        require(raw or method != 'GET','APPLICATION_EMPTY_ENGINE_RESPONSE')
        return json.loads(raw) if raw else None

    def get(self, route):
        return self.json('GET',route)
