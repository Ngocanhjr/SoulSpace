package ctu.soulspace.classification;

import static org.assertj.core.api.Assertions.*;
import static org.mockito.Mockito.*;

import ctu.soulspace.constants.ErrorCode;
import ctu.soulspace.exception.AppException;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.jdbc.datasource.DriverManagerDataSource;
import org.springframework.transaction.support.TransactionTemplate;

import java.util.HashMap;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

@EnabledIfEnvironmentVariable(named = "TOPIC_TEST_JDBC_URL", matches = ".+")
class TopicModelIntegrationTests {
    final TopicClient ml = mock(TopicClient.class);
    final TopicJobs jobs = mock(TopicJobs.class);
    final AtomicReference<TopicModel> live = new AtomicReference<>();
    JdbcTemplate db;
    TopicModels models;
    final TopicModel first = model("bilstm", .35);
    final TopicModel second = model("visobert", .4);

    static TopicModel model(String id, double threshold) {
        return new TopicModel(id, id, "test-export", id, "ACTIVE", threshold, null, true, null);
    }

    @BeforeEach
    void setup() {
        var ds = new DriverManagerDataSource(System.getenv("TOPIC_TEST_JDBC_URL"));
        db = new JdbcTemplate(ds);
        models =
                new TopicModels(
                        ml,
                        jobs,
                        db,
                        new TransactionTemplate(new DataSourceTransactionManager(ds)));
        resetSelection();
        when(ml.active()).thenAnswer(inv -> live.get());
        when(ml.activate(anyString(), nullable(String.class)))
                .thenAnswer(
                        inv -> {
                            var selected = first.id().equals(inv.getArgument(0)) ? first : second;
                            live.set(selected);
                            return selected;
                        });
    }

    @AfterEach
    void resetSelection() {
        db.update(
                "update topic_model_config set"
                    + " model_id=null,model_version=null,threshold=null,activated_at=null");
    }

    @Test
    void restoreUsesCommittedVersionAndActivationTime() {
        var saved = models.activate(first.id(), false);
        verifyNoInteractions(jobs);
        live.set(null);
        assertThat(models.active()).isNull();
        models.restore();
        assertThat(models.active()).isEqualTo(saved);
        verify(ml).activate(first.id(), first.version());
        models.activate(second.id(), true);
        verify(jobs).requeue("ALL", null);
        assertThat(models.active().id()).isEqualTo(second.id());
    }

    @Test
    void requeueFailureRollsBackDatabaseAndRestoresPreviousPredictor() throws Exception {
        var saved = models.activate(first.id(), false);
        var restored = new CountDownLatch(1);
        when(ml.activate(first.id(), first.version()))
                .thenAnswer(
                        inv -> {
                            live.set(first);
                            restored.countDown();
                            return first;
                        });
        when(jobs.requeue("ALL", null)).thenThrow(new IllegalStateException("queue failed"));
        assertThatThrownBy(() -> models.activate(second.id(), true))
                .isInstanceOf(IllegalStateException.class);
        assertThat(restored.await(5, TimeUnit.SECONDS)).isTrue();
        assertThat(models.active()).isEqualTo(saved);
    }

    @Test
    void competingApplyCannotChangeDurableSelectionDuringLoad() throws Exception {
        var entered = new CountDownLatch(1);
        var release = new CountDownLatch(1);
        when(ml.activate(first.id(), null))
                .thenAnswer(
                        inv -> {
                            entered.countDown();
                            if (!release.await(5, TimeUnit.SECONDS))
                                throw new AssertionError("unreleased test loader");
                            live.set(first);
                            return first;
                        });
        try (var pool = Executors.newSingleThreadExecutor()) {
            var applying = pool.submit(() -> models.activate(first.id(), false));
            try {
                assertThat(entered.await(5, TimeUnit.SECONDS)).isTrue();
                assertThatThrownBy(() -> models.activate(second.id(), false))
                        .isInstanceOfSatisfying(
                                AppException.class,
                                ex ->
                                        assertThat(ex.getErrorCode())
                                                .isEqualTo(ErrorCode.CONCURRENT_MODIFICATION));
                verify(ml, never()).activate(second.id(), null);
            } finally {
                release.countDown();
            }
            assertThat(applying.get(5, TimeUnit.SECONDS).id()).isEqualTo(first.id());
        }
    }

    @Test
    void rejectsInconsistentOrIncompleteProbabilitiesBeforeSavingLabels() {
        models.activate(first.id(), false);
        var scores = new HashMap<String, Double>();
        TopicPrediction.LABELS.forEach(label -> scores.put(label, 0.0));
        scores.put("hoc_tap", .35);
        var valid =
                new TopicPrediction(
                        first.id(), first.version(), .35, scores, List.of("hoc_tap"), 1.0);
        var wrong = new TopicPrediction(first.id(), first.version(), .35, scores, List.of(), 1.0);
        when(ml.predict("x", first.id(), first.version())).thenReturn(valid, wrong, valid);
        assertThat(models.predict("x")).isEqualTo(valid);
        assertThatThrownBy(() -> models.predict("x")).isInstanceOf(AppException.class);
        scores.remove("the_thao");
        assertThatThrownBy(() -> models.predict("x")).isInstanceOf(AppException.class);
    }
}
