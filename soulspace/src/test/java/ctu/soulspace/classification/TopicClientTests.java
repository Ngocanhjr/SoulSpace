package ctu.soulspace.classification;

import static org.assertj.core.api.Assertions.*;
import static org.junit.jupiter.api.Assumptions.assumeTrue;

import com.sun.net.httpserver.HttpServer;

import ctu.soulspace.constants.ErrorCode;
import ctu.soulspace.exception.AppException;

import org.junit.jupiter.api.Test;

import tools.jackson.databind.json.JsonMapper;

import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicReference;

class TopicClientTests {
    @Test
    void callsHttpPredictWithTheSelectedModelAndParsesAllFifteenScores() throws Exception {
        var json = new JsonMapper();
        var input = new AtomicReference<String>();
        var scores = new LinkedHashMap<String, Double>();
        TopicPrediction.LABELS.forEach(key -> scores.put(key, key.equals("hoc_tap") ? .7 : .1));
        var server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext(
                "/predict/topics",
                exchange -> {
                    try (exchange) {
                        input.set(
                                new String(
                                        exchange.getRequestBody().readAllBytes(),
                                        StandardCharsets.UTF_8));
                        var response =
                                json.writeValueAsBytes(
                                        new TopicPrediction(
                                                "visobert",
                                                "test-v1",
                                                .4,
                                                scores,
                                                List.of("hoc_tap"),
                                                2.0));
                        exchange.getResponseHeaders().set("Content-Type", "application/json");
                        exchange.sendResponseHeaders(200, response.length);
                        exchange.getResponseBody().write(response);
                    }
                });
        server.start();
        try {
            var client = new TopicClient("http://127.0.0.1:" + server.getAddress().getPort());
            var prediction =
                    client.predict("Ôn tập", "visobert", "test-v1")
                            .checked("visobert", "test-v1", .4);
            assertThat(prediction.selected()).containsExactly("hoc_tap");
            assertThat(json.readTree(input.get()))
                    .isEqualTo(
                            json.valueToTree(
                                    Map.of(
                                            "text",
                                            "Ôn tập",
                                            "modelId",
                                            "visobert",
                                            "modelVersion",
                                            "test-v1")));
        } finally {
            server.stop(0);
        }
    }

    /** Optional smoke test against the real Python service with empty model folders. */
    @Test
    void emptyInstallationShowsAllModelsAndRejectsPrediction() {
        String url = System.getenv("TOPIC_TEST_EMPTY_ML_URL");
        assumeTrue(url != null && !url.isBlank());
        var ml = new TopicClient(url);
        var models = ml.models();
        assertThat(models)
                .extracting(TopicModel::id)
                .containsExactlyInAnyOrder(
                        "phobert_base_v2",
                        "bilstm_2layer",
                        "textcnn_1d",
                        "tfidf_logreg",
                        "bilstm",
                        "phobert_large",
                        "visobert",
                        "xlm_roberta");
        assertThat(models)
                .allSatisfy(
                        model -> {
                            assertThat(model.status()).isEqualTo("NOT_INSTALLED");
                            assertThat(model.artifactsReady()).isFalse();
                        });
        assertThat(ml.active()).isNull();
        assertThatThrownBy(() -> ml.activate("bilstm", null)).isInstanceOf(AppException.class);
        assertThatThrownBy(() -> ml.predict("học tập", "bilstm", "missing"))
                .isInstanceOfSatisfying(
                        AppException.class,
                        ex ->
                                assertThat(ex.getErrorCode())
                                        .isEqualTo(ErrorCode.SERVICE_UNAVAILABLE));
    }
}
