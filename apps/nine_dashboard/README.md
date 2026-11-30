# MediFlow 9조합 실행 대시보드

공개본은 기본적으로 루프백 주소에 바인딩된다. 기존 Jetson 설치에서 노트북 접속을 사용하려면 이 폴더의 `site.local.json`에 `jetson_address`와 `operator_address`를 현장의 사설 IPv4 주소로 지정한다. 서버는 지정된 운영자와 Jetson에서 온 요청만 수락한다. 브라우저 검증 도구는 `MEDIFLOW_DASHBOARD_URL`로 접속 주소를 받는다. 실제 현장의 장치·모델·녹화 입력은 별도로 준비해야 한다.

Jetson의 설치 폴더는 `~/mediflow-dashboard-20261128`이다. 노트북과 Jetson은 기존 Tailscale 연결을 사용한다. 초기 화면은 저장 영상 dry-run이다. 약통 행과 바구니 열을 선택한 뒤 체크포인트, 속도, 지시를 확인하고 배치 확인란을 선택한다. 장치 점검 실패 이유는 확인 창에 표시된다. 새 점검 이후 45초 안에 시작해야 한다.

| 용도 | Jetson 터미널 명령 |
|---|---|
| 대시보드 시작 또는 주소 확인 | `bash ~/mediflow-dashboard-20261128/serve.sh` |
| 입회 시 실물 사전점검에 필요한 sudo 인증 | `bash ~/mediflow-dashboard-20261128/serve.sh operator` |
| 대시보드 종료 및 원래 실행 방식 복귀 | `bash ~/mediflow-dashboard-20261128/serve.sh stop` |

입회 명령은 웹 서버만 시작한다. 실물 live는 화면 토글과 배치 확인이 모두 있어야 한다. 권한 만료 시 Jetson의 입회 터미널에서 다시 인증한다. 실행 중 정지는 화면의 STOP을 누른다. 종료를 확인한 뒤 서버를 끄면 기존 실행기를 그대로 사용할 수 있다. 브라우저를 닫으면 실행이 계속되므로 정지하려면 STOP을 사용한다.

## 조합별 터미널 실행

아래 명령은 웹서버 없이 Jetson에서 작동하며, 각 버튼과 같은 점검 및 실행 함수를 사용한다. 기본 모드는 저장 영상 dry-run이다. 입회하여 실물 시험을 요청한 경우에만 같은 명령 끝에 `--live`를 붙인다. 실물 CLI는 배치 확인을 다시 받는다.

| 약통 → 바구니 | 모델 SHA 앞 8자리 | 속도 | 명령 |
|---|---|---:|---|
| A → 빨강 | 4b79af2e | 0.4 | `python3 ~/mediflow-dashboard-20261128/control.py A red` |
| A → 초록 | 18788b0a | 0.4 | `python3 ~/mediflow-dashboard-20261128/control.py A green` |
| A → 파랑 | b84b15c7 | 0.4 | `python3 ~/mediflow-dashboard-20261128/control.py A blue` |
| B → 빨강 | aa486db9 | 0.4 | `python3 ~/mediflow-dashboard-20261128/control.py B red` |
| B → 초록 | 724c9222 | 0.4 | `python3 ~/mediflow-dashboard-20261128/control.py B green` |
| B → 파랑 | 4613ff7e | 0.4 | `python3 ~/mediflow-dashboard-20261128/control.py B blue` |
| C → 빨강 | 75bd9ce5 | 0.16 | `python3 ~/mediflow-dashboard-20261128/control.py C red` |
| C → 초록 | 07aa82f3 | 0.4 | `python3 ~/mediflow-dashboard-20261128/control.py C green` |
| C → 파랑 | c881e292 | 0.4 | `python3 ~/mediflow-dashboard-20261128/control.py C blue` |

## 입력과 결과 읽기

- 조합별 8개 모델은 `smolvla_8single_20261127`의 20,000스텝 가중치를 사용한다. 서버는 `STATUS.md`의 SHA-256과 실제 가중치를 대조한다. A→파랑은 운영 설정의 SHA와 대조한다. 기존 실행기의 `static_context`도 모델과 보정 해시를 다시 검증한다.
- 조합을 누른 뒤 확인 창에 표시되는 8개 개별 모델의 수치는 해당 조합의 평가 7회에서 측정한 닫힘 시각·5축 자세 평균 절대 오차다. 괄호는 예측 닫힘 검출 횟수다. B→빨강은 학습 20회이며 7회 중 6회에서 닫힘을 검출했다. A→파랑의 0.852초·1.02°는 학습에 포함된 파랑 7회의 재현 오차다. 출처는 기존 저장소의 `reports/model_compare/historical_smolvla/metrics_blue.json`이다.
- 버튼 기능 검증은 같은 B→파랑 실행의 저장 영상 3개를 8초간 재생한다. 입력은 `~/so101_vla/runs/20261127_165254/grasp_1/event.json`에 기록된 동기 JPEG다. 각 버튼은 선택한 실제 모델로 Jetson에서 추론하며, 원래 모의 제어기가 팔 상태를 생성한다. 이 검증으로 실물 파지·투입 성공률을 측정할 수는 없다.
- live 사전점검은 시리얼 ID, 장치 점유, 카메라 식별 및 Astra 서비스, PING 6/6, 기존 READ100, 토크 OFF, 홈 수렴, 시작 온도를 확인한다. 실행기의 시작 절차가 실제 카메라 첫 프레임을 확인한다. 화면은 실행기가 게시하는 이미지와 피드백만 읽는다. 카메라 화면을 누르면 해당 영상을 확대한다. 종료 뒤에는 마지막 화면임을 표시한다. 종료 상태와 HOLD·토크 결과는 조합 아래에 남고 상세 로그는 실행 폴더에 보존된다.
- 실물 실행 시 조합별 임시 설정에서 체크포인트 경로·SHA·task만 바꾼 뒤 기존 `run.sh` 및 legacy 진입점을 호출한다. 기존 lowpass·오른쪽 보정·모터 쓰기 제한·온도 보호가 적용된다. 실물 시간은 180초다. 녹화·진단·결과 파일은 기존 실행기 경로에 저장된다.
- STOP은 실행 중 해당 run의 기존 관제 HOLD 채널을 호출한다. 채널이 준비되기 전에는 정상 인터럽트를 사용한다. 종료 결과는 `summary.json`의 상태를 표기한다. `CURRENT_POSITION_GOAL_TRANSMITTED`는 위치 유지 목표의 송신 기록이며, 물리적인 유지 확인은 `HOLD_CONFIRMED`가 기록된 경우에만 표시한다. 토크 유지와 토크 OFF도 구분한다.
- 대시보드 실행 영수증은 `~/mediflow-dashboard-20261128/jobs/<작업 ID>/`에 저장한다. dry-run은 그 아래 `summary.json`, live는 `run_path`가 가리키는 원래 실행 폴더를 사용한다.


## 보관한 실행 의존성

`runtime/`에는 현장 실행기가 참조하는 lowpass 선택기와 읽기 전용 진단 스크립트가 있다. 기존 설치에서는 각 하위 폴더가 Jetson 홈의 같은 이름 폴더에 해당한다. 운영 실행기와 Python 환경, 모델 파일, 저장 영상은 기존 설치를 사용한다. 이 저장소의 소스를 게시하는 과정에서 현장 배포본을 변경하지 않았다.
