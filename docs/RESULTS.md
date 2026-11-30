# 약통 분류 결과

## 실물에서 확인한 범위

배포 SmolVLA로 약통 A를 파란 바구니에 넣은 영상은 14:40과 15:54 두 건이다. 15:30에는 실행 중 사람이 약통을 다시 놓았다. 세 영상은 투입 장면을 사후 선별했으므로 성공률 분모로 쓸 수 없다. 새 조합별 모델 8개의 실물 성공률은 미측정이다. [실행별 영상 시각·모델·실행기 대조](../reports/model_compare/EVIDENCE_AUDIT.md)

## 동일 분할의 5개 정책

약통 A 137회 중 학습 116회(53,709프레임), 평가 21회(9,842프레임). 색별 7회, 파랑 3,163프레임. RTX 3060, seed 101 한 번, 마지막 저장본, 저장된 관측에서 16행동마다 재추론했다. 닫힘 시각은 두 이벤트 간 절대 시간차의 회차 평균, 닫힘 자세는 **시연이 닫힌 프레임**에서 팔 다섯 축 절대오차의 평균이다. 전 구간 팔·그리퍼 MAE는 프레임 가중 평균이다. 방향은 예측 투입 궤적에 가장 가까운 학습 궤적의 색으로 판정한다. 모델마다 loss 정의가 달라 모델 고유 loss 수치를 서로 비교하지 않는다. [분할](../reports/model_compare/split.json) · [비교 조건·Jetson 지연](../reports/model_compare/COMPARE.md)

| 정책 (평가 범위) | 닫힘 시각 MAE (초) | 닫힘 자세 MAE (°) | 전 구간 팔 MAE (°) | 그리퍼 MAE (점) | 방향 일치 |
|---|---:|---:|---:|---:|---:|
| [SmolVLA · 파랑 7](../reports/model_compare/smolvla/metrics_blue.json) | 0.976 | 1.596 | 2.568 | 2.984 | 7/7 |
| [SmolVLA · 전체 21](../reports/model_compare/smolvla/metrics.json) | 0.902 | 1.266 | 2.456 | 3.084 | 21/21 |
| [ACT + 바구니 지시 · 파랑 7](../reports/model_compare/act_task/metrics_blue.json) | 0.643 | 2.494 | 2.803 | 2.749 | 7/7 |
| [ACT + 바구니 지시 · 전체 21](../reports/model_compare/act_task/metrics.json) | 0.830 | 2.170 | 2.661 | 3.315 | 21/21 |
| [기본 ACT · 파랑 7](../reports/model_compare/act/metrics_blue.json) | 0.271 | 1.533 | 2.800 | 2.898 | 7/7 |
| [기본 ACT · 전체 21](../reports/model_compare/act/metrics.json) | 0.543 | 1.519 | 2.658 | 3.396 | 21/21 |
| [Diffusion Policy · 파랑 7](../reports/model_compare/diffusion/metrics_blue.json) | 1.895 | 8.766 | 5.353 | 4.481 | 7/7 |
| [Diffusion Policy · 전체 21](../reports/model_compare/diffusion/metrics.json) | 1.860 | 5.267 | 5.194 | 4.809 | 20/21 |
| [X-VLA · 파랑 7](../reports/model_compare/xvla/metrics_blue.json) | 0.990 | 2.001 | 2.650 | 2.881 | 7/7 |
| [X-VLA · 전체 21](../reports/model_compare/xvla/metrics.json) | 0.606 | 1.465 | 2.570 | 3.114 | 21/21 |

기본 ACT는 파랑에서 닫힘 시각 오차가 가장 작았다. 기본 ACT는 언어를 받지 않는다. 지시 ACT는 색 one-hot을 받지만 같은 빨강·초록 장면 14개에 파랑을 강제한 시험에서 파랑 방향은 0/14였다. 배포본의 파랑 7회 결과(닫힘 0.852초, 자세 1.020°)는 학습 회차 재현이다. [방향 시험](../reports/model_compare/act_preflight/README.md) · [배포본 재현](../reports/model_compare/historical_smolvla/metrics_blue.json)

## 공동 모델과 조합별 모델

공동 모델은 배포 가중치에서 370회·159,643프레임을 추가 학습했다. 평가 63회 중 A 21회는 시작 가중치가 이미 보았다. 새 B·C 42회에서 팔 5축 MAE는 2.88°, 그리퍼는 3.32점이다. 조합별 8개는 공개 SmolVLA base에서 각각 독립 학습했다. 아래 자세 오차는 **예측 닫힘 시점의 자세와 시연 닫힘 시점의 자세**를 비교한다. 위 5개 모델 표와 측정 시점이 다르다. 시간·자세 평균의 분모는 닫힘을 매칭한 회차 수다. [공동 검증 수치](../experiments/nine_combo_20261126/status.json) · [조합별 평가 코드](../experiments/smolvla_8single_20261127/validate8.py)

| 조합 | 학습 / 평가 회차 | 학습 / 평가 프레임 | 닫힘 검출 | 시각 MAE (초) | 자세 MAE (°) |
|---|---:|---:|---:|---:|---:|
| [A_green](../experiments/smolvla_8single_20261127/A_green/metrics/closing_020000.json) | 38 / 7 | 18,113 / 3,254 | 7/7 | 0.233 | 1.42 |
| [A_red](../experiments/smolvla_8single_20261127/A_red/metrics/closing_020000.json) | 41 / 7 | 19,327 / 3,425 | 7/7 | 0.162 | 1.32 |
| [B_blue](../experiments/smolvla_8single_20261127/B_blue/metrics/closing_020000.json) | 40 / 7 | 17,929 / 2,809 | 7/7 | 1.295 | 5.73 |
| [B_green](../experiments/smolvla_8single_20261127/B_green/metrics/closing_020000.json) | 52 / 7 | 22,552 / 2,967 | 7/7 | 0.338 | 1.49 |
| [B_red](../experiments/smolvla_8single_20261127/B_red/metrics/closing_020000.json) | 20 / 7 | 8,450 / 3,009 | 6/7 | 1.589 | 7.59 |
| [C_blue](../experiments/smolvla_8single_20261127/C_blue/metrics/closing_020000.json) | 41 / 7 | 19,300 / 3,300 | 7/7 | 1.114 | 7.77 |
| [C_green](../experiments/smolvla_8single_20261127/C_green/metrics/closing_020000.json) | 37 / 7 | 13,683 / 2,658 | 7/7 | 0.781 | 4.42 |
| [C_red](../experiments/smolvla_8single_20261127/C_red/metrics/closing_020000.json) | 41 / 7 | 14,946 / 2,520 | 7/7 | 0.767 | 2.31 |

B→빨강은 파일럿과 첫 본 녹화 세션에서 27회만 선택한 조합별 실험이다. 평가 7회를 빼면 학습은 20회다. B→빨강의 1.589초와 7.59°는 매칭된 6회 평균이다. [녹화 선정](../reports/recording_selections/medicine_B_red.json) · [조합별 실제 분할](../experiments/smolvla_8single_20261127/B_red/dataset/split.json)

## 체크포인트 색인

저장 위치는 현장 설치 또는 학습 작업 디렉터리 기준이다. 각 경로 안의 파일명은 `model.safetensors`다. SHA-256은 보존된 평가·학습 영수증의 값이다. 이번 정리에서는 모델 파일을 다시 열거나 전송하지 않았다.

| 모델 | 학습 조건 | 저장 위치 | SHA-256 |
|---|---|---|---|
| 배포 A | 빨강·초록 93회 이후 세 색 137회, 추가 20,000스텝 | `~/smolvla_model/pretrained_model` | `b84b15c70ee711ce3ec5780e8498073852f28c43ccc6a726e9196761d05a7654` |
| 9조합 공동 | 배포 A에서 배치 4, 20,000스텝 | `camera_dry/pretrained_model (배포 사본)` | `6d7162b9151ef90e84c4edd9f18acd0ff1bed9ebde79e3f1e5f8f4d8959ffe00` |
| SmolVLA | 배치 4, 20,000/20,000스텝, 목표 도달 | `runs/smolvla/checkpoints/020000/pretrained_model` | `765908e3ccb3c087c1eb9841248489f2cee320f849ba2272d7d2eb205ad8bcff` |
| ACT + 바구니 지시 | 배치 8, 40,163/100,000스텝, 8시간 한도 | `runs/act_task/checkpoints/040163/pretrained_model` | `e73bd6c25b9d6b5ccd4a5ce5472637f6a35deb4252ec483dc0b7fe1344ef253d` |
| 기본 ACT | 배치 8, 40,244/100,000스텝, 8시간 한도 | `runs/act/checkpoints/040244/pretrained_model` | `9d15fc76c78db184036b88485e7db4091d8f9e7b82563dac6cbc93a65851b304` |
| Diffusion Policy | 배치 8, 12,194/100,000스텝, 8시간 한도 | `runs/diffusion/checkpoints/012194/pretrained_model` | `62dd3063730183ef3d31b19a11745ea94c40d6e0056e6eeee08c7dbe60159462` |
| X-VLA | 배치 1, 20,000/20,000스텝, 목표 도달 | `runs/xvla/checkpoints/020000/pretrained_model` | `04a7aac7749f40bdbd0c1ebd419d34d10e824b414c35ff71bb09583990a64c6d` |
| A_green | 공개 base, 배치 4, seed 101, 20,000스텝 | `A_green/training/checkpoints/020000/pretrained_model` | `18788b0a2335e0b82d504f696d83fe64053626f1bf50c915bcd07511ed5b6d37` |
| A_red | 공개 base, 배치 4, seed 101, 20,000스텝 | `A_red/training/checkpoints/020000/pretrained_model` | `4b79af2e9c5aedf8f18cf9cce5f9a2820156310edda951783481a8e5140822fe` |
| B_blue | 공개 base, 배치 4, seed 101, 20,000스텝 | `B_blue/training/checkpoints/020000/pretrained_model` | `4613ff7e8f9a067840e7d4c14a315a741f2bf13de08f2ee1cf04bb2a30cb9c82` |
| B_green | 공개 base, 배치 4, seed 101, 20,000스텝 | `B_green/training/checkpoints/020000/pretrained_model` | `724c9222c4cf76ff77d837471719f302eac0fc7e0e089c0a0232a3af4b72c455` |
| B_red | 공개 base, 배치 4, seed 101, 20,000스텝 | `B_red/training/checkpoints/020000/pretrained_model` | `aa486db996c94bd72b1809e708233659f2573c9bc53c91fb3f07e971a2773774` |
| C_blue | 공개 base, 배치 4, seed 101, 20,000스텝 | `C_blue/training/checkpoints/020000/pretrained_model` | `c881e292792a36a4a996857e5daa52d75ec0908ee5e3c6aff01ed160283ff744` |
| C_green | 공개 base, 배치 4, seed 101, 20,000스텝 | `C_green/training/checkpoints/020000/pretrained_model` | `07aa82f36da36f84a7fa5668de66b71b6f1d3d21afda754c6f566be0b5c7b13c` |
| C_red | 공개 base, 배치 4, seed 101, 20,000스텝 | `C_red/training/checkpoints/020000/pretrained_model` | `75bd9ce504ae298d6923ffd0b11858553fffffca0f849d2b8bfddbd88e4495ed` |
