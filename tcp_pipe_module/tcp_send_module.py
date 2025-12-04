import socket
import re


def hex_to_bytes(s: str) -> bytes:
    """
    '02 03', '0203', '0x02,0x03' 등 문자열을 bytes로 변환
    """
    s = s.replace("0x", "").replace("0X", "")
    s = "".join(ch for ch in s if ch not in " \t\r\n,")
    if len(s) % 2 != 0:
        raise ValueError("HEX 길이가 홀수입니다")
    return bytes(int(s[i : i + 2], 16) for i in range(0, len(s), 2))


def bytes_to_hex(b: bytes) -> str:
    """bytes → 'AA BB CC' 형태 문자열"""
    return " ".join(f"{x:02X}" for x in b)


def send_hex(
    host: str, port: int, hex_str: str, connect_timeout=5.0, idle_timeout=1.0
) -> bytes:
    """
    HEX 문자열을 TCP로 보내고 응답을 수신
    - host, port : 서버 주소
    - hex_str    : "02 39 39 2C 56 31 2C 03 35 36 04" 같은 HEX 문자열
    - connect_timeout : 연결 타임아웃
    - idle_timeout    : 수신 타임아웃 (idle_timeout초 동안 데이터 없으면 종료)
    """
    tx = hex_to_bytes(hex_str)
    with socket.create_connection((host, port), timeout=connect_timeout) as s:
        s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        s.settimeout(idle_timeout)
        s.sendall(tx)

        buf = bytearray()
        while True:
            try:
                chunk = s.recv(4096)
                if not chunk:  # 연결 종료
                    break
                # if b"\x04" in chunk:  # 연결 종료
                #     break
                buf += chunk
            except socket.timeout:
                break
        return bytes(buf)


def make_cmd_hex(id_str: str, *parts: str) -> str:
    """
    id_str: "01"~"99" 같은 2자리 문자 (ASCII)
    parts : ["V1"] or ["R1"] or ["C1","3"] 처럼 커맨드와 파라미터(문자열)
    반환   : "02 .. 04" 형식의 공백 구분 HEX 문자열
    
    프레임 구조: STX + ID + , + CMD + , + [DATA,]... + ETX + BCC + EOT
    """
    if len(id_str) != 2 or not id_str.isdigit():
        raise ValueError("ID는 '01'~'99' 두 자리 숫자 문자열이어야 함")

    # 각 part 뒤에 콤마를 붙여서 연결
    # 예: ["V1"] -> "V1," / ["C1", "3"] -> "C1,3,"
    parts_with_comma = ",".join(parts) + ","
    
    frame_ascii = (
        b"\x02"
        + id_str.encode("ascii")
        + b","
        + parts_with_comma.encode("ascii")
        + b"\x03"
    )
    # BCC = STX~ETX까지 바이트 합의 하위 1바이트를 ASCII 2글자(High/Low)로 전송
    bcc_val = sum(frame_ascii) & 0xFF
    bcc_ascii = f"{bcc_val:02X}".encode("ascii")  # 예: 0x56 -> b"56"

    full = frame_ascii + bcc_ascii + b"\x04"
    return " ".join(f"{b:02X}" for b in full)


def hex2(n: int) -> str:
    if not (0 <= n <= 0xFF):
        raise ValueError("HEX2 범위 초과")
    return f"{n:02X}"


# ── 장비 버전 읽기 V1 ──
def build_v1(id_str: str) -> str:
    """장비 버전 조회 명령 생성"""
    return make_cmd_hex(id_str, "V1")


# ── 장비 상태 읽기 R1 ──
def build_r1(id_str: str) -> str:
    """장비 상태 조회 명령 생성"""
    return make_cmd_hex(id_str, "R1")


# ── 운전 설정 C1 (X = 0:수동, 1:자동, 2:수동공급정지, 3:수동공급개시) ──
def build_c1(id_str: str, mode: int) -> str:
    """
    운전 모드 설정 명령 생성
    - mode: 0(수동), 1(자동), 2(수동공급정지), 3(수동공급개시)
    """
    if mode not in (0, 1, 2, 3):
        raise ValueError("mode는 0/1/2/3 중 하나")
    return make_cmd_hex(id_str, "C1", str(mode))


def hex4(n: int) -> str:
    if not (0 <= n <= 0xFFFF):
        raise ValueError("HEX4 범위 초과")
    return f"{n:04X}"


def build_c3(id_str: str, mode: int, reset_counter_hex: str = "00000000") -> str:
    """
    C3 초기화 명령 생성
    - mode: 0(pointer), 1(pointer+data 전체 초기화), 2(pointer RESET: counter 필요)
    - reset_counter_hex: 모드=2에서만 의미(HEX 8자리)
    """
    if mode not in (0, 1, 2):
        raise ValueError("mode는 0/1/2 중 하나")
    if mode == 2:
        if not (
            len(reset_counter_hex) == 8
            and all(c in "0123456789ABCDEFabcdef" for c in reset_counter_hex)
        ):
            raise ValueError("reset_counter_hex는 HEX 8자리")
        return make_cmd_hex(id_str, "C3", str(mode), reset_counter_hex.upper())

    return make_cmd_hex(id_str, "C3", str(mode), "00000000")


# 스케줄 메모리 초기화
def reset_all_schedules(id_str: str = "99") -> str:
    """
    스케줄/메모리 전부 초기화(권장): C3 모드1 사용
    - 단일 장비: id_str='01'~'99'
    - 전 장비 브로드캐스트: id_str='00' (응답 없음)
    """
    return build_c3(id_str, mode=1)


# 스케줄 메모리 설정
def build_c7(
    id_str: str,
    mem_no: int,
    hour: int,
    minute: int,
    qty_kg: float,
    feed_pct: int,
    rotate_pct: int,
) -> str:
    if not (1 <= mem_no <= 10):
        raise ValueError("메모리 NO는 1~10")
    if not (0 <= hour <= 23):
        raise ValueError("시(hour) 0~23")
    if not (0 <= minute <= 59):
        raise ValueError("분(minute) 0~59")
    if not (1 <= feed_pct <= 100):
        raise ValueError("공급속도 1~100%")
    if not (1 <= rotate_pct <= 100):
        raise ValueError("회전속도 1~100%")

    dat1 = hex2(hour)
    dat2 = hex2(minute)
    dat3 = hex4(int(round(qty_kg * 10)))  # 0.1kg 단위
    dat4 = hex2(feed_pct)
    dat5 = hex2(rotate_pct)
    no = hex2(mem_no)

    return make_cmd_hex(id_str, "C7", no, dat1, dat2, dat3, dat4, dat5)


def build_r7(id_str: str, mem_no: int) -> str:
    if not (1 <= mem_no <= 10):
        raise ValueError("메모리 NO는 1~10")
    return make_cmd_hex(id_str, "R7", hex2(mem_no))


def parse_r1(resp: bytes):
    s = resp.decode(errors="ignore")
    body = s.strip().split(",")
    # ['99','R1','01','0C','1E','00FA','64','46','']
    mode = int(body[2], 16)  # 운전 모드 (0=수동,1=자동,2=정지,3=공급중)
    hour = int(body[3], 16)
    minute = int(body[4], 16)
    remain_qty = int(body[5], 16) / 10.0  # kg
    feed_pct = int(body[6], 16)
    rotate_pct = int(body[7], 16)
    return {
        "mode": mode,
        "hour": hour,
        "minute": minute,
        "remain_qty_kg": remain_qty,
        "feed_speed_pct": feed_pct,
        "rotate_speed_pct": rotate_pct,
    }


def parse_r7(resp: bytes):
    # STX~ETX 사이만 추출
    s = resp.decode(errors="ignore")
    # "99,R7,01,09,00,0064,14,1E," 꼴에서 분리
    body = s.strip().split(",")
    # ['99','R7','01','09','00','0064','14','1E','']
    slot = int(body[2], 16)  # 메모리 번호 (HEX → int)
    hour = int(body[3], 16)  # 시
    minute = int(body[4], 16)  # 분
    qty = int(body[5], 16) / 10.0  # 공급량 (kg)
    feed_pct = int(body[6], 16)  # 공급속도 %
    rotate_pct = int(body[7], 16)  # 회전속도 %

    return {
        "slot": slot,
        "hour": hour,
        "minute": minute,
        "quantity_kg": qty,
        "feed_speed_pct": feed_pct,
        "rotate_speed_pct": rotate_pct,
    }


def parse_v1(resp: bytes):
    s = resp.decode(errors="ignore")

    # STX/ETX/EOT 위치 찾기
    try:
        stx = s.index("\x02")
        etx = s.index("\x03")
        eot = s.index("\x04")
    except ValueError:
        raise ValueError("STX/ETX/EOT가 없는 응답")

    core = s[stx + 1 : etx]  # STX~ETX 사이 → 진짜 본문
    tail = s[etx + 1 : eot]  # ETX~EOT 사이 → 보통 BCC인데, 장비가 꼬리 토큰을 붙임

    parts = core.split(",")
    if len(parts) < 3 or parts[1] != "V1":
        raise ValueError("V1 응답 형식 아님")

    dev_id = parts[0]
    info = ",".join(parts[2:]).strip()

    # 버전 추출
    m = re.search(r"\b(\d+\.\d+[A-Z]?)\b", info)
    version = m.group(1) if m else None

    tag = tail.strip() if tail else None

    return {"id": dev_id, "info": info, "version": version, "tag": tag}


# # 사용 예시
# parsed = parse_r7(resp)
# print(parsed)

# ───────────────────────────────────────────────
# 사용 예시
if __name__ == "__main__":
    host = "59.8.115.116"
    port = 3103

    # ID=99, 슬롯1, 08:30에 1.2kg, 공급속도 80%, 회전속도 70%
    cmd_c7 = build_c7("99", 1, 8, 30, 1.2, 80, 70)

    # 슬롯1 읽기
    cmd_r7 = build_r7("99", 1)

    # 스케줄 메모리 초기화
    cmd_c3 = reset_all_schedules("99")

    cmd = cmd_c3

    resp = send_hex(host, port, cmd, idle_timeout=3.0)
    print("--------------------------------")
    print("전송 값 : ", cmd)
    print("--------------------------------")
    print("응답 값 : ", resp)
    print("[RX HEX]", bytes_to_hex(resp))
    # parsed = parse_r1(resp)
    # print(parsed)

    try:
        print("[RX ASCII]", resp.decode(errors="ignore"))
    except Exception:
        pass
