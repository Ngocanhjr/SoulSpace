package ctu.soulspace.admin;

import java.security.Principal;
import java.util.List;
import java.util.UUID;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/v1/admin")
class AdminContentController {
    private final AdminContent content;
    private final AdminActivity activity;

    AdminContentController(AdminContent content, AdminActivity activity) {
        this.content = content;
        this.activity = activity;
    }

    @GetMapping("/dashboard")
    AdminContent.Dashboard dashboard(@RequestParam(defaultValue = "7") int days) {
        return content.dashboard(days);
    }

    @GetMapping("/topics")
    List<AdminContent.Topic> topics() {
        return content.topics();
    }

    @GetMapping("/posts")
    AdminContent.Page posts(
            @RequestParam(defaultValue = "") String topic,
            @RequestParam(defaultValue = "") String q,
            @RequestParam(defaultValue = "ALL") String status,
            @RequestParam(defaultValue = "newest") String sort,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size) {
        return content.posts(topic, q, status, sort, page, size);
    }

    @GetMapping("/posts/{id}")
    AdminContent.Detail post(@PathVariable UUID id) {
        return content.detail(id);
    }

    record Assignment(List<UUID> categoryIds) {}

    @PutMapping("/posts/{id}/topics")
    AdminContent.Post assign(@PathVariable UUID id, @RequestBody Assignment body, Principal actor) {
        return activity.track(
                actor.getName(),
                "ASSIGN_TOPICS",
                id.toString(),
                () -> content.assign(id, body.categoryIds()));
    }

}
