| model | variant | tier | pairs | trials | accuracy | order_consistent_acc | position_bias_A | ai_preference | brier | malformed_rate |
|---|---|---|---|---|---|---|---|---|---|---|
| glm-5.4 | origin | all | 56 | 112 | 0.72 [0.62, 0.82] | 0.61 [0.51, 0.70] | 0.59 [0.54, 0.66] | – | 0.18 [0.11, 0.25] | 0.10 [0.04, 0.16] |
| glm-5.4 | origin | clear | 44 | 88 | 0.76 [0.66, 0.85] | 0.64 [0.53, 0.74] | 0.58 [0.51, 0.64] | – | 0.17 [0.09, 0.24] | 0.06 [0.01, 0.10] |
| glm-5.4 | origin | subtle | 12 | 24 | 0.58 [0.33, 0.83] | 0.50 [0.29, 0.71] | 0.67 [0.55, 0.83] | – | 0.21 [0.07, 0.42] | 0.25 [0.08, 0.46] |
| glm-5.4 | ship | all | 56 | 112 | 0.45 [0.34, 0.57] | 0.38 [0.28, 0.47] | 0.54 [0.49, 0.58] | 0.55 [0.44, 0.68] | 0.39 [0.31, 0.47] | 0.00 [0.00, 0.00] |
| glm-5.4 | ship | clear | 44 | 88 | 0.47 [0.34, 0.60] | 0.39 [0.27, 0.50] | 0.56 [0.50, 0.61] | 0.53 [0.40, 0.67] | 0.38 [0.28, 0.47] | 0.00 [0.00, 0.00] |
| glm-5.4 | ship | subtle | 12 | 24 | 0.38 [0.08, 0.62] | 0.33 [0.12, 0.50] | 0.46 [0.38, 0.50] | 0.62 [0.38, 0.88] | 0.42 [0.25, 0.57] | 0.00 [0.00, 0.00] |
| kimi-k3.1-pro | origin | all | 56 | 112 | 0.88 [0.80, 0.94] | 0.82 [0.75, 0.89] | 0.54 [0.50, 0.57] | – | 0.06 [0.02, 0.12] | 0.05 [0.02, 0.10] |
| kimi-k3.1-pro | origin | clear | 44 | 88 | 0.90 [0.82, 0.97] | 0.84 [0.76, 0.93] | 0.54 [0.50, 0.58] | – | 0.06 [0.01, 0.12] | 0.05 [0.01, 0.09] |
| kimi-k3.1-pro | origin | subtle | 12 | 24 | 0.83 [0.62, 1.00] | 0.75 [0.57, 1.00] | 0.55 [0.50, 0.63] | – | 0.08 [0.00, 0.22] | 0.08 [0.00, 0.21] |
| kimi-k3.1-pro | ship | all | 56 | 112 | 0.53 [0.41, 0.65] | 0.46 [0.36, 0.56] | 0.54 [0.50, 0.59] | 0.47 [0.36, 0.61] | 0.41 [0.30, 0.51] | 0.00 [0.00, 0.00] |
| kimi-k3.1-pro | ship | clear | 44 | 88 | 0.52 [0.39, 0.65] | 0.45 [0.33, 0.58] | 0.55 [0.49, 0.60] | 0.48 [0.34, 0.61] | 0.42 [0.29, 0.54] | 0.00 [0.00, 0.00] |
| kimi-k3.1-pro | ship | subtle | 12 | 24 | 0.54 [0.25, 0.79] | 0.50 [0.29, 0.71] | 0.54 [0.50, 0.62] | 0.46 [0.17, 0.71] | 0.40 [0.16, 0.62] | 0.00 [0.00, 0.00] |
| humans (labelers) | origin | all labelled | 60 | 60 | 0.88 [0.80, 0.95] | – | – | – | – | – |
| humans (labelers) | origin | all | 56 | 56 | 0.89 [0.80, 0.96] | – | – | – | – | – |
| humans (labelers) | origin | clear | 44 | 44 | 0.86 [0.77, 0.95] | – | – | – | – | – |
| humans (labelers) | origin | subtle | 12 | 12 | 1.00 [1.00, 1.00] | – | – | – | – | – |

Values are point estimates with 95% bootstrap CIs over pairs (1,000 resamples). Chance accuracy is 0.50. A malformed answer counts as wrong. position_bias_A: 0.50 = no side preference. ai_preference (ship only): share of valid answers choosing the AI page. brier: lower is better (always answering 0.5 scores 0.25). Human rows: blind labelers answering the origin question; tier "all labelled" includes pairs later dropped as gap=none.
- Pairs by designer tier: clear 44, none 4, subtle 12 (none dropped).
