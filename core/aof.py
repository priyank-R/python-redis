import os
import logging
from core.config import config
from core.store import store
from typing import TextIO
from datetime import datetime

logger = logging.getLogger()

def dumpKey(file: TextIO, key: str, value: str):
    key_bytes = key.encode("utf-8")
    value_bytes = value.encode("utf-8")

    file.write(b"*3\r\n$3\r\nSET\r\n"
               + f"${str(len(key_bytes))}\r\n".encode('ascii') + key_bytes + b"\r\n"
               + f"${str(len(value_bytes))}\r\n".encode('ascii') + value_bytes + b"\r\n"
              )

def dumpAllAof()->bool:
    try:
        temp_path = config.AOF_FILE_PATH + str(int(datetime.now().timestamp()))
        with open(temp_path, "ab") as f:
            for key, obj in store.items():
                dumpKey(f, key, obj.value)

            f.flush()
            os.fsync(f.fileno())
        os.replace(temp_path, config.AOF_FILE_PATH)
        return True
    except Exception as e:
        logger.error(e)
        return False