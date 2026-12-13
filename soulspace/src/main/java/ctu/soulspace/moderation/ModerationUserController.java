package ctu.soulspace.moderation;

import ctu.soulspace.constants.ErrorCode;
import ctu.soulspace.exception.AppException;
import java.util.List;
import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/v1/moderation")
public class ModerationUserController {
    private final ModerationService moderation;

    public ModerationUserController(ModerationService moderation) {
        this.moderation = moderation;
    }

    @GetMapping("/cases/mine")
    public ResponseEntity<List<ModerationService.CaseSummary>> mine(Authentication auth) {
        return ResponseEntity.ok()
                .header("Cache-Control", "no-store")
                .body(moderation.userCases(requireUser(auth)));
    }

    @PostMapping("/appeals")
    public ResponseEntity<ModerationService.CaseSummary> appeal(
            @RequestBody AppealInput input, Authentication auth) {
        if (input == null || input.caseId() == null) {
            throw new AppException(ErrorCode.VALIDATION_FAILED);
        }
        return ResponseEntity.ok()
                .header("Cache-Control", "no-store")
                .body(moderation.submitAppeal(requireUser(auth), input.caseId(), input.reason()));
    }

    private UUID requireUser(Authentication auth) {
        if (auth == null || !auth.isAuthenticated() || auth instanceof AnonymousAuthenticationToken) {
            throw new AppException(ErrorCode.AUTH_REQUIRED);
        }
        return UUID.fromString(auth.getName());
    }

    public record AppealInput(UUID caseId, String reason) {}
}
