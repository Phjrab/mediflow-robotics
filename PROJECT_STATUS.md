# MediFlow / SO-ARM101 최신 상태

2026-11-30 · 배포 SmolVLA의 A→파랑 실물 투입 두 건을 채택했다. 5개 정책 및 조합별 8개 모델의 닫힘 지표를 회차별 JSON에서 재집계했고, 지시 ACT의 파랑 닫힘 시각을 0.643초로 바로잡았다. 두 163ms 지연의 발생 구간, lowpass 재생 효과, 비동기 기록 dry-run의 기준 초과를 따로 기록했다. 이번 작업은 보존 자료 검토이며 장치 쓰기 0회다. [이력과 정정](docs/HISTORY.md) · [평가·모델 색인](docs/RESULTS.md)

[9~16주차 두 사람 발표 자료](docs/weekly/current/WEEKS_09_16.md) · 2026-11-28 기준.

## 최신 상태 — 2026-11-19

SmolVLA 실행 코드와 작업 이력을 공개했습니다. 배포, 홈 판정, 통신 처리, 집기 영상, raw 모드 검증의 상세 결과는 [현재 상태](docs/smolvla/CURRENT_STATUS.md)와 [누적 작업 일지](docs/smolvla/WORK_LOG.md)에서 확인할 수 있습니다.

[실행 코드](https://github.com/Phjrab/mediflow-robotics/tree/vla/live-202611/so101_vla/live) · [11월 18일 작업 정리](https://github.com/Phjrab/mediflow-robotics/blob/vla/live-202611/so101_vla/reports/20261118/RAW_BOUNDARY_RECOVERY/TODAY_SUMMARY.md) · [검증 보고서](https://github.com/Phjrab/mediflow-robotics/blob/vla/live-202611/so101_vla/reports/20261118/RAW_BOUNDARY_RECOVERY/RESULT.md) · [복구 태그](https://github.com/Phjrab/mediflow-robotics/tree/pre-raw-20261118)

## 보존 기록 — 2026-11-04 KST

현재 목표는 약통 A의 SmolVLA 3색 첫 live 시험 준비입니다. 최종137회 학습 완료 기록과 Windows 모델 해시를 확인했고, 운영자가 Jetson v4 dry-run 1회(chunks=1, 모터 목표 전송0회)를 통과했습니다. 실제 home 통계 계산·토크 활성화·5초 live·바구니 투입 성공은 아직 NOT_RUN/미측정입니다.

자세한 [현재 상태](docs/smolvla/CURRENT_STATUS.md), [문제와 해결](docs/smolvla/TROUBLESHOOTING_20261104.md), [학습 요약](docs/smolvla/TRAINING_SUMMARY_20261104.md), [누적 작업 일지](docs/smolvla/WORK_LOG.md)를 우선 읽으세요. 이후에도 사용자 요청에 따라 이 기록을 갱신합니다.

## 보존 기록 — 2026-10-07

기준일: 2026-10-07 KST. 이 파일은 긴 현장 인수 기록 대신 공개하는 상태 요약이다.

## 완료·확인

- 이미지1,226장/레코드1,226개 원본 무결성 확인, 검수·분할·추가 영상 수집 도구 구현.
- VLM 최종 오프라인111장 평가: 자세84.7%, 파지 부위81.1%, 동시 일치68.5%. 자동 로봇 실행 허가는0장.
- A/B/C ACT 각10K 학습. A-v2는60회/32,597프레임으로100K 학습 완료.
- 원본을 유지한 A-v3 trim05는60회/27,564프레임 검증 및100K 체크포인트 확인·Jetson 등록.
- 천장 수직·사선·엔드이펙터 세 카메라 구성과 장치 점유·정지 프레임·색상 포맷 문제 진단.
- A 접근 및 파지 관찰. 바구니 투입은 안정적으로 달성하지 못함.
- 몸통 추종이 늦을 때 다음 행동 소비를 대기하는 모델별 순서 보정 적용.
- 중단 시 토크 해제 코드와 팔 낙하 보고의 일치 확인, 해당 실패 경로의 토크 유지 종료 수정 적용.
- 텔레옵의 영구 시작 오프셋을 제거하고 시작 정렬 후 리더 절대 관절 자세 추종으로 복구.
- 최신 추론/추적13개, 텔레옵11개 로봇 없는 테스트 통과. 실제 유지·정렬 검증은 미완료.

## 미완료·불확실

안정적인 전체 A 픽앤플레이스 및 반복 성공률, 떨림·잔류 관절 오차의 근본 원인, 새 종료/정렬의 실제 검증은 남아 있다.48회 대조 데이터셋24,588프레임 검증과 순차 학습 설정은 확인했지만 이 요약에서 최신 학습 완료를 확인하지 않았다. OpenClaw 초안은 읽기 전용/dry-run이며 TCP·좌표변환·작업영역·IK 검증과 실제 자동 실행 연동은 미완료다.

책상 접촉 후 파손이 없어 보인다는 사용자 보고는 무손상 인증이 아니다. 추가 현장 점검이 필요하다. 실제 텔레옵 일반 종료에서는 토크가 꺼져 팔이 처질 수 있으며, 실패 경로의 토크 유지 종료도 전원 상실·기계식 브레이크·장시간 발열을 해결한 것은 아니다.

## 기록 안내

- [1~9주차 목차](docs/weekly/current/README.md): 현재10-05~10-11을9주차로 사용.
- [9주차 상세](docs/weekly/current/week09/README.md):10월7일까지의 확인 결과.
- [공개 사본 정책](docs/PUBLIC_REPOSITORY_POLICY.md): 제외 자료와 장치/경로 예시값 설명.
- [텔레옵 원복](outputs/offline_act_a_v3_trim05_trial_20261007/TELEOP_ABSOLUTE_RESTORE_20261007.md).
- [추적/종료 수정](outputs/offline_act_a_v3_trim05_trial_20261007/TRACKING_SYNC_CHANGE_20261007.md).

저장소만 받아 실제 로봇을 자동 실행하지 않는다. 학습 loss·프로세스 종료·단위 테스트를 실제 투입 성공과 혼동하지 않는다. 과거 보고서의 ‘현재’는 각 보고서 날짜의 상태이며 최신 결과는 이 요약과 최신 주차 문서를 확인한다.
