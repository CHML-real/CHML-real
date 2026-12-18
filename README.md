<!-- AUTO:header:start -->
```python
class ChaemunLee:
    focus  = "math packages that measure generative models from the inside"
    rules  = ["forward passes only", "every number ships with its error bar"]
    stack  = ["python", "pytorch", "comfyui"]
    now    = "leapsim · when a generative leap is intuition and when it is hallucination"
    also   = "M.S. candidate, nuclear engineering @ KINGS"
```
<!-- AUTO:header:end -->

<!-- AUTO:packages:start -->
### Generative models · latent space

| Package | What it measures | |
|---|---|---|
| [**flowdiv**](https://github.com/CHML-real/flowdiv) | How strongly a flow model's prediction reacts to its own input, per noise level | [![PyPI](https://img.shields.io/pypi/v/flowdiv?label=)](https://pypi.org/project/flowdiv/) |
| [**latent-riemannian-world**](https://github.com/lajjadred/latent-riemannian-world) | Geometry of diffusion latent spaces: pullback metrics, geodesics | [![PyPI](https://img.shields.io/pypi/v/latent-riemannian-world?label=)](https://pypi.org/project/latent-riemannian-world/) |

### Reasoning · narrative structure

| Package | What it measures | |
|---|---|---|
| [**temporal-belief-graph**](https://github.com/CHML-real/temporal-belief-graph) | Does event A happen before event B, and how sure are we | [![PyPI](https://img.shields.io/pypi/v/temporal-belief-graph?label=)](https://pypi.org/project/temporal-belief-graph/) |
| [**evidence-confidence-propagation**](https://github.com/CHML-real/evidence-confidence-propagation) | How much trust survives along an evidence chain | [![PyPI](https://img.shields.io/pypi/v/evidence-confidence-propagation?label=)](https://pypi.org/project/evidence-confidence-propagation/) |
| [**spectral-narrative-analysis**](https://github.com/CHML-real/spectral-narrative-analysis) | Whether new evidence shifts the whole structure | [![PyPI](https://img.shields.io/pypi/v/spectral-narrative-analysis?label=)](https://pypi.org/project/spectral-narrative-analysis/) |

### Intuition · hallucination · knowledge growth

| Package | What it measures | |
|---|---|---|
| [**epistemic-space**](https://github.com/CHML-real/epistemic-space) | Where an answer, an ontology and a prompt sit, so intuition, hallucination and prompt gaps are scored separately | [![PyPI](https://img.shields.io/pypi/v/epistemic-space?label=)](https://pypi.org/project/epistemic-space/) |
| [**kledger**](https://github.com/CHML-real/kledger) | Which claims are still conjectures and which were verified, with every change logged | [![PyPI](https://img.shields.io/pypi/v/kledger?label=)](https://pypi.org/project/kledger/) |
| [**epistemic-gate**](https://github.com/CHML-real/epistemic-gate) | Which generated candidates pass a screen with a finite-sample precision guarantee | [![PyPI](https://img.shields.io/pypi/v/epistemic-gate?label=)](https://pypi.org/project/epistemic-gate/) |
| [**duens**](https://github.com/CHML-real/duens) | How correlated an ensemble's errors are, and what agreement is actually worth | [![PyPI](https://img.shields.io/pypi/v/duens?label=)](https://pypi.org/project/duens/) |
| [**leapsim**](https://github.com/CHML-real/leapsim) | A synthetic world with known ground truth to test all of the above | [![PyPI](https://img.shields.io/pypi/v/leapsim?label=)](https://pypi.org/project/leapsim/) |
<!-- AUTO:packages:end -->

### Activity

<!-- AUTO:activity:start -->
<!-- AUTO:activity:end -->

### Measurements

Raw results are published, not just claimed: 🤗 [huggingface.co/CHML-real](https://huggingface.co/CHML-real)

<!-- AUTO:datasets:start -->
```text
$ ls datasets/
leapsim-bench/                          # 30-seed runs of leapsim (synthetic)
flowdiv-bench/                          # Z-Image Turbo, Wan 2.2 5B on an RTX 3060
tbg-cot-bench/                          # temporal reasoning in chain-of-thought
CHML-real-ecp-local-llm-audit-benchmark/  # evidence propagation on local LLMs
```
<!-- AUTO:datasets:end -->

---

[Brunch](https://brunch.co.kr/@aichaemun) · [GoingProdo](https://goingprodo.netlify.app/)
