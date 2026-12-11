```python
class ChaemunLee:
    focus  = "math packages that measure generative models from the inside"
    rules  = ["forward passes only", "every number ships with its error bar"]
    stack  = ["python", "pytorch", "comfyui"]
    now    = "flowdiv · Jacobian trace and sensitivity of video diffusion models"
    also   = "M.S. candidate, nuclear engineering @ KINGS"
```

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

### Measurements

Raw results are published, not just claimed: 🤗 [huggingface.co/CHML-real](https://huggingface.co/CHML-real)

```text
$ ls datasets/
flowdiv-bench/                          # Z-Image Turbo, Wan 2.2 5B on an RTX 3060
tbg-cot-bench/                          # temporal reasoning in chain-of-thought
CHML-real-ecp-local-llm-audit-benchmark/  # evidence propagation on local LLMs
```

---

[Brunch](https://brunch.co.kr/@aichaemun) · [GoingProdo](https://goingprodo.netlify.app/)
