package ctu.soulspace.blog;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.when;

import ctu.soulspace.entities.User;
import ctu.soulspace.repositories.UserRepository;
import ctu.soulspace.service.CloudinaryService;
import java.awt.image.BufferedImage;
import java.io.ByteArrayOutputStream;
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import javax.imageio.ImageIO;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

@ActiveProfiles("test")
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
        properties = {
            "server.address=127.0.0.1",
            "server.servlet.session.cookie.secure=false",
            "spring.datasource.url=${BLOG_TEST_DB_URL}",
            "spring.datasource.username=soulspace_runtime",
            "spring.datasource.password=${BLOG_TEST_RUNTIME_PASSWORD}",
            "spring.flyway.url=${BLOG_TEST_DB_URL}",
            "spring.flyway.user=soulspace_migrator",
            "spring.flyway.password=${BLOG_TEST_MIGRATOR_PASSWORD}",
            "soulspace.google.enabled=false",
            "embedding.worker.enabled=false",
            "media.cleanup.initial-delay-ms=3600000"
        })
class CorrectiveBrowserBackendTest {
    private static final String BLOGS = "/api/v1/blogs";
    private static final String FEED = "/api/v1/soulspaces";
    private static final String CSRF = "/api/v1/auth/csrf";
    private static final String IMAGE_NAMESPACE = "soulspace/isolated-corrective/blogs/";
    private static final Duration HTTP_TIMEOUT = Duration.ofSeconds(15);
    private static final Duration BROWSER_TIMEOUT = Duration.ofMinutes(20);

    @LocalServerPort private int port;
    @Autowired private UserRepository users;
    @Autowired private PasswordEncoder passwords;
    @Autowired private JdbcTemplate jdbc;
    @Autowired private JsonMapper json;
    @MockitoBean private CloudinaryService provider;

    private final HttpClient client =
            HttpClient.newBuilder()
                    .cookieHandler(new CookieManager(null, CookiePolicy.ACCEPT_ORIGINAL_SERVER))
                    .connectTimeout(HTTP_TIMEOUT)
                    .build();

    @Test
    void verifiesRealHttpAndPostgresAndServesTheBrowser() throws Exception {
        configureLocalMedia();
        String username = "maint" + UUID.randomUUID().toString().substring(0, 8);
        String password = UUID.randomUUID().toString();
        seedUser(username, password);

        assertThat(getJson(FEED, 200).isArray()).isTrue();
        assertThat(getJson(FEED, 200).size()).isZero();
        System.out.println(
                "PASS TC-C01-02 backend baseline: empty PostgreSQL feed returns HTTP 200 and [].");

        JsonNode missing = getJson(BLOGS + "/" + UUID.randomUUID(), 404);
        assertThat(missing.path("code").asText()).isEqualTo("BLOG_NOT_FOUND");
        System.out.println(
                "PASS TC-C02-01 backend contract: nonexistent UUID returns HTTP 404 BLOG_NOT_FOUND.");

        String postId = verifyRealCreate(username, password);
        System.out.println(
                "PASS TC-C03-05 backend contract: HTTP multipart with A/B, two ordered ATTACHED PostgreSQL rows, fresh GET and matching image bytes. Blog "
                        + postId);

        JsonNode feed = getJson(FEED, 200);
        assertThat(feed.isArray()).isTrue();
        assertThat(feed.size()).isEqualTo(1);
        assertThat(feed.get(0).path("id").asText()).isEqualTo(postId);
        assertThat(feed.get(0).path("imageContentUrls").size()).isEqualTo(2);
        System.out.println(
                "PASS TC-C01-03 and TC-C02-05 backend contract: fresh feed and detail return saved content and two image URLs.");

        Path run = Path.of(System.getenv("CORRECTIVE_BROWSER_RUN_DIR"));
        Path pending = run.resolve("ready.pending");
        Files.writeString(
                pending,
                json.writeValueAsString(
                        Map.of(
                                "baseUrl",
                                baseUrl(),
                                "username",
                                username,
                                "password",
                                password,
                                "probePostId",
                                postId)));
        Files.move(pending, run.resolve("ready.json"), StandardCopyOption.ATOMIC_MOVE);
        System.out.println("Browser integration backend ready on loopback port " + port + ".");
        String result = awaitBrowser(run.resolve("stop"));
        if (result.equals("SKIP_BROWSER")) {
            System.out.println(
                    "NOT RUN browser-to-backend cross-check. Direct HTTP and PostgreSQL probes executed.");
            return;
        }
        UUID browserPost = UUID.fromString(result);
        assertThat(browserPost.toString()).isNotEqualTo(postId);
        assertImageRows(browserPost);
        System.out.println(
                "PASS TC-C03-05 browser↔backend database cross-check: two ordered ATTACHED rows for browser-created blog "
                        + browserPost);
    }

    private void configureLocalMedia() {
        Map<String, byte[]> images = new ConcurrentHashMap<>();
        when(provider.configured()).thenReturn(true);
        when(provider.publicId(anyString()))
                .thenAnswer(call -> IMAGE_NAMESPACE + call.getArgument(0));
        when(provider.owns(anyString()))
                .thenAnswer(call -> call.<String>getArgument(0).startsWith(IMAGE_NAMESPACE));
        when(provider.upload(any(byte[].class), anyString()))
                .thenAnswer(
                        call -> {
                            byte[] bytes = call.getArgument(0);
                            images.put(call.getArgument(1), bytes.clone());
                            return new CloudinaryService.Upload(
                                    UUID.randomUUID().toString(), "png", bytes.length);
                        });
        when(provider.download(anyString(), anyString()))
                .thenAnswer(call -> images.get(call.getArgument(0)).clone());
    }

    private void seedUser(String username, String password) {
        User user = new User();
        user.setUsername(username);
        user.setFullname("Corrective maintenance fixture");
        user.setDob(LocalDate.of(2000, 1, 1));
        user.setPasswordHash(passwords.encode(password));
        users.saveAndFlush(user);
    }

    private String verifyRealCreate(String username, String password) throws Exception {
        String token = getJson(CSRF, 200).path("token").asText();
        HttpRequest login =
                request("/api/v1/auth/log-in")
                        .header("Content-Type", "application/json")
                        .header("X-CSRF-TOKEN", token)
                        .POST(
                                HttpRequest.BodyPublishers.ofString(
                                        json.writeValueAsString(
                                                Map.of(
                                                        "username",
                                                        username,
                                                        "password",
                                                        password))))
                        .build();
        assertThat(send(login, 200).path("authentication").asBoolean()).isTrue();

        byte[] a = png(0xff313b);
        byte[] b = png(0x2962ff);
        String boundary = "soulspace-corrective-" + UUID.randomUUID();
        HttpRequest create =
                request(BLOGS)
                        .header("Content-Type", "multipart/form-data; boundary=" + boundary)
                        .header("X-CSRF-TOKEN", getJson(CSRF, 200).path("token").asText())
                        .POST(HttpRequest.BodyPublishers.ofByteArray(multipart(boundary, a, b)))
                        .build();
        JsonNode response = send(create, 200);
        String id = response.path("blogId").asText();
        assertThat(response.path("successUrls").size()).isEqualTo(2);
        assertThat(response.path("failedFiles").size()).isZero();

        JsonNode detail = getJson(BLOGS + "/" + id, 200);
        assertThat(detail.path("content").asText()).isEqualTo("Corrective HTTP probe C03");
        assertThat(detail.path("imageContentUrls")).isEqualTo(response.path("successUrls"));
        assertImageRows(UUID.fromString(id));
        assertImage(detail.path("imageContentUrls").get(0).asText(), a);
        assertImage(detail.path("imageContentUrls").get(1).asText(), b);
        return id;
    }

    private void assertImageRows(UUID id) {
        var rows =
                jdbc.query(
                        """
                        SELECT i.position, a.state FROM blog_images i
                        JOIN media_assets a ON a.id = i.asset_id
                        WHERE i.blog_id = ? ORDER BY i.position
                        """,
                        (row, index) -> row.getInt("position") + ":" + row.getString("state"),
                        id);
        assertThat(rows).containsExactlyElementsOf(List.of("0:ATTACHED", "1:ATTACHED"));
    }

    private void assertImage(String url, byte[] expected) throws Exception {
        var response =
                client.send(request(url).GET().build(), HttpResponse.BodyHandlers.ofByteArray());
        assertThat(response.statusCode()).isEqualTo(200);
        assertThat(response.headers().firstValue("content-type")).contains("image/png");
        assertThat(response.body()).isEqualTo(expected);
    }

    private JsonNode getJson(String path, int status) throws Exception {
        return send(request(path).GET().build(), status);
    }

    private JsonNode send(HttpRequest request, int status) throws Exception {
        var response = client.send(request, HttpResponse.BodyHandlers.ofString());
        assertThat(response.statusCode())
                .as("%s %s", request.method(), request.uri().getPath())
                .isEqualTo(status);
        return json.readTree(response.body());
    }

    private HttpRequest.Builder request(String path) {
        return HttpRequest.newBuilder(URI.create(baseUrl() + path)).timeout(HTTP_TIMEOUT);
    }

    private String baseUrl() {
        return "http://127.0.0.1:" + port;
    }

    private static byte[] png(int color) throws Exception {
        var image = new BufferedImage(2, 2, BufferedImage.TYPE_INT_RGB);
        image.setRGB(0, 0, color);
        var output = new ByteArrayOutputStream();
        ImageIO.write(image, "png", output);
        return output.toByteArray();
    }

    private static byte[] multipart(String boundary, byte[] a, byte[] b) throws Exception {
        var output = new ByteArrayOutputStream();
        output.writeBytes(
                ("--"
                                + boundary
                                + "\r\nContent-Disposition: form-data; name=\"content\"\r\n\r\nCorrective HTTP probe C03\r\n")
                        .getBytes(StandardCharsets.UTF_8));
        output.writeBytes(
                ("--"
                                + boundary
                                + "\r\nContent-Disposition: form-data; name=\"files\"; filename=\"A.png\"\r\nContent-Type: image/png\r\n\r\n")
                        .getBytes(StandardCharsets.UTF_8));
        output.writeBytes(a);
        output.writeBytes(
                ("\r\n--"
                                + boundary
                                + "\r\nContent-Disposition: form-data; name=\"files\"; filename=\"B.png\"\r\nContent-Type: image/png\r\n\r\n")
                        .getBytes(StandardCharsets.UTF_8));
        output.writeBytes(b);
        output.writeBytes(("\r\n--" + boundary + "--\r\n").getBytes(StandardCharsets.UTF_8));
        return output.toByteArray();
    }

    private static String awaitBrowser(Path stop) throws Exception {
        Instant deadline = Instant.now().plus(BROWSER_TIMEOUT);
        while (Instant.now().isBefore(deadline)) {
            if (Files.exists(stop)) {
                String result = Files.readString(stop, StandardCharsets.UTF_8).strip();
                if (!result.isEmpty()) return result;
            }
            Thread.sleep(250);
        }
        throw new IllegalStateException(
                "Browser driver did not report the test result before the deadline.");
    }
}
