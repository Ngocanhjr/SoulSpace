package ctu.soulspace.admin;

import ctu.soulspace.constants.ErrorCode;
import ctu.soulspace.exception.AppException;
import java.util.List;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/v1/admin")
class AdminActivityController {
    private final AdminActivity activity;

    AdminActivityController(AdminActivity activity) {
        this.activity = activity;
    }

    @GetMapping("/activity")
    AdminActivity.Page activity(@RequestParam(defaultValue = "0") int page) {
        if (page < 0) throw new AppException(ErrorCode.VALIDATION_FAILED);
        return activity.page(page);
    }

    @GetMapping("/notifications")
    List<AdminActivity.Notification> notifications() {
        return activity.notifications();
    }
}
