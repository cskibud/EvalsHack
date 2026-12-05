| model | variant | tier | pairs | trials | accuracy | order_consistent_acc | position_bias_A | ai_preference | brier | malformed_rate |
|---|---|---|---|---|---|---|---|---|---|---|
| glm-5.4 | origin | all | 60 | 120 | 0.73 [0.64, 0.82] | 0.62 [0.52, 0.71] | 0.58 [0.53, 0.64] | – | 0.17 [0.10, 0.24] | 0.10 [0.05, 0.16] |
| glm-5.4 | origin | clear | 32 | 64 | 0.80 [0.69, 0.91] | 0.69 [0.57, 0.81] | 0.55 [0.48, 0.63] | – | 0.14 [0.07, 0.22] | 0.06 [0.02, 0.12] |
| glm-5.4 | origin | subtle | 28 | 56 | 0.66 [0.52, 0.80] | 0.54 [0.39, 0.69] | 0.62 [0.54, 0.72] | – | 0.20 [0.10, 0.32] | 0.14 [0.05, 0.25] |
| glm-5.4 | ship | all | 60 | 120 | 0.47 [0.35, 0.58] | 0.40 [0.31, 0.50] | 0.53 [0.48, 0.57] | 0.53 [0.42, 0.65] | 0.37 [0.30, 0.45] | 0.00 [0.00, 0.00] |
| glm-5.4 | ship | clear | 32 | 64 | 0.50 [0.34, 0.64] | 0.44 [0.29, 0.58] | 0.53 [0.48, 0.59] | 0.50 [0.33, 0.67] | 0.36 [0.25, 0.47] | 0.00 [0.00, 0.00] |
| glm-5.4 | ship | subtle | 28 | 56 | 0.43 [0.27, 0.61] | 0.36 [0.21, 0.50] | 0.54 [0.46, 0.61] | 0.57 [0.39, 0.75] | 0.39 [0.28, 0.50] | 0.00 [0.00, 0.00] |
| kimi-k3.1-pro | origin | all | 60 | 120 | 0.89 [0.82, 0.96] | 0.83 [0.76, 0.91] | 0.54 [0.51, 0.57] | – | 0.06 [0.01, 0.11] | 0.05 [0.02, 0.09] |
| kimi-k3.1-pro | origin | clear | 32 | 64 | 0.91 [0.81, 0.98] | 0.84 [0.75, 0.95] | 0.55 [0.51, 0.60] | – | 0.07 [0.00, 0.14] | 0.03 [0.00, 0.08] |
| kimi-k3.1-pro | origin | subtle | 28 | 56 | 0.88 [0.75, 0.96] | 0.82 [0.72, 0.94] | 0.52 [0.48, 0.56] | – | 0.05 [0.00, 0.12] | 0.07 [0.02, 0.14] |
| kimi-k3.1-pro | ship | all | 60 | 120 | 0.55 [0.44, 0.67] | 0.48 [0.38, 0.57] | 0.55 [0.51, 0.59] | 0.45 [0.33, 0.57] | 0.39 [0.29, 0.50] | 0.00 [0.00, 0.00] |
| kimi-k3.1-pro | ship | clear | 32 | 64 | 0.56 [0.41, 0.73] | 0.50 [0.35, 0.63] | 0.53 [0.47, 0.59] | 0.44 [0.28, 0.61] | 0.39 [0.25, 0.52] | 0.00 [0.00, 0.00] |
| kimi-k3.1-pro | ship | subtle | 28 | 56 | 0.54 [0.36, 0.70] | 0.46 [0.31, 0.61] | 0.57 [0.52, 0.64] | 0.46 [0.30, 0.64] | 0.40 [0.24, 0.55] | 0.00 [0.00, 0.00] |
| humans (labelers) | origin | all labelled | 60 | 120 | 0.84 [0.78, 0.90] | – | – | – | – | – |
| humans (labelers) | origin | all | 60 | 120 | 0.84 [0.78, 0.91] | – | – | – | – | – |
| humans (labelers) | origin | clear | 32 | 64 | 0.83 [0.75, 0.91] | – | – | – | – | – |
| humans (labelers) | origin | subtle | 28 | 56 | 0.86 [0.75, 0.95] | – | – | – | – | – |

Values are point estimates with 95% bootstrap CIs over pairs (1,000 resamples). Chance accuracy is 0.50. A malformed answer counts as wrong. position_bias_A: 0.50 = no side preference. ai_preference (ship only): share of valid answers choosing the AI page. brier: lower is better (always answering 0.5 scores 0.25). Human rows: blind labelers answering the origin question; tier "all labelled" includes pairs later dropped as gap=none.
- Pairs by designer tier: clear 32, subtle 28 (none dropped).
