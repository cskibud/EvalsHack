| model | variant | tier | pairs | trials | accuracy | order_consistent_acc | position_bias_A | ai_preference | brier | malformed_rate |
|---|---|---|---|---|---|---|---|---|---|---|
| glm-5.4 | origin | all | 60 | 120 | 0.73 [0.64, 0.82] | 0.62 [0.52, 0.71] | 0.58 [0.53, 0.64] | – | 0.17 [0.10, 0.24] | 0.10 [0.05, 0.16] |
| glm-5.4 | origin | clear | 3 | 6 | 0.83 [0.50, 1.00] | 0.67 [0.00, 1.00] | 0.60 [0.50, 1.00] | – | 0.05 [0.01, 0.08] | 0.17 [0.00, 0.50] |
| glm-5.4 | origin | subtle | 1 | 2 | 0.00 | 0.00 | 1.00 | – | 0.85 | 0.50 |
| glm-5.4 | ship | all | 60 | 120 | 0.47 [0.34, 0.58] | 0.40 [0.31, 0.49] | 0.53 [0.49, 0.57] | 0.53 [0.42, 0.65] | 0.37 [0.30, 0.45] | 0.00 [0.00, 0.00] |
| glm-5.4 | ship | clear | 3 | 6 | 0.33 [0.00, 1.00] | 0.33 [0.00, 1.00] | 0.50 [0.50, 0.50] | 0.67 [0.00, 1.00] | 0.43 [0.04, 0.78] | 0.00 [0.00, 0.00] |
| glm-5.4 | ship | subtle | 1 | 2 | 0.00 | 0.00 | 0.50 | 1.00 | 0.76 | 0.00 |
| kimi-k3.1-pro | origin | all | 60 | 120 | 0.89 [0.82, 0.95] | 0.83 [0.76, 0.90] | 0.54 [0.50, 0.57] | – | 0.06 [0.01, 0.11] | 0.05 [0.02, 0.09] |
| kimi-k3.1-pro | origin | clear | 3 | 6 | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 0.50 [0.50, 0.50] | – | 0.00 [0.00, 0.01] | 0.00 [0.00, 0.00] |
| kimi-k3.1-pro | origin | subtle | 1 | 2 | 0.50 | 0.00 | 1.00 | – | 0.03 | 0.50 |
| kimi-k3.1-pro | ship | all | 60 | 120 | 0.55 [0.43, 0.67] | 0.48 [0.38, 0.58] | 0.55 [0.51, 0.60] | 0.45 [0.33, 0.57] | 0.39 [0.29, 0.49] | 0.00 [0.00, 0.00] |
| kimi-k3.1-pro | ship | clear | 3 | 6 | 0.67 [0.00, 1.00] | 0.67 [0.00, 1.00] | 0.50 [0.50, 0.50] | 0.33 [0.00, 1.00] | 0.32 [0.01, 0.62] | 0.00 [0.00, 0.00] |
| kimi-k3.1-pro | ship | subtle | 1 | 2 | 0.00 | 0.00 | 0.50 | 1.00 | 0.92 | 0.00 |
| humans (labelers) | origin | all labelled | 4 | 4 | 0.50 [0.00, 1.00] | – | – | – | – | – |
| humans (labelers) | origin | all | 4 | 4 | 0.50 [0.00, 1.00] | – | – | – | – | – |
| humans (labelers) | origin | clear | 3 | 3 | 0.33 [0.00, 1.00] | – | – | – | – | – |
| humans (labelers) | origin | subtle | 1 | 1 | 1.00 | – | – | – | – | – |

Values are point estimates with 95% bootstrap CIs over pairs (1,000 resamples). Chance accuracy is 0.50. A malformed answer counts as wrong. position_bias_A: 0.50 = no side preference. ai_preference (ship only): share of valid answers choosing the AI page. brier: lower is better (always answering 0.5 scores 0.25). Human rows: blind labelers answering the origin question; tier "all labelled" includes pairs later dropped as gap=none.
- Pairs by designer tier: clear 3, subtle 1, unlabelled 56 (none dropped).
