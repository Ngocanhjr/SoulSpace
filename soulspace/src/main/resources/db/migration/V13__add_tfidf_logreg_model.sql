-- Allow TF-IDF + Logistic Regression topic classification model in topic_model_config.
ALTER TABLE public.topic_model_config
    DROP CONSTRAINT IF EXISTS topic_model_config_model_id_check;

ALTER TABLE public.topic_model_config
    ADD CONSTRAINT topic_model_config_model_id_check
    CHECK (model_id IN (
        'phobert_base_v2',
        'bilstm_2layer',
        'textcnn_1d',
        'tfidf_logreg',
        'bilstm',
        'phobert_large',
        'visobert',
        'xlm_roberta'
    ));
