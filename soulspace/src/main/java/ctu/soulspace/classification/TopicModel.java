package ctu.soulspace.classification;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

import java.time.Instant;

@JsonIgnoreProperties(ignoreUnknown = true)
public record TopicModel(
        String id,
        String name,
        String version,
        String architecture,
        String status,
        Double threshold,
        Instant activatedAt,
        boolean artifactsReady,
        String detail) {
    TopicModel withStatus(String state, Instant when) {
        return new TopicModel(
                id, name, version, architecture, state, threshold, when, artifactsReady, detail);
    }
}
