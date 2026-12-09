package ctu.soulspace.classification;

import ctu.soulspace.constants.ErrorCode;
import ctu.soulspace.exception.AppException;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

import java.util.concurrent.atomic.AtomicBoolean;

@Component
@ConditionalOnProperty(name = "topic.worker.enabled", havingValue = "true", matchIfMissing = true)
public class TopicClassificationWorker {
    private static final Logger log = LoggerFactory.getLogger(TopicClassificationWorker.class);
    private final TopicJobs jobs;
    private final TopicModels models;
    private final AtomicBoolean running = new AtomicBoolean();

    public TopicClassificationWorker(TopicJobs jobs, TopicModels models) {
        this.jobs = jobs;
        this.models = models;
    }

    // Keep long ML calls off the scheduler used by embedding and media cleanup.
    @Scheduled(fixedDelayString = "${topic.worker.delay-ms:2000}")
    public void poll() {
        if (!running.compareAndSet(false, true)) return;
        Thread.startVirtualThread(
                () -> {
                    try {
                        runNext();
                    } catch (RuntimeException error) {
                        log.warn("Topic queue poll failed ({})", error.getClass().getSimpleName());
                    } finally {
                        running.set(false);
                    }
                });
    }

    void runNext() {
        jobs.claim()
                .ifPresent(
                        job -> {
                            try {
                                jobs.finish(job, models.predict(job.content()));
                            } catch (RuntimeException error) {
                                boolean unavailable =
                                        error instanceof AppException app
                                                && app.getErrorCode()
                                                        == ErrorCode.SERVICE_UNAVAILABLE;
                                jobs.fail(job, unavailable);
                                log.warn(
                                        "Topic classification job {} deferred ({})",
                                        job.blogId(),
                                        error.getClass().getSimpleName());
                            }
                        });
    }
}
