import logging


class EscapeNewlinesFilter(logging.Filter):
    def filter(self, record):
        if isinstance(record.msg, str):
            record.msg = record.msg.replace("\n", "\\n").replace("\r", "\\r")
        return True
