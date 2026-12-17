package ctu.soulspace.moderation;

import ctu.soulspace.admin.AdminActivity;
import ctu.soulspace.constants.ErrorCode;
import ctu.soulspace.exception.AppException;
import java.util.Map;
import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.DeleteMapping;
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
        return ok(client.models());
    }

    @PostMapping("/models/import")
    public ResponseEntity<Map<String, Object>> importModel(
            @RequestBody ImportInput input, Authentication auth) {
        if (input == null || input.repo() == null || input.repo().isBlank()) {
            throw new AppException(ErrorCode.VALIDATION_FAILED);
        }
        return ok(
                activity.track(
                        auth.getName(),
                        "IMPORT_MODERATION_MODEL",
                        input.repo().trim(),
                        () -> client.importModel(input.repo().trim(), input.name())));
    }

    @DeleteMapping("/models/{modelId}")
    public ResponseEntity<Map<String, Object>> deleteModel(
            @PathVariable String modelId, Authentication auth) {
        return ok(
                activity.track(
                        auth.getName(),
                        "DELETE_MODERATION_MODEL",
                        modelId,
                        () -> client.deleteModel(modelId)));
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

    private <T> ResponseEntity<T> ok(T body) {
        return ResponseEntity.ok().header("Cache-Control", "no-store").body(body);
    }

    public record ReviewInput(String decision, Integer finalLabel, String note) {}

    public record ActivateInput(String modelId, String sensitivity) {}

    public record SensitivityInput(String sensitivity) {}

    public record PredictInput(String text) {}

    public record ImportInput(String repo, String name) {}
}
