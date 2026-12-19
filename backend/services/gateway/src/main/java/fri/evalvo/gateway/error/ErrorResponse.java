package fri.evalvo.gateway.error;

import java.util.Map;
import java.util.UUID;

/** Error body that every service returns. */
public record ErrorResponse(Error error) {

    public record Error(String code, String message, Object details, String requestId, boolean retryable) {}

    /** Error without details. In JSON, details is an empty object. */
    public ErrorResponse(String code, String message, boolean retryable) {
        this(code, message, Map.of(), retryable);
    }

    public ErrorResponse(String code, String message, Object details, boolean retryable) {
        this(new Error(code, message, details, "req_" + UUID.randomUUID(), retryable));
    }
}
