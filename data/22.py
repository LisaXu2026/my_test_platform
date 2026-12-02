'''
#！ /usr/bin/nev python
#  encoding:utf-8

@ author:xus
@ file:22.py
@ time:2026/8/17 10:20
'''
from  datetime import datetime
import uuid

print(datetime.now())
print(uuid.uuid1())
print(uuid.uuid3(uuid.NAMESPACE_DNS,'rose'))
print(uuid.uuid4())

