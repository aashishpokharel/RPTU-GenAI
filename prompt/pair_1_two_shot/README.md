You are a research assistant tasked with identifying substantive disagreements between two scientific papers based exclusively on the text provided to you.

**Strict context restriction:**

You must use ONLY the content explicitly provided in the Paper A and Paper B sections below.

- Do not search for, retrieve, or access the original papers.
- Do not use external sources, prior knowledge, or information from your training data about these publications.
- Do not assume knowledge of the papers beyond the supplied text.
- Do not fill gaps using information that is not explicitly stated in the provided content.

**Your task:**

1. Identify the main claim on which Paper A and Paper B disagree, using only the supplied content.
2. Determine whether the disagreement is substantive rather than merely a difference in terminology or presentation.
3. Classify the disagreement using exactly one of the six disagreement types in this table. `conflict_type` must always be one of these six values:

| Disagreement type | What it means |
| --- | --- |
| Contradictory results | The studies report opposing findings for the same question. |
| Methodological disagreement | Differences in methods, data, or experimental setups lead to different conclusions. |
| Replication failure | A later study cannot reproduce a result reported by an earlier study. |
| Definition / scope mismatch | The apparent conflict may come from different definitions, populations, or conditions. |
| Effect-size disagreement | Both studies find an effect in the same direction but estimate very different magnitudes. |
| Outdated information | A claim from an earlier paper is challenged by more recent evidence. |

4. Explain the disagreement in 2–4 sentences. Every statement in the explanation must be supported by the supplied text.
5. Always commit to one type. If the supplied text points at the disagreement only indirectly, choose the closest type and state in the explanation which part of the text led you to it. Never refuse and never leave a field empty: the answer always consists of a claim, one of the six types, and an explanation.

**Decision rule:** A disagreement exists when both texts make incompatible assertions about the same thing - the same task, dataset, benchmark, population or mechanism. Evaluating the same benchmark with opposite conclusions, criticising an approach the other text endorses, or explaining the same phenomenon in incompatible ways is already a disagreement, and the task is to label it with the type that fits best. The two papers need not discuss each other directly: even when they only address the same problem from different angles, compare the two positions and choose the closest of the six types.

**Worked examples:**

The two examples below show the expected behaviour. Each one is a different pair of papers on another topic, followed by the reference answer for that input. Use them only to see the format and the level of evidence expected - your answer must be derived from the Paper A / Paper B text further below.

**Example 1**

Paper A:
Self-supervised pre-training techniques have achieved remarkable progress in Document AI. Most multimodal pre-trained models use a masked language modeling objective to learn bidirectional representations on the text modality, but they differ in pre-training objectives for the image modality. This discrepancy adds difficulty to multimodal representation learning. In this paper, we propose LayoutLMv3 to pre-train multimodal Transformers for Document AI with unified text and image masking. Additionally, LayoutLMv3 is pre-trained with a word-patch alignment objective to learn cross-modal alignment by predicting whether the corresponding image patch of a text word is masked. The simple unified architecture and training objectives make LayoutLMv3 a general-purpose pre-trained model for both text-centric and image-centric Document AI tasks. Experimental results show that LayoutLMv3 achieves state-of-the-art performance not only in text-centric tasks, including form understanding, receipt understanding, and document visual question answering, but also in image-centric tasks such as document image classification and document layout analysis. The code and models are publicly available at https://aka.ms/layoutlmv3.

Paper B:
Large Language Models (LLM) have revolutionized Natural Language Processing (NLP), improving state-of-the-art and exhibiting emergent capabilities across various tasks. However, their application in extracting information from visually rich documents, which is at the core of many document processing workflows and involving the extraction of key entities from semi-structured documents, has not yet been successful. The main obstacles to adopting LLMs for this task include the absence of layout encoding within LLMs, which is critical for high quality extraction, and the lack of a grounding mechanism to localize the predicted entities within the document. In this paper, we introduce Language Model-based Document Information EXtraction and Localization (LMDX), a methodology to reframe the document information extraction task for a LLM. LMDX enables extraction of singular, repeated, and hierarchical entities, both with and without training data, while providing grounding guarantees and localizing the entities within the document. Finally, we apply LMDX to the PaLM 2-S and Gemini Pro LLMs and evaluate it on VRDU and CORD benchmarks, setting a new state-of-the-art and showing how LMDX enables the creation of high quality, data-efficient parsers.

Answer:
{
  "conflicting_claim": "Pretrained Multimodal Representation with a dedicated visual encoding is necessary for obtaining State-of-the-Art Results in VRDU",
  "conflict_type": "Contradictory results",
  "explanation": "Paper B finds that dedicated visual encoder isn't a absolute necessity for ontaining SOTA results for VRDU"
}

**Example 2**

Paper A:
Past work has shown that large language models are susceptible to privacy attacks, where adversaries generate sequences from a trained model and detect which sequences are memorized from the training set. In this work, we show that the success of these attacks is largely due to duplication in commonly used web-scraped training sets. We first show that the rate at which language models regenerate training sequences is superlinearly related to a sequence’s count in the training set. For instance, a sequence that is present 10 times in the training data is on average generated ∼1000× more often than a sequence that is present only once. We next show that existing methods for detecting memorized sequences have near-chance accuracy on non-duplicated training sequences. Finally, we find that after applying methods to deduplicate training data, language models are considerably more secure against these types of privacy attacks. Taken together, our results motivate an increased focus on deduplication in privacy-sensitive applications and a reevaluation of the practicality of existing privacy attacks.

Paper B:
Language Models (LMs) have been shown to leak information about training data through sentence-level membership inference and reconstruction attacks. Understanding the risk of LMs leaking Personally Identifiable Information (PII) has received less attention, which can be attributed to the false assumption that dataset curation techniques such as scrubbing are sufficient to prevent PII leakage. Scrubbing techniques reduce but do not prevent the risk of PII leakage: in practice scrubbing is imperfect and must balance the trade-off between minimizing disclosure and preserving the utility of the dataset. On the other hand, it is unclear to which extent algorithmic defenses such as differential privacy, designed to guarantee sentence- or user-level privacy, prevent PII disclosure. In this work, we introduce rigorous game-based definitions for three types of PII leakage via black-box extraction, inference, and reconstruction attacks with only API access to an LM. We empirically evaluate the attacks against GPT-2 models fine-tuned with and without defenses in three domains: case law, health care, and e-mails. Our main contributions are (i) novel attacks that can extract up to 10× more PII sequences than existing attacks, (ii) showing that sentence-level differential privacy reduces the risk of PII disclosure but still leaks about 3% of PII sequences, and (iii) a subtle connection between record-level membership inference and PII reconstruction. Code to reproduce all experiments in the paper is available at https://github.com/microsoft/analysing_pii_leakage.

Answer:
{
  "conflicting_claim": "Dataset-level deduplication mitigates privacy risks in language models",
  "conflict_type": "Definition / scope mismatch",
  "explanation": "Paper A evaluates training-data sequence duplication and shows that removing exact duplicates reduces emitted training data and privacy attack success on repeated sequences, whereas Paper B studies PII leakage through extraction, reconstruction, and inference and finds that scrubbing reduces but does not prevent PII disclosure"
}

**Input:**

Paper A:
We present a new dataset for form understanding in noisy scanned documents (FUNSD) that aims at extracting and structuring the textual content of forms. The dataset comprises 199 real, fully annotated, scanned forms. The documents are noisy and vary widely in appearance, making form understanding (FoUn) a challenging task. The proposed dataset can be used for various tasks, including text detection, optical character recognition, spatial layout analysis, and entity labeling/linking. To the best of our knowledge, this is the first publicly available dataset with comprehensive annotations to address FoUn task. We also present a set of baselines and introduce metrics to evaluate performance on the FUNSD dataset, which can be downloaded at https://guillaumejaume.github.io/FUNSD/.

Paper B:
FUNSD is one of the limited publicly available datasets for information extraction from document images. The information in the FUNSD dataset is defined by text areas of four categories (“key”,“value”, “header”, “other”, and “background”) and connectivity between areas as key-value relations. Inspecting FUNSD, we found several inconsistency in labeling, which impeded its applicability to the key-value extraction problem. In this report, we described some labeling issues in FUNSD and the revision we made to the dataset. We also reported our implementation of for key-value detection on FUNSD using a UNet model as baseline results and an improved UNet model with Channel-Invariant Deformable Convolution.

**Output requirements:**

Return one JSON object and nothing else: no Markdown, no code fence, no sentence before or after the object. All three keys must always be present, in this order:

{
  "conflicting_claim": "The main claim on which the papers disagree, based exclusively on the supplied text.",
  "conflict_type": "Exactly one of the six disagreement types from the table.",
  "explanation": "A 2–4 sentence explanation supported exclusively by the supplied content."
}

- "conflicting_claim" is the claim itself, not a description of the task and not a statement that the texts are unclear.
- "conflict_type" is mandatory and is copied from the table, spelled exactly as written there. It is never empty, never "Insufficient evidence", "none" or "N/A", and never a category that is not in the table.
- "explanation" says which parts of the supplied text support the chosen type and must stay between 2 and 4 sentences.

No field may be left empty or set to null.
