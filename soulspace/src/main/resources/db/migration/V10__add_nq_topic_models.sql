-- Expand allowed topic classification model IDs to include the 3 trained models
-- (PhoBERT-base-v2, BiLSTM 2-layer, TextCNN-1D) and default to PhoBERT-base-v2 when unset.
ALTER TABLE public.topic_model_config
    DROP CONSTRAINT IF EXISTS topic_model_config_model_id_check;

ALTER TABLE public.topic_model_config
    ADD CONSTRAINT topic_model_config_model_id_check
    CHECK (model_id IN (
        'phobert_base_v2',
        'bilstm_2layer',
        'textcnn_1d',
        'bilstm',
        'phobert_large',
        'visobert',
        'xlm_roberta'
    ));

UPDATE public.topic_model_config
SET model_id = 'phobert_base_v2',
    model_version = 'epoch-05-ddc2d1b9',
    threshold = 0.45,
    activated_at = now()
WHERE singleton AND model_id IS NULL;
