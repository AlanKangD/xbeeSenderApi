import asyncio
import socket

# 중계 설정
LOCAL_HOST = "0.0.0.0"
LOCAL_PORT = 3100  # 클라이언트가 접속할 로컬 포트
UPSTREAM_HOST = "192.168.10.9"  # 실제 장비/서버 IP
UPSTREAM_PORT = 3880  # 실제 장비/서버 포트
IDLE_TIMEOUT = 300  # 초, 무활동 시 끊기


async def pipe(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
    try:
        while True:
            data = await asyncio.wait_for(reader.read(65536), timeout=IDLE_TIMEOUT)
            if not data:
                break
            writer.write(data)
            await writer.drain()
    except (asyncio.TimeoutError, ConnectionError):
        pass
    except Exception:
        pass
    finally:
        try:
            writer.close()
            await writer.wait_closed()
        except Exception:
            pass


async def handle_client(client_reader, client_writer):
    # 클라이언트 소켓 옵션(지연 최소화, keepalive)
    try:
        sock = client_writer.get_extra_info("socket")
        if sock:
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
    except Exception:
        pass

    # 업스트림 연결
    try:
        upstream_reader, upstream_writer = await asyncio.wait_for(
            asyncio.open_connection(UPSTREAM_HOST, UPSTREAM_PORT), timeout=5
        )
        # 업스트림 소켓 옵션
        try:
            usock = upstream_writer.get_extra_info("socket")
            if usock:
                usock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                usock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
        except Exception:
            pass
    except Exception:
        client_writer.close()
        await client_writer.wait_closed()
        return

    # 양방향 파이프를 동시 실행
    task1 = asyncio.create_task(pipe(client_reader, upstream_writer))
    task2 = asyncio.create_task(pipe(upstream_reader, client_writer))
    done, pending = await asyncio.wait(
        {task1, task2}, return_when=asyncio.FIRST_COMPLETED
    )

    # 남은 파이프 정리
    for t in pending:
        t.cancel()
    try:
        upstream_writer.close()
        await upstream_writer.wait_closed()
    except Exception:
        pass
    try:
        client_writer.close()
        await client_writer.wait_closed()
    except Exception:
        pass


async def main():
    server = await asyncio.start_server(
        handle_client, LOCAL_HOST, LOCAL_PORT, reuse_port=True
    )
    addrs = ", ".join(str(s.getsockname()) for s in server.sockets)
    print(f"TCP bypass listening on {addrs} -> {UPSTREAM_HOST}:{UPSTREAM_PORT}")
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
