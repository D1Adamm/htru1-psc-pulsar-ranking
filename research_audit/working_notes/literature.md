# Literature verification notes (related work)

Compiled 2026-12-13 for the CSS 486 paper. **Every entry under "Verified" was checked against at least one primary
record**: the arXiv abstract page, the publisher or DOI metadata from the Crossref API, the journal's own page, or the
dataset landing page. Where I opened the full text (ar5iv), the notes say so. Claims about what a paper *did* come
from the abstract unless marked "(full text)". Nothing here was written from memory alone.

Verification method: WebSearch → arXiv abstract / ar5iv full text → `api.crossref.org/works/<DOI>` for title, authors,
venue, volume, pages and year (DataCite for the Zenodo DOI; the UCI landing page for the HTRU2 DOI). Every journal
and proceedings DOI listed below resolved in Crossref with matching title, first author, volume and pages. The
JMLR papers (Cawley & Talbot; Ojala & Garriga) were checked on jmlr.org. They have no Crossref DOI.

Legend for relevance: **[S]** supports our framing or method · **[W]** weakens or narrows a novelty claim ·
**[C]** citation for a fact, tool or dataset.

---

## 1. Pulsar candidate classification with ML

### 1.1 Eatough et al. 2010 — first ANN for pulsar candidates
Eatough, R. P., Molkenthin, N., Kramer, M., Noutsos, A., Keith, M. J., Stappers, B. W., & Lyne, A. G. (2010).
*Selection of radio pulsar candidates using artificial neural networks.* MNRAS 407(4), 2443–2450.
DOI 10.1111/j.1365-2966.2010.17082.x · arXiv:1005.5068
- An ANN trained on hand-designed candidate scores, applied to reprocessed Parkes Multibeam Pulsar Survey (PMPS)
  data. It found PSR J1926+0739. Later papers (e.g. Wang Y.-C. 2019) call it the first ML approach to the problem.
- **[C]** The origin of ML candidate selection. No cross-survey test.

### 1.2 Bates et al. 2012 — HTRU VI, ANN in the HTRU pipeline
Bates, S. D., et al. (22 authors) (2012). *The High Time Resolution Universe Pulsar Survey – VI. An artificial neural
network and timing of 75 pulsars.* MNRAS 427(2), 1052–1065. DOI 10.1111/j.1365-2966.2012.22042.x · arXiv:1209.0793
- An ANN in the HTRU **mid-latitude** pipeline. It rejected over 99% of candidates and blindly detected 85% of pulsars.
  The authors suggest separate networks for different pulsar types, or a more representative training set.
- **[C]** HTRU-side ML. **[S]** It already notes that training-set representativeness limits performance.

### 1.3 Morello et al. 2014 — SPINN (source of the HTRU Medlat labelled set)
Morello, V., Barr, E. D., Bailes, M., Flynn, C. M., Keane, E. F., & van Straten, W. (2014). *SPINN: a straightforward
machine learning solution to the pulsar candidate selection problem.* MNRAS 443(2), 1651–1662.
DOI 10.1093/mnras/stu1188 · arXiv:1406.3627
- (full text) A single-hidden-layer ANN on **six hand-designed features**: log S/N; **intrinsic equivalent duty cycle**
  (equivalent width minus DM smearing, divided by period); log(period/DM); DM validity, tanh(DM − DM_min);
  time-domain persistence; and RMS distance between the folded profile and the sub-integrations. The paper says
  no curve fitting to DM curves was attempted. Data: HTRU intermediate-latitude ("medlat"), **1,196 observations of
  542 known pulsars** plus 90,000 random non-pulsars. Cross-validation was **5-fold, random over observations,
  repeated 20 times**. The text does not say whether detections of one pulsar were kept in the same fold.
- **[C]** Required citation for HTRU1 (see §2). **[W]** A duty-cycle feature is a standard pulsar feature, so our
  duty-cycle baseline is not new. **[S]** SPINN splits ~2.2 detections per pulsar at random, so its CV is exposed to
  the same-source leakage we found in our own splits. We can say the paper does not report source-grouped folds.
  We should not say its numbers are inflated: that has not been measured.

### 1.4 Zhu et al. 2014 — PICS (image-based; trained on PALFA, tested on GBNCC)
Zhu, W. W., Berndsen, A., Madsen, E. C., Tan, M., Stairs, I. H., Brazier, A., Lazarus, P., Lynch, R., Scholz, P.,
Stovall, K., Ransom, S. M., et al. (44 authors) (2014). *Searching for pulsars using image pattern recognition.*
ApJ 781(2), 117. DOI 10.1088/0004-637X/781/2/117 · arXiv:1309.0776
- (full text) PICS is a combination of SVM, ANN and CNN models over four diagnostic plots plus the DM curve. It
  was **trained on 3,756 labelled PALFA candidates** (Arecibo, 1.4 GHz) and **tested on 90,008 manually labelled
  GBNCC candidates** (GBT, 350 MHz). It ranked all 56 known pulsars, and 264 of 277 pulsar-related candidates, in
  the top 1%. The paper notes that the two surveys' RFI environments are expected to differ. It warns that surveys
  with longer integrations, scintillation or binary motion would need retraining. The paper does **not** mention the
  Pulsar Search Collaboratory. It says the GBNCC labels came from other human experts.
- **[W] Strongest prior art for cross-survey transfer.** It already shows that a classifier trained on one survey
  can work on GBNCC at 350 MHz. Do not claim cross-survey application of an image classifier to GBNCC is new.
  The differences we can claim are narrower: our source survey is HTRU (Parkes, 1.4 GHz) with a small 32×32
  2-channel CNN, and our labels are crowd-sourced PSC labels. Also, PICS's success on GBNCC is the opposite of our
  EXP-006 collapse, which is a contrast worth discussing.

### 1.5 Lee et al. 2013 — PEACE (heuristic ranking for GBNCC)
Lee, K. J., Stovall, K., Jenet, F. A., et al. (44 authors) (2013). *PEACE: pulsar evaluation algorithm for candidate
extraction – a software package for post-analysis processing of pulsar survey candidates.* MNRAS 433(1), 688–694.
DOI 10.1093/mnras/stt758 · arXiv:1305.0447
- (full text) A training-free linear score over six quality factors: S/N; topocentric period versus known RFI
  periods; **pulse width normalised by period (effectively a duty cycle)**; persistence in time; persistence in
  frequency; and pulse width relative to DM smearing. Evaluated on **GBNCC** candidates against pulsars that
  **ARCC students** (Arecibo Remote Command Center) found by eye, not PSC students: 68% in the top 0.17% and 100% in
  the top 3.7%. It helped find 47 pulsars across PALFA, GBNCC and HTRU-North.
- **[W]/[S]** Strong precedent that simple physical features (width/duty cycle, persistence) rank GBNCC candidates
  well. It supports our finding that duty cycle matches the CNN, but that finding is a confirmation, not a
  discovery. Cite PEACE whenever the duty-cycle baseline appears.

### 1.6 Lyon et al. 2016 — GH-VFDT, eight features, HTRU2 dataset
Lyon, R. J., Stappers, B. W., Cooper, S., Brooke, J. M., & Knowles, J. D. (2016). *Fifty years of pulsar candidate
selection: from simple filters to a new principled real-time classification approach.* MNRAS 459(1), 1104–1123.
DOI 10.1093/mnras/stw656 · arXiv:1603.05166
- (full text) Eight features: the mean, standard deviation, excess kurtosis and skewness of (a) the integrated
  profile and (b) the DM–S/N curve. The classifier is the Gaussian-Hellinger Very Fast Decision Tree (GH-VFDT), a
  streaming tree built for class imbalance. Datasets: "HTRU 1" (**their name for Morello's medlat set**, 91,192
  candidates, 1,196 pulsars), **HTRU 2** (17,898 candidates, 1,639 pulsars) and LOTAAS 1 (private). The features
  were designed to be "survey-independent", but the part of the text I read did not show a train-on-one-survey,
  test-on-another experiment (Section 6.3 was not read). The paper calls manual labelling subjective and error-prone.
- **[C]** Imbalance and streaming. **[W]** It already argues for survey-independent physical features.
  **Naming hazard:** Lyon's "HTRU 1" is the full 91k medlat set. Our HTRU1 is Scaife's 60k batched subset (§2).
  Define the term explicitly in the paper.
- HTRU2 dataset: Lyon, R. (2015). *HTRU2* [Dataset]. UCI Machine Learning Repository. DOI 10.24432/C5DK6R
  (donated 2017; the UCI page gives this citation). Its eight features are the profile and DM-curve statistics above.

### 1.7 Tan et al. 2018 — LOTAAS ensemble classifier
Tan, C. M., Lyon, R. J., Stappers, B. W., Cooper, S., Hessels, J. W. T., Kondratiev, V. I., Michilli, D., & Sanidas, S.
(2018). *Ensemble candidate classification for the LOTAAS pulsar survey.* MNRAS 474(4), 4571–4583.
DOI 10.1093/mnras/stx3047
- An ensemble of five decision trees for LOFAR. Recall rose 2.5% and wide-profile pulsars were handled better.
  The false-positive rate fell from 2.5% to 1.1% per pointing.
- **[C]** Low-frequency survey ML. A secondary search result says the paper discusses repeated detections of the
  same pulsar landing in several training subsets. I **could not open the full text** (I had no PDF text extractor),
  so that claim is **not verified**. Read §3 of the paper before citing it for leakage.

### 1.8 Guo et al. 2019 — DCGAN + L2-SVM
Guo, P., Duan, F., Wang, P., Yao, Y., Yin, Q., Xin, X., Li, D., Qian, L., Wang, S., Pan, Z., & Zhang, L. (2019).
*Pulsar candidate classification using generative adversary networks.* MNRAS 490(4), 5424–5439.
DOI 10.1093/mnras/stz2975 · preprint arXiv:1711.10339 (titled "Pulsar Candidate Identification with Artificial
Intelligence Techniques", 6 authors)
- A DCGAN generates samples and learns features. An L2-SVM classifies. The aim is class imbalance. The published
  abstract says only "two pulsar data sets". The preprint (full text) names them: **HTRU Medlat** (Morello's
  1,196 / 89,996 release, *not* Scaife's HTRU1 batched subset, which was released in 2019) and a self-collected
  **PMPS-26k**. Inputs are time-vs-phase and frequency-vs-phase images resized to 64×64 (48×48 for the PICS-style
  CNN baseline).
- **[C]** Precedent for using the same two image channels we use (sub-int and sub-band) from HTRU Medlat.
  **[W]** A two-channel FvP/TvP input is not new.

### 1.9 Wang, Y.-C. et al. 2019 — deep CNN on HTRU 1
Wang, Y., Li, M., Pan, Z., & Zheng, J. (2019). *Pulsar candidate classification with deep convolutional neural
networks.* Research in Astronomy and Astrophysics 19(9), 133. DOI 10.1088/1674-4527/19/9/133 · arXiv:1909.05301
- A deep CNN on sub-integration and sub-band plots of the "HTRU 1 dataset", with data augmentation for imbalance
  and visualisation of intermediate feature maps.
- **[C]/[W]** A near-identical setting to our HTRU stage (CNN on HTRU sub-band and sub-int images). Within-survey only.

### 1.10 Wang, H. et al. 2019 — PICS-ResNet for FAST
Wang, H., Zhu, W., Guo, P., Li, D., Feng, S., Yin, Q., Miao, C., Tao, Z., Pan, Z., Wang, P., Zheng, X., Deng, X., Liu,
Z., Xie, X., Yu, X., You, S., & Zhang, H. (2019). *Pulsar candidate selection using ensemble networks for FAST
drift-scan survey.* Sci. China Phys. Mech. Astron. 62(5), 959507. DOI 10.1007/s11433-018-9388-3 · arXiv:1903.06383
- PICS was "retrained and customized" for the FAST CRAFTS drift-scan survey, with a 15-layer ResNet replacing the
  CNNs. Over 96% of real pulsars landed in the top 1%. Labelled FAST data were released.
- **[S]** The authors retrained for a new telescope rather than transferring as-is, consistent with our finding that
  as-is transfer fails. The abstract does not quantify the transfer.

### 1.11 Lin, Li & Zeng 2020 — multi-input CNN (MICNN), HTRU and GBNCC
Lin, H., Li, X., & Zeng, Q. (2020). *Pulsar candidate sifting using multi-input convolution neural networks.*
ApJ 899(2), 104. DOI 10.3847/1538-4357/aba838 · arXiv:2007.14843
- (full text) A CNN takes four diagnostic plots as input, with augmentation and a three-stage curriculum that makes
  the class ratio progressively more imbalanced (the paper calls this "transfer learning"). Experiments on HTRU and
  on the **90,008 GBNCC candidates** (56 pulsars plus 221 harmonics, i.e. the PICS test set) were run **separately
  within each survey**. There is no cross-survey train/test.
- **[C]** Shows the GBNCC labelled set is a public benchmark. **[S]** Its "transfer learning" is not cross-survey,
  so cite it carefully.

### 1.12 Balakrishnan et al. 2021 — semi-supervised GAN, HTRU-S LowLat
Balakrishnan, V., Champion, D., Barr, E., Kramer, M., Sengar, R., & Bailes, M. (2021). *Pulsar candidate identification
using semi-supervised generative adversarial networks.* MNRAS 505(1), 1180–1194. DOI 10.1093/mnras/stab1308 ·
arXiv:2010.07457
- A semi-supervised GAN (SGAN) that uses unlabelled candidates. With 100 labelled and 5,000 unlabelled candidates it
  reached 94.9% accuracy, against 81.1% for a supervised baseline. With more labels it reached 99.2%. A new dataset
  of 84,691 labelled candidates from HTRU-S LowLat was released. The abstract calls labelled data "biased" and
  costly. A search snippet of the OUP page says the pulsar class includes harmonics and repeated detections of the
  same object (not checked against the full text).
- **[C]** Label scarcity and bias. **[S]** The repeated detections in pulsar classes are the precondition for our
  source-leakage finding.

### 1.13 Pang, Goseva-Popstojanova & McLaughlin 2020 — cross-survey transfer (single-pulse)
Pang, D., Goseva-Popstojanova, K., & McLaughlin, M. (2020). *Detection of radio pulsars in single-pulse searches within
and across surveys.* PASP 132(1015), 094502. DOI 10.1088/1538-3873/ab9f20
- Single-pulse candidates (SPEGID stage 2) from **GBTDrift** (GBT 350 MHz) and **PALFA-extended**. The study
  compares within-survey classifiers with **cross-survey** transfer using trAdaBoost (instance re-weighting) and
  fine-tuning of the upper layers of a network (SPEGnet). **Cross-survey performance dropped significantly without
  transfer learning.** Transfer helped most when target labels were few, cut false positives, and slightly lowered
  recall.
- **[W] The closest prior art for "classifiers degrade across surveys; adapt with target labels".** It covers
  single-pulse search, not folded periodicity candidates, and does not use source-grouped evaluation. Our EXP-006
  collapse and EXP-008 joint-training recovery are a periodicity-candidate analogue of its result, not a first
  observation of the effect.

### 1.14 Fu et al. 2025 — AI pulsar-search pipeline with simulation and fine-tuning
Fu, Q., Xue, M., Zhu, W., Bhat, N. D. R., Wu, K., Zhang, Z., Meyers, B. W., Tan, C. M., Yue, Y., Niu, J., Meng, L.,
Wu, Z., Fang, Z., Zhou, Y., & Jin, J. (2025). *Improving pulsar search efficiency in next-generation pulsar surveys with
artificial intelligence.* MNRAS 544(4), 4422–4433. DOI 10.1093/mnras/staf1952 · arXiv:2511.06711
- A deep-learning sifter for "snapshot" candidates, plus a pulsar-simulation script for benchmarking and
  fine-tuning. It was tested on FAST, GBT, MWA, Arecibo and Parkes data and claimed to generalise across telescopes.
  A secondary summary says it reports vulnerability to pulsar-like narrow-band RFI (not in the abstract; check the
  full text).
- **[W]** Recent precedent for **simulation/injection-based benchmarking** and multi-telescope testing. Our
  injection-recovery benchmark is not new as a method. Our specific finding (CNN weak on genuine pulses and
  sensitive to masking artefacts) is a different result.

### 1.15 Künkel, Thomas & Verbiest 2021 — NN pulsar detection on filterbank data
Künkel, L., Thomas, R. M., & Verbiest, J. P. W. (2021). *Detecting pulsars with neural networks: a proof of concept.*
MNRAS 506(1), 1111–1127. DOI 10.1093/mnras/stab1628 · arXiv:2106.04407
- A neural network does dedispersion and RFI filtering on raw data, combined with FFT and FFA. Trained with
  simulated pulsars injected into noise and tested on PALFA. **[C]** Background on injection-based training.

### 1.16 FRB / single-pulse classifiers, and explainability
- Agarwal, D., Aggarwal, K., Burke-Spolaor, S., Lorimer, D. R., & Garver-Daniels, N. (2020). *FETCH: A deep-learning
  based classifier for fast transient classification.* MNRAS 497(2), 1661–1674. DOI 10.1093/mnras/staa1856 ·
  arXiv:1902.06343 (v1 was titled "Towards deeper neural networks for Fast Radio Burst detection"). CNNs on
  frequency-time and DM-time images, trained on simulated FRBs plus real GBT RFI. The authors report that the
  models detect all FRBs above S/N 10 in ASKAP and Parkes data. **[S]** A cross-telescope claim backed by
  simulation-based training. FETCH's success is a useful contrast to ours.
- Connor, L., & van Leeuwen, J. (2018). *Applying deep learning to fast radio burst classification.* AJ 156(6), 256.
  DOI 10.3847/1538-3881/aae649 · arXiv:1803.03084. Trained separately for CHIME Pathfinder and Apertif. **[C]**
- Zhang, C., Wang, C., Hobbs, G., Russell, C. J., Li, D., Zhang, S.-B., Dai, S., Wu, J.-W., Pan, Z.-C., Zhu, W.-W.,
  Toomey, L., & Ren, Z.-Y. (2020). *Applying saliency-map analysis in searches for pulsars and fast radio bursts.*
  A&A 642, A26. DOI 10.1051/0004-6361/201937234 · arXiv:2005.11066. Saliency maps check that a transient classifier
  keys on the pulse rather than RFI. **[W]/[S]** Explainability for radio-transient classifiers exists, but it uses
  saliency, not shortcut *controls* (row-shuffled images, metadata-only models, masking interventions).

### 1.17 Recent cross-domain analogue (astronomy, shortcut and leakage audit) — unrefereed
Marinho, E. P. (2026). *Object-independent evaluation of small-data astronomical image classifiers: architecture,
representation, and acquisition shortcuts.* arXiv:2611.06484 (v1, 4 Nov 2026; no journal reference).
- 370 DSS objects in four classes, with object-grouped splits, masked-centre views and **metadata-only baselines
  (0.72–0.74 balanced accuracy)**. Concludes that high accuracy does not prove the model learned morphology.
- **[W]** The same audit logic (group by object, metadata baseline, masking) in optical astronomy, posted five weeks
  ago. Cite it as concurrent work. It is a single-author preprint, not peer-reviewed.

---

## 2. HTRU1 batched dataset and HTRU survey

### 2.1 HTRU1 Batched Dataset (the dataset we use)
Scaife, A. (2019). *HTRU1 Batched Dataset* (v1) [Data set]. Zenodo. DOI 10.5281/zenodo.3205409
(DataCite: creator Anna Scaife, University of Manchester, 2019; project page https://as595.github.io/HTRU1/).
- 60,000 32×32 images with **3 channels**: (0) period-correction/DM surface, (1) phase/sub-band, and
  (2) phase/sub-integration. Two classes, 50k train / 10k test, 1,194 pulsars. A CIFAR-10-style subset of the
  **HTRU Medlat training data** built for SPINN.
- **The dataset page and the Zenodo record both ask users to cite Morello et al. 2014 (§1.3) and Keith et al. 2010
  (§2.2).** Cite the Zenodo DOI too, as good practice for datasets.
- Note: we use channels 1 and 2, i.e. frequency-vs-phase and time-vs-phase.

### 2.2 HTRU survey paper
Keith, M. J., Jameson, A., van Straten, W., Bailes, M., Johnston, S., Kramer, M., et al. (16 authors) (2010).
*The High Time Resolution Universe Pulsar Survey – I. System configuration and initial discoveries.* MNRAS 409(2),
619–627. DOI 10.1111/j.1365-2966.2010.17325.x · arXiv:1006.5744. **[C]**

---

## 3. Surveys and resources

- **PSC programme:** Rosen, R., Heatherly, S. A., McLaughlin, M. A., Lynch, R., Kondratiev, V. I., Boyles, J. R.,
  Wilson, M. T., Lorimer, D. R., & Ransom, S. (2010). *The Pulsar Search Collaboratory.* Astronomy Education Review
  9(1), 010106. DOI 10.3847/AER2010004 · arXiv:1005.1060. An NRAO and WVU high-school programme where students search
  GBT data. **[C]**
- **PSC discoveries:** Rosen, R., Swiggum, J., McLaughlin, M. A., Lorimer, D. R., Yun, M., et al. (71 authors) (2013).
  *The Pulsar Search Collaboratory: discovery and timing of five new pulsars.* ApJ 768(1), 85.
  DOI 10.1088/0004-637X/768/1/85 · arXiv:1209.4108. Students searched about 300 h of GBT 350 MHz drift-scan data.
  **[C]** Shows PSC student labels have produced real discoveries.
- **PSC status:** Blumer, H., McLaughlin, M. A., Stewart, J., Williamson, K., Lorimer, D. R., Heatherly, S. A.,
  Swiggum, J. K., Lynch, R. S., Zabriskie, C., Lewandowska, N., Roy, A., & Au, S. (2020). *The Pulsar Search
  Collaboratory: current status and future prospects.* American Journal of Physics 88(1), 31–38.
  DOI 10.1119/10.0000032 · arXiv:1909.05104. Describes the programme and its educational evaluation. The abstract does
  not mention ML, AO327 or GBNCC. **[C]**
  - *Not verified:* a search snippet says each PSC plot is scored by five students. I did not confirm which document
    that comes from. Do not cite it without finding the source.
- **GBNCC I:** Stovall, K., Lynch, R. S., Ransom, S. M., et al. (32 authors) (2014). *The Green Bank Northern Celestial
  Cap Pulsar Survey. I. Survey description, data analysis, and initial results.* ApJ 791(1), 67.
  DOI 10.1088/0004-637X/791/1/67 · arXiv:1406.5214. GBT 350 MHz, GUPPI with 100 MHz and 4096 channels at 81.92 µs.
  **[C]**
- **GBNCC V:** McEwen, A. E., et al. (26 authors) (2020). *The Green Bank North Celestial Cap Pulsar Survey. V. Pulsar
  census and survey sensitivity.* ApJ 892(2), 76. DOI 10.3847/1538-4357/ab75e2 · arXiv:1909.11109. 670 pulsars
  detected (the preprint says 661; use the published number). Gives a 350 MHz period–width relation, W ∝ P^−0.27.
  **[C]/[S]** A physical basis for period confounding duty-cycle features.
- **AO327:** Deneva, J. S., Stovall, K., McLaughlin, M. A., Bates, S. D., Freire, P. C. C., Martinez, J. G., Jenet, F., &
  Bagchi, M. (2013). *Goals, strategies and first discoveries of AO327, the Arecibo all-sky 327 MHz drift pulsar
  survey.* ApJ 775(1), 51. DOI 10.1088/0004-637X/775/1/51 · arXiv:1307.8142 · ADS 2013ApJ...775...51D. **[C]**
  (Author list checked against Crossref.)
- **AO327 data release (optional):** Deneva, J. S., McLaughlin, M., Olszanski, T. E. E., Lewis, E. F., Pang, D.,
  Freire, P. C. C., Bagchi, M., & Stovall, K. (2024). *The AO327 Drift Survey catalog and data release of pulsar
  detections.* arXiv:2401.01947 (accepted to ApJ; I did not check the final volume and page). **[C]**
- **ATNF catalogue:** Manchester, R. N., Hobbs, G. B., Teoh, A., & Hobbs, M. (2005). *The Australia Telescope National
  Facility Pulsar Catalogue.* AJ 129(4), 1993–2006. DOI 10.1086/428488 · arXiv:astro-ph/0412641 ·
  ADS 2005AJ....129.1993M. The ATNF documentation asks users to cite it. Also cite the catalogue version used (v2.9.0
  per the README). **[C]**
- **PRESTO:** Ransom, S. M. (2001). *New search techniques for binary pulsars.* PhD thesis, Harvard University. This is
  the preferred citation in PRESTO's own citation metadata. Also: Ransom, S. (2011). *PRESTO: PulsaR Exploration and
  Search TOolkit.* Astrophysics Source Code Library, ascl:1107.017. **[C]** (The thesis title comes from the
  repository's CITATION metadata and the ASCL page, not from the thesis itself.)
- **Handbook:** Lorimer, D. R., & Kramer, M. (2005). *Handbook of Pulsar Astronomy.* Cambridge Observing Handbooks for
  Research Astronomers, vol. 4. Cambridge University Press. ISBN 978-0-521-82823-9 (hb). **[C]** For dispersion,
  duty cycle and folding basics.

---

## 4. ML evaluation reliability

| Ref | Citation | ID | Use in our paper |
|---|---|---|---|
| Geirhos et al. 2020 | Geirhos, R., Jacobsen, J.-H., Michaelis, C., Zemel, R., Brendel, W., Bethge, M., & Wichmann, F. A. *Shortcut learning in deep neural networks.* Nat. Mach. Intell. 2(11), 665–673 | DOI 10.1038/s42256-020-00257-z · arXiv:2004.07780 | Framing for masking-pattern and period shortcuts **[S]** |
| Lapuschkin et al. 2019 | Lapuschkin, S., Wäldchen, S., Binder, A., Montavon, G., Samek, W., & Müller, K.-R. *Unmasking Clever Hans predictors and assessing what machines really learn.* Nat. Commun. 10, 1096 | DOI 10.1038/s41467-019-08987-4 · arXiv:1902.10178 | "Clever Hans" framing **[S]** |
| Kaufman et al. 2012 | Kaufman, S., Rosset, S., Perlich, C., & Stitelman, O. *Leakage in data mining: formulation, detection, and avoidance.* ACM TKDD 6(4), Art. 15, 1–21 | DOI 10.1145/2382577.2382579 (KDD'11 version: 10.1145/2020408.2020496) | Definition of leakage **[S]** |
| Kapoor & Narayanan 2023 | Kapoor, S., & Narayanan, A. *Leakage and the reproducibility crisis in machine-learning-based science.* Patterns 4(9), 100804 | DOI 10.1016/j.patter.2023.100804 · arXiv:2207.07048 | Leakage taxonomy. Non-independence between train and test matches our source leakage **[S]** |
| Kapoor et al. 2024 | Kapoor, S., Cantrell, E. M., Peng, K., Pham, T. H., Bail, C. A., Gundersen, O. E., Hofman, J. M., … Narayanan, A. (19 authors). *REFORMS: Consensus-based recommendations for machine-learning-based science.* Sci. Adv. 10(18), eadk3452 | DOI 10.1126/sciadv.adk3452 | Reporting checklist. Supports our pre-specification **[S]** |
| Zech et al. 2018 | Zech, J. R., Badgeley, M. A., Liu, M., Costa, A. B., Titano, J. J., & Oermann, E. K. *Variable generalization performance of a deep learning model to detect pneumonia in chest radiographs: a cross-sectional study.* PLOS Med. 15(11), e1002683 | DOI 10.1371/journal.pmed.1002683 | Site and hospital confounding, and cross-site failure. Analogue of our survey and metadata confounding **[S]** |
| DeGrave et al. 2021 | DeGrave, A. J., Janizek, J. D., & Lee, S.-I. *AI for radiographic COVID-19 detection selects shortcuts over signal.* Nat. Mach. Intell. 3(7), 610–619 | DOI 10.1038/s42256-021-00338-7 | Dataset-source shortcuts, and that external validation reveals them **[S]** |
| Roberts et al. 2017 | Roberts, D. R., Bahn, V., Ciuti, S., Boyce, M. S., Elith, J., Guillera-Arroita, G., … Dormann, C. F. (14 authors). *Cross-validation strategies for data with temporal, spatial, hierarchical, or phylogenetic structure.* Ecography 40(8), 913–929 | DOI 10.1111/ecog.02881 | Justifies source-grouped (blocked) CV **[S]** |
| Quiñonero-Candela et al. 2009 | Quiñonero-Candela, J., Sugiyama, M., Schwaighofer, A., & Lawrence, N. D. (Eds.). *Dataset Shift in Machine Learning.* MIT Press | DOI 10.7551/mitpress/9780262170055.001.0001 (Crossref online date Dec 2008; print 2009) | Covariate and dataset shift **[C]** |
| Moreno-Torres et al. 2012 | Moreno-Torres, J. G., Raeder, T., Alaiz-Rodríguez, R., Chawla, N. V., & Herrera, F. *A unifying view on dataset shift in classification.* Pattern Recognit. 45(1), 521–530 | DOI 10.1016/j.patcog.2011.06.019 | Shift taxonomy **[C]** |
| Cawley & Talbot 2010 | Cawley, G. C., & Talbot, N. L. C. *On over-fitting in model selection and subsequent selection bias in performance evaluation.* JMLR 11, 2079–2107 | jmlr.org/papers/v11/cawley10a | Why reusing the same 2,746 rows across many runs invalidates claims **[S]** |
| Varma & Simon 2006 | Varma, S., & Simon, R. *Bias in error estimation when using cross-validation for model selection.* BMC Bioinformatics 7, 91 | DOI 10.1186/1471-2105-7-91 | Nested CV **[S]** |
| Ojala & Garriga 2010 | Ojala, M., & Garriga, G. C. *Permutation tests for studying classifier performance.* JMLR 11, 1833–1863 | jmlr.org/papers/v11/ojala10a | Label-permutation tests, plus a within-class feature-permutation test for whether a classifier uses feature dependencies. The closest formal analogue to our row-shuffled control (C1) **[S]** |
| DeLong et al. 1988 | DeLong, E. R., DeLong, D. M., & Clarke-Pearson, D. L. *Comparing the areas under two or more correlated receiver operating characteristic curves: a nonparametric approach.* Biometrics 44(3), 837–845 | DOI 10.2307/2531595 | Paired AUC comparison. It assumes independent cases, which source clustering violates, so a cluster bootstrap is preferable **[C]** |
| Field & Welsh 2007 | Field, C. A., & Welsh, A. H. *Bootstrapping clustered data.* JRSS-B 69(3), 369–390 | DOI 10.1111/j.1467-9868.2007.00593.x | Justifies resampling sources, not rows **[C]** |

---

## 5. Human–AI interaction and citizen science

- Parasuraman, R., & Manzey, D. H. (2010). *Complacency and bias in human use of automation: an attentional
  integration.* Human Factors 52(3), 381–410. DOI 10.1177/0018720810376055. **[S]** Canonical definition of
  automation bias.
- Goddard, K., Roudsari, A., & Wyatt, J. C. (2012). *Automation bias: a systematic review of frequency, effect
  mediators, and mitigators.* JAMIA 19(1), 121–127. DOI 10.1136/amiajnl-2011-000089. A review of 74 studies.
  Mitigators include training and where advice is placed on screen. **[S]** Relevant to how the extension
  displays scores.
- Bansal, G., Wu, T., Zhou, J., Fok, R., Nushi, B., Kamar, E., Ribeiro, M. T., & Weld, D. (2021). *Does the whole
  exceed its parts? The effect of AI explanations on complementary team performance.* CHI '21, 1–16.
  DOI 10.1145/3411764.3445717 · arXiv:2006.14779. Explanations raised acceptance of AI advice whether or not it was
  correct. **[S]** Warns against adding saliency overlays naively.
- Buçinca, Z., Malaya, M. B., & Gajos, K. Z. (2021). *To trust or to think: cognitive forcing functions can reduce
  overreliance on AI in AI-assisted decision-making.* Proc. ACM HCI 5(CSCW1), Art. 188, 1–21.
  DOI 10.1145/3449287 · arXiv:2102.09692. **[S]** Design idea: the reviewer labels first, then sees the score.
- Lai, V., & Tan, C. (2019). *On human predictions with explanations and predictions of machine learning models:
  a case study on deception detection.* FAT* '19, 29–38. DOI 10.1145/3287560.3287590 · arXiv:1811.07901. **[S]**
- Zevin, M., Coughlin, S., Bahaadini, S., et al. (18 authors) (2017). *Gravity Spy: integrating Advanced LIGO detector
  characterization, machine learning, and citizen science.* Class. Quantum Grav. 34(6), 064003.
  DOI 10.1088/1361-6382/aa5cea · arXiv:1611.04596. The paper discusses showing ML confidence to volunteers as a
  proposed design question. **[S]**
- Wright, D. E., Lintott, C. J., Smartt, S. J., Smith, K. W., Fortson, L., et al. (26 authors) (2017). *A transient
  search using combined human and machine classifications.* MNRAS 472(2), 1315–1323. DOI 10.1093/mnras/stx1812 ·
  arXiv:1707.05223. Supernova Hunters: combining volunteers with a CNN beat either alone. **[S]/[W]** Human plus
  machine combination in astronomy is established.
- Beck, M. R., Scarlata, C., Fortson, L. F., Lintott, C. J., Simmons, B. D., Galloway, M. A., Willett, K. W.,
  Dickinson, H., Masters, K. L., Marshall, P. J., & Wright, D. (2018). *Integrating human and machine intelligence in
  galaxy morphology classification tasks.* MNRAS 476(4), 5516–5534. DOI 10.1093/mnras/sty503 · arXiv:1802.08713.
  Galaxy Zoo 2: a decision engine routes work between volunteers and the machine, at least 8× faster. **[S]/[W]**

---

## 6. Physical features for pulsar candidates (summary)
- Duty cycle or width appears as a feature in **SPINN** (intrinsic equivalent duty cycle, §1.3) and **PEACE** (width
  normalised by period, §1.5). **Lyon 2016** uses profile and DM-curve moments instead (§1.6). The DM-curve shape is
  used by PICS (DM curve as an input, §1.4) and Lyon (DM-curve statistics). Our "DM-curve peak" baseline is in the
  same family.
- Pulse width scales with period at 350 MHz (McEwen 2020, W ∝ P^−0.27). Duty-cycle features are therefore partly
  confounded with period. This matters when classes sit in different period bands, as in our sample.

---

## Unverified / could not confirm
- **Tan et al. 2018 (LOTAAS), leakage discussion:** citation verified, but the claim that duplicate detections of one
  pulsar spread across training subsets comes only from a search snippet. The PDF downloaded, but I had no text
  extractor. Read the paper before citing it for leakage.
- **Balakrishnan 2021, "repeated detections of the same object" in the pulsar class:** from a search snippet of
  the OUP page, not from text I read. Probably correct, but check it.
- **Fu et al. 2025, vulnerability to narrow-band RFI:** from a secondary summary, not the abstract.
- **Lyon 2016 cross-survey classifier test:** the first 100k characters of the full text show none. Section 6.3 was
  not read. Do not claim either way.
- **"Each PSC plot scored by five students":** source document not identified.
- **Lyon (2017), "Fifty Years of Candidate Pulsar Selection – What next?" (arXiv:1710.03513):** seen in search results
  only. Venue not checked (probably IAU proceedings).
- **Devine et al. 2016 (arXiv:1603.09461), single-pulse ML:** seen in results only. Not verified.
- **Automation-bias studies specific to citizen-science astronomy:** searched for *"citizen science volunteers
  machine learning suggestions automation bias anchoring astronomy"* and found none. Gravity Spy describes the
  question as a plan, with no reported result.

---

## Novelty assessment (conservative)

Search terms used (WebSearch, 2026-12-13): "pulsar candidate classification transfer learning cross-survey
generalization domain adaptation" (extended mode); "pulsar candidate classification domain adaptation OR domain shift
different telescopes"; "pulsar candidate CNN trained on one telescope applied to another without retraining HTRU
GBNCC PALFA FAST"; "pulsar candidate classifier label noise mislabeled crowd-sourced labels"; "pulsar candidate
machine learning same pulsar multiple detections train test split leakage grouped cross-validation" (extended);
"shortcut learning OR explainability OR saliency pulsar candidate CNN radio transient"; "pulsar candidate
multi-class pulsar RFI noise three classes"; "Pulsar Search Collaboratory machine learning candidate classification
students labels"; "pulsar candidate classifier evaluation injected simulated pulsars recovery"; "citizen science
machine learning suggestions automation bias astronomy"; "deep learning astronomy classifier shortcut confounding
metadata shuffled control". I used only general web search, not a full ADS literature query, so the confidence
levels below are capped at **moderate**.

### A. Already studied: do not claim as new
1. **ML or CNN classification of folded pulsar candidates from FvP/TvP images**: Zhu 2014, Guo 2019, Wang Y.-C. 2019,
   Lin 2020, Balakrishnan 2021, and others. Using HTRU Medlat or HTRU 1 sub-band and sub-int images is standard.
2. **Applying a classifier trained on one survey to GBNCC**: Zhu 2014 (PALFA → GBNCC, successful).
3. **Cross-survey degradation and adaptation with target labels**: Pang et al. 2020 (single-pulse, GBTDrift ↔
   PALFA). Survey-specific retraining is routine (Wang H. 2019, Connor & van Leeuwen 2018). Fu 2025 reports
   multi-telescope tests.
4. **Simple physical features (duty cycle and width, persistence, DM-curve shape) for ranking**: SPINN, PEACE
   (on GBNCC), Lyon 2016. That such features rank candidates well is established.
5. **Simulation or injection benchmarking of ML sifters**: Fu 2025, Künkel 2021. FETCH trains on injected FRBs.
6. **Saliency or explainability for radio-transient classifiers**: Zhang et al. 2020.
7. **Human plus machine combination in astronomy citizen science**: Wright 2017, Beck 2018, Gravity Spy.
8. **Shortcut, leakage and confounding audits in general ML**: Geirhos, Lapuschkin, Zech, DeGrave, Kapoor &
   Narayanan. Also in astronomy images (Marinho 2026 preprint, concurrent).
9. **Class imbalance and label scarcity**: Lyon 2016, Guo 2019, Lin 2020, Balakrishnan 2021.

### B. Under-studied as far as I found (moderate to low confidence)
1. **Source-identity leakage in pulsar candidate benchmarks** (moderate confidence that no dedicated study exists).
   SPINN used random 5-fold CV over 1,196 detections of 542 pulsars, with no stated grouping (full text checked).
   Lin 2020 and others use random splits. I found no paper that quantifies how much grouping folds by catalogue-matched
   pulsar identity changes reported performance. Tan 2018 may discuss duplicates (unverified). **Framing:** "we found
   no prior quantification of …", not "never studied".
2. **Shortcut controls for pulsar candidate CNNs** (moderate): a row-shuffled-image control, metadata-only (P, DM)
   models to measure sample confounding, and masking-pattern interventions. Prior radio work uses saliency (Zhang 2020)
   or feature-map visualisation (Wang Y.-C. 2019), not controls of this kind. Closest concurrent analogue: Marinho 2026
   (optical, preprint). The formal basis for the shuffled control is Ojala & Garriga 2010.
3. **HTRU (Parkes, 1.4 GHz) → PSC AO327/GBNCC (300–350 MHz) transfer, with a negative result** (moderate). I found no
   paper on transfer from HTRU1 to AO327 or GBNCC. A negative transfer result that contrasts with PICS's positive one
   has some value, but it is an empirical case study, not a new method.
4. **Training on crowd-sourced PSC (high-school) labels, and its label-noise risk** (low to moderate). I found no
   paper training classifiers on PSC labels. PEACE benchmarks against ARCC student picks. Zhu's GBNCC labels are
   described as expert labels. Pulsar-specific label-noise studies were not found (Balakrishnan only says labels are
   "biased"). Low confidence: PSC-adjacent groups may have unpublished or conference work.
5. **Three-class pulsar/RFI/noise output for reviewers** (low confidence that it is new). Most papers are binary. I did
   not find a three-class folded-candidate classifier, but the search was shallow and many pipelines label RFI
   internally. Do not claim novelty. Present it as a design choice. Also note the period-band confound already
   recorded in CLAUDE.md.
6. **Automation bias of citizen-science reviewers shown ML pulsar scores** (moderate that it is unstudied in this
   domain). The HCI literature is mature (Parasuraman & Manzey, Goddard, Bansal, Buçinca). Gravity Spy names the
   question as a plan. The proposed human–AI study would apply known HCI methods to a new population. Its novelty is
   in the domain, not the method.

### C. Engineering, not science
- The Chrome extension, in-browser ONNX inference, preprocessing ports, and the UI or design system. These are
  valuable to PSC reviewers, but they are not research contributions unless evaluated with users (point B6).
- Reproducibility scaffolding (byte-identical metrics, protected checkpoints, pre-registered protocol) is **good
  practice** aligned with REFORMS. It strengthens credibility but is not a novelty claim.
- Resizing PSC arrays to 32×32 and channel alignment are implementation details.

### Suggested honest contribution statement (draft)
"An audited negative case study: a small HTRU-trained CNN transferred to PSC AO327 and GBNCC candidates. Under
source-independent evaluation, its apparent performance is explained by sample confounding and image-agnostic
cues (row-shuffled control, metadata, masking). Simple physical features (cf. SPINN, PEACE) match it. These results
inform how ML scores should and should not be shown to citizen-science reviewers."
