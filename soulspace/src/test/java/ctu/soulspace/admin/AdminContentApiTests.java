package ctu.soulspace.admin;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.boot.webmvc.test.autoconfigure.MockMvcPrint;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DriverManagerDataSource;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;
import tools.jackson.databind.json.JsonMapper;

@EnabledIfEnvironmentVariable(named = "SOULSPACE_BLOG_TEST_DB", matches = "true")
@SpringBootTest(
        properties = {
            "spring.datasource.url=${BLOG_TEST_DB_URL}",
            "spring.datasource.username=soulspace_runtime",
            "spring.datasource.password=${BLOG_TEST_RUNTIME_PASSWORD}",
            "spring.flyway.url=${BLOG_TEST_DB_URL}",
            "spring.flyway.user=soulspace_migrator",
            "spring.flyway.password=${BLOG_TEST_MIGRATOR_PASSWORD}",
            "topic.worker.enabled=false"
        })
@ActiveProfiles("test")
@AutoConfigureMockMvc(print = MockMvcPrint.NONE)
class AdminContentApiTests {
    private static final String ADMIN = "/api/v1/admin";
    private static final String POSTS = ADMIN + "/posts";
    private static final String PASSWORD = "fixture-password1";
    @Autowired private MockMvc mvc;
    @Autowired private JsonMapper json;
    @Autowired private JdbcTemplate db;
    @Autowired private PasswordEncoder passwords;
    private final UUID administrator = UUID.randomUUID();
    private final UUID author = UUID.randomUUID();
    private final String content = "Fixture " + UUID.randomUUID();

    @BeforeEach
    void fixture() {
        for (UUID user : new UUID[] {administrator, author}) {
            db.update(
                    "INSERT INTO users(id,username,fullname,password_hash) VALUES (?,?,?,?)",
                    user,
                    username(user),
                    "Fixture user",
                    passwords.encode(PASSWORD));
        }
        new JdbcTemplate(
                        new DriverManagerDataSource(
                                System.getenv("BLOG_TEST_DB_URL"),
                                "soulspace_migrator",
                                System.getenv("BLOG_TEST_MIGRATOR_PASSWORD")))
                .update("INSERT INTO topic_admins(user_id) VALUES (?)", administrator);
    }

    @AfterEach
    void cleanup() {
        db.update("DELETE FROM blogs WHERE author_id IN (?,?)", administrator, author);
        db.update("DELETE FROM users WHERE id IN (?,?)", administrator, author);
    }

    @Test
    void requiresAdminAndCsrfAndExcludesPrivatePostsEvenForOwner() throws Exception {
        UUID hidden = blog(administrator, false, 0);
        var userSession = login(author);
        var adminSession = login(administrator);
        mvc.perform(client(get(ADMIN + "/dashboard"))).andExpect(status().isUnauthorized());
        mvc.perform(client(get(ADMIN + "/dashboard").session(userSession.session())))
                .andExpect(status().isForbidden());
        mvc.perform(client(get(POSTS + "/" + hidden).session(adminSession.session())))
                .andExpect(status().isNotFound());
        mvc.perform(reclassify(adminSession, hidden))
                .andExpect(status().isForbidden());
        mvc.perform(reclassify(adminSession, hidden).header("X-CSRF-TOKEN", adminSession.token()))
                .andExpect(status().isNotFound());
        assertThat(
                        db.queryForObject(
                                "SELECT generation FROM topic_classification_jobs WHERE blog_id=?",
                                Long.class,
                                hidden))
                .isOne();
    }

    @Test
    void readsRealTopicsPagesAndThreadAndProtectsManualTopicsFromBulkJobs() throws Exception {
        var adminSession = login(administrator);
        UUID hs = category("hoc-tap");
        UUID cv = category("cong-viec");
        UUID first = blog(author, true, 0);
        UUID second = blog(author, true, 45);
        UUID hidden = blog(author, false, 0);
        db.update(
                "INSERT INTO blog_categories VALUES (?,?, 'AUTO', .9),(?,?, 'AUTO', .8),(?,?, 'AUTO', .9)",
                first,
                hs,
                first,
                cv,
                hidden,
                hs);
        UUID parent = UUID.randomUUID();
        db.update(
                "INSERT INTO comments (id,blog_id,author_id,content) VALUES (?,?,?,'parent')",
                parent,
                first,
                author);
        db.update(
                "INSERT INTO comments (id,blog_id,author_id,parent_id,content) VALUES (?,?,?,?,'child')",
                UUID.randomUUID(),
                first,
                author,
                parent);

        mvc.perform(client(get(ADMIN + "/topics").session(adminSession.session())))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.length()").value(16));
        mvc.perform(
                        client(
                                get(POSTS)
                                        .param("topic", "hoc-tap")
                                        .param("q", content)
                                        .session(adminSession.session())))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.total").value(1))
                .andExpect(jsonPath("$.items[0].id").value(first.toString()));
        mvc.perform(
                        client(
                                get(POSTS)
                                        .param("topic", "unclassified")
                                        .param("q", content)
                                        .session(adminSession.session())))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.items[0].id").value(second.toString()));
        mvc.perform(
                        client(
                                get(POSTS)
                                        .param("q", content)
                                        .param("sort", "oldest")
                                        .param("size", "1")
                                        .param("page", "1")
                                        .session(adminSession.session())))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.total").value(2))
                .andExpect(jsonPath("$.items[0].id").value(first.toString()));
        mvc.perform(client(get(POSTS + "/" + first).session(adminSession.session())))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.post.id").value(first.toString()))
                .andExpect(jsonPath("$.post.comments").value(2))
                .andExpect(
                        jsonPath("$.comments[?(@.content=='child')].parentId")
                                .value(parent.toString()));

        var recent = dashboard(adminSession, "7");
        var longer = dashboard(adminSession, "60");
        assertThat(recent.get("series").size()).isEqualTo(7);
        assertThat(longer.get("posts").asLong()).isGreaterThan(recent.get("posts").asLong());
        assertThat(recent.get("totals")).isEqualTo(longer.get("totals"));
        assertThat(recent.at("/totals/posts").asLong()).isGreaterThan(recent.get("posts").asLong());
        assertThat(recent.get("posts").asLong())
                .isEqualTo(recent.get("classified").asLong() + recent.get("unclassified").asLong());

        mvc.perform(reclassify(adminSession, second).header("X-CSRF-TOKEN", adminSession.token()))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.queued").value(1));
        mvc.perform(
                        client(
                                put(POSTS + "/" + first + "/topics")
                                        .session(adminSession.session())
                                        .header("X-CSRF-TOKEN", adminSession.token())
                                        .contentType("application/json")
                                        .content(
                                                json.writeValueAsString(
                                                        Map.of("categoryIds", new UUID[] {cv})))))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.categoryMode").value("MANUAL"))
                .andExpect(jsonPath("$.categories[0].id").value(cv.toString()));
        mvc.perform(reclassify(adminSession, first).header("X-CSRF-TOKEN", adminSession.token()))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.queued").value(0));
        assertThat(
                        db.queryForObject(
                                "SELECT status FROM topic_classification_jobs WHERE blog_id=?",
                                String.class,
                                first))
                .isEqualTo("SKIPPED");
    }

    private MockHttpServletRequestBuilder reclassify(Session session, UUID blogId) {
        return client(post(ADMIN + "/topic-classification/jobs/reclassify")
                .session(session.session()).contentType("application/json")
                .content(json.writeValueAsString(Map.of("scope", "ONE", "blogId", blogId))));
    }

    private tools.jackson.databind.JsonNode dashboard(Session session, String days)
            throws Exception {
        return read(
                mvc.perform(
                                client(
                                        get(ADMIN + "/dashboard")
                                                .param("days", days)
                                                .session(session.session())))
                        .andExpect(status().isOk())
                        .andReturn());
    }

    private UUID blog(UUID user, boolean published, int daysAgo) {
        UUID id = UUID.randomUUID();
        db.update(
                "INSERT INTO blogs(id,author_id,content,published,created_at) VALUES (?,?,?,?,now()-make_interval(days => ?))",
                id,
                user,
                content,
                published,
                daysAgo);
        return id;
    }

    private UUID category(String slug) {
        return db.queryForObject("SELECT id FROM categories WHERE slug=?", UUID.class, slug);
    }

    private Session login(UUID user) throws Exception {
        MvcResult start =
                mvc.perform(client(get("/api/v1/auth/csrf")))
                        .andExpect(status().isOk())
                        .andReturn();
        var session = (MockHttpSession) start.getRequest().getSession(false);
        mvc.perform(
                        client(
                                post("/api/v1/auth/log-in")
                                        .session(session)
                                        .contentType("application/json")
                                        .header("X-CSRF-TOKEN", read(start).get("token").asText())
                                        .content(
                                                json.writeValueAsString(
                                                        Map.of(
                                                                "username",
                                                                username(user),
                                                                "password",
                                                                PASSWORD)))))
                .andExpect(status().isOk());
        return new Session(
                session,
                read(mvc.perform(client(get("/api/v1/auth/csrf").session(session)))
                                .andExpect(status().isOk())
                                .andReturn())
                        .get("token")
                        .asText());
    }

    private tools.jackson.databind.JsonNode read(MvcResult result) {
        return json.readTree(result.getResponse().getContentAsByteArray());
    }

    private static String username(UUID id) {
        return id.toString().replace("-", "");
    }

    private static MockHttpServletRequestBuilder client(MockHttpServletRequestBuilder request) {
        return request.with(
                servlet -> {
                    servlet.setRemoteAddr("test-" + UUID.randomUUID());
                    servlet.setServletPath(servlet.getRequestURI());
                    return servlet;
                });
    }

    private record Session(MockHttpSession session, String token) {}
}
