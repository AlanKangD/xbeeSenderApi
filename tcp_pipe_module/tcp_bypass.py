# TCP -> Serial 파이프 모듈

import asyncio
import socket
import contextlib

try:
    import serial_asyncio
except ImportError:
    raise SystemExit("pyserial-asyncio 가 필요합니다.  `pip install pyserial-asyncio`")

ECHO_BACK = True  # 테스트용. 완료 후 False 또는 삭제.

# ── TCP 리스닝 설정 ─────────────────────────────────────────────
LOCAL_HOST = "0.0.0.0"
LOCAL_PORT = 8000  # 클라이언트가 접속할 포트
IDLE_TIMEOUT = 300  # 초, 무활동 시 종료

# ── Serial 설정 (환경에 맞게 수정) ─────────────────────────────
SERIAL_PORT = "/dev/ttyUSB0"
SERIAL_BAUDRATE = 115200
SERIAL_BYTESIZE = 8
SERIAL_PARITY = "N"  # 'N','E','O','M','S'
SERIAL_STOPBITS = 1
SERIAL_XONXOFF = False
SERIAL_RTSCTS = False
SERIAL_DSRDTR = False
SERIAL_READ_CHUNK = 65536


async def pipe(
    reader: asyncio.StreamReader,
    writer: asyncio.StreamWriter,
    *,
    idle=IDLE_TIMEOUT,
    echo_target: asyncio.StreamWriter | None = None,
):
    """reader → writer 로 그대로 복사"""
    try:
        while True:
            data = await asyncio.wait_for(reader.read(SERIAL_READ_CHUNK), timeout=idle)
            if not data:
                break
            writer.write(data)
            await writer.drain()
            if echo_target is not None:  # ← 추가: 에코백
                echo_target.write(data)
                await echo_target.drain()
    except (asyncio.TimeoutError, ConnectionError):
        pass
    except Exception:
        pass
    finally:
        with contextlib.suppress(Exception):
            writer.close()
            await writer.wait_closed()


async def open_serial():
    """시리얼(장치)과의 asyncio 스트림 열기"""
    reader, writer = await serial_asyncio.open_serial_connection(
        url=SERIAL_PORT,
        baudrate=SERIAL_BAUDRATE,
        bytesize=SERIAL_BYTESIZE,
        parity=SERIAL_PARITY,
        stopbits=SERIAL_STOPBITS,
        xonxoff=SERIAL_XONXOFF,
        rtscts=SERIAL_RTSCTS,
        dsrdtr=SERIAL_DSRDTR,
    )
    return reader, writer


async def handle_client(
    client_reader: asyncio.StreamReader, client_writer: asyncio.StreamWriter
):
    # 클라이언트 소켓 옵션 (지연 최소화 / keepalive)
    with contextlib.suppress(Exception):
        sock = client_writer.get_extra_info("socket")
        if sock and isinstance(sock, socket.socket):
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)

    # 시리얼 연결
    try:
        serial_reader, serial_writer = await asyncio.wait_for(open_serial(), timeout=5)
    except Exception:
        with contextlib.suppress(Exception):
            client_writer.close()
            await client_writer.wait_closed()
        return

    # 양방향 파이프: TCP→Serial, Serial→TCP
    t1 = asyncio.create_task(
        pipe(
            client_reader,
            serial_writer,
            echo_target=(client_writer if ECHO_BACK else None),
        )
    )
    t2 = asyncio.create_task(pipe(serial_reader, client_writer))

    done, pending = await asyncio.wait({t1, t2}, return_when=asyncio.FIRST_COMPLETED)

    # 남은 파이프/연결 정리
    for t in pending:
        t.cancel()
    with contextlib.suppress(Exception):
        serial_writer.close()
        await serial_writer.wait_closed()
    with contextlib.suppress(Exception):
        client_writer.close()
        await client_writer.wait_closed()


async def main():
    server = await asyncio.start_server(
        handle_client, LOCAL_HOST, LOCAL_PORT, reuse_port=True
    )
    addrs = ", ".join(str(s.getsockname()) for s in server.sockets)
    print(f"TCP↔Serial bridge listening on {addrs} -> {SERIAL_PORT}@{SERIAL_BAUDRATE}")
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
