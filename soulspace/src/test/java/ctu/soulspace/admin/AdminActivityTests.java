package ctu.soulspace.admin;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.contains;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

import ctu.soulspace.constants.ErrorCode;
import ctu.soulspace.exception.AppException;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.jdbc.core.JdbcTemplate;

class AdminActivityTests {
    private final JdbcTemplate db = mock(JdbcTemplate.class);
    private final AdminActivity activity = new AdminActivity(db);
    private final UUID actor = UUID.randomUUID();

    @Test
    void recordsOutcomeAndReturnsResult() {
        assertThat(activity.track(actor.toString(), "ACTIVATE_MODEL", "bilstm", () -> "active"))
                .isEqualTo("active");
        verify(db).update(contains("INSERT INTO admin_activity"), eq(actor),
                eq("ACTIVATE_MODEL"), eq("bilstm"), eq("SUCCESS"));
    }

    @Test
    void recordsDomainErrorAndPropagatesFailure() {
        var error = new AppException(ErrorCode.SERVICE_UNAVAILABLE);
        assertThatThrownBy(() -> activity.track(actor.toString(), "TEST_PREDICTION", null, () -> {
            throw error;
        })).isSameAs(error);
        verify(db).update(contains("INSERT INTO admin_activity"), eq(actor),
                eq("TEST_PREDICTION"), eq(null), eq("SERVICE_UNAVAILABLE"));
    }
}
