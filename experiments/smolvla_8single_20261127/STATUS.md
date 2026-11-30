# SmolVLA 조합별 독립 학습

2026-11-28T14:42+09:00

목표는 조합별 20,000스텝입니다. 5,000스텝마다 해당 조합의 평가 7회를 사용합니다.

| 조합 | 학습·평가 회차 | 학습·평가 프레임 | 진행 스텝 | 검증 스텝 | 닫힘 시각 MAE(초) | 예측 닫힘 검출 | 닫힘 자세 5축 MAE(도) |
|---|---:|---:|---:|---:|---:|---:|---:|
| A_red | 41 / 7 | 19,327 / 3,425 | 20,000 | 20000 | 0.162 | 7/7 | 1.32 |
| A_green | 38 / 7 | 18,113 / 3,254 | 20,000 | 20000 | 0.233 | 7/7 | 1.42 |
| B_red | 20 / 7 | 8,450 / 3,009 | 20,000 | 20000 | 1.589 | 6/7 | 7.59 |
| B_green | 52 / 7 | 22,552 / 2,967 | 20,000 | 20000 | 0.338 | 7/7 | 1.49 |
| B_blue | 40 / 7 | 17,929 / 2,809 | 20,000 | 20000 | 1.295 | 7/7 | 5.73 |
| C_red | 41 / 7 | 14,946 / 2,520 | 20,000 | 20000 | 0.767 | 7/7 | 2.31 |
| C_green | 37 / 7 | 13,683 / 2,658 | 20,000 | 20000 | 0.781 | 7/7 | 4.42 |
| C_blue | 41 / 7 | 19,300 / 3,300 | 20,000 | 20000 | 1.114 | 7/7 | 7.77 |

## 체크포인트

- A_red · `A_red/training/checkpoints/020000/pretrained_model/model.safetensors` · SHA-256 `4b79af2e9c5aedf8f18cf9cce5f9a2820156310edda951783481a8e5140822fe`
- A_green · `A_green/training/checkpoints/020000/pretrained_model/model.safetensors` · SHA-256 `18788b0a2335e0b82d504f696d83fe64053626f1bf50c915bcd07511ed5b6d37`
- B_red · `B_red/training/checkpoints/020000/pretrained_model/model.safetensors` · SHA-256 `aa486db996c94bd72b1809e708233659f2573c9bc53c91fb3f07e971a2773774`
- B_green · `B_green/training/checkpoints/020000/pretrained_model/model.safetensors` · SHA-256 `724c9222c4cf76ff77d837471719f302eac0fc7e0e089c0a0232a3af4b72c455`
- B_blue · `B_blue/training/checkpoints/020000/pretrained_model/model.safetensors` · SHA-256 `4613ff7e8f9a067840e7d4c14a315a741f2bf13de08f2ee1cf04bb2a30cb9c82`
- C_red · `C_red/training/checkpoints/020000/pretrained_model/model.safetensors` · SHA-256 `75bd9ce504ae298d6923ffd0b11858553fffffca0f849d2b8bfddbd88e4495ed`
- C_green · `C_green/training/checkpoints/020000/pretrained_model/model.safetensors` · SHA-256 `07aa82f36da36f84a7fa5668de66b71b6f1d3d21afda754c6f566be0b5c7b13c`
- C_blue · `C_blue/training/checkpoints/020000/pretrained_model/model.safetensors` · SHA-256 `c881e292792a36a4a996857e5daa52d75ec0908ee5e3c6aff01ed160283ff744`

각 조합의 loss.png에 학습·검증 곡선이 저장됩니다. 닫힘을 검출하지 못한 회차는 시각·자세 평균의 분모에서 제외하고 검출 수로 표시합니다. 평가 결과는 저장 관측 기반이며 실물 성공률은 별도입니다.
