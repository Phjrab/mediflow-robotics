# SmolVLA 학습 실험

| 실험 | 시작 가중치 | 학습 단위 | 결과 |
|---|---|---|---|
| [9조합 공동 학습](nine_combo_20261126/STATUS.md) | A 3색 운영 모델 `b84b15c7` | 370회로 한 모델을 총 20,000스텝 추가 학습 | [회차 분할](nine_combo_20261126/effective_split.json) · [검증 CSV](nine_combo_20261126/validation_metrics.csv) |
| [8조합 개별 학습](smolvla_8single_20261127/STATUS.md) | 각 실험의 학습 코드가 지정한 `lerobot/smolvla_base` | 조합별 한 모델, 각각 20,000스텝 | [A→빨강 학습 곡선](smolvla_8single_20261127/A_red/loss.png) · [B→빨강 닫힘 평가](smolvla_8single_20261127/B_red/metrics/closing_020000.json) |

개별 실험의 각 조합 폴더에는 회차 분할, 학습·검증 CSV, 5,000스텝마다 계산한 닫힘 오차, 최종 SHA가 있다. A→파랑 버튼은 기존 배포 모델을 계속 사용한다. [9조합 실행 표](../apps/nine_dashboard/README.md)

학습 스크립트는 RTX 3060 호스트의 기존 LeRobot 환경을 사용한다. 호스트 실험 루트에 `code/lerobot_training/model_compare`, 기존 학습 설정, 로컬 모델 캐시, 녹화 데이터가 필요하다. `nine_combo_20261126`과 개별 학습 폴더는 해당 루트의 형제 폴더다. 체크포인트·원본 녹화 파일은 현장 보관 대상이다.
