from fastapi import FastAPI

from tcp_pipe_module.tcp_send_module import (
    send_hex,
    build_v1,
    build_r1,
    build_c1,
    parse_v1,
    parse_r1,
    reset_all_schedules,
    bytes_to_hex,
    build_r7,
    parse_r7,
    build_c7,
)

app = FastAPI()

# 접속 정보
HOST = "192.168.10.171"
TCP_PORT = 8000


# 장비 버전 조회, 정보 조회
@app.get("/device/{device_id}")
def get_version(device_id: str):
    resp = send_hex(HOST, TCP_PORT, build_v1(device_id), idle_timeout=3.0)
    parsed = parse_v1(resp)
    return {"response": parsed}


# 장비 상태 조회
@app.get("/device/{device_id}/status")
def get_status(device_id: str):
    resp = send_hex(HOST, TCP_PORT, build_r1(device_id), idle_timeout=3.0)
    parsed = parse_r1(resp)
    return {"response": parsed}


# Reset 은 재확인 필요
# @app.get("/device/{device_id}/reset")
# def reset_schedules(device_id: str):
#     resp = send_hex(HOST, TCP_PORT, reset_all_schedules(device_id), idle_timeout=3.0)
#     result = resp.decode(errors="ignore")
#     return {"response": result}


# 스케줄 조회
@app.get("/device/{device_id}/schedule/{mem_no}")
def get_schedule(device_id: str, mem_no: int):
    resp = send_hex(HOST, TCP_PORT, build_r7(device_id, mem_no), idle_timeout=3.0)
    parsed = parse_r7(resp)
    return {"response": parsed}


# 스케줄 설정
@app.get("/device/{device_id}/schedule/{mem_no}/start/{hour}:{minute}/{kg}/{speed}/{rotate}")
def start_schedule(
    device_id: str, mem_no: int, hour: int, minute: int, kg: float, speed: int, rotate: int
):
    resp = send_hex(
        HOST,
        TCP_PORT,
        build_c7(device_id, mem_no, hour, minute, kg, speed, rotate),
        idle_timeout=3.0,
    )
    result = resp.decode(errors="ignore")
    return {"response": result}


# mode 전환, 0: 수동, 1: 자동, 2: 수동공급정지, 3: 수동공급개시
@app.get("/device/{device_id}/mode/{mode}")
def set_mode(device_id: str, mode: int):
    if mode not in (0, 1, 2, 3):
        return {"response": "failed to set mode"}

    resp = send_hex(HOST, TCP_PORT, build_c1(device_id, mode), idle_timeout=3.0)
    result = resp.decode(errors="ignore")
    return {"response": result}


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(app, host="0.0.0.0", port=8000)
