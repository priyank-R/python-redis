from core.errors import ERRORS

class Config:
    def __init__(self):
        self.MAX_KEYS = 100
        self.AOF_FILE_PATH = "./appendonly-aof"

    def set_config(self,opts: {}):
        if isinstance(opts, dict):
            MAX_KEYS = opts.get('MAX_KEYS', self.MAX_KEYS)
        else:
            raise Exception(ERRORS.BAD_CONFIG)

config = Config()
