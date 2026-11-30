# Methodology

RankLab evaluates how a fixed decision table responds to changes in criterion weights and utility estimates. A **nominal** score uses the original utilities and normalized weights. A **simulated** score uses one draw from the specified uncertainty model.

## Scoring

Let $u_{ij}$ be the utility of alternative $i$ on criterion $j$, and let $a_j$ be the input weight. All utilities are in $[0,1]$, with larger values preferred. Normalize nonnegative weights by their sum.

$$
w_j = \frac{a_j}{\sum_k a_k}, \qquad \sum_j w_j = 1.
$$

A cost can be converted with outside reference points. For instance, if 20 dollars represents the best cost and 100 dollars the worst, 40 dollars gives utility $(100-40)/(100-20)=0.75$. Keep the reference points fixed when comparing different candidate sets.

**Weighted Sum** computes a weighted mean.

$$
S_i = \sum_j w_j u_{ij}.
$$

**Anchored TOPSIS** computes weighted Euclidean distances to the all-zero nadir and all-one ideal. The weight enters linearly in the squared distance.

$$
d_i^- = \sqrt{\sum_j w_j u_{ij}^2}, \qquad
d_i^+ = \sqrt{\sum_j w_j(1-u_{ij})^2}, \qquad
C_i = \frac{d_i^-}{d_i^-+d_i^+}.
$$

Both methods rank larger scores higher. With fixed utilities and weights, introducing a candidate leaves existing nominal scores invariant. Candidate-set TOPSIS variants use extrema or normalization derived from the candidate set. Matching those choices and the weight convention matters when comparing results across libraries. [Reference comparisons](../validation/README.md#independent-references)

### Worked example

With weights $(0.75,0.25)$, compare A $(1,0)$ and B $(0.72,0.72)$.

| Alternative | Weighted Sum | Distance to nadir | Distance to ideal | Anchored TOPSIS |
|---|---:|---:|---:|---:|
| A | 0.75 | $\sqrt{0.75}$ | 0.50 | 0.6340 |
| B | 0.72 | 0.72 | 0.28 | 0.7200 |

Weighted Sum prefers A. Anchored TOPSIS prefers B. These scoring rules can rank the same utilities differently even before sampling uncertainty.

## Sampling

Each draw samples a weight vector $W$ from a Dirichlet distribution over positive-weight criteria, with concentration $\kappa>0$.

$$
\alpha_j=\kappa w_j, \qquad \mathbb{E}[W_j]=w_j, \qquad
\operatorname{Var}(W_j)=\frac{w_j(1-w_j)}{\kappa+1}.
$$

Higher concentration reduces weight dispersion. Zero-weight criteria stay at zero. With one active criterion its weight stays at one. With multiple active criteria each Dirichlet shape must be at least `1e-300`.

Let $Z_{ij}$ be independent standard normal noise and let $\sigma_j$ be the utility noise standard deviation. The simulator uses the same sampled weights for every alternative within a draw.

$$
U_{ij}=\operatorname{clip}(u_{ij}+\sigma_j Z_{ij},0,1).
$$

Noise of zero fixes the utilities. The Python API accepts a shared noise standard deviation or one per criterion. The browser provides a shared noise control. The two implementations use different random generators and reproduce their own random streams for a fixed seed and configuration.

## From draws to reports

- **Rank share.** Within a draw, sort by descending score. Group ties using an absolute tolerance of $10^{-12}$ from the highest score in the current group. A group of $m$ tied alternatives assigns $1/m$ of each occupied position to each member. Average these contributions across draws. Expected rank is the sum of each one-based rank times its share.
- **Pairwise win share.** For alternative $i$ against $j$, a score difference above $10^{-12}$ contributes 1, a difference below $-10^{-12}$ contributes 0, and a tie contributes 0.5. Pairwise ties are evaluated independently of rank groups.
- **Nominal-winner stability.** Identify every alternative within $10^{-12}$ of the best nominal score. For each draw, add their first-rank contributions, then average over draws. A tied winner set can retain high first-rank mass even if no individual winner is stable.

For any share, write $Y_1,\dots,Y_D$ for its per-draw contributions. The reported Monte Carlo standard error uses the sample standard deviation $s_Y$. The pointwise 95% Hoeffding interval uses the bounded range of the contributions.

$$
\widehat p=\frac{1}{D}\sum_{d=1}^D Y_d, \qquad
\widehat{\operatorname{SE}}=\frac{s_Y}{\sqrt D}, \qquad
r=\sqrt{\frac{\log 40}{2D}}.
$$

The interval is $[\widehat p-r,\widehat p+r]\cap[0,1]$. With one draw the standard error is unavailable. The interval is conservative and applies separately to each reported share.

### Worked example with a tie

Suppose A and B tie on one draw, and A wins on the next. A's first-rank and pairwise contributions are $0.5$ and $1$. Both shares are $0.75$, with estimated standard error $0.25$ and interval $[0,1]$. A's expected rank is $1(0.75)+2(0.25)=1.25$. If A is the sole nominal winner, its stability is $0.75$. If both A and B are nominal winners, the winner set receives first-rank mass $1$ on each draw.

## Limits of interpretation

- Utilities and weights encode assumptions supplied by the user. The simulation intervals describe finite sampling error conditional on those assumptions. Real outcomes require separate evidence and calibration.
- Independent Gaussian errors and a single Dirichlet concentration restrict how uncertainty can vary across criteria. Dirichlet weights with multiple active criteria have negative pairwise covariances. Clipping moves expected utilities near the boundaries inward. The validation report examines correlated weights and bounded alternative utility models as research fixtures. [Uncertainty experiments](../validation/README.md#sensitivity-and-uncertainty-models)
- Pairwise diagnostics take time quadratic in the number of alternatives for each draw and produce quadratic report size. Python batches utility scoring while retaining sampled weights. The browser streams scenarios and limits draw counts and matrix sizes. [Performance measurements](../validation/README.md#performance)
