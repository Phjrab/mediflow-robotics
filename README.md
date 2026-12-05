# MediFlow SO-ARM101 자율 약통 분류 프로젝트

세 대의 카메라와 SO-ARM101 로봇팔로 약통 A/B/C를 인식해 지정된 바구니로 옮기는 자율설계 프로젝트입니다. 이미지 상태 판정에는 Qwen3-VL 계열 VLM을, 시연 동작 학습에는 LeRobot ACT 정책을 사용했습니다.

## `main`에 기록된 SmolVLA 상태 · 2026-11-04

약통 A의 빨강·초록·파랑 바구니 시연 **137회, 63,551프레임**으로 SmolVLA를 **20,000스텝** 학습한 기록과 Windows 모델 해시가 있습니다. [학습 결과와 데이터 구성](docs/smolvla/TRAINING_SUMMARY_20261104.md)

운영자가 Jetson에서 실행한 v4 dry-run은 행동을 한 번 계산했고 모터 목표 전송은 0회였습니다. 이날 기록은 첫 실물 시험을 준비하는 단계까지이며, 바구니 투입 성공률은 미측정입니다. 11월의 실행 도구는 현장 사본으로 관리됐습니다. [상태 요약](PROJECT_STATUS.md) · [당시 진행 상황](docs/smolvla/CURRENT_STATUS.md)

- [문제·원인·해결 기록](docs/smolvla/TROUBLESHOOTING_20261104.md)
- [누적 작업 일지](docs/smolvla/WORK_LOG.md) · [기록 갱신 규칙](docs/smolvla/UPDATE_POLICY.md)

## 저장된 VLM 예측 재평가

Python 3.11 이상과 `venv`가 필요합니다. 저장소 루트의 Bash 셸에서 다음 명령을 실행합니다. 최초 설치에는 패키지를 내려받을 수 있는 환경이 필요합니다.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install './vlm_training[test]'
python -m pytest -q vlm_training/tests
mediflow-evaluate --task action \
  --manifest dataset_v3/test.jsonl \
  --predictions dataset_v3/predictions-dual-v1-test.jsonl \
  --output evaluation-local.json
cmp evaluation-local.json dataset_v3/evaluation-dual-v1-test.json
```

macOS arm64와 Python 3.13.2에서 테스트 34개가 통과했습니다. 평가기는 저장된 예측 111건을 채점하며 GPU·모델 가중치·카메라 없이 실행됩니다. 위 `cmp`는 두 JSON이 일치하면 출력 없이 종료합니다. [평가 기준 파일](dataset_v3/evaluation-dual-v1-test.json) · [지원 버전과 명령 목록](vlm_training/pyproject.toml)

현장 촬영의 검증 환경은 Jetson, 카메라 3대와 카메라 접근 권한이 있는 Linux 계정입니다. 이번 재검증에서는 현장 장비를 구동하지 않았습니다. [촬영 도구와 장치 점검 절차](so101_vlm_capture/README.md)

## 과거 ACT/VLM 상태 · 2026-10-07

- 천장 수직·천장 사선·엔드이펙터 시점으로 촬영하고, VLM 이중 어댑터의 자세·파지 부위 예측을 오프라인에서 평가했습니다.
- ACT는 약통별 시연 60회로 A/B/C 정책을 학습했습니다. A-v3 trim05는 60회 시연의 대기 구간을 줄여 27,564프레임을 사용했고, 100,000스텝 체크포인트를 확인했습니다. [A/B/C 학습 기록](docs/weekly/current/week08.md) · [A-v3 데이터 검증](outputs/offline_act_a_v3_trim05_20261006/STATUS.md) · [체크포인트 확인 기록](docs/weekly/current/week09/02_dataset_and_training.md)
- ACT-C에서는 떨림과 접근 실패가 관찰됐습니다. 10월 7일 기록에서 접근·파지는 관찰됐고 안정적인 바구니 투입은 미달성이었습니다. 종료 토크 및 텔레옵 자세 추종 수정은 당시 실물 검증 전이었습니다. [실물 시험 기록](docs/weekly/current/week09/03_physical_trials.md) · [제어 변경 기록](docs/weekly/current/week09/04_control_and_teleop.md)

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

표는 [10월 주차별 목차](docs/weekly/current/README.md)의 1~9주차 기록입니다. 1~5주차는 실제 수행일을 확정할 수 없어 당시 기획을 재구성했습니다. 9주차 상세 기록은 다음과 같습니다.

1. [ArUco·OpenClaw·작업공간](docs/weekly/current/week09/01_vision_and_coordinates.md)
2. [대기 구간 축소·A-v3 학습](docs/weekly/current/week09/02_dataset_and_training.md)
3. [실로봇 시험·실패 분석](docs/weekly/current/week09/03_physical_trials.md)
4. [종료 토크·텔레옵 자세 추종](docs/weekly/current/week09/04_control_and_teleop.md)
5. [현재 상태와 다음 계획](docs/weekly/current/week09/05_status_and_next_steps.md)

## 주요 정량 결과

| 항목 | 기록된 결과 | 근거 |
|---|---|---|
| 초기 원본 무결성 | 이미지 1,226장과 레코드 1,226개 일치 | [7주차 검증 기록](docs/weekly/current/week07.md) |
| VLM 이중 어댑터 오프라인 테스트 | 111건 중 자세 94건(84.7%), 파지 부위 90건(81.1%), 두 필드 동시 일치 76건(68.5%) | [테스트 결과 JSON](dataset_v3/evaluation-dual-v1-test.json) |
| ACT A/B/C 10,000스텝 최종 loss | A 0.211, B 0.232, C 0.209 | [학습 지표 CSV](outputs/training_reports/act_abc_20260929/act_abc_training_metrics.csv) |
| ACT-A v2 학습 | 60회, 32,597프레임, 카메라 3대. 100,000스텝 최종 loss 0.0514, 학습 시간 12시간 00분 47초 | [학습 결과 보고서](outputs/training_reports/act_a_v2_100k_20261003/REPORT.md) · [학습 곡선 CSV](outputs/training_reports/act_a_v2_100k_20261003/act_a_v2_100k_training_metrics.csv) |

## 저장소 구성

- [so101_vlm_capture/](so101_vlm_capture/) — Jetson 촬영·라벨 저장 웹 도구
- [vlm_training/](vlm_training/) — VLM 데이터 준비, QLoRA 학습과 평가
- [lerobot_training/](lerobot_training/) — ACT 학습·평가 및 Jetson 배포 보조 도구
- [openclaw_aruco/](openclaw_aruco/) — ArUco 표식과 작업공간 좌표 분석
- [dataset_v2/](dataset_v2/) · [dataset_v3/](dataset_v3/) — 메타데이터, 데이터 분할, 예측 및 평가 결과
- [outputs/](outputs/) — 실험 보고서와 오프라인 진단 결과
- [docs/weekly/](docs/weekly/) — 주차별 진행 기록

## 공개 자료

Git에는 코드·설정·데이터 목록·평가 결과·그림을 보관합니다. 원본 촬영 자료와 ACT/VLM 모델은 2026-10-07 공개 GitHub Release에서 별도로 제공합니다. 자료·모델 묶음 15개와 목록 파일 1개가 있으며, 묶음별 크기와 SHA-256은 저장소에서도 확인할 수 있습니다. [자료 다운로드 안내](docs/RELEASE_ASSETS.md) · [파일 목록과 SHA-256](outputs/GITHUB_RELEASE_ASSETS_20261007.json) · [공개 보관 정책](docs/PUBLIC_REPOSITORY_POLICY.md)

## 브랜치 정책

기본 브랜치는 `main`입니다. 변경은 작업 브랜치에서 별도 PR로 검토한 뒤 병합합니다. 열린 PR이 있는 브랜치는 해당 PR에서 관리합니다.

## 주의

이 저장소의 모델은 연구·교육용입니다. 실로봇 실행은 작업 공간 확인, 시작 자세 검증, 카메라 실시간성 확인, 물리적 전원 차단 준비와 사람의 명시적 승인 후에만 수행해야 합니다.
