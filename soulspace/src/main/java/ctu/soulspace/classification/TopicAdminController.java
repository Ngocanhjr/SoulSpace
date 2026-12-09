package ctu.soulspace.classification;

import ctu.soulspace.constants.ErrorCode;
import ctu.soulspace.exception.AppException;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

@RestController
@RequestMapping("/api/v1/admin/topic-classification")
public class TopicAdminController {
    private final TopicModels models;
    private final TopicJobs jobs;

    TopicAdminController(TopicModels models, TopicJobs jobs) {
        this.models = models;
        this.jobs = jobs;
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
    public TopicModel activate(@RequestBody Apply request) {
        return models.activate(request.modelId(), request.reclassify());
    }

    @PostMapping("/predict")
    public TopicPrediction predict(@RequestBody Text request) {
        return models.predict(request.text());
    }

    @GetMapping("/jobs")
    public Map<String, Long> counts() {
        return jobs.counts();
    }

    @PostMapping("/jobs/reclassify")
    public Map<String, Integer> reclassify(@RequestBody Reclassify request) {
        if (request.scope() == null
                || !Set.of("ONE", "ALL", "FAILED", "UNCLASSIFIED").contains(request.scope())
                || "ONE".equals(request.scope()) != (request.blogId() != null))
            throw new AppException(ErrorCode.VALIDATION_FAILED);
        return Map.of("queued", jobs.requeue(request.scope(), request.blogId()));
    }
}
