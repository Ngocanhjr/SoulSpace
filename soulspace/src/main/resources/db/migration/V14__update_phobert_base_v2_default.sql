-- Sync default PhoBERT-base-v2 configuration to output-phoBert-improve epoch 5
-- (epoch-05-38ee55c4) with its default threshold 0.50 without mutating V10 checksum.
UPDATE public.topic_model_config
SET model_id = 'phobert_base_v2',
    model_version = 'epoch-05-38ee55c4',
    threshold = 0.50,
    activated_at = now()
WHERE singleton
  AND (
      model_id IS NULL
      OR (
          model_id = 'phobert_base_v2'
          AND (model_version = 'epoch-05-ddc2d1b9' OR threshold IS DISTINCT FROM 0.50)
      )
  );
