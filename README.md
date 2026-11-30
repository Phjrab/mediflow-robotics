# MediFlow · 로봇팔 약통 분류

SO-ARM101 팔로워가 손목·천장 수직·천장 사선 카메라 영상과 관절 상태를 읽고, 약통을 집어 지시한 색의 바구니로 옮기는 프로젝트다. 리더 팔로 시연을 녹화하고 Jetson에서 정책을 실행한다. 약통은 A·B·C, 바구니는 빨강·초록·파랑이다. 세 카메라는 640×480 RGB, 시연 데이터의 기준 주기는 30 fps다. 팔은 5개 관절과 그리퍼 1축으로 구성된다.

**실물 결과** · 기존 배포 SmolVLA가 약통 A를 파란 바구니에 투입한 영상 두 건을 확인했다. 세 번째 영상은 사람이 실행 중 약통을 다시 놓아 제외했다. **오프라인 결과** · 약통 A 평가 21회로 다섯 정책을 비교했고, 후속 조합별 SmolVLA 8개는 각각 20,000스텝까지 학습했다. 새 모델 8개의 실물 성공률은 미측정이다. [실행별 영상 판독](reports/model_compare/EVIDENCE_AUDIT.md) · [평가표와 체크포인트](docs/RESULTS.md)

## 진행 과정

[날짜별 문제·원인·조치와 정정 목록](docs/HISTORY.md) · [실험·실행 근거](docs/RESULTS.md) · [9~16주차 공동 작업](docs/weekly/current/WEEKS_09_16.md) · [현재 상태](docs/smolvla/CURRENT_STATUS.md) · [누적 일지](docs/smolvla/WORK_LOG.md)

## 실행 방법

| 용도 | 현장 Jetson에서 실행 | 확인할 결과 |
|---|---|---|
| 9조합 대시보드 | `bash ~/mediflow-dashboard-20261128/serve.sh` | 노트북에서 출력된 주소에 접속해 약통·색을 고른다. 기본값은 저장 영상 dry-run이다. |
| B→파랑 모의 실행 | `python3 ~/mediflow-dashboard-20261128/control.py B blue` | 체크포인트 SHA 확인 후 모의 팔의 종료 영수증을 읽는다. |
| 텔레옵 영상 녹화 | 녹화 웹 설치 폴더에서 `bash serve.sh` | LeLab에서 텔레옵을 시작한 뒤 녹화 페이지에서 녹화·중지한다. 세 시점별 MP4가 저장된다. |

설치된 Python 환경, 현장 모델과 카메라 설정, 운영자별 로컬 접속 설정이 필요하다. 대시보드는 A→파랑에 배포본을, 나머지에는 각 조합 모델을 연결한다. C→빨강은 0.16배속, 나머지는 0.4배속이다. [대시보드 설치·명령](apps/nine_dashboard/README.md) · [영상 녹화](apps/teleop_video/README.md) · [실행기](so101_vla/live/)

## 안전 규칙

실물 구동은 사용자 입회와 배치 확인 후에 진행한다. 허용 쓰기는 `Torque_Enable`, `Goal_Position`, 그리퍼 토크 한계로 제한한다. 보정·P/I/D·가속도·EEPROM 잠금 쓰기를 차단한다. 시작 전 6축 통신·토크 OFF·홈·온도·카메라를 확인한다. 쓰기 제한 20ms, 정상 응답 공백 200ms HOLD, 온도 50°C 경고·2초 중앙값 55°C HOLD를 유지한다. 팔꿈치 명령 상한은 3084틱, 그리퍼 열림 상한은 48.5점이다. 정지 후에는 유지 확인과 토크 OFF 읽기 결과를 구별한다. [홈 범위](so101_vla/reports/20261118/HOME_TRAINING_BOUNDS/RESULT.md) · [쓰기 차단 시험](lerobot_training/lelab_guard/README.md)

## 개발 도구

AI 코딩 에이전트 Codex를 코드 작성과 수정, 모의 시험 구성, 로그 분석 및 문서 정리에 활용했다. 사용자가 현장에 입회해 로봇을 실행하고 약통의 파지·투입과 사람 개입 여부를 판단했다. 보고서는 코드 검사, 모의 실행, 현장 관찰 및 영상 재판독의 근거를 따로 표시한다.

## 과거 ACT/VLM 상태 — 2026-10-07

- 카메라 3대: 천장 수직, 천장 사선, 엔드이펙터 시점 구성
- VLM: 자세·파지 부위 판단용 이중 어댑터까지 오프라인 평가 완료
- ACT: A/B/C별 60회 시연으로 10,000 STEP 정책 학습 완료
- ACT-A v2: 60 에피소드, 32,597프레임으로 100,000 STEP 학습 완료
- ACT-A v3 trim05: 60회/27,564프레임 대기 구간 축소 데이터 검증, 100K 모델 확인·등록
- W&B: 모델별 학습 loss와 처리 속도 기록
- 실로봇 평가: ACT-C가 떨림과 접근 실패를 보여 원인 진단 및 안전 제한을 적용함
- 안전 원칙: 학습 loss가 낮더라도 실제 성공으로 간주하지 않으며, 감독 없는 로봇 동작은 허용하지 않음
- 2026-10-07 현재: 접근·파지는 관찰했지만 안정적인 바구니 투입은 미달성. 종료 토크 및 텔레옵 절대 자세 추종 수정은 배포했으며 실제 검증은 남아 있음

## 주차별 진행 기록

| 주차 | 기간 | 핵심 내용 |
|---|---|---|
| [1주차](docs/weekly/current/week01.md) | 2026-08-10 ~ 08-16 | 목표·시스템 역할（초기 설계 재구성） |
| [2주차](docs/weekly/current/week02.md) | 2026-08-17 ~ 08-23 | 라벨·출력 스키마（초기 설계 재구성） |
| [3주차](docs/weekly/current/week03.md) | 2026-08-24 ~ 08-30 | 촬영 조건·수집 규칙（초기 설계 재구성） |
| [4주차](docs/weekly/current/week04.md) | 2026-08-31 ~ 09-06 | QA·평가 기준（초기 설계 재구성） |
| [5주차](docs/weekly/current/week05.md) | 2026-09-07 ~ 09-13 | 모듈·개발 순서（초기 설계 재구성） |
| [6주차](docs/weekly/current/week06.md) | 2026-09-14 ~ 09-20 | 촬영 웹 도구·카메라 설정 구현 |
| [7주차](docs/weekly/current/week07.md) | 2026-09-21 ~ 09-27 | 데이터 검수·VLM 학습·3카메라 기반 |
| [8주차](docs/weekly/current/week08.md) | 2026-09-28 ~ 10-04 | ACT A/B/C·Jetson 배포·A-v2 100K |
| [9주차](docs/weekly/current/week09/README.md) | 2026-10-05 ~ 10-11 | ArUco·A-v3·실패 진단·종료/텔레옵 수정 |

최신 주차 기준은 [주차별 목차](docs/weekly/current/README.md)입니다. 이번 주를9주차로 맞추되 실험 날짜는 보존했습니다. 1~5주차는 실제 수행일이 확인되지 않은 기획 재구성입니다. 기존10월3일 기준 문서는 이전 정리본으로 보존합니다. 최신9주차는 다음 다섯 부분으로 분류했습니다.

1. [ArUco·OpenClaw·작업공간](docs/weekly/current/week09/01_vision_and_coordinates.md)
2. [대기 구간 축소·A-v3 학습](docs/weekly/current/week09/02_dataset_and_training.md)
3. [실로봇 시험·실패 분석](docs/weekly/current/week09/03_physical_trials.md)
4. [종료 토크·텔레옵 자세 추종](docs/weekly/current/week09/04_control_and_teleop.md)
5. [현재 상태와 다음 계획](docs/weekly/current/week09/05_status_and_next_steps.md)

## 주요 정량 결과

| 항목 | 결과 |
|---|---:|
| 초기 원본 데이터 무결성 검증 | 1,226장 / 1,226 레코드 정상 |
| 최종 VLM 이중 어댑터 테스트 | 자세 84.7%, 파지 부위 81.1%, 동시 일치 68.5% |
| ACT A/B/C 10K 최종 loss | A 0.211 / B 0.232 / C 0.209 |
| ACT-A v2 데이터 | 60 에피소드 / 32,597 프레임 / 3카메라 |
| ACT-A v2 100K 최종 loss | 0.0514 |
| ACT-A v2 학습 시간 | 12시간 00분 47초 |

## 저장소 구성

현재 GitHub 저장소와 로컬/LAN 사이트 주소는 [접속 주소 안내](docs/SITES_AND_REPOSITORIES.md)를 확인하세요. 외부에서 누구나 접속하는 공개 웹사이트는 배포하지 않았습니다.

- `so101_vlm_capture/`: 데이터 촬영·저장·검증 웹 도구
- `vlm_training/`: VLM 데이터 준비, QLoRA 학습, 평가, 안전 추론
- `lerobot_training/`: ACT 학습·평가·Jetson 배포 보조 도구
- `dataset_v2/`, `dataset_v3/`: 데이터 메타데이터, 분할, 평가 결과
- `outputs/`: 실험 보고서, 그래프, 카메라 및 오프라인 진단 결과
- `docs/weekly/`: 자율설계 주차별 진행 기록

## 대용량 파일 정책

공개 코드와 기록의 범위·예시 경로는 [공개 보관 정책](docs/PUBLIC_REPOSITORY_POLICY.md)을, 완료/미완료 상태는 [최신 상태 요약](PROJECT_STATUS.md)을 확인하세요. 이 저장소는 원본 영상·모델을 포함한 전체 현장 백업이 아닙니다.

Git 이력에는 재현 가능한 코드·설정·평가 결과·그래프를 보관합니다. 이번 정리에는 원본 촬영 자료와 모델을 포함하지 않습니다. 가상환경, 인증정보, 전체 중간 체크포인트와 optimizer 상태는 공개하지 않습니다. 실제 업로드 여부와 파일 목록은 [자료 업로드 안내](docs/RELEASE_ASSETS.md)를 확인하세요. 현장 원본은 유지합니다.

## W&B 학습 기록

- [ACT-A v2 100K](https://wandb.ai/gyeyeongjo-chosun-university/mediflow-so101-act/runs/5c90n0rr)
- [ACT-A 10K](https://wandb.ai/gyeyeongjo-chosun-university/mediflow-so101-act/runs/jcdrgxq2)
- [ACT-B 10K](https://wandb.ai/gyeyeongjo-chosun-university/mediflow-so101-act/runs/pxg9ixpi)
- [ACT-C 10K](https://wandb.ai/gyeyeongjo-chosun-university/mediflow-so101-act/runs/j4qkma86)

## 주의

이 저장소의 모델은 연구·교육용입니다. 실로봇 실행은 작업 공간 확인, 시작 자세 검증, 카메라 실시간성 확인, 물리적 전원 차단 준비와 사람의 명시적 승인 후에만 수행해야 합니다.
