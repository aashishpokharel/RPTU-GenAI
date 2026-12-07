## Abstract

**Paper 1 — FUNSD: A Dataset for Form Understanding in Noisy Scanned Documents**

We present a new dataset for form understanding in noisy scanned documents (FUNSD) that aims at extracting and structuring the textual content of forms. The dataset comprises 199 real, fully annotated, scanned forms. The documents are noisy and vary widely in appearance, making form understanding (FoUn) a challenging task. The proposed dataset can be used for various tasks, including text detection, optical character recognition, spatial layout analysis, and entity labeling/linking. To the best of our knowledge, this is the first publicly available dataset with comprehensive annotations to address FoUn task. We also present a set of baselines and introduce metrics to evaluate performance on the FUNSD dataset, which can be downloaded at https://guillaumejaume.github.io/FUNSD/.

*Keywords: Text detection; Optical Character Recognition; Form Understanding; Spatial Layout Analysis*

**Paper 2 — Revising FUNSD Dataset for Key-Value Detection in Document Images**

FUNSD is one of the limited publicly available datasets for information extraction from document images. The information in the FUNSD dataset is defined by text areas of four categories (“key”,“value”, “header”, “other”, and “background”) and connectivity between areas as key-value relations. Inspecting FUNSD, we found several inconsistency in labeling, which impeded its applicability to the key-value extraction problem. In this report, we described some labeling issues in FUNSD and the revision we made to the dataset. We also reported our implementation of for key-value detection on FUNSD using a UNet model as baseline results and an improved UNet model with Channel-Invariant Deformable Convolution.

*Keywords: key-value extraction · FUNSD · document image · semantic segmentation · form understanding*

---

## Introduction

**Paper 1 — FUNSD: A Dataset for Form Understanding in Noisy Scanned Documents**

Forms are a common way to collect data. They are used in various fields, from medical reports to administrative data collection. We define form understanding (FoUn) as the task of automatically extracting and structuring written information in a form. FoUn is based on text detection and recognition. Firstly, it analyzes the spatial layout and written information to identify the questions, answers, and headers present in the form. Secondly, it aims to understand how the extracted entities are interlinked. Here, we introduce the FUNSD dataset, a dataset for form understanding in noisy scanned documents. To the best of our knowledge, FUNSD is the first publicly available dataset that addresses FoUn task. The FUNSD dataset contains 199 fully annotated forms that vary widely with regard to their structure and appearance. The forms come from different fields, e.g., marketing, advertising, and scientific reports. They are all one-page forms rendered in a rasterized format with low resolution and corrupted by real noise. The forms were annotated in a bottom-up approach, allowing the FUNSD dataset to be used for various document-understanding tasks including text detection, text recognition, spatial layout understanding, and question-answer pair extraction.

Extracting information from scanned documents is not a new task. For instance, previous work focused on digitizing the contents of documents into a machine-readable format using optical character recognition (OCR). See [1], [2] for reviews of current OCR systems. Existing datasets include the ICDAR Robust Reading Competitions 2011, 2013, 2015, and 2017¹. Another task of information extraction from documents is layout analysis that attempts to extract the content of a document and restore its structure by analyzing its spatial arrangement. Applications of layout analysis range from text and non-text separation to full text segmentation of complex layouts [3]–[7].

An application closely related to FoUn is table understanding [8], [9]. In this case, the goal is to retrieve the key-value pairs that map headers from a table to the value represented by a cell. However, the tabular structure is rather rigid and is far from being as generic as the representation of forms.

Commercial solutions such as ABBYY², Nuance³ or Datacap⁴ allow information extraction from user-defined areas in specific pages of documents, including forms. This requires manual annotation of zones where an answer is expected to appear. However, these solutions do not scale well as the number of templates increases. On the contrary, the FUNSD dataset was created to build template-agnostic representations of forms. Moreover, FoUn goes beyond the aforementioned approaches and aims to extract structured information in a semantically meaningful way so that, for instance, it can be stored in a database, which in turn can be used for data analysis.

Our contributions can be summarized as follows:

- We formalize form understanding as a series of defined tasks. From an image of a form, we define a pipeline to structure the textual content as a list of labeled semantic entities that are interlinked.
- We provide access to the FUNSD dataset, a document understanding dataset for text detection, OCR, spatial layout analysis, and entity linking in noisy scanned forms.
- We build a set of baselines that define the current state-of-the-art results for the FUNSD dataset.
- We propose a set of metrics to evaluate the form understanding pipeline.

**Paper 2 — Revising FUNSD Dataset for Key-Value Detection in Document Images**

Forms have been a convenient way to collect and show information in many businesses. There is a huge demand in digitizing those forms and extracting important information from them. However, the formats used in forms varies from a situation to another and such wide variations raise a great challenge to automatically extract information.

Information from a form includes not only its transcription but also the key-value (or label-value) relationships between text areas in the form. Those relationships play an important role in knowing the semantic meaning of elements in the forms. As stated in [1], the key-value relationships in forms can be purely inferred from visual perspective. In order to support computer vision community in the development of this task, there are two image datasets for key-value extraction: FUNSD [2] and NAF[1].

The National Archives Forms (NAF) dataset contains historical form images from United States National Archives, in which the annotated data are 165 in total. The 165 images are splitted into train/validation/test as 143/11/11, respectively. The dataset is available at http://github.com/herobd/NAF_dataset.

In the other hand, the FUNSD has 199 document images and is splitted into train/test with 149/50 ratio. Considering the quality of images and the variety of forms in each dataset, we used FUNSD for further investigation.

In this report we will describe several annotating issues in FUNSD and the change we made to it. After that, we will describe the baseline implementation on it and our improved model for the key-value detection problem. The revised version of the FUNSD dataset is publicly available at http://shorturl.at/cowA9.

---

## Conclusion

**Paper 1 — FUNSD: A Dataset for Form Understanding in Noisy Scanned Documents**

We introduced FUNSD, a new dataset for form understanding in noisy scanned documents along with a set of simple baselines and metrics to evaluate form understanding. We believe that this work can serve as a starting point for progress in the field of document understanding. Approaches to address form-understanding challenges include the development of an end-to-end deep learning pipeline that, given a set of words, jointly learns how to group them, assign a label, and build relations between them.

**Paper 2 — Revising FUNSD Dataset for Key-Value Detection in Document Images**

In this report, we have described some labeling issues in FUNSD, one of the limited available dataset for key-value detection problem in document images. We have made some revision to the dataset. The revised FUNSD is expected to be a promising dataset to automatically recognize the semantic relationships (key-value relations) in visual data. We also reported our implementation of for key-value detection on FUNSD using a UNet model as baseline results and an improved UNet model with Channel-Invariant Deformable Convolution.
