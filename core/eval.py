import socket
import logging
from datetime import datetime 


from core.errors import ERRORS
from core.cmd import RedisCmd
from core.store import NewObj,store, Put, Get, Delete, Expire
from core.config import config
from core.evict import evict
from core.aof import dumpAllAof

logger = logging.getLogger()


RESPNIL = "$-1\r\n".encode()
RESPOK = "+OK\r\n".encode()
RESPEXPIRY= ":-1\r\n".encode()
RESPNEVEREXPIRES = ":-2\r\n".encode()

def Encode(o: object, isSimple: bool = False) -> list[bytes]:
    if isinstance(o, str): 
        if isSimple: 
            return f"+{o}\r\n".encode()
        else:
            return f"${len(o)}\r\n{o}\r\n".encode()
    if isinstance(o, int):
        return f":{o}\r\n".encode()
    if isinstance(o, Exception):
        return f"-{o}\r\n".encode('utf-8')
        
    return bytearray()

PONG_RESPONSE = b"+PONG\r\n"
def evalPING(args: list[str], client: socket.socket):
    if len(args) >= 2:
        return Encode(Exception("ERR wrong number of arguments for 'ping' command"))
    
    if len(args) == 0:
        b = PONG_RESPONSE
    else:
        b = Encode(args[0])

    return b

def evalGET(args: list[str], client: socket.socket):
    if len(args) < 1:
        return Encode(Exception(ERRORS.GET_WRONG_ARGS))
    
    obj = Get(args[0])
    if obj is None: 
        return RESPNIL
    
    if obj.expiryMs != -1 and obj.expiryMs < datetime.now().timestamp() * 1000:
        Delete(args[0])
        return RESPNIL
    
    return (Encode(obj.value))    

def evalSET(args: list[str], client: socket.socket):
    if len(args) < 2:
        return Encode(Exception(ERRORS.SET_WRONG_ARGS))
    
    key, value = args[0], args[1]
    exDurationMs = -1

    if len(args) > 2:
        i = 2
        while True:
            match args[i]:
                case "EX" | "ex":
                    i+=1
                    if i == len(args):
                        return Encode(Exception(ERRORS.SYNTAX_ERROR))
                    try:
                        exDurationSec = int(args[i])
                    except ValueError:
                        return Encode(Exception(ERRORS.VALUE_ERROR_INTEGER))
                    
                    exDurationMs = exDurationSec * 1000
                case _:
                    return Encode(Exception(ERRORS.SYNTAX_ERROR))
                
            break
    if (len(store) >= config.MAX_KEYS):
        logger.info("MAX_KEYS reached - Evicting 1 key")
        evict()

    Put(key, NewObj(value, exDurationMs))
    return RESPOK

def evalTTL(args: list[str], client: socket.socket):
    if len(args) != 1:
        return Encode(Exception(ERRORS.TTL_WRONG_ARGS))

    obj = Get(args[0])
    if obj is None:
        return RESPNIL
    
    if obj.expiryMs == -1:
        return RESPEXPIRY
    
    durationMs = obj.expiryMs - (datetime.now().timestamp() * 1000)
    if durationMs < 0:
        Delete(args[0])
        return RESPNEVEREXPIRES
    
    return Encode(int(durationMs // 1000))

def evalDEL(args: list[str], client: socket.socket):
    if len(args) == 0:
        return Encode(Exception(ERRORS.DEL_WRONG_ARGS))
    deleted_keys = 0
    for arg in args:
        if Delete(arg):
            deleted_keys+=1
    
    return Encode(deleted_keys)

def evalEXPIRE(args: list[str], client: socket.socket): 
    if len(args) < 2: 
        return Encode(Exception(ERRORS.EXPIRE_WRONG_ARGS))
    
    try:
        key = args[0]
        expiryMs = int(args[1]) * 1000
    except:
        return Encode(Exception(ERRORS.SYNTAX_ERROR))
    
    expired = Expire(key, expiryMs)
    return Encode(expired)

def evalBGREWRITEAOF(client: socket.socket):
    is_success = dumpAllAof()
    if is_success:
        return RESPOK
    return Encode(Exception(ERRORS.BGREWRITEAOFFAILED))


def ExpireSample():
    """
        1. Iterate through the keys from the dictionary
        2. If a key is expired, delete it and count it.
        3. Run the loop until 20 keys are touched. 
        4. Return the percentage of the keys that were expired (i.e. deleted) from 20. 
    """

    limit = 20
    keys_to_delete = []

    for key, value in store.items():
        if value.expiryMs != -1:
            limit-=1
            if value.expiryMs <= datetime.now().timestamp() * 1000: 
                keys_to_delete.append(key)
            

        if limit == 0:
            break
    
    for key in keys_to_delete:
        Delete(key)

    return float(len(keys_to_delete) / 20)
    
def evalAndRespond(cmds: list[RedisCmd], client: socket.socket) -> Exception | None:
    result_buffer = b''
    for cmd in cmds:
        command = cmd.cmd
        args = cmd.args

        logger.info(f"evalAndRespond args {args}")

        if command.upper() == 'PING':
            result_buffer+=evalPING(args, client)
        elif command.upper() == 'GET':
            result_buffer+= evalGET(args,client)
        elif command.upper() == 'SET':
            result_buffer+= evalSET(args,client)
        elif command.upper() == 'TTL':
            result_buffer+= evalTTL(args,client)
        elif command.upper() == 'DEL':
            result_buffer+= evalDEL(args,client)
        elif command.upper() == 'EXPIRE':
            result_buffer+= evalEXPIRE(args,client)
        elif command.upper() == 'BGREWRITEAOF':
            result_buffer+= evalBGREWRITEAOF(client)
        else:
            result_buffer+=evalPING([], client)

    client.sendall(result_buffer)