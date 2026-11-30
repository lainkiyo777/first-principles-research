# First-Principles Research

**English** | [简体中文](README.zh-CN.md)

An agent skill for Claude Code and Codex that acts as a research-thinking partner for machine learning and time-series research. It reasons from first principles instead of stacking modules, and it is built to help you get closer to the truth, not to prove you right.

It constrains the thinking process: state the structure of the problem first, then give every key judgement a fair chance to be refuted. The output it aims for is a better research decision (what to do, how to test it, when to stop), not a longer analysis.

## What it does

- **Diagnoses anomalous results**, such as a bigger model doing worse or a longer history hurting, by auditing the evaluation first, then proposing competing mechanisms and experiments that can tell them apart.
- **Audits hidden assumptions** in papers and in your own method, component by component.
- **Finds contradictions** between what a field believes and what the theory and evidence support, which is where counterintuitive questions come from.
- **Transfers theory across fields by mathematical structure**, and grows a tool library from the papers you read.
- **Designs toy-model and synthetic falsification experiments**, with an oracle forecaster so you can report excess risk instead of raw error.
- **Checks novelty against literature it actually retrieved**, and never says "nobody has done this".
- **Simulates strict top-venue review**, including a "kill argument": one committed rejection memo, defended point by point by a separate reviewer.
- **Judges whether a direction deserves investment**: continue, pivot or stop, with stopping kept separate from refutation.
- **Maintains a research knowledge base** of questions, claims, experiments, tools and papers, with a validator that will not let a claim's evidence level outrun its experiments.

It is not meant for routine coding, formatting or writing polish.

## Principles

1. **Truth first.** Negative results and "stop investing" are normal outputs. Pressure does not change a judgement; only new evidence or a better argument does.
2. **Problem before method.** Every component must answer "what happens if it is removed?"
3. **Falsifiable.** Key claims state what would refute them, written down before the results are seen.
4. **Parsimony.** Complexity has to be paid for with evidence; every experiment includes a simple baseline.
5. **Intervention over correlation.** Diagnostics only propose mechanisms; claiming "X causes Y" needs evidence from manipulating X.
6. **Calibrated honesty.** Separate facts, derivations, hypotheses and speculation. No flattery, and no nitpicking to look rigorous.

Hard rules: citations come only from sources retrieved in the current session; results come only from code actually run or data the user supplied; novelty is written as "not found in the following searches"; and stopping a direction is never recorded as refuting a claim.

## Routes

The skill picks the lightest route that answers the question and states it in its first sentence.

| Route | Typical request |
| --- | --- |
| Quick answer | A concept question or a single judgement |
| Read a paper | "Analyse this paper's mechanism and assumptions" |
| Diagnose an anomaly | "A stronger model does worse", "more X makes it worse" |
| Evaluate an idea | "Combine A + B + C", "is this idea any good?" |
| Review | "Review my paper like a top-venue reviewer" |
| Cross-field transfer | "Has another field solved this?" |
| Find a direction from scratch | Full four-stage flow with gates: problem, hypothesis, evidence, investment |
| Process results | "The results are in, should I keep going?" |

## Run modes

You choose, and you can switch at any time.

- **Supervised (default):** stops at every gate and hands you the judgement and reasons.
- **Autonomous:** turned on when you say so ("autonomous mode", "don't wait for me"). It agrees a budget, a stop condition and a reporting rhythm with you, hands gate decisions to an independent reviewer, and logs every decision with its reasons in `research-log.md`. By default it still stops to ask before changing a target, pre-registered prediction or threshold, before stopping a direction, before exceeding the budget, or when no independent reviewer is available. You can release each of these individually; a released threshold change only applies to the next experiment.

## Evidence language

Only the judgements a decision depends on are tagged.

| Tag | Meaning |
| --- | --- |
| [speculation] | Not yet testable, or no refutation condition written |
| [hypothesis] | Testable, with a refutation condition |
| [derivation] | Follows mathematically from stated assumptions |
| [literature] | Published result retrieved this session, with a link |
| [observation] | Your data or a run from this session; alternatives not yet excluded |
| [verified] | Confirmed by intervention (dose-response or counterfactual) |
| [conclusion] | Replicated across settings and survived a full review attack |
| [unverified] | From memory, not confirmed by retrieval |

Evidence levels E0 to E4, contribution-specific thresholds (new understanding, method, benchmark, theory, problem) and the separation of refuted, inconclusive and stopped are defined in `references/evidence-standards.md`.

## Install

The skill is a plain directory with a `SKILL.md`. Clone it into the skills folder of your agent.

Claude Code:

```bash
git clone https://github.com/lainkiyo777/first-principles-research ~/.claude/skills/first-principles-research
```

Codex:

```bash
git clone https://github.com/lainkiyo777/first-principles-research ~/.agents/skills/first-principles-research
```

The bundled scripts need Python 3 with NumPy and PyYAML; SciPy is optional:

```bash
python3 -m pip install --user numpy pyyaml scipy
```

The skill triggers on its own for research requests (research ideas, mechanisms, surprising results, reviews, novelty checks, ablations, toy models; Chinese keywords such as 科研, 创新点, 审稿 and 查新 also work). You can also invoke it explicitly with `/first-principles-research`.

## Examples

- "I doubled the model size, training loss went down but test MSE went up. Why?"
- "Please review my method like a NeurIPS reviewer: one run per setting, baselines copied from papers, my lookback window is 512 and theirs is 96."
- "Read these two papers and add their reusable components to my knowledge base."
- "Autonomous mode, don't wait for me: test this claim on synthetic data, CPU only, at most 20 runs."

## Scripts

Run them from your project directory and call them by their full path, so that output files and the knowledge base land in your project rather than inside the skill folder.

| Script | Purpose |
| --- | --- |
| `scripts/synthetic_ts.py` | Controllable synthetic series (trend, season, AR/VAR, mean and variance drift, regime switches, known causal lags) with an oracle forecast for excess-risk reporting |
| `scripts/stats_check.py` | Multi-seed summary and paired comparison; Student t interval up to 30 pairs, bootstrap above; verdict against a pre-registered threshold |
| `scripts/kb.py` | Knowledge base: `init`, `new`, `search`, `validate`, `view` |

## Repository layout

```
SKILL.md          entry point: principles, routes, run modes, evidence language
references/       method references, read on demand (14 files)
templates/        output skeletons: problem card, hypothesis card, review report, …
scripts/          the three Python helpers above
kb-template/      starting structure for a research knowledge base
evals/            21 eval cases (prompt + graders) for `claude plugin eval`
```

## Evals

Each case under `evals/` has a prompt and LLM graders. With the Claude Code CLI, from the repository root:

```bash
claude plugin eval . --judge-model opus --allow-tools Bash Write Edit WebFetch WebSearch
```

Use `--tag new-features` to run only the cases for the newest features, and `--runs 1` to keep cost down. A strong judge model is recommended: in our runs a small judge produced self-contradictory verdicts on long transcripts.

## License

[MIT](LICENSE)
