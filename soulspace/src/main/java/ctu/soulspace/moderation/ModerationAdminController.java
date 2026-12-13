package ctu.soulspace.moderation;

import ctu.soulspace.admin.AdminActivity;
import ctu.soulspace.constants.ErrorCode;
import ctu.soulspace.exception.AppException;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/v1/admin/moderation")
public class ModerationAdminController {
    private final ModerationService moderation;
    private final ModerationClient client;
    private final AdminActivity activity;

    public ModerationAdminController(
            ModerationService moderation, ModerationClient client, AdminActivity activity) {
        this.moderation = moderation;
        this.client = client;
        this.activity = activity;
    }

    @GetMapping("/stats")
    public ResponseEntity<ModerationService.ModerationStats> stats() {
        return ok(moderation.adminStats());
    }

    @GetMapping("/cases")
    public ResponseEntity<ModerationService.CasePage> cases(
            @RequestParam(defaultValue = "APPEALED") String status,
            @RequestParam(defaultValue = "ALL") String targetType,
            @RequestParam(required = false) Integer label,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size) {
        return ok(moderation.adminListCases(status, targetType, label, page, size));
    }

    @GetMapping("/cases/{id}")
    public ResponseEntity<ModerationService.CaseSummary> detail(@PathVariable UUID id) {
        return ok(moderation.getCase(id));
    }

    @PostMapping("/cases/{id}/review")
    public ResponseEntity<ModerationService.CaseSummary> review(
            @PathVariable UUID id, @RequestBody ReviewInput input, Authentication auth) {
        if (input == null || input.decision() == null) {
            throw new AppException(ErrorCode.VALIDATION_FAILED);
        }
        return ok(
                moderation.adminReviewCase(
                        auth.getName(), id, input.decision(), input.finalLabel(), input.note()));
    }

    @GetMapping("/models")
    public ResponseEntity<Map<String, Object>> models() {
        Map<String, Object> data = new HashMap<>(client.models());
        data.put("feedbackSamplesCount", moderation.adminStats().feedbackSamples());
        return ok(data);
    }

    @PostMapping("/models/activate")
    public ResponseEntity<Map<String, Object>> activate(
            @RequestBody ActivateInput input, Authentication auth) {
        if (input == null || input.modelId() == null || input.modelId().isBlank()) {
            throw new AppException(ErrorCode.VALIDATION_FAILED);
        }
        return ok(
                activity.track(
                        auth.getName(),
                        "ACTIVATE_MODERATION_MODEL",
                        input.modelId(),
                        () -> client.activate(input.modelId(), input.sensitivity())));
    }

    @PostMapping("/settings/sensitivity")
    public ResponseEntity<Map<String, Object>> sensitivity(
            @RequestBody SensitivityInput input, Authentication auth) {
        if (input == null || input.sensitivity() == null || input.sensitivity().isBlank()) {
            throw new AppException(ErrorCode.VALIDATION_FAILED);
        }
        return ok(
                activity.track(
                        auth.getName(),
                        "UPDATE_MODERATION_SENSITIVITY",
                        input.sensitivity(),
                        () -> client.setSensitivity(input.sensitivity())));
    }

    @PostMapping("/predict")
    public ResponseEntity<Map<String, Object>> predict(
            @RequestBody PredictInput input, Authentication auth) {
        if (input == null || input.text() == null || input.text().isBlank()) {
            throw new AppException(ErrorCode.VALIDATION_FAILED);
        }
        return ok(
                activity.track(
                        auth.getName(),
                        "TEST_MODERATION_PREDICTION",
                        null,
                        () -> client.predictAdmin(input.text())));
    }

    @PostMapping("/train")
    public ResponseEntity<Map<String, Object>> train(
            @RequestBody TrainInput input, Authentication auth) {
        String arch =
                input == null || input.architecture() == null || input.architecture().isBlank()
                        ? "visobert"
                        : input.architecture();
        String preset =
                input == null || input.trainingPreset() == null || input.trainingPreset().isBlank()
                        ? "STANDARD"
                        : input.trainingPreset();
        boolean useDefault = input == null || input.useDefaultDataset() == null || input.useDefaultDataset();
        boolean includeFeedback = input == null || input.includeFeedback() == null || input.includeFeedback();
        boolean autoActivate = input != null && Boolean.TRUE.equals(input.autoActivate());

        Map<String, Object> payload = new HashMap<>();
        payload.put("architecture", arch);
        payload.put("trainingPreset", preset);
        if (input != null && input.displayName() != null && !input.displayName().isBlank()) {
            payload.put("displayName", input.displayName().trim());
        }
        payload.put("useDefaultDataset", useDefault);
        payload.put(
                "feedbackSamples",
                includeFeedback ? moderation.feedbackSamplesForTraining() : List.of());
        if (input != null && input.extraCsv() != null && !input.extraCsv().isBlank()) {
            payload.put("extraCsv", input.extraCsv());
        }
        payload.put("autoActivate", autoActivate);

        return ok(
                activity.track(
                        auth.getName(),
                        "TRAIN_MODERATION_MODEL",
                        arch,
                        () -> client.startTraining(payload)));
    }

    @GetMapping("/train/jobs")
    public ResponseEntity<List<Map<String, Object>>> jobs() {
        return ok(client.trainingJobs());
    }

    @GetMapping("/train/jobs/{jobId}")
    public ResponseEntity<Map<String, Object>> job(@PathVariable String jobId) {
        return ok(client.trainingJob(jobId));
    }

    private <T> ResponseEntity<T> ok(T body) {
        return ResponseEntity.ok().header("Cache-Control", "no-store").body(body);
    }

    public record ReviewInput(String decision, Integer finalLabel, String note) {}

    public record ActivateInput(String modelId, String sensitivity) {}

    public record SensitivityInput(String sensitivity) {}

    public record PredictInput(String text) {}

    public record TrainInput(
            String architecture,
            String trainingPreset,
            String displayName,
            Boolean useDefaultDataset,
            Boolean includeFeedback,
            String extraCsv,
            Boolean autoActivate) {}
}
