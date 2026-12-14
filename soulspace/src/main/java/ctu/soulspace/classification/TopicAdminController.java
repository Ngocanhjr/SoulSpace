package ctu.soulspace.classification;

import ctu.soulspace.admin.AdminActivity;
import ctu.soulspace.admin.AdminContent;
import ctu.soulspace.constants.ErrorCode;
import ctu.soulspace.exception.AppException;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;
import java.security.Principal;

@RestController
@RequestMapping("/api/v1/admin/topic-classification")
public class TopicAdminController {
    private final TopicModels models;
    private final TopicJobs jobs;
    private final AdminActivity activity;
    private final AdminContent content;
    private final TopicUserService topicUsers;

    TopicAdminController(
            TopicModels models,
            TopicJobs jobs,
            AdminActivity activity,
            AdminContent content,
            TopicUserService topicUsers) {
        this.models = models;
        this.jobs = jobs;
        this.activity = activity;
        this.content = content;
        this.topicUsers = topicUsers;
    }

    public record Apply(String modelId, boolean reclassify) {}

    public record Text(String text) {}

    public record Reclassify(String scope, UUID blogId) {}

    @GetMapping("/models")
    public List<TopicModel> models() {
        return models.models();
    }

    @GetMapping("/models/active")
    public TopicModel active() {
        return models.active();
    }

    @PostMapping("/models/activate")
    public TopicModel activate(@RequestBody Apply request, Principal actor) {
        String target = TopicModels.IDS.contains(Objects.toString(request.modelId(), ""))
                ? request.modelId() : null;
        return activity.track(actor.getName(), "ACTIVATE_MODEL", target,
                () -> models.activate(request.modelId(), request.reclassify()));
    }

    @PostMapping("/predict")
    public TopicPrediction predict(@RequestBody Text request, Principal actor) {
        return activity.track(actor.getName(), "TEST_PREDICTION", null, () -> models.predict(request.text()));
    }

    @GetMapping("/jobs")
    public Map<String, Long> counts() {
        return jobs.counts();
    }

    @GetMapping("/live-results")
    public AdminContent.LiveResults liveResults(
            @RequestParam(defaultValue = "20") int limit,
            @RequestParam(defaultValue = "all") String range) {
        return content.liveResults(limit, range);
    }

    @GetMapping("/feedback-summary")
    public TopicUserService.FeedbackSummary feedbackSummary() {
        return topicUsers.adminFeedbackSummary();
    }

    @PostMapping("/jobs/reclassify")
    public Map<String, Integer> reclassify(@RequestBody Reclassify request, Principal actor) {
        if (request.scope() == null
                || !Set.of("ONE", "ALL", "FAILED", "UNCLASSIFIED").contains(request.scope())
                || "ONE".equals(request.scope()) != (request.blogId() != null))
            throw new AppException(ErrorCode.VALIDATION_FAILED);
        if (request.blogId() != null) {
            return activity.track(actor.getName(), "RECLASSIFY_POST", request.blogId().toString(),
                    () -> Map.of("queued", content.reclassify(request.blogId()), "restored", 0));
        }
        return activity.track(actor.getName(), "RECLASSIFY_JOBS", request.scope(),
                () -> {
                    var result = jobs.requeueWithStats(request.scope(), request.blogId());
                    return Map.of("queued", result.queued(), "restored", result.restored());
                });
    }
}
