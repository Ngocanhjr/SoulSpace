package ctu.soulspace.controller;

import ctu.soulspace.service.NotificationService;
import java.security.Principal;
import java.util.UUID;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/v1/notifications")
public class NotificationController {
    private final NotificationService notifications;

    public NotificationController(NotificationService notifications) {
        this.notifications = notifications;
    }

    @GetMapping
    public ResponseEntity<NotificationService.Page> list(
            Principal principal,
            @RequestParam(required = false) String limit,
            @RequestParam(required = false) String cursor) {
        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(notifications.list(UUID.fromString(principal.getName()), limit, cursor));
    }

    @PatchMapping("/{id}/read")
    public ResponseEntity<NotificationService.ReadResult> markRead(
            Principal principal, @PathVariable UUID id) {
        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(notifications.markRead(UUID.fromString(principal.getName()), id));
    }

    @PatchMapping("/read-all")
    public ResponseEntity<NotificationService.ReadAllResult> markAllRead(Principal principal) {
        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(notifications.markAllRead(UUID.fromString(principal.getName())));
    }
}
