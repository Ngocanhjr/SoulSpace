package ctu.soulspace.classification;

import ctu.soulspace.constants.ErrorCode;
import ctu.soulspace.exception.AppException;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClientResponseException;

import java.net.http.HttpClient;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.function.Supplier;

@Component
class TopicClient {
    private final RestClient http;

    TopicClient(@Value("${soulspace.topic.url:http://127.0.0.1:8011}") String url) {
        var factory =
                new JdkClientHttpRequestFactory(
                        HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(3)).build());
        factory.setReadTimeout(Duration.ofMinutes(3));
        http = RestClient.builder().baseUrl(url).requestFactory(factory).build();
    }

    List<TopicModel> models() {
        var items = call(() -> http.get().uri("/models").retrieve().body(TopicModel[].class));
        if (items == null) throw new AppException(ErrorCode.TOPIC_MODEL_ERROR);
        return List.of(items);
    }

    TopicModel active() {
        return call(() -> http.get().uri("/models/active").retrieve().body(TopicModel.class));
    }

    TopicModel activate(String id, String version) {
        var body =
                version == null
                        ? Map.of("modelId", id)
                        : Map.of("modelId", id, "expectedVersion", version);
        var model =
                call(
                        () ->
                                http.post()
                                        .uri("/models/activate")
                                        .body(body)
                                        .retrieve()
                                        .body(TopicModel.class));
        if (model == null
                || !id.equals(model.id())
                || !"ACTIVE".equals(model.status())
                || model.version() == null
                || model.version().isBlank()
                || version != null && !version.equals(model.version())
                || !TopicPrediction.inUnitInterval(model.threshold()))
            throw new AppException(ErrorCode.TOPIC_MODEL_ERROR);
        return model;
    }

    TopicPrediction predict(String text, String id, String version) {
        return call(
                () ->
                        http.post()
                                .uri("/predict/topics")
                                .body(Map.of("text", text, "modelId", id, "modelVersion", version))
                                .retrieve()
                                .body(TopicPrediction.class));
    }

    void deactivate() {
        call(() -> http.post().uri("/models/deactivate").retrieve().toBodilessEntity());
    }

    private <T> T call(Supplier<T> request) {
        try {
            return request.get();
        } catch (RestClientResponseException error) {
            int status = error.getStatusCode().value();
            if (status == 409 || status == 503)
                throw new AppException(ErrorCode.SERVICE_UNAVAILABLE);
            throw new AppException(ErrorCode.TOPIC_MODEL_ERROR);
        } catch (org.springframework.web.client.ResourceAccessException offline) {
            throw new AppException(ErrorCode.SERVICE_UNAVAILABLE);
        } catch (RestClientException malformed) {
            throw new AppException(ErrorCode.TOPIC_MODEL_ERROR);
        }
    }
}
