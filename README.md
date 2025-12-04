# Feeder Control Server

급이기 장비를 제어하는 FastAPI 기반 REST API 서버입니다.

## 설치

```bash
poetry install
```

## 실행

```bash
python main.py
```

또는

```bash
uvicorn main:app --host 0.0.0.0 --port 8000
```

서버 실행 후 API 문서는 `http://localhost:8000/docs`에서 확인할 수 있습니다.

## 설정

`main.py`에서 장비 접속 정보를 설정합니다:

```python
HOST = "192.168.10.171"  # 장비 IP
TCP_PORT = 8000          # 장비 포트
```

## API 엔드포인트

모든 엔드포인트는 `device_id` (장비 ID, "01"~"99")를 경로 파라미터로 받습니다.

### 장비 버전 조회

```
GET /device/{device_id}
```

**예시:**
```bash
curl http://localhost:8000/device/99
```

### 장비 상태 조회

```
GET /device/{device_id}/status
```

**예시:**
```bash
curl http://localhost:8000/device/99/status
```

**응답 필드:**
- `mode`: 운전 모드 (0=수동, 1=자동, 2=정지, 3=공급중)
- `hour`, `minute`: 현재 시간
- `remain_qty_kg`: 잔량 (kg)
- `feed_speed_pct`: 공급속도 (%)
- `rotate_speed_pct`: 회전속도 (%)

### 운전 모드 설정

```
GET /device/{device_id}/mode/{mode}
```

**모드 값:**
| mode | 설명 |
|------|------|
| 0 | 수동 |
| 1 | 자동 |
| 2 | 수동공급정지 |
| 3 | 수동공급개시 |

**예시:**
```bash
# 장비 99번을 자동 모드로 설정
curl http://localhost:8000/device/99/mode/1
```

### 스케줄 조회

```
GET /device/{device_id}/schedule/{mem_no}
```

- `mem_no`: 메모리 번호 (1~10)

**예시:**
```bash
curl http://localhost:8000/device/99/schedule/1
```

**응답 필드:**
- `slot`: 메모리 번호
- `hour`, `minute`: 예약 시간
- `quantity_kg`: 공급량 (kg)
- `feed_speed_pct`: 공급속도 (%)
- `rotate_speed_pct`: 회전속도 (%)

### 스케줄 설정

```
GET /device/{device_id}/schedule/{mem_no}/start/{hour}:{minute}/{kg}/{speed}/{rotate}
```

**파라미터:**
- `mem_no`: 메모리 번호 (1~10)
- `hour`: 시 (0~23)
- `minute`: 분 (0~59)
- `kg`: 공급량 (kg, 소수점 가능)
- `speed`: 공급속도 (1~100%)
- `rotate`: 회전속도 (1~100%)

**예시:**
```bash
# 장비 99번, 메모리 1번에 08:30, 1.5kg, 공급속도 80%, 회전속도 70% 설정
curl http://localhost:8000/device/99/schedule/1/start/08:30/1.5/80/70
```

## 프로토콜 구조

장비와의 통신은 다음 프레임 구조를 사용합니다:

```
[STX] [ID] [,] [CMD] [,] [DATA...] [ETX] [BCC] [EOT]
```

| 필드 | HEX | 설명 |
|------|-----|------|
| STX | 0x02 | Start of Text |
| ID | ASCII 2자리 | 장비 ID ("01"~"99") |
| CMD | ASCII | 명령어 (V1, R1, C1, R7, C7 등) |
| ETX | 0x03 | End of Text |
| BCC | ASCII 2자리 | 체크섬 (STX~ETX 합의 하위 1바이트) |
| EOT | 0x04 | End of Transmission |

## 라이선스

MIT

