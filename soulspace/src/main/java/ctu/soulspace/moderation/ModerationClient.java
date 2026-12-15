package ctu.soulspace.moderation;

import ctu.soulspace.constants.ErrorCode;
import ctu.soulspace.exception.AppException;
import java.net.http.HttpClient;
import java.time.Duration;
import java.util.Map;
import java.util.Optional;
import java.util.function.Supplier;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClientResponseException;

@Component
public class ModerationClient {
    private static final Logger log = LoggerFactory.getLogger(ModerationClient.class);
    private final RestClient fastHttp;
    private final RestClient adminHttp;

    public ModerationClient(
            @Value("${soulspace.moderation.url:http://127.0.0.1:8012}") String url) {
        var fastFactory =
                new JdkClientHttpRequestFactory(
                        HttpClient.newBuilder()
                                .version(HttpClient.Version.HTTP_1_1)
                                .connectTimeout(Duration.ofSeconds(3))
                                .build());
        fastFactory.setReadTimeout(Duration.ofSeconds(8));
        this.fastHttp = RestClient.builder().baseUrl(url).requestFactory(fastFactory).build();

        var adminFactory =
                new JdkClientHttpRequestFactory(
                        HttpClient.newBuilder()
                                .version(HttpClient.Version.HTTP_1_1)
                                .connectTimeout(Duration.ofSeconds(5))
                                .build());
        adminFactory.setReadTimeout(Duration.ofMinutes(10));
        this.adminHttp = RestClient.builder().baseUrl(url).requestFactory(adminFactory).build();
    }

    public Optional<Prediction> predictFast(String text) {
        try {
            Prediction result =
                    fastHttp.post()
                            .uri("/predict")
                            .body(Map.of("text", text))
                            .retrieve()
                            .body(Prediction.class);
            return Optional.ofNullable(result);
        } catch (RestClientException ex) {
            log.debug("Moderation fast predict unavailable: {}", ex.getMessage());
            return Optional.empty();
        }
    }

    public Map<String, Object> predictAdmin(String text) {
        return call(
                () ->
                        adminHttp.post()
                                .uri("/predict")
                                .body(Map.of("text", text))
                                .retrieve()
                                .body(new ParameterizedTypeReference<>() {}));
    }

    public Map<String, Object> models() {
        return call(
                () ->
                        adminHttp.get()
                                .uri("/models")
                                .retrieve()
                                .body(new ParameterizedTypeReference<>() {}));
    }

    public Map<String, Object> activate(String modelId, String sensitivity) {
        Map<String, Object> body =
                sensitivity == null
                        ? Map.of("modelId", modelId)
                        : Map.of("modelId", modelId, "sensitivity", sensitivity);
        return call(
                () ->
                        adminHttp.post()
                                .uri("/models/activate")
                                .body(body)
                                .retrieve()
                                .body(new ParameterizedTypeReference<>() {}));
    }

    public Map<String, Object> setSensitivity(String sensitivity) {
        return call(
                () ->
                        adminHttp.post()
                                .uri("/settings/sensitivity")
                                .body(Map.of("sensitivity", sensitivity))
                                .retrieve()
                                .body(new ParameterizedTypeReference<>() {}));
    }

    public Map<String, Object> importModel(String repo, String name) {
        Map<String, Object> body =
                name == null || name.isBlank()
                        ? Map.of("repo", repo)
                        : Map.of("repo", repo, "name", name);
        return call(
                () ->
                        adminHttp.post()
                                .uri("/models/import")
                                .body(body)
                                .retrieve()
                                .body(new ParameterizedTypeReference<>() {}));
    }

    public Map<String, Object> deleteModel(String modelId) {
        return call(
                () ->
                        adminHttp.delete()
                                .uri("/models/{id}", modelId)
                                .retrieve()
                                .body(new ParameterizedTypeReference<>() {}));
    }

    private <T> T call(Supplier<T> op) {
        try {
            return op.get();
        } catch (RestClientResponseException ex) {
            int status = ex.getStatusCode().value();
            if (status == 503 || status == 409) {
                throw new AppException(ErrorCode.SERVICE_UNAVAILABLE);
            }
            if (status == 400 || status == 422) {
                throw new AppException(
                        ErrorCode.VALIDATION_FAILED, Map.of("detail", ex.getResponseBodyAsString()));
            }
            throw new AppException(ErrorCode.TOPIC_MODEL_ERROR);
        } catch (ResourceAccessException offline) {
            throw new AppException(ErrorCode.SERVICE_UNAVAILABLE);
        } catch (RestClientException ex) {
            throw new AppException(ErrorCode.TOPIC_MODEL_ERROR);
        }
    }

    public record Prediction(
            String modelId,
            String modelName,
            String modelVersion,
            int label,
            String labelName,
            double confidence,
            Map<String, Double> probabilities,
            double inferenceMs,
            String sensitivity) {}
}
