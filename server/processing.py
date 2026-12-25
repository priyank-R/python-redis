import logging
import socket 
from core.resp import readArrayString, decode
from core.eval import evalAndRespond, evalPING
from core.cmd import RedisCmd

logger = logging.getLogger()
def read_commands(data: bytes):
    commands = decode(data)
    result = []
    for c in commands:
        if not isinstance(c, Exception):
            result.append(RedisCmd(c[0], c[1:]))
    return result
            
def respond(cmds: list[RedisCmd], tcp_conn: socket):
    evalAndRespond(cmds, tcp_conn)

def respondError(e: Exception, client: socket.socket):
    try:
        client.sendall(f"-\r\n{e}\r\n".encode('utf-8'))
    except Exception as e:
        logger.error(e)