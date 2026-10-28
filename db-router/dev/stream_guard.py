"""Bound streamed text without mistaking JSON string whitespace for grammar whitespace."""
class StreamGuardError(RuntimeError):
    pass

class StreamGuard:
    def __init__(self, max_bytes=262144, max_whitespace=4096):
        self.max_bytes=max_bytes
        self.max_whitespace=max_whitespace
        self.items={}
        self.turn_bytes={}

    def feed(self, turn, item, text):
        total=self.turn_bytes.get(turn,0)+len(text.encode('utf-8'))
        self.turn_bytes[turn]=total
        if total>self.max_bytes:
            raise StreamGuardError(f'output_byte_limit: {total}>{self.max_bytes}')
        quoted,escaped,white=self.items.get((turn,item),(False,False,0))
        for char in text:
            if quoted:
                if escaped:escaped=False
                elif char=='\\':escaped=True
                elif char=='"':quoted=False
                white=0
            elif char=='"':quoted=True;white=0
            elif char in ' \t\r\n':
                white+=1
                if white>self.max_whitespace:
                    raise StreamGuardError(f'outside_string_whitespace_limit: {white}>{self.max_whitespace}')
            else:white=0
        self.items[turn,item]=(quoted,escaped,white)
