import zmq

CTX = zmq.Context.instance()

CONNECT_TIMEOUT_MS = 2000


def server(bind_addr, stream_pattern=zmq.REP):
    sock = CTX.socket(stream_pattern)
    sock.bind(bind_addr)
    return sock


def client(connect_addr, stream_pattern=zmq.REQ):
    sock = CTX.socket(stream_pattern)
    # Only send over an established connection. A service that is not running is noticed after
    # CONNECT_TIMEOUT_MS, no matter how long the timeout for its answer is.
    sock.setsockopt(zmq.IMMEDIATE, 1)
    sock.setsockopt(zmq.SNDTIMEO, CONNECT_TIMEOUT_MS)
    sock.setsockopt(zmq.LINGER, 1000)
    sock.connect(connect_addr)
    return sock
