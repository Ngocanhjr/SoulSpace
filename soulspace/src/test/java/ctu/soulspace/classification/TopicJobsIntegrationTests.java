package ctu.soulspace.classification;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.mock;

import ctu.soulspace.constants.ErrorCode;
import ctu.soulspace.exception.AppException;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.jdbc.datasource.DriverManagerDataSource;
import org.springframework.transaction.support.TransactionTemplate;

import java.util.List;
import java.util.Map;
import java.util.UUID;

/** Use a dedicated, migrated PostgreSQL database. Each test rolls its fixtures back. */
@EnabledIfEnvironmentVariable(named = "TOPIC_TEST_JDBC_URL", matches = ".+")
class TopicJobsIntegrationTests {
    JdbcTemplate db;
    TopicJobs jobs;
    TransactionTemplate tx;
    UUID author = UUID.randomUUID();

    @BeforeEach
    void setup() {
        var ds = new DriverManagerDataSource(System.getenv("TOPIC_TEST_JDBC_URL"));
        db = new JdbcTemplate(ds);
        tx = new TransactionTemplate(new DataSourceTransactionManager(ds));
        jobs = new TopicJobs(db);
    }

    void fixture(Runnable test) {
        tx.executeWithoutResult(
                status -> {
                    db.update(
                            "insert into users(id,username,fullname) values (?,?,'Topic Test')",
                            author,
                            author.toString().replace("-", ""));
                    test.run();
                    status.setRollbackOnly();
                });
    }

    UUID post(String text, boolean published) {
        UUID id = UUID.randomUUID();
        db.update(
                "insert into blogs(id,author_id,content,published) values (?,?,?,?)",
                id,
                author,
                text,
                published);
        return id;
    }

    void activate() {
        db.update(
                "update topic_model_config set"
                    + " model_id='bilstm',model_version='test',threshold=.35,activated_at=now()");
    }

    String state(UUID id) {
        return db.queryForObject(
                "select status from topic_classification_jobs where blog_id=?", String.class, id);
    }

    TopicPrediction prediction() {
        return new TopicPrediction(
                "bilstm", "test", .35, Map.of("hoc_tap", .8), List.of("hoc_tap"), 1.0);
    }

    void attachImage(UUID post) {
        UUID asset = UUID.randomUUID();
        db.update(
                """
                INSERT INTO media_assets(id,owner_id,purpose,state,provider_public_id,provider_asset_id,format,size_bytes)
                VALUES (?,?,'BLOG','ATTACHED',?,?,'png',100)
                """,
                asset,
                author,
                asset.toString(),
                asset.toString());
        db.update("INSERT INTO blog_images(blog_id,asset_id,position) VALUES (?,?,0)", post, asset);
    }

    @Test
    void rollsBackJobWhenBlogFailsDeferredValidationAtCommit() {
        UUID id = UUID.randomUUID();
        assertThatThrownBy(
                        () ->
                                tx.executeWithoutResult(
                                        status -> {
                                            db.update(
                                                    "insert into users(id,username,fullname) values"
                                                        + " (?,?,'Rollback Test')",
                                                    author,
                                                    author.toString().replace("-", ""));
                                            db.update(
                                                    "insert into blogs(id,author_id,content) values"
                                                        + " (?,?,'')",
                                                    id,
                                                    author);
                                            assertThat(state(id)).isEqualTo("SKIPPED");
                                        }))
                .hasStackTraceContaining("BLOG_REQUIRES_TEXT_OR_IMAGE");
        assertThat(
                        db.queryForObject(
                                "select count(*) from topic_classification_jobs where blog_id=?",
                                Long.class,
                                id))
                .isZero();
    }

    @Test
    void enqueuesInPostTransactionAndRejectsAnOlderTextOrLease() {
        fixture(
                () -> {
                    UUID post = post("first", true);
                    assertThat(state(post)).isEqualTo("PENDING");
                    assertThat(jobs.claim()).isEmpty();
                    activate();
                    var old = jobs.claim().orElseThrow();
                    db.update("update blogs set content='second' where id=?", post);
                    jobs.finish(old, prediction());
                    assertThat(state(post)).isEqualTo("PENDING");
                    var latest = jobs.claim().orElseThrow();
                    assertThat(latest.content()).isEqualTo("second");
                    db.update(
                            "update topic_classification_jobs set lease_until=now()-interval '1"
                                + " second' where blog_id=?",
                            post);
                    var reclaimed = jobs.claim().orElseThrow();
                    jobs.finish(latest, prediction());
                    assertThat(state(post)).isEqualTo("PROCESSING");
                    jobs.finish(reclaimed, prediction());
                    assertThat(state(post)).isEqualTo("COMPLETED");
                    assertThat(
                                    db.queryForMap(
                                            "select model_id,model_version from"
                                                + " topic_classification_jobs where blog_id=?",
                                            post))
                            .containsEntry("model_id", "bilstm")
                            .containsEntry("model_version", "test");
                    assertThat(
                                    db.queryForObject(
                                            "select confidence from blog_categories where"
                                                + " blog_id=?",
                                            Double.class,
                                            post))
                            .isEqualTo(.8);
                    db.update("update blogs set published=false, content=content where id=?", post);
                    attachImage(post);
                    assertThat(state(post)).isEqualTo("COMPLETED");
                    db.update("delete from blogs where id=?", post);
                    jobs.finish(reclaimed, prediction());
                    assertThat(
                                    db.queryForObject(
                                            "select count(*) from topic_classification_jobs where"
                                                + " blog_id=?",
                                            Long.class,
                                            post))
                            .isZero();
                });
    }

    @Test
    void reclassifiesEligiblePostsAndPreservesManualChoices() {
        fixture(
                () -> {
                    activate();
                    UUID manual = post("manual", true);
                    db.update(
                            "insert into blog_categories select ?,id,'MANUAL',null from categories"
                                + " where slug='hoc-tap'",
                            manual);
                    db.update("update blogs set category_mode='MANUAL' where id=?", manual);
                    UUID image = post("", true);
                    attachImage(image);
                    db.execute("SET CONSTRAINTS ALL IMMEDIATE");
                    assertThat(state(image)).isEqualTo("SKIPPED");
                    UUID uncategorized = post("private", false);
                    var stale = jobs.claim().orElseThrow();
                    assertThat(jobs.requeue("ALL", null)).isOne();
                    jobs.finish(stale, prediction());
                    assertThat(state(uncategorized)).isEqualTo("PENDING");
                    jobs.finish(
                            jobs.claim().orElseThrow(),
                            new TopicPrediction("bilstm", "test", .35, Map.of(), List.of(), 1.0));
                    assertThat(state(uncategorized)).isEqualTo("COMPLETED");
                    assertThat(jobs.requeue("UNCLASSIFIED", null)).isOne();
                    jobs.finish(jobs.claim().orElseThrow(), prediction());
                    assertThat(jobs.requeue("UNCLASSIFIED", null)).isZero();
                    assertThat(jobs.requeue("ONE", manual)).isZero();
                    assertThat(jobs.requeue("ONE", uncategorized)).isOne();
                    assertThat(
                                    db.queryForObject(
                                            "select count(*) from blog_categories where blog_id=?"
                                                + " and category_source='MANUAL'",
                                            Integer.class,
                                            manual))
                            .isOne();
                    assertThat(jobs.counts())
                            .containsEntry("PENDING", 1L)
                            .containsEntry("SKIPPED", 2L);
                });
    }

    @Test
    void unavailableServiceKeepsJobAndFailedJobsCanBeRetried() {
        fixture(
                () -> {
                    activate();
                    UUID post = post("hello", true);
                    var models = mock(TopicModels.class);
                    var worker = new TopicClassificationWorker(jobs, models);
                    doThrow(new AppException(ErrorCode.SERVICE_UNAVAILABLE))
                            .when(models)
                            .predict("hello");
                    worker.runNext();
                    assertThat(state(post)).isEqualTo("PENDING");
                    doThrow(new IllegalArgumentException()).when(models).predict("hello");
                    for (int i = 0; i < 5; i++) {
                        db.update(
                                "update topic_classification_jobs set available_at=now() where"
                                    + " blog_id=?",
                                post);
                        worker.runNext();
                    }
                    assertThat(state(post)).isEqualTo("FAILED");
                    assertThat(jobs.requeue("FAILED", null)).isOne();
                    assertThat(state(post)).isEqualTo("PENDING");
                });
    }

    @Test
    void restoresCachedPredictionsWhenSwitchingBackAndQueuesOnlyNewOrEditedPosts() {
        fixture(
                () -> {
                    db.update(
                            "update topic_model_config set"
                                + " model_id='phobert_base_v2',model_version='v1',threshold=.50,activated_at=now()");
                    UUID labeled = post("hoc bai dai hoc", true);
                    UUID empty = post("ok", true);
                    UUID edited = post("noi dung ban dau", true);

                    for (int i = 0; i < 3; i++) {
                        var job = jobs.claim().orElseThrow();
                        if (job.blogId().equals(labeled)) {
                            jobs.finish(
                                    job,
                                    new TopicPrediction(
                                            "phobert_base_v2",
                                            "v1",
                                            .50,
                                            Map.of("hoc_tap", .91),
                                            List.of("hoc_tap"),
                                            1.0));
                        } else if (job.blogId().equals(empty)) {
                            jobs.finish(
                                    job,
                                    new TopicPrediction(
                                            "phobert_base_v2",
                                            "v1",
                                            .50,
                                            Map.of(),
                                            List.of(),
                                            1.0));
                        } else {
                            jobs.finish(
                                    job,
                                    new TopicPrediction(
                                            "phobert_base_v2",
                                            "v1",
                                            .50,
                                            Map.of("cuoc_song", .85),
                                            List.of("cuoc_song"),
                                            1.0));
                        }
                    }

                    // Switch to model B: cold cache -> all 3 posts must be queued.
                    db.update(
                            "update topic_model_config set"
                                + " model_id='bilstm_2layer',model_version='v1',threshold=.35,activated_at=now()");
                    var toModelB = jobs.requeueWithStats("ALL", null);
                    assertThat(toModelB.restored()).isZero();
                    assertThat(toModelB.queued()).isEqualTo(3);
                    for (int i = 0; i < 3; i++) {
                        var job = jobs.claim().orElseThrow();
                        jobs.finish(
                                job,
                                new TopicPrediction(
                                        "bilstm_2layer",
                                        "v1",
                                        .35,
                                        Map.of("cong_viec", .72),
                                        List.of("cong_viec"),
                                        1.0));
                    }

                    // While on B: one post is edited and one brand-new post is published.
                    db.update("update blogs set content='noi dung da sua' where id=?", edited);
                    UUID created = post("du lich da lat", true);

                    // Switch back to model A: 2 unchanged posts restore from cache, 2 new/edited are queued.
                    db.update(
                            "update topic_model_config set"
                                + " model_id='phobert_base_v2',model_version='v1',threshold=.50,activated_at=now()");
                    var backToA = jobs.requeueWithStats("ALL", null);
                    assertThat(backToA.restored()).isEqualTo(2);
                    assertThat(backToA.queued()).isEqualTo(2);

                    assertThat(state(labeled)).isEqualTo("COMPLETED");
                    assertThat(state(empty)).isEqualTo("COMPLETED");
                    assertThat(state(edited)).isEqualTo("PENDING");
                    assertThat(state(created)).isEqualTo("PENDING");

                    assertThat(
                                    db.queryForMap(
                                            "select c.slug, bc.confidence from blog_categories bc"
                                                + " join categories c on c.id=bc.category_id"
                                                + " where bc.blog_id=? and bc.category_source='AUTO'",
                                            labeled))
                            .containsEntry("slug", "hoc-tap")
                            .containsEntry("confidence", .91);
                    assertThat(
                                    db.queryForObject(
                                            "select count(*) from blog_categories"
                                                + " where blog_id=? and category_source='AUTO'",
                                            Integer.class,
                                            empty))
                            .isZero();
                });
    }
}
