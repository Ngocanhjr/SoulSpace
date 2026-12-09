package ctu.soulspace.classification;

import ctu.soulspace.constants.ErrorCode;
import ctu.soulspace.exception.AppException;

import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public record TopicPrediction(
        String modelId,
        String modelVersion,
        Double threshold,
        Map<String, Double> probabilities,
        List<String> selected,
        Double inferenceMs) {
    public static final Set<String> LABELS =
            Set.of(
                    "hoc_tap",
                    "cong_viec",
                    "tinh_cam",
                    "gia_dinh",
                    "suc_khoe",
                    "cuoc_song",
                    "tai_chinh",
                    "cong_nghe",
                    "giai_tri",
                    "the_thao",
                    "du_lich",
                    "am_thuc",
                    "lam_dep",
                    "mua_sam",
                    "xa_hoi");

    TopicPrediction checked(String id, String version, double configuredThreshold) {
        if (!id.equals(modelId)
                || !version.equals(modelVersion)
                || threshold == null
                || !inUnitInterval(threshold)
                || threshold != configuredThreshold
                || inferenceMs == null
                || !Double.isFinite(inferenceMs)
                || inferenceMs < 0
                || probabilities == null
                || !LABELS.equals(probabilities.keySet())
                || selected == null
                || new HashSet<>(selected).size() != selected.size()
                || selected.stream().anyMatch(label -> label == null || !LABELS.contains(label)))
            throw new AppException(ErrorCode.TOPIC_MODEL_ERROR);
        for (var entry : probabilities.entrySet()) {
            if (!inUnitInterval(entry.getValue())
                    || selected.contains(entry.getKey()) != (entry.getValue() >= threshold))
                throw new AppException(ErrorCode.TOPIC_MODEL_ERROR);
        }
        return this;
    }

    static boolean inUnitInterval(Double value) {
        return value != null && value >= 0 && value <= 1;
    }
}
