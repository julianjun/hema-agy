"""Regex lexicon for automatic domain and mechanism tags (title + abstract + keywords).

Coarse on purpose: tags exist to answer "which mechanisms are common in honored papers elsewhere but
rare in my domain?" (`rh atlas gaps`) and to filter cross-domain search. Extend freely; add your own in
``$RH_ATLAS_HOME/lexicon.json`` as {"domains": {"name": "regex"}, "mechanisms": {...}}.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List, Optional

DOMAINS: Dict[str, str] = {
    "medical": r"\b(medical|clinical|radiolog\w*|patholog\w*|histopatholog\w*|ct\b|mri\b|x-ray|ultrasound|"
               r"lesions?|tumou?rs?|cancers?|organs?\b|patients?\b|diagnos\w*|surgical|endoscop\w*|fundus|retinal|"
               r"dermatolog\w*|brain (mri|scan)|cardiac|whole[- ]slide|ehr\b|biomedical|healthcare)",
    "biology-chem": r"\b(protein|molecul\w*|drug|genom\w*|single[- ]cell|cell(ular)? (image|segmentation)|"
                    r"chemical|materials? (science|discovery)|crystal)",
    "3d-vision": r"\b(3d|point clouds?|nerf|neural radiance|gaussian splatting|mesh|depth estimation|"
                 r"stereo|multi-view|novel view|slam|reconstruction of (scenes|objects))",
    "video": r"\b(video|temporal action|action recognition|optical flow|tracking)",
    "driving-robotics": r"\b(autonomous driving|lidar|bev\b|trajectory prediction|robot\w*|manipulation|"
                        r"embodied|navigation|motion planning)",
    "remote-sensing": r"\b(remote sensing|satellite|aerial|hyperspectral|sar\b|earth observation)",
    "generation": r"\b(text-to-image|image generation|generative model|diffusion model|image synthesis|"
                  r"video generation|editing|inpainting)",
    "low-level-vision": r"\b(denois\w*|super-resolution|deblur\w*|dehaz\w*|derain\w*|low-light|restoration|"
                        r"compression artifact)",
    "recognition": r"\b(object detection|instance segmentation|semantic segmentation|panoptic|"
                   r"image classification|open-vocabulary|recognition)",
    "human-face": r"\b(human pose|faces?\b|facial|avatar|person re-identification|gait|hand pose)",
    "nlp-llm": r"\b(language model|llm\w*|nlp\b|machine translation|question answering|text generation|"
               r"instruction tuning|in-context learning|reasoning chain|chain-of-thought)",
    "multimodal": r"\b(vision-language|multimodal|multi-modal|vlm\w*|image-text|visual question|captioning|clip\b)",
    "speech-audio": r"\b(speech|audio|speaker|acoustic|music)",
    "graph": r"\b(graph neural|gnn\w*|node classification|link prediction|graph representation)",
    "time-series": r"\b(time series|forecasting|temporal point process)",
    "rl-control": r"\b(reinforcement learning|policy gradient|offline rl|markov decision|reward model|bandit)",
    "theory-optim": r"\b(convergence|generalization bound|sample complexity|regret bound|theoretical|"
                    r"provabl\w*|optimization landscape|stochastic gradient)",
    "security-robust": r"\b(adversarial|backdoor|robustness certificat\w*|privacy|membership inference|watermark)",
    "rec-ir": r"\b(recommend\w*|retrieval|search engine|click-through|ranking)",
    "science-weather": r"\b(weather|climate|physics simulation|pde\b|partial differential|fluid|astronom\w*)",
}

MECHANISMS: Dict[str, str] = {
    "diffusion-score": r"\b(diffusion|score[- ]based|score matching|denoising diffusion|ddpm|ddim)",
    "flow-matching": r"\b(flow matching|rectified flow|normalizing flow|continuous normalizing|mean ?flow)",
    "autoregressive-token": r"\b(autoregressive|next-token|vector[- ]quantiz\w*|vq-\w+|tokeniz\w*)",
    "contrastive": r"\b(contrastive|infonce|simclr|moco\b)",
    "masked-modeling": r"\b(masked (image|autoencod\w*|modeling|language)|mae\b)",
    "self-supervised": r"\b(self-supervised|self supervised|pretext task)",
    "distillation": r"\b(knowledge distillation|distill\w*|teacher-student|student model)",
    "param-efficient": r"\b(lora\b|low-rank adaptation|adapter\w*|prompt tuning|visual prompt|parameter-efficient|peft\b)",
    "moe": r"\b(mixture[- ]of[- ]experts|\bmoe\b|sparse experts)",
    "state-space": r"\b(state space model|mamba|ssm\b|s4\b)",
    "attention-variant": r"\b(linear attention|sparse attention|efficient attention|deformable attention|cross-attention)",
    "token-pruning": r"\b(token (merging|pruning|reduction|dropping)|dynamic tokens?|early exit)",
    "implicit-neural": r"\b(implicit neural|neural field|coordinate-based|siren\b|inr\b)",
    "gaussian-splat": r"\b(gaussian splatting|3dgs\b)",
    "optimal-transport": r"\b(optimal transport|wasserstein|sinkhorn)",
    "test-time-adapt": r"\b(test-time (adaptation|training|scaling)|tta\b|online adaptation)",
    "pseudo-label": r"\b(pseudo-label\w*|self-training|semi-supervised|consistency regularization|mean teacher)",
    "curriculum": r"\b(curriculum|easy-to-hard|progressive training)",
    "uncertainty-calib": r"\b(uncertainty|calibrat\w*|conformal|evidential|bayesian neural)",
    "domain-gen": r"\b(domain generali[sz]ation|domain adaptation|distribution shift|out-of-distribution|ood\b)",
    "causal": r"\b(causal\w*|counterfactual|confound\w*|spurious correlation|shortcut)",
    "label-noise-longtail": r"\b(noisy labels?|label noise|long-tail\w*|class imbalance|imbalanced)",
    "frequency-domain": r"\b(fourier|frequency domain|spectral|wavelet|high-frequency|low-frequency)",
    "equivariance": r"\b(equivarian\w*|invarian\w*|symmetr\w*|group convolution|rotation-equivariant)",
    "physics-informed": r"\b(physics-informed|physical prior|forward model|inverse problem|unrolled|deep unfolding)",
    "sparse-prior": r"\b(sparse coding|dictionary learning|sparsity prior|compressed sensing|low-rank prior)",
    "energy-variational": r"\b(energy-based|variational|elbo\b|vae\b|evidence lower bound)",
    "graph-message": r"\b(message passing|graph convolution|hypergraph)",
    "retrieval-aug": r"\b(retrieval-augmented|retrieval augmented|memory bank|external memory|\brag\b)",
    "rl-feedback": r"\b(rlhf|reinforcement learning from|preference optimization|dpo\b|reward model)",
    "foundation-adapt": r"\b(foundation model|segment anything|\bsam\b|large-scale pretrain\w*|zero-shot transfer)",
    "multi-instance": r"\b(multiple instance learning|\bmil\b|weakly supervised|weak supervision)",
    "meta-fewshot": r"\b(meta-learning|few-shot|learning to learn|in-context)",
    "continual": r"\b(continual learning|lifelong|catastrophic forgetting|incremental learning)",
    "federated": r"\b(federated)",
    "quantization-compress": r"\b(quantiz\w*|pruning|binariz\w*|model compression)",
    "augmentation-mix": r"\b(data augmentation|mixup|cutmix|copy-paste|synthetic data)",
    "loss-design": r"\b(loss function|novel loss|focal loss|boundary loss|ranking loss|margin\b)",
    "interpretability": r"\b(interpretab\w*|explainab\w*|probing|attribution|mechanistic|logit lens|saliency)",
    "scaling-analysis": r"\b(scaling law|empirical study|we revisit|rethinking|benchmarking|systematic study|"
                        r"sanity check|pitfall)",
    "hypernetwork-dynamic": r"\b(hypernetwork|dynamic (convolution|network|weights)|conditional computation)",
    "neural-ode-implicit": r"\b(neural ode|deep equilibrium|implicit layer|fixed[- ]point)",
    "agent-planning": r"\b(agent\w*|planning|tool use|tree search|monte carlo tree)",
}


def _load_custom(home: Optional[Path]) -> Dict[str, Dict[str, str]]:
    if not home:
        return {}
    p = Path(home) / "lexicon.json"
    try:
        data = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


class Lexicon:
    def __init__(self, home: Optional[Path] = None):
        extra = _load_custom(home)
        d = dict(DOMAINS, **(extra.get("domains") or {}))
        m = dict(MECHANISMS, **(extra.get("mechanisms") or {}))
        self.domains = {k: re.compile(v, re.I) for k, v in d.items()}
        self.mechanisms = {k: re.compile(v, re.I) for k, v in m.items()}

    def tag(self, *texts: Optional[str]) -> Dict[str, List[str]]:
        t = " ".join(x for x in texts if x)
        return {"domains": [k for k, rx in self.domains.items() if rx.search(t)],
                "mechanisms": [k for k, rx in self.mechanisms.items() if rx.search(t)]}
