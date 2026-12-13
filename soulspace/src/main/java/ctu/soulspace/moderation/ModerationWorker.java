package ctu.soulspace.moderation;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class ModerationWorker {
    private static final Logger log = LoggerFactory.getLogger(ModerationWorker.class);
    private final ModerationService moderation;

    public ModerationWorker(ModerationService moderation) {
        this.moderation = moderation;
    }

    @Scheduled(fixedDelayString = "${soulspace.moderation.worker-delay-ms:15000}")
    public void scanPending() {
        try {
            int count = moderation.processPendingBatch();
            if (count > 0) {
                log.info("event=moderation_worker_processed count={}", count);
            }
        } catch (RuntimeException ex) {
            log.debug("Moderation worker skipped: {}", ex.getMessage());
        }
    }
}
