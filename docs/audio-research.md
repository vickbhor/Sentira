# Model card — AURA research prototype

**Intended use:** Academic acoustic feature engineering, controlled replication and research demonstration. Not clinical screening, diagnosis, risk assessment or a substitute for qualified care.

**Population / data:** DAIC-WOZ English-language recorded interviews. 141 available training+development participants in the historical research work (107 train, 34 usable dev); one unavailable archive (440) documented. This is not an independent cohort of chatbot users.

**Model:** Frozen 88 eGeMAPSv02 feature vector (duration-weighted utterance aggregation) fed to SimpleImputer, StandardScaler and Logistic Regression, C=1.0. Model file: `models/research/phase3_full_egemaps_research_only.joblib`.

**Integrity:** SHA256 `b6ec392a55ee9178aad1e904e05f6e8c9463e45a229e483856ce9ec1bf779054`.

**Historical evidence:** Reproducing original transcript-selected processing passed for 141/141 train+dev. Selection-aware exploratory pooled ROC-AUC ~0.648 (different evaluation from Phase 7F). No independently validated final-test accuracy. Original data class/provenance checks remain important.

**7F robustness:** 95 selected participants, 10 random ~300s distributed samples; full-session AUC .7168, repeated-sample mean AUC .6892 (range .6338–.7273), 31/95 participants flip at least once. CI for sample-minus-full AUC: [-.1215, .0474]. Cannot claim equivalence or stable individual predictions. 7E had 99 and sample identity match was not verified.

**Known issues:** Data set size and class imbalance; English vs Hindi/Hinglish shift; original transcript-selected audio vs VAD microphone audio; microphone device/noise/gain; short-recording instability; confound and subgroup uncertainty; absence of final independent test and external clinical validation.

**Safety-by-design:** App never exposes individual historical model scores. Quality and speech-activity measurements are engineering outputs, not mental-health measures. The UI must never call a model score a depression probability. No recordings permanently stored by this app. Do not publish DAIC-WOZ recordings or model artifact before confirming applicable rights.

**What counts as future completed work:** Obtain authorized untouched evaluation data, pre-register a single frozen protocol, run one independent evaluation, and independently assess new-microphone preprocessing, speaker segmentation, consent/privacy and integration with the wider conversational support system.
